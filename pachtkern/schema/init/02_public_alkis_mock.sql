-- ============================================================================
-- 02_public_alkis_mock.sql
-- Erstellt die NorBIT alkisimport (PostNAS) Kerntabellen im Schema 'public'
-- (falls noch kein echter alkisimport-Bestand eingespielt wurde).
-- Koordinatenreferenzsystem: EPSG:25832 (ETRS89 / UTM Zone 32N)
-- ============================================================================

-- 1. Gemarkungsschlüssel (ax_gemarkung)
CREATE TABLE IF NOT EXISTS public.ax_gemarkung (
    ogc_fid         SERIAL PRIMARY KEY,
    gml_id          CHARACTER(16) NOT NULL,
    beginnt         CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet           CHARACTER(20),
    land            VARCHAR(2) NOT NULL DEFAULT '05',
    gemarkungsnummer VARCHAR(4) NOT NULL,
    bezeichnung     VARCHAR(255) NOT NULL,
    CONSTRAINT uq_ax_gemarkung UNIQUE (land, gemarkungsnummer, beginnt)
);

-- 2. Buchungsblatt (ax_buchungsblatt)
CREATE TABLE IF NOT EXISTS public.ax_buchungsblatt (
    ogc_fid         SERIAL PRIMARY KEY,
    gml_id          CHARACTER(16) NOT NULL,
    beginnt         CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet           CHARACTER(20),
    buchungsblattkennzeichen VARCHAR(20) NOT NULL,
    blattart        INTEGER DEFAULT 1000
);

-- 3. Buchungsstelle (ax_buchungsstelle)
CREATE TABLE IF NOT EXISTS public.ax_buchungsstelle (
    ogc_fid         SERIAL PRIMARY KEY,
    gml_id          CHARACTER(16) NOT NULL,
    beginnt         CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet           CHARACTER(20),
    buchungsart     INTEGER NOT NULL DEFAULT 1100, -- 1100 = Grundstück
    laufendenummer   VARCHAR(10) NOT NULL,
    istbestandteilvon CHARACTER(16) -- -> ax_buchungsblatt.gml_id
);

-- 4. Person / Eigentümer im Kataster (ax_person)
CREATE TABLE IF NOT EXISTS public.ax_person (
    ogc_fid         SERIAL PRIMARY KEY,
    gml_id          CHARACTER(16) NOT NULL,
    beginnt         CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet           CHARACTER(20),
    nachnameoderfirma VARCHAR(255) NOT NULL,
    vorname         VARCHAR(255)
);

-- 5. Namensnummer (Verknüpfung Buchungsblatt <-> Person)
CREATE TABLE IF NOT EXISTS public.ax_namensnummer (
    ogc_fid         SERIAL PRIMARY KEY,
    gml_id          CHARACTER(16) NOT NULL,
    beginnt         CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet           CHARACTER(20),
    istbestandteilvon CHARACTER(16) NOT NULL, -- -> ax_buchungsblatt.gml_id
    benennt         CHARACTER(16) NOT NULL,   -- -> ax_person.gml_id
    laufendenummernachdin1421 VARCHAR(20)
);

