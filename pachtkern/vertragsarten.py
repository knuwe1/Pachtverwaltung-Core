# -*- coding: utf-8 -*-
"""
Vertragsarten verwalten (Issue #143).

Die Vertragsarten stehen im Katalog pacht.vertragsart_katalog (Kürzel, Bezeichnung, Reihenfolge, aktiv) statt in
einer festen CHECK-Regel. pacht.vertrag.vertragsart verweist per Fremdschlüssel darauf (ON UPDATE CASCADE).
- Kürzel sind nach dem Anlegen fest; die Bezeichnung ist änderbar und wird überall angezeigt.
- Inaktive Arten sind für neue Verträge nicht wählbar; bestehende Verträge behalten sie.
- Löschen geht nur, solange kein Vertrag (auch keine ältere Version) die Art verwendet.

Die DDL steht identisch in schema/init/14_vertragsarten.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).
"""

import hashlib
import re
from typing import Any

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)

SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS pacht.vertragsart_katalog (
    code                VARCHAR(40) PRIMARY KEY,           -- Kürzel, z. B. LANDPACHT (fest)
    bezeichnung         VARCHAR(100) NOT NULL,             -- Anzeige, z. B. „Landpacht“ (änderbar)
    sortierung          INTEGER NOT NULL DEFAULT 100,
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE      -- FALSE: für neue Verträge nicht wählbar
);

COMMENT ON TABLE pacht.vertragsart_katalog IS
'Vertragsarten (Issue #143): in den Stammdaten verwaltet; pacht.vertrag.vertragsart verweist darauf.';

INSERT INTO pacht.vertragsart_katalog (code, bezeichnung, sortierung) VALUES
    ('LANDPACHT', 'Landpacht', 10),
    ('KLEINGARTEN', 'Kleingarten', 20),
    ('JAGDPACHT', 'Jagdpacht', 30),
    ('GESTATTUNG', 'Gestattung', 40),
    ('SONSTIGES', 'Sonstiges', 90)
ON CONFLICT (code) DO NOTHING;

-- vorhandene, sonst unbekannte Werte übernehmen (z. B. aus einer früheren Sicherung)
INSERT INTO pacht.vertragsart_katalog (code, bezeichnung)
SELECT DISTINCT v.vertragsart, initcap(lower(v.vertragsart))
FROM pacht.vertrag v
WHERE v.vertragsart IS NOT NULL
ON CONFLICT (code) DO NOTHING;

-- feste Liste (CHECK) durch den Katalog ersetzen
ALTER TABLE pacht.vertrag DROP CONSTRAINT IF EXISTS vertrag_vertragsart_check;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'vertrag_vertragsart_fkey'
                   AND conrelid = 'pacht.vertrag'::regclass) THEN
        ALTER TABLE pacht.vertrag
            ADD CONSTRAINT vertrag_vertragsart_fkey FOREIGN KEY (vertragsart)
            REFERENCES pacht.vertragsart_katalog(code) ON UPDATE CASCADE;
    END IF;
END;
$$;
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.vertragsarten"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

#: Vorgabe für neue Verträge, wenn nichts anderes gewählt ist
STANDARD = "LANDPACHT"


def kuerzel_aus(text: str) -> str:
    """Kürzel aus einer Bezeichnung: Großbuchstaben, Umlaute ausgeschrieben, sonst nur A–Z, 0–9 und _."""
    t = (text or "").replace("\u00ad", "").strip().upper()  # weiches Trennzeichen
    for alt, neu in (("Ä", "AE"), ("Ö", "OE"), ("Ü", "UE"), ("ß", "SS")):
        t = t.replace(alt, neu)
    t = re.sub(r"[^A-Z0-9]+", "_", t).strip("_")
    return t[:40]


def vertragsart_sicherstellen(cur, code: str | None) -> str:
    """
    Für Importe (Excel, Vertragsscan, GeoPackage): ein unbekanntes Kürzel im Katalog ergänzen, damit der
    Fremdschlüssel greift; eine inaktive Art bleibt inaktiv. Ohne Katalog (Datenbank vor dem Update) nichts tun.
    Liefert das Kürzel (leer: STANDARD).
    """
    code = (code or "").strip() or STANDARD
    cur.execute("SELECT to_regclass('pacht.vertragsart_katalog') IS NOT NULL AS da;")
    if cur.fetchone()["da"]:
        cur.execute("INSERT INTO pacht.vertragsart_katalog (code, bezeichnung) VALUES (%s, initcap(lower(%s))) "
                    "ON CONFLICT (code) DO NOTHING;", (code, code.replace("_", " ")))
    return code


def eintraege_fuer_auswahl(arten: list[dict[str, Any]], aktuell: str | None = None) -> list[tuple[str, str]]:
    """(Text, Kürzel) für eine Auswahlliste: aktive Arten; die aktuelle bleibt wählbar, auch wenn sie inaktiv ist."""
    ergebnis = [(a["bezeichnung"], a["code"]) for a in arten if a["aktiv"] or a["code"] == aktuell]
    if aktuell and aktuell not in {c for _, c in ergebnis}:
        ergebnis.append((aktuell, aktuell))  # unbekannt (z. B. Datenbank vor dem Update)
    return ergebnis


