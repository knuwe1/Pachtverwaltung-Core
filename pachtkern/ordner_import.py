# -*- coding: utf-8 -*-
"""
Dokumentenordner verarbeiten: einen Ordner (mit Unterordnern) nach PDF-Dokumenten durchsuchen, jedes Dokument
klassifizieren und die eindeutig klassifizierten automatisch ablegen.

Klassifiziert ist ein Dokument, wenn sich alle drei Angaben **eindeutig** ermitteln lassen:
1. die **Dokumentart** – Pachtvertrag oder sonstiges Dokument,
2. das **Flurstück** (alle genannten Flurstücke müssen im aktuellen ALKIS-Bestand eindeutig sein),
3. der **Pächter** – ein Pächter des Bestands oder, bei einem Pachtvertrag, ein neuer Pächter mit Name aus dem
   Dokument.

Dann gilt:
- Gibt es genau einen Vertrag dieses Pächters auf dem Flurstück, wird das Dokument dort abgelegt – ein Pachtvertrag
  als Vertragsscan (neue Version), ein sonstiges Dokument als „Sonstiges Dokument“.
- Gibt es keinen, entsteht aus einem **Pachtvertrag** ein neuer Vertrag (Status Entwurf, Pachtflächen aus ALKIS,
  ggf. neuer Pächter). Sonstige Dokumente ohne Vertrag bleiben liegen.
- Abgelegte Dateien werden nach „Pachtverwaltung - bearbeitete Dokumente“ im übergebenen Ordner verschoben
  – jeweils in einen Unterordner mit der Nummer des Vertrags, dem sie zugeordnet wurden; alles andere bleibt, wo
  es ist.

Der Vorgang läuft in zwei Schritten: `pruefen()` liest und klassifiziert nur (Simulation, ändert nichts) und liefert
einen Plan; `ausfuehren()` setzt den Plan um. Jeder Schritt steht im Protokoll, das als Textdatei im Zielordner
abgelegt wird.

Aufbauend auf dem Vertragsscan (core/vertragsscan.py): Lesen der PDFs (Textebene bzw. Texterkennung), Erkennen
der Vertragsdaten, Abgleich mit ALKIS und dem Bestand, Anlegen und Zuordnen.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
import hashlib
import os
from pathlib import Path
import re
import shutil
from typing import Any, Callable

from .db import mit_quelle
from .dokumente import freier_pfad
from .vertragsarten import STANDARD as STANDARD_ART
from .vertragsscan import DOKUMENT_ART as ART_SCAN
from .vertragsscan import GEFUNDEN, HISTORISCH, MEHRDEUTIG, VertragsscanService, _namensform

ZIELORDNER = "Pachtverwaltung - bearbeitete Dokumente"
PACHTVERTRAG, SONSTIGES = "PACHTVERTRAG", "SONSTIGES"
ART_TEXT = {PACHTVERTRAG: "Pachtvertrag", SONSTIGES: "Sonstiges Dokument", None: "–"}
ZUORDNEN, NEUER_VERTRAG, BLEIBT = "ZUORDNEN", "NEUER_VERTRAG", "BLEIBT"
#: Ähnlichkeit (0..1), ab der ein Pächter des Bestands als derselbe gilt bzw. unter der er als unbekannt gilt
SICHER, UNBEKANNT = 0.9, 0.75
STANDARD_NUTZUNG = "ACKER"
_UEBERSCHRIFT = re.compile(r"\b\w*(pacht|gestattungs|nutzungs|überlassungs)vertr(a|ä)g", re.IGNORECASE)


def vertragsordner(vertragsnummer: str) -> str:
    """Ordnername für die abgelegten Dokumente eines Vertrags: die Vertragsnummer, ohne Zeichen, die in Dateinamen
    nicht erlaubt sind („PV 2024/7“ → „PV 2024_7“)."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", vertragsnummer or "").strip(" .")
    return name or "ohne Vertragsnummer"


class Abgebrochen(Exception):
    """Der Benutzer hat die Prüfung abgebrochen (auch mitten in einer Datei)."""


