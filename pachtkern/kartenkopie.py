# -*- coding: utf-8 -*-
"""
Kartenkopie: die durch den Kartenfilter (bzw. eine Filtervorlage) ausgewählten Pachtflächen und/oder Flurstücke auf
einer Karte – rot und dick umrandet, jedes Objekt einzeln oder als Umriss aneinanderliegender Objekte.

- Papier DIN A4 oder DIN A3; Hoch- oder Querformat und Maßstab ergeben sich aus der Ausdehnung (die Objekte liegen
  über bzw. links neben dem Textblock, wenn es der Maßstab erlaubt).
- Blattrand und Kartenrahmen wie beim Lageplan; Kartenebenen ebenso: umrandete Objekte, Zusatzlayer aus den
  Stammdaten (Lageplan), ALKIS-Flurstücke ungefiltert, Rasterlayer.
- Textblock unten rechts aus frei konfigurierbaren Elementen (Stammdaten → Kartenkopie, Einstellung
  „kartenkopie.textblock“): Logo, Titel, Nordpfeil mit Maßstab, Texte mit Platzhaltern ({datum}, {massstab},
  {filter}, {inhalt} …) und eine Liste der dargestellten Objekte.
- Export als PDF, SVG oder PNG.

Planung und Texte ohne QGIS; Umrisse und Layout baut das Plugin (kommunal_pacht/core/kartenkopie.py).
"""

from dataclasses import dataclass, field
from datetime import date
import json
from pathlib import Path
import re
import textwrap
from typing import Any

from .kartenfilter_regeln import nur_lesend, pruefe_filterausdruck
from .lageplan_blatt import STANDARD_MASSSTAEBE, Bbox

KEY_TEXTBLOCK = "kartenkopie.textblock"
A4, A3 = "A4", "A3"
PAPIER_MM = {A4: (210.0, 297.0), A3: (297.0, 420.0)}
HOCH, QUER = "hoch", "quer"
RAND_MM = 10.0
PUFFER = 1.12
ABSTAND_MM = 4.0
#: Breite des Textblocks je Papierformat (mm)
TEXTBLOCK_B_MM = {A4: 92.0, A3: 115.0}
PAD_MM = 3.0
EINZELN, ZUSAMMEN = "einzeln", "zusammen"
UMRISS_TEXT = {EINZELN: "jedes Objekt einzeln umranden", ZUSAMMEN: "Umriss aneinanderliegender Objekte"}
PACHTFLAECHEN, FLURSTUECKE = "pachtflaechen", "flurstuecke"
PDF, SVG, PNG = "pdf", "svg", "png"
#: Abstand (m), bis zu dem Objekte als „aneinanderliegend“ gelten (Digitalisierung, Rundung)
TOLERANZ_M = 0.1
#: ab so vielen Objekten fragt der Dialog nach
VIELE_OBJEKTE = 3000
#: Maßstäbe der Kartenkopie: die des Lageplans, oberhalb 1:25.000 feiner abgestuft
MASSSTAEBE = sorted(set(STANDARD_MASSSTAEBE) | {30000, 40000, 60000, 75000, 100000, 150000, 200000})
#: bis zu diesem Maßstab werden die ALKIS-Flurstücke beschriftet, bis MAX_LOS_BESCHRIFTUNG die Pachtflächen
MAX_FLST_BESCHRIFTUNG = 5000
MAX_LOS_BESCHRIFTUNG = 10000


