"""Fremde Dateien: Größen- und Ressourcengrenzen, GeoPackage nur lesend, PDF-Pfade absolut (Core #14)."""
import hashlib
import sqlite3
import zipfile
from unittest import mock

import pytest

from pachtkern import excel_importer as xi
from pachtkern.geopackage_transfer import PachtGeoPackageTransfer, gpkg_lesend_oeffnen
from pachtkern.ordner_import import OrdnerImportService

_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
_NS_R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _xlsx(pfad, zeilen_xml: str):
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", f'<workbook {_NS} {_NS_R}><sheets>'
                                       '<sheet name="T" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr("xl/_rels/workbook.xml.rels",
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        zf.writestr("xl/worksheets/sheet1.xml", f"<worksheet {_NS}><sheetData>{zeilen_xml}</sheetData></worksheet>")
    return pfad


def test_xlsx_normal(tmp_path):
    p = _xlsx(tmp_path / "a.xlsx", '<row r="1"><c r="A1" t="inlineStr"><is><t>Name</t></is></c>'
                                   '<c r="B1"><v>3</v></c></row>')
    assert xi.read_spreadsheet_sheet(p) == [["Name", "3"]]


def test_xlsx_ferne_zeile_oder_spalte_mit_wert_abgelehnt(tmp_path):
    for i, zeile in enumerate(('<row r="1048576"><c r="A1048576"><v>1</v></c></row>',
                               '<row r="1"><c r="XFD1"><v>1</v></c></row>')):
        with pytest.raises(ValueError, match="zu groß"):
            xi.read_spreadsheet_sheet(_xlsx(tmp_path / f"{i}.xlsx", zeile))


def test_xlsx_leere_formatierte_zellen_weit_draussen_ignoriert(tmp_path):
    p = _xlsx(tmp_path / "f.xlsx", '<row r="1"><c r="A1"><v>1</v></c><c r="XFD1" s="1"/></row>'
                                   '<row r="1048576"><c r="A1048576" s="1"/></row>')
    assert xi.read_spreadsheet_sheet(p) == [["1"]]


def test_zip_teil_zu_gross(tmp_path):
    p = _xlsx(tmp_path / "g.xlsx", '<row r="1"><c r="A1"><v>' + "1" * 5000 + "</v></c></row>")
    with mock.patch.object(xi, "MAX_DATEI_BYTES", 1000), pytest.raises(ValueError, match="zu groß"):
        xi.read_spreadsheet_sheet(p)


def test_csv_zu_gross(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("a;b\n" * 50)
    assert len(xi.read_spreadsheet_sheet(p)) == 50
    with mock.patch.object(xi, "MAX_ZEILEN", 10), pytest.raises(ValueError, match="zu groß"):
        xi.read_spreadsheet_sheet(p)
    with mock.patch.object(xi, "MAX_DATEI_BYTES", 10), pytest.raises(ValueError, match="zu groß"):
        xi.read_spreadsheet_sheet(p)


def _gpkg(pfad):
    con = sqlite3.connect(pfad)
    for t in ("partei", "vertrag", "pacht_flaeche"):
        con.execute(f"CREATE TABLE {t} (id INTEGER PRIMARY KEY);")
    con.execute("CREATE VIEW dokument_art AS SELECT 1 AS id;")
    con.commit()
    con.close()
    return pfad


def test_gpkg_nur_lesend(tmp_path):
    p = _gpkg(tmp_path / "fremd #1.gpkg")  # Sonderzeichen im Namen: als URI korrekt kodiert
    vorher = hashlib.sha256(p.read_bytes()).hexdigest()
    con = gpkg_lesend_oeffnen(p)
    try:
        assert con.execute("PRAGMA trusted_schema;").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM partei;").fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError):
            con.execute("CREATE TABLE boese (a);")
    finally:
        con.close()
    with pytest.raises(sqlite3.OperationalError):  # zu dünnes Schema für die Vorschau – geöffnet wird trotzdem nur lesend
        PachtGeoPackageTransfer(db=None).inspect_gpkg(p)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == vorher
    assert not (tmp_path / "fremd #1.gpkg-journal").exists()


def test_pdf_pfad_absolut_und_seitengrenze(tmp_path, monkeypatch):
    from pachtkern import pdf_lesen

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pdf_lesen, "_pdfium", lambda: None)
    monkeypatch.setattr(pdf_lesen, "finde_tesseract", lambda: (None, None))
    leser = pdf_lesen.PdfLeser("-opw x.pdf")
    assert leser.pfad == str(tmp_path / "-opw x.pdf")
    monkeypatch.setattr(pdf_lesen.PdfLeser, "seitenzahl", lambda self: pdf_lesen.MAX_SEITEN + 1)
    with pytest.raises(ValueError, match="höchstens"):
        leser.lese(ocr=False)


def test_ordnerimport_folgt_keinen_verknuepfungen(tmp_path):
    ordner, aussen = tmp_path / "ordner", tmp_path / "aussen"
    ordner.mkdir()
    aussen.mkdir()
    (ordner / "echt.pdf").write_bytes(b"%PDF")
    (aussen / "fremd.pdf").write_bytes(b"%PDF")
    (ordner / "link.pdf").symlink_to(aussen / "fremd.pdf")
    (ordner / "unterordner").symlink_to(aussen, target_is_directory=True)
    pdf, rest = OrdnerImportService(None, None, None).dateien(ordner)
    assert [p.name for p in pdf] == ["echt.pdf"] and rest == []


def test_programm_nie_aus_arbeitsverzeichnis(tmp_path, monkeypatch):
    """Q #451: Programme nur aus absoluten PATH-Einträgen, nie aus dem Arbeitsverzeichnis oder relativen Einträgen."""
    import os
    import sys

    from pachtkern import pdf_lesen

    name = "tesseract.exe" if sys.platform.startswith("win") else "tesseract"
    fremd = tmp_path / "dokumente"
    fremd.mkdir()
    (fremd / name).write_bytes(b"")
    (fremd / name).chmod(0o755)
    monkeypatch.chdir(fremd)
    monkeypatch.setenv("PATH", os.pathsep.join([".", "", "dokumente", str(tmp_path / "fehlt")]))
    assert pdf_lesen.programm("tesseract") is None

    system = tmp_path / "bin"
    system.mkdir()
    (system / name).write_bytes(b"")
    (system / name).chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([".", str(system)]))
    assert pdf_lesen.programm("tesseract") == str(system / name)

    monkeypatch.setenv(pdf_lesen.ENV_TESSERACT, name)  # relativ: wird nicht genutzt
    monkeypatch.setattr(pdf_lesen, "VENDOR_DIR", None)
    assert pdf_lesen.finde_tesseract() == (str(system / name), None)


def test_pdfium_version_4_und_5():
    from types import SimpleNamespace

    from pachtkern import pdf_lesen

    assert pdf_lesen.pdfium_version(None) == ""
    assert pdf_lesen.pdfium_version(SimpleNamespace(V_PYPDFIUM2="4.30.0")) == "4.30.0"
    assert pdf_lesen.pdfium_version(SimpleNamespace(PYPDFIUM_INFO="5.15.2")) == "5.15.2"
