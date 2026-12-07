# -*- coding: utf-8 -*-
"""
Vorgänge: lückenlose Dokumentation je Vertrag, Pächter und Flurstück.

Jedes dieser Objekte hat genau einen **Vorgang** (pacht.vorgang, Nummer VG-V-…, VG-P-…, VG-F-…) für seinen ganzen
Lebenszyklus. Der Vorgang überdauert das Objekt (kein Fremdschlüssel) und wird nie gelöscht; beim Löschen des Objekts
wird er abgeschlossen. Darin stehen chronologisch alle **Aktionen** (pacht.vorgang_aktion, nur anfügen): Zeitpunkt,
Akteur, Aktion – dazu je nach Aktion Text, Begründung, Details (JSON), Quelle und der Geschäftsvorfall (Transaktion),
der zusammengehörige Einträge in mehreren Vorgängen bündelt.

Drei Ebenen:
- **FACHLICH** – Prozessschritte: Vertrag angelegt, Status geändert, Pächterwechsel, Pachtfläche angelegt/beendet,
  Dokument abgelegt, Flurstück verpachtet bzw. nicht mehr verpachtet, Fortführung übernommen, Löschungen …
- **BEARBEITUNG** – Änderungen im Detail mit altem und neuem Wert (lesbare Feldnamen, pacht.vorgang_feld).
- **TECHNISCH** – jede Datenbankänderung der Kerntabellen (INSERT/UPDATE/DELETE, geänderte Spalten).

Erfasst wird **in der Datenbank** (Trigger), damit auch QGIS-Direktbearbeitungen, Importe und Skripte erscheinen.
Akteur: Einstellung `pacht.bearbeiter` (jede Verbindung des Plugins meldet den Anmeldenamen, siehe core/db.py),
sonst der Datenbankbenutzer; Begründung: `pacht.aenderungsgrund`; Quelle: `pacht.quelle` bzw. application_name.
`pacht.vorgang = 'aus'` schaltet die Erfassung ab (Wiederherstellen einer Sicherung, Tests) – wirksam nur für den
Eigentümer des Schemas und die Rolle pacht_bestand (Core #8). Arbeitsplätze schreiben keine Einträge selbst:
pacht.fn_vorgang_aktion (SECURITY DEFINER) fügt sie an, Datenbankbenutzer und Zeitpunkt setzt die Datenbank.

Die bisherige Historie (pacht.fortfuehrung_historie) wird gespiegelt; der Altbestand (Verträge, Pächter,
Flurstücksbezüge, Historie, Löschprotokoll, Kopien) wird einmalig übernommen.

Die DDL steht identisch in schema/init/22_vorgang.sql (Test) und wird nur eingespielt, wenn die Versionsmarke fehlt.
"""

from dataclasses import dataclass
import hashlib
from typing import Any

from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen

VERTRAG, PAECHTER, FLURSTUECK = "VERTRAG", "PAECHTER", "FLURSTUECK"
OBJEKT_TEXT = {VERTRAG: "Vertrag", PAECHTER: "Pächter", FLURSTUECK: "Flurstück"}
FACHLICH, BEARBEITUNG, TECHNISCH = "FACHLICH", "BEARBEITUNG", "TECHNISCH"
EBENE_TEXT = {FACHLICH: "fachlich", BEARBEITUNG: "Bearbeitung", TECHNISCH: "technisch"}
#: Ebenen der Sichten: fachlich; fachlich + Bearbeitung; alles
SICHTEN = {
    "fachlich": (FACHLICH,),
    "bearbeitung": (FACHLICH, BEARBEITUNG),
    "komplett": (FACHLICH, BEARBEITUNG, TECHNISCH),
    "technisch": (TECHNISCH,),
}
PFLICHT, OPTIONAL, KEINE = "PFLICHT", "OPTIONAL", "KEINE"
BEGRUENDUNG_TEXT = {PFLICHT: "Pflicht", OPTIONAL: "optional", KEINE: "keine"}
BEGRUENDUNG_RANG = {KEINE: 0, OPTIONAL: 1, PFLICHT: 2}
SICHT_TEXT = {"fachlich": "fachliche Sicht", "bearbeitung": "fachlich und Bearbeitung",
              "komplett": "Komplettsicht (alle Ebenen)", "technisch": "technische Sicht (Datenbank)"}

