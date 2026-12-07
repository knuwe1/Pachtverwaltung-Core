-- ============================================================================
-- 06_seed_demo_data.sql
-- Spielt einen realistischen kommunalen Testbestand in EPSG:25832 (UTM 32N) ein:
-- - Gemarkung 1245 "Musterstadt-Nord", Flur 3
-- - Kommunale Eigentumsflurstücke im Schema public (ax_flurstueck)
-- - 3 Pächter & 3 aktive Pachtverträge im Schema pacht
-- - Szenario 1: Ganzes Flurstück verpachtet (Flst. 101/0)
-- - Szenario 2: Teilflächen-Verpachtung! Großes Flurstück 102/0 (40.000 m²) ist
--               in zwei Pachtlose (Nord-Acker & Süd-Grünland) an zwei verschiedene
--               Landwirte verpachtet.
-- - Szenario 3: Aktiver ALKIS-Fortführungsfall! Flurstück 103/1 war verpachtet,
--               wurde durch das Katasteramt aber in 103/2 und 103/3 geteilt
--               (103/1 hat endet IS NOT NULL, 103/2 und 103/3 haben endet IS NULL).
-- ============================================================================

-- 1. Gemarkung & Eigentümer (Kommune Musterstadt) in public anlegen
INSERT INTO public.ax_gemarkung (gml_id, beginnt, land, gemarkungsnummer, bezeichnung)
VALUES ('DE_GEM_05_001245', '2015-01-01T00:00:00Z', '05', '1245', 'Musterstadt-Nord')
ON CONFLICT DO NOTHING;

INSERT INTO public.ax_person (gml_id, beginnt, nachnameoderfirma, vorname)
VALUES ('DE_PER_KOMMUNE01', '2015-01-01T00:00:00Z', 'Stadt Musterstadt (Liegenschaftsamt)', NULL)
ON CONFLICT DO NOTHING;

INSERT INTO public.ax_buchungsblatt (gml_id, beginnt, buchungsblattkennzeichen, blattart)
VALUES ('DE_BBL_051245001', '2015-01-01T00:00:00Z', '051245-000123', 1000)
ON CONFLICT DO NOTHING;

INSERT INTO public.ax_namensnummer (gml_id, beginnt, istbestandteilvon, benennt, laufendenummernachdin1421)
VALUES ('DE_NNR_051245001', '2015-01-01T00:00:00Z', 'DE_BBL_051245001', 'DE_PER_KOMMUNE01', '0001')
ON CONFLICT DO NOTHING;

INSERT INTO public.ax_buchungsstelle (gml_id, beginnt, buchungsart, laufendenummer, istbestandteilvon)
VALUES ('DE_BST_051245001', '2015-01-01T00:00:00Z', 1100, '0001', 'DE_BBL_051245001')
ON CONFLICT DO NOTHING;


-- 2. ALKIS-Flurstücke in EPSG:25832 (Raum Westfalen / Rheinland, Ostwert ~405000, Nordwert ~5755000)
-- Flurstück 101: 200m x 150m = 30.000 m² (3,0 ha)
INSERT INTO public.ax_flurstueck (
    gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer, zaehler, nenner,
    flurstueckskennzeichen, amtlicheflaeche, zeitpunktderentstehung, istgebucht, wkb_geometry
) VALUES (
    'DEALKS0000000101', '2018-01-01T00:00:00Z', NULL, '05', '1245', 3, 101, NULL,
    '05124500300101______', 30000.0, '2018-01-01', 'DE_BST_051245001',
    ST_Multi(ST_GeomFromText('POLYGON((405000 5755000, 405200 5755000, 405200 5755150, 405000 5755150, 405000 5755000))', 25832))
);

-- Flurstück 102: 200m x 200m = 40.000 m² (4,0 ha) -> Wird als 2 Teilflächen verpachtet!
INSERT INTO public.ax_flurstueck (
    gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer, zaehler, nenner,
    flurstueckskennzeichen, amtlicheflaeche, zeitpunktderentstehung, istgebucht, wkb_geometry
) VALUES (
    'DEALKS0000000102', '2018-01-01T00:00:00Z', NULL, '05', '1245', 3, 102, NULL,
    '05124500300102______', 40000.0, '2018-01-01', 'DE_BST_051245001',
    ST_Multi(ST_GeomFromText('POLYGON((405200 5755000, 405400 5755000, 405400 5755200, 405200 5755200, 405200 5755000))', 25832))
);