@dataclass
class Dokument:
    """Ein gefundenes PDF mit dem Ergebnis der Klassifizierung und – nach dem Ausführen – der Ablage."""

    pfad: Path
    relativ: str
    art: str | None = None
    flurstuecke: list[dict[str, Any]] = field(default_factory=list)  # [{"gml_id", "text"}]
    flurstueck_text: str = ""
    paechter_text: str = ""
    paechter_id: int | None = None
    paechter_neu: dict[str, Any] | None = None
    partei: Any = None  # erkannter Pächter (namensregeln.Partei), falls im Dokument benannt
    gml_ids: list[str] = field(default_factory=list)
    lesbar: bool = True  # False: kein Text (z. B. Scan ohne Texterkennung)
    aktion: str = BLEIBT
    vertrag_id: int | None = None
    vertragsnummer: str = ""
    schluessel: tuple | None = None  # neuer Vertrag: (Pächter, Flurstücke) – weitere Dokumente dazu hängen sich an
    daten: dict[str, Any] | None = None  # Vertragsdaten für einen neuen Vertrag
    metadaten: dict[str, Any] | None = None
    dokument_datum: date | None = None
    gruende: list[str] = field(default_factory=list)  # warum nicht klassifiziert bzw. nicht abgelegt
    hinweise: list[str] = field(default_factory=list)
    # nach dem Ausführen
    erledigt: bool = False
    ziel: Path | None = None
    fehler: str = ""

    @property
    def klassifiziert(self) -> bool:
        """Dokumentart, Flurstück und Pächter eindeutig – und es ist klar, wohin das Dokument gehört."""
        return self.aktion != BLEIBT

    @property
    def aktion_text(self) -> str:
        if self.aktion == ZUORDNEN:
            return f"ablegen bei Vertrag {self.vertragsnummer}"
        if self.aktion == NEUER_VERTRAG:
            return f"neuer Vertrag {self.vertragsnummer}" + (" mit neuem Pächter" if self.paechter_neu else "")
        return "bleibt liegen"


@dataclass
class Plan:
    ordner: Path
    dokumente: list[Dokument] = field(default_factory=list)
    uebersprungen: list[str] = field(default_factory=list)  # Dateien, die kein PDF sind
    protokoll: list[str] = field(default_factory=list)
    abgebrochen: bool = False
    ocr_verfuegbar: bool = True
    ausgefuehrt: bool = False
    protokoll_datei: Path | None = None

    def log(self, text: str) -> None:
        self.protokoll.append(f"[{datetime.now():%H:%M:%S}] {text}")

    @property
    def zielordner(self) -> Path:
        return self.ordner / ZIELORDNER

    def klassifizierte(self) -> list[Dokument]:
        return [d for d in self.dokumente if d.klassifiziert]

    def zahlen(self) -> dict[str, int]:
        k = self.klassifizierte()
        return {
            "dateien": len(self.dokumente) + len(self.uebersprungen),
            "pdf": len(self.dokumente),
            "uebersprungen": len(self.uebersprungen),
            "klassifiziert": len(k),
            "zuordnen": sum(1 for d in k if d.aktion == ZUORDNEN),
            "neue_vertraege": sum(1 for d in k if d.aktion == NEUER_VERTRAG),
            "neue_paechter": len({d.schluessel[0] for d in k if d.aktion == NEUER_VERTRAG and d.paechter_neu}),
            "bleiben": len(self.dokumente) - len(k),
            "erledigt": sum(1 for d in self.dokumente if d.erledigt),
            "fehler": sum(1 for d in self.dokumente if d.fehler),
        }

    def zusammenfassung(self) -> str:
        z = self.zahlen()
        zeilen = [f"Ordner: {self.ordner}",
                  f"{z['pdf']} PDF-Dokument(e) geprüft" + (f", {z['uebersprungen']} andere Datei(en) übersprungen"
                                                           if z["uebersprungen"] else ""),
                  f"{z['klassifiziert']} klassifiziert: {z['neue_vertraege']} neue(r) Vertrag/Verträge"
                  + (f" (dabei {z['neue_paechter']} neue(r) Pächter)" if z["neue_paechter"] else "")
                  + f", {z['zuordnen']} Dokument(e) zu vorhandenen bzw. diesen neuen Verträgen",
                  f"{z['bleiben']} nicht klassifiziert – bleiben liegen"]
        if self.abgebrochen:
            zeilen.append("Die Prüfung wurde abgebrochen – nicht alle Dateien sind geprüft.")
        return "\n".join(zeilen)


