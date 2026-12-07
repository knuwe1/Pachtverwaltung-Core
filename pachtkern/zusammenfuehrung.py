# -*- coding: utf-8 -*-
"""
Pachtverträge zusammenführen (Issue #27).

Fälschlich einzeln erfasste Verträge desselben Pächters werden in einen Zielvertrag überführt:
Pachtflächen (inkl. Flurstücksbezügen), Fortführungs-Historie und Dokumente wechseln zum
Zielvertrag, die Quellverträge werden anschließend gelöscht – alles in einer Transaktion.

- Vertragsscans (versionierte Arten) werden als ältere Versionen angehängt; die aktive Version
  des Zielvertrags bleibt aktiv (hat er keine, wird der jüngste übernommene Scan aktiv).
- Lagepläne der Quellverträge werden gelöscht (sie passen nicht mehr zum Zielvertrag).
- Je übernommener Pachtfläche entsteht ein Historien-Eintrag VERTRAG_ZUSAMMENFUEHRUNG; die
  besonderen Vereinbarungen des Zielvertrags erhalten einen Vermerk mit den Quellverträgen.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from .db import DatabaseManager, DatenbankUpdateErforderlich, ist_rechtefehler, mit_quelle

EREIGNIS = "VERTRAG_ZUSAMMENFUEHRUNG"
LAGEPLAN = "LAGEPLAN"

#: Identisch mit schema/init/08_vertrag_zusammenfuehrung.sql (ab der ersten Anweisung) – Test prüft die Gleichheit.
SCHEMA_DDL = """
-- Neue Ereignisart im Revisions-Log: Pachtfläche aus einem zusammengeführten Vertrag übernommen
ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_ereignis_typ_check;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_ereignis_typ_check
    CHECK (ereignis_typ IN ('KATASTER_FORTFUEHRUNG', 'NACHTRAG_FLAECHEN_AENDERUNG', 'TEILFLAECHE_ZUSCHNITT',
                            'VERTRAG_ZUSAMMENFUEHRUNG'));
"""


def ensure_schema(db: DatabaseManager) -> None:
    """Ergänzt die Ereignisart in Bestandsinstallationen (nur wenn nötig – ALTER sperrt die Tabelle kurz)."""
    with db.get_cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint
            WHERE conrelid = 'pacht.fortfuehrung_historie'::regclass
              AND conname = 'fortfuehrung_historie_ereignis_typ_check';
            """
        )
        row = cur.fetchone()
        if not row or EREIGNIS not in row["def"]:
            try:
                cur.execute(SCHEMA_DDL)
            except Exception as exc:
                if ist_rechtefehler(exc):
                    raise DatenbankUpdateErforderlich("Ereignisart für das Zusammenführen") from exc
                raise


@dataclass
class Pruefung:
    fehler: list[str] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fehler


