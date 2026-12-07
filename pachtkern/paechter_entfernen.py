# -*- coding: utf-8 -*-
"""
Pächter ohne Vertrag löschen, deaktivieren oder reaktivieren (Issue #259).

Löschen und Deaktivieren setzen voraus, dass der Pächter keinem Vertrag zugeordnet ist – auch keinem beendeten
oder älteren Vertragsstand. Weitere Bezüge werden vorher angezeigt und so behandelt:

- Bewirtschafter von Pachtflächen: das Feld wird geleert (steht im Vorgang des Vertrags),
- Einträge in Aufgabenlisten: entfallen beim Löschen; jede betroffene Aufgabe erhält eine Notiz mit Name und Grund,
- „Keine Doublette“-Markierungen entfallen.

Unveränderliche Aufzeichnungen bleiben vollständig: Der Vorgang des Pächters überdauert ihn; der Trigger der
Vorgänge hält beim Löschen die ganze Zeile (Name, Nr., Anschrift …) als Momentaufnahme fest, und der Vorgang wird
mit Grund abgeschlossen. Bankverbindung und Kontaktdaten (IBAN, SEPA-Mandat, Kassenzeichen, Telefon, E-Mail) hält
das Protokoll seit Core #11 nur als „erfasst“ bzw. „geändert“ fest, nicht ihre Werte. Name und Anschrift bleiben –
die Aufbewahrungspflicht geht vor – bis zum Ablauf der Frist; danach ersetzt pacht.fn_paechter_pseudonymisieren sie
durch „<Partei-Nr.> (gelöscht)“ (Core #11, Vorgabe 10 Jahre ab der Löschung).
"""
from __future__ import annotations

from typing import Any

from .db import DatabaseManager

#: Aktionen im Aktionskatalog der Vorgänge (Begründungspflicht)
AKTION_LOESCHEN = "PAECHTER_GELOESCHT"
AKTION_AKTIV = "PAECHTER_AKTIV"

LOESCHEN = "LOESCHEN"
DEAKTIVIEREN = "DEAKTIVIEREN"


def _name(r: dict) -> str:
    return r["nachname_oder_firma"] + (f", {r['vorname']}" if r.get("vorname") else "")


