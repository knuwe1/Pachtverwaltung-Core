-- =============================================================================
-- 23: Pächter-Paket
-- =============================================================================
-- Spalte pacht.dokument.fuer_paechter: sonstige Dokumente für das Pächter-Paket freigeben (Vertragsscan, Lageplan
-- und Vertragstext gehören immer dazu); Katalogeintrag „Pächter-Paket (Auskunft) erstellt“ für die Vorgänge.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/paechter_paket.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Sonstige Dokumente für das Pächter-Paket freigeben (Vertragsscan, Lageplan und Vertragstext gehören immer dazu)
ALTER TABLE pacht.dokument ADD COLUMN IF NOT EXISTS fuer_paechter BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN pacht.dokument.fuer_paechter IS
'Sonstiges Dokument wird im Pächter-Paket mitgegeben (Vertragsscan, Lageplan, Vertragstext immer).';

-- Vorgänge: Katalogeintrag und lesbarer Feldname (falls die Vorgänge eingerichtet sind)
DO $$
BEGIN
    IF to_regclass('pacht.vorgang_aktionsart') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_aktionsart (code, bezeichnung, ebene, begruendung, sortierung)
        VALUES ('PAECHTER_AUSKUNFT', 'Pächter-Paket (Auskunft) erstellt', 'FACHLICH', 'OPTIONAL', 26)
        ON CONFLICT (code) DO NOTHING;
    END IF;
    IF to_regclass('pacht.vorgang_feld') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_feld (tabelle, spalte, bezeichnung)
        VALUES ('dokument', 'fuer_paechter', 'für Pächter freigegeben')
        ON CONFLICT (tabelle, spalte) DO NOTHING;
    END IF;
END $$;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.paechter_paket', '6cb6d05025c0df72')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
