# -*- coding: utf-8 -*-
"""
Nutzungsarten pflegen (Issue #165).

Der Katalog pacht.nutzungsart_katalog enthält als Standard die Nutzungsarten aus ALKIS: die Vegetationsmerkmale der
Objektart Landwirtschaft (AX_Landwirtschaft, z. B. 1010 Ackerland, 1020 Grünland) und die übrigen
Vegetationsflächen (AX_Wald, AX_Gehoelz, AX_Heide, AX_Moor, AX_Sumpf, AX_UnlandVegetationsloseFlaeche). Eigene
Nutzungsarten lassen sich ergänzen (quelle = 'EIGEN').

- Die bisherigen Kürzel ACKER, GRUENLAND, GARTEN und OBSTBAU werden einmalig den ALKIS-Einträgen 1010/1020/1030/1050
  zugeordnet (Kürzel und Preise bleiben, Bezeichnung aus ALKIS); kein Pachtlos ändert sich.
- ALKIS-Nutzungsarten werden deaktiviert statt gelöscht; eigene lassen sich löschen, solange kein Pachtlos sie nutzt.
- Inaktive Nutzungsarten sind für neue Lose nicht wählbar; bestehende Lose behalten sie.
- vorschlag(): Nutzungsart, die im ALKIS für den größten Teil einer Fläche eingetragen ist (nur vorhandene
  ALKIS-Tabellen werden abgefragt).

Die DDL steht identisch in schema/init/16_nutzungsarten.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).
"""

import hashlib
from typing import Any

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)
from .vertragsarten import kuerzel_aus

#: ALKIS-Standard: (Kürzel, Bezeichnung, Objektart, Vegetationsmerkmal oder None, Standardpreis €/ha, Sortierung)
ALKIS_NUTZUNGSARTEN: list[tuple[str, str, str, int | None, float, int]] = [
    ("ACKER", "Ackerland", "AX_Landwirtschaft", 1010, 380, 10),
    ("STREUOBSTACKER", "Streuobstacker", "AX_Landwirtschaft", 1011, 300, 11),
    ("HOPFEN", "Hopfen", "AX_Landwirtschaft", 1012, 600, 12),
    ("SPARGEL", "Spargel", "AX_Landwirtschaft", 1013, 600, 13),
    ("GRUENLAND", "Grünland", "AX_Landwirtschaft", 1020, 210, 20),
    ("STREUOBSTWIESE", "Streuobstwiese", "AX_Landwirtschaft", 1021, 150, 21),
    ("GARTEN", "Gartenland", "AX_Landwirtschaft", 1030, 500, 30),
    ("BAUMSCHULE", "Baumschule", "AX_Landwirtschaft", 1031, 500, 31),
    ("WEINGARTEN", "Weingarten", "AX_Landwirtschaft", 1040, 600, 40),
    ("OBSTBAU", "Obstplantage", "AX_Landwirtschaft", 1050, 450, 50),
    ("OBSTBAUMPLANTAGE", "Obstbaumplantage", "AX_Landwirtschaft", 1051, 450, 51),
    ("OBSTSTRAUCHPLANTAGE", "Obststrauchplantage", "AX_Landwirtschaft", 1052, 450, 52),
    ("BRACHLAND", "Brachland", "AX_Landwirtschaft", 1200, 80, 60),
    ("WALD", "Wald", "AX_Wald", None, 50, 70),
    ("GEHOELZ", "Gehölz", "AX_Gehoelz", None, 50, 71),
    ("HEIDE", "Heide", "AX_Heide", None, 50, 72),
    ("MOOR", "Moor", "AX_Moor", None, 50, 73),
    ("SUMPF", "Sumpf", "AX_Sumpf", None, 50, 74),
    ("UNLAND", "Unland / vegetationslose Fläche", "AX_UnlandVegetationsloseFlaeche", None, 50, 75),
]

