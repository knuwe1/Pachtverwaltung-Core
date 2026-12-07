-- =============================================================================
-- 13: Flurstücksgliederung (Issue #90)
-- =============================================================================
-- Tabelle pacht.teilflaeche (dauerhafte Teilflächen geteilter Flurstücke, verpachtet oder unverpachtet),
-- Abgleich mit den Pachtlosen per Trigger, Übernahme des Bestands, Prüfung und View pacht.v_teilflaeche.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/gliederung.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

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

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.gliederung', 'aece1319f010b012')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
