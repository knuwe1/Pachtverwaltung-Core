-- =============================================================================
-- 24: Pächter-Doubletten (Issue #254)
-- =============================================================================
-- Tabelle pacht.partei_keine_doublette: Pächter-Paare, die laut Benutzer keine Doubletten sind (vom Suchlauf
-- ausgeblendet); Katalogeinträge der Vorgänge „Pächter vereinigt“ (Begründung Pflicht) und „keine Doublette“.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/paechter_doubletten.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Paare, die keine Doubletten sind (vom Benutzer bestätigt) – der Suchlauf schlägt sie nicht mehr vor
CREATE TABLE IF NOT EXISTS pacht.partei_keine_doublette (
    partei_a            INTEGER NOT NULL REFERENCES pacht.partei(id) ON DELETE CASCADE,
    partei_b            INTEGER NOT NULL REFERENCES pacht.partei(id) ON DELETE CASCADE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    PRIMARY KEY (partei_a, partei_b),
    CHECK (partei_a < partei_b)
);

COMMENT ON TABLE pacht.partei_keine_doublette IS
'Pächter-Paare, die laut Benutzer keine Doubletten sind (Issue #254) – vom Suchlauf ausgeblendet.';

-- Aktionskatalog der Vorgänge
DO $$
BEGIN
    IF to_regclass('pacht.vorgang_aktionsart') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_aktionsart (code, bezeichnung, ebene, begruendung, sortierung) VALUES
            ('PAECHTER_VEREINIGT', 'Pächter vereinigt (Doublette)', 'FACHLICH', 'PFLICHT', 27),
            ('PAECHTER_KEINE_DOUBLETTE', 'als „keine Doublette“ markiert', 'FACHLICH', 'KEINE', 28)
        ON CONFLICT (code) DO NOTHING;
    END IF;
END $$;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.paechter_doubletten', 'f66222c3c3e727d1')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