-- Flurstück 103/1: 200m x 150m = 30.000 m² (3,0 ha) -> Zunächst aktiv beim Anlegen des Pachtvertrags
INSERT INTO public.ax_flurstueck (
    gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer, zaehler, nenner,
    flurstueckskennzeichen, amtlicheflaeche, zeitpunktderentstehung, istgebucht, wkb_geometry
) VALUES (
    'DEALKS0000001031', '2018-01-01T00:00:00Z', NULL, '05', '1245', 3, 103, 1,
    '051245003001030001__', 30000.0, '2018-01-01', 'DE_BST_051245001',
    ST_Multi(ST_GeomFromText('POLYGON((405400 5755000, 405600 5755000, 405600 5755150, 405400 5755150, 405400 5755000))', 25832))
);

-- Flurstück 104: 150m x 150m = 22.500 m² (2,25 ha) -> Noch unverpachtetes Reserve-Flurstück der Kommune
INSERT INTO public.ax_flurstueck (
    gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer, zaehler, nenner,
    flurstueckskennzeichen, amtlicheflaeche, zeitpunktderentstehung, istgebucht, wkb_geometry
) VALUES (
    'DEALKS0000000104', '2018-01-01T00:00:00Z', NULL, '05', '1245', 3, 104, NULL,
    '05124500300104______', 22500.0, '2018-01-01', 'DE_BST_051245001',
    ST_Multi(ST_GeomFromText('POLYGON((405000 5755150, 405150 5755150, 405150 5755300, 405000 5755300, 405000 5755150))', 25832))
);

-- Tatsächliche Nutzung (ax_landwirtschaft)
INSERT INTO public.ax_landwirtschaft (gml_id, vegetationsmerkmal, name, wkb_geometry)
VALUES
    ('DEALKS_LW_000001', 1010, 'Ackerland Mühlenfeld', ST_Multi(ST_GeomFromText('POLYGON((405000 5755000, 405600 5755000, 405600 5755100, 405000 5755100, 405000 5755000))', 25832))),
    ('DEALKS_LW_000002', 1020, 'Grünland Mühlenbach', ST_Multi(ST_GeomFromText('POLYGON((405000 5755100, 405600 5755100, 405600 5755300, 405000 5755300, 405000 5755100))', 25832)));


-- 3. Pächter in pacht.partei anlegen
INSERT INTO pacht.partei (
    partei_nr, rolle, anrede, nachname_oder_firma, vorname, betriebsnummer_lw,
    strasse_hausnr, plz, ort, telefon, email, iban, kassenzeichen_hkr
) VALUES
    ('P-2026-001', 'PAECHTER', 'Herr', 'Hof Schulze-Berge GbR', 'Heinrich', '276-05-112233',
     'Dorfstraße 14', '48143', 'Musterstadt', '0251-123456', 'kontakt@hof-schulze-berge.de',
     'DE89370400440532013000', 'KZ-8800-101'),
    ('P-2026-002', 'PAECHTER', 'Frau', 'Ökohof Brinkmann', 'Katharina', '276-05-445566',
     'Mühlenweg 8', '48145', 'Musterstadt', '0251-654321', 'info@oekohof-brinkmann.de',
     'DE44500105175407324931', 'KZ-8800-102'),
    ('P-2026-003', 'PAECHTER', 'Herr', 'Westhoff Agrar KG', 'Markus', '276-05-778899',
     'Feldmark 3', '48147', 'Musterstadt', '0251-998877', 'office@westhoff-agrar.de',
     'DE12500105170648489890', 'KZ-8800-103');