SCHEMA_DDL = r"""
-- Vorgänge je Objekt (Vertrag, Pächter, Flurstück) – kein Fremdschlüssel: der Vorgang überdauert das Objekt
CREATE TABLE IF NOT EXISTS pacht.vorgang (
    id                  SERIAL PRIMARY KEY,
    vorgangsnummer      VARCHAR(20) UNIQUE,
    objekt_art          VARCHAR(20) NOT NULL CHECK (objekt_art IN ('VERTRAG', 'PAECHTER', 'FLURSTUECK')),
    objekt_schluessel   VARCHAR(40) NOT NULL,             -- Vertrags-ID, Pächter-ID bzw. ALKIS-gml_id
    bezeichnung         VARCHAR(255),                     -- Vertragsnummer, Name bzw. Flurstückskennzeichen
    eroeffnet_am        TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    abgeschlossen_am    TIMESTAMPTZ,
    abschlussgrund      TEXT,
    UNIQUE (objekt_art, objekt_schluessel)
);

COMMENT ON TABLE pacht.vorgang IS
'Vorgang je Vertrag, Pächter und Flurstück für den ganzen Lebenszyklus; wird nie gelöscht, beim Löschen des Objekts abgeschlossen.';

-- Aktionen eines Vorgangs (nur anfügen)
CREATE TABLE IF NOT EXISTS pacht.vorgang_aktion (
    id                  BIGSERIAL PRIMARY KEY,
    vorgang_id          INTEGER NOT NULL REFERENCES pacht.vorgang(id) ON DELETE RESTRICT,
    zeitpunkt           TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    akteur              VARCHAR(100) NOT NULL,
    akteur_name         VARCHAR(255),                     -- aus pacht.ersteller (Anmeldename)
    db_benutzer         VARCHAR(100) NOT NULL DEFAULT session_user,
    aktion              VARCHAR(40) NOT NULL,
    ebene               VARCHAR(12) NOT NULL CHECK (ebene IN ('FACHLICH', 'BEARBEITUNG', 'TECHNISCH')),
    text                TEXT,
    grund               TEXT,
    details             JSONB,
    quelle              VARCHAR(60),
    geschaeftsvorfall   BIGINT                            -- Transaktion: bündelt zusammengehörige Einträge
);

CREATE INDEX IF NOT EXISTS idx_vorgang_aktion_vorgang ON pacht.vorgang_aktion (vorgang_id, zeitpunkt, id);
CREATE INDEX IF NOT EXISTS idx_vorgang_aktion_zeit ON pacht.vorgang_aktion (zeitpunkt);
CREATE INDEX IF NOT EXISTS idx_vorgang_aktion_fall ON pacht.vorgang_aktion (geschaeftsvorfall);

COMMENT ON TABLE pacht.vorgang_aktion IS
'Chronologische Aktionen eines Vorgangs (fachlich, Bearbeitung, technisch) – nur anfügen, nie ändern oder löschen.';

-- Katalog der Aktionen: Anzeigetext, Ebene, Begründung (PFLICHT, OPTIONAL, KEINE)
CREATE TABLE IF NOT EXISTS pacht.vorgang_aktionsart (
    code                VARCHAR(40) PRIMARY KEY,
    bezeichnung         VARCHAR(120) NOT NULL,
    ebene               VARCHAR(12) NOT NULL CHECK (ebene IN ('FACHLICH', 'BEARBEITUNG', 'TECHNISCH')),
    begruendung         VARCHAR(10) NOT NULL DEFAULT 'OPTIONAL' CHECK (begruendung IN ('PFLICHT', 'OPTIONAL', 'KEINE')),
    sortierung          INTEGER NOT NULL DEFAULT 100
);

INSERT INTO pacht.vorgang_aktionsart (code, bezeichnung, ebene, begruendung, sortierung) VALUES
    ('ALTBESTAND', 'aus dem Altbestand übernommen', 'FACHLICH', 'KEINE', 2),
    ('VERTRAG_ANGELEGT', 'Vertrag angelegt', 'FACHLICH', 'OPTIONAL', 10),
    ('VERTRAG_STATUS', 'Vertragsstatus geändert', 'FACHLICH', 'OPTIONAL', 11),
    ('VERTRAG_GEAENDERT', 'Vertragsangaben geändert', 'BEARBEITUNG', 'OPTIONAL', 12),
    ('VERTRAG_KOPIERT', 'Vertrag kopiert', 'FACHLICH', 'KEINE', 13),
    ('VERTRAG_ZUSAMMENGEFUEHRT', 'Verträge zusammengeführt', 'FACHLICH', 'OPTIONAL', 14),
    ('VERTRAG_GELOESCHT', 'Vertrag gelöscht', 'FACHLICH', 'PFLICHT', 15),
    ('PAECHTERWECHSEL', 'Pächter des Vertrags gewechselt', 'FACHLICH', 'OPTIONAL', 20),
    ('PAECHTER_ANGELEGT', 'Pächter angelegt', 'FACHLICH', 'KEINE', 21),
    ('PAECHTER_GEAENDERT', 'Pächterangaben geändert', 'BEARBEITUNG', 'OPTIONAL', 22),
    ('PAECHTER_AKTIV', 'Pächter aktiviert bzw. deaktiviert', 'FACHLICH', 'OPTIONAL', 23),
    ('PAECHTER_GELOESCHT', 'Pächter gelöscht', 'FACHLICH', 'OPTIONAL', 24),
    ('PAECHTER_VERTRAG', 'Vertrag des Pächters', 'FACHLICH', 'KEINE', 25),
    ('PACHTFLAECHE_ANGELEGT', 'Pachtfläche angelegt', 'FACHLICH', 'OPTIONAL', 30),
    ('PACHTFLAECHE_GEAENDERT', 'Angaben der Pachtfläche geändert', 'BEARBEITUNG', 'OPTIONAL', 31),
    ('PACHTFLAECHE_GEOMETRIE', 'Pachtfläche zugeschnitten', 'FACHLICH', 'PFLICHT', 32),
    ('PACHTFLAECHE_BEENDET', 'Pachtfläche beendet', 'FACHLICH', 'PFLICHT', 33),
    ('PACHTFLAECHE_REAKTIVIERT', 'Pachtfläche wieder aktiviert', 'FACHLICH', 'PFLICHT', 34),
    ('PACHTFLAECHE_GELOESCHT', 'Pachtfläche gelöscht', 'FACHLICH', 'PFLICHT', 35),
    ('PACHTFLAECHE_ANGABEN', 'Angaben der Pachtfläche geändert (mit Grund)', 'FACHLICH', 'PFLICHT', 36),
    ('PACHTFLAECHE_VERTRAG', 'Pachtfläche anderem Vertrag zugeordnet', 'FACHLICH', 'PFLICHT', 37),
    ('PACHTFLAECHE_WEITERVERPACHTET', 'Pachtfläche weiterverpachtet', 'FACHLICH', 'PFLICHT', 38),
    ('KATASTER_FORTFUEHRUNG', 'ALKIS-Fortführung übernommen', 'FACHLICH', 'OPTIONAL', 40),
    ('FLURSTUECK_VERPACHTET', 'Flurstück (teilweise) verpachtet', 'FACHLICH', 'KEINE', 50),
    ('FLURSTUECK_PACHT_BEENDET', 'Flurstück nicht mehr (in diesem Los) verpachtet', 'FACHLICH', 'KEINE', 51),
    ('DOKUMENT_ABGELEGT', 'Dokument abgelegt', 'FACHLICH', 'KEINE', 60),
    ('DOKUMENT_GEAENDERT', 'Dokument geändert', 'BEARBEITUNG', 'OPTIONAL', 61),
    ('DOKUMENT_UMGEHAENGT', 'Dokument anderem Vertrag zugeordnet', 'FACHLICH', 'OPTIONAL', 62),
    ('DOKUMENT_ENTFERNT', 'Dokument entfernt', 'FACHLICH', 'OPTIONAL', 63),
    ('KLON_GEPRUEFT', 'kopierten Vertrag geprüft', 'FACHLICH', 'KEINE', 16),
    ('AUFGABE_ANGELEGT', 'Aufgabe angelegt', 'FACHLICH', 'KEINE', 70),
    ('AUFGABE_ERLEDIGT', 'Aufgabe erledigt', 'FACHLICH', 'OPTIONAL', 71),
    ('AUFGABE_VERWORFEN', 'Aufgabe verworfen', 'FACHLICH', 'OPTIONAL', 72),
    ('AUFGABE_WIEDER_OFFEN', 'Aufgabe wieder geöffnet', 'FACHLICH', 'KEINE', 73),
    ('HISTORIE', 'Eintrag der Historie', 'FACHLICH', 'OPTIONAL', 90),
    ('DB_INSERT', 'Datensatz angelegt', 'TECHNISCH', 'KEINE', 100),
    ('DB_UPDATE', 'Datensatz geändert', 'TECHNISCH', 'KEINE', 101),
    ('DB_DELETE', 'Datensatz gelöscht', 'TECHNISCH', 'KEINE', 102),
    ('VORGANG_BEREINIGT', 'Personendaten im Protokoll bereinigt', 'TECHNISCH', 'KEINE', 103)
ON CONFLICT (code) DO NOTHING;

-- Zuschnitt (mit Pflichtgrund, früher in der Historie) ist ein fachlicher Schritt: Katalog und bereits erfasste
-- Einträge einmalig umstufen
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pacht.vorgang_aktionsart WHERE code = 'PACHTFLAECHE_GEOMETRIE' AND ebene = 'BEARBEITUNG') THEN
        UPDATE pacht.vorgang_aktionsart SET ebene = 'FACHLICH' WHERE code = 'PACHTFLAECHE_GEOMETRIE';
        IF to_regclass('pacht.vorgang_aktion') IS NOT NULL THEN
            PERFORM set_config('pacht.vorgang_pflege', 'an', true);
            UPDATE pacht.vorgang_aktion SET ebene = 'FACHLICH'
            WHERE aktion = 'PACHTFLAECHE_GEOMETRIE' AND ebene = 'BEARBEITUNG';
            PERFORM set_config('pacht.vorgang_pflege', '', true);
        END IF;
    END IF;
END $$;

-- Lesbare Feldnamen für die Ebene „Bearbeitung“; bezeichnung NULL = nur technisch (z. B. Zeitstempel, Geometrie)
CREATE TABLE IF NOT EXISTS pacht.vorgang_feld (
    tabelle             VARCHAR(40) NOT NULL,
    spalte              VARCHAR(60) NOT NULL,
    bezeichnung         VARCHAR(80),
    PRIMARY KEY (tabelle, spalte)
);

INSERT INTO pacht.vorgang_feld (tabelle, spalte, bezeichnung) VALUES
    ('vertrag', 'vertragsnummer', 'Vertragsnummer'), ('vertrag', 'vertragsart', 'Vertragsart'),
    ('vertrag', 'pachtbeginn', 'Pachtbeginn'), ('vertrag', 'pachtende', 'Pachtende'),
    ('vertrag', 'kuendigungsfrist_monate', 'Kündigungsfrist (Monate)'),
    ('vertrag', 'auto_verlaengerung_jahre', 'Verlängerung (Jahre)'), ('vertrag', 'zahlungsweise', 'Zahlungsweise'),
    ('vertrag', 'faelligkeitstag', 'Fälligkeit'), ('vertrag', 'pachtzins_pauschal_eur', 'Pauschalpacht (€)'),
    ('vertrag', 'aktenzeichen', 'Aktenzeichen'), ('vertrag', 'besondere_vereinbarungen', 'Besondere Vereinbarungen'),
    ('vertrag', 'version', 'Version'), ('vertrag', 'vorgänger_vertrag_id', 'Vorgängervertrag'),
    ('vertrag', 'status', NULL), ('vertrag', 'paechter_id', NULL),
    ('vertrag', 'erstellt_am', NULL), ('vertrag', 'aktualisiert_am', NULL),
    ('partei', 'partei_nr', 'Pächter-Nr.'), ('partei', 'rolle', 'Rolle'), ('partei', 'anrede', 'Anrede'),
    ('partei', 'nachname_oder_firma', 'Name/Firma'), ('partei', 'vorname', 'Vorname'),
    ('partei', 'betriebsnummer_lw', 'Betriebsnummer'), ('partei', 'strasse_hausnr', 'Straße'),
    ('partei', 'plz', 'PLZ'), ('partei', 'ort', 'Ort'), ('partei', 'telefon', 'Telefon'), ('partei', 'email', 'E-Mail'),
    ('partei', 'iban', 'IBAN'), ('partei', 'sepa_mandat_ref', 'SEPA-Mandat'), ('partei', 'kassenzeichen_hkr', 'Kassenzeichen'),
    ('partei', 'bemerkung', 'Bemerkung'), ('partei', 'aktiv', NULL),
    ('partei', 'erstellt_am', NULL), ('partei', 'aktualisiert_am', NULL),
    ('pacht_flaeche', 'los_bezeichnung', 'Los-Bezeichnung'), ('pacht_flaeche', 'nutzungsart_code', 'Nutzungsart'),
    ('pacht_flaeche', 'ist_teilflaeche', 'Teilfläche'), ('pacht_flaeche', 'berechnungsmodus', 'Berechnung'),
    ('pacht_flaeche', 'preis_pro_einheit_eur', 'Preis'), ('pacht_flaeche', 'flaeche_vertrag_m2', 'Vertragsfläche (m²)'),
    ('pacht_flaeche', 'pachtzins_berechnet_eur', 'Pachtzins (€)'), ('pacht_flaeche', 'bewirtschafter_partei_id', 'Bewirtschafter'),
    ('pacht_flaeche', 'auflagen', 'Auflagen'), ('pacht_flaeche', 'auto_alkis_clip', 'automatischer Zuschnitt'),
    ('pacht_flaeche', 'flaeche_gis_m2', NULL), ('pacht_flaeche', 'aktiv', NULL), ('pacht_flaeche', 'vertrag_id', NULL),
    ('pacht_flaeche', 'geom', NULL), ('pacht_flaeche', 'beendet_am', NULL),
    ('pacht_flaeche', 'erstellt_am', NULL), ('pacht_flaeche', 'aktualisiert_am', NULL),
    ('dokument', 'titel', 'Titel'), ('dokument', 'dokument_art_code', 'Dokumentart'), ('dokument', 'version', 'Version'),
    ('dokument', 'ist_aktiv', 'aktive Version'), ('dokument', 'dokument_datum', 'Datum'), ('dokument', 'bemerkung', 'Bemerkung'),
    ('dokument', 'dateiname', 'Dateiname'), ('dokument', 'vertrag_id', NULL), ('dokument', 'metadaten', NULL),
    ('dokument', 'inhalt', NULL), ('dokument', 'erstellt_am', NULL)
ON CONFLICT (tabelle, spalte) DO NOTHING;

-- Protokolle pflegen bzw. abschalten (Core #8) darf nur der Eigentümer des Schemas pacht und die Rolle pacht_bestand
-- (Wiederherstellen einer Sicherung, Importe mit „Bestand ersetzen“). Maßgeblich ist der angemeldete Benutzer
-- (session_user) – auch innerhalb einer SECURITY-DEFINER-Funktion. Für alle anderen bleiben die Schalter
-- pacht.vorgang und pacht.protokoll = 'aus' wirkungslos.
CREATE OR REPLACE FUNCTION pacht.fn_protokoll_pflege_erlaubt() RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RETURN TRUE;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN
        RETURN pg_has_role(session_user, 'pacht_bestand', 'MEMBER');
    END IF;
    RETURN FALSE;
END $$;

CREATE OR REPLACE FUNCTION pacht.fn_protokoll_aus(p_schalter TEXT) RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF COALESCE(current_setting(p_schalter, true), '') <> 'aus' THEN
        RETURN FALSE;
    END IF;
    RETURN pacht.fn_protokoll_pflege_erlaubt();
END $$;

-- Nur anfügen: Ändern und Löschen von Aktionen bzw. Vorgängen nur im Pflegemodus des Tabelleneigentümers bzw. der
-- Rolle pacht_bestand (Wiederherstellung einer Sicherung durch die Web-Anwendung, ohne Schemarechte, #367)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_schutz() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF COALESCE(current_setting('pacht.vorgang_pflege', true), '') = 'an' THEN
        IF pg_has_role(current_user, (SELECT relowner FROM pg_class WHERE oid = TG_RELID), 'MEMBER') THEN
            RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN
            IF pg_has_role(current_user, 'pacht_bestand', 'MEMBER') THEN
                RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
            END IF;
        END IF;
    END IF;
    IF TG_TABLE_NAME = 'vorgang' AND TG_OP = 'UPDATE' THEN  -- (PL/pgSQL wertet UND nicht verkürzt aus)
        IF NEW.id = OLD.id AND NEW.objekt_art = OLD.objekt_art AND NEW.objekt_schluessel = OLD.objekt_schluessel
           AND (NEW.vorgangsnummer IS NOT DISTINCT FROM OLD.vorgangsnummer OR OLD.vorgangsnummer IS NULL)
           AND NEW.eroeffnet_am = OLD.eroeffnet_am THEN
            RETURN NEW;  -- Nummer (einmalig), Bezeichnung und Abschluss dürfen sich ändern
        END IF;
    END IF;
    RAISE EXCEPTION 'Vorgänge sind revisionssicher: % auf %.% ist nicht erlaubt', TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME;
END $$;

DROP TRIGGER IF EXISTS trg_vorgang_aktion_schutz ON pacht.vorgang_aktion;
CREATE TRIGGER trg_vorgang_aktion_schutz BEFORE UPDATE OR DELETE ON pacht.vorgang_aktion
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_schutz();
DROP TRIGGER IF EXISTS trg_vorgang_schutz ON pacht.vorgang;
CREATE TRIGGER trg_vorgang_schutz BEFORE UPDATE OR DELETE ON pacht.vorgang
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_schutz();

-- Neue Einträge (Core #8): Datenbankbenutzer und Zeitpunkt setzt die Datenbank, versiegelt wird nur nachträglich.
-- Ausgenommen sind Eigentümer und pacht_bestand (Altbestand übernehmen, Sicherung zurückschreiben).
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_aktion_eintrag() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT pacht.fn_protokoll_pflege_erlaubt() THEN
        NEW.db_benutzer := session_user;
        NEW.zeitpunkt := clock_timestamp();
        NEW.kette := NULL;
        NEW.pruefsumme := NULL;
    END IF;
    RETURN NEW;
END $$;

-- Prüfsummen-Kette (Integrität): Einträge werden nachträglich in fester Reihenfolge versiegelt – laufende Nummer
-- `kette` und SHA-256 über den Inhalt und die Prüfsumme des Vorgängers. Eine veränderte, eingeschobene oder entfernte
-- Zeile fällt bei fn_vorgang_pruefen auf.
ALTER TABLE pacht.vorgang_aktion ADD COLUMN IF NOT EXISTS kette BIGINT;
ALTER TABLE pacht.vorgang_aktion ADD COLUMN IF NOT EXISTS pruefsumme CHAR(64);
-- Bereinigte Einträge (Core #11): Prüfsumme über den bereinigten Inhalt und die ursprüngliche Prüfsumme
ALTER TABLE pacht.vorgang_aktion ADD COLUMN IF NOT EXISTS bereinigt_pruefsumme CHAR(64);
CREATE UNIQUE INDEX IF NOT EXISTS uq_vorgang_aktion_kette ON pacht.vorgang_aktion (kette);

DROP TRIGGER IF EXISTS trg_vorgang_aktion_eintrag ON pacht.vorgang_aktion;
CREATE TRIGGER trg_vorgang_aktion_eintrag BEFORE INSERT ON pacht.vorgang_aktion
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_aktion_eintrag();

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_pruefsumme(a pacht.vorgang_aktion, p_vorher TEXT) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT encode(sha256(convert_to(concat_ws(chr(31), COALESCE(p_vorher, ''), a.kette::text, a.id::text,
        a.vorgang_id::text, to_char(a.zeitpunkt AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US'), a.akteur,
        COALESCE(a.akteur_name, ''), a.db_benutzer, a.aktion, a.ebene, COALESCE(a.text, ''), COALESCE(a.grund, ''),
        COALESCE(a.details::text, ''), COALESCE(a.quelle, ''), COALESCE(a.geschaeftsvorfall::text, '')), 'UTF8')), 'hex')
$$;

-- Versiegeln: alle noch nicht versiegelten Einträge (nach id) an die Kette anhängen; Anzahl. Läuft mit den Rechten
-- des Eigentümers (die Arbeitsplätze dürfen Einträge sonst nicht ändern).
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_versiegeln() RETURNS INTEGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pacht, public AS $$
DECLARE
    r pacht.vorgang_aktion%ROWTYPE;
    v_kette BIGINT;
    v_vorher TEXT;
    n INTEGER := 0;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('pacht.vorgang_versiegeln'));
    SELECT a.kette, a.pruefsumme INTO v_kette, v_vorher FROM pacht.vorgang_aktion a
    WHERE a.kette IS NOT NULL ORDER BY a.kette DESC LIMIT 1;
    v_kette := COALESCE(v_kette, 0);
    PERFORM set_config('pacht.vorgang_pflege', 'an', true);
    FOR r IN SELECT * FROM pacht.vorgang_aktion WHERE kette IS NULL ORDER BY id FOR UPDATE LOOP
        v_kette := v_kette + 1;
        r.kette := v_kette;
        v_vorher := pacht.fn_vorgang_pruefsumme(r, v_vorher);
        UPDATE pacht.vorgang_aktion SET kette = v_kette, pruefsumme = v_vorher WHERE id = r.id;
        n := n + 1;
    END LOOP;
    PERFORM set_config('pacht.vorgang_pflege', '', true);
    RETURN n;
END $$;

-- Summe bereinigter Einträge (Core #11): steht im Vermerk VORGANG_BEREINIGT, der selbst in der Kette liegt
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_bereinigt_summe(p_ids BIGINT[]) RETURNS TEXT LANGUAGE sql STABLE AS $$
    SELECT encode(sha256(convert_to(COALESCE(string_agg(a.id::text || ':' || COALESCE(a.bereinigt_pruefsumme, ''), ','
                                                        ORDER BY a.id), ''), 'UTF8')), 'hex')
    FROM pacht.vorgang_aktion a WHERE a.id = ANY(p_ids)
$$;

-- dieselbe Summe zum Stand eines Vermerks (Kette p_kette): Hat ein späterer Vermerk einen Eintrag erneut geändert
-- (Pseudonymisierung), gilt dessen dort festgehaltene frühere Prüfsumme (details.vorher)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_bereinigt_summe_bis(p_ids BIGINT[], p_kette BIGINT) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT encode(sha256(convert_to(COALESCE(string_agg(a.id::text || ':' || COALESCE(
        (SELECT v.details -> 'vorher' ->> a.id::text FROM pacht.vorgang_aktion v
         WHERE v.aktion = 'VORGANG_BEREINIGT' AND v.kette > p_kette AND v.details -> 'vorher' ? a.id::text
         ORDER BY v.kette LIMIT 1),
        a.bereinigt_pruefsumme, ''), ',' ORDER BY a.id), ''), 'UTF8')), 'hex')
    FROM pacht.vorgang_aktion a WHERE a.id = ANY(p_ids)
$$;

-- Prüfen: Kette nachrechnen; je Auffälligkeit eine Zeile (leer = in Ordnung)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_pruefen() RETURNS TABLE (kette BIGINT, aktion_id BIGINT, befund TEXT)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    r pacht.vorgang_aktion%ROWTYPE;
    v_soll BIGINT := 0;
    v_vorher TEXT;
BEGIN
    FOR r IN SELECT * FROM pacht.vorgang_aktion a WHERE a.kette IS NOT NULL ORDER BY a.kette LOOP
        v_soll := v_soll + 1;
        IF r.kette <> v_soll THEN
            kette := r.kette; aktion_id := r.id;
            befund := 'Lücke: ' || (r.kette - v_soll) || ' Eintrag/Einträge vor Nr. ' || r.kette || ' fehlen';
            RETURN NEXT;
            v_soll := r.kette;
        END IF;
        IF r.bereinigt_pruefsumme IS NOT NULL THEN
            -- bereinigt (Core #11): der Inhalt passt zur Prüfsumme der Bereinigung, die Kette läuft mit der
            -- ursprünglichen Prüfsumme weiter; der Vermerk VORGANG_BEREINIGT sichert die Bereinigung selbst
            IF r.bereinigt_pruefsumme IS DISTINCT FROM pacht.fn_vorgang_pruefsumme(r, r.pruefsumme) THEN
                kette := r.kette; aktion_id := r.id;
                befund := 'Prüfsumme des bereinigten Eintrags stimmt nicht – Eintrag verändert';
                RETURN NEXT;
            END IF;
        ELSIF r.pruefsumme IS DISTINCT FROM pacht.fn_vorgang_pruefsumme(r, v_vorher) THEN
            kette := r.kette; aktion_id := r.id;
            befund := 'Prüfsumme stimmt nicht – Eintrag verändert oder Vorgänger entfernt';
            RETURN NEXT;
        END IF;
        v_vorher := r.pruefsumme;
    END LOOP;
    FOR r IN SELECT * FROM pacht.vorgang_aktion a WHERE a.aktion = 'VORGANG_BEREINIGT' AND a.kette IS NOT NULL
             ORDER BY a.kette LOOP
        IF r.details ->> 'pruefsumme' IS DISTINCT FROM pacht.fn_vorgang_bereinigt_summe_bis(
               ARRAY(SELECT x::bigint FROM jsonb_array_elements_text(r.details -> 'aktionen') x), r.kette) THEN
            kette := r.kette; aktion_id := r.id;
            befund := 'Bereinigte Einträge passen nicht zum Vermerk der Bereinigung – Einträge verändert';
            RETURN NEXT;
        END IF;
    END LOOP;
    FOR r IN SELECT * FROM pacht.vorgang_aktion a WHERE a.bereinigt_pruefsumme IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM pacht.vorgang_aktion v WHERE v.aktion = 'VORGANG_BEREINIGT'
                             AND v.kette IS NOT NULL AND v.details -> 'aktionen' @> to_jsonb(a.id))
             ORDER BY a.kette LOOP
        kette := r.kette; aktion_id := r.id;
        befund := 'Eintrag als bereinigt gekennzeichnet, aber ohne Vermerk der Bereinigung';
        RETURN NEXT;
    END LOOP;
END $$;

-- Anker (Core #8): Ein gekürztes Ende der Kette fällt bei fn_vorgang_pruefen nicht auf. Wer Anzahl und letzte
-- Prüfsumme außerhalb der Datenbank festhält (Web: Ergebnis der letzten Prüfung in der Auftragsverwaltung), prüft
-- damit später, ob der damals letzte Eintrag unverändert vorhanden ist. Leer = in Ordnung.
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_anker_pruefen(p_kette BIGINT, p_pruefsumme TEXT) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT CASE
        WHEN p_kette IS NULL OR p_kette <= 0 THEN NULL
        WHEN NOT EXISTS (SELECT 1 FROM pacht.vorgang_aktion WHERE kette = p_kette)
            THEN 'Anker: Eintrag Nr. ' || p_kette || ' fehlt – Kette gekürzt oder neu aufgebaut'
        WHEN (SELECT pruefsumme FROM pacht.vorgang_aktion WHERE kette = p_kette) IS DISTINCT FROM p_pruefsumme
            THEN 'Anker: Prüfsumme von Eintrag Nr. ' || p_kette || ' weicht vom festgehaltenen Stand ab'
    END
$$;

-- Ältere Einträge nachträglich bereinigen (Core #11): Bankverbindung und Kontaktdaten der Pächter aus Einträgen
-- entfernen, die vor dem Schutz der Felder entstanden. Nur der Eigentümer des Schemas, einmalig bzw. wiederholbar.
-- Die Kette bleibt gültig: Ein bereinigter Eintrag behält seine Prüfsumme (die Kette läuft damit weiter, auch für
-- festgehaltene Anker) und bekommt eine zweite über den bereinigten Inhalt. Je Vorgang hält ein neuer Eintrag
-- VORGANG_BEREINIGT die Summe der bereinigten Einträge fest; er wird sofort versiegelt. fn_vorgang_pruefen prüft beides.
-- Vorher muss die Kette ohne Befund sein. Ergebnis: Zahl der bereinigten Einträge.
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_personendaten_bereinigen() RETURNS INTEGER
LANGUAGE plpgsql SET search_path = pacht, public AS $$
DECLARE
    r pacht.vorgang_aktion%ROWTYPE;
    v_details JSONB;
    v_text TEXT;
    v_ids BIGINT[] := ARRAY[]::BIGINT[];
    v_vorgang RECORD;
    n INTEGER := 0;
BEGIN
    IF NOT pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RAISE EXCEPTION 'Bereinigen darf nur der Eigentümer des Schemas pacht.' USING ERRCODE = 'insufficient_privilege';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtext('pacht.vorgang_versiegeln'));
    PERFORM pacht.fn_vorgang_versiegeln();
    IF EXISTS (SELECT 1 FROM pacht.fn_vorgang_pruefen()) THEN
        RAISE EXCEPTION 'Die Prüfkette der Vorgänge meldet Befunde – vor dem Bereinigen klären (fn_vorgang_pruefen).';
    END IF;
    PERFORM set_config('pacht.vorgang_pflege', 'an', true);
    FOR r IN SELECT * FROM pacht.vorgang_aktion a
             WHERE a.kette IS NOT NULL AND a.bereinigt_pruefsumme IS NULL
               AND (a.details ->> 'tabelle' = 'partei' OR a.aktion IN ('PAECHTER_GEAENDERT', 'PAECHTER_GELOESCHT'))
             ORDER BY a.id FOR UPDATE LOOP
        v_details := r.details;
        v_text := r.text;
        IF r.details ->> 'tabelle' = 'partei' THEN
            IF r.details ? 'aenderung' THEN
                v_details := jsonb_set(v_details, '{aenderung}',
                                       pacht.fn_vorgang_diff_schuetzen('partei', r.details -> 'aenderung'));
            END IF;
            IF r.details ? 'zeile' THEN
                v_details := jsonb_set(v_details, '{zeile}', pacht.fn_vorgang_zeile_schuetzen('partei', r.details -> 'zeile'));
            END IF;
        ELSIF r.aktion = 'PAECHTER_GEAENDERT' THEN
            v_details := pacht.fn_vorgang_diff_schuetzen('partei', r.details);
            IF v_details IS DISTINCT FROM r.details THEN
                v_text := COALESCE(pacht.fn_vorgang_aenderungstext('partei', v_details), r.text);
            END IF;
        ELSIF r.details ? 'zeile' THEN  -- PAECHTER_GELOESCHT
            v_details := jsonb_set(v_details, '{zeile}', pacht.fn_vorgang_zeile_schuetzen('partei', r.details -> 'zeile'));
        END IF;
        IF v_details IS NOT DISTINCT FROM r.details AND v_text IS NOT DISTINCT FROM r.text THEN
            CONTINUE;
        END IF;
        r.details := v_details;
        r.text := v_text;
        UPDATE pacht.vorgang_aktion SET details = v_details, text = v_text,
               bereinigt_pruefsumme = pacht.fn_vorgang_pruefsumme(r, r.pruefsumme)
        WHERE id = r.id;
        v_ids := v_ids || r.id;
        n := n + 1;
    END LOOP;
    PERFORM set_config('pacht.vorgang_pflege', '', true);
    FOR v_vorgang IN SELECT g.id, g.objekt_art, g.objekt_schluessel, array_agg(a.id ORDER BY a.id) AS ids
                     FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = a.vorgang_id
                     WHERE a.id = ANY(v_ids)
                     GROUP BY g.id, g.objekt_art, g.objekt_schluessel ORDER BY g.id LOOP
        PERFORM pacht.fn_vorgang_aktion(v_vorgang.objekt_art, v_vorgang.objekt_schluessel, NULL, 'VORGANG_BEREINIGT',
            'TECHNISCH', cardinality(v_vorgang.ids) || ' Einträge ohne Bankverbindung und Kontaktdaten (Datenschutz)',
            jsonb_build_object('aktionen', to_jsonb(v_vorgang.ids),
                               'pruefsumme', pacht.fn_vorgang_bereinigt_summe(v_vorgang.ids)),
            NULL, NULL, NULL, 'Bereinigung');
    END LOOP;
    PERFORM pacht.fn_vorgang_versiegeln();
    RETURN n;
END $$;
REVOKE EXECUTE ON FUNCTION pacht.fn_vorgang_personendaten_bereinigen() FROM PUBLIC;

-- Pseudonymisieren (Core #11): Name und Anschrift gelöschter Pächter nach einer Frist in Vorgängen, Aufgabennotizen
-- und Löschprotokoll ersetzen durch „<Partei-Nr.> (gelöscht)“. Frist: Einstellung datenschutz.pseudonymisieren_jahre
-- (Vorgabe 10 Jahre, ändert die Verwaltung), gerechnet ab „Pächter gelöscht“. Erfasst werden der Vorgang des Pächters
-- (Bezeichnung, Texte, Begründungen, Angaben zur Person in den Details) und Einträge anderer Vorgänge, die ihn über
-- paechter_id, alt, neu, von oder nach nennen. Frei geschriebene Texte ändern sich nur, wo der Name wörtlich steht.
-- Die Kette läuft wie bei der Bereinigung weiter; ein schon bereinigter Eintrag gibt seine frühere Prüfsumme der
-- Bereinigung an den neuen Vermerk weiter (details.vorher), damit der ältere Vermerk nachprüfbar bleibt.
-- Nur der Eigentümer des Schemas; mit p_probelauf (Vorgabe) wird nur gezählt. Je Pächter eine Zeile.
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_pseudonym_felder() RETURNS TEXT[] LANGUAGE sql IMMUTABLE AS $$
    SELECT ARRAY['anrede', 'nachname_oder_firma', 'vorname', 'betriebsnummer_lw', 'strasse_hausnr', 'plz', 'ort',
                 'bemerkung']
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_zeile_pseudonym(p JSONB) RETURNS JSONB LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN jsonb_typeof(p) = 'object' THEN p || COALESCE((
        SELECT jsonb_object_agg(k, to_jsonb('(pseudonymisiert)'::text))
        FROM unnest(pacht.fn_vorgang_pseudonym_felder()) k WHERE NULLIF(p ->> k, '') IS NOT NULL), '{}'::jsonb)
        ELSE p END
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_diff_pseudonym(p JSONB) RETURNS JSONB LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN jsonb_typeof(p) = 'object' THEN p || COALESCE((
        SELECT jsonb_object_agg(k, jsonb_build_array(
            CASE WHEN NULLIF(p -> k ->> 0, '') IS NULL THEN p -> k -> 0 ELSE to_jsonb('(pseudonymisiert)'::text) END,
            CASE WHEN NULLIF(p -> k ->> 1, '') IS NULL THEN p -> k -> 1 ELSE to_jsonb('(pseudonymisiert)'::text) END))
        FROM unnest(pacht.fn_vorgang_pseudonym_felder()) k WHERE jsonb_typeof(p -> k) = 'array'), '{}'::jsonb)
        ELSE p END
$$;

-- Namen eines Pächters ersetzen: zuerst „Name (Nr.)“ durch die Nummer, dann den Namen; längere Namen zuerst
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_namen_ersetzen(p_text TEXT, p_namen TEXT[], p_nr TEXT, p_pseudonym TEXT)
RETURNS TEXT LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    v_name TEXT;
BEGIN
    IF p_text IS NULL THEN
        RETURN NULL;
    END IF;
    FOREACH v_name IN ARRAY COALESCE(p_namen, ARRAY[]::TEXT[]) LOOP
        p_text := replace(p_text, v_name || ' (' || p_nr || ')', p_pseudonym);
        p_text := replace(p_text, v_name, p_pseudonym);
    END LOOP;
    RETURN p_text;
END $$;

CREATE OR REPLACE FUNCTION pacht.fn_paechter_pseudonymisieren(p_probelauf BOOLEAN DEFAULT TRUE,
                                                              p_jahre INTEGER DEFAULT NULL)
RETURNS TABLE (partei_id INTEGER, pseudonym TEXT, geloescht_am TIMESTAMPTZ, eintraege INTEGER, notizen INTEGER,
               loeschungen INTEGER)
LANGUAGE plpgsql SET search_path = pacht, public AS $$
#variable_conflict use_column
DECLARE
    v_jahre INTEGER;
    g RECORD;
    r pacht.vorgang_aktion%ROWTYPE;
    v_nr TEXT;
    v_namen TEXT[];
    v_name TEXT;
    v_text TEXT;
    v_grund TEXT;
    v_details JSONB;
    v_ids BIGINT[];
    v_vorher JSONB;
    v_vorgang RECORD;
    v_n INTEGER;
BEGIN
    IF NOT pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RAISE EXCEPTION 'Pseudonymisieren darf nur der Eigentümer des Schemas pacht.' USING ERRCODE = 'insufficient_privilege';
    END IF;
    v_jahre := COALESCE(p_jahre, (SELECT NULLIF(btrim(e.wert), '')::integer FROM pacht.einstellung e
                                  WHERE e.schluessel = 'datenschutz.pseudonymisieren_jahre'), 10);
    IF v_jahre < 1 THEN
        RAISE EXCEPTION 'Die Frist zum Pseudonymisieren muss mindestens ein Jahr betragen.';
    END IF;
    IF NOT p_probelauf THEN
        PERFORM pg_advisory_xact_lock(hashtext('pacht.vorgang_versiegeln'));
        PERFORM pacht.fn_vorgang_versiegeln();
        IF EXISTS (SELECT 1 FROM pacht.fn_vorgang_pruefen()) THEN
            RAISE EXCEPTION 'Die Prüfkette der Vorgänge meldet Befunde – vor dem Pseudonymisieren klären (fn_vorgang_pruefen).';
        END IF;
    END IF;
    FOR g IN
        SELECT v.id AS vorgang_id, v.objekt_schluessel AS schluessel, v.bezeichnung, l.zeitpunkt, l.zeile
        FROM pacht.vorgang v
        CROSS JOIN LATERAL (SELECT a.zeitpunkt, a.details -> 'zeile' AS zeile FROM pacht.vorgang_aktion a
                            WHERE a.vorgang_id = v.id AND a.aktion = 'PAECHTER_GELOESCHT'
                            ORDER BY a.id DESC LIMIT 1) l
        WHERE v.objekt_art = 'PAECHTER' AND v.objekt_schluessel ~ '^[0-9]+$'
          AND l.zeitpunkt < now() - make_interval(years => v_jahre)
          AND NOT EXISTS (SELECT 1 FROM pacht.partei p WHERE p.id = v.objekt_schluessel::integer)
          AND NOT EXISTS (SELECT 1 FROM pacht.vorgang_aktion b WHERE b.vorgang_id = v.id
                          AND b.aktion = 'VORGANG_BEREINIGT' AND b.details ->> 'anlass' = 'pseudonymisierung')
        ORDER BY v.id
    LOOP
        partei_id := g.schluessel::integer;
        v_nr := COALESCE(NULLIF(g.zeile ->> 'partei_nr', ''), 'P' || g.schluessel);
        pseudonym := v_nr || ' (gelöscht)';
        geloescht_am := g.zeitpunkt;
        -- jeder Name, unter dem der Pächter im Vorgang stand (auch vor einer Namensänderung), mindestens 3 Zeichen
        WITH q AS (
            SELECT a.details -> 'zeile' AS z,
                   CASE WHEN a.aktion = 'PAECHTER_GEAENDERT' THEN a.details ELSE a.details -> 'aenderung' END AS d
            FROM pacht.vorgang_aktion a WHERE a.vorgang_id = g.vorgang_id),
        nn AS (SELECT z ->> 'nachname_oder_firma' AS w FROM q WHERE jsonb_typeof(z) = 'object'
               UNION SELECT d -> 'nachname_oder_firma' ->> i FROM q, generate_series(0, 1) i
                     WHERE jsonb_typeof(d -> 'nachname_oder_firma') = 'array'),
        vn AS (SELECT NULLIF(z ->> 'vorname', '') AS w FROM q WHERE jsonb_typeof(z) = 'object'
               UNION SELECT NULLIF(d -> 'vorname' ->> i, '') FROM q, generate_series(0, 1) i
                     WHERE jsonb_typeof(d -> 'vorname') = 'array'),
        namen AS (SELECT nn.w || COALESCE(', ' || vn.w, '') AS name FROM nn CROSS JOIN vn
                  WHERE NULLIF(nn.w, '') IS NOT NULL
                  UNION SELECT g.bezeichnung)
        SELECT array_agg(name ORDER BY length(name) DESC, name) INTO v_namen FROM namen
        WHERE length(name) >= 3 AND name NOT LIKE '(%)' AND name <> pseudonym;
        v_ids := ARRAY[]::BIGINT[];
        v_n := 0;
        FOR r IN SELECT a.* FROM pacht.vorgang_aktion a
                 WHERE a.aktion <> 'VORGANG_BEREINIGT'
                   AND (a.vorgang_id = g.vorgang_id
                        OR EXISTS (SELECT 1 FROM unnest(ARRAY['paechter_id', 'alt', 'neu', 'von', 'nach']) k
                                   WHERE a.details -> k = to_jsonb(g.schluessel::integer)))
                 ORDER BY a.id FOR UPDATE LOOP
            v_details := r.details;
            v_text := r.text;
            IF r.vorgang_id = g.vorgang_id THEN
                IF jsonb_typeof(v_details) = 'object' AND v_details ? 'zeile' THEN
                    v_details := jsonb_set(v_details, '{zeile}', pacht.fn_vorgang_zeile_pseudonym(v_details -> 'zeile'));
                END IF;
                IF jsonb_typeof(v_details) = 'object' AND v_details ? 'aenderung' THEN
                    v_details := jsonb_set(v_details, '{aenderung}',
                                           pacht.fn_vorgang_diff_pseudonym(v_details -> 'aenderung'));
                END IF;
                IF r.aktion = 'PAECHTER_GEAENDERT' THEN
                    v_details := pacht.fn_vorgang_diff_pseudonym(v_details);
                    IF v_details IS DISTINCT FROM r.details THEN
                        v_text := COALESCE(pacht.fn_vorgang_aenderungstext('partei', v_details), v_text);
                    END IF;
                END IF;
            END IF;
            v_text := pacht.fn_vorgang_namen_ersetzen(v_text, v_namen, v_nr, pseudonym);
            v_grund := pacht.fn_vorgang_namen_ersetzen(r.grund, v_namen, v_nr, pseudonym);
            IF v_details IS NOT DISTINCT FROM r.details AND v_text IS NOT DISTINCT FROM r.text
               AND v_grund IS NOT DISTINCT FROM r.grund THEN
                CONTINUE;
            END IF;
            v_n := v_n + 1;
            IF p_probelauf THEN
                CONTINUE;
            END IF;
            IF r.bereinigt_pruefsumme IS NOT NULL THEN
                v_vorher := COALESCE(v_vorher, '{}'::jsonb) || jsonb_build_object(r.id::text, r.bereinigt_pruefsumme);
            END IF;
            r.details := v_details;
            r.text := v_text;
            r.grund := v_grund;
            PERFORM set_config('pacht.vorgang_pflege', 'an', true);
            UPDATE pacht.vorgang_aktion SET details = v_details, text = v_text, grund = v_grund,
                   bereinigt_pruefsumme = pacht.fn_vorgang_pruefsumme(r, r.pruefsumme)
            WHERE id = r.id;
            PERFORM set_config('pacht.vorgang_pflege', '', true);
            v_ids := v_ids || r.id;
        END LOOP;
        eintraege := v_n;

        -- Aufgabennotizen „Pächter <Name> (<Nr.>) gelöscht …“ (pachtkern/paechter_entfernen.py)
        notizen := 0;
        IF to_regclass('pacht.aufgabe_notiz') IS NOT NULL THEN
            FOREACH v_name IN ARRAY COALESCE(v_namen, ARRAY[]::TEXT[]) LOOP
                IF p_probelauf THEN
                    notizen := notizen + (SELECT count(*) FROM pacht.aufgabe_notiz n
                                          WHERE strpos(n.text, 'Pächter ' || v_name || ' (' || v_nr || ')') > 0);
                ELSE
                    UPDATE pacht.aufgabe_notiz n SET text = replace(n.text, 'Pächter ' || v_name || ' (' || v_nr || ')',
                                                                    'Pächter ' || v_nr)
                    WHERE strpos(n.text, 'Pächter ' || v_name || ' (' || v_nr || ')') > 0;
                    GET DIAGNOSTICS v_n = ROW_COUNT;
                    notizen := notizen + v_n;
                END IF;
            END LOOP;
        END IF;

        -- Löschprotokoll der Verträge (Spalte paechter; die Pächter-ID steht in daten)
        loeschungen := 0;
        IF to_regclass('pacht.vertrag_loeschung') IS NOT NULL THEN
            IF p_probelauf THEN
                loeschungen := (SELECT count(*) FROM pacht.vertrag_loeschung l
                                WHERE l.daten ->> 'paechter_id' = g.schluessel AND l.paechter IS DISTINCT FROM pseudonym);
            ELSE
                UPDATE pacht.vertrag_loeschung l SET paechter = pseudonym
                WHERE l.daten ->> 'paechter_id' = g.schluessel AND l.paechter IS DISTINCT FROM pseudonym;
                GET DIAGNOSTICS loeschungen = ROW_COUNT;
            END IF;
        END IF;

        IF NOT p_probelauf THEN
            UPDATE pacht.vorgang SET bezeichnung = pseudonym,
                   abschlussgrund = pacht.fn_vorgang_namen_ersetzen(abschlussgrund, v_namen, v_nr, pseudonym)
            WHERE id = g.vorgang_id;
            -- je betroffenem Vorgang ein Vermerk; der Vorgang des Pächters bekommt ihn immer (erledigt-Kennzeichen)
            FOR v_vorgang IN
                SELECT o.id, o.objekt_art, o.objekt_schluessel,
                       COALESCE(array_agg(a.id ORDER BY a.id) FILTER (WHERE a.id IS NOT NULL), ARRAY[]::BIGINT[]) AS ids
                FROM pacht.vorgang o LEFT JOIN pacht.vorgang_aktion a ON a.vorgang_id = o.id AND a.id = ANY(v_ids)
                WHERE o.id = g.vorgang_id OR a.id IS NOT NULL
                GROUP BY o.id, o.objekt_art, o.objekt_schluessel ORDER BY o.id LOOP
                PERFORM pacht.fn_vorgang_aktion(v_vorgang.objekt_art, v_vorgang.objekt_schluessel, NULL,
                    'VORGANG_BEREINIGT', 'TECHNISCH',
                    cardinality(v_vorgang.ids) || ' Einträge pseudonymisiert: Pächter ' || pseudonym || ', '
                    || v_jahre || ' Jahre nach der Löschung (Datenschutz)',
                    jsonb_strip_nulls(jsonb_build_object(
                        'anlass', 'pseudonymisierung', 'partei_id', partei_id, 'jahre', v_jahre,
                        'aktionen', to_jsonb(v_vorgang.ids),
                        'pruefsumme', pacht.fn_vorgang_bereinigt_summe(v_vorgang.ids),
                        'vorher', (SELECT jsonb_object_agg(k, w) FROM jsonb_each_text(v_vorher) AS e(k, w)
                                   WHERE k::bigint = ANY(v_vorgang.ids)))),
                    NULL, NULL, NULL, 'Pseudonymisierung');
            END LOOP;
            v_vorher := NULL;
        END IF;
        RETURN NEXT;
    END LOOP;
    IF NOT p_probelauf THEN
        PERFORM pacht.fn_vorgang_versiegeln();
    END IF;
END $$;
REVOKE EXECUTE ON FUNCTION pacht.fn_paechter_pseudonymisieren(BOOLEAN, INTEGER) FROM PUBLIC;

-- Vorgang holen bzw. eröffnen (mit Eintrag „Vorgang eröffnet“)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang(p_art TEXT, p_schluessel TEXT, p_bezeichnung TEXT DEFAULT NULL,
                                            p_zeitpunkt TIMESTAMPTZ DEFAULT NULL)
RETURNS INTEGER LANGUAGE plpgsql AS $$
DECLARE
    v_id INTEGER;
BEGIN
    SELECT id INTO v_id FROM pacht.vorgang WHERE objekt_art = p_art AND objekt_schluessel = btrim(p_schluessel);
    IF v_id IS NOT NULL THEN
        RETURN v_id;
    END IF;
    INSERT INTO pacht.vorgang (objekt_art, objekt_schluessel, bezeichnung, eroeffnet_am)
    VALUES (p_art, btrim(p_schluessel), p_bezeichnung, COALESCE(p_zeitpunkt, clock_timestamp()))
    ON CONFLICT (objekt_art, objekt_schluessel) DO NOTHING
    RETURNING id INTO v_id;
    IF v_id IS NULL THEN  -- gleichzeitig angelegt
        SELECT id INTO v_id FROM pacht.vorgang WHERE objekt_art = p_art AND objekt_schluessel = btrim(p_schluessel);
        RETURN v_id;
    END IF;
    UPDATE pacht.vorgang SET vorgangsnummer = 'VG-' || left(p_art, 1) || '-' || lpad(v_id::text, 6, '0')
    WHERE id = v_id;
    RETURN v_id;
END $$;

-- Aktion protokollieren (Akteur, Begründung und Quelle aus den Sitzungseinstellungen). Der Akteur ist die Angabe der
-- Anwendung (Anmeldename bzw. Benutzer der Web-Anwendung); verlässlich ist db_benutzer (session_user, vom Trigger
-- trg_vorgang_aktion_eintrag gesetzt) – deshalb persönliche Datenbank-Logins je Arbeitsplatz.
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_aktion(
    p_art TEXT, p_schluessel TEXT, p_bezeichnung TEXT, p_aktion TEXT, p_ebene TEXT, p_text TEXT,
    p_details JSONB DEFAULT NULL, p_grund TEXT DEFAULT NULL, p_zeitpunkt TIMESTAMPTZ DEFAULT NULL,
    p_akteur TEXT DEFAULT NULL, p_quelle TEXT DEFAULT NULL)
RETURNS BIGINT LANGUAGE plpgsql SECURITY DEFINER SET search_path = pacht, public AS $$
DECLARE
    v_vorgang INTEGER;
    v_akteur TEXT;
    v_id BIGINT;
BEGIN
    IF p_schluessel IS NULL OR btrim(p_schluessel) = '' THEN
        RETURN NULL;
    END IF;
    -- Einträge schreibt nur diese Funktion (Arbeitsplätze haben kein INSERT auf vorgang_aktion, Core #8); einen
    -- früheren Zeitpunkt dürfen nur Eigentümer und pacht_bestand angeben (Altbestand, Sicherung)
    IF NOT pacht.fn_protokoll_pflege_erlaubt() THEN
        p_zeitpunkt := NULL;
    END IF;
    v_vorgang := pacht.fn_vorgang(p_art, p_schluessel, p_bezeichnung, p_zeitpunkt);
    IF p_bezeichnung IS NOT NULL THEN
        UPDATE pacht.vorgang SET bezeichnung = p_bezeichnung
        WHERE id = v_vorgang AND bezeichnung IS DISTINCT FROM p_bezeichnung;
    END IF;
    v_akteur := COALESCE(NULLIF(p_akteur, ''), NULLIF(current_setting('pacht.bearbeiter', true), ''), session_user);
    INSERT INTO pacht.vorgang_aktion (vorgang_id, zeitpunkt, akteur, akteur_name, aktion, ebene, text, grund, details,
                                      quelle, geschaeftsvorfall)
    VALUES (v_vorgang, COALESCE(p_zeitpunkt, clock_timestamp()), v_akteur,
            (SELECT e.name || COALESCE(', ' || e.dienststelle, '') FROM pacht.ersteller e
             WHERE e.anmeldename IS NOT NULL AND lower(e.anmeldename) = lower(v_akteur) LIMIT 1),
            p_aktion, p_ebene, p_text,
            COALESCE(NULLIF(p_grund, ''), NULLIF(current_setting('pacht.aenderungsgrund', true), '')),
            p_details,
            COALESCE(NULLIF(p_quelle, ''), NULLIF(current_setting('pacht.quelle', true), ''),
                     CASE WHEN current_setting('application_name', true) ILIKE 'QGIS%'
                               OR current_setting('application_name', true) ILIKE '% external'
                          THEN 'QGIS (Kartenbearbeitung)' END,
                     NULLIF(current_setting('application_name', true), ''), 'Datenbank'),
            txid_current())
    RETURNING id INTO v_id;
    RETURN v_id;
END $$;

-- Wert für lesbare Texte: Datum TT.MM.JJJJ, ja/nein, leer = „–“. Nur echte Kalenderdaten werden umgewandelt –
-- eine Telefonnummer wie „0521-55-66“ bleibt Text (sonst scheiterte die ganze Änderung, #313).
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_wert(p JSONB) RETURNS TEXT LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    t TEXT;
BEGIN
    IF p IS NULL OR jsonb_typeof(p) = 'null' THEN
        RETURN '–';
    END IF;
    IF jsonb_typeof(p) = 'boolean' THEN
        RETURN CASE WHEN p::text = 'true' THEN 'ja' ELSE 'nein' END;
    END IF;
    t := p #>> '{}';
    IF jsonb_typeof(p) = 'string' AND t = '' THEN
        RETURN '–';
    END IF;
    IF jsonb_typeof(p) = 'string' AND t ~ '^\d{4}-\d{2}-\d{2}$' THEN
        BEGIN
            RETURN to_char(t::date, 'DD.MM.YYYY');
        EXCEPTION WHEN datetime_field_overflow OR invalid_datetime_format THEN
            RETURN t;
        END;
    END IF;
    RETURN left(t, 200);
END $$;

-- Geänderte Spalten: {spalte: [alt, neu]} (ohne Geometrie- und Binärinhalte)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_diff(p_alt JSONB, p_neu JSONB) RETURNS JSONB LANGUAGE sql IMMUTABLE AS $$
    SELECT COALESCE(jsonb_object_agg(k, jsonb_build_array(p_alt -> k, p_neu -> k)), '{}'::jsonb)
    FROM (SELECT DISTINCT k FROM jsonb_object_keys(COALESCE(p_alt, '{}'::jsonb) || COALESCE(p_neu, '{}'::jsonb)) k) s
    WHERE (p_alt -> k) IS DISTINCT FROM (p_neu -> k)
$$;

-- Lesbarer Text der Bearbeitung: „Pachtende: 31.12.2026 → 31.12.2030; Aktenzeichen: – → AZ 1“
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_aenderungstext(p_tabelle TEXT, p_diff JSONB) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT string_agg(COALESCE(f.bezeichnung, d.key) || ': ' || pacht.fn_vorgang_wert(d.value -> 0) || ' → '
                      || pacht.fn_vorgang_wert(d.value -> 1), '; ' ORDER BY COALESCE(f.bezeichnung, d.key))
    FROM jsonb_each(p_diff) d
    LEFT JOIN pacht.vorgang_feld f ON f.tabelle = p_tabelle AND f.spalte = d.key
    WHERE NOT EXISTS (SELECT 1 FROM pacht.vorgang_feld x WHERE x.tabelle = p_tabelle AND x.spalte = d.key
                      AND x.bezeichnung IS NULL)
$$;

-- Zeile als JSON ohne Geometrie- und Binärspalten
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_zeile(p JSONB) RETURNS JSONB LANGUAGE sql IMMUTABLE AS $$
    SELECT p - 'geom' - 'inhalt' - 'schnitt_geom' - 'flurstueck_geom_snapshot' - 'alt_geom'
$$;

-- Geschützte Felder (Core #11): Bankverbindung und Kontaktdaten der Pächter. Das Protokoll hält nur fest, ob sie
-- erfasst bzw. geändert wurden, nicht ihre Werte – sonst blieben sie nach dem Löschen des Pächters stehen.
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_geschuetzt(p_tabelle TEXT) RETURNS TEXT[] LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN p_tabelle = 'partei' THEN ARRAY['iban', 'sepa_mandat_ref', 'kassenzeichen_hkr', 'telefon', 'email']
                ELSE ARRAY[]::TEXT[] END
$$;

-- Zeile ohne die Werte geschützter Felder: ein belegtes Feld wird „(erfasst)“
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_zeile_schuetzen(p_tabelle TEXT, p JSONB) RETURNS JSONB
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN p IS NULL OR jsonb_typeof(p) <> 'object' THEN p
                ELSE p || COALESCE((SELECT jsonb_object_agg(k, '(erfasst)'::text)
                                    FROM unnest(pacht.fn_vorgang_geschuetzt(p_tabelle)) k
                                    WHERE NULLIF(p ->> k, '') IS NOT NULL), '{}'::jsonb) END
$$;

-- Änderung {spalte: [alt, neu]} ohne die Werte geschützter Felder: „(alter Wert)“ bzw. „(neuer Wert)“, leer bleibt leer
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_diff_schuetzen(p_tabelle TEXT, p_diff JSONB) RETURNS JSONB
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN p_diff IS NULL OR jsonb_typeof(p_diff) <> 'object' THEN p_diff
                ELSE p_diff || COALESCE((
                    SELECT jsonb_object_agg(k, jsonb_build_array(
                        CASE WHEN NULLIF(p_diff -> k ->> 0, '') IS NULL THEN p_diff -> k -> 0
                             ELSE to_jsonb('(alter Wert)'::text) END,
                        CASE WHEN NULLIF(p_diff -> k ->> 1, '') IS NULL THEN p_diff -> k -> 1
                             ELSE to_jsonb('(neuer Wert)'::text) END))
                    FROM unnest(pacht.fn_vorgang_geschuetzt(p_tabelle)) k
                    WHERE jsonb_typeof(p_diff -> k) = 'array'), '{}'::jsonb) END
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_partei_name(p_id INTEGER) RETURNS TEXT LANGUAGE sql STABLE AS $$
    SELECT nachname_oder_firma || COALESCE(', ' || vorname, '') FROM pacht.partei WHERE id = p_id
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_vertrag_nr(p_id INTEGER) RETURNS TEXT LANGUAGE sql STABLE AS $$
    SELECT vertragsnummer FROM pacht.vertrag WHERE id = p_id
$$;

-- Erfassung je Tabelle: fachlich, Bearbeitung und technisch
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_erfassen() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_alt JSONB := CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN pacht.fn_vorgang_zeile(to_jsonb(OLD)) END;
    v_neu JSONB := CASE WHEN TG_OP IN ('INSERT', 'UPDATE') THEN pacht.fn_vorgang_zeile(to_jsonb(NEW)) END;
    v_zeile JSONB := COALESCE(v_neu, v_alt);
    v_diff JSONB;
    v_text TEXT;
    v_art TEXT;
    v_schluessel TEXT;
    v_bez TEXT;
    v_tech JSONB;
BEGIN
    IF pacht.fn_protokoll_aus('pacht.vorgang') THEN
        RETURN NULL;
    END IF;
    IF TG_OP = 'UPDATE' THEN
        v_diff := pacht.fn_vorgang_diff(v_alt, v_neu);
        IF TG_TABLE_NAME IN ('pacht_flaeche', 'pacht_flurstueck_ref', 'teilflaeche')
           AND (to_jsonb(OLD) -> 'geom') IS DISTINCT FROM (to_jsonb(NEW) -> 'geom') THEN
            v_diff := v_diff || '{"geom": ["(Geometrie)", "(geändert)"]}'::jsonb;
        END IF;
        IF v_diff = '{}'::jsonb OR v_diff - 'aktualisiert_am' = '{}'::jsonb THEN
            RETURN NULL;  -- nichts Wesentliches geändert
        END IF;
    END IF;

    -- Objekt des technischen Eintrags
    IF TG_TABLE_NAME = 'vertrag' THEN
        v_art := 'VERTRAG'; v_schluessel := v_zeile ->> 'id'; v_bez := v_zeile ->> 'vertragsnummer';
    ELSIF TG_TABLE_NAME = 'partei' THEN
        v_art := 'PAECHTER'; v_schluessel := v_zeile ->> 'id';
        v_bez := (v_zeile ->> 'nachname_oder_firma') || COALESCE(', ' || (v_zeile ->> 'vorname'), '');
    ELSIF TG_TABLE_NAME IN ('pacht_flaeche', 'dokument') THEN
        v_art := 'VERTRAG'; v_schluessel := v_zeile ->> 'vertrag_id';
        v_bez := pacht.fn_vorgang_vertrag_nr((v_zeile ->> 'vertrag_id')::int);
    ELSE  -- pacht_flurstueck_ref, teilflaeche
        v_art := 'FLURSTUECK'; v_schluessel := btrim(v_zeile ->> 'alkis_gml_id');
        v_bez := COALESCE(v_zeile ->> 'flurstueckskennzeichen',
                          (SELECT flurstueckskennzeichen FROM public.v_alkis_flurstuecke_aktuell
                           WHERE gml_id = v_zeile ->> 'alkis_gml_id' LIMIT 1));
    END IF;
    v_tech := jsonb_build_object('tabelle', TG_TABLE_NAME, 'operation', TG_OP, 'id', v_zeile -> 'id');
    IF TG_OP = 'UPDATE' THEN
        v_tech := v_tech || jsonb_build_object('aenderung', pacht.fn_vorgang_diff_schuetzen(TG_TABLE_NAME, v_diff));
    ELSE
        v_tech := v_tech || jsonb_build_object('zeile', pacht.fn_vorgang_zeile_schuetzen(TG_TABLE_NAME, v_zeile));
    END IF;
    PERFORM pacht.fn_vorgang_aktion(v_art, v_schluessel, v_bez, 'DB_' || TG_OP, 'TECHNISCH',
                                    TG_TABLE_NAME || ': ' || TG_OP
                                    || CASE WHEN TG_OP = 'UPDATE'
                                            THEN ' (' || (SELECT string_agg(k, ', ' ORDER BY k)
                                                         FROM jsonb_object_keys(v_diff) k) || ')' ELSE '' END,
                                    v_tech);

    -- fachlich bzw. Bearbeitung
    IF TG_TABLE_NAME = 'vertrag' THEN
        IF TG_OP = 'INSERT' THEN
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'VERTRAG_ANGELEGT', 'FACHLICH',
                'Vertrag ' || v_bez || ' angelegt – Pächter ' || COALESCE(pacht.fn_vorgang_partei_name(NEW.paechter_id), '?')
                || ', Status ' || COALESCE(NEW.status, '–') || COALESCE(', Pachtbeginn ' || to_char(NEW.pachtbeginn, 'DD.MM.YYYY'), ''),
                jsonb_build_object('paechter_id', NEW.paechter_id, 'status', NEW.status));
            PERFORM pacht.fn_vorgang_aktion('PAECHTER', NEW.paechter_id::text, pacht.fn_vorgang_partei_name(NEW.paechter_id),
                'PAECHTER_VERTRAG', 'FACHLICH', 'Vertrag ' || v_bez || ' angelegt',
                jsonb_build_object('vertrag_id', NEW.id, 'vertragsnummer', v_bez));
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.status IS DISTINCT FROM OLD.status THEN
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'VERTRAG_STATUS', 'FACHLICH',
                    'Status: ' || COALESCE(OLD.status, '–') || ' → ' || COALESCE(NEW.status, '–'),
                    jsonb_build_object('alt', OLD.status, 'neu', NEW.status));
            END IF;
            IF NEW.paechter_id IS DISTINCT FROM OLD.paechter_id THEN
                v_text := COALESCE(pacht.fn_vorgang_partei_name(OLD.paechter_id), '?') || ' → '
                          || COALESCE(pacht.fn_vorgang_partei_name(NEW.paechter_id), '?');
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'PAECHTERWECHSEL', 'FACHLICH',
                    'Pächter: ' || v_text, jsonb_build_object('alt', OLD.paechter_id, 'neu', NEW.paechter_id));
                PERFORM pacht.fn_vorgang_aktion('PAECHTER', OLD.paechter_id::text, pacht.fn_vorgang_partei_name(OLD.paechter_id),
                    'PAECHTER_VERTRAG', 'FACHLICH', 'Vertrag ' || v_bez || ' abgegeben an '
                    || COALESCE(pacht.fn_vorgang_partei_name(NEW.paechter_id), '?'),
                    jsonb_build_object('vertrag_id', NEW.id, 'vertragsnummer', v_bez, 'nach', NEW.paechter_id));
                PERFORM pacht.fn_vorgang_aktion('PAECHTER', NEW.paechter_id::text, pacht.fn_vorgang_partei_name(NEW.paechter_id),
                    'PAECHTER_VERTRAG', 'FACHLICH', 'Vertrag ' || v_bez || ' übernommen von '
                    || COALESCE(pacht.fn_vorgang_partei_name(OLD.paechter_id), '?'),
                    jsonb_build_object('vertrag_id', NEW.id, 'vertragsnummer', v_bez, 'von', OLD.paechter_id));
            END IF;
            v_text := pacht.fn_vorgang_aenderungstext('vertrag', v_diff);
            IF v_text IS NOT NULL THEN
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'VERTRAG_GEAENDERT', 'BEARBEITUNG',
                    v_text, v_diff - 'aktualisiert_am');
            END IF;
        ELSE
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'VERTRAG_GELOESCHT', 'FACHLICH',
                'Vertrag ' || v_bez || ' gelöscht', jsonb_build_object('zeile', v_alt));
            PERFORM pacht.fn_vorgang_aktion('PAECHTER', OLD.paechter_id::text, pacht.fn_vorgang_partei_name(OLD.paechter_id),
                'PAECHTER_VERTRAG', 'FACHLICH', 'Vertrag ' || v_bez || ' gelöscht',
                jsonb_build_object('vertrag_id', OLD.id, 'vertragsnummer', v_bez));
            UPDATE pacht.vorgang SET abgeschlossen_am = clock_timestamp(),
                abschlussgrund = 'Vertrag gelöscht' || COALESCE(': ' || NULLIF(current_setting('pacht.aenderungsgrund', true), ''), '')
            WHERE objekt_art = 'VERTRAG' AND objekt_schluessel = v_schluessel AND abgeschlossen_am IS NULL;
        END IF;
    ELSIF TG_TABLE_NAME = 'partei' THEN
        IF TG_OP = 'INSERT' THEN
            PERFORM pacht.fn_vorgang_aktion('PAECHTER', v_schluessel, v_bez, 'PAECHTER_ANGELEGT', 'FACHLICH',
                'Pächter ' || v_bez || COALESCE(' (' || NEW.partei_nr || ')', '') || ' angelegt', NULL);
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.aktiv IS DISTINCT FROM OLD.aktiv THEN
                PERFORM pacht.fn_vorgang_aktion('PAECHTER', v_schluessel, v_bez, 'PAECHTER_AKTIV', 'FACHLICH',
                    CASE WHEN NEW.aktiv THEN 'Pächter aktiviert' ELSE 'Pächter deaktiviert' END, NULL);
            END IF;
            v_diff := pacht.fn_vorgang_diff_schuetzen('partei', v_diff);  -- Core #11: ohne Bankdaten und Kontakt
            v_text := pacht.fn_vorgang_aenderungstext('partei', v_diff);
            IF v_text IS NOT NULL THEN
                PERFORM pacht.fn_vorgang_aktion('PAECHTER', v_schluessel, v_bez, 'PAECHTER_GEAENDERT', 'BEARBEITUNG',
                    v_text, v_diff - 'aktualisiert_am');
            END IF;
        ELSE
            PERFORM pacht.fn_vorgang_aktion('PAECHTER', v_schluessel, v_bez, 'PAECHTER_GELOESCHT', 'FACHLICH',
                'Pächter ' || v_bez || ' gelöscht', jsonb_build_object('zeile', pacht.fn_vorgang_zeile_schuetzen('partei', v_alt)));
            UPDATE pacht.vorgang SET abgeschlossen_am = clock_timestamp(), abschlussgrund = 'Pächter gelöscht'
            WHERE objekt_art = 'PAECHTER' AND objekt_schluessel = v_schluessel AND abgeschlossen_am IS NULL;
        END IF;
    ELSIF TG_TABLE_NAME = 'pacht_flaeche' THEN
        IF TG_OP = 'INSERT' THEN
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'PACHTFLAECHE_ANGELEGT', 'FACHLICH',
                'Pachtfläche ' || COALESCE(NEW.los_bezeichnung, '#' || NEW.id) || ' angelegt ('
                || COALESCE(NEW.nutzungsart_code, '–') || ', ' || COALESCE(round(NEW.flaeche_gis_m2)::text, '?') || ' m²)',
                jsonb_build_object('pacht_flaeche_id', NEW.id, 'los', NEW.los_bezeichnung));
        ELSIF TG_OP = 'UPDATE' THEN
            -- Beenden, Vertragswechsel und Zuschnitt stehen über die Historie im Vorgang
            v_text := pacht.fn_vorgang_aenderungstext('pacht_flaeche', v_diff);
            IF v_text IS NOT NULL THEN
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'PACHTFLAECHE_GEAENDERT', 'BEARBEITUNG',
                    'Pachtfläche ' || COALESCE(NEW.los_bezeichnung, '#' || NEW.id) || ': ' || v_text,
                    (v_diff - 'aktualisiert_am' - 'geom') || jsonb_build_object('pacht_flaeche_id', NEW.id));
            END IF;
        END IF;
    ELSIF TG_TABLE_NAME = 'dokument' THEN
        IF TG_OP = 'INSERT' THEN
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'DOKUMENT_ABGELEGT', 'FACHLICH',
                NEW.dokument_art_code || ': ' || NEW.titel || COALESCE(' (Version ' || NEW.version || ')', ''),
                jsonb_build_object('dokument_id', NEW.id, 'dateiname', NEW.dateiname));
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.vertrag_id IS DISTINCT FROM OLD.vertrag_id THEN
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', OLD.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(OLD.vertrag_id),
                    'DOKUMENT_UMGEHAENGT', 'FACHLICH', '„' || NEW.titel || '“ an Vertrag '
                    || COALESCE(pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id), '?') || ' abgegeben',
                    jsonb_build_object('dokument_id', NEW.id, 'nach', NEW.vertrag_id));
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'DOKUMENT_UMGEHAENGT', 'FACHLICH',
                    '„' || NEW.titel || '“ von Vertrag ' || COALESCE(pacht.fn_vorgang_vertrag_nr(OLD.vertrag_id), '?')
                    || ' übernommen', jsonb_build_object('dokument_id', NEW.id, 'von', OLD.vertrag_id));
            END IF;
            v_text := pacht.fn_vorgang_aenderungstext('dokument', v_diff);
            IF v_text IS NOT NULL THEN
                PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'DOKUMENT_GEAENDERT', 'BEARBEITUNG',
                    '„' || NEW.titel || '“: ' || v_text, (v_diff - 'metadaten') || jsonb_build_object('dokument_id', NEW.id));
            END IF;
        ELSE
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', v_schluessel, v_bez, 'DOKUMENT_ENTFERNT', 'FACHLICH',
                OLD.dokument_art_code || ': ' || OLD.titel || COALESCE(' (Version ' || OLD.version || ')', ''),
                jsonb_build_object('dokument_id', OLD.id, 'dateiname', OLD.dateiname));
        END IF;
    END IF;
    RETURN NULL;
END $$;

-- Flurstück verpachtet bzw. nicht mehr verpachtet: am Ende der Transaktion abgleichen (die Flurstücksbezüge werden
-- beim Zuschnitt gelöscht und neu angelegt – erst der Endstand zählt)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_flurstueck() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_ref JSONB := to_jsonb(COALESCE(NEW, OLD));
    v_gml TEXT := btrim(v_ref ->> 'alkis_gml_id');
    v_pf INTEGER := (v_ref ->> 'pacht_flaeche_id')::int;
    v_aktiv BOOLEAN;
    v_letzt TEXT;
    v_letzt_details JSONB;
    v_info RECORD;
BEGIN
    IF pacht.fn_protokoll_aus('pacht.vorgang') OR v_gml IS NULL THEN
        RETURN NULL;
    END IF;
    SELECT EXISTS (SELECT 1 FROM pacht.pacht_flurstueck_ref r JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id
                   WHERE btrim(r.alkis_gml_id) = v_gml AND r.pacht_flaeche_id = v_pf
                     AND r.status_zuordnung = 'AKTIV' AND pf.aktiv) INTO v_aktiv;
    SELECT a.aktion, a.details INTO v_letzt, v_letzt_details FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = a.vorgang_id
    WHERE g.objekt_art = 'FLURSTUECK' AND g.objekt_schluessel = v_gml
      AND a.aktion IN ('FLURSTUECK_VERPACHTET', 'FLURSTUECK_PACHT_BEENDET')
      AND (a.details ->> 'pacht_flaeche_id')::int = v_pf
    ORDER BY a.id DESC LIMIT 1;
    IF v_aktiv = (v_letzt = 'FLURSTUECK_VERPACHTET') AND v_letzt IS NOT NULL THEN
        RETURN NULL;  -- Stand bereits festgehalten
    END IF;
    IF NOT v_aktiv AND v_letzt IS NULL THEN
        RETURN NULL;
    END IF;
    -- dieselben Typen wie im zweiten Zweig (text): sonst scheitert der zwischengespeicherte Plan, wenn in einer
    -- Transaktion beide Zweige laufen (z. B. Lose verschmelzen: eines bleibt, eines ist gelöscht; #336)
    SELECT pf.los_bezeichnung::text AS los_bezeichnung, v.id AS vertrag_id, v.vertragsnummer::text AS vertragsnummer,
           pacht.fn_vorgang_partei_name(v.paechter_id)::text AS paechter,
           (SELECT r.flaeche_schnitt_gis_m2 FROM pacht.pacht_flurstueck_ref r
            WHERE btrim(r.alkis_gml_id) = v_gml AND r.pacht_flaeche_id = v_pf ORDER BY r.id DESC LIMIT 1)::numeric AS m2,
           (SELECT r.status_zuordnung FROM pacht.pacht_flurstueck_ref r
            WHERE btrim(r.alkis_gml_id) = v_gml AND r.pacht_flaeche_id = v_pf ORDER BY r.id DESC LIMIT 1)::text AS status
    INTO v_info
    FROM pacht.pacht_flaeche pf LEFT JOIN pacht.vertrag v ON v.id = pf.vertrag_id WHERE pf.id = v_pf;
    IF v_info.vertragsnummer IS NULL THEN  -- Pachtlos bzw. Vertrag gelöscht: Angaben aus dem letzten Eintrag
        SELECT v_letzt_details ->> 'los' AS los_bezeichnung, (v_letzt_details ->> 'vertrag_id')::int AS vertrag_id,
               v_letzt_details ->> 'vertragsnummer' AS vertragsnummer, v_letzt_details ->> 'paechter' AS paechter,
               NULL::numeric AS m2, NULL::text AS status
        INTO v_info;
    END IF;
    PERFORM pacht.fn_vorgang_aktion('FLURSTUECK', v_gml, v_ref ->> 'flurstueckskennzeichen',
        CASE WHEN v_aktiv THEN 'FLURSTUECK_VERPACHTET' ELSE 'FLURSTUECK_PACHT_BEENDET' END, 'FACHLICH',
        CASE WHEN v_aktiv THEN 'verpachtet: ' ELSE 'nicht mehr verpachtet: ' END
        || COALESCE(v_info.los_bezeichnung, 'Pachtlos #' || v_pf) || ' – Vertrag ' || COALESCE(v_info.vertragsnummer, '?')
        || COALESCE(' (' || v_info.paechter || ')', '')
        || CASE WHEN v_aktiv AND v_info.m2 IS NOT NULL THEN ', ' || round(v_info.m2) || ' m²' ELSE '' END
        || CASE WHEN NOT v_aktiv AND v_info.status = 'HISTORISCH_FORTGEFUEHRT' THEN ' (ALKIS-Fortführung)' ELSE '' END,
        jsonb_build_object('pacht_flaeche_id', v_pf, 'vertrag_id', v_info.vertrag_id,
                           'vertragsnummer', v_info.vertragsnummer, 'los', v_info.los_bezeichnung,
                           'paechter', v_info.paechter));
    RETURN NULL;
END $$;

-- Historie (bisherige Tabelle) in den Vorgang des Vertrags spiegeln
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_historie_code(p_typ TEXT) RETURNS TEXT LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE p_typ
        WHEN 'KATASTER_FORTFUEHRUNG' THEN 'KATASTER_FORTFUEHRUNG'
        WHEN 'TEILFLAECHE_ZUSCHNITT' THEN 'PACHTFLAECHE_GEOMETRIE'
        WHEN 'VERTRAG_ZUSAMMENFUEHRUNG' THEN 'VERTRAG_ZUSAMMENGEFUEHRT'
        WHEN 'PACHTFLAECHE_BEENDET' THEN 'PACHTFLAECHE_BEENDET'
        WHEN 'PACHTFLAECHE_REAKTIVIERT' THEN 'PACHTFLAECHE_REAKTIVIERT'
        WHEN 'PACHTFLAECHE_GELOESCHT' THEN 'PACHTFLAECHE_GELOESCHT'
        WHEN 'ANGABEN_GEAENDERT' THEN 'PACHTFLAECHE_ANGABEN'
        WHEN 'VERTRAG_GEWECHSELT' THEN 'PACHTFLAECHE_VERTRAG'
        WHEN 'WEITERVERPACHTET' THEN 'PACHTFLAECHE_WEITERVERPACHTET'
        ELSE 'HISTORIE' END
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_historie_text(h pacht.fortfuehrung_historie) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT COALESCE((SELECT bezeichnung FROM pacht.vorgang_aktionsart
                     WHERE code = pacht.fn_vorgang_historie_code(h.ereignis_typ)), h.ereignis_typ)
        || COALESCE(' – ' || h.los_bezeichnung, '')
        || CASE WHEN h.alt_flurstuecke_text IS NOT NULL OR h.neu_flurstuecke_text IS NOT NULL
                THEN ': ' || COALESCE(h.alt_flurstuecke_text, '–') || ' → ' || COALESCE(h.neu_flurstuecke_text, '–')
                ELSE '' END
        || CASE WHEN h.alt_flaeche_m2 IS NOT NULL OR h.neu_flaeche_m2 IS NOT NULL
                THEN ' (' || COALESCE(round(h.alt_flaeche_m2)::text, '–') || ' → '
                     || COALESCE(round(h.neu_flaeche_m2)::text, '–') || ' m²)' ELSE '' END
$$;

CREATE OR REPLACE FUNCTION pacht.fn_vorgang_historie() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_code TEXT := pacht.fn_vorgang_historie_code(NEW.ereignis_typ);
BEGIN
    IF pacht.fn_protokoll_aus('pacht.vorgang') THEN
        RETURN NULL;
    END IF;
    PERFORM pacht.fn_vorgang_aktion('VERTRAG', NEW.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id),
        v_code, COALESCE((SELECT ebene FROM pacht.vorgang_aktionsart WHERE code = v_code), 'FACHLICH'),
        pacht.fn_vorgang_historie_text(NEW),
        jsonb_build_object('historie_id', NEW.id, 'ereignis_typ', NEW.ereignis_typ, 'pacht_flaeche_id', NEW.pacht_flaeche_id,
                           'differenz_m2', NEW.differenz_flaeche_m2),
        NEW.bemerkung, NULL, NULLIF(NEW.bearbeiter, ''));
    RETURN NULL;
END $$;

-- Herkunft kopierter Verträge und Abschluss der Prüfung (pacht.vertrag_kopie)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_kopie() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF pacht.fn_protokoll_aus('pacht.vorgang') THEN
        RETURN NULL;
    END IF;
    IF TG_OP = 'INSERT' THEN
        PERFORM pacht.fn_vorgang_aktion('VERTRAG', NEW.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id),
            'VERTRAG_KOPIERT', 'FACHLICH', 'aus Vertrag ' || COALESCE(NEW.ursprung_nummer, '?') || ' entstanden ('
            || CASE NEW.art WHEN 'VERVIELFAELTIGUNG' THEN 'Vervielfältigung' ELSE 'Kopie' END || ', Flächen '
            || lower(COALESCE(NEW.flaechen, '–')) || ')', jsonb_build_object('ursprung_id', NEW.ursprung_id, 'art', NEW.art));
        IF NEW.ursprung_id IS NOT NULL THEN
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', NEW.ursprung_id::text, pacht.fn_vorgang_vertrag_nr(NEW.ursprung_id),
                'VERTRAG_KOPIERT', 'FACHLICH', 'kopiert nach Vertrag ' || COALESCE(pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id), '?')
                || ' (Flächen ' || lower(COALESCE(NEW.flaechen, '–')) || ')', jsonb_build_object('kopie_id', NEW.vertrag_id, 'art', NEW.art));
        END IF;
    ELSIF NEW.geprueft_am IS NOT NULL AND OLD.geprueft_am IS NULL THEN
        PERFORM pacht.fn_vorgang_aktion('VERTRAG', NEW.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id),
            'KLON_GEPRUEFT', 'FACHLICH', 'Kopie geprüft – Kennzeichen „noch zu prüfen“ entfernt', NULL, NULL, NULL,
            NULLIF(NEW.geprueft_von, ''));
    END IF;
    RETURN NULL;
END $$;

-- Aufgaben am Vertrag: angelegt, erledigt, verworfen, wieder geöffnet (pacht.aufgabe)
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_aufgabe() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_code TEXT;
BEGIN
    IF pacht.fn_protokoll_aus('pacht.vorgang') OR NEW.vertrag_id IS NULL THEN
        RETURN NULL;
    END IF;
    IF TG_OP = 'INSERT' THEN
        v_code := 'AUFGABE_ANGELEGT';
    ELSIF NEW.erledigt_am IS NOT NULL AND OLD.erledigt_am IS NULL THEN
        v_code := CASE WHEN NEW.status = 'VERWORFEN' THEN 'AUFGABE_VERWORFEN' ELSE 'AUFGABE_ERLEDIGT' END;
    ELSIF NEW.erledigt_am IS NULL AND OLD.erledigt_am IS NOT NULL THEN
        v_code := 'AUFGABE_WIEDER_OFFEN';
    ELSE
        RETURN NULL;
    END IF;
    PERFORM pacht.fn_vorgang_aktion('VERTRAG', NEW.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(NEW.vertrag_id),
        v_code, 'FACHLICH', '„' || NEW.titel || '“' || CASE WHEN v_code = 'AUFGABE_ANGELEGT' AND NEW.faellig_am IS NOT NULL
                                                       THEN ', fällig am ' || to_char(NEW.faellig_am, 'DD.MM.YYYY') ELSE '' END,
        jsonb_build_object('aufgabe_id', NEW.id), CASE WHEN v_code IN ('AUFGABE_ERLEDIGT', 'AUFGABE_VERWORFEN')
                                                       THEN NEW.erledigt_notiz END,
        NULL, CASE WHEN v_code IN ('AUFGABE_ERLEDIGT', 'AUFGABE_VERWORFEN') THEN NULLIF(NEW.erledigt_von, '') END);
    RETURN NULL;
END $$;

-- Trigger
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['vertrag', 'partei', 'pacht_flaeche', 'dokument', 'pacht_flurstueck_ref', 'teilflaeche'] LOOP
        IF to_regclass('pacht.' || t) IS NOT NULL THEN
            EXECUTE format('DROP TRIGGER IF EXISTS trg_vorgang_erfassen ON pacht.%I', t);
            EXECUTE format('CREATE TRIGGER trg_vorgang_erfassen AFTER INSERT OR UPDATE OR DELETE ON pacht.%I '
                           'FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_erfassen()', t);
        END IF;
    END LOOP;
END $$;

DROP TRIGGER IF EXISTS trg_vorgang_flurstueck ON pacht.pacht_flurstueck_ref;
CREATE CONSTRAINT TRIGGER trg_vorgang_flurstueck AFTER INSERT OR UPDATE OR DELETE ON pacht.pacht_flurstueck_ref
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_flurstueck();

DO $$
BEGIN
    IF to_regclass('pacht.vertrag_kopie') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS trg_vorgang_kopie ON pacht.vertrag_kopie;
        CREATE TRIGGER trg_vorgang_kopie AFTER INSERT OR UPDATE OF geprueft_am ON pacht.vertrag_kopie
            FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_kopie();
    END IF;
    DROP TRIGGER IF EXISTS trg_vorgang_aufgabe ON pacht.aufgabe;
    CREATE TRIGGER trg_vorgang_aufgabe AFTER INSERT OR UPDATE OF erledigt_am ON pacht.aufgabe
        FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_aufgabe();
END $$;

DROP TRIGGER IF EXISTS trg_vorgang_historie ON pacht.fortfuehrung_historie;
CREATE TRIGGER trg_vorgang_historie AFTER INSERT ON pacht.fortfuehrung_historie
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_historie();

-- Begründungspflicht in der Datenbank (#463, vorher nur Web: Migration 0006/0013 der Web-Anwendung): Verlangt der
-- Katalog (pacht.vorgang_aktionsart.begruendung = 'PFLICHT') für eine Aktion eine Begründung, lehnt die Datenbank
-- Einträge ohne Grund ab (Fehlercode PB001; DETAIL = Aktion, HINT = Bezeichnung) – für Aktionen aus den Dialogen der
-- Anwendungen: Verbindungen des Plugins bzw. Kerns (application_name „Kommunale Pachtverwaltung“) und der
-- Web-Anwendung (Quelle „Web …“). Ausgenommen sind
-- - Geometrie- und Systemaktionen: Zuschnitt (jede Geometrieänderung, auch in der Karte), ALKIS-Fortführung,
--   Altbestand und technische Einträge,
-- - Quellen ohne Dialog: Altbestand und Importe (Quelle mit „Import“), Kartenbearbeitung in QGIS und Skripte (eigene
--   Verbindungen ohne diesen application_name),
-- - zurückgeschriebene Geschichte im Pflegemodus (Sicherung; nur Eigentümer bzw. pacht_bestand).
CREATE OR REPLACE FUNCTION pacht.fn_vorgang_aktion_begruendung()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_bezeichnung TEXT;
    v_quelle TEXT := COALESCE(NEW.quelle, '');
BEGIN
    IF NULLIF(btrim(COALESCE(NEW.grund, '')), '') IS NOT NULL
       OR NEW.ebene = 'TECHNISCH'
       OR NEW.aktion IN ('PACHTFLAECHE_GEOMETRIE', 'KATASTER_FORTFUEHRUNG', 'ALTBESTAND')
       OR v_quelle = 'Altbestand' OR v_quelle ILIKE '%Import%'
       OR NOT (v_quelle LIKE 'Web%'
               OR COALESCE(current_setting('application_name', true), '') = 'Kommunale Pachtverwaltung') THEN
        RETURN NEW;
    END IF;
    IF COALESCE(current_setting('pacht.vorgang_pflege', true), '') = 'an' AND pacht.fn_protokoll_pflege_erlaubt() THEN
        RETURN NEW;
    END IF;
    SELECT bezeichnung INTO v_bezeichnung FROM pacht.vorgang_aktionsart
    WHERE code = NEW.aktion AND begruendung = 'PFLICHT';
    IF FOUND THEN
        RAISE EXCEPTION 'Für „%“ ist eine Begründung vorgeschrieben.', v_bezeichnung
            USING ERRCODE = 'PB001', DETAIL = NEW.aktion, HINT = v_bezeichnung;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_vorgang_aktion_begruendung ON pacht.vorgang_aktion;
CREATE TRIGGER trg_vorgang_aktion_begruendung BEFORE INSERT ON pacht.vorgang_aktion
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_vorgang_aktion_begruendung();

-- Arbeitsplätze dürfen Vorgänge nur lesen; Aktionen fügt pacht.fn_vorgang_aktion an (Core #8). Dieselben Rechte setzt
-- 09_rechte_arbeitsplatz.sql an seinem Ende erneut (es läuft beim Datenbank-Update nach diesem Skript).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_arbeitsplatz') THEN
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON pacht.vorgang_aktion FROM pacht_arbeitsplatz;
        REVOKE DELETE, TRUNCATE ON pacht.vorgang FROM pacht_arbeitsplatz;
        GRANT SELECT ON pacht.vorgang_aktion TO pacht_arbeitsplatz;
        GRANT SELECT, INSERT ON pacht.vorgang_feld TO pacht_arbeitsplatz;
        -- Aktionsarten (u. a. Pflicht zur Begründung) ändert nur die Verwaltung (Core #9)
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON pacht.vorgang_aktionsart FROM pacht_arbeitsplatz;
        GRANT SELECT ON pacht.vorgang_aktionsart TO pacht_arbeitsplatz;
        GRANT SELECT, INSERT, UPDATE ON pacht.vorgang TO pacht_arbeitsplatz;
        GRANT USAGE ON SEQUENCE pacht.vorgang_id_seq, pacht.vorgang_aktion_id_seq TO pacht_arbeitsplatz;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_verwaltung') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON pacht.vorgang_aktionsart TO pacht_verwaltung;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_lesen') THEN
        REVOKE EXECUTE ON FUNCTION pacht.fn_vorgang_aktion(TEXT, TEXT, TEXT, TEXT, TEXT, TEXT, JSONB, TEXT, TIMESTAMPTZ,
            TEXT, TEXT) FROM pacht_lesen;
    END IF;
END $$;

-- Altbestand einmalig übernehmen
DO $$
DECLARE
    r RECORD;
    h pacht.fortfuehrung_historie%ROWTYPE;
BEGIN
    IF EXISTS (SELECT 1 FROM pacht.einstellung WHERE schluessel = 'vorgang.altbestand') THEN
        RETURN;
    END IF;
    PERFORM set_config('pacht.quelle', 'Altbestand', true);
    -- Pächter und Verträge: angelegt (Zeitpunkt der Anlage, Akteur unbekannt)
    FOR r IN SELECT * FROM pacht.partei ORDER BY id LOOP
        PERFORM pacht.fn_vorgang_aktion('PAECHTER', r.id::text, r.nachname_oder_firma || COALESCE(', ' || r.vorname, ''),
            'ALTBESTAND', 'FACHLICH', 'Pächter ' || r.nachname_oder_firma || COALESCE(', ' || r.vorname, '')
            || COALESCE(' (' || r.partei_nr || ')', '') || ' – angelegt vor Einführung der Vorgänge',
            NULL, NULL, COALESCE(r.erstellt_am, clock_timestamp()), 'Altbestand');
    END LOOP;
    FOR r IN SELECT v.*, pacht.fn_vorgang_partei_name(v.paechter_id) AS paechter FROM pacht.vertrag v ORDER BY v.id LOOP
        PERFORM pacht.fn_vorgang_aktion('VERTRAG', r.id::text, r.vertragsnummer, 'ALTBESTAND', 'FACHLICH',
            'Vertrag ' || r.vertragsnummer || ' – Pächter ' || COALESCE(r.paechter, '?') || ', Status '
            || COALESCE(r.status, '–') || ' – angelegt vor Einführung der Vorgänge',
            jsonb_build_object('paechter_id', r.paechter_id, 'status', r.status), NULL,
            COALESCE(r.erstellt_am, clock_timestamp()), 'Altbestand');
    END LOOP;
    -- Herkunft kopierter Verträge
    IF to_regclass('pacht.vertrag_kopie') IS NOT NULL THEN
        FOR r IN SELECT k.*, v.vertragsnummer FROM pacht.vertrag_kopie k JOIN pacht.vertrag v ON v.id = k.vertrag_id LOOP
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', r.vertrag_id::text, r.vertragsnummer, 'VERTRAG_KOPIERT', 'FACHLICH',
                'aus Vertrag ' || COALESCE(r.ursprung_nummer, '?') || ' entstanden (' || r.art || ', Flächen ' || r.flaechen || ')',
                jsonb_build_object('ursprung_id', r.ursprung_id), NULL, r.erstellt_am, COALESCE(r.erstellt_von, 'Altbestand'));
        END LOOP;
    END IF;
    -- Historie (ältester Eintrag zuerst)
    FOR h IN SELECT * FROM pacht.fortfuehrung_historie ORDER BY ausgefuehrt_am, id LOOP
        PERFORM pacht.fn_vorgang_aktion('VERTRAG', h.vertrag_id::text, pacht.fn_vorgang_vertrag_nr(h.vertrag_id),
            pacht.fn_vorgang_historie_code(h.ereignis_typ),
            COALESCE((SELECT ebene FROM pacht.vorgang_aktionsart WHERE code = pacht.fn_vorgang_historie_code(h.ereignis_typ)),
                     'FACHLICH'),
            pacht.fn_vorgang_historie_text(h),
            jsonb_build_object('historie_id', h.id, 'ereignis_typ', h.ereignis_typ, 'pacht_flaeche_id', h.pacht_flaeche_id,
                               'differenz_m2', h.differenz_flaeche_m2),
            h.bemerkung, h.ausgefuehrt_am, COALESCE(NULLIF(h.bearbeiter, ''), 'Altbestand'));
    END LOOP;
    -- Flurstücke: verpachtet (Anlage des Bezugs) bzw. beendet (gültig bis)
    FOR r IN SELECT ref.*, pf.los_bezeichnung, v.id AS vid, v.vertragsnummer, pacht.fn_vorgang_partei_name(v.paechter_id) AS paechter
             FROM pacht.pacht_flurstueck_ref ref JOIN pacht.pacht_flaeche pf ON pf.id = ref.pacht_flaeche_id
             JOIN pacht.vertrag v ON v.id = pf.vertrag_id ORDER BY ref.erstellt_am, ref.id LOOP
        PERFORM pacht.fn_vorgang_aktion('FLURSTUECK', btrim(r.alkis_gml_id), r.flurstueckskennzeichen,
            'FLURSTUECK_VERPACHTET', 'FACHLICH',
            'verpachtet: ' || COALESCE(r.los_bezeichnung, 'Pachtlos #' || r.pacht_flaeche_id) || ' – Vertrag '
            || r.vertragsnummer || COALESCE(' (' || r.paechter || ')', '')
            || COALESCE(', ' || round(r.flaeche_schnitt_gis_m2) || ' m²', ''),
            jsonb_build_object('pacht_flaeche_id', r.pacht_flaeche_id, 'vertrag_id', r.vid, 'vertragsnummer', r.vertragsnummer,
                               'los', r.los_bezeichnung, 'paechter', r.paechter),
            NULL, COALESCE(r.erstellt_am, clock_timestamp()), 'Altbestand');
        IF r.status_zuordnung <> 'AKTIV' THEN
            PERFORM pacht.fn_vorgang_aktion('FLURSTUECK', btrim(r.alkis_gml_id), r.flurstueckskennzeichen,
                'FLURSTUECK_PACHT_BEENDET', 'FACHLICH',
                'nicht mehr verpachtet: ' || COALESCE(r.los_bezeichnung, 'Pachtlos #' || r.pacht_flaeche_id) || ' – Vertrag '
                || r.vertragsnummer || CASE WHEN r.status_zuordnung = 'HISTORISCH_FORTGEFUEHRT' THEN ' (ALKIS-Fortführung)' ELSE '' END,
                jsonb_build_object('pacht_flaeche_id', r.pacht_flaeche_id, 'vertrag_id', r.vid, 'vertragsnummer', r.vertragsnummer),
                NULL, COALESCE(r.gueltig_bis::timestamptz, r.erstellt_am, clock_timestamp()), 'Altbestand');
        END IF;
    END LOOP;
    -- gelöschte Verträge (Löschprotokoll): Vorgang abgeschlossen
    IF to_regclass('pacht.vertrag_loeschung') IS NOT NULL THEN
        FOR r IN SELECT * FROM pacht.vertrag_loeschung ORDER BY geloescht_am LOOP
            PERFORM pacht.fn_vorgang_aktion('VERTRAG', r.vertrag_id::text, r.vertragsnummer, 'VERTRAG_GELOESCHT', 'FACHLICH',
                'Vertrag ' || r.vertragsnummer || ' gelöscht' || COALESCE(' – Pächter ' || r.paechter, ''),
                jsonb_build_object('loeschung_id', r.id), r.grund, r.geloescht_am, COALESCE(r.geloescht_von, 'Altbestand'));
            UPDATE pacht.vorgang SET abgeschlossen_am = r.geloescht_am, abschlussgrund = 'Vertrag gelöscht: ' || r.grund
            WHERE objekt_art = 'VERTRAG' AND objekt_schluessel = r.vertrag_id::text AND abgeschlossen_am IS NULL;
        END LOOP;
    END IF;
    INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('vorgang.altbestand', to_char(now(), 'YYYY-MM-DD HH24:MI'))
    ON CONFLICT (schluessel) DO NOTHING;
END $$;

-- vorhandene Einträge versiegeln
SELECT pacht.fn_vorgang_versiegeln();
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.vorgang"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

#: Frist zum Pseudonymisieren gelöschter Pächter in Jahren ab der Löschung (Core #11); ändert die Verwaltung
KEY_PSEUDONYM_JAHRE = "datenschutz.pseudonymisieren_jahre"
PSEUDONYM_JAHRE_VORGABE = 10


def _zeilen(cur) -> list[dict]:
    spalten = [d[0] for d in cur.description]
    return [dict(z) if isinstance(z, dict) else dict(zip(spalten, z)) for z in cur.fetchall()]


def pseudonym_frist(cur) -> int:
    """Eingestellte Frist in Jahren (Vorgabe 10)."""
    cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_PSEUDONYM_JAHRE,))
    zeile = cur.fetchone()
    wert = (zeile["wert"] if isinstance(zeile, dict) else zeile[0]) if zeile else None
    return int(wert) if wert and str(wert).strip() else PSEUDONYM_JAHRE_VORGABE


def pseudonym_frist_setzen(cur, jahre: int) -> None:
    """Frist ändern – nur Verwaltung bzw. Eigentümer (geschützte Einstellung, Core #9)."""
    if int(jahre) < 1:
        raise ValueError("Die Frist zum Pseudonymisieren muss mindestens ein Jahr betragen.")
    cur.execute("INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s) "
                "ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;", (KEY_PSEUDONYM_JAHRE, str(int(jahre))))


def pseudonymisieren(cur, probelauf: bool = True, jahre: int | None = None) -> list[dict]:
    """Gelöschte Pächter nach Ablauf der Frist pseudonymisieren (pacht.fn_paechter_pseudonymisieren, nur als
    Eigentümer). Mit `probelauf` wird nur gezählt. Je Pächter: partei_id, pseudonym, geloescht_am, eintraege, notizen,
    loeschungen."""
    cur.execute("SELECT * FROM pacht.fn_paechter_pseudonymisieren(%s, %s);", (bool(probelauf), jahre))
    return _zeilen(cur)


def pseudonymisieren_bericht(zeilen: list[dict], probelauf: bool, jahre: int) -> list[str]:
    """Lesbare Zeilen für die Kommandozeile (Plugin-Betrieb und Web-Verwaltung)."""
    kopf = (f"Probelauf – fällig nach {jahre} Jahren ab der Löschung: {len(zeilen)} Pächter" if probelauf
            else f"Pseudonymisiert nach {jahre} Jahren ab der Löschung: {len(zeilen)} Pächter")
    zeilen_text = [kopf]
    for z in zeilen:
        datum = z["geloescht_am"].strftime("%d.%m.%Y") if hasattr(z["geloescht_am"], "strftime") else z["geloescht_am"]
        zeilen_text.append(f"  {z['pseudonym']}, gelöscht am {datum}: {z['eintraege']} Vorgangseinträge, "
                           f"{z['notizen']} Aufgabennotizen, {z['loeschungen']} Einträge im Löschprotokoll")
    return zeilen_text


@dataclass
class Vorgang:
    id: int
    vorgangsnummer: str
    objekt_art: str
    objekt_schluessel: str
    bezeichnung: str
    eroeffnet_am: Any
    abgeschlossen_am: Any = None
    abschlussgrund: str | None = None

    @property
    def titel(self) -> str:
        return f"{self.vorgangsnummer} – {OBJEKT_TEXT[self.objekt_art]} {self.bezeichnung or self.objekt_schluessel}"


class VorgangService:
    """Vorgänge lesen; Aktionen werden in der Datenbank erfasst (Trigger) bzw. mit `protokollieren` ergänzt."""

    def __init__(self, db):
        self.db = db
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        if self._schema_ok and not erzwingen:
            return
        if not erzwingen and self.schema_aktuell():
            self._schema_ok = True
            return
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(SCHEMA_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA, SCHEMA_STAND)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Vorgänge") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def vorgang(self, objekt_art: str, schluessel, anlegen: bool = False) -> Vorgang | None:
        """Vorgang des Objekts; mit `anlegen` wird er bei Bedarf eröffnet (z. B. Flurstück ohne Aktionen)."""
        schluessel = str(schluessel).strip()
        with self.db.get_cursor(commit=anlegen) as cur:
            if anlegen:
                cur.execute("SELECT pacht.fn_vorgang(%s, %s, %s) AS id;", (objekt_art, schluessel, None))
            cur.execute("SELECT id, vorgangsnummer, objekt_art, objekt_schluessel, bezeichnung, eroeffnet_am, "
                        "abgeschlossen_am, abschlussgrund FROM pacht.vorgang "
                        "WHERE objekt_art = %s AND objekt_schluessel = %s;", (objekt_art, schluessel))
            r = cur.fetchone()
        return Vorgang(**dict(r)) if r else None

    def aktionen(self, vorgang_id: int, ebenen: tuple[str, ...] = (FACHLICH,), suche: str = "") -> list[dict[str, Any]]:
        """Aktionen des Vorgangs chronologisch (älteste zuerst)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT a.id, a.zeitpunkt, a.akteur, a.akteur_name, a.db_benutzer, a.aktion, a.ebene, a.text, a.grund,
                       a.details, a.quelle, a.geschaeftsvorfall, COALESCE(k.bezeichnung, a.aktion) AS aktion_text
                FROM pacht.vorgang_aktion a
                LEFT JOIN pacht.vorgang_aktionsart k ON k.code = a.aktion
                WHERE a.vorgang_id = %s AND a.ebene = ANY(%s)
                  AND (%s = '' OR a.text ILIKE %s OR a.grund ILIKE %s OR a.akteur ILIKE %s
                       OR COALESCE(k.bezeichnung, a.aktion) ILIKE %s)
                ORDER BY a.zeitpunkt, a.id;
                """,
                (vorgang_id, list(ebenen), suche, *([f"%{suche}%"] * 4)))
            return [dict(r) for r in cur.fetchall()]

    def anzahl_je_ebene(self, vorgang_id: int) -> dict[str, int]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT ebene, COUNT(*)::int AS n FROM pacht.vorgang_aktion WHERE vorgang_id = %s GROUP BY ebene;",
                        (vorgang_id,))
            return {r["ebene"]: r["n"] for r in cur.fetchall()}

    def verknuepfte(self, v: Vorgang) -> list[dict[str, Any]]:
        """Vorgänge der zugehörigen Objekte: Vertrag → Pächter und Flurstücke; Pächter → Verträge;
        Flurstück → Verträge. Je Eintrag objekt_art, schluessel, bezeichnung, beziehung."""
        with self.db.get_cursor() as cur:
            if v.objekt_art == VERTRAG:
                cur.execute(
                    """
                    SELECT 'PAECHTER' AS objekt_art, p.id::text AS schluessel,
                           p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS bezeichnung, 'Pächter' AS beziehung
                    FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id WHERE v.id::text = %s
                    UNION ALL
                    SELECT DISTINCT 'FLURSTUECK', btrim(r.alkis_gml_id), r.flurstueckskennzeichen,
                           CASE WHEN r.status_zuordnung = 'AKTIV' AND pf.aktiv THEN 'Flurstück' ELSE 'Flurstück (früher)' END
                    FROM pacht.pacht_flaeche pf JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id
                    WHERE pf.vertrag_id::text = %s;
                    """, (v.objekt_schluessel, v.objekt_schluessel))
            elif v.objekt_art == PAECHTER:
                cur.execute("SELECT 'VERTRAG' AS objekt_art, id::text AS schluessel, vertragsnummer AS bezeichnung, "
                            "'Vertrag (' || lower(status) || ')' AS beziehung FROM pacht.vertrag "
                            "WHERE paechter_id::text = %s ORDER BY vertragsnummer;", (v.objekt_schluessel,))
            else:
                cur.execute(
                    """
                    SELECT DISTINCT 'VERTRAG' AS objekt_art, v.id::text AS schluessel, v.vertragsnummer AS bezeichnung,
                           CASE WHEN r.status_zuordnung = 'AKTIV' AND pf.aktiv THEN 'Vertrag' ELSE 'Vertrag (früher)' END
                           AS beziehung
                    FROM pacht.pacht_flurstueck_ref r JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id
                    JOIN pacht.vertrag v ON v.id = pf.vertrag_id WHERE btrim(r.alkis_gml_id) = %s;
                    """, (v.objekt_schluessel,))
            return [dict(r) for r in cur.fetchall()]

    def geschaeftsvorfall(self, nummer: int) -> list[dict[str, Any]]:
        """Alle Einträge desselben Geschäftsvorfalls (Transaktion) über alle Vorgänge."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT a.id, a.zeitpunkt, a.ebene, a.aktion, a.text, a.grund, g.vorgangsnummer, g.objekt_art, g.bezeichnung
                FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = a.vorgang_id
                WHERE a.geschaeftsvorfall = %s ORDER BY a.id;
                """, (nummer,))
            return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # Aktionskatalog (Stammdaten) und Begründungspflicht
    # ------------------------------------------------------------------
    def katalog(self) -> list[dict[str, Any]]:
        """Aktionen mit Bezeichnung, Ebene und Begründung (PFLICHT, OPTIONAL, KEINE)."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT code, bezeichnung, ebene, begruendung, sortierung FROM pacht.vorgang_aktionsart "
                        "ORDER BY CASE ebene WHEN 'FACHLICH' THEN 1 WHEN 'BEARBEITUNG' THEN 2 ELSE 3 END, sortierung, code;")
            return [dict(r) for r in cur.fetchall()]

    def katalog_speichern(self, eintraege: list[dict[str, Any]]) -> int:
        """Bezeichnung und Begründung ändern (nur geänderte Einträge); Anzahl der Änderungen."""
        n = 0
        with self.db.get_cursor(commit=True) as cur:
            for e in eintraege:
                if e.get("begruendung") not in BEGRUENDUNG_TEXT:
                    raise ValueError(f"Unbekannte Begründungsregel: {e.get('begruendung')}")
                if not (e.get("bezeichnung") or "").strip():
                    raise ValueError(f"Bitte eine Bezeichnung für „{e['code']}“ angeben.")
                cur.execute("UPDATE pacht.vorgang_aktionsart SET bezeichnung = %s, begruendung = %s "
                            "WHERE code = %s AND (bezeichnung, begruendung) IS DISTINCT FROM (%s, %s);",
                            (e["bezeichnung"].strip(), e["begruendung"], e["code"], e["bezeichnung"].strip(),
                             e["begruendung"]))
                n += cur.rowcount
        return n

    def begruendung(self, codes) -> tuple[str, list[str]]:
        """Strengste Begründungsregel der Aktionen (PFLICHT vor OPTIONAL vor KEINE) und deren Bezeichnungen."""
        codes = [c for c in dict.fromkeys(codes) if c]
        if not codes:
            return KEINE, []
        with self.db.get_cursor() as cur:
            cur.execute("SELECT code, bezeichnung, begruendung FROM pacht.vorgang_aktionsart WHERE code = ANY(%s);",
                        (codes,))
            zeilen = {r["code"]: r for r in cur.fetchall()}
        stufe = max((zeilen[c]["begruendung"] for c in codes if c in zeilen), key=BEGRUENDUNG_RANG.get, default=KEINE)
        return stufe, [zeilen[c]["bezeichnung"] for c in codes if c in zeilen]

    # ------------------------------------------------------------------
    # Integrität (Prüfsummen-Kette)
    # ------------------------------------------------------------------
    def versiegeln(self) -> int:
        """Noch nicht versiegelte Einträge an die Prüfsummen-Kette anhängen; Anzahl."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT pacht.fn_vorgang_versiegeln() AS n;")
            return int(cur.fetchone()["n"] or 0)

    def integritaet(self, versiegeln: bool = True, anker: dict[str, Any] | None = None) -> dict[str, Any]:
        """Prüfsummen-Kette nachrechnen: anzahl (versiegelt), offen (noch nicht versiegelt), befunde
        [{kette, aktion_id, befund}], letzte (Prüfsumme des letzten Eintrags), ok.

        `anker`: anzahl und letzte einer früheren Prüfung, außerhalb der Datenbank festgehalten (Core #8). Fehlt dieser
        Eintrag oder weicht seine Prüfsumme ab, wurde die Kette gekürzt oder neu aufgebaut – das fiele sonst nicht auf."""
        if versiegeln:
            self.versiegeln()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.fn_vorgang_pruefen();")
            befunde = [dict(r) for r in cur.fetchall()]
            if anker and anker.get("anzahl"):
                cur.execute("SELECT pacht.fn_vorgang_anker_pruefen(%s, %s) AS befund;",
                            (int(anker["anzahl"]), anker.get("letzte")))
                befund = cur.fetchone()["befund"]
                if befund:
                    befunde.append({"kette": int(anker["anzahl"]), "aktion_id": None, "befund": befund})
            cur.execute("SELECT COUNT(kette)::int AS anzahl, (COUNT(*) - COUNT(kette))::int AS offen, "
                        "(SELECT pruefsumme FROM pacht.vorgang_aktion WHERE kette IS NOT NULL ORDER BY kette DESC "
                        "LIMIT 1) AS letzte FROM pacht.vorgang_aktion;")
            r = dict(cur.fetchone())
        return dict(r, befunde=befunde, ok=not befunde)

    # ------------------------------------------------------------------
    # Journal über alle Vorgänge
    # ------------------------------------------------------------------
    def journal(self, von=None, bis=None, objekt_art: str | None = None, ebenen: tuple[str, ...] = (FACHLICH,),
                aktion: str | None = None, akteur: str | None = None, quelle: str | None = None, suche: str = "",
                limit: int = 5000) -> list[dict[str, Any]]:
        """Aktionen aller Vorgänge (neueste zuerst) nach Zeitraum (Datum, einschließlich), Objektart, Ebenen, Aktion,
        Akteur, Quelle und Text; höchstens `limit` Zeilen."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT a.id, a.zeitpunkt, a.akteur, a.akteur_name, a.db_benutzer, a.aktion, a.ebene, a.text, a.grund,
                       a.details, a.quelle, a.geschaeftsvorfall, a.kette, COALESCE(k.bezeichnung, a.aktion) AS aktion_text,
                       g.vorgangsnummer, g.objekt_art, g.objekt_schluessel, g.bezeichnung
                FROM pacht.vorgang_aktion a
                JOIN pacht.vorgang g ON g.id = a.vorgang_id
                LEFT JOIN pacht.vorgang_aktionsart k ON k.code = a.aktion
                WHERE a.ebene = ANY(%(ebenen)s)
                  AND (%(von)s::date IS NULL OR a.zeitpunkt >= %(von)s::date)
                  AND (%(bis)s::date IS NULL OR a.zeitpunkt < %(bis)s::date + 1)
                  AND (%(art)s::text IS NULL OR g.objekt_art = %(art)s)
                  AND (%(aktion)s::text IS NULL OR a.aktion = %(aktion)s)
                  AND (%(akteur)s::text IS NULL OR a.akteur = %(akteur)s)
                  AND (%(quelle)s::text IS NULL OR a.quelle = %(quelle)s)
                  AND (%(suche)s = '' OR a.text ILIKE %(muster)s OR a.grund ILIKE %(muster)s
                       OR g.bezeichnung ILIKE %(muster)s OR g.vorgangsnummer ILIKE %(muster)s
                       OR COALESCE(a.akteur_name, a.akteur) ILIKE %(muster)s)
                ORDER BY a.zeitpunkt DESC, a.id DESC
                LIMIT %(limit)s;
                """,
                {"ebenen": list(ebenen), "von": von, "bis": bis, "art": objekt_art, "aktion": aktion, "akteur": akteur,
                 "quelle": quelle, "suche": suche or "", "muster": f"%{suche or ''}%", "limit": int(limit)})
            return [dict(r) for r in cur.fetchall()]

    def filterwerte(self) -> dict[str, list]:
        """Auswahlwerte des Journals: akteure [(anmeldename, anzeige)], quellen, aktionen [(code, text)]."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT akteur, MAX(akteur_name) AS name FROM pacht.vorgang_aktion GROUP BY akteur ORDER BY 1;")
            akteure = [(r["akteur"], f"{r['name']} ({r['akteur']})" if r["name"] else r["akteur"]) for r in cur.fetchall()]
            cur.execute("SELECT DISTINCT quelle FROM pacht.vorgang_aktion WHERE quelle IS NOT NULL ORDER BY 1;")
            quellen = [r["quelle"] for r in cur.fetchall()]
        return {"akteure": akteure, "quellen": quellen,
                "aktionen": [(k["code"], f"{k['bezeichnung']} ({EBENE_TEXT[k['ebene']]})") for k in self.katalog()]}

    def protokollieren(self, cur, objekt_art: str, schluessel, aktion: str, text: str, ebene: str = FACHLICH,
                       details: dict | None = None, grund: str = "", bezeichnung: str | None = None) -> int | None:
        """Fachliche Aktion im laufenden Datenbank-Cursor ergänzen (gleiche Transaktion wie die Änderung)."""
        from psycopg2.extras import Json

        cur.execute("SELECT pacht.fn_vorgang_aktion(%s, %s, %s, %s, %s, %s, %s, %s) AS id;",
                    (objekt_art, str(schluessel), bezeichnung, aktion, ebene, text,
                     Json(details) if details is not None else None, grund or None))
        return cur.fetchone()["id"]
