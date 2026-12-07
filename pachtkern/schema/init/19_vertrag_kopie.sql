-- =============================================================================
-- 19: Verträge kopieren und vervielfältigen
-- =============================================================================
-- Tabelle pacht.vertrag_kopie: Herkunft kopierter bzw. vervielfältigter Verträge und das Kennzeichen
-- „Klon – noch zu prüfen“, nach dem die Vertragsliste filtert.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/vertrag_kopie.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Herkunft kopierter und vervielfältigter Verträge und das Kennzeichen „Klon – noch zu prüfen“
CREATE TABLE IF NOT EXISTS pacht.vertrag_kopie (
    vertrag_id          INTEGER PRIMARY KEY REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    ursprung_id         INTEGER REFERENCES pacht.vertrag(id) ON DELETE SET NULL,
    ursprung_nummer     VARCHAR(100),                      -- bleibt lesbar, auch wenn der Ursprung gelöscht wird
    art                 VARCHAR(20) NOT NULL CHECK (art IN ('KOPIE', 'VERVIELFAELTIGUNG')),
    flaechen            VARCHAR(20) NOT NULL DEFAULT 'OHNE' CHECK (flaechen IN ('OHNE', 'KOPIERT', 'UMGEHAENGT')),
    pruefen             BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geprueft_am         TIMESTAMPTZ,
    geprueft_von        VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_vertrag_kopie_pruefen ON pacht.vertrag_kopie (vertrag_id) WHERE pruefen;

COMMENT ON TABLE pacht.vertrag_kopie IS
'Verträge, die aus einem anderen kopiert oder vervielfältigt wurden; pruefen = noch nicht durchgesehen.';

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.vertrag_kopie', 'bd599df991525abe')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
