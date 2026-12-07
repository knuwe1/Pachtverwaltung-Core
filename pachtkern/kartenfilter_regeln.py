# -*- coding: utf-8 -*-
"""
Regeln des Kartenfilters als SQL – ohne Qt, damit Plugin und Web-Anwendung dieselben geprüften Bausteine nutzen
(Issue #285; bisher in ui/alkis_filter_dialog.py). ALKIS-Merkmale gegen public.v_alkis_flurstuecke_aktuell,
Pachtdaten und räumliche Regeln über core/kartenfilter.py. Werte werden maskiert bzw. geprüft, Felder stammen nur
aus festen Katalogen.
"""
from contextlib import contextmanager
from datetime import date
from typing import Any

from . import aufgaben_abfrage as aa
from . import kartenfilter as kf


# Verfügbare ALKIS-Flurstücksattribute im View public.v_alkis_flurstuecke_aktuell
ALKIS_FILTER_FIELDS: list[tuple[str, str, str]] = [
    ("eigentuemer_alkis", "Eigentümer / Besitzer (ALKIS)", "text"),
    ("nutzungsarten_alkis", "Nutzungsart (z. B. Grasland / Ackerland)", "text"),
    ("gemarkung_name", "Gemarkung (Name)", "text"),
    ("gemarkungsnummer", "Gemarkungsnummer", "text"),
    ("flurnummer", "Flurnummer", "numeric"),
    ("flurstuecksnummer_kurz", "Flurstücksnummer (z. B. 102 oder 103/2)", "text"),
    ("zaehler", "Flurstückszähler", "numeric"),
    ("amtlicheflaeche", "Amtliche Fläche (m²)", "numeric"),
    ("pacht_nutzungsart", "Nutzungsart der Pachtfläche (Pachtlos)", "pacht"),
]
#: Merkmal der Pachtlose statt des Flurstücks: Flurstücke mit einem passenden Pachtlos, Pachtflächen selbst danach
PACHT_NUTZUNGSART = "pacht_nutzungsart"
#: Unterabfrage: Pachtflächen (aktive Flurstücksbezüge) auf Flurstücken, die einen ALKIS-Ausdruck erfüllen
_PACHT_AUF_FLURSTUECKEN = (
    '"id" IN (SELECT r.pacht_flaeche_id FROM pacht.pacht_flurstueck_ref r WHERE r.status_zuordnung = \'AKTIV\' '
    "AND r.alkis_gml_id IN (SELECT gml_id FROM public.v_alkis_flurstuecke_aktuell WHERE {sql}))"
)

# Verfügbare Vergleichsoperatoren
ALKIS_FILTER_OPERATORS: list[tuple[str, str]] = [
    ("ILIKE", "enthält (Textsuche)"),
    ("=", "ist gleich (=)"),
    ("NOT ILIKE", "enthält nicht"),
    ("!=", "ist ungleich (!=)"),
    (">=", "größer / gleich (>=)"),
    ("<=", "kleiner / gleich (<=)"),
]


_FELDER = frozenset(f[0] for f in ALKIS_FILTER_FIELDS)
_OPERATOREN = frozenset(o[0] for o in ALKIS_FILTER_OPERATORS)
#: Höchstlänge eines frei bearbeiteten Filterausdrucks (Plugin-Dialog)
MAX_FILTERAUSDRUCK = 4000


def _pruefe_merkmal(field: str, operator: str) -> None:
    """Feld und Operator nur aus den festen Katalogen (Core #5) – sie stehen unmaskiert im SQL."""
    if field not in _FELDER:
        raise ValueError(f"Unbekanntes Merkmal im Kartenfilter: {field!r}")
    if operator not in _OPERATOREN:
        raise ValueError(f"Unbekannter Vergleich im Kartenfilter: {operator!r}")


