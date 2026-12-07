"""Dokumentablage im Dateisystem: Pfade aus Datenbank und Sicherungen nur unter dem Basisverzeichnis (Core #7)."""
from pathlib import Path

import pytest

from pachtkern.dokumente import (StammdatenService, ablage_dateien, ablage_dateien_entfernen, ablage_pfad_pruefen,
                                 safe_filename, sicherer_dateiname)


@pytest.fixture
def ablage(tmp_path):
    basis = tmp_path / "ablage"
    (basis / "PV-1").mkdir(parents=True)
    (basis / "PV-1" / "scan.pdf").write_bytes(b"%PDF")
    aussen = tmp_path / "aussen"
    aussen.mkdir()
    (aussen / "geheim.txt").write_text("geheim")
    (basis / "verweis").symlink_to(aussen)
    return basis, aussen


def test_pfad_unter_der_ablage(ablage):
    basis, _ = ablage
    assert ablage_pfad_pruefen(basis / "PV-1" / "scan.pdf", str(basis)) == basis / "PV-1" / "scan.pdf"
    assert ablage_pfad_pruefen(str(basis / "PV-2" / "neu.pdf"), str(basis))  # darf noch nicht existieren


@pytest.mark.parametrize("pfad", [
    "/etc/passwd",
    "{basis}/../aussen/geheim.txt",                  # „..“
    "{basis}/verweis/geheim.txt",                    # Verknüpfung aus der Ablage hinaus
    "{basis}-nachbar/x.pdf",                         # gleicher Anfang, anderes Verzeichnis
    "PV-1/scan.pdf",                                 # relativ
    "Z:\\Pacht\\PV-1\\scan.pdf",                     # Windows-Pfad auf Linux: nicht absolut
    "",
])
def test_pfad_ausserhalb(ablage, pfad):
    basis, _ = ablage
    with pytest.raises(ValueError):
        ablage_pfad_pruefen(pfad.format(basis=basis), str(basis))


def test_ohne_basisverzeichnis(ablage):
    basis, _ = ablage
    with pytest.raises(ValueError, match="kein Verzeichnis"):
        ablage_pfad_pruefen(basis / "PV-1" / "scan.pdf", "")


@pytest.mark.parametrize("name, erwartet", [
    ("../../etc/cron.d/x", "_.._etc_cron.d_x"),  # ohne Trenner: bleibt im Vertragsordner
    ("..", "dokument"),
    ("a\\b.pdf", "a_b.pdf"),
    ("scan.pdf.", "scan.pdf"),
    ("x\x00.pdf", "x_.pdf"),
])
def test_sicherer_dateiname(name, erwartet):
    assert sicherer_dateiname(name) == erwartet


@pytest.mark.parametrize("nummer", ["..", ".", "...", "/"])
def test_vertragsnummer_kein_verzeichniswechsel(nummer):
    assert safe_filename(nummer) == "dokument"


class _Stammdaten(StammdatenService):
    def __init__(self, basis):
        super().__init__(db=None)
        self.basis = basis

    def dokument_ablage(self):
        return "DATEISYSTEM", str(self.basis)


def test_entfernen_nur_in_der_ablage(ablage):
    basis, aussen = ablage
    st = _Stammdaten(basis)
    assert st.datei_entfernen(str(aussen / "geheim.txt")) is False
    assert st.datei_entfernen(str(basis / "verweis" / "geheim.txt")) is False
    assert (aussen / "geheim.txt").exists(), "Datei außerhalb der Ablage bleibt"
    assert st.datei_entfernen(str(basis / "PV-1" / "scan.pdf")) is True
    assert not (basis / "PV-1" / "scan.pdf").exists()
    with pytest.raises(ValueError):
        st.datei(str(aussen / "geheim.txt"))
    assert isinstance(st.datei(str(basis / "PV-1" / "x.pdf")), Path)


def test_gespeicherter_dateiname_ohne_pfad():
    """Core #7: Auch das Feld dateiname bekommt nur den bereinigten Namen (Datenbankprüfung dokument_dateiname_ohne_pfad)."""
    for roh in ("../böse.pdf", "a/b.pdf", "c:\\x\\y.pdf", "..", "."):
        name = sicherer_dateiname(roh)
        assert "/" not in name and "\\" not in name and name not in (".", "..")


class _Cursor:
    """Cursor-Ersatz: liefert die Antworten der Reihe nach (wie psycopg2 mit Wörterbuch- oder Tupelzeilen)"""

    def __init__(self, *antworten):
        self.antworten, self.befehle = list(antworten), []

    def execute(self, sql, werte=None):
        self.befehle.append((sql, werte))
        self.aktuell = self.antworten.pop(0)

    def fetchone(self):
        return self.aktuell[0] if self.aktuell else None

    def fetchall(self):
        return self.aktuell


def test_ablage_dateien_vor_dem_leeren():
    """Core #11: Pfade und Basisverzeichnis vor dem TRUNCATE lesen – Tupel- wie Wörterbuchzeilen"""
    cur = _Cursor([(True,)], [("/ablage/PV-1/a.pdf",), ("/ablage/PV-2/b.pdf",)], [("/ablage",)])
    assert ablage_dateien(cur) == ("/ablage", ["/ablage/PV-1/a.pdf", "/ablage/PV-2/b.pdf"])
    assert cur.befehle[2][1] == ("dokument.ablage_pfad",)
    cur = _Cursor([{"da": True}], [{"dateipfad": "/ablage/x.pdf"}], [])
    assert ablage_dateien(cur) == ("", ["/ablage/x.pdf"])          # Ablage nie eingestellt
    assert ablage_dateien(_Cursor([(False,)])) == ("", [])          # Datenbank ohne Dokumenttabellen


def test_ablage_dateien_entfernen_nur_in_der_ablage(ablage):
    basis, aussen = ablage
    pfade = [str(basis / "PV-1" / "scan.pdf"), str(basis / "PV-1" / "schon-weg.pdf"),
             str(aussen / "geheim.txt"), str(basis / "verweis" / "geheim.txt"), "Z:\\Pacht\\x.pdf"]
    geblieben = ablage_dateien_entfernen(pfade, str(basis))
    assert geblieben == pfade[2:], "außerhalb, über Verknüpfung hinaus und fremde Pfade bleiben"
    assert not (basis / "PV-1" / "scan.pdf").exists()
    assert (aussen / "geheim.txt").exists()
    assert ablage_dateien_entfernen(pfade[:1], "") == pfade[:1], "ohne Basisverzeichnis wird nichts gelöscht"
