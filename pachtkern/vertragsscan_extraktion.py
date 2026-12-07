# -*- coding: utf-8 -*-
"""
Erkennung der wichtigsten Vertragsdaten aus dem Text eingescannter Pachtverträge (Issue #22).

Die Verträge folgen keiner einheitlichen Vorlage. Die Erkennung arbeitet daher ohne
Formularwissen mit Schlüsselwörtern und Mustern („Pächter“, „Gemarkung … Flur … Flurstück“,
Datums- und Eurobeträge …) und toleriert typische OCR-Fehler (z. B. „Flurstiick“, fehlende
Umlaute). Jedes Ergebnis trägt eine Sicherheit und die Fundstelle; übernommen wird nur, was
der Nutzer im Prüfdialog bestätigt.

Reines Python (ohne QGIS/DB) – vollständig per Unittest prüfbar.
"""

from dataclasses import asdict, dataclass
from datetime import date, timedelta
import re
from typing import Any

import numpy as np

from . import namensregeln as regelwerk

ERKANNT = "erkannt"
UNSICHER = "unsicher"
FEHLT = "fehlt"


@dataclass
class Feld:
    wert: Any = None
    sicherheit: str = FEHLT
    seite: int | None = None
    beleg: str = ""

    @property
    def gefunden(self) -> bool:
        return self.sicherheit != FEHLT


#: Partei und Regelwerk der Namenserkennung (core/namensregeln.py)
Partei = regelwerk.Partei


@dataclass
class FlurstueckAngabe:
    zaehler: int
    nenner: int | None = None
    flur: int | None = None
    gemarkung: str = ""            # Name oder Nummer, wie im Vertrag angegeben
    flaeche_m2: float | None = None
    seite: int | None = None
    beleg: str = ""

    @property
    def nummer(self) -> str:
        return f"{self.zaehler}/{self.nenner}" if self.nenner else str(self.zaehler)

    @property
    def bezeichnung(self) -> str:
        teile = []
        if self.gemarkung:
            teile.append(f"Gemarkung {self.gemarkung}")
        if self.flur is not None:
            teile.append(f"Flur {self.flur}")
        teile.append(f"Flst. {self.nummer}")
        return ", ".join(teile)


# ---------------------------------------------------------------------------
# Normalisierung & Grundmuster
# ---------------------------------------------------------------------------
_U = r"(?:ü|ue|u|ii|ű|û)"          # OCR-tolerantes „ü“
_A = r"(?:ä|ae|a|á)"
PAECHTER = rf"P{_A}chter(?:in)?"
VERPAECHTER = rf"Verp{_A}chter(?:in)?"
FLURSTUECK = rf"(?:Flurst{_U}cks?(?:e|en)?(?:\s*-?\s*(?:Nr\.?|Nummer|nummern|Nrn\.?))?|Flst\.?\s*(?:-?\s*Nr\.?)?|Fl\.\s?st\.?)"

