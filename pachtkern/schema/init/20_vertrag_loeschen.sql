-- =============================================================================
-- 20: Pachtverträge löschen
-- =============================================================================
-- Tabelle pacht.vertrag_loeschung: Löschprotokoll gelöschter Pachtverträge mit Grund, Bearbeiter und den
-- Vertragsdaten. Gelöscht werden können nur Verträge ohne Pachtflächen und ohne Dokumente.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/vertrag_loeschen.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Löschprotokoll: gelöschte Pachtverträge mit Grund und den Vertragsdaten zum Zeitpunkt der Löschung
CREATE TABLE IF NOT EXISTS pacht.vertrag_loeschung (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL,                  -- ehemalige ID (kein Fremdschlüssel)
    vertragsnummer      VARCHAR(100) NOT NULL,
    paechter            VARCHAR(255),
    grund               TEXT NOT NULL,
    daten               JSONB,                             -- Vertragsdaten und was mit ihm entfallen ist
    geloescht_am        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    geloescht_von       VARCHAR(100)
);

COMMENT ON TABLE pacht.vertrag_loeschung IS
'Gelöschte Pachtverträge (nur ohne Pachtflächen und Dokumente löschbar) mit Grund, Bearbeiter und Vertragsdaten.';

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.vertrag_loeschen', '154c893747221d80')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
