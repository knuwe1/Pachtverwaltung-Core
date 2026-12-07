# -*- coding: utf-8 -*-
"""
Eigene Auswertungen der Statistik (Issue #202, Teil 4) – zwei Wege:

- **Baukasten:** Kriterien wie bei den Aufgaben (core/aufgaben_abfrage.py: Verträge, Pächter oder Pachtlose mit
  Bedingungen), dazu „Gruppieren nach“ einem Feld. Mit Gruppe zählt die Auswertung je Gruppe die Objekte und summiert
  die Zahlenfelder; ohne Gruppe listet sie die Treffer. Definition (JSON)::

      {"abfrage": {"objekt": "VERTRAG", "verknuepfung": "UND", "bedingungen": [...]},
       "gruppe": "vertragsart", "wert": "flaeche_ha"}

- **SQL:** eine einzelne SELECT-Abfrage (für die Administration). Sie läuft wie alle Auswertungen nur lesend und mit
  den Datenbankrechten des angemeldeten Benutzers. Spaltentypen ergeben sich aus dem Namen (…_ha, …_eur, …_eur_ha,
  …_prozent) bzw. aus den Werten; die erste Spalte beschriftet das Diagramm, die erste Zahlenspalte liefert den Wert.
"""

from datetime import date, datetime
from decimal import Decimal
import re
from typing import Any, Callable

from . import aufgaben_abfrage as aa
from . import statistik as st
from .aufgaben import PACHTLOS, PAECHTER, VERTRAG

BAUKASTEN, SQL = "BAUKASTEN", "SQL"
GRUPPE = "Eigene Auswertungen"
CODE_PRAEFIX = "eigen:"
ANZAHL = "objekte"  # Spalte „Anzahl der Treffer“ (kein Feldcode des Baukastens)
OHNE_WERT = "(ohne)"

#: Bezeichnung eines Treffers in der Liste (ohne Gruppe)
_BEZEICHNUNG = {
    VERTRAG: ("Vertrag", "v.vertragsnummer || ' – ' || " + aa._PAECHTER_NAME.format(p="p")),
    PACHTLOS: ("Pachtlos", "v.vertragsnummer || ' / ' || COALESCE(NULLIF(pf.los_bezeichnung, ''), 'Los ' || pf.id)"),
    PAECHTER: ("Pächter", aa._PAECHTER_NAME.format(p="p")),
}
_ANZAHL_TITEL = {VERTRAG: "Verträge", PACHTLOS: "Pachtlose", PAECHTER: "Pächter"}


def _typ(f: aa.Feld) -> str:
    if f.typ == aa.DATUM:
        return st.DATUM
    if f.typ != aa.ZAHL:
        return st.TEXT
    return st.HA if "(ha)" in f.titel else st.EURO if "(€)" in f.titel else st.ZAHL


def _titel(f: aa.Feld) -> str:
    return f.titel.replace(" (ha)", "").replace(" (€)", "")


def _ausdruck(f: aa.Feld) -> str:
    return f.sql.format(v="v", p="p", pf="pf")


def gruppenfelder(objekt: str) -> list[aa.Feld]:
    """Felder, nach denen sich gruppieren lässt (keine Zahlen, keine mehrwertigen Felder)."""
    return [f for f in aa.FELDER[objekt].felder if f.typ != aa.ZAHL and not f.mehrwertig]


def wertfelder(objekt: str) -> list[tuple[str, str]]:
    """(Code, Titel) der Werte je Gruppe: Anzahl und die Summen der Zahlenfelder."""
    return [(ANZAHL, _ANZAHL_TITEL[objekt])] + [(f.code, _titel(f)) for f in aa.FELDER[objekt].felder
                                                if f.typ == aa.ZAHL]


