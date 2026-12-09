# -*- coding: utf-8 -*-
"""
Flurstücksgliederung (Issue #90, Teil 1: Datenmodell und Übernahme des Bestands).

Ein geteiltes Flurstück besteht aus dauerhaften Teilflächen (pacht.teilflaeche), die es lückenlos und
überlappungsfrei überdecken. Eine Teilfläche ist einem Pachtlos zugeordnet (verpachtet) oder nicht
(unverpachtet, z. B. Weg, Graben oder vorerst frei); ihre Kanten bleiben für weitere Schnitte erhalten.

- Die Datenbank hält die Gliederung konsistent: Nach jeder Änderung an einer Pachtfläche (Anlegen,
  Geometrie, Beenden/Aktivieren, Löschen – auch mit den QGIS-Werkzeugen) gleicht ein Trigger die
  betroffenen Flurstücke ab (pacht.fn_gliederung_abgleichen):
  verpachtete Teilfläche = aktives Pachtlos ∩ Flurstück; die übrigen Teilflächen werden auf den Rest
  zugeschnitten; eine neu entstandene Lücke wird eine unverpachtete Teilfläche „TF n“.
- Eine Gliederung entsteht, sobald ein aktives Pachtlos ein Flurstück nur teilweise überdeckt; bleibt nur
  eine Teilfläche übrig, wird sie aufgelöst (Flurstück ungeteilt).
- Beenden oder Löschen eines Pachtloses hinterlässt eine unverpachtete Teilfläche; die Gliederung bleibt.
- Mit set_config('pacht.gliederung', 'aus', true) lässt sich der Abgleich in einer Transaktion abschalten
  (z. B. beim Wiederherstellen einer Sicherung, die die Gliederung selbst enthält).
- Beim Update übernimmt pacht.fn_gliederung_uebernehmen() vorhandene Teil-Pachtflächen.

Teil 2 (Assistent): GliederungService.schneiden() zerlegt eine Ausgangsfläche (ganzes ungeteiltes Flurstück
oder eine Teilfläche) in die gezeichneten Teile und ordnet jedes zu; ein verpachtetes Los der Ausgangsfläche
wird dabei verkleinert (Revisions-Log über den Geometrie-Trigger, #59).

Teil 3 (Übersicht): Teilflächen umbenennen, unverpachtete einem Vertrag zuordnen und benachbarte zusammenlegen
(Dialog „Gliederung des Flurstücks“); der Lageplan zeigt die Gliederung der Vertragsflurstücke.

Flurstück aufteilen (Issue #135): GliederungService.aufteilen() zerlegt ein ganzes Flurstück in Teile und ordnet
jedes Teil genau einem Los zu – einem vorhandenen (das Los *wird* dieses Teil), einem neuen oder keinem
(unverpachtet). Lose, die dabei leer ausgehen, werden je Einstellung beendet oder gelöscht. Nutzungsarten mit dem
Kennzeichen „überlagernd“ (z. B. Jagd) dürfen andere Lose überdecken: ihre Lose nehmen an Gliederung, Aufteilung
und Doppelverpachtungs-Warnung nicht teil.

Die DDL steht identisch in schema/init/13_flurstuecksgliederung.sql (Test) und wird in bestehenden Datenbanken
nur eingespielt, wenn die Versionsmarke fehlt (Issue #49).
"""

from datetime import date
import hashlib
from typing import Any

from .db import (
    mit_quelle,
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)

