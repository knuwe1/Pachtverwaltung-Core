"""Dokumentation unter docs/: Links, Sprungmarken und Bilder stimmen; die Hilfe der Anwendungen findet ihre Abschnitte."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DATEIEN = [ROOT / "README.md"] + sorted(DOCS.glob("*.md"))

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
BILD = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
HTML_BILD = re.compile(r'<img src="([^"]+)"')
UEBERSCHRIFT = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
ANKER = re.compile(r"\{#([a-z0-9-]+)\}\s*$")


def _ohne_code(text: str) -> list[str]:
    zeilen, im_code = [], False
    for z in text.splitlines():
        if z.lstrip().startswith("```"):
            im_code = not im_code
            continue
        if not im_code:
            zeilen.append(re.sub(r"`[^`]*`", "", z))
    return zeilen


def _slug(titel: str) -> str:
    titel = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", titel.strip().lower())
    return re.sub(r"[^\w\- ]", "", titel).replace(" ", "-")


def anker(datei: Path) -> set[str]:
    """Sprungmarken wie auf GitHub, dazu eigene Marken {#id} (Handbuch der Web-Anwendung)."""
    ergebnis, gezaehlt = set(), {}
    for z in _ohne_code(datei.read_text(encoding="utf-8")):
        u = UEBERSCHRIFT.match(z)
        if not u:
            continue
        titel = u.group(2)
        eigen = ANKER.search(titel)
        if eigen:
            ergebnis.add(eigen.group(1))
        s = _slug(titel)
        n = gezaehlt.get(s, 0)
        gezaehlt[s] = n + 1
        ergebnis.add(s if n == 0 else f"{s}-{n}")
    return ergebnis


def test_links_und_sprungmarken():
    fehler = []
    for datei in DATEIEN:
        for z in _ohne_code(datei.read_text(encoding="utf-8")):
            for ziel in LINK.findall(z):
                if re.match(r"[a-z]+:", ziel):
                    continue
                pfad, _, marke = ziel.partition("#")
                zieldatei = (datei.parent / pfad).resolve() if pfad else datei
                if not zieldatei.exists():
                    fehler.append(f"{datei.name}: {ziel} – Datei fehlt")
                elif marke and zieldatei.suffix == ".md" and marke not in anker(zieldatei):
                    fehler.append(f"{datei.name}: {ziel} – Sprungmarke fehlt")
    assert fehler == []


def test_bilder_vorhanden_und_verwendet():
    verwendet = set()
    for datei in DATEIEN:
        for z in _ohne_code(datei.read_text(encoding="utf-8")):
            for ziel in BILD.findall(z) + [b for b in HTML_BILD.findall(z) if "://" not in b]:
                pfad = (datei.parent / ziel).resolve()
                assert pfad.is_file(), f"{datei.name}: Bild {ziel} fehlt"
                verwendet.add(pfad)
    ungenutzt = [b.name for b in sorted((DOCS / "bilder").glob("*")) if b.resolve() not in verwendet]
    ungenutzt += [b.name for b in sorted((DOCS / "assets").rglob("*.svg"))
                  if b.resolve() not in verwendet and b.parent.name != "badges" and b.stem not in ("banner-web", "banner-qgis", "signet")]
    assert ungenutzt == []


def test_hilfe_der_anwendungen():
    """Plugin: Steuermarken stehen direkt vor einer Überschrift. Web: jede Überschrift ## hat eine eigene Marke."""
    plugin = (DOCS / "05-plugin-bedienung.md").read_text(encoding="utf-8").splitlines()
    marken = [i for i, z in enumerate(plugin) if z.startswith("<!-- hilfe:")]
    assert marken, "Kapitel 5 ohne Steuermarken"
    for i in marken:
        assert UEBERSCHRIFT.match(plugin[i + 1]), f"Kapitel 5, Zeile {i + 1}: Marke ohne Überschrift"
    web = _ohne_code((DOCS / "03-web-bedienung.md").read_text(encoding="utf-8"))
    ohne = [z for z in web if z.startswith("## ") and not ANKER.search(z)]
    assert ohne == []


def test_keine_alten_doku_pfade():
    alt = re.compile(r"BEDIENUNGSANLEITUNG\.md|docs/(developer-guide|admin-guide|user-guide|architecture|konzept|sicherheit|screenshots)/")
    treffer = [f"{d.name}:{n}" for d in DATEIEN for n, z in enumerate(d.read_text(encoding="utf-8").splitlines(), 1)
               if alt.search(z)]
    assert treffer == []
