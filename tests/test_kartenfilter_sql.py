"""Kartenfilter-Vorlagen ohne freies SQL (Core #5): Felder und Operatoren aus festen Katalogen, Vorlagen-SQL nur aus den
Regeln, frei bearbeitete Filterausdrücke nur als ein Ausdruck und schreibgeschützt."""
from contextlib import contextmanager

import pytest

from pachtkern import kartenfilter_regeln as kfr
from pachtkern import kartenkopie
from pachtkern.repository import PachtRepository

REGEL = {"field": "gemarkung_name", "operator": "ILIKE", "value": "Nord"}


# --- Regeln ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("feld, operator", [
    ('gemarkung_name" IS NOT NULL OR "x', "="),       # Feld mit eingeschleustem SQL
    ("unbekannt", "="),                               # Feld außerhalb des Katalogs
    ("flurnummer", "= 1; DROP TABLE pacht.vertrag; --"),  # Operator mit Anweisungen
    ("flurnummer", "IS NOT DISTINCT FROM"),           # Operator außerhalb des Katalogs
])
def test_regel_nur_aus_katalogen(feld, operator):
    with pytest.raises(ValueError):
        kfr.build_rule_sql(feld, operator, "1")
    with pytest.raises(ValueError):
        kfr.build_pacht_rule_sql(feld, operator, "1")
    with pytest.raises(ValueError):
        kfr.vorlage_sql([{"field": feld, "operator": operator, "value": "1"}])


def test_gueltige_regeln_unveraendert():
    assert kfr.build_rule_sql("gemarkung_name", "ILIKE", "O'Neill") == "\"gemarkung_name\" ILIKE '%O''Neill%'"
    assert kfr.build_rule_sql("flurnummer", ">=", "3") == '"flurnummer" >= 3'
    assert kfr.vorlage_sql([REGEL, {"field": "flurnummer", "operator": "=", "value": "2"}], "or") == \
        "(\"gemarkung_name\" ILIKE '%Nord%') OR (\"flurnummer\" = 2)"
    with pytest.raises(ValueError):
        kfr.vorlage_sql("TRUE; DROP TABLE x")  # rules_json ohne Liste


# --- frei bearbeiteter Ausdruck -------------------------------------------------------------------------------------

@pytest.mark.parametrize("ausdruck", [
    "\"gemarkung_name\" ILIKE '%a;b--c/*d%'",       # Sonderzeichen in Zeichenketten sind erlaubt
    "\"flurnummer\" = 2 AND \"name;x\" IS NULL",       # … und in Bezeichnern
    "\"eigentuemer_alkis\" = 'it''s'",
    "\"eigentuemer_alkis\" = E'a\\';b'",
    "",
])
def test_filterausdruck_erlaubt(ausdruck):
    assert kfr.pruefe_filterausdruck(ausdruck) == ausdruck.strip()


@pytest.mark.parametrize("ausdruck", [
    "TRUE; DROP TABLE pacht.vertrag",
    "TRUE) ; SELECT 1 --",
    "TRUE -- Rest",
    "TRUE /* Kommentar */",
    "TRUE AND $$x$$ = 'x'",
    "\"gemarkung_name\" = 'offen",
    "\"offen = 1",
    "\"eigentuemer_alkis\" = 'a\\'; DROP TABLE x; --'",  # ohne E beendet ' nach \ die Zeichenkette
    "x" * (kfr.MAX_FILTERAUSDRUCK + 1),
])
def test_filterausdruck_abgelehnt(ausdruck):
    with pytest.raises(ValueError):
        kfr.pruefe_filterausdruck(ausdruck)


# --- Repository und Kartenkopie mit einer Attrappe der Datenbank ----------------------------------------------------

class Cursor:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, werte=None):
        self.db.anweisungen.append(sql)
        self.db.werte.append(werte)

    def fetchall(self):
        return self.db.zeilen

    def fetchone(self):
        return {"total": 10, "matched": 3, "id": 7}


