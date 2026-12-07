-- =============================================================================
-- 11: Pachtflächen beenden und löschen (Issue #75)
-- =============================================================================
-- - Beendet-Datum für Pachtflächen (aktiv = FALSE: beendet, zählt nirgends mehr mit)
-- - Revisions-Log überlebt das Löschen (ON DELETE SET NULL, Los-Bezeichnung im Eintrag)
-- - Ereignisarten PACHTFLAECHE_BEENDET / _REAKTIVIERT / _GELOESCHT; ANGABEN_GEAENDERT, VERTRAG_GEWECHSELT, WEITERVERPACHTET (#110)
-- - Trigger: jedes Löschen einer Pachtfläche wird protokolliert (auch mit den QGIS-Werkzeugen)
-- - Fortführungs-View nur für aktive Pachtflächen (ersetzt die Fassung aus 05)
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/pachtflaeche_status.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Beendet-Datum (aktiv = FALSE: Pachtfläche beendet)
ALTER TABLE pacht.pacht_flaeche
    ADD COLUMN IF NOT EXISTS beendet_am DATE;

-- Revisions-Log überlebt das Löschen einer Pachtfläche: Verweis wird NULL, Los-Bezeichnung bleibt im Eintrag
ALTER TABLE pacht.fortfuehrung_historie
    ALTER COLUMN pacht_flaeche_id DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS los_bezeichnung VARCHAR(255);

UPDATE pacht.fortfuehrung_historie h SET los_bezeichnung = pf.los_bezeichnung
FROM pacht.pacht_flaeche pf
WHERE pf.id = h.pacht_flaeche_id AND h.los_bezeichnung IS NULL;

ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_pacht_flaeche_id_fkey;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_pacht_flaeche_id_fkey
    FOREIGN KEY (pacht_flaeche_id) REFERENCES pacht.pacht_flaeche(id) ON DELETE SET NULL;

-- Neue Ereignisarten
ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_ereignis_typ_check;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_ereignis_typ_check
    CHECK (ereignis_typ IN ('KATASTER_FORTFUEHRUNG', 'NACHTRAG_FLAECHEN_AENDERUNG', 'TEILFLAECHE_ZUSCHNITT',
                            'VERTRAG_ZUSAMMENFUEHRUNG', 'PACHTFLAECHE_BEENDET', 'PACHTFLAECHE_REAKTIVIERT',
                            'PACHTFLAECHE_GELOESCHT', 'ANGABEN_GEAENDERT', 'VERTRAG_GEWECHSELT',
                            'WEITERVERPACHTET'));

-- Los-Bezeichnung in jedem neuen Eintrag festhalten (auch aus älteren Triggern und Funktionen)
CREATE OR REPLACE FUNCTION pacht.trg_fn_historie_los_bezeichnung()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.los_bezeichnung IS NULL AND NEW.pacht_flaeche_id IS NOT NULL THEN
        SELECT los_bezeichnung INTO NEW.los_bezeichnung FROM pacht.pacht_flaeche WHERE id = NEW.pacht_flaeche_id;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_historie_los_bezeichnung ON pacht.fortfuehrung_historie;
CREATE TRIGGER trg_historie_los_bezeichnung
BEFORE INSERT ON pacht.fortfuehrung_historie
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_historie_los_bezeichnung();

-- Protokolle pflegen bzw. abschalten (Core #8) darf nur der Eigentümer des Schemas pacht und die Rolle pacht_bestand
-- (Wiederherstellen einer Sicherung, Importe mit „Bestand ersetzen“). Maßgeblich ist der angemeldete Benutzer
-- (session_user) – auch innerhalb einer SECURITY-DEFINER-Funktion. Für alle anderen bleiben die Schalter
-- pacht.vorgang und pacht.protokoll = 'aus' wirkungslos.
CREATE OR REPLACE FUNCTION pacht.fn_protokoll_pflege_erlaubt() RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RETURN TRUE;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN
        RETURN pg_has_role(session_user, 'pacht_bestand', 'MEMBER');
    END IF;
    RETURN FALSE;
END $$;

CREATE OR REPLACE FUNCTION pacht.fn_protokoll_aus(p_schalter TEXT) RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF COALESCE(current_setting(p_schalter, true), '') <> 'aus' THEN
        RETURN FALSE;
    END IF;
    RETURN pacht.fn_protokoll_pflege_erlaubt();
END $$;

-- Jedes Löschen einer Pachtfläche protokollieren – auch mit den QGIS-Werkzeugen. Nicht beim Löschen des
-- ganzen Vertrags (der Eintrag würde mitgelöscht) und nicht, wenn Eigentümer bzw. pacht_bestand das Protokoll
-- ausschalten (pacht.protokoll = 'aus', z. B. beim Ersetzen der Flächen durch einen Import, Core #8).
CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_loesch_protokoll()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_alt NUMERIC(12, 2) := ROUND(ST_Area(OLD.geom)::numeric, 2);
BEGIN
    IF pacht.fn_protokoll_aus('pacht.protokoll')
       OR NOT EXISTS (SELECT 1 FROM pacht.vertrag WHERE id = OLD.vertrag_id) THEN
        RETURN OLD;
    END IF;
    INSERT INTO pacht.fortfuehrung_historie (
        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
        differenz_flaeche_m2, bearbeiter, bemerkung, alt_geom, alt_flaeche_m2, neu_flaeche_m2, los_bezeichnung
    ) VALUES (
        OLD.vertrag_id, OLD.id, 'PACHTFLAECHE_GELOESCHT',
        'Fläche vorher: ' || v_alt || ' m²', 'Pachtfläche gelöscht',
        -v_alt,
        COALESCE(NULLIF(current_setting('pacht.bearbeiter', true), ''), session_user),
        COALESCE(NULLIF(current_setting('pacht.aenderungsgrund', true), ''), 'Pachtfläche gelöscht'),
        OLD.geom, v_alt, 0, OLD.los_bezeichnung
    );
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_loesch_protokoll ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_loesch_protokoll
BEFORE DELETE ON pacht.pacht_flaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_loesch_protokoll();

-- Fortführungen nur für aktive Pachtflächen (wie 05_fortfuehrung_engine.sql, zusätzlich pf.aktiv)
CREATE OR REPLACE VIEW pacht.v_alkis_fortfuehrung_konflikte AS
SELECT
    r.id AS ref_id,
    pf.id AS pacht_flaeche_id,
    pf.los_bezeichnung,
    v.id AS vertrag_id,
    v.vertragsnummer,
    pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name,
    r.alkis_gml_id AS alt_gml_id,
    r.flurstueckskennzeichen AS alt_kennzeichen,
    r.gemarkungsnummer,
    r.flurnummer,
    r.zaehler::text || COALESCE('/' || r.nenner::text, '') AS alt_flurstueck_nr,
    r.flaeche_alkis_amtlich_m2 AS alt_amtliche_flaeche_m2,
    r.flaeche_schnitt_gis_m2 AS alt_pacht_schnitt_m2,
    r.anteil_prozent AS alt_anteil_prozent,
    ax_alt.endet AS alkis_untergegangen_am,
    COALESCE(
        STRING_AGG(
            ax_neu.zaehler::text || COALESCE('/' || ax_neu.nenner::text, '') ||
            ' (' || ROUND(ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry))::numeric, 1) || ' m²)',
            ', ' ORDER BY ax_neu.zaehler, ax_neu.nenner
        ),
        'Kein aktuelles Nachfolge-Flurstück gefunden'
    ) AS vorgeschlagene_nachfolger,
    ROUND(
        COALESCE(SUM(ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry))), 0)::numeric,
        2
    ) AS neu_pacht_schnitt_summe_m2,
    r.flurstueck_geom_snapshot AS alt_flurstueck_geom
FROM pacht.pacht_flurstueck_ref r
JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv
JOIN pacht.vertrag v ON v.id = pf.vertrag_id
JOIN pacht.partei pa ON pa.id = v.paechter_id
LEFT JOIN public.ax_flurstueck ax_alt
    ON ax_alt.gml_id = r.alkis_gml_id AND ax_alt.beginnt = r.alkis_beginnt
LEFT JOIN public.ax_flurstueck ax_neu
    ON ax_neu.endet IS NULL
   AND ST_Intersects(pf.geom, ax_neu.wkb_geometry)
   AND ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry)) >= 0.50
   AND ST_Intersects(r.schnitt_geom, ax_neu.wkb_geometry)
   AND ST_Area(ST_Intersection(r.schnitt_geom, ax_neu.wkb_geometry)) >= 0.50
WHERE r.status_zuordnung = 'AKTIV'
  AND v.status IN ('AKTIV', 'ENTWURF')
  AND (ax_alt.ogc_fid IS NULL OR ax_alt.endet IS NOT NULL)
GROUP BY
    r.id, pf.id, v.id, pa.id, ax_alt.endet;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.pachtflaeche_status', 'b76d7043cf42b039')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
