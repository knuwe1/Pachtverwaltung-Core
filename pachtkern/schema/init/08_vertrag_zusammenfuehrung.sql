-- =============================================================================
-- Verträge zusammenführen (Issue #27)
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/zusammenfuehrung.py: SCHEMA_DDL),
-- damit auch bestehende Installationen ohne Neuinitialisierung funktionieren.
-- =============================================================================

-- Neue Ereignisart im Revisions-Log: Pachtfläche aus einem zusammengeführten Vertrag übernommen
ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_ereignis_typ_check;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_ereignis_typ_check
    CHECK (ereignis_typ IN ('KATASTER_FORTFUEHRUNG', 'NACHTRAG_FLAECHEN_AENDERUNG', 'TEILFLAECHE_ZUSCHNITT',
                            'VERTRAG_ZUSAMMENFUEHRUNG'));