#: ALKIS-Objektart -> Tabelle im Schema public (PostNAS / norBIT alkisimport)
ALKIS_TABELLEN = {
    "AX_Landwirtschaft": "ax_landwirtschaft", "AX_Wald": "ax_wald", "AX_Gehoelz": "ax_gehoelz",
    "AX_Heide": "ax_heide", "AX_Moor": "ax_moor", "AX_Sumpf": "ax_sumpf",
    "AX_UnlandVegetationsloseFlaeche": "ax_unlandvegetationsloseflaeche",
}
QUELLE_ALKIS, QUELLE_EIGEN = "ALKIS", "EIGEN"
OBJEKTART_TITEL = {"AX_Landwirtschaft": "Landwirtschaft", "AX_Wald": "Wald", "AX_Gehoelz": "Gehölz",
                   "AX_Heide": "Heide", "AX_Moor": "Moor", "AX_Sumpf": "Sumpf",
                   "AX_UnlandVegetationsloseFlaeche": "Unland"}


def _seed_sql() -> str:
    werte = ",\n    ".join(
        f"('{c}', '{b}', '{o}', {m if m is not None else 'NULL'}, {p:.2f}, {s})"
        for c, b, o, m, p, s in ALKIS_NUTZUNGSARTEN)
    return werte