-- 4. Pachtverträge in pacht.vertrag anlegen
INSERT INTO pacht.vertrag (
    vertragsnummer, paechter_id, vertragsart, status,
    pachtbeginn, pachtende, kuendigungsfrist_monate, auto_verlaengerung_jahre,
    aktenzeichen, besondere_vereinbarungen
) VALUES
    ('PV-2024-001', 1, 'LANDPACHT', 'AKTIV', '2024-10-01', '2030-09-30', 6, 1,
     'AZ-23.4-2024-01', 'Reguläre Ackerpacht. Knickpflege an der Westgrenze durch Pächter.'),
    ('PV-2025-002', 2, 'LANDPACHT', 'AKTIV', '2025-10-01', '2035-09-30', 12, 1,
     'AZ-23.4-2025-02', 'Extensiv-Grünland im Uferbereich. Kein Einsatz von Pflanzenschutzmitteln.'),
    ('PV-2023-003', 3, 'LANDPACHT', 'AKTIV', '2023-10-01', '2029-09-30', 6, 1,
     'AZ-23.4-2023-03', 'Ackerpacht Ostfeld (betroffen von aktueller Katasterfortführung).');


-- 5. Pachtflächen / Teilflächen anlegen (löst automatisch den Verschnitt-Trigger aus!)

-- Vertrag 1 (Hof Schulze-Berge):
-- Los 1a: Ganzes Flurstück 101 (3,0 ha)
-- Los 1b: Südliche Teilfläche von Flurstück 102 (200m x 120m = 2,4 ha = 60% von Flst. 102)
INSERT INTO pacht.pacht_flaeche (
    vertrag_id, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur, auflagen, geom
) VALUES
    (1, 'Los 1a - Westacker (Flst. 101 ganz)', 'ACKER', 'HEKTARPREIS', 400.00, NULL,
     ST_Multi(ST_GeomFromText('POLYGON((405000 5755000, 405200 5755000, 405200 5755150, 405000 5755150, 405000 5755000))', 25832))),
    (1, 'Los 1b - Mittelacker Süd (Teilfläche Flst. 102)', 'ACKER', 'HEKTARPREIS', 380.00,
     'Südliche Teilfläche bis zum Wirtschaftsweg',
     ST_Multi(ST_GeomFromText('POLYGON((405200 5755000, 405400 5755000, 405400 5755120, 405200 5755120, 405200 5755000))', 25832)));

-- Vertrag 2 (Ökohof Brinkmann):
-- Los 2a: Nördliche Teilfläche von Flurstück 102 (200m x 80m = 1,6 ha = 40% von Flst. 102)
INSERT INTO pacht.pacht_flaeche (
    vertrag_id, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur, auflagen, geom
) VALUES
    (2, 'Los 2a - Uferwiese Nord (Teilfläche Flst. 102)', 'OEKOKONTO', 'HEKTARPREIS', 120.00,
     'Mahd erst ab 15. Juni, keine Düngung',
     ST_Multi(ST_GeomFromText('POLYGON((405200 5755120, 405400 5755120, 405400 5755200, 405200 5755200, 405200 5755120))', 25832)));

-- Vertrag 3 (Westhoff Agrar KG):
-- Los 3a: Liegt auf Flurstück 103/1 (3,0 ha)
INSERT INTO pacht.pacht_flaeche (
    vertrag_id, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur, auflagen, geom
) VALUES
    (3, 'Los 3a - Ostfeld (Flst. 103/1)', 'ACKER', 'HEKTARPREIS', 390.00, NULL,
     ST_Multi(ST_GeomFromText('POLYGON((405400 5755000, 405600 5755000, 405600 5755150, 405400 5755150, 405400 5755000))', 25832)));

