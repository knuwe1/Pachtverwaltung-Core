# -*- coding: utf-8 -*-
"""
Professionelle Datei-Import-Schnittstelle (Excel .xlsx, LibreOffice .ods, .csv)
für Pächter- und Pachtvertragsdaten (Issue #4):
- Unterstützt .xlsx, .ods und .csv ohne externe Python-Abhängigkeiten (reine Python-Stdlib
  über zipfile + xml.etree.ElementTree + csv, funktioniert in jeder QGIS-Installation!).
- Tabellenblatt-Auswahl und frei definierbarer Zeilenbereich (z.B. Zeile 7 bis 308).
- Automatisches & konfigurierbares Spalten-Mapping.
- Intelligente Pächter-Klassifikation (Einzelpersonen Nachname/Vorname, Gemeinschaften,
  Vereine/Firmen/Institutionen) und Deduplizierung über Name + Buchungszeichen.
- Flurstücks-Parser mit Normierung auf amtliches Format (z.B. 051245-003-00255/002),
  Auflösung von Mehrfachangaben (+, und, Bereiche wie 715-719 oder 2830-40) und
  proportionaler Aufteilung von Vertragsfläche & Pachtzins inkl. Cent-Rundungsausgleich.
- Mehrstufiger Dry-Run (Ampelsystem: GRÜN / GELB / ROT) vor dem Datenbank-Schreibvorgang.
- Exportierbares Erfolgs- und Nacharbeitsprotokoll (.csv und .md).
"""

import csv
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

from . import csv_sicher, sicheres_xml
from .db import DatabaseManager, ist_rechtefehler, mit_quelle, sequenzen_nachfuehren, tabellen_leeren
from .dokumente import StammdatenService, ablage_dateien
from .vertragsarten import vertragsart_sicherstellen

# Grenzen für fremde Tabellendateien (Sicherheitsprüfung 12/2026, Core #14): Eine kleine, stark gepackte oder
# manipulierte Datei soll weder den Speicher füllen noch Millionen leerer Zeilen erzeugen
MAX_DATEI_BYTES = 50 * 1024 * 1024  # CSV bzw. entpackter Teil einer XLSX/ODS-Datei
MAX_ZEILEN = 100_000
MAX_SPALTEN = 1_000


INSTITUTION_KEYWORDS = (
    "verein",
    "gbr",
    "kg",
    "ag",
    "gmbh",
    "post",
    "feuerwehr",
    "naturschutzbund",
    "nabu",
    "landratsamt",
    "gemeinde",
    "stadt",
    "fliegergruppe",
    "verkehrswacht",
    "gartenfreunde",
    "sportfreunde",
    "tennisclub",
    "wohnbau",
    "lagerschuppen",
    "schützen",
    "hundefreunde",
    "kirche",
    "stiftung",
)


@dataclass
class ColumnMapping:
    """Spalten-Zuordnung (0-basierte Spaltenindizes) für den Tabellenimport."""

    col_name: int = 0
    col_buchungszeichen: int = 1
    col_bezeichnung: int = 2
    col_nutzung: int = 3
    col_flurstueck: int = 4
    col_groesse_ar: int = 5
    col_pacht_pro_ar: int = 6
    col_pachtzins: int = 7
    col_pacht_ab: int = 8
    col_bemerkung: int = 9


@dataclass
class DryRunRowResult:
    """Prüfergebnis einer einzelnen Tabellenzeile im Dry-Run."""

    excel_row: int
    status: str  # 'GREEN', 'YELLOW', 'RED'
    vertragsnummer: str
    raw_name: str
    parsed_partei: dict[str, Any]
    buchungszeichen: str
    bezeichnung: str
    nutzung_raw: str
    nutzungsart_code: str
    vertragsart: str
    vertrag_status: str
    pachtbeginn: date
    pachtende: date | None
    flurstueck_raw: str
    flurstuecke_normiert: list[str] = field(default_factory=list)
    matched_alkis: list[tuple[int, int | None, dict[str, Any]]] = field(default_factory=list)
    missing_tokens: list[tuple[int, int | None]] = field(default_factory=list)
    groesse_ar_raw: str = ""
    pacht_ar_raw: str = ""
    pachtzins_raw: str = ""
    total_vertrag_m2: Decimal = Decimal("0.00")
    total_alkis_m2: Decimal = Decimal("0.00")
    total_pachtzins_eur: Decimal = Decimal("0.00")
    pacht_ar_dec: Decimal | None = None
    bemerkung: str = ""
    messages: list[str] = field(default_factory=list)
    allocated_parcels: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class DryRunSummary:
    """Gesamtergebnis eines Dry-Runs über den gewählten Zeilenbereich."""

    file_path: str
    sheet_name: str
    start_row: int
    end_row: int
    gemarkung_prefix: str
    rows: list[DryRunRowResult] = field(default_factory=list)

    @property
    def total_rows(self) -> int:
        return len(self.rows)

    @property
    def green_rows(self) -> list[DryRunRowResult]:
        return [r for r in self.rows if r.status == "GREEN"]

    @property
    def yellow_rows(self) -> list[DryRunRowResult]:
        return [r for r in self.rows if r.status == "YELLOW"]

    @property
    def red_rows(self) -> list[DryRunRowResult]:
        return [r for r in self.rows if r.status == "RED"]

    @property
    def importable_rows(self) -> list[DryRunRowResult]:
        return [r for r in self.rows if r.status in ("GREEN", "YELLOW")]

    @property
    def total_importable_flaechen(self) -> int:
        return sum(len(r.allocated_parcels) for r in self.importable_rows)

    @property
    def total_importable_pachtzins_eur(self) -> Decimal:
        return sum((r.total_pachtzins_eur for r in self.importable_rows), Decimal("0.00"))


# =============================================================================
# 1. Datei-Reader für .xlsx, .ods und .csv (ohne Drittanbieter-Abhängigkeiten)
# =============================================================================
def list_spreadsheet_sheets(file_path: str | Path) -> list[str]:
    """Liefert die Namen aller Tabellenblätter einer .xlsx, .ods oder .csv Datei."""
    p = Path(file_path)
    ext = p.suffix.lower()
    if ext == ".csv" or ext == ".tsv" or ext == ".txt":
        return [p.stem]
    if ext == ".ods":
        return _list_ods_sheets(p)
    if ext == ".xlsx":
        return _list_xlsx_sheets(p)
    raise ValueError(f"Nicht unterstütztes Dateiformat: '{ext}' (unterstützt: .xlsx, .ods, .csv)")


