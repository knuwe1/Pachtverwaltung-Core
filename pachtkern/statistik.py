# -*- coding: utf-8 -*-
"""
Statistik (Issue #202): Kennzahlen und Auswertungen über den Pachtbestand.

- **Kennzahlen** (`KENNZAHLEN`): einzelne Werte für den Überblick, z. B. aktive Verträge, verpachtete Fläche,
  Jahrespacht.
- **Auswertungen** (`AUSWERTUNGEN`): Tabellen mit Spalten, Summenzeile und einem Vorschlag für das Diagramm
  (Balken, Balken quer, Kreis, Linie), geordnet nach Gruppen. Jede Auswertung ist eine SQL-Abfrage; die
  gemeinsamen Bausteine `VERTRAEGE` (ein Datensatz je Vertrag mit Fläche und Jahrespacht) und `LOSE` (aktive
  Pachtlose aktiver Verträge mit anteiliger Pacht) halten die Definitionen kurz. Eine neue Auswertung ist ein
  weiterer Eintrag in der Liste.
- Ausgeführt wird jede Abfrage in einer **reinen Lese-Transaktion** (`ausfuehren`).
- **Verlauf:** abgeleitet aus Pachtbeginn und Pachtende (aktive Verträge, Zu- und Abgänge je Jahr) und aus
  **Stichtagswerten** – die Kennzahlen werden einmal im Monat in pacht.statistik_stichtag gespeichert
  (`stichtag_speichern`, `monatlich_sichern`), damit echte Verläufe von Fläche und Pacht entstehen.

Die DDL steht identisch in schema/init/18_statistik.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).

Grundlagen der Zahlen: „aktiv“ sind Verträge mit Status AKTIV und deren aktive Pachtlose. Flächen zählen ohne Lose
überlagernder Nutzungsarten (z. B. Jagd), damit keine Fläche doppelt erscheint. Die Jahrespacht folgt der
Einstellung „Pachtzins“ (Betrag am Vertrag bzw. aus den Pachtlosen berechnet); je Pachtlos wird ein Betrag am
Vertrag nach Fläche verteilt.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
from typing import Any

from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen

SCHEMA_DDL = """
-- Stichtagswerte der Kennzahlen (einmal im Monat gespeichert) für Verläufe von Fläche, Pacht usw.
CREATE TABLE IF NOT EXISTS pacht.statistik_stichtag (
    stichtag            DATE NOT NULL,
    kennzahl            VARCHAR(50) NOT NULL,              -- Code aus core/statistik.py (KENNZAHLEN)
    wert                NUMERIC,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    PRIMARY KEY (stichtag, kennzahl)
);

COMMENT ON TABLE pacht.statistik_stichtag IS
'Statistik (Issue #202): Kennzahlen je Stichtag, monatlich vom Plugin gespeichert – Grundlage der Verläufe.';

-- Eigene Auswertungen: aus dem Baukasten (Kriterien + Gruppierung als JSON) oder als SQL-Abfrage (nur lesend)
CREATE TABLE IF NOT EXISTS pacht.statistik_auswertung (
    id                  SERIAL PRIMARY KEY,
    titel               VARCHAR(150) NOT NULL UNIQUE,
    beschreibung        TEXT,
    art                 VARCHAR(20) NOT NULL DEFAULT 'BAUKASTEN' CHECK (art IN ('BAUKASTEN', 'SQL')),
    definition          JSONB,                             -- Baukasten: {"abfrage": …, "gruppe": …, "wert": …}
    sql_text            TEXT,                              -- SQL: eine SELECT-Abfrage
    diagramm            VARCHAR(20) NOT NULL DEFAULT '',   -- balken, balken_quer, kreis, linie oder leer
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    geaendert_am        TIMESTAMPTZ,
    geaendert_von       VARCHAR(100)
);

COMMENT ON TABLE pacht.statistik_auswertung IS
'Statistik (Issue #202): eigene Auswertungen der Anwender (Baukasten) und der Administration (SQL).';