def pruefe_filterausdruck(sql: str) -> str:
    """
    Frei bearbeiteter Filterausdruck (Plugin-Dialog, Core #5): genau ein Ausdruck für eine WHERE-Klausel. Außerhalb
    von Zeichenketten und Bezeichnern kein „;“, keine Kommentare und kein Dollar-Quoting; Zeichenketten geschlossen.
    Liefert den Ausdruck ohne Rand-Leerzeichen, sonst ValueError.
    """
    text = (sql or "").strip()
    if len(text) > MAX_FILTERAUSDRUCK:
        raise ValueError(f"Der Filterausdruck ist länger als {MAX_FILTERAUSDRUCK} Zeichen.")
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "'":
            mit_backslash = i > 0 and text[i - 1] in "eE" and (i < 2 or not (text[i - 2].isalnum() or text[i - 2] == "_"))
            i += 1
            while True:
                if i >= n:
                    raise ValueError("Der Filterausdruck enthält eine nicht geschlossene Zeichenkette.")
                if mit_backslash and text[i] == "\\":
                    i += 2
                    continue
                if text[i] == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        i += 2
                        continue
                    break
                i += 1
        elif c == '"':
            ende = text.find('"', i + 1)
            if ende < 0:
                raise ValueError("Der Filterausdruck enthält einen nicht geschlossenen Bezeichner.")
            i = ende
        elif c == ";":
            raise ValueError("Der Filterausdruck darf kein „;“ enthalten (nur ein Ausdruck).")
        elif text.startswith("--", i) or text.startswith("/*", i):
            raise ValueError("Der Filterausdruck darf keine Kommentare enthalten.")
        elif c == "$":
            raise ValueError("Der Filterausdruck darf kein „$“ enthalten.")
        i += 1
    return text


@contextmanager
def nur_lesend(cur):
    """Abfragen mit einem Filterausdruck schreibgeschützt ausführen (Core #5): eigener Savepoint, darin
    `transaction_read_only`; danach zurückgerollt, damit die umgebende Transaktion wieder schreiben darf."""
    cur.execute("SAVEPOINT pacht_filter_nur_lesend; SET LOCAL transaction_read_only = on;")
    try:
        yield cur
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT pacht_filter_nur_lesend; RELEASE SAVEPOINT pacht_filter_nur_lesend;")


def vorlage_sql(rules: list[dict[str, Any]] | None, combine_mode: str = "AND") -> str:
    """SQL einer gespeicherten Kartenfilter-Vorlage – immer aus den Regeln erzeugt, nie aus der Spalte sql_subset
    (Core #5). ValueError bei unbekannten Merkmalen oder Vergleichen."""
    if not isinstance(rules, list) or not all(isinstance(r, dict) for r in rules):
        raise ValueError("Die Vorlage enthält keine gültigen Regeln.")
    return build_combined_sql(rules, combine_mode="OR" if str(combine_mode).upper() == "OR" else "AND")


def _nutzungsart_bedingung(operator: str, escaped: str, bezeichnung: str, code: str) -> str:
    """Bedingung auf Bezeichnung oder Kürzel einer Nutzungsart (Katalog des Plugins)."""
    if operator in ("ILIKE", "NOT ILIKE"):
        positiv = f"(COALESCE({bezeichnung}, '') ILIKE '%{escaped}%' OR {code} ILIKE '%{escaped}%')"
    else:
        positiv = f"(COALESCE({bezeichnung}, '') = '{escaped}' OR {code} = '{escaped}')"
    return f"NOT {positiv}" if operator in ("NOT ILIKE", "!=") else positiv


def build_rule_sql(field: str, operator: str, value: str) -> str:
    """Übersetzt eine einzelne Filterregel sicher in einen PostgreSQL-WHERE-Teilausdruck."""
    _pruefe_merkmal(field, operator)
    field_types = {f[0]: f[2] for f in ALKIS_FILTER_FIELDS}
    ftype = field_types.get(field, "text")
    val_clean = (value or "").strip()
    escaped = val_clean.replace("'", "''")

    if field == PACHT_NUTZUNGSART:  # Flurstücke mit einem aktiven Pachtlos dieser Nutzungsart
        bedingung = _nutzungsart_bedingung(operator, escaped, "n.bezeichnung", "pf.nutzungsart_code")
        return ('"gml_id" IN (SELECT r.alkis_gml_id FROM pacht.pacht_flurstueck_ref r '
                "JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id "
                "LEFT JOIN pacht.nutzungsart_katalog n ON n.code = pf.nutzungsart_code "
                f"WHERE r.status_zuordnung = 'AKTIV' AND pf.aktiv AND {bedingung})")

    if operator == "ILIKE":
        return f'"{field}"::text ILIKE \'%{escaped}%\'' if ftype != "text" else f'"{field}" ILIKE \'%{escaped}%\''
    if operator == "NOT ILIKE":
        return (
            f'"{field}"::text NOT ILIKE \'%{escaped}%\''
            if ftype != "text"
            else f'"{field}" NOT ILIKE \'%{escaped}%\''
        )

    if ftype == "numeric":
        try:
            num_val = float(val_clean.replace(",", "."))
            if num_val.is_integer():
                return f'"{field}" {operator} {int(num_val)}'
            return f'"{field}" {operator} {num_val}'
        except ValueError:
            return f'"{field}"::text {operator} \'{escaped}\''

    return f'"{field}" {operator} \'{escaped}\''