def runde_massstab(massstabszahl: float) -> int:
    """Nächstgrößere Maßstabszahl aus MASSSTAEBE; jenseits davon auf volle 50.000."""
    for m in MASSSTAEBE:
        if massstabszahl <= m:
            return m
    return int(-(-massstabszahl // 50000) * 50000)

# --- Elemente des Textblocks -----------------------------------------------------------------------------------
LOGO, TITEL, KARTE, TEXT, OBJEKTE = "logo", "titel", "karte", "text", "objekte"
ELEMENT_TEXT = {
    LOGO: "Logo (aus Stammdaten → Lageplan)",
    TITEL: "Titel (fett)",
    KARTE: "Nordpfeil, Maßstab und Maßstabsleiste",
    TEXT: "Text",
    OBJEKTE: "Liste der dargestellten Objekte",
}
#: Elemente mit Text (Vorlage mit Platzhaltern)
MIT_TEXT = (TITEL, TEXT)
STANDARD_ELEMENTE = [
    {"typ": LOGO, "an": True},
    {"typ": TITEL, "an": True, "text": "Kartenkopie"},
    {"typ": KARTE, "an": True},
    {"typ": TEXT, "an": True, "text": "Auswahl: {filter}"},
    {"typ": TEXT, "an": True, "text": "Dargestellt: {inhalt}"},
    {"typ": TEXT, "an": True, "text": "Gemarkung: {gemarkungen}"},
    {"typ": OBJEKTE, "an": False, "zeilen": 6},
    {"typ": TEXT, "an": True, "text": "Ersteller: {ersteller}"},
    {"typ": TEXT, "an": True, "text": "Datum: {datum}"},
    {"typ": TEXT, "an": False, "text": "Auszug aus dem Liegenschaftskataster – ohne Gewähr"},
]
STANDARD = {"elemente": STANDARD_ELEMENTE, "papier": A4, "umriss": EINZELN, "png_dpi": 300}
PLATZHALTER = {
    "datum": "Tagesdatum",
    "massstab": "Maßstab, z. B. 1:2.500",
    "format": "Papier und Ausrichtung, z. B. DIN A4 quer",
    "filter": "Name der Filtervorlage bzw. Beschreibung der Auswahl",
    "inhalt": "Anzahl und Fläche der dargestellten Objekte",
    "anzahl_pachtflaechen": "Anzahl der Pachtflächen",
    "anzahl_flurstuecke": "Anzahl der Flurstücke",
    "flaeche_ha": "Fläche der dargestellten Objekte in ha",
    "gemarkungen": "Gemarkung(en) der dargestellten Objekte",
    "ersteller": "Ersteller (Name, Dienststelle)",
}

# Schrift (pt) und Zeilenhöhe (mm) im Textblock
SCHRIFT = {TITEL: 10.0, TEXT: 7.0, OBJEKTE: 7.0}
PT_MM = 0.3528
LOGO_H_MM = 18.0
KARTE_H_MM = 18.0


def zeilenhoehe_mm(pt: float) -> float:
    return pt * PT_MM * 1.3


def zeichen_je_zeile(breite_mm: float, pt: float) -> int:
    """Grobe Zeichenzahl je Zeile (mittlere Zeichenbreite ≈ halbe Schrifthöhe)."""
    return max(10, int(breite_mm / (pt * PT_MM * 0.52)))


def umbrechen(text: str, breite_mm: float, pt: float) -> list[str]:
    zeilen = []
    for absatz in (text or "").split("\n"):
        zeilen += textwrap.wrap(absatz, zeichen_je_zeile(breite_mm, pt), break_long_words=True) or [""]
    return zeilen


def text_ersetzen(vorlage: str, werte: dict[str, Any]) -> str:
    """Platzhalter {name} ersetzen; unbekannte bleiben stehen."""
    return re.sub(r"\{(\w+)\}", lambda m: str(werte[m.group(1)]) if m.group(1) in werte else m.group(0),
                  vorlage or "")


# --- Einstellungen -----------------------------------------------------------------------------------------------
def bereinigt(daten: dict | None) -> dict[str, Any]:
    """Einstellungen mit Vorgaben ergänzt und geprüft (unbekannte Elemente fallen weg)."""
    d = dict(STANDARD)
    d.update({k: v for k, v in (daten or {}).items() if k in STANDARD})
    elemente = []
    for e in d.get("elemente") or []:
        if not isinstance(e, dict) or e.get("typ") not in ELEMENT_TEXT:
            continue
        x = {"typ": e["typ"], "an": bool(e.get("an", True))}
        if e["typ"] in MIT_TEXT:
            x["text"] = str(e.get("text") or "")
        if e["typ"] == OBJEKTE:
            x["zeilen"] = max(1, min(40, int(e.get("zeilen") or 6)))
        elemente.append(x)
    d["elemente"] = elemente
    d["papier"] = d["papier"] if d.get("papier") in PAPIER_MM else A4
    d["umriss"] = d["umriss"] if d.get("umriss") in UMRISS_TEXT else EINZELN
    d["png_dpi"] = max(72, min(600, int(d.get("png_dpi") or 300)))
    return d


def lese_einstellungen(stammdaten) -> dict[str, Any]:
    roh = stammdaten.get_einstellung(KEY_TEXTBLOCK, "")
    try:
        return bereinigt(json.loads(roh) if roh else None)
    except (ValueError, TypeError):
        return bereinigt(None)


def speichere_einstellungen(stammdaten, daten: dict[str, Any]) -> None:
    stammdaten.set_einstellung(KEY_TEXTBLOCK, json.dumps(bereinigt(daten), ensure_ascii=False))


# --- Objekte -----------------------------------------------------------------------------------------------------
@dataclass
class Auswahl:
    flurstuecke: list[dict[str, Any]] = field(default_factory=list)
    pachtflaechen: list[dict[str, Any]] = field(default_factory=list)

    @property
    def alle(self) -> list[dict[str, Any]]:
        return self.pachtflaechen + self.flurstuecke

    @property
    def anzahl(self) -> int:
        return len(self.flurstuecke) + len(self.pachtflaechen)

    @property
    def bbox(self) -> Bbox | None:
        objs = [o for o in self.alle if o.get("xmin") is not None]
        if not objs:
            return None
        return Bbox(min(o["xmin"] for o in objs), min(o["ymin"] for o in objs),
                    max(o["xmax"] for o in objs), max(o["ymax"] for o in objs))


def lade_auswahl(db, flurstueck_sql: str | None, pacht_sql: str | None) -> Auswahl:
    """Flurstücke (`flurstueck_sql`: Filter auf public.v_alkis_flurstuecke_aktuell, '' = alle, None = keine) und
    Pachtflächen (`pacht_sql`: Filter auf pacht.pacht_flaeche, wie der Pachtflächen-Layer) mit Geometrie."""
    # Core #5: ein Ausdruck, nur lesend ausgeführt
    if flurstueck_sql is not None:
        flurstueck_sql = pruefe_filterausdruck(flurstueck_sql)
    if pacht_sql is not None:
        pacht_sql = pruefe_filterausdruck(pacht_sql)
    a = Auswahl()
    with db.get_cursor() as cur, nur_lesend(cur):
        if flurstueck_sql is not None:
            wo = f"WHERE {flurstueck_sql}" if flurstueck_sql.strip() else ""
            cur.execute(
                f"""
                SELECT f.gml_id, f.flurstueckskennzeichen, f.gemarkung_name, f.gemarkungsnummer, f.flurnummer,
                       f.flurstuecksnummer_kurz, f.amtlicheflaeche, ST_AsText(f.wkb_geometry) AS wkt,
                       ST_XMin(f.wkb_geometry) AS xmin, ST_YMin(f.wkb_geometry) AS ymin,
                       ST_XMax(f.wkb_geometry) AS xmax, ST_YMax(f.wkb_geometry) AS ymax
                FROM (SELECT * FROM public.v_alkis_flurstuecke_aktuell {wo}) f
                ORDER BY f.gemarkung_name, f.flurnummer, f.flurstuecksnummer_kurz;
                """)
            a.flurstuecke = [dict(r) for r in cur.fetchall()]
        if pacht_sql is not None:
            wo = f"WHERE {pacht_sql}" if pacht_sql.strip() else ""
            cur.execute(
                f"""
                SELECT pf.id, pf.los_bezeichnung AS los, pf.flaeche_gis_m2, v.vertragsnummer,
                       p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                       ARRAY(SELECT DISTINCT COALESCE(g.bezeichnung, r.gemarkungsnummer::text)
                             FROM pacht.pacht_flurstueck_ref r
                             LEFT JOIN public.ax_gemarkung g ON g.gemarkungsnummer::text = r.gemarkungsnummer::text
                             WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV') AS gemarkungen,
                       ST_AsText(pf.geom) AS wkt, ST_XMin(pf.geom) AS xmin, ST_YMin(pf.geom) AS ymin,
                       ST_XMax(pf.geom) AS xmax, ST_YMax(pf.geom) AS ymax
                FROM (SELECT * FROM pacht.pacht_flaeche {wo}) pf
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE pf.geom IS NOT NULL
                ORDER BY v.vertragsnummer, pf.los_bezeichnung;
                """)
            a.pachtflaechen = [dict(r) for r in cur.fetchall()]
    return a


def fmt_zahl(z: float, stellen: int = 2) -> str:
    return f"{z:,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_massstab(m: int) -> str:
    return f"1:{m:,}".replace(",", ".")


def inhalt_text(a: Auswahl) -> str:
    teile = []
    if a.pachtflaechen:
        ha = sum(float(o.get("flaeche_gis_m2") or 0) for o in a.pachtflaechen) / 10000.0
        teile.append(f"{len(a.pachtflaechen)} Pachtfläche{'n' if len(a.pachtflaechen) != 1 else ''} "
                     f"({fmt_zahl(ha, 2)} ha)")
    if a.flurstuecke:
        ha = sum(float(o.get("amtlicheflaeche") or 0) for o in a.flurstuecke) / 10000.0
        teile.append(f"{len(a.flurstuecke)} Flurstück{'e' if len(a.flurstuecke) != 1 else ''} ({fmt_zahl(ha, 2)} ha)")
    return ", ".join(teile) or "keine Objekte"


def gemarkungen_text(a: Auswahl) -> str:
    namen = [o.get("gemarkung_name") or o.get("gemarkungsnummer") for o in a.flurstuecke]
    for o in a.pachtflaechen:
        namen += list(o.get("gemarkungen") or [])
    namen = sorted({str(n) for n in namen if n})
    return ", ".join(namen) or "–"


def objekt_zeilen(a: Auswahl, max_zeilen: int) -> list[str]:
    zeilen = [f"{o['vertragsnummer']} · {o.get('los') or 'Pachtlos'} ({o.get('paechter_name') or ''}) – "
              f"{fmt_zahl(float(o.get('flaeche_gis_m2') or 0), 0)} m²" for o in a.pachtflaechen]
    zeilen += [f"{o.get('gemarkung_name') or o.get('gemarkungsnummer')}, Flur {o.get('flurnummer')}, "
               f"Flst. {o.get('flurstuecksnummer_kurz')} – {fmt_zahl(float(o.get('amtlicheflaeche') or 0), 0)} m²"
               for o in a.flurstuecke]
    if len(zeilen) > max_zeilen:
        rest = len(zeilen) - (max_zeilen - 1)
        zeilen = zeilen[:max_zeilen - 1] + [f"… und {rest} weitere"]
    return zeilen


def kartenrahmen_mm(papier: str, ausrichtung: str) -> tuple[float, float]:
    kurz, lang = PAPIER_MM[papier]
    b, h = (kurz, lang) if ausrichtung == HOCH else (lang, kurz)
    return b - 2 * RAND_MM, h - 2 * RAND_MM


def seite_mm(papier: str, ausrichtung: str) -> tuple[float, float]:
    kurz, lang = PAPIER_MM[papier]
    return (kurz, lang) if ausrichtung == HOCH else (lang, kurz)


def massstab_exakt(breite_m: float, hoehe_m: float, papier: str, ausrichtung: str,
                   textblock_mm: tuple[float, float]) -> float:
    """Kleinste Maßstabszahl, bei der die Ausdehnung in den Rahmen passt und über oder links neben dem Textblock
    Platz hat (sonst nur in den Rahmen; dann verdeckt der Textblock ggf. einen Teil)."""
    rb, rh = kartenrahmen_mm(papier, ausrichtung)
    sb, sh = textblock_mm
    b, h = max(breite_m, 1.0) * PUFFER * 1000.0, max(hoehe_m, 1.0) * PUFFER * 1000.0
    a = 2 * ABSTAND_MM
    passt = max(b / rb, h / rh)
    ueber = max(b / max(1.0, rb - a), h / max(1.0, rh - sh - a))
    links = max(b / max(1.0, rb - sb - a), h / max(1.0, rh - a))
    return max(passt, min(ueber, links), 1.0)


@dataclass
class Blatt:
    papier: str
    ausrichtung: str
    massstab: int
    bbox: Bbox
    textblock_mm: tuple[float, float]

    @property
    def format_text(self) -> str:
        return f"DIN {self.papier} {self.ausrichtung}"


def plane(bbox: Bbox, papier: str, textblock_mm_je_ausrichtung) -> Blatt:
    """Ausrichtung mit dem größten Maßstab (blattfüllend); bei Gleichstand nach dem Seitenverhältnis.
    `textblock_mm_je_ausrichtung(ausrichtung)` liefert (Breite, Höhe) des Textblocks."""
    kandidaten = []
    for ausrichtung in (HOCH, QUER):
        tb = textblock_mm_je_ausrichtung(ausrichtung)
        exakt = massstab_exakt(bbox.breite, bbox.hoehe, papier, ausrichtung, tb)
        kandidaten.append((runde_massstab(exakt), exakt, ausrichtung, tb))
    hoch, quer = kandidaten
    if hoch[0] != quer[0]:
        best = min(kandidaten, key=lambda k: (k[0], k[1]))
    else:
        best = hoch if bbox.hoehe > bbox.breite else quer
    return Blatt(papier, best[2], best[0], bbox, best[3])


def kartenmitte(blatt: Blatt) -> tuple[float, float]:
    """Mitte des Kartenausschnitts: Objekte über bzw. links neben dem Textblock, wenn der Maßstab es erlaubt."""
    rb, rh = kartenrahmen_mm(blatt.papier, blatt.ausrichtung)
    sb, sh = blatt.textblock_mm
    mm_in_m = blatt.massstab / 1000.0
    cx, cy = blatt.bbox.mitte
    if blatt.bbox.hoehe / mm_in_m + 2 * ABSTAND_MM <= rh - sh:
        return cx, cy - sh / 2.0 * mm_in_m
    if blatt.bbox.breite / mm_in_m + 2 * ABSTAND_MM <= rb - sb:
        return cx + sb / 2.0 * mm_in_m, cy
    return cx, cy


# --- Textblock ---------------------------------------------------------------------------------------------------
@dataclass
class Baustein:
    typ: str
    hoehe_mm: float
    zeilen: list[str] = field(default_factory=list)
    pt: float = 7.0


def textblock(elemente: list[dict], werte: dict[str, Any], auswahl: Auswahl, breite_mm: float,
              mit_logo: bool) -> list[Baustein]:
    """Die eingeschalteten Elemente des Textblocks mit ihrem Text (umbrochen) und ihrer Höhe."""
    innen = breite_mm - 2 * PAD_MM
    ergebnis = []
    for e in elemente:
        if not e.get("an"):
            continue
        typ = e["typ"]
        if typ == LOGO:
            if mit_logo:
                ergebnis.append(Baustein(LOGO, LOGO_H_MM))
        elif typ == KARTE:
            ergebnis.append(Baustein(KARTE, KARTE_H_MM))
        elif typ in MIT_TEXT:
            text = text_ersetzen(e.get("text") or "", werte).strip()
            if text:
                pt = SCHRIFT[typ]
                zeilen = umbrechen(text, innen, pt)
                ergebnis.append(Baustein(typ, len(zeilen) * zeilenhoehe_mm(pt) + 0.8, zeilen, pt))
        elif typ == OBJEKTE:
            pt = SCHRIFT[OBJEKTE]
            zeilen = []
            for z in objekt_zeilen(auswahl, int(e.get("zeilen") or 6)):
                zeilen += umbrechen(z, innen, pt)
            if zeilen:
                ergebnis.append(Baustein(OBJEKTE, len(zeilen) * zeilenhoehe_mm(pt) + 0.8, zeilen, pt))
    return ergebnis


def textblock_hoehe(bausteine: list[Baustein]) -> float:
    return sum(b.hoehe_mm for b in bausteine) + 2 * PAD_MM if bausteine else 0.0


def werte(auswahl: Auswahl, blatt: Blatt | None, filter_text: str, ersteller: str, stichtag: date) -> dict[str, Any]:
    ha = (sum(float(o.get("flaeche_gis_m2") or 0) for o in auswahl.pachtflaechen)
          + sum(float(o.get("amtlicheflaeche") or 0) for o in auswahl.flurstuecke)) / 10000.0
    return {
        "datum": stichtag.strftime("%d.%m.%Y"),
        "massstab": fmt_massstab(blatt.massstab) if blatt else "",
        "format": blatt.format_text if blatt else "",
        "filter": filter_text or "–",
        "inhalt": inhalt_text(auswahl),
        "anzahl_pachtflaechen": len(auswahl.pachtflaechen),
        "anzahl_flurstuecke": len(auswahl.flurstuecke),
        "flaeche_ha": fmt_zahl(ha, 2),
        "gemarkungen": gemarkungen_text(auswahl),
        "ersteller": ersteller or "–",
    }


# --- Layout ------------------------------------------------------------------------------------------------------
@dataclass
class Kartenkopie:
    """Alles, was für das Layout nötig ist."""

    auswahl: Auswahl
    blatt: Blatt
    bausteine: list[Baustein]
    umrisse: list[dict[str, Any]]
    beschriften: bool = True
