-- =============================================================================
-- Dokumentenverwaltung & Stammdaten (Issue #17)
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/dokumente.py: SCHEMA_DDL),
-- damit auch bestehende Installationen ohne Neuinitialisierung funktionieren.
-- =============================================================================

-- 1. Allgemeine Einstellungen als Schlüssel/Wert (z. B. Dokumentablage)
CREATE TABLE IF NOT EXISTS pacht.einstellung (
    schluessel          VARCHAR(100) PRIMARY KEY,          -- z.B. dokument.ablage, dokument.ablage_pfad
    wert                TEXT,
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.einstellung IS
'Konfigurierbare Stammdaten/Einstellungen der Fachschale als Schlüssel-Wert-Paare (erweiterbar).';

INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('dokument.ablage', 'DB'), ('dokument.ablage_pfad', '')
ON CONFLICT (schluessel) DO NOTHING;

-- 2. Ersteller von Dokumenten (Sachbearbeiter / Dienststelle)
CREATE TABLE IF NOT EXISTS pacht.ersteller (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(150) NOT NULL,             -- z.B. "Max Mustermann"
    dienststelle        VARCHAR(200),                      -- z.B. "Liegenschaftsamt"
    telefon             VARCHAR(50),
    email               VARCHAR(150),
    ist_standard        BOOLEAN NOT NULL DEFAULT FALSE,    -- Vorauswahl beim Erzeugen von Dokumenten
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ersteller_standard
    ON pacht.ersteller (ist_standard) WHERE ist_standard;

-- 3. Dokumentarten (erweiterbar)
CREATE TABLE IF NOT EXISTS pacht.dokument_art (
    code                VARCHAR(30) PRIMARY KEY,           -- z.B. LAGEPLAN, VERTRAG_SCAN, KUENDIGUNG
    bezeichnung         VARCHAR(100) NOT NULL,
    beschreibung        TEXT
);

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung)
VALUES ('LAGEPLAN', 'Lageplan', 'Automatisch erzeugter Lageplan der Vertragsflurstücke (DIN A4, SVG)')
ON CONFLICT (code) DO NOTHING;

-- 4. Dokumente am Pachtvertrag
CREATE TABLE IF NOT EXISTS pacht.dokument (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    dokument_art_code   VARCHAR(30) NOT NULL REFERENCES pacht.dokument_art(code),
    titel               VARCHAR(255) NOT NULL,
    dateiname           VARCHAR(255) NOT NULL,
    mime_type           VARCHAR(100) NOT NULL,
    ablage              VARCHAR(20) NOT NULL DEFAULT 'DB'
                        CHECK (ablage IN ('DB', 'DATEISYSTEM')),
    inhalt              BYTEA,                             -- bei Ablage DB
    dateipfad           TEXT,                              -- bei Ablage DATEISYSTEM
    groesse_bytes       BIGINT NOT NULL DEFAULT 0,
    blatt_nr            INTEGER,
    blatt_anzahl        INTEGER,
    ersteller           VARCHAR(255),
    metadaten           JSONB NOT NULL DEFAULT '{}'::jsonb,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK ((ablage = 'DB' AND inhalt IS NOT NULL) OR (ablage = 'DATEISYSTEM' AND dateipfad IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_dokument_vertrag
    ON pacht.dokument (vertrag_id, dokument_art_code);

COMMENT ON TABLE pacht.dokument IS
'Dokumente zu Pachtverträgen (Lageplan, später weitere Arten). Inhalt in der DB oder als Verweis ins Dateisystem.';

-- Dateiname ohne Pfadanteil (Core #7): kein Schrägstrich oder Backslash (chr(92)), nicht „.“ oder „..“.
-- NOT VALID: gilt für neue und geänderte Dokumente, ältere Zeilen bleiben unberührt.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'dokument_dateiname_ohne_pfad'
                   AND conrelid = 'pacht.dokument'::regclass) THEN
        ALTER TABLE pacht.dokument ADD CONSTRAINT dokument_dateiname_ohne_pfad
            CHECK (strpos(dateiname, '/') = 0 AND strpos(dateiname, chr(92)) = 0 AND dateiname NOT IN ('.', '..'))
            NOT VALID;
    END IF;
END $$;

-- 5. Versionierte Dokumentarten (Issue #22): mehrere Versionen je Vertrag, genau eine aktiv.
--    Ersetzende Arten (z. B. LAGEPLAN) haben version = NULL; versionierte Arten zählen 1, 2, 3 …
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS versioniert BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE pacht.dokument
    ADD COLUMN IF NOT EXISTS version INTEGER,
    ADD COLUMN IF NOT EXISTS ist_aktiv BOOLEAN NOT NULL DEFAULT TRUE;

CREATE UNIQUE INDEX IF NOT EXISTS uq_dokument_aktive_version
    ON pacht.dokument (vertrag_id, dokument_art_code) WHERE ist_aktiv AND version IS NOT NULL;

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, versioniert)
VALUES ('VERTRAG_SCAN', 'Pachtvertrag (Scan)', 'Eingescannter Pachtvertrag in Papierform (PDF), versioniert', TRUE)
ON CONFLICT (code) DO NOTHING;

-- 6. Symbol je Dokumentart für die Vertragsliste (Issue #33)
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS symbol VARCHAR(8);

UPDATE pacht.dokument_art SET symbol = '🗺' WHERE code = 'LAGEPLAN' AND symbol IS NULL;
UPDATE pacht.dokument_art SET symbol = '📄' WHERE code = 'VERTRAG_SCAN' AND symbol IS NULL;

-- 7. Sonstige Dokumente (Issue #69): frei bezeichnet, beliebig viele je Vertrag, nicht versioniert.
--    Eine Dokumentart ist „ersetzend“ (Standard), „versioniert“ oder „einzeln“ (jedes Dokument für sich).
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS einzeln BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE pacht.dokument
    ADD COLUMN IF NOT EXISTS dokument_datum DATE,
    ADD COLUMN IF NOT EXISTS bemerkung TEXT;

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, einzeln, symbol)
VALUES ('SONSTIGES', 'Sonstiges Dokument',
        'Weitere Unterlagen mit frei wählbarer Bezeichnung (nicht versioniert, beliebig viele je Vertrag)', TRUE, '📎')
ON CONFLICT (code) DO NOTHING;

-- Stammdaten für sonstige Dokumente: zugelassene Endungen, Höchstgröße (MB), Vorschläge für Bezeichnungen
INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('dokument.sonstige.endungen',
        'pdf, jpg, jpeg, png, tif, tiff, gif, bmp, doc, docx, xls, xlsx, ppt, pptx, odt, ods, odp, rtf, txt'),
       ('dokument.sonstige.max_mb', '25'),
       ('dokument.sonstige.vorschlaege',
        '["Kündigung", "Schriftwechsel", "Beschluss", "Protokoll", "Foto", "Bescheinigung"]')
ON CONFLICT (schluessel) DO NOTHING;
