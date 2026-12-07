# -*- coding: utf-8 -*-
"""
Aufgaben (Issue #177; löst die Erinnerungen aus Issue #84 ab).

Eine Aufgabe ist frei (ohne Bezug), hängt an einem Vertrag (frühere Erinnerung; Fälligkeit dann auch relativ zu
Pachtende bzw. Ablauf der Kündigungsfrist) oder hat eine **Checkliste** von Bezugsobjekten (Verträge, Pächter,
Pachtlose), die je Objekt abgehakt werden. Die Abfrage, aus der die Liste entstand, kann gespeichert werden
(Teil 4): Bei einer Wiederholung wird sie neu ermittelt.

- Fälligkeit: festes Datum, relativ zum Vertrag oder ohne Termin; die View v_aufgabe berechnet das wirksame
  Datum. Im Tab Aufgaben erscheint eine offene Aufgabe ab „Fällig am − Vorlauf“ (ohne Termin: sofort).
- Status: offen, in Arbeit, zurückgestellt (laufend) bzw. erledigt, verworfen (abgeschlossen). Beim Erledigen einer
  wiederkehrenden Aufgabe wird die nächste angelegt (Serie über vorgaenger_id); Verwerfen beendet die Serie.
- Zuständig: Name aus der Bearbeiterliste (Stammdaten „Ersteller“, mit Anmeldename für „meine Aufgaben“).
- Bestehende Erinnerungen werden einmalig übernommen (erinnerung_id), ebenso Vorschläge und Standard-Vorlauf.

Die DDL steht identisch in schema/init/17_aufgaben.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).
"""

import calendar
from datetime import date
import getpass
import hashlib
import json
from typing import Any

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)

