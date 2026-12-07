# -*- coding: utf-8 -*-
"""
Satz von Vertragstexten (Issue #152, Teil 1) – ohne Datenbank, direkt testbar:

- Platzhalter «Gruppe.Feld» (z. B. «Pächter.Name», «Flurstücke.Tabelle») werden aus einem Werte-Dict ersetzt.
  Fehlende Werte erscheinen als „…………“ und werden gemeldet. «Flurstücke.Tabelle» allein in einem Absatz wird
  durch eine Tabelle ersetzt, im Fließtext durch eine Aufzählung.
- Ein Vertragstext besteht aus Abschnitten (Titel, Nummerierung „§ n“, HTML-Inhalt aus dem Editor) und einem
  Seitenlayout (Ränder, Kopf- und Fußzeile, Briefbogen auf Seite 1, Unterschriftenblock, Anlagenverzeichnis).
- Ausgabe als HTML (Vorschau/Editor), PDF (Endfassung, mit Kopf-/Fußzeile und „Seite x von y“) und ODT
  (Weiterbearbeitung in LibreOffice/Word; Kopf- und Fußzeile übernimmt ODT nicht).
"""

from dataclasses import dataclass, field
import html
import re
from typing import Any

# Qt wird erst in den Satzfunktionen (_dokument, pdf, odt) geladen: Platzhalter, Layout und Zahlenformat bleiben so
# ohne QGIS nutzbar, etwa für Schemapflege und Web-Anwendung (#271).

#: «Gruppe.Feld» – Buchstaben (auch Umlaute), Ziffern; Gruppe und Feld durch Punkt getrennt
PLATZHALTER_RE = re.compile(r"«([A-Za-zÄÖÜäöüß]+)\.([A-Za-zÄÖÜäöüß0-9]+)»")
FEHLT = "…………"
#: Layout-Einheit: QTextDocument wird mit 96 dpi gesetzt und auf die PDF-Auflösung skaliert
LAYOUT_DPI = 96

#: Platzhalter, die der Editor anbietet: (Schlüssel, Beschreibung); Gruppen in dieser Reihenfolge
PLATZHALTER: list[tuple[str, str]] = [
    ("Vertrag.Nummer", "Vertragsnummer"),
    ("Vertrag.Art", "Vertragsart (Bezeichnung)"),
    ("Vertrag.Pachtbeginn", "Pachtbeginn (TT.MM.JJJJ)"),
    ("Vertrag.Pachtende", "Pachtende bzw. „unbefristet“"),
    ("Vertrag.Kündigungsfrist", "Kündigungsfrist in Monaten"),
    ("Vertrag.Verlängerung", "automatische Verlängerung in Jahren"),
    ("Vertrag.Zahlungsweise", "Zahlungsweise"),
    ("Vertrag.Jahrespacht", "Jahrespacht in Euro"),
    ("Vertrag.Aktenzeichen", "Aktenzeichen"),
    ("Vertrag.Vereinbarungen", "besondere Vereinbarungen aus dem Vertrag"),
    ("Pächter.Name", "Name bzw. Firma, Vorname"),
    ("Pächter.Anrede", "Anrede"),
    ("Pächter.Straße", "Straße und Hausnummer"),
    ("Pächter.Ort", "PLZ und Ort"),
    ("Pächter.Anschrift", "Straße, PLZ und Ort"),
    ("Pächter.Betriebsnummer", "landwirtschaftliche Betriebsnummer"),
    ("Pächter.Nummer", "Partei-Nr."),
    ("Verpächter.Name", "Name der Gemeinde (Stammdaten)"),
    ("Verpächter.Anschrift", "Anschrift der Gemeinde (Stammdaten)"),
    ("Verpächter.Ort", "Ort der Gemeinde (für „Ort, Datum“)"),
    ("Verpächter.Vertreten", "„vertreten durch …“ (Stammdaten)"),
    ("Fläche.ha", "verpachtete Fläche in ha"),
    ("Fläche.m2", "verpachtete Fläche in m²"),
    ("Flurstücke.Anzahl", "Zahl der Flurstücke"),
    ("Flurstücke.Liste", "Flurstücke als Aufzählung"),
    ("Flurstücke.Tabelle", "Flurstücke als Tabelle (Gemarkung, Flur, Flurstück, Fläche, verpachtet)"),
    ("Datum.Heute", "heutiges Datum"),
    ("Bild.Logo", "Logo aus den Stammdaten"),
    ("Bild.Lageplan", "Lageplan des Vertrags (erstes Blatt)"),
    ("Seite.Nummer", "Seitenzahl (nur Kopf-/Fußzeile)"),
    ("Seite.Anzahl", "Seitenzahl gesamt (nur Kopf-/Fußzeile)"),
]