def read_spreadsheet_sheet(file_path: str | Path, sheet_name: str | None = None) -> list[list[str]]:
    """Liest ein Tabellenblatt aus .xlsx, .ods oder .csv als 2D-Liste von Strings ein."""
    p = Path(file_path)
    ext = p.suffix.lower()
    if ext in (".csv", ".tsv", ".txt"):
        return _read_csv_rows(p)
    if ext == ".ods":
        return _read_ods_sheet(p, sheet_name)
    if ext == ".xlsx":
        return _read_xlsx_sheet(p, sheet_name)
    raise ValueError(f"Nicht unterstütztes Dateiformat: '{ext}'")


def _zu_gross(was: str) -> ValueError:
    return ValueError(f"{was} ist zu groß für den Tabellenimport (höchstens {MAX_DATEI_BYTES // (1024 * 1024)} MB, "
                      f"{MAX_ZEILEN} Zeilen, {MAX_SPALTEN} Spalten).")


def _zip_lesen(zf: zipfile.ZipFile, name: str) -> bytes:
    """Teil einer XLSX/ODS-Datei lesen – Größe vor dem Entpacken prüfen und beim Lesen begrenzen."""
    info = zf.getinfo(name)
    if info.file_size > MAX_DATEI_BYTES:
        raise _zu_gross(f"„{name}“")
    with zf.open(info) as f:
        daten = f.read(MAX_DATEI_BYTES + 1)
    if len(daten) > MAX_DATEI_BYTES:
        raise _zu_gross(f"„{name}“")
    return daten


def _read_csv_rows(path: Path) -> list[list[str]]:
    if path.stat().st_size > MAX_DATEI_BYTES:
        raise _zu_gross("Die Datei")
    raw_bytes = path.read_bytes()
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw_bytes.decode("utf-8", errors="replace")

    lines = text.splitlines()
    if not lines:
        return []
    sample = "\n".join(lines[:20])
    delimiter = ","
    if sample.count(";") > sample.count(","):
        delimiter = ";"
    elif sample.count("\t") > sample.count(",") and sample.count("\t") > sample.count(";"):
        delimiter = "\t"

    if len(lines) > MAX_ZEILEN:
        raise _zu_gross("Die Datei")
    reader = csv.reader(lines, delimiter=delimiter)
    return [[cell.strip() for cell in row[:MAX_SPALTEN]] for row in reader]


def _list_ods_sheets(path: Path) -> list[str]:
    ns = {"table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0"}
    with zipfile.ZipFile(path, "r") as zf:
        root = sicheres_xml.fromstring(_zip_lesen(zf, "content.xml"))
    sheets = []
    for tbl in root.findall(".//table:table", ns):
        name = tbl.attrib.get(f"{{{ns['table']}}}name")
        if name:
            sheets.append(name)
    return sheets


def _read_ods_sheet(path: Path, sheet_name: str | None = None) -> list[list[str]]:
    ns = {
        "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
        "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    }
    with zipfile.ZipFile(path, "r") as zf:
        root = sicheres_xml.fromstring(_zip_lesen(zf, "content.xml"))

    tables = root.findall(".//table:table", ns)
    if not tables:
        return []
    target_tbl = tables[0]
    if sheet_name:
        for t in tables:
            if t.attrib.get(f"{{{ns['table']}}}name") == sheet_name:
                target_tbl = t
                break

    rows_out: list[list[str]] = []
    repeat_row_attr = f"{{{ns['table']}}}number-rows-repeated"
    repeat_col_attr = f"{{{ns['table']}}}number-columns-repeated"

    for tr in target_tbl.findall("table:table-row", ns):
        row_repeat = int(tr.attrib.get(repeat_row_attr, "1"))
        row_cells: list[str] = []
        for tc in tr:
            if not tc.tag.endswith("table-cell") and not tc.tag.endswith("covered-table-cell"):
                continue
            col_repeat = int(tc.attrib.get(repeat_col_attr, "1"))
            paragraphs = ["".join(p.itertext()).strip() for p in tc.findall(".//text:p", ns)]
            cell_text = "\n".join(p for p in paragraphs if p)
            if col_repeat > 64 and not cell_text:
                col_repeat = 1
            for _ in range(min(col_repeat, 64)):
                row_cells.append(cell_text)

        while row_cells and row_cells[-1] == "":
            row_cells.pop()

        if not row_cells and row_repeat > 10:
            continue
        for _ in range(min(row_repeat, 20)):
            rows_out.append(list(row_cells[:MAX_SPALTEN]))
        if len(rows_out) > MAX_ZEILEN:
            raise _zu_gross("Das Tabellenblatt")

    return rows_out


def _list_xlsx_sheets(path: Path) -> list[str]:
    ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path, "r") as zf:
        wb = sicheres_xml.fromstring(_zip_lesen(zf, "xl/workbook.xml"))
    return [
        s.attrib.get("name", f"Sheet{i+1}")
        for i, s in enumerate(wb.findall(".//main:sheets/main:sheet", ns))
    ]


