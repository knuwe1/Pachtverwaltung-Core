# -*- coding: utf-8 -*-
"""
Pächter-Paket: die Daten eines Pächters als **eine verschlüsselte HTML-Datei**, die in jedem Browser läuft (Windows,
Linux, Android) – ohne Installation und ohne Server. Inhalt:

- Übersicht (Verträge, Fläche, Jahrespacht, Fristen), Verträge mit Pachtlosen, Flächenliste,
- Karte: eigene Pachtflächen über den Flurstücksgrenzen der Umgebung (nur Nummer und Gemarkung, **keine
  Eigentümer**); online mit der Hintergrundkarte basemap.de (BKG), offline nur die Flurstücksgrenzen,
- Auswertungen, Dokumente (Vertragsscan, Lageplan, Vertragstext immer; sonstige Dokumente nur, wenn sie für den
  Pächter freigegeben sind: pacht.dokument.fuer_paechter), Export der Flächen als CSV und GeoJSON,
- Gespeicherte Angaben (Auskunft nach Art. 15 DSGVO, #29): Kontaktdaten, Bankverbindung, SEPA-Mandat,
  Kassenzeichen, Bemerkung und die Vorgänge zum Pächter und zu seinen Verträgen (ohne Namen der Bearbeiter).

Aufbau: Container (Kopf-JSON + Dokumentinhalte) → zlib → AES-256-CTR + HMAC (core/paket_krypto.py) → Base64 in der
Vorlage web/paechter_paket.html (mit eingebettetem Leaflet). Jede Erzeugung steht im Vorgang des Pächters.

Die DDL (Freigabe-Spalte, Katalogeintrag) steht identisch in schema/init/23_paechter_paket.sql.
"""

import base64
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import zlib
from typing import Any

from . import paket_krypto
from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen

SCHEMA_DDL = """
-- Sonstige Dokumente für das Pächter-Paket freigeben (Vertragsscan, Lageplan und Vertragstext gehören immer dazu)
ALTER TABLE pacht.dokument ADD COLUMN IF NOT EXISTS fuer_paechter BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN pacht.dokument.fuer_paechter IS
'Sonstiges Dokument wird im Pächter-Paket mitgegeben (Vertragsscan, Lageplan, Vertragstext immer).';

-- Vorgänge: Katalogeintrag und lesbarer Feldname (falls die Vorgänge eingerichtet sind)
DO $$
BEGIN
    IF to_regclass('pacht.vorgang_aktionsart') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_aktionsart (code, bezeichnung, ebene, begruendung, sortierung)
        VALUES ('PAECHTER_AUSKUNFT', 'Pächter-Paket (Auskunft) erstellt', 'FACHLICH', 'OPTIONAL', 26)
        ON CONFLICT (code) DO NOTHING;
    END IF;
    IF to_regclass('pacht.vorgang_feld') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_feld (tabelle, spalte, bezeichnung)
        VALUES ('dokument', 'fuer_paechter', 'für Pächter freigegeben')
        ON CONFLICT (tabelle, spalte) DO NOTHING;
    END IF;
END $$;
"""

KEY_SCHEMA = "schema.paechter_paket"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

#: Dokumentarten, die immer mitgegeben werden (aktive Version)
IMMER = ("VERTRAG_SCAN", "LAGEPLAN", "VERTRAGSTEXT")
#: größere Dokumente werden nicht eingebettet (Hinweis im Paket)
MAX_DOKUMENT_MB = 25
MAX_VORGAENGE = 2000  # neueste Einträge im Abschnitt „Gespeicherte Angaben“
#: höchstens so viele Flurstücke der Umgebung, Abstand um die Pachtflächen (m)
MAX_FLURSTUECKE, UMGEBUNG_M = 6000, 150
STATUS_TEXT = {"AKTIV": "aktiv", "ENTWURF": "Entwurf", "GEKUENDIGT": "gekündigt", "ABGELAUFEN": "abgelaufen",
               "RUHEND": "ruhend"}