-- 6. Zentrale Flurstückstabelle (ax_flurstueck nach NorBIT alkisimport)
CREATE TABLE IF NOT EXISTS public.ax_flurstueck (
    ogc_fid                 SERIAL PRIMARY KEY,
    gml_id                  CHARACTER(16) NOT NULL,
    beginnt                 CHARACTER(20) NOT NULL,
    endet                   CHARACTER(20),
    land                    VARCHAR(2) NOT NULL DEFAULT '05',
    gemarkungsnummer        VARCHAR(4) NOT NULL,
    flurnummer              INTEGER,
    zaehler                 INTEGER NOT NULL,
    nenner                  INTEGER,
    flurstueckskennzeichen  VARCHAR(20) NOT NULL,
    amtlicheflaeche         DOUBLE PRECISION NOT NULL,
    zeitpunktderentstehung  DATE,
    istgebucht              CHARACTER(16), -- -> ax_buchungsstelle.gml_id
    zeigtauf                VARCHAR(255)[],
    eigentuemer_cache       TEXT,          -- Vorberechneter Eigentümer-String für schnelle Filterung
    nutzungsarten_cache     TEXT,          -- Vorberechnete ALKIS-Nutzungsart(en) (z.B. Grasland / Grünland, Ackerland)
    wkb_geometry            geometry(MultiPolygon, 25832) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_geom
    ON public.ax_flurstueck USING GIST (wkb_geometry);
CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_kennzeichen
    ON public.ax_flurstueck (flurstueckskennzeichen);
CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_gml_id
    ON public.ax_flurstueck (gml_id);
CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_aktuell
    ON public.ax_flurstueck (flurstueckskennzeichen) WHERE endet IS NULL;

-- 7. Flurstückshistorie / Nachfolger-Beziehungen (alkisimport kompatibel)
CREATE TABLE IF NOT EXISTS public.ax_flurstueck_historie (
    id                      SERIAL PRIMARY KEY,
    vorgaenger_gml_id       CHARACTER(16) NOT NULL,
    vorgaenger_kennzeichen  VARCHAR(20) NOT NULL,
    nachfolger_gml_id       CHARACTER(16) NOT NULL,
    nachfolger_kennzeichen  VARCHAR(20) NOT NULL,
    fortfuehrungsdatum      DATE NOT NULL DEFAULT CURRENT_DATE,
    anlass                  VARCHAR(100) DEFAULT 'Zerlegung / Fortführung'
);

-- 8. Tatsächliche Nutzung - Landwirtschaft (ax_landwirtschaft)
CREATE TABLE IF NOT EXISTS public.ax_landwirtschaft (
    ogc_fid                 SERIAL PRIMARY KEY,
    gml_id                  CHARACTER(16) NOT NULL,
    beginnt                 CHARACTER(20) NOT NULL DEFAULT '2015-01-01T00:00:00Z',
    endet                   CHARACTER(20),
    vegetationsmerkmal      INTEGER, -- 1010=Ackerland, 1020=Grünland, 1030=Gartenland, 1040=Weingarten, 1050=Obstplantage
    name                    VARCHAR(255),
    wkb_geometry            geometry(MultiPolygon, 25832) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ax_landwirtschaft_geom
    ON public.ax_landwirtschaft USING GIST (wkb_geometry);

CREATE INDEX IF NOT EXISTS idx_ax_buchungsblatt_gml
    ON public.ax_buchungsblatt (gml_id) WHERE endet IS NULL;
CREATE INDEX IF NOT EXISTS idx_ax_buchungsstelle_gml
    ON public.ax_buchungsstelle (gml_id) WHERE endet IS NULL;
CREATE INDEX IF NOT EXISTS idx_ax_namensnummer_best
    ON public.ax_namensnummer (istbestandteilvon) WHERE endet IS NULL;
CREATE INDEX IF NOT EXISTS idx_ax_person_gml
    ON public.ax_person (gml_id) WHERE endet IS NULL;

-- 9. Hilfsprozedur zur Aktualisierung der vorberechneten Eigentümer- und Nutzungsarten-Caches
CREATE OR REPLACE FUNCTION public.fn_refresh_alkis_flurstueck_caches()
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN
    -- 1. Eigentümer-Cache aus Buchungsstelle -> Buchungsblatt -> Namensnummer -> Person aktualisieren
    UPDATE public.ax_flurstueck f
    SET eigentuemer_cache = COALESCE(eig.eigentuemer_alkis, 'Unbekannt / Mehrere')
    FROM (
        SELECT
            f_inner.ogc_fid,
            STRING_AGG(
                DISTINCT (p.nachnameoderfirma || COALESCE(', ' || p.vorname, '')),
                ' / '
            ) AS eigentuemer_alkis
        FROM public.ax_flurstueck f_inner
        LEFT JOIN public.ax_buchungsstelle bs
            ON bs.gml_id = f_inner.istgebucht AND bs.endet IS NULL
        LEFT JOIN public.ax_buchungsblatt bb
            ON bb.gml_id = bs.istbestandteilvon AND bb.endet IS NULL
        LEFT JOIN public.ax_namensnummer nn
            ON nn.istbestandteilvon = bb.gml_id AND nn.endet IS NULL
        LEFT JOIN public.ax_person p
            ON p.gml_id = nn.benennt AND p.endet IS NULL
        WHERE f_inner.endet IS NULL
        GROUP BY f_inner.ogc_fid
    ) eig
    WHERE f.ogc_fid = eig.ogc_fid;

    -- 2. Nutzungsarten-Cache räumlich aus public.ax_landwirtschaft (Ackerland / Grünland / Grasland etc.) berechnen
    UPDATE public.ax_flurstueck f
    SET nutzungsarten_cache = COALESCE(lw.nutzungsarten_alkis, 'Sonstige Fläche / Siedlung / Wald')
    FROM (
        SELECT
            f_inner.ogc_fid,
            STRING_AGG(
                DISTINCT CASE l.vegetationsmerkmal
                    WHEN 1010 THEN 'Ackerland (1010)'
                    WHEN 1020 THEN 'Grasland / Grünland (1020)'
                    WHEN 1030 THEN 'Gartenland (1030)'
                    WHEN 1040 THEN 'Weingarten (1040)'
                    WHEN 1050 THEN 'Obstplantage / Streuobst (1050)'
                    WHEN 1200 THEN 'Landwirtschaftliche Betriebsfläche / Brachland (1200)'
                    ELSE 'Landwirtschaft (' || COALESCE(l.vegetationsmerkmal::text, 'unbestimmt') || ')'
                END,
                ', '
            ) AS nutzungsarten_alkis
        FROM public.ax_flurstueck f_inner
        LEFT JOIN public.ax_landwirtschaft l
            ON l.endet IS NULL
           AND f_inner.wkb_geometry && l.wkb_geometry
           AND ST_Intersects(f_inner.wkb_geometry, l.wkb_geometry)
           AND NOT ST_Touches(f_inner.wkb_geometry, l.wkb_geometry)
        WHERE f_inner.endet IS NULL
        GROUP BY f_inner.ogc_fid
    ) lw
    WHERE f.ogc_fid = lw.ogc_fid;
END;
$$;

CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_eigentuemer_cache
    ON public.ax_flurstueck (eigentuemer_cache) WHERE endet IS NULL;
CREATE INDEX IF NOT EXISTS idx_ax_flurstueck_nutzungsarten_cache
    ON public.ax_flurstueck (nutzungsarten_cache) WHERE endet IS NULL;

-- 10. Komfort-View für aktuelle Flurstücke inkl. Gemarkungsname, Zähler/Nenner-Format, Eigentümer & Nutzungsart
CREATE OR REPLACE VIEW public.v_alkis_flurstuecke_aktuell AS
SELECT
    f.ogc_fid,
    f.gml_id,
    f.beginnt,
    f.land,
    f.gemarkungsnummer,
    COALESCE(g.bezeichnung, 'Gemarkung ' || f.gemarkungsnummer) AS gemarkung_name,
    COALESCE(f.flurnummer, 0) AS flurnummer,
    f.zaehler,
    f.nenner,
    CASE
        WHEN f.nenner IS NOT NULL AND f.nenner > 0 THEN f.zaehler::text || '/' || f.nenner::text
        ELSE f.zaehler::text
    END AS flurstuecksnummer_kurz,
    f.flurstueckskennzeichen,
    f.amtlicheflaeche,
    ROUND(ST_Area(f.wkb_geometry)::numeric, 2) AS gis_flaeche_m2,
    COALESCE(
        f.eigentuemer_cache,
        eig.eigentuemer_alkis,
        'Unbekannt / Mehrere'
    ) AS eigentuemer_alkis,
    f.wkb_geometry,
    COALESCE(
        f.nutzungsarten_cache,
        'Sonstige Fläche / Siedlung / Wald'
    ) AS nutzungsarten_alkis
FROM public.ax_flurstueck f
LEFT JOIN public.ax_gemarkung g
    ON g.land = f.land AND g.gemarkungsnummer = f.gemarkungsnummer AND g.endet IS NULL
LEFT JOIN LATERAL (
    SELECT STRING_AGG(
        DISTINCT (p.nachnameoderfirma || COALESCE(', ' || p.vorname, '')),
        ' / '
    ) AS eigentuemer_alkis
    FROM public.ax_buchungsstelle bs
    JOIN public.ax_buchungsblatt bb ON bb.gml_id = bs.istbestandteilvon AND bb.endet IS NULL
    JOIN public.ax_namensnummer nn ON nn.istbestandteilvon = bb.gml_id AND nn.endet IS NULL
    JOIN public.ax_person p ON p.gml_id = nn.benennt AND p.endet IS NULL
    WHERE f.eigentuemer_cache IS NULL
      AND bs.gml_id = f.istgebucht
      AND bs.endet IS NULL
) eig ON (f.eigentuemer_cache IS NULL)
WHERE f.endet IS NULL;

