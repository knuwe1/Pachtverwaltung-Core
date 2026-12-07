# -*- coding: utf-8 -*-
"""
Lageplan ohne QGIS-Abhängigkeit (Issue #17, Web #339): Einstellungen, Daten der Pachtflächen bzw. Flurstücke eines
Vertrags, Gemarkungsumriss für das Übersichtsfenster und die Texte des Schriftfelds. Genutzt vom Lageplan des Plugins
(`lageplan.py`, QGIS-Layout) und vom Renderer der Web-Anwendung (`server/pachtserver/lageplan.py`).
"""

import json
from typing import Any

from .lageplan_blatt import Bbox

DOKUMENT_ART = "LAGEPLAN"
SCHRIFTFELD_B_MM = 92.0
SCHRIFTFELD_H_MM = 62.0
#: maximal im Schriftfeld aufgeführte Flurstücke je Blatt
MAX_FLST_ZEILEN = 6
#: Stammdaten-Einstellung: Namen der Zusatzlayer (JSON-Liste)
KEY_ZUSATZLAYER = "lageplan.zusatzlayer"
#: Stammdaten-Einstellung: Logo im Schriftfeld (JSON: name, endung, daten = Base64)
KEY_LOGO = "lageplan.logo"
#: Was der Lageplan umrandet und im Textblock aufführt
KEY_INHALT = "lageplan.inhalt"
PACHTFLAECHEN, FLURSTUECKE = "PACHTFLAECHEN", "FLURSTUECKE"
INHALT_TEXT = {PACHTFLAECHEN: "Pachtflächen des Vertrags – Umriss der Lose, im Textblock Los-Bezeichnung und Fläche",
               FLURSTUECKE: "Flurstücke des Vertrags – Umriss der Flurstücke, im Textblock Flurstücksnummer und Anteil"}
LOGO_ENDUNGEN = ("png", "jpg", "jpeg", "svg")
LOGO_MAX_BYTES = 1024 * 1024
#: Höhe der Logozeile über dem Schriftfeld; das Logo selbst hat oben/unten je 2 mm Luft
LOGO_ZEILE_MM = 20.0
LOGO_LUFT_MM = 2.0
#: Rand der Vertragsflurstücke im Lageplan
RAHMEN_FARBE = "220,20,20,255"
RAHMEN_BREITE_MM = "1.3"
#: Stammdaten-Einstellung: Übersichtsfenster unten links (Issue #261), "1"/"0"
KEY_UEBERSICHT = "lageplan.uebersicht"
#: Übersichtsfenster: längere Seite (außen), kürzeste Seite und Innenabstand in mm
UEBERSICHT_MAX_MM = 40.0
UEBERSICHT_MIN_MM = 18.0
UEBERSICHT_PAD_MM = 2.0
#: Vereinfachung des Gemarkungsumrisses (m) – im Fenster ohnehin weit unter 0,1 mm
UEBERSICHT_TOLERANZ_M = 5.0


def fmt_massstab(m: int) -> str:
    return f"1:{m:,}".replace(",", ".")


def flurstueck_nr(f: dict) -> str:
    return f"{f['zaehler']}" + (f"/{f['nenner']}" if f.get("nenner") else "")


def fmt_flaeche_m2(m2) -> str:
    """Volle Quadratmeter ohne Nachkommastellen und ohne Tausenderpunkt (nicht mit einem Komma zu verwechseln):
    „1235 m²“."""
    return f"{round(float(m2))} m²"


def flurstuecke_text(flst: list[dict], max_zeilen: int = MAX_FLST_ZEILEN) -> str:
    """Eine Zeile je Flurstück: „Flur 3, Flst. 255/2, Fläche: 1235 m²“ (Anteil des Flurstücks an der Pachtfläche
    des Vertrags, sofern bekannt), ggf. gekürzt."""
    zeilen = [(f"Flur {f['flurnummer']}, " if f.get("flurnummer") else "") + f"Flst. {flurstueck_nr(f)}"
              + (f", Fläche: {fmt_flaeche_m2(f['verpachtet_m2'])}" if f.get("verpachtet_m2") is not None else "")
              for f in flst]
    if len(zeilen) > max_zeilen:
        rest = len(zeilen) - (max_zeilen - 1)
        zeilen = zeilen[: max_zeilen - 1] + [f"… und {rest} weitere Flurstücke"]
    return "\n".join(zeilen)


def pachtflaechen_text(lose: list[dict], max_zeilen: int = MAX_FLST_ZEILEN) -> str:
    """Eine Zeile je Pachtfläche: „Los 3 Wiese, Fläche: 1235 m²“, ggf. gekürzt. Bricht eine lange Bezeichnung um,
    bleibt „Fläche: 1235 m²“ beisammen (geschützte Leerzeichen)."""
    zeilen = [f"{lo['los']}, Fläche:\u00a0{fmt_flaeche_m2(lo['flaeche_m2']).replace(' ', chr(0xA0))}" for lo in lose]
    if len(zeilen) > max_zeilen:
        rest = len(zeilen) - (max_zeilen - 1)
        zeilen = zeilen[: max_zeilen - 1] + [f"… und {rest} weitere Pachtflächen"]
    return "\n".join(zeilen)


