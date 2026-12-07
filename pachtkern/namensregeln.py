# -*- coding: utf-8 -*-
"""
Regelwerk für das Erkennen von Pächtern in Dokumenten (Vertragsscan, Dokumentenordner, Dokumentprüfung) –
ohne Datenbank, direkt testbar.

Aus einem Parteiblock – den Zeilen zwischen „und“ und „– nachstehend Pächter genannt –“ bzw. hinter „Pächter:“ –
macht `zerlege()` eine `Partei` mit Name bzw. Bezeichnung, Vorname, Anrede, Anschrift, Ansprechpartner und Art
(Person, Firma, Verein, Einrichtung, Betrieb). Die Regeln:

1. **Kein Name** sind Artikel, Anreden, Füll- und Rollenwörter („der“, „Firma“, „vertreten durch“, „Pächter“ …).
   Ein Name besteht nie nur aus solchen Wörtern; „der Firma“ leitet lediglich die Bezeichnung der nächsten Zeile ein.
2. **Firmen** erkennt man an der Rechtsform (GmbH, AG, GbR, KG, OHG, UG, eG, e. K., GmbH & Co. KG …).
3. **Vereine** erkennt man an „e. V.“ oder an Bezeichnungen wie Musikverein, Sportverein, TSV, Narrenzunft.
4. **Einrichtungen** der öffentlichen Hand und der Kirchen: Freiwillige Feuerwehr, Gemeinde, Kirchengemeinde,
   Zweckverband, Schule, Kindergarten, Forstamt …
5. **Betriebe** der Land- und Forstwirtschaft: Hof, Landwirtschaftsbetrieb, Agrar, Gärtnerei, Schäferei, Weingut …
6. **Ansprechpartner** stehen hinter „Ansprechpartner:“, „vertreten durch“, „z. Hd.“, „Inhaber“, „Vorsitzender“ … –
   sie sind nicht der Pächter, werden aber festgehalten. Steht neben einer Organisation eine Person ohne solches
   Kennwort, gilt sie ebenfalls als Ansprechpartner.
7. **Personen**: „Vorname Nachname“, „Nachname, Vorname“, Adelsprädikate (von, van der, zu) gehören zum Nachnamen,
   akademische Titel zur Anrede, „Eheleute Hans und Maria Muster“ bleibt beisammen.

Die eingebauten Listen lassen sich in den Stammdaten (Seite „Namenserkennung“) um eigene Einträge ergänzen
(Einstellung `namenserkennung.regeln`); `Regeln.aus_einstellung()` führt beides zusammen.
"""

from dataclasses import dataclass, field
import json
import re

KEY_REGELN = "namenserkennung.regeln"
PERSON, FIRMA, VEREIN, EINRICHTUNG, BETRIEB = "PERSON", "FIRMA", "VEREIN", "EINRICHTUNG", "BETRIEB"
ART_TEXT = {PERSON: "Person", FIRMA: "Firma", VEREIN: "Verein", EINRICHTUNG: "Einrichtung", BETRIEB: "Betrieb", "": "–"}

#: Kategorien, die der Benutzer ergänzen kann: Schlüssel -> (Titel, Erklärung)
KATEGORIEN = {
    "kein_name": ("Kein Name", "Wörter und Wendungen, die für sich nie ein Pächtername sind (Artikel, Anreden, "
                               "Füllwörter). Eine Zeile, die nur daraus besteht, wird übergangen."),
    "rechtsformen": ("Rechtsformen und Firmenzusätze", "Kürzel, an denen eine Firma zu erkennen ist – die Zeile mit "
                                                       "dem Kürzel ist der Firmenname."),
    "organisationen": ("Vereine, Einrichtungen und Betriebe", "Bezeichnungen, an denen ein Verein, eine öffentliche "
                                                             "Einrichtung oder ein Betrieb zu erkennen ist – auch als "
                                                             "Wortteil (z. B. „verein“ in „Musikverein“)."),
    "ansprechpartner": ("Kennwörter für Ansprechpartner", "Wendungen, hinter denen ein Ansprechpartner bzw. Vertreter "
                                                          "steht – er ist nicht der Pächter."),
}

