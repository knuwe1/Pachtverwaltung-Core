# -*- coding: utf-8 -*-
"""
Dokumente der Verträge prüfen: die bereits abgelegten Dokumente (Vertragsscans und sonstige Dokumente) noch einmal
lesen, wie bei der Ordnerverarbeitung Dokumentart, Flurstück und Pächter erkennen und mit dem Vertrag vergleichen,
an dem das Dokument hängt.

Je Dokument entsteht ein **Befund**:
- *stimmt* – das Erkannte passt zum Vertrag,
- *Abweichung* – als andere Dokumentart erkannt, anderer Pächter, Flurstück gehört nicht zum Vertrag oder ein anderer
  Vertrag passt besser (mit Vorschlag),
- *unklar* – weder Pächter noch Flurstück erkannt,
- *nicht prüfbar* – kein PDF, kein lesbarer Text oder die Datei fehlt.

Lesen (`_erkennen`, teuer: PDF und ggf. Texterkennung) und Bewerten (`bewerten`, nur Datenbank) sind getrennt: das
Erkannte steht im Befund und lässt sich nach jeder Änderung – oder beim Laden einer gespeicherten Prüfliste – gegen
den aktuellen Stand neu bewerten, ohne die PDFs noch einmal zu lesen.

Aus der Liste heraus lässt sich jedes Dokument **neu zuordnen** (`neu_zuordnen`), in seiner **Art ändern**
(`art_aendern`: Vertragsscan <-> sonstiges Dokument) und der **Pächter des Vertrags ändern** (`paechter_aendern`,
auch mit einem aus dem Dokument neu angelegten Pächter). Zuordnen und Art ändern halten die Versionen stimmig: je
Vertrag bleibt genau ein Vertragsscan aktiv. Die Prüfung selbst ändert nichts. Erzeugte Dokumente (Lageplan,
Vertragstext) bleiben außen vor.

**Prüflisten:** Der Stand einer Prüfung (Erkanntes, Abhaken, Notizen, Bearbeitungen) lässt sich als Aufgabe
speichern (`pruefliste_speichern`, Tabelle pacht.aufgabe_pruefliste) und später wieder laden
(`pruefliste_laden` + `aus_snapshot`), um daran weiterzuarbeiten. Die DDL steht identisch in
schema/init/21_dokumentpruefung.sql (Test) und wird in bestehenden Datenbanken nur eingespielt, wenn die Versionsmarke
fehlt (Issue #49).
"""

from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
import hashlib
from pathlib import Path
import re
import tempfile
from typing import Any, Callable

from psycopg2.extras import Json

from . import ordner_import as oi
from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen
from .dokumente import SONSTIGES as ART_SONSTIGES
from .namensregeln import Partei
from .vertragsscan import DOKUMENT_ART as ART_SCAN
from .vertragsscan import bewerte_partei

