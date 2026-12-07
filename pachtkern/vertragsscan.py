# -*- coding: utf-8 -*-
"""
Vertragsscan (Issue #22): eingescannte Pachtverträge (PDF) einlesen, auslesen und zuordnen.

Ablauf
1. `analysiere(pfad)`   – PDF lesen (Textebene/OCR), Vertragsdaten und Unterschriften erkennen,
                          Flurstücke mit ALKIS abgleichen, Pächter und Verträge vorschlagen.
2. Prüfdialog           – der Nutzer bestätigt/korrigiert (nichts wird ungeprüft übernommen).
3. `lege_vertrag_an(…)` – neuer Vertrag (Status ENTWURF), ggf. neuer Pächter, Pachtflächen aus
                          ALKIS und das PDF als aktive Version – in einer Transaktion.
   `ordne_zu(…)`        – PDF als neue Version an einen bestehenden Vertrag.
   `uebernehme_werte(…)`– optional einzelne erkannte Werte in einen bestehenden Vertrag.
"""

from dataclasses import dataclass, field
from datetime import date
import difflib
from pathlib import Path
import re
from typing import Any, Callable

from .db import DatabaseManager, mit_quelle
from .dokumente import DokumentService, safe_filename
from .pdf_lesen import QUELLE_OCR, PdfLeser, PdfSeite
from .vertragsscan_extraktion import Feld, FlurstueckAngabe, Partei, extrahiere, felder_als_json, pruefe_unterschriften
from .vertragsarten import vertragsart_sicherstellen
from . import namensregeln

DOKUMENT_ART = "VERTRAG_SCAN"
MIME_PDF = "application/pdf"
STATUS_NEUER_VERTRAG = "ENTWURF"

GEFUNDEN = "GEFUNDEN"
MEHRDEUTIG = "MEHRDEUTIG"
HISTORISCH = "HISTORISCH"
NICHT_GEFUNDEN = "NICHT_GEFUNDEN"

#: Felder eines bestehenden Vertrags, die aus dem Scan übernommen werden dürfen
UEBERNEHMBARE_FELDER = {
    "vertragsart": "Vertragsart",
    "pachtbeginn": "Pachtbeginn",
    "pachtende": "Pachtende",
    "kuendigungsfrist_monate": "Kündigungsfrist (Monate)",
    "auto_verlaengerung_jahre": "Verlängerung (Jahre)",
    "zahlungsweise": "Zahlungsweise",
    "faelligkeitstag": "Fälligkeit",
    "pachtzins_pauschal_eur": "Pauschalpacht (€/Jahr)",
    "aktenzeichen": "Aktenzeichen",
    "besondere_vereinbarungen": "Besondere Vereinbarungen",
}


@dataclass
class FlurstueckTreffer:
    angabe: FlurstueckAngabe
    status: str = NICHT_GEFUNDEN
    kandidaten: list[dict[str, Any]] = field(default_factory=list)
    gml_id: str | None = None                 # gewählter Kandidat
    hinweis: str = ""


@dataclass
class Analyse:
    pfad: str
    seiten: list[PdfSeite]
    felder: dict[str, Feld]
    unterschriften: dict[str, Feld]
    flurstuecke: list[FlurstueckTreffer]
    paechter_vorschlaege: list[tuple[float, dict[str, Any]]]
    vertrag_vorschlaege: list[tuple[str, dict[str, Any]]]
    ocr_verfuegbar: bool = True

    @property
    def ocr_seiten(self) -> int:
        return sum(1 for s in self.seiten if s.quelle == QUELLE_OCR)

    def metadaten(self, bestaetigt: dict[str, Any] | None = None) -> dict[str, Any]:
        """Nachvollziehbarkeit: was erkannt und was vom Nutzer bestätigt wurde (dokument.metadaten)."""
        return {
            "quelle_datei": Path(self.pfad).name,
            "seiten": len(self.seiten),
            "ocr_seiten": self.ocr_seiten,
            "erkennung": felder_als_json(self.felder),
            "unterschriften": felder_als_json(self.unterschriften),
            "flurstuecke": [
                {"angabe": t.angabe.bezeichnung, "status": t.status, "gml_id": t.gml_id} for t in self.flurstuecke
            ],
            "bestaetigt": _json_werte(bestaetigt or {}),
        }