# --- eingebautes Regelwerk ---------------------------------------------------
KEIN_NAME = (
    # Artikel und Pronomen
    "der", "die", "das", "dem", "den", "des", "ein", "eine", "einem", "einen", "einer", "eines", "dieser", "diese",
    "dieses", "deren", "dessen", "ihr", "ihre", "sein", "seine",
    # Anreden und Rollen
    "herr", "herrn", "frau", "frl", "fräulein", "firma", "fa", "familie", "eheleute", "ehepaar", "ehegatten",
    "geschwister", "erbengemeinschaft nach", "pächter", "pächterin", "verpächter", "verpächterin", "mieter", "mieterin",
    "nutzer", "nutzerin", "eigentümer", "eigentümerin", "vertragspartner", "vertragspartnerin", "partei",
    "antragsteller", "antragstellerin", "bewirtschafter", "bewirtschafterin",
    # Füllwörter und Wendungen
    "und", "oder", "sowie", "bzw", "zwischen", "mit", "an", "von", "zu", "für", "in", "im", "bei", "nach", "aus",
    "nachstehend", "nachfolgend", "genannt", "im folgenden", "kurz", "nämlich", "hier", "handelnd durch",
    "vertreten durch", "diese vertreten durch", "dieser vertreten durch", "wohnhaft", "wohnhaft in", "geboren",
    "geb", "anschrift", "adresse", "name", "vorname", "nachname", "unbekannt", "n n", "nn", "siehe oben", "s o",
    "wie oben", "dto", "ohne", "keine angabe", "k a",
)
#: Anreden (kleingeschrieben, ohne Punkt) -> gespeicherte Anrede
ANREDEN = {
    "herr": "Herr", "herrn": "Herr", "frau": "Frau", "frl": "Frau", "fräulein": "Frau", "firma": "Firma", "fa": "Firma",
    "familie": "Familie", "eheleute": "Eheleute", "ehepaar": "Eheleute", "ehegatten": "Eheleute",
    "geschwister": "Geschwister", "verein": "Verein",
}
TITEL = ("dr", "dr.", "prof", "prof.", "dipl.-ing.", "dipl.-ing", "dipl. ing.", "dipl.-landw.", "dipl.-kfm.", "ing.",
         "mag.", "med.", "jur.", "rer.", "nat.", "agr.", "h.c.", "b.sc.", "m.sc.", "b.a.", "m.a.")
ADELSPRAEDIKATE = ("von", "vom", "van", "de", "del", "della", "di", "du", "la", "le", "zu", "zur", "zum", "ten", "ter",
                   "freiherr", "freifrau", "graf", "gräfin", "baron", "baronin", "der", "den", "und")