def baukasten(definition: dict, stichtag: date | None = None) -> dict[str, Any]:
    """Aus der Definition: {"sql", "werte", "spalten", "x", "y", "auswahl"} – `auswahl` nennt die Quelle der
    Anzeigetexte, wenn die Gruppenspalte Codes enthält (z. B. „vertragsart“)."""
    abfrage = definition.get("abfrage") or {}
    objekt = abfrage.get("objekt")
    if objekt not in aa.FELDER:
        raise ValueError("Bitte zuerst die Kriterien festlegen.")
    art = aa.FELDER[objekt]
    bedingung, werte = aa.bedingung(abfrage, stichtag)
    zahlen = [f for f in art.felder if f.typ == aa.ZAHL]
    gruppe = definition.get("gruppe") or ""
    wert = definition.get("wert") or ANZAHL
    if not gruppe:
        titel, ausdruck = _BEZEICHNUNG[objekt]
        felder = [f for f in art.felder if f.typ in (aa.ZAHL, aa.DATUM)]
        spalten = [st.Spalte("bezeichnung", titel)] + [st.Spalte(f.code, _titel(f), _typ(f), f.typ == aa.ZAHL)
                                                       for f in felder]
        sql = (f"SELECT {ausdruck} AS bezeichnung"
               + "".join(f", {_ausdruck(f)} AS {f.code}" for f in felder)
               + f" FROM {art.basis} WHERE {art.filter} AND ({bedingung}) ORDER BY {art.sortierung}")
        y = wert if wert in [f.code for f in zahlen] else (zahlen[0].code if zahlen else "")
        return {"sql": sql, "werte": werte, "spalten": spalten, "x": "bezeichnung", "y": [y] if y else [],
                "auswahl": None}
    f = aa.feld(objekt, gruppe)
    if f.typ == aa.ZAHL or f.mehrwertig:
        raise ValueError(f"Nach „{f.titel}“ lässt sich nicht gruppieren.")
    a = _ausdruck(f)
    if f.typ == aa.DATUM:
        g, sortierung = f"COALESCE(EXTRACT(YEAR FROM {a})::int::text, '{OHNE_WERT}')", "1"
    elif f.typ == aa.JA_NEIN:
        g, sortierung = f"CASE WHEN COALESCE({a}, FALSE) THEN 'ja' ELSE 'nein' END", "2 DESC, 1"
    else:
        g, sortierung = f"COALESCE(NULLIF(TRIM(({a})::text), ''), '{OHNE_WERT}')", "2 DESC, 1"
    spalten = [st.Spalte("gruppe", _titel(f) + (" (Jahr)" if f.typ == aa.DATUM else "")),
               st.Spalte(ANZAHL, _ANZAHL_TITEL[objekt], st.ZAHL, True)]
    spalten += [st.Spalte(z.code, _titel(z), _typ(z), True) for z in zahlen]
    sql = (f"SELECT {g} AS gruppe, COUNT(*) AS {ANZAHL}"
           + "".join(f", COALESCE(SUM({_ausdruck(z)}), 0) AS {z.code}" for z in zahlen)
           + f" FROM {art.basis} WHERE {art.filter} AND ({bedingung}) GROUP BY 1 ORDER BY {sortierung}")
    y = wert if wert in [s.name for s in spalten[1:]] else ANZAHL
    return {"sql": sql, "werte": werte, "spalten": spalten, "x": "gruppe", "y": [y],
            "auswahl": f.auswahl if f.typ == aa.AUSWAHL else None}


def beschreibung(definition: dict, namen: Callable[[str, str], str] | None = None) -> str:
    """Lesbare Fassung einer Baukasten-Definition."""
    abfrage = definition.get("abfrage") or {}
    if abfrage.get("objekt") not in aa.FELDER:
        return ""
    text = aa.abfrage_text(abfrage, namen)
    if definition.get("gruppe"):
        text += f" – gruppiert nach {_titel(aa.feld(abfrage['objekt'], definition['gruppe']))}"
    return text