class VertragsscanService:
    def __init__(self, db: DatabaseManager, dokumente: DokumentService):
        self.db = db
        self.dokumente = dokumente

    def regeln(self) -> namensregeln.Regeln:
        """Regelwerk der Namenserkennung: eingebaut plus eigene Einträge aus den Stammdaten."""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (namensregeln.KEY_REGELN,))
                r = cur.fetchone()
        except Exception:  # noqa: BLE001
            r = None
        wert = r["wert"] if r else None
        if getattr(self, "_regeln_stand", None) != (wert,):  # nur neu aufbauen, wenn sich die Einstellung ändert
            self._regeln_stand, self._regeln_objekt = (wert,), namensregeln.Regeln.aus_einstellung(wert)
        return self._regeln_objekt

    # ------------------------------------------------------------------
    # 1. Analyse
    # ------------------------------------------------------------------
    def analysiere(self, pfad: str | Path, ocr: bool = True,
                   fortschritt: Callable[[int, int, str], None] | None = None, unterschriften: bool = True) -> Analyse:
        """`unterschriften=False` überspringt die Unterschriftsprüfung – Seiten mit Textebene brauchen dann keine
        Texterkennung (deutlich schneller bei vielen Dokumenten)."""
        with PdfLeser(pfad) as leser:
            seiten = leser.lese(ocr=ocr, fortschritt=fortschritt, woerter_letzte_seiten=2 if unterschriften else 0)
            ocr_ok = bool(leser.tesseract)
        self._regeln = self.regeln()
        felder = extrahiere([s.text for s in seiten], self._regeln)
        unterschriften = pruefe_unterschriften(seiten) if unterschriften else {}
        treffer = self.abgleich_flurstuecke(felder["flurstuecke"].wert or [])
        paechter = felder["paechter"].wert if felder["paechter"].gefunden else None
        p_vorschlaege = self.paechter_vorschlaege(paechter) if paechter else []
        v_vorschlaege = self.vertrag_vorschlaege(
            felder, [t.gml_id for t in treffer if t.gml_id],
            p_vorschlaege[0][1]["id"] if p_vorschlaege and p_vorschlaege[0][0] >= 0.9 else None,
        )
        return Analyse(str(pfad), seiten, felder, unterschriften, treffer, p_vorschlaege, v_vorschlaege, ocr_ok)

    def abgleich_flurstuecke(self, angaben: list[FlurstueckAngabe]) -> list[FlurstueckTreffer]:
        return [self.abgleich_flurstueck(a) for a in angaben]

    def abgleich_flurstueck(self, a: FlurstueckAngabe) -> FlurstueckTreffer:
        """Sucht das Flurstück im aktuellen ALKIS-Bestand; Gemarkung/Flur schärfen die Auswahl."""
        t = FlurstueckTreffer(a)
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT f.gml_id, f.gemarkungsnummer, f.gemarkung_name, f.flurnummer, f.flurstuecksnummer_kurz,
                       f.flurstueckskennzeichen, f.amtlicheflaeche,
                       (SELECT STRING_AGG(DISTINCT v.vertragsnummer || ' (' || v.status || ')', ', ')
                        FROM pacht.pacht_flurstueck_ref r
                        JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv
                        JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                        WHERE r.status_zuordnung = 'AKTIV' AND r.alkis_gml_id = f.gml_id
                          AND v.status IN ('AKTIV', 'ENTWURF', 'RUHEND')) AS verpachtet_in
                FROM public.v_alkis_flurstuecke_aktuell f
                WHERE f.zaehler = %s AND f.nenner IS NOT DISTINCT FROM %s
                ORDER BY f.gemarkungsnummer, f.flurnummer;
                """,
                (a.zaehler, a.nenner),
            )
            kandidaten = [dict(r) for r in cur.fetchall()]
            if not kandidaten:
                cur.execute(
                    """
                    SELECT gml_id, gemarkungsnummer, flurnummer, flurstueckskennzeichen, endet
                    FROM public.ax_flurstueck
                    WHERE zaehler = %s AND nenner IS NOT DISTINCT FROM %s AND endet IS NOT NULL
                    ORDER BY endet DESC LIMIT 5;
                    """,
                    (a.zaehler, a.nenner),
                )
                historisch = [dict(r) for r in cur.fetchall()]
                if historisch:
                    t.status = HISTORISCH
                    t.hinweis = (f"Flurstück {a.nummer} existiert nur noch historisch (untergegangen am "
                                 f"{historisch[0]['endet']:%d.%m.%Y}) – Nachfolger bitte manuell wählen.")
                else:
                    t.hinweis = f"Flurstück {a.nummer} wurde im ALKIS-Bestand nicht gefunden."
                return t
        passend = [k for k in kandidaten if _passt(a, k)]
        t.kandidaten = passend or kandidaten
        if len(t.kandidaten) == 1:
            t.status, t.gml_id = GEFUNDEN, t.kandidaten[0]["gml_id"]
            if not passend and (a.gemarkung or a.flur is not None):
                t.hinweis = "Gemarkung/Flur weichen von der Angabe im Vertrag ab – bitte prüfen."
        else:
            t.status = MEHRDEUTIG
            t.hinweis = f"{len(t.kandidaten)} Flurstücke mit der Nummer {a.nummer} – bitte auswählen."
        return t

    def suche_flurstuecke(self, text: str, limit: int = 50) -> list[dict[str, Any]]:
        """Freie Suche für die manuelle Zuordnung im Prüfdialog (Nummer oder Kennzeichen)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT gml_id, gemarkungsnummer, gemarkung_name, flurnummer, flurstuecksnummer_kurz,
                       flurstueckskennzeichen, amtlicheflaeche, NULL AS verpachtet_in
                FROM public.v_alkis_flurstuecke_aktuell
                WHERE flurstuecksnummer_kurz = %s OR flurstueckskennzeichen ILIKE %s
                ORDER BY gemarkungsnummer, flurnummer, zaehler, nenner NULLS FIRST
                LIMIT %s;
                """,
                (text.strip(), f"%{text.strip()}%", limit),
            )
            return [dict(r) for r in cur.fetchall()]

    def paechter_vorschlaege(self, p: Partei, limit: int = 8) -> list[tuple[float, dict[str, Any]]]:
        """Vorhandene Parteien mit ähnlichem Namen/Anschrift, beste zuerst (Bewertung 0..1)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT id, partei_nr, rolle, anrede, nachname_oder_firma, vorname, betriebsnummer_lw,
                       strasse_hausnr, plz, ort
                FROM pacht.partei WHERE aktiv = TRUE;
                """
            )
            parteien = [dict(r) for r in cur.fetchall()]
        ergebnis = []
        regeln = getattr(self, "_regeln", None) or self.regeln()
        for k in parteien:
            score = bewerte_partei(p, k, regeln)
            if score >= 0.55:
                ergebnis.append((round(score, 2), k))
        ergebnis.sort(key=lambda x: -x[0])
        return ergebnis[:limit]

    def vertrag_vorschlaege(self, felder: dict[str, Feld], gml_ids: list[str],
                            paechter_id: int | None) -> list[tuple[str, dict[str, Any]]]:
        """Bestehende (aktuelle) Verträge, die zum Scan passen könnten – mit Begründung."""
        nr = (felder["vertragsnummer"].wert or "") if felder["vertragsnummer"].gefunden else ""
        az = (felder["aktenzeichen"].wert or "") if felder["aktenzeichen"].gefunden else ""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT v.id, v.vertragsnummer, v.status, v.aktenzeichen, v.paechter_id,
                       p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                       (lower(v.vertragsnummer) = lower(%(nr)s) AND %(nr)s <> '') AS treffer_nr,
                       (lower(COALESCE(v.aktenzeichen, '')) = lower(%(az)s) AND %(az)s <> '') AS treffer_az,
                       (v.paechter_id = %(pid)s) AS treffer_paechter,
                       (SELECT COUNT(DISTINCT r.alkis_gml_id)
                        FROM pacht.pacht_flaeche pf
                        JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
                        WHERE pf.vertrag_id = v.id AND pf.aktiv AND r.alkis_gml_id = ANY(%(gml)s)) AS treffer_flst
                FROM pacht.vertrag v
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE NOT EXISTS (SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id);
                """,
                {"nr": nr, "az": az, "pid": paechter_id, "gml": gml_ids or []},
            )
            zeilen = [dict(r) for r in cur.fetchall()]
        vorschlaege = []
        for v in zeilen:
            gruende = []
            if v["treffer_nr"]:
                gruende.append("gleiche Vertragsnummer")
            if v["treffer_az"]:
                gruende.append("gleiches Aktenzeichen")
            if v["treffer_flst"]:
                gruende.append(f"{v['treffer_flst']} gleiche(s) Flurstück(e)")
            if v["treffer_paechter"]:
                gruende.append("gleicher Pächter")
            if gruende:
                gewicht = 4 * v["treffer_nr"] + 3 * v["treffer_az"] + 2 * bool(v["treffer_flst"]) + bool(v["treffer_paechter"])
                vorschlaege.append((gewicht, ", ".join(gruende), v))
        vorschlaege.sort(key=lambda x: (-x[0], x[2]["vertragsnummer"]))
        return [(g, v) for _, g, v in vorschlaege[:10]]

    # ------------------------------------------------------------------
    # 2. Übernahme
    # ------------------------------------------------------------------
    def naechste_nummer(self, tabelle: str, spalte: str, praefix: str) -> str:
        """Nächste freie fortlaufende Nummer, z. B. PV-2026-007 (nur für pacht.vertrag/pacht.partei)."""
        if (tabelle, spalte) not in (("vertrag", "vertragsnummer"), ("partei", "partei_nr")):
            raise ValueError("Unzulässige Nummernquelle")
        with self.db.get_cursor() as cur:
            cur.execute(f"SELECT {spalte} AS nr FROM pacht.{tabelle} WHERE {spalte} LIKE %s;", (praefix + "%",))
            nummern = [int(m.group(1)) for r in cur.fetchall() if (m := re.fullmatch(r"(\d+)", r["nr"][len(praefix):]))]
        return f"{praefix}{(max(nummern) + 1) if nummern else 1:03d}"

    def dokument_daten(self, pfad: str | Path, vertragsnummer: str, metadaten: dict[str, Any],
                       ersteller: str | None = None) -> dict[str, Any]:
        quelle = Path(pfad)
        return {
            "titel": f"Pachtvertrag (Scan) {vertragsnummer}",
            "dateiname": f"Vertragsscan_{safe_filename(vertragsnummer)}_{date.today():%Y%m%d}_{safe_filename(quelle.stem)}.pdf",
            "mime_type": MIME_PDF,
            "inhalt": quelle.read_bytes(),
            "ersteller": ersteller,
            "metadaten": metadaten,
        }

    @mit_quelle("Vertragsscan")
    def lege_vertrag_an(self, daten: dict[str, Any], pdf_pfad: str | Path, metadaten: dict[str, Any],
                        ersteller: str | None = None) -> int:
        """
        Legt in einer Transaktion an: ggf. neuen Pächter (`daten["neuer_paechter"]`), den Vertrag
        (Status ENTWURF), je Flurstück ein Pachtlos aus der ALKIS-Geometrie und das PDF als aktive
        Version. `daten` enthält die geprüften Vertragsfelder sowie
        `flurstuecke`: [{"gml_id", "los_bezeichnung", "nutzungsart_code"}] und optional
        `preis_pro_einheit_eur` und `berechnungsmodus` (HEKTARPREIS/QM_PREIS).
        """
        stammdaten = self.dokumente.stammdaten
        stammdaten.ensure_schema()
        ablage, basis = stammdaten.dokument_ablage()
        geschrieben: list[Path] = []
        try:
            with self.db.get_cursor(commit=True) as cur:
                paechter_id = daten.get("paechter_id")
                if not paechter_id:
                    neu = dict(daten["neuer_paechter"])
                    cur.execute(
                        """
                        INSERT INTO pacht.partei (
                            partei_nr, rolle, anrede, nachname_oder_firma, vorname, betriebsnummer_lw,
                            strasse_hausnr, plz, ort, bemerkung
                        ) VALUES (%(partei_nr)s, 'PAECHTER', %(anrede)s, %(nachname_oder_firma)s, %(vorname)s,
                                  %(betriebsnummer_lw)s, %(strasse_hausnr)s, %(plz)s, %(ort)s, %(bemerkung)s)
                        RETURNING id;
                        """,
                        {**{k: (neu.get(k) or None) for k in ("partei_nr", "anrede", "nachname_oder_firma", "vorname",
                                                             "betriebsnummer_lw", "strasse_hausnr", "plz", "ort")},
                         "bemerkung": "Angelegt aus Vertragsscan" + (
                             f" – Ansprechpartner: {neu['ansprechpartner'].strip()}"
                             if (neu.get("ansprechpartner") or "").strip() else "")},
                    )
                    paechter_id = cur.fetchone()["id"]
                vertragsart_sicherstellen(cur, daten.get("vertragsart"))
                cur.execute(
                    """
                    INSERT INTO pacht.vertrag (
                        vertragsnummer, paechter_id, vertragsart, status, pachtbeginn, pachtende,
                        kuendigungsfrist_monate, auto_verlaengerung_jahre, zahlungsweise, faelligkeitstag,
                        pachtzins_pauschal_eur, aktenzeichen, besondere_vereinbarungen
                    ) VALUES (
                        %(vertragsnummer)s, %(paechter_id)s, %(vertragsart)s, %(status)s, %(pachtbeginn)s, %(pachtende)s,
                        %(kuendigungsfrist_monate)s, %(auto_verlaengerung_jahre)s, %(zahlungsweise)s,
                        COALESCE(%(faelligkeitstag)s, '01.10.'), %(pachtzins_pauschal_eur)s, %(aktenzeichen)s,
                        %(besondere_vereinbarungen)s
                    ) RETURNING id;
                    """,
                    {
                        "vertragsnummer": daten["vertragsnummer"],
                        "paechter_id": paechter_id,
                        "vertragsart": daten.get("vertragsart") or "LANDPACHT",
                        "status": daten.get("status") or STATUS_NEUER_VERTRAG,
                        "pachtbeginn": daten["pachtbeginn"],
                        "pachtende": daten.get("pachtende"),
                        "kuendigungsfrist_monate": daten.get("kuendigungsfrist_monate") if daten.get("kuendigungsfrist_monate") is not None else 6,
                        "auto_verlaengerung_jahre": daten.get("auto_verlaengerung_jahre") if daten.get("auto_verlaengerung_jahre") is not None else 1,
                        "zahlungsweise": daten.get("zahlungsweise") or "JAEHRLICH",
                        "faelligkeitstag": daten.get("faelligkeitstag") or None,
                        "pachtzins_pauschal_eur": daten.get("pachtzins_pauschal_eur"),
                        "aktenzeichen": daten.get("aktenzeichen") or None,
                        "besondere_vereinbarungen": daten.get("besondere_vereinbarungen") or None,
                    },
                )
                vertrag_id = cur.fetchone()["id"]
                preis = daten.get("preis_pro_einheit_eur") or 0
                for f in daten.get("flurstuecke") or []:
                    cur.execute(
                        "SELECT pacht.fn_create_pacht_flaeche_from_alkis(%s, %s, %s, %s, %s, NULL) AS id;",
                        (vertrag_id, f["los_bezeichnung"], f.get("nutzungsart_code") or "ACKER", preis, [f["gml_id"]]),
                    )
                    pf_id = cur.fetchone()["id"]
                    if daten.get("berechnungsmodus") and daten["berechnungsmodus"] != "HEKTARPREIS":
                        cur.execute(
                            "UPDATE pacht.pacht_flaeche SET berechnungsmodus = %s WHERE id = %s;",
                            (daten["berechnungsmodus"], pf_id),
                        )
                dok = self.dokument_daten(pdf_pfad, daten["vertragsnummer"], metadaten, ersteller)
                DokumentService.insert_version(cur, vertrag_id, daten["vertragsnummer"], DOKUMENT_ART, dok, True,
                                               ablage, basis, geschrieben)
                return vertrag_id
        except Exception:
            for p in geschrieben:
                p.unlink(missing_ok=True)
            raise

    @mit_quelle("Vertragsscan")
    def ordne_zu(self, vertrag_id: int, pdf_pfad: str | Path, metadaten: dict[str, Any],
                 aktiv: bool = True, ersteller: str | None = None) -> int:
        """PDF als neue Version des Vertragsscans an einen bestehenden Vertrag."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vertrag_id,))
            row = cur.fetchone()
        if not row:
            raise KeyError(f"Vertrag {vertrag_id} existiert nicht.")
        dok = self.dokument_daten(pdf_pfad, row["vertragsnummer"], metadaten, ersteller)
        return self.dokumente.add_version(vertrag_id, DOKUMENT_ART, dok, aktiv=aktiv)

    def lade_vertrag(self, vertrag_id: int) -> dict[str, Any]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.vertrag WHERE id = %s;", (vertrag_id,))
            row = cur.fetchone()
        if not row:
            raise KeyError(f"Vertrag {vertrag_id} existiert nicht.")
        return dict(row)

    def vergleiche(self, vertrag: dict[str, Any], werte: dict[str, Any]) -> list[tuple[str, str, Any, Any]]:
        """Abweichungen erkannt <-> gespeichert: [(feld, bezeichnung, gespeichert, erkannt)]."""
        diffs = []
        for feld, titel in UEBERNEHMBARE_FELDER.items():
            if feld not in werte or werte[feld] in (None, ""):
                continue
            alt, neu = vertrag.get(feld), werte[feld]
            if _norm(alt) != _norm(neu):
                diffs.append((feld, titel, alt, neu))
        return diffs

    @mit_quelle("Vertragsscan")
    def uebernehme_werte(self, vertrag_id: int, werte: dict[str, Any]) -> None:
        felder = {k: v for k, v in werte.items() if k in UEBERNEHMBARE_FELDER}
        if not felder:
            return
        zuweisungen = ", ".join(f"{k} = %({k})s" for k in felder)
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                f"UPDATE pacht.vertrag SET {zuweisungen}, aktualisiert_am = NOW() WHERE id = %(id)s;",
                {**felder, "id": vertrag_id},
            )


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def _passt(a: FlurstueckAngabe, k: dict[str, Any]) -> bool:
    if a.flur is not None and k.get("flurnummer") is not None and int(k["flurnummer"]) != a.flur:
        return False
    if a.gemarkung:
        g = a.gemarkung.strip().lower()
        if g.isdigit():
            return int(g) == int(k.get("gemarkungsnummer") or -1)
        return g in (k.get("gemarkung_name") or "").lower()
    return True


def _namensform(text: str) -> str:
    text = (text or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9 ]+", " ", text).strip()


def bewerte_partei(p: Partei, k: dict[str, Any], regeln: namensregeln.Regeln | None = None) -> float:
    """Ähnlichkeit 0..1 zwischen erkannter Partei und gespeicherter Partei. Verglichen wird der Name auch ohne
    Rechtsform und Anrede („Müller Agrar GmbH“ = „Firma Müller Agrar“) und gegen weitere Bezeichnungen des Blocks
    (der Betrieb hinter einer zuerst genannten Person)."""
    if p.betriebsnummer_lw and k.get("betriebsnummer_lw") and \
            re.sub(r"\D", "", p.betriebsnummer_lw) == re.sub(r"\D", "", k["betriebsnummer_lw"]):
        return 1.0
    regeln = regeln or namensregeln.STANDARD
    name_p = _namensform(p.nachname_oder_firma)
    name_k = _namensform(k.get("nachname_oder_firma"))
    if not name_p or not name_k:
        return 0.0

    def aehnlich(a: str, b: str) -> float:
        werte = [difflib.SequenceMatcher(None, _namensform(a), _namensform(b)).ratio()]
        ka, kb = _namensform(regeln.vergleichsform(a)), _namensform(regeln.vergleichsform(b))
        if ka and kb:
            werte.append(difflib.SequenceMatcher(None, ka, kb).ratio())
        return max(werte)

    score = aehnlich(p.nachname_oder_firma, k.get("nachname_oder_firma"))
    weitere = max((aehnlich(w, k.get("nachname_oder_firma")) for w in getattr(p, "weitere_namen", None) or []),
                  default=0.0)
    if weitere > score:  # der Bestand führt den Betrieb, das Dokument nennt zuerst die Person
        return min(weitere + (0.05 if p.plz and p.plz == (k.get("plz") or "") else 0.0), 1.0)
    if p.vorname and k.get("vorname"):
        score = 0.7 * score + 0.3 * difflib.SequenceMatcher(None, _namensform(p.vorname), _namensform(k["vorname"])).ratio()
    if p.plz and p.plz == (k.get("plz") or ""):
        score += 0.05
    if p.strasse_hausnr and _namensform(p.strasse_hausnr) == _namensform(k.get("strasse_hausnr")):
        score += 0.1
    return min(score, 1.0)


def _norm(v):
    if isinstance(v, str):
        return v.strip().lower()
    if v is not None and hasattr(v, "__float__") and not isinstance(v, (bool, date)):
        return round(float(v), 2)
    return v


def _json_werte(werte: dict[str, Any]) -> dict[str, Any]:
    def w(v):
        if isinstance(v, date):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: w(x) for k, x in v.items()}
        if isinstance(v, list):
            return [w(x) for x in v]
        if v is not None and not isinstance(v, (str, int, float, bool)):
            return str(v)
        return v

    return {k: w(v) for k, v in werte.items()}
