-- ============================================================================
-- 04_triggers_spatial.sql
-- Räumliche Trigger & Berechnungsfunktionen für Teilflächen-Verpachtung,
-- Pachtzinsberechnung und automatische ALKIS-Flurstücksverschneidung
-- ============================================================================

-- 1. BEFORE INSERT OR UPDATE Trigger auf pacht.pacht_flaeche:
--    - Stellt sicher, dass Geometrien valide MultiPolygone in EPSG:25832 sind
--    - Berechnet flaeche_gis_m2 und pachtzins_berechnet_eur automatisch
CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_before_upsert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_effektive_flaeche_m2 NUMERIC(12, 2);
    v_clipped_geom         geometry(MultiPolygon, 25832);
BEGIN
    -- Geometrie normalisieren & reparieren falls nötig
    NEW.geom := ST_Multi(ST_CollectionExtract(ST_MakeValid(NEW.geom), 3));

    -- Optionales Auto-Clipping auf den aktuellen ALKIS-Flurstücksbestand
    IF NEW.auto_alkis_clip THEN
        SELECT ST_Multi(ST_CollectionExtract(ST_Union(ST_Intersection(NEW.geom, f.wkb_geometry)), 3))
        INTO v_clipped_geom
        FROM public.ax_flurstueck f
        WHERE f.endet IS NULL
          AND ST_Intersects(NEW.geom, f.wkb_geometry);

        IF v_clipped_geom IS NOT NULL AND NOT ST_IsEmpty(v_clipped_geom) THEN
            NEW.geom := v_clipped_geom;
        END IF;
    END IF;

    -- GIS-Fläche in m² berechnen
    NEW.flaeche_gis_m2 := ROUND(ST_Area(NEW.geom)::numeric, 2);

    -- Effektive Berechnungsfläche (Vertragsfläche falls explizit übersteuert, sonst GIS-Fläche)
    v_effektive_flaeche_m2 := COALESCE(NEW.flaeche_vertrag_m2, NEW.flaeche_gis_m2);

    -- Pachtzins nach gewähltem Berechnungsmodus ermitteln
    IF NEW.berechnungsmodus = 'HEKTARPREIS' THEN
        NEW.pachtzins_berechnet_eur := ROUND((v_effektive_flaeche_m2 / 10000.0) * NEW.preis_pro_einheit_eur, 2);
    ELSIF NEW.berechnungsmodus = 'QM_PREIS' THEN
        NEW.pachtzins_berechnet_eur := ROUND(v_effektive_flaeche_m2 * NEW.preis_pro_einheit_eur, 2);
    ELSIF NEW.berechnungsmodus = 'PAUSCHAL' THEN
        NEW.pachtzins_berechnet_eur := ROUND(NEW.preis_pro_einheit_eur, 2);
    END IF;

    NEW.aktualisiert_am := NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_before_upsert ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_before_upsert
BEFORE INSERT OR UPDATE ON pacht.pacht_flaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_before_upsert();


