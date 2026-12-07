# -*- coding: utf-8 -*-
"""
Regeln des Kartenfilters (Flurstücke filtern, Issue #2) als SQL-Filter (Subset-String) für den Layer
„ALKIS Flurstücke (aktuell)“ und – passend dazu – für die Pachtflächen.

Drei Arten von Regeln (je ein dict, gespeichert in pacht.alkis_filter_preset.rules_json):

- **ALKIS-Merkmal** des Flurstücks: ``{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}``
  (SQL dazu in core/kartenfilter_regeln.py: build_rule_sql).
- **Pachtdaten** – Merkmal von Vertrag, Pachtlos oder Pächter aus dem Katalog des Kriterien-Baukastens
  (core/aufgaben_abfrage.py): ``{"field": "pacht:VERTRAG:status", "operator": "in", "value": ["AKTIV"]}``.
  Ein Flurstück erfüllt die Regel, wenn auf ihm ein aktives Pachtlos liegt, für das die Bedingung gilt; eine
  Pachtfläche, wenn sie selbst sie erfüllt. Dazu ``pacht:verpachtet`` (ja/nein): Flurstücke mit bzw. ohne aktives
  Pachtlos.
- **Räumlich** – Lage zu Objekten eines Layers: ``{"field": "raum", "operator": "schneidet" | "vollstaendig" |
  "abstand", "value": <Abstand in m>, "wkt": <Gebiete, EPSG:25832>, "layer": <Name>, "anzahl": <Objekte>}``.
  Die Gebiete stehen als WKT in der Regel, damit eine gespeicherte Vorlage auch ohne den Layer gilt.

Werte werden nie ungeprüft übernommen: Texte werden maskiert, Zahlen und Daten geprüft, Feldausdrücke stammen nur
aus dem Katalog. Relative Datumsangaben („in den nächsten n Monaten“) rechnen mit CURRENT_DATE – sie bleiben auch in
gespeicherten Vorlagen aktuell.
"""

from datetime import date
from typing import Any

from . import aufgaben_abfrage as aa
from .aufgaben import PACHTLOS, PAECHTER, VERTRAG

PACHT_PRAEFIX = "pacht:"
VERPACHTET = "pacht:verpachtet"
RAUM = "raum"
SCHNEIDET, VOLLSTAENDIG, ABSTAND = "schneidet", "vollstaendig", "abstand"
RAUM_OPS = {SCHNEIDET: "liegt (teilweise) in", VOLLSTAENDIG: "liegt ganz in", ABSTAND: "höchstens … m entfernt von"}
#: Toleranz (m) für „liegt ganz in“: Rundung und Digitalisierung an gemeinsamen Grenzen
TOLERANZ_M = 0.5
OBJEKT_TITEL = {VERTRAG: "Vertrag", PACHTLOS: "Pachtlos", PAECHTER: "Pächter"}

#: Feldauswahl je Objektart (Doppelungen weggelassen: Vertragsmerkmale der Pachtlose, Name des Pächters)
_FELDER_JE_OBJEKT = {
    VERTRAG: None,  # alle
    PACHTLOS: ("nutzungsart", "flaeche_ha", "gemarkung", "los", "teilflaeche"),
    PAECHTER: ("ort", "anzahl", "flaeche_ha", "nutzungsart", "pachtende"),
}

_BASIS_LOSE = ("pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id "
               "JOIN pacht.partei p ON p.id = v.paechter_id")
_FLURSTUECKE_MIT_LOS = ('"gml_id" IN (SELECT r.alkis_gml_id FROM pacht.pacht_flurstueck_ref r '
                        "JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id "
                        "JOIN pacht.vertrag v ON v.id = pf.vertrag_id JOIN pacht.partei p ON p.id = v.paechter_id "
                        "WHERE r.status_zuordnung = 'AKTIV' AND pf.aktiv AND ({bedingung}))")
_LOSE_MIT = '"id" IN (SELECT pf.id FROM ' + _BASIS_LOSE + " WHERE {bedingung})"