MONATE = {
    "januar": 1, "jänner": 1, "februar": 2, "märz": 3, "maerz": 3, "marz": 3, "april": 4, "mai": 5,
    "juni": 6, "juli": 7, "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}
ZAHLWORTE = {
    "ein": 1, "einen": 1, "eine": 1, "einem": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "fuenf": 5,
    "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12,
    "fünfzehn": 15, "zwanzig": 20,
}
DATUM = r"(\d{1,2})\s?\.\s?(\d{1,2})\s?\.\s?(\d{4}|\d{2})\b"
DATUM_LANG = r"(\d{1,2})\.?\s+(" + "|".join(MONATE) + r")\s+(\d{4})"
BETRAG = r"(\d{1,3}(?:[.\s]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"
WAEHRUNG = r"(?:€|EUR\b|Euro\b|DM\b)"
ZAHL = r"(\d{1,2}|" + "|".join(ZAHLWORTE) + r")"


def normalisiere(text: str) -> str:
    # Zeilenenden vereinheitlichen: pypdfium2 liefert die Textebene mit \r\n
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ").replace("ﬁ", "fi").replace("ﬂ", "fl")
    text = re.sub(r"[‐‑‒–—]", "-", text)
    text = re.sub(r"[„“”«»]", '"', text)
    text = re.sub(r"[‚‘’`´]", "'", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r" *\n *", "\n", text)


def parse_datum(s: str) -> date | None:
    m = re.search(DATUM, s)
    if m:
        t, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.search(DATUM_LANG, s, re.IGNORECASE)
        if not m:
            return None
        t, mo, j = int(m.group(1)), MONATE[m.group(2).lower()], int(m.group(3))
    if j < 100:
        j += 2000 if j < 50 else 1900
    try:
        return date(j, mo, t)
    except ValueError:
        return None


def parse_betrag(s: str) -> float | None:
    s = re.sub(r"[.\s](?=\d{3}\b)", "", s.strip())
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def parse_zahl(s: str) -> int | None:
    s = s.strip().lower()
    return int(s) if s.isdigit() else ZAHLWORTE.get(s)


def flaeche_m2(wert: str, einheit: str) -> float | None:
    zahl = parse_betrag(wert)
    if zahl is None:
        return None
    einheit = einheit.lower()
    if einheit == "ha":
        return round(zahl * 10000, 2)
    if einheit == "a":
        return round(zahl * 100, 2)
    return zahl


def _beleg(text: str, start: int, ende: int, rand: int = 40) -> str:
    return re.sub(r"\s+", " ", text[max(0, start - rand):min(len(text), ende + rand)]).strip()


# ---------------------------------------------------------------------------
# Erkennung
# ---------------------------------------------------------------------------
class VertragsExtraktor:
    """Erkennt Vertragsdaten in den Seitentexten (Index 0 = Seite 1)."""

    def __init__(self, seiten_texte: list[str], regeln: regelwerk.Regeln | None = None):
        self.seiten = [normalisiere(t) for t in seiten_texte]
        #: Regelwerk der Namenserkennung (eingebaut plus eigene Einträge aus den Stammdaten)
        self.regeln = regeln or regelwerk.STANDARD

    # --- Suchhilfen --------------------------------------------------------
    def _suche(self, muster: str, flags=re.IGNORECASE):
        """Erster Treffer über alle Seiten -> (Match, Seite, Seitentext) oder None."""
        for nr, text in enumerate(self.seiten, start=1):
            m = re.search(muster, text, flags)
            if m:
                return m, nr, text
        return None

    def _alle(self, muster: str, flags=re.IGNORECASE):
        for nr, text in enumerate(self.seiten, start=1):
            for m in re.finditer(muster, text, flags):
                yield m, nr, text

    def _feld(self, treffer, wert, sicherheit=ERKANNT) -> Feld:
        m, nr, text = treffer
        return Feld(wert, sicherheit, nr, _beleg(text, m.start(), m.end()))

    # --- Ergebnis ----------------------------------------------------------
    def extrahiere(self) -> dict[str, Feld]:
        felder: dict[str, Feld] = {}
        felder["verpaechter"], felder["paechter"] = self.parteien()
        felder["flurstuecke"] = self.flurstuecke()
        felder["vertragsart"] = self.vertragsart()
        felder["nutzungsart"] = self.nutzungsart()
        beginn, ende, unbefristet = self.laufzeit()
        felder["pachtbeginn"], felder["pachtende"], felder["unbefristet"] = beginn, ende, unbefristet
        felder["pachtzins"] = self.pachtzins()
        felder["zahlungsweise"] = self.zahlungsweise()
        felder["faelligkeitstag"] = self.faelligkeit()
        felder["kuendigungsfrist_monate"] = self.kuendigungsfrist()
        felder["auto_verlaengerung_jahre"] = self.verlaengerung()
        felder["vertragsnummer"] = self.vertragsnummer()
        felder["aktenzeichen"] = self.aktenzeichen()
        felder["vertragsdatum"] = self.vertragsdatum()
        felder["flaeche_gesamt_m2"] = self.gesamtflaeche()
        felder["besondere_vereinbarungen"] = self.besondere_vereinbarungen()
        return felder

    # --- Parteien ----------------------------------------------------------
    def parteien(self) -> tuple[Feld, Feld]:
        verp, paechter = Feld(), Feld()
        # a) Etikettform „Verpächter: …“ / „Pächter: …“ am Zeilenanfang
        for rolle, muster in (("V", VERPAECHTER), ("P", PAECHTER)):
            t = self._suche(rf"^(?:der |die )?{muster}\s*:\s*(.+(?:\n(?!\s*\n)(?!.*:\s*$).+){{0,5}})", re.IGNORECASE | re.MULTILINE)
            if t and not re.match(r"\s*$", t[0].group(1)):
                block = _block_bis_leerzeile(t[0].group(1))
                if rolle == "V":
                    verp = self._feld(t, _verpaechter_name(block))
                else:
                    paechter = self._feld(t, parse_partei(block, self.regeln))
        if verp.gefunden and paechter.gefunden:
            return verp, paechter
        # b) Blockform „zwischen … – nachstehend Verpächter genannt – und … – Pächter genannt –“
        marker = re.compile(
            rf"(?:[-(]\s*)?(?:nachstehend|nachfolgend|im\s+folgenden|im\s+weiteren|kurz)?[^\n]{{0,25}}?"
            rf"\"?\s*\(?\s*({VERPAECHTER}|{PAECHTER})\s*\)?\"?\s*(?:genannt)?\s*[-)]?",
            re.IGNORECASE,
        )
        for nr, text in enumerate(self.seiten[:2], start=1):
            start = re.search(r"\bzwischen\b", text, re.IGNORECASE)
            if not start:
                continue
            pos = start.end()
            for m in marker.finditer(text, pos):
                vor = text[pos:m.start()]
                # Marker nur werten, wenn davor ein echter Parteiblock steht
                if len(vor.strip()) < 4 or not re.search(r"(nachstehend|nachfolgend|folgenden|weiteren|genannt|\(\s*\w+\s*\))",
                                                          m.group(0), re.IGNORECASE):
                    continue
                block = re.sub(r"^\s*(und|sowie)\b", "", vor.strip(), flags=re.IGNORECASE).strip(" ,\n-")
                rolle = m.group(1).lower()
                if rolle.startswith("verp") and not verp.gefunden:
                    verp = Feld(_verpaechter_name(block), ERKANNT, nr, _beleg(text, m.start() - len(vor), m.end(), 0))
                elif not rolle.startswith("verp") and not paechter.gefunden:
                    paechter = Feld(parse_partei(block, self.regeln), ERKANNT, nr, _beleg(text, m.start() - len(vor), m.end(), 0))
                pos = m.end()
                if verp.gefunden and paechter.gefunden:
                    break
            if verp.gefunden or paechter.gefunden:
                break
        if paechter.gefunden and not paechter.wert.nachname_oder_firma:
            paechter.sicherheit = UNSICHER
        if verp.gefunden and not re.search(r"Gemeinde|Stadt|Kommune|Landkreis|Kreis|Amt|Verband", verp.wert or "", re.I):
            verp.sicherheit = UNSICHER
        return verp, paechter

    # --- Flurstücke --------------------------------------------------------
    def flurstuecke(self) -> Feld:
        gefunden: list[FlurstueckAngabe] = []
        schluessel: set[tuple] = set()

        def add(a: FlurstueckAngabe):
            key = (a.gemarkung.lower(), a.flur, a.zaehler, a.nenner)
            if key not in schluessel:
                schluessel.add(key)
                gefunden.append(a)

        nummer = r"\d{1,5}(?:\s?/\s?\d{1,4})?"
        liste = rf"({nummer}(?:\s*(?:,|und|u\.|sowie|&)\s*{nummer})*)"
        for m, nr, text in self._alle(rf"{FLURSTUECK}\s*:?\s*{liste}"):
            davor = text[max(0, m.start() - 160):m.start()]
            danach = text[m.end():m.end() + 80]
            gem = _letzter(rf"Gemarkung\s*:?\s*([A-ZÄÖÜ0-9][\wäöüß-]*(?:\s(?!Flur\b)[A-ZÄÖÜ][\wäöüß-]+)?)", davor)
            flur = _letzter(r"\bFlur\s*(?:Nr\.?\s*)?:?\s*(\d{1,3})\b", davor) or _erster(r"^\W{0,5}(?:der\s+)?Flur\s*(\d{1,3})\b", danach)
            gem = gem or _erster(r"^[^\n]{0,30}?Gemarkung\s*:?\s*([A-ZÄÖÜ0-9][\wäöüß-]*(?:\s(?!Flur\b|in\b)[A-ZÄÖÜ][\wäöüß-]+)?)", danach)
            umfeld = re.split(rf"\n|{FLURSTUECK}", danach, maxsplit=1, flags=re.I)[0]
            fl = re.search(r"(?:ca\.\s*)?\b([\d.]+(?:,\d+)?)\s*(ha|m²|m2|qm|a)\b", umfeld, re.I)
            nummern = re.findall(nummer, m.group(1))
            for i, n in enumerate(nummern):
                z, _, nn = n.replace(" ", "").partition("/")
                add(FlurstueckAngabe(
                    zaehler=int(z), nenner=int(nn) if nn else None, flur=int(flur) if flur else None,
                    gemarkung=(gem or "").strip(), seite=nr, beleg=_beleg(text, m.start(), m.end()),
                    flaeche_m2=flaeche_m2(fl.group(1), fl.group(2)) if fl and len(nummern) == 1 else None,
                ))
        # Tabellenform: Kopfzeile mit Gemarkung/Flur/Flurstück, darunter Zeilen
        for nr, text in enumerate(self.seiten, start=1):
            zeilen = text.splitlines()
            for i, kopf in enumerate(zeilen):
                if not (re.search(r"Flur\b", kopf, re.I) and re.search(rf"{FLURSTUECK}", kopf, re.I)):
                    continue
                for zeile in zeilen[i + 1:i + 40]:
                    t = re.match(
                        rf"^\s*(?:\d+\s*[.)]\s+)?([A-ZÄÖÜ][\wäöüß-]*(?:\s[A-ZÄÖÜ][\wäöüß-]+)?|\d{{3,4}})?\s*[|;]?\s*(\d{{1,3}})\s*[|;]?\s+({nummer})"
                        r"(?:\s*[|;]?\s*([\d.]+(?:,\d+)?)\s*(ha|m²|m2|qm|a)?)?\s*$",
                        zeile,
                    )
                    if not t:
                        if zeile.strip():
                            break
                        continue
                    z, _, nn = t.group(3).replace(" ", "").partition("/")
                    fl = flaeche_m2(t.group(4), t.group(5) or "m²") if t.group(4) else None
                    add(FlurstueckAngabe(int(z), int(nn) if nn else None, int(t.group(2)), (t.group(1) or "").strip(),
                                         fl, nr, zeile.strip()))
        if not gefunden:
            return Feld([], FEHLT)
        sicher = ERKANNT if all(a.gemarkung or a.flur is not None for a in gefunden) else UNSICHER
        return Feld(gefunden, sicher, gefunden[0].seite, "; ".join(a.bezeichnung for a in gefunden))

    # --- Vertragsart & Nutzung ---------------------------------------------
    def vertragsart(self) -> Feld:
        regeln = [
            ("KLEINGARTEN", r"Kleingarten|Kleing(?:ä|a)rtner|Grabeland"),
            ("JAGDPACHT", r"Jagdpacht|Jagdbezirk|Jagdaus(?:ü|u)bung"),
            ("GESTATTUNG", r"Gestattung"),
            ("LANDPACHT", rf"Landpacht|landwirtschaftlich|Ackerland|Gr{_U}nland|Wiese"),
        ]
        for code, muster in regeln:
            t = self._suche(muster)
            if t:
                sicher = ERKANNT if code != "LANDPACHT" or re.search("Landpacht", t[0].group(0), re.I) else UNSICHER
                return self._feld(t, code, sicher)
        t = self._suche(r"Pachtvertrag")
        return self._feld(t, "LANDPACHT", UNSICHER) if t else Feld()

    def nutzungsart(self) -> Feld:
        regeln = [
            ("GRUENLAND", rf"Gr{_U}nland|Wiese|Weide|M{_A}hweide"),
            ("ACKER", r"Acker(?:land|fläche|flache|bau)?\b"),
            ("GARTEN", r"Garten(?:land)?\b|Grabeland|Kleingarten"),
            ("OBSTBAU", r"Obst(?:bau|wiese|plantage|bäume|baume)|Streuobst"),
        ]
        zaehler = {code: sum(1 for _ in self._alle(muster)) for code, muster in regeln}
        code = max(zaehler, key=zaehler.get)
        if not zaehler[code]:
            return Feld()
        t = self._suche(dict(regeln)[code])
        eindeutig = sorted(zaehler.values())[-2] == 0
        return self._feld(t, code, ERKANNT if eindeutig else UNSICHER)

    # --- Laufzeit ----------------------------------------------------------
    def laufzeit(self) -> tuple[Feld, Feld, Feld]:
        beginn = ende = Feld()
        unbefristet = Feld(False)
        datum = rf"(?:{DATUM}|{DATUM_LANG})"
        t = self._suche(
            rf"(?:Pacht(?:verh(?:ä|a)ltnis|zeit|vertrag|dauer)?|Vertrag|Laufzeit)[^.\n]{{0,60}}?"
            rf"\b(?:vom|von|ab(?:\s+dem)?)\s+(?P<von>{datum})\s*(?:bis(?:\s+(?:zum|einschl(?:ießlich|\.)))?|-)\s*(?P<bis>{datum})"
        )
        if t:
            beginn = self._feld(t, parse_datum(t[0].group("von")))
            ende = self._feld(t, parse_datum(t[0].group("bis")))
        if not beginn.gefunden:
            t = (self._suche(rf"(?:Pacht(?:verh(?:ä|a)ltnis|zeit|vertrag)?|Vertrag)\b[^.]{{0,80}}?\bbeginnt\s+(?:am|mit\s+(?:dem|Wirkung\s+vom)|zum)\s+({datum})")
                 or self._suche(rf"(?:Pachtbeginn|Vertragsbeginn|Beginn\s+der\s+Pacht(?:zeit)?|Pachtzeit\s+beginnt)\s*:?\s*(?:am|ist\s+der)?\s*({datum})"))
            if t:
                beginn = self._feld(t, parse_datum(t[0].group(1)))
        if not ende.gefunden:
            t = (self._suche(rf"(?:endet|Pachtende|Vertragsende|Ende\s+der\s+Pacht(?:zeit)?)\s*:?\s*(?:am|mit\s+(?:dem|Ablauf\s+des))?\s*({datum})"))
            if t:
                ende = self._feld(t, parse_datum(t[0].group(1)))
        t = self._suche(r"auf\s+unbestimmte\s+Zeit|unbefristet")
        if t and not ende.gefunden:
            unbefristet = self._feld(t, True)
        if not ende.gefunden and beginn.gefunden and beginn.wert:
            t = self._suche(rf"(?:Dauer|Zeit|Laufzeit)\s+von\s+{ZAHL}\s+(?:Pacht)?jahren", re.I)
            if t and parse_zahl(t[0].group(1)):
                b = beginn.wert
                try:
                    e = date(b.year + parse_zahl(t[0].group(1)), b.month, b.day) - timedelta(days=1)
                    ende = self._feld(t, e, UNSICHER)
                except ValueError:
                    pass
        return beginn, ende, unbefristet

    # --- Pachtzins ---------------------------------------------------------
    def pachtzins(self) -> Feld:
        bezug_regeln = [
            ("HA", r"^\W{0,3}(?:je|pro|/|für\s+(?:den|einen|1))\s*(?:ha\b|Hektar)"),
            ("AR", r"^\W{0,3}(?:je|pro|/)\s*(?:a\b|Ar\b)"),
            ("QM", r"^\W{0,3}(?:je|pro|/)\s*(?:m²|m2|qm|Quadratmeter)"),
        ]
        for m, nr, text in self._alle(rf"Pacht(?:zins|preis|entgelt|betrag)?|Entgelt|Pacht\s+betr(?:ä|a)gt"):
            fenster = text[m.end():m.end() + 220]
            b = re.search(rf"(?:{WAEHRUNG}\s*{BETRAG}|{BETRAG}\s*{WAEHRUNG})", fenster)
            if not b:
                continue
            betrag = parse_betrag(b.group(1) or b.group(2))
            if not betrag:
                continue
            danach = fenster[b.end():b.end() + 40]
            bezug = next((code for code, muster in bezug_regeln if re.search(muster, danach, re.I)), "JAHR")
            sicher = ERKANNT if re.search(r"zins|preis|betr(?:ä|a)gt|jährlich|jaehrlich", m.group(0) + fenster[:b.start()], re.I) else UNSICHER
            return Feld({"betrag": betrag, "bezug": bezug}, sicher, nr, _beleg(text, m.start(), m.end() + b.end()))
        return Feld()

    def zahlungsweise(self) -> Feld:
        regeln = [
            ("HALBJAEHRLICH", r"halbj(?:ä|a)hrlich"),
            ("QUARTALSWEISE", r"viertelj(?:ä|a)hrlich|quartalsweise|vierteljährig"),
            ("MONATLICH", r"monatlich"),
            ("JAEHRLICH", r"(?<!halb)(?<!viertel)j(?:ä|a)hrlich|im\s+Voraus\s+f(?:ü|u)r\s+das\s+Pachtjahr"),
        ]
        for code, muster in regeln:
            t = self._suche(rf"(?:zahl|entricht|fällig|faellig|Pacht)[^.]{{0,120}}?\b{muster}|\b{muster}[^.]{{0,80}}?(?:zahl|entricht|fällig|faellig)")
            if t:
                return self._feld(t, code)
        return Feld()

    def faelligkeit(self) -> Feld:
        t = self._suche(r"(?:f(?:ä|a)llig|zu\s+(?:zahlen|entrichten)|zahlbar)[^.]{0,60}?(?:am|zum|bis\s+(?:zum|spätestens)|jeweils\s+(?:am|zum))\s+(\d{1,2})\s?\.\s?(\d{1,2})\s?\.(?!\s?\d)")
        if t:
            return self._feld(t, f"{int(t[0].group(1)):02d}.{int(t[0].group(2)):02d}.")
        t = self._suche(r"(?:am|zum)\s+(\d{1,2})\s?\.\s?(\d{1,2})\s?\.(?!\s?\d)(?:\s+und\s+(\d{1,2})\s?\.\s?(\d{1,2})\s?\.(?!\s?\d))?"
                        r"[^§]{0,60}?(?:zu\s+(?:zahlen|entrichten|leisten)|f(?:ä|a)llig|zahlbar)")
        if t:
            m = t[0]
            termine = [f"{int(m.group(i)):02d}.{int(m.group(i + 1)):02d}." for i in (1, 3) if m.group(i)]
            return self._feld(t, "/".join(termine))
        t = self._suche(r"(?:f(?:ä|a)llig|zu\s+(?:zahlen|entrichten)|zahlbar)[^.]{0,60}?(?:am|zum)\s+(\d{1,2})\.\s*(" + "|".join(MONATE) + r")\b")
        if t:
            return self._feld(t, f"{int(t[0].group(1)):02d}.{MONATE[t[0].group(2).lower()]:02d}.")
        return Feld()

    def kuendigungsfrist(self) -> Feld:
        t = (self._suche(rf"K(?:ü|u|ii)ndigungsfrist[^.]{{0,60}}?{ZAHL}\s+Monat")
             or self._suche(rf"k(?:ü|u|ii)ndig[^.]{{0,120}}?(?:Frist\s+von|mit\s+einer\s+Frist\s+von|unter\s+Einhaltung\s+einer\s+Frist\s+von)?\s*{ZAHL}\s+Monat")
             or self._suche(rf"Frist\s+von\s+{ZAHL}\s+Monat[^.]{{0,80}}?k(?:ü|u|ii)ndig"))
        if t:
            return self._feld(t, parse_zahl(t[0].group(1)))
        t = (self._suche(rf"K(?:ü|u|ii)ndigungsfrist[^.]{{0,60}}?{ZAHL}\s+Jahr")
             or self._suche(rf"{ZAHL}\s+Jahr\w*\s+vor\s+(?:Ablauf|Ende)[^.]{{0,60}}?(?:ge)?k(?:ü|u|ii)ndig"))
        if t:
            return self._feld(t, 12 * (parse_zahl(t[0].group(1)) or 1))
        t = self._suche(rf"{ZAHL}\s+Monat\w*\s+vor\s+(?:Ablauf|Ende)[^.]{{0,60}}?(?:ge)?k(?:ü|u|ii)ndig")
        if t:
            return self._feld(t, parse_zahl(t[0].group(1)))
        return Feld()

    def verlaengerung(self) -> Feld:
        t = self._suche(rf"verl(?:ä|a)ngert\s+sich[^.]{{0,80}}?(?:um\s+)?(?:je(?:weils)?\s+)?{ZAHL}\s+(?:weiteres?\s+)?(?:Pacht)?jahr")
        if t:
            return self._feld(t, parse_zahl(t[0].group(1)))
        t = self._suche(r"keine\s+(?:stillschweigende\s+)?Verl(?:ä|a)ngerung|verlängert\s+sich\s+nicht")
        return self._feld(t, 0) if t else Feld()

    # --- Kennungen & Datum -------------------------------------------------
    def vertragsnummer(self) -> Feld:
        t = self._suche(r"(?:Vertrags\s?-?\s?(?:Nr|nummer)\.?|Pachtvertrag\s+Nr\.?|Vertrag\s+Nr\.?)\s*:?\s*([A-Z0-9][A-Z0-9./-]{2,})", re.I)
        return self._feld(t, t[0].group(1).strip(".")) if t else Feld()

    def aktenzeichen(self) -> Feld:
        t = self._suche(r"(?:Az\.|Aktenzeichen|Gesch(?:ä|a)ftszeichen)\s*:?\s*([\w][\w./-]*(?:\s?[-/]\s?[\w.]+)*)")
        return self._feld(t, t[0].group(1).strip(".")) if t else Feld()

    def vertragsdatum(self) -> Feld:
        letzter = None
        for m, nr, text in self._alle(rf"([A-ZÄÖÜ][\wäöüß.-]+(?:\s[a-zäöü]+\s[A-ZÄÖÜ][\wäöüß-]+)?),\s*(?:den\s+|am\s+)?({DATUM}|{DATUM_LANG})", 0):
            letzter = (m, nr, text)
        if letzter:
            return self._feld(letzter, parse_datum(letzter[0].group(2)), UNSICHER if len(self.seiten) > 1 and letzter[1] == 1 else ERKANNT)
        return Feld()

    def gesamtflaeche(self) -> Feld:
        t = self._suche(r"(?:Gesamtfl(?:ä|a)che|Pachtfl(?:ä|a)che|Gr(?:ö|o)(?:ß|ss|B)e)\s*(?:von|:|beträgt|insgesamt)?\s*(?:ca\.\s*)?([\d.]+(?:,\d+)?)\s*(ha|m²|m2|qm|a)\b")
        return self._feld(t, flaeche_m2(t[0].group(1), t[0].group(2))) if t else Feld()

    def besondere_vereinbarungen(self) -> Feld:
        t = self._suche(r"(?:Besondere|Sonstige|Zus(?:ä|a)tzliche)\s+(?:Vereinbarungen|Bestimmungen|Auflagen)\s*:?\s*\n?(.+?)(?=\n\s*§|\n\s*\n\s*\n|\n[A-ZÄÖÜ][\wäöüß-]+,\s*(?:den\s+)?\d|\Z)",
                        re.IGNORECASE | re.DOTALL)
        if not t:
            return Feld()
        text = re.sub(r"[ \t]*\n[ \t]*", "\n", t[0].group(1)).strip()[:1500]
        return self._feld(t, text, UNSICHER) if text else Feld()


def extrahiere(seiten_texte: list[str], regeln: regelwerk.Regeln | None = None) -> dict[str, Feld]:
    return VertragsExtraktor(seiten_texte, regeln).extrahiere()


def felder_als_json(felder: dict[str, Feld]) -> dict[str, Any]:
    """Serialisierbare Form für dokument.metadaten."""
    def wert(v):
        if isinstance(v, date):
            return v.isoformat()
        if isinstance(v, (Partei, FlurstueckAngabe)):
            return {k: wert(x) for k, x in asdict(v).items()}
        if isinstance(v, list):
            return [wert(x) for x in v]
        if isinstance(v, dict):
            return {k: wert(x) for k, x in v.items()}
        return v

    return {k: {"wert": wert(f.wert), "sicherheit": f.sicherheit, "seite": f.seite, "beleg": f.beleg}
            for k, f in felder.items()}


# ---------------------------------------------------------------------------
# Parteiblöcke
# ---------------------------------------------------------------------------
def _block_bis_leerzeile(text: str) -> str:
    return text.split("\n\n")[0].strip()


def _verpaechter_name(block: str) -> str:
    zeile = re.split(r"\n|,", block.strip())[0]
    return re.sub(r"^(?:der|die|das|dem)\s+", "", zeile.strip(), flags=re.I).strip(" ,")


def parse_partei(block: str, regeln: regelwerk.Regeln | None = None) -> Partei:
    """Zerlegt einen Parteiblock (Name, Anschrift, Ansprechpartner, ggf. Betriebsnummer) nach dem Regelwerk der
    Namenserkennung in Felder."""
    text = re.sub(r"^\s*(?:und|sowie|zwischen)\s+", "", (block or "").strip(), flags=re.I)
    return (regeln or regelwerk.STANDARD).zerlege(text)


# ---------------------------------------------------------------------------
# Unterschriften (Heuristik auf dem Seitenbild)
# ---------------------------------------------------------------------------
UNTERSCHRIFT_MM2 = 12.0   # Tintenfläche (mm²) im Unterschriftsbereich, ab der eine Unterschrift angenommen wird


def pruefe_unterschriften(seiten) -> dict[str, Feld]:
    """
    Schätzt je Rolle („paechter“, „verpaechter“), ob eine Unterschrift vorhanden ist.
    Gesucht wird auf den letzten Seiten das letzte Vorkommen der Rollenbezeichnung; im Bereich
    darüber (bzw. rechts daneben) wird die Tintenfläche gemessen – ohne erkannten Text, ohne
    Unterschriftslinie und begrenzt durch eine benachbarte Rollenbezeichnung. Das Ergebnis ist
    immer nur ein Vorschlag; eindeutige Fälle gelten als ERKANNT, Grenzfälle als UNSICHER.
    """
    ergebnis = {"paechter": Feld(), "verpaechter": Feld()}
    muster = {"verpaechter": rf"^\W*{VERPAECHTER}\W*$", "paechter": rf"^\W*{PAECHTER}\W*$"}
    for seite in reversed(seiten):
        if seite.bild is None or not seite.woerter:
            continue
        labels = {rolle: [w for w in seite.woerter if re.match(m, w.text, re.I)] for rolle, m in muster.items()}
        alle_labels = [w for ws in labels.values() for w in ws]
        for rolle, kandidaten in labels.items():
            if ergebnis[rolle].gefunden or not kandidaten:
                continue
            label = max(kandidaten, key=lambda w: w.y)
            tinte = _tinte_um_label(seite.bild, seite.woerter, label, alle_labels, seite.dpi)
            vorhanden = tinte >= UNTERSCHRIFT_MM2
            eindeutig = tinte >= 2 * UNTERSCHRIFT_MM2 or tinte < UNTERSCHRIFT_MM2 / 3
            ergebnis[rolle] = Feld(vorhanden, ERKANNT if eindeutig else UNSICHER, seite.nr,
                                   f"Tintenfläche {tinte:.1f} mm² bei „{label.text}“")
        if all(f.gefunden for f in ergebnis.values()):
            break
    return ergebnis


def _tinte_um_label(bild: np.ndarray, woerter, label, alle_labels, dpi: int) -> float:
    """Größte Tintenfläche (mm²) über bzw. rechts neben der Rollenbezeichnung."""
    mm = dpi / 25.4
    h, w = bild.shape
    rechts_grenze = min((o.x - 3 * mm for o in alle_labels
                         if o is not label and o.x > label.x and abs(o.y - label.y) < 3 * label.h), default=w)
    bereiche = [
        # über dem Label (Unterschrift über der Linie, Rollenbezeichnung darunter)
        (label.x - 10 * mm, label.y - 28 * mm, label.x + label.w + 45 * mm, label.y - 0.5 * mm),
        # rechts neben dem Label („Pächter: ________“)
        (label.x + label.w + 2 * mm, label.y - 10 * mm, label.x + label.w + 85 * mm, label.y + label.h + 3 * mm),
    ]
    besten = 0.0
    for x0, y0, x1, y1 in bereiche:
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = int(min(w, x1, rechts_grenze)), min(h, int(y1))
        if x1 - x0 < 10 or y1 - y0 < 10:
            continue
        dunkel = bild[y0:y1, x0:x1] < 128
        # sicher erkannten Text ausblenden (Ort/Datum, Namen in Druckschrift)
        for wort in woerter:
            if wort is label or wort.konfidenz < 60:
                continue
            ax0, ay0 = max(wort.x - 2, x0), max(wort.y - 2, y0)
            ax1, ay1 = min(wort.x + wort.w + 2, x1), min(wort.y + wort.h + 2, y1)
            if ax1 > ax0 and ay1 > ay0:
                dunkel[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] = False
        # Linien (Unterschriftslinie, Rahmen) ausblenden: Zeilen/Spalten mit sehr hohem Schwarzanteil
        dunkel[dunkel.mean(axis=1) > 0.4, :] = False
        dunkel[:, dunkel.mean(axis=0) > 0.6] = False
        besten = max(besten, float(dunkel.sum()) / (mm * mm))
    return besten


# ---------------------------------------------------------------------------
# kleine Helfer
# ---------------------------------------------------------------------------
def _letzter(muster: str, text: str) -> str | None:
    treffer = list(re.finditer(muster, text))
    return treffer[-1].group(1) if treffer else None


def _erster(muster: str, text: str) -> str | None:
    m = re.search(muster, text, re.I)
    return m.group(1) if m else None
