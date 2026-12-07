# -*- coding: utf-8 -*-
"""Basisschema der Pachtverwaltung (init/*.sql) und Laufzeit-DDL der Fachdienste mit Versionsmarken."""

from .aktualisieren import DEMO, DEMODATEN, INIT, RECHTE_SQL, config_aus_umgebung, main, update  # noqa: F401


def init_skripte(mit_demodaten: bool = False) -> list:
    """Init-Skripte für eine leere Datenbank in Reihenfolge; mit_demodaten reiht den Demobestand Musterstadt
    (demo/) nach seiner Nummer ein."""
    return sorted(list(INIT.glob("*.sql")) + ([DEMODATEN] if mit_demodaten else []), key=lambda p: p.name)
