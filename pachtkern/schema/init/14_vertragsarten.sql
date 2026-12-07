-- =============================================================================
-- 14: Vertragsarten (Issue #143)
-- =============================================================================
-- Katalog pacht.vertragsart_katalog (Kürzel, Bezeichnung, Reihenfolge, aktiv) statt der festen CHECK-Regel;
-- pacht.vertrag.vertragsart verweist per Fremdschlüssel darauf. Verwaltet in den Stammdaten.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/vertragsarten.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

CREATE TABLE IF NOT EXISTS pacht.vertragsart_katalog (
    code                VARCHAR(40) PRIMARY KEY,           -- Kürzel, z. B. LANDPACHT (fest)
    bezeichnung         VARCHAR(100) NOT NULL,             -- Anzeige, z. B. „Landpacht“ (änderbar)
    sortierung          INTEGER NOT NULL DEFAULT 100,
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE      -- FALSE: für neue Verträge nicht wählbar
);

COMMENT ON TABLE pacht.vertragsart_katalog IS
'Vertragsarten (Issue #143): in den Stammdaten verwaltet; pacht.vertrag.vertragsart verweist darauf.';

INSERT INTO pacht.vertragsart_katalog (code, bezeichnung, sortierung) VALUES
    ('LANDPACHT', 'Landpacht', 10),
    ('KLEINGARTEN', 'Kleingarten', 20),
    ('JAGDPACHT', 'Jagdpacht', 30),
    ('GESTATTUNG', 'Gestattung', 40),
    ('SONSTIGES', 'Sonstiges', 90)
ON CONFLICT (code) DO NOTHING;

-- vorhandene, sonst unbekannte Werte übernehmen (z. B. aus einer früheren Sicherung)
INSERT INTO pacht.vertragsart_katalog (code, bezeichnung)
SELECT DISTINCT v.vertragsart, initcap(lower(v.vertragsart))
FROM pacht.vertrag v
WHERE v.vertragsart IS NOT NULL
ON CONFLICT (code) DO NOTHING;

-- feste Liste (CHECK) durch den Katalog ersetzen
ALTER TABLE pacht.vertrag DROP CONSTRAINT IF EXISTS vertrag_vertragsart_check;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'vertrag_vertragsart_fkey'
                   AND conrelid = 'pacht.vertrag'::regclass) THEN
        ALTER TABLE pacht.vertrag
            ADD CONSTRAINT vertrag_vertragsart_fkey FOREIGN KEY (vertragsart)
            REFERENCES pacht.vertragsart_katalog(code) ON UPDATE CASCADE;
    END IF;
END;
$$;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.vertragsarten', '16d6221a4c6ad8fc')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