def build_pacht_rule_sql(field: str, operator: str, value: str) -> str:
    """Dieselbe Regel für den Pachtflächen-Layer: Nutzungsart der Pachtfläche direkt, ALKIS-Merkmale über die
    Flurstücke, auf denen die Pachtfläche liegt."""
    _pruefe_merkmal(field, operator)
    if field in (PACHT_NUTZUNGSART, "nutzungsarten_alkis"):
        # maßgeblich ist die Nutzungsart des Pachtloses; bei ALKIS-Begriffen („Grasland / Grünland (1020)“) auch
        # über die ALKIS-Kennzahl des Katalogeintrags (Grasland -> Grünland)
        escaped = (value or "").strip().replace("'", "''")
        gleich = operator in ("=", "!=")
        positiv = _nutzungsart_bedingung("=" if gleich else "ILIKE", escaped, "n.bezeichnung", "n.code")
        if field == "nutzungsarten_alkis":
            teil = f"x.t = '{escaped}'" if gleich else f"x.t ILIKE '%{escaped}%'"
            positiv = (f"({positiv} OR n.alkis_veg_merkmal IN (SELECT substring(x.t FROM '\\((\\d+)\\)')::int "
                       "FROM (SELECT DISTINCT regexp_split_to_table(nutzungsarten_alkis, ', ') AS t "
                       f"FROM public.v_alkis_flurstuecke_aktuell) x WHERE {teil} AND x.t ~ '\\(\\d+\\)'))")
        auswahl = f'"nutzungsart_code" IN (SELECT n.code FROM pacht.nutzungsart_katalog n WHERE {positiv})'
        return f"NOT ({auswahl})" if operator in ("NOT ILIKE", "!=") else auswahl
    return _PACHT_AUF_FLURSTUECKEN.format(sql=build_rule_sql(field, operator, value))


def _pacht_regel(r: dict[str, Any]) -> str:
    sql = kf.pachtflaeche_sql(r)
    if sql is not None:
        return sql
    return build_pacht_rule_sql((r.get("field") or "").strip(), (r.get("operator") or "ILIKE").strip(),
                                str(r.get("value") or "").strip())


def _flurstueck_regel(r: dict[str, Any]) -> str:
    sql = kf.flurstueck_sql(r)
    if sql is not None:
        return sql
    return build_rule_sql((r.get("field") or "").strip(), (r.get("operator") or "ILIKE").strip(),
                          str(r.get("value") or "").strip())


def build_pacht_combined_sql(rules: list[dict[str, Any]], combine_mode: str = "AND") -> str:
    """Kartenfilter-Regeln als Filter des Pachtflächen-Layers (leer: keine Einschränkung)."""
    clauses = [_pacht_regel(r) for r in rules if kf.regel_vollstaendig(r)]
    if not clauses:
        return ""
    if len(clauses) == 1:
        return clauses[0]
    joiner = " OR " if combine_mode.upper() == "OR" else " AND "
    return joiner.join(f"({c})" for c in clauses)


def pacht_sql_fuer_kartenfilter(sql: str, rules: list[dict] | None = None, combine_mode: str = "AND") -> str:
    """
    Filter des Pachtflächen-Layers passend zum Kartenfilter `sql`. Stimmen die Regeln mit `sql` überein, wird
    jede Regel für Pachtflächen übersetzt (Nutzungsart der Pachtfläche je Pachtlos); bei frei bearbeitetem SQL
    gelten die Pachtflächen auf den eingeblendeten Flurstücken.
    """
    sql = (sql or "").strip()
    if not sql:
        return ""
    if rules and build_combined_sql(rules, combine_mode).strip() == sql:
        return build_pacht_combined_sql(rules, combine_mode)
    return _PACHT_AUF_FLURSTUECKEN.format(sql=sql)


def build_combined_sql(rules: list[dict[str, Any]], combine_mode: str = "AND") -> str:
    """Kombiniert eine Liste von Filterregeln per AND oder OR zu einem vollständigen SQL-Subset-String.
    Regeln: ALKIS-Merkmale, Pachtdaten und räumliche Regeln (core/kartenfilter.py)."""
    clauses = [_flurstueck_regel(r) for r in rules if kf.regel_vollstaendig(r)]

    if not clauses:
        return ""
    if len(clauses) == 1:
        return clauses[0]
    joiner = " OR " if combine_mode.upper() == "OR" else " AND "
    return joiner.join(f"({c})" for c in clauses)


ALKIS_MERKMAL, PACHT_MERKMAL = "alkis", "pacht"