SCHEMA_DDL = """
-- Gespeicherte Prüflisten (Snapshot) der Dokumentprüfung, je Aufgabe eine – zum späteren Weiterarbeiten
CREATE TABLE IF NOT EXISTS pacht.aufgabe_pruefliste (
    aufgabe_id          INTEGER PRIMARY KEY REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    art                 VARCHAR(30) NOT NULL DEFAULT 'DOKUMENTPRUEFUNG',
    daten               JSONB NOT NULL,                    -- Befunde mit Erkanntem, Haken, Notizen, Bearbeitungen
    gespeichert_am      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    gespeichert_von     VARCHAR(100)
);

COMMENT ON TABLE pacht.aufgabe_pruefliste IS
'Gespeicherter Stand einer Dokumentprüfung (Prüfliste) an einer Aufgabe – lässt sich wieder laden und weiterbearbeiten.';
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.dokumentpruefung"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]
#: Art der Prüfliste und Fassung des gespeicherten Formats
PRUEFLISTE_ART = "DOKUMENTPRUEFUNG"
SNAPSHOT_VERSION = 1

STIMMT, ABWEICHUNG, UNKLAR, NICHT_PRUEFBAR = "STIMMT", "ABWEICHUNG", "UNKLAR", "NICHT_PRUEFBAR"
STATUS_TEXT = {STIMMT: "stimmt", ABWEICHUNG: "Abweichung", UNKLAR: "unklar", NICHT_PRUEFBAR: "nicht prüfbar"}
#: geprüfte Dokumentarten und ihre Entsprechung in der Klassifizierung
ARTEN = {ART_SCAN: oi.PACHTVERTRAG, ART_SONSTIGES: oi.SONSTIGES}
ART_ZU_CODE = {v: k for k, v in ARTEN.items()}
ART_NAME = {ART_SCAN: "Pachtvertrag (Scan)", ART_SONSTIGES: "Sonstiges Dokument"}


@dataclass
class Befund:
    dokument: dict[str, Any]  # id, vertrag_id, vertragsnummer, paechter_id, paechter_name, art, titel, dateiname, …
    status: str = NICHT_PRUEFBAR
    art_erkannt: str | None = None  # oi.PACHTVERTRAG / oi.SONSTIGES
    paechter_text: str = ""
    flurstueck_text: str = ""
    abweichungen: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    vorschlag_vertrag_id: int | None = None
    vorschlag_nummer: str = ""
    vorschlag_art: str | None = None  # Dokumentart-Code, falls anders erkannt
    vorschlag_paechter_id: int | None = None  # anderer Pächter für den Vertrag (aus dem Bestand)
    vorschlag_paechter_neu: dict[str, Any] | None = None  # bzw. neu anzulegen (nicht im Bestand)
    vorschlag_paechter_name: str = ""
    #: das Erkannte (JSON-fähig, siehe `_erkennen`) – Grundlage jeder Neubewertung
    erkannt: dict[str, Any] = field(default_factory=dict)
    # Bearbeitung in der Prüfliste
    erledigt: bool = False
    notiz: str = ""
    verlauf: list[str] = field(default_factory=list)

    @property
    def vorschlag_text(self) -> str:
        teile = []
        if self.vorschlag_vertrag_id:
            teile.append(f"Vertrag {self.vorschlag_nummer}")
        if self.vorschlag_art:
            teile.append(f"Art: {ART_NAME[self.vorschlag_art]}")
        if self.vorschlag_paechter_id or self.vorschlag_paechter_neu:
            teile.append(f"Pächter des Vertrags: {self.vorschlag_paechter_name}"
                         + (" (neu anlegen)" if self.vorschlag_paechter_neu else ""))
        return "; ".join(teile)

    @property
    def hat_vorschlag(self) -> bool:
        return bool(self.vorschlag_vertrag_id or self.vorschlag_art or self.vorschlag_paechter_id
                    or self.vorschlag_paechter_neu)

    @property
    def erkannte_partei(self) -> Partei | None:
        """Der im Dokument benannte Pächter (namensregeln.Partei), falls einer erkannt wurde."""
        p = self.erkannt.get("partei")
        if not p:
            return None
        namen = {f.name for f in fields(Partei)}
        return Partei(**{k: v for k, v in p.items() if k in namen})

    def vermerken(self, text: str, bearbeiter: str = "") -> None:
        self.verlauf.append(f"{datetime.now():%d.%m.%Y %H:%M}" + (f" {bearbeiter}" if bearbeiter else "") + f": {text}")


def _json(wert):
    """Werte für den Snapshot (JSON): Datum/Zeit als ISO-Text, Mengen als Listen."""
    if isinstance(wert, (datetime, date)):
        return wert.isoformat()
    if isinstance(wert, dict):
        return {k: _json(v) for k, v in wert.items()}
    if isinstance(wert, (list, tuple, set)):
        return [_json(v) for v in wert]
    if isinstance(wert, Path):
        return str(wert)
    return wert


class DokumentPruefungService:
    def __init__(self, db, dokumente, ordner_import: oi.OrdnerImportService):
        self.db = db
        self.dokumente = dokumente
        self.ordner_import = ordner_import
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        """Tabelle der Prüflisten (setzt die Aufgaben voraus, 17_aufgaben.sql)."""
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
                raise DatenbankUpdateErforderlich("Prüflisten der Dokumentprüfung") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def dokumente_liste(self, vertrag_ids: list[int] | None = None, dokument_ids: list[int] | None = None
                        ) -> list[dict[str, Any]]:
        """Vertragsscans und sonstige Dokumente (ohne Inhalt) mit ihrem Vertrag und dessen Pächter."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT d.id, d.vertrag_id, d.dokument_art_code AS art, d.titel, d.dateiname, d.mime_type, d.version,
                       d.ist_aktiv, d.ablage, d.dateipfad, d.erstellt_am,
                       v.vertragsnummer, v.paechter_id,
                       p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                       p.nachname_oder_firma, p.vorname, p.plz, p.strasse_hausnr, p.betriebsnummer_lw,
                       ARRAY(SELECT DISTINCT r.alkis_gml_id::text
                             FROM pacht.pacht_flaeche pf
                             JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id
                             WHERE pf.vertrag_id = v.id) AS gml_ids
                FROM pacht.dokument d
                JOIN pacht.vertrag v ON v.id = d.vertrag_id
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE d.dokument_art_code = ANY(%s)
                  AND (%s::int[] IS NULL OR d.vertrag_id = ANY(%s))
                  AND (%s::int[] IS NULL OR d.id = ANY(%s))
                ORDER BY v.vertragsnummer, d.dokument_art_code, d.version NULLS LAST, d.id;
                """, (list(ARTEN), vertrag_ids, vertrag_ids, dokument_ids, dokument_ids))
            return [dict(r) for r in cur.fetchall()]

    def pruefen(self, vertrag_ids: list[int] | None = None,
                fortschritt: Callable[[int, int, str], bool | None] | None = None, ocr: bool = True
                ) -> tuple[list[Befund], bool]:
        """
        Alle Dokumente (bzw. die der genannten Verträge) prüfen – ändert nichts. `fortschritt(i, n, text)` darf False
        liefern, um abzubrechen (auch je gelesener Seite). Liefert (Befunde, abgebrochen).
        """
        liste = self.dokumente_liste(vertrag_ids)
        befunde: list[Befund] = []
        self.ordner_import._parteien = self.ordner_import._lade_parteien()
        for i, dok in enumerate(liste):
            text = f"{dok['vertragsnummer']}: {dok['titel']}"
            if fortschritt and fortschritt(i, len(liste), text) is False:
                return befunde, True

            def seite(_s: int, _n: int, t: str, i=i, text=text):
                if fortschritt and fortschritt(i, len(liste), f"{text} – {t}") is False:
                    raise oi.Abgebrochen()

            try:
                befunde.append(self._pruefe(dok, ocr, seite))
            except oi.Abgebrochen:
                return befunde, True
        if fortschritt:
            fortschritt(len(liste), len(liste), "Fertig")
        return befunde, False

    def pruefe_dokument(self, dokument_id: int, ocr: bool = True) -> Befund | None:
        """Ein einzelnes Dokument neu lesen und prüfen."""
        liste = self.dokumente_liste(dokument_ids=[dokument_id])
        if not liste:
            return None
        self.ordner_import._parteien = self.ordner_import._lade_parteien()
        return self._pruefe(liste[0], ocr, None)

    def _pruefe(self, dok: dict[str, Any], ocr: bool, seite) -> Befund:
        return self.bewerten(dok, self._erkennen(dok, ocr, seite))

    def _erkennen(self, dok: dict[str, Any], ocr: bool, seite) -> dict[str, Any]:
        """Das Dokument lesen und klassifizieren. Liefert das Erkannte JSON-fähig: lesbar, gruende, art,
        flurstueck_text, paechter_text, paechter_id, paechter_neu, partei, gml_ids, aktion, vertrag_id,
        vertragsnummer (der Vertrag, zu dem es laut Erkennung gehört)."""
        ist_pdf = (dok["mime_type"] or "").lower() == "application/pdf" or dok["dateiname"].lower().endswith(".pdf")
        if not ist_pdf:
            return {"lesbar": False, "gruende": ["kein PDF – der Inhalt lässt sich nicht lesen"]}
        try:
            inhalt = self.dokumente.read_inhalt(dok["id"])
        except Exception as exc:  # noqa: BLE001 – z. B. Datei der Dateiablage fehlt
            return {"lesbar": False, "gruende": [f"Die Datei ließ sich nicht lesen: {exc}"]}
        with tempfile.TemporaryDirectory(prefix="dokumentpruefung_") as tmp:
            pfad = Path(tmp) / "dokument.pdf"
            pfad.write_bytes(inhalt)
            d = oi.Dokument(pfad, dok["dateiname"])
            try:
                self.ordner_import.erkenne(d, ocr, seite)
            except oi.Abgebrochen:
                raise
            except Exception as exc:  # noqa: BLE001
                return {"lesbar": False, "gruende": [f"Die Datei ließ sich nicht lesen: {exc}"]}
        if not d.lesbar:
            return {"lesbar": False, "gruende": list(d.gruende)}
        return _json({
            "lesbar": True, "gruende": list(d.gruende), "art": d.art, "flurstueck_text": d.flurstueck_text,
            "paechter_text": d.paechter_text, "paechter_id": d.paechter_id, "paechter_neu": d.paechter_neu,
            "partei": asdict(d.partei) if d.partei is not None else None, "gml_ids": list(d.gml_ids),
            "aktion": d.aktion, "vertrag_id": d.vertrag_id, "vertragsnummer": d.vertragsnummer,
        })

    def bewerten(self, dok: dict[str, Any], erkannt: dict[str, Any]) -> Befund:
        """Das Erkannte mit dem Vertrag vergleichen, an dem das Dokument (jetzt) hängt – liest keine Datei."""
        b = Befund(dok, erkannt=dict(erkannt))
        if not erkannt.get("lesbar"):
            b.hinweise += list(erkannt.get("gruende") or [])
            return b
        art = erkannt.get("art")
        b.art_erkannt, b.flurstueck_text = art, erkannt.get("flurstueck_text") or ""
        partei = b.erkannte_partei
        b.paechter_text = erkannt.get("paechter_text") or (partei.anzeigename if partei else "")
        # 1. Dokumentart
        if art in ART_ZU_CODE and art != ARTEN[dok["art"]]:
            b.vorschlag_art = ART_ZU_CODE[art]
            b.abweichungen.append(f"als {ART_NAME[dok['art']]} abgelegt, erkannt als {oi.ART_TEXT[art]}")
        # 2. Pächter: direkt gegen den Pächter des Vertrags
        paechter_ok = None
        if erkannt.get("paechter_id") is not None:
            paechter_ok = int(erkannt["paechter_id"]) == dok["paechter_id"]
        elif partei is not None and partei.nachname_oder_firma:
            regeln = self.ordner_import.vertragsscan.regeln() if self.ordner_import is not None else None
            paechter_ok = bewerte_partei(partei, dok, regeln) >= oi.SICHER
            if paechter_ok:
                b.paechter_text = dok["paechter_name"]
        if paechter_ok is False:
            b.abweichungen.append(f"Pächter im Dokument: {b.paechter_text} – der Vertrag gehört {dok['paechter_name']}")
        # 3. Flurstück: mindestens eines der erkannten gehört zum Vertrag
        flurstueck_ok = None
        gml_ids = erkannt.get("gml_ids") or []
        if gml_ids:
            flurstueck_ok = bool(set(gml_ids) & set(dok["gml_ids"] or []))
            if not flurstueck_ok:
                b.abweichungen.append(f"Flurstück im Dokument ({b.flurstueck_text}) gehört nicht zu diesem Vertrag")
        # 4. passt ein anderer Vertrag?
        vid = erkannt.get("vertrag_id")
        if erkannt.get("aktion") == oi.ZUORDNEN and vid and int(vid) != dok["vertrag_id"]:
            b.vorschlag_vertrag_id, b.vorschlag_nummer = int(vid), erkannt.get("vertragsnummer") or ""
            b.abweichungen.append(f"passt zu Vertrag {b.vorschlag_nummer}")
        # 5. sonst: anderer Pächter für diesen Vertrag (aus dem Bestand oder neu)
        elif paechter_ok is False and flurstueck_ok is not False:
            if erkannt.get("paechter_id") is not None:
                b.vorschlag_paechter_id = int(erkannt["paechter_id"])
                b.vorschlag_paechter_name = b.paechter_text
            elif erkannt.get("paechter_neu"):
                b.vorschlag_paechter_neu = dict(erkannt["paechter_neu"])
                b.vorschlag_paechter_name = partei.anzeigename if partei else b.paechter_text
        b.hinweise += [g for g in erkannt.get("gruende") or []
                       if "nicht eindeutig" in g or "nicht gefunden" in g or "historisch" in g
                       or "nicht im Bestand" in g]
        if b.abweichungen:
            b.status = ABWEICHUNG
        elif paechter_ok or flurstueck_ok:
            b.status = STIMMT
        else:
            b.status = UNKLAR
            if not b.hinweise:
                b.hinweise.append("weder Pächter noch Flurstück erkannt")
        return b

    def neu_bewerten(self, befunde: list[Befund]) -> tuple[list[Befund], list[Befund]]:
        """Alle Befunde gegen den aktuellen Stand der Datenbank neu bewerten (ohne die Dateien zu lesen); Haken,
        Notiz und Verlauf bleiben. Liefert (Befunde, entfallene) – entfallen: das Dokument gibt es nicht mehr bzw.
        es ist kein Vertragsscan/sonstiges Dokument mehr."""
        if not befunde:
            return [], []
        aktuell = {d["id"]: d for d in self.dokumente_liste(dokument_ids=[b.dokument["id"] for b in befunde])}
        neu, weg = [], []
        for b in befunde:
            dok = aktuell.get(b.dokument["id"])
            if dok is None:
                weg.append(b)
                continue
            n = self.bewerten(dok, b.erkannt)
            n.erledigt, n.notiz, n.verlauf = b.erledigt, b.notiz, list(b.verlauf)
            neu.append(n)
        return neu, weg

    # ------------------------------------------------------------------
    # Ändern
    # ------------------------------------------------------------------
    @staticmethod
    def _dokument(cur, dokument_id: int) -> dict[str, Any]:
        cur.execute("SELECT d.id, d.vertrag_id, d.dokument_art_code AS art, d.version, d.ist_aktiv, d.mime_type, "
                    "d.dateiname, v.vertragsnummer FROM pacht.dokument d JOIN pacht.vertrag v ON v.id = d.vertrag_id "
                    "WHERE d.id = %s FOR UPDATE OF d;", (dokument_id,))
        d = cur.fetchone()
        if not d:
            raise ValueError("Das Dokument gibt es nicht mehr.")
        if d["art"] not in ARTEN:
            raise ValueError("Nur Vertragsscans und sonstige Dokumente lassen sich neu zuordnen oder umstellen.")
        return dict(d)

    @staticmethod
    def _als_version(cur, vertrag_id: int) -> tuple[int, bool]:
        """(nächste Versionsnummer, wird aktiv?) für einen weiteren Vertragsscan an diesem Vertrag."""
        cur.execute("SELECT COALESCE(MAX(version), 0) + 1 AS v, COALESCE(BOOL_OR(ist_aktiv), FALSE) AS aktiv "
                    "FROM pacht.dokument WHERE vertrag_id = %s AND dokument_art_code = %s;", (vertrag_id, ART_SCAN))
        r = cur.fetchone()
        return r["v"], not r["aktiv"]

    def _vermerk(self, cur, dokument_id: int, vermerk: dict[str, Any]) -> None:
        cur.execute("UPDATE pacht.dokument SET metadaten = metadaten || %s WHERE id = %s;",
                    (Json({"dokumentpruefung": dict(vermerk, am=datetime.now().isoformat(timespec="seconds"))}),
                     dokument_id))

    def neu_zuordnen(self, dokument_id: int, ziel_vertrag_id: int, bearbeiter: str = "") -> dict[str, Any]:
        """Dokument an einen anderen Vertrag hängen. Ein Vertragsscan wird dort die nächste Version (aktiv, wenn der
        Vertrag noch keinen aktiven hat); am bisherigen Vertrag wird ggf. die jüngste verbleibende Version aktiv."""
        with self.db.get_cursor(commit=True) as cur:
            d = self._dokument(cur, dokument_id)
            if int(ziel_vertrag_id) == d["vertrag_id"]:
                raise ValueError("Das Dokument hängt bereits an diesem Vertrag.")
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (ziel_vertrag_id,))
            ziel = cur.fetchone()
            if not ziel:
                raise ValueError("Den Zielvertrag gibt es nicht.")
            if d["art"] == ART_SCAN:
                version, aktiv = self._als_version(cur, ziel_vertrag_id)
                cur.execute("UPDATE pacht.dokument SET ist_aktiv = FALSE WHERE id = %s;", (dokument_id,))
                cur.execute("UPDATE pacht.dokument SET vertrag_id = %s, version = %s, ist_aktiv = %s WHERE id = %s;",
                            (ziel_vertrag_id, version, aktiv, dokument_id))
                if d["ist_aktiv"]:
                    self.dokumente._aktiviere(cur, d["vertrag_id"], ART_SCAN, None)
            else:
                cur.execute("UPDATE pacht.dokument SET vertrag_id = %s WHERE id = %s;", (ziel_vertrag_id, dokument_id))
            self._vermerk(cur, dokument_id, {"neu_zugeordnet_von": d["vertragsnummer"], "durch": bearbeiter or None})
        return {"von": d["vertragsnummer"], "nach": ziel["vertragsnummer"]}

    def art_aendern(self, dokument_id: int, art: str, bearbeiter: str = "") -> dict[str, Any]:
        """Dokumentart umstellen: Vertragsscan -> sonstiges Dokument (verlässt die Versionen des Vertragsscans) oder
        sonstiges Dokument -> Vertragsscan (wird nächste Version; nur PDF)."""
        if art not in ARTEN:
            raise ValueError(f"Unbekannte Dokumentart: {art}")
        with self.db.get_cursor(commit=True) as cur:
            d = self._dokument(cur, dokument_id)
            if d["art"] == art:
                raise ValueError(f"Das Dokument ist bereits als {ART_NAME[art]} abgelegt.")
            if art == ART_SCAN:
                if not ((d["mime_type"] or "").lower() == "application/pdf" or d["dateiname"].lower().endswith(".pdf")):
                    raise ValueError("Nur PDF-Dokumente können als Vertragsscan geführt werden.")
                version, aktiv = self._als_version(cur, d["vertrag_id"])
                cur.execute("UPDATE pacht.dokument SET dokument_art_code = %s, version = %s, ist_aktiv = %s "
                            "WHERE id = %s;", (ART_SCAN, version, aktiv, dokument_id))
            else:
                cur.execute("UPDATE pacht.dokument SET dokument_art_code = %s, version = NULL, ist_aktiv = TRUE, "
                            "dokument_datum = COALESCE(dokument_datum, erstellt_am::date) WHERE id = %s;",
                            (ART_SONSTIGES, dokument_id))
                if d["ist_aktiv"]:
                    self.dokumente._aktiviere(cur, d["vertrag_id"], ART_SCAN, None)
            self._vermerk(cur, dokument_id, {"art_geaendert_von": d["art"], "durch": bearbeiter or None})
        return {"von": ART_NAME[d["art"]], "nach": ART_NAME[art], "vertrag": d["vertragsnummer"]}

    def paechter_aendern(self, vertrag_id: int, paechter_id: int | None = None,
                         neuer_paechter: dict[str, Any] | None = None, bearbeiter: str = "",
                         dokument_id: int | None = None) -> dict[str, Any]:
        """
        Pächter des Vertrags ändern – auf einen Pächter des Bestands (`paechter_id`) oder einen neu anzulegenden
        (`neuer_paechter`: anrede, nachname_oder_firma, vorname, strasse_hausnr, plz, ort, betriebsnummer_lw,
        ansprechpartner; Pächter-Nr. P-<Jahr>-<lfd.>). Mit `dokument_id` wird der Anlass am Dokument vermerkt.
        Liefert vertrag, von, nach, partei_nr und neu (angelegt?).
        """
        if not paechter_id and not (neuer_paechter or {}).get("nachname_oder_firma", "").strip():
            raise ValueError("Bitte einen Pächter wählen.")
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT v.vertragsnummer, v.paechter_id, "
                        "p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS name "
                        "FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id "
                        "WHERE v.id = %s FOR UPDATE OF v;", (vertrag_id,))
            v = cur.fetchone()
            if not v:
                raise ValueError("Den Vertrag gibt es nicht mehr.")
            neu = not paechter_id
            if neu:
                p = {k: ((neuer_paechter or {}).get(k) or "").strip() or None
                     for k in ("anrede", "nachname_oder_firma", "vorname", "betriebsnummer_lw", "strasse_hausnr",
                               "plz", "ort", "ansprechpartner")}
                p["partei_nr"] = self._naechste_partei_nr(cur)
                p["bemerkung"] = "Angelegt aus der Dokumentprüfung" + (
                    f" – Ansprechpartner: {p['ansprechpartner']}" if p["ansprechpartner"] else "")
                cur.execute(
                    """
                    INSERT INTO pacht.partei (partei_nr, rolle, anrede, nachname_oder_firma, vorname, betriebsnummer_lw,
                                              strasse_hausnr, plz, ort, bemerkung)
                    VALUES (%(partei_nr)s, 'PAECHTER', %(anrede)s, %(nachname_oder_firma)s, %(vorname)s,
                            %(betriebsnummer_lw)s, %(strasse_hausnr)s, %(plz)s, %(ort)s, %(bemerkung)s)
                    RETURNING id;
                    """, p)
                paechter_id = cur.fetchone()["id"]
            cur.execute("SELECT partei_nr, nachname_oder_firma || COALESCE(', ' || vorname, '') AS name "
                        "FROM pacht.partei WHERE id = %s AND aktiv;", (paechter_id,))
            ziel = cur.fetchone()
            if not ziel:
                raise ValueError("Den gewählten Pächter gibt es nicht (mehr).")
            if int(paechter_id) == v["paechter_id"]:
                raise ValueError(f"Der Vertrag {v['vertragsnummer']} gehört bereits {ziel['name']}.")
            cur.execute("UPDATE pacht.vertrag SET paechter_id = %s, aktualisiert_am = NOW() WHERE id = %s;",
                        (paechter_id, vertrag_id))
            if dokument_id:
                self._vermerk(cur, dokument_id, {"paechter_geaendert": {"vertrag": v["vertragsnummer"],
                                                                        "von": v["name"], "nach": ziel["name"]},
                                                 "durch": bearbeiter or None})
        return {"vertrag": v["vertragsnummer"], "von": v["name"], "nach": ziel["name"], "partei_nr": ziel["partei_nr"],
                "paechter_id": int(paechter_id), "neu": neu}

    @staticmethod
    def _naechste_partei_nr(cur) -> str:
        praefix = f"P-{date.today().year}-"
        cur.execute("SELECT partei_nr FROM pacht.partei WHERE partei_nr LIKE %s;", (praefix + "%",))
        nummern = [int(m.group(1)) for r in cur.fetchall()
                   if (m := re.fullmatch(r"(\d+)", (r["partei_nr"] or "")[len(praefix):]))]
        return f"{praefix}{(max(nummern) + 1) if nummern else 1:03d}"

    def paechter_kandidaten(self, b: Befund) -> list[tuple[float, dict[str, Any]]]:
        """Pächter des Bestands, die zum im Dokument benannten passen (beste zuerst) – Vorauswahl im Dialog."""
        if b.erkannt.get("paechter_id"):
            return [(1.0, {"id": int(b.erkannt["paechter_id"])})]
        p = b.erkannte_partei
        if p is None or not p.nachname_oder_firma:
            return []
        return self.ordner_import.vertragsscan.paechter_vorschlaege(p)

    # ------------------------------------------------------------------
    # Prüflisten (Snapshot als Aufgabe)
    # ------------------------------------------------------------------
    @staticmethod
    def snapshot(befunde: list[Befund], umfang: dict[str, Any] | None = None, abgebrochen: bool = False,
                 geprueft_am: str | None = None) -> dict[str, Any]:
        """Stand der Prüfliste als JSON: je Dokument das Erkannte und die Bearbeitung (Haken, Notiz, Verlauf)."""
        return _json({
            "version": SNAPSHOT_VERSION,
            "geprueft_am": geprueft_am or datetime.now().isoformat(timespec="seconds"),
            "umfang": umfang,  # None = alle Verträge, sonst {"vertrag_id", "vertragsnummer"}
            "abgebrochen": bool(abgebrochen),
            "befunde": [{"dokument_id": b.dokument["id"], "titel": b.dokument.get("titel"),
                         "vertragsnummer": b.dokument.get("vertragsnummer"), "status": b.status,
                         "erkannt": b.erkannt, "erledigt": b.erledigt, "notiz": b.notiz, "verlauf": b.verlauf}
                        for b in befunde],
        })

    def aus_snapshot(self, daten: dict[str, Any]) -> tuple[list[Befund], list[dict[str, Any]]]:
        """Gespeicherte Prüfliste gegen den aktuellen Stand neu bewerten. Liefert (Befunde, entfallene Einträge)."""
        if int(daten.get("version") or 0) > SNAPSHOT_VERSION:
            raise ValueError("Die Prüfliste stammt aus einer neueren Programmversion.")
        roh = daten.get("befunde") or []
        platzhalter = [Befund({"id": int(e["dokument_id"])}, erkannt=e.get("erkannt") or {},
                              erledigt=bool(e.get("erledigt")), notiz=e.get("notiz") or "",
                              verlauf=list(e.get("verlauf") or [])) for e in roh]
        befunde, weg = self.neu_bewerten(platzhalter)
        weg_ids = {b.dokument["id"] for b in weg}
        return befunde, [e for e in roh if int(e["dokument_id"]) in weg_ids]

    def pruefliste_speichern(self, aufgabe_id: int, daten: dict[str, Any], bearbeiter: str = "") -> None:
        """Prüfliste an der Aufgabe speichern (ersetzt einen früheren Stand) und in den Notizen vermerken."""
        self.ensure_schema()
        befunde = daten.get("befunde") or []
        offen = sum(1 for e in befunde if not e.get("erledigt"))
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT erledigt_am FROM pacht.aufgabe WHERE id = %s;", (aufgabe_id,))
            a = cur.fetchone()
            if not a:
                raise ValueError("Die Aufgabe gibt es nicht mehr.")
            cur.execute(
                """
                INSERT INTO pacht.aufgabe_pruefliste (aufgabe_id, art, daten, gespeichert_am, gespeichert_von)
                VALUES (%s, %s, %s, NOW(), COALESCE(NULLIF(%s, ''), session_user))
                ON CONFLICT (aufgabe_id) DO UPDATE SET daten = EXCLUDED.daten, gespeichert_am = NOW(),
                    gespeichert_von = EXCLUDED.gespeichert_von;
                """, (aufgabe_id, PRUEFLISTE_ART, Json(daten), bearbeiter))
            cur.execute("INSERT INTO pacht.aufgabe_notiz (aufgabe_id, text, erstellt_von) "
                        "VALUES (%s, %s, COALESCE(NULLIF(%s, ''), session_user));",
                        (aufgabe_id, f"Prüfliste gespeichert: {len(befunde)} Dokument(e), {offen} offen.", bearbeiter))

    def pruefliste_laden(self, aufgabe_id: int) -> dict[str, Any] | None:
        """Gespeicherte Prüfliste der Aufgabe: aufgabe_id, titel, status, erledigt_am, daten, gespeichert_am/von."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT l.aufgabe_id, a.titel, a.status, a.erledigt_am, l.daten, l.gespeichert_am, "
                        "l.gespeichert_von FROM pacht.aufgabe_pruefliste l JOIN pacht.aufgabe a ON a.id = l.aufgabe_id "
                        "WHERE l.aufgabe_id = %s;", (aufgabe_id,))
            r = cur.fetchone()
        return dict(r) if r else None

    def prueflisten(self, mit_abgeschlossenen: bool = False) -> list[dict[str, Any]]:
        """Aufgaben mit gespeicherter Prüfliste (neueste zuerst) mit Anzahl Dokumente und offenen Einträgen."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT l.aufgabe_id, a.titel, a.status, a.zustaendig, a.erledigt_am, l.gespeichert_am,
                       l.gespeichert_von, l.daten -> 'umfang' AS umfang,
                       jsonb_array_length(l.daten -> 'befunde') AS anzahl,
                       (SELECT COUNT(*) FROM jsonb_array_elements(l.daten -> 'befunde') e
                        WHERE NOT COALESCE((e ->> 'erledigt')::boolean, FALSE))::int AS offen
                FROM pacht.aufgabe_pruefliste l JOIN pacht.aufgabe a ON a.id = l.aufgabe_id
                WHERE %s OR a.erledigt_am IS NULL
                ORDER BY l.gespeichert_am DESC;
                """, (mit_abgeschlossenen,))
            return [dict(r) for r in cur.fetchall()]

    def hat_pruefliste(self, aufgabe_id: int) -> bool:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT to_regclass('pacht.aufgabe_pruefliste') IS NOT NULL AS da;")
            if not cur.fetchone()["da"]:
                return False
            cur.execute("SELECT 1 FROM pacht.aufgabe_pruefliste WHERE aufgabe_id = %s;", (aufgabe_id,))
            return cur.fetchone() is not None
