"""CSV-Exporte ohne Formeln (Core #12): Excel und LibreOffice werten Zellen mit führendem `=`, `+`, `-`, `@`, Tab oder
Wagenrücklauf als Formel aus. Solche Textzellen bekommen ein vorangestelltes `'` – Tabellenprogramme zeigen den Text dann
unverändert an. Reine Zahlen wie `-1,5` (damit Summen weiter rechnen) und einzelne Zeichen wie der Platzhalter `-`
bleiben unverändert.

Verwendung wie das Modul `csv`: `csv_sicher.writer(f, delimiter=";")`, `csv_sicher.DictWriter(f, fieldnames=…)`.
"""
from __future__ import annotations

import csv
import re
from typing import Any, Iterable

#: Zeichen, mit denen eine Zelle als Formel gilt (OWASP „CSV Injection“)
FORMELZEICHEN = ("=", "+", "-", "@", "\t", "\r")
_ZAHL = re.compile(r"[+-]?\d+(?:[.,]\d+)*(?:[eE][+-]?\d+)?")


def zelle(wert: Any) -> Any:
    """Textzelle entschärfen; andere Werte (Zahlen, None, Datum) unverändert."""
    if isinstance(wert, str) and len(wert) > 1 and wert[0] in FORMELZEICHEN and not _ZAHL.fullmatch(wert):
        return "'" + wert
    return wert


def zeile(werte: Iterable[Any]) -> list[Any]:
    return [zelle(w) for w in werte]


class _Writer:
    def __init__(self, ziel, **optionen):
        self._w = csv.writer(ziel, **optionen)

    @property
    def dialect(self):
        return self._w.dialect

    def writerow(self, werte: Iterable[Any]):
        return self._w.writerow(zeile(werte))

    def writerows(self, zeilen: Iterable[Iterable[Any]]):
        for z in zeilen:
            self.writerow(z)


def writer(ziel, **optionen) -> _Writer:
    """Wie `csv.writer`, aber jede Zelle über `zelle()`."""
    return _Writer(ziel, **optionen)


class DictWriter(csv.DictWriter):
    """Wie `csv.DictWriter`, aber jede Zelle über `zelle()` (Kopfzeile unverändert)."""

    def writerow(self, rowdict):
        return super().writerow({k: zelle(v) for k, v in rowdict.items()})

    def writerows(self, rowdicts):
        for r in rowdicts:
            self.writerow(r)