class VertragsartService:
    """Katalog der Vertragsarten lesen und pflegen."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        if self._schema_ok and not erzwingen:
            return
        if not erzwingen and self.schema_aktuell():
            self._schema_ok = True
            return
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(SCHEMA_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA, SCHEMA_STAND)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Vertragsarten") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def liste(self, nur_aktive: bool = False, mit_anzahl: bool = False) -> list[dict[str, Any]]:
        """Vertragsarten in Anzeigereihenfolge; `mit_anzahl`: Zahl der Verträge (alle Versionen) je Art."""
        self.ensure_schema()
        anzahl = ("(SELECT COUNT(*) FROM pacht.vertrag v WHERE v.vertragsart = k.code)::integer"
                  if mit_anzahl else "NULL::integer")
        with self.db.get_cursor() as cur:
            cur.execute(
                f"""
                SELECT k.code, k.bezeichnung, k.sortierung, k.aktiv, {anzahl} AS anzahl_vertraege
                FROM pacht.vertragsart_katalog k
                WHERE %s OR k.aktiv
                ORDER BY k.sortierung, k.bezeichnung, k.code;
                """,
                (not nur_aktive,),
            )
            return [dict(r) for r in cur.fetchall()]

    def bezeichnungen(self) -> dict[str, str]:
        """{Kürzel: Bezeichnung} aller Arten (auch inaktiver) – für die Anzeige."""
        return {a["code"]: a["bezeichnung"] for a in self.liste()}

    def anlegen(self, bezeichnung: str, code: str = "") -> str:
        """Neue Vertragsart (ans Ende); Kürzel aus der Bezeichnung, wenn keins angegeben. Liefert das Kürzel."""
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        code = kuerzel_aus(code or bezeichnung)
        if not code:
            raise ValueError("Aus der Bezeichnung lässt sich kein Kürzel bilden – bitte ein Kürzel angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT code FROM pacht.vertragsart_katalog WHERE code = %s OR lower(bezeichnung) = lower(%s);",
                        (code, bezeichnung))
            if cur.fetchone():
                raise ValueError(f"Die Vertragsart „{bezeichnung}“ ({code}) gibt es schon.")
            cur.execute(
                "INSERT INTO pacht.vertragsart_katalog (code, bezeichnung, sortierung) "
                "SELECT %s, %s, COALESCE(MAX(sortierung), 0) + 10 FROM pacht.vertragsart_katalog;",
                (code, bezeichnung[:100]),
            )
        return code

    def aendern(self, code: str, bezeichnung: str, aktiv: bool) -> None:
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT 1 FROM pacht.vertragsart_katalog WHERE code <> %s AND lower(bezeichnung) = lower(%s);",
                        (code, bezeichnung))
            if cur.fetchone():
                raise ValueError(f"Die Bezeichnung „{bezeichnung}“ gibt es schon.")
            if not aktiv:
                cur.execute("SELECT COUNT(*) AS n FROM pacht.vertragsart_katalog WHERE aktiv AND code <> %s;", (code,))
                if cur.fetchone()["n"] == 0:
                    raise ValueError("Mindestens eine Vertragsart muss aktiv bleiben.")
            cur.execute("UPDATE pacht.vertragsart_katalog SET bezeichnung = %s, aktiv = %s WHERE code = %s "
                        "RETURNING code;", (bezeichnung[:100], bool(aktiv), code))
            if not cur.fetchone():
                raise ValueError(f"Die Vertragsart {code} gibt es nicht mehr.")

    def reihenfolge(self, codes: list[str]) -> None:
        """Anzeigereihenfolge setzen (Kürzel in der gewünschten Reihenfolge)."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            for i, code in enumerate(codes, start=1):
                cur.execute("UPDATE pacht.vertragsart_katalog SET sortierung = %s WHERE code = %s;", (i * 10, code))

    def loeschen(self, code: str) -> None:
        """Löscht eine Vertragsart, die kein Vertrag verwendet; sonst ValueError mit Hinweis auf Deaktivieren."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT COUNT(*) AS n FROM pacht.vertrag WHERE vertragsart = %s;", (code,))
            n = cur.fetchone()["n"]
            if n:
                raise ValueError(f"Die Vertragsart wird von {n} Vertrag/Verträgen verwendet und lässt sich nicht "
                                 "löschen – stattdessen deaktivieren (dann für neue Verträge nicht mehr wählbar).")
            cur.execute("SELECT COUNT(*) AS n FROM pacht.vertragsart_katalog WHERE aktiv AND code <> %s;", (code,))
            if cur.fetchone()["n"] == 0:
                raise ValueError("Mindestens eine Vertragsart muss aktiv bleiben.")
            cur.execute("DELETE FROM pacht.vertragsart_katalog WHERE code = %s;", (code,))

