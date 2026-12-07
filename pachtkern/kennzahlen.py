# -*- coding: utf-8 -*-
"""
Kennzahlen zu den Pachtverträgen eines Pächters (Issue #14):
Fläche je Nutzungsart und deren Anteil an der Gesamtpachtfläche der Kommune
für dieselbe Nutzungsart und dasselbe Statuskriterium.
"""

from typing import Any


def nutzungsart_summen(flaechen: list[dict[str, Any]], vertrag_ids: set[int], status_filter: str = "") -> list[dict[str, Any]]:
    """
    flaechen:      Zeilen aus PachtRepository.list_nutzungsart_flaechen()
    vertrag_ids:   Verträge der aktuellen Auswahl (z. B. eines Pächters, bereits nach Status gefiltert)
    status_filter: Vertragsstatus für die Bezugsgröße ('' = alle Status)

    Liefert je in der Auswahl enthaltener Nutzungsart: code, bezeichnung, flaeche_ha,
    gesamt_ha (alle Verträge mit gleichem Status) und anteil_prozent – sortiert nach Fläche absteigend.
    """
    auswahl: dict[str, float] = {}
    gesamt: dict[str, float] = {}
    bezeichnung: dict[str, str] = {}
    for f in flaechen:
        if status_filter and f["status"] != status_filter:
            continue
        code = f["nutzungsart_code"]
        m2 = float(f["flaeche_m2"] or 0)
        bezeichnung[code] = f["nutzungsart_bezeichnung"]
        gesamt[code] = gesamt.get(code, 0.0) + m2
        if f["vertrag_id"] in vertrag_ids:
            auswahl[code] = auswahl.get(code, 0.0) + m2

    result = [
        {
            "code": code,
            "bezeichnung": bezeichnung[code],
            "flaeche_ha": m2 / 10000.0,
            "gesamt_ha": gesamt[code] / 10000.0,
            "anteil_prozent": (m2 / gesamt[code] * 100.0) if gesamt[code] else 0.0,
        }
        for code, m2 in auswahl.items()
    ]
    result.sort(key=lambda r: (-r["flaeche_ha"], r["bezeichnung"]))
    return result