RECHTSFORMEN = (
    "GmbH & Co. KG", "GmbH & Co KG", "GmbH und Co. KG", "GmbH & Co. KGaA", "GmbH & Co. OHG", "UG & Co. KG",
    "AG & Co. KG", "UG (haftungsbeschränkt)", "PartG mbB", "PartGmbB", "gGmbH", "gAG", "gUG", "GmbH", "mbH", "AG",
    "KGaA", "KG", "OHG", "oHG", "GbR", "GdbR", "BGB-Gesellschaft", "Gesellschaft bürgerlichen Rechts", "UG", "SE", "eG",
    "e.G.", "eGmbH", "e. K.", "e.K.", "e.Kfm.", "e. Kfm.", "e.Kfr.", "Inh.", "PartG", "Ltd.", "Limited", "Inc.", "S.A.",
    "B.V.", "Co. KG", "& Co.", "& Söhne", "& Sohn", "und Söhne", "und Sohn", "Gebr.", "Gebrüder", "Nachf.", "AöR",
    "A.ö.R.", "KdöR", "K.d.ö.R.", "Aktiengesellschaft", "Kommanditgesellschaft", "Handelsgesellschaft",
    "Holding", "Verwaltungs-GmbH", "Beteiligungs-GmbH", "Stiftung & Co. KG",
)
VEREINE = (
    "e. V.", "e.V.", "eV", "e. V", "r. V.", "eingetragener Verein", "Verein", "verein", "Vereinigung", "Club", "club",
    "Klub", "TSV", "TV", "TuS", "TSG", "SV", "SC", "SG", "SpVgg", "FC", "FV", "VfB", "VfL", "VfR", "ASV", "RSV", "MTV",
    "DJK", "BSV", "Schützengilde", "Schützengesellschaft", "Narrenzunft", "Zunft", "Karnevalsgesellschaft",
    "Faschingsgesellschaft", "Gesangverein", "Liederkranz", "Chor", "Kapelle", "Musikkapelle", "Stadtkapelle",
    "Posaunenchor", "Spielmannszug", "Fanfarenzug", "Albverein", "Schwarzwaldverein", "Alpenverein", "Wanderfreunde",
    "Naturfreunde", "Gartenfreunde", "Siedlergemeinschaft", "Siedlerbund", "Kleingärtner", "Kleingartenanlage",
    "Obst- und Gartenbauverein", "Imker", "Kleintierzüchter", "Geflügelzüchter", "Kaninchenzüchter", "Reit- und Fahrverein",
    "Reitergruppe", "Hundefreunde", "Hundesportverein", "Angelfreunde", "Anglerverein", "Fischerei", "Sportfreunde",
    "Sportgemeinschaft", "Turngemeinde", "Turnerbund", "Skizunft", "Tennisclub", "Golfclub", "Motorsportclub",
    "Modellflug", "Flugsportgruppe", "Landfrauen", "Landjugend", "Bürgerverein", "Heimatbund", "Förderkreis",
    "Freundeskreis", "Initiative", "Interessengemeinschaft", "Arbeitsgemeinschaft", "Ortsgruppe", "Ortsverband",
    "Kreisverband", "Landesverband", "Bezirksverband", "NABU", "Naturschutzbund", "BUND", "Bund für Umwelt",
    "LBV", "DRK", "Rotes Kreuz", "DLRG", "THW", "Malteser", "Johanniter", "Caritas", "Diakonie", "Lebenshilfe", "AWO",
    "Arbeiterwohlfahrt", "VdK", "Pfadfinder", "CVJM", "Kolping", "Jugendring", "Tafel",
)
EINRICHTUNGEN = (
    "Freiwillige Feuerwehr", "Feuerwehr", "Jugendfeuerwehr", "Gemeinde", "Stadt", "Markt", "Ortsgemeinde",
    "Verbandsgemeinde", "Samtgemeinde", "Stadtverwaltung", "Gemeindeverwaltung", "Ortschaftsverwaltung", "Landkreis",
    "Kreis", "Landratsamt", "Regierungspräsidium", "Land Baden-Württemberg", "Freistaat", "Bundesrepublik", "Bund",
    "Bundesanstalt", "Bundesforst", "Landesbetrieb", "Forstamt", "Forstverwaltung", "ForstBW", "Staatsforst",
    "Straßenbauamt", "Straßenmeisterei", "Wasserwirtschaftsamt", "Vermessungsamt", "Liegenschaftsamt", "Bauhof",
    "Stadtwerke", "Gemeindewerke", "Eigenbetrieb", "Zweckverband", "Abwasserzweckverband", "Wasserverband",
    "Wasserversorgung", "Wasser- und Bodenverband", "Bodenverband", "Abwasserverband", "Deichverband",
    "Unterhaltungsverband", "Planungsverband", "Verwaltungsgemeinschaft", "Teilnehmergemeinschaft",
    "Flurbereinigung", "Jagdgenossenschaft", "Jagdgemeinschaft", "Jagdgesellschaft", "Hegering", "Realgemeinde",
    "Realgenossenschaft", "Forstbetriebsgemeinschaft", "Waldgenossenschaft", "Weidegenossenschaft", "Genossenschaft",
    "Kirchengemeinde", "Kirchenpflege", "Kirchenstiftung", "Pfarramt", "Pfarrei", "Pfarrgemeinde", "Kirche",
    "Evangelische", "Katholische", "Ev.", "Kath.", "Diözese", "Bistum", "Landeskirche", "Kloster", "Stift", "Stiftung",
    "Schule", "Grundschule", "Gymnasium", "Realschule", "Gemeinschaftsschule", "Berufsschule", "Hochschule",
    "Universität", "Kindergarten", "Kindertagesstätte", "Kita", "Jugendhaus", "Jugendzentrum", "Volkshochschule",
    "Bücherei", "Museum", "Krankenhaus", "Klinikum", "Pflegeheim", "Seniorenheim", "Sparkasse", "Volksbank",
    "Raiffeisenbank", "Bundeswehr", "Polizei", "Bahn", "Netze BW", "Netzbetreiber", "Telekom",
)
BETRIEBE = (
    "Hof", "hof", "Gut", "Hofgut", "Landgut", "Rittergut", "Domäne", "Landwirtschaft", "Landwirtschaftsbetrieb",
    "Landwirtschaftlicher Betrieb", "Agrar", "Agrarbetrieb", "Agrargesellschaft", "Agrargenossenschaft",
    "Betriebsgemeinschaft", "Betriebsgesellschaft", "Betrieb", "Erbengemeinschaft", "Erbengem.",
    "Eigentümergemeinschaft", "Grundstücksgemeinschaft", "Bruchteilsgemeinschaft", "Hofgemeinschaft",
    "Gärtnerei", "Baumschule", "Gartenbau", "Obstbau", "Obsthof", "Weingut", "Weinbau", "Winzergenossenschaft",
    "Schäferei", "Imkerei", "Fischzucht", "Forstbetrieb", "Sägewerk", "Mühle", "Molkerei", "Milchviehbetrieb",
    "Geflügelhof", "Pferdehof", "Reiterhof", "Reitstall", "Gestüt", "Biogas", "Bioenergie", "Solarpark", "Windpark",
    "Maschinenring", "Lohnunternehmen", "Kieswerk", "Steinbruch", "Bauunternehmen", "Bauunternehmung", "Autohaus",
    "Gasthaus", "Gasthof", "Campingplatz", "Wohnbau", "Wohnungsbau", "Immobilien", "Grundstücksverwaltung",
    "Handwerksbetrieb", "Metzgerei", "Bäckerei", "Schreinerei", "Zimmerei",
)
ANSPRECHPARTNER = (
    "Ansprechpartner", "Ansprechpartnerin", "Ansprechperson", "Kontakt", "Kontaktperson", "vertreten durch",
    "diese vertreten durch", "dieser vertreten durch", "vertr. d.", "vertr. durch", "v. d.", "vertretungsberechtigt",
    "handelnd durch", "gesetzlich vertreten durch", "z. Hd.", "z. H.", "z.Hd.", "zu Händen", "zu Hd.", "c/o", "i. V.",
    "i. A.", "Inhaber", "Inhaberin", "Inh.", "Geschäftsführer", "Geschäftsführerin", "Geschäftsführung",
    "Betriebsleiter", "Betriebsleiterin", "Gesellschafter", "Gesellschafterin", "Vorstand", "Vorständin",
    "Vorsitzender", "Vorsitzende", "1. Vorsitzender", "1. Vorsitzende", "2. Vorsitzender", "Vorstandsvorsitzender",
    "Kommandant", "Kommandantin", "Abteilungskommandant", "Bürgermeister", "Bürgermeisterin", "Ortsvorsteher",
    "Ortsvorsteherin", "Pfarrer", "Pfarrerin", "Kirchenpfleger", "Kirchenpflegerin", "Schulleiter", "Schulleiterin",
    "Leiter", "Leiterin", "Kassier", "Kassierer", "Schriftführer", "Bevollmächtigter", "Bevollmächtigte", "Verwalter",
    "Verwalterin", "Sachbearbeiter", "Sachbearbeiterin",
)
#: Zeilen, die weder Name noch Anschrift sind
_NEBENANGABEN = re.compile(
    r"^(?:geb\.|geboren|wohnhaft|tel\b|telefon|mobil|fax|e-?mail|iban|bic|bank|konto|steuer|ust|st\.?-?nr|kunden|"
    r"partei-?nr|betriebs|hrb|hra|amtsgericht|registergericht|handelsregister|vereinsregister|www\.|http)", re.I)