class PaechterEntfernenService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    # --- Prüfen ----------------------------------------------------------------
    def bezuege(self, partei_ids: list[int]) -> dict[int, dict[str, Any]]:
        """Je Pächter: name, partei_nr, aktiv, vertraege (Nummern, alle Stände), bewirtschafter (Pachtflächen als
        Text), aufgaben (Titel der Aufgabenlisten)."""
        ids = sorted({int(i) for i in partei_ids})
        if not ids:
            return {}
        with self.db.get_cursor() as cur:
            cur.execute("SELECT id, partei_nr, nachname_oder_firma, vorname, aktiv FROM pacht.partei "
                        "WHERE id = ANY(%s) ORDER BY nachname_oder_firma, vorname;", (ids,))
            erg = {r["id"]: {"id": r["id"], "name": _name(r), "partei_nr": r["partei_nr"], "aktiv": r["aktiv"],
                             "vertraege": [], "bewirtschafter": [], "aufgaben": []} for r in cur.fetchall()}
            cur.execute("SELECT paechter_id AS pid, vertragsnummer || CASE WHEN version > 1 THEN ' (Version ' "
                        "|| version || ')' ELSE '' END AS t FROM pacht.vertrag WHERE paechter_id = ANY(%s) "
                        "ORDER BY vertragsnummer, version;", (ids,))
            for r in cur.fetchall():
                erg[r["pid"]]["vertraege"].append(r["t"])
            cur.execute("SELECT f.bewirtschafter_partei_id AS pid, v.vertragsnummer || ' – ' || f.los_bezeichnung AS t "
                        "FROM pacht.pacht_flaeche f JOIN pacht.vertrag v ON v.id = f.vertrag_id "
                        "WHERE f.bewirtschafter_partei_id = ANY(%s) ORDER BY 2;", (ids,))
            for r in cur.fetchall():
                erg[r["pid"]]["bewirtschafter"].append(r["t"])
            cur.execute("SELECT o.partei_id AS pid, a.titel AS t FROM pacht.aufgabe_objekt o "
                        "JOIN pacht.aufgabe a ON a.id = o.aufgabe_id WHERE o.partei_id = ANY(%s) ORDER BY a.titel;",
                        (ids,))
            for r in cur.fetchall():
                erg[r["pid"]]["aufgaben"].append(r["t"])
        return erg

    def mit_vertrag(self, partei_ids: list[int]) -> dict[int, dict[str, Any]]:
        """Pächter, die (noch) einem Vertrag zugeordnet sind und daher weder gelöscht noch deaktiviert werden dürfen."""
        return {i: b for i, b in self.bezuege(partei_ids).items() if b["vertraege"]}

    def grund_pflicht(self, aktion: str) -> bool:
        """Begründung laut Aktionskatalog Pflicht (ohne Vorgänge: nein)."""
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT begruendung FROM pacht.vorgang_aktionsart WHERE code = %s;",
                            (AKTION_LOESCHEN if aktion == LOESCHEN else AKTION_AKTIV,))
                r = cur.fetchone()
            return bool(r) and r["begruendung"] == "PFLICHT"
        except Exception:  # noqa: BLE001
            return False

    def _vorbereiten(self, cur, ids: list[int], aktion: str, grund: str) -> dict[int, dict]:
        if not ids:
            raise ValueError("Bitte mindestens einen Pächter wählen.")
        if not (grund or "").strip() and self.grund_pflicht(aktion):
            raise ValueError("Bitte eine Begründung angeben.")
        cur.execute("SELECT id, partei_nr, nachname_oder_firma, vorname, aktiv FROM pacht.partei "
                    "WHERE id = ANY(%s) ORDER BY id FOR UPDATE;", (ids,))
        parteien = {r["id"]: dict(r, name=_name(r)) for r in cur.fetchall()}
        if len(parteien) != len(ids):
            raise ValueError("Mindestens ein Pächter existiert nicht mehr.")
        cur.execute("SELECT p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS name, "
                    "string_agg(DISTINCT v.vertragsnummer, ', ') AS nr FROM pacht.vertrag v "
                    "JOIN pacht.partei p ON p.id = v.paechter_id WHERE v.paechter_id = ANY(%s) GROUP BY 1 ORDER BY 1;",
                    (ids,))
        belegt = cur.fetchall()
        if belegt:
            raise ValueError("Diese Pächter sind noch Verträgen zugeordnet und bleiben bestehen:\n"
                             + "\n".join(f"• {r['name']}: {r['nr']}" for r in belegt))
        return parteien

    # --- Ausführen -------------------------------------------------------------
    def deaktivieren(self, partei_ids: list[int], grund: str = "", bearbeiter: str = "") -> int:
        """Vertragslose Pächter deaktivieren; liefert die Zahl der geänderten Pächter."""
        ids = sorted({int(i) for i in partei_ids})
        with self.db.sitzung(grund=grund, quelle="Pächter deaktivieren"):
            with self.db.get_cursor(commit=True) as cur:
                self._vorbereiten(cur, ids, DEAKTIVIEREN, grund)
                cur.execute("UPDATE pacht.partei SET aktiv = FALSE, aktualisiert_am = NOW() "
                            "WHERE id = ANY(%s) AND aktiv;", (ids,))
                return cur.rowcount

    def reaktivieren(self, partei_ids: list[int], grund: str = "", bearbeiter: str = "") -> int:
        """Deaktivierte Pächter wieder aktivieren; liefert die Zahl der geänderten Pächter."""
        ids = sorted({int(i) for i in partei_ids})
        if not ids:
            raise ValueError("Bitte mindestens einen Pächter wählen.")
        if not (grund or "").strip() and self.grund_pflicht(DEAKTIVIEREN):
            raise ValueError("Bitte eine Begründung angeben.")
        with self.db.sitzung(grund=grund, quelle="Pächter reaktivieren"):
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("UPDATE pacht.partei SET aktiv = TRUE, aktualisiert_am = NOW() "
                            "WHERE id = ANY(%s) AND NOT aktiv;", (ids,))
                return cur.rowcount

    def loeschen(self, partei_ids: list[int], grund: str = "", bearbeiter: str = "") -> dict[str, Any]:
        """Vertragslose Pächter löschen (eine Transaktion). Liefert namen, bewirtschafter (geleerte Pachtflächen),
        aufgaben (Zahl der Aufgaben mit Notiz)."""
        ids = sorted({int(i) for i in partei_ids})
        grund = (grund or "").strip()
        with self.db.sitzung(grund=grund, quelle="Pächter löschen"):
            with self.db.get_cursor(commit=True) as cur:
                parteien = self._vorbereiten(cur, ids, LOESCHEN, grund)
                cur.execute("UPDATE pacht.pacht_flaeche SET bewirtschafter_partei_id = NULL "
                            "WHERE bewirtschafter_partei_id = ANY(%s);", (ids,))
                bewirtschafter = cur.rowcount
                # Aufgabenlisten: Eintrag entfällt mit dem Pächter – die Aufgabe behält eine Notiz
                cur.execute("SELECT aufgabe_id, partei_id FROM pacht.aufgabe_objekt WHERE partei_id = ANY(%s) "
                            "ORDER BY aufgabe_id, partei_id;", (ids,))
                eintraege = cur.fetchall()
                for e in eintraege:
                    p = parteien[e["partei_id"]]
                    cur.execute("INSERT INTO pacht.aufgabe_notiz (aufgabe_id, text, erstellt_von) "
                                "VALUES (%s, %s, COALESCE(NULLIF(%s, ''), session_user));",
                                (e["aufgabe_id"], f"Pächter {p['name']} ({p['partei_nr'] or p['id']}) gelöscht und aus "
                                                  "der Liste entfernt" + (f" – {grund}" if grund else ""), bearbeiter or ""))
                cur.execute("DELETE FROM pacht.partei WHERE id = ANY(%s);", (ids,))
                cur.execute("SELECT to_regclass('pacht.vorgang') IS NOT NULL AS da;")
                if cur.fetchone()["da"]:
                    cur.execute("UPDATE pacht.vorgang SET abschlussgrund = %s, abgeschlossen_am = COALESCE("
                                "abgeschlossen_am, clock_timestamp()) WHERE objekt_art = 'PAECHTER' "
                                "AND objekt_schluessel = ANY(%s);",
                                ("Pächter gelöscht" + (f": {grund}" if grund else ""), [str(i) for i in ids]))
        return {"namen": [parteien[i]["name"] for i in ids], "bewirtschafter": bewirtschafter,
                "aufgaben": len({e["aufgabe_id"] for e in eintraege})}
