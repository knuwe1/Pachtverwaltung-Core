-- =============================================================================
-- 10: Protokoll der Flächenbearbeitung (Issue #59, Teil B)
-- =============================================================================
-- Jede Änderung der Geometrie einer Pachtfläche – im Plugin oder direkt mit den QGIS-Werkzeugen –
-- wird im Revisions-Log pacht.fortfuehrung_historie festgehalten (Ereignis TEILFLAECHE_ZUSCHNITT):
-- alte Geometrie, Fläche vorher/nachher, Bearbeiter und Grund.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/flaechen_protokoll.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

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

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.flaechen_protokoll', '0906bb2b2ccc9a3f')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