-- Eine einzelne Abfrage? Entscheidet der Parser der Datenbank, nicht ein Muster im Client (Core #6): EXECUTE in
-- PL/pgSQL nimmt nur eine Anweisung an, EXPLAIN plant sie, ohne sie auszuführen.
CREATE OR REPLACE FUNCTION pacht.fn_abfrage_pruefen(p_sql TEXT) RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE 'EXPLAIN ' || p_sql;
EXCEPTION
    WHEN syntax_error OR feature_not_supported THEN
        RAISE EXCEPTION 'Die Abfrage ist keine einzelne gültige SELECT-Abfrage: %', SQLERRM
            USING ERRCODE = 'syntax_error';
END
$$;

-- SQL-Auswertungen anlegen, ändern und löschen nur Verwaltung (Rolle pacht_verwaltung), Eigentümer und pacht_bestand
CREATE OR REPLACE FUNCTION pacht.fn_statistik_auswertung_schutz() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_sql BOOLEAN;
    v_erlaubt BOOLEAN;
BEGIN
    v_sql := (TG_OP <> 'DELETE' AND NEW.art = 'SQL') OR (TG_OP <> 'INSERT' AND OLD.art = 'SQL');
    IF NOT v_sql THEN
        RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    END IF;
    IF to_regprocedure('pacht.fn_rolle_erlaubt(text)') IS NOT NULL THEN
        v_erlaubt := pacht.fn_rolle_erlaubt('verwaltung');
    ELSE
        v_erlaubt := pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER');
    END IF;
    IF NOT v_erlaubt THEN
        RAISE EXCEPTION 'SQL-Auswertungen pflegt nur die Verwaltung (Datenbankrolle pacht_verwaltung).'
            USING ERRCODE = 'insufficient_privilege';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END
$$;

DROP TRIGGER IF EXISTS trg_statistik_auswertung_schutz ON pacht.statistik_auswertung;
CREATE TRIGGER trg_statistik_auswertung_schutz BEFORE INSERT OR UPDATE OR DELETE ON pacht.statistik_auswertung
    FOR EACH ROW EXECUTE FUNCTION pacht.fn_statistik_auswertung_schutz();
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.statistik"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

TEXT, ZAHL, HA, EURO, EURO_HA, PROZENT, DATUM = "text", "zahl", "ha", "euro", "euro_ha", "prozent", "datum"
BALKEN, BALKEN_QUER, KREIS, LINIE, OHNE = "balken", "balken_quer", "kreis", "linie", ""
DIAGRAMM_TEXT = {BALKEN: "Balken", BALKEN_QUER: "Balken quer", KREIS: "Kreis", LINIE: "Linie", OHNE: "kein Diagramm"}

_MODUS = "(SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung')"
_JAHRESPACHT = f"""(CASE WHEN {_MODUS} = 'PACHTLOSE'
        THEN COALESCE(v.pachtzins_pauschal_eur, (SELECT COALESCE(SUM(x.pachtzins_berechnet_eur), 0)
             FROM pacht.pacht_flaeche x WHERE x.vertrag_id = v.id AND x.aktiv))
        ELSE v.pachtzins_pauschal_eur END)"""

#: ein Datensatz je Vertrag: Fläche (ha, ohne überlagernde Nutzungsarten) und Jahrespacht
VERTRAEGE = f"""vt AS (
    SELECT v.id, v.vertragsnummer, v.status, v.vertragsart,
           COALESCE(va.bezeichnung, v.vertragsart) AS vertragsart_text,
           v.pachtbeginn, v.pachtende, v.kuendigungsfrist_monate, v.zahlungsweise, v.paechter_id,
           p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter,
           COALESCE(NULLIF(TRIM(p.ort), ''), '(ohne Ort)') AS ort,
           COALESCE((SELECT SUM(x.flaeche_gis_m2) FROM pacht.pacht_flaeche x
                     LEFT JOIN pacht.nutzungsart_katalog xn ON xn.code = x.nutzungsart_code
                     WHERE x.vertrag_id = v.id AND x.aktiv AND NOT COALESCE(xn.ueberlagernd, FALSE)), 0) / 10000.0 AS ha,
           {_JAHRESPACHT} AS pacht
    FROM pacht.vertrag v
    JOIN pacht.partei p ON p.id = v.paechter_id
    LEFT JOIN pacht.vertragsart_katalog va ON va.code = v.vertragsart
)"""

#: aktive Pachtlose aktiver Verträge mit Nutzungsart und anteiliger Jahrespacht
LOSE = f"""lo AS (
    SELECT pf.id, pf.vertrag_id, pf.nutzungsart_code,
           COALESCE(nk.bezeichnung, pf.nutzungsart_code) AS nutzungsart,
           COALESCE(nk.ueberlagernd, FALSE) AS ueberlagernd,
           pf.flaeche_gis_m2 / 10000.0 AS ha,
           CASE WHEN v.pachtzins_pauschal_eur IS NOT NULL
                THEN v.pachtzins_pauschal_eur * pf.flaeche_gis_m2
                     / NULLIF(SUM(pf.flaeche_gis_m2) OVER (PARTITION BY pf.vertrag_id), 0)
                WHEN {_MODUS} = 'PACHTLOSE' THEN pf.pachtzins_berechnet_eur END AS pacht
    FROM pacht.pacht_flaeche pf
    JOIN pacht.vertrag v ON v.id = pf.vertrag_id AND v.status = 'AKTIV'
    LEFT JOIN pacht.nutzungsart_katalog nk ON nk.code = pf.nutzungsart_code
    WHERE pf.aktiv
)"""

_ANTEIL = "ROUND((100.0 * {x} / NULLIF(SUM({x}) OVER (), 0))::numeric, 1)"


@dataclass
class Spalte:
    name: str
    titel: str
    typ: str = TEXT
    summe: bool = False  # in der Summenzeile aufaddieren


@dataclass
class Kennzahl:
    code: str
    titel: str
    typ: str
    sql: str  # skalare Unterabfrage
    hinweis: str = ""
    warnung: bool = False  # Wert > 0 wird hervorgehoben (z. B. überfällige Aufgaben)


@dataclass
class Auswertung:
    code: str
    titel: str
    gruppe: str
    sql: str
    spalten: list[Spalte]
    beschreibung: str = ""
    diagramm: str = OHNE
    x: str = ""  # Spalte der Beschriftung
    y: list[str] = field(default_factory=list)  # Spalte(n) der Werte
    max_diagramm: int = 12  # höchstens so viele Einträge im Diagramm, der Rest als „übrige“
    eigene: bool = False
    werte: list = field(default_factory=list)  # Parameter der Abfrage (eigene Auswertungen aus dem Baukasten)
    auswahl: str | None = None  # Quelle der Anzeigetexte, wenn die Spalte x Codes enthält (z. B. „vertragsart“)
    daten: dict | None = None  # eigene Auswertung: Zeile aus pacht.statistik_auswertung

    def spalte(self, name: str) -> Spalte:
        return next(s for s in self.spalten if s.name == name)


@dataclass
class Ergebnis:
    auswertung: Auswertung
    zeilen: list[dict[str, Any]]
    stand: datetime

    def summen(self) -> dict[str, float] | None:
        """Summen der aufaddierbaren Spalten (None, wenn es keine gibt oder keine Zeilen)."""
        spalten = [s for s in self.auswertung.spalten if s.summe]
        if not spalten or not self.zeilen:
            return None
        return {s.name: sum(float(z.get(s.name) or 0) for z in self.zeilen) for s in spalten}

    def diagramm_daten(self) -> tuple[list[str], list[tuple[str, list[float]]]]:
        """Beschriftungen und Reihen (Titel, Werte) für das Diagramm; überzählige Einträge als „übrige“ (nicht bei
        Linien)."""
        a = self.auswertung
        if not a.diagramm or not a.x or not a.y:
            return [], []
        zeilen = self.zeilen
        labels = [wert_text(z.get(a.x), a.spalte(a.x).typ) or "–" for z in zeilen]
        reihen = [(a.spalte(y).titel, [float(z.get(y) or 0) for z in zeilen]) for y in a.y]
        if a.diagramm != LINIE and len(labels) > a.max_diagramm:
            n = a.max_diagramm - 1
            labels = labels[:n] + [f"übrige ({len(zeilen) - n})"]
            reihen = [(t, w[:n] + [sum(w[n:])]) for t, w in reihen]
        return labels, reihen


def _f(wert) -> float:
    return float(wert) if isinstance(wert, (int, float, Decimal)) else float(str(wert).replace(",", "."))


def zahl_text(wert: float, stellen: int = 0) -> str:
    """Deutsche Schreibweise: 1.234,56"""
    return f"{wert:,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def wert_text(wert, typ: str) -> str:
    """Wert für Anzeige und PDF: „1.234“, „12,50 ha“, „1.234,00 €“, „380,00 €/ha“, „12,5 %“, „30.09.2030“."""
    if wert is None or wert == "":
        return ""
    if typ == TEXT:
        return str(wert)
    if typ == DATUM:
        return wert.strftime("%d.%m.%Y") if isinstance(wert, (date, datetime)) else str(wert)
    z = _f(wert)
    if typ == ZAHL:
        return zahl_text(z, 0 if z == int(z) else 2)
    if typ == HA:
        return zahl_text(z, 2) + " ha"
    if typ == EURO:
        return zahl_text(z, 2) + " €"
    if typ == EURO_HA:
        return zahl_text(z, 2) + " €/ha"
    if typ == PROZENT:
        return zahl_text(z, 1) + " %"
    return str(wert)


def wert_export(wert, typ: str):
    """Wert für Excel/CSV: Zahlen bleiben Zahlen (ohne Einheit), Datum als TT.MM.JJJJ."""
    if wert is None:
        return None
    if typ == TEXT:
        return str(wert)
    if typ == DATUM:
        return wert.strftime("%d.%m.%Y") if isinstance(wert, (date, datetime)) else str(wert)
    z = _f(wert)
    return int(z) if typ == ZAHL and z == int(z) else round(z, 4 if typ == HA else 2)


EINHEIT = {HA: "ha", EURO: "€", EURO_HA: "€/ha", PROZENT: "%"}


def spaltentitel_export(s: Spalte) -> str:
    return f"{s.titel} ({EINHEIT[s.typ]})" if s.typ in EINHEIT and EINHEIT[s.typ] not in s.titel else s.titel


# ---------------------------------------------------------------------------
# Kennzahlen (Überblick)
# ---------------------------------------------------------------------------
_AKTIV = "FROM vt WHERE status = 'AKTIV'"
KENNZAHLEN: list[Kennzahl] = [
    Kennzahl("vertraege_aktiv", "Aktive Verträge", ZAHL, f"(SELECT COUNT(*) {_AKTIV})"),
    Kennzahl("flaeche_ha", "Verpachtete Fläche", HA, f"(SELECT COALESCE(SUM(ha), 0) {_AKTIV})",
             "aktive Pachtlose aktiver Verträge, ohne überlagernde Nutzungsarten"),
    Kennzahl("jahrespacht", "Jahrespacht", EURO, f"(SELECT COALESCE(SUM(pacht), 0) {_AKTIV})"),
    Kennzahl("pacht_je_ha", "Durchschnitt je Hektar", EURO_HA,
             f"(SELECT SUM(pacht) / NULLIF(SUM(ha) FILTER (WHERE pacht IS NOT NULL), 0) {_AKTIV})",
             "Jahrespacht je Hektar der Verträge mit Pachtangabe"),
    Kennzahl("paechter", "Pächter", ZAHL, f"(SELECT COUNT(DISTINCT paechter_id) {_AKTIV})",
             "Pächter mit mindestens einem aktiven Vertrag"),
    Kennzahl("unbefristet", "Unbefristete Verträge", ZAHL, f"(SELECT COUNT(*) {_AKTIV} AND pachtende IS NULL)"),
    Kennzahl("auslaufend_12", "Laufen in 12 Monaten aus", ZAHL,
             f"(SELECT COUNT(*) {_AKTIV} AND pachtende BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '12 months')",
             warnung=True),
    Kennzahl("ohne_pacht", "Verträge ohne Pachtangabe", ZAHL,
             f"(SELECT COUNT(*) {_AKTIV} AND COALESCE(pacht, 0) = 0)", warnung=True),
    Kennzahl("aufgaben_offen", "Offene Aufgaben", ZAHL,
             "(SELECT COUNT(*) FROM pacht.aufgabe WHERE erledigt_am IS NULL)"),
    Kennzahl("aufgaben_ueberfaellig", "Überfällige Aufgaben", ZAHL,
             "(SELECT COUNT(*) FROM pacht.v_aufgabe WHERE erledigt_am IS NULL AND faellig < CURRENT_DATE)",
             warnung=True),
    Kennzahl("fortfuehrung_offen", "Offene ALKIS-Fortführungen", ZAHL,
             "(SELECT COUNT(*) FROM pacht.v_alkis_fortfuehrung_konflikte)", warnung=True),
    Kennzahl("doppelverpachtung", "Doppelverpachtungen", ZAHL,
             "(SELECT COUNT(*) FROM pacht.v_doppelverpachtung_warnung)", warnung=True),
]


# ---------------------------------------------------------------------------
# Auswertungen
# ---------------------------------------------------------------------------
G_FLAECHEN, G_PACHT, G_VERTRAEGE, G_PAECHTER, G_QUALITAET, G_AUFGABEN, G_VERLAUF, G_VORGAENGE = (
    "Flächen", "Pacht", "Verträge", "Pächter", "Vollständigkeit", "Aufgaben", "Verlauf", "Vorgänge")
GRUPPEN = [G_FLAECHEN, G_PACHT, G_VERTRAEGE, G_PAECHTER, G_QUALITAET, G_AUFGABEN, G_VERLAUF, G_VORGAENGE]
#: Zeitraum der Vorgangs-Auswertungen
_ZWOELF_MONATE = "a.zeitpunkt >= DATE_TRUNC('month', NOW()) - INTERVAL '11 months'"

_GROESSE = """CASE WHEN ha < 0.5 THEN '1 unter 0,5 ha' WHEN ha < 1 THEN '2 0,5 bis 1 ha' WHEN ha < 5 THEN '3 1 bis 5 ha'
                   WHEN ha < 10 THEN '4 5 bis 10 ha' ELSE '5 über 10 ha' END"""
_LAUFZEIT = """CASE WHEN pachtende IS NULL THEN '5 unbefristet'
                    WHEN pachtende - pachtbeginn < 5 * 365 THEN '1 unter 5 Jahre'
                    WHEN pachtende - pachtbeginn < 10 * 365 THEN '2 5 bis 10 Jahre'
                    WHEN pachtende - pachtbeginn < 20 * 365 THEN '3 10 bis 20 Jahre' ELSE '4 über 20 Jahre' END"""
_ZAHLUNGSWEISE = """CASE zahlungsweise WHEN 'JAEHRLICH' THEN 'jährlich' WHEN 'HALBJAEHRLICH' THEN 'halbjährlich'
                         WHEN 'QUARTALSWEISE' THEN 'vierteljährlich' WHEN 'MONATLICH' THEN 'monatlich'
                         ELSE COALESCE(zahlungsweise, '–') END"""

AUSWERTUNGEN: list[Auswertung] = [
    # --- Flächen -------------------------------------------------------
    Auswertung(
        "flaeche_nutzungsart", "Fläche nach Nutzungsart", G_FLAECHEN,
        f"""WITH {LOSE}
            SELECT nutzungsart, COUNT(*) AS lose, SUM(ha) AS ha, {_ANTEIL.format(x='SUM(ha)')} AS anteil
            FROM lo WHERE NOT ueberlagernd GROUP BY nutzungsart ORDER BY SUM(ha) DESC, nutzungsart""",
        [Spalte("nutzungsart", "Nutzungsart"), Spalte("lose", "Pachtlose", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("anteil", "Anteil", PROZENT)],
        "Aktive Pachtlose aktiver Verträge nach der Nutzungsart des Pachtloses.", KREIS, "nutzungsart", ["ha"]),
    Auswertung(
        "flaeche_gemarkung", "Fläche nach Gemarkung", G_FLAECHEN,
        f"""WITH {LOSE}, g AS (
                SELECT COALESCE(gm.bezeichnung, 'Gemarkung ' || r.gemarkungsnummer) AS gemarkung,
                       COUNT(DISTINCT lo.id) AS lose, SUM(r.flaeche_schnitt_gis_m2) / 10000.0 AS ha
                FROM lo JOIN pacht.pacht_flurstueck_ref r ON r.pacht_flaeche_id = lo.id AND r.status_zuordnung = 'AKTIV'
                LEFT JOIN public.ax_gemarkung gm ON gm.gemarkungsnummer::text = r.gemarkungsnummer::text
                     AND gm.endet IS NULL
                WHERE NOT lo.ueberlagernd GROUP BY 1)
            SELECT gemarkung, lose, ha, {_ANTEIL.format(x='ha')} AS anteil FROM g ORDER BY ha DESC, gemarkung""",
        [Spalte("gemarkung", "Gemarkung"), Spalte("lose", "Pachtlose", ZAHL), Spalte("ha", "Fläche", HA, True),
         Spalte("anteil", "Anteil", PROZENT)],
        "Verpachtete Fläche je Gemarkung (aus den Flurstücksbezügen der Pachtlose).", BALKEN_QUER, "gemarkung", ["ha"]),
    Auswertung(
        "flaeche_vertragsart", "Fläche nach Vertragsart", G_FLAECHEN,
        f"""WITH {VERTRAEGE}
            SELECT vertragsart_text AS vertragsart, COUNT(*) AS vertraege, SUM(ha) AS ha,
                   {_ANTEIL.format(x='SUM(ha)')} AS anteil
            {_AKTIV} GROUP BY 1 ORDER BY SUM(ha) DESC, 1""",
        [Spalte("vertragsart", "Vertragsart"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("anteil", "Anteil", PROZENT)],
        "Aktive Verträge und ihre Fläche je Vertragsart.", KREIS, "vertragsart", ["ha"]),
    Auswertung(
        "vertraege_groesse", "Verträge nach Größenklasse", G_FLAECHEN,
        f"""WITH {VERTRAEGE}
            SELECT SUBSTRING(k FROM 3) AS klasse, COUNT(*) AS vertraege, SUM(ha) AS ha,
                   {_ANTEIL.format(x='SUM(ha)')} AS anteil
            FROM (SELECT {_GROESSE} AS k, ha {_AKTIV}) x GROUP BY k ORDER BY k""",
        [Spalte("klasse", "Größe des Vertrags"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("anteil", "Anteil der Fläche", PROZENT)],
        "Wie viele aktive Verträge sind wie groß – und wie viel Fläche steckt in jeder Klasse?",
        BALKEN, "klasse", ["vertraege"]),
    Auswertung(
        "teilflaechen_unverpachtet", "Unverpachtete Teilflächen", G_FLAECHEN,
        """SELECT COALESCE(gm.bezeichnung, 'Gemarkung ' || t.gemarkungsnummer) AS gemarkung, t.flurnummer AS flur,
                  t.flurstueck_nr AS flurstueck, t.bezeichnung, t.flaeche_m2 / 10000.0 AS ha, t.bemerkung
           FROM pacht.v_teilflaeche t
           LEFT JOIN public.ax_gemarkung gm ON gm.gemarkungsnummer::text = t.gemarkungsnummer::text AND gm.endet IS NULL
           WHERE t.status = 'UNVERPACHTET' ORDER BY 1, 2, 3, 4""",
        [Spalte("gemarkung", "Gemarkung"), Spalte("flur", "Flur", ZAHL), Spalte("flurstueck", "Flurstück"),
         Spalte("bezeichnung", "Teilfläche"), Spalte("ha", "Fläche", HA, True), Spalte("bemerkung", "Bemerkung")],
        "Teilflächen geteilter Flurstücke ohne Pachtlos – z. B. Wege, Gräben oder frei gewordene Flächen."),
    # --- Pacht ---------------------------------------------------------
    Auswertung(
        "pacht_nutzungsart", "Jahrespacht nach Nutzungsart", G_PACHT,
        f"""WITH {LOSE}
            SELECT nutzungsart, SUM(ha) AS ha, SUM(pacht) AS pacht,
                   SUM(pacht) / NULLIF(SUM(ha) FILTER (WHERE pacht IS NOT NULL), 0) AS je_ha,
                   {_ANTEIL.format(x='SUM(pacht)')} AS anteil
            FROM lo GROUP BY nutzungsart ORDER BY SUM(pacht) DESC NULLS LAST, nutzungsart""",
        [Spalte("nutzungsart", "Nutzungsart"), Spalte("ha", "Fläche", HA, True),
         Spalte("pacht", "Jahrespacht", EURO, True), Spalte("je_ha", "je Hektar", EURO_HA),
         Spalte("anteil", "Anteil", PROZENT)],
        "Jahrespacht je Nutzungsart der Pachtlose; ein Betrag am Vertrag wird nach Fläche auf seine Lose verteilt.",
        BALKEN_QUER, "nutzungsart", ["pacht"]),
    Auswertung(
        "pachtpreisspiegel", "Pachtpreisspiegel", G_PACHT,
        f"""WITH {VERTRAEGE}, {LOSE}, haupt AS (
                SELECT DISTINCT ON (vertrag_id) vertrag_id, nutzungsart FROM (
                    SELECT vertrag_id, nutzungsart, SUM(ha) AS ha FROM lo WHERE NOT ueberlagernd
                    GROUP BY 1, 2) x ORDER BY vertrag_id, ha DESC, nutzungsart)
            SELECT h.nutzungsart, COUNT(*) AS vertraege, SUM(vt.ha) AS ha,
                   SUM(vt.pacht) / NULLIF(SUM(vt.ha), 0) AS mittel,
                   PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vt.pacht / vt.ha) AS median,
                   MIN(vt.pacht / vt.ha) AS minimum, MAX(vt.pacht / vt.ha) AS maximum
            FROM vt JOIN haupt h ON h.vertrag_id = vt.id
            WHERE vt.status = 'AKTIV' AND vt.pacht > 0 AND vt.ha > 0
            GROUP BY h.nutzungsart ORDER BY SUM(vt.ha) DESC, 1""",
        [Spalte("nutzungsart", "Hauptnutzung"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("mittel", "Mittel", EURO_HA), Spalte("median", "Median", EURO_HA),
         Spalte("minimum", "niedrigster", EURO_HA), Spalte("maximum", "höchster", EURO_HA)],
        "Pachtpreis je Hektar der aktiven Verträge mit Pachtangabe, nach ihrer Hauptnutzung (Nutzungsart mit der "
        "größten Fläche). Mittel = Summe der Pacht durch Summe der Fläche.", BALKEN_QUER, "nutzungsart", ["mittel"]),
    Auswertung(
        "pacht_vertragsart", "Jahrespacht nach Vertragsart", G_PACHT,
        f"""WITH {VERTRAEGE}
            SELECT vertragsart_text AS vertragsart, COUNT(*) AS vertraege, SUM(pacht) AS pacht,
                   {_ANTEIL.format(x='SUM(pacht)')} AS anteil
            {_AKTIV} GROUP BY 1 ORDER BY SUM(pacht) DESC NULLS LAST, 1""",
        [Spalte("vertragsart", "Vertragsart"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("pacht", "Jahrespacht", EURO, True), Spalte("anteil", "Anteil", PROZENT)],
        "Jahrespacht der aktiven Verträge je Vertragsart.", KREIS, "vertragsart", ["pacht"]),
    Auswertung(
        "pacht_zahlungsweise", "Jahrespacht nach Zahlungsweise", G_PACHT,
        f"""WITH {VERTRAEGE}
            SELECT {_ZAHLUNGSWEISE} AS zahlungsweise, COUNT(*) AS vertraege, SUM(pacht) AS pacht
            {_AKTIV} GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("zahlungsweise", "Zahlungsweise"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("pacht", "Jahrespacht", EURO, True)],
        "Aktive Verträge nach Zahlungsweise.", KREIS, "zahlungsweise", ["vertraege"]),
    Auswertung(
        "pacht_fehlt", "Verträge ohne Pachtangabe", G_PACHT,
        f"""WITH {VERTRAEGE}
            SELECT vertragsnummer, paechter, vertragsart_text AS vertragsart, ha, pachtbeginn
            {_AKTIV} AND COALESCE(pacht, 0) = 0 ORDER BY ha DESC, vertragsnummer""",
        [Spalte("vertragsnummer", "Vertrag-Nr."), Spalte("paechter", "Pächter"), Spalte("vertragsart", "Vertragsart"),
         Spalte("ha", "Fläche", HA, True), Spalte("pachtbeginn", "Pachtbeginn", DATUM)],
        "Aktive Verträge, bei denen keine Jahrespacht hinterlegt bzw. berechnet ist."),
    # --- Verträge ------------------------------------------------------
    Auswertung(
        "vertraege_status", "Verträge nach Status", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT INITCAP(status) AS status, COUNT(*) AS vertraege, SUM(ha) AS ha FROM vt
            GROUP BY status ORDER BY COUNT(*) DESC, 1""",
        [Spalte("status", "Status"), Spalte("vertraege", "Verträge", ZAHL, True), Spalte("ha", "Fläche", HA, True)],
        "Alle Verträge nach ihrem Status.", KREIS, "status", ["vertraege"]),
    Auswertung(
        "vertraege_art", "Verträge nach Vertragsart", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT vertragsart_text AS vertragsart, COUNT(*) AS vertraege, SUM(ha) AS ha, SUM(pacht) AS pacht
            {_AKTIV} GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("vertragsart", "Vertragsart"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("pacht", "Jahrespacht", EURO, True)],
        "Aktive Verträge je Vertragsart.", BALKEN, "vertragsart", ["vertraege"]),
    Auswertung(
        "vertraege_ende_jahr", "Pachtende je Jahr", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT COALESCE(EXTRACT(YEAR FROM pachtende)::int::text, 'unbefristet') AS jahr, COUNT(*) AS vertraege,
                   SUM(ha) AS ha, SUM(pacht) AS pacht
            {_AKTIV} GROUP BY 1 ORDER BY 1""",
        [Spalte("jahr", "Pachtende"), Spalte("vertraege", "Verträge", ZAHL, True), Spalte("ha", "Fläche", HA, True),
         Spalte("pacht", "Jahrespacht", EURO, True)],
        "In welchem Jahr enden die aktiven Verträge – und welche Fläche und Pacht hängen daran?",
        BALKEN, "jahr", ["vertraege"], max_diagramm=20),
    Auswertung(
        "vertraege_laufzeit", "Verträge nach Laufzeit", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT SUBSTRING(k FROM 3) AS laufzeit, COUNT(*) AS vertraege, SUM(ha) AS ha
            FROM (SELECT {_LAUFZEIT} AS k, ha {_AKTIV}) x GROUP BY k ORDER BY k""",
        [Spalte("laufzeit", "Vereinbarte Laufzeit"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True)],
        "Vereinbarte Laufzeit der aktiven Verträge (Pachtbeginn bis Pachtende).", BALKEN, "laufzeit", ["vertraege"]),
    Auswertung(
        "vertraege_beginn", "Pachtbeginn nach Jahrzehnt", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT (FLOOR(EXTRACT(YEAR FROM pachtbeginn) / 10) * 10)::int::text || 'er' AS jahrzehnt,
                   COUNT(*) AS vertraege, SUM(ha) AS ha
            {_AKTIV} GROUP BY 1 ORDER BY 1""",
        [Spalte("jahrzehnt", "Pachtbeginn"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True)],
        "Wie alt sind die aktiven Verträge?", BALKEN, "jahrzehnt", ["vertraege"]),
    Auswertung(
        "vertraege_kuendigung", "Kündigungsfristen", G_VERTRAEGE,
        f"""WITH {VERTRAEGE}
            SELECT kuendigungsfrist_monate::text || ' Monate' AS frist, COUNT(*) AS vertraege
            {_AKTIV} GROUP BY kuendigungsfrist_monate ORDER BY kuendigungsfrist_monate""",
        [Spalte("frist", "Kündigungsfrist"), Spalte("vertraege", "Verträge", ZAHL, True)],
        "Vereinbarte Kündigungsfristen der aktiven Verträge.", BALKEN, "frist", ["vertraege"]),
    # --- Pächter -------------------------------------------------------
    Auswertung(
        "paechter_flaeche", "Größte Pächter", G_PAECHTER,
        f"""WITH {VERTRAEGE}
            SELECT paechter, ort, COUNT(*) AS vertraege, SUM(ha) AS ha, {_ANTEIL.format(x='SUM(ha)')} AS anteil,
                   SUM(pacht) AS pacht
            {_AKTIV} GROUP BY paechter_id, paechter, ort ORDER BY SUM(ha) DESC, paechter""",
        [Spalte("paechter", "Pächter"), Spalte("ort", "Ort"), Spalte("vertraege", "Verträge", ZAHL, True),
         Spalte("ha", "Fläche", HA, True), Spalte("anteil", "Anteil", PROZENT),
         Spalte("pacht", "Jahrespacht", EURO, True)],
        "Alle Pächter mit aktiven Verträgen, nach Fläche; der Anteil zeigt, wie stark die Fläche bei wenigen "
        "Pächtern liegt.", BALKEN_QUER, "paechter", ["ha"], max_diagramm=15),
    Auswertung(
        "paechter_vertraege", "Verträge je Pächter", G_PAECHTER,
        f"""WITH {VERTRAEGE}, p AS (SELECT paechter_id, COUNT(*) AS n, SUM(ha) AS ha {_AKTIV} GROUP BY 1)
            SELECT SUBSTRING(k FROM 3) AS anzahl, COUNT(*) AS paechter, SUM(ha) AS ha FROM (
                SELECT CASE WHEN n = 1 THEN '1 ein Vertrag' WHEN n = 2 THEN '2 zwei Verträge'
                            WHEN n <= 5 THEN '3 drei bis fünf' ELSE '4 mehr als fünf' END AS k, ha FROM p) x
            GROUP BY k ORDER BY k""",
        [Spalte("anzahl", "Verträge je Pächter"), Spalte("paechter", "Pächter", ZAHL, True),
         Spalte("ha", "Fläche", HA, True)],
        "Wie viele Pächter haben einen, zwei oder mehr aktive Verträge?", BALKEN, "anzahl", ["paechter"]),
    Auswertung(
        "paechter_ort", "Pächter nach Ort", G_PAECHTER,
        f"""WITH {VERTRAEGE}
            SELECT ort, COUNT(DISTINCT paechter_id) AS paechter, COUNT(*) AS vertraege, SUM(ha) AS ha,
                   {_ANTEIL.format(x='SUM(ha)')} AS anteil
            {_AKTIV} GROUP BY ort ORDER BY SUM(ha) DESC, ort""",
        [Spalte("ort", "Wohnort bzw. Sitz"), Spalte("paechter", "Pächter", ZAHL, True),
         Spalte("vertraege", "Verträge", ZAHL, True), Spalte("ha", "Fläche", HA, True),
         Spalte("anteil", "Anteil", PROZENT)],
        "Woher kommen die Pächter – ortsansässig oder auswärtig?", BALKEN_QUER, "ort", ["ha"]),
    # --- Vollständigkeit -----------------------------------------------
    Auswertung(
        "qualitaet", "Vollständigkeit der Daten", G_QUALITAET,
        f"""WITH {VERTRAEGE}, a AS (SELECT * {_AKTIV}),
            dok AS (SELECT DISTINCT vertrag_id, dokument_art_code FROM pacht.dokument WHERE COALESCE(ist_aktiv, TRUE))
            SELECT merkmal, anzahl, ROUND((100.0 * anzahl / NULLIF((SELECT COUNT(*) FROM a), 0))::numeric, 1) AS anteil
            FROM (VALUES
                (1, 'ohne Vertragsscan', (SELECT COUNT(*) FROM a WHERE NOT EXISTS (
                    SELECT 1 FROM dok WHERE dok.vertrag_id = a.id AND dokument_art_code = 'VERTRAG_SCAN'))),
                (2, 'ohne Lageplan', (SELECT COUNT(*) FROM a WHERE NOT EXISTS (
                    SELECT 1 FROM dok WHERE dok.vertrag_id = a.id AND dokument_art_code = 'LAGEPLAN'))),
                (3, 'ohne Vertragstext', (SELECT COUNT(*) FROM a WHERE NOT EXISTS (
                    SELECT 1 FROM dok WHERE dok.vertrag_id = a.id AND dokument_art_code = 'VERTRAGSTEXT'))),
                (4, 'ohne Pachtlos', (SELECT COUNT(*) FROM a WHERE NOT EXISTS (
                    SELECT 1 FROM pacht.pacht_flaeche pf WHERE pf.vertrag_id = a.id AND pf.aktiv))),
                (5, 'ohne Pachtangabe', (SELECT COUNT(*) FROM a WHERE COALESCE(pacht, 0) = 0)),
                (6, 'ohne Aktenzeichen', (SELECT COUNT(*) FROM a JOIN pacht.vertrag v ON v.id = a.id
                    WHERE COALESCE(TRIM(v.aktenzeichen), '') = '')),
                (7, 'Pachtende überschritten', (SELECT COUNT(*) FROM a WHERE pachtende < CURRENT_DATE))
            ) AS t(nr, merkmal, anzahl) ORDER BY nr""",
        [Spalte("merkmal", "Aktive Verträge …"), Spalte("anzahl", "Anzahl", ZAHL),
         Spalte("anteil", "Anteil der aktiven Verträge", PROZENT)],
        "Was fehlt bei den aktiven Verträgen? Die Listen dazu stehen im Tab Aufgaben und in den Filtern der "
        "Vertragsliste.", BALKEN_QUER, "merkmal", ["anzahl"]),
    # --- Aufgaben ------------------------------------------------------
    Auswertung(
        "aufgaben_status", "Laufende Aufgaben nach Status", G_AUFGABEN,
        """SELECT CASE status WHEN 'OFFEN' THEN 'offen' WHEN 'IN_ARBEIT' THEN 'in Arbeit'
                              ELSE 'zurückgestellt' END AS status,
                  COUNT(*) AS aufgaben, COUNT(*) FILTER (WHERE faellig < CURRENT_DATE) AS ueberfaellig
           FROM pacht.v_aufgabe WHERE erledigt_am IS NULL GROUP BY status ORDER BY COUNT(*) DESC""",
        [Spalte("status", "Status"), Spalte("aufgaben", "Aufgaben", ZAHL, True),
         Spalte("ueberfaellig", "davon überfällig", ZAHL, True)],
        "Noch nicht abgeschlossene Aufgaben.", KREIS, "status", ["aufgaben"]),
    Auswertung(
        "aufgaben_zustaendig", "Laufende Aufgaben nach Zuständigem", G_AUFGABEN,
        """SELECT COALESCE(NULLIF(zustaendig, ''), '(niemand)') AS zustaendig, COUNT(*) AS aufgaben,
                  COUNT(*) FILTER (WHERE faellig < CURRENT_DATE) AS ueberfaellig,
                  COUNT(*) FILTER (WHERE prioritaet = 'HOCH') AS hoch
           FROM pacht.v_aufgabe WHERE erledigt_am IS NULL GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("zustaendig", "Zuständig"), Spalte("aufgaben", "Aufgaben", ZAHL, True),
         Spalte("ueberfaellig", "davon überfällig", ZAHL, True), Spalte("hoch", "Priorität hoch", ZAHL, True)],
        "Wer hat wie viele laufende Aufgaben?", BALKEN_QUER, "zustaendig", ["aufgaben", "ueberfaellig"]),
    Auswertung(
        "aufgaben_kategorie", "Laufende Aufgaben nach Kategorie", G_AUFGABEN,
        """SELECT COALESCE(NULLIF(kategorie, ''), '(ohne)') AS kategorie, COUNT(*) AS aufgaben,
                  COUNT(*) FILTER (WHERE faellig < CURRENT_DATE) AS ueberfaellig
           FROM pacht.v_aufgabe WHERE erledigt_am IS NULL GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("kategorie", "Kategorie"), Spalte("aufgaben", "Aufgaben", ZAHL, True),
         Spalte("ueberfaellig", "davon überfällig", ZAHL, True)],
        "Laufende Aufgaben je Kategorie.", BALKEN_QUER, "kategorie", ["aufgaben"]),
    Auswertung(
        "aufgaben_erledigt", "Abgeschlossene Aufgaben je Monat", G_AUFGABEN,
        """SELECT TO_CHAR(m, 'MM/YYYY') AS monat,
                  (SELECT COUNT(*) FROM pacht.aufgabe a WHERE a.status = 'ERLEDIGT'
                      AND DATE_TRUNC('month', a.erledigt_am) = m) AS erledigt,
                  (SELECT COUNT(*) FROM pacht.aufgabe a WHERE a.status = 'VERWORFEN'
                      AND DATE_TRUNC('month', a.erledigt_am) = m) AS verworfen,
                  (SELECT COUNT(*) FROM pacht.aufgabe a WHERE DATE_TRUNC('month', a.erstellt_am) = m) AS angelegt
           FROM GENERATE_SERIES(DATE_TRUNC('month', NOW()) - INTERVAL '11 months', DATE_TRUNC('month', NOW()),
                                INTERVAL '1 month') AS m ORDER BY m""",
        [Spalte("monat", "Monat"), Spalte("erledigt", "erledigt", ZAHL, True),
         Spalte("verworfen", "verworfen", ZAHL, True), Spalte("angelegt", "neu angelegt", ZAHL, True)],
        "Erledigte, verworfene und neu angelegte Aufgaben der letzten zwölf Monate.",
        LINIE, "monat", ["erledigt", "angelegt"]),
    # --- Verlauf -------------------------------------------------------
    Auswertung(
        "verlauf_vertraege", "Verträge über die Jahre", G_VERLAUF,
        f"""WITH {VERTRAEGE}, j AS (
                SELECT g AS jahr, LEAST(MAKE_DATE(g, 12, 31), CURRENT_DATE) AS tag
                FROM GENERATE_SERIES(GREATEST((SELECT MIN(EXTRACT(YEAR FROM pachtbeginn))::int FROM vt),
                                              EXTRACT(YEAR FROM CURRENT_DATE)::int - 24),
                                     EXTRACT(YEAR FROM CURRENT_DATE)::int) AS g),
            b AS (SELECT * FROM vt WHERE status <> 'ENTWURF')
            SELECT j.jahr::text AS jahr,
                   (SELECT COUNT(*) FROM b WHERE pachtbeginn <= j.tag AND (pachtende IS NULL OR pachtende >= j.tag)) AS aktiv,
                   (SELECT COUNT(*) FROM b WHERE EXTRACT(YEAR FROM pachtbeginn) = j.jahr AND pachtbeginn <= CURRENT_DATE)
                       AS zugaenge,
                   (SELECT COUNT(*) FROM b WHERE EXTRACT(YEAR FROM pachtende) = j.jahr AND pachtende < CURRENT_DATE)
                       AS abgaenge,
                   (SELECT COALESCE(SUM(ha), 0) FROM b WHERE pachtbeginn <= j.tag
                        AND (pachtende IS NULL OR pachtende >= j.tag)) AS ha
            FROM j ORDER BY j.jahr""",
        [Spalte("jahr", "Jahr"), Spalte("aktiv", "laufende Verträge", ZAHL), Spalte("zugaenge", "Zugänge", ZAHL, True),
         Spalte("abgaenge", "Abgänge", ZAHL, True), Spalte("ha", "Fläche", HA)],
        "Abgeleitet aus Pachtbeginn und Pachtende aller Verträge (ohne Entwürfe, auch ruhende): laufende Verträge jeweils am "
        "Jahresende, im laufenden Jahr heute. Die Fläche entspricht dem heutigen Stand der Pachtlose dieser Verträge.",
        LINIE, "jahr", ["aktiv"]),
    Auswertung(
        "verlauf_stichtage", "Stichtagswerte", G_VERLAUF,
        """SELECT stichtag,
                  MAX(wert) FILTER (WHERE kennzahl = 'vertraege_aktiv') AS vertraege_aktiv,
                  MAX(wert) FILTER (WHERE kennzahl = 'flaeche_ha') AS flaeche_ha,
                  MAX(wert) FILTER (WHERE kennzahl = 'jahrespacht') AS jahrespacht,
                  MAX(wert) FILTER (WHERE kennzahl = 'pacht_je_ha') AS pacht_je_ha,
                  MAX(wert) FILTER (WHERE kennzahl = 'paechter') AS paechter,
                  MAX(wert) FILTER (WHERE kennzahl = 'aufgaben_offen') AS aufgaben_offen
           FROM pacht.statistik_stichtag GROUP BY stichtag ORDER BY stichtag""",
        [Spalte("stichtag", "Stichtag", DATUM), Spalte("vertraege_aktiv", "Aktive Verträge", ZAHL),
         Spalte("flaeche_ha", "Verpachtete Fläche", HA), Spalte("jahrespacht", "Jahrespacht", EURO),
         Spalte("pacht_je_ha", "je Hektar", EURO_HA), Spalte("paechter", "Pächter", ZAHL),
         Spalte("aufgaben_offen", "Offene Aufgaben", ZAHL)],
        "Die Kennzahlen des Überblicks, wie sie die Anwendung einmal im Monat speichert – so entsteht der echte "
        "Verlauf von Fläche und Pacht. „Stichtag speichern“ hält den heutigen Stand zusätzlich fest.",
        LINIE, "stichtag", ["flaeche_ha"]),
    # --- Vorgänge ------------------------------------------------------
    Auswertung(
        "vorgaenge_monat", "Aktionen je Monat", G_VORGAENGE,
        f"""SELECT TO_CHAR(m, 'MM/YYYY') AS monat,
                  COUNT(a.id) FILTER (WHERE a.ebene = 'FACHLICH') AS fachlich,
                  COUNT(a.id) FILTER (WHERE a.ebene = 'BEARBEITUNG') AS bearbeitung,
                  COUNT(a.id) FILTER (WHERE a.ebene = 'TECHNISCH') AS technisch
           FROM GENERATE_SERIES(DATE_TRUNC('month', NOW()) - INTERVAL '11 months', DATE_TRUNC('month', NOW()),
                                INTERVAL '1 month') AS m
           LEFT JOIN pacht.vorgang_aktion a ON DATE_TRUNC('month', a.zeitpunkt) = m AND a.quelle <> 'Altbestand'
           GROUP BY m ORDER BY m""",
        [Spalte("monat", "Monat"), Spalte("fachlich", "fachlich", ZAHL, True),
         Spalte("bearbeitung", "Bearbeitung", ZAHL, True), Spalte("technisch", "technisch", ZAHL, True)],
        "Einträge der Vorgänge in den letzten zwölf Monaten je Ebene (ohne den übernommenen Altbestand).",
        LINIE, "monat", ["fachlich", "bearbeitung"]),
    Auswertung(
        "vorgaenge_akteure", "Aktionen je Bearbeiter", G_VORGAENGE,
        f"""SELECT COALESCE(MAX(a.akteur_name), a.akteur) AS akteur,
                  COUNT(*) FILTER (WHERE a.ebene = 'FACHLICH') AS fachlich,
                  COUNT(*) FILTER (WHERE a.ebene = 'BEARBEITUNG') AS bearbeitung,
                  COUNT(DISTINCT a.vorgang_id) AS vorgaenge, MAX(a.zeitpunkt)::date AS zuletzt
           FROM pacht.vorgang_aktion a
           WHERE {_ZWOELF_MONATE} AND a.ebene <> 'TECHNISCH' AND a.quelle <> 'Altbestand'
           GROUP BY a.akteur ORDER BY COUNT(*) DESC, 1""",
        [Spalte("akteur", "Bearbeiter"), Spalte("fachlich", "fachlich", ZAHL, True),
         Spalte("bearbeitung", "Bearbeitung", ZAHL, True), Spalte("vorgaenge", "Vorgänge", ZAHL),
         Spalte("zuletzt", "zuletzt", DATUM)],
        "Wer hat in den letzten zwölf Monaten wie viel bearbeitet (fachliche Schritte und Änderungen)?",
        BALKEN_QUER, "akteur", ["fachlich", "bearbeitung"]),
    Auswertung(
        "vorgaenge_aktionen", "Fachliche Schritte nach Art", G_VORGAENGE,
        f"""SELECT COALESCE(k.bezeichnung, a.aktion) AS aktion, COUNT(*) AS anzahl,
                  COUNT(*) FILTER (WHERE COALESCE(a.grund, '') <> '') AS mit_grund
           FROM pacht.vorgang_aktion a LEFT JOIN pacht.vorgang_aktionsart k ON k.code = a.aktion
           WHERE {_ZWOELF_MONATE} AND a.ebene = 'FACHLICH' AND a.quelle <> 'Altbestand'
           GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("aktion", "Aktion"), Spalte("anzahl", "Anzahl", ZAHL, True),
         Spalte("mit_grund", "mit Begründung", ZAHL, True)],
        "Welche fachlichen Schritte wie oft in den letzten zwölf Monaten vorkamen.", BALKEN_QUER, "aktion", ["anzahl"]),
    Auswertung(
        "vorgaenge_quellen", "Änderungen nach Quelle", G_VORGAENGE,
        f"""SELECT COALESCE(a.quelle, '–') AS quelle, COUNT(*) AS anzahl, COUNT(DISTINCT a.geschaeftsvorfall) AS faelle
           FROM pacht.vorgang_aktion a
           WHERE {_ZWOELF_MONATE} AND a.ebene <> 'TECHNISCH' AND a.quelle <> 'Altbestand'
           GROUP BY 1 ORDER BY COUNT(*) DESC, 1""",
        [Spalte("quelle", "Quelle"), Spalte("anzahl", "Einträge", ZAHL, True),
         Spalte("faelle", "Geschäftsvorfälle", ZAHL, True)],
        "Woher die Änderungen der letzten zwölf Monate kamen – Dialoge, Importe, Dokumentprüfung oder "
        "Bearbeitung direkt in QGIS.", KREIS, "quelle", ["anzahl"]),
    Auswertung(
        "vorgaenge_ohne_grund", "Schritte ohne Begründung", G_VORGAENGE,
        f"""SELECT COALESCE(k.bezeichnung, a.aktion) AS aktion,
                  CASE k.begruendung WHEN 'PFLICHT' THEN 'Pflicht' ELSE 'optional' END AS regel,
                  COUNT(*) AS anzahl, MAX(a.zeitpunkt)::date AS zuletzt
           FROM pacht.vorgang_aktion a JOIN pacht.vorgang_aktionsart k ON k.code = a.aktion
           WHERE {_ZWOELF_MONATE} AND a.ebene <> 'TECHNISCH' AND a.quelle <> 'Altbestand'
             AND k.begruendung IN ('PFLICHT', 'OPTIONAL') AND COALESCE(a.grund, '') = ''
           GROUP BY 1, 2 ORDER BY 2, COUNT(*) DESC, 1""",  # „Pflicht“ vor „optional“
        [Spalte("aktion", "Aktion"), Spalte("regel", "Begründung"), Spalte("anzahl", "ohne Begründung", ZAHL, True),
         Spalte("zuletzt", "zuletzt", DATUM)],
        "Schritte der letzten zwölf Monate ohne Begründung, für die eine Begründung vorgesehen ist. Bei „Pflicht“ "
        "kamen sie z. B. aus einer Bearbeitung direkt in QGIS oder einem Import; die Einzelfälle zeigt das "
        "Vorgangsjournal.", BALKEN_QUER, "aktion", ["anzahl"]),
    Auswertung(
        "vorgaenge_ruhend", "Aktive Verträge ohne Schritt seit drei Jahren", G_VORGAENGE,
        """SELECT v.vertragsnummer, p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter,
                  (SELECT MAX(a.zeitpunkt)::date FROM pacht.vorgang g JOIN pacht.vorgang_aktion a ON a.vorgang_id = g.id
                   WHERE g.objekt_art = 'VERTRAG' AND g.objekt_schluessel = v.id::text AND a.ebene = 'FACHLICH')
                      AS letzter_schritt,
                  v.pachtende
           FROM pacht.vertrag v JOIN pacht.partei p ON p.id = v.paechter_id
           WHERE v.status = 'AKTIV' AND NOT EXISTS (
               SELECT 1 FROM pacht.vorgang g JOIN pacht.vorgang_aktion a ON a.vorgang_id = g.id
               WHERE g.objekt_art = 'VERTRAG' AND g.objekt_schluessel = v.id::text AND a.ebene = 'FACHLICH'
                 AND a.zeitpunkt >= NOW() - INTERVAL '3 years')
           ORDER BY 3 NULLS FIRST, v.vertragsnummer""",
        [Spalte("vertragsnummer", "Vertrag"), Spalte("paechter", "Pächter"),
         Spalte("letzter_schritt", "letzter fachlicher Schritt", DATUM), Spalte("pachtende", "Pachtende", DATUM)],
        "Aktive Verträge, in deren Vorgang seit drei Jahren kein fachlicher Schritt steht – Kandidaten für eine "
        "Überprüfung (Pachtzins, Flächen, Pächterdaten)."),
]


def auswertung(code: str) -> Auswertung:
    for a in AUSWERTUNGEN:
        if a.code == code:
            return a
    raise ValueError(f"Unbekannte Auswertung: {code}")


def nach_gruppen(auswertungen: list[Auswertung] | None = None) -> list[tuple[str, list[Auswertung]]]:
    """Auswertungen in der Reihenfolge der Gruppen (unbekannte Gruppen am Ende)."""
    liste = AUSWERTUNGEN if auswertungen is None else auswertungen
    gruppen = GRUPPEN + [g for g in dict.fromkeys(a.gruppe for a in liste) if g not in GRUPPEN]
    return [(g, [a for a in liste if a.gruppe == g]) for g in gruppen if any(a.gruppe == g for a in liste)]


def aenderung_text(kennzahl: dict, alt: float | None) -> str:
    """Änderung einer Kennzahl gegenüber einem früheren Stichtag: „+3“, „−1,25 ha“, „unverändert“; „“ ohne Vergleich."""
    if alt is None or kennzahl.get("wert") is None:
        return ""
    diff = float(kennzahl["wert"]) - float(alt)
    stellen = 0 if kennzahl["typ"] == ZAHL else 2
    if abs(diff) < 0.5 * 10 ** -stellen:
        return "unverändert"
    return ("+" if diff > 0 else "−") + wert_text(abs(diff), kennzahl["typ"])


#: Rolle, unter der frei geschriebenes SQL eigener Auswertungen läuft (Core #6)
SQL_ROLLE = "pacht_lesen"


def fremdes_sql_vorbereiten(cur, sql: str, rolle: str | None = SQL_ROLLE) -> None:
    """Vor frei geschriebenem SQL in einer schreibgeschützten Transaktion (Core #6): auf die Rechte von pacht_lesen
    wechseln und von der Datenbank prüfen lassen, dass es genau eine Abfrage ist – Mehrfach-Anweisungen (z. B.
    ``…; COMMIT; DELETE …``) scheitern am Parser, nicht an einem Muster. `rolle=None`, wenn die Verbindung schon einem
    nur lesenden Benutzer gehört (Web-Anwendung)."""
    if rolle:
        cur.execute("SELECT to_regrole(%s) IS NOT NULL AS da;", (rolle,))
        if not list(cur.fetchone().values())[0]:
            raise DatenbankUpdateErforderlich("Statistik")
        try:
            cur.execute(f"SET LOCAL ROLE {rolle};")
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise ValueError(f"SQL-Auswertungen laufen mit den Rechten der Rolle {rolle}; diese Anmeldung darf "
                                 "sie nicht annehmen (Datenbank-Update bzw. Administration).") from exc
            raise
    cur.execute("SELECT pacht.fn_abfrage_pruefen(%s);", (sql,))


class StatistikService:
    """Führt Kennzahlen und Auswertungen aus – immer in einer reinen Lese-Transaktion."""

    #: Abfragen werden nach dieser Zeit abgebrochen (ms)
    TIMEOUT_MS = 60000

    def __init__(self, db):
        self.db = db
        self._schema_ok = False
        self._monat_gesichert: tuple[int, int] | None = None
        self._spaltennamen: list[str] = []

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
                raise DatenbankUpdateErforderlich("Statistik") from exc
            raise
        self._schema_ok = True

    def _lesen(self, sql: str, werte=None) -> list[dict[str, Any]]:
        with self.db.get_cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY;")
            cur.execute("SET LOCAL statement_timeout = %s;", (self.TIMEOUT_MS,))
            if getattr(self, "_fremdes_sql", False):
                fremdes_sql_vorbereiten(cur, sql)
            cur.execute(sql, werte)
            self._spaltennamen = [d[0] for d in cur.description or []]
            return [dict(r) for r in cur.fetchall()]

    # --- eigene Auswertungen (Teil 4) -------------------------------------
    def darf_sql(self) -> bool:
        """SQL-Auswertungen anlegen und ändern darf die Verwaltung (Rolle pacht_verwaltung, Core #6/#9); in Datenbanken
        vor dem Rollenmodell, wer im Schema pacht Tabellen anlegen darf."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT to_regprocedure('pacht.fn_rolle_erlaubt(text)') IS NOT NULL AS neu;")
            if cur.fetchone()["neu"]:
                cur.execute("SELECT pacht.fn_rolle_erlaubt('verwaltung') AS ja;")
            else:
                cur.execute("SELECT has_schema_privilege(current_user, 'pacht', 'CREATE') AS ja;")
            return bool(cur.fetchone()["ja"])

    def eigene_liste(self) -> list[dict[str, Any]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.statistik_auswertung ORDER BY LOWER(titel);")
            return [dict(r) for r in cur.fetchall()]

    def eigene_auswertung(self, daten: dict[str, Any]) -> Auswertung:
        """Auswertung aus einer gespeicherten (oder im Dialog gerade bearbeiteten) Definition."""
        from . import statistik_eigene as se

        code = f"{se.CODE_PRAEFIX}{daten.get('id') or 'neu'}"
        diagramm = daten.get("diagramm") or OHNE
        if daten.get("art") == se.SQL:
            return Auswertung(code, daten["titel"], se.GRUPPE, se.sql_pruefen(daten.get("sql_text")), [],
                              daten.get("beschreibung") or "", diagramm, eigene=True, daten=daten)
        b = se.baukasten(daten.get("definition") or {})
        return Auswertung(code, daten["titel"], se.GRUPPE, b["sql"], b["spalten"],
                          daten.get("beschreibung") or se.beschreibung(daten.get("definition") or {}),
                          diagramm if b["y"] else OHNE, b["x"], b["y"], eigene=True, werte=b["werte"],
                          auswahl=b["auswahl"], daten=daten)

    def eigene(self) -> list[Auswertung]:
        """Gespeicherte eigene Auswertungen; fehlerhafte Definitionen werden übersprungen."""
        liste = []
        for d in self.eigene_liste():
            try:
                liste.append(self.eigene_auswertung(d))
            except Exception:  # noqa: BLE001 – z. B. Feld des Baukastens gibt es nicht mehr
                continue
        return liste

    def eigene_speichern(self, daten: dict[str, Any], bearbeiter: str = "") -> int:
        """Anlegen bzw. ändern (mit `id`); prüft die Definition durch Ausführen. Liefert die ID."""
        from psycopg2.extras import Json
        from . import statistik_eigene as se

        self.ensure_schema()
        titel = (daten.get("titel") or "").strip()
        if not titel:
            raise ValueError("Bitte einen Titel angeben.")
        art = daten.get("art") or se.BAUKASTEN
        if art == se.SQL and not self.darf_sql():
            raise ValueError("SQL-Auswertungen kann nur die Administration anlegen oder ändern.")
        self.ausfuehren(self.eigene_auswertung({**daten, "titel": titel, "art": art}))  # Probe
        werte = (titel, (daten.get("beschreibung") or "").strip() or None, art,
                 Json(daten.get("definition")) if art == se.BAUKASTEN else None,
                 se.sql_pruefen(daten.get("sql_text")) if art == se.SQL else None, daten.get("diagramm") or "")
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT id FROM pacht.statistik_auswertung WHERE LOWER(titel) = LOWER(%s) AND id IS DISTINCT "
                        "FROM %s;", (titel, daten.get("id")))
            if cur.fetchone():
                raise ValueError(f"Eine Auswertung „{titel}“ gibt es schon.")
            if daten.get("id"):
                cur.execute("SELECT art FROM pacht.statistik_auswertung WHERE id = %s;", (daten["id"],))
                alt = cur.fetchone()
                if alt and alt["art"] == se.SQL and not self.darf_sql():
                    raise ValueError("SQL-Auswertungen kann nur die Administration anlegen oder ändern.")
                cur.execute("UPDATE pacht.statistik_auswertung SET titel = %s, beschreibung = %s, art = %s, "
                            "definition = %s, sql_text = %s, diagramm = %s, geaendert_am = NOW(), "
                            "geaendert_von = COALESCE(NULLIF(%s, ''), session_user) WHERE id = %s RETURNING id;",
                            werte + (bearbeiter, daten["id"]))
            else:
                cur.execute("INSERT INTO pacht.statistik_auswertung (titel, beschreibung, art, definition, sql_text, "
                            "diagramm, erstellt_von) VALUES (%s, %s, %s, %s, %s, %s, COALESCE(NULLIF(%s, ''), "
                            "session_user)) RETURNING id;", werte + (bearbeiter,))
            return cur.fetchone()["id"]

    def eigene_loeschen(self, id_: int) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.statistik_auswertung WHERE id = %s;", (id_,))

    def kennzahlen(self) -> list[dict[str, Any]]:
        """Alle Kennzahlen: [{"code", "titel", "typ", "wert", "text", "hinweis", "warnung"}]."""
        spalten = ", ".join(f"{k.sql} AS {k.code}" for k in KENNZAHLEN)
        werte = self._lesen(f"WITH {VERTRAEGE} SELECT {spalten};")[0]
        return [{"code": k.code, "titel": k.titel, "typ": k.typ, "wert": werte[k.code],
                 "text": wert_text(werte[k.code], k.typ) or "–", "hinweis": k.hinweis,
                 "warnung": k.warnung and float(werte[k.code] or 0) > 0} for k in KENNZAHLEN]

    # --- Stichtagswerte -------------------------------------------------
    def stichtag_speichern(self, tag: date | None = None, bearbeiter: str = "") -> int:
        """Kennzahlen von heute unter dem Stichtag speichern (ein vorhandener Stichtag wird ersetzt); Anzahl Werte."""
        self.ensure_schema()
        tag = tag or date.today()
        kennzahlen = self.kennzahlen()
        with self.db.get_cursor(commit=True) as cur:
            for k in kennzahlen:
                cur.execute(
                    """
                    INSERT INTO pacht.statistik_stichtag (stichtag, kennzahl, wert, erstellt_von)
                    VALUES (%s, %s, %s, COALESCE(NULLIF(%s, ''), session_user))
                    ON CONFLICT (stichtag, kennzahl) DO UPDATE
                    SET wert = EXCLUDED.wert, erstellt_am = NOW(), erstellt_von = EXCLUDED.erstellt_von;
                    """,
                    (tag, k["code"], k["wert"], bearbeiter or ""),
                )
        return len(kennzahlen)

    def monatlich_sichern(self, heute: date | None = None, bearbeiter: str = "") -> bool:
        """Einmal im Monat die Kennzahlen speichern: True, wenn für den laufenden Monat noch kein Stichtag vorlag."""
        self.ensure_schema()
        heute = heute or date.today()
        if self._monat_gesichert == (heute.year, heute.month):
            return False  # in dieser Sitzung schon geprüft
        with self.db.get_cursor() as cur:
            cur.execute("SELECT 1 FROM pacht.statistik_stichtag WHERE stichtag >= %s AND stichtag < %s LIMIT 1;",
                        (heute.replace(day=1), (heute.replace(day=28) + timedelta(days=4)).replace(day=1)))
            vorhanden = cur.fetchone() is not None
        if not vorhanden:
            self.stichtag_speichern(heute, bearbeiter)
        self._monat_gesichert = (heute.year, heute.month)
        return not vorhanden

    def stichtage(self) -> list[date]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT DISTINCT stichtag FROM pacht.statistik_stichtag ORDER BY 1;")
            return [r["stichtag"] for r in cur.fetchall()]

    def stichtag_loeschen(self, tag: date) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.statistik_stichtag WHERE stichtag = %s;", (tag,))

    def vergleich(self, min_tage: int = 20, heute: date | None = None) -> tuple[date, dict[str, float]] | None:
        """Jüngster Stichtag, der mindestens `min_tage` zurückliegt, mit seinen Werten – für „seit …: +3“."""
        self.ensure_schema()
        heute = heute or date.today()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT MAX(stichtag) AS tag FROM pacht.statistik_stichtag WHERE stichtag <= %s;",
                        (heute - timedelta(days=min_tage),))
            tag = cur.fetchone()["tag"]
            if not tag:
                return None
            cur.execute("SELECT kennzahl, wert FROM pacht.statistik_stichtag WHERE stichtag = %s;", (tag,))
            return tag, {r["kennzahl"]: float(r["wert"]) for r in cur.fetchall() if r["wert"] is not None}

    def ausfuehren(self, a: Auswertung | str) -> Ergebnis:
        a = auswertung(a) if isinstance(a, str) else a
        if "statistik_stichtag" in a.sql:
            self.ensure_schema()  # Stichtagstabelle anlegen, falls die Datenbank sie noch nicht hat
        from . import statistik_eigene as se

        self._fremdes_sql = bool(a.eigene and (a.daten or {}).get("art") == se.SQL)
        try:
            zeilen = self._lesen(a.sql.rstrip().rstrip(";") + ";", a.werte or None)
        finally:
            self._fremdes_sql = False
        if a.auswahl and a.x:  # Codes der Gruppenspalte durch die Bezeichnungen ersetzen
            from .aufgaben_abfrage import auswahlwerte

            namen = dict(auswahlwerte(self.db, a.auswahl))
            for z in zeilen:
                z[a.x] = namen.get(z[a.x], z[a.x])
        if a.eigene and not a.spalten:  # SQL-Auswertung: Spalten aus dem Ergebnis ableiten
            from dataclasses import replace
            from . import statistik_eigene as se

            spalten = se.spalten_ableiten(self._spaltennamen, zeilen)
            x, y = se.diagramm_achsen(spalten)
            a = replace(a, spalten=spalten, x=x, y=y, diagramm=a.diagramm if y else OHNE)
        fehlend = [s.name for s in a.spalten if zeilen and s.name not in zeilen[0]]
        if fehlend:
            raise ValueError(f"Auswertung „{a.titel}“: Die Abfrage liefert die Spalte(n) {', '.join(fehlend)} nicht.")
        return Ergebnis(a, zeilen, datetime.now())
