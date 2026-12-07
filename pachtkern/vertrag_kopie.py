# -*- coding: utf-8 -*-
"""
Neue Pachtverträge aus einem bestehenden erstellen:

- **Kopie (1 → 1):** genau ein neuer Vertrag für denselben oder einen anderen Pächter. Die Pachtflächen werden
  wahlweise *umgehängt* (Folgevertrag: die Lose des Ursprungs enden zum Wechseldatum, der neue Vertrag erhält sie
  ab diesem Tag, der Ursprung endet am Vortag), *kopiert* (der Ursprung bleibt unverändert – die Prüfung meldet die
  Doppelverpachtung) oder gar nicht übernommen.
  Bei der Kopie lassen sich außerdem Dokumente **übertragen**: Sie wechseln mit allen Versionen zum neuen Vertrag
  und existieren danach nur dort (keine Kopie; Dateien der Dateiablage bleiben, wo sie sind).
- **Vervielfältigung (1 → n):** beliebig viele neue Verträge mit je eigenem Pächter, ohne Pachtflächen.

Welche Angaben aus dem Ursprung übernommen werden, steht in den Stammdaten (`vertrag_kopie.felder`) und lässt sich
je Vorgang ändern. Neue Verträge tragen das Kennzeichen „Klon – noch zu prüfen“ (pacht.vertrag_kopie.pruefen); die
Vertragsliste zeigt es als Ⓚ und filtert danach, „Prüfung abgeschlossen“ nimmt es wieder weg. Die Vertragsnummer
bleibt dabei unverändert; vorgeschlagen wird Ursprung + Zähler (PV-2026-001-1, -2, …).

Die DDL steht identisch in schema/init/19_vertrag_kopie.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).
"""

from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
import json
from typing import Any

from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen, mit_quelle
from .vertragsarten import STANDARD as STANDARD_ART

