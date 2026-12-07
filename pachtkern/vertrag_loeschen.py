# -*- coding: utf-8 -*-
"""
Pachtverträge löschen – nur, wenn nichts Wesentliches mehr daran hängt:

- **keine Pachtflächen**, auch keine beendeten Lose (sie müssen vorher endgültig gelöscht oder einem anderen
  Vertrag zugeordnet werden),
- **keine Dokumente**, auch keine älteren Versionen,
- **kein Nachtrag**, der auf den Vertrag als Vorgänger verweist.

Mit dem Vertrag entfallen seine Aufgaben (und Einträge in Aufgabenlisten), die Historie, der Entwurf des
Vertragstexts und das Kopie-Kennzeichen; der Dialog nennt sie vorher. Jede Löschung steht mit Grund, Bearbeiter
und den Vertragsdaten im Löschprotokoll pacht.vertrag_loeschung – es überdauert den Vertrag.

Die DDL steht identisch in schema/init/20_vertrag_loeschen.sql (Test) und wird in bestehenden Datenbanken nur
eingespielt, wenn die Versionsmarke fehlt (Issue #49).
"""

import hashlib
from typing import Any

from psycopg2.extras import Json

from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen

SCHEMA_DDL = """
-- Löschprotokoll: gelöschte Pachtverträge mit Grund und den Vertragsdaten zum Zeitpunkt der Löschung
CREATE TABLE IF NOT EXISTS pacht.vertrag_loeschung (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL,                  -- ehemalige ID (kein Fremdschlüssel)
    vertragsnummer      VARCHAR(100) NOT NULL,
    paechter            VARCHAR(255),
    grund               TEXT NOT NULL,
    daten               JSONB,                             -- Vertragsdaten und was mit ihm entfallen ist
    geloescht_am        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    geloescht_von       VARCHAR(100)
);

COMMENT ON TABLE pacht.vertrag_loeschung IS
'Gelöschte Pachtverträge (nur ohne Pachtflächen und Dokumente löschbar) mit Grund, Bearbeiter und Vertragsdaten.';
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.vertrag_loeschen"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

#: Was mit dem Vertrag entfällt: Schlüssel -> (Tabelle, Bedingung, Text)
MIT_GELOESCHT = {
    "aufgaben": ("pacht.aufgabe", "vertrag_id = %s", "Aufgabe(n) am Vertrag"),
    "listeneintraege": ("pacht.aufgabe_objekt", "vertrag_id = %s", "Eintrag/Einträge in Aufgabenlisten"),
    "historie": ("pacht.fortfuehrung_historie", "vertrag_id = %s", "Eintrag/Einträge der Historie"),
    "vertragstext": ("pacht.vertragstext_entwurf", "vertrag_id = %s", "Entwurf des Vertragstexts"),
}


def _tabelle_da(cur, tabelle: str) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS da;", (tabelle,))
    return cur.fetchone()["da"]


class VertragLoeschenService:
    def __init__(self, db):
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
                raise DatenbankUpdateErforderlich("Verträge löschen") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def pruefen(self, vertrag_ids: list[int]) -> list[dict[str, Any]]:
        """
        Je Vertrag: vertragsnummer, paechter, status, lose_aktiv, lose_beendet, dokumente, nachtraege,
        `hindernisse` (Texte; leer = löschbar) und `mit` ({Schlüssel: Anzahl} dessen, was mit ihm entfällt).
        """
        ergebnis = []
        with self.db.get_cursor() as cur:
            vorhanden = {k: _tabelle_da(cur, t) for k, (t, _b, _x) in MIT_GELOESCHT.items()}
            for vid in dict.fromkeys(int(i) for i in vertrag_ids):
                cur.execute(
                    """
                    SELECT v.id, v.vertragsnummer, v.status,
                           p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter,
                           (SELECT COUNT(*) FROM pacht.pacht_flaeche f WHERE f.vertrag_id = v.id AND f.aktiv) AS lose_aktiv,
                           (SELECT COUNT(*) FROM pacht.pacht_flaeche f WHERE f.vertrag_id = v.id AND NOT f.aktiv)
                               AS lose_beendet,
                           (SELECT COUNT(*) FROM pacht.dokument d WHERE d.vertrag_id = v.id) AS dokumente,
                           (SELECT STRING_AGG(n.vertragsnummer, ', ' ORDER BY n.vertragsnummer) FROM pacht.vertrag n
                            WHERE n.vorgänger_vertrag_id = v.id) AS nachtraege
                    FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id
                    WHERE v.id = %s;
                    """, (vid,))
                r = cur.fetchone()
                if not r:
                    continue
                r = dict(r)
                hindernisse = []
                if r["lose_aktiv"] or r["lose_beendet"]:
                    teile = [f"{r['lose_aktiv']} aktive(s)" if r["lose_aktiv"] else "",
                             f"{r['lose_beendet']} beendete(s)" if r["lose_beendet"] else ""]
                    hindernisse.append(f"{' und '.join(t for t in teile if t)} Pachtlos(e)")
                if r["dokumente"]:
                    hindernisse.append(f"{r['dokumente']} Dokument(e)")
                if r["nachtraege"]:
                    hindernisse.append(f"Vorgänger des Nachtrags {r['nachtraege']}")
                r["hindernisse"] = hindernisse
                mit = {}
                for k, (tabelle, bedingung, _text) in MIT_GELOESCHT.items():
                    if vorhanden[k]:
                        cur.execute(f"SELECT COUNT(*) AS n FROM {tabelle} WHERE {bedingung};", (vid,))
                        n = int(cur.fetchone()["n"])
                        if n:
                            mit[k] = n
                r["mit"] = mit
                ergebnis.append(r)
        return ergebnis

    @staticmethod
    def mit_text(mit: dict[str, int]) -> str:
        return ", ".join(f"{n} {MIT_GELOESCHT[k][2]}" for k, n in mit.items())

    def loeschen(self, vertrag_ids: list[int], grund: str, bearbeiter: str = "") -> list[str]:
        """
        Löschbare Verträge löschen und protokollieren – in einer Transaktion. Hat einer der Verträge ein Hindernis,
        wird nichts gelöscht (ValueError mit den Gründen). Liefert die gelöschten Vertragsnummern.
        """
        grund = (grund or "").strip()
        if not grund:
            raise ValueError("Bitte einen Grund angeben.")
        self.ensure_schema()
        pruefung = self.pruefen(vertrag_ids)
        gesperrt = [f"{p['vertragsnummer']}: {', '.join(p['hindernisse'])}" for p in pruefung if p["hindernisse"]]
        if gesperrt:
            raise ValueError("Nicht löschbar – " + "; ".join(gesperrt))
        if not pruefung:
            return []
        with self.db.get_cursor(commit=True) as cur:
            # Begründung und Bearbeiter für die Vorgänge (core/vorgang.py: „Vertrag gelöscht“)
            cur.execute("SELECT set_config('pacht.aenderungsgrund', %s, true);", (grund,))
            if bearbeiter:
                cur.execute("SELECT set_config('pacht.bearbeiter', %s, true);", (bearbeiter,))
            for p in pruefung:
                # unter Sperre erneut prüfen: in der Zwischenzeit könnte eine Fläche oder ein Dokument dazugekommen sein
                cur.execute("SELECT * FROM pacht.vertrag WHERE id = %s FOR UPDATE;", (p["id"],))
                v = cur.fetchone()
                if not v:
                    continue
                cur.execute("SELECT (SELECT COUNT(*) FROM pacht.pacht_flaeche WHERE vertrag_id = %s) "
                            "+ (SELECT COUNT(*) FROM pacht.dokument WHERE vertrag_id = %s) AS n;", (p["id"], p["id"]))
                if cur.fetchone()["n"]:
                    raise ValueError(f"{p['vertragsnummer']}: inzwischen sind Pachtflächen oder Dokumente zugeordnet.")
                daten = {k: (str(w) if w is not None and not isinstance(w, (int, float, str, bool)) else w)
                         for k, w in dict(v).items()}
                daten["mit_geloescht"] = p["mit"]
                cur.execute("INSERT INTO pacht.vertrag_loeschung (vertrag_id, vertragsnummer, paechter, grund, daten, "
                            "geloescht_von) VALUES (%s, %s, %s, %s, %s, COALESCE(NULLIF(%s, ''), session_user));",
                            (p["id"], p["vertragsnummer"], p["paechter"], grund, Json(daten), bearbeiter or ""))
                cur.execute("DELETE FROM pacht.vertrag WHERE id = %s;", (p["id"],))
        return [p["vertragsnummer"] for p in pruefung]

    def protokoll(self, anzahl: int = 200) -> list[dict[str, Any]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.vertrag_loeschung ORDER BY geloescht_am DESC, id DESC LIMIT %s;", (anzahl,))
            return [dict(r) for r in cur.fetchall()]
