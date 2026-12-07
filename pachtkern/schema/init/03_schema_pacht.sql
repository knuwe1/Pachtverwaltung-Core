-- ============================================================================
-- 03_schema_pacht.sql
-- Kerntabellen der Kommunalen Pachtvertrags-Fachschale im Schema 'pacht'
-- CRS: EPSG:25832
-- ============================================================================

-- 1. Pächter / Vertragsparteien (pacht.partei)
CREATE TABLE IF NOT EXISTS pacht.partei (
    id                  SERIAL PRIMARY KEY,
    partei_nr           VARCHAR(30) UNIQUE NOT NULL,       -- z.B. P-2026-001 (Debitor/Kassenzeichen)
    rolle               VARCHAR(30) NOT NULL DEFAULT 'PAECHTER'
                        CHECK (rolle IN ('PAECHTER', 'VERPAECHTER', 'BEWIRTSCHAFTER')),
    anrede              VARCHAR(30),
    nachname_oder_firma VARCHAR(255) NOT NULL,
    vorname             VARCHAR(255),
    betriebsnummer_lw   VARCHAR(50),                       -- InVeKoS / Landwirtschaftliche Betriebs-Nr.
    strasse_hausnr      VARCHAR(255),
    plz                 VARCHAR(10),
    ort                 VARCHAR(150),
    telefon             VARCHAR(50),
    email               VARCHAR(150),
    iban                VARCHAR(34),
    sepa_mandat_ref     VARCHAR(50),
    kassenzeichen_hkr   VARCHAR(50),                       -- Schnittstelle zur Stadtkasse / HKR
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    bemerkung           TEXT,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.partei IS 'Stammdaten der Pächter, Bewirtschafter (für Pflugtausch) und Verpächter inkl. HKR-Kassenzeichen.';

-- 2. Nutzungsarten- und Pachtzinskatalog (pacht.nutzungsart_katalog)
CREATE TABLE IF NOT EXISTS pacht.nutzungsart_katalog (
    code                VARCHAR(30) PRIMARY KEY,           -- z.B. ACKER, GRUENLAND, GARTEN, OEKOKONTO, SONSTIGES
    bezeichnung         VARCHAR(100) NOT NULL,
    alkis_veg_merkmal   INTEGER,                           -- Korrespondiert mit ax_landwirtschaft.vegetationsmerkmal
    standard_preis_ha   NUMERIC(10, 2) NOT NULL DEFAULT 250.00, -- Standard-Pachtpreis in EUR / Hektar / Jahr
    beschreibung        TEXT
);

INSERT INTO pacht.nutzungsart_katalog (code, bezeichnung, alkis_veg_merkmal, standard_preis_ha, beschreibung)
VALUES
    ('ACKER',      'Ackerland',                      1010, 380.00, 'Reguläres landwirtschaftliches Ackerland'),
    ('GRUENLAND',  'Grünland / Dauergrünland',       1020, 210.00, 'Wiese, Weide und Mähweide'),
    ('GARTEN',     'Gartenland / Grabeland',         1030, 500.00, 'Kleingärten, Grabelandparzellen'),
    ('OBSTBAU',    'Obstplantage / Sonderkultur',    1050, 450.00, 'Streuobstwiese oder Erwerbsobstbau'),
    ('OEKOKONTO',  'Extensivfläche / Ausgleich',     NULL,  80.00, 'Pachtfläche mit Naturschutzauflagen (kein Dünger/PSM)'),
    ('SONSTIGES',  'Sonstige Fläche / Lagerplatz',   NULL, 600.00, 'Holzlagerplatz, Wege- oder Hofanteil')
ON CONFLICT (code) DO NOTHING;

-- 3. Pachtvertrag (pacht.vertrag)
CREATE TABLE IF NOT EXISTS pacht.vertrag (
    id                      SERIAL PRIMARY KEY,
    vertragsnummer          VARCHAR(50) UNIQUE NOT NULL,   -- z.B. PV-2024-001
    version                 INTEGER NOT NULL DEFAULT 1,    -- Erhöht sich bei Vertragsnachträgen
    vorgänger_vertrag_id    INTEGER REFERENCES pacht.vertrag(id),
    paechter_id             INTEGER NOT NULL REFERENCES pacht.partei(id),
    vertragsart             VARCHAR(40) NOT NULL DEFAULT 'LANDPACHT'
                            CHECK (vertragsart IN ('LANDPACHT', 'KLEINGARTEN', 'JAGDPACHT', 'GESTATTUNG', 'SONSTIGES')),
    status                  VARCHAR(30) NOT NULL DEFAULT 'AKTIV'
                            CHECK (status IN ('ENTWURF', 'AKTIV', 'GEKUENDIGT', 'ABGELAUFEN', 'RUHEND')),
    pachtbeginn             DATE NOT NULL,
    pachtende               DATE,                          -- NULL = unbefristet
    kuendigungsfrist_monate INTEGER NOT NULL DEFAULT 6,
    auto_verlaengerung_jahre INTEGER NOT NULL DEFAULT 1,   -- 0 = keine automatische Verlängerung
    zahlungsweise           VARCHAR(20) NOT NULL DEFAULT 'JAEHRLICH'
                            CHECK (zahlungsweise IN ('JAEHRLICH', 'HALBJAEHRLICH', 'QUARTALSWEISE', 'MONATLICH')),
    faelligkeitstag         VARCHAR(20) DEFAULT '01.10.',  -- Pachtjahr i.d.R. 01.10. - 30.09. oder 01.11. - 31.10.
    pachtzins_pauschal_eur  NUMERIC(12, 2),                -- Wenn gesetzt, übersteuert dies die Einzel-Flächensumme
    aktenzeichen            VARCHAR(100),                  -- Aktenzeichen im DMS / Liegenschaftsamt
    besondere_vereinbarungen TEXT,                         -- z.B. Pflegepflichten, Knickpflege, Gewässerrandstreifen
    erstellt_am             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.vertrag IS 'Kopfdaten der kommunalen Pachtverträge inkl. Laufzeiten, Versionierung und Zahlungsmodalitäten.';

-- 4. Pachtfläche / Teilfläche / Pachtlos (pacht.pacht_flaeche)
-- Dies ist die zentrale räumliche Einheit: Ein Pachtlos kann ein ganzes Flurstück,
-- eine Teilfläche eines Flurstücks oder ein Schlag über mehrere Flurstücke sein.
CREATE TABLE IF NOT EXISTS pacht.pacht_flaeche (
    id                      SERIAL PRIMARY KEY,
    vertrag_id              INTEGER NOT NULL REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    los_bezeichnung         VARCHAR(100) NOT NULL,         -- z.B. "Los 1 - Nordacker am Mühlenbach"
    nutzungsart_code        VARCHAR(30) NOT NULL DEFAULT 'ACKER'
                            REFERENCES pacht.nutzungsart_katalog(code),
    ist_teilflaeche         BOOLEAN NOT NULL DEFAULT FALSE,-- Wird vom Trigger automatisch erkannt, wenn < 98% eines Flurstücks
    berechnungsmodus        VARCHAR(20) NOT NULL DEFAULT 'HEKTARPREIS'
                            CHECK (berechnungsmodus IN ('HEKTARPREIS', 'QM_PREIS', 'PAUSCHAL')),
    preis_pro_einheit_eur   NUMERIC(10, 2) NOT NULL DEFAULT 380.00,
    flaeche_gis_m2          NUMERIC(12, 2) NOT NULL DEFAULT 0,
    flaeche_vertrag_m2      NUMERIC(12, 2),                -- Optional manuell gerundete Vertragsfläche in m²
    pachtzins_berechnet_eur NUMERIC(12, 2) NOT NULL DEFAULT 0,
    bewirtschafter_partei_id INTEGER REFERENCES pacht.partei(id), -- Für Pflugtausch (falls != Pächter)
    auflagen                TEXT,                          -- z.B. "Kein Umbruch, 5m Gewässerrandstreifen"
    auto_alkis_clip         BOOLEAN NOT NULL DEFAULT FALSE,-- Wenn TRUE, schneidet der Trigger das Polygon auf Flurstücksgrenzen zu
    aktiv                   BOOLEAN NOT NULL DEFAULT TRUE,
    geom                    geometry(MultiPolygon, 25832) NOT NULL,
    erstellt_am             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pacht_flaeche_geom
    ON pacht.pacht_flaeche USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_pacht_flaeche_vertrag
    ON pacht.pacht_flaeche (vertrag_id);

COMMENT ON TABLE pacht.pacht_flaeche IS
'Räumliche Pachtflächen (Schläge / Teilflächen) in EPSG:25832. Verschneidet sich automatisch mit public.ax_flurstueck.';

-- 5. Flurstücks-Referenz & Verschnitt-Tabelle (pacht.pacht_flurstueck_ref)
-- Speichert die exakte Beziehung zwischen Pacht-Teilfläche und ALKIS-Flurstücken
-- inklusive Snapshot für die Historisierung bei ALKIS-Fortführungen.
CREATE TABLE IF NOT EXISTS pacht.pacht_flurstueck_ref (
    id                          SERIAL PRIMARY KEY,
    pacht_flaeche_id            INTEGER NOT NULL REFERENCES pacht.pacht_flaeche(id) ON DELETE CASCADE,
    alkis_gml_id                CHARACTER(16) NOT NULL,
    flurstueckskennzeichen      VARCHAR(20) NOT NULL,
    gemarkungsnummer            VARCHAR(4) NOT NULL,
    flurnummer                  INTEGER,
    zaehler                     INTEGER NOT NULL,
    nenner                      INTEGER,
    alkis_beginnt               CHARACTER(20) NOT NULL,
    flaeche_alkis_amtlich_m2    NUMERIC(12, 2) NOT NULL,
    flaeche_alkis_gis_m2        NUMERIC(12, 2) NOT NULL,
    flaeche_schnitt_gis_m2      NUMERIC(12, 2) NOT NULL,   -- Räumlich verschnittener Anteil dieses Flurstücks
    anteil_prozent              NUMERIC(6, 2) NOT NULL,    -- % des Flurstücks im Pachtlos
    ist_teilflaeche_von_fs      BOOLEAN NOT NULL DEFAULT FALSE,
    status_zuordnung            VARCHAR(30) NOT NULL DEFAULT 'AKTIV'
                                CHECK (status_zuordnung IN ('AKTIV', 'HISTORISCH_FORTGEFUEHRT', 'MANUELL_BEENDET')),
    gueltig_von                 DATE NOT NULL DEFAULT CURRENT_DATE,
    gueltig_bis                 DATE,
    vorgaenger_ref_id           INTEGER REFERENCES pacht.pacht_flurstueck_ref(id),
    schnitt_geom                geometry(MultiPolygon, 25832) NOT NULL,
    flurstueck_geom_snapshot    geometry(MultiPolygon, 25832) NOT NULL, -- Snapshot des ALKIS-Flurstücks zum Zuordnungszeitpunkt
    erstellt_am                 TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pacht_fs_ref_flaeche
    ON pacht.pacht_flurstueck_ref (pacht_flaeche_id);
CREATE INDEX IF NOT EXISTS idx_pacht_fs_ref_kennzeichen
    ON pacht.pacht_flurstueck_ref (flurstueckskennzeichen);
CREATE INDEX IF NOT EXISTS idx_pacht_fs_ref_aktiv
    ON pacht.pacht_flurstueck_ref (pacht_flaeche_id) WHERE status_zuordnung = 'AKTIV';

-- 6. Revisions- und Fortführungs-Protokoll (pacht.fortfuehrung_historie)
CREATE TABLE IF NOT EXISTS pacht.fortfuehrung_historie (
    id                      SERIAL PRIMARY KEY,
    vertrag_id              INTEGER NOT NULL REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    pacht_flaeche_id        INTEGER NOT NULL REFERENCES pacht.pacht_flaeche(id) ON DELETE CASCADE,
    ereignis_typ            VARCHAR(40) NOT NULL
                            CHECK (ereignis_typ IN ('KATASTER_FORTFUEHRUNG', 'NACHTRAG_FLAECHEN_AENDERUNG', 'TEILFLAECHE_ZUSCHNITT')),
    alt_flurstuecke_text    TEXT NOT NULL,                 -- z.B. "Gemarkung 1234, Flur 3, Flst. 105/2 (12.000 m²)"
    neu_flurstuecke_text    TEXT NOT NULL,                 -- z.B. "Gemarkung 1234, Flur 3, Flst. 105/4 (7.500 m²), 105/5 (4.500 m²)"
    differenz_flaeche_m2    NUMERIC(12, 2) NOT NULL DEFAULT 0,
    bearbeiter              VARCHAR(100) NOT NULL DEFAULT CURRENT_USER,
    bemerkung               TEXT,
    ausgefuehrt_am          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Persistierbare ALKIS-Flurstücksfilter / Regel-Presets (pacht.alkis_filter_preset)
-- Ermöglicht Sachbearbeitern das Speichern, Kombinieren (UND/ODER) und Wiederherstellen
-- von Attributfiltern zum Ausblenden nicht relevanter Flurstücke im ALKIS-Layer (Issue #2).
CREATE TABLE IF NOT EXISTS pacht.alkis_filter_preset (
    id                      SERIAL PRIMARY KEY,
    name                    VARCHAR(120) UNIQUE NOT NULL,  -- z.B. "Kommunales Eigentum UND Grasland"
    beschreibung            TEXT,
    combine_mode            VARCHAR(10) NOT NULL DEFAULT 'AND'
                            CHECK (combine_mode IN ('AND', 'OR')),
    rules_json              JSONB NOT NULL DEFAULT '[]'::jsonb, -- Liste der Filterregeln [{field, operator, value}, ...]
    sql_subset              TEXT NOT NULL,                 -- Fertig generierter SQL-Filterausdruck für QgsVectorLayer.setSubsetString
    ist_aktiv               BOOLEAN NOT NULL DEFAULT FALSE,-- Zuletzt aktiver Filter für automatische Wiederherstellung
    erstellt_am             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.alkis_filter_preset IS
'Gespeicherte Attribut- und Nutzungsartenfilter zum gezielten Ein-/Ausblenden von ALKIS-Flurstücken in QGIS.';