# --- SQL -----------------------------------------------------------------
#: Funktionen, die Rechte oder Einstellungen der Sitzung ändern, weiteres SQL ausführen oder Dateien und andere Server
#: erreichen. Nur eine zusätzliche Hürde: Maßgeblich sind die Rolle pacht_lesen, die schreibgeschützte Transaktion und
#: die Prüfung auf eine einzelne Anweisung in der Datenbank (statistik.fremdes_sql_vorbereiten, Core #6).
VERBOTEN = re.compile(r"(?i)\b(set_config|query_to_xml\w*|cursor_to_xml\w*|table_to_xml\w*|schema_to_xml\w*|"
                      r"database_to_xml\w*|dblink\w*|pg_read_\w+|pg_ls_\w+|pg_stat_file|lo_\w+|pg_sleep\w*|"
                      r"pg_terminate_backend|pg_cancel_backend|pg_reload_conf|pg_notify|nextval|setval)\b")


def sql_pruefen(text: str) -> str:
    """Eine einzelne SELECT-Abfrage (auch WITH …); liefert sie ohne Semikolon am Ende."""
    sql = (text or "").strip().rstrip(";").strip()
    if not sql:
        raise ValueError("Bitte eine Abfrage eingeben.")
    if not re.match(r"(?is)^(select|with)\b", sql):
        raise ValueError("Die Abfrage muss mit SELECT (oder WITH) beginnen.")
    if ";" in re.sub(r"'(?:[^']|'')*'", "", sql):
        raise ValueError("Nur eine einzelne Abfrage – bitte kein Semikolon innerhalb der Abfrage.")
    if "$" in re.sub(r"'(?:[^']|'')*'", "", sql):
        raise ValueError("Dollar-Quoting ($$ … $$) ist in Auswertungen nicht erlaubt.")
    verboten = VERBOTEN.search(sql)
    if verboten:
        raise ValueError(f"„{verboten.group(0)}“ ist in Auswertungen nicht erlaubt.")
    return sql


def _spaltentyp(name: str, werte: list) -> str:
    n = name.lower()
    for endung, typ in (("_eur_ha", st.EURO_HA), ("(€/ha)", st.EURO_HA), ("_ha", st.HA), ("(ha)", st.HA),
                        ("_eur", st.EURO), ("(€)", st.EURO), ("_prozent", st.PROZENT), ("(%)", st.PROZENT)):
        if n.endswith(endung):
            return typ
    probe = next((w for w in werte if w is not None), None)
    if isinstance(probe, bool):
        return st.TEXT
    if isinstance(probe, (int, float, Decimal)):
        return st.ZAHL
    if isinstance(probe, (date, datetime)):
        return st.DATUM
    return st.TEXT


def spalten_ableiten(namen: list[str], zeilen: list[dict]) -> list[st.Spalte]:
    """Spalten einer SQL-Auswertung: Typ aus Name bzw. Werten; Hektar- und Euro-Spalten werden summiert."""
    spalten = []
    for n in namen:
        typ = _spaltentyp(n, [z.get(n) for z in zeilen])
        titel = n
        if not any(c.isupper() or c in " (" for c in n):  # schlichter Spaltenname: lesbar machen, Einheit weglassen
            for endung in ("_eur_ha", "_ha", "_eur", "_prozent"):
                if titel.endswith(endung) and len(titel) > len(endung):
                    titel = titel[: -len(endung)]
                    break
            titel = titel.replace("_", " ").capitalize()
        spalten.append(st.Spalte(n, titel, typ, typ in (st.HA, st.EURO)))
    return spalten


def diagramm_achsen(spalten: list[st.Spalte]) -> tuple[str, list[str]]:
    """Erste Spalte beschriftet, die erste Zahlenspalte danach liefert den Wert."""
    if not spalten:
        return "", []
    y = next((s.name for s in spalten[1:] if s.typ not in (st.TEXT, st.DATUM)), "")
    return spalten[0].name, [y] if y else []
