-- =============================================================================
-- 18: Statistik (Issue #202)
-- =============================================================================
-- Tabelle pacht.statistik_stichtag: Kennzahlen des Überblicks je Stichtag. Das Plugin speichert sie einmal im Monat
-- (beim ersten Verbinden) und auf Wunsch von Hand; daraus entstehen die Verläufe von Fläche, Pacht usw.
-- Tabelle pacht.statistik_auswertung: eigene Auswertungen (Baukasten oder SQL).
-- Wird vom Plugin zusätzlich zur Laufzeit angelegt (core/statistik.py: SCHEMA_DDL);
-- die Versionsmarke am Ende verhindert dort unnötige DDL (Issue #49).
-- =============================================================================

-- Stichtagswerte der Kennzahlen (einmal im Monat gespeichert) für Verläufe von Fläche, Pacht usw.
CREATE TABLE IF NOT EXISTS pacht.statistik_stichtag (
    stichtag            DATE NOT NULL,
    kennzahl            VARCHAR(50) NOT NULL,              -- Code aus core/statistik.py (KENNZAHLEN)
    wert                NUMERIC,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    PRIMARY KEY (stichtag, kennzahl)
);

COMMENT ON TABLE pacht.statistik_stichtag IS
'Statistik (Issue #202): Kennzahlen je Stichtag, monatlich vom Plugin gespeichert – Grundlage der Verläufe.';

-- Eigene Auswertungen: aus dem Baukasten (Kriterien + Gruppierung als JSON) oder als SQL-Abfrage (nur lesend)
CREATE TABLE IF NOT EXISTS pacht.statistik_auswertung (
    id                  SERIAL PRIMARY KEY,
    titel               VARCHAR(150) NOT NULL UNIQUE,
    beschreibung        TEXT,
    art                 VARCHAR(20) NOT NULL DEFAULT 'BAUKASTEN' CHECK (art IN ('BAUKASTEN', 'SQL')),
    definition          JSONB,                             -- Baukasten: {"abfrage": …, "gruppe": …, "wert": …}
    sql_text            TEXT,                              -- SQL: eine SELECT-Abfrage
    diagramm            VARCHAR(20) NOT NULL DEFAULT '',   -- balken, balken_quer, kreis, linie oder leer
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geaendert_am        TIMESTAMPTZ,
    geaendert_von       VARCHAR(100)
);

COMMENT ON TABLE pacht.statistik_auswertung IS
'Statistik (Issue #202): eigene Auswertungen der Anwender (Baukasten) und der Administration (SQL).';

-- Eine einzelne Abfrage? Entscheidet der Parser der Datenbank, nicht ein Muster im Client (Core #6): EXECUTE in
-- PL/pgSQL nimmt nur eine Anweisung an, EXPLAIN plant sie, ohne sie auszuführen.
CREATE OR REPLACE FUNCTION pacht.fn_abfrage_pruefen(p_sql TEXT) RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE 'EXPLAIN ' || p_sql;
EXCEPTION
    WHEN syntax_error OR feature_not_supported THEN
        RAISE EXCEPTION 'Die Abfrage ist keine einzelne gültige SELECT-Abfrage: %', SQLERRM
            USING ERRCODE = 'syntax_error';
END
$$;

-- SQL-Auswertungen anlegen, ändern und löschen nur Verwaltung (Rolle pacht_verwaltung), Eigentümer und pacht_bestand
CREATE OR REPLACE FUNCTION pacht.fn_statistik_auswertung_schutz() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_sql BOOLEAN;
    v_erlaubt BOOLEAN;
BEGIN
    v_sql := (TG_OP <> 'DELETE' AND NEW.art = 'SQL') OR (TG_OP <> 'INSERT' AND OLD.art = 'SQL');
    IF NOT v_sql THEN
        RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    END IF;
    IF to_regprocedure('pacht.fn_rolle_erlaubt(text)') IS NOT NULL THEN
        v_erlaubt := pacht.fn_rolle_erlaubt('verwaltung');
    ELSE
        v_erlaubt := pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER');
    END IF;
    IF NOT v_erlaubt THEN
        RAISE EXCEPTION 'SQL-Auswertungen pflegt nur die Verwaltung (Datenbankrolle pacht_verwaltung).'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END
$$;

DROP TRIGGER IF EXISTS trg_statistik_auswertung_schutz ON pacht.statistik_auswertung;
CREATE TRIGGER trg_statistik_auswertung_schutz BEFORE INSERT OR UPDATE OR DELETE ON pacht.statistik_auswertung
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_statistik_auswertung_schutz();

-- Versionsmarke der Laufzeit-DDL (Prüfsumme von SCHEMA_DDL, ein Test hält sie synchron)
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('schema.statistik', '2177c9c0f29ffa29')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
