# -*- coding: utf-8 -*-
"""
Export der Statistik (Issue #202): Tabelle einer Auswertung als CSV (Semikolon, UTF-8 mit BOM für Excel, Dezimalkomma)
bzw. XLSX (GDAL-Treiber, Zahlen bleiben Zahlen). Zahlen stehen ohne Einheit in der Zelle; die Einheit steht im
Spaltentitel. Unter der Tabelle folgt – falls vorhanden – die Summenzeile.
"""

from pathlib import Path
from typing import Any

from . import statistik as st


def tabelle(ergebnis: st.Ergebnis, mit_summe: bool = True) -> tuple[list[str], list[list[Any]]]:
    """Spaltentitel (mit Einheit) und Zeilen mit Exportwerten; die Summenzeile beginnt mit „Summe“."""
    a = ergebnis.auswertung
    kopf = [st.spaltentitel_export(s) for s in a.spalten]
    zeilen = [[st.wert_export(z.get(s.name), s.typ) for s in a.spalten] for z in ergebnis.zeilen]
    summen = ergebnis.summen() if mit_summe else None
    if summen:
        zeile = [st.wert_export(summen[s.name], s.typ) if s.name in summen else None for s in a.spalten]
        if a.spalten and a.spalten[0].name not in summen:
            zeile[0] = "Summe"
        zeilen.append(zeile)
    return kopf, zeilen


def export_csv(ergebnis: st.Ergebnis, pfad: str | Path) -> Path:
    from . import csv_sicher

    pfad = Path(pfad)
    kopf, zeilen = tabelle(ergebnis)
    with pfad.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv_sicher.writer(f, delimiter=";")
        w.writerow(kopf)
        for z in zeilen:
            w.writerow([str(v).replace(".", ",") if isinstance(v, float) else ("" if v is None else v) for v in z])
    return pfad


def export_xlsx(ergebnis: st.Ergebnis, pfad: str | Path) -> Path:
    """XLSX über den GDAL-Treiber (ohne Zusatzbibliothek)."""
    from osgeo import ogr

    pfad = Path(pfad)
    if pfad.exists():
        pfad.unlink()
    treiber = ogr.GetDriverByName("XLSX")
    if treiber is None:
        raise RuntimeError("Der Excel-Export (GDAL-Treiber XLSX) ist nicht verfügbar – bitte als CSV exportieren.")
    a = ergebnis.auswertung
    kopf, zeilen = tabelle(ergebnis)
    ds = treiber.CreateDataSource(str(pfad))
    blatt = "".join(c for c in a.titel if c not in "[]:*?/\\")[:31] or "Auswertung"
    lyr = ds.CreateLayer(blatt, geom_type=ogr.wkbNone)
    typen = {st.ZAHL: ogr.OFTReal, st.HA: ogr.OFTReal, st.EURO: ogr.OFTReal, st.EURO_HA: ogr.OFTReal,
             st.PROZENT: ogr.OFTReal}
    for titel, s in zip(kopf, a.spalten):
        lyr.CreateField(ogr.FieldDefn(titel, typen.get(s.typ, ogr.OFTString)))
    for z in zeilen:
        f = ogr.Feature(lyr.GetLayerDefn())
        for i, wert in enumerate(z):
            if wert is None:
                continue
            if typen.get(a.spalten[i].typ) == ogr.OFTReal and isinstance(wert, (int, float)):
                f.SetField(i, float(wert))
            elif typen.get(a.spalten[i].typ) != ogr.OFTReal:
                f.SetField(i, str(wert))
        lyr.CreateFeature(f)
        f = None
    ds = None  # schreibt die Datei
    return pfad


def dateiname(ergebnis: st.Ergebnis) -> str:
    """Vorschlag: „Statistik_Flaeche_nach_Nutzungsart_2026-11-18“."""
    name = ergebnis.auswertung.titel
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        name = name.replace(a, b)
    name = "".join(c if c.isalnum() else "_" for c in name).strip("_")
    while "__" in name:
        name = name.replace("__", "_")
    return f"Statistik_{name}_{ergebnis.stand:%Y-%m-%d}"
