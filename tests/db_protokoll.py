"""Protokolle und abgestufte Rollen gegen echte Anmeldungen (Core #8, #9) – läuft in `make schema-test` gegen die
Wegwerf-PostGIS nach der Schema-Aktualisierung. Verbindung aus POSTGRES_* (Eigentümer)."""
import dataclasses
import sys

import psycopg2
import psycopg2.extras
from psycopg2.extras import RealDictCursor

from pachtkern import rechte
from pachtkern.db import ANWENDUNG, BEGRUENDUNG_FEHLT, BegruendungFehlt, DatabaseManager, DbConfig
from pachtkern.dokumente import StammdatenService
from pachtkern.vorgang import VorgangService

ARBEITSPLATZ, KENNWORT = "pacht_test_arbeitsplatz", "nur-fuer-den-schema-test"
LESER, VERWALTER = "pacht_test_lesen", "pacht_test_verwaltung"
BESTAND = "pacht_test_bestand"


def verbinden(user=None, password=None):
    cfg = DbConfig.from_env()
    con = psycopg2.connect(**cfg.verbindungsparameter(**({"user": user, "password": password} if user else {})))
    con.autocommit = True
    return con


def abfrage(con, sql, werte=None):
    with con.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, werte)
        return cur.fetchall() if cur.description else None


def verweigert(con, sql, werte=None) -> bool:
    try:
        abfrage(con, sql, werte)
    except psycopg2.errors.InsufficientPrivilege:
        return True
    return False


def dienst(user):
    """DatabaseManager für eine Testanmeldung."""
    return DatabaseManager(dataclasses.replace(DbConfig.from_env(), user=user, password=KENNWORT))