VORLAGE = Path(__file__).resolve().parent / "web" / "paechter_paket.html"
LEAFLET = Path(__file__).resolve().parent / "web" / "leaflet"


def leaflet_lizenz() -> str:
    """Lizenztext von Leaflet für den Kommentar im Kopf des Pächter-Pakets (darf ihn nicht beenden)."""
    text = (LEAFLET / "LICENSE").read_text(encoding="utf-8").strip()
    if "--" in text:
        raise RuntimeError("Lizenztext von Leaflet passt nicht in einen HTML-Kommentar.")
    return text


#: Zeichen für erzeugte Passwörter (ohne leicht verwechselbare wie 0/O, 1/l/I)
PASSWORT_ZEICHEN = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def passwort_erzeugen(gruppen: int = 3, laenge: int = 4) -> str:
    """Zufälliges, gut lesbares Passwort, z. B. „Kp7m-W4xr-Z9tf“ (rund 70 Bit)."""
    return "-".join("".join(secrets.choice(PASSWORT_ZEICHEN) for _ in range(laenge)) for _ in range(gruppen))


#: Mindestlänge selbst gewählter Passwörter; erzeugte („Kp7m-W4xr-Z9tf“) haben genau diese Länge (Core #13)
PASSWORT_MIN = 14

#: Dokumentarten, die das Paket im Browser direkt anzeigt; alle übrigen bietet es nur zum Speichern an
#: (application/octet-stream), damit z. B. HTML oder SVG aus der Ablage nicht im Browser ausgeführt wird.
MIME_ANZEIGEN = ("application/pdf", "image/png", "image/jpeg")


def mime_sicher(mime: str | None) -> str:
    m = (mime or "").split(";")[0].strip().lower()
    return m if m in MIME_ANZEIGEN else "application/octet-stream"


def passwort_pruefen(passwort: str) -> str | None:
    """Fehlermeldung, falls das Passwort zu schwach ist, sonst None."""
    if len(passwort or "") < PASSWORT_MIN:
        return f"Das Passwort muss mindestens {PASSWORT_MIN} Zeichen lang sein."
    if len(set(passwort)) < 5:
        return "Das Passwort ist zu einfach."
    return None


def dateiname(paechter: dict, stand: date, partei_id: int | None = None) -> str:
    """Dateiname ohne Namen des Pächters (die Datei geht per E-Mail oder Stick weiter): Pächter-Nr., sonst die
    interne Nummer (Core #13). Welche Datei zu wem gehört, zeigen Ergebnisliste und Passwortliste."""
    kennung = re.sub(r"[^0-9A-Za-z_-]+", "_", str(paechter.get("nr") or "")).strip("_")[:30]
    if not kennung:
        kennung = f"P{partei_id}" if partei_id else "Paechter"
    return f"Pachtdaten_{kennung}_{stand:%Y-%m-%d}.html"