SCHEMA_DDL = f"""
ALTER TABLE pacht.nutzungsart_katalog
    ADD COLUMN IF NOT EXISTS ueberlagernd BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS quelle VARCHAR(10) NOT NULL DEFAULT 'EIGEN',
    ADD COLUMN IF NOT EXISTS alkis_objektart VARCHAR(40),
    ADD COLUMN IF NOT EXISTS aktiv BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS sortierung INTEGER NOT NULL DEFAULT 100;

ALTER TABLE pacht.nutzungsart_katalog DROP CONSTRAINT IF EXISTS nutzungsart_katalog_quelle_check;
ALTER TABLE pacht.nutzungsart_katalog
    ADD CONSTRAINT nutzungsart_katalog_quelle_check CHECK (quelle IN ('ALKIS', 'EIGEN'));

COMMENT ON COLUMN pacht.nutzungsart_katalog.quelle IS
    'ALKIS: Standard aus der ALKIS-Nutzung (Issue #165, nur deaktivierbar); EIGEN: selbst angelegt';

-- ALKIS-Standard: neue Einträge anlegen; vorhandene Kürzel (ACKER, GRUENLAND, GARTEN, OBSTBAU) einmalig zuordnen
WITH alkis (code, bezeichnung, objektart, merkmal, preis, sortierung) AS (VALUES
    {_seed_sql()}
)
INSERT INTO pacht.nutzungsart_katalog (code, bezeichnung, alkis_veg_merkmal, standard_preis_ha, quelle,
                                        alkis_objektart, sortierung)
SELECT code, bezeichnung, merkmal, preis, 'ALKIS', objektart, sortierung FROM alkis
ON CONFLICT (code) DO UPDATE
SET quelle = 'ALKIS', alkis_objektart = EXCLUDED.alkis_objektart, alkis_veg_merkmal = EXCLUDED.alkis_veg_merkmal,
    bezeichnung = EXCLUDED.bezeichnung, sortierung = EXCLUDED.sortierung
WHERE pacht.nutzungsart_katalog.alkis_objektart IS NULL;

UPDATE pacht.nutzungsart_katalog SET sortierung = 200
WHERE quelle = 'EIGEN' AND sortierung = 100;

CREATE UNIQUE INDEX IF NOT EXISTS uq_nutzungsart_alkis
    ON pacht.nutzungsart_katalog (alkis_objektart, COALESCE(alkis_veg_merkmal, -1)) WHERE quelle = 'ALKIS';
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.nutzungsarten"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]


class NutzungsartService:
    """Katalog der Nutzungsarten lesen und pflegen; Vorschlag aus der ALKIS-Nutzung."""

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
                raise DatenbankUpdateErforderlich("Nutzungsarten") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def liste(self, nur_aktive: bool = False, mit_anzahl: bool = False,
              auch: str | None = None) -> list[dict[str, Any]]:
        """Nutzungsarten in Anzeigereihenfolge; `auch`: dieses Kürzel auch dann, wenn es inaktiv ist."""
        self.ensure_schema()
        anzahl = ("(SELECT COUNT(*) FROM pacht.pacht_flaeche pf WHERE pf.nutzungsart_code = k.code)::integer"
                  if mit_anzahl else "NULL::integer")
        with self.db.get_cursor() as cur:
            cur.execute(
                f"""
                SELECT k.code, k.bezeichnung, k.alkis_veg_merkmal, k.standard_preis_ha, k.beschreibung,
                       k.ueberlagernd, k.quelle, k.alkis_objektart, k.aktiv, k.sortierung, {anzahl} AS anzahl_lose
                FROM pacht.nutzungsart_katalog k
                WHERE NOT %s OR k.aktiv OR k.code = %s
                ORDER BY k.sortierung, k.bezeichnung, k.code;
                """,
                (nur_aktive, auch or ""),
            )
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def herkunft(n: dict[str, Any]) -> str:
        """„ALKIS: Landwirtschaft 1010“, „ALKIS: Wald“ bzw. „eigene“."""
        if n.get("quelle") != QUELLE_ALKIS:
            return "eigene"
        art = OBJEKTART_TITEL.get(n.get("alkis_objektart") or "", n.get("alkis_objektart") or "")
        return f"ALKIS: {art}" + (f" {n['alkis_veg_merkmal']}" if n.get("alkis_veg_merkmal") else "")

    def anlegen(self, bezeichnung: str, standard_preis_ha: float = 0.0, ueberlagernd: bool = False,
                beschreibung: str = "", code: str = "") -> str:
        """Eigene Nutzungsart; Kürzel aus der Bezeichnung, wenn keins angegeben. Liefert das Kürzel."""
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        code = kuerzel_aus(code or bezeichnung)[:30]
        if not code:
            raise ValueError("Aus der Bezeichnung lässt sich kein Kürzel bilden – bitte ein Kürzel angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT 1 FROM pacht.nutzungsart_katalog WHERE code = %s OR lower(bezeichnung) = lower(%s);",
                        (code, bezeichnung))
            if cur.fetchone():
                raise ValueError(f"Die Nutzungsart „{bezeichnung}“ ({code}) gibt es schon.")
            cur.execute(
                "INSERT INTO pacht.nutzungsart_katalog (code, bezeichnung, standard_preis_ha, beschreibung, ueberlagernd, "
                "quelle, sortierung) SELECT %s, %s, %s, NULLIF(%s, ''), %s, 'EIGEN', "
                "GREATEST(200, COALESCE(MAX(sortierung), 0) + 1) FROM pacht.nutzungsart_katalog;",
                (code, bezeichnung[:100], float(standard_preis_ha or 0), (beschreibung or "").strip(), bool(ueberlagernd)))
        if ueberlagernd:
            self._ueberlagernd_abgleichen(code)
        return code

    def aendern(self, code: str, bezeichnung: str, standard_preis_ha: float, ueberlagernd: bool, aktiv: bool,
                beschreibung: str = "") -> None:
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT ueberlagernd FROM pacht.nutzungsart_katalog WHERE code = %s FOR UPDATE;", (code,))
            alt = cur.fetchone()
            if not alt:
                raise ValueError(f"Die Nutzungsart {code} gibt es nicht mehr.")
            cur.execute("SELECT 1 FROM pacht.nutzungsart_katalog WHERE code <> %s AND lower(bezeichnung) = lower(%s);",
                        (code, bezeichnung))
            if cur.fetchone():
                raise ValueError(f"Die Bezeichnung „{bezeichnung}“ gibt es schon.")
            if not aktiv:
                cur.execute("SELECT COUNT(*) AS n FROM pacht.nutzungsart_katalog WHERE aktiv AND code <> %s;", (code,))
                if cur.fetchone()["n"] == 0:
                    raise ValueError("Mindestens eine Nutzungsart muss aktiv bleiben.")
            cur.execute(
                "UPDATE pacht.nutzungsart_katalog SET bezeichnung = %s, standard_preis_ha = %s, ueberlagernd = %s, "
                "aktiv = %s, beschreibung = NULLIF(%s, '') WHERE code = %s;",
                (bezeichnung[:100], float(standard_preis_ha or 0), bool(ueberlagernd), bool(aktiv),
                 (beschreibung or "").strip(), code))
        if bool(alt["ueberlagernd"]) != bool(ueberlagernd):
            self._ueberlagernd_abgleichen(code)

    def _ueberlagernd_abgleichen(self, code: str) -> None:
        """Gliederung der Flurstücke mit Losen dieser Art neu abgleichen (überlagernd geändert, Issue #135)."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT to_regprocedure('pacht.fn_gliederung_abgleichen(character)') IS NOT NULL AS da;")
            if not cur.fetchone()["da"]:
                return
            cur.execute(
                """
                SELECT DISTINCT f.gml_id FROM public.ax_flurstueck f
                JOIN pacht.pacht_flaeche pf ON pf.aktiv AND pf.nutzungsart_code = %s
                    AND ST_Intersects(pf.geom, f.wkb_geometry)
                WHERE f.endet IS NULL;
                """,
                (code,),
            )
            for r in cur.fetchall():
                cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s);", (r["gml_id"],))

    def loeschen(self, code: str) -> None:
        """Eigene Nutzungsart ohne Pachtlose löschen; ALKIS-Nutzungsarten nur deaktivieren."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT quelle FROM pacht.nutzungsart_katalog WHERE code = %s;", (code,))
            r = cur.fetchone()
            if not r:
                return
            if r["quelle"] == QUELLE_ALKIS:
                raise ValueError("Nutzungsarten aus ALKIS lassen sich nicht löschen – stattdessen deaktivieren.")
            cur.execute("SELECT COUNT(*) AS n FROM pacht.pacht_flaeche WHERE nutzungsart_code = %s;", (code,))
            n = cur.fetchone()["n"]
            if n:
                raise ValueError(f"Die Nutzungsart wird von {n} Pachtlos/-losen verwendet und lässt sich nicht löschen – "
                                 "stattdessen deaktivieren.")
            cur.execute("DELETE FROM pacht.nutzungsart_katalog WHERE code = %s;", (code,))

    # ------------------------------------------------------------------
    # Vorschlag aus ALKIS
    # ------------------------------------------------------------------
    def vorschlag(self, wkt: str | None = None, gml_ids: list[str] | None = None) -> str | None:
        """
        Kürzel der aktiven Nutzungsart, die im ALKIS den größten Teil der Fläche (WKT, EPSG:25832) bzw. der
        Flurstücke einnimmt – oder None (keine ALKIS-Nutzung gefunden bzw. Nutzungsart inaktiv).
        """
        if not wkt and not gml_ids:
            return None
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            if wkt:
                cur.execute("SELECT ST_GeomFromText(%s, 25832) AS g;", (wkt,))
            else:
                cur.execute("SELECT ST_Union(wkb_geometry) AS g FROM public.ax_flurstueck "
                            "WHERE gml_id = ANY(%s) AND endet IS NULL;", (list(gml_ids),))
            flaeche = cur.fetchone()["g"]
            if flaeche is None:
                return None
            teile = []
            for objektart, tabelle in ALKIS_TABELLEN.items():
                cur.execute("SELECT to_regclass(%s) IS NOT NULL AS da;", (f"public.{tabelle}",))
                if not cur.fetchone()["da"]:
                    continue
                merkmal = "t.vegetationsmerkmal" if objektart == "AX_Landwirtschaft" else "NULL::integer"
                cur.execute(
                    f"""
                    SELECT {merkmal} AS merkmal,
                           SUM(ST_Area(ST_Intersection(t.wkb_geometry, %s::geometry))) AS m2
                    FROM public.{tabelle} t
                    WHERE t.endet IS NULL AND ST_Intersects(t.wkb_geometry, %s::geometry)
                    GROUP BY 1;
                    """,
                    (flaeche, flaeche),
                )
                teile += [(objektart, r["merkmal"], float(r["m2"] or 0)) for r in cur.fetchall()]
            for objektart, merkmal, m2 in sorted(teile, key=lambda x: -x[2]):
                if m2 < 1:
                    break
                cur.execute(
                    "SELECT code FROM pacht.nutzungsart_katalog WHERE quelle = 'ALKIS' AND aktiv "
                    "AND alkis_objektart = %s AND COALESCE(alkis_veg_merkmal, -1) = COALESCE(%s, -1);",
                    (objektart, merkmal),
                )
                r = cur.fetchone()
                if r:
                    return r["code"]
        return None