def main() -> int:
    fehler = []

    def pruefe(bedingung, text):
        print(("  ✓ " if bedingung else "  ✗ ") + text)
        if not bedingung:
            fehler.append(text)

    eigentuemer = verbinden()
    for name, rolle in ((ARBEITSPLATZ, "pacht_arbeitsplatz"), (LESER, "pacht_lesen"), (VERWALTER, "pacht_verwaltung")):
        abfrage(eigentuemer, f"DROP ROLE IF EXISTS {name}; CREATE ROLE {name} LOGIN PASSWORD %s IN ROLE {rolle};",
                (KENNWORT,))
    try:
        vertrag = abfrage(eigentuemer, "SELECT id FROM pacht.vertrag ORDER BY id LIMIT 1;")[0]["id"]
        ap = verbinden(ARBEITSPLATZ, KENNWORT)

        def anzahl():
            return abfrage(eigentuemer, "SELECT count(*)::int AS n FROM pacht.vorgang_aktion;")[0]["n"]

        # 1. Schalter wirken für Arbeitsplätze nicht
        vorher = anzahl()
        abfrage(ap, "SET pacht.vorgang = 'aus'; SET pacht.bearbeiter = 'jemand_anderes'; "
                    "UPDATE pacht.vertrag SET aktenzeichen = 'AZ-SCHALTER' WHERE id = %s;", (vertrag,))
        pruefe(anzahl() > vorher, "pacht.vorgang = 'aus' am Arbeitsplatz ohne Wirkung – Änderung protokolliert")
        letzte = abfrage(eigentuemer, "SELECT akteur, db_benutzer FROM pacht.vorgang_aktion ORDER BY id DESC LIMIT 1;")[0]
        pruefe(letzte["db_benutzer"] == ARBEITSPLATZ and letzte["akteur"] == "jemand_anderes",
               "db_benutzer ist der angemeldete Benutzer, akteur die Angabe der Anwendung")

        # 2. Einträge nicht direkt schreiben, ändern oder löschen
        pruefe(verweigert(ap, "INSERT INTO pacht.vorgang_aktion (vorgang_id, akteur, aktion, ebene) "
                              "SELECT id, 'x', 'DB_INSERT', 'TECHNISCH' FROM pacht.vorgang LIMIT 1;"),
               "INSERT auf vorgang_aktion verweigert")
        pruefe(verweigert(ap, "DELETE FROM pacht.vorgang_aktion;"), "DELETE auf vorgang_aktion verweigert")
        pruefe(verweigert(ap, "UPDATE pacht.vorgang_aktion SET text = 'x';"), "UPDATE auf vorgang_aktion verweigert")
        pruefe(verweigert(ap, "SET pacht.vorgang_pflege = 'an'; DELETE FROM pacht.vorgang;"),
               "Pflegemodus hilft dem Arbeitsplatz nicht (DELETE auf vorgang verweigert)")

        # 3. Zeitpunkt und Datenbankbenutzer setzt die Datenbank
        neu = abfrage(ap, "SELECT pacht.fn_vorgang_aktion('VERTRAG', %s, NULL, 'DB_UPDATE', 'TECHNISCH', 'Test', NULL, "
                          "NULL, '2001-01-01'::timestamptz) AS id;", (str(vertrag),))[0]["id"]
        z = abfrage(eigentuemer, "SELECT zeitpunkt > now() - interval '1 hour' AS jetzt, db_benutzer "
                                 "FROM pacht.vorgang_aktion WHERE id = %s;", (neu,))[0]
        pruefe(z["jetzt"] and z["db_benutzer"] == ARBEITSPLATZ, "früherer Zeitpunkt vom Arbeitsplatz wird ignoriert")

        # 4. Historie und Löschprotokoll nur anfügen
        pruefe(verweigert(ap, "DELETE FROM pacht.fortfuehrung_historie;"), "DELETE auf fortfuehrung_historie verweigert")
        pruefe(verweigert(ap, "UPDATE pacht.fortfuehrung_historie SET bemerkung = 'x';"),
               "UPDATE auf fortfuehrung_historie verweigert (außer vertrag_id)")
        pruefe(not verweigert(ap, "UPDATE pacht.fortfuehrung_historie SET vertrag_id = vertrag_id WHERE FALSE;"),
               "vertrag_id der Historie bleibt änderbar (Zusammenführen)")
        pruefe(verweigert(ap, "DELETE FROM pacht.vertrag_loeschung;"), "DELETE auf vertrag_loeschung verweigert")

        # 5. Funktionen nicht für PUBLIC
        offen = abfrage(eigentuemer, "SELECT count(*)::int AS n FROM pg_proc p WHERE p.pronamespace = 'pacht'::regnamespace "
                                     "AND has_function_privilege('public', p.oid, 'EXECUTE');")[0]["n"]
        pruefe(offen == 0, "keine Funktion im Schema pacht für PUBLIC ausführbar")

        # 6. Eigentümer darf abschalten
        vorher = anzahl()
        abfrage(eigentuemer, "BEGIN; SET LOCAL pacht.vorgang = 'aus'; "
                             "UPDATE pacht.vertrag SET aktenzeichen = 'AZ-EIGENTUEMER' WHERE id = %s; COMMIT;", (vertrag,))
        pruefe(anzahl() == vorher, "pacht.vorgang = 'aus' wirkt für den Eigentümer")

        # 7. Anker
        svc = VorgangService(DatabaseManager(DbConfig.from_env()))
        stand = svc.integritaet()
        pruefe(stand["ok"], "Kette in Ordnung")
        pruefe(svc.integritaet(anker=stand)["ok"], "Anker der letzten Prüfung bestätigt")
        falsch = svc.integritaet(anker={"anzahl": stand["anzahl"], "letzte": "0" * 64})
        pruefe(not falsch["ok"] and "Anker" in falsch["befunde"][-1]["befund"], "abweichender Anker fällt auf")
        weg = svc.integritaet(anker={"anzahl": stand["anzahl"] + 1000, "letzte": stand["letzte"]})
        pruefe(not weg["ok"] and "fehlt" in weg["befunde"][-1]["befund"], "fehlender Ankereintrag (gekürzte Kette) fällt auf")

        # 8. Nur lesen (pacht_lesen) – in der Datenbank durchgesetzt
        le = verbinden(LESER, KENNWORT)
        pruefe(not verweigert(le, "SELECT count(*) FROM pacht.vertrag; SELECT count(*) FROM pacht.v_pacht_flaechen_uebersicht; "
                                  "SELECT count(*) FROM public.ax_flurstueck;"), "pacht_lesen liest Fachdaten und ALKIS")
        pruefe(verweigert(le, "UPDATE pacht.vertrag SET aktenzeichen = 'X' WHERE id = %s;", (vertrag,)),
               "pacht_lesen ändert keine Verträge")
        pruefe(verweigert(le, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('vertraege.sortierung', 'x');"),
               "pacht_lesen ändert keine Einstellungen")
        pruefe(verweigert(le, "SELECT pacht.fn_vorgang_aktion('VERTRAG', %s, NULL, 'DB_UPDATE', 'TECHNISCH', 'x');",
                          (str(vertrag),)), "pacht_lesen schreibt nicht über fn_vorgang_aktion ins Protokoll")
        pruefe(not rechte.darf_schreiben(dienst(LESER)) and rechte.darf_schreiben(dienst(ARBEITSPLATZ)),
               "rechte.darf_schreiben unterscheidet lesen und bearbeiten")
        le.close()

        # 9. Geschützte Einstellungen und Kataloge
        abfrage(eigentuemer, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('dokument.ablage_pfad', '') "
                             "ON CONFLICT (schluessel) DO NOTHING;")
        pfad = abfrage(eigentuemer, "SELECT wert FROM pacht.einstellung WHERE schluessel = 'dokument.ablage_pfad';")[0]["wert"]
        umlenken = ("INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('dokument.ablage_pfad', %s) "
                    "ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;")
        pruefe(verweigert(ap, umlenken, ("/umgelenkt",)), "Arbeitsplatz lenkt die Dokumentablage nicht um")
        pruefe(not verweigert(ap, umlenken, (pfad,)), "Arbeitsplatz speichert den unveränderten Wert")
        pruefe(verweigert(ap, "DELETE FROM pacht.einstellung WHERE schluessel = 'dokument.ablage_pfad';"),
               "Arbeitsplatz löscht keine geschützte Einstellung")
        pruefe(verweigert(ap, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('plugin.modus', 'normal');"),
               "Arbeitsplatz legt keine geschützte Einstellung an")
        pruefe(verweigert(ap, "UPDATE pacht.einstellung SET wert = 'x' WHERE schluessel LIKE 'schema.%%';"),
               "Arbeitsplatz ändert keine Versionsmarken")
        pruefe(not verweigert(ap, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('vertraege.sortierung', "
                                  "'PAECHTER') ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;"),
               "Arbeitsplatz speichert übrige Einstellungen")
        try:
            StammdatenService(dienst(ARBEITSPLATZ)).set_dokument_ablage(*StammdatenService(dienst(ARBEITSPLATZ)).dokument_ablage())
            unveraendert = True
        except psycopg2.Error:
            unveraendert = False
        pruefe(unveraendert, "Stammdaten-Dialog: unveränderte Dokumentablage speichern geht am Arbeitsplatz")
        pruefe(verweigert(ap, "UPDATE pacht.vorgang_aktionsart SET begruendung = begruendung;"),
               "Arbeitsplatz ändert keine Aktionsarten")
        pruefe(verweigert(ap, "INSERT INTO pacht.ersteller (name) VALUES ('Fremd');"), "Arbeitsplatz legt keine Ersteller an")
        pruefe(not rechte.darf_verwalten(dienst(ARBEITSPLATZ)), "rechte.darf_verwalten: Arbeitsplatz nein")

        vw = verbinden(VERWALTER, KENNWORT)
        pruefe(not verweigert(vw, umlenken, ("/verwaltung",)), "Verwaltung ändert die Dokumentablage")
        abfrage(vw, umlenken, (pfad,))
        pruefe(not verweigert(vw, "UPDATE pacht.vorgang_aktionsart SET begruendung = begruendung;"),
               "Verwaltung ändert Aktionsarten")
        pruefe(verweigert(vw, "UPDATE pacht.einstellung SET wert = 'x' WHERE schluessel LIKE 'schema.%%';"),
               "Verwaltung ändert keine Versionsmarken")
        pruefe(not verweigert(vw, "UPDATE pacht.vertrag SET aktenzeichen = aktenzeichen WHERE id = %s;", (vertrag,)),
               "Verwaltung bearbeitet Fachdaten")
        pruefe(rechte.darf_verwalten(dienst(VERWALTER)), "rechte.darf_verwalten: Verwaltung ja")

        # 9a. Endgültig löschen nur Verwaltung (Core #9)
        def wegwerf_vertrag():
            p = abfrage(eigentuemer, "INSERT INTO pacht.partei (partei_nr, nachname_oder_firma) "
                                     "VALUES ('LOESCH-9', 'Loeschtest') RETURNING id;")[0]["id"]
            v = abfrage(eigentuemer, "INSERT INTO pacht.vertrag (vertragsnummer, paechter_id, pachtbeginn) "
                                     "VALUES ('LOESCH-9', %s, '2024-01-01') RETURNING id;", (p,))[0]["id"]
            return p, v
        lp, lv = wegwerf_vertrag()
        pruefe(verweigert(ap, "DELETE FROM pacht.vertrag WHERE id = %s;", (lv,)), "Arbeitsplatz löscht keinen Vertrag")
        pruefe(verweigert(ap, "DELETE FROM pacht.partei WHERE id = %s;", (lp,)), "Arbeitsplatz löscht keinen Pächter")
        pruefe(verweigert(ap, "TRUNCATE pacht.vertrag CASCADE;"), "Arbeitsplatz leert die Verträge nicht")
        pruefe(not rechte.darf_loeschen(dienst(ARBEITSPLATZ)) and not rechte.darf_loeschen(dienst(LESER))
               and rechte.darf_loeschen(dienst(VERWALTER)), "rechte.darf_loeschen: nur Verwaltung")
        pruefe(not verweigert(vw, "DELETE FROM pacht.vertrag WHERE id = %s;", (lv,)),
               "Verwaltung löscht einen Vertrag (abhängige Zeilen per Kaskade)")
        pruefe(not verweigert(vw, "DELETE FROM pacht.partei WHERE id = %s;", (lp,)), "Verwaltung löscht einen Pächter")
        abfrage(eigentuemer, "DELETE FROM pacht.vertrag WHERE vertragsnummer = 'LOESCH-9'; "
                             "DELETE FROM pacht.partei WHERE partei_nr = 'LOESCH-9';")

        # 9b. pacht_bestand (Wiederherstellung der Web-Anwendung) ändert keine Einstellungen der Stufe „eigentuemer“ (#29)
        abfrage(eigentuemer, "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN "
                             "CREATE ROLE pacht_bestand NOLOGIN; END IF; END $$; GRANT pacht_verwaltung TO pacht_bestand;")
        abfrage(eigentuemer, f"CREATE ROLE {BESTAND} LOGIN PASSWORD '{KENNWORT}' IN ROLE pacht_bestand;")
        bs = verbinden(BESTAND, KENNWORT)
        pruefe(verweigert(bs, "UPDATE pacht.einstellung SET wert = 'x' WHERE schluessel LIKE 'schema.%%';"),
               "pacht_bestand ändert keine Versionsmarken")
        pruefe(verweigert(bs, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('vorgang.altbestand', 'x') "
                              "ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;"),
               "pacht_bestand ändert vorgang.altbestand nicht")
        pruefe(not verweigert(bs, umlenken, ("/bestand",)), "pacht_bestand ändert Einstellungen der Stufe „verwaltung“")
        abfrage(bs, umlenken, (pfad,))
        bs.close()
        from pachtkern.geopackage_transfer import PachtGeoPackageTransfer
        pruefe(all(any(k.startswith(p) for p in PachtGeoPackageTransfer.LOKALE_EINSTELLUNGEN_PREFIX)
                   for k in ("schema.vorgang", "vorgang.altbestand")),
               "Wiederherstellung übernimmt schema.* und vorgang.altbestand nicht aus der Sicherung")

        # 9c. Pächter-Paket als Auskunft nach Art. 15 DSGVO (#29): Kontakt, Bankverbindung, Vorgänge
        from pachtkern.paechter_paket import PaechterPaketService
        pid = abfrage(eigentuemer, "SELECT paechter_id FROM pacht.vertrag WHERE id = %s;", (vertrag,))[0]["paechter_id"]
        abfrage(eigentuemer, "UPDATE pacht.partei SET iban = 'DE02120300000000202051', telefon = '0123 4567' "
                             "WHERE id = %s;", (pid,))
        kopf, _ = PaechterPaketService(DatabaseManager(DbConfig.from_env())).daten(pid)
        pruefe(kopf["angaben"]["iban"] == "DE02120300000000202051" and kopf["angaben"]["telefon"] == "0123 4567"
               and kopf["vorgaenge"] and all("akteur" not in v for v in kopf["vorgaenge"]),
               "Pächter-Paket enthält Kontakt, Bankverbindung und Vorgänge, ohne Bearbeiter")

        # 10. Eigene SQL-Auswertungen (Core #6)
        sql_zeile = ("INSERT INTO pacht.statistik_auswertung (titel, art, sql_text) VALUES (%s, %s, 'SELECT 1 AS n') "
                     "RETURNING id;")
        pruefe(verweigert(ap, sql_zeile, ("Test-SQL-AP", "SQL")), "Arbeitsplatz legt keine SQL-Auswertung an")
        bk = abfrage(ap, sql_zeile, ("Test-Baukasten-AP", "BAUKASTEN"))[0]["id"]
        pruefe(bool(bk), "Arbeitsplatz legt Baukasten-Auswertungen an")
        sid = abfrage(vw, sql_zeile, ("Test-SQL-VW", "SQL"))[0]["id"]
        pruefe(bool(sid), "Verwaltung legt SQL-Auswertungen an")
        pruefe(verweigert(ap, "UPDATE pacht.statistik_auswertung SET sql_text = 'SELECT 2' WHERE id = %s;", (sid,)),
               "Arbeitsplatz ändert keine SQL-Auswertung")
        pruefe(verweigert(ap, "DELETE FROM pacht.statistik_auswertung WHERE id = %s;", (sid,)),
               "Arbeitsplatz löscht keine SQL-Auswertung")
        pruefe(verweigert(ap, "UPDATE pacht.statistik_auswertung SET art = 'SQL', sql_text = 'SELECT 1' WHERE id = %s;",
                          (bk,)), "Arbeitsplatz macht aus Baukasten keine SQL-Auswertung")
        abfrage(eigentuemer, "DELETE FROM pacht.statistik_auswertung WHERE id IN (%s, %s);", (bk, sid))

        from pachtkern import statistik as st
        from pachtkern import statistik_eigene as se
        svc = st.StatistikService(DatabaseManager(DbConfig.from_env()))  # Eigentümer
        erg = svc.ausfuehren(svc.eigene_auswertung({"titel": "Wer", "art": se.SQL,
                                                     "sql_text": "SELECT current_user::text AS wer"}))
        pruefe(erg.zeilen and erg.zeilen[0]["wer"] == "pacht_lesen",
               "SQL-Auswertung läuft beim Eigentümer mit den Rechten von pacht_lesen")
        vorher = abfrage(eigentuemer, "SELECT aktenzeichen FROM pacht.vertrag WHERE id = %s;", (vertrag,))[0]["aktenzeichen"]
        boese = ("SELECT $$'$$; COMMIT; UPDATE pacht.vertrag SET aktenzeichen = 'GEKAPERT' WHERE id = "
                 f"{int(vertrag)}; --'")
        svc._fremdes_sql = True  # an der Prüfung im Client vorbei, direkt in die Datenbank
        try:
            svc._lesen(boese)
            durch = True
        except psycopg2.Error:
            durch = False
        finally:
            svc._fremdes_sql = False
        nachher = abfrage(eigentuemer, "SELECT aktenzeichen FROM pacht.vertrag WHERE id = %s;", (vertrag,))[0]["aktenzeichen"]
        pruefe(not durch and nachher == vorher, "Mehrfach-Anweisung scheitert an der Datenbank, nichts geändert")

        # 11. Dateinamen der Dokumente ohne Pfad (Core #7)
        for name in ("../ausbruch.pdf", "ordner/datei.pdf", "c:\\temp\\x.pdf", ".."):
            try:
                abfrage(eigentuemer, "INSERT INTO pacht.dokument (vertrag_id, dokument_art_code, titel, dateiname, "
                                     "mime_type, ablage, inhalt, groesse_bytes) SELECT %s, code, 't', %s, "
                                     "'application/pdf', 'DB', 'x', 1 FROM pacht.dokument_art LIMIT 1;", (vertrag, name))
                abgewiesen = False
            except psycopg2.errors.CheckViolation:
                abgewiesen = True
            pruefe(abgewiesen, f"Dateiname {name!r} von der Datenbank abgewiesen")

        # 12. Begründungspflicht in der Datenbank (#463): Aktionen aus den Anwendungen, ohne Geometrie und Systemabläufe
        def pb001(con, sql, werte=None) -> bool:
            try:
                abfrage(con, sql, werte)
            except psycopg2.Error as exc:
                return exc.pgcode == BEGRUENDUNG_FEHLT
            return False

        cfg = DbConfig.from_env()
        app = psycopg2.connect(**cfg.verbindungsparameter(user=ARBEITSPLATZ, password=KENNWORT,
                                                          application_name=ANWENDUNG))
        app.autocommit = True

        def aktion(code, grund=None, quelle=None):
            return ("SELECT pacht.fn_vorgang_aktion('VERTRAG', %s, NULL, %s, 'FACHLICH', 'Test #463', NULL, %s, NULL, "
                    "NULL, %s);", (str(vertrag), code, grund, quelle))

        pruefe(pb001(app, *aktion("VERTRAG_GELOESCHT")), "Plugin: Pflicht-Aktion ohne Grund abgelehnt (PB001)")
        pruefe(not pb001(app, *aktion("VERTRAG_GELOESCHT", "Testgrund")), "Plugin: Pflicht-Aktion mit Grund angenommen")
        pruefe(not pb001(app, *aktion("VERTRAG_STATUS")), "Plugin: optionale Aktion ohne Grund angenommen")
        pruefe(not pb001(app, *aktion("PACHTFLAECHE_GEOMETRIE")), "Zuschnitt (Geometrie) ist ausgenommen")
        pruefe(not pb001(app, *aktion("VERTRAG_GELOESCHT", None, "Excel-Import")), "Import ist ausgenommen")
        pruefe(pb001(ap, *aktion("VERTRAG_GELOESCHT", None, "Web")), "Web-Anwendung: Pflicht-Aktion ohne Grund abgelehnt")
        pruefe(not pb001(ap, *aktion("VERTRAG_GELOESCHT")),
               "Kartenbearbeitung bzw. Skript (eigene Verbindung) ist ausgenommen")
        pruefe(pb001(app, "SET pacht.vorgang_pflege = 'an'; " + aktion("VERTRAG_GELOESCHT")[0], aktion("VERTRAG_GELOESCHT")[1]),
               "Pflegemodus hilft dem Arbeitsplatz nicht")
        abfrage(app, "RESET pacht.vorgang_pflege;")
        pruefe(not pb001(eigentuemer, "SET application_name = %s; SET pacht.vorgang_pflege = 'an'; "
                                      + aktion("VERTRAG_GELOESCHT")[0], (ANWENDUNG,) + aktion("VERTRAG_GELOESCHT")[1]),
               "Pflegemodus des Eigentümers (Sicherung) ist ausgenommen")
        abfrage(eigentuemer, "RESET application_name; RESET pacht.vorgang_pflege;")
        try:
            with dienst(ARBEITSPLATZ).get_cursor(commit=True) as cur:
                cur.execute(*aktion("VERTRAG_GELOESCHT"))
            meldung = None
        except BegruendungFehlt as exc:
            meldung = exc
        pruefe(meldung is not None and meldung.aktion == "VERTRAG_GELOESCHT" and "Vertrag gelöscht" in str(meldung)
               and meldung.pgcode == BEGRUENDUNG_FEHLT, "DatabaseManager meldet BegruendungFehlt mit der Aktion")

        # 13. Personendaten im Protokoll (Core #11): Bankverbindung und Kontakt nur als „geändert“; Altbestand bereinigen
        def treffer(wert) -> int:
            return abfrage(eigentuemer, "SELECT count(*) AS n FROM pacht.vorgang_aktion WHERE strpos(COALESCE(text, '') "
                                        "|| COALESCE(details::text, ''), %s) > 0;", (wert,))[0]["n"]

        abfrage(eigentuemer, "UPDATE pacht.partei SET iban = 'DE89370400440532013000', email = 'neu@example.org', "
                             "ort = 'Neuort' WHERE id = %s;", (pid,))
        geaendert = abfrage(eigentuemer, "SELECT a.text, a.details FROM pacht.vorgang_aktion a JOIN pacht.vorgang g "
                                         "ON g.id = a.vorgang_id WHERE g.objekt_art = 'PAECHTER' AND g.objekt_schluessel "
                                         "= %s AND a.aktion = 'PAECHTER_GEAENDERT' ORDER BY a.id DESC LIMIT 1;",
                            (str(pid),))[0]
        pruefe("IBAN: (alter Wert) → (neuer Wert)" in geaendert["text"] and "Neuort" in geaendert["text"]
               and geaendert["details"]["email"][1] == "(neuer Wert)"
               and geaendert["details"]["email"][0] in (None, "(alter Wert)"),
               "Neue Änderung: IBAN und E-Mail nur als geändert, andere Felder mit Wert")
        pruefe(treffer("DE89370400440532013000") == 0 and treffer("neu@example.org") == 0
               and treffer("DE02120300000000202051") == 0, "Neue Werte stehen in keinem Vorgangseintrag")
        abfrage(eigentuemer, "UPDATE pacht.partei SET iban = 'DE89370400440532013999' WHERE id = %s;", (pid,))
        pruefe(abfrage(eigentuemer, "SELECT count(*) AS n FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = "
                                    "a.vorgang_id WHERE g.objekt_schluessel = %s AND g.objekt_art = 'PAECHTER' AND "
                                    "a.aktion = 'DB_UPDATE' AND a.details -> 'aenderung' ? 'iban' AND a.id > (SELECT "
                                    "max(id) FROM pacht.vorgang_aktion WHERE strpos(text, 'Neuort') > 0);",
                       (str(pid),))[0]["n"] == 1, "Wechsel von IBAN zu IBAN wird weiter erkannt")

        # Altbestand: Einträge wie vor dem Schutz der Felder
        alt_iban = "DE75512108001245126199"
        for aktion_, details_, text_ in (
                ("PAECHTER_GEAENDERT", {"iban": [alt_iban, None], "ort": ["A", "B"]}, f"IBAN: {alt_iban} → –; Ort: A → B"),
                ("DB_UPDATE", {"tabelle": "partei", "operation": "UPDATE", "id": pid,
                               "aenderung": {"iban": [alt_iban, None]}}, "partei: UPDATE (iban)")):
            abfrage(eigentuemer, "SELECT pacht.fn_vorgang_aktion('PAECHTER', %s, NULL, %s, %s, %s, %s::jsonb);",
                    (str(pid), aktion_, "BEARBEITUNG" if aktion_ == "PAECHTER_GEAENDERT" else "TECHNISCH", text_,
                     psycopg2.extras.Json(details_)))
        abfrage(eigentuemer, "SELECT pacht.fn_vorgang_versiegeln();")
        anker = abfrage(eigentuemer, "SELECT kette, pruefsumme FROM pacht.vorgang_aktion WHERE kette IS NOT NULL "
                                     "ORDER BY kette DESC LIMIT 1;")[0]
        pruefe(treffer(alt_iban) == 2, "Altbestand enthält die IBAN (Ausgangslage)")
        pruefe(verweigert(ap, "SELECT pacht.fn_vorgang_personendaten_bereinigen();"),
               "Arbeitsplatz darf das Protokoll nicht bereinigen")
        n = abfrage(eigentuemer, "SELECT pacht.fn_vorgang_personendaten_bereinigen() AS n;")[0]["n"]
        pruefe(n >= 2 and treffer(alt_iban) == 0, f"Bereinigung entfernt die IBAN aus dem Altbestand ({n} Einträge)")
        bereinigt = abfrage(eigentuemer, "SELECT text, details FROM pacht.vorgang_aktion WHERE aktion = "
                                         "'PAECHTER_GEAENDERT' AND strpos(text, 'Ort: A → B') > 0;")[0]
        pruefe(bereinigt["text"].startswith("IBAN: (alter Wert) → –") and bereinigt["details"]["ort"] == ["A", "B"],
               "Bereinigter Text: IBAN als geändert, übrige Angaben unverändert")
        vermerk = abfrage(eigentuemer, "SELECT a.kette, a.details FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON "
                                       "g.id = a.vorgang_id WHERE a.aktion = 'VORGANG_BEREINIGT' AND g.objekt_schluessel "
                                       "= %s AND g.objekt_art = 'PAECHTER';", (str(pid),))
        pruefe(len(vermerk) == 1 and vermerk[0]["kette"] and len(vermerk[0]["details"]["aktionen"]) >= 2,
               "Vermerk „Personendaten im Protokoll bereinigt“ im Vorgang des Pächters, versiegelt")
        pruefe(not abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();"),
               "Prüfkette nach der Bereinigung ohne Befund")
        pruefe(abfrage(eigentuemer, "SELECT pacht.fn_vorgang_anker_pruefen(%s, %s) AS b;",
                       (anker["kette"], anker["pruefsumme"]))[0]["b"] is None,
               "Festgehaltener Anker gilt nach der Bereinigung weiter")
        pruefe(abfrage(eigentuemer, "SELECT pacht.fn_vorgang_personendaten_bereinigen() AS n;")[0]["n"] == 0,
               "Zweiter Lauf ändert nichts")

        # Manipulationen fallen weiterhin auf
        ziel = vermerk[0]["details"]["aktionen"][0]
        original = abfrage(eigentuemer, "SELECT text FROM pacht.vorgang_aktion WHERE id = %s;", (ziel,))[0]["text"]
        pflege = "SET pacht.vorgang_pflege = 'an'; "
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion SET text = 'gefälscht' WHERE id = %s; "
                                      "RESET pacht.vorgang_pflege;", (ziel,))
        pruefe(any(b["aktion_id"] == ziel for b in abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();")),
               "Veränderter bereinigter Eintrag fällt auf")
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion SET text = %s WHERE id = %s; "
                                      "RESET pacht.vorgang_pflege;", (original, ziel))
        befunde = abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();")
        pruefe(len(befunde) == 0, "Wiederhergestellter Eintrag passt wieder")
        fremd = abfrage(eigentuemer, "SELECT id, text FROM pacht.vorgang_aktion WHERE kette IS NOT NULL AND "
                                     "bereinigt_pruefsumme IS NULL ORDER BY kette LIMIT 1;")[0]
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion SET text = 'unterschoben' WHERE id = %s; "
                                      "UPDATE pacht.vorgang_aktion a SET bereinigt_pruefsumme = "
                                      "pacht.fn_vorgang_pruefsumme(a, a.pruefsumme) WHERE a.id = %s; "
                                      "RESET pacht.vorgang_pflege;", (fremd["id"], fremd["id"]))
        pruefe(any(b["aktion_id"] == fremd["id"] and "ohne Vermerk" in b["befund"]
                   for b in abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();")),
               "Eigenmächtig als bereinigt gekennzeichneter Eintrag fällt auf")
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion SET text = %s, bereinigt_pruefsumme = NULL "
                                      "WHERE id = %s; RESET pacht.vorgang_pflege;", (fremd["text"], fremd["id"]))
        pruefe(not abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();"), "Kette am Ende wieder ohne Befund")

        # 14. Pseudonymisieren gelöschter Pächter nach Ablauf der Frist (Core #11)
        grund = "SET pacht.aenderungsgrund = 'Test Pseudonymisierung'; "
        q = abfrage(eigentuemer, "INSERT INTO pacht.partei (partei_nr, nachname_oder_firma, vorname, strasse_hausnr, "
                                 "plz, ort, bemerkung) VALUES ('P-PSEUDO-1', 'Altname Pseudotest', 'Hanna', "
                                 "'Pseudoweg 7', '12345', 'Pseudostadt', 'Notiz zu Hanna') RETURNING id;")[0]["id"]
        nachfolger = abfrage(eigentuemer, "INSERT INTO pacht.partei (partei_nr, nachname_oder_firma, vorname) VALUES "
                                          "('P-PSEUDO-2', 'Nachfolgehof', 'Nora') RETURNING id;")[0]["id"]
        abfrage(eigentuemer, grund + "UPDATE pacht.partei SET nachname_oder_firma = 'Neuname Pseudotest' WHERE id = %s;",
                (q,))
        vq = abfrage(eigentuemer, "INSERT INTO pacht.vertrag (vertragsnummer, paechter_id, pachtbeginn) VALUES "
                                  "('PV-PSEUDO-1', %s, '2010-01-01') RETURNING id;", (q,))[0]["id"]
        abfrage(eigentuemer, grund + "UPDATE pacht.vertrag SET paechter_id = %s WHERE id = %s;", (nachfolger, vq))
        # Altbestand vor dem Schutz der Felder, bereinigt: der Eintrag wird ein zweites Mal geändert
        abfrage(eigentuemer, "SELECT pacht.fn_vorgang_aktion('PAECHTER', %s, NULL, 'PAECHTER_GEAENDERT', 'BEARBEITUNG', "
                             "'IBAN: DE75512108001245126188 → –; Ort: Pseudostadt → Pseudostadt', %s::jsonb);",
                (str(q), psycopg2.extras.Json({"iban": ["DE75512108001245126188", None],
                                               "ort": ["Pseudostadt", "Pseudostadt"]})))
        pruefe(abfrage(eigentuemer, "SELECT pacht.fn_vorgang_personendaten_bereinigen() AS n;")[0]["n"] >= 1,
               "Ausgangslage: ein Eintrag des Pächters ist schon bereinigt")
        aufgabe = abfrage(eigentuemer, "INSERT INTO pacht.aufgabe (titel, bezug) VALUES ('Pseudotest', 'OHNE') "
                                       "RETURNING id;")[0]["id"]
        abfrage(eigentuemer, "INSERT INTO pacht.aufgabe_notiz (aufgabe_id, text) VALUES (%s, 'Pächter Neuname "
                             "Pseudotest, Hanna (P-PSEUDO-1) gelöscht und aus der Liste entfernt – Test');", (aufgabe,))
        loeschprotokoll = abfrage(eigentuemer, "SELECT to_regclass('pacht.vertrag_loeschung') IS NOT NULL AS da;")[0]["da"]
        if loeschprotokoll:
            abfrage(eigentuemer, "INSERT INTO pacht.vertrag_loeschung (vertrag_id, vertragsnummer, paechter, grund, "
                                 "daten) VALUES (999999, 'PV-PSEUDO-ALT', 'Neuname Pseudotest, Hanna', 'Test', %s);",
                    (psycopg2.extras.Json({"paechter_id": q}),))
        abfrage(eigentuemer, grund + "DELETE FROM pacht.partei WHERE id = %s;", (q,))
        # Löschung liegt 11 Jahre zurück (vor dem Versiegeln darf der Eigentümer den Zeitpunkt setzen)
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion a SET zeitpunkt = now() - interval '11 years' "
                                      "FROM pacht.vorgang g WHERE g.id = a.vorgang_id AND g.objekt_art = 'PAECHTER' AND "
                                      "g.objekt_schluessel = %s AND a.aktion = 'PAECHTER_GELOESCHT' AND a.kette IS NULL; "
                                      "RESET pacht.vorgang_pflege;", (str(q),))
        abfrage(eigentuemer, "SELECT pacht.fn_vorgang_versiegeln();")
        anker = abfrage(eigentuemer, "SELECT kette, pruefsumme FROM pacht.vorgang_aktion WHERE kette IS NOT NULL "
                                     "ORDER BY kette DESC LIMIT 1;")[0]

        def personendaten() -> int:
            return sum(treffer(w) for w in ("Altname Pseudotest", "Neuname Pseudotest", "Pseudoweg", "Notiz zu Hanna"))

        pruefe(personendaten() >= 4, "Ausgangslage: Name, früherer Name, Anschrift und Bemerkung stehen im Protokoll")
        pruefe(verweigert(ap, "SELECT * FROM pacht.fn_paechter_pseudonymisieren(true);"),
               "Arbeitsplatz darf nicht pseudonymisieren, auch nicht probeweise")
        probe = abfrage(eigentuemer, "SELECT * FROM pacht.fn_paechter_pseudonymisieren();")
        eigene = [z for z in probe if z["partei_id"] == q]
        pruefe(len(eigene) == 1 and eigene[0]["pseudonym"] == "P-PSEUDO-1 (gelöscht)" and eigene[0]["eintraege"] >= 5
               and eigene[0]["notizen"] == 1 and eigene[0]["loeschungen"] == (1 if loeschprotokoll else 0),
               f"Probelauf (Vorgabe 10 Jahre) findet den Pächter: {eigene}")
        pruefe(personendaten() >= 4, "Probelauf ändert nichts")
        pruefe(not [z for z in abfrage(eigentuemer, "SELECT * FROM pacht.fn_paechter_pseudonymisieren(true, 12);")
                    if z["partei_id"] == q], "Mit 12 Jahren Frist noch nicht fällig")
        pruefe(verweigert(ap, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES "
                              "('datenschutz.pseudonymisieren_jahre', '1');"),
               "Frist ändert nicht der Arbeitsplatz (geschützte Einstellung)")
        abfrage(eigentuemer, "INSERT INTO pacht.einstellung (schluessel, wert) VALUES "
                             "('datenschutz.pseudonymisieren_jahre', '12');")
        pruefe(not [z for z in abfrage(eigentuemer, "SELECT * FROM pacht.fn_paechter_pseudonymisieren();")
                    if z["partei_id"] == q], "Eingestellte Frist von 12 Jahren gilt")
        abfrage(eigentuemer, "DELETE FROM pacht.einstellung WHERE schluessel = 'datenschutz.pseudonymisieren_jahre';")

        erg = [z for z in abfrage(eigentuemer, "SELECT * FROM pacht.fn_paechter_pseudonymisieren(false);")
               if z["partei_id"] == q]
        pruefe(len(erg) == 1 and erg[0]["eintraege"] == eigene[0]["eintraege"], "Lauf ändert die gezählten Einträge")
        pruefe(personendaten() == 0, "Name, früherer Name, Anschrift und Bemerkung stehen in keinem Vorgangseintrag mehr")
        vorgang_q = abfrage(eigentuemer, "SELECT bezeichnung FROM pacht.vorgang WHERE objekt_art = 'PAECHTER' AND "
                                         "objekt_schluessel = %s;", (str(q),))[0]
        wechsel = abfrage(eigentuemer, "SELECT a.text FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = "
                                       "a.vorgang_id WHERE g.objekt_art = 'VERTRAG' AND g.objekt_schluessel = %s AND "
                                       "a.aktion = 'PAECHTERWECHSEL';", (str(vq),))[0]
        pruefe(vorgang_q["bezeichnung"] == "P-PSEUDO-1 (gelöscht)"
               and wechsel["text"] == "Pächter: P-PSEUDO-1 (gelöscht) → Nachfolgehof, Nora",
               f"Vorgang heißt nach dem Pseudonym; der Nachfolger bleibt genannt ({wechsel['text']})")
        notiz = abfrage(eigentuemer, "SELECT text FROM pacht.aufgabe_notiz WHERE aufgabe_id = %s;", (aufgabe,))[0]["text"]
        pruefe(notiz.startswith("Pächter P-PSEUDO-1 gelöscht und aus der Liste entfernt"), f"Aufgabennotiz: {notiz}")
        if loeschprotokoll:
            pruefe(abfrage(eigentuemer, "SELECT paechter FROM pacht.vertrag_loeschung WHERE vertragsnummer = "
                                        "'PV-PSEUDO-ALT';")[0]["paechter"] == "P-PSEUDO-1 (gelöscht)",
                   "Löschprotokoll nennt das Pseudonym")
        vermerke = abfrage(eigentuemer, "SELECT details FROM pacht.vorgang_aktion WHERE aktion = 'VORGANG_BEREINIGT' "
                                        "AND details ->> 'anlass' = 'pseudonymisierung' AND kette IS NOT NULL "
                                        "AND (details ->> 'partei_id')::int = %s;", (q,))
        uebernommen = abfrage(eigentuemer, "SELECT a.text FROM pacht.vorgang_aktion a JOIN pacht.vorgang g ON g.id = "
                                           "a.vorgang_id WHERE g.objekt_art = 'PAECHTER' AND g.objekt_schluessel = %s "
                                           "AND a.aktion = 'PAECHTER_VERTRAG';", (str(nachfolger),))[0]["text"]
        pruefe(uebernommen == "Vertrag PV-PSEUDO-1 übernommen von P-PSEUDO-1 (gelöscht)", f"Nachfolger: {uebernommen}")
        pruefe(len(vermerke) == 3 and any(v["details"].get("vorher") for v in vermerke),
               "Versiegelte Vermerke bei Pächter, Vertrag und Nachfolger; frühere Bereinigung festgehalten")
        pruefe(not abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();"),
               "Prüfkette nach dem Pseudonymisieren ohne Befund, auch für die ältere Bereinigung")
        pruefe(abfrage(eigentuemer, "SELECT pacht.fn_vorgang_anker_pruefen(%s, %s) AS b;",
                       (anker["kette"], anker["pruefsumme"]))[0]["b"] is None,
               "Festgehaltener Anker gilt nach dem Pseudonymisieren weiter")
        pruefe(not [z for z in abfrage(eigentuemer, "SELECT * FROM pacht.fn_paechter_pseudonymisieren(false);")
                    if z["partei_id"] == q], "Zweiter Lauf ändert nichts")
        # Manipulation eines erneut geänderten Eintrags fällt weiter auf (zuletzt: die Kette bleibt danach gebrochen)
        frueher = [v for v in vermerke if v["details"].get("vorher")][0]["details"]["vorher"]
        ziel_id = int(next(iter(frueher)))
        abfrage(eigentuemer, pflege + "UPDATE pacht.vorgang_aktion SET text = 'gefälscht' WHERE id = %s; "
                                      "RESET pacht.vorgang_pflege;", (ziel_id,))
        pruefe(any(b["aktion_id"] == ziel_id for b in abfrage(eigentuemer, "SELECT * FROM pacht.fn_vorgang_pruefen();")),
               "Veränderter pseudonymisierter Eintrag fällt auf")

        app.close()
        vw.close()
        ap.close()
    finally:
        for name in (ARBEITSPLATZ, LESER, VERWALTER, BESTAND):
            abfrage(eigentuemer, f"DROP ROLE IF EXISTS {name};" if name == BESTAND else f"DROP OWNED BY {name}; DROP ROLE IF EXISTS {name};")
        eigentuemer.close()
    print("Fertig." if not fehler else f"{len(fehler)} Prüfung(en) fehlgeschlagen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