#: Bereiche, in denen ein Editor Platzhalter anbietet: Vertragstext bzw. Kopf-/Fußzeile
BEREICH_TEXT, BEREICH_KOPF_FUSS = "text", "kopf_fuss"
#: Platzhalter, die nur in Kopf- und Fußzeile einen Wert bekommen
NUR_KOPF_FUSS = frozenset({"Seite.Nummer", "Seite.Anzahl"})
#: Platzhalter, die nicht als Text eingesetzt werden (Bild, Tabelle, Seitenzahl)
KEIN_TEXTWERT = frozenset({"Bild.Logo", "Bild.Lageplan", "Flurstücke.Tabelle"}) | NUR_KOPF_FUSS
_BESCHREIBUNG = dict(PLATZHALTER)


def beschreibung(schluessel: str) -> str | None:
    """Beschreibung eines bekannten Platzhalters, sonst None."""
    return _BESCHREIBUNG.get(schluessel)


def gruppen() -> list[tuple[str, list[tuple[str, str]]]]:
    """Platzhalter nach Gruppe (Reihenfolge wie PLATZHALTER): [(Gruppe, [(Schlüssel, Beschreibung), …]), …]."""
    out: dict[str, list[tuple[str, str]]] = {}
    for schluessel, text in PLATZHALTER:
        out.setdefault(schluessel.split(".")[0], []).append((schluessel, text))
    return list(out.items())


def zulaessig(schluessel: str, bereich: str = BEREICH_TEXT) -> bool:
    """Bekannter Platzhalter, der in diesem Bereich einen Wert bekommt."""
    if schluessel not in _BESCHREIBUNG:
        return False
    return bereich == BEREICH_KOPF_FUSS or schluessel not in NUR_KOPF_FUSS


def problem(schluessel: str, bereich: str = BEREICH_TEXT) -> str | None:
    """Warum ein Platzhalter hier nicht passt (unbekannt bzw. nur Kopf-/Fußzeile), sonst None."""
    if schluessel not in _BESCHREIBUNG:
        return f"«{schluessel}» ist kein bekannter Platzhalter – er erscheint im Vertrag als „{FEHLT}“."
    if not zulaessig(schluessel, bereich):
        return f"«{schluessel}» bekommt nur in Kopf- oder Fußzeile einen Wert."
    return None


def probleme_in(text: str, bereich: str = BEREICH_TEXT) -> list[str]:
    """Platzhalter im Text, die unbekannt sind oder in diesem Bereich nicht passen (je einmal, in Textfolge)."""
    return list(dict.fromkeys(s for s in platzhalter_in(text) if problem(s, bereich)))


def suche(begriff: str, bereich: str = BEREICH_TEXT) -> list[tuple[str, str]]:
    """Zulässige Platzhalter, deren Schlüssel oder Beschreibung alle Wörter von `begriff` enthält (ohne Groß-/
    Kleinschreibung); Treffer am Anfang von Gruppe oder Feld zuerst."""
    woerter = [w for w in (begriff or "").casefold().replace("«", " ").replace("»", " ").split() if w]
    treffer = []
    for pos, (schluessel, text) in enumerate(PLATZHALTER):
        if not zulaessig(schluessel, bereich):
            continue
        heu = f"{schluessel} {text}".casefold()
        if all(w in heu for w in woerter):
            teile = schluessel.casefold().split(".")
            vorn = bool(woerter) and any(t.startswith(woerter[0]) for t in teile + [schluessel.casefold()])
            treffer.append((0 if vorn or not woerter else 1, pos, schluessel, text))
    return [(s, t) for _r, _p, s, t in sorted(treffer)]


#: neutrale Musterwerte (Demobestand Musterstadt) für Vorschauen von Vorlagen und Bausteinen
MUSTERWERTE: dict[str, Any] = {
    "Vertrag.Nummer": "PV-2026-001", "Vertrag.Art": "Landpacht", "Vertrag.Pachtbeginn": "01.10.2026",
    "Vertrag.Pachtende": "30.09.2035", "Vertrag.Kündigungsfrist": 12, "Vertrag.Verlängerung": 1,
    "Vertrag.Zahlungsweise": "jährlich", "Vertrag.Jahrespacht": "1.520,00", "Vertrag.Aktenzeichen": "AZ 23.4-001",
    "Vertrag.Vereinbarungen": "Kein Umbruch von Grünland.",
    "Pächter.Name": "Hof Muster GbR", "Pächter.Anrede": "", "Pächter.Straße": "Feldweg 1",
    "Pächter.Ort": "12345 Musterdorf", "Pächter.Anschrift": "Feldweg 1, 12345 Musterdorf",
    "Pächter.Betriebsnummer": "276000000000001", "Pächter.Nummer": "P-2026-001",
    "Verpächter.Name": "Gemeinde Musterstadt", "Verpächter.Anschrift": "Rathausplatz 1, 12345 Musterstadt",
    "Verpächter.Ort": "Musterstadt", "Verpächter.Vertreten": "vertreten durch die Bürgermeisterin",
    "Fläche.ha": "4,0000", "Fläche.m2": "40.000", "Flurstücke.Anzahl": 2,
    "Flurstücke.Liste": "Musterstadt-Nord, Flur 3, Flst. 101; Musterstadt-Nord, Flur 3, Flst. 102",
    "Datum.Heute": "01.09.2026",
    "_flurstuecke": [
        {"gemarkung": "Musterstadt-Nord", "flur": 3, "nummer": "101", "flaeche_m2": 16000, "verpachtet_m2": 16000},
        {"gemarkung": "Musterstadt-Nord", "flur": 3, "nummer": "102", "flaeche_m2": 40000, "verpachtet_m2": 24000},
    ],
}


