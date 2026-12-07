"""Pächter-Paket härten (Core #13): Passwortregel, Dokumentarten, Klartext in Datei und Dateiname, Einbetten,
Selbsttest der Python-AES."""
import base64
import json
import re
import struct
import zlib
from datetime import date

import pytest

from pachtkern import paechter_paket as pp
from pachtkern import paket_krypto as pk

NAME = 'Muster</script><!--__DATEN__ & "Co"'


def _kopf() -> dict:
    return {"stand": "2026-12-06T10:00:00", "gemeinde": {"name": "Musterstadt"},
            "paechter": {"name": NAME, "nr": "P-0815"}, "vertraege": [], "lose": [], "flurstuecke": [],
            "dokumente": [{"titel": "Lageplan", "mime": "application/pdf", "index": 0}]}


def _teile(html: str) -> tuple[dict, bytes]:
    huelle = json.loads(re.search(r'<script id="huelle" type="application/json">(.*?)</script>', html, re.S).group(1))
    geheim = base64.b64decode(re.search(r'<script id="daten" type="text/plain">(.*?)</script>', html, re.S).group(1))
    return huelle, geheim


def test_passwortregel():
    assert pp.passwort_pruefen("Kurz-Passwort") == "Das Passwort muss mindestens 14 Zeichen lang sein."
    assert pp.passwort_pruefen("aaaaaaaaaaaaaaaa") == "Das Passwort ist zu einfach."
    assert pp.passwort_pruefen("Gemeinsam-Test-2026") is None
    for _ in range(20):
        erzeugt = pp.passwort_erzeugen()
        assert len(erzeugt) == pp.PASSWORT_MIN and pp.passwort_pruefen(erzeugt) is None


def test_runden():
    assert pk.ITERATIONEN >= 600_000


@pytest.mark.parametrize("mime, erwartet", [
    ("application/pdf", "application/pdf"), ("IMAGE/JPEG; charset=x", "image/jpeg"), ("image/png", "image/png"),
    ("text/html", "application/octet-stream"), ("image/svg+xml", "application/octet-stream"),
    ("application/xhtml+xml", "application/octet-stream"), (None, "application/octet-stream"), ("", "application/octet-stream"),
])
def test_dokumentarten(mime, erwartet):
    assert pp.mime_sicher(mime) == erwartet


def test_dateiname_ohne_namen():
    stand = date(2026, 12, 6)
    assert pp.dateiname({"name": "Mühlmuster, Hans", "nr": "P-0815"}, stand) == "Pachtdaten_P-0815_2026-12-06.html"
    assert pp.dateiname({"name": "Mühlmuster, Hans", "nr": ""}, stand, 42) == "Pachtdaten_P42_2026-12-06.html"
    assert pp.dateiname({"name": "Mühlmuster, Hans", "nr": "../x y"}, stand) == "Pachtdaten_x_y_2026-12-06.html"
    assert pp.dateiname({"name": "Müller"}, stand) == "Pachtdaten_Paechter_2026-12-06.html"


def test_einsetzen_in_einem_durchgang():
    assert pp._einsetzen("A __X__ B __Y__", {"__X__": "__Y__", "__Y__": "2"}) == "A __Y__ B 2"
    with pytest.raises(RuntimeError, match="unvollständig"):
        pp._einsetzen("A __X__", {"__X__": "1", "__Y__": "2"})
    with pytest.raises(RuntimeError, match="unvollständig"):
        pp._einsetzen("__X__ __X__", {"__X__": "1"})


def test_json_im_skript():
    text = pp._json_im_skript({"a": "</script><!--& "})
    assert not re.search(r"[<>& ]", text)
    assert json.loads(text) == {"a": "</script><!--& "}


def test_html_ohne_klartext():
    html = pp.PaechterPaketService(None).html(_kopf(), [b"%PDF-1.4 frei"], "Paket-Passwort-1", iterationen=1000)
    huelle, geheim = _teile(html)
    assert set(huelle) == {"format", "salz", "iv", "iterationen", "mac"}
    assert "Muster" not in html and "Musterstadt" not in html and "P-0815" not in html
    assert "<title>Pachtdaten</title>" in html and "Content-Security-Policy" in html
    assert html.count('<script id="daten"') == 1 and "__DATEN__" not in html and "__HUELLE__" not in html
    roh = zlib.decompress(pk.entschluesseln(huelle, geheim, "Paket-Passwort-1"))
    n = struct.unpack(">I", roh[3:7])[0]
    assert json.loads(roh[7:7 + n])["paechter"]["name"] == NAME and roh[7 + n:] == b"%PDF-1.4 frei"
    with pytest.raises(ValueError, match="mindestens 14"):
        pp.PaechterPaketService(None).html(_kopf(), [], "Paket-Passw0r")


def test_selbsttest_python_aes(monkeypatch):
    monkeypatch.setattr(pk, "_SELBSTTEST_OK", False)
    pk._selbsttest()
    assert pk._SELBSTTEST_OK
    monkeypatch.setattr(pk, "_SELBSTTEST_OK", False)
    monkeypatch.setattr(pk, "_NIST_GEHEIM", "00" * 32)
    with pytest.raises(RuntimeError, match="Selbsttest"):
        pk._selbsttest()


def test_python_aes_wie_cryptography():
    pytest.importorskip("cryptography")
    schl, iv, daten = bytes(range(32)), bytes(range(8)) + bytes(7) + b"\xfe", bytes(range(256)) * 3
    assert pk._aes_ctr_python(schl, iv, daten) == pk.aes_ctr(schl, iv, daten)