def pacht_felder() -> list[tuple[str, str, aa.Feld]]:
    """(Schlüssel, Anzeigetext, Feld) aller Pachtdaten-Merkmale für den Kartenfilter."""
    ergebnis = [(VERPACHTET, "Pachtdaten: verpachtet (aktives Pachtlos)",
                 aa.Feld("verpachtet", "verpachtet", aa.JA_NEIN, "TRUE"))]
    for objekt, auswahl in _FELDER_JE_OBJEKT.items():
        for f in aa.FELDER[objekt].felder:
            if auswahl is None or f.code in auswahl:
                ergebnis.append((f"{PACHT_PRAEFIX}{objekt}:{f.code}", f"{OBJEKT_TITEL[objekt]}: {f.titel}", f))
    return ergebnis


def pacht_feld(schluessel: str) -> aa.Feld:
    if schluessel == VERPACHTET:
        return pacht_felder()[0][2]
    try:
        _praefix, objekt, code = schluessel.split(":", 2)
        return aa.feld(objekt, code)
    except ValueError as exc:
        raise ValueError(f"Unbekanntes Merkmal der Pachtdaten: {schluessel}") from exc


def ist_pacht(rule: dict) -> bool:
    return str(rule.get("field") or "").startswith(PACHT_PRAEFIX)


def ist_raum(rule: dict) -> bool:
    return rule.get("field") == RAUM


def _text(wert) -> str:
    return "'" + str(wert).replace("'", "''") + "'"


def _zahl(wert) -> str:
    try:
        z = float(str(wert).strip().replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"„{wert}“ ist keine Zahl") from exc
    return str(int(z)) if z.is_integer() else repr(z)


def _datum(wert) -> str:
    if isinstance(wert, date):
        d = wert
    else:
        s = str(wert).strip()
        try:
            d = date.fromisoformat(s[:10]) if "-" in s else date(*reversed([int(x) for x in s.split(".")[:3]]))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"„{wert}“ ist kein Datum") from exc
    return f"DATE '{d.isoformat()}'"


def _werte(wert) -> list[str]:
    if isinstance(wert, (list, tuple)):
        return [str(w) for w in wert if str(w) != ""]
    return [w.strip() for w in str(wert or "").split(",") if w.strip()]


def pacht_bedingung(rule: dict) -> str:
    """Bedingung über ein Pachtlos (Aliase pf, v, p) – ohne Parameter, mit maskierten Werten."""
    f = pacht_feld(rule["field"])
    op, wert = rule.get("operator"), rule.get("value")
    if op not in aa.OPS[f.typ]:
        raise ValueError(f"„{f.titel}“: unbekannter Vergleich „{op}“")
    ausdruck = f.sql.format(v="v", p="p", pf="pf")
    if f.typ == aa.AUSWAHL:
        werte = _werte(wert)
        if not werte:
            raise ValueError(f"„{f.titel}“: bitte mindestens einen Wert wählen")
        liste = "ARRAY[" + ", ".join(_text(w) for w in werte) + "]::text[]"
        treffer = f"({ausdruck} && {liste})" if f.mehrwertig else f"(COALESCE({ausdruck}::text, '') = ANY({liste}))"
        return treffer if op == "in" else f"NOT {treffer}"
    if f.typ == aa.ZAHL:
        return f"(COALESCE({ausdruck}, 0) {op} {_zahl(wert)})"
    if f.typ == aa.TEXT:
        muster = _text(f"%{str(wert or '').strip()}%")
        return f"({ausdruck} ILIKE {muster})" if op == "enthaelt" else f"NOT ({ausdruck} ILIKE {muster})"
    if f.typ == aa.JA_NEIN:
        return f"COALESCE({ausdruck}, FALSE)" if op == "ja" else f"NOT COALESCE({ausdruck}, FALSE)"
    # Datum – relativ zum Tag der Anzeige
    if op in ("in_monaten", "vor_monaten"):
        n = int(float(str(wert).replace(",", ".")))
        if n < 0:
            raise ValueError(f"„{f.titel}“: bitte eine positive Zahl von Monaten angeben")
        if op == "in_monaten":
            return f"({ausdruck} BETWEEN CURRENT_DATE AND (CURRENT_DATE + make_interval(months => {n}))::date)"
        return f"({ausdruck} BETWEEN (CURRENT_DATE - make_interval(months => {n}))::date AND CURRENT_DATE)"
    if op == "abgelaufen":
        return f"({ausdruck} < CURRENT_DATE)"
    if op == "vor":
        return f"({ausdruck} < {_datum(wert)})"
    if op == "ab":
        return f"({ausdruck} >= {_datum(wert)})"
    return f"({ausdruck} IS NULL)" if op == "leer" else f"({ausdruck} IS NOT NULL)"