def standard_layout() -> dict[str, Any]:
    return {
        "rand_links_mm": 25.0, "rand_rechts_mm": 20.0, "rand_oben_mm": 15.0, "rand_unten_mm": 15.0,
        "kopf_hoehe_mm": 18.0, "fuss_hoehe_mm": 12.0,
        "schrift": "Sans Serif", "schriftgroesse": 10.5,
        "kopf_html": '<p align="right">«Bild.Logo»</p>',
        "fuss_html": ('<p align="center" style="font-size:8pt;">Pachtvertrag «Vertrag.Nummer» – '
                      "Seite «Seite.Nummer» von «Seite.Anzahl»</p>"),
        "briefbogen": False,
        "kopf_erste_seite_html": "",
        "unterschrift": True,
        "anlagenverzeichnis": True,
    }


@dataclass
class Abschnitt:
    titel: str
    html: str = ""
    nummeriert: bool = True
    aktiv: bool = True
    herkunft: dict | None = None  # {"baustein_id", "version", "bezeichnung"}


@dataclass
class Satz:
    """Ergebnis: HTML des Rumpfs, Kopf/Fuß-Vorlagen, Layout und fehlende Platzhalter."""
    rumpf_html: str
    layout: dict[str, Any]
    werte: dict[str, Any]
    fehlend: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Platzhalter
# ---------------------------------------------------------------------------
def rumpf(html_text: str) -> str:
    """Inhalt zwischen <body> und </body> (Editor-HTML), sonst der Text selbst."""
    m = re.search(r"<body[^>]*>(.*)</body>", html_text or "", re.S | re.I)
    return (m.group(1) if m else html_text or "").strip()


def platzhalter_in(text: str) -> list[str]:
    return [f"{g}.{f}" for g, f in PLATZHALTER_RE.findall(text or "")]


def _tabelle(flurstuecke: list[dict]) -> str:
    kopf = "".join(f'<th align="{a}" style="padding:2px 6px;">{t}</th>' for t, a in (
        ("Gemarkung", "left"), ("Flur", "right"), ("Flurstück", "left"), ("Fläche (m²)", "right"),
        ("davon verpachtet (m²)", "right")))
    zeilen = "".join(
        "<tr>" + "".join(f'<td align="{a}" style="padding:2px 6px;">{html.escape(str(v))}</td>' for v, a in (
            (f.get("gemarkung") or "", "left"), (f.get("flur") or "", "right"), (f.get("nummer") or "", "left"),
            (_zahl(f.get("flaeche_m2"), 0), "right"), (_zahl(f.get("verpachtet_m2"), 0), "right"))) + "</tr>"
        for f in flurstuecke)
    return (f'<table border="1" cellspacing="0" cellpadding="2" width="100%" style="border-collapse:collapse;">'
            f"<thead><tr>{kopf}</tr></thead><tbody>{zeilen}</tbody></table>")


