-- =============================================================================
-- 09: Schemastand und Rechte für die Arbeitsplätze (Issue #49)
-- =============================================================================
-- 1. Versionsmarken der Laufzeit-DDL: Das Plugin führt keine Schemaänderungen aus, solange die
--    Marken zum Plugin passen. Die Werte sind Prüfsummen der DDL in core/dokumente.py und
--    core/repository.py; ein Test hält sie synchron.
-- 2. Abgestufte Gruppenrollen mit reinen Datenrechten (Core #9); jede enthält die vorige:
--      pacht_lesen         alles lesen, nichts ändern (in der Datenbank durchgesetzt, nicht im Client)
--      pacht_arbeitsplatz  Fachdaten bearbeiten (Verträge, Pächter, Flächen, Dokumente, Aufgaben …)
--      pacht_verwaltung    zusätzlich geschützte Einstellungen (Dokumentablage, zugelassene Dateitypen,
--                          Nur-Lesen-Schalter, Logo), die Kataloge Aktionsarten und Ersteller sowie
--                          Verträge und Pächter endgültig löschen
--    Das Schema gehört weiterhin dem Eigentümer (z. B. pacht_admin); Schemaänderungen spielt nur er ein
--    (make db-update bzw. python -m pachtkern.schema, das diese Datei anschließend erneut ausführt).
--
-- Persönliche Anmeldebenutzer je Person (das Vorgangsprotokoll hält den Datenbankbenutzer fest):
--   CREATE ROLE m_muster LOGIN PASSWORD '…' IN ROLE pacht_arbeitsplatz;   -- bzw. pacht_lesen, pacht_verwaltung
--
-- Nicht enthalten (bleibt dem Eigentümer vorbehalten): Schemaänderungen, NAS-Import,
-- GeoPackage-Wiederherstellung und Excel-Import mit „Bestand ersetzen“ (TRUNCATE).
-- Die Datei ist wiederholbar.
-- =============================================================================

INSERT INTO pacht.einstellung (schluessel, wert) VALUES
    ('schema.dokumente', '31c50d951faeaf87'),
    ('schema.alkis_filter', '8c32bcedad3777aa')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;

-- --- Rechte -------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_lesen') THEN
        CREATE ROLE pacht_lesen NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_arbeitsplatz') THEN
        CREATE ROLE pacht_arbeitsplatz NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_verwaltung') THEN
        CREATE ROLE pacht_verwaltung NOLOGIN;
    END IF;
END
$$;

GRANT pacht_lesen TO pacht_arbeitsplatz;
GRANT pacht_arbeitsplatz TO pacht_verwaltung;
-- Eigene SQL-Auswertungen laufen mit SET LOCAL ROLE pacht_lesen (Core #6) – auch beim Eigentümer, der das Update
-- ausführt. Fehlt ihm das Recht, die Rolle zu vergeben (Rolle von anderem Konto angelegt), bleibt es beim Hinweis.
DO $$
BEGIN
    IF NOT pg_has_role(current_user, 'pacht_lesen', 'MEMBER') THEN
        EXECUTE format('GRANT pacht_lesen TO %I', current_user);
    END IF;
EXCEPTION WHEN insufficient_privilege OR invalid_grant_operation THEN
    RAISE NOTICE 'pacht_lesen konnte % nicht zugeordnet werden: SQL-Auswertungen dort erst nach GRANT pacht_lesen TO %.',
        current_user, current_user;
END
$$;

COMMENT ON ROLE pacht_lesen IS
    'Kommunale Pachtverwaltung: nur lesen (Fachdaten und ALKIS).';
COMMENT ON ROLE pacht_arbeitsplatz IS
    'Kommunale Pachtverwaltung: Datenrechte für die Arbeitsplätze (Fachdaten lesen/schreiben, ALKIS lesen).';
COMMENT ON ROLE pacht_verwaltung IS
    'Kommunale Pachtverwaltung: wie pacht_arbeitsplatz, zusätzlich geschützte Einstellungen und Kataloge.';

-- Nur lesen
GRANT USAGE ON SCHEMA pacht, public TO pacht_lesen;
GRANT SELECT ON ALL TABLES IN SCHEMA pacht, public TO pacht_lesen;
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht GRANT SELECT ON TABLES TO pacht_lesen;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO pacht_lesen;

-- Fachdaten: lesen und schreiben
GRANT USAGE ON SCHEMA pacht TO pacht_arbeitsplatz;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA pacht TO pacht_arbeitsplatz;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA pacht TO pacht_arbeitsplatz;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA pacht TO pacht_arbeitsplatz;

-- ALKIS: lesen; die Zwischenspeicher für Eigentümer und Nutzungsarten darf das Plugin auffrischen
GRANT USAGE ON SCHEMA public TO pacht_arbeitsplatz;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pacht_arbeitsplatz;
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'ax_flurstueck' AND column_name = 'nutzungsarten_cache'
    ) THEN
        GRANT UPDATE (eigentuemer_cache, nutzungsarten_cache) ON public.ax_flurstueck TO pacht_arbeitsplatz;
    END IF;
END
$$;

-- Später vom Eigentümer angelegte Tabellen und Sequenzen erhalten dieselben Rechte
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO pacht_arbeitsplatz;
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht
    GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO pacht_arbeitsplatz;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO pacht_arbeitsplatz;

-- --- Protokolle nur anfügen (Core #8) ---------------------------------------------
-- Am Ende dieser Datei, weil sie beim Datenbank-Update nach allen anderen Skripten läuft und die pauschalen Rechte
-- oben sonst UPDATE und DELETE auf die Protokolle wieder erteilten.
--   pacht.vorgang_aktion        Einträge schreibt nur pacht.fn_vorgang_aktion (SECURITY DEFINER)
--   pacht.vorgang               anlegen und Bezeichnung/Abschluss ändern (Schutz-Trigger), nicht löschen
--   pacht.fortfuehrung_historie anfügen; nur die Vertragszuordnung ändert das Zusammenführen von Verträgen
--   pacht.vertrag_loeschung     anfügen
DO $$
BEGIN
    IF to_regclass('pacht.vorgang_aktion') IS NOT NULL THEN
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON pacht.vorgang_aktion FROM pacht_arbeitsplatz;
        REVOKE DELETE, TRUNCATE ON pacht.vorgang FROM pacht_arbeitsplatz;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN
            -- Sicherung zurückschreiben (Web-Anwendung, #367): Einträge 1:1 einfügen
            GRANT INSERT ON pacht.vorgang_aktion TO pacht_bestand;
        END IF;
    END IF;
    IF to_regclass('pacht.fortfuehrung_historie') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON pacht.fortfuehrung_historie FROM pacht_arbeitsplatz;
        GRANT UPDATE (vertrag_id) ON pacht.fortfuehrung_historie TO pacht_arbeitsplatz;
    END IF;
    IF to_regclass('pacht.vertrag_loeschung') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON pacht.vertrag_loeschung FROM pacht_arbeitsplatz;
    END IF;
END
$$;

-- --- Geschützte Einstellungen (Core #9) ---------------------------------------------
-- pacht.einstellung schreibt jeder Arbeitsplatz (Vorschläge, Sortierung, Textbausteine …). Einige Schlüssel
-- steuern aber Dateipfade, Schutzmechanismen oder das Schema; sie ändert nur die Verwaltung bzw. der Eigentümer.
-- Wer einen Wert unverändert speichert (Stammdaten-Dialog speichert alle Seiten), wird nicht abgewiesen.
-- Die Funktionen hier stehen für sich, weil diese Datei bei der Ersteinrichtung vor den übrigen Skripten läuft.
CREATE OR REPLACE FUNCTION pacht.fn_einstellung_stufe(p_schluessel TEXT) RETURNS TEXT LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE
        WHEN p_schluessel LIKE 'schema.%' OR p_schluessel = 'vorgang.altbestand' THEN 'eigentuemer'
        WHEN p_schluessel IN ('dokument.ablage', 'dokument.ablage_pfad', 'dokument.sonstige.endungen',
                              'dokument.sonstige.max_mb', 'plugin.modus', 'vertragstext.bearbeitung', 'lageplan.logo',
                              'datenschutz.pseudonymisieren_jahre')
            THEN 'verwaltung'
    END
$$;

-- Darf der angemeldete Benutzer (session_user) Änderungen der Stufe vornehmen? Der Eigentümer des Schemas darf alles.
-- pacht_bestand (Wiederherstellung einer Sicherung durch die Web-Anwendung) enthält pacht_verwaltung und darf damit die
-- Stufe „verwaltung“, aber nicht „eigentuemer“ (#29): Versionsmarken schema.* und vorgang.altbestand gehören zur
-- Datenbank, nicht zur Sicherung; die Wiederherstellung übernimmt sie nicht aus der Datei.
CREATE OR REPLACE FUNCTION pacht.fn_rolle_erlaubt(p_stufe TEXT) RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_stufe IS NULL THEN
        RETURN TRUE;
    END IF;
    IF pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RETURN TRUE;
    END IF;
    IF p_stufe = 'verwaltung' AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_verwaltung') THEN
        RETURN pg_has_role(session_user, 'pacht_verwaltung', 'MEMBER');
    END IF;
    RETURN FALSE;
END
$$;

CREATE OR REPLACE FUNCTION pacht.fn_einstellung_schutz() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_alt TEXT;
    v_neu TEXT;
    v_stufe TEXT;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.schluessel = OLD.schluessel AND NEW.wert IS NOT DISTINCT FROM OLD.wert THEN
            RETURN NEW;
        END IF;
    ELSIF TG_OP = 'INSERT' THEN
        -- INSERT … ON CONFLICT DO UPDATE: über einen vorhandenen Schlüssel entscheidet der UPDATE-Trigger
        IF EXISTS (SELECT 1 FROM pacht.einstellung WHERE schluessel = NEW.schluessel) THEN
            RETURN NEW;
        END IF;
    END IF;
    IF TG_OP <> 'INSERT' THEN
        v_alt := pacht.fn_einstellung_stufe(OLD.schluessel);
    END IF;
    IF TG_OP <> 'DELETE' THEN
        v_neu := pacht.fn_einstellung_stufe(NEW.schluessel);
    END IF;
    v_stufe := CASE WHEN v_alt = 'eigentuemer' OR v_neu = 'eigentuemer' THEN 'eigentuemer' ELSE COALESCE(v_alt, v_neu) END;
    IF NOT pacht.fn_rolle_erlaubt(v_stufe) THEN
        RAISE EXCEPTION 'Die Einstellung „%“ darf nur %.',
            CASE WHEN TG_OP = 'INSERT' THEN NEW.schluessel ELSE OLD.schluessel END,
            CASE WHEN v_stufe = 'eigentuemer' THEN 'das Datenbank-Update ändern'
                 ELSE 'die Verwaltung ändern (Datenbankrolle pacht_verwaltung)' END
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END
$$;

DO $$
BEGIN
    IF to_regclass('pacht.einstellung') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_einstellung_schutz ON pacht.einstellung;
        CREATE TRIGGER trg_einstellung_schutz BEFORE INSERT OR UPDATE OR DELETE ON pacht.einstellung
            FOR EACH ROW EXECUTE FUNCTION pacht.fn_einstellung_schutz();
    END IF;
END
$$;

-- --- Kataloge der Verwaltung (Core #9) ----------------------------------------------
--   pacht.vorgang_aktionsart  u. a. ob eine Aktion begründet werden muss
--   pacht.ersteller           Namen und Anmeldenamen der Bearbeiter
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['pacht.vorgang_aktionsart', 'pacht.ersteller'] LOOP
        IF to_regclass(t) IS NOT NULL THEN
            EXECUTE format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON %s FROM pacht_arbeitsplatz', t);
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %s TO pacht_verwaltung', t);
        END IF;
    END LOOP;
END
$$;

-- --- Endgültig löschen (Core #9) -----------------------------------------------------
-- Verträge und Pächter löscht nur die Verwaltung (wie das Recht „endgueltig_loeschen“ der Fachadministration im
-- Web): Vertrag löschen, Verträge zusammenführen, Pächter entfernen und Doubletten mit Löschen. Abhängige Zeilen
-- (Pachtflächen, Dokumente, Aufgaben …) löscht die Kaskade mit den Rechten des Eigentümers. Pachtflächen und Dokumente
-- selbst bleiben beim Arbeitsplatz, weil Teilflächen, Flächenpflege und Dokumentversionen sie im Alltag löschen.
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['pacht.vertrag', 'pacht.partei'] LOOP
        IF to_regclass(t) IS NOT NULL THEN
            EXECUTE format('REVOKE DELETE, TRUNCATE ON %s FROM pacht_arbeitsplatz', t);
            EXECUTE format('GRANT DELETE ON %s TO pacht_verwaltung', t);
        END IF;
    END LOOP;
END
$$;

-- Funktionen nicht für alle Datenbankbenutzer (Core #9): EXECUTE nur über die Rollen oben
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA pacht FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA pacht TO pacht_arbeitsplatz;
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht GRANT EXECUTE ON FUNCTIONS TO pacht_arbeitsplatz;
-- Nur lesen: alle Funktionen außer denen mit Eigentümerrechten (SECURITY DEFINER schreibt ins Vorgangsprotokoll;
-- 22_vorgang.sql nimmt das Recht bei der Ersteinrichtung selbst zurück, weil es nach dieser Datei läuft)
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA pacht TO pacht_lesen;
ALTER DEFAULT PRIVILEGES IN SCHEMA pacht GRANT EXECUTE ON FUNCTIONS TO pacht_lesen;
DO $$
DECLARE
    f regprocedure;
BEGIN
    FOR f IN SELECT p.oid::regprocedure FROM pg_proc p
             WHERE p.pronamespace = 'pacht'::regnamespace AND p.prosecdef LOOP
        EXECUTE format('REVOKE EXECUTE ON FUNCTION %s FROM pacht_lesen', f);
    END LOOP;
END
$$;