-- Jahrespacht am Vertrag (gilt ohne Pachtzinsberechnung, Standard seit Issue #91): Summe der Lose
UPDATE pacht.vertrag v SET pachtzins_pauschal_eur = s.summe
FROM (SELECT vertrag_id, ROUND(SUM(pachtzins_berechnet_eur), 2) AS summe FROM pacht.pacht_flaeche GROUP BY vertrag_id) s
WHERE s.vertrag_id = v.id;


-- 6. JETZT SIMULIEREN WIR EINE ALKIS-FORTFÜHRUNG (NBA-Einspielung durch alkisimport):
--    Flurstück 103/1 wird durch das Katasteramt zum 15.09.2026 beendet (endet IS NOT NULL)
--    und in zwei neue Flurstücke 103/2 (Westteil, 120m x 150m = 18.000 m²) und
--    103/3 (Ostteil, 80m x 150m = 12.000 m²) zerlegt!
UPDATE public.ax_flurstueck
SET endet = '2026-09-15T00:00:00Z'
WHERE gml_id = 'DEALKS0000001031';

INSERT INTO public.ax_flurstueck (
    gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer, zaehler, nenner,
    flurstueckskennzeichen, amtlicheflaeche, zeitpunktderentstehung, istgebucht, wkb_geometry
) VALUES
    (
        'DEALKS0000001032', '2026-09-15T00:00:00Z', NULL, '05', '1245', 3, 103, 2,
        '051245003001030002__', 18000.0, '2026-09-15', 'DE_BST_051245001',
        ST_Multi(ST_GeomFromText('POLYGON((405400 5755000, 405520 5755000, 405520 5755150, 405400 5755150, 405400 5755000))', 25832))
    ),
    (
        'DEALKS0000001033', '2026-09-15T00:00:00Z', NULL, '05', '1245', 3, 103, 3,
        '051245003001030003__', 12000.0, '2026-09-15', 'DE_BST_051245001',
        ST_Multi(ST_GeomFromText('POLYGON((405520 5755000, 405600 5755000, 405600 5755150, 405520 5755150, 405520 5755000))', 25832))
    );

INSERT INTO public.ax_flurstueck_historie (
    vorgaenger_gml_id, vorgaenger_kennzeichen, nachfolger_gml_id, nachfolger_kennzeichen, fortfuehrungsdatum, anlass
) VALUES
    ('DEALKS0000001031', '051245003001030001__', 'DEALKS0000001032', '051245003001030002__', '2026-09-15', 'Flurstückszerlegung'),
    ('DEALKS0000001031', '051245003001030001__', 'DEALKS0000001033', '051245003001030003__', '2026-09-15', 'Flurstückszerlegung');

-- 7. Vorberechnete ALKIS-Caches (Eigentümer & Nutzungsart) aktualisieren
SELECT public.fn_refresh_alkis_flurstueck_caches();

-- 8. Standard-Filtervorlagen (Issue #2 Akzeptanzkriterien 1-4) anlegen
INSERT INTO pacht.alkis_filter_preset (name, beschreibung, combine_mode, rules_json, sql_subset, ist_aktiv)
VALUES
    (
        '1. Nur Eigentum Kommune',
        'Zeigt ausschließlich Flurstücke im Eigentum der Kommune/Gemeinde/Stadt an (AC 1).',
        'AND',
        '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}]'::jsonb,
        '"eigentuemer_alkis" ILIKE ''%Gemeinde%''',
        FALSE
    ),
    (
        '2. Nur Nutzungsart Grasland',
        'Zeigt ausschließlich Flurstücke mit der ALKIS-Nutzungsart Grasland / Grünland (1020) an (AC 2).',
        'AND',
        '[{"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
        '"nutzungsarten_alkis" ILIKE ''%Grasland%''',
        FALSE
    ),
    (
        '3. Eigentum Kommune UND Grasland',
        'Kombination (UND): Nur Flurstücke im Eigentum der Kommune, die zugleich Grasland sind (AC 3).',
        'AND',
        '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}, {"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
        '("eigentuemer_alkis" ILIKE ''%Gemeinde%'') AND ("nutzungsarten_alkis" ILIKE ''%Grasland%'')',
        FALSE
    ),
    (
        '4. Eigentum Kommune ODER Grasland',
        'Kombination (ODER): Alle Flurstücke im Eigentum der Kommune oder mit Nutzungsart Grasland (AC 4).',
        'OR',
        '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}, {"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
        '("eigentuemer_alkis" ILIKE ''%Gemeinde%'') OR ("nutzungsarten_alkis" ILIKE ''%Grasland%'')',
        FALSE
    )
ON CONFLICT (name) DO NOTHING;

