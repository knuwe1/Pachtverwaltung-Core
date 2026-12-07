#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universeller ALKIS NAS 7.1 Importer (NorBIT alkisimport / PostNAS kompatibel)
Importiert eine beliebige amtliche ALKIS-Bestandsdatenauszugsdatei (*.xml / *.nas)
in das Schema 'public' der PostgreSQL/PostGIS-Datenbank (EPSG:25832).

Aufruf:
    python3 kern/pachtkern/nas_importer.py /pfad/zur/alkis_nas.xml
    python3 kern/pachtkern/nas_importer.py /pfad/zur/alkis_nas.xml --demo-vertraege
"""

import argparse
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import psycopg2
from psycopg2.extras import execute_values

try:  # im Plugin (QGIS) vorhanden; die Web-Anwendung wandelt GML selbst um (core/gml_geometrie.py, #369)
    from osgeo import ogr
except ImportError:  # pragma: no cover – abhängig von der Umgebung
    ogr = None

try:
    from .db import sequenzen_nachfuehren, tabellen_leeren
    from .dokumente import ablage_dateien, ablage_dateien_entfernen
    from .gml_geometrie import gml_zu_wkb
    from . import sicheres_xml
except ImportError:  # Aufruf als Skript (python3 …/nas_importer.py)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pachtkern.db import sequenzen_nachfuehren, tabellen_leeren
    from pachtkern.dokumente import ablage_dateien, ablage_dateien_entfernen
    from pachtkern.gml_geometrie import gml_zu_wkb
    from pachtkern import sicheres_xml

NAS_NS = "http://www.adv-online.de/namespaces/adv/gid/7.1"
GML_NS = "http://www.opengis.net/gml/3.2"
XLINK_NS = "http://www.w3.org/1999/xlink"

TAG_FLURSTUECK = f"{{{NAS_NS}}}AX_Flurstueck"
TAG_BUCHUNGSBLATT = f"{{{NAS_NS}}}AX_Buchungsblatt"
TAG_BUCHUNGSSTELLE = f"{{{NAS_NS}}}AX_Buchungsstelle"
TAG_PERSON = f"{{{NAS_NS}}}AX_Person"
TAG_NAMENSNUMMER = f"{{{NAS_NS}}}AX_Namensnummer"
TAG_LANDWIRTSCHAFT = f"{{{NAS_NS}}}AX_Landwirtschaft"
TAG_GEMARKUNG = f"{{{NAS_NS}}}AX_Gemarkung"

ATTR_GML_ID = f"{{{GML_NS}}}id"
ATTR_XLINK_HREF = f"{{{XLINK_NS}}}href"


def strip_urn(href: str | None) -> str | None:
    if not href:
        return None
    if "urn:adv:oid:" in href:
        return href.split("urn:adv:oid:")[-1].strip()
    if href.startswith("#"):
        return href[1:].strip()
    return href.strip()


def find_text(elem: ET.Element, path: str, default: str | None = None) -> str | None:
    node = elem.find(path, {"n": NAS_NS, "gml": GML_NS})
    if node is not None and node.text is not None:
        return node.text.strip()
    return default


def extract_multipolygon_wkb(elem: ET.Element) -> bytes | None:
    """Extrahiert <position>/* als linearisiertes MultiPolygon WKB (2D) über GDAL/OGR bzw. ohne GDAL über
    core/gml_geometrie.py (gleiches Ergebnis, siehe tests/test_nas_geometrie.py)."""
    pos = elem.find(f"{{{NAS_NS}}}position")
    if pos is None or len(pos) == 0:
        return None
    geom_elem = pos[0]
    if ogr is None:
        return gml_zu_wkb(geom_elem)
    gml_str = ET.tostring(geom_elem, encoding="unicode")
    geom = ogr.CreateGeometryFromGML(gml_str)
    if geom is None or geom.IsEmpty():
        return None
    # Kreisbögen (gml:Arc) in lineare Stützpunkte überführen & nach MultiPolygon wandeln
    linear_geom = geom.GetLinearGeometry()
    linear_geom.FlattenTo2D()
    multi_geom = ogr.ForceToMultiPolygon(linear_geom)
    if multi_geom is None or multi_geom.IsEmpty():
        return None
    return bytes(multi_geom.ExportToWkb())


BESTAETIGUNG = "LÖSCHEN"


def fachdaten_bestand(cur) -> dict[str, int]:
    """Umfang der Fachdaten, die beim Leeren verloren gingen (für die Schutzabfrage, Issue #47)."""
    def anzahl(tabelle: str, bedingung: str = "TRUE") -> int:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL;", (tabelle,))
        if not cur.fetchone()[0]:
            return 0  # z. B. Dokumenttabellen in sehr alten Datenbanken
        cur.execute(f"SELECT COUNT(*) FROM {tabelle} WHERE {bedingung};")
        return int(cur.fetchone()[0])

    return {
        "vertraege": anzahl("pacht.vertrag"),
        "parteien": anzahl("pacht.partei"),
        "dokumente": anzahl("pacht.dokument"),
        "dateien": anzahl("pacht.dokument", "dateipfad IS NOT NULL"),
    }


def pruefe_loeschung(bestand: dict[str, int], fachdaten_loeschen: bool, bestaetigt: bool = False,
                     interaktiv: bool = False, frage=input) -> None:
    """
    Schutz vor Datenverlust (Issue #47): Das Leeren der Fachdaten ist nur ausdrücklich erlaubt
    und bei vorhandenen Verträgen nur nach Bestätigung (--ja bzw. Eingabe von „LÖSCHEN“).
    Bricht mit SystemExit ab, wenn nicht gelöscht werden darf.
    """
    if not fachdaten_loeschen or not (bestand.get("vertraege") or bestand.get("parteien") or bestand.get("dokumente")):
        return
    meldung = (
        f"ACHTUNG: Der Import löscht alle Fachdaten: {bestand.get('vertraege', 0)} Verträge, "
        f"{bestand.get('parteien', 0)} Pächter/Parteien, alle Pachtflächen und die Historie sowie "
        f"{bestand.get('dokumente', 0)} Dokumente (Lagepläne, Vertragsscans)."
    )
    if bestand.get("dateien"):
        meldung += (f" {bestand['dateien']} Dokumente liegen in der Dateisystem-Ablage – ihre Dateien werden nach "
                    "dem Import aus dem Ablageverzeichnis gelöscht (Core #11).")
    print(meldung)
    if bestaetigt:
        return
    if interaktiv and frage(f"Zum Bestätigen „{BESTAETIGUNG}“ eingeben: ").strip() == BESTAETIGUNG:
        return
    raise SystemExit("Abgebrochen – es wurde nichts verändert. Zum Löschen ohne Rückfrage --ja angeben; "
                     "zum Aktualisieren des Katasters bei bestehenden Verträgen ohne --fachdaten-loeschen aufrufen.")


def nas_lesen(xml_path: Path, fortschritt=None) -> dict:
    """Liest die ALKIS-Objekte einer NAS-Datei (ohne Datenbank). `fortschritt(gelesen, gesamt, text)` in Bytes der
    Datei; Rückgabe False bricht ab. -> Listen je Objektart (Zeilen für alkis_schreiben)."""
    gemarkungen = {}
    observed_gemarkungen = set()
    buchungsblaetter = []
    buchungsstellen = []
    personen = []
    namensnummern = []
    flurstuecke = []
    landwirtschaft = []

    datei = open(xml_path, "rb")  # noqa: SIM115 – für den Fortschritt über die Position in der Datei
    groesse = max(1, Path(xml_path).stat().st_size)
    # Vorfahren verfolgen: gelesene Objekte hängen sonst an ihrem Sammelelement (bei großen Dateien GB Speicher)
    try:
        context = sicheres_xml.iterparse(datei, events=("start", "end"))  # ohne DTD und Entitäten (#29)
    except Exception:
        datei.close()
        raise
    vorfahren: list = []
    objekt_tiefe = None  # Ebene der ALKIS-Objekte, sobald das erste gelesen ist
    zaehler = 0

    target_tags = {
        TAG_FLURSTUECK,
        TAG_BUCHUNGSBLATT,
        TAG_BUCHUNGSSTELLE,
        TAG_PERSON,
        TAG_NAMENSNUMMER,
        TAG_LANDWIRTSCHAFT,
        TAG_GEMARKUNG,
    }

    for ereignis, elem in context:
        if ereignis == "start":
            vorfahren.append(elem)
            continue
        vorfahren.pop()
        tag = elem.tag
        if tag not in target_tags:
            if objekt_tiefe is not None and len(vorfahren) == objekt_tiefe:  # andere Objektart (z. B. Gebäude)
                elem.clear()
                for offen in vorfahren:
                    del offen[:]
            continue
        objekt_tiefe = len(vorfahren)
        zaehler += 1
        for offen in vorfahren:  # bereits gelesene Objekte freigeben (das aktuelle wird unten ausgewertet)
            del offen[:]
        if fortschritt and zaehler % 500 == 0 and fortschritt(datei.tell(), groesse, f"{zaehler} ALKIS-Objekte gelesen …") is False:
            datei.close()
            raise RuntimeError("Das Lesen der NAS-Datei wurde abgebrochen.")

        gml_id = elem.attrib.get(ATTR_GML_ID)
        if not gml_id:
            elem.clear()
            continue

        beginnt = find_text(
            elem,
            "n:lebenszeitintervall/n:AA_Lebenszeitintervall/n:beginnt",
            "2020-01-01T00:00:00Z",
        )
        endet = find_text(
            elem,
            "n:lebenszeitintervall/n:AA_Lebenszeitintervall/n:endet",
            None,
        )

        if tag == TAG_GEMARKUNG:
            land = find_text(elem, "n:schluessel/n:AX_Gemarkung_Schluessel/n:land", "00")
            gem_nr = find_text(elem, "n:schluessel/n:AX_Gemarkung_Schluessel/n:gemarkungsnummer", "0000")
            bez = find_text(elem, "n:bezeichnung", f"Gemarkung {gem_nr}")
            gemarkungen[(land, gem_nr)] = (gml_id, beginnt, endet, land, gem_nr, bez)

        elif tag == TAG_BUCHUNGSBLATT:
            bb_kennz = find_text(elem, "n:buchungsblattkennzeichen", "")
            blattart_str = find_text(elem, "n:blattart", "1000")
            buchungsblaetter.append(
                (gml_id, beginnt, endet, bb_kennz, int(blattart_str) if blattart_str.isdigit() else 1000)
            )

        elif tag == TAG_BUCHUNGSSTELLE:
            bart_str = find_text(elem, "n:buchungsart", "1100")
            lfd_nr = find_text(elem, "n:laufendeNummer", "1")
            ist_best_el = elem.find(f"{{{NAS_NS}}}istBestandteilVon")
            ist_best = strip_urn(ist_best_el.attrib.get(ATTR_XLINK_HREF)) if ist_best_el is not None else None
            buchungsstellen.append(
                (gml_id, beginnt, endet, int(bart_str) if bart_str.isdigit() else 1100, lfd_nr[:10], ist_best)
            )

        elif tag == TAG_PERSON:
            nachname = find_text(elem, "n:nachnameOderFirma", "Unbekannt")
            vorname = find_text(elem, "n:vorname", None)
            personen.append((gml_id, beginnt, endet, nachname[:255], vorname[:255] if vorname else None))

        elif tag == TAG_NAMENSNUMMER:
            ist_best_el = elem.find(f"{{{NAS_NS}}}istBestandteilVon")
            benennt_el = elem.find(f"{{{NAS_NS}}}benennt")
            ist_best = strip_urn(ist_best_el.attrib.get(ATTR_XLINK_HREF)) if ist_best_el is not None else None
            benennt = strip_urn(benennt_el.attrib.get(ATTR_XLINK_HREF)) if benennt_el is not None else None
            lfd_din = find_text(elem, "n:laufendeNummerNachDIN1421", None)
            if ist_best and benennt:
                namensnummern.append(
                    (gml_id, beginnt, endet, ist_best, benennt, lfd_din[:20] if lfd_din else None)
                )

        elif tag == TAG_FLURSTUECK:
            wkb = extract_multipolygon_wkb(elem)
            if wkb:
                land = find_text(elem, "n:gemarkung/n:AX_Gemarkung_Schluessel/n:land", "00")
                gem_nr = find_text(elem, "n:gemarkung/n:AX_Gemarkung_Schluessel/n:gemarkungsnummer", "0000")
                observed_gemarkungen.add((land, gem_nr))
                flur_str = find_text(elem, "n:flurnummer", None)
                zaehler_str = find_text(elem, "n:flurstuecksnummer/n:AX_Flurstuecksnummer/n:zaehler", "0")
                nenner_str = find_text(elem, "n:flurstuecksnummer/n:AX_Flurstuecksnummer/n:nenner", None)
                fsk = find_text(elem, "n:flurstueckskennzeichen", "")
                amtl_str = find_text(elem, "n:amtlicheFlaeche", "0.0")
                entst_str = find_text(elem, "n:zeitpunktDerEntstehung", None)
                ist_geb_el = elem.find(f"{{{NAS_NS}}}istGebucht")
                ist_geb = strip_urn(ist_geb_el.attrib.get(ATTR_XLINK_HREF)) if ist_geb_el is not None else None

                flurnr = int(flur_str) if (flur_str and flur_str.isdigit()) else 0
                zaehler = int(zaehler_str) if zaehler_str.isdigit() else 0
                nenner = int(nenner_str) if (nenner_str and nenner_str.isdigit()) else None
                amtl_fl = float(amtl_str) if amtl_str else 0.0
                entst_date = entst_str[:10] if (entst_str and len(entst_str) >= 10) else None

                flurstuecke.append(
                    (
                        gml_id,
                        beginnt,
                        endet,
                        land,
                        gem_nr,
                        flurnr,
                        zaehler,
                        nenner,
                        fsk,
                        amtl_fl,
                        entst_date,
                        ist_geb,
                        psycopg2.Binary(wkb),
                    )
                )

        elif tag == TAG_LANDWIRTSCHAFT:
            wkb = extract_multipolygon_wkb(elem)
            if wkb:
                veg_str = find_text(elem, "n:vegetationsmerkmal", None)
                veg = int(veg_str) if (veg_str and veg_str.isdigit()) else None
                name = find_text(elem, "n:name", None)
                landwirtschaft.append((gml_id, beginnt, endet, veg, name, psycopg2.Binary(wkb)))

        elem.clear()

    # Fehlende Gemarkungseinträge automatisch aus den beobachteten Flurstücken ergänzen
    for idx, (land, gem_nr) in enumerate(sorted(observed_gemarkungen), start=1):
        if (land, gem_nr) not in gemarkungen:
            gml_id_gem = f"DE_GEM_{land}_{gem_nr}"[:16].ljust(16, "0")
            gemarkungen[(land, gem_nr)] = (
                gml_id_gem,
                "2010-01-01T00:00:00Z",
                None,
                land,
                gem_nr,
                f"Gemarkung {gem_nr}",
            )

    datei.close()
    return {"gemarkungen": gemarkungen, "buchungsblaetter": buchungsblaetter, "buchungsstellen": buchungsstellen,
            "personen": personen, "namensnummern": namensnummern, "flurstuecke": flurstuecke,
            "landwirtschaft": landwirtschaft}


ALKIS_TABELLEN = ("ax_flurstueck_historie", "ax_landwirtschaft", "ax_flurstueck", "ax_namensnummer", "ax_person",
                  "ax_buchungsstelle", "ax_buchungsblatt", "ax_gemarkung")


def alkis_schreiben(cur, daten: dict, fachdaten_loeschen: bool = False) -> None:
    """Ersetzt den ALKIS-Bestand im Schema public durch die gelesenen Objekte (nas_lesen) und berechnet Eigentümer-
    und Nutzungsarten neu. Fachdaten bleiben – außer mit `fachdaten_loeschen` (nur Kommandozeile, Issue #47)."""
    gemarkungen, buchungsblaetter, buchungsstellen = daten["gemarkungen"], daten["buchungsblaetter"], daten["buchungsstellen"]
    personen, namensnummern, flurstuecke = daten["personen"], daten["namensnummern"], daten["flurstuecke"]
    landwirtschaft = daten["landwirtschaft"]
    # wie TRUNCATE … RESTART IDENTITY CASCADE, aber ohne Eigentümer der Sequenzen sein zu müssen (#369)
    tabellen = [f"public.{t}" for t in ALKIS_TABELLEN]
    if fachdaten_loeschen:
        tabellen = ["fortfuehrung_historie", "pacht_flurstueck_ref", "pacht_flaeche", "vertrag", "partei"] + tabellen
    sequenzen_nachfuehren(cur, tabellen_leeren(cur, tabellen))

    if gemarkungen:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_gemarkung (gml_id, beginnt, endet, land, gemarkungsnummer, bezeichnung)
            VALUES %s ON CONFLICT DO NOTHING;
            """,
            list(gemarkungen.values()),
        )

    if buchungsblaetter:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_buchungsblatt (gml_id, beginnt, endet, buchungsblattkennzeichen, blattart)
            VALUES %s;
            """,
            buchungsblaetter,
            page_size=2000,
        )

    if buchungsstellen:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_buchungsstelle (gml_id, beginnt, endet, buchungsart, laufendenummer, istbestandteilvon)
            VALUES %s;
            """,
            buchungsstellen,
            page_size=2000,
        )

    if personen:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_person (gml_id, beginnt, endet, nachnameoderfirma, vorname)
            VALUES %s;
            """,
            personen,
            page_size=2000,
        )

    if namensnummern:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_namensnummer (gml_id, beginnt, endet, istbestandteilvon, benennt, laufendenummernachdin1421)
            VALUES %s;
            """,
            namensnummern,
            page_size=2000,
        )

    if flurstuecke:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_flurstueck (
                gml_id, beginnt, endet, land, gemarkungsnummer, flurnummer,
                zaehler, nenner, flurstueckskennzeichen, amtlicheflaeche,
                zeitpunktderentstehung, istgebucht, wkb_geometry
            ) VALUES %s;
            """,
            flurstuecke,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromWKB(%s), 25832))",
            page_size=1000,
        )

    if landwirtschaft:
        execute_values(
            cur,
            """
            INSERT INTO public.ax_landwirtschaft (
                gml_id, beginnt, endet, vegetationsmerkmal, name, wkb_geometry
            ) VALUES %s;
            """,
            landwirtschaft,
            template="(%s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromWKB(%s), 25832))",
            page_size=1000,
        )

    print("    -> Berechne Eigentümer- und Nutzungsarten-Caches (Grasland/Ackerland)...")
    cur.execute("SELECT public.fn_refresh_alkis_flurstueck_caches();")


def parse_and_import_nas(
    xml_path: Path,
    db_params: dict,
    create_sample_contracts: bool = False,
    fachdaten_loeschen: bool = False,
    bestaetigt: bool = False,
    interaktiv: bool = False,
):
    """
    Importiert eine NAS-Datei in das Schema 'public'. Standard: Fachdaten im Schema 'pacht' bleiben
    erhalten. Mit fachdaten_loeschen (bzw. create_sample_contracts) werden sie vorher geleert –
    bei vorhandenen Verträgen nur nach Bestätigung (pruefe_loeschung).
    """
    if not xml_path.is_file():
        raise FileNotFoundError(f"Die angegebene ALKIS-NAS-Datei wurde nicht gefunden: {xml_path}")
    fachdaten_loeschen = fachdaten_loeschen or create_sample_contracts  # Demoverträge setzen leere Tabellen voraus

    print(f"[1/4] Verbinde mit PostGIS ({db_params['dbname']}@{db_params['host']}:{db_params['port']})...")
    conn = psycopg2.connect(**db_params)
    conn.autocommit = False
    if fachdaten_loeschen:
        with conn.cursor() as cur:
            bestand = fachdaten_bestand(cur)
        conn.rollback()
        try:
            pruefe_loeschung(bestand, True, bestaetigt, interaktiv)
        except SystemExit:
            conn.close()
            raise

    print(f"[2/4] Parse ALKIS NAS 7.1 Datei: {xml_path.name} ...")
    daten = nas_lesen(xml_path)
    gemarkungen, buchungsblaetter, buchungsstellen = daten["gemarkungen"], daten["buchungsblaetter"], daten["buchungsstellen"]
    personen, namensnummern, flurstuecke = daten["personen"], daten["namensnummern"], daten["flurstuecke"]
    landwirtschaft = daten["landwirtschaft"]
    print(
        f"    -> Geparst: {len(flurstuecke)} Flurstücke, {len(buchungsblaetter)} Buchungsblätter, "
        f"{len(buchungsstellen)} Buchungsstellen, {len(personen)} Personen, "
        f"{len(namensnummern)} Namensnummern, {len(landwirtschaft)} Landwirtschaftsflächen."
    )

    ablage = ("", [])
    with conn.cursor() as cur:
        if fachdaten_loeschen:  # Dateien der Dokumente, die das Leeren entfernt (Core #11)
            ablage = ablage_dateien(cur)
        print("[3/4] Aktualisiere ALKIS-Bestand im Schema 'public'...")
        alkis_schreiben(cur, daten, fachdaten_loeschen)

        if create_sample_contracts:
            print("[4/4] Erzeuge beispielhafte Pachtverträge & Teilflächen auf kommunalen Eigentumsflurstücken...")
            cur.execute(
                """
                SELECT gml_id, zaehler, nenner, flurstuecksnummer_kurz, amtlicheflaeche,
                       ST_XMin(wkb_geometry) AS xmin, ST_XMax(wkb_geometry) AS xmax,
                       ST_YMin(wkb_geometry) AS ymin, ST_YMax(wkb_geometry) AS ymax
                FROM public.v_alkis_flurstuecke_aktuell
                WHERE (eigentuemer_alkis ILIKE '%Gemeinde%' OR eigentuemer_alkis ILIKE '%Stadt%' OR eigentuemer_alkis ILIKE '%Kommune%')
                  AND amtlicheflaeche BETWEEN 8000 AND 60000
                ORDER BY amtlicheflaeche DESC
                LIMIT 3;
                """
            )
            gem_flst = cur.fetchall()

            if len(gem_flst) >= 3:
                fs1, fs2, fs3 = gem_flst[0], gem_flst[1], gem_flst[2]
                print(
                    f"    -> Gewählte kommunale Flurstücke: "
                    f"Flst. {fs1[3]} ({fs1[4]:.0f} m²), Flst. {fs2[3]} ({fs2[4]:.0f} m²), Flst. {fs3[3]} ({fs3[4]:.0f} m²)"
                )

                cur.execute(
                    """
                    INSERT INTO pacht.partei (
                        partei_nr, rolle, anrede, nachname_oder_firma, vorname, betriebsnummer_lw,
                        strasse_hausnr, plz, ort, telefon, email, iban, kassenzeichen_hkr
                    ) VALUES
                        ('P-2026-001', 'PAECHTER', 'Herr', 'Hof Schulze-Berge GbR', 'Heinrich', '276-00-112233',
                         'Dorfstraße 14', '12345', 'Musterstadt', '0123-123456', 'kontakt@hof-schulze.de',
                         'DE89370400440532013000', 'KZ-8800-101'),
                        ('P-2026-002', 'PAECHTER', 'Frau', 'Ökohof Brinkmann', 'Katharina', '276-00-445566',
                         'Mühlenweg 8', '12345', 'Musterstadt', '0123-654321', 'info@oekohof-brinkmann.de',
                         'DE44500105175407324931', 'KZ-8800-102'),
                        ('P-2026-003', 'PAECHTER', 'Herr', 'Westhoff Agrar KG', 'Markus', '276-00-778899',
                         'Feldmark 3', '12345', 'Musterstadt', '0123-998877', 'office@westhoff-agrar.de',
                         'DE12500105170648489890', 'KZ-8800-103');

                    INSERT INTO pacht.vertrag (
                        vertragsnummer, paechter_id, vertragsart, status,
                        pachtbeginn, pachtende, kuendigungsfrist_monate, auto_verlaengerung_jahre,
                        aktenzeichen, besondere_vereinbarungen
                    ) VALUES
                        ('PV-2024-001', 1, 'LANDPACHT', 'AKTIV', '2024-10-01', '2030-09-30', 6, 1,
                         'AZ-23.4-2024-01', 'Landpachtvertrag (Vollfläche + Teilfläche).'),
                        ('PV-2025-002', 2, 'LANDPACHT', 'AKTIV', '2025-10-01', '2035-09-30', 12, 1,
                         'AZ-23.4-2025-02', 'Extensives Grünland / Ökokonto-Pflegefläche.'),
                        ('PV-2023-003', 3, 'LANDPACHT', 'AKTIV', '2023-10-01', '2029-09-30', 6, 1,
                         'AZ-23.4-2023-03', 'Acker-/Grünlandpachtvertrag.');
                    """
                )

                cur.execute(
                    "SELECT pacht.fn_create_pacht_flaeche_from_alkis(1, %s, 'ACKER', 380.00, ARRAY[%s], NULL);",
                    (f"Los 1a - Gemeindefläche Flst. {fs1[3]} (ganz)", fs1[0]),
                )

                xmin, xmax, ymin, ymax = float(fs2[5]), float(fs2[6]), float(fs2[7]), float(fs2[8])
                xmid = xmin + (xmax - xmin) * 0.60
                wkt_west = f"POLYGON(({xmin-10} {ymin-10}, {xmid} {ymin-10}, {xmid} {ymax+10}, {xmin-10} {ymax+10}, {xmin-10} {ymin-10}))"
                wkt_ost = f"POLYGON(({xmid} {ymin-10}, {xmax+10} {ymin-10}, {xmax+10} {ymax+10}, {xmid} {ymax+10}, {xmid} {ymin-10}))"

                cur.execute(
                    "SELECT pacht.fn_create_pacht_flaeche_from_alkis(1, %s, 'ACKER', 380.00, ARRAY[%s], %s);",
                    (f"Los 1b - Teilfläche West von Flst. {fs2[3]}", fs2[0], wkt_west),
                )
                cur.execute(
                    "SELECT pacht.fn_create_pacht_flaeche_from_alkis(2, %s, 'OEKOKONTO', 120.00, ARRAY[%s], %s);",
                    (f"Los 2a - Teilfläche Ost von Flst. {fs2[3]} (Ökokonto)", fs2[0], wkt_ost),
                )
                cur.execute(
                    "SELECT pacht.fn_create_pacht_flaeche_from_alkis(3, %s, 'GRUENLAND', 220.00, ARRAY[%s], NULL);",
                    (f"Los 3a - Gemeindefläche Flst. {fs3[3]}", fs3[0]),
                )
                # Jahrespacht am Vertrag (gilt ohne Pachtzinsberechnung, Standard seit Issue #91): Summe der Lose
                cur.execute(
                    """
                    UPDATE pacht.vertrag v SET pachtzins_pauschal_eur = s.summe
                    FROM (SELECT vertrag_id, ROUND(SUM(pachtzins_berechnet_eur), 2) AS summe
                          FROM pacht.pacht_flaeche GROUP BY vertrag_id) s
                    WHERE s.vertrag_id = v.id;
                    """
                )

        cur.execute("ANALYZE;")

    conn.commit()
    conn.close()
    basis, dateien = ablage
    if dateien:  # erst nach dem Commit – bei einem Fehler davor bleiben Zeilen und Dateien
        geblieben = ablage_dateien_entfernen(dateien, basis)
        print(f"    -> {len(dateien) - len(geblieben)} Dateien der Dokumentablage gelöscht.")
        if geblieben:
            print(f"    -> {len(geblieben)} Dateien konnten nicht gelöscht werden (außerhalb der Ablage oder nicht "
                  "erreichbar) und müssen von Hand entfernt werden:")
            for pfad in geblieben:
                print(f"       {pfad}")
    print("ALKIS-NAS-Import erfolgreich abgeschlossen!")


def main():
    parser = argparse.ArgumentParser(
        description="Importiert eine ALKIS NAS 7.1 XML-Datei in das Schema 'public' der PostGIS-Datenbank (EPSG:25832)."
    )
    parser.add_argument(
        "xml_path",
        type=Path,
        help="Pfad zur ALKIS NAS 7.1 XML-Datei (*.xml / *.nas)",
    )
    parser.add_argument(
        "--fachdaten-loeschen",
        action="store_true",
        help="Leert vor dem Import alle Fachdaten (Verträge, Pächter, Pachtflächen, Historie, Dokumente). "
             "Ohne diese Option bleiben sie erhalten und nur der ALKIS-Bestand wird ersetzt.",
    )
    parser.add_argument(
        "--demo-vertraege",
        action="store_true",
        help="Legt nach dem Import 3 Beispiel-Pachtverträge auf kommunalen Flurstücken an "
             "(leert dafür die Fachdaten wie --fachdaten-loeschen).",
    )
    parser.add_argument(
        "--ja",
        action="store_true",
        help="Löschen der Fachdaten ohne Rückfrage bestätigen (z. B. für Skripte).",
    )
    parser.add_argument(
        "--keep-contracts",
        action="store_true",
        help="Veraltet: Fachdaten bleiben inzwischen standardmäßig erhalten.",
    )
    args = parser.parse_args()
    if args.keep_contracts:
        if args.fachdaten_loeschen or args.demo_vertraege:
            parser.error("--keep-contracts widerspricht --fachdaten-loeschen bzw. --demo-vertraege.")
        print("Hinweis: --keep-contracts ist nicht mehr nötig – Fachdaten bleiben standardmäßig erhalten.")

    from pachtkern.db import DbConfig, ZugangsdatenFehlen
    try:
        db_cfg = DbConfig.from_env().verbindungsparameter()
    except ZugangsdatenFehlen as exc:
        parser.error(str(exc))
    parse_and_import_nas(
        args.xml_path.resolve(),
        db_cfg,
        create_sample_contracts=args.demo_vertraege,
        fachdaten_loeschen=args.fachdaten_loeschen,
        bestaetigt=args.ja,
        interaktiv=sys.stdin.isatty(),
    )


if __name__ == "__main__":
    main()