-- 2. Funktion zur Berechnung / Aktualisierung der Flurstücks-Verschneidungen
--    für eine gegebene pacht_flaeche_id (unter Beachtung eines Sliver-Filters von 0.50 m²)
CREATE OR REPLACE FUNCTION pacht.fn_sync_flurstueck_refs(
    p_pacht_flaeche_id INTEGER,
    p_sliver_min_m2    NUMERIC DEFAULT 0.50
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_geom              geometry(MultiPolygon, 25832);
    v_count_inserted    INTEGER := 0;
    v_has_teilflaeche   BOOLEAN := FALSE;
BEGIN
    SELECT geom INTO v_geom
    FROM pacht.pacht_flaeche
    WHERE id = p_pacht_flaeche_id;

    IF v_geom IS NULL THEN
        RETURN 0;
    END IF;

    -- Bestehende AKTIVE Zuordnungen für diese Pachtfläche entfernen und aus aktuellem
    -- ALKIS-Bestand (endet IS NULL) neu aufbauen (Historische Zuordnungen bleiben erhalten!)
    DELETE FROM pacht.pacht_flurstueck_ref
    WHERE pacht_flaeche_id = p_pacht_flaeche_id
      AND status_zuordnung = 'AKTIV';

    WITH verschnitt AS (
        SELECT
            f.gml_id,
            f.flurstueckskennzeichen,
            f.gemarkungsnummer,
            f.flurnummer,
            f.zaehler,
            f.nenner,
            f.beginnt,
            ROUND(f.amtlicheflaeche::numeric, 2) AS amtliche_m2,
            ROUND(ST_Area(f.wkb_geometry)::numeric, 2) AS fs_gis_m2,
            ST_Multi(ST_CollectionExtract(ST_Intersection(v_geom, f.wkb_geometry), 3)) AS inter_geom,
            f.wkb_geometry AS fs_geom
        FROM public.ax_flurstueck f
        WHERE f.endet IS NULL
          AND ST_Intersects(v_geom, f.wkb_geometry)
    ),
    gefiltert AS (
        SELECT
            *,
            ROUND(ST_Area(inter_geom)::numeric, 2) AS schnitt_m2,
            ROUND(
                LEAST(
                    100.00,
                    (ST_Area(inter_geom) / NULLIF(ST_Area(fs_geom), 0) * 100.0)::numeric
                ),
                2
            ) AS anteil_pct
        FROM verschnitt
        WHERE inter_geom IS NOT NULL
          AND NOT ST_IsEmpty(inter_geom)
          AND ST_Area(inter_geom) >= p_sliver_min_m2
    )
    INSERT INTO pacht.pacht_flurstueck_ref (
        pacht_flaeche_id,
        alkis_gml_id,
        flurstueckskennzeichen,
        gemarkungsnummer,
        flurnummer,
        zaehler,
        nenner,
        alkis_beginnt,
        flaeche_alkis_amtlich_m2,
        flaeche_alkis_gis_m2,
        flaeche_schnitt_gis_m2,
        anteil_prozent,
        ist_teilflaeche_von_fs,
        status_zuordnung,
        gueltig_von,
        schnitt_geom,
        flurstueck_geom_snapshot
    )
    SELECT
        p_pacht_flaeche_id,
        gml_id,
        flurstueckskennzeichen,
        gemarkungsnummer,
        flurnummer,
        zaehler,
        nenner,
        beginnt,
        amtliche_m2,
        fs_gis_m2,
        schnitt_m2,
        anteil_pct,
        (anteil_pct < 98.0), -- Unter 98% Flächenabdeckung gilt es als echte Teilfläche des Flurstücks
        'AKTIV',
        CURRENT_DATE,
        inter_geom,
        fs_geom
    FROM gefiltert;

    GET DIAGNOSTICS v_count_inserted = ROW_COUNT;

    -- Prüfen, ob mindestens ein betroffenes Flurstück nur als Teilfläche verpachtet ist
    SELECT COALESCE(BOOL_OR(ist_teilflaeche_von_fs), FALSE)
    INTO v_has_teilflaeche
    FROM pacht.pacht_flurstueck_ref
    WHERE pacht_flaeche_id = p_pacht_flaeche_id
      AND status_zuordnung = 'AKTIV';

    UPDATE pacht.pacht_flaeche
    SET ist_teilflaeche = v_has_teilflaeche
    WHERE id = p_pacht_flaeche_id
      AND ist_teilflaeche IS DISTINCT FROM v_has_teilflaeche;

    RETURN v_count_inserted;
END;
$$;


-- 3. AFTER INSERT OR UPDATE OF geom Trigger auf pacht.pacht_flaeche
CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_after_geom_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM pacht.fn_sync_flurstueck_refs(NEW.id, 0.50);
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_after_geom_change ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_after_geom_change
AFTER INSERT OR UPDATE OF geom ON pacht.pacht_flaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_after_geom_change();


-- 4. Hilfsfunktion für das QGIS-Plugin:
--    Erzeugt eine Pachtfläche direkt aus einem oder mehreren ALKIS-Flurstücken
--    oder aus einer übergebenen WKT/EWKT-Teilflächengeometrie (optional auf Flurstück geclippt).
CREATE OR REPLACE FUNCTION pacht.fn_create_pacht_flaeche_from_alkis(
    p_vertrag_id            INTEGER,
    p_los_bezeichnung       VARCHAR,
    p_nutzungsart_code      VARCHAR,
    p_preis_pro_einheit_eur NUMERIC,
    p_flurstueck_gml_ids    TEXT[],
    p_teilflaeche_wkt       TEXT DEFAULT NULL
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_flurstuecke_geom  geometry(MultiPolygon, 25832);
    v_final_geom        geometry(MultiPolygon, 25832);
    v_new_id            INTEGER;
BEGIN
    -- Geometrie der gewählten ALKIS-Flurstücke vereinigen
    SELECT ST_Multi(ST_CollectionExtract(ST_Union(wkb_geometry), 3))
    INTO v_flurstuecke_geom
    FROM public.ax_flurstueck
    WHERE gml_id = ANY(p_flurstueck_gml_ids)
      AND endet IS NULL;

    IF v_flurstuecke_geom IS NULL AND p_teilflaeche_wkt IS NULL THEN
        RAISE EXCEPTION 'Keine gültigen aktiven ALKIS-Flurstücke für die angegebenen GML-IDs gefunden.';
    END IF;

    IF p_teilflaeche_wkt IS NOT NULL THEN
        -- Teilflächen-Zuschnitt: Auf die gewählten Flurstücke clippen (falls angegeben), sonst direkt übernehmen
        v_final_geom := ST_Multi(ST_CollectionExtract(ST_GeomFromText(p_teilflaeche_wkt, 25832), 3));
        IF v_flurstuecke_geom IS NOT NULL THEN
            v_final_geom := ST_Multi(ST_CollectionExtract(ST_Intersection(v_final_geom, v_flurstuecke_geom), 3));
        END IF;
    ELSE
        -- Ganzes Flurstück / ganze Flurstücksgruppe übernehmen
        v_final_geom := v_flurstuecke_geom;
    END IF;

    IF v_final_geom IS NULL OR ST_IsEmpty(v_final_geom) OR ST_Area(v_final_geom) < 0.50 THEN
        RAISE EXCEPTION 'Die resultierende Pachtflächen-Geometrie ist leer oder kleiner als 0.5 m².';
    END IF;

    INSERT INTO pacht.pacht_flaeche (
        vertrag_id,
        los_bezeichnung,
        nutzungsart_code,
        berechnungsmodus,
        preis_pro_einheit_eur,
        geom
    ) VALUES (
        p_vertrag_id,
        p_los_bezeichnung,
        p_nutzungsart_code,
        'HEKTARPREIS',
        p_preis_pro_einheit_eur,
        v_final_geom
    )
    RETURNING id INTO v_new_id;

    RETURN v_new_id;
END;
$$;

