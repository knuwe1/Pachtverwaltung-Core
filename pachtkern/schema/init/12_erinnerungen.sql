-- =============================================================================
-- 12: Erinnerungen an Pachtverträgen (Issue #84)
-- =============================================================================
-- Tabelle pacht.erinnerung, View pacht.v_erinnerung (wirksames Fälligkeitsdatum, auch relativ zu Pachtende
-- bzw. Kündigungsfrist) und Stammdaten (Vorschläge für Betreffe, Standard-Vorlauf).
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/erinnerungen.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

CREATE TABLE IF NOT EXISTS pacht.erinnerung (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    betreff             VARCHAR(255) NOT NULL,
    bemerkung           TEXT,
    bezug               VARCHAR(20) NOT NULL DEFAULT 'FEST'
                        CHECK (bezug IN ('FEST', 'PACHTENDE', 'KUENDIGUNG')),
    faellig_am          DATE,                              -- bei bezug = FEST
    versatz_monate      INTEGER NOT NULL DEFAULT 0 CHECK (versatz_monate >= 0),
    vorlauf_tage        INTEGER NOT NULL DEFAULT 14 CHECK (vorlauf_tage >= 0),
    wiederholung        VARCHAR(20) NOT NULL DEFAULT 'EINMALIG'
                        CHECK (wiederholung IN ('EINMALIG', 'JAEHRLICH', 'HALBJAEHRLICH', 'VIERTELJAEHRLICH',
                                                'MONATLICH', 'JAHRE')),
    wiederholung_jahre  INTEGER CHECK (wiederholung_jahre IS NULL OR wiederholung_jahre >= 1),
    zustaendig          VARCHAR(255),
    erledigt_am         TIMESTAMPTZ,
    erledigt_von        VARCHAR(100),
    erledigt_notiz      TEXT,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    CHECK (bezug <> 'FEST' OR faellig_am IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_erinnerung_vertrag ON pacht.erinnerung (vertrag_id);

COMMENT ON TABLE pacht.erinnerung IS
'Erinnerungen an Pachtverträgen (fest oder relativ zu Pachtende/Kündigungsfrist), ausgewertet im Tab Aufgaben.';

-- Wirksames Fälligkeitsdatum (relative Erinnerungen folgen dem Vertrag) und Anzeigebeginn in den Aufgaben
CREATE OR REPLACE VIEW pacht.v_erinnerung AS
SELECT
    e.*,
    v.vertragsnummer,
    v.status AS vertragsstatus,
    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
    CASE e.bezug
        WHEN 'FEST' THEN e.faellig_am
        WHEN 'PACHTENDE' THEN (v.pachtende - make_interval(months => e.versatz_monate))::date
        WHEN 'KUENDIGUNG' THEN
            (v.pachtende - make_interval(months => v.kuendigungsfrist_monate + e.versatz_monate))::date
    END AS faellig
FROM pacht.erinnerung e
JOIN pacht.vertrag v ON v.id = e.vertrag_id
JOIN pacht.partei p ON p.id = v.paechter_id;

-- Stammdaten: Vorschläge für Betreffe und Standard-Vorlauf
INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('erinnerung.vorschlaege',
        '["Pachtzins prüfen", "Kündigungsfrist prüfen", "Vertragsverlängerung prüfen", "Auflagen kontrollieren", "Flächenbegehung"]'),
       ('erinnerung.vorlauf_tage', '14')
ON CONFLICT (schluessel) DO NOTHING;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.erinnerungen', '9923033a9ddd28bf')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