class PaechterPaketService:
    def __init__(self, db, dokumente=None):
        self.db = db
        self.dokumente = dokumente
        self._schema_ok = False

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
                raise DatenbankUpdateErforderlich("Pächter-Paket") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def freigeben(self, dokument_id: int, freigegeben: bool = True) -> None:
        """Sonstiges Dokument für das Pächter-Paket freigeben bzw. die Freigabe zurücknehmen."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.dokument SET fuer_paechter = %s WHERE id = %s;", (bool(freigegeben), dokument_id))

    def freigegeben(self, dokument_id: int) -> bool:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT fuer_paechter FROM pacht.dokument WHERE id = %s;", (dokument_id,))
            r = cur.fetchone()
        return bool(r and r["fuer_paechter"])

    def paechter_liste(self) -> list[dict[str, Any]]:
        """Pächter mit mindestens einem Vertrag (ohne Entwürfe): id, name, partei_nr, ort, vertraege."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT p.id, p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS name, p.partei_nr, p.ort,
                       COUNT(v.id)::int AS vertraege
                FROM pacht.partei p JOIN pacht.vertrag v ON v.paechter_id = p.id AND v.status <> 'ENTWURF'
                GROUP BY p.id ORDER BY p.nachname_oder_firma, p.vorname;
                """)
            return [dict(r) for r in cur.fetchall()]

    def daten(self, partei_id: int, stand: datetime | None = None) -> tuple[dict[str, Any], list[bytes]]:
        """Inhalt des Pakets: Kopf-JSON (Verträge, Lose, Flurstücke, Dokumentliste) und die Dokumentinhalte."""
        from .repository import PachtRepository

        self.ensure_schema()
        stand = stand or datetime.now()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.partei WHERE id = %s;", (partei_id,))
            p = cur.fetchone()
            if not p:
                raise ValueError("Den Pächter gibt es nicht.")
            p = dict(p)
        vertraege = [v for v in PachtRepository(self.db).list_vertraege()
                     if v["paechter_id"] == partei_id and v["status"] != "ENTWURF"]
        if not vertraege:
            raise ValueError(f"{p['nachname_oder_firma']} hat keine Pachtverträge.")
        vids = [v["id"] for v in vertraege]
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT pf.id, pf.vertrag_id, pf.los_bezeichnung, pf.nutzungsart_code,
                       COALESCE(n.bezeichnung, pf.nutzungsart_code) AS nutzung, pf.flaeche_gis_m2, pf.flaeche_vertrag_m2,
                       pf.preis_pro_einheit_eur, pf.berechnungsmodus, pf.pachtzins_berechnet_eur, pf.auflagen,
                       ST_AsGeoJSON(ST_Transform(pf.geom, 4326), 7)::json AS geom,
                       (SELECT string_agg(COALESCE(g.bezeichnung, 'Gemarkung ' || r.gemarkungsnummer) || ', Flur '
                                          || r.flurnummer || ', Flst. ' || r.zaehler
                                          || COALESCE('/' || r.nenner, '')
                                          || CASE WHEN r.ist_teilflaeche_von_fs THEN ' (teilweise)' ELSE '' END,
                                          '; ' ORDER BY r.gemarkungsnummer, r.flurnummer, r.zaehler, r.nenner)
                        FROM pacht.pacht_flurstueck_ref r
                        LEFT JOIN public.ax_gemarkung g ON g.gemarkungsnummer::text = r.gemarkungsnummer::text
                             AND g.endet IS NULL
                        WHERE r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV') AS flurstuecke
                FROM pacht.pacht_flaeche pf
                LEFT JOIN pacht.nutzungsart_katalog n ON n.code = pf.nutzungsart_code
                WHERE pf.vertrag_id = ANY(%s) AND pf.aktiv AND pf.geom IS NOT NULL
                ORDER BY pf.vertrag_id, pf.los_bezeichnung;
                """, (vids,))
            lose = [dict(r) for r in cur.fetchall()]
            flurstuecke = []
            if lose:  # Umgebung: Flurstücksgrenzen mit Nummer und Gemarkung – ohne Eigentümer
                cur.execute(
                    f"""
                    SELECT f.flurstuecksnummer_kurz AS nr, f.gemarkung_name AS gemarkung, f.flurnummer AS flur,
                           ST_AsGeoJSON(ST_Transform(ST_SimplifyPreserveTopology(f.wkb_geometry, 0.2), 4326), 6)::json
                               AS geom
                    FROM public.v_alkis_flurstuecke_aktuell f
                    WHERE EXISTS (SELECT 1 FROM pacht.pacht_flaeche pf WHERE pf.id = ANY(%s)
                                  AND ST_DWithin(f.wkb_geometry, pf.geom, {UMGEBUNG_M}))
                    LIMIT {MAX_FLURSTUECKE};
                    """, ([lo["id"] for lo in lose],))
                flurstuecke = [dict(r) for r in cur.fetchall()]
            cur.execute(
                """
                SELECT d.id, d.vertrag_id, d.dokument_art_code AS art, a.bezeichnung AS art_text, d.titel, d.dateiname,
                       d.mime_type, d.dokument_datum, d.version, d.groesse_bytes
                FROM pacht.dokument d JOIN pacht.dokument_art a ON a.code = d.dokument_art_code
                WHERE d.vertrag_id = ANY(%s)
                  AND ((d.dokument_art_code = ANY(%s) AND COALESCE(d.ist_aktiv, TRUE)) OR d.fuer_paechter)
                ORDER BY d.vertrag_id, a.bezeichnung, d.blatt_nr NULLS FIRST, d.titel;
                """, (vids, list(IMMER)))
            dokumente = [dict(r) for r in cur.fetchall()]
            vorgaenge = []
            cur.execute("SELECT to_regclass('pacht.vorgang_aktion') IS NOT NULL AS da;")
            if cur.fetchone()["da"]:  # Auskunft nach Art. 15 DSGVO (#29): Vorgänge zum Pächter und zu seinen Verträgen
                cur.execute(
                    """
                    SELECT a.zeitpunkt, v.objekt_art, v.bezeichnung, COALESCE(k.bezeichnung, a.aktion) AS aktion,
                           a.text, a.grund
                    FROM pacht.vorgang_aktion a
                    JOIN pacht.vorgang v ON v.id = a.vorgang_id
                    LEFT JOIN pacht.vorgang_aktionsart k ON k.code = a.aktion
                    WHERE a.ebene <> 'TECHNISCH'
                      AND ((v.objekt_art = 'PAECHTER' AND v.objekt_schluessel = %s)
                           OR (v.objekt_art = 'VERTRAG' AND v.objekt_schluessel = ANY(%s)))
                    ORDER BY a.zeitpunkt DESC, a.id DESC
                    LIMIT %s;
                    """, (str(partei_id), [str(v) for v in vids], MAX_VORGAENGE))
                vorgaenge = [dict(r) for r in cur.fetchall()]
        gemeinde = {}
        try:
            from .vertragstext import VertragstextService
            gemeinde = VertragstextService(self.db).verpaechter()
        except Exception:  # noqa: BLE001 – Angaben zum Verpächter sind optional
            gemeinde = {}

        nummern = {v["id"]: v["vertragsnummer"] for v in vertraege}
        inhalte, doks = [], []
        for d in dokumente:
            eintrag = {"titel": d["titel"], "art": d["art_text"], "vertrag": nummern.get(d["vertrag_id"]),
                       "datum": d["dokument_datum"].isoformat() if d["dokument_datum"] else None,
                       "mime": mime_sicher(d["mime_type"]), "dateiname": d["dateiname"],
                       "version": d["version"]}
            groesse = d["groesse_bytes"] or 0
            if groesse > MAX_DOKUMENT_MB * 1024 * 1024 or self.dokumente is None:
                eintrag["hinweis"] = "liegt nicht bei (zu groß) – bitte bei der Gemeinde anfordern"
            else:
                try:
                    inhalt = self.dokumente.read_inhalt(d["id"])
                    eintrag["index"] = len(inhalte)
                    inhalte.append(inhalt)
                except Exception:  # noqa: BLE001 – z. B. Datei der Dateiablage fehlt
                    eintrag["hinweis"] = "Datei nicht verfügbar – bitte bei der Gemeinde anfordern"
            doks.append(eintrag)

        def iso(x):
            return x.isoformat() if hasattr(x, "isoformat") else x

        def zahl(x):
            return None if x is None else float(x)

        kopf = {
            "version": 1,
            "stand": stand.isoformat(timespec="minutes"),
            "gemeinde": {k: gemeinde.get(k) or "" for k in ("name", "anschrift", "ort")},
            "paechter": {"name": ", ".join(x for x in (p["nachname_oder_firma"], p.get("vorname")) if x),
                         "nr": p.get("partei_nr") or "", "anrede": p.get("anrede") or "",
                         "anschrift": ", ".join(x for x in (p.get("strasse_hausnr"),
                                                             " ".join(y for y in (p.get("plz"), p.get("ort")) if y)) if x),
                         "betriebsnummer": p.get("betriebsnummer_lw") or ""},
            # alle gespeicherten Angaben zur Person (Auskunft nach Art. 15 DSGVO, #29); ohne Namen der Bearbeiter
            "angaben": {"telefon": p.get("telefon") or "", "email": p.get("email") or "",
                        "iban": p.get("iban") or "", "sepa_mandat": p.get("sepa_mandat_ref") or "",
                        "kassenzeichen": p.get("kassenzeichen_hkr") or "", "bemerkung": p.get("bemerkung") or "",
                        "aktiv": bool(p.get("aktiv", True)), "erfasst": iso(p.get("erstellt_am")),
                        "geaendert": iso(p.get("aktualisiert_am"))},
            "vorgaenge": [{"zeit": iso(a["zeitpunkt"]),
                           "bezug": ("Vertrag " if a["objekt_art"] == "VERTRAG" else "") + (a["bezeichnung"] or ""),
                           "aktion": a["aktion"] or "", "text": a["text"] or "", "grund": a["grund"] or ""}
                          for a in vorgaenge],
            "vertraege": [{
                "id": v["id"], "nr": v["vertragsnummer"], "art": v.get("vertragsart") or "",
                "status": STATUS_TEXT.get(v["status"], v["status"]), "status_code": v["status"],
                "beginn": iso(v["pachtbeginn"]), "ende": iso(v["pachtende"]),
                "kuendigungsfrist": v.get("kuendigungsfrist_monate"), "verlaengerung": v.get("auto_verlaengerung_jahre"),
                "zahlungsweise": v.get("zahlungsweise") or "", "jahrespacht": zahl(v.get("jahrespacht_eur")),
                "aktenzeichen": v.get("aktenzeichen") or "", "ha": zahl(v.get("gesamt_flaeche_ha")),
            } for v in vertraege],
            "lose": [{
                "id": lo["id"], "vertrag_id": lo["vertrag_id"], "vertrag": nummern.get(lo["vertrag_id"]),
                "los": lo["los_bezeichnung"] or f"Pachtlos {lo['id']}", "nutzung": lo["nutzung"] or "",
                "nutzung_code": lo["nutzungsart_code"] or "", "m2": zahl(lo["flaeche_gis_m2"]),
                "m2_vertrag": zahl(lo["flaeche_vertrag_m2"]), "preis": zahl(lo["preis_pro_einheit_eur"]),
                "modus": lo["berechnungsmodus"] or "", "pachtzins": zahl(lo["pachtzins_berechnet_eur"]),
                "auflagen": lo["auflagen"] or "", "flurstuecke": lo["flurstuecke"] or "", "geom": lo["geom"],
            } for lo in lose],
            "flurstuecke": [{"nr": f["nr"], "gemarkung": f["gemarkung"] or "", "flur": f["flur"], "geom": f["geom"]}
                            for f in flurstuecke],
            "dokumente": doks,
        }
        return kopf, inhalte

    @staticmethod
    def container(kopf: dict, inhalte: list[bytes]) -> bytes:
        """Kopf und Inhalte in einem Block: „PP1“, Länge des Kopfes, Kopf-JSON, Längen und Inhalte."""
        kopf = dict(kopf, laengen=[len(x) for x in inhalte])
        roh = json.dumps(kopf, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
        return b"PP1" + struct.pack(">I", len(roh)) + roh + b"".join(inhalte)

    def html(self, kopf: dict, inhalte: list[bytes], passwort: str, iterationen: int = paket_krypto.ITERATIONEN) -> str:
        """Fertige HTML-Datei (Daten komprimiert und verschlüsselt)."""
        fehler = passwort_pruefen(passwort)
        if fehler:
            raise ValueError(fehler)
        daten = zlib.compress(self.container(kopf, inhalte), 6)
        k = paket_krypto.verschluesseln(daten, passwort, iterationen)
        # Die Hülle steht im Klartext und ist nicht vom MAC gedeckt: nur, was zum Entschlüsseln nötig ist – kein
        # Name, keine Gemeinde, kein Stand (Core #13). Eine veränderte Rundenzahl führt nur zu „Passwort falsch“.
        huelle = {x: k[x] for x in ("format", "salz", "iv", "iterationen", "mac")}
        vorlage = VORLAGE.read_text(encoding="utf-8")
        ersetzt = {
            # vollständiger Lizenztext von Leaflet (BSD-2-Clause verlangt ihn bei jeder Weitergabe)
            "/*LEAFLET_LIZENZ*/": leaflet_lizenz(),
            "/*LEAFLET_CSS*/": (LEAFLET / "leaflet.css").read_text(encoding="utf-8"),
            "/*LEAFLET_JS*/": (LEAFLET / "leaflet.js").read_text(encoding="utf-8"),
            "__HUELLE__": _json_im_skript(huelle),
            "__DATEN__": base64.b64encode(k["geheim"]).decode("ascii"),
        }
        return _einsetzen(vorlage, ersetzt)

    def erzeugen(self, partei_id: int, passwort: str, ordner: str | Path, bearbeiter: str = "") -> dict[str, Any]:
        """Paket für den Pächter in `ordner` speichern und im Vorgang des Pächters vermerken. Liefert pfad,
        paechter, vertraege, lose, dokumente, bytes."""
        stand = datetime.now()
        kopf, inhalte = self.daten(partei_id, stand)
        text = self.html(kopf, inhalte, passwort)
        ziel = Path(ordner) / dateiname(kopf["paechter"], stand.date(), partei_id)
        ziel.write_text(text, encoding="utf-8")
        ergebnis = {"pfad": ziel, "paechter": kopf["paechter"]["name"], "vertraege": len(kopf["vertraege"]),
                    "lose": len(kopf["lose"]), "dokumente": sum(1 for d in kopf["dokumente"] if "index" in d),
                    "bytes": ziel.stat().st_size}
        self._vorgang(partei_id, kopf, ergebnis, bearbeiter)
        return ergebnis

    def _vorgang(self, partei_id: int, kopf: dict, e: dict, bearbeiter: str) -> None:
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("SELECT to_regclass('pacht.vorgang_aktion') IS NOT NULL AS da;")
                if not cur.fetchone()["da"]:
                    return
                cur.execute(
                    "SELECT pacht.fn_vorgang_aktion('PAECHTER', %s, %s, 'PAECHTER_AUSKUNFT', 'FACHLICH', %s, %s, "
                    "NULL, NULL, NULLIF(%s, ''), 'Pächter-Paket');",
                    (str(partei_id), kopf["paechter"]["name"],
                     f"Pächter-Paket erstellt: {e['vertraege']} Vertrag/Verträge, {e['lose']} Pachtfläche(n), "
                     f"{e['dokumente']} Dokument(e) – Stand {kopf['stand'].replace('T', ' ')}",
                     json.dumps({"datei": e["pfad"].name, "bytes": e["bytes"],
                                 "vertraege": [v["nr"] for v in kopf["vertraege"]]}, ensure_ascii=False),
                     bearbeiter))
        except Exception:  # noqa: BLE001 – das Paket ist erzeugt; der Vermerk ist nachrangig
            pass


def _json_im_skript(wert) -> str:
    """JSON für <script type="application/json">: <, > und & als \\u-Escape, damit weder „</script“ noch „<!--“
    den Skriptblock beenden oder umschalten (Core #13)."""
    return (json.dumps(wert, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _einsetzen(vorlage: str, ersetzt: dict[str, str]) -> str:
    """Alle Marken in einem Durchgang ersetzen: eingesetzte Werte werden nicht erneut nach Marken durchsucht
    (ein Name mit „__DATEN__“ landet also nicht an falscher Stelle). Jede Marke muss genau einmal vorkommen."""
    for marke in ersetzt:
        if vorlage.count(marke) != 1:
            raise RuntimeError(f"Vorlage des Pächter-Pakets unvollständig ({marke}).")
    muster = re.compile("|".join(re.escape(m) for m in ersetzt))
    return muster.sub(lambda t: ersetzt[t.group(0)], vorlage)
