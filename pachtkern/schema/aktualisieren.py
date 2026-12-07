# -*- coding: utf-8 -*-
"""
Datenbank-Update für bestehende Installationen (Issue #49) – bis #426 scripts/db_update.py.

Spielt die Schemaänderungen ein, die das Plugin selbst nicht mehr ausführen darf, wenn die Arbeitsplätze
nur Datenrechte haben (Dokumente/Stammdaten, Zusammenführen, Kartenfilter, Flächenprotokoll, Beenden/Löschen, Aufgaben,
Flurstücksgliederung, Statistik, Verträge kopieren und löschen), setzt die Versionsmarken und
erneuert anschließend die Rechte der Gruppenrollen pacht_lesen, pacht_arbeitsplatz und pacht_verwaltung
(schema/init/09_rechte_arbeitsplatz.sql).

Auszuführen mit dem Eigentümer der Schemas. Verbindung über Umgebungsvariablen (wie .env):
  POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD

  python3 -m pachtkern.schema                 # Schema + Rechte
  python3 -m pachtkern.schema --ohne-rechte   # nur Schema
  python3 -m pachtkern.schema --vorgaenge-bereinigen   # dazu ältere Vorgänge ohne Bankdaten/Kontakt (Core #11)
  python3 -m pachtkern.schema --pseudonymisieren --probelauf   # fällige gelöschte Pächter nur zählen (Core #11)
  python3 -m pachtkern.schema --pseudonymisieren               # … und pseudonymisieren
  python3 -m pachtkern.schema --pseudonym-frist 12             # Frist in Jahren ändern (Vorgabe 10)

Bewusst mit absoluten Importen: Die Basis-Migration der Web-Anwendung (server/migrationen/0001_ausgangsstand.py,
unveränderlich) lädt diese Datei über ihren Pfad und erwartet DbConfig, DatabaseManager und update().
"""

import argparse
import os
from pathlib import Path
import sys

from pachtkern.db import DatabaseManager, DbConfig
from pachtkern.aufgaben import AufgabenService
from pachtkern.dokumente import StammdatenService
from pachtkern.flaechen_protokoll import FlaechenProtokollService
from pachtkern.dokument_pruefung import DokumentPruefungService
from pachtkern.gliederung import GliederungService
from pachtkern.nutzungsarten import NutzungsartService
from pachtkern.pachtflaeche_status import PachtflaecheStatusService
from pachtkern.repository import PachtRepository
from pachtkern.statistik import StatistikService
from pachtkern.vertrag_kopie import VertragKopieService
from pachtkern.vertrag_loeschen import VertragLoeschenService
from pachtkern.vorgang import VorgangService
from pachtkern.paechter_paket import PaechterPaketService
from pachtkern.paechter_doubletten import PaechterDoublettenService
from pachtkern.vertragsarten import VertragsartService
from pachtkern.vertragstext import VertragstextService
from pachtkern.zusammenfuehrung import ensure_schema as ensure_zusammenfuehrung

#: Basisschema (Init-Skripte für eine leere Datenbank)
INIT = Path(__file__).resolve().parent / "init"
RECHTE_SQL = INIT / "09_rechte_arbeitsplatz.sql"
#: Demobestand Musterstadt – eigenes Verzeichnis, damit wer init/ als docker-entrypoint-initdb.d einbindet, keine
#: Demodaten bekommt (Core #15). Nur für Demo- und Testumgebungen; init_skripte(mit_demodaten=True) reiht ihn ein.
DEMO = Path(__file__).resolve().parent / "demo"
DEMODATEN = DEMO / "06_seed_demo_data.sql"


def config_aus_umgebung() -> DbConfig:
    # bewusst ohne QGIS-Profil: das Update läuft mit dem Eigentümerkonto, nicht mit dem des Arbeitsplatzes
    cfg = DbConfig.from_env()
    if not (cfg.user and cfg.password):
        raise SystemExit("POSTGRES_USER und POSTGRES_PASSWORD (oder POSTGRES_PASSWORD_FILE) des Eigentümers angeben – "
                         "es gibt keine Vorgabe mehr.")
    return cfg