class Db:
    def __init__(self, zeilen=None):
        self.zeilen, self.anweisungen, self.werte = zeilen or [], [], []

    @contextmanager
    def get_cursor(self, commit=False):
        yield Cursor(self)


def _repo(db) -> PachtRepository:
    repo = PachtRepository(db)
    repo.ensure_alkis_filter_schema = lambda: None
    return repo


def test_vorlagen_sql_nur_aus_regeln():
    db = Db([
        {"id": 1, "name": "gut", "combine_mode": "AND", "rules_json": [REGEL], "sql_subset": "TRUE; DROP TABLE x"},
        {"id": 2, "name": "frei", "combine_mode": "AND", "rules_json": [], "sql_subset": "pg_sleep(10) IS NULL"},
        {"id": 3, "name": "falsch", "combine_mode": "AND", "sql_subset": "TRUE",
         "rules_json": [{"field": "x\" OR TRUE OR \"", "operator": "=", "value": "1"}]},
    ])
    v = {x["name"]: x for x in _repo(db).list_alkis_filter_presets()}
    assert v["gut"]["sql_subset"] == "\"gemarkung_name\" ILIKE '%Nord%'" and not v["gut"]["ungueltig"]
    assert v["frei"]["sql_subset"] == "" and v["frei"]["ungueltig"]
    assert v["falsch"]["sql_subset"] == "" and v["falsch"]["ungueltig"]


def test_vorlage_speichern_nur_mit_regeln():
    repo = _repo(Db())
    with pytest.raises(ValueError, match="nicht als Vorlage"):
        repo.save_alkis_filter_preset("x", "AND", [REGEL], "TRUE; DROP TABLE pacht.vertrag")
    with pytest.raises(ValueError, match="Regel"):
        repo.save_alkis_filter_preset("x", "AND", [], "TRUE")
    db = Db()
    assert _repo(db).save_alkis_filter_preset("x", "AND", [REGEL], "\"gemarkung_name\"  ILIKE '%Nord%'") == 7
    einfuegen = db.werte[db.anweisungen.index(next(a for a in db.anweisungen if "INSERT" in a))]
    assert einfuegen[4] == "\"gemarkung_name\" ILIKE '%Nord%'"  # das erzeugte SQL, nicht das übergebene


def test_pruefabfrage_ein_ausdruck_und_nur_lesend():
    db = Db()
    repo = _repo(db)
    with pytest.raises(ValueError):
        repo.count_alkis_flurstuecke_matching("TRUE; DELETE FROM pacht.vertrag")
    with pytest.raises(ValueError):
        repo.find_vertraege_fuer_flurstuecke(sql_subset="TRUE; DELETE FROM pacht.vertrag")
    assert db.anweisungen == []
    assert repo.count_alkis_flurstuecke_matching("\"flurnummer\" = 2") == (3, 10)
    i = next(i for i, a in enumerate(db.anweisungen) if "matched" in a)
    assert "transaction_read_only = on" in db.anweisungen[i - 1]
    assert db.anweisungen[i + 1].startswith("ROLLBACK TO SAVEPOINT")
    db.anweisungen.clear()
    repo.find_vertraege_fuer_flurstuecke(sql_subset="\"flurnummer\" = 2")
    assert "transaction_read_only = on" in db.anweisungen[0] and db.anweisungen[-1].startswith("ROLLBACK TO")


def test_kartenkopie_ein_ausdruck_und_nur_lesend():
    db = Db()
    with pytest.raises(ValueError):
        kartenkopie.lade_auswahl(db, "TRUE; DELETE FROM pacht.vertrag", None)
    with pytest.raises(ValueError):
        kartenkopie.lade_auswahl(db, None, "TRUE -- x")
    assert db.anweisungen == []
    kartenkopie.lade_auswahl(db, "\"flurnummer\" = 2", None)
    assert "transaction_read_only = on" in db.anweisungen[0] and db.anweisungen[-1].startswith("ROLLBACK TO")
