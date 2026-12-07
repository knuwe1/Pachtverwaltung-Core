# -*- coding: utf-8 -*-
"""
GIS-Bestandssicherung & Systemtransfer als OGC GeoPackage (.gpkg) für
Pächter, Pachtverträge, räumliche Pachtflächen/Teilflächen (EPSG:25832),
ALKIS-Flurstücksreferenzen, Fortführungshistorie und Filter-Vorlagen (Issue #6).

Technische Highlights:
- Erzeugt eine 100% OGC-konforme GeoPackage-Datei (.gpkg, SQLite3-Container) mit:
  * gpkg_spatial_ref_sys (inkl. EPSG:25832 ETRS89 / UTM zone 32N)
  * gpkg_contents & gpkg_geometry_columns
  * Räumlichem Feature-Layer 'pacht_flaeche' (Standard-GeoPackage-Binary-Geometry GPB
    für direkte Anzeige in QGIS per Drag & Drop + WKB/EWKT für verlustfreien Re-Import!)
  * Allen relationalen Fachtabellen ('partei', 'nutzungsart_katalog', 'vertrag',
    'pacht_flurstueck_ref', 'fortfuehrung_historie', 'alkis_filter_preset')
  * Dokumenten inkl. Inhalt sowie Dokumentarten, Erstellern und Einstellungen (Issue #19)
  * Metadaten-Tabelle 'pacht_export_meta' (Zeitstempel, Quell-DB, Datensatz-Zähler, Summen)
- Unterstützt zwei Import-Modi auf dem Zielsystem:
  * Modus 1 (Restore / 1:1 Systemtransfer): Stellt den kompletten Pachtbestand inkl.
    aller IDs, Teilflächen-Geometrien, Referenzen und SERIAL-Sequenzen originalgetreu wieder her.
  * Modus 2 (Merge / Upsert): Führt Pächter (anhand partei_nr) und Verträge (anhand vertragsnummer)
    transaktionssicher mit einem bestehenden Bestand zusammen.
"""

from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
from typing import Any

from psycopg2.extras import Json
from .aufgaben import AufgabenService
from .db import DatabaseManager, ist_rechtefehler, sequenzen_nachfuehren, tabellen_leeren
from .dokumente import KEY_ABLAGE, KEY_ABLAGE_PFAD, DokumentService, StammdatenService, ablage_pfad_pruefen
from .gliederung import GliederungService
from .kartenfilter_regeln import vorlage_sql
from .pachtflaeche_status import PachtflaecheStatusService
from .vertragsarten import vertragsart_sicherstellen
from .zusammenfuehrung import ensure_schema as ensure_zusammenfuehrung_schema


ETRS89_UTM32_WKT = (
    'PROJCS["ETRS89 / UTM zone 32N",'
    'GEOGCS["ETRS89",DATUM["European_Terrestrial_Reference_System_1989",'
    'SPHEROID["GRS 1980",6378137,298.257222101,AUTHORITY["EPSG","7019"]],'
    'AUTHORITY["EPSG","6258"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],'
    'UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4258"]],'
    'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],'
    'PARAMETER["central_meridian",9],PARAMETER["scale_factor",0.9996],'
    'PARAMETER["false_easting",500000],PARAMETER["false_northing",0],'
    'UNIT["metre",1,AUTHORITY["EPSG","9001"]],AXIS["Easting",EAST],AXIS["Northing",NORTH],'
    'AUTHORITY["EPSG","25832"]]'
)


def wkb_to_gpkg_binary(wkb_bytes: bytes, srs_id: int = 25832, bbox: tuple[float, float, float, float] | None = None) -> bytes:
    """
    Verpackt ein Standard-WKB-Polygon in ein OGC GeoPackage Binary Geometry Header-Format (GPB),
    damit der Layer 'pacht_flaeche' in der .gpkg-Datei auch direkt in QGIS geöffnet werden kann.
    """
    if not wkb_bytes:
        return b""
    # Little-endian Header mit Envelope [minx, maxx, miny, maxy] falls bbox bekannt, sonst ohne Envelope
    if bbox is not None:
        flags = 0x03  # Bit 0 = 1 (little endian), Bits 1-3 = 1 (2D envelope: minx, maxx, miny, maxy)
        header = struct.pack("<2sBBi4d", b"GP", 0, flags, srs_id, bbox[0], bbox[2], bbox[1], bbox[3])
    else:
        flags = 0x01  # Bit 0 = 1 (little endian), Bits 1-3 = 0 (no envelope)
        header = struct.pack("<2sBBi", b"GP", 0, flags, srs_id)
    return header + wkb_bytes


#: Spalten der Aufgaben-Tabellen im GeoPackage (Issue #177) und deren SQLite-Typen (sonst TEXT)
AUFGABE_SPALTEN = {
    "aufgabe": ("id", "titel", "beschreibung", "kategorie", "prioritaet", "status", "zustaendig", "vertrag_id",
                "bezug", "faellig_am", "versatz_monate", "vorlauf_tage", "wiederholung", "wiederholung_jahre",
                "abfrage", "liste_ermittelt_am", "vorgaenger_id", "erledigt_am", "erledigt_von", "erledigt_notiz",
                "erstellt_am", "erstellt_von", "geaendert_am", "geaendert_von", "erinnerung_id"),
    "aufgabe_objekt": ("id", "aufgabe_id", "vertrag_id", "partei_id", "pacht_flaeche_id", "bezeichnung", "position",
                       "erledigt", "erledigt_am", "erledigt_von", "notiz"),
    "aufgabe_notiz": ("id", "aufgabe_id", "text", "erstellt_am", "erstellt_von"),
}
#: Spalten der eigenen Auswertungen der Statistik im GeoPackage (Issue #202)
STATISTIK_AUSWERTUNG_SPALTEN = ("id", "titel", "beschreibung", "art", "definition", "sql_text", "diagramm",
                                "erstellt_am", "erstellt_von", "geaendert_am", "geaendert_von")
#: Spalten der Herkunft kopierter Verträge im GeoPackage
VERTRAG_KOPIE_SPALTEN = ("vertrag_id", "ursprung_id", "ursprung_nummer", "art", "flaechen", "pruefen", "erstellt_am",
                         "erstellt_von", "geprueft_am", "geprueft_von")
#: Spalten des Löschprotokolls der Verträge im GeoPackage
VERTRAG_LOESCHUNG_SPALTEN = ("id", "vertrag_id", "vertragsnummer", "paechter", "grund", "daten", "geloescht_am",
                             "geloescht_von")
#: Spalten der Prüflisten der Dokumentprüfung im GeoPackage
AUFGABE_PRUEFLISTE_SPALTEN = ("aufgabe_id", "art", "daten", "gespeichert_am", "gespeichert_von")
#: Spalten der Vorgänge im GeoPackage (lückenlose Dokumentation)
VORGANG_SPALTEN = ("id", "vorgangsnummer", "objekt_art", "objekt_schluessel", "bezeichnung", "eroeffnet_am",
                   "abgeschlossen_am", "abschlussgrund")
VORGANG_AKTION_SPALTEN = ("id", "vorgang_id", "zeitpunkt", "akteur", "akteur_name", "db_benutzer", "aktion", "ebene",
                          "text", "grund", "details", "quelle", "geschaeftsvorfall", "kette", "pruefsumme")
AUFGABE_TYPEN = {k: "INTEGER" for k in ("vertrag_id", "versatz_monate", "vorlauf_tage", "wiederholung_jahre",
                                        "vorgaenger_id", "erinnerung_id", "aufgabe_id", "partei_id",
                                        "pacht_flaeche_id", "position", "erledigt")}


def gpkg_lesend_oeffnen(pfad: str | Path) -> sqlite3.Connection:
    """Fremdes GeoPackage nur lesend öffnen (Sicherheitsprüfung 12/2026, Core #14): Die Datei wird nicht verändert,
    und Funktionen in Views, Triggern oder Spaltenvorgaben der Datei laufen nicht (`trusted_schema = OFF`). Gelesen
    werden ohnehin nur Objekte vom Typ `table`."""
    uri = Path(pfad).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        con.execute("PRAGMA trusted_schema = OFF;")
        con.execute("PRAGMA query_only = ON;")
    except sqlite3.Error:
        con.close()
        raise
    return con


def _sqlite_wert(wert):
    """Wert für SQLite: Datum/Zeit als Text, JSON als Text, Wahrheitswerte als 0/1."""
    if isinstance(wert, bool):
        return 1 if wert else 0
    if isinstance(wert, (dict, list)):
        return json.dumps(wert, ensure_ascii=False)
    if hasattr(wert, "isoformat"):
        return str(wert)
    return wert


def _pg_wert(spalte: str, wert):
    if spalte == "erledigt":
        return bool(wert)
    return wert


def aufgabe_aus_erinnerung(e: dict) -> dict:
    """Erinnerung einer älteren Sicherung (Issue #84) als Aufgabe (Issue #177)."""
    return {
        "id": e["id"], "titel": e["betreff"], "beschreibung": e.get("bemerkung"), "kategorie": None,
        "prioritaet": "NORMAL", "status": "ERLEDIGT" if e.get("erledigt_am") else "OFFEN",
        "zustaendig": e.get("zustaendig"), "vertrag_id": e["vertrag_id"], "bezug": e.get("bezug") or "FEST",
        "faellig_am": e.get("faellig_am"), "versatz_monate": e.get("versatz_monate") or 0,
        "vorlauf_tage": e.get("vorlauf_tage") if e.get("vorlauf_tage") is not None else 14,
        "wiederholung": e.get("wiederholung") or "EINMALIG", "wiederholung_jahre": e.get("wiederholung_jahre"),
        "abfrage": None, "liste_ermittelt_am": None, "vorgaenger_id": None, "erledigt_am": e.get("erledigt_am"),
        "erledigt_von": e.get("erledigt_von"), "erledigt_notiz": e.get("erledigt_notiz"),
        "erstellt_am": e.get("erstellt_am"), "erstellt_von": e.get("erstellt_von"), "geaendert_am": None,
        "geaendert_von": None, "erinnerung_id": None,
    }