#: Zusätze einer Organisation (gehören zur Bezeichnung, sind kein Ansprechpartner)
_ZUSATZ = re.compile(r"^(?:Abteilung|Abt\.|Amt\b|Referat|Sachgebiet|Fachbereich|Fachdienst|Dezernat|Ortsteil|OT\b|"
                     r"Ortsgruppe|Ortsverband|Ortsverein|Niederlassung|Zweigstelle|Filiale|Standort|Bezirk|Sektion|"
                     r"Sparte|Löschzug|Einsatzabteilung|Jugendabteilung)", re.I)
_POSTFACH = re.compile(r"^Postfach\s+[\d\s]+$", re.I)
_STRASSE = re.compile(r"[A-ZÄÖÜ][\wäöüß.'-]*(?:\s[\wäöüß.'-]+){0,3}\s\d{1,4}\s?[a-zA-Z]?(?:\s?[-/]\s?\d{1,4}\s?[a-zA-Z]?)?")
_PLZ_ORT = re.compile(r"\b(?:D-)?(\d{5})\s+([A-ZÄÖÜ][\wäöüß.-]*(?:\s[\wäöüß().-]+){0,3})")
_BETRIEBSNR = re.compile(r"Betriebs\s?-?(?:nummer|nr\.?)\s*:?\s*([\d][\d\s-]{5,}\d)", re.I)


