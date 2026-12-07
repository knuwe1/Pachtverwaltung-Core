"""CSV-Exporte ohne Formeln (Core #12)."""
import csv
import io
from datetime import datetime
from pathlib import Path

import pytest

from pachtkern import csv_sicher, vorgang_auszug as va
from pachtkern import vorgang as vg


@pytest.mark.parametrize("roh, erwartet", [
    ("=HYPERLINK(\"http://x\")", "'=HYPERLINK(\"http://x\")"),
    ("+49 711 1234", "'+49 711 1234"),
    ("-2+3", "'-2+3"),
    ("@SUMME(A1)", "'@SUMME(A1)"),
    ("\t=1", "'\t=1"),
    ("\r=1", "'\r=1"),
    ("Meier = Müller", "Meier = Müller"),       # nur das erste Zeichen zählt
    ("-1,5", "-1,5"),                           # reine Zahlen bleiben Zahlen
    ("+3", "+3"),
    ("-1.234,56", "-1.234,56"),
    ("1e-5", "1e-5"),
    ("", ""),
    ("-", "-"),                                 # Platzhalter, keine Formel
    (-7, -7),
    (None, None),
])
def test_zelle(roh, erwartet):
    assert csv_sicher.zelle(roh) == erwartet


def test_writer_und_dictwriter():
    puffer = io.StringIO()
    w = csv_sicher.writer(puffer, delimiter=";")
    w.writerow(["=1+1", "ok", 3])
    w.writerows([["@x"], ["-1,5"]])
    assert list(csv.reader(io.StringIO(puffer.getvalue()), delimiter=";")) == [["'=1+1", "ok", "3"], ["'@x"], ["-1,5"]]
    puffer = io.StringIO()
    d = csv_sicher.DictWriter(puffer, fieldnames=["a", "b"])
    d.writeheader()
    d.writerow({"a": "=cmd|' /C calc'!A0", "b": "x"})
    assert puffer.getvalue().splitlines()[1].startswith("'=cmd")


def test_vorgangsauszug_entschaerft():
    v = vg.Vorgang(id=1, vorgangsnummer="V-1", objekt_art="VERTRAG", objekt_schluessel="7", bezeichnung="=Vertrag",
                   eroeffnet_am=datetime(2026, 12, 4))
    e = {"zeitpunkt": datetime(2026, 12, 4, 10), "ebene": "FACH", "aktion_text": "Geändert", "text": "@SUMME(1)",
         "grund": "", "akteur_name": "", "akteur": "u", "quelle": "", "geschaeftsvorfall": "", "details": None}
    zeilen = list(csv.reader(io.StringIO(va.auszug_csv(v, [e]).lstrip("﻿")), delimiter=";"))
    assert zeilen[1][1] == "'=Vertrag" and "'@SUMME(1)" in zeilen[1]


def test_keine_ungeschuetzten_csv_writer():
    """Exporte nutzen csv_sicher – neue csv.writer/DictWriter im Kern fallen hier auf."""
    paket = Path(csv_sicher.__file__).parent
    funde = [str(d.relative_to(paket)) for d in paket.rglob("*.py") if d.name != "csv_sicher.py"
             and ("csv.writer(" in d.read_text("utf-8") or "csv.DictWriter(" in d.read_text("utf-8"))]
    assert funde == []
