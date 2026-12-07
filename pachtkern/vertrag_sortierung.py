# -*- coding: utf-8 -*-
"""
Sortierung der Vertragsauswahl: nach dem Pächter (Nachname bzw. Firma/Hofname, dann Vorname, dann Vertragsnummer) –
Standard – oder nach der Vertragsnummer. Einstellung „vertraege.sortierung“ in den Stammdaten (Seite „Verträge“).

Gilt für alle Listen, aus denen ein Vertrag gewählt wird: Vertragsliste im Navigator, Auswahllisten in Dialogen
(Zuordnen, Vertragsscan, Gliederung …) und die Auswahl beim Klick in die Karte. Bei Sortierung nach Pächter beginnt
der Anzeigetext mit dem Pächter: „Schulze-Berge, Heinrich – PV-2024-001“.
"""

import re
from typing import Any

KEY_SORTIERUNG = "vertraege.sortierung"
PAECHTER, NUMMER = "PAECHTER", "NUMMER"
SORTIERUNG_TEXT = {PAECHTER: "nach Pächter – Nachname bzw. Firma oder Hofname, dann Vorname",
                   NUMMER: "nach Vertragsnummer"}
_UMLAUTE = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "é": "e", "è": "e"})


def lese_sortierung(db) -> str:
    try:
        with db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_SORTIERUNG,))
            r = cur.fetchone()
    except Exception:  # noqa: BLE001
        return PAECHTER
    return r["wert"] if r and r["wert"] in SORTIERUNG_TEXT else PAECHTER


def speichere_sortierung(db, sortierung: str) -> None:
    if sortierung not in SORTIERUNG_TEXT:
        raise ValueError(f"Unbekannte Sortierung: {sortierung}")
    with db.get_cursor(commit=True) as cur:
        cur.execute("INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s) ON CONFLICT (schluessel) "
                    "DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();", (KEY_SORTIERUNG, sortierung))


def _wort(text) -> str:
    """Vergleichstext nach DIN 5007 (ä wie a, ß wie ss), ohne Groß-/Kleinschreibung."""
    return (text or "").strip().casefold().translate(_UMLAUTE)


def _natuerlich(text) -> tuple:
    """„PV-2024-9“ vor „PV-2024-10“: Zahlen als Zahlen vergleichen."""
    return tuple((0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", _wort(text)))


def namensteile(v: dict[str, Any]) -> tuple[str, str]:
    """(Nachname bzw. Firma/Hofname, Vorname) – aus eigenen Feldern oder aus „Nachname, Vorname“."""
    if "paechter_nachname" in v:
        return v.get("paechter_nachname") or "", v.get("paechter_vorname") or ""
    name, _, vorname = (v.get("paechter_name") or "").partition(", ")
    return name, vorname


def schluessel(v: dict[str, Any], sortierung: str = PAECHTER) -> tuple:
    if sortierung == NUMMER:
        return (_natuerlich(v.get("vertragsnummer")),)
    nachname, vorname = namensteile(v)
    return _wort(nachname), _wort(vorname), _natuerlich(v.get("vertragsnummer"))


def sortieren(vertraege: list[dict[str, Any]], sortierung: str = PAECHTER) -> list[dict[str, Any]]:
    """Stabil sortiert; Einträge desselben Vertrags (z. B. mehrere Lose) bleiben in ihrer Reihenfolge."""
    return sorted(vertraege, key=lambda v: schluessel(v, sortierung))


def auswahl_text(v: dict[str, Any], sortierung: str = PAECHTER) -> str:
    """Anzeigetext in Auswahllisten: zuerst das, wonach sortiert ist."""
    if sortierung == PAECHTER:
        return f"{v.get('paechter_name') or '–'} – {v['vertragsnummer']}"
    return f"{v['vertragsnummer']} – {v.get('paechter_name') or '–'}"
