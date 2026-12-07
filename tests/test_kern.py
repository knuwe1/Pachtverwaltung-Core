"""Grundprüfungen des Kerns (#426): ohne QGIS/Qt, vollständig ladbar, Basisschema und Paketdaten vorhanden."""
import ast
import base64
import importlib
import pkgutil
from pathlib import Path

import pachtkern
from pachtkern import paechter_paket, schema

KERN = Path(pachtkern.__file__).parent
VERBOTEN = ("qgis", "PyQt5", "PyQt6", "osgeo.gdal")


def _module() -> list[str]:
    namen = [m.name for m in pkgutil.iter_modules(pachtkern.__path__)]
    unter = [f"schema.{m.name}" for m in pkgutil.iter_modules(schema.__path__) if m.name != "__main__"]
    return sorted(namen) + unter  # __main__ startet die Kommandozeile, ist kein Modul zum Laden


def test_kein_qgis_im_quelltext():
    """Kein Import von QGIS oder Qt – auch nicht innerhalb von Funktionen (die gehören ins Plugin)."""
    funde = []
    for datei in KERN.rglob("*.py"):
        for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
            namen = ([a.name for a in knoten.names] if isinstance(knoten, ast.Import)
                     else [knoten.module or ""] if isinstance(knoten, ast.ImportFrom) else [])
            funde += [f"{datei.relative_to(KERN)}:{knoten.lineno} {n}" for n in namen if n.startswith(VERBOTEN)]
    assert not funde, funde


def test_alle_module_laden():
    fehler = {}
    for name in _module():
        try:
            importlib.import_module(f"pachtkern.{name}")
        except Exception as exc:  # noqa: BLE001
            fehler[name] = f"{type(exc).__name__}: {exc}"
    assert not fehler, fehler
    assert len(_module()) >= 45


def test_basisschema():
    skripte = schema.init_skripte()
    assert skripte[0].name.startswith("01_") and schema.DEMODATEN not in skripte
    assert schema.DEMODATEN in schema.init_skripte(mit_demodaten=True)
    assert schema.RECHTE_SQL.is_file() and len(schema.init_skripte(True)) >= 24


def test_demodaten_getrennt():
    """Wer init/ als docker-entrypoint-initdb.d einbindet, bekommt keine Demodaten (Core #15)."""
    assert schema.DEMODATEN.is_file() and schema.DEMODATEN.parent != schema.INIT
    assert not [p for p in schema.INIT.iterdir() if "demo" in p.name.lower() or "seed" in p.name.lower()]
    namen = [p.name for p in schema.init_skripte(mit_demodaten=True)]
    assert namen == sorted(namen) and namen.index(schema.DEMODATEN.name) == 5
    skript = schema.DEMO / "initdb.sh"
    assert skript.stat().st_mode & 0o111 and "/pacht/demo/" in skript.read_text(encoding="utf-8")


def test_paketdaten():
    assert paechter_paket.VORLAGE.is_file()
    assert (paechter_paket.LEAFLET / "leaflet.js").is_file()


def test_paket_enthaelt_leaflet_lizenz():
    vorlage = paechter_paket.VORLAGE.read_text(encoding="utf-8")
    kopf = vorlage[vorlage.index("<!--"):vorlage.index("-->")]
    assert "/*LEAFLET_LIZENZ*/" in kopf
    lizenz = paechter_paket.leaflet_lizenz()
    assert lizenz.startswith("BSD 2-Clause License") and "Volodymyr Agafonkin" in lizenz


def test_version():
    assert pachtkern.__version__.count(".") == 2


# Keine Ortsangaben der Pilotkommune im Repository, nur Demodaten „Musterstadt“ (#436). Die Begriffe stehen kodiert
# hier, damit der Test sie nicht selbst enthält.
PILOT = [base64.b64decode(w).decode() for w in ("ZGV0dGluZ2Vu", "NzMyNjU=", "MDgxODIw", "a2lyY2hoZWltIHVudGVy", "NzMyMzA=")]


def test_keine_pilotdaten():
    wurzel = Path(__file__).resolve().parents[1]  # Repository, nicht das installierte Paket
    funde = []
    for datei in wurzel.rglob("*"):
        if not datei.is_file() or {".git", "__pycache__"} & set(datei.parts):
            continue
        try:
            text = datei.read_text(encoding="utf-8").lower()
        except (UnicodeDecodeError, OSError):
            continue
        funde += [f"{datei.relative_to(wurzel)}: {w[:3]}…" for w in PILOT if w in text]
    assert not funde, funde


def test_versionsmarke_vorgang_wie_laufzeit_ddl():
    """22_vorgang.sql setzt am Ende die Versionsmarke der Laufzeit-DDL – sonst spielt das Plugin die DDL bei jedem
    Start erneut ein bzw. hält die Datenbank für veraltet (Issue #49)."""
    from pathlib import Path

    from pachtkern import vorgang

    sql = (Path(vorgang.__file__).parent / "schema" / "init" / "22_vorgang.sql").read_text(encoding="utf-8")
    assert f"('{vorgang.KEY_SCHEMA}', '{vorgang.SCHEMA_STAND}')" in sql


def test_paechtername_mit_titel_dr():
    from pachtkern.excel_importer import parse_tenant_name
    for roh in ("Exempel Martin Dr", "Dr. Exempel, Martin"):
        p = parse_tenant_name(roh)
        assert (p["anrede"], p["nachname_oder_firma"], p["vorname"]) == ("Dr.", "Exempel", "Martin"), roh
    assert parse_tenant_name("Mustermann Erika")["anrede"] is None