def eintraege_text(eintraege: list[dict], max_zeilen: int = MAX_FLST_ZEILEN) -> str:
    """Zeilen des Textblocks – Pachtflächen (mit „los“) oder Flurstücke."""
    if eintraege and "los" in eintraege[0]:
        return pachtflaechen_text(eintraege, max_zeilen)
    return flurstuecke_text(eintraege, max_zeilen)


def gemarkungen_text(flst: list[dict]) -> str:
    """Gemarkungen der Flurstücke bzw. Pachtflächen (diese mit der Liste `gemarkungen`), ohne Doppelungen."""
    seen = []
    for f in flst:
        namen = f["gemarkungen"] if "gemarkungen" in f else [f["gemarkung"] or f"Gemarkung {f['gemarkungsnummer']}"]
        for g in namen or []:
            if g and g not in seen:
                seen.append(g)
    return ", ".join(seen)


def lade_pachtflaechen(db, vertrag_id: int) -> list[dict[str, Any]]:
    """Aktive Pachtflächen (Lose) eines Vertrags: `los` (Bezeichnung), `flaeche_m2`, Gemarkungen, Ausdehnung und
    Geometrie (EPSG:25832) – sortiert nach der Bezeichnung."""
    query = """
        SELECT pf.id,
               COALESCE(NULLIF(TRIM(pf.los_bezeichnung), ''), 'Pachtfläche ' || pf.id) AS los,
               pf.flaeche_gis_m2 AS flaeche_m2,
               ARRAY(SELECT DISTINCT COALESCE(g.bezeichnung, 'Gemarkung ' || r.gemarkungsnummer)
                     FROM pacht.pacht_flurstueck_ref r
                     LEFT JOIN public.ax_gemarkung g ON g.gemarkungsnummer = r.gemarkungsnummer AND g.endet IS NULL
                     WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV') AS gemarkungen,
               ARRAY(SELECT DISTINCT r.gemarkungsnummer FROM pacht.pacht_flurstueck_ref r
                     WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
                       AND r.gemarkungsnummer IS NOT NULL) AS gemarkungsnummern,
               ST_XMin(pf.geom) AS xmin, ST_YMin(pf.geom) AS ymin, ST_XMax(pf.geom) AS xmax, ST_YMax(pf.geom) AS ymax,
               ST_AsText(pf.geom) AS wkt
        FROM pacht.pacht_flaeche pf
        WHERE pf.vertrag_id = %s AND pf.aktiv AND pf.geom IS NOT NULL
        ORDER BY pf.los_bezeichnung NULLS LAST, pf.id;
    """
    with db.get_cursor() as cur:
        cur.execute(query, (vertrag_id,))
        return [dict(r) for r in cur.fetchall()]


def lese_inhalt(db) -> str:
    """Einstellung „lageplan.inhalt“ (Standard: Pachtflächen)."""
    try:
        with db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_INHALT,))
            r = cur.fetchone()
    except Exception:  # noqa: BLE001
        return PACHTFLAECHEN
    return r["wert"] if r and r["wert"] in INHALT_TEXT else PACHTFLAECHEN


def speichere_inhalt(stammdaten, inhalt: str) -> None:
    if inhalt not in INHALT_TEXT:
        raise ValueError(f"Unbekannter Inhalt des Lageplans: {inhalt}")
    stammdaten.set_einstellung(KEY_INHALT, inhalt)


def lese_uebersicht(db) -> bool:
    """Einstellung „lageplan.uebersicht“: Übersichtsfenster drucken (Standard: ja)."""
    try:
        with db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_UEBERSICHT,))
            r = cur.fetchone()
    except Exception:  # noqa: BLE001
        return True
    return not (r and r["wert"] == "0")


def speichere_uebersicht(stammdaten, an: bool) -> None:
    stammdaten.set_einstellung(KEY_UEBERSICHT, "1" if an else "0")


def gemarkungsnummern(eintraege: list[dict]) -> list[str]:
    """Gemarkungsnummern der Pachtflächen bzw. Flurstücke (sortiert, ohne Doppelte)."""
    nummern = set()
    for e in eintraege:
        nummern.update(e.get("gemarkungsnummern") or [])
        if e.get("gemarkungsnummer"):
            nummern.add(e["gemarkungsnummer"])
    return sorted(nummern)


def lade_gemarkung_ausdehnung(db, nummern: list[str]) -> Bbox | None:
    """Ausdehnung der Gemarkungen (aus ihren aktuellen ALKIS-Flurstücken) – None ohne Flurstücke."""
    if not nummern:
        return None
    with db.get_cursor() as cur:
        cur.execute("SELECT ST_XMin(e) AS xmin, ST_YMin(e) AS ymin, ST_XMax(e) AS xmax, ST_YMax(e) AS ymax "
                    "FROM (SELECT ST_Extent(wkb_geometry) AS e FROM public.ax_flurstueck "
                    "WHERE endet IS NULL AND gemarkungsnummer = ANY(%s)) x;", (list(nummern),))
        r = cur.fetchone()
    if not r or r["xmin"] is None or r["xmax"] <= r["xmin"] or r["ymax"] <= r["ymin"]:
        return None
    return Bbox(r["xmin"], r["ymin"], r["xmax"], r["ymax"])