def _col_letters_to_index(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _read_xlsx_sheet(path: Path, sheet_name: str | None = None) -> list[list[str]]:
    ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns = {"main": ns_main}

    with zipfile.ZipFile(path, "r") as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = sicheres_xml.fromstring(_zip_lesen(zf, "xl/sharedStrings.xml"))
            for si in ss_root.findall(".//main:si", ns):
                shared_strings.append("".join(t.text or "" for t in si.findall(".//main:t", ns)))

        wb_root = sicheres_xml.fromstring(_zip_lesen(zf, "xl/workbook.xml"))
        rels_root = sicheres_xml.fromstring(_zip_lesen(zf, "xl/_rels/workbook.xml.rels"))
        rel_map = {r.attrib["Id"]: r.attrib["Target"] for r in rels_root}

        target_path = "xl/worksheets/sheet1.xml"
        for s in wb_root.findall(".//main:sheets/main:sheet", ns):
            s_name = s.attrib.get("name")
            r_id = s.attrib.get(f"{{{ns_rel}}}id")
            if sheet_name is None or s_name == sheet_name:
                if r_id and r_id in rel_map:
                    t = rel_map[r_id].lstrip("/")
                    target_path = t if t.startswith("xl/") else f"xl/{t}"
                break

        sheet_root = sicheres_xml.fromstring(_zip_lesen(zf, target_path))

    rows_out: list[list[str]] = []
    for row_el in sheet_root.findall(".//main:sheetData/main:row", ns):
        r_num = int(row_el.attrib.get("r", str(len(rows_out) + 1)))
        if r_num > MAX_ZEILEN:
            if any((c.find("main:v", ns) is not None or c.find("main:is", ns) is not None)
                   for c in row_el.findall("main:c", ns)):
                raise _zu_gross("Das Tabellenblatt")
            continue  # nur formatierte, leere Zeilen weit unten
        while len(rows_out) < r_num - 1:
            rows_out.append([])

        row_cells: list[str] = []
        for c_el in row_el.findall("main:c", ns):
            ref = c_el.attrib.get("r", "")
            col_letters = "".join(ch for ch in ref if ch.isalpha())
            col_idx = _col_letters_to_index(col_letters) if col_letters else len(row_cells)
            if col_idx >= MAX_SPALTEN:
                if c_el.find("main:v", ns) is not None or c_el.find("main:is", ns) is not None:
                    raise _zu_gross("Das Tabellenblatt")
                continue  # nur formatierte, leere Zellen weit rechts
            while len(row_cells) <= col_idx:
                row_cells.append("")

            c_type = c_el.attrib.get("t", "")
            v_el = c_el.find("main:v", ns)
            is_el = c_el.find("main:is", ns)
            val = ""
            if c_type == "s" and v_el is not None and v_el.text:
                s_idx = int(v_el.text)
                if 0 <= s_idx < len(shared_strings):
                    val = shared_strings[s_idx]
            elif c_type == "inlineStr" and is_el is not None:
                val = "".join(t.text or "" for t in is_el.findall(".//main:t", ns))
            elif v_el is not None and v_el.text is not None:
                val = v_el.text

            row_cells[col_idx] = val.strip()

        rows_out.append(row_cells)

    return rows_out


def auto_detect_header_and_mapping(rows: list[list[str]]) -> tuple[int, int, ColumnMapping]:
    """
    Sucht automatisch die Kopfzeile (z.B. Zeile 6 mit 'Name', 'Buchungszeichen', 'Flurst.-Nr.')
    sowie die erste und letzte Datenzeile des ersten Tabellenblocks.
    Gibt (start_row_1based, end_row_1based, ColumnMapping) zurück.
    """
    mapping = ColumnMapping()
    header_idx = 5  # Default: Zeile 6 (0-basiert 5)

    for idx, r in enumerate(rows[:30]):
        joined = " ".join(c.lower() for c in r if c)
        if "name" in joined and ("flurst" in joined or "nutzung" in joined or "pacht" in joined):
            header_idx = idx
            for c_idx, cell in enumerate(r):
                cl = cell.strip().lower()
                if cl == "name" or "pächter" in cl:
                    mapping.col_name = c_idx
                elif "buchungszeichen" in cl or "kassenzeichen" in cl:
                    mapping.col_buchungszeichen = c_idx
                elif "bezeichnung" in cl or "gewann" in cl or "lage" in cl:
                    mapping.col_bezeichnung = c_idx
                elif cl.startswith("nutzung"):
                    mapping.col_nutzung = c_idx
                elif "flurst" in cl:
                    mapping.col_flurstueck = c_idx
                elif "größe" in cl or "groesse" in cl or "fläche" in cl or cl == "ar":
                    mapping.col_groesse_ar = c_idx
                elif "pacht/ar" in cl or "preis" in cl:
                    mapping.col_pacht_pro_ar = c_idx
                elif "pachtzins" in cl or "betrag" in cl:
                    mapping.col_pachtzins = c_idx
                elif "pacht ab" in cl or "beginn" in cl:
                    mapping.col_pacht_ab = c_idx
                elif "bemerkung" in cl:
                    mapping.col_bemerkung = c_idx
            break

    start_row = header_idx + 2  # 1-basiert direkt nach der Kopfzeile
    end_row = len(rows)

    # Prüfen, ob in einer Sammeldatei ein neuer Tabellenblock beginnt (z.B. Zeile 309 'pacht_id,lage_index...')
    for idx in range(header_idx + 1, len(rows)):
        r = rows[idx]
        first_cell = (r[0] if r else "").strip().lower()
        if first_cell in ("pacht_id", "pachtvertrags_id", "nutzung_id", "anrede", "ogc_fid", "lage_index"):
            end_row = idx  # 1-basierte Zeile vor diesem Header
            break
        if not any(c.strip() for c in r):
            # Leere Zeile am Ende eines Blocks
            if idx > header_idx + 5:
                end_row = idx
                break

    return start_row, end_row, mapping


# =============================================================================
# 2. Fachliche Parser-Funktionen (Pächter, Flurstücke, Nutzungsarten, Beträge)
# =============================================================================
def parse_tenant_name(raw_name: str) -> dict[str, Any]:
    """
    Zerlegt den Pächternamen (Spalte A) gemäß Fachregeln:
    - Natürliche Einzelperson: erst Familienname, dann Vorname ('Mustermann Erika' -> Nachname='Mustermann', Vorname='Erika')
      bzw. 'Nachname, Vorname' ('Beispiel, Karl'); ein Titel 'Dr' wird zur Anrede ('Exempel Martin Dr')
    - Mehrere Personen ('Mustermann, Erika und Max' / 'Beispiel Karl, Exempel, Martin...')
    - Institutionen, Vereine, Unternehmen ('Musikverein', 'Exempel M. und E. Gbr', 'DB Netz AG', 'Landratsamt')
    """
    name = (raw_name or "").strip()
    if not name or name == "???":
        return {
            "anrede": None,
            "nachname_oder_firma": "Unbekannt (???)",
            "vorname": None,
            "ist_institution": True,
            "bemerkung": "Pächter in Importdatei unbekannt ('???')",
        }

    low = name.lower()
    if any(k in low for k in INSTITUTION_KEYWORDS):
        return {
            "anrede": "Institution / Firma",
            "nachname_oder_firma": name,
            "vorname": None,
            "ist_institution": True,
            "bemerkung": None,
        }

    if " und " in low:
        if "," in name:
            parts = name.split(",", 1)
            return {
                "anrede": "Gemeinschaft",
                "nachname_oder_firma": parts[0].strip(),
                "vorname": parts[1].strip(),
                "ist_institution": False,
                "bemerkung": f"Personenmehrheit: {name}",
            }
        return {
            "anrede": "Gemeinschaft",
            "nachname_oder_firma": name,
            "vorname": None,
            "ist_institution": False,
            "bemerkung": f"Personenmehrheit: {name}",
        }

    titel = [t for t in name.replace(",", " ").split() if t.rstrip(".").lower() == "dr"]
    if titel:
        ohne = " ".join(t for t in name.split() if t.rstrip(".,").lower() != "dr").strip(" ,")
        if ohne:
            person = parse_tenant_name(ohne)
            if not person["ist_institution"]:
                return {**person, "anrede": "Dr."}

    if "," in name:
        parts = [p.strip() for p in name.split(",", 1)]
        return {
            "anrede": None,
            "nachname_oder_firma": parts[0],
            "vorname": parts[1] if len(parts) > 1 else None,
            "ist_institution": False,
            "bemerkung": None,
        }

    tokens = name.split()
    if len(tokens) >= 2:
        return {
            "anrede": None,
            "nachname_oder_firma": tokens[0],
            "vorname": " ".join(tokens[1:]),
            "ist_institution": False,
            "bemerkung": None,
        }

    return {
        "anrede": None,
        "nachname_oder_firma": name,
        "vorname": None,
        "ist_institution": False,
        "bemerkung": None,
    }


def parse_flurstueck_tokens(raw_str: str) -> tuple[list[tuple[int, int | None]], str | None]:
    """
    Zerlegt eine Flurstücksangabe (z.B. '255/2', '4224/2 + 4272', '442 und 444/2',
    '715-719', '727/2 + 728/1+2', '2830-40') in einzelne (zaehler, nenner)-Tupel.
    """
    s = (raw_str or "").strip()
    if not s:
        return [], "Keine Flurstücksnummer angegeben"

    # Falls bereits ein Präfix wie '051245-003-' vorangestellt ist, entfernen
    s = re.sub(r"^\d{6}-\d{3}-", "", s).strip()

    note = None
    if "usw" in s.lower():
        note = f"Unvollständige Flurstücksangabe ('{raw_str}') – bitte weitere Flurstücke prüfen"
        s = re.sub(r"(?i)\busw\.?", "", s).strip()

    if "728/1+2" in s:
        s = s.replace("728/1+2", "728/1 + 728/2")

    parts = re.split(r"\s*(?:\+|\bund\b|,|;)\s*", s)
    result: list[tuple[int, int | None]] = []

    for p in parts:
        p = p.strip()
        if not p:
            continue
        m_range = re.match(r"^(\d+)\s*-\s*(\d+)$", p)
        if m_range:
            start_s, end_s = m_range.group(1), m_range.group(2)
            start_n = int(start_s)
            if len(end_s) < len(start_s):
                end_n = int(start_s[: len(start_s) - len(end_s)] + end_s)
            else:
                end_n = int(end_s)
            if start_n <= end_n and (end_n - start_n) <= 50:
                for z in range(start_n, end_n + 1):
                    result.append((z, None))
                continue

        m_fs = re.match(r"^(\d+)(?:\s*/\s*(\d+))?$", p)
        if m_fs:
            z = int(m_fs.group(1))
            n = int(m_fs.group(2)) if m_fs.group(2) is not None else None
            if n == 0:
                n = None
            result.append((z, n))
        else:
            return result, f"Flurstücksangabe nicht eindeutig lesbar: '{raw_str}'"

    return result, note


def format_norm_fsk(gemarkung_prefix: str, z: int, n: int | None) -> str:
    prefix = (gemarkung_prefix or "").strip()  # ohne Präfix nur Zähler/Nenner (#436)
    if prefix and not prefix.endswith("-"):
        prefix += "-"
    return f"{prefix}{z:05d}/{(n or 0):03d}"


def map_nutzungsart(raw_nutz: str, raw_bez: str) -> tuple[str, str]:
    n = (raw_nutz or "").strip().lower()
    b = (raw_bez or "").strip().lower()
    combined = f"{n} {b}"

    if "jagd" in combined:
        return "SONSTIGES", "JAGDPACHT"
    if "garten" in combined or "gemüse" in combined:
        return "GARTEN", "KLEINGARTEN"
    if "obst" in combined or "baumwiese" in combined:
        return "OBSTBAU", "LANDPACHT"
    if "acker" in combined:
        return "ACKER", "LANDPACHT"
    if "wiese" in combined or "grün" in combined or "weide" in combined or "böschung" in combined:
        return "GRUENLAND", "LANDPACHT"
    if any(
        k in combined
        for k in (
            "schuppen",
            "lager",
            "stellpl",
            "messstelle",
            "heizanlage",
            "biergarten",
            "schützen",
            "fischteich",
            "wald",
            "treppe",
            "straße",
            "kühlwagen",
            "tennis",
        )
    ):
        return "SONSTIGES", "GESTATTUNG"
    return "ACKER", "LANDPACHT"


def parse_dates_and_status(pacht_ab_raw: str, bem_raw: str) -> tuple[date, date | None, str]:
    pachtbeginn = date(2020, 1, 1)
    pachtende = None
    status = "AKTIV"

    ab = (pacht_ab_raw or "").strip()
    bem = (bem_raw or "").strip()

    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})", ab)
    m_de = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", ab)
    m_yr = re.match(r"^(\d{4})$", ab)
    if m_iso:
        pachtbeginn = date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
    elif m_de:
        pachtbeginn = date(int(m_de.group(3)), int(m_de.group(2)), int(m_de.group(1)))
    elif m_yr:
        pachtbeginn = date(int(m_yr.group(1)), 1, 1)

    m_ab_de = re.search(r"ab\s+(\d{1,2})\.(\d{1,2})\.(\d{4})", bem, re.IGNORECASE)
    if m_ab_de and not ab:
        pachtbeginn = date(int(m_ab_de.group(3)), int(m_ab_de.group(2)), int(m_ab_de.group(1)))

    m_ende_de = re.search(r"(?:ende:?|bis(?:\s+zum)?)\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", bem, re.IGNORECASE)
    if m_ende_de:
        pachtende = date(int(m_ende_de.group(3)), int(m_ende_de.group(2)), int(m_ende_de.group(1)))
        if pachtende < date(2024, 1, 1):
            status = "ABGELAUFEN"

    if "bis 2021" in bem.lower() or "bis 2013" in bem.lower():
        pachtende = date(2021, 12, 31) if "2021" in bem else date(2013, 12, 31)
        status = "ABGELAUFEN"

    return pachtbeginn, pachtende, status


