-- =============================================================================
-- 15: Vertragsgenerator (Issue #152)
-- =============================================================================
-- Textbausteine (versioniert), Vertragsvorlagen je Vertragsart mit Abschnitten und Seitenlayout, Entwurf des
-- Vertragstexts je Vertrag und Dokumentart VERTRAGSTEXT (Endfassung als PDF, versioniert).
-- Setzt 14_vertragsarten.sql voraus. Wird vom Plugin zusätzlich zur Laufzeit angelegt
-- (core/vertragstext.py: SCHEMA_DDL); die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

CREATE TABLE IF NOT EXISTS pacht.textbaustein (
    id                  SERIAL PRIMARY KEY,
    bezeichnung         VARCHAR(150) NOT NULL,
    abschnitt_typ       VARCHAR(40) NOT NULL,              -- z. B. PACHTZINS; passt zu Vorlagen-Abschnitten
    vertragsarten       TEXT[] NOT NULL DEFAULT '{}',      -- Kürzel; leer: für alle Vertragsarten
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pacht.textbaustein_version (
    id                  SERIAL PRIMARY KEY,
    baustein_id         INTEGER NOT NULL REFERENCES pacht.textbaustein(id) ON DELETE CASCADE,
    version             INTEGER NOT NULL,
    inhalt_html         TEXT NOT NULL,
    bearbeiter          VARCHAR(255),
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (baustein_id, version)
);

CREATE TABLE IF NOT EXISTS pacht.vertragsvorlage (
    id                  SERIAL PRIMARY KEY,
    bezeichnung         VARCHAR(150) NOT NULL,
    vertragsart_code    VARCHAR(40) REFERENCES pacht.vertragsart_katalog(code) ON UPDATE CASCADE,  -- NULL: alle
    titel               VARCHAR(200),                      -- Überschrift des Vertrags, z. B. „Landpachtvertrag“
    layout              JSONB NOT NULL DEFAULT '{}'::jsonb,
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pacht.vertragsvorlage_abschnitt (
    id                  SERIAL PRIMARY KEY,
    vorlage_id          INTEGER NOT NULL REFERENCES pacht.vertragsvorlage(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    titel               VARCHAR(200) NOT NULL,
    abschnitt_typ       VARCHAR(40) NOT NULL,
    pflicht             BOOLEAN NOT NULL DEFAULT TRUE,
    nummeriert          BOOLEAN NOT NULL DEFAULT TRUE,
    standard_baustein_id INTEGER REFERENCES pacht.textbaustein(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_vorlage_abschnitt ON pacht.vertragsvorlage_abschnitt (vorlage_id, position);

CREATE TABLE IF NOT EXISTS pacht.vertragstext_entwurf (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL UNIQUE REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    vorlage_id          INTEGER REFERENCES pacht.vertragsvorlage(id) ON DELETE SET NULL,
    inhalt              JSONB NOT NULL,                    -- titel, layout, abschnitte, anlagen
    bearbeiter          VARCHAR(255),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.vertragsvorlage IS 'Vertragsgenerator (Issue #152): Vorlagen je Vertragsart mit Seitenlayout.';
COMMENT ON TABLE pacht.textbaustein IS 'Vertragsgenerator (Issue #152): Textbausteine, Inhalt versioniert.';
COMMENT ON TABLE pacht.vertragstext_entwurf IS 'Vertragsgenerator (Issue #152): bearbeitbarer Entwurf je Vertrag.';

-- Dokumentart der Endfassung (PDF), versioniert wie der Vertragsscan
INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, versioniert, symbol)
VALUES ('VERTRAGSTEXT', 'Vertragstext', 'Mit dem Vertragsgenerator erstellter Vertragstext (PDF), versioniert',
        TRUE, '📝')
ON CONFLICT (code) DO NOTHING;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.vertragstext', '7ac635bb427e574d')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