def _klein(text: str) -> str:
    """Vergleichsform: klein, ohne Punkte und überzählige Leerzeichen."""
    return re.sub(r"\s+", " ", re.sub(r"[.,;:()\"„“”'’]+", " ", (text or "").casefold())).strip()


def _muster(begriffe, wortteil: bool = False) -> re.Pattern:
    """Alternativen-Muster: längste zuerst; Punkte und Leerzeichen dürfen fehlen („e.V.“, „e. V.“, „eV“)."""
    teile = []
    for b in sorted({b.strip() for b in begriffe if b and b.strip()}, key=len, reverse=True):
        m = re.escape(b)
        m = re.sub(r"\\\.\\? ?", r"\\.?\\s?", m)          # „e. V.“ = „e.V.“ = „e V“
        m = m.replace(r"\ ", r"\s+")
        teile.append(m)
    if not teile:
        return re.compile(r"(?!x)x")
    rand_l = r"" if wortteil else r"(?<![\wäöüß])"
    rand_r = r"" if wortteil else r"(?![\wäöüß])"
    return re.compile(rand_l + "(?:" + "|".join(teile) + ")" + rand_r, re.I)


@dataclass
class Partei:
    anrede: str = ""
    vorname: str = ""
    nachname_oder_firma: str = ""
    strasse_hausnr: str = ""
    plz: str = ""
    ort: str = ""
    betriebsnummer_lw: str = ""
    roh: str = ""
    ansprechpartner: str = ""
    art: str = ""  # PERSON, FIRMA, VEREIN, EINRICHTUNG, BETRIEB
    #: weitere Bezeichnungen im Block (z. B. der Betrieb hinter einer zuerst genannten Person) – für den Abgleich
    weitere_namen: list = field(default_factory=list)

    @property
    def anzeigename(self) -> str:
        return ", ".join(t for t in (self.nachname_oder_firma, self.vorname) if t)