SCHEMA_DDL = """
-- Herkunft kopierter und vervielfältigter Verträge und das Kennzeichen „Klon – noch zu prüfen“
CREATE TABLE IF NOT EXISTS pacht.vertrag_kopie (
    vertrag_id          INTEGER PRIMARY KEY REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    ursprung_id         INTEGER REFERENCES pacht.vertrag(id) ON DELETE SET NULL,
    ursprung_nummer     VARCHAR(100),                      -- bleibt lesbar, auch wenn der Ursprung gelöscht wird
    art                 VARCHAR(20) NOT NULL CHECK (art IN ('KOPIE', 'VERVIELFAELTIGUNG')),
    flaechen            VARCHAR(20) NOT NULL DEFAULT 'OHNE' CHECK (flaechen IN ('OHNE', 'KOPIERT', 'UMGEHAENGT')),
    pruefen             BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geprueft_am         TIMESTAMPTZ,
    geprueft_von        VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_vertrag_kopie_pruefen ON pacht.vertrag_kopie (vertrag_id) WHERE pruefen;

COMMENT ON TABLE pacht.vertrag_kopie IS
'Verträge, die aus einem anderen kopiert oder vervielfältigt wurden; pruefen = noch nicht durchgesehen.';
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.vertrag_kopie"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]
#: Einstellung: welche Angaben übernommen werden (JSON-Liste der Codes aus FELDER)
KEY_FELDER = "vertrag_kopie.felder"

KOPIE, VERVIELFAELTIGUNG = "KOPIE", "VERVIELFAELTIGUNG"
OHNE, KOPIERT, UMGEHAENGT = "OHNE", "KOPIERT", "UMGEHAENGT"
FLAECHEN_TEXT = {UMGEHAENGT: "umhängen – Folgevertrag, der Ursprung endet",
                 KOPIERT: "kopieren – der Ursprung bleibt unverändert",
                 OHNE: "nicht übernehmen"}
MAX_VERTRAEGE = 200
#: Ereignis im Revisions-Log für kopierte Lose (vorhandene Art, damit kein Umbau der Prüfregel nötig ist)
EREIGNIS_KOPIE = "NACHTRAG_FLAECHEN_AENDERUNG"


@dataclass
class Feld:
    code: str
    titel: str
    spalten: tuple[str, ...]  # Spalten von pacht.vertrag (leer: eigene Behandlung)
    standard: bool = True
    hinweis: str = ""


#: Angaben, die aus dem Ursprung übernommen werden können
FELDER: list[Feld] = [
    Feld("vertragsart", "Vertragsart", ("vertragsart",)),
    Feld("laufzeit", "Pachtbeginn und Pachtende", ("pachtbeginn", "pachtende"),
         hinweis="ohne Haken: Pachtbeginn laut Dialog, unbefristet"),
    Feld("fristen", "Kündigungsfrist und Verlängerung", ("kuendigungsfrist_monate", "auto_verlaengerung_jahre")),
    Feld("zahlung", "Zahlungsweise und Fälligkeit", ("zahlungsweise", "faelligkeitstag")),
    Feld("pacht", "Jahrespacht (am Vertrag erfasst)", ("pachtzins_pauschal_eur",)),
    Feld("aktenzeichen", "Aktenzeichen", ("aktenzeichen",), standard=False),
    Feld("vereinbarungen", "Besondere Vereinbarungen", ("besondere_vereinbarungen",)),
    Feld("vertragstext", "Entwurf des Vertragstexts", (),
         hinweis="der Entwurf aus dem Vertragsgenerator; Platzhalter füllen sich mit den Daten des neuen Vertrags"),
]
#: Vorgaben für nicht übernommene Angaben (wie bei einem neuen Vertrag)
VORGABEN = {"pachtende": None, "kuendigungsfrist_monate": 6, "auto_verlaengerung_jahre": 1,
            "zahlungsweise": "JAEHRLICH", "faelligkeitstag": "01.10.", "pachtzins_pauschal_eur": None,
            "aktenzeichen": None, "besondere_vereinbarungen": None}
STATUS = ["ENTWURF", "AKTIV"]


def feld(code: str) -> Feld:
    return next(f for f in FELDER if f.code == code)


def nummern_vorschlag(ursprung: str, vorhandene: set[str], anzahl: int) -> list[str]:
    """Ursprung + Zähler, belegte Nummern übersprungen: PV-2026-001 → PV-2026-001-1, -2, …"""
    liste, i = [], 1
    belegt = {n.casefold() for n in vorhandene}
    while len(liste) < anzahl:
        kandidat = f"{ursprung}-{i}"
        if kandidat.casefold() not in belegt:
            liste.append(kandidat)
            belegt.add(kandidat.casefold())
        i += 1
    return liste


class VertragKopieService:
    def __init__(self, db):
        self.db = db
        self._schema_ok = False

    # ------------------------------------------------------------------
    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        if self._schema_ok and not erzwingen:
            return
        if not erzwingen and self.schema_aktuell():
            self._schema_ok = True
            return
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(SCHEMA_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA, SCHEMA_STAND)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Verträge kopieren") from exc
            raise
        self._schema_ok = True

    # --- Einstellung ------------------------------------------------------
    def felder(self) -> list[str]:
        """Codes der Angaben, die standardmäßig übernommen werden."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_FELDER,))
            r = cur.fetchone()
        if r and r["wert"]:
            try:
                gueltig = {f.code for f in FELDER}
                return [c for c in json.loads(r["wert"]) if c in gueltig]
            except ValueError:
                pass
        return [f.code for f in FELDER if f.standard]

    def set_felder(self, codes: list[str]) -> None:
        gueltig = [f.code for f in FELDER if f.code in set(codes)]
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s) ON CONFLICT (schluessel) "
                        "DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();",
                        (KEY_FELDER, json.dumps(gueltig)))

    # --- Kennzeichen „Klon – noch zu prüfen“ --------------------------------
    def kennzeichen(self) -> dict[int, dict[str, Any]]:
        """Alle kopierten Verträge: {vertrag_id: {pruefen, ursprung_id, ursprung_nummer, art, erstellt_am}}."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT to_regclass('pacht.vertrag_kopie') IS NOT NULL AS da;")
            if not cur.fetchone()["da"]:
                return {}
            cur.execute("SELECT k.vertrag_id, k.pruefen, k.ursprung_id, COALESCE(u.vertragsnummer, k.ursprung_nummer) "
                        "AS ursprung_nummer, k.art, k.flaechen, k.erstellt_am, k.erstellt_von "
                        "FROM pacht.vertrag_kopie k LEFT JOIN pacht.vertrag u ON u.id = k.ursprung_id;")
            return {r["vertrag_id"]: dict(r) for r in cur.fetchall()}

    def pruefung_abschliessen(self, vertrag_ids: list[int], bearbeiter: str = "") -> int:
        """Kennzeichen entfernen; Anzahl der geänderten Verträge."""
        if not vertrag_ids:
            return 0
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.vertrag_kopie SET pruefen = FALSE, geprueft_am = NOW(), "
                        "geprueft_von = COALESCE(NULLIF(%s, ''), session_user) WHERE vertrag_id = ANY(%s) AND pruefen;",
                        (bearbeiter or "", [int(i) for i in vertrag_ids]))
            return cur.rowcount

    def als_klon_markieren(self, vertrag_id: int) -> None:
        """Kennzeichen wieder setzen (nur für bereits kopierte Verträge)."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.vertrag_kopie SET pruefen = TRUE, geprueft_am = NULL, geprueft_von = NULL "
                        "WHERE vertrag_id = %s;", (vertrag_id,))

    # --- Vorschau ----------------------------------------------------------
    def ursprung(self, vertrag_id: int) -> dict[str, Any]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT v.*, p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name "
                        "FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id WHERE v.id = %s;",
                        (vertrag_id,))
            v = cur.fetchone()
            if not v:
                raise ValueError("Den Vertrag gibt es nicht mehr.")
            v = dict(v)
            cur.execute("SELECT pf.id, pf.vertrag_id, pf.los_bezeichnung, pf.flaeche_gis_m2, pf.nutzungsart_code, "
                        "%s AS vertragsnummer FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = %s AND pf.aktiv "
                        "ORDER BY pf.id;", (v["vertragsnummer"], vertrag_id))
            v["lose"] = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT to_regclass('pacht.vertragstext_entwurf') IS NOT NULL AS da;")
            v["hat_vertragstext"] = False
            if cur.fetchone()["da"]:
                cur.execute("SELECT 1 FROM pacht.vertragstext_entwurf WHERE vertrag_id = %s LIMIT 1;", (vertrag_id,))
                v["hat_vertragstext"] = cur.fetchone() is not None
        return v

    def dokumente(self, vertrag_id: int) -> list[dict[str, Any]]:
        """Dokumente des Vertrags je Dokumentart: code, bezeichnung, anzahl (alle Versionen), titel (aktive)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT d.dokument_art_code AS code, MAX(a.bezeichnung) AS bezeichnung, COUNT(*) AS anzahl,
                       ARRAY_AGG(COALESCE(NULLIF(d.titel, ''), d.dateiname) ORDER BY d.erstellt_am)
                           FILTER (WHERE d.ist_aktiv) AS titel
                FROM pacht.dokument d JOIN pacht.dokument_art a ON a.code = d.dokument_art_code
                WHERE d.vertrag_id = %s
                GROUP BY d.dokument_art_code ORDER BY MAX(a.bezeichnung);
                """, (vertrag_id,))
            return [dict(r) for r in cur.fetchall()]

    def vorhandene_nummern(self) -> set[str]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag;")
            return {r["vertragsnummer"] for r in cur.fetchall()}

    def nummern(self, vertrag_id: int, anzahl: int) -> list[str]:
        return nummern_vorschlag(self.ursprung(vertrag_id)["vertragsnummer"], self.vorhandene_nummern(), anzahl)

    # --- Anlegen -----------------------------------------------------------
    @mit_quelle("Vertrag kopieren")
    def erstellen(self, ursprung_id: int, neue: list[dict[str, Any]], felder: list[str] | None = None,
                  flaechen: str = OHNE, status: str = "ENTWURF", pachtbeginn: date | None = None,
                  pruefen: bool = True, bearbeiter: str = "", dokument_arten: list[str] | None = None) -> list[int]:
        """
        Neue Verträge aus dem Ursprung anlegen – alles in einer Transaktion.

        - `neue`: je Vertrag {"vertragsnummer", "paechter_id"}; mehr als einer = Vervielfältigung (ohne Flächen).
        - `felder`: übernommene Angaben (Codes aus FELDER; None = Einstellung aus den Stammdaten).
        - `flaechen` (nur bei einem Vertrag): OHNE, KOPIERT oder UMGEHAENGT. Beim Umhängen ist `pachtbeginn` der
          Wechseltag: der neue Vertrag beginnt dann, die Lose des Ursprungs enden an diesem Tag, der Ursprung am
          Vortag (Status „Abgelaufen“, bei einem Tag in der Zukunft „Gekündigt“).
        - `pachtbeginn`: Beginn, wenn die Laufzeit nicht übernommen wird (ohne Angabe heute).
        - `dokument_arten` (nur bei einem Vertrag): Dokumente dieser Arten mit allen Versionen zum neuen Vertrag
          übertragen – sie gehören danach nur noch ihm.
        """
        self.ensure_schema()
        if not neue:
            raise ValueError("Bitte mindestens einen neuen Vertrag angeben.")
        if len(neue) > MAX_VERTRAEGE:
            raise ValueError(f"Höchstens {MAX_VERTRAEGE} Verträge in einem Vorgang.")
        if len(neue) > 1 and flaechen != OHNE:
            raise ValueError("Bei der Vervielfältigung werden keine Pachtflächen übernommen.")
        if len(neue) > 1 and dokument_arten:
            raise ValueError("Dokumente lassen sich nur auf einen neuen Vertrag übertragen.")
        if flaechen not in (OHNE, KOPIERT, UMGEHAENGT):
            raise ValueError(f"Unbekannte Wahl für die Pachtflächen: {flaechen}")
        if status not in STATUS:
            raise ValueError(f"Unbekannter Status: {status}")
        felder = self.felder() if felder is None else list(felder)
        u = self.ursprung(ursprung_id)
        if flaechen == UMGEHAENGT:
            if not u["lose"]:
                raise ValueError("Der Vertrag hat keine aktiven Pachtflächen zum Umhängen.")
            if not pachtbeginn:
                raise ValueError("Bitte den Tag des Wechsels angeben.")
            if u["pachtbeginn"] and pachtbeginn <= u["pachtbeginn"]:
                raise ValueError(f"Der Wechsel muss nach dem Pachtbeginn des Vertrags "
                                 f"({u['pachtbeginn']:%d.%m.%Y}) liegen.")
        # Nummern und Pächter prüfen
        nummern = [str(n.get("vertragsnummer") or "").strip() for n in neue]
        if not all(nummern):
            raise ValueError("Bitte für jeden neuen Vertrag eine Vertragsnummer angeben.")
        doppelt = {n for n in nummern if [x.casefold() for x in nummern].count(n.casefold()) > 1}
        if doppelt:
            raise ValueError(f"Vertragsnummer mehrfach angegeben: {', '.join(sorted(doppelt))}")
        belegt = sorted(n for n in nummern if n.casefold() in {x.casefold() for x in self.vorhandene_nummern()})
        if belegt:
            raise ValueError(f"Vertragsnummer schon vergeben: {', '.join(belegt)}")
        if any(not n.get("paechter_id") for n in neue):
            raise ValueError("Bitte für jeden neuen Vertrag einen Pächter wählen.")

        werte = dict(VORGABEN, vertragsart=STANDARD_ART)
        for f in FELDER:
            if f.code in felder:
                for s in f.spalten:
                    werte[s] = u[s]
        beginn = pachtbeginn if (flaechen == UMGEHAENGT or "laufzeit" not in felder) else u["pachtbeginn"]
        werte["pachtbeginn"] = beginn or date.today()
        if flaechen == UMGEHAENGT and werte.get("pachtende") and werte["pachtende"] < werte["pachtbeginn"]:
            werte["pachtende"] = None

        from .pachtflaeche_status import PachtflaecheStatusService

        status_dienst = PachtflaecheStatusService(self.db)
        status_dienst.ensure_schema()
        art = KOPIE if len(neue) == 1 else VERVIELFAELTIGUNG
        ids = []
        grund = f"Vertrag {u['vertragsnummer']} kopiert"
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true);",
                        (bearbeiter or "", grund))
            for n, nummer in zip(neue, nummern):
                cur.execute(
                    """
                    INSERT INTO pacht.vertrag (
                        vertragsnummer, paechter_id, vertragsart, status, pachtbeginn, pachtende,
                        kuendigungsfrist_monate, auto_verlaengerung_jahre, zahlungsweise, faelligkeitstag,
                        pachtzins_pauschal_eur, aktenzeichen, besondere_vereinbarungen
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id;
                    """,
                    (nummer, int(n["paechter_id"]), werte["vertragsart"], status, werte["pachtbeginn"],
                     werte["pachtende"], werte["kuendigungsfrist_monate"], werte["auto_verlaengerung_jahre"],
                     werte["zahlungsweise"], werte["faelligkeitstag"], werte["pachtzins_pauschal_eur"],
                     werte["aktenzeichen"], werte["besondere_vereinbarungen"]),
                )
                vid = cur.fetchone()["id"]
                ids.append(vid)
                cur.execute(
                    "INSERT INTO pacht.vertrag_kopie (vertrag_id, ursprung_id, ursprung_nummer, art, flaechen, pruefen, "
                    "erstellt_von) VALUES (%s, %s, %s, %s, %s, %s, COALESCE(NULLIF(%s, ''), session_user));",
                    (vid, ursprung_id, u["vertragsnummer"], art, flaechen, pruefen, bearbeiter or ""))
                if dokument_arten:
                    cur.execute("UPDATE pacht.dokument SET vertrag_id = %s WHERE vertrag_id = %s "
                                "AND dokument_art_code = ANY(%s);", (vid, ursprung_id, list(dokument_arten)))
                if "vertragstext" in felder and u["hat_vertragstext"]:
                    cur.execute("INSERT INTO pacht.vertragstext_entwurf (vertrag_id, vorlage_id, inhalt, bearbeiter) "
                                "SELECT %s, vorlage_id, inhalt, COALESCE(NULLIF(%s, ''), session_user) "
                                "FROM pacht.vertragstext_entwurf WHERE vertrag_id = %s;",
                                (vid, bearbeiter or "", ursprung_id))
                if flaechen == KOPIERT:
                    for lo in u["lose"]:
                        cur.execute(
                            """
                            INSERT INTO pacht.pacht_flaeche (
                                vertrag_id, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur,
                                flaeche_vertrag_m2, auflagen, geom)
                            SELECT %s, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur,
                                   flaeche_vertrag_m2, auflagen, geom
                            FROM pacht.pacht_flaeche WHERE id = %s RETURNING id;
                            """, (vid, lo["id"]))
                        neu_los = cur.fetchone()["id"]
                        m2 = float(lo["flaeche_gis_m2"] or 0)
                        status_dienst._protokoll(cur, vid, neu_los, EREIGNIS_KOPIE, f"Vertrag {u['vertragsnummer']}",
                                                 f"kopiert aus Vertrag {u['vertragsnummer']}", grund, bearbeiter,
                                                 0, m2, lo["los_bezeichnung"])
                elif flaechen == UMGEHAENGT:
                    for lo in u["lose"]:
                        status_dienst.weiterverpachten(cur, lo, vid, nummer, pachtbeginn,
                                                       f"Folgevertrag {nummer}", bearbeiter)
            if flaechen == UMGEHAENGT:
                ende = pachtbeginn - timedelta(days=1)
                cur.execute("UPDATE pacht.vertrag SET pachtende = %s, status = %s, aktualisiert_am = NOW() "
                            "WHERE id = %s;",
                            (ende, "ABGELAUFEN" if pachtbeginn <= date.today() else "GEKUENDIGT", ursprung_id))
        return ids