class ZusammenfuehrungService:
    def __init__(self, db: DatabaseManager, stammdaten=None):
        self.db = db
        self._schema_ok = False
        # Dateien gelöschter Lagepläne nur über die geprüfte Dokumentablage entfernen (Core #7)
        if stammdaten is None:
            from .dokumente import StammdatenService
            stammdaten = StammdatenService(db)
        self.stammdaten = stammdaten

    def ensure_schema(self):
        if not self._schema_ok:
            ensure_schema(self.db)
            self._schema_ok = True

    # ------------------------------------------------------------------
    # Auswahl & Prüfung
    # ------------------------------------------------------------------
    def kandidaten(self, paechter_id: int) -> list[dict[str, Any]]:
        """Aktuelle Vertragsversionen des Pächters mit Kennzahlen für die Auswahl."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT v.id, v.vertragsnummer, v.status, v.vertragsart, v.pachtbeginn, v.pachtende,
                       v.zahlungsweise, v.pachtzins_pauschal_eur, v.paechter_id, v.vorgänger_vertrag_id,
                       (SELECT COUNT(*) FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = v.id AND pf.aktiv) AS lose,
                       (SELECT COALESCE(SUM(COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2)), 0)
                        FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = v.id AND pf.aktiv) AS flaeche_m2,
                       (SELECT COALESCE(SUM(pf.pachtzins_berechnet_eur), 0)
                        FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = v.id AND pf.aktiv) AS pacht_lose_eur,
                       (SELECT COUNT(*) FROM pacht.dokument d WHERE d.vertrag_id = v.id) AS dokumente
                FROM pacht.vertrag v
                WHERE v.paechter_id = %s
                  AND NOT EXISTS (SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id)
                ORDER BY v.vertragsnummer;
                """,
                (paechter_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def pruefe(self, ziel_id: int, quell_ids: list[int]) -> Pruefung:
        p = Pruefung()
        quell_ids = [q for q in dict.fromkeys(quell_ids) if q != ziel_id]
        if not quell_ids:
            p.fehler.append("Bitte mindestens einen weiteren Vertrag zum Zusammenführen auswählen.")
            return p
        with self.db.get_cursor() as cur:
            self._pruefe(cur, ziel_id, quell_ids, p)
        return p

    def _pruefe(self, cur, ziel_id: int, quell_ids: list[int], p: Pruefung) -> dict[int, dict[str, Any]]:
        ids = [ziel_id] + quell_ids
        cur.execute(
            """
            SELECT v.*, EXISTS (SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id) AS hat_nachfolger
            FROM pacht.vertrag v WHERE v.id = ANY(%s);
            """,
            (ids,),
        )
        vertraege = {r["id"]: dict(r) for r in cur.fetchall()}
        fehlend = [i for i in ids if i not in vertraege]
        if fehlend:
            p.fehler.append(f"Vertrag/Verträge {fehlend} existieren nicht (mehr).")
            return vertraege
        ziel = vertraege[ziel_id]
        for vid in ids:
            v = vertraege[vid]
            if v["paechter_id"] != ziel["paechter_id"]:
                p.fehler.append(f"{v['vertragsnummer']} gehört zu einem anderen Pächter – zusammenführen ist nur "
                                "bei gleichem Pächter möglich.")
            if v["hat_nachfolger"]:
                p.fehler.append(f"{v['vertragsnummer']} ist durch einen Nachtrag abgelöst (keine aktuelle Version).")
        for vid in quell_ids:
            if vertraege[vid]["vorgänger_vertrag_id"]:
                p.fehler.append(f"{vertraege[vid]['vertragsnummer']} hat Vorversionen (Nachträge) – beim Löschen würde "
                                "die Vorversion wieder als aktueller Vertrag erscheinen. Bitte als Zielvertrag wählen "
                                "oder die Versionskette zuerst bereinigen.")
        for feld, titel in (("vertragsart", "Vertragsart"), ("zahlungsweise", "Zahlungsweise"),
                            ("pachtbeginn", "Pachtbeginn"), ("pachtende", "Pachtende"), ("status", "Status")):
            abweichend = sorted({str(vertraege[q][feld]) for q in quell_ids} - {str(ziel[feld])})
            if abweichend:
                p.warnungen.append(f"{titel} weicht ab ({', '.join(abweichend)}); es gilt der Wert des Zielvertrags "
                                   f"({ziel[feld] if ziel[feld] is not None else '–'}).")
        cur.execute(
            """
            SELECT r.flurstueckskennzeichen, COUNT(DISTINCT pf.vertrag_id) AS n
            FROM pacht.pacht_flaeche pf
            JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = pf.id AND r.status_zuordnung = 'AKTIV'
            WHERE pf.vertrag_id = ANY(%s) AND pf.aktiv
            GROUP BY r.flurstueckskennzeichen HAVING COUNT(DISTINCT pf.vertrag_id) > 1;
            """,
            (ids,),
        )
        doppelt = [r["flurstueckskennzeichen"] for r in cur.fetchall()]
        if doppelt:
            p.warnungen.append(f"{len(doppelt)} Flurstück(e) liegen in mehreren der Verträge – bitte Pachtlose nach "
                               "dem Zusammenführen auf Doppelverpachtung prüfen.")
        return vertraege

    @staticmethod
    def pauschal_optionen(vertraege: list[dict[str, Any]],
                          pachtzins_berechnet: bool = True) -> list[tuple[str, Decimal | None]]:
        """
        Auswahl für die Pauschalpacht: Werte der Verträge, Summe, keine (Summe der Pachtlose).
        Ohne Pachtzinsberechnung (Issue #91) ist es die Jahrespacht des Vertrags.
        """
        keine = "Keine Pauschalpacht (Summe der Pachtlose)" if pachtzins_berechnet else "Keine Jahrespacht angeben"
        optionen: list[tuple[str, Decimal | None]] = [(keine, None)]
        werte = [(v["vertragsnummer"], v["pachtzins_pauschal_eur"]) for v in vertraege if v["pachtzins_pauschal_eur"]]
        for nr, wert in werte:
            optionen.append((f"{_eur(wert)} – wie {nr}", Decimal(wert)))
        if len(werte) > 1:
            summe = "Summe der Pauschalbeträge" if pachtzins_berechnet else "Summe der Jahrespachten"
            optionen.append((f"{_eur(sum(Decimal(w) for _, w in werte))} – {summe}",
                             sum(Decimal(w) for _, w in werte)))
        return optionen

    # ------------------------------------------------------------------
    # Zusammenführen
    # ------------------------------------------------------------------
    @mit_quelle("Verträge zusammenführen")
    def fuehre_zusammen(self, ziel_id: int, quell_ids: list[int], pauschalpacht: Decimal | float | None,
                        bearbeiter: str = "") -> dict[str, Any]:
        """Führt die Quellverträge in den Zielvertrag über und löscht sie. Gibt eine Zusammenfassung zurück.
        Ohne Bearbeiter gilt der Anmeldename (wie in den Vorgängen)."""
        from .db import anmeldename

        bearbeiter = bearbeiter or anmeldename() or "Sachbearbeitung (QGIS)"
        self.ensure_schema()
        quell_ids = [q for q in dict.fromkeys(quell_ids) if q != ziel_id]
        alte_dateien: list[str] = []
        with self.db.get_cursor(commit=True) as cur:
            # Sperren in fester Reihenfolge -> keine Verklemmung bei parallelen Vorgängen
            cur.execute("SELECT id FROM pacht.vertrag WHERE id = ANY(%s) ORDER BY id FOR UPDATE;", ([ziel_id] + quell_ids,))
            pruefung = Pruefung()
            if not quell_ids:
                pruefung.fehler.append("Bitte mindestens einen weiteren Vertrag zum Zusammenführen auswählen.")
            vertraege = self._pruefe(cur, ziel_id, quell_ids, pruefung) if quell_ids else {}
            if not pruefung.ok:
                raise ValueError("\n".join(pruefung.fehler))
            ziel = vertraege[ziel_id]

            # 1. Pachtflächen (Flurstücksbezüge hängen an der Fläche und wandern mit)
            cur.execute("SELECT los_bezeichnung FROM pacht.pacht_flaeche WHERE vertrag_id = %s;", (ziel_id,))
            belegt = {r["los_bezeichnung"] for r in cur.fetchall()}
            cur.execute(
                """
                SELECT id, vertrag_id, los_bezeichnung, COALESCE(flaeche_vertrag_m2, flaeche_gis_m2) AS flaeche_m2
                FROM pacht.pacht_flaeche WHERE vertrag_id = ANY(%s) ORDER BY vertrag_id, id;
                """,
                (quell_ids,),
            )
            flaechen = [dict(r) for r in cur.fetchall()]
            for f in flaechen:
                nr = vertraege[f["vertrag_id"]]["vertragsnummer"]
                name = f["los_bezeichnung"]
                if name in belegt:
                    name = f"{name} (aus {nr})"[:100]
                belegt.add(name)
                f["neu"] = name
                cur.execute("UPDATE pacht.pacht_flaeche SET vertrag_id = %s, los_bezeichnung = %s WHERE id = %s;",
                            (ziel_id, name, f["id"]))

            # 2. Fortführungs-Historie
            cur.execute("UPDATE pacht.fortfuehrung_historie SET vertrag_id = %s WHERE vertrag_id = ANY(%s);",
                        (ziel_id, quell_ids))

            # 3. Dokumente: Lagepläne löschen, versionierte Arten anhängen, übrige umhängen
            cur.execute("DELETE FROM pacht.dokument WHERE vertrag_id = ANY(%s) AND dokument_art_code = %s "
                        "RETURNING dateipfad;", (quell_ids, LAGEPLAN))
            geloeschte_plaene = cur.fetchall()
            alte_dateien += [r["dateipfad"] for r in geloeschte_plaene if r["dateipfad"]]
            cur.execute(
                """
                SELECT d.id, d.dokument_art_code, a.versioniert
                FROM pacht.dokument d JOIN pacht.dokument_art a ON a.code = d.dokument_art_code
                WHERE d.vertrag_id = ANY(%s)
                ORDER BY d.dokument_art_code, d.erstellt_am, d.version NULLS LAST, d.id;
                """,
                (quell_ids,),
            )
            dokumente = [dict(r) for r in cur.fetchall()]
            for art in {d["dokument_art_code"] for d in dokumente if d["versioniert"]}:
                docs = [d for d in dokumente if d["dokument_art_code"] == art]
                cur.execute(
                    """
                    SELECT COALESCE(MAX(version), 0) AS max_version, BOOL_OR(ist_aktiv) AS hat_aktive
                    FROM pacht.dokument WHERE vertrag_id = %s AND dokument_art_code = %s;
                    """,
                    (ziel_id, art),
                )
                info = cur.fetchone()
                # erst alle übernommenen Versionen deaktivieren (eindeutige aktive Version je Vertrag/Art)
                cur.execute("UPDATE pacht.dokument SET ist_aktiv = FALSE WHERE id = ANY(%s);", ([d["id"] for d in docs],))
                for i, d in enumerate(docs, start=1):
                    aktiv = not info["hat_aktive"] and i == len(docs)
                    cur.execute("UPDATE pacht.dokument SET vertrag_id = %s, version = %s, ist_aktiv = %s WHERE id = %s;",
                                (ziel_id, info["max_version"] + i, aktiv, d["id"]))
            cur.execute("UPDATE pacht.dokument SET vertrag_id = %s WHERE vertrag_id = ANY(%s);", (ziel_id, quell_ids))
            # Erinnerungen (Issue #84) und Aufgaben (Issue #177) wandern mit, sofern eingerichtet; steht der
            # Zielvertrag schon in der Liste einer Aufgabe, entfällt der Eintrag des Quellvertrags
            cur.execute("SELECT to_regclass('pacht.erinnerung') IS NOT NULL AS erinnerung, "
                        "to_regclass('pacht.aufgabe') IS NOT NULL AS aufgabe;")
            da = cur.fetchone()
            if da["erinnerung"]:
                cur.execute("UPDATE pacht.erinnerung SET vertrag_id = %s WHERE vertrag_id = ANY(%s);",
                            (ziel_id, quell_ids))
            if da["aufgabe"]:
                cur.execute("UPDATE pacht.aufgabe SET vertrag_id = %s WHERE vertrag_id = ANY(%s);",
                            (ziel_id, quell_ids))
                cur.execute(
                    """
                    DELETE FROM pacht.aufgabe_objekt o WHERE o.vertrag_id = ANY(%s) AND EXISTS (
                        SELECT 1 FROM pacht.aufgabe_objekt z WHERE z.aufgabe_id = o.aufgabe_id AND z.vertrag_id = %s);
                    """,
                    (quell_ids, ziel_id),
                )
                cur.execute(
                    """
                    UPDATE pacht.aufgabe_objekt o SET vertrag_id = %s WHERE o.vertrag_id = ANY(%s)
                      AND o.id = (SELECT MIN(x.id) FROM pacht.aufgabe_objekt x
                                  WHERE x.aufgabe_id = o.aufgabe_id AND x.vertrag_id = ANY(%s));
                    """,
                    (ziel_id, quell_ids, quell_ids),
                )
                cur.execute("DELETE FROM pacht.aufgabe_objekt WHERE vertrag_id = ANY(%s);", (quell_ids,))

            # 4. Protokoll je übernommener Pachtfläche
            for f in flaechen:
                cur.execute(
                    """
                    INSERT INTO pacht.fortfuehrung_historie (
                        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
                        differenz_flaeche_m2, bearbeiter, bemerkung
                    ) VALUES (%s, %s, %s, %s, %s, 0, %s, %s);
                    """,
                    (ziel_id, f["id"], EREIGNIS,
                     f"Vertrag {vertraege[f['vertrag_id']]['vertragsnummer']}: {f['los_bezeichnung']}",
                     f"Vertrag {ziel['vertragsnummer']}: {f['neu']}", bearbeiter,
                     "Verträge zusammengeführt (Issue #27)"),
                )

            # 5. Zielvertrag: Vermerk, besondere Vereinbarungen, Pauschalpacht
            nummern = [vertraege[q]["vertragsnummer"] for q in quell_ids]
            teile = [ziel["besondere_vereinbarungen"]] if ziel["besondere_vereinbarungen"] else []
            teile.append(f"Zusammengeführt am {date.today():%d.%m.%Y} aus: {', '.join(nummern)}.")
            teile += [f"Aus {vertraege[q]['vertragsnummer']}: {vertraege[q]['besondere_vereinbarungen']}"
                      for q in quell_ids if vertraege[q]["besondere_vereinbarungen"]]
            cur.execute(
                """
                UPDATE pacht.vertrag
                SET besondere_vereinbarungen = %s, pachtzins_pauschal_eur = %s, aktualisiert_am = NOW()
                WHERE id = %s;
                """,
                ("\n\n".join(teile), pauschalpacht, ziel_id),
            )

            # 6. Quellverträge löschen (es hängt nichts mehr an ihnen). „Vertrag gelöscht“ verlangt laut Katalog eine
            # Begründung – die Aufrufer fragen danach (db.sitzung(grund=…)), sonst lehnt die Datenbank ab (#463)
            cur.execute("DELETE FROM pacht.vertrag WHERE id = ANY(%s);", (quell_ids,))

        # erst nach erfolgreichem Commit: Dateien gelöschter Lagepläne entfernen
        for pfad in alte_dateien:
            self.stammdaten.datei_entfernen(pfad)
        return {
            "ziel": ziel["vertragsnummer"],
            "geloescht": nummern,
            "pachtflaechen": len(flaechen),
            "dokumente": len(dokumente),
            "lageplaene_geloescht": len(geloeschte_plaene),
        }


def _eur(wert) -> str:
    return f"{float(wert):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
