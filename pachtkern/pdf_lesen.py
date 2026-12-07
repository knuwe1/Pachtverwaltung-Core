# -*- coding: utf-8 -*-
"""
PDF-Seiten lesen und Text erkennen (Issue #22), ausschließlich lokal.

Werkzeugkette je Aufgabe (das erste verfügbare Werkzeug gewinnt):
- Textebene:   pypdfium2 (mitgeliefert) -> pdftotext (poppler, v. a. Linux)
- Seitenbild:  pypdfium2 (mitgeliefert) -> GDAL-PDF-Treiber (Teil von QGIS)
- Texterkennung: Tesseract (Windows: mitgeliefert unter vendor/tesseract/win64,
                 Linux: Systempaket tesseract-ocr + tesseract-ocr-deu)

Mitgelieferte Komponenten liegen unter `kommunal_pacht/vendor/` und werden mit
`scripts/vendor_ocr.py` bereitgestellt (siehe vendor/README.md).
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from typing import Callable

import numpy as np

#: mitgelieferte Komponenten (pypdfium2, Tesseract für Windows) – setzt das Plugin auf kommunal_pacht/vendor;
#: ohne Angabe gilt die Umgebungsvariable PACHTKERN_VENDOR (die Web-Anwendung installiert pypdfium2 regulär)
VENDOR_DIR: Path | None = Path(os.environ["PACHTKERN_VENDOR"]) if os.environ.get("PACHTKERN_VENDOR") else None
ENV_TESSERACT = "KOMMUNAL_PACHT_TESSERACT"
MIN_TEXT_ZEICHEN = 40  # weniger Text auf einer Seite -> Seite gilt als Scan ohne Textebene
STANDARD_DPI = 250
# Grenzen für fremde PDF-Dateien (Sicherheitsprüfung 12/2026, Core #14)
MAX_SEITEN = 500  # ein Pachtvertrag hat wenige Seiten; mehr wird nicht gelesen
MAX_PIXEL = 60_000_000  # je Seitenbild (DIN A3 bei 250 dpi ≈ 12 Mio.); größere Seiten mit geringerer Auflösung

QUELLE_TEXT = "TEXT"
QUELLE_OCR = "OCR"


@dataclass
class Wort:
    text: str
    x: int
    y: int
    w: int
    h: int
    konfidenz: float = -1


@dataclass
class PdfSeite:
    nr: int                                   # 1-basiert
    text: str = ""
    quelle: str = ""                          # TEXT, OCR oder "" (kein Text)
    bild: np.ndarray | None = None            # Graustufen (Höhe x Breite, uint8)
    dpi: int = STANDARD_DPI
    woerter: list[Wort] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Werkzeuge finden
# ---------------------------------------------------------------------------
def _plattform_tag() -> str:
    if sys.platform.startswith("win"):
        return "win_amd64"
    return f"linux_{platform.machine().lower()}"


def _aktiviere_vendor() -> None:
    if VENDOR_DIR is None:
        return
    pfad = VENDOR_DIR / "python" / _plattform_tag()
    if pfad.is_dir() and str(pfad) not in sys.path:
        sys.path.insert(0, str(pfad))


def _pdfium():
    _aktiviere_vendor()
    try:
        import pypdfium2  # noqa: PLC0415

        return pypdfium2
    except Exception:  # noqa: BLE001 – fehlende/inkompatible Bibliothek -> Fallback
        return None


def _gdal_pdf() -> bool:
    try:
        from osgeo import gdal  # noqa: PLC0415

        return gdal.GetDriverByName("PDF") is not None
    except Exception:  # noqa: BLE001
        return False


def programm(name: str) -> str | None:
    """Absoluter Pfad eines Programms aus PATH oder None (Q #451). Anders als shutil.which und die Programmsuche von
    Windows nie aus dem Arbeitsverzeichnis und keinen relativen PATH-Einträgen – dort könnte z. B. ein Ordner mit
    importierten Dokumenten ein gleichnamiges Programm enthalten. Unter Windows nur .exe."""
    endungen = (".exe",) if sys.platform.startswith("win") else ("",)
    for verzeichnis in os.environ.get("PATH", "").split(os.pathsep):
        verzeichnis = verzeichnis.strip().strip('"')
        if not verzeichnis or not os.path.isabs(verzeichnis):
            continue
        for endung in endungen:
            kandidat = Path(verzeichnis) / f"{name}{endung}"
            if kandidat.is_file() and os.access(kandidat, os.X_OK):
                return str(kandidat)
    return None


def pdfium_version(pdfium) -> str:
    """Version von pypdfium2 (4.x: V_PYPDFIUM2, ab 5: PYPDFIUM_INFO)."""
    if not pdfium:
        return ""
    return str(getattr(pdfium, "V_PYPDFIUM2", "") or getattr(pdfium, "PYPDFIUM_INFO", "") or "")


def finde_tesseract() -> tuple[str | None, str | None]:
    """(Programmpfad, tessdata-Verzeichnis oder None) – Umgebungsvariable, mitgeliefert, System. Nur absolute Pfade."""
    kandidaten: list[tuple[str, str | None]] = []
    if os.environ.get(ENV_TESSERACT) and os.path.isabs(os.environ[ENV_TESSERACT]):
        kandidaten.append((os.environ[ENV_TESSERACT], None))
    if sys.platform.startswith("win") and VENDOR_DIR is not None:
        basis = VENDOR_DIR / "tesseract" / "win64"
        kandidaten.append((str(basis / "tesseract.exe"), str(basis / "tessdata")))
    gefunden = programm("tesseract")
    if gefunden:
        kandidaten.append((gefunden, None))
    for exe, tessdata in kandidaten:
        if Path(exe).is_file():
            return exe, (tessdata if tessdata and Path(tessdata).is_dir() else None)
    return None, None


def _run(args: list[str], tessdata: str | None = None, timeout: int = 180) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if tessdata:
        env["TESSDATA_PREFIX"] = tessdata
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(args, capture_output=True, timeout=timeout, env=env, creationflags=flags, check=False)


def ocr_status() -> dict:
    """Verfügbarkeit der Werkzeuge (für Stammdaten-Seite und Dialoge)."""
    pdfium = _pdfium()
    exe, tessdata = finde_tesseract()
    version, sprachen = "", []
    if exe:
        try:
            out = _run([exe, "--version"], tessdata, timeout=20)
            version = (out.stdout or out.stderr).decode("utf-8", "replace").splitlines()[0].strip()
            out = _run([exe, "--list-langs"], tessdata, timeout=20)
            sprachen = [z.strip() for z in out.stdout.decode("utf-8", "replace").splitlines()[1:] if z.strip()]
        except (OSError, subprocess.SubprocessError, IndexError):
            exe = None
    return {
        "pdfium": bool(pdfium),
        "pdfium_version": pdfium_version(pdfium),
        "gdal_pdf": _gdal_pdf(),
        "pdftotext": programm("pdftotext"),
        "tesseract": exe,
        "tesseract_version": version,
        "sprachen": sprachen,
        "deutsch": "deu" in sprachen,
        "kann_lesen": bool(pdfium) or _gdal_pdf(),
        "kann_ocr": bool(exe) and (bool(pdfium) or _gdal_pdf()),
    }


# ---------------------------------------------------------------------------
# PDF lesen
# ---------------------------------------------------------------------------
class PdfLeser:
    """Liest Text und Seitenbilder einer PDF-Datei; erkennt Text bei Seiten ohne Textebene."""

    def __init__(self, pfad: str | Path, dpi: int = STANDARD_DPI):
        # absolut: ein Dateiname wie „-opw“ wird von pdfinfo/pdftotext sonst als Option gelesen
        self.pfad = os.path.abspath(os.fspath(pfad))
        self.dpi = dpi
        self._pdfium = _pdfium()
        self._doc = self._pdfium.PdfDocument(self.pfad) if self._pdfium else None
        self.tesseract, self.tessdata = finde_tesseract()
        self._sprache: str | None = None

    def close(self):
        if self._doc is not None:
            self._doc.close()
            self._doc = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # --- Grundfunktionen ---------------------------------------------------
    def seitenzahl(self) -> int:
        if self._doc is not None:
            return len(self._doc)
        if _gdal_pdf():
            from osgeo import gdal  # noqa: PLC0415

            ds = gdal.Open(self.pfad)
            if ds is None:
                raise ValueError("Die Datei ist kein lesbares PDF.")
            subs = ds.GetSubDatasets()
            return len(subs) if subs else 1
        pdfinfo = programm("pdfinfo")
        if pdfinfo:
            out = _run([pdfinfo, self.pfad], timeout=30).stdout.decode("utf-8", "replace")
            for zeile in out.splitlines():
                if zeile.startswith("Pages:"):
                    return int(zeile.split()[1])
        raise RuntimeError("Kein Werkzeug zum Lesen von PDF-Dateien verfügbar (pypdfium2 oder GDAL-PDF).")

    def textebene(self, nr: int) -> str:
        """Eingebetteter Text der Seite `nr` (1-basiert), leer bei reinen Scans."""
        if self._doc is not None:
            textpage = self._doc[nr - 1].get_textpage()
            try:
                return textpage.get_text_bounded() or ""
            finally:
                textpage.close()
        pdftotext = programm("pdftotext")
        if pdftotext:
            out = _run([pdftotext, "-layout", "-enc", "UTF-8", "-f", str(nr), "-l", str(nr), self.pfad, "-"],
                       timeout=60)
            return out.stdout.decode("utf-8", "replace")
        return ""

    def seitenbild(self, nr: int) -> np.ndarray:
        """Seite `nr` als Graustufenbild (uint8, Höhe x Breite) in `self.dpi`."""
        if self._doc is not None:
            seite = self._doc[nr - 1]
            breite, hoehe = seite.get_size()  # Punkte (1/72 Zoll)
            scale = self.dpi / 72.0
            if breite * hoehe * scale * scale > MAX_PIXEL:
                scale = (MAX_PIXEL / max(1.0, breite * hoehe)) ** 0.5
            bitmap = seite.render(scale=scale, grayscale=True)
            arr = np.asarray(bitmap.to_numpy())
            return _graustufen(arr)
        if _gdal_pdf():
            from osgeo import gdal  # noqa: PLC0415

            ds = gdal.OpenEx(self.pfad, open_options=[f"DPI={self.dpi}"])
            subs = ds.GetSubDatasets() if ds is not None else []
            if subs:
                ds = gdal.OpenEx(subs[nr - 1][0], open_options=[f"DPI={self.dpi}"])
            if ds is None:
                raise ValueError(f"Seite {nr} konnte nicht gelesen werden.")
            baender = [ds.GetRasterBand(i + 1).ReadAsArray() for i in range(min(ds.RasterCount, 3))]
            return _graustufen(np.dstack(baender) if len(baender) > 1 else baender[0])
        raise RuntimeError("Kein Werkzeug zum Darstellen von PDF-Seiten verfügbar (pypdfium2 oder GDAL-PDF).")

    # --- Texterkennung -----------------------------------------------------
    def sprache(self) -> str:
        if self._sprache is None:
            self._sprache = "eng"
            if self.tesseract:
                out = _run([self.tesseract, "--list-langs"], self.tessdata, timeout=20)
                langs = out.stdout.decode("utf-8", "replace").split()
                self._sprache = "deu" if "deu" in langs else ("eng" if "eng" in langs else (langs[-1] if langs else "eng"))
        return self._sprache

    def erkenne(self, bild: np.ndarray) -> tuple[str, list[Wort]]:
        """Texterkennung eines Seitenbilds mit Tesseract -> (Text, Wörter mit Position)."""
        if not self.tesseract:
            raise RuntimeError("Tesseract ist nicht verfügbar.")
        with tempfile.TemporaryDirectory(prefix="kp_ocr_") as tmp:
            bildpfad = Path(tmp) / "seite.pgm"
            schreibe_pgm(bildpfad, bild)
            out = _run([self.tesseract, str(bildpfad), "stdout", "-l", self.sprache(), "--dpi", str(self.dpi),
                        "--psm", "3", "tsv"], self.tessdata)
        if out.returncode != 0:
            raise RuntimeError(out.stderr.decode("utf-8", "replace").strip() or "Tesseract-Fehler")
        return parse_tsv(out.stdout.decode("utf-8", "replace"))

    def lese(self, ocr: bool = True, fortschritt: Callable[[int, int, str], None] | None = None,
             woerter_letzte_seiten: int = 2) -> list[PdfSeite]:
        """
        Liest alle Seiten. Seiten ohne (ausreichende) Textebene werden per OCR erkannt.
        Für die letzten `woerter_letzte_seiten` Seiten werden zusätzlich Wortpositionen
        ermittelt (Unterschriftsprüfung), auch wenn eine Textebene vorhanden ist.
        """
        n = self.seitenzahl()
        if n > MAX_SEITEN:
            raise ValueError(f"Die PDF-Datei hat {n} Seiten; gelesen werden höchstens {MAX_SEITEN}.")
        seiten: list[PdfSeite] = []
        for nr in range(1, n + 1):
            if fortschritt:
                fortschritt(nr - 1, n, f"Seite {nr} von {n} wird gelesen …")
            seite = PdfSeite(nr=nr, dpi=self.dpi)
            text = self.textebene(nr)
            if len(text.strip()) >= MIN_TEXT_ZEICHEN:
                seite.text, seite.quelle = text, QUELLE_TEXT
            try:
                seite.bild = self.seitenbild(nr)
            except (RuntimeError, ValueError):
                seite.bild = None
            braucht_woerter = nr > n - woerter_letzte_seiten
            if ocr and self.tesseract and seite.bild is not None and (not seite.quelle or braucht_woerter):
                if fortschritt:
                    fortschritt(nr - 1, n, f"Texterkennung Seite {nr} von {n} …")
                ocr_text, woerter = self.erkenne(seite.bild)
                seite.woerter = woerter
                if not seite.quelle and ocr_text.strip():
                    seite.text, seite.quelle = ocr_text, QUELLE_OCR
            seiten.append(seite)
        if fortschritt:
            fortschritt(n, n, "Fertig")
        return seiten


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def _graustufen(arr: np.ndarray) -> np.ndarray:
    arr = np.asarray(arr)
    if arr.ndim == 3:
        if arr.shape[2] == 1:
            arr = arr[:, :, 0]
        else:
            # BGR(A) von pdfium bzw. RGB von GDAL: Luminanz ist für beide ausreichend genau
            arr = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])
    return np.ascontiguousarray(arr, dtype=np.uint8)


def schreibe_pgm(pfad: Path, bild: np.ndarray) -> None:
    """Graustufenbild als binäres PGM (von Tesseract/Leptonica und Qt lesbar, ohne Zusatzbibliothek)."""
    h, w = bild.shape
    with open(pfad, "wb") as f:
        f.write(f"P5\n{w} {h}\n255\n".encode("ascii"))
        f.write(np.ascontiguousarray(bild, dtype=np.uint8).tobytes())


def pgm_bytes(bild: np.ndarray) -> bytes:
    h, w = bild.shape
    return f"P5\n{w} {h}\n255\n".encode("ascii") + np.ascontiguousarray(bild, dtype=np.uint8).tobytes()


def parse_tsv(tsv: str) -> tuple[str, list[Wort]]:
    """Tesseract-TSV -> (Text mit Zeilenumbrüchen, Wörter)."""
    woerter: list[Wort] = []
    zeilen: dict[tuple[int, int, int], list[str]] = {}
    reihenfolge: list[tuple[int, int, int]] = []
    for zeile in tsv.splitlines()[1:]:
        teile = zeile.split("\t")
        if len(teile) < 12 or teile[0] != "5":
            continue
        text = teile[11].strip()
        if not text:
            continue
        try:
            block, par, line = int(teile[2]), int(teile[3]), int(teile[4])
            x, y, w, h = (int(v) for v in teile[6:10])
            konf = float(teile[10])
        except ValueError:
            continue
        woerter.append(Wort(text, x, y, w, h, konf))
        key = (block, par, line)
        if key not in zeilen:
            zeilen[key] = []
            reihenfolge.append(key)
        zeilen[key].append(text)
    text_zeilen = []
    letzter_absatz = None
    for key in reihenfolge:
        if letzter_absatz is not None and key[:2] != letzter_absatz:
            text_zeilen.append("")
        text_zeilen.append(" ".join(zeilen[key]))
        letzter_absatz = key[:2]
    return "\n".join(text_zeilen), woerter