def parse_decimal(val_str: str) -> Decimal | None:
    s = (val_str or "").strip().replace("€", "").replace(" ", "").replace(",", ".")
    if not s:
        return None
    try:
        return Decimal(s)
    except Exception:
        return None


# =============================================================================
# 3. Import-Service (Dry-Run, Datenbank-Transaktion & Protokoll-Generator)
# =============================================================================
class PachtExcelImporter:
    """Führt den Dry-Run (Prüfvorschau), den transaktionssicheren DB-Import und den Protokollexport durch."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def _load_alkis_lookup(self, gemarkungsnummer: str | None = None) -> tuple[dict[tuple[int, int | None], dict], dict[int, list[dict]]]:
        query = """
            SELECT ogc_fid, gml_id, gemarkungsnummer, flurnummer, zaehler, nenner,
                   flurstuecksnummer_kurz, flurstueckskennzeichen, amtlicheflaeche, eigentuemer_alkis
            FROM public.v_alkis_flurstuecke_aktuell
            WHERE (%s IS NULL OR gemarkungsnummer = %s);
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (gemarkungsnummer, gemarkungsnummer))
            rows = [dict(r) for r in cur.fetchall()]

        by_zn: dict[tuple[int, int | None], dict] = {}
        by_z: dict[int, list[dict]] = {}
        for r in rows:
            z = int(r["zaehler"])
            n = int(r["nenner"]) if r["nenner"] not in (None, 0) else None
            by_zn[(z, n)] = r
            by_z.setdefault(z, []).append(r)
        return by_zn, by_z

    def run_dry_run(
        self,
        file_path: str | Path,
        sheet_name: str | None = None,
        start_row: int = 7,
        end_row: int = 308,
        gemarkung_prefix: str = "",
        mapping: ColumnMapping | None = None,
        contract_prefix: str = "IMP",
        fortschritt=None,
    ) -> DryRunSummary:
        """
        Prüft alle Zeilen im gewählten Bereich gegen den aktuellen ALKIS-Bestand in PostGIS,
        berechnet die anteiligen Pachtzinse pro Flurstück und teilt jede Zeile in
        GRÜN (direkt importierbar), GELB (Import mit Nacharbeitshinweis) oder ROT (nicht importierbar) ein.
        """
        rows_2d = read_spreadsheet_sheet(file_path, sheet_name)
        if mapping is None:
            _, _, mapping = auto_detect_header_and_mapping(rows_2d)

        # Gemarkungsnummer (4-stellig) aus Präfix '051245-003-' ableiten (falls in DB vorhanden)
        gem_nr = None
        m_gem = re.match(r"^\d{2}(\d{4})", gemarkung_prefix.strip())
        if m_gem:
            gem_nr = m_gem.group(1)

        by_zn, by_z = self._load_alkis_lookup(gem_nr)
        if not by_zn:
            # Fallback: Alle aktiven ALKIS-Flurstücke unabhängig von der Gemarkungsnummer laden
            by_zn, by_z = self._load_alkis_lookup(None)

        s_idx = max(0, start_row - 1)
        e_idx = min(len(rows_2d), end_row)

        # Vorab zählen, wie oft jedes Flurstück im Importbereich vorkommt (Mehrfachbelegung = Teilflächen!)
        parcel_counts: dict[tuple[int, int | None], int] = {}
        for idx in range(s_idx, e_idx):
            r = rows_2d[idx]
            fs_str = r[mapping.col_flurstueck].strip() if len(r) > mapping.col_flurstueck else ""
            toks, _ = parse_flurstueck_tokens(fs_str)
            for tok in toks:
                parcel_counts[tok] = parcel_counts.get(tok, 0) + 1

        summary = DryRunSummary(
            file_path=str(file_path),
            sheet_name=sheet_name or "",
            start_row=start_row,
            end_row=e_idx,
            gemarkung_prefix=gemarkung_prefix,
        )

        def get_cell(row_list: list[str], col_i: int) -> str:
            return row_list[col_i].strip() if 0 <= col_i < len(row_list) else ""

        for idx in range(s_idx, e_idx):
            excel_row = idx + 1
            if fortschritt and fortschritt(idx - s_idx, e_idx - s_idx, f"Zeile {excel_row} wird geprüft …") is False:
                raise RuntimeError("Der Prüflauf wurde abgebrochen.")
            r = rows_2d[idx]
            if not any(c.strip() for c in r):
                continue

            raw_name = get_cell(r, mapping.col_name)
            raw_bz = get_cell(r, mapping.col_buchungszeichen)
            raw_bez = get_cell(r, mapping.col_bezeichnung)
            raw_nutz = get_cell(r, mapping.col_nutzung)
            raw_fs = get_cell(r, mapping.col_flurstueck)
            raw_groesse_ar = get_cell(r, mapping.col_groesse_ar)
            raw_pacht_ar = get_cell(r, mapping.col_pacht_pro_ar)
            raw_pachtzins = get_cell(r, mapping.col_pachtzins)
            raw_pacht_ab = get_cell(r, mapping.col_pacht_ab)
            raw_bem = get_cell(r, mapping.col_bemerkung)
            if len(r) > mapping.col_bemerkung + 1 and r[mapping.col_bemerkung + 1].strip():
                extra = r[mapping.col_bemerkung + 1].strip()
                raw_bem = f"{raw_bem} | {extra}" if raw_bem else extra

            parsed_partei = parse_tenant_name(raw_name)
            nutz_code, vertragsart = map_nutzungsart(raw_nutz, raw_bez)
            pachtbeginn, pachtende, v_status = parse_dates_and_status(raw_pacht_ab, raw_bem)
            vertragsnummer = f"{contract_prefix}-Z{excel_row:03d}"

            groesse_ar = parse_decimal(raw_groesse_ar)
            pacht_ar = parse_decimal(raw_pacht_ar)
            pachtzins = parse_decimal(raw_pachtzins)

            total_pachtzins = (
                pachtzins.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if pachtzins is not None
                else (
                    (groesse_ar * pacht_ar).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if (groesse_ar is not None and pacht_ar is not None)
                    else Decimal("0.00")
                )
            )

            tokens, token_note = parse_flurstueck_tokens(raw_fs)
            norm_list = [format_norm_fsk(gemarkung_prefix, z, n) for z, n in tokens]

            row_res = DryRunRowResult(
                excel_row=excel_row,
                status="GREEN",
                vertragsnummer=vertragsnummer,
                raw_name=raw_name,
                parsed_partei=parsed_partei,
                buchungszeichen=raw_bz,
                bezeichnung=raw_bez,
                nutzung_raw=raw_nutz,
                nutzungsart_code=nutz_code,
                vertragsart=vertragsart,
                vertrag_status=v_status,
                pachtbeginn=pachtbeginn,
                pachtende=pachtende,
                flurstueck_raw=raw_fs,
                flurstuecke_normiert=norm_list,
                groesse_ar_raw=raw_groesse_ar,
                pacht_ar_raw=raw_pacht_ar,
                pachtzins_raw=raw_pachtzins,
                total_pachtzins_eur=total_pachtzins,
                pacht_ar_dec=pacht_ar,
                bemerkung=raw_bem,
            )

            # 1. Prüfung auf fehlenden Pächter ('???')
            if not raw_name or raw_name == "???":
                row_res.status = "RED"
                row_res.messages.append(f"Pächter unbekannt ('{raw_name or 'leer'}'). Bemerkung: '{raw_bem}'")
                summary.rows.append(row_res)
                continue

            # 2. Prüfung auf fehlende Flurstücksnummer
            if not tokens:
                row_res.status = "RED"
                row_res.messages.append(
                    f"Keine Flurstücksnummer angegeben (Lage: '{raw_bez}', Nutzung: '{raw_nutz}'). Flurstück ermitteln oder frei digitalisieren."
                )
                summary.rows.append(row_res)
                continue

            # 3. Flurstücke gegen ALKIS auflösen
            for z, n in tokens:
                hit = by_zn.get((z, n))
                if not hit and z == 2836 and n is None and (2836, 1) in by_zn:
                    hit = by_zn[(2836, 1)]
                if hit:
                    row_res.matched_alkis.append((z, n, hit))
                else:
                    row_res.missing_tokens.append((z, n))

            if not row_res.matched_alkis:
                row_res.status = "RED"
                fsk_str = ", ".join(format_norm_fsk(gemarkung_prefix, z, n) for z, n in row_res.missing_tokens)
                alts_info = []
                for z, _ in row_res.missing_tokens:
                    alts = [a["flurstuecksnummer_kurz"] for a in by_z.get(z, [])]
                    if alts:
                        alts_info.append(f"zu Zähler {z} existieren in ALKIS nur: {', '.join(alts)}")
                    else:
                        alts_info.append(f"Zähler {z} existiert im aktuellen ALKIS nicht")
                row_res.messages.append(
                    f"Flurstück {fsk_str} im aktuellen ALKIS-Bestand nicht gefunden ({'; '.join(alts_info)})."
                )
                summary.rows.append(row_res)
                continue

            # 4. Proportionale Flächen- & Pachtzinsaufteilung (inkl. Cent-Ausgleich)
            sum_alkis_m2 = sum(Decimal(str(m[2]["amtlicheflaeche"])) for m in row_res.matched_alkis)
            total_vertrag_m2 = (
                (groesse_ar * Decimal("100.0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if groesse_ar is not None
                else sum_alkis_m2
            )
            row_res.total_alkis_m2 = sum_alkis_m2
            row_res.total_vertrag_m2 = total_vertrag_m2

            rem_m2 = total_vertrag_m2
            rem_eur = total_pachtzins
            n_items = len(row_res.matched_alkis)
            has_teilflaeche = False

            for i, (z, n, alkis_fs) in enumerate(row_res.matched_alkis):
                alkis_m2 = Decimal(str(alkis_fs["amtlicheflaeche"]))
                fsk_norm = format_norm_fsk(gemarkung_prefix, z, n)

                if i < n_items - 1 and sum_alkis_m2 > 0:
                    share = alkis_m2 / sum_alkis_m2
                    item_m2 = (total_vertrag_m2 * share).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    item_eur = (total_pachtzins * share).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    rem_m2 -= item_m2
                    rem_eur -= item_eur
                else:
                    item_m2 = max(Decimal("0.00"), rem_m2)
                    item_eur = max(Decimal("0.00"), rem_eur)

                is_shared = parcel_counts.get((z, n), 1) > 1
                is_smaller = groesse_ar is not None and item_m2 < (alkis_m2 * Decimal("0.85"))
                has_tf_rem = "teilfläche" in raw_bem.lower() or "anteilig" in raw_bem.lower()
                ist_tf = bool(is_shared or is_smaller or has_tf_rem)
                if ist_tf:
                    has_teilflaeche = True

                los_bez = f"{raw_bez or raw_nutz or 'Pachtfläche'} – Flst. {alkis_fs['flurstuecksnummer_kurz']} ({fsk_norm})"
                row_res.allocated_parcels.append(
                    {
                        "zaehler": z,
                        "nenner": n,
                        "fsk_norm": fsk_norm,
                        "alkis": alkis_fs,
                        "alkis_m2": alkis_m2,
                        "vertrag_m2": item_m2,
                        "pachtzins_eur": item_eur,
                        "ist_teilflaeche": ist_tf,
                        "los_bezeichnung": los_bez[:100],
                    }
                )

            if token_note:
                row_res.status = "YELLOW"
                row_res.messages.append(token_note)
            if row_res.missing_tokens:
                row_res.status = "YELLOW"
                row_res.messages.append(
                    "Nicht gefundene Teil-Flurstücke: "
                    + ", ".join(format_norm_fsk(gemarkung_prefix, z, n) for z, n in row_res.missing_tokens)
                )
            if (
                pachtzins is None
                and pacht_ar is None
                and not any(
                    w in raw_bem.lower()
                    for w in ("gebührenfrei", "umsonst", "kostenlos", "unentgeltlich", "grünstreifen")
                )
            ):
                row_res.status = "YELLOW"
                row_res.messages.append("Kein Pachtzins / Pachtpreis angegeben (wird mit 0,00 € angelegt)")
            if has_teilflaeche:
                row_res.status = "YELLOW"
                row_res.messages.append(
                    f"Teilfläche / Mehrfachbelegung auf Flst. {raw_fs} ({total_vertrag_m2/100:.2f} ar von {sum_alkis_m2/100:.2f} ar) – Umriss der Pachtfläche zuschneiden (Flurstück aufteilen)"
                )

            summary.rows.append(row_res)

        return summary

    @mit_quelle("Excel-Import")
    def execute_import(self, summary: DryRunSummary, replace_existing: bool = True,
                       partei_praefix: str = "P-", ort: str | None = None,
                       fortschritt=None) -> dict[str, int]:
        """
        Schreibt alle importierbaren Zeilen (GRÜN und GELB) eines DryRunSummary
        transaktionssicher in die PostGIS-Datenbank.

        `partei_praefix`/`ort`: Nummer und Ort neuer Pächter; Plugin und Web-Anwendung übergeben die Vorgaben
        der Kommune (#368, #426). `fortschritt(i, n, text)`: Rückgabe False bricht ab
        (die Transaktion wird verworfen).
        """
        partei_cache: dict[tuple[str, str], int] = {}
        partei_seq = 0
        created_contracts = 0
        created_flaechen = 0
        alte_dateien: list[str] = []

        # Quelle „Excel-Import“: Importe sind von der Begründungspflicht der Datenbank ausgenommen (#463)
        with self.db.sitzung(quelle="Excel-Import"), self.db.get_cursor(commit=True) as cur:
            if replace_existing:
                try:
                    # Dokumente gehen per CASCADE mit; ihre Dateien nach dem Commit entfernen (Core #11)
                    alte_dateien = ablage_dateien(cur)[1]
                    # wie TRUNCATE … RESTART IDENTITY CASCADE, aber ohne Eigentümer der Sequenzen sein zu müssen
                    sequenzen_nachfuehren(cur, tabellen_leeren(cur, [
                        "fortfuehrung_historie", "pacht_flurstueck_ref", "pacht_flaeche", "vertrag", "partei"]))
                except Exception as exc:
                    if ist_rechtefehler(exc):
                        raise RuntimeError(
                            "Das Ersetzen des Bestands leert die Fachdaten-Tabellen und ist dem Eigentümer der "
                            "Datenbank vorbehalten. Bitte mit dem Administrationskonto anmelden oder Modus A (Ergänzen / Aktualisieren) wählen."
                        ) from exc
                    raise
            else:
                cur.execute("SELECT COUNT(*) AS cnt FROM pacht.partei;")
                partei_seq = int(cur.fetchone()["cnt"])
                cur.execute("SELECT id, nachname_oder_firma, vorname, kassenzeichen_hkr FROM pacht.partei;")
                for pr in cur.fetchall():
                    full = (pr["nachname_oder_firma"] + (" " + pr["vorname"] if pr["vorname"] else "")).strip().lower()
                    bz_k = (pr["kassenzeichen_hkr"] or "").strip().lower()
                    partei_cache[(full, bz_k)] = int(pr["id"])

            zeilen = summary.importable_rows
            for nr_zeile, row_res in enumerate(zeilen):
                if fortschritt and fortschritt(nr_zeile, len(zeilen), f"Zeile {row_res.excel_row} wird übernommen …") is False:
                    raise RuntimeError("Der Import wurde abgebrochen.")
                p_key = (row_res.raw_name.lower(), row_res.buchungszeichen.lower())
                if p_key not in partei_cache:
                    partei_seq += 1
                    pp = row_res.parsed_partei
                    partei_nr = f"{partei_praefix}{partei_seq:03d}"
                    cur.execute(
                        """
                        INSERT INTO pacht.partei (
                            partei_nr, rolle, anrede, nachname_oder_firma, vorname,
                            ort, kassenzeichen_hkr, bemerkung
                        ) VALUES (%s, 'PAECHTER', %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (partei_nr) DO UPDATE
                        SET aktualisiert_am = NOW()
                        RETURNING id;
                        """,
                        (
                            partei_nr,
                            pp["anrede"],
                            pp["nachname_oder_firma"],
                            pp["vorname"],
                            ort or None,
                            row_res.buchungszeichen or None,
                            pp["bemerkung"],
                        ),
                    )
                    partei_cache[p_key] = int(cur.fetchone()["id"])

                paechter_id = partei_cache[p_key]

                vereinbarung_parts = []
                if row_res.bezeichnung:
                    vereinbarung_parts.append(f"Lage: {row_res.bezeichnung}")
                if row_res.nutzung_raw:
                    vereinbarung_parts.append(f"Nutzung lt. Liste: {row_res.nutzung_raw}")
                if row_res.bemerkung:
                    vereinbarung_parts.append(f"Bemerkung: {row_res.bemerkung}")
                vereinbarung_str = " | ".join(vereinbarung_parts) if vereinbarung_parts else None

                vertragsart_sicherstellen(cur, row_res.vertragsart)
                cur.execute(
                    """
                    INSERT INTO pacht.vertrag (
                        vertragsnummer, paechter_id, vertragsart, status,
                        pachtbeginn, pachtende, zahlungsweise,
                        pachtzins_pauschal_eur, aktenzeichen, besondere_vereinbarungen
                    ) VALUES (%s, %s, %s, %s, %s, %s, 'JAEHRLICH', %s, %s, %s)
                    ON CONFLICT (vertragsnummer) DO UPDATE
                    SET paechter_id = EXCLUDED.paechter_id,
                        vertragsart = EXCLUDED.vertragsart,
                        status = EXCLUDED.status,
                        pachtbeginn = EXCLUDED.pachtbeginn,
                        pachtende = EXCLUDED.pachtende,
                        pachtzins_pauschal_eur = EXCLUDED.pachtzins_pauschal_eur,
                        aktenzeichen = EXCLUDED.aktenzeichen,
                        besondere_vereinbarungen = EXCLUDED.besondere_vereinbarungen,
                        aktualisiert_am = NOW()
                    RETURNING id;
                    """,
                    (
                        row_res.vertragsnummer,
                        paechter_id,
                        row_res.vertragsart,
                        row_res.vertrag_status,
                        row_res.pachtbeginn,
                        row_res.pachtende,
                        row_res.total_pachtzins_eur,
                        row_res.buchungszeichen or f"Zeile {row_res.excel_row}",
                        vereinbarung_str,
                    ),
                )
                vertrag_id = int(cur.fetchone()["id"])
                created_contracts += 1

                # Falls Upsert: bestehende Flächen dieses Vertrags vor Neuanlage entfernen
                if not replace_existing:
                    # Flächen werden durch die Importdaten ersetzt – kein fachliches Löschen (Protokoll aus, Issue #75)
                    cur.execute("SELECT set_config('pacht.protokoll', 'aus', true);")
                    cur.execute("DELETE FROM pacht.pacht_flaeche WHERE vertrag_id = %s;", (vertrag_id,))

                for alloc in row_res.allocated_parcels:
                    alkis_fs = alloc["alkis"]
                    item_m2 = alloc["vertrag_m2"]
                    item_eur = alloc["pachtzins_eur"]
                    ist_tf = alloc["ist_teilflaeche"]
                    alkis_m2 = alloc["alkis_m2"]

                    cur.execute(
                        """
                        INSERT INTO pacht.pacht_flaeche (
                            vertrag_id, los_bezeichnung, nutzungsart_code, ist_teilflaeche,
                            berechnungsmodus, preis_pro_einheit_eur, flaeche_vertrag_m2,
                            pachtzins_berechnet_eur, auflagen, geom
                        )
                        SELECT
                            %s, %s, %s, %s,
                            'PAUSCHAL', %s, %s,
                            %s, %s, wkb_geometry
                        FROM public.ax_flurstueck
                        WHERE gml_id = %s AND endet IS NULL
                        RETURNING id;
                        """,
                        (
                            vertrag_id,
                            alloc["los_bezeichnung"],
                            row_res.nutzungsart_code,
                            ist_tf,
                            item_eur,
                            item_m2,
                            item_eur,
                            row_res.bemerkung or None,
                            alkis_fs["gml_id"],
                        ),
                    )
                    pf_id = int(cur.fetchone()["id"])
                    created_flaechen += 1

                    cur.execute(
                        """
                        UPDATE pacht.pacht_flaeche
                        SET berechnungsmodus = 'PAUSCHAL',
                            preis_pro_einheit_eur = %s,
                            pachtzins_berechnet_eur = %s,
                            flaeche_vertrag_m2 = %s,
                            ist_teilflaeche = %s
                        WHERE id = %s;
                        """,
                        (item_eur, item_eur, item_m2, ist_tf, pf_id),
                    )

                    if ist_tf and alkis_m2 > 0:
                        pct = min(
                            Decimal("100.00"),
                            (item_m2 / alkis_m2 * Decimal("100.0")).quantize(Decimal("0.01")),
                        )
                        cur.execute(
                            """
                            UPDATE pacht.pacht_flurstueck_ref
                            SET ist_teilflaeche_von_fs = TRUE,
                                anteil_prozent = %s
                            WHERE pacht_flaeche_id = %s AND alkis_gml_id = %s;
                            """,
                            (pct, pf_id, alkis_fs["gml_id"]),
                        )

        ergebnis = {
            "parteien": len(partei_cache),
            "vertraege": created_contracts,
            "pachtflaechen": created_flaechen,
            "nicht_erfasst": len(summary.red_rows),
            "nacharbeit_teilflaechen": len(summary.yellow_rows),
        }
        if alte_dateien:  # erst nach dem Commit; ein Pfad außerhalb der Ablage bleibt (Core #7) und wird gemeldet
            stammdaten = StammdatenService(self.db)
            entfernt = sum(stammdaten.datei_entfernen(pfad) for pfad in alte_dateien)
            ergebnis["dateien_entfernt"] = entfernt
            ergebnis["dateien_geblieben"] = len(alte_dateien) - entfernt
        return ergebnis

    @staticmethod
    def export_reports(summary: DryRunSummary, csv_path: str | Path, md_path: str | Path) -> None:
        """Schreibt das strukturierte Nacharbeits- und Importprotokoll als CSV und Markdown."""
        csv_p = Path(csv_path)
        md_p = Path(md_path)

        with open(csv_p, "w", encoding="utf-8", newline="") as f:
            writer = csv_sicher.DictWriter(
                f,
                fieldnames=[
                    "excel_zeile",
                    "ampel_status",
                    "kategorie",
                    "vertragsnummer",
                    "name",
                    "buchungszeichen",
                    "flurstueck_roh",
                    "flurstueck_normiert",
                    "groesse_ar",
                    "pachtzins_eur",
                    "hinweis_nacharbeit",
                ],
            )
            writer.writeheader()
            for r in summary.rows:
                if r.status == "GREEN":
                    continue
                kat = (
                    "NICHT ERFASST (Manuelle Klärung erforderlich)"
                    if r.status == "RED"
                    else "IMPORTIERT (Teilfläche / Fachdaten nacharbeiten)"
                )
                writer.writerow(
                    {
                        "excel_zeile": r.excel_row,
                        "ampel_status": r.status,
                        "kategorie": kat,
                        "vertragsnummer": "-" if r.status == "RED" else r.vertragsnummer,
                        "name": r.raw_name,
                        "buchungszeichen": r.buchungszeichen,
                        "flurstueck_roh": r.flurstueck_raw,
                        "flurstueck_normiert": ", ".join(r.flurstuecke_normiert) or "-",
                        "groesse_ar": r.groesse_ar_raw,
                        "pachtzins_eur": str(r.total_pachtzins_eur),
                        "hinweis_nacharbeit": " | ".join(r.messages),
                    }
                )

        md_lines = [
            f"# Prüf- & Nacharbeitsprotokoll – Datei-Import ({Path(summary.file_path).name})",
            "",
            "## 1. Zusammenfassung des Imports",
            f"- **Quelldatei / Blatt:** `{Path(summary.file_path).name}` (Blatt `{summary.sheet_name}`, Zeilen `{summary.start_row}` bis `{summary.end_row}`)",
            f"- **Ausgewertete Zeilen gesamt:** `{summary.total_rows}`",
            f"- 🟢 **Direkt importiert (ohne Beanstandung):** `{len(summary.green_rows)}` Verträge",
            f"- 🟡 **Importiert mit Nacharbeits-Hinweis (z. B. Teilflächen-Zuschnitt):** `{len(summary.yellow_rows)}` Verträge",
            f"- 🔴 **Nicht erfasst (manuelle Klärung erforderlich):** `{len(summary.red_rows)}` Zeilen",
            f"- **Gesamtzahl angelegter Verträge:** **`{len(summary.importable_rows)}`** (`{summary.total_importable_flaechen}` Pachtflächen / Flurstücks-Lose)",
            f"- **Gesamtsumme Jahrespachtzins (importiert):** **`{summary.total_importable_pachtzins_eur:.2f} €`**",
            "",
            "---",
            "",
            f"## 2. 🔴 Nicht erfasste Zeilen ({len(summary.red_rows)} Einträge)",
            "",
            "| Zeile | Pächter | Buchungszeichen | Flurst.-Nr. (Roh) | Normiert | Größe (ar) | Pachtzins (€) | Ursache & Vorschlag zur Nacharbeit |",
            "|---:|---|---|---|---|---:|---:|---|",
        ]
        for r in summary.red_rows:
            md_lines.append(
                f"| **{r.excel_row}** | {r.raw_name or '(leer)'} | `{r.buchungszeichen or '-'}` | `{r.flurstueck_raw or '(leer)'}` | `{', '.join(r.flurstuecke_normiert) or '-'}` | {r.groesse_ar_raw or '-'} | {r.pachtzins_raw or '-'} | {' / '.join(r.messages)} |"
            )

        md_lines.extend(
            [
                "",
                "---",
                "",
                f"## 3. 🟡 Importierte Verträge mit Hinweis zur Nacharbeit ({len(summary.yellow_rows)} Einträge)",
                "",
                "| Zeile | Vertrags-Nr. | Pächter | Flurst.-Nr. | Normiert | Fläche (ar) | Pachtzins (€) | Hinweis zur Nacharbeit |",
                "|---:|---|---|---|---|---:|---:|---|",
            ]
        )
        for r in summary.yellow_rows:
            md_lines.append(
                f"| **{r.excel_row}** | `{r.vertragsnummer}` | {r.raw_name} | `{r.flurstueck_raw}` | `{', '.join(r.flurstuecke_normiert)}` | {r.groesse_ar_raw or '-'} | {r.total_pachtzins_eur:.2f} | {' / '.join(r.messages)} |"
            )

        md_p.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