SCHEMA_DDL = """
-- Bearbeiter: Anmeldename für „meine Aufgaben“
ALTER TABLE pacht.ersteller ADD COLUMN IF NOT EXISTS anmeldename VARCHAR(100);

CREATE TABLE IF NOT EXISTS pacht.aufgabe (
    id                  SERIAL PRIMARY KEY,
    titel               VARCHAR(255) NOT NULL,
    beschreibung        TEXT,
    kategorie           VARCHAR(100),
    prioritaet          VARCHAR(10) NOT NULL DEFAULT 'NORMAL' CHECK (prioritaet IN ('NIEDRIG', 'NORMAL', 'HOCH')),
    status              VARCHAR(20) NOT NULL DEFAULT 'OFFEN'
                        CHECK (status IN ('OFFEN', 'IN_ARBEIT', 'ZURUECKGESTELLT', 'ERLEDIGT', 'VERWORFEN')),
    zustaendig          VARCHAR(255),
    vertrag_id          INTEGER REFERENCES pacht.vertrag(id) ON DELETE CASCADE,  -- Aufgabe am Vertrag
    bezug               VARCHAR(20) NOT NULL DEFAULT 'FEST'
                        CHECK (bezug IN ('FEST', 'PACHTENDE', 'KUENDIGUNG', 'OHNE')),
    faellig_am          DATE,                              -- bei bezug = FEST
    versatz_monate      INTEGER NOT NULL DEFAULT 0 CHECK (versatz_monate >= 0),
    vorlauf_tage        INTEGER NOT NULL DEFAULT 14 CHECK (vorlauf_tage >= 0),
    wiederholung        VARCHAR(20) NOT NULL DEFAULT 'EINMALIG'
                        CHECK (wiederholung IN ('EINMALIG', 'JAEHRLICH', 'HALBJAEHRLICH', 'VIERTELJAEHRLICH',
                                                'MONATLICH', 'JAHRE')),
    wiederholung_jahre  INTEGER CHECK (wiederholung_jahre IS NULL OR wiederholung_jahre >= 1),
    abfrage             JSONB,                             -- gespeicherte Auswahl der Bezugsobjekte
    liste_ermittelt_am  TIMESTAMPTZ,                       -- Checkliste zuletzt aus der Abfrage ermittelt
    vorgaenger_id       INTEGER REFERENCES pacht.aufgabe(id) ON DELETE SET NULL,  -- Serie (Wiederholung)
    erledigt_am         TIMESTAMPTZ,
    erledigt_von        VARCHAR(100),
    erledigt_notiz      TEXT,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geaendert_am        TIMESTAMPTZ,
    geaendert_von       VARCHAR(100),
    erinnerung_id       INTEGER UNIQUE,                    -- übernommen aus pacht.erinnerung (Issue #84)
    CHECK (bezug <> 'FEST' OR faellig_am IS NOT NULL),
    CHECK (bezug NOT IN ('PACHTENDE', 'KUENDIGUNG') OR vertrag_id IS NOT NULL),
    CHECK ((status IN ('ERLEDIGT', 'VERWORFEN')) = (erledigt_am IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_vertrag ON pacht.aufgabe (vertrag_id);
CREATE INDEX IF NOT EXISTS idx_aufgabe_offen ON pacht.aufgabe (status) WHERE erledigt_am IS NULL;

COMMENT ON TABLE pacht.aufgabe IS
'Aufgaben: frei, am Vertrag (fest oder relativ zu Pachtende/Kündigungsfrist) oder mit Checkliste von Objekten.';

-- Bezugsobjekte (Checkliste): genau ein Vertrag, Pächter oder Pachtlos je Zeile
CREATE TABLE IF NOT EXISTS pacht.aufgabe_objekt (
    id                  SERIAL PRIMARY KEY,
    aufgabe_id          INTEGER NOT NULL REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    vertrag_id          INTEGER REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    partei_id           INTEGER REFERENCES pacht.partei(id) ON DELETE CASCADE,
    pacht_flaeche_id    INTEGER REFERENCES pacht.pacht_flaeche(id) ON DELETE CASCADE,
    bezeichnung         VARCHAR(255) NOT NULL,             -- Anzeige beim Übernehmen
    position            INTEGER NOT NULL DEFAULT 0,
    erledigt            BOOLEAN NOT NULL DEFAULT FALSE,
    erledigt_am         TIMESTAMPTZ,
    erledigt_von        VARCHAR(100),
    notiz               TEXT,
    CHECK (num_nonnulls(vertrag_id, partei_id, pacht_flaeche_id) = 1)
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_objekt_aufgabe ON pacht.aufgabe_objekt (aufgabe_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_vertrag
    ON pacht.aufgabe_objekt (aufgabe_id, vertrag_id) WHERE vertrag_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_partei
    ON pacht.aufgabe_objekt (aufgabe_id, partei_id) WHERE partei_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_aufgabe_objekt_pachtlos
    ON pacht.aufgabe_objekt (aufgabe_id, pacht_flaeche_id) WHERE pacht_flaeche_id IS NOT NULL;

-- Notizen (Verlauf) je Aufgabe
CREATE TABLE IF NOT EXISTS pacht.aufgabe_notiz (
    id                  SERIAL PRIMARY KEY,
    aufgabe_id          INTEGER NOT NULL REFERENCES pacht.aufgabe(id) ON DELETE CASCADE,
    text                TEXT NOT NULL,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_aufgabe_notiz_aufgabe ON pacht.aufgabe_notiz (aufgabe_id);

-- Wirksames Fälligkeitsdatum (relative Aufgaben folgen dem Vertrag), Vertrag und Fortschritt der Checkliste
CREATE OR REPLACE VIEW pacht.v_aufgabe AS
SELECT
    a.*,
    v.vertragsnummer,
    v.status AS vertragsstatus,
    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
    CASE a.bezug
        WHEN 'FEST' THEN a.faellig_am
        WHEN 'PACHTENDE' THEN (v.pachtende - make_interval(months => a.versatz_monate))::date
        WHEN 'KUENDIGUNG' THEN
            (v.pachtende - make_interval(months => v.kuendigungsfrist_monate + a.versatz_monate))::date
    END AS faellig,
    COALESCE(o.anzahl, 0) AS objekte_anzahl,
    COALESCE(o.erledigt, 0) AS objekte_erledigt
FROM pacht.aufgabe a
LEFT JOIN pacht.vertrag v ON v.id = a.vertrag_id
LEFT JOIN pacht.partei p ON p.id = v.paechter_id
LEFT JOIN (
    SELECT aufgabe_id, COUNT(*)::int AS anzahl, COUNT(*) FILTER (WHERE erledigt)::int AS erledigt
    FROM pacht.aufgabe_objekt GROUP BY aufgabe_id
) o ON o.aufgabe_id = a.id;

-- Stammdaten: Vorschläge für Titel, Kategorien und Standard-Vorlauf (aus den Erinnerungen, sonst Vorgaben)
INSERT INTO pacht.einstellung (schluessel, wert)
SELECT 'aufgabe.vorschlaege', COALESCE(
    (SELECT wert FROM pacht.einstellung WHERE schluessel = 'erinnerung.vorschlaege'),
    '["Pachtzins prüfen", "Kündigungsfrist prüfen", "Vertragsverlängerung prüfen", "Auflagen kontrollieren", "Flächenbegehung"]')
ON CONFLICT (schluessel) DO NOTHING;
INSERT INTO pacht.einstellung (schluessel, wert)
SELECT 'aufgabe.vorlauf_tage', COALESCE(
    (SELECT wert FROM pacht.einstellung WHERE schluessel = 'erinnerung.vorlauf_tage'), '14')
ON CONFLICT (schluessel) DO NOTHING;
INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('aufgabe.kategorien', '["Fristen", "Kontrolle", "Pachtzins", "Verwaltung"]')
ON CONFLICT (schluessel) DO NOTHING;

-- Erinnerungen (Issue #84) einmalig als Aufgaben übernehmen
DO $$
BEGIN
    IF to_regclass('pacht.erinnerung') IS NOT NULL THEN
        INSERT INTO pacht.aufgabe (titel, beschreibung, status, zustaendig, vertrag_id, bezug, faellig_am,
            versatz_monate, vorlauf_tage, wiederholung, wiederholung_jahre, erledigt_am, erledigt_von,
            erledigt_notiz, erstellt_am, erstellt_von, erinnerung_id)
        SELECT e.betreff, e.bemerkung, CASE WHEN e.erledigt_am IS NULL THEN 'OFFEN' ELSE 'ERLEDIGT' END,
            e.zustaendig, e.vertrag_id, e.bezug, e.faellig_am, e.versatz_monate, e.vorlauf_tage, e.wiederholung,
            e.wiederholung_jahre, e.erledigt_am, e.erledigt_von, e.erledigt_notiz, e.erstellt_am, e.erstellt_von,
            e.id
        FROM pacht.erinnerung e
        WHERE NOT EXISTS (SELECT 1 FROM pacht.aufgabe a WHERE a.erinnerung_id = e.id)
        ORDER BY e.id;
    END IF;
END $$;
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.aufgaben"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

KEY_VORSCHLAEGE = "aufgabe.vorschlaege"
KEY_VORLAUF = "aufgabe.vorlauf_tage"
KEY_KATEGORIEN = "aufgabe.kategorien"

FEST, PACHTENDE, KUENDIGUNG, OHNE = "FEST", "PACHTENDE", "KUENDIGUNG", "OHNE"
BEZUG_TEXT = {FEST: "festes Datum", PACHTENDE: "vor Pachtende", KUENDIGUNG: "vor Ablauf der Kündigungsfrist",
              OHNE: "ohne Termin"}
EINMALIG, JAEHRLICH, HALBJAEHRLICH, VIERTELJAEHRLICH, MONATLICH, JAHRE = (
    "EINMALIG", "JAEHRLICH", "HALBJAEHRLICH", "VIERTELJAEHRLICH", "MONATLICH", "JAHRE")
WIEDERHOLUNG_TEXT = {
    EINMALIG: "einmalig", JAEHRLICH: "jährlich", HALBJAEHRLICH: "halbjährlich",
    VIERTELJAEHRLICH: "vierteljährlich", MONATLICH: "monatlich", JAHRE: "alle n Jahre",
}
OFFEN, IN_ARBEIT, ZURUECKGESTELLT, ERLEDIGT, VERWORFEN = (
    "OFFEN", "IN_ARBEIT", "ZURUECKGESTELLT", "ERLEDIGT", "VERWORFEN")
STATUS_TEXT = {OFFEN: "offen", IN_ARBEIT: "in Arbeit", ZURUECKGESTELLT: "zurückgestellt", ERLEDIGT: "erledigt",
               VERWORFEN: "verworfen"}
LAUFEND = (OFFEN, IN_ARBEIT, ZURUECKGESTELLT)
ABGESCHLOSSEN = (ERLEDIGT, VERWORFEN)
NIEDRIG, NORMAL, HOCH = "NIEDRIG", "NORMAL", "HOCH"
PRIORITAET_TEXT = {HOCH: "hoch", NORMAL: "normal", NIEDRIG: "niedrig"}
#: Bezugsobjekte der Checkliste: Art -> Spalte in pacht.aufgabe_objekt
VERTRAG, PAECHTER, PACHTLOS = "VERTRAG", "PAECHTER", "PACHTLOS"
OBJEKT_SPALTE = {VERTRAG: "vertrag_id", PAECHTER: "partei_id", PACHTLOS: "pacht_flaeche_id"}
OBJEKT_TEXT = {VERTRAG: "Vertrag", PAECHTER: "Pächter", PACHTLOS: "Pachtlos"}
#: Aufgaben an Verträgen mit diesem Status werden im Tab Aufgaben nicht ausgewertet
INAKTIVE_VERTRAGSSTATUS = ("ABGELAUFEN", "GEKUENDIGT")


def plus_monate(d: date, monate: int) -> date:
    """Datum + Monate; der Tag wird auf das Monatsende begrenzt (31.01. + 1 Monat = 28./29.02.)."""
    m = d.month - 1 + monate
    jahr, monat = d.year + m // 12, m % 12 + 1
    return date(jahr, monat, min(d.day, calendar.monthrange(jahr, monat)[1]))


def naechste_faelligkeit(faellig: date, wiederholung: str, jahre: int | None = None) -> date | None:
    monate = {JAEHRLICH: 12, HALBJAEHRLICH: 6, VIERTELJAEHRLICH: 3, MONATLICH: 1,
              JAHRE: 12 * (jahre or 1)}.get(wiederholung)
    return plus_monate(faellig, monate) if monate else None


def wiederholung_text(a: dict) -> str:
    if a.get("wiederholung") == JAHRE:
        return f"alle {a.get('wiederholung_jahre') or 1} Jahre"
    return WIEDERHOLUNG_TEXT.get(a.get("wiederholung"), "")


def bezug_text(a: dict) -> str:
    """Zusatz zur Fälligkeit relativer Aufgaben („3 Monate vor Pachtende“); sonst leer."""
    if a.get("bezug") == PACHTENDE:
        return f"{a.get('versatz_monate') or 0} Monate vor Pachtende"
    if a.get("bezug") == KUENDIGUNG:
        n = a.get("versatz_monate") or 0
        return "vor Ablauf der Kündigungsfrist" + (f" (−{n} Monate)" if n else "")
    return ""


def bezug_kurz(a: dict) -> str:
    """Wofür die Aufgabe ist: Vertragsnummer, „12 Objekte“ oder leer (frei)."""
    teile = []
    if a.get("vertragsnummer"):
        teile.append(str(a["vertragsnummer"]))
    n = int(a.get("objekte_anzahl") or 0)
    if n:
        erledigt = int(a.get("objekte_erledigt") or 0)
        teile.append(f"{n} Objekt{'e' if n != 1 else ''}" + (f" ({erledigt} erledigt)" if erledigt else ""))
    return ", ".join(teile)


def objekte_text(art: str, n: int) -> str:
    """„12 Verträge“, „1 Pächter“, „3 Pachtlose“."""
    einzahl, mehrzahl = {VERTRAG: ("Vertrag", "Verträge"), PAECHTER: ("Pächter", "Pächter"),
                         PACHTLOS: ("Pachtlos", "Pachtlose")}[art]
    return f"{n} {einzahl if n == 1 else mehrzahl}"


def fortschritt_text(a: dict) -> str:
    n = int(a.get("objekte_anzahl") or 0)
    return f"{int(a.get('objekte_erledigt') or 0)}/{n}" if n else ""


def anmeldename() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 – kein Benutzername ermittelbar
        return ""


class AufgabenService:
    """Aufgaben anlegen, auswerten, erledigen, verschieben; Checkliste und Notizen."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._schema_ok = False

    # ------------------------------------------------------------------
    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        if self._schema_ok and not erzwingen:
            return
        if not erzwingen and self.schema_aktuell():
            self._schema_ok = True
            return
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(SCHEMA_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA, SCHEMA_STAND)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Aufgaben") from exc
            raise
        self._schema_ok = True

    # --- Stammdaten -----------------------------------------------------
    def einstellungen(self) -> dict[str, Any]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT schluessel, wert FROM pacht.einstellung WHERE schluessel = ANY(%s);",
                        ([KEY_VORSCHLAEGE, KEY_VORLAUF, KEY_KATEGORIEN],))
            werte = {r["schluessel"]: r["wert"] for r in cur.fetchall()}

        def liste(key):
            try:
                return [str(v) for v in json.loads(werte.get(key) or "[]")]
            except ValueError:
                return []

        try:
            vorlauf = max(0, int(werte.get(KEY_VORLAUF) or 14))
        except ValueError:
            vorlauf = 14
        return {"vorschlaege": liste(KEY_VORSCHLAEGE), "kategorien": liste(KEY_KATEGORIEN), "vorlauf_tage": vorlauf}

    def set_einstellungen(self, vorschlaege: list[str], vorlauf_tage: int, kategorien: list[str] | None = None) -> None:
        if vorlauf_tage < 0:
            raise ValueError("Der Vorlauf kann nicht negativ sein.")

        def bereinigt(werte):
            out = []
            for v in werte or []:
                v = (v or "").strip()
                if v and v not in out:
                    out.append(v)
            return out

        paare = [(KEY_VORSCHLAEGE, json.dumps(bereinigt(vorschlaege), ensure_ascii=False)),
                 (KEY_VORLAUF, str(int(vorlauf_tage)))]
        if kategorien is not None:
            paare.append((KEY_KATEGORIEN, json.dumps(bereinigt(kategorien), ensure_ascii=False)))
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            for k, w in paare:
                cur.execute(
                    """
                    INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s)
                    ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();
                    """,
                    (k, w),
                )

    def bearbeiter(self) -> list[dict[str, Any]]:
        """Aktive Bearbeiter (Stammdaten „Ersteller“) mit Name und Anmeldename."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT id, name, dienststelle, anmeldename FROM pacht.ersteller WHERE aktiv "
                        "ORDER BY ist_standard DESC, name;")
            return [dict(r) for r in cur.fetchall()]

    def ich(self, login: str | None = None) -> str | None:
        """Name des Bearbeiters, dessen Anmeldename zum angemeldeten Benutzer passt (ohne Groß-/Kleinschreibung)."""
        login = (login if login is not None else anmeldename()).strip().casefold()
        if not login:
            return None
        return next((b["name"] for b in self.bearbeiter()
                     if (b.get("anmeldename") or "").strip().casefold() == login), None)

    # --- Lesen ----------------------------------------------------------
    def get(self, aufgabe_id: int) -> dict[str, Any] | None:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.v_aufgabe WHERE id = %s;", (aufgabe_id,))
            r = cur.fetchone()
        return dict(r) if r else None

    def liste(self, mit_abgeschlossenen: bool = False, vertrag_id: int | None = None,
              zustaendig: str | None = None, status: str | None = None, kategorie: str | None = None,
              prioritaet: str | None = None, nur_abgeschlossene: bool = False) -> list[dict[str, Any]]:
        """
        Aufgaben nach Filter; `vertrag_id`: am Vertrag oder mit dem Vertrag (bzw. seinem Pächter oder einem seiner
        Pachtlose) in der Checkliste; `zustaendig`/`kategorie` "" = ohne Angabe. Laufende zuerst, nach Fälligkeit;
        `nur_abgeschlossene`: zuletzt abgeschlossene zuerst.
        """
        self.ensure_schema()
        bedingungen, werte = ["TRUE"], []
        if nur_abgeschlossene:
            bedingungen.append("a.erledigt_am IS NOT NULL")
        elif not mit_abgeschlossenen:
            bedingungen.append("a.erledigt_am IS NULL")
        if prioritaet:
            bedingungen.append("a.prioritaet = %s")
            werte.append(prioritaet)
        if vertrag_id is not None:
            bedingungen.append(
                """(a.vertrag_id = %s OR EXISTS (
                    SELECT 1 FROM pacht.aufgabe_objekt o
                    LEFT JOIN pacht.pacht_flaeche pf ON pf.id = o.pacht_flaeche_id
                    WHERE o.aufgabe_id = a.id AND (o.vertrag_id = %s OR pf.vertrag_id = %s
                          OR o.partei_id = (SELECT paechter_id FROM pacht.vertrag WHERE id = %s))))""")
            werte += [vertrag_id] * 4
        if zustaendig is not None:
            bedingungen.append("COALESCE(a.zustaendig, '') = %s")
            werte.append(zustaendig)
        if status:
            bedingungen.append("a.status = %s")
            werte.append(status)
        if kategorie is not None:
            bedingungen.append("COALESCE(a.kategorie, '') = %s")
            werte.append(kategorie)
        with self.db.get_cursor() as cur:
            cur.execute(
                f"""
                SELECT a.*, (a.faellig - CURRENT_DATE) AS rest_tage FROM pacht.v_aufgabe a
                WHERE {' AND '.join(bedingungen)}
                ORDER BY (a.erledigt_am IS NOT NULL), {'a.erledigt_am DESC, ' if nur_abgeschlossene else ''}
                         a.faellig NULLS LAST,
                         CASE a.prioritaet WHEN 'HOCH' THEN 0 WHEN 'NORMAL' THEN 1 ELSE 2 END, a.id;
                """,
                werte,
            )
            return [dict(r) for r in cur.fetchall()]

    def list_fuer_vertrag(self, vertrag_id: int, mit_erledigten: bool = False) -> list[dict[str, Any]]:
        return self.liste(mit_abgeschlossenen=mit_erledigten, vertrag_id=vertrag_id)

    def list_faellig(self, stichtag: date | None = None) -> list[dict[str, Any]]:
        """
        Laufende Aufgaben, deren Anzeigebeginn (Fällig am − Vorlauf) erreicht ist, und laufende ohne Termin;
        zurückgestellte erst ab Fälligkeit. Aufgaben an abgelaufenen/gekündigten Verträgen nicht. Überfällige zuerst.
        """
        self.ensure_schema()
        tag = stichtag or date.today()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT *, (faellig - %s::date) AS rest_tage FROM pacht.v_aufgabe
                WHERE erledigt_am IS NULL
                  AND (faellig IS NULL AND bezug = 'OHNE'
                       OR faellig - CASE WHEN status = 'ZURUECKGESTELLT' THEN 0 ELSE vorlauf_tage END <= %s::date)
                  AND (vertrag_id IS NULL OR COALESCE(vertragsstatus, '') <> ALL(%s))
                ORDER BY faellig NULLS LAST, CASE prioritaet WHEN 'HOCH' THEN 0 WHEN 'NORMAL' THEN 1 ELSE 2 END, id;
                """,
                (tag, tag, list(INAKTIVE_VERTRAGSSTATUS)),
            )
            return [dict(r) for r in cur.fetchall()]

    def faellige_je_vertrag(self, stichtag: date | None = None) -> dict[int, int]:
        """Fällige Aufgaben am Vertrag (für 🔔 in der Vertragsliste)."""
        anzahl: dict[int, int] = {}
        for a in self.list_faellig(stichtag):
            if a.get("vertrag_id"):
                anzahl[a["vertrag_id"]] = anzahl.get(a["vertrag_id"], 0) + 1
        return anzahl

    def vertrag_info(self, vertrag_id: int) -> dict[str, Any] | None:
        """Angaben für relative Fälligkeiten: Nummer, Pächter, Pachtende, Kündigungsfrist."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT v.id, v.vertragsnummer, v.pachtende, v.kuendigungsfrist_monate,
                       p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name
                FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id WHERE v.id = %s;
                """,
                (vertrag_id,),
            )
            r = cur.fetchone()
        return dict(r) if r else None

    def zustaendige(self) -> list[str]:
        """Alle in Aufgaben verwendeten Zuständigen (für Filter)."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT DISTINCT zustaendig FROM pacht.aufgabe WHERE zustaendig IS NOT NULL ORDER BY 1;")
            return [r["zustaendig"] for r in cur.fetchall()]

    # --- Schreiben ------------------------------------------------------
    def speichern(self, daten: dict[str, Any], bearbeiter: str = "") -> int:
        """Legt eine Aufgabe an (ohne id) oder ändert sie. Prüft Pflichtangaben und relative Bezüge."""
        self.ensure_schema()
        a = {
            "id": daten.get("id"),
            "vertrag_id": daten.get("vertrag_id") or None,
            "titel": (daten.get("titel") or "").strip(),
            "beschreibung": (daten.get("beschreibung") or "").strip() or None,
            "kategorie": (daten.get("kategorie") or "").strip() or None,
            "prioritaet": daten.get("prioritaet") or NORMAL,
            "status": daten.get("status") or OFFEN,
            "zustaendig": (daten.get("zustaendig") or "").strip() or None,
            "bezug": daten.get("bezug") or FEST,
            "faellig_am": daten.get("faellig_am"),
            "versatz_monate": int(daten.get("versatz_monate") or 0),
            "vorlauf_tage": int(daten.get("vorlauf_tage") if daten.get("vorlauf_tage") is not None else 14),
            "wiederholung": daten.get("wiederholung") or EINMALIG,
            "wiederholung_jahre": daten.get("wiederholung_jahre"),
            "bearbeiter": bearbeiter or None,
        }
        if not a["titel"]:
            raise ValueError("Bitte einen Titel angeben.")
        if a["bezug"] not in BEZUG_TEXT:
            raise ValueError(f"Unbekannte Fälligkeit: {a['bezug']}")
        if a["wiederholung"] not in WIEDERHOLUNG_TEXT:
            raise ValueError(f"Unbekannte Wiederholung: {a['wiederholung']}")
        if a["prioritaet"] not in PRIORITAET_TEXT:
            raise ValueError(f"Unbekannte Priorität: {a['prioritaet']}")
        if a["status"] not in LAUFEND:
            raise ValueError("Erledigen bzw. Verwerfen bitte über „Erledigt …“ bzw. „Verwerfen …“.")
        if a["bezug"] == FEST:
            if not isinstance(a["faellig_am"], date):
                raise ValueError("Bitte das Fälligkeitsdatum angeben.")
        elif a["bezug"] == OHNE:
            a["faellig_am"] = None
            if a["wiederholung"] != EINMALIG:
                raise ValueError("Eine Aufgabe ohne Termin kann nicht wiederkehren – bitte ein Datum wählen.")
        else:
            a["faellig_am"] = None
            if not a["vertrag_id"]:
                raise ValueError("Eine Fälligkeit relativ zum Pachtende braucht einen Vertrag.")
            if a["wiederholung"] != EINMALIG:
                raise ValueError("Aufgaben relativ zum Pachtende werden nicht wiederholt.")
            with self.db.get_cursor() as cur:
                cur.execute("SELECT pachtende FROM pacht.vertrag WHERE id = %s;", (a["vertrag_id"],))
                row = cur.fetchone()
            if not row or row["pachtende"] is None:
                raise ValueError("Der Vertrag ist unbefristet (kein Pachtende) – bitte ein festes Datum wählen.")
        a["wiederholung_jahre"] = int(a["wiederholung_jahre"] or 1) if a["wiederholung"] == JAHRE else None
        with self.db.get_cursor(commit=True) as cur:
            if a["id"]:
                cur.execute(
                    """
                    UPDATE pacht.aufgabe SET titel = %(titel)s, beschreibung = %(beschreibung)s,
                        kategorie = %(kategorie)s, prioritaet = %(prioritaet)s, status = %(status)s,
                        zustaendig = %(zustaendig)s, vertrag_id = %(vertrag_id)s, bezug = %(bezug)s,
                        faellig_am = %(faellig_am)s, versatz_monate = %(versatz_monate)s,
                        vorlauf_tage = %(vorlauf_tage)s, wiederholung = %(wiederholung)s,
                        wiederholung_jahre = %(wiederholung_jahre)s, geaendert_am = NOW(),
                        geaendert_von = COALESCE(%(bearbeiter)s, session_user)
                    WHERE id = %(id)s AND erledigt_am IS NULL RETURNING id;
                    """,
                    a,
                )
            else:
                cur.execute(
                    """
                    INSERT INTO pacht.aufgabe (titel, beschreibung, kategorie, prioritaet, status, zustaendig,
                        vertrag_id, bezug, faellig_am, versatz_monate, vorlauf_tage, wiederholung,
                        wiederholung_jahre, erstellt_von)
                    VALUES (%(titel)s, %(beschreibung)s, %(kategorie)s, %(prioritaet)s, %(status)s, %(zustaendig)s,
                        %(vertrag_id)s, %(bezug)s, %(faellig_am)s, %(versatz_monate)s, %(vorlauf_tage)s,
                        %(wiederholung)s, %(wiederholung_jahre)s, COALESCE(%(bearbeiter)s, session_user))
                    RETURNING id;
                    """,
                    a,
                )
            row = cur.fetchone()
            if not row:
                raise ValueError("Die Aufgabe ist bereits abgeschlossen oder existiert nicht mehr.")
            return row["id"]

    def abschliessen(self, aufgabe_id: int, status: str = ERLEDIGT, notiz: str = "",
                     bearbeiter: str = "") -> int | None:
        """
        Erledigt bzw. verwirft eine Aufgabe. Beim Erledigen einer wiederkehrenden Aufgabe wird die nächste angelegt
        (gleiche Angaben, nächste Fälligkeit; die Checkliste wird übernommen und zurückgesetzt) – deren id.
        """
        if status not in ABGESCHLOSSEN:
            raise ValueError(f"Kein Abschluss-Status: {status}")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE pacht.aufgabe SET status = %s, erledigt_am = NOW(),
                    erledigt_von = COALESCE(NULLIF(%s, ''), session_user), erledigt_notiz = NULLIF(%s, '')
                WHERE id = %s AND erledigt_am IS NULL RETURNING id;
                """,
                (status, bearbeiter or "", (notiz or "").strip(), aufgabe_id),
            )
            if not cur.fetchone():
                raise ValueError("Die Aufgabe ist bereits abgeschlossen oder existiert nicht.")
            if status != ERLEDIGT:
                return None
            cur.execute("SELECT * FROM pacht.v_aufgabe WHERE id = %s;", (aufgabe_id,))
            a = dict(cur.fetchone())
            naechste = naechste_faelligkeit(a["faellig"], a["wiederholung"], a["wiederholung_jahre"]) \
                if a["bezug"] == FEST and a["faellig"] else None
            if naechste is None:
                return None
            cur.execute(
                """
                INSERT INTO pacht.aufgabe (titel, beschreibung, kategorie, prioritaet, status, zustaendig, vertrag_id,
                    bezug, faellig_am, versatz_monate, vorlauf_tage, wiederholung, wiederholung_jahre, abfrage,
                    vorgaenger_id, erstellt_von)
                SELECT titel, beschreibung, kategorie, prioritaet, 'OFFEN', zustaendig, vertrag_id, 'FEST', %s, 0,
                    vorlauf_tage, wiederholung, wiederholung_jahre, abfrage, id,
                    COALESCE(NULLIF(%s, ''), session_user)
                FROM pacht.aufgabe WHERE id = %s
                RETURNING id;
                """,
                (naechste, bearbeiter or "", aufgabe_id),
            )
            neu = cur.fetchone()["id"]
            # Checkliste übernehmen (offen) – mit gespeicherter Abfrage wird sie bei Fälligkeit neu ermittelt
            if a.get("abfrage") is None:
                cur.execute(
                    """
                    INSERT INTO pacht.aufgabe_objekt (aufgabe_id, vertrag_id, partei_id, pacht_flaeche_id,
                        bezeichnung, position)
                    SELECT %s, vertrag_id, partei_id, pacht_flaeche_id, bezeichnung, position
                    FROM pacht.aufgabe_objekt WHERE aufgabe_id = %s ORDER BY position, id;
                    """,
                    (neu, aufgabe_id),
                )
            return neu

    def erledigen(self, aufgabe_id: int, notiz: str = "", bearbeiter: str = "") -> int | None:
        return self.abschliessen(aufgabe_id, ERLEDIGT, notiz, bearbeiter)

    def verwerfen(self, aufgabe_id: int, notiz: str = "", bearbeiter: str = "") -> None:
        self.abschliessen(aufgabe_id, VERWORFEN, notiz, bearbeiter)

    def wieder_oeffnen(self, aufgabe_id: int, bearbeiter: str = "") -> None:
        """Abgeschlossene Aufgabe wieder auf „offen“ setzen (eine schon angelegte Folgeaufgabe bleibt bestehen)."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE pacht.aufgabe SET status = 'OFFEN', erledigt_am = NULL, erledigt_von = NULL,
                    erledigt_notiz = NULL, geaendert_am = NOW(), geaendert_von = COALESCE(NULLIF(%s, ''), session_user)
                WHERE id = %s AND erledigt_am IS NOT NULL RETURNING id;
                """,
                (bearbeiter or "", aufgabe_id),
            )
            if not cur.fetchone():
                raise ValueError("Die Aufgabe ist nicht abgeschlossen oder existiert nicht.")

    def wiedervorlage(self, aufgabe_id: int, neues_datum: date) -> None:
        """Verschiebt die Fälligkeit auf ein festes Datum (aus einer relativen wird eine feste Aufgabe)."""
        if not isinstance(neues_datum, date):
            raise ValueError("Bitte ein Datum für die Wiedervorlage angeben.")
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE pacht.aufgabe SET bezug = 'FEST', faellig_am = %s, versatz_monate = 0, geaendert_am = NOW() "
                "WHERE id = %s AND erledigt_am IS NULL RETURNING id;",
                (neues_datum, aufgabe_id),
            )
            if not cur.fetchone():
                raise ValueError("Die Aufgabe ist bereits abgeschlossen oder existiert nicht.")

    def loeschen(self, aufgabe_id: int) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.aufgabe WHERE id = %s;", (aufgabe_id,))

    # --- Checkliste -----------------------------------------------------
    def objekte(self, aufgabe_id: int) -> list[dict[str, Any]]:
        """Bezugsobjekte mit aktueller Bezeichnung (Vertrag/Pächter/Pachtlos), Art und Vertrag zum Öffnen."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT o.*,
                       CASE WHEN o.vertrag_id IS NOT NULL THEN 'VERTRAG'
                            WHEN o.partei_id IS NOT NULL THEN 'PAECHTER' ELSE 'PACHTLOS' END AS art,
                       COALESCE(o.vertrag_id, pf.vertrag_id) AS oeffnen_vertrag_id
                FROM pacht.aufgabe_objekt o
                LEFT JOIN pacht.pacht_flaeche pf ON pf.id = o.pacht_flaeche_id
                WHERE o.aufgabe_id = %s ORDER BY o.position, o.id;
                """,
                (aufgabe_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    _BEZEICHNUNG_SQL = {
        VERTRAG: """SELECT v.id, v.vertragsnummer || ' – ' || p.nachname_oder_firma
                        || COALESCE(', ' || p.vorname, '') AS text
                    FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id WHERE v.id = ANY(%s)""",
        PAECHTER: """SELECT p.id, p.nachname_oder_firma || COALESCE(', ' || p.vorname, '')
                         || COALESCE(' (' || p.partei_nr || ')', '') AS text
                     FROM pacht.partei p WHERE p.id = ANY(%s)""",
        PACHTLOS: """SELECT pf.id, v.vertragsnummer || ' / ' || COALESCE(pf.los_bezeichnung, 'Los ' || pf.id)
                         AS text
                     FROM pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                     WHERE pf.id = ANY(%s)""",
    }

    def objekt_vorschau(self, art: str, ids: list[int]) -> list[tuple[int, str]]:
        """Bezeichnungen der Objekte in der übergebenen Reihenfolge (unbekannte IDs entfallen)."""
        if art not in OBJEKT_SPALTE:
            raise ValueError(f"Unbekannte Objektart: {art}")
        ids = list(dict.fromkeys(int(i) for i in ids))
        if not ids:
            return []
        with self.db.get_cursor() as cur:
            cur.execute(self._BEZEICHNUNG_SQL[art], (ids,))
            texte = {r["id"]: r["text"] for r in cur.fetchall()}
        return [(i, texte[i]) for i in ids if i in texte]

    def objekte_hinzufuegen(self, aufgabe_id: int, art: str, ids: list[int]) -> int:
        """Objekte einer Art an die Checkliste hängen (vorhandene bleiben); Anzahl neu aufgenommener."""
        spalte = OBJEKT_SPALTE.get(art)
        vorschau = self.objekt_vorschau(art, ids)
        if not vorschau:
            return 0
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT COALESCE(MAX(position), 0) AS p FROM pacht.aufgabe_objekt WHERE aufgabe_id = %s;",
                        (aufgabe_id,))
            pos = cur.fetchone()["p"]
            neu = 0
            for i, text in vorschau:
                pos += 1
                cur.execute(
                    f"""
                    INSERT INTO pacht.aufgabe_objekt (aufgabe_id, {spalte}, bezeichnung, position)
                    SELECT %s, %s, %s, %s
                    WHERE NOT EXISTS (SELECT 1 FROM pacht.aufgabe_objekt WHERE aufgabe_id = %s AND {spalte} = %s)
                    RETURNING id;
                    """,
                    (aufgabe_id, i, text[:255], pos, aufgabe_id, i),
                )
                neu += 1 if cur.fetchone() else 0
            return neu

    # --- gespeicherte Abfrage (Kriterien-Baukasten) ---------------------
    def abfrage_setzen(self, aufgabe_id: int, abfrage: dict | None, ermittelt: bool = True) -> None:
        """Abfrage an der Aufgabe speichern (None entfernt sie); `ermittelt`: Liste gilt als aktuell."""
        from psycopg2.extras import Json

        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.aufgabe SET abfrage = %s, liste_ermittelt_am = CASE WHEN %s THEN NOW() END "
                        "WHERE id = %s;", (Json(abfrage) if abfrage else None, bool(ermittelt and abfrage),
                                           aufgabe_id))

    def liste_ermitteln(self, aufgabe_id: int, stichtag: date | None = None) -> int:
        """Treffer der gespeicherten Abfrage an die Liste hängen (vorhandene bleiben mit Haken und Notiz);
        Anzahl neu aufgenommener Objekte."""
        from . import aufgaben_abfrage as aa

        a = self.get(aufgabe_id)
        if not a or not a.get("abfrage"):
            raise ValueError("Die Aufgabe hat keine gespeicherte Abfrage.")
        abfrage = a["abfrage"] if isinstance(a["abfrage"], dict) else json.loads(a["abfrage"])
        neu = self.objekte_hinzufuegen(aufgabe_id, abfrage["objekt"], aa.ermitteln(self.db, abfrage, stichtag))
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.aufgabe SET liste_ermittelt_am = NOW() WHERE id = %s;", (aufgabe_id,))
        return neu

    def listen_aktualisieren(self, stichtag: date | None = None) -> list[int]:
        """Laufende Aufgaben mit Abfrage, deren Liste noch nicht ermittelt ist (Folgeaufgabe einer Wiederholung),
        ab Anzeigebeginn ermitteln; IDs der aktualisierten Aufgaben."""
        self.ensure_schema()
        tag = stichtag or date.today()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT id FROM pacht.v_aufgabe
                WHERE erledigt_am IS NULL AND abfrage IS NOT NULL AND liste_ermittelt_am IS NULL
                  AND (faellig IS NULL OR faellig - vorlauf_tage <= %s::date)
                ORDER BY id;
                """,
                (tag,),
            )
            ids = [r["id"] for r in cur.fetchall()]
        for i in ids:
            self.liste_ermitteln(i, tag)
        return ids

    def objekt_notiz(self, objekt_id: int, notiz: str) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.aufgabe_objekt SET notiz = NULLIF(%s, '') WHERE id = %s;",
                        ((notiz or "").strip(), objekt_id))

    def objekt_entfernen(self, objekt_id: int) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.aufgabe_objekt WHERE id = %s;", (objekt_id,))

    def objekt_abhaken(self, objekt_id: int, erledigt: bool = True, notiz: str | None = None,
                       bearbeiter: str = "") -> None:
        """Objekt der Checkliste abhaken bzw. wieder öffnen; `notiz` None lässt die Notiz unverändert."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE pacht.aufgabe_objekt SET erledigt = %s,
                    erledigt_am = CASE WHEN %s THEN COALESCE(erledigt_am, NOW()) END,
                    erledigt_von = CASE WHEN %s THEN COALESCE(erledigt_von, NULLIF(%s, ''), session_user) END,
                    notiz = CASE WHEN %s THEN NULLIF(%s, '') ELSE notiz END
                WHERE id = %s RETURNING id;
                """,
                (erledigt, erledigt, erledigt, bearbeiter or "", notiz is not None, (notiz or "").strip(), objekt_id),
            )
            if not cur.fetchone():
                raise ValueError("Das Objekt steht nicht mehr in der Liste.")

    # --- Notizen --------------------------------------------------------
    def notizen(self, aufgabe_id: int) -> list[dict[str, Any]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.aufgabe_notiz WHERE aufgabe_id = %s ORDER BY erstellt_am, id;",
                        (aufgabe_id,))
            return [dict(r) for r in cur.fetchall()]

    def notiz_hinzufuegen(self, aufgabe_id: int, text: str, bearbeiter: str = "") -> int:
        text = (text or "").strip()
        if not text:
            raise ValueError("Die Notiz ist leer.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO pacht.aufgabe_notiz (aufgabe_id, text, erstellt_von) "
                "VALUES (%s, %s, COALESCE(NULLIF(%s, ''), session_user)) RETURNING id;",
                (aufgabe_id, text, bearbeiter or ""),
            )
            return cur.fetchone()["id"]
