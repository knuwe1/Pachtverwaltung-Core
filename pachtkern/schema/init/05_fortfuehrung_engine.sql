-- ============================================================================
-- 05_fortfuehrung_engine.sql
-- Views und PL/pgSQL-Funktionen für:
-- 1. Übersicht der Pachtverträge & Pachtflächen (für QGIS & Fachschale)
-- 2. Erkennung von ALKIS-Fortführungen (untergegangene/geteilte Flurstücke)
-- 3. Räumliches Nachfolger-Matching & geführte Übernahme in den Vertragsbestand
-- 4. Prüfung auf räumliche Doppelverpachtung (Überlappung aktiver Pachtlose)
-- ============================================================================

-- 1. Zentrale Übersicht-View für Pachtflächen (ideal als Haupt-Layer in QGIS)
CREATE OR REPLACE VIEW pacht.v_pacht_flaechen_uebersicht AS
SELECT
    pf.id AS pacht_flaeche_id,
    pf.vertrag_id,
    v.vertragsnummer,
    v.status AS vertragsstatus,
    v.vertragsart,
    v.pachtbeginn,
    v.pachtende,
    p.id AS paechter_id,
    p.partei_nr AS paechter_nr,
    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
    p.ort AS paechter_ort,
    pf.los_bezeichnung,
    pf.nutzungsart_code,
    nk.bezeichnung AS nutzungsart_bezeichnung,
    pf.ist_teilflaeche,
    pf.berechnungsmodus,
    pf.preis_pro_einheit_eur,
    pf.flaeche_gis_m2,
    ROUND((pf.flaeche_gis_m2 / 10000.0)::numeric, 4) AS flaeche_gis_ha,
    pf.flaeche_vertrag_m2,
    pf.pachtzins_berechnet_eur,
    COALESCE(
        STRING_AGG(
            DISTINCT (
                'Flur ' || COALESCE(r.flurnummer::text, '-') || ' Flst. ' ||
                r.zaehler::text || COALESCE('/' || r.nenner::text, '') ||
                CASE WHEN r.ist_teilflaeche_von_fs THEN ' (Teilfl. ' || r.anteil_prozent || '%)' ELSE '' END
            ),
            ', '
        ) FILTER (WHERE r.status_zuordnung = 'AKTIV'),
        'Keine aktiven Flurstücke'
    ) AS betroffene_flurstuecke,
    COUNT(r.id) FILTER (WHERE r.status_zuordnung = 'AKTIV') AS anzahl_flurstuecke,
    BOOL_OR(
        r.status_zuordnung = 'AKTIV' AND (
            ax.ogc_fid IS NULL OR ax.endet IS NOT NULL
        )
    ) AS hat_alkis_fortfuehrung,
    pf.auflagen,
    pf.aktiv,
    pf.geom
FROM pacht.pacht_flaeche pf
JOIN pacht.vertrag v ON v.id = pf.vertrag_id
JOIN pacht.partei p ON p.id = v.paechter_id
LEFT JOIN pacht.nutzungsart_katalog nk ON nk.code = pf.nutzungsart_code
LEFT JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
LEFT JOIN public.ax_flurstueck ax ON ax.gml_id = r.alkis_gml_id AND ax.beginnt = r.alkis_beginnt
GROUP BY
    pf.id, v.id, p.id, nk.bezeichnung;


-- 2. Detektions-View: Welche aktiven Flurstücks-Referenzen in Verträgen sind
--    durch eine ALKIS-Fortführung (endet IS NOT NULL) untergegangen und welche
--    neuen Flurstücke liegen heute räumlich unter diesem Pachtlos?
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
    -- Räumlich ermittelte Nachfolge-Flurstücke im aktuellen ALKIS-Bestand (endet IS NULL)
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
JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id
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