def _zahl(wert, stellen: int = 2) -> str:
    if wert is None or wert == "":
        return ""
    s = f"{float(wert):,.{stellen}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def ersetzen(text: str, werte: dict[str, Any], fehlend: list[str] | None = None,
             seite: tuple[int, int] | None = None) -> str:
    """Platzhalter im HTML ersetzen. `werte`: Schlüssel → Text (wird maskiert); Schlüssel mit „Bild.“ bzw.
    „Flurstücke.Tabelle“ liefern fertiges HTML. `seite`: (Nummer, Anzahl) für Kopf-/Fußzeile."""
    fehlend = fehlend if fehlend is not None else []
    flst = werte.get("_flurstuecke") or []

    # Tabelle: allein im Absatz -> Tabelle statt Absatz
    text = re.sub(r"<p[^>]*>\s*(?:<span[^>]*>\s*)?«Flurstücke\.Tabelle»\s*(?:</span>\s*)?</p>",
                  lambda _m: _tabelle(flst) if flst else f"<p>{FEHLT}</p>", text or "")

    def ein(m: re.Match) -> str:
        schluessel = f"{m.group(1)}.{m.group(2)}"
        if schluessel == "Seite.Nummer":
            return str(seite[0]) if seite else m.group(0)
        if schluessel == "Seite.Anzahl":
            return str(seite[1]) if seite else m.group(0)
        if schluessel == "Flurstücke.Tabelle":
            return ", ".join(html.escape(f"{f.get('gemarkung')}, Flur {f.get('flur')}, Flst. {f.get('nummer')}")
                             for f in flst) or FEHLT
        wert = werte.get(schluessel)
        if wert is None or wert == "":
            if schluessel not in fehlend:
                fehlend.append(schluessel)
            return FEHLT
        if schluessel.startswith("Bild."):
            return str(wert)  # fertiges <img>
        return html.escape(str(wert)).replace("\n", "<br>")

    return PLATZHALTER_RE.sub(ein, text)


# ---------------------------------------------------------------------------
# Zusammensetzen
# ---------------------------------------------------------------------------
def zusammensetzen(abschnitte: list[Abschnitt], layout: dict[str, Any], werte: dict[str, Any],
                   titel: str = "", anlagen: list[str] | None = None) -> Satz:
    """Abschnitte nummerieren (§ n), Platzhalter ersetzen, Unterschriftenblock und Anlagenverzeichnis anhängen."""
    layout = {**standard_layout(), **(layout or {})}
    fehlend: list[str] = []
    teile = []
    if titel:
        teile.append(f'<h1 align="center">{html.escape(titel)}</h1>')
    nr = 0
    for a in abschnitte:
        if not a.aktiv:
            continue
        if a.titel:
            if a.nummeriert:
                nr += 1
                kopf = f"§ {nr} {html.escape(a.titel)}"
            else:
                kopf = html.escape(a.titel)
            teile.append(f"<h3>{kopf}</h3>")
        teile.append(ersetzen(rumpf(a.html), werte, fehlend))
    if layout.get("unterschrift"):
        ort = html.escape(str(werte.get("Verpächter.Ort") or FEHLT))
        teile.append(
            '<p style="margin-top:28px;"></p>'
            '<table width="100%" cellspacing="0" cellpadding="4"><tr>'
            f'<td width="50%">{ort}, den ____________________</td>'
            f'<td width="50%">{ort}, den ____________________</td></tr>'
            '<tr><td style="padding-top:36px;">_______________________________</td>'
            '<td style="padding-top:36px;">_______________________________</td></tr>'
            f'<tr><td>Verpächter<br>{html.escape(str(werte.get("Verpächter.Name") or ""))}</td>'
            f'<td>Pächter<br>{html.escape(str(werte.get("Pächter.Name") or ""))}</td></tr></table>')
    if layout.get("anlagenverzeichnis") and anlagen:
        teile.append("<h3>Anlagen</h3><ol>" + "".join(f"<li>{html.escape(x)}</li>" for x in anlagen) + "</ol>")
    return Satz("\n".join(teile), layout, werte, fehlend)


def html_dokument(satz: Satz, mit_kopf: bool = True) -> str:
    """Vollständiges HTML (Vorschau): Kopf der ersten Seite, Rumpf, Fußzeile ohne Seitenzahlen."""
    lay = satz.layout
    kopf = lay.get("kopf_erste_seite_html") if lay.get("briefbogen") and lay.get("kopf_erste_seite_html") \
        else lay.get("kopf_html")
    teile = []
    if mit_kopf and kopf:
        teile.append(ersetzen(kopf, satz.werte, []))
    teile.append(satz.rumpf_html)
    return ("<html><head><meta charset='utf-8'></head>"
            f"<body style=\"font-family:'{lay['schrift']}'; font-size:{lay['schriftgroesse']}pt;\">"
            + "\n".join(teile) + "</body></html>")


# ---------------------------------------------------------------------------
# Ausgabe
# ---------------------------------------------------------------------------
def _mm(mm: float) -> float:
    return mm / 25.4 * LAYOUT_DPI


def bild_html(png: bytes, breite_mm: float | None = None, hoehe_mm: float | None = None) -> str:
    """<img> mit eingebettetem PNG (data-URI); Größe in mm (bei 96 dpi Layout)."""
    import base64
    attr = ""
    if breite_mm:
        attr += f' width="{round(_mm(breite_mm))}"'
    if hoehe_mm:
        attr += f' height="{round(_mm(hoehe_mm))}"'
    return f'<img src="data:image/png;base64,{base64.b64encode(png).decode("ascii")}"{attr}>'