def _geometrie(rule: dict) -> str:
    wkt = (rule.get("wkt") or "").strip()
    if not wkt:
        raise ValueError("Räumliche Regel: bitte einen Layer mit Gebieten wählen")
    if "'" in wkt or ";" in wkt:
        raise ValueError("Räumliche Regel: ungültige Geometrie")
    return f"ST_GeomFromText('{wkt}', 25832)"


def raum_bedingung(rule: dict, spalte: str) -> str:
    """Lage der Geometrie `spalte` zu den Gebieten der Regel."""
    g, op = _geometrie(rule), rule.get("operator")
    if op == SCHNEIDET:  # Inneres berührt das Gebiet (bloße Nachbarschaft an der Grenze zählt nicht)
        return f"ST_Relate(\"{spalte}\", {g}, 'T********')"
    if op == VOLLSTAENDIG:  # die Gebiete der Regel sind dafür bereits um TOLERANZ_M gepuffert
        return f"ST_CoveredBy(\"{spalte}\", {g})"
    if op == ABSTAND:
        return f"ST_DWithin(\"{spalte}\", {g}, {_zahl(rule.get('value') or 0)})"
    raise ValueError(f"Räumliche Regel: unbekannte Bedingung „{op}“")


def regel_vollstaendig(rule: dict) -> bool:
    """Hat die Regel alles, was sie braucht (sonst wird sie beim Zusammensetzen übergangen)?"""
    feld = (rule.get("field") or "").strip()
    if not feld:
        return False
    if ist_raum(rule):
        return bool((rule.get("wkt") or "").strip()) and (rule.get("operator") != ABSTAND
                                                           or str(rule.get("value") or "").strip() != "")
    if ist_pacht(rule):
        try:
            f = pacht_feld(feld)
        except ValueError:
            return False
        if rule.get("operator") in aa.OHNE_WERT:
            return True
        wert = rule.get("value")
        return bool(_werte(wert)) if f.typ == aa.AUSWAHL else str(wert if wert is not None else "").strip() != ""
    return str(rule.get("value") or "").strip() != ""


def flurstueck_sql(rule: dict) -> str | None:
    """SQL der Regel für die ALKIS-Flurstücke; None bei einer ALKIS-Merkmalsregel (die baut der Dialog)."""
    if ist_raum(rule):
        return raum_bedingung(rule, "wkb_geometry")
    if rule.get("field") == VERPACHTET:
        mit = _FLURSTUECKE_MIT_LOS.format(bedingung="TRUE")
        return mit if rule.get("operator") == "ja" else f"NOT ({mit})"
    if ist_pacht(rule):
        return _FLURSTUECKE_MIT_LOS.format(bedingung=pacht_bedingung(rule))
    return None


def pachtflaeche_sql(rule: dict) -> str | None:
    """SQL der Regel für den Pachtflächen-Layer; None bei einer ALKIS-Merkmalsregel."""
    if ist_raum(rule):
        return raum_bedingung(rule, "geom")
    if rule.get("field") == VERPACHTET:  # Pachtflächen liegen nur auf verpachteten Flurstücken
        return "TRUE" if rule.get("operator") == "ja" else "FALSE"
    if ist_pacht(rule):
        return _LOSE_MIT.format(bedingung=pacht_bedingung(rule))
    return None


def regel_text(rule: dict, namen=None) -> str:
    """Kurzbeschreibung der Regel, z. B. für Tooltips: „Vertrag: Status ist einer von Aktiv“."""
    if ist_raum(rule):
        op = rule.get("operator")
        abstand = f" {_zahl(rule.get('value') or 0)} m" if op == ABSTAND else ""
        text = RAUM_OPS.get(op, op).replace(" … m", abstand)
        return f"Lage: {text} „{rule.get('layer') or 'Gebiete'}“"
    if ist_pacht(rule):
        f = pacht_feld(rule["field"])
        titel = next((t for k, t, _f in pacht_felder() if k == rule["field"]), f.titel)
        return f"{titel} {aa.OPS[f.typ].get(rule.get('operator'), '')} {rule.get('value') or ''}".strip()
    return f"{rule.get('field')} {rule.get('operator')} {rule.get('value')}"