@dataclass
class Regeln:
    """Eingebautes Regelwerk plus eigene Einträge aus den Stammdaten."""

    kein_name: tuple = KEIN_NAME
    rechtsformen: tuple = RECHTSFORMEN
    vereine: tuple = VEREINE
    einrichtungen: tuple = EINRICHTUNGEN
    betriebe: tuple = BETRIEBE
    ansprechpartner: tuple = ANSPRECHPARTNER
    eigene_organisationen: tuple = ()
    _cache: dict = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def aus_einstellung(cls, wert: str | dict | None) -> "Regeln":
        """Regelwerk mit den eigenen Einträgen aus `namenserkennung.regeln` (JSON je Kategorie eine Liste)."""
        eigene = eigene_regeln(wert)
        return cls(
            kein_name=KEIN_NAME + tuple(eigene["kein_name"]),
            rechtsformen=RECHTSFORMEN + tuple(eigene["rechtsformen"]),
            ansprechpartner=ANSPRECHPARTNER + tuple(eigene["ansprechpartner"]),
            eigene_organisationen=tuple(eigene["organisationen"]),
        )

    def _re(self, name: str, begriffe, wortteil: bool = False) -> re.Pattern:
        if name not in self._cache:
            self._cache[name] = _muster(begriffe, wortteil)
        return self._cache[name]

    @property
    def _stopp(self) -> set[str]:
        if "stopp" not in self._cache:
            self._cache["stopp"] = {_klein(b) for b in self.kein_name}
        return self._cache["stopp"]

    # --- Einzelregeln ------------------------------------------------------
    def art(self, text: str) -> str:
        """FIRMA, VEREIN, EINRICHTUNG, BETRIEB oder „“ – woran die Bezeichnung zu erkennen ist."""
        if not text:
            return ""
        if re.search(r"(?<![\wäöüß])e\.?\s?V\.?(?![\wäöüß])", text) or self._re("vereine", self.vereine).search(text) \
                or re.search(r"verein\b|club\b|zunft\b|chor\b", text, re.I):
            return VEREIN
        if self._re("rechtsformen", self.rechtsformen).search(text):
            return FIRMA
        if self._re("einrichtungen", self.einrichtungen).search(text) \
                or re.search(r"(verband|amt|schule|gemeinde|genossenschaft|stiftung|feuerwehr|verwaltung)\b", text, re.I):
            return EINRICHTUNG
        if self._re("betriebe", self.betriebe).search(text) or re.search(
                r"(hof|gut|betrieb|gärtnerei|gesellschaft|gemeinschaft|werk|bau|handel|technik|service)\b", text, re.I):
            return BETRIEB
        if self.eigene_organisationen and self._re("eigene", self.eigene_organisationen, wortteil=True).search(text):
            return EINRICHTUNG
        return ""

    def ist_name(self, text: str) -> bool:
        """Kann der Text ein Pächtername sein? Nicht, wenn er nur aus Artikeln, Anreden und Füllwörtern besteht,
        keine Buchstaben enthält oder ein Satzfragment aus dem Vertrag ist."""
        t = _klein(text)
        if not t or len(t) > 120 or not re.search(r"[a-zäöüß]{2}", t):
            return False
        if t in self._stopp or re.search(r"§|nachstehend|nachfolgend|genannt\b|verpachtet|vertrag\b", t):
            return False
        rest = [w for w in t.split() if w not in self._stopp and w not in TITEL and not w.isdigit()]
        return any(len(re.sub(r"[^a-zäöüß]", "", w)) >= 2 for w in rest)

    def ohne_einleitung(self, zeile: str) -> tuple[str, str]:
        """(Anrede, Rest): Artikel und Anrede am Zeilenanfang abtrennen – „der Firma Müller GmbH“ -> („Firma“, „Müller GmbH“);
        Titel wandern zur Anrede."""
        rest, anrede = zeile.strip(" ,;:-–"), ""
        while True:
            m = re.match(r"([\wäöüÄÖÜß]+\.?)(?:\s+|$)", rest)
            if not m:
                break
            wort = m.group(1).rstrip(".").casefold()
            if wort in ANREDEN and not anrede:
                anrede = ANREDEN[wort]
            elif wort in ("der", "die", "das", "dem", "den", "des", "an", "und", "sowie", "zwischen", "mit") and not anrede:
                pass
            elif m.group(1).casefold() in TITEL or wort in ("dr", "prof"):
                anrede = (anrede + " " + m.group(1) + ("" if m.group(1).endswith(".") else ".")).strip()
            else:
                break
            rest = rest[m.end():]
        return anrede, rest.strip(" ,;:-–")

    def ansprechpartner_aus(self, zeile: str) -> str | None:
        """Name hinter einem Kennwort für Ansprechpartner; „“ wenn das Kennwort allein steht; None ohne Kennwort."""
        if "ap_zeile" not in self._cache:
            self._cache["ap_zeile"] = re.compile(
                r"\s*(?:" + self._re("ansprechpartner", self.ansprechpartner).pattern + r")\s*(?:in)?\s*[:.]?\s*(.*)$", re.I)
            # weitere Funktionsbezeichnungen davor, auch gebeugt („den 1. Vorsitzenden“, „des Geschäftsführers“)
            self._cache["ap_kennwort"] = re.compile(
                r"(?:\d\.\s*)?(?<![\wäöüß])(?:"
                + self._re("ansprechpartner_teil", self.ansprechpartner, wortteil=True).pattern
                + r")[a-zäöüß]{0,3}(?:\s*[:.]\s*|\s+)", re.I)
        m = self._cache["ap_zeile"].match(zeile.strip())
        if not m:
            return None
        name = m.group(1)
        kennwort = self._cache["ap_kennwort"]
        for _ in range(4):  # „den 1. Vorsitzenden Herrn Peter Kleinmuster“ -> „Peter Kleinmuster“
            name = self.ohne_einleitung(name)[1]
            k = kennwort.match(name)
            if not k or not k.group(0).strip():
                break
            name = name[k.end():]
        name = re.split(r",|\bund\b(?=\s+(?:Herrn?|Frau)\b)", name)[0].strip() if name else ""
        return name if self.ist_name(name) or not name else ""

    def vergleichsform(self, name: str) -> str:
        """Name ohne Rechtsform, Anrede und Füllwörter – „Müller Agrar GmbH & Co. KG“ -> „müller agrar“."""
        t = self._re("rechtsformen", self.rechtsformen).sub(" ", name or "")
        t = re.sub(r"(?<![\wäöüß])e\.?\s?V\.?(?![\wäöüß])", " ", t)
        worte = [w for w in _klein(t).replace("&", " ").split() if w not in self._stopp and w not in TITEL]
        return " ".join(worte)

    # --- Parteiblock zerlegen ------------------------------------------------
    def zerlege(self, block: str) -> Partei:
        """Parteiblock (Name, Anschrift, ggf. Ansprechpartner und Betriebsnummer) in Felder zerlegen."""
        p = Partei(roh=(block or "").strip())
        text = re.sub(r"\s*[(\[]?\s*(?:Pächter|Verpächter)\w*\s*[)\]]?\s*$", "", p.roh, flags=re.I)
        m = _BETRIEBSNR.search(text)
        if m:
            p.betriebsnummer_lw = re.sub(r"\s+", "", m.group(1))
            text = text[:m.start()] + text[m.end():]
        m = _PLZ_ORT.search(text)
        if m:
            p.plz, p.ort = m.group(1), m.group(2).strip(" ,.")
            text = text[:m.start()] + "\n" + text[m.end():]
        kandidaten: list[tuple[str, str]] = []  # (Anrede, Text)
        erwartet_ansprechpartner = False
        for zeile in text.split("\n"):
            zeile = zeile.strip(" ,;")
            if not zeile:
                continue
            ap = self.ansprechpartner_aus(zeile)
            if ap is not None:  # ganze Zeile gehört zum Ansprechpartner (auch mit Komma)
                if ap and not p.ansprechpartner:
                    p.ansprechpartner = ap
                erwartet_ansprechpartner = not ap
                continue
            for teil in self._teile(zeile):
                if _NEBENANGABEN.match(teil):
                    continue
                if not p.strasse_hausnr and (_POSTFACH.match(teil) or (_STRASSE.fullmatch(teil) and not self.art(teil))):
                    p.strasse_hausnr = teil
                    continue
                if _ZUSATZ.match(teil):  # „Abteilung Nord“ gehört zur Bezeichnung davor
                    if kandidaten:
                        kandidaten[-1] = (kandidaten[-1][0], f"{kandidaten[-1][1]}, {teil}")
                    continue
                ap = self.ansprechpartner_aus(teil)
                if ap is not None:
                    if ap and not p.ansprechpartner:
                        p.ansprechpartner = ap
                    erwartet_ansprechpartner = not ap
                    continue
                anrede, rest = self.ohne_einleitung(teil)
                if erwartet_ansprechpartner and rest and not self.art(rest):
                    p.ansprechpartner, erwartet_ansprechpartner = rest, False
                    continue
                if not rest:  # „der Firma“, „Herrn“ – leitet nur die nächste Zeile ein
                    if anrede and not p.anrede:
                        p.anrede = anrede
                    continue
                if not self.ist_name(rest):
                    continue
                kandidaten.append((anrede, rest))
        self._benenne(p, kandidaten)
        return p

    def _teile(self, zeile: str) -> list[str]:
        """Zeile an Kommas trennen – außer das Komma gehört zu einer Rechtsform oder zu „Nachname, Vorname“ (das
        entscheidet `_benenne`)."""
        return [t.strip(" ;") for t in zeile.split(",") if t.strip(" ;")]

    def _benenne(self, p: Partei, kandidaten: list[tuple[str, str]]) -> None:
        if not kandidaten:
            return
        # 1. Organisation: die Zeile mit Rechtsform, „e. V.“, Einrichtung oder Betrieb – bzw. hinter „Firma“
        org = next((i for i, (a, t) in enumerate(kandidaten) if self.art(t)), None)
        if org is None and (p.anrede in ("Firma", "Verein") or kandidaten[0][0] in ("Firma", "Verein")):
            org = 0
        # Steht zuerst eine Person und erst danach ein Betrieb („Exempel, Martin / Hofgut Exempelhof GbR“), ist die
        # Person der Pächter; der Betrieb bleibt als weitere Bezeichnung für den Abgleich erhalten
        if org and p.anrede not in ("Firma", "Verein") and self._wie_person(kandidaten[0][1], ein_wort=True):
            p.weitere_namen = [t for _a, t in kandidaten[org:] if self.art(t)]
            kandidaten = kandidaten[:org]
            org = None
        if org is not None:
            anrede, name = kandidaten[org]
            p.nachname_oder_firma = name
            p.art = self.art(name) or (VEREIN if "Verein" in (anrede, p.anrede) else FIRMA)
            # Anrede „Firma“ nur bei Firmen bzw. wenn sie dasteht; „Herr/Frau“ gehört zum Ansprechpartner
            ausdruecklich = "Firma" in (anrede, p.anrede)
            p.anrede = "Firma" if p.art == FIRMA or ausdruecklich else ""
            # eine Person daneben ist der Ansprechpartner
            for i, (_a, t) in enumerate(kandidaten):
                if i != org and not p.ansprechpartner and self._wie_person(t):
                    p.ansprechpartner = t
            return
        # 2. Person
        anrede, erste = kandidaten[0]
        p.anrede = anrede or p.anrede
        p.art = PERSON
        zweite = kandidaten[1][1] if len(kandidaten) > 1 else ""
        if zweite and " " not in erste and self._wie_vorname(zweite) and not kandidaten[1][0]:
            p.nachname_oder_firma, p.vorname = erste, zweite  # „Mustermann, Max“
            return
        worte = erste.split()
        if len(worte) == 1:
            p.nachname_oder_firma = erste
            return
        # Nachname = letztes Wort samt vorangestellter Adelsprädikate („von der Heide“)
        i = len(worte) - 1
        while i > 1 and worte[i - 1].casefold() in ADELSPRAEDIKATE and worte[i - 1].casefold() != "und":
            i -= 1
        if i > 0 and worte[i - 1].casefold() in ADELSPRAEDIKATE and worte[i - 1].casefold() not in ("und", "der", "den") \
                and i - 1 > 0:
            i -= 1
        p.vorname, p.nachname_oder_firma = " ".join(worte[:i]), " ".join(worte[i:])

    @staticmethod
    def _wie_vorname(text: str) -> bool:
        return bool(re.fullmatch(r"[A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:und\s)?[A-ZÄÖÜ][\wäöüß.-]+){0,2}", text))

    def _wie_person(self, text: str, ein_wort: bool = False) -> bool:
        """Sieht der Text wie ein Personenname aus (zwei bis vier Wörter, mit `ein_wort` auch nur der Nachname)?"""
        return not self.art(text) and bool(re.fullmatch(
            r"[A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:von|van|de|zu|der|den|und)?\s?[A-ZÄÖÜ]?[\wäöüß.-]+){%d,3}" % (0 if ein_wort else 1),
            text)) and not re.search(r"\d", text)


def eigene_regeln(wert: str | dict | None) -> dict[str, list[str]]:
    """Eigene Einträge je Kategorie aus der Einstellung (fehlerhafte Werte ergeben leere Listen)."""
    daten = wert
    if isinstance(wert, str):
        try:
            daten = json.loads(wert) if wert.strip() else {}
        except ValueError:
            daten = {}
    daten = daten if isinstance(daten, dict) else {}
    ergebnis = {}
    for k in KATEGORIEN:
        liste = daten.get(k) if isinstance(daten.get(k), list) else []
        ergebnis[k] = list(dict.fromkeys(str(x).strip() for x in liste if str(x).strip()))
    return ergebnis


def eingebaut(kategorie: str) -> list[str]:
    """Eingebaute Einträge einer Kategorie (zur Anzeige in den Stammdaten)."""
    return {"kein_name": list(KEIN_NAME), "rechtsformen": list(RECHTSFORMEN),
            "organisationen": list(VEREINE) + list(EINRICHTUNGEN) + list(BETRIEBE),
            "ansprechpartner": list(ANSPRECHPARTNER)}[kategorie]


STANDARD = Regeln()
