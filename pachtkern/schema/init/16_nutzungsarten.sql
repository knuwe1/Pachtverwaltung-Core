-- =============================================================================
-- 16: Nutzungsarten (Issue #165)
-- =============================================================================
-- Katalog pacht.nutzungsart_katalog: Standard aus ALKIS (Vegetationsmerkmale der Landwirtschaft, übrige
-- Vegetationsflächen) und eigene Nutzungsarten; Herkunft, aktiv, Reihenfolge. Die bisherigen Kürzel ACKER,
-- GRUENLAND, GARTEN und OBSTBAU werden einmalig den ALKIS-Einträgen zugeordnet. Setzt 13 voraus (überlagernd).
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/nutzungsarten.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

ALTER TABLE pacht.nutzungsart_katalog
    ADD COLUMN IF NOT EXISTS ueberlagernd BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS quelle VARCHAR(10) NOT NULL DEFAULT 'EIGEN',
    ADD COLUMN IF NOT EXISTS alkis_objektart VARCHAR(40),
    ADD COLUMN IF NOT EXISTS aktiv BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS sortierung INTEGER NOT NULL DEFAULT 100;

ALTER TABLE pacht.nutzungsart_katalog DROP CONSTRAINT IF EXISTS nutzungsart_katalog_quelle_check;
ALTER TABLE pacht.nutzungsart_katalog
    ADD CONSTRAINT nutzungsart_katalog_quelle_check CHECK (quelle IN ('ALKIS', 'EIGEN'));

COMMENT ON COLUMN pacht.nutzungsart_katalog.quelle IS
    'ALKIS: Standard aus der ALKIS-Nutzung (Issue #165, nur deaktivierbar); EIGEN: selbst angelegt';

-- ALKIS-Standard: neue Einträge anlegen; vorhandene Kürzel (ACKER, GRUENLAND, GARTEN, OBSTBAU) einmalig zuordnen
WITH alkis (code, bezeichnung, objektart, merkmal, preis, sortierung) AS (VALUES
    ('ACKER', 'Ackerland', 'AX_Landwirtschaft', 1010, 380.00, 10),
    ('STREUOBSTACKER', 'Streuobstacker', 'AX_Landwirtschaft', 1011, 300.00, 11),
    ('HOPFEN', 'Hopfen', 'AX_Landwirtschaft', 1012, 600.00, 12),
    ('SPARGEL', 'Spargel', 'AX_Landwirtschaft', 1013, 600.00, 13),
    ('GRUENLAND', 'Grünland', 'AX_Landwirtschaft', 1020, 210.00, 20),
    ('STREUOBSTWIESE', 'Streuobstwiese', 'AX_Landwirtschaft', 1021, 150.00, 21),
    ('GARTEN', 'Gartenland', 'AX_Landwirtschaft', 1030, 500.00, 30),
    ('BAUMSCHULE', 'Baumschule', 'AX_Landwirtschaft', 1031, 500.00, 31),
    ('WEINGARTEN', 'Weingarten', 'AX_Landwirtschaft', 1040, 600.00, 40),
    ('OBSTBAU', 'Obstplantage', 'AX_Landwirtschaft', 1050, 450.00, 50),
    ('OBSTBAUMPLANTAGE', 'Obstbaumplantage', 'AX_Landwirtschaft', 1051, 450.00, 51),
    ('OBSTSTRAUCHPLANTAGE', 'Obststrauchplantage', 'AX_Landwirtschaft', 1052, 450.00, 52),
    ('BRACHLAND', 'Brachland', 'AX_Landwirtschaft', 1200, 80.00, 60),
    ('WALD', 'Wald', 'AX_Wald', NULL, 50.00, 70),
    ('GEHOELZ', 'Gehölz', 'AX_Gehoelz', NULL, 50.00, 71),
    ('HEIDE', 'Heide', 'AX_Heide', NULL, 50.00, 72),
    ('MOOR', 'Moor', 'AX_Moor', NULL, 50.00, 73),
    ('SUMPF', 'Sumpf', 'AX_Sumpf', NULL, 50.00, 74),
    ('UNLAND', 'Unland / vegetationslose Fläche', 'AX_UnlandVegetationsloseFlaeche', NULL, 50.00, 75)
)
INSERT INTO pacht.nutzungsart_katalog (code, bezeichnung, alkis_veg_merkmal, standard_preis_ha, quelle,
                                        alkis_objektart, sortierung)
SELECT code, bezeichnung, merkmal, preis, 'ALKIS', objektart, sortierung FROM alkis
ON CONFLICT (code) DO UPDATE
SET quelle = 'ALKIS', alkis_objektart = EXCLUDED.alkis_objektart, alkis_veg_merkmal = EXCLUDED.alkis_veg_merkmal,
    bezeichnung = EXCLUDED.bezeichnung, sortierung = EXCLUDED.sortierung
WHERE pacht.nutzungsart_katalog.alkis_objektart IS NULL;

UPDATE pacht.nutzungsart_katalog SET sortierung = 200
WHERE quelle = 'EIGEN' AND sortierung = 100;

CREATE UNIQUE INDEX IF NOT EXISTS uq_nutzungsart_alkis
    ON pacht.nutzungsart_katalog (alkis_objektart, COALESCE(alkis_veg_merkmal, -1)) WHERE quelle = 'ALKIS';

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.nutzungsarten', '700504a8b6b84cb0')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
