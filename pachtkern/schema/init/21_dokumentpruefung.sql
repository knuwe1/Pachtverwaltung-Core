-- =============================================================================
-- 21: Prüflisten der Dokumentprüfung
-- =============================================================================
-- Tabelle pacht.aufgabe_pruefliste: gespeicherter Stand (Snapshot) einer Prüfung der Vertragsdokumente an einer
-- Aufgabe – je Dokument das Erkannte, Haken, Notiz und Bearbeitungen –, damit sich die Prüfliste später wieder
-- laden und weiterbearbeiten lässt. Setzt 17 (Aufgaben) voraus.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/dokument_pruefung.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Gespeicherte Prüflisten (Snapshot) der Dokumentprüfung, je Aufgabe eine – zum späteren Weiterarbeiten
CREATE TABLE IF NOT EXISTS pacht.aufgabe_pruefliste (
    aufgabe_id          INTEGER PRIMARY KEY REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    art                 VARCHAR(30) NOT NULL DEFAULT 'DOKUMENTPRUEFUNG',
    daten               JSONB NOT NULL,                    -- Befunde mit Erkanntem, Haken, Notizen, Bearbeitungen
    gespeichert_am      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    gespeichert_von     VARCHAR(100)
);

COMMENT ON TABLE pacht.aufgabe_pruefliste IS
'Gespeicherter Stand einer Dokumentprüfung (Prüfliste) an einer Aufgabe – lässt sich wieder laden und weiterbearbeiten.';

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.dokumentpruefung', 'ac13e6ffe49f2120')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