SCHEMA_DDL = """
-- Überlagernde Nutzungsart (Issue #135), z. B. Jagd: Lose dieser Art dürfen andere Lose überdecken und nehmen an
-- Gliederung, Aufteilung und Doppelverpachtungs-Warnung nicht teil
ALTER TABLE pacht.nutzungsart_katalog
    ADD COLUMN IF NOT EXISTS ueberlagernd BOOLEAN NOT NULL DEFAULT FALSE;

CREATE OR REPLACE FUNCTION pacht.fn_nutzungsart_ueberlagernd(p_code VARCHAR)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
AS $$
    SELECT COALESCE((SELECT ueberlagernd FROM pacht.nutzungsart_katalog WHERE code = p_code), FALSE);
$$;

CREATE TABLE IF NOT EXISTS pacht.teilflaeche (
    id                  SERIAL PRIMARY KEY,
    alkis_gml_id        CHARACTER(16) NOT NULL,
    bezeichnung         VARCHAR(100) NOT NULL,             -- automatisch „TF 1“, „TF 2“ …, änderbar
    bemerkung           TEXT,
    pacht_flaeche_id    INTEGER REFERENCES pacht.pacht_flaeche(id) ON DELETE SET NULL,  -- NULL: unverpachtet
    eltern_id           INTEGER REFERENCES pacht.teilflaeche(id) ON DELETE SET NULL,    -- Herkunft
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,     -- FALSE: ersetzt bzw. Gliederung aufgelöst
    flaeche_m2          NUMERIC(12, 2) NOT NULL DEFAULT 0,
    geom                geometry(MultiPolygon, 25832) NOT NULL,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_teilflaeche_geom ON pacht.teilflaeche USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_teilflaeche_gml ON pacht.teilflaeche (alkis_gml_id) WHERE aktiv;
CREATE INDEX IF NOT EXISTS idx_teilflaeche_los ON pacht.teilflaeche (pacht_flaeche_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_teilflaeche_los_je_flurstueck
    ON pacht.teilflaeche (alkis_gml_id, pacht_flaeche_id) WHERE aktiv AND pacht_flaeche_id IS NOT NULL;

COMMENT ON TABLE pacht.teilflaeche IS
'Flurstücksgliederung (Issue #90): dauerhafte Teilflächen eines Flurstücks, verpachtet (Pachtlos) oder unverpachtet.';

-- Geometrie normalisieren, Fläche berechnen
CREATE OR REPLACE FUNCTION pacht.trg_fn_teilflaeche_before_upsert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.geom := ST_Multi(ST_CollectionExtract(ST_MakeValid(NEW.geom), 3));
    NEW.flaeche_m2 := ROUND(ST_Area(NEW.geom)::numeric, 2);
    NEW.aktualisiert_am := NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_teilflaeche_before_upsert ON pacht.teilflaeche;
CREATE TRIGGER trg_teilflaeche_before_upsert
BEFORE INSERT OR UPDATE ON pacht.teilflaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_teilflaeche_before_upsert();

-- Splitter entfernen: nur Polygone ab p_min_m2 und breiter als 2 × p_breite_m; NULL, wenn nichts bleibt
CREATE OR REPLACE FUNCTION pacht.fn_ohne_splitter(
    p_geom geometry, p_min_m2 double precision DEFAULT 0.5, p_breite_m double precision DEFAULT 0.05)
RETURNS geometry
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT ST_Multi(ST_Collect(d.geom))
    FROM ST_Dump(ST_CollectionExtract(ST_MakeValid(p_geom), 3)) d
    WHERE ST_Area(d.geom) >= p_min_m2
      AND NOT ST_IsEmpty(ST_Buffer(d.geom, -p_breite_m));
$$;

-- Nächste freie Bezeichnung „TF n“ eines Flurstücks (auch ersetzte Teilflächen zählen)
CREATE OR REPLACE FUNCTION pacht.fn_teilflaeche_naechste_bezeichnung(p_gml CHARACTER(16))
RETURNS VARCHAR
LANGUAGE sql
STABLE
AS $$
    SELECT 'TF ' || (COALESCE(MAX(substring(bezeichnung FROM '^TF ([0-9]+)$')::integer), 0) + 1)
    FROM pacht.teilflaeche
    WHERE alkis_gml_id = p_gml;
$$;

-- Gliederung eines Flurstücks mit den aktiven Pachtlosen abgleichen; liefert die Anzahl der Teilflächen
-- (0 = Flurstück ungeteilt bzw. nicht mehr aktuell)
CREATE OR REPLACE FUNCTION pacht.fn_gliederung_abgleichen(p_gml CHARACTER(16))
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_flst    geometry;
    v_flst_m2 double precision;
    v_maske   geometry;
    v_geom    geometry;
    v_id      INTEGER;
    v_anzahl  INTEGER;
    r         RECORD;
BEGIN
    SELECT ST_Multi(ST_CollectionExtract(ST_MakeValid(f.wkb_geometry), 3)) INTO v_flst
    FROM public.ax_flurstueck f
    WHERE f.gml_id = p_gml AND f.endet IS NULL
    LIMIT 1;
    IF v_flst IS NULL THEN
        RETURN 0;  -- untergegangen: Teilflächen bleiben für die Fortführung erhalten
    END IF;
    v_flst_m2 := ST_Area(v_flst);

    -- Gliederung nur, wenn es schon eine gibt oder ein aktives Pachtlos das Flurstück teilweise überdeckt
    IF NOT EXISTS (SELECT 1 FROM pacht.teilflaeche WHERE alkis_gml_id = p_gml AND aktiv)
       AND NOT EXISTS (
           SELECT 1 FROM pacht.pacht_flaeche pf
           WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
             AND ST_Intersects(pf.geom, v_flst)
             AND ST_Area(ST_Intersection(pf.geom, v_flst)) BETWEEN 0.5 AND 0.98 * v_flst_m2) THEN
        RETURN 0;
    END IF;

    -- 0. Verweise auf Pachtlose, die es nicht mehr gibt, lösen: Beim Löschen mehrerer Lose in einer Anweisung
    --    läuft der Abgleich schon für das erste, bevor die Datenbank die übrigen Verweise auf NULL setzt
    UPDATE pacht.teilflaeche t SET pacht_flaeche_id = NULL
    WHERE t.alkis_gml_id = p_gml AND t.pacht_flaeche_id IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM pacht.pacht_flaeche pf WHERE pf.id = t.pacht_flaeche_id);

    -- 1. Verpachtete Teilflächen: aktives Pachtlos ∩ Flurstück (überlagernde Nutzungsarten nehmen nicht teil)
    FOR r IN
        SELECT pf.id, pacht.fn_ohne_splitter(ST_Intersection(pf.geom, v_flst)) AS g
        FROM pacht.pacht_flaeche pf
        WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
          AND ST_Intersects(pf.geom, v_flst)
        ORDER BY pf.id
    LOOP
        SELECT id INTO v_id FROM pacht.teilflaeche
        WHERE alkis_gml_id = p_gml AND aktiv AND pacht_flaeche_id = r.id;
        IF r.g IS NULL THEN
            -- Pachtlos berührt das Flurstück nicht mehr: Teilfläche bleibt unverpachtet
            UPDATE pacht.teilflaeche SET pacht_flaeche_id = NULL WHERE id = v_id;
            CONTINUE;
        END IF;
        IF v_id IS NOT NULL THEN
            UPDATE pacht.teilflaeche SET geom = r.g
            WHERE id = v_id AND NOT ST_OrderingEquals(geom, r.g);
            CONTINUE;
        END IF;
        -- gleiche Fläche schon als unverpachtete Teilfläche vorhanden (Los neu angelegt, z. B. beim
        -- Zusammenführen einer Sicherung oder Neuverpachten): weiterverwenden, Bezeichnung bleibt
        SELECT t.id INTO v_id
        FROM pacht.teilflaeche t
        LEFT JOIN pacht.pacht_flaeche alt ON alt.id = t.pacht_flaeche_id
        WHERE t.alkis_gml_id = p_gml AND t.aktiv AND (alt.id IS NULL OR NOT alt.aktiv)
          AND ST_Area(ST_SymDifference(t.geom, r.g)) < GREATEST(0.5, 0.0001 * ST_Area(r.g))
        ORDER BY t.id LIMIT 1;
        IF v_id IS NOT NULL THEN
            UPDATE pacht.teilflaeche SET pacht_flaeche_id = r.id, geom = r.g WHERE id = v_id;
        ELSE
            INSERT INTO pacht.teilflaeche (alkis_gml_id, bezeichnung, pacht_flaeche_id, eltern_id, geom)
            VALUES (
                p_gml, pacht.fn_teilflaeche_naechste_bezeichnung(p_gml), r.id,
                (SELECT t.id FROM pacht.teilflaeche t
                 WHERE t.alkis_gml_id = p_gml AND t.aktiv AND ST_Intersects(t.geom, r.g)
                 ORDER BY ST_Area(ST_Intersection(t.geom, r.g)) DESC LIMIT 1),
                r.g
            );
        END IF;
    END LOOP;

    -- 2. Übrige Teilflächen (unverpachtet oder Los beendet) auf den nicht verpachteten Rest zuschneiden
    SELECT ST_Union(t.geom) INTO v_maske
    FROM pacht.teilflaeche t
    JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id AND pf.aktiv
        AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
    WHERE t.alkis_gml_id = p_gml AND t.aktiv;

    FOR r IN
        SELECT t.id, t.geom
        FROM pacht.teilflaeche t
        LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id
        WHERE t.alkis_gml_id = p_gml AND t.aktiv
          AND (pf.id IS NULL OR NOT pf.aktiv OR pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code))
        ORDER BY t.id
    LOOP
        v_geom := pacht.fn_ohne_splitter(ST_Intersection(r.geom, v_flst));
        IF v_geom IS NOT NULL AND v_maske IS NOT NULL THEN
            v_geom := pacht.fn_ohne_splitter(ST_Difference(v_geom, v_maske));
        END IF;
        IF v_geom IS NULL THEN
            UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE id = r.id;
        ELSE
            UPDATE pacht.teilflaeche SET geom = v_geom WHERE id = r.id AND NOT ST_OrderingEquals(geom, v_geom);
        END IF;
    END LOOP;

    -- 3. Lücke (z. B. nach Verkleinern eines Pachtloses) wird eine unverpachtete Teilfläche
    SELECT ST_Union(geom) INTO v_geom FROM pacht.teilflaeche WHERE alkis_gml_id = p_gml AND aktiv;
    v_geom := pacht.fn_ohne_splitter(CASE WHEN v_geom IS NULL THEN v_flst ELSE ST_Difference(v_flst, v_geom) END);
    IF v_geom IS NOT NULL THEN
        INSERT INTO pacht.teilflaeche (alkis_gml_id, bezeichnung, geom)
        VALUES (p_gml, pacht.fn_teilflaeche_naechste_bezeichnung(p_gml), v_geom);
    END IF;

    -- 4. Nur noch eine Teilfläche: Flurstück ist ungeteilt, Gliederung auflösen
    SELECT COUNT(*) INTO v_anzahl FROM pacht.teilflaeche WHERE alkis_gml_id = p_gml AND aktiv;
    IF v_anzahl = 1 THEN
        UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE alkis_gml_id = p_gml AND aktiv;
        v_anzahl := 0;
    END IF;
    RETURN v_anzahl;
END;
$$;

-- Nach jeder Änderung an einer Pachtfläche die berührten Flurstücke abgleichen (auch QGIS-Werkzeuge)
CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_gliederung()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_alt geometry;
    v_neu geometry;
    v_gml CHARACTER(16);
BEGIN
    IF COALESCE(current_setting('pacht.gliederung', true), '') = 'aus' THEN
        RETURN NULL;
    END IF;
    IF TG_OP <> 'INSERT' THEN
        v_alt := OLD.geom;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        v_neu := NEW.geom;
    END IF;
    FOR v_gml IN
        SELECT DISTINCT f.gml_id FROM public.ax_flurstueck f
        WHERE f.endet IS NULL
          AND (ST_Intersects(f.wkb_geometry, v_alt) OR ST_Intersects(f.wkb_geometry, v_neu))
    LOOP
        PERFORM pacht.fn_gliederung_abgleichen(v_gml);
    END LOOP;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_gliederung ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_gliederung
AFTER INSERT OR DELETE OR UPDATE OF geom, aktiv ON pacht.pacht_flaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_gliederung();

-- Übernahme des Bestands: alle Flurstücke mit aktiven Pachtlosen abgleichen; liefert die Zahl gegliederter
CREATE OR REPLACE FUNCTION pacht.fn_gliederung_uebernehmen()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_gml    CHARACTER(16);
    v_anzahl INTEGER := 0;
BEGIN
    FOR v_gml IN
        SELECT DISTINCT f.gml_id
        FROM public.ax_flurstueck f
        JOIN pacht.pacht_flaeche pf ON pf.aktiv AND ST_Intersects(pf.geom, f.wkb_geometry)
            AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
        WHERE f.endet IS NULL
    LOOP
        IF pacht.fn_gliederung_abgleichen(v_gml) > 0 THEN
            v_anzahl := v_anzahl + 1;
        END IF;
    END LOOP;
    RETURN v_anzahl;
END;
$$;

-- Prüfung: Summe der Teilflächen, Überlappung und Lücke gegenüber dem Flurstück (in m²)
CREATE OR REPLACE FUNCTION pacht.fn_gliederung_pruefen(p_gml CHARACTER(16))
RETURNS TABLE (anzahl INTEGER, flurstueck_m2 NUMERIC, summe_m2 NUMERIC, ueberlappung_m2 NUMERIC, luecke_m2 NUMERIC)
LANGUAGE sql
STABLE
AS $$
    WITH f AS (
        SELECT ST_MakeValid(wkb_geometry) AS geom FROM public.ax_flurstueck
        WHERE gml_id = p_gml AND endet IS NULL LIMIT 1
    ), t AS (
        SELECT COUNT(*)::integer AS anzahl, SUM(ST_Area(geom)) AS summe, ST_Union(geom) AS vereinigt
        FROM pacht.teilflaeche WHERE alkis_gml_id = p_gml AND aktiv
    )
    SELECT t.anzahl,
           ROUND(ST_Area(f.geom)::numeric, 2),
           ROUND(COALESCE(t.summe, 0)::numeric, 2),
           ROUND((COALESCE(t.summe, 0) - COALESCE(ST_Area(t.vereinigt), 0))::numeric, 2),
           ROUND(ST_Area(CASE WHEN t.vereinigt IS NULL THEN f.geom
                              ELSE ST_Difference(f.geom, t.vereinigt) END)::numeric, 2)
    FROM f, t;
$$;

-- Teilflächen mit Zuordnung (verpachtet: aktives Pachtlos), Flurstück und Anteil
CREATE OR REPLACE VIEW pacht.v_teilflaeche AS
SELECT
    t.id,
    t.alkis_gml_id,
    t.bezeichnung,
    t.bemerkung,
    t.eltern_id,
    t.flaeche_m2,
    ROUND((100.0 * t.flaeche_m2 / NULLIF(ST_Area(f.wkb_geometry), 0))::numeric, 1) AS anteil_prozent,
    CASE WHEN pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
         THEN 'VERPACHTET' ELSE 'UNVERPACHTET' END AS status,
    t.pacht_flaeche_id,
    pf.los_bezeichnung,
    v.id AS vertrag_id,
    v.vertragsnummer,
    pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name,
    f.gemarkungsnummer,
    f.flurnummer,
    f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS flurstueck_nr,
    t.geom
FROM pacht.teilflaeche t
LEFT JOIN public.ax_flurstueck f ON f.gml_id = t.alkis_gml_id AND f.endet IS NULL
LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id
LEFT JOIN pacht.vertrag v ON v.id = pf.vertrag_id
LEFT JOIN pacht.partei pa ON pa.id = v.paechter_id
WHERE t.aktiv;

-- Doppelverpachtungs-Warnung (05_fortfuehrung_engine.sql) ohne überlagernde Nutzungsarten (Issue #135)
CREATE OR REPLACE VIEW pacht.v_doppelverpachtung_warnung AS
SELECT
    ROW_NUMBER() OVER () AS konflikt_id,
    a.id AS flaeche_a_id,
    va.vertragsnummer AS vertrag_a_nr,
    a.los_bezeichnung AS los_a,
    b.id AS flaeche_b_id,
    vb.vertragsnummer AS vertrag_b_nr,
    b.los_bezeichnung AS los_b,
    ROUND(ST_Area(ST_Intersection(a.geom, b.geom))::numeric, 2) AS ueberlappung_m2,
    ST_Multi(ST_CollectionExtract(ST_Intersection(a.geom, b.geom), 3))::geometry(MultiPolygon, 25832) AS geom
FROM pacht.pacht_flaeche a
JOIN pacht.vertrag va ON va.id = a.vertrag_id
JOIN pacht.pacht_flaeche b ON a.id < b.id AND ST_Intersects(a.geom, b.geom)
JOIN pacht.vertrag vb ON vb.id = b.vertrag_id
WHERE a.aktiv = TRUE
  AND b.aktiv = TRUE
  AND va.status = 'AKTIV'
  AND vb.status = 'AKTIV'
  AND NOT pacht.fn_nutzungsart_ueberlagernd(a.nutzungsart_code)
  AND NOT pacht.fn_nutzungsart_ueberlagernd(b.nutzungsart_code)
  AND ST_Area(ST_Intersection(a.geom, b.geom)) > 1.00;

-- Übernahme vorhandener Teil-Pachtflächen (einmalig je Stand der DDL)
SELECT pacht.fn_gliederung_uebernehmen();
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.gliederung"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

VERPACHTET, UNVERPACHTET = "VERPACHTET", "UNVERPACHTET"

#: Zuordnung eines Teils nach dem Schneiden (Teil 2): neues Pachtlos in einem Vertrag, beim bisherigen Los
#: der Ausgangsfläche bleiben oder unverpachtete Teilfläche
NEUES_LOS, BLEIBT, NICHT_VERPACHTET = "neues_los", "bleibt", "unverpachtet"
#: Zuordnung eines Teils beim Aufteilen (Issue #135): vorhandenes Los wird dieses Teil
LOS = "los"
#: Lose, die beim Aufteilen leer ausgehen (Stammdaten-Einstellung)
LEERE_LOSE_BEENDEN, LEERE_LOSE_LOESCHEN = "beenden", "loeschen"
#: Fläche, ab der ein Los nach dem Aufteilen noch auf anderen Flurstücken weiterbesteht
MIN_REST_M2 = 0.5

# Reparatur (Prüfen und Reparieren der Gliederung): Befunde und Aktionen
OHNE_LOS, EINZELN, UNTERGEGANGEN, LUECKE, ABWEICHUNG, FEHLT = (
    "ohne_los", "einzeln", "untergegangen", "luecke", "abweichung", "fehlt")
AUFLOESEN, ABGLEICHEN, NEU_AUFBAUEN = "aufloesen", "abgleichen", "neu_aufbauen"
AKTION_TEXT = {AUFLOESEN: "Gliederung auflösen", ABGLEICHEN: "neu abgleichen", NEU_AUFBAUEN: "neu aufbauen"}
#: Toleranz (m²) für Lücken, Überlappungen und Abweichungen
REPARATUR_TOLERANZ_M2 = 1.0

#: Aufteilen über mehrere aneinandergrenzende Flurstücke: Höchstzahl je Vorgang
MAX_FLURSTUECKE = 30
#: Gebiet = Vereinigung der gewählten aktuellen Flurstücke (Parameter: Liste der gml_id)
_GEBIET = ("f AS (SELECT ST_Union(ST_MakeValid(wkb_geometry)) AS geom FROM public.ax_flurstueck "
           "WHERE gml_id = ANY(%s) AND endet IS NULL)")


def gml_liste(gml) -> list[str]:
    """Ein Flurstück (gml_id) oder mehrere als Liste ohne Doppelte."""
    ids = [gml] if isinstance(gml, str) else [str(g) for g in dict.fromkeys(gml or [])]
    if not ids:
        raise ValueError("Es ist kein Flurstück gewählt.")
    if len(ids) > MAX_FLURSTUECKE:
        raise ValueError(f"Bitte höchstens {MAX_FLURSTUECKE} Flurstücke auf einmal aufteilen ({len(ids)} gewählt).")
    return ids


def flurstuecke_text(nummern: list[str]) -> str:
    """„101“, „101, 102, 103“ bzw. „101, 102, 103 … (12 Flurstücke)“."""
    if len(nummern) <= 5:
        return ", ".join(nummern)
    return ", ".join(nummern[:3]) + f" … ({len(nummern)} Flurstücke)"


class GliederungService:
    """Teilflächen geteilter Flurstücke lesen und prüfen; die Datenbank hält sie per Trigger konsistent."""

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
                raise DatenbankUpdateErforderlich("Flurstücksgliederung") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def teilflaechen(self, gml_id: str) -> list[dict[str, Any]]:
        """Aktive Teilflächen eines Flurstücks (leer: ungeteilt), sortiert nach Bezeichnung „TF n“."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT id, alkis_gml_id, bezeichnung, bemerkung, eltern_id, flaeche_m2, anteil_prozent, status,
                       pacht_flaeche_id, los_bezeichnung, vertrag_id, vertragsnummer, paechter_name,
                       flurstueck_nr, ST_AsText(geom) AS wkt
                FROM pacht.v_teilflaeche
                WHERE alkis_gml_id = %s
                ORDER BY substring(bezeichnung FROM '^TF ([0-9]+)$')::integer NULLS LAST, bezeichnung, id;
                """,
                (gml_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def pruefen(self, gml_id: str) -> dict[str, Any]:
        """Anzahl, Flurstücks- und Summenfläche, Überlappung und Lücke in m²."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.fn_gliederung_pruefen(%s);", (gml_id,))
            row = cur.fetchone()
        return {k: (float(v) if v is not None and k != "anzahl" else v) for k, v in dict(row or {}).items()}

    def abgleichen(self, gml_id: str) -> int:
        """Gliederung eines Flurstücks neu abgleichen (sonst erledigt das der Trigger)."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s) AS n;", (gml_id,))
            return int(cur.fetchone()["n"])

    def uebernehmen(self) -> int:
        """Alle Flurstücke mit aktiven Pachtlosen abgleichen; liefert die Zahl gegliederter Flurstücke."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT pacht.fn_gliederung_uebernehmen() AS n;")
            return int(cur.fetchone()["n"])

    # ------------------------------------------------------------------
    # Schneiden in einer Ausgangsfläche (Teil 2)
    # ------------------------------------------------------------------
    def ausgangsflaechen(self, gml_id: str) -> list[dict[str, Any]]:
        """
        Wählbare Ausgangsflächen: die Teilflächen der Gliederung bzw. – solange ungeteilt – das ganze
        Flurstück (id None). `lose`: aktive Pachtlose der Fläche, die beim Schneiden verkleinert werden.
        """
        teile = self.teilflaechen(gml_id)
        if teile:
            for t in teile:
                t["lose"] = ([{"id": t["pacht_flaeche_id"], "los_bezeichnung": t["los_bezeichnung"],
                               "vertrag_id": t["vertrag_id"], "vertragsnummer": t["vertragsnummer"],
                               "paechter_name": t["paechter_name"]}]
                             if t["status"] == VERPACHTET else [])
            return teile
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT f.gml_id, f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS flurstueck_nr,
                       ROUND(ST_Area(f.wkb_geometry)::numeric, 2) AS flaeche_m2, ST_AsText(f.wkb_geometry) AS wkt
                FROM public.ax_flurstueck f WHERE f.gml_id = %s AND f.endet IS NULL LIMIT 1;
                """,
                (gml_id,),
            )
            f = cur.fetchone()
            if not f:
                return []
            lose = self._lose_in(cur, gml_id)
        return [{"id": None, "alkis_gml_id": gml_id, "bezeichnung": "Ganzes Flurstück", "bemerkung": None,
                 "flaeche_m2": f["flaeche_m2"], "anteil_prozent": 100.0,
                 "status": VERPACHTET if lose else UNVERPACHTET, "pacht_flaeche_id": None,
                 "flurstueck_nr": f["flurstueck_nr"], "wkt": f["wkt"], "lose": lose}]

    @staticmethod
    def _lose_in(cur, gml_id: str, ausgang_id: int | None = None) -> list[dict[str, Any]]:
        """Aktive Pachtlose der Ausgangsfläche (Teilfläche bzw. ganzes Flurstück)."""
        if ausgang_id is not None:
            bedingung, param = "t.id = %s AND t.aktiv AND pf.id = t.pacht_flaeche_id", ausgang_id
            von = "pacht.teilflaeche t, pacht.pacht_flaeche pf"
        else:
            bedingung = "f.gml_id = %s AND f.endet IS NULL AND ST_Intersects(pf.geom, f.wkb_geometry) " \
                        "AND ST_Area(ST_Intersection(pf.geom, f.wkb_geometry)) >= 0.5"
            param, von = gml_id, "public.ax_flurstueck f, pacht.pacht_flaeche pf"
        cur.execute(
            f"""
            SELECT pf.id, pf.los_bezeichnung, v.id AS vertrag_id, v.vertragsnummer,
                   pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name
            FROM {von}
            JOIN pacht.vertrag v ON v.id = pf.vertrag_id
            JOIN pacht.partei pa ON pa.id = v.paechter_id
            WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code) AND {bedingung}
            ORDER BY pf.id;
            """,
            (param,),
        )
        return [dict(r) for r in cur.fetchall()]

    def schneiden_vorschau(self, ausgang: dict[str, Any], teile: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Lose der Ausgangsfläche, die durch die Zuordnung kleiner werden: Fläche vorher/nachher (m²), Vertrag
        mit Jahrespacht bzw. Pauschalpacht. `nachher_m2` 0: das Los würde ganz entfallen.
        """
        weg = [t["wkt"] for t in teile if t["ziel"] != BLEIBT]
        if not ausgang.get("lose") or not weg:
            return []
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                WITH weg AS (SELECT ST_Union(ST_GeomFromText(w, 25832)) AS geom FROM unnest(%s::text[]) w)
                SELECT pf.id, pf.los_bezeichnung, v.id AS vertrag_id, v.vertragsnummer, v.pachtzins_pauschal_eur,
                       ROUND(ST_Area(pf.geom)::numeric, 2) AS vorher_m2,
                       ROUND(COALESCE(ST_Area(pacht.fn_ohne_splitter(ST_Difference(pf.geom, weg.geom))), 0)::numeric, 2)
                           AS nachher_m2
                FROM pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id, weg
                WHERE pf.id = ANY(%s) AND ST_Intersects(pf.geom, weg.geom)
                ORDER BY pf.id;
                """,
                (weg, [lo["id"] for lo in ausgang["lose"]]),
            )
            return [dict(r) for r in cur.fetchall() if float(r["vorher_m2"]) - float(r["nachher_m2"]) >= 0.5]

    def schneiden(self, gml_id: str, ausgang_id: int | None, teile: list[dict[str, Any]], vorlage: dict[str, Any],
                  bearbeiter: str = "", grund: str = "", pacht_neu: dict[int, Any] | None = None) -> dict[str, Any]:
        """
        Zerlegt die Ausgangsfläche in einer Transaktion. Jedes Teil: {"wkt", "ziel", "vertrag_id" (NEUES_LOS),
        "bezeichnung" (Los- bzw. Teilflächenbezeichnung)}. `vorlage`: nutzungsart_code und preis_pro_einheit_eur
        neuer Lose. `pacht_neu`: {vertrag_id: neuer Betrag am Vertrag (None = keine Angabe)}.
        """
        self.ensure_schema()
        if not teile or all(t["ziel"] == BLEIBT for t in teile):
            raise ValueError("Mindestens ein Teil muss einem Vertrag zugeordnet oder als unverpachtet markiert werden.")
        for t in teile:
            if t["ziel"] == NEUES_LOS and not t.get("vertrag_id"):
                raise ValueError("Für ein neues Pachtlos fehlt der Vertrag.")
        bemerkung = (grund or "").strip() or "Teilfläche geschnitten (Flurstücksgliederung)"
        neue_lose, verkleinert = [], []
        with self.db.get_cursor(commit=True) as cur:
            # Teile aus der Karte von Splittern und Linienresten befreien
            teile = [dict(t) for t in teile]
            for t in teile:
                cur.execute("SELECT ST_AsText(pacht.fn_ohne_splitter(ST_GeomFromText(%s, 25832))) AS wkt;", (t["wkt"],))
                t["wkt"] = cur.fetchone()["wkt"]
                if not t["wkt"]:
                    raise ValueError("Ein Teil ist kleiner als 0,5 m² bzw. schmaler als 10 cm – bitte neu zeichnen.")
            weg = [t["wkt"] for t in teile if t["ziel"] != BLEIBT]
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true), "
                        "set_config('pacht.gliederung', 'aus', true);", (bearbeiter or "", bemerkung))
            if ausgang_id is not None:
                cur.execute("SELECT id, pacht_flaeche_id FROM pacht.teilflaeche "
                            "WHERE id = %s AND alkis_gml_id = %s AND aktiv FOR UPDATE;", (ausgang_id, gml_id))
                if not cur.fetchone():
                    raise ValueError("Die Ausgangsfläche gibt es nicht mehr – bitte die Gliederung neu laden.")
            else:
                cur.execute("SELECT 1 FROM pacht.teilflaeche WHERE alkis_gml_id = %s AND aktiv LIMIT 1;", (gml_id,))
                if cur.fetchone():
                    raise ValueError("Das Flurstück ist inzwischen gegliedert – bitte eine Teilfläche als Ausgangsfläche wählen.")
            lose = self._lose_in(cur, gml_id, ausgang_id)
            if any(t["ziel"] == BLEIBT for t in teile) and not lose:
                raise ValueError("Die Ausgangsfläche ist nicht verpachtet – „bleibt beim bisherigen Los“ ist nicht möglich.")

            # Lose der Ausgangsfläche um die neu zugeordneten Teile verkleinern (Trigger protokolliert)
            for lo in lose:
                cur.execute(
                    """
                    WITH weg AS (SELECT ST_Union(ST_GeomFromText(w, 25832)) AS geom FROM unnest(%s::text[]) w),
                    neu AS (
                        SELECT pf.geom AS alt, pacht.fn_ohne_splitter(ST_Difference(pf.geom, weg.geom)) AS g
                        FROM pacht.pacht_flaeche pf, weg WHERE pf.id = %s
                    )
                    SELECT g, ST_Area(alt) - COALESCE(ST_Area(g), 0) AS weniger FROM neu;
                    """,
                    (weg, lo["id"]),
                )
                row = cur.fetchone()
                if row["weniger"] < 0.5:
                    continue
                if row["g"] is None:
                    raise ValueError(f"Das Pachtlos „{lo['los_bezeichnung']}“ würde vollständig entfallen – bitte "
                                     "einen Teil beim bisherigen Los lassen oder das Los beenden.")
                cur.execute("UPDATE pacht.pacht_flaeche SET geom = ST_Multi(%s::geometry) WHERE id = %s;",
                            (row["g"], lo["id"]))
                verkleinert.append(lo["id"])

            for t in teile:
                if t["ziel"] == BLEIBT:
                    continue
                pf_id = None
                if t["ziel"] == NEUES_LOS:
                    cur.execute(
                        "SELECT pacht.fn_create_pacht_flaeche_from_alkis(%s, %s, %s, %s, %s, %s) AS id;",
                        (t["vertrag_id"], (t.get("bezeichnung") or "").strip() or "Pachtlos",
                         vorlage.get("nutzungsart_code") or "ACKER", vorlage.get("preis_pro_einheit_eur") or 0,
                         [gml_id], t["wkt"]),
                    )
                    pf_id = cur.fetchone()["id"]
                    neue_lose.append(pf_id)
                    name = None
                else:
                    name = (t.get("bezeichnung") or "").strip() or None
                cur.execute(
                    """
                    INSERT INTO pacht.teilflaeche (alkis_gml_id, bezeichnung, pacht_flaeche_id, eltern_id, geom)
                    VALUES (%s, COALESCE(%s, pacht.fn_teilflaeche_naechste_bezeichnung(%s)), %s, %s,
                            ST_Multi(ST_GeomFromText(%s, 25832)));
                    """,
                    (gml_id, name, gml_id, pf_id, ausgang_id, t["wkt"]),
                )
            # eine unverpachtete Ausgangsfläche ist jetzt durch ihre Teile ersetzt
            if ausgang_id is not None and not lose:
                cur.execute("UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE id = %s;", (ausgang_id,))

            for vertrag_id, betrag in (pacht_neu or {}).items():
                cur.execute("UPDATE pacht.vertrag SET pachtzins_pauschal_eur = %s WHERE id = %s;", (betrag, vertrag_id))
            cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s) AS n;", (gml_id,))
            anzahl = int(cur.fetchone()["n"])
        return {"neue_lose": neue_lose, "verkleinert": verkleinert, "anzahl": anzahl}

    # ------------------------------------------------------------------
    # Pflege der Gliederung (Teil 3)
    # ------------------------------------------------------------------
    @staticmethod
    def _aktive(cur, ids: list[int]) -> list[dict[str, Any]]:
        cur.execute(
            """
            SELECT t.id, t.alkis_gml_id, t.bezeichnung, t.flaeche_m2,
                   CASE WHEN pf.aktiv THEN pf.id END AS los_id, pf.los_bezeichnung, v.vertragsnummer
            FROM pacht.teilflaeche t
            LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id
            LEFT JOIN pacht.vertrag v ON v.id = pf.vertrag_id
            WHERE t.id = ANY(%s) AND t.aktiv
            ORDER BY t.id FOR UPDATE OF t;
            """,
            (list(ids),),
        )
        zeilen = [dict(r) for r in cur.fetchall()]
        if len(zeilen) != len(set(ids)):
            raise ValueError("Mindestens eine Teilfläche gibt es nicht mehr – bitte die Gliederung neu laden.")
        return zeilen

    def umbenennen(self, teilflaeche_id: int, bezeichnung: str, bemerkung: str | None = None) -> None:
        """Bezeichnung (eindeutig im Flurstück) und Bemerkung einer Teilfläche ändern."""
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            t = self._aktive(cur, [teilflaeche_id])[0]
            cur.execute("SELECT 1 FROM pacht.teilflaeche WHERE alkis_gml_id = %s AND aktiv AND id <> %s "
                        "AND lower(bezeichnung) = lower(%s);", (t["alkis_gml_id"], teilflaeche_id, bezeichnung))
            if cur.fetchone():
                raise ValueError(f"Die Bezeichnung „{bezeichnung}“ gibt es in diesem Flurstück schon.")
            cur.execute("UPDATE pacht.teilflaeche SET bezeichnung = %s, bemerkung = %s WHERE id = %s;",
                        (bezeichnung[:100], (bemerkung or "").strip() or None, teilflaeche_id))

    def zuordnen(self, teilflaeche_id: int, vertrag_id: int, los_bezeichnung: str, vorlage: dict[str, Any]) -> int:
        """Unverpachtete Teilfläche als neues Pachtlos einem Vertrag zuordnen; liefert die ID des Loses."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            t = self._aktive(cur, [teilflaeche_id])[0]
            if t["los_id"]:
                raise ValueError(f"„{t['bezeichnung']}“ ist bereits verpachtet ({t['los_bezeichnung']}, "
                                 f"Vertrag {t['vertragsnummer']}).")
            cur.execute("SELECT set_config('pacht.gliederung', 'aus', true);")
            cur.execute(
                """
                SELECT pacht.fn_create_pacht_flaeche_from_alkis(%s, %s, %s, %s, %s, ST_AsText(geom)) AS id
                FROM pacht.teilflaeche WHERE id = %s;
                """,
                (vertrag_id, (los_bezeichnung or "").strip() or t["bezeichnung"],
                 vorlage.get("nutzungsart_code") or "ACKER", vorlage.get("preis_pro_einheit_eur") or 0,
                 [t["alkis_gml_id"]], teilflaeche_id),
            )
            los_id = cur.fetchone()["id"]
            cur.execute("UPDATE pacht.teilflaeche SET pacht_flaeche_id = %s WHERE id = %s;", (los_id, teilflaeche_id))
            cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s);", (t["alkis_gml_id"],))
        return los_id

    def zusammenlegen_vorschau(self, ids: list[int]) -> dict[str, Any]:
        """
        Prüft das Zusammenlegen: Teilflächen desselben Flurstücks, benachbart, höchstens ein aktives Pachtlos.
        Liefert die bleibende Teilfläche, Fläche gesamt und ggf. das Los, das größer wird (vorher/nachher m²).
        """
        if len(set(ids)) < 2:
            raise ValueError("Bitte mindestens zwei Teilflächen auswählen.")
        with self.db.get_cursor() as cur:
            zeilen = self._aktive(cur, ids)
            if len({z["alkis_gml_id"] for z in zeilen}) != 1:
                raise ValueError("Zusammenlegen geht nur innerhalb eines Flurstücks.")
            lose = {z["los_id"] for z in zeilen if z["los_id"]}
            if len(lose) > 1:
                raise ValueError("Teilflächen verschiedener Pachtlose lassen sich nicht zusammenlegen – "
                                 "bitte vorher ein Los beenden.")
            cur.execute(
                """
                SELECT ST_NumGeometries(pacht.fn_ohne_splitter(ST_Union(ST_Buffer(geom, 0.01)))) AS teile,
                       ROUND(SUM(ST_Area(geom))::numeric, 2) AS flaeche_m2
                FROM pacht.teilflaeche WHERE id = ANY(%s);
                """,
                (list(ids),),
            )
            r = cur.fetchone()
            if r["teile"] != 1:
                raise ValueError("Die Teilflächen grenzen nicht aneinander.")
            bleibt = next((z for z in zeilen if z["los_id"]), None) or zeilen[0]
            ergebnis = {"bleibt": bleibt, "flaeche_m2": float(r["flaeche_m2"]), "los": None}
            if lose:
                cur.execute("SELECT id, los_bezeichnung, flaeche_gis_m2 FROM pacht.pacht_flaeche WHERE id = %s;",
                            (bleibt["los_id"],))
                los = dict(cur.fetchone())
                zuwachs = sum(float(z["flaeche_m2"]) for z in zeilen if not z["los_id"])
                ergebnis["los"] = dict(los, vertragsnummer=bleibt["vertragsnummer"],
                                       vorher_m2=float(los["flaeche_gis_m2"]),
                                       nachher_m2=float(los["flaeche_gis_m2"]) + zuwachs)
        return ergebnis

    @mit_quelle("Gliederung")
    def zusammenlegen(self, ids: list[int], bearbeiter: str = "", grund: str = "") -> int:
        """
        Legt benachbarte Teilflächen zu einer zusammen (bleibend: die verpachtete bzw. die erste). Ist eine davon
        verpachtet, wächst deren Los um die übrigen (Revisions-Log). Liefert die ID der bleibenden Teilfläche.
        """
        self.ensure_schema()
        vorschau = self.zusammenlegen_vorschau(ids)
        bleibt = vorschau["bleibt"]
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true), "
                        "set_config('pacht.gliederung', 'aus', true);",
                        (bearbeiter or "", (grund or "").strip() or "Teilflächen zusammengelegt (Flurstücksgliederung)"))
            self._aktive(cur, ids)  # sperren
            cur.execute(
                "SELECT ST_Multi(pacht.fn_ohne_splitter(ST_Union(geom))) AS g FROM pacht.teilflaeche WHERE id = ANY(%s);",
                (list(ids),),
            )
            vereinigt = cur.fetchone()["g"]
            if vorschau["los"]:
                cur.execute(
                    "UPDATE pacht.pacht_flaeche SET geom = ST_Multi(pacht.fn_ohne_splitter(ST_Union(geom, %s::geometry))) "
                    "WHERE id = %s;", (vereinigt, bleibt["los_id"]))
            cur.execute("UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE id = ANY(%s) AND id <> %s;",
                        (list(ids), bleibt["id"]))
            cur.execute("UPDATE pacht.teilflaeche SET geom = %s::geometry WHERE id = %s;", (vereinigt, bleibt["id"]))
            cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s);", (bleibt["alkis_gml_id"],))
        return bleibt["id"]

    # ------------------------------------------------------------------
    # Flurstück aufteilen (Issue #135)
    # ------------------------------------------------------------------
    def nutzungsarten(self) -> list[dict[str, Any]]:
        """Nutzungsarten mit dem Kennzeichen „überlagernd“ (z. B. Jagd darf andere Lose überdecken)."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT code, bezeichnung, ueberlagernd FROM pacht.nutzungsart_katalog ORDER BY code;")
            return [dict(r) for r in cur.fetchall()]

    def set_ueberlagernd(self, code: str, ueberlagernd: bool) -> None:
        """Kennzeichen setzen; die Gliederung der berührten Flurstücke wird danach neu abgeglichen."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.nutzungsart_katalog SET ueberlagernd = %s WHERE code = %s AND ueberlagernd <> %s "
                        "RETURNING code;", (bool(ueberlagernd), code, bool(ueberlagernd)))
            if not cur.fetchone():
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

    def doppelverpachtungen(self) -> list[dict[str, Any]]:
        """Flurstücke, auf denen sich aktive Lose verschiedener Verträge überlappen (Aufgaben-Tab): gml_id,
        Flurstück, doppelt verpachtete Fläche in m², Vertragsnummern – ohne überlagernde Nutzungsarten."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT f.gml_id, f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS flurstueck_nr,
                       f.flurnummer, f.gemarkungsnummer,
                       ROUND(ST_Area(ST_Union(ST_Intersection(k.geom, f.wkb_geometry)))::numeric, 2) AS doppelt_m2,
                       array_agg(DISTINCT k.vertrag_a_nr) || array_agg(DISTINCT k.vertrag_b_nr) AS vertraege
                FROM pacht.v_doppelverpachtung_warnung k
                JOIN public.ax_flurstueck f ON f.endet IS NULL AND ST_Intersects(k.geom, f.wkb_geometry)
                WHERE ST_Area(ST_Intersection(k.geom, f.wkb_geometry)) >= 1
                GROUP BY f.gml_id, f.zaehler, f.nenner, f.flurnummer, f.gemarkungsnummer
                ORDER BY doppelt_m2 DESC, f.gml_id;
                """
            )
            zeilen = []
            for r in cur.fetchall():
                z = dict(r)
                z["vertraege"] = sorted(set(z["vertraege"]))
                z["doppelt_m2"] = float(z["doppelt_m2"])
                zeilen.append(z)
            return zeilen

    def uebersicht(self, gml_id) -> dict[str, Any]:
        """
        Wer beansprucht das Flurstück bzw. das Gebiet aus mehreren aneinandergrenzenden Flurstücken (Liste)?
        `flurstueck` (nr, flaeche_m2, wkt – beim Gebiet Nummern aller Flurstücke, Summe, Vereinigung),
        `flurstuecke` (einzeln), `gml_ids`, `lose`: aktive Lose aller Verträge im Gebiet (ohne überlagernde) mit
        Fläche im Gebiet, Anteil, `ganz` (≥ 98 %) und `andere_flurstuecke` (Los reicht darüber hinaus),
        `ueberlagernd`: Lose überlagernder Nutzungsarten (nur Information), `teilflaechen`: die Gliederung,
        `doppelt_m2`: von mehr als einem Los überdeckte Fläche.
        """
        self.ensure_schema()
        ids = gml_liste(gml_id)
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT f.gml_id, f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS flurstueck_nr,
                       f.gemarkungsnummer, f.flurnummer,
                       ROUND(ST_Area(f.wkb_geometry)::numeric, 2) AS flaeche_m2, ST_AsText(f.wkb_geometry) AS wkt
                FROM public.ax_flurstueck f WHERE f.gml_id = ANY(%s) AND f.endet IS NULL
                ORDER BY array_position(%s::text[], f.gml_id::text);
                """,
                (ids, ids),
            )
            flurstuecke = [dict(r) for r in cur.fetchall()]
            if len(flurstuecke) < len(ids):
                raise ValueError("Das Flurstück gibt es nicht mehr (ALKIS-Fortführung)." if len(ids) == 1 else
                                 "Mindestens eines der Flurstücke gibt es nicht mehr (ALKIS-Fortführung).")
            f = dict(flurstuecke[0])
            if len(ids) > 1:
                cur.execute(f"WITH {_GEBIET} SELECT ST_NumGeometries(geom) AS teile, ST_AsText(geom) AS wkt, "
                            "ROUND(ST_Area(geom)::numeric, 2) AS flaeche_m2 FROM f;", (ids,))
                g = cur.fetchone()
                if g["teile"] != 1:
                    raise ValueError("Die gewählten Flurstücke grenzen nicht alle aneinander – bitte ein "
                                     "zusammenhängendes Gebiet wählen.")
                f.update(flurstueck_nr=flurstuecke_text([x["flurstueck_nr"] for x in flurstuecke]),
                         flaeche_m2=g["flaeche_m2"], wkt=g["wkt"])
            cur.execute(
                f"""
                WITH {_GEBIET}
                SELECT pf.id, pf.los_bezeichnung, pf.nutzungsart_code, nk.bezeichnung AS nutzungsart,
                       nk.ueberlagernd, pf.flaeche_gis_m2, pf.ist_teilflaeche,
                       v.id AS vertrag_id, v.vertragsnummer, v.status AS vertragsstatus, v.pachtzins_pauschal_eur,
                       pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name,
                       ROUND(ST_Area(ST_Intersection(pf.geom, f.geom))::numeric, 2) AS im_flurstueck_m2,
                       ROUND((100.0 * ST_Area(ST_Intersection(pf.geom, f.geom)) / NULLIF(ST_Area(f.geom), 0))::numeric, 1)
                           AS anteil_prozent,
                       ST_Area(ST_Intersection(pf.geom, f.geom)) >= 0.98 * ST_Area(f.geom) AS ganz,
                       ST_Area(pf.geom) - ST_Area(ST_Intersection(pf.geom, f.geom)) >= %s AS andere_flurstuecke,
                       (SELECT t.id FROM pacht.teilflaeche t
                        WHERE t.alkis_gml_id = ANY(%s) AND t.aktiv AND t.pacht_flaeche_id = pf.id
                        ORDER BY t.id LIMIT 1) AS teilflaeche_id
                FROM pacht.pacht_flaeche pf
                JOIN pacht.nutzungsart_katalog nk ON nk.code = pf.nutzungsart_code
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                JOIN pacht.partei pa ON pa.id = v.paechter_id, f
                WHERE pf.aktiv AND ST_Intersects(pf.geom, f.geom)
                  AND ST_Area(ST_Intersection(pf.geom, f.geom)) >= 0.5
                ORDER BY v.vertragsnummer, pf.id;
                """,
                (ids, MIN_REST_M2, ids),
            )
            alle = [dict(r) for r in cur.fetchall()]
            lose = [lo for lo in alle if not lo["ueberlagernd"]]
            cur.execute(
                f"""
                WITH {_GEBIET},
                paare AS (
                    SELECT ST_Intersection(ST_Intersection(a.geom, b.geom), f.geom) AS g
                    FROM pacht.pacht_flaeche a JOIN pacht.pacht_flaeche b ON a.id < b.id, f
                    WHERE a.id = ANY(%s) AND b.id = ANY(%s) AND ST_Intersects(a.geom, b.geom)
                )
                SELECT ROUND(COALESCE(ST_Area(ST_Union(g)), 0)::numeric, 2) AS doppelt_m2 FROM paare;
                """,
                (ids, [lo["id"] for lo in lose], [lo["id"] for lo in lose]),
            )
            doppelt = float(cur.fetchone()["doppelt_m2"])
        teilflaechen = [t for g in ids for t in self.teilflaechen(g)]
        return {"flurstueck": f, "flurstuecke": flurstuecke, "gml_ids": ids, "lose": lose,
                "ueberlagernd": [lo for lo in alle if lo["ueberlagernd"]],
                "teilflaechen": teilflaechen, "doppelt_m2": doppelt}

    def teile_bilden(self, gml_id, linien_wkt: list[str] | None = None, flaechen_wkt: list[str] | None = None,
                     mit_gliederung: bool = True, flurstuecksgrenzen: bool = False) -> list[dict[str, Any]]:
        """
        Mehrere aneinandergrenzende Flurstücke (Liste) bilden ein Gebiet: Linien und Ausschnitte laufen über die
        Flurstücksgrenzen hinweg, ein Teil kann mehrere Flurstücke berühren. Vorhandene Kanten sind dann die
        Grenzen der Lose und der unverpachteten Teilflächen (`mit_gliederung`), Flurstücksgrenzen nur mit
        `flurstuecksgrenzen`.

        Zerlegt das Flurstück an den Schnittlinien (LINESTRING, beliebig viele, dürfen über den Rand hinausragen),
        den Umrissen der Ausschnitte (POLYGON) und – mit `mit_gliederung` – den Kanten der vorhandenen Teilflächen.
        Liefert die Teile mit `nr`, `wkt`, `flaeche_m2`, `anteil_prozent`, `lose` (Anteil jedes Loses am Teil) und
        `vorschlag` für die Zuordnung: {"ziel": LOS, "los_id"} für ein unverändertes Los, {"ziel": NICHT_VERPACHTET,
        "teilflaeche_id", "bezeichnung"} für eine unveränderte unverpachtete Teilfläche, sonst None (z. B. bei
        Doppelverpachtung – dann muss gewählt werden). Ohne Linien liefert es die Teilflächen bzw. das ganze Flurstück.
        """
        self.ensure_schema()
        ids = gml_liste(gml_id)
        if len(ids) == 1:
            # ein Flurstück: Rand und Kanten aller Teilflächen
            vorhandene = "SELECT ST_Boundary(t.geom) FROM pacht.teilflaeche t WHERE %s AND t.alkis_gml_id = ANY(%s) AND t.aktiv"
            werte_rand: list[Any] = [bool(mit_gliederung), ids]
        else:
            # Gebiet: Grenzen der Lose und der unverpachteten Teilflächen – ohne die Flurstücksgrenzen im Inneren,
            # damit ein Teil über mehrere Flurstücke reichen kann; auf Wunsch zusätzlich die Flurstücksgrenzen
            vorhandene = """
                    SELECT ST_Boundary(pacht.fn_ohne_splitter(ST_Intersection(pf.geom, f.geom)))
                    FROM pacht.pacht_flaeche pf, f
                    WHERE %s AND pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
                      AND ST_Intersects(pf.geom, f.geom)
                      AND pacht.fn_ohne_splitter(ST_Intersection(pf.geom, f.geom)) IS NOT NULL
                    UNION ALL
                    SELECT CASE WHEN %s THEN ST_Boundary(t.geom)
                                ELSE ST_Difference(ST_Boundary(t.geom), ST_Buffer(innen.g, 0.02)) END
                    FROM pacht.teilflaeche t
                    LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id,
                         (SELECT COALESCE(ST_Difference(ST_Union(ST_Boundary(ST_MakeValid(x.wkb_geometry))),
                                                        ST_Buffer(ST_Boundary((SELECT geom FROM f)), 0.01)),
                                          'LINESTRING EMPTY'::geometry) AS g
                          FROM public.ax_flurstueck x WHERE x.gml_id = ANY(%s) AND x.endet IS NULL) innen
                    WHERE %s AND t.alkis_gml_id = ANY(%s) AND t.aktiv
                      AND (pf.id IS NULL OR NOT pf.aktiv OR pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code))
                    UNION ALL
                    SELECT ST_Boundary(ST_MakeValid(x.wkb_geometry)) FROM public.ax_flurstueck x
                    WHERE %s AND x.gml_id = ANY(%s) AND x.endet IS NULL"""
            werte_rand = [bool(mit_gliederung), bool(flurstuecksgrenzen), ids, bool(mit_gliederung), ids,
                          bool(flurstuecksgrenzen), ids]
        with self.db.get_cursor() as cur:
            cur.execute(
                f"""
                WITH {_GEBIET},
                rand AS (
                    SELECT ST_Union(ST_Boundary(f.geom)) AS g FROM f
                    UNION ALL
                    {vorhandene}
                ),
                raender AS (SELECT ST_Union(g) AS g FROM rand),
                kanten AS (
                    SELECT g FROM rand
                    UNION ALL
                    SELECT ST_Snap(ST_GeomFromText(l, 25832), raender.g, 0.05) FROM unnest(%s::text[]) l, raender
                    UNION ALL
                    SELECT ST_Snap(ST_Boundary(ST_GeomFromText(p, 25832)), raender.g, 0.05) FROM unnest(%s::text[]) p, raender
                ),
                netz AS (SELECT ST_UnaryUnion(ST_Collect(ST_Force2D(g))) AS g FROM kanten),
                polygone AS (SELECT (ST_Dump(ST_Polygonize(g))).geom AS g FROM netz),
                teile AS (SELECT pacht.fn_ohne_splitter(ST_Intersection(p.g, f.geom)) AS g FROM polygone p, f)
                SELECT ST_AsText(ST_Multi(g)) AS wkt, ROUND(ST_Area(g)::numeric, 2) AS flaeche_m2,
                       ROUND((100.0 * ST_Area(g) / NULLIF(ST_Area(f.geom), 0))::numeric, 1) AS anteil_prozent
                FROM teile, f
                WHERE g IS NOT NULL AND ST_Contains(f.geom, ST_PointOnSurface(g))
                ORDER BY ST_YMax(g) DESC, ST_XMin(g);
                """,
                [ids] + werte_rand + [list(linien_wkt or []), list(flaechen_wkt or [])],
            )
            teile = [dict(r, nr=i) for i, r in enumerate(cur.fetchall(), start=1)]
            if not teile:
                raise ValueError("Das Flurstück gibt es nicht mehr oder die Linien ergeben keine Teile.")
            for teil in teile:
                cur.execute(
                    """
                    WITH teil AS (SELECT ST_GeomFromText(%s, 25832) AS g)
                    SELECT pf.id AS los_id, pf.los_bezeichnung, v.vertragsnummer,
                           ROUND((100.0 * ST_Area(ST_Intersection(pf.geom, teil.g)) / NULLIF(ST_Area(teil.g), 0))::numeric, 1)
                               AS anteil_prozent
                    FROM pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id, teil
                    WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
                      AND ST_Intersects(pf.geom, teil.g)
                      AND ST_Area(ST_Intersection(pf.geom, teil.g)) >= 0.5
                    ORDER BY anteil_prozent DESC, pf.id;
                    """,
                    (teil["wkt"],),
                )
                teil["lose"] = [dict(r) for r in cur.fetchall()]
                teil["anteil_prozent"] = float(teil["anteil_prozent"])
                teil["flaeche_m2"] = float(teil["flaeche_m2"])
                for lo in teil["lose"]:
                    lo["anteil_prozent"] = float(lo["anteil_prozent"])
                voll = [lo for lo in teil["lose"] if lo["anteil_prozent"] >= 99.0]
                teil["vorschlag"] = None
                if len(voll) == 1 and all(lo["anteil_prozent"] < 1.0 for lo in teil["lose"] if lo is not voll[0]):
                    # Los ist unverändert, wenn es auf diesem Flurstück nur dieses Teil belegt
                    cur.execute(
                        f"""
                        WITH {_GEBIET}
                        SELECT ST_Area(ST_SymDifference(ST_Intersection(pf.geom, f.geom), ST_GeomFromText(%s, 25832)))
                               < GREATEST(0.5, 0.0001 * ST_Area(pf.geom)) AS gleich
                        FROM pacht.pacht_flaeche pf, f
                        WHERE pf.id = %s;
                        """,
                        (ids, teil["wkt"], voll[0]["los_id"]),
                    )
                    if cur.fetchone()["gleich"]:
                        teil["vorschlag"] = {"ziel": LOS, "los_id": voll[0]["los_id"]}
                elif not teil["lose"]:
                    cur.execute(
                        """
                        SELECT t.id, t.bezeichnung FROM pacht.teilflaeche t
                        LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id
                        WHERE t.alkis_gml_id = ANY(%s) AND t.aktiv
                          AND (pf.id IS NULL OR NOT pf.aktiv OR pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code))
                          AND ST_Area(ST_SymDifference(t.geom, ST_GeomFromText(%s, 25832)))
                              < GREATEST(0.5, 0.0001 * t.flaeche_m2)
                        ORDER BY t.id LIMIT 1;
                        """,
                        (ids, teil["wkt"]),
                    )
                    alt = cur.fetchone()
                    teil["vorschlag"] = {"ziel": NICHT_VERPACHTET, "teilflaeche_id": alt["id"] if alt else None,
                                         "bezeichnung": alt["bezeichnung"] if alt else None}
        return teile

    @staticmethod
    def _teile_pruefen(cur, gml_id, teile: list[dict[str, Any]], lose: list[dict[str, Any]]) -> dict[str, Any]:
        """Zuordnungen und Überdeckung prüfen; liefert das Flurstück bzw. Gebiet (Geometrie, Fläche)."""
        ids = gml_liste(gml_id)
        if not teile:
            raise ValueError("Es gibt keine Teile – bitte zuerst Schnittlinien zeichnen.")
        gueltig = {LOS, NEUES_LOS, NICHT_VERPACHTET}
        vergeben: dict[int, int] = {}
        for i, t in enumerate(teile, start=1):
            if t.get("ziel") not in gueltig:
                raise ValueError(f"Teil {i}: bitte eine Zuordnung wählen (vorhandenes Los, neues Pachtlos oder unverpachtet).")
            if t["ziel"] == NEUES_LOS and not t.get("vertrag_id"):
                raise ValueError(f"Teil {i}: für ein neues Pachtlos fehlt der Vertrag.")
            if t["ziel"] == LOS:
                if t.get("los_id") not in {lo["id"] for lo in lose}:
                    raise ValueError(f"Teil {i}: das Los gibt es auf diesem Flurstück nicht (mehr) – bitte neu laden.")
                if t["los_id"] in vergeben:
                    raise ValueError(f"Teil {i} und Teil {vergeben[t['los_id']]}: ein Los kann nur ein Teil sein – "
                                     "für das zweite Teil bitte ein neues Pachtlos anlegen.")
                vergeben[t["los_id"]] = i
        cur.execute(
            f"""
            WITH {_GEBIET},
            t AS (SELECT ST_GeomFromText(w, 25832) AS g FROM unnest(%s::text[]) w),
            s AS (SELECT SUM(ST_Area(g)) AS summe, ST_Union(g) AS vereinigt FROM t)
            SELECT ST_Area(f.geom) AS flst_m2, ST_AsText(f.geom) AS wkt,
                   s.summe - ST_Area(s.vereinigt) AS ueberlappung_m2,
                   ST_Area(ST_Difference(f.geom, s.vereinigt)) AS luecke_m2,
                   ST_Area(ST_Difference(s.vereinigt, f.geom)) AS aussen_m2
            FROM f, s;
            """,
            (ids, [t["wkt"] for t in teile]),
        )
        f = cur.fetchone()
        if not f or f["flst_m2"] is None:
            raise ValueError("Das Flurstück gibt es nicht mehr (ALKIS-Fortführung).")
        toleranz = max(1.0, 0.0005 * float(f["flst_m2"]))
        if float(f["luecke_m2"]) > toleranz:
            raise ValueError(f"Die Teile überdecken das Flurstück nicht lückenlos ({float(f['luecke_m2']):.1f} m² fehlen).")
        if float(f["ueberlappung_m2"]) > toleranz:
            raise ValueError(f"Die Teile überlappen sich ({float(f['ueberlappung_m2']):.1f} m²).")
        if float(f["aussen_m2"]) > toleranz:
            raise ValueError(f"Die Teile ragen über das Flurstück hinaus ({float(f['aussen_m2']):.1f} m²).")
        return dict(f)

    def aufteilen_vorschau(self, gml_id, teile: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Zusammenfassung je Vertrag vor dem Speichern: `vertraege` mit Jahrespacht bzw. Pauschalpacht, Fläche aller
        Lose vorher/nachher und je Los `vorher_m2`, `nachher_m2`, `art` (bleibt, geaendert, neu, leer) sowie
        `keine_aktive_mehr`: der Vertrag hätte danach keine aktive Pachtfläche mehr (z. B. kein Lageplan möglich).
        `leere_lose`: Lose, die auf diesem Flurstück kein Teil bekommen und nirgends sonst Fläche haben.
        `vertraege_ohne_pachtflaeche`: die Verträge mit `keine_aktive_mehr`, für eine Warnung vor dem Speichern.
        """
        info = self.uebersicht(gml_id)
        with self.db.get_cursor() as cur:
            self._teile_pruefen(cur, gml_id, teile, info["lose"])
            vertrag_ids = {lo["vertrag_id"] for lo in info["lose"]} | {t["vertrag_id"] for t in teile if t["ziel"] == NEUES_LOS}
            cur.execute(
                """
                SELECT v.id AS vertrag_id, v.vertragsnummer, v.pachtzins_pauschal_eur,
                       pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name,
                       COALESCE((SELECT SUM(pf.flaeche_gis_m2) FROM pacht.pacht_flaeche pf
                                 WHERE pf.vertrag_id = v.id AND pf.aktiv), 0) AS vorher_m2,
                       (SELECT COUNT(*) FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = v.id AND pf.aktiv) AS lose_aktiv
                FROM pacht.vertrag v JOIN pacht.partei pa ON pa.id = v.paechter_id
                WHERE v.id = ANY(%s) ORDER BY v.vertragsnummer;
                """,
                (list(vertrag_ids),),
            )
            vertraege = {r["vertrag_id"]: dict(r, vorher_m2=float(r["vorher_m2"]), nachher_m2=float(r["vorher_m2"]), lose=[])
                         for r in cur.fetchall()}
        zugeordnet = {t["los_id"]: t for t in teile if t["ziel"] == LOS}
        leere = []
        for lo in info["lose"]:
            vorher = float(lo["flaeche_gis_m2"])
            rest = vorher - float(lo["im_flurstueck_m2"])
            teil = zugeordnet.get(lo["id"])
            if teil:
                nachher = rest + float(teil["flaeche_m2"])
                art = "bleibt" if abs(nachher - vorher) < 0.5 else "geaendert"
            else:
                nachher = rest if rest >= MIN_REST_M2 else 0.0
                art = "geaendert" if nachher else "leer"
                if not nachher:
                    leere.append(lo)
            v = vertraege[lo["vertrag_id"]]
            v["lose"].append({"id": lo["id"], "los_bezeichnung": lo["los_bezeichnung"], "vorher_m2": round(vorher, 2),
                              "nachher_m2": round(nachher, 2), "art": art})
            v["nachher_m2"] += nachher - vorher
        for t in teile:
            if t["ziel"] == NEUES_LOS:
                v = vertraege[t["vertrag_id"]]
                v["lose"].append({"id": None, "los_bezeichnung": (t.get("bezeichnung") or "").strip() or "Pachtlos",
                                  "vorher_m2": 0.0, "nachher_m2": round(float(t["flaeche_m2"]), 2), "art": "neu"})
                v["nachher_m2"] += float(t["flaeche_m2"])
        for v in vertraege.values():
            v["vorher_m2"], v["nachher_m2"] = round(v["vorher_m2"], 2), round(v["nachher_m2"], 2)
            aktiv_nachher = int(v.pop("lose_aktiv")) - sum(lo["art"] == "leer" for lo in v["lose"]) \
                + sum(lo["art"] == "neu" for lo in v["lose"])
            v["keine_aktive_mehr"] = aktiv_nachher <= 0
        ohne = [{"vertrag_id": v["vertrag_id"], "vertragsnummer": v["vertragsnummer"],
                 "paechter_name": v["paechter_name"]} for v in vertraege.values() if v["keine_aktive_mehr"]]
        return {"vertraege": list(vertraege.values()), "leere_lose": leere, "vertraege_ohne_pachtflaeche": ohne,
                "unverpachtet_m2": round(sum(float(t["flaeche_m2"]) for t in teile if t["ziel"] == NICHT_VERPACHTET), 2)}

    @mit_quelle("Flurstück aufteilen")
    def aufteilen(self, gml_id, teile: list[dict[str, Any]], vorlage: dict[str, Any] | None = None,
                  leere_lose: str = LEERE_LOSE_BEENDEN, bearbeiter: str = "", grund: str = "",
                  pacht_neu: dict[int, Any] | None = None, beendet_am: date | None = None) -> dict[str, Any]:
        """
        Teilt das Flurstück in einer Transaktion auf. Jedes Teil: {"wkt", "flaeche_m2", "ziel": LOS | NEUES_LOS |
        NICHT_VERPACHTET, "los_id" (LOS), "vertrag_id" (NEUES_LOS), "bezeichnung" (Los bzw. Teilfläche)}.
        Ein vorhandenes Los wird auf diesem Flurstück genau sein Teil (Fläche auf anderen Flurstücken bleibt);
        Lose ohne Teil verlieren ihre Fläche hier und werden, wenn nichts übrig bleibt, beendet bzw. gelöscht
        (`leere_lose`). Die Teilflächen der Gliederung entsprechen danach den Teilen; unveränderte behalten ID,
        Bezeichnung und Bemerkung. `vorlage`: nutzungsart_code und preis_pro_einheit_eur neuer Lose.
        `pacht_neu`: {vertrag_id: neuer Betrag am Vertrag (None = keine Angabe)}.

        Mit mehreren aneinandergrenzenden Flurstücken (Liste) gilt dasselbe für das Gebiet: Ein Teil – und damit
        sein Los – kann über mehrere Flurstücke reichen; die Gliederung entsteht danach je Flurstück aus den
        Stücken der Teile (ganz von einem Teil überdeckte, bisher ungeteilte Flurstücke bleiben ungeteilt).
        """
        if leere_lose not in (LEERE_LOSE_BEENDEN, LEERE_LOSE_LOESCHEN):
            raise ValueError(f"Unbekannte Einstellung für leer ausgehende Lose: {leere_lose}")
        vorlage = vorlage or {}
        ids = gml_liste(gml_id)
        info = self.uebersicht(ids)
        nr = info["flurstueck"]["flurstueck_nr"]
        bemerkung = (grund or "").strip() or (f"Flurstück {nr} aufgeteilt" if len(ids) == 1
                                              else f"Flurstücke {nr} aufgeteilt")
        ergebnis = {"neue_lose": [], "geaendert": [], "beendet": [], "geloescht": [], "anzahl": 0}
        with self.db.get_cursor(commit=True) as cur:
            flst = self._teile_pruefen(cur, gml_id, teile, info["lose"])
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true), "
                        "set_config('pacht.gliederung', 'aus', true);", (bearbeiter or "", bemerkung))
            cur.execute("SELECT id FROM pacht.pacht_flaeche WHERE id = ANY(%s) FOR UPDATE;",
                        ([lo["id"] for lo in info["lose"]],))
            teile = [dict(t) for t in teile]
            for t in teile:
                cur.execute("SELECT ST_AsText(pacht.fn_ohne_splitter(ST_GeomFromText(%s, 25832))) AS wkt;", (t["wkt"],))
                t["wkt"] = cur.fetchone()["wkt"]
                if not t["wkt"]:
                    raise ValueError("Ein Teil ist kleiner als 0,5 m² bzw. schmaler als 10 cm – bitte neu zeichnen.")

            # 1. vorhandene Lose: auf diesem Flurstück genau ihr Teil, sonst nichts mehr
            zugeordnet = {t["los_id"]: t for t in teile if t["ziel"] == LOS}
            for lo in info["lose"]:
                teil = zugeordnet.get(lo["id"])
                cur.execute(
                    """
                    WITH f AS (SELECT ST_GeomFromText(%s, 25832) AS geom),
                    neu AS (
                        SELECT pf.geom AS alt,
                               pacht.fn_ohne_splitter(CASE WHEN %s IS NULL THEN ST_Difference(pf.geom, f.geom)
                                    ELSE ST_Union(ST_Difference(pf.geom, f.geom), ST_GeomFromText(%s, 25832)) END) AS g
                        FROM pacht.pacht_flaeche pf, f WHERE pf.id = %s
                    )
                    SELECT g, ST_Area(ST_SymDifference(alt, COALESCE(g, ST_GeomFromText('MULTIPOLYGON EMPTY', 25832))))
                               AS unterschied
                    FROM neu;
                    """,
                    (flst["wkt"], teil["wkt"] if teil else None, teil["wkt"] if teil else None, lo["id"]),
                )
                row = cur.fetchone()
                if row["unterschied"] < 0.5:
                    continue
                if row["g"] is not None:
                    cur.execute("UPDATE pacht.pacht_flaeche SET geom = ST_Multi(%s::geometry) WHERE id = %s;",
                                (row["g"], lo["id"]))  # Geometrie-Trigger protokolliert
                    ergebnis["geaendert"].append(lo["id"])
                    continue
                # Los geht leer aus
                m2 = round(float(lo["flaeche_gis_m2"]), 2)
                if leere_lose == LEERE_LOSE_LOESCHEN:
                    cur.execute("DELETE FROM pacht.pacht_flaeche WHERE id = %s;", (lo["id"],))  # Lösch-Trigger protokolliert
                    ergebnis["geloescht"].append(lo["id"])
                    continue
                datum = beendet_am or date.today()
                cur.execute("UPDATE pacht.pacht_flaeche SET aktiv = FALSE, beendet_am = %s WHERE id = %s;",
                            (datum, lo["id"]))
                cur.execute(
                    """
                    INSERT INTO pacht.fortfuehrung_historie (
                        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
                        differenz_flaeche_m2, bearbeiter, bemerkung, alt_flaeche_m2, neu_flaeche_m2, los_bezeichnung
                    ) VALUES (%s, %s, 'PACHTFLAECHE_BEENDET', %s, %s, %s,
                              COALESCE(NULLIF(%s, ''), session_user), %s, %s, 0, %s);
                    """,
                    (lo["vertrag_id"], lo["id"], f"Fläche: {m2} m²", f"beendet zum {datum:%d.%m.%Y}", -m2,
                     bearbeiter or "", bemerkung, m2, lo["los_bezeichnung"]),
                )
                ergebnis["beendet"].append(lo["id"])

            # 2. neue Lose
            for t in teile:
                if t["ziel"] != NEUES_LOS:
                    continue
                cur.execute(
                    "SELECT pacht.fn_create_pacht_flaeche_from_alkis(%s, %s, %s, %s, %s, %s) AS id;",
                    (t["vertrag_id"], (t.get("bezeichnung") or "").strip() or "Pachtlos",
                     vorlage.get("nutzungsart_code") or "ACKER", vorlage.get("preis_pro_einheit_eur") or 0,
                     ids, t["wkt"]),
                )
                t["los_id"] = cur.fetchone()["id"]
                ergebnis["neue_lose"].append(t["los_id"])

            # 3. Teilflächen = Teile, je Flurstück; unveränderte weiterverwenden (ID, Bezeichnung, Bemerkung bleiben)
            for gml in ids:
                if len(ids) == 1:
                    stuecke = [(t, t["wkt"]) for t in teile]
                else:
                    stuecke = []
                    for t in teile:
                        cur.execute(
                            "SELECT ST_AsText(pacht.fn_ohne_splitter(ST_Intersection(ST_GeomFromText(%s, 25832), "
                            "ST_MakeValid(f.wkb_geometry)))) AS wkt FROM public.ax_flurstueck f "
                            "WHERE f.gml_id = %s AND f.endet IS NULL LIMIT 1;", (t["wkt"], gml))
                        r = cur.fetchone()
                        if r and r["wkt"]:
                            stuecke.append((t, r["wkt"]))
                self._teilflaechen_setzen(cur, gml, stuecke, ungeteilt_lassen=len(ids) > 1)

            for vertrag_id, betrag in (pacht_neu or {}).items():
                cur.execute("UPDATE pacht.vertrag SET pachtzins_pauschal_eur = %s WHERE id = %s;", (betrag, vertrag_id))
            for gml in ids:
                cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s) AS n;", (gml,))
                ergebnis["anzahl"] += int(cur.fetchone()["n"])
        ergebnis["teile"] = teile
        return ergebnis

    @staticmethod
    def _teilflaechen_setzen(cur, gml: str, stuecke: list[tuple[dict[str, Any], str]],
                             ungeteilt_lassen: bool = False) -> None:
        """
        Teilflächen eines Flurstücks auf die Stücke (Teil, WKT im Flurstück) setzen; unveränderte Teilflächen
        behalten ID, Bezeichnung und Bemerkung, übrige werden inaktiv. `ungeteilt_lassen`: ein bisher ungeteiltes
        Flurstück, das ganz in einem Teil liegt, bekommt keine Teilfläche.
        """
        cur.execute("SELECT id, bezeichnung, ST_AsText(geom) AS wkt FROM pacht.teilflaeche "
                    "WHERE alkis_gml_id = %s AND aktiv ORDER BY id FOR UPDATE;", (gml,))
        alte = [dict(r) for r in cur.fetchall()]
        if ungeteilt_lassen and not alte and len(stuecke) <= 1:
            return
        benutzt: set[int] = set()
        for t, wkt in stuecke:
            los_id = t.get("los_id") if t["ziel"] in (LOS, NEUES_LOS) else None
            name = (t.get("bezeichnung") or "").strip() if t["ziel"] == NICHT_VERPACHTET else ""
            cur.execute(
                """
                SELECT t.id FROM pacht.teilflaeche t
                WHERE t.alkis_gml_id = %s AND t.aktiv AND NOT (t.id = ANY(%s))
                  AND ST_Area(ST_SymDifference(t.geom, ST_GeomFromText(%s, 25832))) < GREATEST(0.5, 0.0001 * t.flaeche_m2)
                ORDER BY (t.pacht_flaeche_id = %s) DESC NULLS LAST, t.id LIMIT 1;
                """,
                (gml, list(benutzt), wkt, los_id),
            )
            gleich = cur.fetchone()
            if los_id is not None:
                # das Los hängt evtl. noch an einer anderen, noch aktiven Teilfläche (je Flurstück eindeutig)
                cur.execute(
                    "UPDATE pacht.teilflaeche SET pacht_flaeche_id = NULL WHERE alkis_gml_id = %s AND aktiv "
                    "AND pacht_flaeche_id = %s AND id <> %s;", (gml, los_id, gleich["id"] if gleich else -1))
            if gleich:
                benutzt.add(gleich["id"])
                cur.execute(
                    "UPDATE pacht.teilflaeche SET pacht_flaeche_id = %s, geom = ST_Multi(ST_GeomFromText(%s, 25832)), "
                    "bezeichnung = COALESCE(NULLIF(%s, ''), bezeichnung) WHERE id = %s;",
                    (los_id, wkt, name, gleich["id"]),
                )
                t.setdefault("teilflaeche_id", gleich["id"])
                continue
            cur.execute(
                """
                INSERT INTO pacht.teilflaeche (alkis_gml_id, bezeichnung, pacht_flaeche_id, eltern_id, geom)
                VALUES (%s, COALESCE(NULLIF(%s, ''), pacht.fn_teilflaeche_naechste_bezeichnung(%s)), %s,
                        (SELECT a.id FROM pacht.teilflaeche a
                         WHERE a.alkis_gml_id = %s AND a.id = ANY(%s) AND ST_Intersects(a.geom, ST_GeomFromText(%s, 25832))
                         ORDER BY ST_Area(ST_Intersection(a.geom, ST_GeomFromText(%s, 25832))) DESC LIMIT 1),
                        ST_Multi(ST_GeomFromText(%s, 25832)))
                RETURNING id;
                """,
                (gml, name, gml, los_id, gml, [a["id"] for a in alte], wkt, wkt, wkt),
            )
            t.setdefault("teilflaeche_id", cur.fetchone()["id"])
        weg = [a["id"] for a in alte if a["id"] not in benutzt]
        if weg:
            cur.execute("UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE id = ANY(%s);", (weg,))

    # ------------------------------------------------------------------
    # Prüfen und Reparieren
    # ------------------------------------------------------------------
    def befunde(self, gml_id: str | None = None) -> list[dict[str, Any]]:
        """
        Gliederungen, die nicht (mehr) stimmen – je Flurstück der erste zutreffende Befund mit empfohlener Aktion:
        keine Teilfläche verpachtet (auflösen), Flurstück untergegangen ohne offene Fortführung (auflösen), nur eine
        Teilfläche (abgleichen), Lücke/Überlappung (neu aufbauen), verpachtete Teilfläche weicht vom Los ab
        (abgleichen), Los überdeckt ein Flurstück teilweise ohne Gliederung (abgleichen).
        """
        self.ensure_schema()
        tol = REPARATUR_TOLERANZ_M2
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                WITH g AS (
                    SELECT t.alkis_gml_id AS gml, COUNT(*)::int AS anzahl,
                           COUNT(*) FILTER (WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(
                               pf.nutzungsart_code))::int AS verpachtet,
                           ROUND(SUM(t.flaeche_m2)::numeric, 1) AS summe_m2
                    FROM pacht.teilflaeche t
                    LEFT JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id
                    WHERE t.aktiv AND (%(gml)s::text IS NULL OR t.alkis_gml_id = %(gml)s)
                    GROUP BY t.alkis_gml_id
                )
                SELECT g.*, f.gml_id IS NOT NULL AS aktuell,
                       COALESCE(f.gemarkungsnummer::text, '') AS gemarkung, f.flurnummer,
                       COALESCE(f.zaehler::text || COALESCE('/' || f.nenner::text, ''), g.gml) AS flurstueck_nr,
                       EXISTS (SELECT 1 FROM pacht.pacht_flurstueck_ref r JOIN pacht.pacht_flaeche x
                               ON x.id = r.pacht_flaeche_id AND x.aktiv
                               WHERE r.alkis_gml_id = g.gml AND r.status_zuordnung = 'AKTIV') AS fortfuehrung_offen
                FROM g
                LEFT JOIN public.ax_flurstueck f ON f.gml_id = g.gml AND f.endet IS NULL
                ORDER BY 6, 7, 8;
                """,
                {"gml": gml_id},
            )
            gruppen = [dict(r) for r in cur.fetchall()]
            befunde = []
            for g in gruppen:
                b = dict(g, befund=None, aktion=None, text="")
                if not g["aktuell"]:
                    b.update(befund=UNTERGEGANGEN, aktion=None if g["fortfuehrung_offen"] else AUFLOESEN,
                             text="Flurstück ist in ALKIS nicht mehr aktuell"
                             + (" – Fortführung noch offen (Fortführungs-Assistent)" if g["fortfuehrung_offen"]
                                else ""))
                elif g["verpachtet"] == 0:
                    b.update(befund=OHNE_LOS, aktion=AUFLOESEN,
                             text=f"{g['anzahl']} Teilflächen, keine davon verpachtet")
                elif g["anzahl"] == 1:
                    b.update(befund=EINZELN, aktion=ABGLEICHEN, text="nur eine Teilfläche")
                else:
                    cur.execute("SELECT * FROM pacht.fn_gliederung_pruefen(%s);", (g["gml"],))
                    p = cur.fetchone()
                    if p and (float(p["luecke_m2"] or 0) > tol or float(p["ueberlappung_m2"] or 0) > tol):
                        b.update(befund=LUECKE, aktion=NEU_AUFBAUEN,
                                 text=f"Lücke {float(p['luecke_m2']):.1f} m², Überlappung "
                                      f"{float(p['ueberlappung_m2']):.1f} m²")
                    else:
                        cur.execute(
                            """
                            SELECT COUNT(*)::int AS n,
                                   COALESCE(MAX(ST_Area(ST_SymDifference(t.geom, COALESCE(pacht.fn_ohne_splitter(
                                       ST_Intersection(pf.geom, f.wkb_geometry)), 'MULTIPOLYGON EMPTY'::geometry)))), 0)
                                       AS max_m2
                            FROM pacht.teilflaeche t
                            JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id AND pf.aktiv
                            JOIN public.ax_flurstueck f ON f.gml_id = t.alkis_gml_id AND f.endet IS NULL
                            WHERE t.alkis_gml_id = %s AND t.aktiv
                              AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
                              AND ST_Area(ST_SymDifference(t.geom, COALESCE(pacht.fn_ohne_splitter(
                                  ST_Intersection(pf.geom, f.wkb_geometry)), 'MULTIPOLYGON EMPTY'::geometry))) > %s;
                            """,
                            (g["gml"], tol),
                        )
                        a = cur.fetchone()
                        if a["n"]:
                            b.update(befund=ABWEICHUNG, aktion=ABGLEICHEN,
                                     text=f"{a['n']} verpachtete Teilfläche(n) weichen vom Pachtlos ab "
                                          f"(bis {float(a['max_m2']):.1f} m²)")
                if b["befund"]:
                    befunde.append(b)
            # Los überdeckt ein Flurstück nur teilweise, aber es gibt keine Gliederung
            cur.execute(
                """
                SELECT DISTINCT f.gml_id AS gml, f.gemarkungsnummer::text AS gemarkung, f.flurnummer,
                       f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS flurstueck_nr
                FROM pacht.pacht_flaeche pf
                JOIN public.ax_flurstueck f ON f.endet IS NULL AND ST_Intersects(pf.geom, f.wkb_geometry)
                WHERE pf.aktiv AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code)
                  AND (%(gml)s::text IS NULL OR f.gml_id = %(gml)s)
                  AND ST_Area(ST_Intersection(pf.geom, f.wkb_geometry))
                      BETWEEN 0.5 AND 0.98 * ST_Area(f.wkb_geometry)
                  AND NOT EXISTS (SELECT 1 FROM pacht.teilflaeche t WHERE t.alkis_gml_id = f.gml_id AND t.aktiv)
                ORDER BY 2, 3, 4;
                """,
                {"gml": gml_id},
            )
            for r in cur.fetchall():
                befunde.append(dict(r, anzahl=0, verpachtet=0, summe_m2=0, aktuell=True, fortfuehrung_offen=False,
                                    befund=FEHLT, aktion=ABGLEICHEN,
                                    text="Pachtlos überdeckt das Flurstück teilweise, Gliederung fehlt"))
        return befunde

    def reparieren(self, gml_id: str, aktion: str) -> int:
        """
        Gliederung eines Flurstücks reparieren; liefert die Zahl der Teilflächen danach.
        AUFLOESEN: alle Teilflächen inaktiv (nur ohne verpachtete Teilfläche); ABGLEICHEN: mit den Pachtlosen
        abgleichen; NEU_AUFBAUEN: Teilflächen verwerfen und aus den Pachtlosen neu bilden (Bezeichnungen und
        Bemerkungen unverpachteter Teilflächen gehen verloren).
        """
        if aktion not in AKTION_TEXT:
            raise ValueError(f"Unbekannte Reparatur: {aktion}")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT id FROM pacht.teilflaeche WHERE alkis_gml_id = %s AND aktiv FOR UPDATE;", (gml_id,))
            if aktion == AUFLOESEN:
                cur.execute(
                    """
                    SELECT COUNT(*)::int AS n FROM pacht.teilflaeche t
                    JOIN pacht.pacht_flaeche pf ON pf.id = t.pacht_flaeche_id AND pf.aktiv
                    JOIN public.ax_flurstueck f ON f.gml_id = t.alkis_gml_id AND f.endet IS NULL
                    WHERE t.alkis_gml_id = %s AND t.aktiv
                      AND NOT pacht.fn_nutzungsart_ueberlagernd(pf.nutzungsart_code);
                    """,
                    (gml_id,),
                )
                if cur.fetchone()["n"]:
                    raise ValueError("Das Flurstück hat verpachtete Teilflächen – die Gliederung lässt sich nicht "
                                     "auflösen. „Neu aufbauen“ bildet sie aus den Pachtlosen neu.")
                cur.execute("UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE alkis_gml_id = %s AND aktiv;", (gml_id,))
                return 0
            if aktion == NEU_AUFBAUEN:
                cur.execute("UPDATE pacht.teilflaeche SET aktiv = FALSE WHERE alkis_gml_id = %s AND aktiv;", (gml_id,))
            cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s) AS n;", (gml_id,))
            return int(cur.fetchone()["n"])

    def lageplan_teilflaechen(self, vertrag_id: int) -> list[dict[str, Any]]:
        """Teilflächen der Flurstücke eines Vertrags für den Lageplan; `eigen`: verpachtet an diesen Vertrag."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.bezeichnung, t.status, t.los_bezeichnung, COALESCE(t.vertrag_id = %s, FALSE) AS eigen,
                       ST_AsText(t.geom) AS wkt
                FROM pacht.v_teilflaeche t
                WHERE t.alkis_gml_id IN (
                    SELECT DISTINCT r.alkis_gml_id FROM pacht.pacht_flurstueck_ref r
                    JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv
                    WHERE pf.vertrag_id = %s AND r.status_zuordnung = 'AKTIV')
                ORDER BY t.id;
                """,
                (vertrag_id, vertrag_id),
            )
            return [dict(r) for r in cur.fetchall()]
