# -*- coding: utf-8 -*-
"""
Abgestufte Datenbankrollen (Core #9, schema/init/09_rechte_arbeitsplatz.sql) – jede enthält die vorige:

- ``pacht_lesen``: alles lesen, nichts ändern; durchgesetzt in der Datenbank, nicht im Client,
- ``pacht_arbeitsplatz``: Fachdaten bearbeiten,
- ``pacht_verwaltung``: zusätzlich geschützte Einstellungen (Dokumentablage, zugelassene Dateitypen, Nur-Lesen-Schalter,
  Logo), die Kataloge Aktionsarten und Ersteller sowie Verträge und Pächter endgültig löschen.

Die Funktionen hier fragen nur ab, was der angemeldete Benutzer darf – die Oberfläche kann danach Schaltflächen sperren
oder auf „nur lesen“ schalten. Entschieden wird in der Datenbank (Rechte, Trigger ``trg_einstellung_schutz``).
"""
from __future__ import annotations

LESEN, ARBEITSPLATZ, VERWALTUNG = "pacht_lesen", "pacht_arbeitsplatz", "pacht_verwaltung"


def darf_schreiben(db) -> bool:
    """Darf der angemeldete Benutzer Fachdaten ändern? False für Anmeldungen nur mit ``pacht_lesen``."""
    with db.get_cursor() as cur:
        cur.execute("SELECT to_regclass('pacht.vertrag') IS NULL "
                    "OR has_table_privilege('pacht.vertrag', 'UPDATE') AS ok;")
        return bool(cur.fetchone()["ok"])


def darf_loeschen(db) -> bool:
    """Darf der angemeldete Benutzer Verträge und Pächter endgültig löschen (Core #9: nur ``pacht_verwaltung``)?"""
    with db.get_cursor() as cur:
        cur.execute("SELECT to_regclass('pacht.vertrag') IS NULL "
                    "OR (has_table_privilege('pacht.vertrag', 'DELETE') "
                    "AND has_table_privilege('pacht.partei', 'DELETE')) AS ok;")
        return bool(cur.fetchone()["ok"])


def darf_verwalten(db) -> bool:
    """Darf der angemeldete Benutzer geschützte Einstellungen und die Kataloge der Verwaltung ändern?"""
    with db.get_cursor() as cur:
        cur.execute("SELECT to_regprocedure('pacht.fn_rolle_erlaubt(text)') IS NOT NULL AS da;")
        if not cur.fetchone()["da"]:
            return True  # Datenbank vor Core #9: Rechte wie bisher
        cur.execute("SELECT pacht.fn_rolle_erlaubt('verwaltung') AS ok;")
        return bool(cur.fetchone()["ok"])
