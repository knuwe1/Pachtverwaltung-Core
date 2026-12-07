# -*- coding: utf-8 -*-
"""
Kriterien-Baukasten für Aufgaben (Issue #177, Teil 4): Bedingungen über Verträge, Pächter oder Pachtlose, z. B.
„Verträge mit Pachtende in den nächsten 2 Monaten, Hauptnutzung Grünland, Fläche > 3 ha“.

Eine Abfrage ist ein JSON-Objekt, das an der Aufgabe gespeichert wird (pacht.aufgabe.abfrage)::

    {"objekt": "VERTRAG", "verknuepfung": "UND",
     "bedingungen": [{"feld": "pachtende", "op": "in_monaten", "wert": 2},
                     {"feld": "hauptnutzung", "op": "in", "wert": ["GRUENLAND"]},
                     {"feld": "flaeche_ha", "op": ">", "wert": 3}]}

`ermitteln()` übersetzt sie in eine parametrisierte SQL-Abfrage (Feldausdrücke stammen nur aus dem Katalog FELDER,
Werte immer als Parameter) und liefert die IDs der Treffer. Relative Datumsangaben („in den nächsten n Monaten“)
beziehen sich auf den Stichtag der Ermittlung – bei einer Wiederholung also auf die neue Fälligkeit.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

from .aufgaben import OBJEKT_TEXT, PACHTLOS, PAECHTER, VERTRAG, objekte_text, plus_monate

UND, ODER = "UND", "ODER"
AUSWAHL, ZAHL, TEXT, DATUM, JA_NEIN = "auswahl", "zahl", "text", "datum", "ja_nein"

#: Operatoren je Feldtyp: Code -> Anzeigetext
OPS: dict[str, dict[str, str]] = {
    AUSWAHL: {"in": "ist einer von", "nicht_in": "ist keiner von"},
    ZAHL: {">": "größer als", ">=": "mindestens", "<": "kleiner als", "<=": "höchstens", "=": "gleich"},
    TEXT: {"enthaelt": "enthält", "nicht_enthaelt": "enthält nicht"},
    DATUM: {"in_monaten": "in den nächsten … Monaten", "vor_monaten": "in den letzten … Monaten",
            "abgelaufen": "liegt zurück", "vor": "vor dem", "ab": "ab dem", "leer": "ist leer", "gesetzt": "ist gesetzt"},
    JA_NEIN: {"ja": "ja", "nein": "nein"},
}
#: Operatoren ohne Wert
OHNE_WERT = {"abgelaufen", "leer", "gesetzt", "ja", "nein"}

VERTRAGSSTATUS = [("AKTIV", "Aktiv"), ("ENTWURF", "Entwurf"), ("GEKUENDIGT", "Gekündigt"), ("ABGELAUFEN", "Abgelaufen"),
                  ("RUHEND", "Ruhend")]

_JAHRESPACHT = """(CASE WHEN (SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung') = 'PACHTLOSE'
    THEN COALESCE({v}.pachtzins_pauschal_eur, (SELECT COALESCE(SUM(x.pachtzins_berechnet_eur), 0)
         FROM pacht.pacht_flaeche x WHERE x.vertrag_id = {v}.id AND x.aktiv))
    ELSE {v}.pachtzins_pauschal_eur END)"""
_FLAECHE_VERTRAG = ("(SELECT COALESCE(SUM(x.flaeche_gis_m2), 0) / 10000.0 FROM pacht.pacht_flaeche x "
                    "WHERE x.vertrag_id = {v}.id AND x.aktiv)")
_HAUPTNUTZUNG = ("(SELECT x.nutzungsart_code FROM pacht.pacht_flaeche x WHERE x.vertrag_id = {v}.id AND x.aktiv "
                 "GROUP BY x.nutzungsart_code ORDER BY SUM(x.flaeche_gis_m2) DESC, x.nutzungsart_code LIMIT 1)")
_GEMARKUNGEN_LOS = ("ARRAY(SELECT DISTINCT r.gemarkungsnummer::text FROM pacht.pacht_flurstueck_ref r "
                    "WHERE r.pacht_flaeche_id = {pf}.id AND r.status_zuordnung = 'AKTIV')")
_GEMARKUNGEN_VERTRAG = ("ARRAY(SELECT DISTINCT r.gemarkungsnummer::text FROM pacht.pacht_flurstueck_ref r "
                        "JOIN pacht.pacht_flaeche x ON x.id = r.pacht_flaeche_id "
                        "WHERE x.vertrag_id = {v}.id AND x.aktiv AND r.status_zuordnung = 'AKTIV')")
_NUTZUNGEN_VERTRAG = ("ARRAY(SELECT DISTINCT x.nutzungsart_code::text FROM pacht.pacht_flaeche x "
                      "WHERE x.vertrag_id = {v}.id AND x.aktiv)")
_DOKARTEN_VERTRAG = ("ARRAY(SELECT DISTINCT d.dokument_art_code::text FROM pacht.dokument d "
                     "WHERE d.vertrag_id = {v}.id AND COALESCE(d.ist_aktiv, TRUE))")
_PAECHTER_NAME = "({p}.nachname_oder_firma || COALESCE(', ' || {p}.vorname, ''))"


@dataclass
class Feld:
    code: str
    titel: str
    typ: str
    sql: str  # Ausdruck mit Platzhaltern {v} (Vertrag), {p} (Partei), {pf} (Pachtlos)
    auswahl: str | None = None  # Quelle der Auswahlwerte (siehe AUSWAHL_SQL bzw. VERTRAGSSTATUS)
    mehrwertig: bool = False  # Ausdruck ist ein Array (enthält einen der Werte)
    hinweis: str = ""


@dataclass
class Objektart:
    code: str
    basis: str  # FROM … mit Aliasen
    id_sql: str
    sortierung: str
    felder: list[Feld] = field(default_factory=list)
    filter: str = "TRUE"


FELDER: dict[str, Objektart] = {
    VERTRAG: Objektart(
        VERTRAG, "pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id", "v.id", "v.vertragsnummer",
        [
            Feld("status", "Status", AUSWAHL, "v.status", "status"),
            Feld("vertragsart", "Vertragsart", AUSWAHL, "v.vertragsart", "vertragsart"),
            Feld("pachtende", "Pachtende", DATUM, "v.pachtende"),
            Feld("kuendigungsfrist", "Ablauf der Kündigungsfrist", DATUM,
                 "(v.pachtende - make_interval(months => v.kuendigungsfrist_monate))::date",
                 hinweis="Pachtende minus Kündigungsfrist"),
            Feld("pachtbeginn", "Pachtbeginn", DATUM, "v.pachtbeginn"),
            Feld("hauptnutzung", "Hauptnutzung", AUSWAHL, _HAUPTNUTZUNG, "nutzungsart",
                 hinweis="Nutzungsart mit der größten Fläche im Vertrag"),
            Feld("nutzungsart", "enthält Nutzungsart", AUSWAHL, _NUTZUNGEN_VERTRAG, "nutzungsart", mehrwertig=True,
                 hinweis="mindestens ein aktives Pachtlos dieser Nutzungsart"),
            Feld("flaeche_ha", "Fläche (ha)", ZAHL, _FLAECHE_VERTRAG, hinweis="Summe der aktiven Pachtlose"),
            Feld("jahrespacht", "Jahrespacht (€)", ZAHL, _JAHRESPACHT),
            Feld("gemarkung", "Gemarkung", AUSWAHL, _GEMARKUNGEN_VERTRAG, "gemarkung", mehrwertig=True),
            Feld("dokumente", "hat Dokument", AUSWAHL, _DOKARTEN_VERTRAG, "dokumentart", mehrwertig=True,
                 hinweis="„ist keiner von“: z. B. Verträge ohne Vertragsscan"),
            Feld("paechter", "Pächter", TEXT, _PAECHTER_NAME),
            Feld("aktenzeichen", "Aktenzeichen", TEXT, "COALESCE(v.aktenzeichen, '')"),
            Feld("aktuell", "aktuelle Version (ohne Nachtrag)", JA_NEIN,
                 "NOT EXISTS (SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id)"),
        ],
    ),
    PACHTLOS: Objektart(
        PACHTLOS, "pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id "
                  "JOIN pacht.partei p ON p.id = v.paechter_id", "pf.id", "v.vertragsnummer, pf.los_bezeichnung",
        [
            Feld("nutzungsart", "Nutzungsart", AUSWAHL, "pf.nutzungsart_code", "nutzungsart"),
            Feld("flaeche_ha", "Fläche (ha)", ZAHL, "(pf.flaeche_gis_m2 / 10000.0)"),
            Feld("gemarkung", "Gemarkung", AUSWAHL, _GEMARKUNGEN_LOS, "gemarkung", mehrwertig=True),
            Feld("los", "Bezeichnung", TEXT, "COALESCE(pf.los_bezeichnung, '')"),
            Feld("teilflaeche", "Teilfläche eines Flurstücks", JA_NEIN, "pf.ist_teilflaeche"),
            Feld("status", "Vertragsstatus", AUSWAHL, "v.status", "status"),
            Feld("vertragsart", "Vertragsart", AUSWAHL, "v.vertragsart", "vertragsart"),
            Feld("pachtende", "Pachtende", DATUM, "v.pachtende"),
            Feld("paechter", "Pächter", TEXT, _PAECHTER_NAME),
        ],
        filter="pf.aktiv",
    ),
    PAECHTER: Objektart(
        PAECHTER, "pacht.partei p", "p.id", "p.nachname_oder_firma, p.vorname",
        [
            Feld("name", "Name", TEXT, _PAECHTER_NAME),
            Feld("ort", "Ort", TEXT, "COALESCE(p.ort, '')"),
            Feld("anzahl", "Anzahl aktiver Verträge", ZAHL,
                 "(SELECT COUNT(*) FROM pacht.vertrag x WHERE x.paechter_id = p.id AND x.status = 'AKTIV')"),
            Feld("flaeche_ha", "Fläche aktiver Verträge (ha)", ZAHL,
                 "(SELECT COALESCE(SUM(y.flaeche_gis_m2), 0) / 10000.0 FROM pacht.pacht_flaeche y "
                 "JOIN pacht.vertrag x ON x.id = y.vertrag_id WHERE x.paechter_id = p.id AND x.status = 'AKTIV' "
                 "AND y.aktiv)"),
            Feld("nutzungsart", "pachtet Nutzungsart", AUSWAHL,
                 "ARRAY(SELECT DISTINCT y.nutzungsart_code::text FROM pacht.pacht_flaeche y JOIN pacht.vertrag x "
                 "ON x.id = y.vertrag_id WHERE x.paechter_id = p.id AND x.status = 'AKTIV' AND y.aktiv)",
                 "nutzungsart", mehrwertig=True),
            Feld("pachtende", "Pachtende eines aktiven Vertrags", DATUM,
                 "(SELECT MIN(x.pachtende) FROM pacht.vertrag x WHERE x.paechter_id = p.id AND x.status = 'AKTIV')",
                 hinweis="frühestes Pachtende seiner aktiven Verträge"),
        ],
        filter="EXISTS (SELECT 1 FROM pacht.vertrag x WHERE x.paechter_id = p.id)",
    ),
}

#: Auswahlwerte aus der Datenbank: Quelle -> SQL (code, text)
AUSWAHL_SQL = {
    "vertragsart": "SELECT code, bezeichnung AS text FROM pacht.vertragsart_katalog ORDER BY bezeichnung",
    "nutzungsart": "SELECT code, bezeichnung AS text FROM pacht.nutzungsart_katalog "
                   "ORDER BY aktiv DESC, sortierung NULLS LAST, bezeichnung",
    "gemarkung": """SELECT DISTINCT r.gemarkungsnummer::text AS code,
                           COALESCE(g.bezeichnung, r.gemarkungsnummer::text) AS text
                    FROM pacht.pacht_flurstueck_ref r
                    LEFT JOIN public.ax_gemarkung g ON g.gemarkungsnummer::text = r.gemarkungsnummer::text
                    WHERE r.status_zuordnung = 'AKTIV' ORDER BY 2""",
    "dokumentart": "SELECT code, bezeichnung AS text FROM pacht.dokument_art ORDER BY bezeichnung",
}


def feld(objekt: str, code: str) -> Feld:
    for f in FELDER[objekt].felder:
        if f.code == code:
            return f
    raise ValueError(f"Unbekanntes Feld „{code}“ für {OBJEKT_TEXT.get(objekt, objekt)}")


def leere_abfrage(objekt: str = VERTRAG) -> dict[str, Any]:
    return {"objekt": objekt, "verknuepfung": UND, "bedingungen": []}


def _bedingung_sql(objekt: str, b: dict, stichtag: date) -> tuple[str, list]:
    f = feld(objekt, b.get("feld"))
    ausdruck = f.sql.format(v="v", p="p", pf="pf")
    op, wert = b.get("op"), b.get("wert")
    if op not in OPS[f.typ]:
        raise ValueError(f"„{f.titel}“: unbekannter Vergleich „{op}“")
    if op not in OHNE_WERT and wert in (None, "", []):
        raise ValueError(f"„{f.titel} {OPS[f.typ][op]}“: bitte einen Wert angeben")
    if f.typ == AUSWAHL:
        werte = [str(w) for w in (wert if isinstance(wert, (list, tuple)) else [wert])]
        if f.mehrwertig:
            treffer = f"({ausdruck} && %s::text[])"
        else:
            treffer = f"(COALESCE({ausdruck}::text, '') = ANY(%s::text[]))"
        return (treffer if op == "in" else f"NOT {treffer}"), [werte]
    if f.typ == ZAHL:
        return f"(COALESCE({ausdruck}, 0) {op} %s)", [float(wert)]
    if f.typ == TEXT:
        sql = f"({ausdruck} ILIKE %s)"
        return (sql if op == "enthaelt" else f"NOT {sql}"), [f"%{str(wert).strip()}%"]
    if f.typ == JA_NEIN:
        return (f"COALESCE({ausdruck}, FALSE)" if op == "ja" else f"NOT COALESCE({ausdruck}, FALSE)"), []
    # DATUM
    if op == "in_monaten":
        return f"({ausdruck} BETWEEN %s AND %s)", [stichtag, plus_monate(stichtag, int(wert))]
    if op == "vor_monaten":
        return f"({ausdruck} BETWEEN %s AND %s)", [plus_monate(stichtag, -int(wert)), stichtag]
    if op == "abgelaufen":
        return f"({ausdruck} < %s)", [stichtag]
    if op == "vor":
        return f"({ausdruck} < %s)", [_datum(wert)]
    if op == "ab":
        return f"({ausdruck} >= %s)", [_datum(wert)]
    return (f"({ausdruck} IS NULL)" if op == "leer" else f"({ausdruck} IS NOT NULL)"), []


def _datum(wert) -> date:
    if isinstance(wert, date):
        return wert
    return date.fromisoformat(str(wert)[:10])


def bedingung(abfrage: dict, stichtag: date | None = None) -> tuple[str, list]:
    """WHERE-Bedingung (mit den Aliasen der Objektart) und Parameter; prüft Felder, Vergleiche und Werte."""
    objekt = abfrage.get("objekt")
    if objekt not in FELDER:
        raise ValueError(f"Unbekannte Objektart: {objekt}")
    teile, werte = [], []
    for b in abfrage.get("bedingungen") or []:
        t, w = _bedingung_sql(objekt, b, stichtag or date.today())
        teile.append(t)
        werte.extend(w)
    verbinder = " OR " if abfrage.get("verknuepfung") == ODER else " AND "
    return (verbinder.join(teile) if teile else "TRUE"), werte


def sql(abfrage: dict, stichtag: date | None = None) -> tuple[str, list]:
    """SQL (IDs der Treffer, sortiert) und Parameter; prüft Felder, Vergleiche und Werte."""
    wo, werte = bedingung(abfrage, stichtag)
    art = FELDER[abfrage["objekt"]]
    return (f"SELECT {art.id_sql} AS id FROM {art.basis} WHERE {art.filter} AND ({wo}) "
            f"ORDER BY {art.sortierung};", werte)


def ermitteln(db, abfrage: dict, stichtag: date | None = None) -> list[int]:
    """IDs der Objekte, die die Abfrage erfüllen."""
    text, werte = sql(abfrage, stichtag)
    with db.get_cursor() as cur:
        cur.execute(text, werte)
        return [r["id"] for r in cur.fetchall()]


def auswahlwerte(db, quelle: str) -> list[tuple[str, str]]:
    """(Code, Anzeigetext) für ein Auswahlfeld."""
    if quelle == "status":
        return list(VERTRAGSSTATUS)
    with db.get_cursor() as cur:
        cur.execute(AUSWAHL_SQL[quelle])
        return [(str(r["code"]), str(r["text"])) for r in cur.fetchall()]


def zahl_text(z: float) -> str:
    return f"{z:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").rstrip("0").rstrip(",")


def bedingung_text(objekt: str, b: dict, namen: Callable[[str, str], str] | None = None) -> str:
    """„Pachtende in den nächsten 2 Monaten“; `namen(quelle, code)` liefert Anzeigetexte von Auswahlwerten."""
    f = feld(objekt, b.get("feld"))
    op, wert = b.get("op"), b.get("wert")
    if f.typ == AUSWAHL:
        werte = wert if isinstance(wert, (list, tuple)) else [wert]
        liste = ", ".join((namen(f.auswahl, str(w)) if namen else str(w)) for w in werte)
        return f"{f.titel} {OPS[AUSWAHL][op]} {liste}"
    if f.typ == JA_NEIN:
        return f"{f.titel}: {OPS[JA_NEIN][op]}"
    if f.typ == ZAHL:
        return f"{f.titel} {OPS[ZAHL][op]} {zahl_text(float(wert))}"
    if f.typ == TEXT:
        return f"{f.titel} {OPS[TEXT][op]} „{wert}“"
    if op == "in_monaten":
        return f"{f.titel} in den nächsten {int(wert)} Monat{'en' if int(wert) != 1 else ''}"
    if op == "vor_monaten":
        return f"{f.titel} in den letzten {int(wert)} Monat{'en' if int(wert) != 1 else ''}"
    if op in ("vor", "ab"):
        return f"{f.titel} {OPS[DATUM][op]} {_datum(wert):%d.%m.%Y}"
    return f"{f.titel} {OPS[DATUM][op]}"


def abfrage_text(abfrage: dict | None, namen: Callable[[str, str], str] | None = None) -> str:
    """Lesbare Beschreibung, z. B. „Verträge: Pachtende in den nächsten 2 Monaten und Fläche (ha) größer als 3“."""
    if not abfrage:
        return ""
    objekt = abfrage.get("objekt", VERTRAG)
    plural = objekte_text(objekt, 2).split(" ", 1)[1]
    bed = [bedingung_text(objekt, b, namen) for b in abfrage.get("bedingungen") or []]
    if not bed:
        return f"alle {plural}"
    verbinder = " oder " if abfrage.get("verknuepfung") == ODER else " und "
    return f"{plural}: {verbinder.join(bed)}"


def namen_aus_db(db) -> Callable[[str, str], str]:
    """Anzeigetexte für Auswahlwerte (mit Zwischenspeicher je Quelle)."""
    cache: dict[str, dict[str, str]] = {}

    def namen(quelle: str, code: str) -> str:
        if quelle not in cache:
            try:
                cache[quelle] = dict(auswahlwerte(db, quelle))
            except Exception:  # noqa: BLE001 – Katalog nicht erreichbar
                cache[quelle] = {}
        return cache[quelle].get(code, code)

    return namen
