# -*- coding: utf-8 -*-
"""
XML aus fremden Dateien (Excel/ODS, NAS) ohne Dokumenttyp-Deklaration lesen (#29).

``xml.etree.ElementTree`` löst keine externen Entitäten auf. Gegen die Expansion interner Entitäten („Billion Laughs“)
schützt aber erst expat ab Version 2.4.1, und welches expat eine QGIS- oder Python-Installation mitbringt, ist nicht
festgelegt. Die Dateien, die die Pachtverwaltung liest, brauchen keine DTD. Deshalb weist das Modul jedes Dokument mit
``<!DOCTYPE …>`` oder ``<!ENTITY …>`` vor dem Wurzelelement ab, bevor ElementTree es parst. Ohne zusätzliche
Abhängigkeit (``defusedxml`` fehlt in QGIS).

Geprüft wird mit expat selbst bis zum ersten Element: So zählen auch Deklarationen hinter langen Kommentaren, und ein
``<!DOCTYPE`` im Text eines Elements stört nicht.
"""
from __future__ import annotations

import pyexpat
import xml.etree.ElementTree as ET
from typing import BinaryIO, Callable

BLOCK = 64 * 1024


class XmlUnzulaessig(ValueError):
    """Das XML enthält eine Dokumenttyp- oder Entitäten-Deklaration."""


class _Wurzel(Exception):
    pass


def _pruefen(lesen: Callable[[], bytes]) -> None:
    p = pyexpat.ParserCreate()

    def verboten(*_args):
        raise XmlUnzulaessig("Die Datei enthält eine Dokumenttyp-Deklaration (DTD) bzw. Entitäten; "
                             "solche XML-Dateien werden aus Sicherheitsgründen nicht gelesen.")

    def wurzel(*_args):
        raise _Wurzel

    p.StartDoctypeDeclHandler = verboten
    p.EntityDeclHandler = verboten
    p.StartElementHandler = wurzel
    try:
        while True:
            teil = lesen()
            p.Parse(teil, not teil)
            if not teil:
                return
    except _Wurzel:
        return
    except pyexpat.ExpatError:
        return  # Syntaxfehler meldet anschließend ElementTree mit seiner üblichen Meldung


def fromstring(daten: bytes | str) -> ET.Element:
    """Wie ``ET.fromstring``, aber ohne DTD und Entitäten."""
    roh = daten.encode("utf-8") if isinstance(daten, str) else bytes(daten)
    teile = [roh, b""]
    _pruefen(lambda: teile.pop(0) if teile else b"")
    # DTD und Entitäten hat _pruefen vorher abgewiesen (bandit B314 trifft hier nicht zu)
    return ET.fromstring(daten)  # nosec B314


def iterparse(datei: BinaryIO, events=("end",)):
    """Wie ``ET.iterparse`` für eine geöffnete Binärdatei, aber ohne DTD und Entitäten. Die Datei wird dazu bis zum
    Wurzelelement gelesen und wieder auf die Ausgangsposition gesetzt."""
    start = datei.tell()
    _pruefen(lambda: datei.read(BLOCK))
    datei.seek(start)
    # DTD und Entitäten hat _pruefen vorher abgewiesen (bandit B314 trifft hier nicht zu)
    return ET.iterparse(datei, events=events)  # nosec B314
