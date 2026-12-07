# -*- coding: utf-8 -*-
"""
Protokoll von Geometrieänderungen an Pachtflächen (Issue #59, Teil B).

Ein Trigger schreibt jede Änderung der Geometrie einer Pachtfläche in das Revisions-Log
(pacht.fortfuehrung_historie, Ereignis TEILFLAECHE_ZUSCHNITT) – mit alter Geometrie, alter und neuer
Fläche, Bearbeiter und Grund. Das gilt für Änderungen im Plugin ebenso wie für Änderungen direkt
mit den QGIS-Werkzeugen. Bearbeiter und Grund übergibt das Plugin über die Sitzungsvariablen
pacht.bearbeiter / pacht.aenderungsgrund; ohne sie gelten der Datenbankbenutzer und ein Standardtext.

Die DDL steht identisch in schema/init/10_flaechen_protokoll.sql (Test) und wird in bestehenden
Datenbanken nur eingespielt, wenn die Versionsmarke fehlt (Issue #49).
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

SCHEMA_DDL = """
ALTER TABLE pacht.fortfuehrung_historie
    ADD COLUMN IF NOT EXISTS alt_geom geometry(MultiPolygon, 25832),
    ADD COLUMN IF NOT EXISTS alt_flaeche_m2 NUMERIC(12, 2),
    ADD COLUMN IF NOT EXISTS neu_flaeche_m2 NUMERIC(12, 2);

COMMENT ON COLUMN pacht.fortfuehrung_historie.alt_geom IS
    'Geometrie der Pachtfläche vor einer Bearbeitung (Ereignis TEILFLAECHE_ZUSCHNITT)';

CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_geometrie_protokoll()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_alt NUMERIC(12, 2) := ROUND(ST_Area(OLD.geom)::numeric, 2);
    v_neu NUMERIC(12, 2) := ROUND(ST_Area(NEW.geom)::numeric, 2);
BEGIN
    IF ST_Equals(OLD.geom, NEW.geom) THEN
        RETURN NULL;
    END IF;
    INSERT INTO pacht.fortfuehrung_historie (
        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
        differenz_flaeche_m2, bearbeiter, bemerkung, alt_geom, alt_flaeche_m2, neu_flaeche_m2
    ) VALUES (
        NEW.vertrag_id, NEW.id, 'TEILFLAECHE_ZUSCHNITT',
        'Fläche vorher: ' || v_alt || ' m²', 'Fläche nachher: ' || v_neu || ' m²',
        v_neu - v_alt,
        COALESCE(NULLIF(current_setting('pacht.bearbeiter', true), ''), session_user),
        COALESCE(NULLIF(current_setting('pacht.aenderungsgrund', true), ''), 'Geometrie der Pachtfläche geändert'),
        OLD.geom, v_alt, v_neu
    );
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_geometrie_protokoll ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_geometrie_protokoll
AFTER UPDATE OF geom ON pacht.pacht_flaeche
FOR EACH ROW
WHEN (OLD.geom IS DISTINCT FROM NEW.geom)
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_geometrie_protokoll();
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.flaechen_protokoll"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

#: Ereignisart im Revisions-Log
EREIGNIS = "TEILFLAECHE_ZUSCHNITT"


class FlaechenProtokollService:
    """Geometrie einer Pachtfläche ändern; der Trigger protokolliert die Änderung."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        """Spielt Trigger und Spalten ein, wenn die Versionsmarke fehlt (sonst keine DDL)."""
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
                raise DatenbankUpdateErforderlich("Protokoll der Flächenbearbeitung") from exc
            raise
        self._schema_ok = True

    def flaeche_fuer_bearbeitung(self, pacht_flaeche_id: int) -> dict[str, Any]:
        """
        Pachtfläche mit Geometrie (WKT) und den aktuellen ALKIS-Flurstücken, denen sie zugeordnet ist
        (Vereinigung als WKT, gml_ids) – Grundlage für Nachjustieren bzw. neuen Zuschnitt.
        """
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT pf.id, pf.vertrag_id, pf.los_bezeichnung, ST_AsText(pf.geom) AS wkt,
                       ROUND(ST_Area(pf.geom)::numeric, 2) AS flaeche_m2,
                       ARRAY(SELECT DISTINCT TRIM(r.alkis_gml_id) FROM pacht.pacht_flurstueck_ref r
                             JOIN public.ax_flurstueck f ON f.gml_id = r.alkis_gml_id AND f.endet IS NULL
                             WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
                             ORDER BY 1) AS gml_ids,
                       (SELECT ST_AsText(ST_Union(f.wkb_geometry)) FROM pacht.pacht_flurstueck_ref r
                        JOIN public.ax_flurstueck f ON f.gml_id = r.alkis_gml_id AND f.endet IS NULL
                        WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV') AS flurstuecke_wkt
                FROM pacht.pacht_flaeche pf
                WHERE pf.id = %s;
                """,
                (pacht_flaeche_id,),
            )
            row = cur.fetchone()
        if not row:
            raise ValueError(f"Pachtfläche {pacht_flaeche_id} nicht gefunden.")
        return dict(row)

    def list_bearbeitungen(self, pacht_flaeche_id: int) -> list[dict[str, Any]]:
        """Protokollierte Bearbeitungen eines Pachtloses, neueste zuerst (Issue #72)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT id, ausgefuehrt_am, bearbeiter, alt_flaeche_m2, neu_flaeche_m2, differenz_flaeche_m2, bemerkung
                FROM pacht.fortfuehrung_historie
                WHERE pacht_flaeche_id = %s AND ereignis_typ = %s
                ORDER BY ausgefuehrt_am DESC, id DESC;
                """,
                (pacht_flaeche_id, EREIGNIS),
            )
            return [dict(r) for r in cur.fetchall()]

    def geometrie_aendern(self, pacht_flaeche_id: int, wkt: str, grund: str = "", bearbeiter: str = "") -> dict:
        """
        Setzt die neue Geometrie. Der Trigger protokolliert die Änderung mit Bearbeiter und Grund;
        Fläche und berechneter Pachtzins des Loses werden wie bisher neu berechnet.
        """
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true);",
                        (bearbeiter or "", grund or ""))
            cur.execute(
                """
                UPDATE pacht.pacht_flaeche
                SET geom = ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_GeomFromText(%s, 25832)), 3))
                WHERE id = %s
                RETURNING ROUND(ST_Area(geom)::numeric, 2) AS neu_m2;
                """,
                (wkt, pacht_flaeche_id),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Pachtfläche {pacht_flaeche_id} nicht gefunden.")
            if float(row["neu_m2"]) < 0.5:
                raise ValueError("Die neue Fläche ist leer oder kleiner als 0,5 m².")
            return dict(row)