-- 3. Prozedur zur geführten Übernahme einer ALKIS-Fortführung für eine Pachtfläche:
--    - Setzt die untergegangenen Flurstücks-Referenzen auf 'HISTORISCH_FORTGEFUEHRT' (inkl. gueltig_bis)
--    - Berechnet die neuen aktiven Flurstücks-Referenzen gegen den aktuellen ALKIS-Bestand
--    - Schreibt einen revisionssicheren Eintrag in pacht.fortfuehrung_historie
CREATE OR REPLACE FUNCTION pacht.fn_resolve_alkis_fortfuehrung(
    p_pacht_flaeche_id  INTEGER,
    p_bearbeiter        VARCHAR DEFAULT 'Sachbearbeitung (QGIS)',
    p_bemerkung         TEXT DEFAULT 'Katasterfortführung übernommen'
)
RETURNS TABLE (
    historisierte_refs INTEGER,
    neue_aktive_refs   INTEGER,
    alt_flurstuecke    TEXT,
    neu_flurstuecke    TEXT,
    flaechen_diff_m2   NUMERIC
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_vertrag_id        INTEGER;
    v_alt_text          TEXT;
    v_neu_text          TEXT;
    v_alt_summe_m2      NUMERIC(12, 2);
    v_neu_summe_m2      NUMERIC(12, 2);
    v_hist_count        INTEGER := 0;
    v_neu_count         INTEGER := 0;
BEGIN
    SELECT vertrag_id INTO v_vertrag_id
    FROM pacht.pacht_flaeche
    WHERE id = p_pacht_flaeche_id;

    IF v_vertrag_id IS NULL THEN
        RAISE EXCEPTION 'Pachtfläche mit ID % existiert nicht.', p_pacht_flaeche_id;
    END IF;

    -- 1. Alten Stand als lesbaren Text und Summe für das Audit-Log erfassen
    SELECT
        COALESCE(
            STRING_AGG(
                'Flur ' || COALESCE(flurnummer::text, '-') || ' Flst. ' ||
                zaehler::text || COALESCE('/' || nenner::text, '') ||
                ' (' || flaeche_schnitt_gis_m2 || ' m²)',
                ', ' ORDER BY zaehler, nenner
            ),
            '-'
        ),
        COALESCE(SUM(flaeche_schnitt_gis_m2), 0)
    INTO v_alt_text, v_alt_summe_m2
    FROM pacht.pacht_flurstueck_ref
    WHERE pacht_flaeche_id = p_pacht_flaeche_id
      AND status_zuordnung = 'AKTIV';

    -- 2. Untergegangene Flurstücke historisieren (nicht löschen!)
    UPDATE pacht.pacht_flurstueck_ref r
    SET status_zuordnung = 'HISTORISCH_FORTGEFUEHRT',
        gueltig_bis = CURRENT_DATE
    FROM public.ax_flurstueck ax
    WHERE r.pacht_flaeche_id = p_pacht_flaeche_id
      AND r.status_zuordnung = 'AKTIV'
      AND ax.gml_id = r.alkis_gml_id
      AND ax.beginnt = r.alkis_beginnt
      AND ax.endet IS NOT NULL;

    GET DIAGNOSTICS v_hist_count = ROW_COUNT;

    -- 3. Aktive Referenzen mit aktuellem ALKIS-Bestand (endet IS NULL) neu synchronisieren
    v_neu_count := pacht.fn_sync_flurstueck_refs(p_pacht_flaeche_id, 0.50);

    -- 4. Neuen Stand als Text und Summe abfragen
    SELECT
        COALESCE(
            STRING_AGG(
                'Flur ' || COALESCE(flurnummer::text, '-') || ' Flst. ' ||
                zaehler::text || COALESCE('/' || nenner::text, '') ||
                ' (' || flaeche_schnitt_gis_m2 || ' m²)',
                ', ' ORDER BY zaehler, nenner
            ),
            '-'
        ),
        COALESCE(SUM(flaeche_schnitt_gis_m2), 0)
    INTO v_neu_text, v_neu_summe_m2
    FROM pacht.pacht_flurstueck_ref
    WHERE pacht_flaeche_id = p_pacht_flaeche_id
      AND status_zuordnung = 'AKTIV';

    -- 5. Revisions-Eintrag schreiben
    INSERT INTO pacht.fortfuehrung_historie (
        vertrag_id,
        pacht_flaeche_id,
        ereignis_typ,
        alt_flurstuecke_text,
        neu_flurstuecke_text,
        differenz_flaeche_m2,
        bearbeiter,
        bemerkung
    ) VALUES (
        v_vertrag_id,
        p_pacht_flaeche_id,
        'KATASTER_FORTFUEHRUNG',
        v_alt_text,
        v_neu_text,
        (v_neu_summe_m2 - v_alt_summe_m2),
        p_bearbeiter,
        p_bemerkung
    );

    RETURN QUERY SELECT
        v_hist_count,
        v_neu_count,
        v_alt_text,
        v_neu_text,
        (v_neu_summe_m2 - v_alt_summe_m2);
END;
$$;


-- 4. Qualitäts-View: Prüft auf unbeabsichtigte räumliche Überlappung (Doppelverpachtung)
--    zwischen zwei aktiven Pachtflächen (Toleranz > 1.0 m² gegen Digitalisierungs-Unschärfen)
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
  AND ST_Area(ST_Intersection(a.geom, b.geom)) > 1.00;