def update(db: DatabaseManager, rechte: bool = True) -> list[str]:
    """Führt alle Laufzeit-DDL aus und liefert die erledigten Schritte."""
    schritte = []
    StammdatenService(db).ensure_schema(erzwingen=True)
    schritte.append("Dokumente und Stammdaten")
    ensure_zusammenfuehrung(db)
    schritte.append("Zusammenführen")
    PachtRepository(db).update_alkis_filter_schema()
    schritte.append("Kartenfilter und ALKIS-Zusatzspalten")
    FlaechenProtokollService(db).ensure_schema(erzwingen=True)
    schritte.append("Protokoll der Flächenbearbeitung")
    PachtflaecheStatusService(db).ensure_schema(erzwingen=True)
    schritte.append("Pachtflächen beenden und löschen")
    GliederungService(db).ensure_schema(erzwingen=True)
    schritte.append("Flurstücksgliederung (vorhandene Teil-Pachtflächen übernommen)")
    NutzungsartService(db).ensure_schema(erzwingen=True)
    schritte.append("Nutzungsarten (Standard aus ALKIS)")
    VertragsartService(db).ensure_schema(erzwingen=True)
    schritte.append("Vertragsarten (Katalog statt fester Liste)")
    VertragstextService(db).ensure_schema(erzwingen=True)
    schritte.append("Vertragsgenerator (Vorlagen, Textbausteine, Entwürfe)")
    AufgabenService(db).ensure_schema(erzwingen=True)
    schritte.append("Aufgaben (Erinnerungen übernommen)")
    StatistikService(db).ensure_schema(erzwingen=True)
    schritte.append("Statistik (Stichtagswerte, eigene Auswertungen)")
    VertragKopieService(db).ensure_schema(erzwingen=True)
    schritte.append("Verträge kopieren (Kennzeichen „noch zu prüfen“)")
    VertragLoeschenService(db).ensure_schema(erzwingen=True)
    schritte.append("Verträge löschen (Löschprotokoll)")
    DokumentPruefungService(db, None, None).ensure_schema(erzwingen=True)
    schritte.append("Dokumentprüfung (Prüflisten als Aufgabe)")
    VorgangService(db).ensure_schema(erzwingen=True)
    schritte.append("Vorgänge (lückenlose Dokumentation, Altbestand übernommen)")
    PaechterPaketService(db).ensure_schema(erzwingen=True)
    schritte.append("Pächter-Paket (Freigabe sonstiger Dokumente)")
    PaechterDoublettenService(db).ensure_schema(erzwingen=True)
    schritte.append("Pächter-Doubletten („keine Doublette“)")
    if rechte:
        with db.get_cursor(commit=True) as cur:
            cur.execute(RECHTE_SQL.read_text(encoding="utf-8"))
        schritte.append("Rechte der Rollen pacht_lesen, pacht_arbeitsplatz und pacht_verwaltung")
    return schritte


def vorgaenge_bereinigen(db: DatabaseManager) -> int:
    """Bankverbindung und Kontaktdaten der Pächter aus Vorgangseinträgen entfernen, die vor ihrem Schutz entstanden
    (Core #11, pacht.fn_vorgang_personendaten_bereinigen). Nur als Eigentümer; Zahl der bereinigten Einträge."""
    with db.get_cursor(commit=True) as cur:
        cur.execute("SELECT pacht.fn_vorgang_personendaten_bereinigen() AS n;")
        return int(cur.fetchone()["n"])


def paechter_pseudonymisieren(db: DatabaseManager, probelauf: bool, frist: int | None = None) -> list[str]:
    """Gelöschte Pächter nach Ablauf der Frist pseudonymisieren (Core #11); mit `frist` die Einstellung vorher
    ändern. Liefert die Zeilen des Berichts."""
    from pachtkern import vorgang

    with db.get_cursor(commit=True) as cur:
        if frist is not None:
            vorgang.pseudonym_frist_setzen(cur, frist)
        jahre = vorgang.pseudonym_frist(cur)
        zeilen = vorgang.pseudonymisieren(cur, probelauf=probelauf)
    return vorgang.pseudonymisieren_bericht(zeilen, probelauf, jahre)


def main() -> int:
    parser = argparse.ArgumentParser(description="Datenbank-Update der Kommunalen Pachtverwaltung (als Eigentümer).")
    parser.add_argument("--ohne-rechte", action="store_true", help="Rechte der Rolle pacht_arbeitsplatz nicht erneuern")
    parser.add_argument("--vorgaenge-bereinigen", action="store_true",
                        help="danach Bankverbindung und Kontaktdaten der Pächter aus älteren Vorgangseinträgen entfernen "
                             "(Core #11; die Prüfkette bleibt gültig)")
    parser.add_argument("--pseudonymisieren", action="store_true",
                        help="danach Name und Anschrift gelöschter Pächter nach Ablauf der Frist pseudonymisieren "
                             "(Core #11; die Prüfkette bleibt gültig)")
    parser.add_argument("--probelauf", action="store_true",
                        help="mit --pseudonymisieren: nur auflisten, nichts ändern")
    parser.add_argument("--pseudonym-frist", type=int, metavar="JAHRE",
                        help="Frist zum Pseudonymisieren in Jahren ab der Löschung setzen (Vorgabe 10)")
    args = parser.parse_args()
    if args.probelauf and not args.pseudonymisieren:
        parser.error("--probelauf nur zusammen mit --pseudonymisieren")

    db = DatabaseManager(config_aus_umgebung())
    ok, meldung = db.test_connection()
    if not ok:
        print(f"Keine Verbindung: {meldung}", file=sys.stderr)
        return 1
    cfg = db.config
    print(f"Datenbank-Update: {cfg.database} @ {cfg.host}:{cfg.port} als {cfg.user}")
    for schritt in update(db, rechte=not args.ohne_rechte):
        print(f"  ✓ {schritt}")
    if args.vorgaenge_bereinigen:
        print(f"  ✓ Vorgänge bereinigt: {vorgaenge_bereinigen(db)} Einträge ohne Bankverbindung und Kontaktdaten")
    if args.pseudonymisieren or args.pseudonym_frist is not None:
        if args.pseudonymisieren:
            bericht = paechter_pseudonymisieren(db, args.probelauf, args.pseudonym_frist)
        else:  # nur die Frist ändern: Probelauf zeigt, was mit ihr fällig wäre
            bericht = paechter_pseudonymisieren(db, True, args.pseudonym_frist)
        print("  ✓ " + bericht[0])
        for zeile in bericht[1:]:
            print("    " + zeile.strip())
    print("Fertig.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
