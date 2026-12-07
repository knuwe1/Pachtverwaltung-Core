# -*- coding: utf-8 -*-
"""XML aus fremden Dateien ohne DTD und Entitäten (#29)."""
import io
import zipfile

import pytest

from pachtkern import sicheres_xml
from pachtkern.sicheres_xml import XmlUnzulaessig

LACHEN = b"""<?xml version="1.0"?>
<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">]>
<lolz>&lol2;</lolz>"""
EXTERN = b"""<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>"""


def test_normales_xml():
    assert sicheres_xml.fromstring(b"<a><b>1</b></a>").find("b").text == "1"
    assert sicheres_xml.fromstring("<a>ä</a>").text == "ä"


@pytest.mark.parametrize("daten", [LACHEN, EXTERN, b"<!DOCTYPE a><a/>"])
def test_dtd_abgewiesen(daten):
    with pytest.raises(XmlUnzulaessig):
        sicheres_xml.fromstring(daten)


def test_dtd_hinter_langem_kommentar():
    daten = b"<?xml version='1.0'?><!--" + b"x" * 200_000 + b"-->" + LACHEN.split(b"?>", 1)[1]
    with pytest.raises(XmlUnzulaessig):
        sicheres_xml.iterparse(io.BytesIO(daten), events=("end",))


def test_doctype_als_text_stoert_nicht():
    assert sicheres_xml.fromstring(b"<a>&lt;!DOCTYPE x&gt;</a>").text == "<!DOCTYPE x>"


def test_iterparse_setzt_zurueck():
    datei = io.BytesIO(b"<a>" + b"<b>1</b>" * 20_000 + b"</a>")
    assert sum(1 for _e, el in sicheres_xml.iterparse(datei, events=("end",)) if el.tag == "b") == 20_000


def test_syntaxfehler_meldet_elementtree():
    with pytest.raises(Exception) as info:
        sicheres_xml.fromstring(b"<a><b></a>")
    assert not isinstance(info.value, XmlUnzulaessig)


def test_excel_mit_dtd_abgewiesen(tmp_path):
    from pachtkern import excel_importer as ei

    pfad = tmp_path / "boese.xlsx"
    with zipfile.ZipFile(pfad, "w") as zf:
        zf.writestr("xl/workbook.xml", LACHEN)
        zf.writestr("xl/_rels/workbook.xml.rels", b"<Relationships/>")
    with pytest.raises(XmlUnzulaessig):
        ei.list_spreadsheet_sheets(pfad)