class OrdnerImportService:
    def __init__(self, db, dokumente, vertragsscan: VertragsscanService):
        self.db = db
        self.dokumente = dokumente
        self.vertragsscan = vertragsscan

    # ------------------------------------------------------------------
    # 1. Prüfen (Simulation)
    # ------------------------------------------------------------------
    def dateien(self, ordner: str | Path,
                fortschritt: Callable[[int, int, str], bool | None] | None = None) -> tuple[list[Path], list[Path]]:
        """(PDF-Dateien, übrige Dateien) im Ordner und allen Unterordnern – ohne den Zielordner. `fortschritt`
        wird je Unterordner mit (0, 0, Text) aufgerufen; liefert er False, endet die Suche mit `Abgebrochen`."""
        ordner = Path(ordner)
        if not ordner.is_dir():
            raise ValueError(f"Der Ordner „{ordner}“ existiert nicht.")
        pdf, rest = [], []
        for wurzel, unterordner, namen in os.walk(ordner):
            unterordner[:] = sorted((u for u in unterordner if u != ZIELORDNER), key=str.casefold)
            if fortschritt and fortschritt(0, 0, f"Ordner wird durchsucht … {len(pdf)} PDF-Datei(en) gefunden") is False:
                raise Abgebrochen()
            for name in namen:
                p = Path(wurzel) / name
                if p.is_file() and not p.is_symlink():  # Verknüpfungen könnten aus dem Ordner hinaus zeigen
                    (pdf if p.suffix.lower() == ".pdf" else rest).append(p)
        nach_pfad = lambda x: str(x.relative_to(ordner)).casefold()  # noqa: E731
        return sorted(pdf, key=nach_pfad), sorted(rest, key=nach_pfad)

    def pruefen(self, ordner: str | Path, fortschritt: Callable[[int, int, str], bool | None] | None = None,
                ocr: bool = True) -> Plan:
        """
        Ordner durchsuchen und jedes PDF klassifizieren – ändert weder Dateien noch die Datenbank.
        `fortschritt(i, n, text)` wird beim Durchsuchen (n = 0), vor jeder Datei und je gelesener Seite aufgerufen
        und darf False liefern, um abzubrechen – auch mitten in einer Datei. Der Plan enthält dann die bis dahin
        geprüften Dokumente und `abgebrochen = True`.
        """
        ordner = Path(ordner)
        try:
            pdf, rest = self.dateien(ordner, fortschritt)
        except Abgebrochen:
            plan = Plan(ordner, abgebrochen=True)
            plan.log(f"Prüfung des Ordners {ordner} beim Durchsuchen abgebrochen")
            return plan
        plan = Plan(ordner, uebersprungen=[str(p.relative_to(ordner)) for p in rest])
        plan.log(f"Prüfung des Ordners {ordner}")
        plan.log(f"{len(pdf)} PDF-Datei(en) gefunden, {len(rest)} andere Datei(en) übersprungen")
        for name in plan.uebersprungen:
            plan.log(f"  übersprungen (kein PDF): {name}")
        self._parteien = self._lade_parteien()
        self._nummern = self._lade_nummern()
        self._geplant: dict[tuple, Dokument] = {}  # neue Verträge dieses Laufs
        self._geplante_flst: dict[str, Dokument] = {}  # Flurstück -> Dokument, das dafür einen Vertrag anlegt
        for i, p in enumerate(pdf):
            if fortschritt and fortschritt(i, len(pdf), str(p.relative_to(ordner))) is False:
                plan.abgebrochen = True
                plan.log("Prüfung abgebrochen")
                break
            d = Dokument(p, str(p.relative_to(ordner)))

            def seite(_s: int, _n: int, text: str, i=i, d=d):
                # je Seite melden – hält die Oberfläche bedienbar und erlaubt den Abbruch in einer langen Datei
                if fortschritt and fortschritt(i, len(pdf), f"{d.relativ} – {text}") is False:
                    raise Abgebrochen()

            try:
                self._klassifiziere(d, plan, ocr, seite)
            except Abgebrochen:
                plan.abgebrochen = True
                plan.log(f"Prüfung abgebrochen bei {d.relativ} – diese Datei ist nicht geprüft")
                break
            except Exception as exc:  # noqa: BLE001 – eine unlesbare Datei darf den Lauf nicht beenden
                d.aktion = BLEIBT
                d.gruende.append(f"Die Datei ließ sich nicht lesen: {exc}")
            plan.dokumente.append(d)
            plan.log(f"{d.relativ}: {ART_TEXT[d.art]} | Flurstück: {d.flurstueck_text or '–'} | "
                     f"Pächter: {d.paechter_text or '–'} -> {d.aktion_text}")
            for g in d.gruende:
                plan.log(f"    nicht klassifiziert: {g}")
            for h in d.hinweise:
                plan.log(f"    Hinweis: {h}")
        if fortschritt and not plan.abgebrochen:
            fortschritt(len(pdf), len(pdf), "Fertig")
        for zeile in plan.zusammenfassung().splitlines()[1:]:
            plan.log(zeile)
        return plan

    # --- Klassifizierung -----------------------------------------------------
    def erkenne(self, d: Dokument, ocr: bool = True, seite: Callable[[int, int, str], None] | None = None):
        """Dokument lesen und Dokumentart, Flurstück und Pächter erkennen (Schritte 1–3) sowie den dazu passenden
        bestehenden Vertrag suchen – ohne etwas vorzusehen oder zu ändern. Liefert die Analyse des Vertragsscans.
        Auch für die Prüfung bereits abgelegter Dokumente (core/dokument_pruefung.py)."""
        if not hasattr(self, "_parteien"):
            self._parteien = self._lade_parteien()
        a = self.vertragsscan.analysiere(d.pfad, ocr=ocr, fortschritt=seite, unterschriften=False)
        text = "\n".join(s.text or "" for s in a.seiten)
        f = a.felder
        if len(text.strip()) < 20:
            d.lesbar = False
            d.gruende.append("kein Text lesbar" + ("" if a.ocr_verfuegbar else " – die Texterkennung ist auf diesem "
                                                                             "Arbeitsplatz nicht eingerichtet"))
            return a
        ist_vertrag = f["paechter"].gefunden and (f["verpaechter"].gefunden or bool(_UEBERSCHRIFT.search(text[:400])))
        d.art = PACHTVERTRAG if ist_vertrag else SONSTIGES
        dat = f["vertragsdatum"]
        d.dokument_datum = dat.wert if dat.gefunden and dat.wert else date.fromtimestamp(d.pfad.stat().st_mtime)
        d.gml_ids = self._flurstuecke(d, a)
        self._paechter(d, a, text, d.gml_ids)
        if not d.gruende and d.paechter_id:
            nr = (f["vertragsnummer"].wert or "").strip() if f["vertragsnummer"].gefunden else ""
            self._bestehender_vertrag(d, d.gml_ids, nr)
        return a

    def _klassifiziere(self, d: Dokument, plan: Plan, ocr: bool,
                       seite: Callable[[int, int, str], None] | None = None) -> None:
        a = self.erkenne(d, ocr, seite)
        plan.ocr_verfuegbar = plan.ocr_verfuegbar and a.ocr_verfuegbar
        f = a.felder
        gml = d.gml_ids
        if d.gruende:
            return
        # Vertrag vorsehen
        nr = (f["vertragsnummer"].wert or "").strip() if f["vertragsnummer"].gefunden else ""
        werte = self._werte(a, d)
        d.metadaten = dict(a.metadaten(werte), ordnerverarbeitung=d.relativ)
        if d.aktion == BLEIBT and not d.gruende:
            self._neuer_vertrag(d, a, gml, nr, werte)
        if d.aktion == ZUORDNEN and d.vertrag_id:
            self._schon_abgelegt(d)

    def _flurstuecke(self, d: Dokument, a) -> list[str]:
        if not a.flurstuecke:
            d.gruende.append("kein Flurstück im Dokument erkannt")
            return []
        gml, texte = [], []
        for t in a.flurstuecke:
            texte.append(t.angabe.bezeichnung)
            if t.status == GEFUNDEN and t.gml_id:
                if t.gml_id not in gml:
                    gml.append(t.gml_id)
                    k = next((k for k in t.kandidaten if k["gml_id"] == t.gml_id), {})
                    d.flurstuecke.append({"gml_id": t.gml_id, "nummer": k.get("flurstuecksnummer_kurz") or t.angabe.nummer,
                                          "verpachtet_in": k.get("verpachtet_in")})
            elif t.status == MEHRDEUTIG:
                d.gruende.append(f"Flurstück {t.angabe.nummer} ist nicht eindeutig ({len(t.kandidaten)} Flurstücke "
                                 "mit dieser Nummer – Gemarkung bzw. Flur fehlen im Dokument)")
            elif t.status == HISTORISCH:
                d.gruende.append(f"Flurstück {t.angabe.nummer} gibt es nur noch historisch (untergegangen)")
            else:
                d.gruende.append(f"Flurstück {t.angabe.nummer} wurde im ALKIS-Bestand nicht gefunden")
        d.flurstueck_text = ", ".join(texte)
        return gml

    def _lade_parteien(self) -> list[dict[str, Any]]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT id, partei_nr, nachname_oder_firma, vorname, betriebsnummer_lw, strasse_hausnr, plz, ort "
                        "FROM pacht.partei WHERE aktiv = TRUE;")
            return [dict(r) for r in cur.fetchall()]

    def _lade_nummern(self) -> dict[str, set[str]]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag;")
            vertraege = {r["vertragsnummer"].casefold() for r in cur.fetchall()}
            cur.execute("SELECT partei_nr FROM pacht.partei;")
            parteien = {(r["partei_nr"] or "").casefold() for r in cur.fetchall()}
        return {"vertrag": vertraege, "partei": parteien}

    @staticmethod
    def _name(p: dict[str, Any]) -> str:
        return ", ".join(t for t in (p.get("nachname_oder_firma"), p.get("vorname")) if t)

    def _mit_vertrag(self, partei_ids: list[int], gml: list[str]) -> list[int]:
        """Pächter aus der Liste, die einen Vertrag mit einem aktiven Los auf einem der Flurstücke haben."""
        if not partei_ids or not gml:
            return []
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT v.paechter_id
                FROM pacht.vertrag v
                JOIN pacht.pacht_flaeche pf ON pf.vertrag_id = v.id AND pf.aktiv
                JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
                WHERE v.paechter_id = ANY(%s) AND r.alkis_gml_id = ANY(%s);
                """, (partei_ids, gml))
            return [r["paechter_id"] for r in cur.fetchall()]

    def _paechter(self, d: Dokument, a, text: str, gml: list[str]) -> None:
        feld = a.felder["paechter"]
        regeln = self.vertragsscan.regeln()
        p = feld.wert if feld.gefunden and getattr(feld.wert, "nachname_oder_firma", "") else None
        d.partei = p
        if p is not None and not regeln.ist_name(p.nachname_oder_firma):
            # z. B. nur ein Artikel oder eine Anrede („der“, „Firma“) – das ist kein Pächter
            d.gruende.append(f"kein gültiger Pächtername erkannt („{p.nachname_oder_firma}“)")
            return
        if p is not None:
            d.paechter_text = p.anzeigename
            vorschlaege = self.vertragsscan.paechter_vorschlaege(p)
            sichere = [k for score, k in vorschlaege if score >= SICHER]
            if len(sichere) > 1:  # Namensvettern: der mit einem Vertrag auf dem Flurstück
                ids = self._mit_vertrag([k["id"] for k in sichere], gml)
                sichere = [k for k in sichere if k["id"] in ids] if len(ids) == 1 else sichere
            if len(sichere) == 1:
                d.paechter_id, d.paechter_text = sichere[0]["id"], self._name(sichere[0])
            elif len(sichere) > 1:
                d.gruende.append("Pächter nicht eindeutig – mehrere Pächter im Bestand passen: "
                                 + "; ".join(f"{self._name(k)} ({k['partei_nr']})" for k in sichere[:4]))
            elif vorschlaege and vorschlaege[0][0] >= UNBEKANNT:
                score, k = vorschlaege[0]
                d.gruende.append(f"Pächter nicht eindeutig – „{p.anzeigename}“ ähnelt {self._name(k)} "
                                 f"({k['partei_nr']}, {score:.0%}), ist aber nicht sicher derselbe")
            elif d.art == PACHTVERTRAG:
                d.paechter_neu = {"anrede": p.anrede, "nachname_oder_firma": p.nachname_oder_firma, "vorname": p.vorname,
                                  "betriebsnummer_lw": p.betriebsnummer_lw, "strasse_hausnr": p.strasse_hausnr,
                                  "plz": p.plz, "ort": p.ort, "ansprechpartner": p.ansprechpartner}
                d.paechter_text = f"{p.anzeigename} (neu)"
                if p.ansprechpartner:
                    d.hinweise.append(f"Ansprechpartner: {p.ansprechpartner}")
            else:
                d.gruende.append(f"Pächter „{p.anzeigename}“ steht nicht im Bestand")
            return
        if d.art == PACHTVERTRAG:
            d.gruende.append("kein Pächter im Dokument erkannt")
            return
        # sonstiges Dokument ohne Angabe „Pächter: …“ – Namen des Bestands im Text suchen
        form = f" {_namensform(text)} "
        treffer = []
        for k in self._parteien:
            name, vorname = _namensform(k["nachname_oder_firma"]), _namensform(k.get("vorname"))
            if len(name) >= 3 and f" {name} " in form and (not vorname or f" {vorname} " in form):
                treffer.append(k)
                continue
            # Firmen, Vereine und Einrichtungen auch ohne Rechtsform („Müller Agrar“ für „Müller Agrar GmbH“)
            kurz = _namensform(regeln.vergleichsform(k["nachname_oder_firma"]))
            if regeln.art(k["nachname_oder_firma"]) and len(kurz) >= 6 and " " in kurz and f" {kurz} " in form:
                treffer.append(k)
        if not treffer:  # nur der Nachname im Text („Sehr geehrte Frau …“): gilt, wenn er zum Flurstück passt
            nachnamen = [k for k in self._parteien if len(_namensform(k["nachname_oder_firma"])) >= 3
                         and f" {_namensform(k['nachname_oder_firma'])} " in form]
            ids = self._mit_vertrag([k["id"] for k in nachnamen], gml)
            treffer = [k for k in nachnamen if k["id"] in ids]
        if len(treffer) > 1:
            ids = self._mit_vertrag([k["id"] for k in treffer], gml)
            treffer = [k for k in treffer if k["id"] in ids] if len(ids) == 1 else treffer
        if len(treffer) == 1:
            d.paechter_id, d.paechter_text = treffer[0]["id"], self._name(treffer[0])
        elif treffer:
            d.gruende.append("Pächter nicht eindeutig – im Text stehen mehrere Pächter des Bestands: "
                             + "; ".join(self._name(k) for k in treffer[:4]))
        else:
            d.gruende.append("kein Pächter des Bestands im Dokument erkannt")

    def _bestehender_vertrag(self, d: Dokument, gml: list[str], nr: str) -> None:
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT v.id, v.vertragsnummer, v.status,
                       (SELECT COUNT(DISTINCT r.alkis_gml_id)
                        FROM pacht.pacht_flaeche pf
                        JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
                        WHERE pf.vertrag_id = v.id AND pf.aktiv AND r.alkis_gml_id = ANY(%s)) AS treffer
                FROM pacht.vertrag v
                WHERE v.paechter_id = %s
                  AND NOT EXISTS (SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id)
                ORDER BY v.vertragsnummer;
                """, (gml, d.paechter_id))
            vertraege = [dict(r) for r in cur.fetchall()]
        passend = [v for v in vertraege if v["treffer"]]
        if nr and any(v["vertragsnummer"].casefold() == nr.casefold() for v in passend):
            passend = [v for v in passend if v["vertragsnummer"].casefold() == nr.casefold()]
        elif passend:
            beste = max(v["treffer"] for v in passend)
            passend = [v for v in passend if v["treffer"] == beste]
        if len(passend) == 1:
            d.aktion, d.vertrag_id, d.vertragsnummer = ZUORDNEN, passend[0]["id"], passend[0]["vertragsnummer"]
            if passend[0]["treffer"] < len(gml):
                d.hinweise.append(f"Der Vertrag enthält nur {passend[0]['treffer']} der {len(gml)} genannten Flurstücke")
        elif len(passend) > 1:
            d.gruende.append("Vertrag nicht eindeutig – mehrere Verträge des Pächters auf dem Flurstück: "
                             + ", ".join(v["vertragsnummer"] for v in passend))
        elif d.art == SONSTIGES:
            d.gruende.append("kein Vertrag des Pächters zu diesem Flurstück – sonstige Dokumente werden nur einem "
                             "bestehenden Vertrag zugeordnet")

    def _werte(self, a, d: Dokument) -> dict[str, Any]:
        """Vertragsdaten aus dem Dokument (wie im Dialog „Vertragsscan“, ohne Nachfrage)."""
        f = a.felder

        def w(name, standard=None):
            return f[name].wert if f[name].gefunden and f[name].wert not in (None, "") else standard

        beginn = w("pachtbeginn")
        if not beginn:
            beginn = w("vertragsdatum") or date.today()
            if d.art == PACHTVERTRAG:
                d.hinweise.append(f"Pachtbeginn nicht erkannt – {beginn:%d.%m.%Y} eingetragen, bitte prüfen")
        zins = w("pachtzins")
        betrag = float(zins["betrag"]) if zins else None
        bezug = zins["bezug"] if zins else "JAHR"
        return {
            "aktenzeichen": w("aktenzeichen"),
            "vertragsart": w("vertragsart", STANDARD_ART),
            "nutzungsart_code": w("nutzungsart", STANDARD_NUTZUNG),
            "pachtbeginn": beginn,
            "pachtende": None if f["unbefristet"].wert else w("pachtende"),
            "kuendigungsfrist_monate": w("kuendigungsfrist_monate"),
            "auto_verlaengerung_jahre": w("auto_verlaengerung_jahre"),
            "zahlungsweise": w("zahlungsweise"),
            "faelligkeitstag": w("faelligkeitstag"),
            "pachtzins_pauschal_eur": betrag if bezug == "JAHR" else None,
            "preis_pro_einheit_eur": {"HA": betrag, "AR": (betrag or 0) * 100, "QM": betrag}.get(bezug) or 0,
            "berechnungsmodus": "QM_PREIS" if bezug == "QM" else "HEKTARPREIS",
            "besondere_vereinbarungen": w("besondere_vereinbarungen"),
        }

    def _naechste(self, art: str, praefix: str) -> str:
        """Nächste freie Nummer – berücksichtigt auch die in diesem Lauf schon vorgesehenen."""
        belegt = self._nummern[art]
        nummern = [int(m.group(1)) for x in belegt if x.startswith(praefix.casefold())
                   and (m := re.fullmatch(r"(\d+)", x[len(praefix):]))]
        n = (max(nummern) + 1) if nummern else 1
        nr = f"{praefix}{n:03d}"
        belegt.add(nr.casefold())
        return nr

    def _neuer_vertrag(self, d: Dokument, a, gml: list[str], nr: str, werte: dict[str, Any]) -> None:
        if d.art != PACHTVERTRAG:
            return
        paechter = ("id", d.paechter_id) if d.paechter_id else (
            "neu", _namensform(d.paechter_neu["nachname_oder_firma"]) + "|" + _namensform(d.paechter_neu.get("vorname")))
        schluessel = (paechter, frozenset(gml))
        # weiteres Dokument zu einem Vertrag, der in diesem Lauf schon vorgesehen ist
        erster = self._geplant.get(schluessel)
        if erster is not None:
            d.aktion, d.schluessel, d.vertragsnummer = ZUORDNEN, schluessel, erster.vertragsnummer
            d.hinweise.append(f"weiteres Dokument zum neuen Vertrag aus „{erster.relativ}“")
            return
        # Flurstück schon anderweitig verpachtet? Dann nicht automatisch einen zweiten Vertrag anlegen
        for fl in d.flurstuecke:
            if fl.get("verpachtet_in"):
                d.gruende.append(f"Flurstück {fl['nummer']} ist bereits verpachtet in {fl['verpachtet_in']} – einen "
                                 "weiteren Vertrag bitte von Hand über „Vertragsscan einlesen“ anlegen")
            anderer = self._geplante_flst.get(fl["gml_id"])
            if anderer is not None:
                d.gruende.append(f"Flurstück {fl['nummer']} gehört in diesem Lauf schon zum neuen Vertrag aus "
                                 f"„{anderer.relativ}“ (anderer Pächter)")
        if nr and nr.casefold() in self._nummern["vertrag"]:
            d.gruende.append(f"Die Vertragsnummer {nr} aus dem Dokument gehört zu einem anderen Vertrag bzw. Pächter")
        if d.gruende:
            return
        if nr:
            self._nummern["vertrag"].add(nr.casefold())
        else:
            nr = self._naechste("vertrag", f"PV-{date.today().year}-")
            d.hinweise.append(f"Keine Vertragsnummer erkannt – {nr} vergeben")
        if d.paechter_neu:
            vorhanden = next((x for x in self._geplant.values() if x.schluessel[0] == paechter), None)
            d.paechter_neu["partei_nr"] = (vorhanden.paechter_neu["partei_nr"] if vorhanden
                                           else self._naechste("partei", f"P-{date.today().year}-"))
        d.aktion, d.schluessel, d.vertragsnummer = NEUER_VERTRAG, schluessel, nr
        d.daten = dict(werte, vertragsnummer=nr, flurstuecke=[
            {"gml_id": fl["gml_id"], "nutzungsart_code": werte["nutzungsart_code"],
             "los_bezeichnung": f"Los {i} – Flst. {fl['nummer']}"} for i, fl in enumerate(d.flurstuecke, start=1)])
        self._geplant[schluessel] = d
        for fl in d.flurstuecke:
            self._geplante_flst[fl["gml_id"]] = d

    def _schon_abgelegt(self, d: Dokument) -> None:
        """Dieselbe Datei liegt schon am Vertrag (z. B. nach einem abgebrochenen Lauf) – nicht doppelt ablegen."""
        inhalt = d.pfad.read_bytes()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT 1 FROM pacht.dokument WHERE vertrag_id = %s AND groesse_bytes = %s "
                        "AND inhalt IS NOT NULL AND md5(inhalt) = %s LIMIT 1;",
                        (d.vertrag_id, len(inhalt), hashlib.md5(inhalt, usedforsecurity=False).hexdigest()))
            if cur.fetchone():
                d.aktion = BLEIBT
                d.gruende.append(f"Das Dokument ist bereits am Vertrag {d.vertragsnummer} abgelegt")

    # ------------------------------------------------------------------
    # 2. Ausführen
    # ------------------------------------------------------------------
    @mit_quelle("Dokumentenordner")
    def ausfuehren(self, plan: Plan, ersteller: str | None = None,
                   fortschritt: Callable[[int, int, str], bool | None] | None = None) -> Path:
        """Plan umsetzen (siehe _ausfuehren); in den Vorgängen mit der Quelle „Ordner-Import“ – ein Import ist von
        der Begründungspflicht der Datenbank ausgenommen (#463)."""
        with self.db.sitzung(quelle="Ordner-Import"):
            return self._ausfuehren(plan, ersteller, fortschritt)

    def _ausfuehren(self, plan: Plan, ersteller: str | None = None,
                    fortschritt: Callable[[int, int, str], bool | None] | None = None) -> Path:
        """
        Plan umsetzen: Verträge anlegen bzw. Dokumente ablegen, Dateien in den Zielordner verschieben und das
        Protokoll dort speichern. Jedes Dokument für sich – ein Fehler lässt die Datei liegen und steht im Protokoll.
        Liefert den Pfad der Protokolldatei.
        """
        if plan.ausgefuehrt:
            raise ValueError("Dieser Plan wurde bereits ausgeführt.")
        if plan.abgebrochen:
            raise ValueError("Die Prüfung wurde abgebrochen – bitte den Ordner erneut prüfen.")
        ziel = plan.zielordner
        ziel.mkdir(exist_ok=True)
        plan.log("")
        plan.log(f"Durchführung – Zielordner: {ziel}")
        vertraege: dict[tuple, tuple[int, int]] = {}  # Schlüssel -> (vertrag_id, paechter_id)
        neue_paechter: dict[tuple, int] = {}
        arbeit = plan.klassifizierte()
        for i, d in enumerate(arbeit):
            if fortschritt and fortschritt(i, len(arbeit), d.relativ) is False:
                plan.log("Durchführung abgebrochen – die übrigen Dateien bleiben liegen")
                break
            try:
                if not d.pfad.is_file():
                    raise FileNotFoundError("Die Datei ist nicht mehr vorhanden.")
                if d.aktion == NEUER_VERTRAG:
                    daten = dict(d.daten)
                    if d.paechter_id:
                        daten["paechter_id"] = d.paechter_id
                    elif d.schluessel[0] in neue_paechter:
                        daten["paechter_id"] = neue_paechter[d.schluessel[0]]
                    else:
                        daten["neuer_paechter"] = dict(d.paechter_neu)
                    d.vertrag_id = self.vertragsscan.lege_vertrag_an(daten, d.pfad, d.metadaten, ersteller)
                    pid = self.vertragsscan.lade_vertrag(d.vertrag_id)["paechter_id"]
                    vertraege[d.schluessel] = (d.vertrag_id, pid)
                    neue_paechter[d.schluessel[0]] = pid
                    plan.log(f"{d.relativ}: Vertrag {d.vertragsnummer} angelegt (Entwurf, {len(daten['flurstuecke'])} "
                             f"Pachtfläche(n))" + (f", Pächter {d.paechter_neu['partei_nr']} "
                                                   f"{d.paechter_neu['nachname_oder_firma']} neu angelegt"
                                                   if "neuer_paechter" in daten else ""))
                else:
                    if d.vertrag_id is None:  # Vertrag aus diesem Lauf
                        if d.schluessel not in vertraege:
                            raise RuntimeError(f"Der Vertrag {d.vertragsnummer} wurde in diesem Lauf nicht angelegt.")
                        d.vertrag_id = vertraege[d.schluessel][0]
                    if d.art == PACHTVERTRAG:
                        hat_scan = any(x["dokument_art_code"] == ART_SCAN
                                       for x in self.dokumente.list_dokumente(d.vertrag_id))
                        self.vertragsscan.ordne_zu(d.vertrag_id, d.pfad, d.metadaten, aktiv=not hat_scan,
                                                   ersteller=ersteller)
                        plan.log(f"{d.relativ}: als Vertragsscan am Vertrag {d.vertragsnummer} abgelegt"
                                 + (" (weitere Version, die bisherige bleibt aktiv)" if hat_scan else ""))
                    else:
                        self.dokumente.add_sonstiges(d.vertrag_id, d.pfad, d.pfad.stem[:255], d.dokument_datum,
                                                     "Automatisch zugeordnet (Dokumentenordner)", ersteller)
                        plan.log(f"{d.relativ}: als sonstiges Dokument am Vertrag {d.vertragsnummer} abgelegt")
                d.erledigt = True
            except Exception as exc:  # noqa: BLE001 – Datei bleibt liegen, weiter mit der nächsten
                d.fehler = str(exc).strip() or exc.__class__.__name__
                plan.log(f"{d.relativ}: FEHLER – {d.fehler} – die Datei bleibt liegen")
                continue
            try:
                neu = freier_pfad(ziel / vertragsordner(d.vertragsnummer) / d.pfad.name)
                neu.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(d.pfad), str(neu))
                d.ziel = neu
                plan.log(f"    verschoben nach {neu.relative_to(plan.ordner)}")
            except Exception as exc:  # noqa: BLE001 – abgelegt ist es, nur das Verschieben schlug fehl
                d.fehler = f"abgelegt, aber nicht verschoben: {exc}"
                plan.log(f"    FEHLER beim Verschieben – {exc} – das Dokument ist abgelegt, die Datei liegt noch im "
                         "Ordner")
        if fortschritt:
            fortschritt(len(arbeit), len(arbeit), "Fertig")
        z = plan.zahlen()
        plan.log(f"Ergebnis: {z['erledigt']} Dokument(e) abgelegt, {z['fehler']} mit Fehler, "
                 f"{z['bleiben']} nicht klassifiziert")
        plan.ausgefuehrt = True
        plan.protokoll_datei = freier_pfad(ziel / f"Protokoll_{datetime.now():%Y-%m-%d_%H%M%S}.txt")
        plan.protokoll_datei.write_text(
            f"Kommunale Pachtverwaltung – Dokumentenordner verarbeiten\n{datetime.now():%d.%m.%Y %H:%M}\n\n"
            + "\n".join(plan.protokoll) + "\n", encoding="utf-8")
        return plan.protokoll_datei