class PachtGeoPackageTransfer:
    """Exportiert und importiert den gesamten Fachschalen-Bestand als OGC GeoPackage (.gpkg)."""

    SCHEMA_VERSION = "1.13.0"  # 1.5.0: sonstige Dokumente (#69); 1.6.0: beendete Pachtflächen (#75); 1.7.0: Erinnerungen (#84)
    # 1.8.0: Flurstücksgliederung (#90); 1.9.0: Aufgaben statt Erinnerungen, Anmeldename der Ersteller (#177)
    # 1.10.0: Stichtagswerte und eigene Auswertungen der Statistik (#202), Herkunft kopierter Verträge
    # 1.11.0: Prüflisten der Dokumentprüfung an Aufgaben
    # 1.12.0: Vorgänge (lückenlose Dokumentation je Vertrag, Pächter, Flurstück)
    # 1.13.0: Prüfsummen der Vorgänge, Pächter-Paare „keine Doublette“ (#254)
    #: Einstellungen, die auf dem Zielsystem nicht überschrieben werden (Ablage richtet sich nach dem Ziel,
    #: Schema-Versionsmarken nach der Zieldatenbank)
    # gehören zur Datenbank, nicht zur Sicherung (#29: Stufe „eigentuemer“ darf pacht_bestand nicht ändern)
    LOKALE_EINSTELLUNGEN_PREFIX = (KEY_ABLAGE, "schema.", "vorgang.altbestand")

    def __init__(self, db: DatabaseManager):
        self.db = db

    # -------------------------------------------------------------------------
    # 1. EXPORT (PostGIS -> .gpkg)
    # -------------------------------------------------------------------------
    def export_to_gpkg(self, file_path: str | Path) -> dict[str, Any]:
        """
        Exportiert den gesamten aktuellen Bestand des Schemas 'pacht' in eine OGC GeoPackage-Datei (.gpkg).
        Gibt ein Dictionary mit den Export-Statistiken zurück.
        """
        target = Path(file_path)
        if target.suffix.lower() != ".gpkg":
            target = target.with_suffix(".gpkg")
        if target.exists():
            target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)

        StammdatenService(self.db).ensure_schema()
        PachtflaecheStatusService(self.db).ensure_schema()  # beendet_am, Revisions-Log (Issue #75)
        AufgabenService(self.db).ensure_schema()  # Aufgaben (Issue #177), übernimmt die Erinnerungen
        GliederungService(self.db).ensure_schema()  # Flurstücksgliederung (Issue #90)

        # Daten aus PostgreSQL/PostGIS abrufen
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.nutzungsart_katalog ORDER BY code;")
            nutzungsarten = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM pacht.partei ORDER BY id;")
            parteien = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM pacht.vertrag ORDER BY id;")
            vertraege = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung';")
            row = cur.fetchone()
            pachtzins_berechnet = bool(row) and row["wert"] == "PACHTLOSE"  # Issue #91

            cur.execute(
                """
                SELECT
                    id, vertrag_id, los_bezeichnung, nutzungsart_code, ist_teilflaeche,
                    berechnungsmodus, preis_pro_einheit_eur, flaeche_gis_m2, flaeche_vertrag_m2,
                    pachtzins_berechnet_eur, bewirtschafter_partei_id, auflagen, auto_alkis_clip,
                    aktiv, beendet_am, erstellt_am, aktualisiert_am,
                    ST_AsBinary(geom) AS geom_wkb,
                    ST_AsText(geom) AS geom_wkt,
                    ST_XMin(geom) AS xmin, ST_YMin(geom) AS ymin,
                    ST_XMax(geom) AS xmax, ST_YMax(geom) AS ymax
                FROM pacht.pacht_flaeche
                ORDER BY id;
                """
            )
            flaechen = [dict(r) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT
                    id, pacht_flaeche_id, alkis_gml_id, flurstueckskennzeichen,
                    gemarkungsnummer, flurnummer, zaehler, nenner, alkis_beginnt,
                    flaeche_alkis_amtlich_m2, flaeche_alkis_gis_m2, flaeche_schnitt_gis_m2,
                    anteil_prozent, ist_teilflaeche_von_fs, status_zuordnung,
                    gueltig_von, gueltig_bis, vorgaenger_ref_id, erstellt_am,
                    ST_AsText(schnitt_geom) AS schnitt_wkt,
                    ST_AsText(flurstueck_geom_snapshot) AS snapshot_wkt
                FROM pacht.pacht_flurstueck_ref
                ORDER BY id;
                """
            )
            refs = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM pacht.fortfuehrung_historie ORDER BY id;")
            historie = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM pacht.aufgabe ORDER BY id;")
            aufgaben = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT * FROM pacht.aufgabe_objekt ORDER BY id;")
            aufgabe_objekte = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT * FROM pacht.aufgabe_notiz ORDER BY id;")
            aufgabe_notizen = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.statistik_stichtag') IS NOT NULL AS da;")
            stichtage = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT stichtag, kennzahl, wert, erstellt_am, erstellt_von FROM pacht.statistik_stichtag "
                            "ORDER BY stichtag, kennzahl;")
                stichtage = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.statistik_auswertung') IS NOT NULL AS da;")
            eigene_auswertungen = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.statistik_auswertung ORDER BY id;")
                eigene_auswertungen = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.vertrag_kopie') IS NOT NULL AS da;")
            kopien = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.vertrag_kopie ORDER BY vertrag_id;")
                kopien = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.vertrag_loeschung') IS NOT NULL AS da;")
            loeschungen = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.vertrag_loeschung ORDER BY id;")
                loeschungen = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.aufgabe_pruefliste') IS NOT NULL AS da;")
            prueflisten = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.aufgabe_pruefliste ORDER BY aufgabe_id;")
                prueflisten = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.partei_keine_doublette') IS NOT NULL AS da;")
            keine_doubletten = []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.partei_keine_doublette ORDER BY partei_a, partei_b;")
                keine_doubletten = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.vorgang_aktion') IS NOT NULL AS da;")
            vorgaenge, vorgang_aktionen = [], []
            if cur.fetchone()["da"]:
                cur.execute("SELECT * FROM pacht.vorgang ORDER BY id;")
                vorgaenge = [dict(r) for r in cur.fetchall()]
                # details als Text der Datenbank: über Python-Objekte würde z. B. 0.00 zu 0.0 – die Prüfsummen der
                # Einträge stimmten nach dem Wiederherstellen nicht mehr
                cur.execute("SELECT a.*, a.details::text AS details_text FROM pacht.vorgang_aktion a ORDER BY a.id;")
                vorgang_aktionen = [dict(r, details=r["details_text"]) for r in cur.fetchall()]

            cur.execute(
                """
                SELECT id, alkis_gml_id, bezeichnung, bemerkung, pacht_flaeche_id, eltern_id, aktiv, flaeche_m2,
                       erstellt_am, aktualisiert_am, ST_AsBinary(geom) AS geom_wkb, ST_AsText(geom) AS geom_wkt,
                       ST_XMin(geom) AS xmin, ST_YMin(geom) AS ymin, ST_XMax(geom) AS xmax, ST_YMax(geom) AS ymax
                FROM pacht.teilflaeche ORDER BY id;
                """
            )
            teilflaechen = [dict(r) for r in cur.fetchall()]

            try:
                cur.execute("SELECT * FROM pacht.alkis_filter_preset ORDER BY id;")
                presets = [dict(r) for r in cur.fetchall()]
            except Exception:
                presets = []

        # GeoPackage (SQLite3) aufbauen
        con = sqlite3.connect(str(target))
        try:
            # GeoPackage Application ID ('GPKG' = 0x47504B47 = 1196444487) & User Version (10200 = GPKG 1.2)
            con.execute("PRAGMA application_id = 1196444487;")
            con.execute("PRAGMA user_version = 10200;")

            self._init_gpkg_system_tables(con)

            # Gesamt-Bounding-Box über alle Pachtflächen berechnen
            if flaechen:
                min_x = min(float(f["xmin"]) for f in flaechen if f["xmin"] is not None)
                min_y = min(float(f["ymin"]) for f in flaechen if f["ymin"] is not None)
                max_x = max(float(f["xmax"]) for f in flaechen if f["xmax"] is not None)
                max_y = max(float(f["ymax"]) for f in flaechen if f["ymax"] is not None)
            else:
                min_x, min_y, max_x, max_y = 400000.0, 5300000.0, 600000.0, 5800000.0

            now_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
            total_ha = round(sum(float(f["flaeche_gis_m2"] or 0) for f in flaechen) / 10000.0, 4)
            total_pacht_eur = round(
                sum(
                    float(v["pachtzins_pauschal_eur"])
                    if v["pachtzins_pauschal_eur"] is not None
                    else sum(float(f["pachtzins_berechnet_eur"] or 0) for f in flaechen if f["vertrag_id"] == v["id"])
                    if pachtzins_berechnet
                    else 0.0
                    for v in vertraege
                ),
                2,
            )

            # 1. Metadaten-Tabelle
            con.execute(
                """
                CREATE TABLE pacht_export_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                """
            )
            meta_entries = {
                "exported_at": now_iso,
                "schema_version": self.SCHEMA_VERSION,
                "crs": "EPSG:25832",
                "source_database": self.db.config.database,
                "source_host": f"{self.db.config.host}:{self.db.config.port}",
                "count_parteien": str(len(parteien)),
                "count_vertraege": str(len(vertraege)),
                "count_pacht_flaechen": str(len(flaechen)),
                "count_flurstueck_refs": str(len(refs)),
                "count_fortfuehrung_historie": str(len(historie)),
                "count_filter_presets": str(len(presets)),
                "total_flaeche_ha": f"{total_ha:.4f}",
                "total_jahrespacht_eur": f"{total_pacht_eur:.2f}",
            }
            con.executemany(
                "INSERT INTO pacht_export_meta (key, value) VALUES (?, ?);",
                list(meta_entries.items()),
            )

            # 2. nutzungsart_katalog
            con.execute(
                """
                CREATE TABLE nutzungsart_katalog (
                    code TEXT PRIMARY KEY,
                    bezeichnung TEXT NOT NULL,
                    alkis_veg_merkmal INTEGER,
                    standard_preis_ha REAL NOT NULL,
                    beschreibung TEXT
                );
                """
            )
            for n in nutzungsarten:
                con.execute(
                    "INSERT INTO nutzungsart_katalog VALUES (?, ?, ?, ?, ?);",
                    (
                        n["code"],
                        n["bezeichnung"],
                        n["alkis_veg_merkmal"],
                        float(n["standard_preis_ha"]),
                        n["beschreibung"],
                    ),
                )

            # 3. partei (Pächter)
            con.execute(
                """
                CREATE TABLE partei (
                    id INTEGER PRIMARY KEY,
                    partei_nr TEXT UNIQUE NOT NULL,
                    rolle TEXT NOT NULL,
                    anrede TEXT,
                    nachname_oder_firma TEXT NOT NULL,
                    vorname TEXT,
                    betriebsnummer_lw TEXT,
                    strasse_hausnr TEXT,
                    plz TEXT,
                    ort TEXT,
                    telefon TEXT,
                    email TEXT,
                    iban TEXT,
                    sepa_mandat_ref TEXT,
                    kassenzeichen_hkr TEXT,
                    aktiv INTEGER NOT NULL,
                    bemerkung TEXT,
                    erstellt_am TEXT,
                    aktualisiert_am TEXT
                );
                """
            )
            for p in parteien:
                con.execute(
                    "INSERT INTO partei VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(p["id"]),
                        p["partei_nr"],
                        p["rolle"],
                        p["anrede"],
                        p["nachname_oder_firma"],
                        p["vorname"],
                        p["betriebsnummer_lw"],
                        p["strasse_hausnr"],
                        p["plz"],
                        p["ort"],
                        p["telefon"],
                        p["email"],
                        p["iban"],
                        p["sepa_mandat_ref"],
                        p["kassenzeichen_hkr"],
                        1 if p["aktiv"] else 0,
                        p["bemerkung"],
                        str(p["erstellt_am"]) if p["erstellt_am"] else None,
                        str(p["aktualisiert_am"]) if p["aktualisiert_am"] else None,
                    ),
                )

            # 4. vertrag (Pachtverträge)
            con.execute(
                """
                CREATE TABLE vertrag (
                    id INTEGER PRIMARY KEY,
                    vertragsnummer TEXT UNIQUE NOT NULL,
                    version INTEGER NOT NULL,
                    vorgaenger_vertrag_id INTEGER,
                    paechter_id INTEGER NOT NULL,
                    vertragsart TEXT NOT NULL,
                    status TEXT NOT NULL,
                    pachtbeginn TEXT NOT NULL,
                    pachtende TEXT,
                    kuendigungsfrist_monate INTEGER NOT NULL,
                    auto_verlaengerung_jahre INTEGER NOT NULL,
                    zahlungsweise TEXT NOT NULL,
                    faelligkeitstag TEXT,
                    pachtzins_pauschal_eur REAL,
                    aktenzeichen TEXT,
                    besondere_vereinbarungen TEXT,
                    erstellt_am TEXT,
                    aktualisiert_am TEXT
                );
                """
            )
            for v in vertraege:
                con.execute(
                    "INSERT INTO vertrag VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(v["id"]),
                        v["vertragsnummer"],
                        int(v["version"]),
                        v.get("vorgänger_vertrag_id"),
                        int(v["paechter_id"]),
                        v["vertragsart"],
                        v["status"],
                        str(v["pachtbeginn"]),
                        str(v["pachtende"]) if v["pachtende"] else None,
                        int(v["kuendigungsfrist_monate"]),
                        int(v["auto_verlaengerung_jahre"]),
                        v["zahlungsweise"],
                        v["faelligkeitstag"],
                        float(v["pachtzins_pauschal_eur"]) if v["pachtzins_pauschal_eur"] is not None else None,
                        v["aktenzeichen"],
                        v["besondere_vereinbarungen"],
                        str(v["erstellt_am"]) if v["erstellt_am"] else None,
                        str(v["aktualisiert_am"]) if v["aktualisiert_am"] else None,
                    ),
                )

            # 5. Räumlicher GeoPackage-Feature-Layer: pacht_flaeche (MultiPolygon EPSG:25832)
            con.execute(
                """
                CREATE TABLE pacht_flaeche (
                    id INTEGER PRIMARY KEY,
                    vertrag_id INTEGER NOT NULL,
                    los_bezeichnung TEXT NOT NULL,
                    nutzungsart_code TEXT NOT NULL,
                    ist_teilflaeche INTEGER NOT NULL,
                    berechnungsmodus TEXT NOT NULL,
                    preis_pro_einheit_eur REAL NOT NULL,
                    flaeche_gis_m2 REAL NOT NULL,
                    flaeche_vertrag_m2 REAL,
                    pachtzins_berechnet_eur REAL NOT NULL,
                    bewirtschafter_partei_id INTEGER,
                    auflagen TEXT,
                    auto_alkis_clip INTEGER NOT NULL,
                    aktiv INTEGER NOT NULL,
                    erstellt_am TEXT,
                    aktualisiert_am TEXT,
                    geom_wkt TEXT NOT NULL,
                    geom BLOB,
                    beendet_am TEXT
                );
                """
            )
            for f in flaechen:
                wkb_raw = bytes(f["geom_wkb"]) if f["geom_wkb"] else b""
                bbox = (
                    (float(f["xmin"]), float(f["ymin"]), float(f["xmax"]), float(f["ymax"]))
                    if f["xmin"] is not None
                    else None
                )
                gpb = wkb_to_gpkg_binary(wkb_raw, 25832, bbox)
                con.execute(
                    "INSERT INTO pacht_flaeche VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(f["id"]),
                        int(f["vertrag_id"]),
                        f["los_bezeichnung"],
                        f["nutzungsart_code"],
                        1 if f["ist_teilflaeche"] else 0,
                        f["berechnungsmodus"],
                        float(f["preis_pro_einheit_eur"]),
                        float(f["flaeche_gis_m2"]),
                        float(f["flaeche_vertrag_m2"]) if f["flaeche_vertrag_m2"] is not None else None,
                        float(f["pachtzins_berechnet_eur"]),
                        f["bewirtschafter_partei_id"],
                        f["auflagen"],
                        1 if f["auto_alkis_clip"] else 0,
                        1 if f["aktiv"] else 0,
                        str(f["erstellt_am"]) if f["erstellt_am"] else None,
                        str(f["aktualisiert_am"]) if f["aktualisiert_am"] else None,
                        f["geom_wkt"],
                        sqlite3.Binary(gpb),
                        str(f["beendet_am"]) if f["beendet_am"] else None,
                    ),
                )

            # In gpkg_contents & gpkg_geometry_columns registrieren
            con.execute(
                """
                INSERT INTO gpkg_contents (
                    table_name, data_type, identifier, description, last_change,
                    min_x, min_y, max_x, max_y, srs_id
                ) VALUES (?, 'features', ?, ?, ?, ?, ?, ?, ?, 25832);
                """,
                (
                    "pacht_flaeche",
                    "Pachtflächen / Teilflächen (EPSG:25832)",
                    "Exportierte Pachtflächen und Schläge der Kommunalen Pachtverwaltung",
                    now_iso,
                    min_x,
                    min_y,
                    max_x,
                    max_y,
                ),
            )
            con.execute(
                """
                INSERT INTO gpkg_geometry_columns (
                    table_name, column_name, geometry_type_name, srs_id, z, m
                ) VALUES ('pacht_flaeche', 'geom', 'MULTIPOLYGON', 25832, 0, 0);
                """
            )

            # 6. pacht_flurstueck_ref
            con.execute(
                """
                CREATE TABLE pacht_flurstueck_ref (
                    id INTEGER PRIMARY KEY,
                    pacht_flaeche_id INTEGER NOT NULL,
                    alkis_gml_id TEXT NOT NULL,
                    flurstueckskennzeichen TEXT NOT NULL,
                    gemarkungsnummer TEXT NOT NULL,
                    flurnummer INTEGER,
                    zaehler INTEGER NOT NULL,
                    nenner INTEGER,
                    alkis_beginnt TEXT NOT NULL,
                    flaeche_alkis_amtlich_m2 REAL NOT NULL,
                    flaeche_alkis_gis_m2 REAL NOT NULL,
                    flaeche_schnitt_gis_m2 REAL NOT NULL,
                    anteil_prozent REAL NOT NULL,
                    ist_teilflaeche_von_fs INTEGER NOT NULL,
                    status_zuordnung TEXT NOT NULL,
                    gueltig_von TEXT NOT NULL,
                    gueltig_bis TEXT,
                    vorgaenger_ref_id INTEGER,
                    erstellt_am TEXT,
                    schnitt_wkt TEXT NOT NULL,
                    snapshot_wkt TEXT NOT NULL
                );
                """
            )
            for r in refs:
                con.execute(
                    "INSERT INTO pacht_flurstueck_ref VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(r["id"]),
                        int(r["pacht_flaeche_id"]),
                        r["alkis_gml_id"].strip(),
                        r["flurstueckskennzeichen"],
                        r["gemarkungsnummer"],
                        r["flurnummer"],
                        int(r["zaehler"]),
                        r["nenner"],
                        r["alkis_beginnt"].strip(),
                        float(r["flaeche_alkis_amtlich_m2"]),
                        float(r["flaeche_alkis_gis_m2"]),
                        float(r["flaeche_schnitt_gis_m2"]),
                        float(r["anteil_prozent"]),
                        1 if r["ist_teilflaeche_von_fs"] else 0,
                        r["status_zuordnung"],
                        str(r["gueltig_von"]),
                        str(r["gueltig_bis"]) if r["gueltig_bis"] else None,
                        r["vorgaenger_ref_id"],
                        str(r["erstellt_am"]) if r["erstellt_am"] else None,
                        r["schnitt_wkt"],
                        r["snapshot_wkt"],
                    ),
                )

            # 6b. aufgabe, aufgabe_objekt, aufgabe_notiz (Issue #177; ersetzen die Tabelle erinnerung aus #84)
            for tabelle, zeilen in (("aufgabe", aufgaben), ("aufgabe_objekt", aufgabe_objekte),
                                    ("aufgabe_notiz", aufgabe_notizen)):
                spalten = AUFGABE_SPALTEN[tabelle]
                con.execute(f"CREATE TABLE {tabelle} (id INTEGER PRIMARY KEY, "
                            + ", ".join(f"{k} {AUFGABE_TYPEN.get(k, 'TEXT')}" for k in spalten if k != "id") + ");")
                for z in zeilen:
                    con.execute(
                        f"INSERT INTO {tabelle} ({', '.join(spalten)}) VALUES ({', '.join('?' * len(spalten))});",
                        tuple(_sqlite_wert(z.get(k)) for k in spalten),
                    )

            # 6b2. Stichtagswerte der Statistik (Issue #202)
            con.execute("CREATE TABLE statistik_stichtag (stichtag TEXT NOT NULL, kennzahl TEXT NOT NULL, wert REAL, "
                        "erstellt_am TEXT, erstellt_von TEXT, PRIMARY KEY (stichtag, kennzahl));")
            for z in stichtage:
                con.execute("INSERT INTO statistik_stichtag VALUES (?, ?, ?, ?, ?);",
                            (str(z["stichtag"]), z["kennzahl"], None if z["wert"] is None else float(z["wert"]),
                             str(z["erstellt_am"]) if z["erstellt_am"] else None, z["erstellt_von"]))

            # 6b3. eigene Auswertungen der Statistik (Issue #202)
            con.execute("CREATE TABLE statistik_auswertung (id INTEGER PRIMARY KEY, " + ", ".join(
                f"{k} TEXT" for k in STATISTIK_AUSWERTUNG_SPALTEN[1:]) + ");")
            for z in eigene_auswertungen:
                con.execute(
                    f"INSERT INTO statistik_auswertung VALUES ({', '.join('?' * len(STATISTIK_AUSWERTUNG_SPALTEN))});",
                    tuple(_sqlite_wert(z.get(k)) for k in STATISTIK_AUSWERTUNG_SPALTEN))

            # 6b4. Herkunft kopierter Verträge und Kennzeichen „Klon – noch zu prüfen“
            con.execute("CREATE TABLE vertrag_kopie (vertrag_id INTEGER PRIMARY KEY, " + ", ".join(
                f"{k} {'INTEGER' if k in ('ursprung_id', 'pruefen') else 'TEXT'}" for k in VERTRAG_KOPIE_SPALTEN[1:])
                + ");")
            for z in kopien:
                con.execute(f"INSERT INTO vertrag_kopie VALUES ({', '.join('?' * len(VERTRAG_KOPIE_SPALTEN))});",
                            tuple(_sqlite_wert(z.get(k)) for k in VERTRAG_KOPIE_SPALTEN))

            # 6b5. Löschprotokoll der Verträge
            con.execute("CREATE TABLE vertrag_loeschung (id INTEGER PRIMARY KEY, " + ", ".join(
                f"{k} {'INTEGER' if k == 'vertrag_id' else 'TEXT'}" for k in VERTRAG_LOESCHUNG_SPALTEN[1:]) + ");")
            for z in loeschungen:
                con.execute(f"INSERT INTO vertrag_loeschung VALUES ({', '.join('?' * len(VERTRAG_LOESCHUNG_SPALTEN))});",
                            tuple(_sqlite_wert(z.get(k)) for k in VERTRAG_LOESCHUNG_SPALTEN))

            # 6b6. Prüflisten der Dokumentprüfung (an Aufgaben)
            con.execute("CREATE TABLE aufgabe_pruefliste (aufgabe_id INTEGER PRIMARY KEY, " + ", ".join(
                f"{k} TEXT" for k in AUFGABE_PRUEFLISTE_SPALTEN[1:]) + ");")
            for z in prueflisten:
                con.execute(f"INSERT INTO aufgabe_pruefliste VALUES ({', '.join('?' * len(AUFGABE_PRUEFLISTE_SPALTEN))});",
                            tuple(_sqlite_wert(z.get(k)) for k in AUFGABE_PRUEFLISTE_SPALTEN))

            # 6b8. Pächter-Paare „keine Doublette“ (Issue #254)
            con.execute("CREATE TABLE partei_keine_doublette (partei_a INTEGER, partei_b INTEGER, erstellt_am TEXT, "
                        "erstellt_von TEXT, PRIMARY KEY (partei_a, partei_b));")
            con.executemany("INSERT INTO partei_keine_doublette VALUES (?, ?, ?, ?);",
                            [(z["partei_a"], z["partei_b"], _sqlite_wert(z["erstellt_am"]), z["erstellt_von"])
                             for z in keine_doubletten])

            # 6b7. Vorgänge (lückenlose Dokumentation)
            con.execute("CREATE TABLE vorgang (id INTEGER PRIMARY KEY, " + ", ".join(
                f"{k} TEXT" for k in VORGANG_SPALTEN[1:]) + ");")
            con.executemany(f"INSERT INTO vorgang VALUES ({', '.join('?' * len(VORGANG_SPALTEN))});",
                            [tuple(_sqlite_wert(z.get(k)) for k in VORGANG_SPALTEN) for z in vorgaenge])
            con.execute("CREATE TABLE vorgang_aktion (id INTEGER PRIMARY KEY, vorgang_id INTEGER, " + ", ".join(
                f"{k} {'INTEGER' if k in ('geschaeftsvorfall', 'kette') else 'TEXT'}" for k in VORGANG_AKTION_SPALTEN[2:]) + ");")
            con.executemany(f"INSERT INTO vorgang_aktion VALUES ({', '.join('?' * len(VORGANG_AKTION_SPALTEN))});",
                            [tuple(_sqlite_wert(z.get(k)) for k in VORGANG_AKTION_SPALTEN) for z in vorgang_aktionen])

            # 6c. teilflaeche – Flurstücksgliederung (Issue #90), eigener Feature-Layer
            con.execute(
                """
                CREATE TABLE teilflaeche (
                    id INTEGER PRIMARY KEY, alkis_gml_id TEXT NOT NULL, bezeichnung TEXT NOT NULL, bemerkung TEXT,
                    pacht_flaeche_id INTEGER, eltern_id INTEGER, aktiv INTEGER NOT NULL, flaeche_m2 REAL NOT NULL,
                    erstellt_am TEXT, aktualisiert_am TEXT, geom_wkt TEXT NOT NULL, geom BLOB
                );
                """
            )
            for t in teilflaechen:
                bbox = (float(t["xmin"]), float(t["ymin"]), float(t["xmax"]), float(t["ymax"])) \
                    if t["xmin"] is not None else None
                con.execute(
                    "INSERT INTO teilflaeche VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (int(t["id"]), t["alkis_gml_id"], t["bezeichnung"], t["bemerkung"], t["pacht_flaeche_id"],
                     t["eltern_id"], 1 if t["aktiv"] else 0, float(t["flaeche_m2"]),
                     str(t["erstellt_am"]) if t["erstellt_am"] else None,
                     str(t["aktualisiert_am"]) if t["aktualisiert_am"] else None, t["geom_wkt"],
                     sqlite3.Binary(wkb_to_gpkg_binary(bytes(t["geom_wkb"] or b""), 25832, bbox))),
                )
            con.execute(
                """
                INSERT INTO gpkg_contents (table_name, data_type, identifier, description, last_change, srs_id)
                VALUES ('teilflaeche', 'features', 'Teilflächen (Gliederung)', ?, ?, 25832);
                """,
                ("Flurstücksgliederung: Teilflächen geteilter Flurstücke (verpachtet oder unverpachtet)", now_iso),
            )
            con.execute(
                "INSERT INTO gpkg_geometry_columns (table_name, column_name, geometry_type_name, srs_id, z, m) "
                "VALUES ('teilflaeche', 'geom', 'MULTIPOLYGON', 25832, 0, 0);"
            )

            # 7. fortfuehrung_historie
            con.execute(
                """
                CREATE TABLE fortfuehrung_historie (
                    id INTEGER PRIMARY KEY,
                    vertrag_id INTEGER NOT NULL,
                    pacht_flaeche_id INTEGER,
                    ereignis_typ TEXT NOT NULL,
                    alt_flurstuecke_text TEXT NOT NULL,
                    neu_flurstuecke_text TEXT NOT NULL,
                    differenz_flaeche_m2 REAL NOT NULL,
                    bearbeiter TEXT NOT NULL,
                    bemerkung TEXT,
                    ausgefuehrt_am TEXT,
                    los_bezeichnung TEXT
                );
                """
            )
            for h in historie:
                con.execute(
                    "INSERT INTO fortfuehrung_historie VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(h["id"]),
                        int(h["vertrag_id"]),
                        int(h["pacht_flaeche_id"]) if h["pacht_flaeche_id"] is not None else None,
                        h["ereignis_typ"],
                        h["alt_flurstuecke_text"],
                        h["neu_flurstuecke_text"],
                        float(h["differenz_flaeche_m2"]),
                        h["bearbeiter"],
                        h["bemerkung"],
                        str(h["ausgefuehrt_am"]) if h["ausgefuehrt_am"] else None,
                        h.get("los_bezeichnung"),
                    ),
                )

            # 8. alkis_filter_preset
            con.execute(
                """
                CREATE TABLE alkis_filter_preset (
                    id INTEGER PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    beschreibung TEXT,
                    combine_mode TEXT NOT NULL,
                    rules_json TEXT NOT NULL,
                    sql_subset TEXT NOT NULL,
                    ist_aktiv INTEGER NOT NULL
                );
                """
            )
            for pr in presets:
                con.execute(
                    "INSERT INTO alkis_filter_preset VALUES (?, ?, ?, ?, ?, ?, ?);",
                    (
                        int(pr["id"]),
                        pr["name"],
                        pr.get("beschreibung") or "",
                        pr["combine_mode"],
                        json.dumps(pr["rules_json"], ensure_ascii=False),
                        pr["sql_subset"],
                        1 if pr.get("ist_aktiv") else 0,
                    ),
                )

            # 9. Dokumente, Dokumentarten, Ersteller, Einstellungen (Issue #19)
            dok_stats = self._export_dokumente(con)
            con.execute(
                "INSERT INTO pacht_export_meta (key, value) VALUES ('count_dokumente', ?);",
                (str(dok_stats["dokumente"]),),
            )

            # Auch die Attributtabellen in gpkg_contents registrieren (GPKG-Standard 'attributes')
            for tbl_name, desc in [
                ("dokument", "Dokumente zu Pachtverträgen (inkl. Inhalt)"),
                ("dokument_art", "Dokumentarten"),
                ("ersteller", "Ersteller von Dokumenten"),
                ("einstellung", "Einstellungen / Stammdaten"),
                ("partei", "Pächter-Stammdaten"),
                ("vertrag", "Kommunale Pachtverträge"),
                ("pacht_flurstueck_ref", "Verschnittene ALKIS-Flurstücksreferenzen"),
                ("fortfuehrung_historie", "Revisionsprotokoll Katasterfortführungen"),
                ("aufgabe", "Aufgaben (frei, am Vertrag oder mit Objektliste)"),
                ("aufgabe_objekt", "Bezugsobjekte der Aufgaben (Checkliste)"),
                ("aufgabe_notiz", "Notizen zu Aufgaben"),
                ("statistik_stichtag", "Stichtagswerte der Statistik (Kennzahlen je Monat)"),
                ("statistik_auswertung", "Eigene Auswertungen der Statistik"),
                ("vertrag_kopie", "Herkunft kopierter Verträge, Kennzeichen „noch zu prüfen“"),
                ("vertrag_loeschung", "Löschprotokoll gelöschter Pachtverträge"),
                ("aufgabe_pruefliste", "Gespeicherte Prüflisten der Dokumentprüfung (an Aufgaben)"),
                ("partei_keine_doublette", "Pächter-Paare, die keine Doubletten sind"),
                ("vorgang", "Vorgänge je Vertrag, Pächter und Flurstück"),
                ("vorgang_aktion", "Aktionen der Vorgänge (fachlich, Bearbeitung, technisch)"),
                ("alkis_filter_preset", "Gespeicherte ALKIS-Flurstücksfilter"),
            ]:
                con.execute(
                    """
                    INSERT INTO gpkg_contents (table_name, data_type, identifier, description, last_change)
                    VALUES (?, 'attributes', ?, ?, ?);
                    """,
                    (tbl_name, tbl_name, desc, now_iso),
                )

            con.commit()
        finally:
            con.close()

        return {
            "file_path": str(target),
            "exported_at": now_iso,
            "parteien": len(parteien),
            "vertraege": len(vertraege),
            "pacht_flaechen": len(flaechen),
            "flurstueck_refs": len(refs),
            "fortfuehrung_historie": len(historie),
            "aufgaben": len(aufgaben),
            "teilflaechen": len(teilflaechen),
            "filter_presets": len(presets),
            "dokumente": dok_stats["dokumente"],
            "dokumente_fehlend": dok_stats["fehlend"],
            "total_flaeche_ha": total_ha,
            "total_jahrespacht_eur": total_pacht_eur,
        }

    def _export_dokumente(self, con: sqlite3.Connection) -> dict[str, Any]:
        """
        Sichert Dokumente samt Inhalt (auch aus der Dateisystem-Ablage) und die zugehörigen Stammdaten.
        Inhalte werden einzeln gelesen, damit große Bestände nicht vollständig im Speicher liegen.
        Nicht lesbare Dateien werden übersprungen und in 'fehlend' gemeldet.
        """
        con.executescript(
            """
            CREATE TABLE dokument_art (
                code TEXT PRIMARY KEY, bezeichnung TEXT NOT NULL, beschreibung TEXT, versioniert INTEGER NOT NULL,
                einzeln INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE ersteller (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, dienststelle TEXT, telefon TEXT, email TEXT,
                ist_standard INTEGER NOT NULL, aktiv INTEGER NOT NULL, erstellt_am TEXT, anmeldename TEXT
            );
            CREATE TABLE einstellung (schluessel TEXT PRIMARY KEY, wert TEXT);
            CREATE TABLE dokument (
                id INTEGER PRIMARY KEY, vertrag_id INTEGER NOT NULL, dokument_art_code TEXT NOT NULL,
                titel TEXT NOT NULL, dateiname TEXT NOT NULL, mime_type TEXT NOT NULL, inhalt BLOB NOT NULL,
                groesse_bytes INTEGER NOT NULL, blatt_nr INTEGER, blatt_anzahl INTEGER, ersteller TEXT,
                metadaten TEXT, erstellt_am TEXT, ablage_quelle TEXT, version INTEGER, ist_aktiv INTEGER NOT NULL,
                dokument_datum TEXT, bemerkung TEXT
            );
            """
        )
        dokumente = DokumentService(self.db, StammdatenService(self.db))
        fehlend: list[str] = []
        anzahl = 0
        with self.db.get_cursor() as cur:
            cur.execute("SELECT code, bezeichnung, beschreibung, versioniert, einzeln FROM pacht.dokument_art ORDER BY code;")
            con.executemany(
                "INSERT INTO dokument_art VALUES (?, ?, ?, ?, ?);",
                [(r["code"], r["bezeichnung"], r["beschreibung"], 1 if r["versioniert"] else 0, 1 if r["einzeln"] else 0)
                 for r in cur.fetchall()],
            )
            cur.execute("SELECT * FROM pacht.ersteller ORDER BY id;")
            con.executemany(
                "INSERT INTO ersteller VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    (r["id"], r["name"], r["dienststelle"], r["telefon"], r["email"],
                     1 if r["ist_standard"] else 0, 1 if r["aktiv"] else 0, str(r["erstellt_am"]),
                     r.get("anmeldename"))
                    for r in cur.fetchall()
                ],
            )
            cur.execute("SELECT schluessel, wert FROM pacht.einstellung ORDER BY schluessel;")
            con.executemany("INSERT INTO einstellung VALUES (?, ?);", [(r["schluessel"], r["wert"]) for r in cur.fetchall()])
            cur.execute(
                """
                SELECT d.id, d.vertrag_id, d.dokument_art_code, d.titel, d.dateiname, d.mime_type,
                       d.blatt_nr, d.blatt_anzahl, d.ersteller, d.metadaten, d.erstellt_am, d.ablage,
                       d.version, d.ist_aktiv, d.dokument_datum, d.bemerkung, v.vertragsnummer
                FROM pacht.dokument d
                JOIN pacht.vertrag v ON v.id = d.vertrag_id
                ORDER BY d.id;
                """
            )
            meta = [dict(r) for r in cur.fetchall()]
        for d in meta:
            try:
                inhalt = dokumente.read_inhalt(d["id"])
            except (OSError, KeyError, ValueError):  # ValueError: Pfad außerhalb der Dokumentablage (Core #7)
                fehlend.append(f"{d['vertragsnummer']}: {d['dateiname']}")
                continue
            con.execute(
                "INSERT INTO dokument VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (
                    d["id"], d["vertrag_id"], d["dokument_art_code"], d["titel"], d["dateiname"], d["mime_type"],
                    sqlite3.Binary(inhalt), len(inhalt), d["blatt_nr"], d["blatt_anzahl"], d["ersteller"],
                    json.dumps(d["metadaten"] or {}, ensure_ascii=False), str(d["erstellt_am"]), d["ablage"],
                    d["version"], 1 if d["ist_aktiv"] else 0,
                    str(d["dokument_datum"]) if d["dokument_datum"] else None, d["bemerkung"],
                ),
            )
            anzahl += 1
        return {"dokumente": anzahl, "fehlend": fehlend}

    def _init_gpkg_system_tables(self, con: sqlite3.Connection) -> None:
        con.executescript(
            """
            CREATE TABLE gpkg_spatial_ref_sys (
                srs_name TEXT NOT NULL,
                srs_id INTEGER NOT NULL PRIMARY KEY,
                organization TEXT NOT NULL,
                organization_coordsys_id INTEGER NOT NULL,
                definition TEXT NOT NULL,
                description TEXT
            );
            CREATE TABLE gpkg_contents (
                table_name TEXT NOT NULL PRIMARY KEY,
                data_type TEXT NOT NULL,
                identifier TEXT UNIQUE,
                description TEXT DEFAULT '',
                last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                min_x DOUBLE,
                min_y DOUBLE,
                max_x DOUBLE,
                max_y DOUBLE,
                srs_id INTEGER,
                CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
            );
            CREATE TABLE gpkg_geometry_columns (
                table_name TEXT NOT NULL,
                column_name TEXT NOT NULL,
                geometry_type_name TEXT NOT NULL,
                srs_id INTEGER NOT NULL,
                z TINYINT NOT NULL,
                m TINYINT NOT NULL,
                CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
                CONSTRAINT fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
                CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id)
            );
            """
        )
        con.execute(
            "INSERT INTO gpkg_spatial_ref_sys VALUES ('Undefined Cartesian SRS', -1, 'NONE', -1, 'undefined', 'undefined cartesian');"
        )
        con.execute(
            "INSERT INTO gpkg_spatial_ref_sys VALUES ('Undefined Geographic SRS', 0, 'NONE', 0, 'undefined', 'undefined geographic');"
        )
        con.execute(
            "INSERT INTO gpkg_spatial_ref_sys VALUES ('ETRS89 / UTM zone 32N', 25832, 'EPSG', 25832, ?, 'ETRS89 / UTM zone 32N');",
            (ETRS89_UTM32_WKT,),
        )

    # -------------------------------------------------------------------------
    # 2. INSPECT / VORSCHAU (.gpkg prüfen vor Import)
    # -------------------------------------------------------------------------
    def inspect_gpkg(self, file_path: str | Path) -> dict[str, Any]:
        """
        Prüft eine .gpkg-Datei vor dem Import und liefert alle Metadaten, Datensatz-Anzahlen
        und eine Vorschau der enthaltenen Verträge zurück.
        """
        p = Path(file_path)
        if not p.is_file():
            raise FileNotFoundError(f"Die Datei wurde nicht gefunden: {p}")

        con = gpkg_lesend_oeffnen(p)
        con.row_factory = sqlite3.Row
        try:
            tables = {
                r["name"]
                for r in con.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }
            required = {"partei", "vertrag", "pacht_flaeche"}
            missing = required - tables
            if missing:
                raise ValueError(
                    f"Die gewählte Datei ist kein gültiges GeoPackage der Pachtverwaltung "
                    f"(fehlende Tabellen: {', '.join(sorted(missing))})."
                )

            meta = {}
            if "pacht_export_meta" in tables:
                meta = {
                    r["key"]: r["value"]
                    for r in con.execute("SELECT key, value FROM pacht_export_meta;").fetchall()
                }

            cnt_parteien = con.execute("SELECT COUNT(*) AS c FROM partei;").fetchone()["c"]
            cnt_vertraege = con.execute("SELECT COUNT(*) AS c FROM vertrag;").fetchone()["c"]
            cnt_flaechen = con.execute("SELECT COUNT(*) AS c FROM pacht_flaeche;").fetchone()["c"]
            cnt_refs = (
                con.execute("SELECT COUNT(*) AS c FROM pacht_flurstueck_ref;").fetchone()["c"]
                if "pacht_flurstueck_ref" in tables
                else 0
            )
            cnt_presets = (
                con.execute("SELECT COUNT(*) AS c FROM alkis_filter_preset;").fetchone()["c"]
                if "alkis_filter_preset" in tables
                else 0
            )

            cnt_dokumente = (
                con.execute("SELECT COUNT(*) AS c FROM dokument;").fetchone()["c"]
                if "dokument" in tables
                else 0
            )

            sample_vertraege = [
                dict(r)
                for r in con.execute(
                    """
                    SELECT
                        v.id,
                        v.vertragsnummer,
                        p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                        p.kassenzeichen_hkr AS buchungszeichen,
                        v.status,
                        v.pachtbeginn,
                        v.pachtende,
                        COUNT(pf.id) AS anzahl_flaechen,
                        ROUND(COALESCE(SUM(COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2)), 0) / 100.0, 2) AS flaeche_ar,
                        ROUND(COALESCE(v.pachtzins_pauschal_eur, COALESCE(SUM(pf.pachtzins_berechnet_eur), 0)), 2) AS jahrespacht_eur
                    FROM vertrag v
                    JOIN partei p ON p.id = v.paechter_id
                    LEFT JOIN pacht_flaeche pf ON pf.vertrag_id = v.id
                    GROUP BY v.id
                    ORDER BY v.vertragsnummer ASC;
                    """
                ).fetchall()
            ]

            return {
                "file_path": str(p),
                "exported_at": meta.get("exported_at", "Unbekannt"),
                "schema_version": meta.get("schema_version", "1.0"),
                "crs": meta.get("crs", "EPSG:25832"),
                "source_database": meta.get("source_database", "-"),
                "count_parteien": int(cnt_parteien),
                "count_vertraege": int(cnt_vertraege),
                "count_pacht_flaechen": int(cnt_flaechen),
                "count_flurstueck_refs": int(cnt_refs),
                "count_filter_presets": int(cnt_presets),
                "count_dokumente": int(cnt_dokumente),
                # Sicherungen vor Schema 1.3.0 enthalten keine Dokumente
                "enthaelt_dokumente": "dokument" in tables,
                "total_flaeche_ha": meta.get("total_flaeche_ha", "0.00"),
                "total_jahrespacht_eur": meta.get("total_jahrespacht_eur", "0.00"),
                "vertraege_preview": sample_vertraege,
            }
        finally:
            con.close()

    # -------------------------------------------------------------------------
    # 3. IMPORT / RESTORE (.gpkg -> PostGIS)
    # -------------------------------------------------------------------------
    def import_from_gpkg(self, file_path: str | Path, replace_existing: bool = True) -> dict[str, int]:
        """
        Importiert eine .gpkg-Bestandssicherung transaktionssicher in die PostGIS-Datenbank.
        - replace_existing=True (Restore / Systemtransfer): Stellt exakt den gesicherten Stand
          inkl. aller Original-IDs, Geometrien, Flurstücks-Referenzen, Historie und SERIAL-Sequenzen her.
        - replace_existing=False (Merge / Upsert): Fügt Pächter und Verträge über ihre fachlichen
          Schlüssel (partei_nr, vertragsnummer) hinzu bzw. aktualisiert sie.
        """
        info = self.inspect_gpkg(file_path)
        con = gpkg_lesend_oeffnen(file_path)
        con.row_factory = sqlite3.Row

        try:
            tables = {
                r["name"]
                for r in con.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }
            nutzungsarten = (
                [dict(r) for r in con.execute("SELECT * FROM nutzungsart_katalog;").fetchall()]
                if "nutzungsart_katalog" in tables
                else []
            )
            parteien = [dict(r) for r in con.execute("SELECT * FROM partei ORDER BY id;").fetchall()]
            vertraege = [dict(r) for r in con.execute("SELECT * FROM vertrag ORDER BY id;").fetchall()]
            flaechen = [dict(r) for r in con.execute("SELECT * FROM pacht_flaeche ORDER BY id;").fetchall()]
            refs = (
                [dict(r) for r in con.execute("SELECT * FROM pacht_flurstueck_ref ORDER BY id;").fetchall()]
                if "pacht_flurstueck_ref" in tables
                else []
            )
            historie = (
                [dict(r) for r in con.execute("SELECT * FROM fortfuehrung_historie ORDER BY id;").fetchall()]
                if "fortfuehrung_historie" in tables
                else []
            )
            # Aufgaben ab Schema 1.9.0 (Issue #177); ältere Sicherungen enthalten Erinnerungen (Issue #84)
            if "aufgabe" in tables:
                aufgaben = [dict(r) for r in con.execute("SELECT * FROM aufgabe ORDER BY id;").fetchall()]
                aufgabe_objekte = (
                    [dict(r) for r in con.execute("SELECT * FROM aufgabe_objekt ORDER BY id;").fetchall()]
                    if "aufgabe_objekt" in tables else []
                )
                aufgabe_notizen = (
                    [dict(r) for r in con.execute("SELECT * FROM aufgabe_notiz ORDER BY id;").fetchall()]
                    if "aufgabe_notiz" in tables else []
                )
            else:
                aufgaben = [aufgabe_aus_erinnerung(dict(r)) for r in
                            (con.execute("SELECT * FROM erinnerung ORDER BY id;").fetchall()
                             if "erinnerung" in tables else [])]
                aufgabe_objekte, aufgabe_notizen = [], []
            # Stichtagswerte der Statistik ab Schema 1.10.0 (Issue #202); None = Sicherung kennt sie nicht
            stichtage = (
                [dict(r) for r in con.execute("SELECT * FROM statistik_stichtag ORDER BY stichtag, kennzahl;").fetchall()]
                if "statistik_stichtag" in tables else None
            )
            eigene_auswertungen = (
                [dict(r) for r in con.execute("SELECT * FROM statistik_auswertung ORDER BY id;").fetchall()]
                if "statistik_auswertung" in tables else []
            )
            kopien = ([dict(r) for r in con.execute("SELECT * FROM vertrag_kopie ORDER BY vertrag_id;").fetchall()]
                      if "vertrag_kopie" in tables else [])
            loeschungen = ([dict(r) for r in con.execute("SELECT * FROM vertrag_loeschung ORDER BY id;").fetchall()]
                           if "vertrag_loeschung" in tables else None)
            keine_doubletten = ([dict(r) for r in con.execute("SELECT * FROM partei_keine_doublette;").fetchall()]
                                if "partei_keine_doublette" in tables else [])
            vorgaenge = ([dict(r) for r in con.execute("SELECT * FROM vorgang ORDER BY id;").fetchall()]
                         if "vorgang" in tables else None)
            vorgang_aktionen = ([dict(r) for r in con.execute("SELECT * FROM vorgang_aktion ORDER BY id;").fetchall()]
                                if "vorgang_aktion" in tables else [])
            prueflisten = ([dict(r) for r in con.execute("SELECT * FROM aufgabe_pruefliste ORDER BY aufgabe_id;")
                            .fetchall()] if "aufgabe_pruefliste" in tables else [])
            # Flurstücksgliederung erst ab Schema 1.8.0 (Issue #90); sonst wird sie aus den Pachtlosen aufgebaut
            teilflaechen = (
                [dict(r) for r in con.execute("SELECT * FROM teilflaeche ORDER BY id;").fetchall()]
                if "teilflaeche" in tables
                else None
            )
            vorlagen_verworfen = 0  # Filter-Vorlagen ohne gültige Regeln (Core #5)
            presets = (
                [dict(r) for r in con.execute("SELECT * FROM alkis_filter_preset ORDER BY id;").fetchall()]
                if "alkis_filter_preset" in tables
                else []
            )
            hat_dokumente = "dokument" in tables
            def _tabelle(name: str, sql: str) -> list[dict]:
                return [dict(r) for r in con.execute(sql).fetchall()] if hat_dokumente and name in tables else []

            dok_arten = _tabelle("dokument_art", "SELECT * FROM dokument_art;")
            ersteller = _tabelle("ersteller", "SELECT * FROM ersteller ORDER BY id;")
            einstellungen = _tabelle("einstellung", "SELECT * FROM einstellung;")
            # Dokumente ohne Inhalt; Inhalte werden beim Einspielen einzeln gelesen
            # (Versionsspalten erst ab Schema 1.4.0 / Issue #22)
            dok_spalten = {r["name"] for r in con.execute("PRAGMA table_info(dokument);")} if hat_dokumente else set()
            versions_spalten = (
                "version, ist_aktiv" if {"version", "ist_aktiv"} <= dok_spalten else "NULL AS version, 1 AS ist_aktiv"
            )
            # Dokumentdatum und Bemerkung erst ab Schema 1.5.0 / Issue #69
            angaben_spalten = (
                "dokument_datum, bemerkung" if {"dokument_datum", "bemerkung"} <= dok_spalten
                else "NULL AS dokument_datum, NULL AS bemerkung"
            )
            dok_meta = (
                [dict(r) for r in con.execute(
                    f"""
                    SELECT id, vertrag_id, dokument_art_code, titel, dateiname, mime_type,
                           blatt_nr, blatt_anzahl, ersteller, metadaten, erstellt_am, {versions_spalten},
                           {angaben_spalten}
                    FROM dokument ORDER BY vertrag_id, dokument_art_code, version, id;
                    """
                ).fetchall()]
                if hat_dokumente
                else []
            )
        finally:
            con.close()

        stammdaten = StammdatenService(self.db)
        stammdaten.ensure_schema()
        ensure_zusammenfuehrung_schema(self.db)  # Historien-Ereignisart VERTRAG_ZUSAMMENFUEHRUNG (Issue #27)
        PachtflaecheStatusService(self.db).ensure_schema()  # beendet_am, Revisions-Log (Issue #75)
        AufgabenService(self.db).ensure_schema()  # Aufgaben (Issue #177), übernimmt die Erinnerungen
        GliederungService(self.db).ensure_schema()  # Flurstücksgliederung (Issue #90)
        ablage, ablage_basis = stammdaten.dokument_ablage()
        geschrieben: list[Path] = []
        alte_dateien: list[str] = []
        blob_con = gpkg_lesend_oeffnen(file_path) if dok_meta else None
        geleert: set[str] = set()  # beim Ersetzen geleerte Tabellen (auch per CASCADE) – Sequenzen am Ende nachführen

        try:
            with self.db.get_cursor(commit=True) as cur:
                # Vorgänge: beim Wiederherstellen kommen sie aus der Sicherung (keine Erfassung während des
                # Einspielens); beim Zusammenführen wird alles mit der Quelle „GeoPackage-Import“ erfasst
                cur.execute("SELECT set_config(%s, %s, true);",
                            ("pacht.vorgang", "aus") if replace_existing else ("pacht.quelle", "GeoPackage-Import"))
                # Nutzungsarten-Katalog ergänzen
                for n in nutzungsarten:
                    cur.execute(
                        """
                        INSERT INTO pacht.nutzungsart_katalog (code, bezeichnung, alkis_veg_merkmal, standard_preis_ha, beschreibung)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (code) DO UPDATE
                        SET bezeichnung = EXCLUDED.bezeichnung,
                            standard_preis_ha = EXCLUDED.standard_preis_ha;
                        """,
                        (
                            n["code"],
                            n["bezeichnung"],
                            n["alkis_veg_merkmal"],
                            n["standard_preis_ha"],
                            n["beschreibung"],
                        ),
                    )

                if replace_existing:
                    # MODUS 1: Vollständiger 1:1 Restore / Systemtransfer
                    # (Dokumente werden per CASCADE mitgeleert; ihre Dateien nach dem Commit entfernt)
                    cur.execute("SELECT dateipfad FROM pacht.dokument WHERE dateipfad IS NOT NULL;")
                    alte_dateien.extend(r["dateipfad"] for r in cur.fetchall())
                    if hat_dokumente:
                        geleert |= self._leeren(cur, ["ersteller"])
                    # Gliederung kommt aus der Sicherung bzw. wird am Ende aufgebaut, nicht je Fläche (Issue #90)
                    cur.execute("SELECT set_config('pacht.gliederung', 'aus', true);")
                    geleert |= self._leeren(cur, ["fortfuehrung_historie", "pacht_flurstueck_ref", "pacht_flaeche",
                                                  "vertrag", "partei"])

                    for p in parteien:
                        cur.execute(
                            """
                            INSERT INTO pacht.partei (
                                id, partei_nr, rolle, anrede, nachname_oder_firma, vorname,
                                betriebsnummer_lw, strasse_hausnr, plz, ort, telefon, email,
                                iban, sepa_mandat_ref, kassenzeichen_hkr, aktiv, bemerkung,
                                erstellt_am, aktualisiert_am
                            ) VALUES (
                                %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s,
                                COALESCE(%s::timestamptz, NOW()), COALESCE(%s::timestamptz, NOW())
                            );
                            """,
                            (
                                int(p["id"]),
                                p["partei_nr"],
                                p["rolle"],
                                p["anrede"],
                                p["nachname_oder_firma"],
                                p["vorname"],
                                p["betriebsnummer_lw"],
                                p["strasse_hausnr"],
                                p["plz"],
                                p["ort"],
                                p["telefon"],
                                p["email"],
                                p["iban"],
                                p["sepa_mandat_ref"],
                                p["kassenzeichen_hkr"],
                                bool(p["aktiv"]),
                                p["bemerkung"],
                                p.get("erstellt_am"),
                                p.get("aktualisiert_am"),
                            ),
                        )

                    for v in vertraege:
                        vertragsart_sicherstellen(cur, v["vertragsart"])
                        cur.execute(
                            """
                            INSERT INTO pacht.vertrag (
                                id, vertragsnummer, version, vorgänger_vertrag_id, paechter_id,
                                vertragsart, status, pachtbeginn, pachtende, kuendigungsfrist_monate,
                                auto_verlaengerung_jahre, zahlungsweise, faelligkeitstag,
                                pachtzins_pauschal_eur, aktenzeichen, besondere_vereinbarungen,
                                erstellt_am, aktualisiert_am
                            ) VALUES (
                                %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s,
                                %s, %s, %s,
                                %s, %s, %s,
                                COALESCE(%s::timestamptz, NOW()), COALESCE(%s::timestamptz, NOW())
                            );
                            """,
                            (
                                int(v["id"]),
                                v["vertragsnummer"],
                                int(v["version"]),
                                v["vorgaenger_vertrag_id"],
                                int(v["paechter_id"]),
                                v["vertragsart"],
                                v["status"],
                                v["pachtbeginn"],
                                v["pachtende"],
                                int(v["kuendigungsfrist_monate"]),
                                int(v["auto_verlaengerung_jahre"]),
                                v["zahlungsweise"],
                                v["faelligkeitstag"],
                                v["pachtzins_pauschal_eur"],
                                v["aktenzeichen"],
                                v["besondere_vereinbarungen"],
                                v.get("erstellt_am"),
                                v.get("aktualisiert_am"),
                            ),
                        )

                    for f in flaechen:
                        cur.execute(
                            """
                            INSERT INTO pacht.pacht_flaeche (
                                id, vertrag_id, los_bezeichnung, nutzungsart_code, ist_teilflaeche,
                                berechnungsmodus, preis_pro_einheit_eur, flaeche_gis_m2, flaeche_vertrag_m2,
                                pachtzins_berechnet_eur, bewirtschafter_partei_id, auflagen, auto_alkis_clip,
                                aktiv, beendet_am, geom, erstellt_am
                            ) VALUES (
                                %s, %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s, %s, ST_Multi(ST_GeomFromText(%s, 25832)), COALESCE(%s::timestamptz, NOW())
                            );
                            """,
                            (
                                int(f["id"]),
                                int(f["vertrag_id"]),
                                f["los_bezeichnung"],
                                f["nutzungsart_code"],
                                bool(f["ist_teilflaeche"]),
                                f["berechnungsmodus"],
                                f["preis_pro_einheit_eur"],
                                f["flaeche_gis_m2"],
                                f["flaeche_vertrag_m2"],
                                f["pachtzins_berechnet_eur"],
                                f["bewirtschafter_partei_id"],
                                f["auflagen"],
                                bool(f["auto_alkis_clip"]),
                                bool(f["aktiv"]),
                                f.get("beendet_am"),
                                f["geom_wkt"],
                                f.get("erstellt_am"),
                            ),
                        )
                        # Sicherstellen, dass die aus dem Backup stammenden Werte für pachtzins_berechnet_eur
                        # und ist_teilflaeche exakt erhalten bleiben
                        cur.execute(
                            """
                            UPDATE pacht.pacht_flaeche
                            SET pachtzins_berechnet_eur = %s,
                                flaeche_vertrag_m2 = %s,
                                ist_teilflaeche = %s
                            WHERE id = %s;
                            """,
                            (
                                f["pachtzins_berechnet_eur"],
                                f["flaeche_vertrag_m2"],
                                bool(f["ist_teilflaeche"]),
                                int(f["id"]),
                            ),
                        )

                    if refs:
                        cur.execute("DELETE FROM pacht.pacht_flurstueck_ref;")
                        for r in refs:
                            cur.execute(
                                """
                                INSERT INTO pacht.pacht_flurstueck_ref (
                                    id, pacht_flaeche_id, alkis_gml_id, flurstueckskennzeichen,
                                    gemarkungsnummer, flurnummer, zaehler, nenner, alkis_beginnt,
                                    flaeche_alkis_amtlich_m2, flaeche_alkis_gis_m2, flaeche_schnitt_gis_m2,
                                    anteil_prozent, ist_teilflaeche_von_fs, status_zuordnung,
                                    gueltig_von, gueltig_bis, vorgaenger_ref_id,
                                    schnitt_geom, flurstueck_geom_snapshot
                                ) VALUES (
                                    %s, %s, %s, %s,
                                    %s, %s, %s, %s, %s,
                                    %s, %s, %s,
                                    %s, %s, %s,
                                    %s, %s, %s,
                                    ST_Multi(ST_GeomFromText(%s, 25832)),
                                    ST_Multi(ST_GeomFromText(%s, 25832))
                                );
                                """,
                                (
                                    int(r["id"]),
                                    int(r["pacht_flaeche_id"]),
                                    r["alkis_gml_id"],
                                    r["flurstueckskennzeichen"],
                                    r["gemarkungsnummer"],
                                    r["flurnummer"],
                                    int(r["zaehler"]),
                                    r["nenner"],
                                    r["alkis_beginnt"],
                                    r["flaeche_alkis_amtlich_m2"],
                                    r["flaeche_alkis_gis_m2"],
                                    r["flaeche_schnitt_gis_m2"],
                                    r["anteil_prozent"],
                                    bool(r["ist_teilflaeche_von_fs"]),
                                    r["status_zuordnung"],
                                    r["gueltig_von"],
                                    r["gueltig_bis"],
                                    r["vorgaenger_ref_id"],
                                    r["schnitt_wkt"],
                                    r["snapshot_wkt"],
                                ),
                            )

                    for h in historie:
                        cur.execute(
                            """
                            INSERT INTO pacht.fortfuehrung_historie (
                                id, vertrag_id, pacht_flaeche_id, ereignis_typ,
                                alt_flurstuecke_text, neu_flurstuecke_text, differenz_flaeche_m2,
                                bearbeiter, bemerkung, los_bezeichnung, ausgefuehrt_am
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s::timestamptz, NOW()));
                            """,
                            (
                                int(h["id"]),
                                int(h["vertrag_id"]),
                                int(h["pacht_flaeche_id"]) if h["pacht_flaeche_id"] is not None else None,
                                h["ereignis_typ"],
                                h["alt_flurstuecke_text"],
                                h["neu_flurstuecke_text"],
                                h["differenz_flaeche_m2"],
                                h["bearbeiter"],
                                h["bemerkung"],
                                h.get("los_bezeichnung"),
                                h.get("ausgefuehrt_am"),
                            ),
                        )

                else:
                    # MODUS 2: Merge / Upsert anhand partei_nr und vertragsnummer
                    partei_id_map: dict[int, int] = {}
                    pf_id_map: dict[int, int] = {}
                    for p in parteien:
                        cur.execute(
                            """
                            INSERT INTO pacht.partei (
                                partei_nr, rolle, anrede, nachname_oder_firma, vorname,
                                betriebsnummer_lw, strasse_hausnr, plz, ort, telefon, email,
                                iban, sepa_mandat_ref, kassenzeichen_hkr, aktiv, bemerkung
                            ) VALUES (
                                %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s
                            )
                            ON CONFLICT (partei_nr) DO UPDATE
                            SET nachname_oder_firma = EXCLUDED.nachname_oder_firma,
                                vorname = EXCLUDED.vorname,
                                kassenzeichen_hkr = EXCLUDED.kassenzeichen_hkr,
                                aktualisiert_am = NOW()
                            RETURNING id;
                            """,
                            (
                                p["partei_nr"],
                                p["rolle"],
                                p["anrede"],
                                p["nachname_oder_firma"],
                                p["vorname"],
                                p["betriebsnummer_lw"],
                                p["strasse_hausnr"],
                                p["plz"],
                                p["ort"],
                                p["telefon"],
                                p["email"],
                                p["iban"],
                                p["sepa_mandat_ref"],
                                p["kassenzeichen_hkr"],
                                bool(p["aktiv"]),
                                p["bemerkung"],
                            ),
                        )
                        partei_id_map[int(p["id"])] = int(cur.fetchone()["id"])

                    vertrag_id_map: dict[int, int] = {}
                    for v in vertraege:
                        new_paechter_id = partei_id_map.get(int(v["paechter_id"]), int(v["paechter_id"]))
                        vertragsart_sicherstellen(cur, v["vertragsart"])
                        cur.execute(
                            """
                            INSERT INTO pacht.vertrag (
                                vertragsnummer, version, paechter_id, vertragsart, status,
                                pachtbeginn, pachtende, kuendigungsfrist_monate, auto_verlaengerung_jahre,
                                zahlungsweise, faelligkeitstag, pachtzins_pauschal_eur, aktenzeichen,
                                besondere_vereinbarungen
                            ) VALUES (
                                %s, %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s
                            )
                            ON CONFLICT (vertragsnummer) DO UPDATE
                            SET paechter_id = EXCLUDED.paechter_id,
                                status = EXCLUDED.status,
                                pachtbeginn = EXCLUDED.pachtbeginn,
                                pachtende = EXCLUDED.pachtende,
                                pachtzins_pauschal_eur = EXCLUDED.pachtzins_pauschal_eur,
                                aktenzeichen = EXCLUDED.aktenzeichen,
                                besondere_vereinbarungen = EXCLUDED.besondere_vereinbarungen,
                                aktualisiert_am = NOW()
                            RETURNING id;
                            """,
                            (
                                v["vertragsnummer"],
                                int(v["version"]),
                                new_paechter_id,
                                v["vertragsart"],
                                v["status"],
                                v["pachtbeginn"],
                                v["pachtende"],
                                int(v["kuendigungsfrist_monate"]),
                                int(v["auto_verlaengerung_jahre"]),
                                v["zahlungsweise"],
                                v["faelligkeitstag"],
                                v["pachtzins_pauschal_eur"],
                                v["aktenzeichen"],
                                v["besondere_vereinbarungen"],
                            ),
                        )
                        new_vid = int(cur.fetchone()["id"])
                        vertrag_id_map[int(v["id"])] = new_vid
                        # Flächen werden durch die Sicherung ersetzt – kein fachliches Löschen (Protokoll aus, Issue #75)
                        cur.execute("SELECT set_config('pacht.protokoll', 'aus', true);")
                        cur.execute("DELETE FROM pacht.pacht_flaeche WHERE vertrag_id = %s;", (new_vid,))

                    for f in flaechen:
                        new_vid = vertrag_id_map.get(int(f["vertrag_id"]))
                        if not new_vid:
                            continue
                        cur.execute(
                            """
                            INSERT INTO pacht.pacht_flaeche (
                                vertrag_id, los_bezeichnung, nutzungsart_code, ist_teilflaeche,
                                berechnungsmodus, preis_pro_einheit_eur, flaeche_gis_m2, flaeche_vertrag_m2,
                                pachtzins_berechnet_eur, auflagen, auto_alkis_clip, aktiv, beendet_am, geom
                            ) VALUES (
                                %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, ST_Multi(ST_GeomFromText(%s, 25832))
                            ) RETURNING id;
                            """,
                            (
                                new_vid,
                                f["los_bezeichnung"],
                                f["nutzungsart_code"],
                                bool(f["ist_teilflaeche"]),
                                f["berechnungsmodus"],
                                f["preis_pro_einheit_eur"],
                                f["flaeche_gis_m2"],
                                f["flaeche_vertrag_m2"],
                                f["pachtzins_berechnet_eur"],
                                f["auflagen"],
                                bool(f["auto_alkis_clip"]),
                                bool(f["aktiv"]),
                                f.get("beendet_am"),
                                f["geom_wkt"],
                            ),
                        )
                        pf_new_id = int(cur.fetchone()["id"])
                        pf_id_map[int(f["id"])] = pf_new_id
                        cur.execute(
                            """
                            UPDATE pacht.pacht_flaeche
                            SET pachtzins_berechnet_eur = %s,
                                flaeche_vertrag_m2 = %s,
                                ist_teilflaeche = %s
                            WHERE id = %s;
                            """,
                            (
                                f["pachtzins_berechnet_eur"],
                                f["flaeche_vertrag_m2"],
                                bool(f["ist_teilflaeche"]),
                                pf_new_id,
                            ),
                        )

                if replace_existing:
                    self._import_teilflaechen(cur, teilflaechen)

                # Aufgaben (Issue #177; aus älteren Sicherungen die Erinnerungen): Restore mit Original-IDs, Merge
                # über Vertragsnummer, Pächter-Nr. und Pachtlose ohne Doppelungen
                self._import_aufgaben(
                    cur, aufgaben, aufgabe_objekte, aufgabe_notizen,
                    None if replace_existing else {"vertrag": vertrag_id_map, "partei": partei_id_map,
                                                   "pacht_flaeche": pf_id_map})

                # Stichtagswerte der Statistik (Issue #202): nur beim Wiederherstellen – die Werte gehören zum
                # Bestand der Sicherung; beim Zusammenführen bleibt der Verlauf der Zieldatenbank
                if replace_existing and stichtage is not None:
                    cur.execute("SELECT to_regclass('pacht.statistik_stichtag') IS NOT NULL AS da;")
                    if cur.fetchone()["da"]:
                        cur.execute("DELETE FROM pacht.statistik_stichtag;")
                        for z in stichtage:
                            cur.execute(
                                "INSERT INTO pacht.statistik_stichtag (stichtag, kennzahl, wert, erstellt_am, erstellt_von) "
                                "VALUES (%s, %s, %s, COALESCE(%s::timestamptz, NOW()), %s);",
                                (z["stichtag"], z["kennzahl"], z["wert"], z.get("erstellt_am"), z.get("erstellt_von")))

                # Eigene Auswertungen (Issue #202): Wiederherstellen ersetzt sie, Zusammenführen ergänzt fehlende Titel –
                # aber nur Baukasten-Auswertungen: frei geschriebenes SQL aus einer fremden Datei wird nicht übernommen
                # (Core #6)
                cur.execute("SELECT to_regclass('pacht.statistik_auswertung') IS NOT NULL AS da;")
                if cur.fetchone()["da"] and ("statistik_auswertung" in tables or not replace_existing):
                    if replace_existing:
                        geleert |= self._leeren(cur, ["statistik_auswertung"])
                    for z in eigene_auswertungen:
                        if not replace_existing and z.get("art") == "SQL":
                            continue
                        spalten = STATISTIK_AUSWERTUNG_SPALTEN[0 if replace_existing else 1:]
                        cur.execute(
                            f"INSERT INTO pacht.statistik_auswertung ({', '.join(spalten)}) "
                            f"SELECT {', '.join('%s::jsonb' if k == 'definition' else '%s' for k in spalten)} "
                            "WHERE NOT EXISTS (SELECT 1 FROM pacht.statistik_auswertung WHERE LOWER(titel) = LOWER(%s));",
                            tuple(z.get(k) for k in spalten) + (z["titel"],))
                    cur.execute("SELECT setval(pg_get_serial_sequence('pacht.statistik_auswertung', 'id'), "
                                "COALESCE((SELECT MAX(id) FROM pacht.statistik_auswertung), 0) + 1, false);")

                # Herkunft kopierter Verträge: Verträge über die neuen IDs zuordnen
                cur.execute("SELECT to_regclass('pacht.vertrag_kopie') IS NOT NULL AS da;")
                if cur.fetchone()["da"]:
                    for z in kopien:
                        vid = int(z["vertrag_id"]) if replace_existing else vertrag_id_map.get(int(z["vertrag_id"]))
                        if not vid:
                            continue
                        uid = z.get("ursprung_id")
                        uid = (int(uid) if replace_existing else vertrag_id_map.get(int(uid))) if uid else None
                        cur.execute(
                            f"INSERT INTO pacht.vertrag_kopie ({', '.join(VERTRAG_KOPIE_SPALTEN)}) VALUES "
                            f"({', '.join(['%s'] * len(VERTRAG_KOPIE_SPALTEN))}) ON CONFLICT (vertrag_id) DO NOTHING;",
                            tuple(vid if k == "vertrag_id" else uid if k == "ursprung_id"
                                  else bool(z[k]) if k == "pruefen" else z.get(k) for k in VERTRAG_KOPIE_SPALTEN))

                # Löschprotokoll: Wiederherstellen ersetzt es, Zusammenführen ergänzt fehlende Einträge
                cur.execute("SELECT to_regclass('pacht.vertrag_loeschung') IS NOT NULL AS da;")
                if cur.fetchone()["da"] and loeschungen is not None:
                    if replace_existing:
                        geleert |= self._leeren(cur, ["vertrag_loeschung"])
                    spalten = VERTRAG_LOESCHUNG_SPALTEN[1:]
                    for z in loeschungen:
                        cur.execute(
                            f"INSERT INTO pacht.vertrag_loeschung ({', '.join(spalten)}) "
                            f"SELECT {', '.join('%s::jsonb' if k == 'daten' else '%s' for k in spalten)} "
                            "WHERE NOT EXISTS (SELECT 1 FROM pacht.vertrag_loeschung WHERE vertragsnummer = %s "
                            "AND geloescht_am = %s::timestamptz);",
                            tuple(z.get(k) for k in spalten) + (z["vertragsnummer"], z["geloescht_am"]))

                # Prüflisten der Dokumentprüfung: nur beim Wiederherstellen – sie verweisen auf Aufgaben und Dokumente
                # mit den IDs der Sicherung; beim Zusammenführen passen diese nicht
                if replace_existing and prueflisten:
                    cur.execute("SELECT to_regclass('pacht.aufgabe_pruefliste') IS NOT NULL AS da;")
                    if cur.fetchone()["da"]:
                        for z in prueflisten:
                            cur.execute(
                                f"INSERT INTO pacht.aufgabe_pruefliste ({', '.join(AUFGABE_PRUEFLISTE_SPALTEN)}) "
                                "SELECT %s, %s, %s::jsonb, COALESCE(%s::timestamptz, NOW()), %s "
                                "WHERE EXISTS (SELECT 1 FROM pacht.aufgabe WHERE id = %s) "
                                "ON CONFLICT (aufgabe_id) DO UPDATE SET daten = EXCLUDED.daten;",
                                (int(z["aufgabe_id"]), z.get("art") or "DOKUMENTPRUEFUNG",
                                 z["daten"] if isinstance(z["daten"], str) else json.dumps(z["daten"], ensure_ascii=False),
                                 z.get("gespeichert_am"), z.get("gespeichert_von"), int(z["aufgabe_id"])))

                # „keine Doublette“: nur beim Wiederherstellen (Pächter-IDs der Sicherung)
                if replace_existing and keine_doubletten:
                    cur.execute("SELECT to_regclass('pacht.partei_keine_doublette') IS NOT NULL AS da;")
                    if cur.fetchone()["da"]:
                        for z in keine_doubletten:
                            cur.execute("INSERT INTO pacht.partei_keine_doublette (partei_a, partei_b, erstellt_am, "
                                        "erstellt_von) SELECT %s, %s, COALESCE(%s::timestamptz, NOW()), %s "
                                        "WHERE EXISTS (SELECT 1 FROM pacht.partei WHERE id = %s) "
                                        "AND EXISTS (SELECT 1 FROM pacht.partei WHERE id = %s) ON CONFLICT DO NOTHING;",
                                        (z["partei_a"], z["partei_b"], z.get("erstellt_am"), z.get("erstellt_von"),
                                         z["partei_a"], z["partei_b"]))

                # Vorgänge der Sicherung (nur Wiederherstellen; ohne Vorgänge in der Sicherung bleiben die vorhandenen)
                if replace_existing and vorgaenge is not None:
                    cur.execute("SELECT to_regclass('pacht.vorgang_aktion') IS NOT NULL AS da;")
                    if cur.fetchone()["da"]:
                        self._import_vorgaenge(cur, vorgaenge, vorgang_aktionen)

                # Dokumente & Stammdaten (Issue #19)
                if hat_dokumente:
                    id_map = None if replace_existing else vertrag_id_map
                    self._import_dokumente(
                        cur, blob_con, dok_arten, ersteller, einstellungen, dok_meta, id_map,
                        ablage, ablage_basis, geschrieben, alte_dateien,
                    )

                # Filter-Presets übernehmen: SQL nur aus den Regeln, nie aus der Datei (Core #5); Vorlagen mit
                # unbekannten Merkmalen oder ohne Regeln (freies SQL) werden übergangen
                vorlagen_verworfen = 0
                for pr in presets:
                    try:
                        rules_parsed = json.loads(pr["rules_json"]) if isinstance(pr["rules_json"], str) else pr["rules_json"]
                        sql_aus_regeln = vorlage_sql(rules_parsed, pr["combine_mode"])
                    except (TypeError, ValueError):
                        sql_aus_regeln = ""
                    if not sql_aus_regeln:
                        vorlagen_verworfen += 1
                        continue
                    cur.execute(
                        """
                        INSERT INTO pacht.alkis_filter_preset (
                            name, beschreibung, combine_mode, rules_json, sql_subset, ist_aktiv
                        ) VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (name) DO UPDATE
                        SET beschreibung = EXCLUDED.beschreibung,
                            combine_mode = EXCLUDED.combine_mode,
                            rules_json = EXCLUDED.rules_json,
                            sql_subset = EXCLUDED.sql_subset;
                        """,
                        (
                            pr["name"],
                            pr.get("beschreibung") or "",
                            pr["combine_mode"],
                            Json(rules_parsed),
                            sql_aus_regeln,
                            bool(pr["ist_aktiv"]),
                        ),
                    )

                # WICHTIG (AC 3): Alle SERIAL-Sequenzen im Schema 'pacht' auf MAX(id) synchronisieren,
                # damit der Sachbearbeiter auf dem Zielsystem sofort neue Verträge & Flächen anlegen kann!
                for tbl in ("partei", "vertrag", "pacht_flaeche", "pacht_flurstueck_ref", "fortfuehrung_historie",
                            "dokument", "ersteller", "erinnerung", "teilflaeche", "aufgabe", "aufgabe_objekt",
                            "aufgabe_notiz"):
                    cur.execute(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence('pacht.{tbl}', 'id'),
                            COALESCE((SELECT MAX(id) FROM pacht.{tbl}), 0) + 1,
                            false
                        );
                        """
                    )
                # geleerte Tabellen ohne eigene Nachführung (z. B. per CASCADE: Kopie-Herkunft, Prüflisten, Texte der
                # Dokumente): wie RESTART IDENTITY, aber auf den höchsten eingespielten Wert
                sequenzen_nachfuehren(cur, geleert)
        except Exception as exc:
            for pfad in geschrieben:
                pfad.unlink(missing_ok=True)
            if replace_existing and ist_rechtefehler(exc):
                raise RuntimeError(
                    "Das vollständige Wiederherstellen leert die Fachdaten-Tabellen und ist dem Eigentümer der "
                    "Datenbank vorbehalten. Bitte mit dem Administrationskonto anmelden oder Modus 2 (Bestand zusammenführen) wählen."
                ) from exc
            raise
        finally:
            if blob_con:
                blob_con.close()
        # erst nach erfolgreichem Commit: Dateien ersetzter/gelöschter Dokumente entfernen
        neue = {str(pfad) for pfad in geschrieben}
        for alt in alte_dateien:
            if alt not in neue:
                stammdaten.datei_entfernen(alt)

        return {
            "parteien": len(parteien),
            "vertraege": len(vertraege),
            "pacht_flaechen": len(flaechen),
            "flurstueck_refs": len(refs),
            "filter_presets": len(presets) - vorlagen_verworfen,
            "filter_presets_verworfen": vorlagen_verworfen,
            "dokumente": len(dok_meta),
        }

    @staticmethod
    def _import_teilflaechen(cur, teilflaechen: list[dict] | None) -> None:
        """
        Restore (Issue #90): Gliederung 1:1 mit Original-IDs übernehmen. Ältere Sicherungen ohne Gliederung:
        aus den Pachtlosen aufbauen. Beim Zusammenführen gleicht der Trigger die Flurstücke selbst ab.
        """
        if teilflaechen is None:
            cur.execute("SELECT pacht.fn_gliederung_uebernehmen();")
            return
        for t in teilflaechen:
            cur.execute(
                """
                INSERT INTO pacht.teilflaeche (id, alkis_gml_id, bezeichnung, bemerkung, pacht_flaeche_id, aktiv,
                                               erstellt_am, geom)
                VALUES (%s, %s, %s, %s, %s, %s, COALESCE(%s::timestamptz, NOW()), ST_Multi(ST_GeomFromText(%s, 25832)));
                """,
                (int(t["id"]), t["alkis_gml_id"], t["bezeichnung"], t["bemerkung"], t["pacht_flaeche_id"],
                 bool(t["aktiv"]), t.get("erstellt_am"), t["geom_wkt"]),
            )
        for t in teilflaechen:
            if t["eltern_id"] is not None:
                cur.execute("UPDATE pacht.teilflaeche SET eltern_id = %s WHERE id = %s;", (t["eltern_id"], t["id"]))

    @staticmethod
    def _leeren(cur, tabellen: list[str]) -> set[str]:
        """Siehe core.db.tabellen_leeren (#367)."""
        return tabellen_leeren(cur, tabellen)

    @staticmethod
    def _import_vorgaenge(cur, vorgaenge: list[dict], aktionen: list[dict]) -> None:
        """Vorgänge 1:1 aus der Sicherung (Pflegemodus: die Tabellen sind sonst nur fortschreibbar)."""
        cur.execute("SELECT set_config('pacht.vorgang_pflege', 'an', true);")
        cur.execute("DELETE FROM pacht.vorgang_aktion;")
        cur.execute("DELETE FROM pacht.vorgang;")
        for z in vorgaenge:
            cur.execute(f"INSERT INTO pacht.vorgang ({', '.join(VORGANG_SPALTEN)}) VALUES "
                        f"({', '.join(['%s'] * len(VORGANG_SPALTEN))});", tuple(z.get(k) for k in VORGANG_SPALTEN))
        for z in aktionen:
            werte = dict(z)
            if werte.get("details") is not None and not isinstance(werte["details"], str):
                werte["details"] = json.dumps(werte["details"], ensure_ascii=False, default=str)
            spalten = [k for k in VORGANG_AKTION_SPALTEN if k in werte]  # ältere Sicherungen ohne Prüfsummen
            cur.execute(f"INSERT INTO pacht.vorgang_aktion ({', '.join(spalten)}) VALUES "
                        f"({', '.join('%s::jsonb' if k == 'details' else '%s' for k in spalten)});",
                        tuple(werte.get(k) for k in spalten))
        for tabelle in ("vorgang", "vorgang_aktion"):
            cur.execute(f"SELECT setval(pg_get_serial_sequence('pacht.{tabelle}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM pacht.{tabelle}), 0) + 1, false);")
        cur.execute("SELECT set_config('pacht.vorgang_pflege', '', true);")
        cur.execute("SELECT pacht.fn_vorgang_versiegeln();")  # Einträge ohne Prüfsumme (ältere Sicherung)

    @staticmethod
    def _import_aufgaben(cur, aufgaben: list[dict], objekte: list[dict], notizen: list[dict],
                         maps: dict[str, dict[int, int]] | None) -> None:
        """
        Restore (`maps` None): alle Aufgaben mit Original-IDs. Merge: Aufgaben am Vertrag nur, wenn der Vertrag
        übernommen wurde; gleiche Aufgabe (Titel, Vertrag, Fälligkeit, erstellt am, Abschluss) nicht doppelt;
        Bezugsobjekte, deren Vertrag/Pächter/Pachtlos nicht übernommen wurde, entfallen.
        """
        restore = maps is None
        id_map: dict[int, int] = {}
        spalten = [k for k in AUFGABE_SPALTEN["aufgabe"] if k not in ("id", "vorgaenger_id")]
        for a in aufgaben:
            werte = dict(a)
            if werte.get("abfrage") is not None and not isinstance(werte["abfrage"], str):
                werte["abfrage"] = json.dumps(werte["abfrage"], ensure_ascii=False)
            if werte.get("vertrag_id") is not None and not restore:
                werte["vertrag_id"] = maps["vertrag"].get(int(werte["vertrag_id"]))
                if not werte["vertrag_id"]:
                    continue
            if not restore:
                werte["erinnerung_id"] = None  # Kennung der Quelldatenbank
                cur.execute(
                    """
                    SELECT id FROM pacht.aufgabe
                    WHERE titel = %s AND vertrag_id IS NOT DISTINCT FROM %s AND bezug = %s
                      AND faellig_am IS NOT DISTINCT FROM %s::date AND versatz_monate = %s
                      AND erledigt_am IS NOT DISTINCT FROM %s::timestamptz
                      AND erstellt_am IS NOT DISTINCT FROM COALESCE(%s::timestamptz, erstellt_am);
                    """,
                    (werte["titel"], werte.get("vertrag_id"), werte.get("bezug") or "FEST", werte.get("faellig_am"),
                     werte.get("versatz_monate") or 0, werte.get("erledigt_am"), werte.get("erstellt_am")),
                )
                vorhanden = cur.fetchone()
                if vorhanden:
                    id_map[int(a["id"])] = vorhanden["id"]
                    continue  # bereits vorhanden (z. B. erneutes Zusammenführen derselben Sicherung)
            felder = (["id"] if restore else []) + spalten
            werte.setdefault("erstellt_am", None)
            cur.execute(
                f"INSERT INTO pacht.aufgabe ({', '.join(felder)}) "
                f"VALUES ({', '.join('COALESCE(%s, NOW())' if k == 'erstellt_am' else '%s' for k in felder)}) "
                "RETURNING id;",
                tuple(_pg_wert(k, werte.get(k)) for k in felder),
            )
            neu_id = cur.fetchone()["id"]
            id_map[int(a["id"])] = neu_id
        for a in aufgaben:  # Serien (Wiederholung) verknüpfen
            if a.get("vorgaenger_id") is not None and int(a["id"]) in id_map:
                cur.execute("UPDATE pacht.aufgabe SET vorgaenger_id = %s WHERE id = %s AND vorgaenger_id IS NULL;",
                            (id_map.get(int(a["vorgaenger_id"])), id_map[int(a["id"])]))
        for o in objekte:
            aid = id_map.get(int(o["aufgabe_id"]))
            if not aid:
                continue
            ziel = {}
            for spalte, art in (("vertrag_id", "vertrag"), ("partei_id", "partei"),
                                ("pacht_flaeche_id", "pacht_flaeche")):
                if o.get(spalte) is not None:
                    ziel[spalte] = int(o[spalte]) if restore else maps[art].get(int(o[spalte]))
            spalte, wert = next(iter(ziel.items()), (None, None))
            if not spalte or not wert:
                continue
            cur.execute(
                f"""
                INSERT INTO pacht.aufgabe_objekt (aufgabe_id, {spalte}, bezeichnung, position, erledigt, erledigt_am,
                    erledigt_von, notiz)
                SELECT %s, %s, %s, %s, %s, %s, %s, %s
                WHERE NOT EXISTS (SELECT 1 FROM pacht.aufgabe_objekt WHERE aufgabe_id = %s AND {spalte} = %s);
                """,
                (aid, wert, o.get("bezeichnung") or "", o.get("position") or 0, bool(o.get("erledigt")),
                 o.get("erledigt_am"), o.get("erledigt_von"), o.get("notiz"), aid, wert),
            )
        for n in notizen:
            aid = id_map.get(int(n["aufgabe_id"]))
            if not aid:
                continue
            cur.execute(
                """
                INSERT INTO pacht.aufgabe_notiz (aufgabe_id, text, erstellt_am, erstellt_von)
                SELECT %s, %s, COALESCE(%s::timestamptz, NOW()), %s
                WHERE NOT EXISTS (SELECT 1 FROM pacht.aufgabe_notiz WHERE aufgabe_id = %s AND text = %s
                                  AND erstellt_am IS NOT DISTINCT FROM %s::timestamptz);
                """,
                (aid, n["text"], n.get("erstellt_am"), n.get("erstellt_von"), aid, n["text"], n.get("erstellt_am")),
            )

    def _import_dokumente(self, cur, blob_con, dok_arten, ersteller, einstellungen, dok_meta, vertrag_id_map,
                          ablage, ablage_basis, geschrieben, alte_dateien) -> None:
        """
        Spielt Dokumentarten, Ersteller, Einstellungen und Dokumente ein.
        - vertrag_id_map None (Restore): Original-IDs; Ersteller werden 1:1 übernommen.
        - vertrag_id_map gesetzt (Merge): Dokumente einer ersetzenden Art am Zielvertrag werden
          ersetzt; Versionen versionierter Arten (Issue #22) werden angehängt – eine in der Quelle
          aktive Version wird auch im Ziel aktiv; Dokumente einzelner Arten (sonstige Dokumente,
          Issue #69) werden angehängt, sofern nicht schon ein inhaltsgleiches mit gleicher Bezeichnung da ist. Ersteller werden ergänzt, sofern noch nicht
          vorhanden (ohne Standard-Kennzeichen).
        Dokumente werden gemäß der Dokumentablage des Zielsystems gespeichert; die
        Ablage-Einstellungen des Zielsystems bleiben unverändert.
        """
        restore = vertrag_id_map is None
        for a in dok_arten:
            versioniert_a = None if a.get("versioniert") is None else bool(a["versioniert"])
            einzeln_a = None if a.get("einzeln") is None else bool(a["einzeln"])
            cur.execute(
                """
                INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, versioniert, einzeln)
                VALUES (%s, %s, %s, COALESCE(%s, FALSE), COALESCE(%s, FALSE))
                ON CONFLICT (code) DO UPDATE
                SET bezeichnung = EXCLUDED.bezeichnung, beschreibung = EXCLUDED.beschreibung,
                    versioniert = COALESCE(%s, pacht.dokument_art.versioniert),
                    einzeln = COALESCE(%s, pacht.dokument_art.einzeln);
                """,
                (a["code"], a["bezeichnung"], a["beschreibung"], versioniert_a, einzeln_a, versioniert_a, einzeln_a),
            )
        cur.execute("SELECT code FROM pacht.dokument_art WHERE versioniert;")
        versioniert = {r["code"] for r in cur.fetchall()}
        cur.execute("SELECT code FROM pacht.dokument_art WHERE einzeln;")
        einzeln = {r["code"] for r in cur.fetchall()}
        einzel_vorhanden: dict[tuple[int, str], set[tuple[str, str]]] = {}
        for e in ersteller:
            if restore:
                cur.execute(
                    """
                    INSERT INTO pacht.ersteller (id, name, dienststelle, telefon, email, ist_standard, aktiv, erstellt_am,
                                                 anmeldename)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (e["id"], e["name"], e["dienststelle"], e["telefon"], e["email"],
                     bool(e["ist_standard"]), bool(e["aktiv"]), e["erstellt_am"], e.get("anmeldename")),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO pacht.ersteller (name, dienststelle, telefon, email, aktiv, anmeldename)
                    SELECT %s, %s, %s, %s, %s, %s
                    WHERE NOT EXISTS (
                        SELECT 1 FROM pacht.ersteller
                        WHERE name = %s AND COALESCE(dienststelle, '') = COALESCE(%s, '')
                    );
                    """,
                    (e["name"], e["dienststelle"], e["telefon"], e["email"], bool(e["aktiv"]), e.get("anmeldename"),
                     e["name"], e["dienststelle"]),
                )
        for k in einstellungen:
            if k["schluessel"].startswith(self.LOKALE_EINSTELLUNGEN_PREFIX):
                continue
            cur.execute(
                """
                INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s)
                ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();
                """,
                (k["schluessel"], k["wert"]),
            )

        ersetzt: set[tuple[int, str]] = set()
        vorhandene: dict[tuple[int, str], dict[str, int]] = {}
        for d in dok_meta:
            vid = int(d["vertrag_id"]) if restore else vertrag_id_map.get(int(d["vertrag_id"]))
            if not vid:
                continue
            art = d["dokument_art_code"]
            if not restore and art in versioniert:
                cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vid,))
                vertragsnummer = cur.fetchone()["vertragsnummer"]
                inhalt = blob_con.execute("SELECT inhalt FROM dokument WHERE id = ?;", (d["id"],)).fetchone()[0]
                if (vid, art) not in vorhandene:
                    vorhandene[(vid, art)] = self._versions_hashes(cur, vid, art)
                gleich = vorhandene[(vid, art)].get(hashlib.sha256(bytes(inhalt)).hexdigest())
                if gleich:
                    # identische Version existiert bereits (z. B. erneuter Import derselben Sicherung)
                    if d["ist_aktiv"]:
                        DokumentService._aktiviere(cur, vid, art, gleich)
                    continue
                DokumentService.insert_version(
                    cur, vid, vertragsnummer, art, self._dokument_aus_sicherung(d, inhalt, restore),
                    bool(d["ist_aktiv"]), ablage, ablage_basis, geschrieben,
                )
                continue
            if not restore and art in einzeln:
                inhalt = blob_con.execute("SELECT inhalt FROM dokument WHERE id = ?;", (d["id"],)).fetchone()[0]
                if (vid, art) not in einzel_vorhanden:
                    einzel_vorhanden[(vid, art)] = self._einzel_schluessel(cur, vid, art)
                schluessel = (hashlib.sha256(bytes(inhalt)).hexdigest(), d["titel"])
                if schluessel in einzel_vorhanden[(vid, art)]:
                    continue  # identisches Dokument mit gleicher Bezeichnung ist schon da
                einzel_vorhanden[(vid, art)].add(schluessel)
                cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vid,))
                DokumentService.insert_dokument(
                    cur, vid, cur.fetchone()["vertragsnummer"], art, self._dokument_aus_sicherung(d, inhalt, restore),
                    ablage, ablage_basis, geschrieben,
                )
                continue
            if not restore and (vid, art) not in ersetzt:
                cur.execute(
                    "DELETE FROM pacht.dokument WHERE vertrag_id = %s AND dokument_art_code = %s RETURNING dateipfad;",
                    (vid, art),
                )
                alte_dateien.extend(r["dateipfad"] for r in cur.fetchall() if r["dateipfad"])
                ersetzt.add((vid, art))
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vid,))
            vertragsnummer = cur.fetchone()["vertragsnummer"]
            inhalt = blob_con.execute("SELECT inhalt FROM dokument WHERE id = ?;", (d["id"],)).fetchone()[0]
            DokumentService.insert_dokument(
                cur, vid, vertragsnummer, art, self._dokument_aus_sicherung(d, inhalt, restore),
                ablage, ablage_basis, geschrieben,
            )

    @staticmethod
    def _versions_hashes(cur, vertrag_id: int, art: str) -> dict[str, int]:
        """SHA-256 des Inhalts -> Dokument-ID für alle Versionen einer Art am Vertrag."""
        return {h: r["id"] for h, r in PachtGeoPackageTransfer._dokument_hashes(cur, vertrag_id, art)}

    @staticmethod
    def _einzel_schluessel(cur, vertrag_id: int, art: str) -> set[tuple[str, str]]:
        """(SHA-256 des Inhalts, Bezeichnung) aller Dokumente einer einzelnen Art am Vertrag."""
        return {(h, r["titel"]) for h, r in PachtGeoPackageTransfer._dokument_hashes(cur, vertrag_id, art)}

    @staticmethod
    def _dokument_hashes(cur, vertrag_id: int, art: str) -> list[tuple[str, dict]]:
        cur.execute(
            """
            SELECT id, titel, ablage, dateipfad, encode(sha256(inhalt), 'hex') AS hash
            FROM pacht.dokument WHERE vertrag_id = %s AND dokument_art_code = %s;
            """,
            (vertrag_id, art),
        )
        zeilen = cur.fetchall()
        basis = None
        ergebnis = []
        for r in zeilen:
            h = r["hash"]
            if not h and r["dateipfad"]:
                if basis is None:  # Dateien nur unter dem Basisverzeichnis der Ablage lesen (Core #7)
                    cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_ABLAGE_PFAD,))
                    zeile = cur.fetchone()
                    basis = (zeile["wert"] if zeile else "") or ""
                try:
                    h = hashlib.sha256(ablage_pfad_pruefen(r["dateipfad"], basis).read_bytes()).hexdigest()
                except (OSError, ValueError):
                    continue
            if h:
                ergebnis.append((h, dict(r)))
        return ergebnis

    @staticmethod
    def _dokument_aus_sicherung(d: dict[str, Any], inhalt, restore: bool) -> dict[str, Any]:
        return {
            "id": int(d["id"]) if restore else None,
            "titel": d["titel"],
            "dateiname": d["dateiname"],
            "mime_type": d["mime_type"],
            "inhalt": bytes(inhalt),
            "blatt_nr": d["blatt_nr"],
            "blatt_anzahl": d["blatt_anzahl"],
            "ersteller": d["ersteller"],
            "metadaten": json.loads(d["metadaten"]) if d["metadaten"] else {},
            "erstellt_am": d["erstellt_am"],
            "version": d["version"] if restore else None,
            "ist_aktiv": bool(d["ist_aktiv"]),
            "dokument_datum": d.get("dokument_datum"),
            "bemerkung": d.get("bemerkung"),
        }