def lade_gemarkung_umrisse(db, nummern: list[str]) -> list[str]:
    """Umrisse der Gemarkungen als WKT: Vereinigung ihrer aktuellen ALKIS-Flurstücke ohne innere Löcher, vereinfacht.
    Der halbe Meter Puffer schließt Lücken zwischen Nachbarflurstücken."""
    if not nummern:
        return []
    with db.get_cursor() as cur:
        cur.execute("""
            SELECT ST_AsText(ST_SimplifyPreserveTopology(ST_Collect(ST_MakePolygon(ST_ExteriorRing(d.geom))), %s)) AS wkt
            FROM (SELECT f.gemarkungsnummer, ST_Union(ST_Buffer(f.wkb_geometry, 0.5, 'join=mitre')) AS g
                  FROM public.ax_flurstueck f
                  WHERE f.endet IS NULL AND f.gemarkungsnummer = ANY(%s) AND f.wkb_geometry IS NOT NULL
                  GROUP BY f.gemarkungsnummer) u
            CROSS JOIN LATERAL ST_Dump(u.g) d
            GROUP BY u.gemarkungsnummer ORDER BY u.gemarkungsnummer;
        """, (UEBERSICHT_TOLERANZ_M, list(nummern)))
        return [r["wkt"] for r in cur.fetchall() if r["wkt"]]


def uebersicht_groesse(bbox: Bbox) -> tuple[float, float]:
    """Außenmaß des Übersichtsfensters (mm): längere Seite UEBERSICHT_MAX_MM, Seitenverhältnis der Gemarkung."""
    innen = UEBERSICHT_MAX_MM - 2 * UEBERSICHT_PAD_MM
    faktor = innen / max(bbox.breite, bbox.hoehe)
    return (max(UEBERSICHT_MIN_MM, bbox.breite * faktor + 2 * UEBERSICHT_PAD_MM),
            max(UEBERSICHT_MIN_MM, bbox.hoehe * faktor + 2 * UEBERSICHT_PAD_MM))


def lade_flurstuecke(db, vertrag_id: int) -> list[dict[str, Any]]:
    """Aktuell zugeordnete Flurstücke eines Vertrags inkl. Gemarkungsname, Ausdehnung (EPSG:25832) und
    `verpachtet_m2`: Anteil des Flurstücks an der Pachtfläche des Vertrags (alle aktiven Lose, Überlappungen einfach)."""
    query = """
        SELECT DISTINCT ON (r.flurstueckskennzeichen)
            r.flurstueckskennzeichen,
            r.gemarkungsnummer,
            g.bezeichnung AS gemarkung,
            r.flurnummer,
            r.zaehler,
            r.nenner,
            (SELECT ROUND(ST_Area(ST_Union(r2.schnitt_geom))::numeric, 2)
             FROM pacht.pacht_flurstueck_ref r2
             JOIN pacht.pacht_flaeche pf2 ON pf2.id = r2.pacht_flaeche_id AND pf2.aktiv = TRUE
             WHERE pf2.vertrag_id = pf.vertrag_id AND r2.status_zuordnung = 'AKTIV'
               AND r2.flurstueckskennzeichen = r.flurstueckskennzeichen) AS verpachtet_m2,
            ST_XMin(geo.geom) AS xmin, ST_YMin(geo.geom) AS ymin,
            ST_XMax(geo.geom) AS xmax, ST_YMax(geo.geom) AS ymax,
            ST_AsText(geo.geom) AS wkt
        FROM pacht.pacht_flurstueck_ref r
        JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv = TRUE
        LEFT JOIN public.ax_flurstueck ax
            ON ax.flurstueckskennzeichen = r.flurstueckskennzeichen AND ax.endet IS NULL
        LEFT JOIN public.ax_gemarkung g
            ON g.gemarkungsnummer = r.gemarkungsnummer AND g.endet IS NULL
        CROSS JOIN LATERAL (SELECT COALESCE(ax.wkb_geometry, r.flurstueck_geom_snapshot) AS geom) geo
        WHERE pf.vertrag_id = %s AND r.status_zuordnung = 'AKTIV'
        ORDER BY r.flurstueckskennzeichen;
    """
    with db.get_cursor() as cur:
        cur.execute(query, (vertrag_id,))
        return [dict(r) for r in cur.fetchall()]


def lese_zusatzlayer(stammdaten) -> list[str]:
    """In den Stammdaten festgelegte Zusatzlayer (Layernamen, in Projektreihenfolge)."""
    try:
        namen = json.loads(stammdaten.get_einstellung(KEY_ZUSATZLAYER, "[]") or "[]")
    except ValueError:
        return []
    return [n for n in namen if isinstance(n, str) and n]


def speichere_zusatzlayer(stammdaten, namen: list[str]) -> None:
    stammdaten.set_einstellung(KEY_ZUSATZLAYER, json.dumps(list(namen), ensure_ascii=False))
