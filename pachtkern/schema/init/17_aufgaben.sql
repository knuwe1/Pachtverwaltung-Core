-- =============================================================================
-- 17: Aufgaben (Issue #177; löst die Erinnerungen aus 12 ab)
-- =============================================================================
-- Tabellen pacht.aufgabe (frei, am Vertrag oder mit Checkliste), pacht.aufgabe_objekt (Bezugsobjekte: Vertrag,
-- Pächter oder Pachtlos), pacht.aufgabe_notiz; View pacht.v_aufgabe (wirksames Fälligkeitsdatum, Fortschritt).
-- Übernimmt vorhandene Erinnerungen (pacht.erinnerung) einmalig sowie deren Vorschläge und Standard-Vorlauf;
-- ergänzt die Bearbeiterliste (pacht.ersteller) um den Anmeldenamen. Setzt 07 und 12 voraus.
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/aufgaben.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Bearbeiter: Anmeldename für „meine Aufgaben“
ALTER TABLE pacht.ersteller ADD COLUMN IF NOT EXISTS anmeldename VARCHAR(100);

CREATE TABLE IF NOT EXISTS pacht.aufgabe (
    id                  SERIAL PRIMARY KEY,
    titel               VARCHAR(255) NOT NULL,
    beschreibung        TEXT,
    kategorie           VARCHAR(100),
    prioritaet          VARCHAR(10) NOT NULL DEFAULT 'NORMAL' CHECK (prioritaet IN ('NIEDRIG', 'NORMAL', 'HOCH')),
    status              VARCHAR(20) NOT NULL DEFAULT 'OFFEN'
                        CHECK (status IN ('OFFEN', 'IN_ARBEIT', 'ZURUECKGESTELLT', 'ERLEDIGT', 'VERWORFEN')),
    zustaendig          VARCHAR(255),
    vertrag_id          INTEGER REFERENCES pacht.vertrag(id) ON DELETE CASCADE,  -- Aufgabe am Vertrag
    bezug               VARCHAR(20) NOT NULL DEFAULT 'FEST'
                        CHECK (bezug IN ('FEST', 'PACHTENDE', 'KUENDIGUNG', 'OHNE')),
    faellig_am          DATE,                              -- bei bezug = FEST
    versatz_monate      INTEGER NOT NULL DEFAULT 0 CHECK (versatz_monate >= 0),
    vorlauf_tage        INTEGER NOT NULL DEFAULT 14 CHECK (vorlauf_tage >= 0),
    wiederholung        VARCHAR(20) NOT NULL DEFAULT 'EINMALIG'
                        CHECK (wiederholung IN ('EINMALIG', 'JAEHRLICH', 'HALBJAEHRLICH', 'VIERTELJAEHRLICH',
                                                'MONATLICH', 'JAHRE')),
    wiederholung_jahre  INTEGER CHECK (wiederholung_jahre IS NULL OR wiederholung_jahre >= 1),
    abfrage             JSONB,                             -- gespeicherte Auswahl der Bezugsobjekte
    liste_ermittelt_am  TIMESTAMPTZ,                       -- Checkliste zuletzt aus der Abfrage ermittelt
    vorgaenger_id       INTEGER REFERENCES pacht.aufgabe(id) ON DELETE SET NULL,  -- Serie (Wiederholung)
    erledigt_am         TIMESTAMPTZ,
    erledigt_von        VARCHAR(100),
    erledigt_notiz      TEXT,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geaendert_am        TIMESTAMPTZ,
    geaendert_von       VARCHAR(100),
    erinnerung_id       INTEGER UNIQUE,                    -- übernommen aus pacht.erinnerung (Issue #84)
    CHECK (bezug <> 'FEST' OR faellig_am IS NOT NULL),
    CHECK (bezug NOT IN ('PACHTENDE', 'KUENDIGUNG') OR vertrag_id IS NOT NULL),
    CHECK ((status IN ('ERLEDIGT', 'VERWORFEN')) = (erledigt_am IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_vertrag ON pacht.aufgabe (vertrag_id);
CREATE INDEX IF NOT EXISTS idx_aufgabe_offen ON pacht.aufgabe (status) WHERE erledigt_am IS NULL;

COMMENT ON TABLE pacht.aufgabe IS
'Aufgaben: frei, am Vertrag (fest oder relativ zu Pachtende/Kündigungsfrist) oder mit Checkliste von Objekten.';

-- Bezugsobjekte (Checkliste): genau ein Vertrag, Pächter oder Pachtlos je Zeile
CREATE TABLE IF NOT EXISTS pacht.aufgabe_objekt (
    id                  SERIAL PRIMARY KEY,
    aufgabe_id          INTEGER NOT NULL REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    vertrag_id          INTEGER REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    partei_id           INTEGER REFERENCES pacht.partei(id) ON DELETE CASCADE,
    pacht_flaeche_id    INTEGER REFERENCES pacht.pacht_flaeche(id) ON DELETE CASCADE,
    bezeichnung         VARCHAR(255) NOT NULL,             -- Anzeige beim Übernehmen
    position            INTEGER NOT NULL DEFAULT 0,
    erledigt            BOOLEAN NOT NULL DEFAULT FALSE,
    erledigt_am         TIMESTAMPTZ,
    erledigt_von        VARCHAR(100),
    notiz               TEXT,
    CHECK (num_nonnulls(vertrag_id, partei_id, pacht_flaeche_id) = 1)
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_objekt_aufgabe ON pacht.aufgabe_objekt (aufgabe_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_vertrag
    ON pacht.aufgabe_objekt (aufgabe_id, vertrag_id) WHERE vertrag_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_partei
    ON pacht.aufgabe_objekt (aufgabe_id, partei_id) WHERE partei_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_pachtlos
    ON pacht.aufgabe_objekt (aufgabe_id, pacht_flaeche_id) WHERE pacht_flaeche_id IS NOT NULL;

-- Notizen (Verlauf) je Aufgabe
CREATE TABLE IF NOT EXISTS pacht.aufgabe_notiz (
    id                  SERIAL PRIMARY KEY,
    aufgabe_id          INTEGER NOT NULL REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    text                TEXT NOT NULL,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_notiz_aufgabe ON pacht.aufgabe_notiz (aufgabe_id);

-- Wirksames Fälligkeitsdatum (relative Aufgaben folgen dem Vertrag), Vertrag und Fortschritt der Checkliste
CREATE OR REPLACE VIEW pacht.v_aufgabe AS
SELECT
    a.*,
    v.vertragsnummer,
    v.status AS vertragsstatus,
    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
    CASE a.bezug
        WHEN 'FEST' THEN a.faellig_am
        WHEN 'PACHTENDE' THEN (v.pachtende - make_interval(months => a.versatz_monate))::date
        WHEN 'KUENDIGUNG' THEN
            (v.pachtende - make_interval(months => v.kuendigungsfrist_monate + a.versatz_monate))::date
    END AS faellig,
    COALESCE(o.anzahl, 0) AS objekte_anzahl,
    COALESCE(o.erledigt, 0) AS objekte_erledigt
FROM pacht.aufgabe a
LEFT JOIN pacht.vertrag v ON v.id = a.vertrag_id
LEFT JOIN pacht.partei p ON p.id = v.paechter_id
LEFT JOIN (
    SELECT aufgabe_id, COUNT(*)::int AS anzahl, COUNT(*) FILTER (WHERE erledigt)::int AS erledigt
    FROM pacht.aufgabe_objekt GROUP BY aufgabe_id
) o ON o.aufgabe_id = a.id;

-- Stammdaten: Vorschläge für Titel, Kategorien und Standard-Vorlauf (aus den Erinnerungen, sonst Vorgaben)
INSERT INTO pacht.einstellung (schluessel, wert)
SELECT 'aufgabe.vorschlaege', COALESCE(
    (SELECT wert FROM pacht.einstellung WHERE schluessel = 'erinnerung.vorschlaege'),
    '["Pachtzins prüfen", "Kündigungsfrist prüfen", "Vertragsverlängerung prüfen", "Auflagen kontrollieren", "Flächenbegehung"]')
ON CONFLICT (schluessel) DO NOTHING;
INSERT INTO pacht.einstellung (schluessel, wert)
SELECT 'aufgabe.vorlauf_tage', COALESCE(
    (SELECT wert FROM pacht.einstellung WHERE schluessel = 'erinnerung.vorlauf_tage'), '14')
ON CONFLICT (schluessel) DO NOTHING;
INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('aufgabe.kategorien', '["Fristen", "Kontrolle", "Pachtzins", "Verwaltung"]')
ON CONFLICT (schluessel) DO NOTHING;

-- Erinnerungen (Issue #84) einmalig als Aufgaben übernehmen
DO $$
BEGIN
    IF to_regclass('pacht.erinnerung') IS NOT NULL THEN
        INSERT INTO pacht.aufgabe (titel, beschreibung, status, zustaendig, vertrag_id, bezug, faellig_am,
            versatz_monate, vorlauf_tage, wiederholung, wiederholung_jahre, erledigt_am, erledigt_von,
            erledigt_notiz, erstellt_am, erstellt_von, erinnerung_id)
        SELECT e.betreff, e.bemerkung, CASE WHEN e.erledigt_am IS NULL THEN 'OFFEN' ELSE 'ERLEDIGT' END,
            e.zustaendig, e.vertrag_id, e.bezug, e.faellig_am, e.versatz_monate, e.vorlauf_tage, e.wiederholung,
            e.wiederholung_jahre, e.erledigt_am, e.erledigt_von, e.erledigt_notiz, e.erstellt_am, e.erstellt_von,
            e.id
        FROM pacht.erinnerung e
        WHERE NOT EXISTS (SELECT 1 FROM pacht.aufgabe a WHERE a.erinnerung_id = e.id)
        ORDER BY e.id;
    END IF;
END $$;

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.aufgaben', '273ce26a40cc0fee')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
