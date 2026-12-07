# -*- coding: utf-8 -*-
"""
Vertragsgenerator (Issue #152) – Datenmodell und Dienst (Teil 1).

- Vertragsvorlage: je Vertragsart (oder für alle) mit geordneten Abschnitten (Titel, Abschnittstyp, Pflicht,
  Nummerierung „§ n“, Standard-Baustein) und Seitenlayout (vertragstext_satz.standard_layout()).
- Textbaustein: Bezeichnung, Abschnittstyp, gültige Vertragsarten (leer: alle) und versionierter Inhalt (HTML
  mit Platzhaltern «Gruppe.Feld»); jede Änderung ist eine neue Version mit Bearbeiter und Datum.
- Entwurf: je Vertrag ein bearbeitbarer Vertragstext (Abschnitte als Kopie der Bausteine, Herkunft vermerkt).
  Platzhalter bleiben bis zur Endfassung Felder; die Endfassung (Teil 4) ist ein PDF der Dokumentart
  VERTRAGSTEXT (versioniert).
- Grundgerüste: je Vertragsart eine Vorlage mit den üblichen Abschnitten und neutralen Hinweistexten
  (grundgerueste_anlegen); rechtlich verbindliche Formulierungen hinterlegt die Verwaltung selbst.

Die DDL steht identisch in schema/init/15_vertragstext.sql (Test) und wird in bestehenden Datenbanken nur eingespielt,
wenn die Versionsmarke fehlt (Issue #49).
"""

from datetime import date
import hashlib
import json
from typing import Any, Callable

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)
from . import vertragstext_satz as vs

SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS pacht.textbaustein (
    id                  SERIAL PRIMARY KEY,
    bezeichnung         VARCHAR(150) NOT NULL,
    abschnitt_typ       VARCHAR(40) NOT NULL,              -- z. B. PACHTZINS; passt zu Vorlagen-Abschnitten
    vertragsarten       TEXT[] NOT NULL DEFAULT '{}',      -- Kürzel; leer: für alle Vertragsarten
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pacht.textbaustein_version (
    id                  SERIAL PRIMARY KEY,
    baustein_id         INTEGER NOT NULL REFERENCES pacht.textbaustein(id) ON DELETE CASCADE,
    version             INTEGER NOT NULL,
    inhalt_html         TEXT NOT NULL,
    bearbeiter          VARCHAR(255),
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (baustein_id, version)
);

CREATE TABLE IF NOT EXISTS pacht.vertragsvorlage (
    id                  SERIAL PRIMARY KEY,
    bezeichnung         VARCHAR(150) NOT NULL,
    vertragsart_code    VARCHAR(40) REFERENCES pacht.vertragsart_katalog(code) ON UPDATE CASCADE,  -- NULL: alle
    titel               VARCHAR(200),                      -- Überschrift des Vertrags, z. B. „Landpachtvertrag“
    layout              JSONB NOT NULL DEFAULT '{}'::jsonb,
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pacht.vertragsvorlage_abschnitt (
    id                  SERIAL PRIMARY KEY,
    vorlage_id          INTEGER NOT NULL REFERENCES pacht.vertragsvorlage(id) ON DELETE CASCADE,
    position            INTEGER NOT NULL,
    titel               VARCHAR(200) NOT NULL,
    abschnitt_typ       VARCHAR(40) NOT NULL,
    pflicht             BOOLEAN NOT NULL DEFAULT TRUE,
    nummeriert          BOOLEAN NOT NULL DEFAULT TRUE,
    standard_baustein_id INTEGER REFERENCES pacht.textbaustein(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_vorlage_abschnitt ON pacht.vertragsvorlage_abschnitt (vorlage_id, position);

CREATE TABLE IF NOT EXISTS pacht.vertragstext_entwurf (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL UNIQUE REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    vorlage_id          INTEGER REFERENCES pacht.vertragsvorlage(id) ON DELETE SET NULL,
    inhalt              JSONB NOT NULL,                    -- titel, layout, abschnitte, anlagen
    bearbeiter          VARCHAR(255),
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.vertragsvorlage IS 'Vertragsgenerator (Issue #152): Vorlagen je Vertragsart mit Seitenlayout.';
COMMENT ON TABLE pacht.textbaustein IS 'Vertragsgenerator (Issue #152): Textbausteine, Inhalt versioniert.';
COMMENT ON TABLE pacht.vertragstext_entwurf IS 'Vertragsgenerator (Issue #152): bearbeitbarer Entwurf je Vertrag.';

-- Dokumentart der Endfassung (PDF), versioniert wie der Vertragsscan
INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, versioniert, symbol)
VALUES ('VERTRAGSTEXT', 'Vertragstext', 'Mit dem Vertragsgenerator erstellter Vertragstext (PDF), versioniert',
        TRUE, '📝')
ON CONFLICT (code) DO NOTHING;
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.vertragstext"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]
DOKUMENT_ART = "VERTRAGSTEXT"

#: Wo Vertragstexte bearbeitet werden (#310): „web“ = nur noch in der Web-Anwendung; das Plugin zeigt und druckt sie,
#: ändert aber weder Entwürfe noch Vorlagen, Bausteine oder Verpächter-Angaben. Gesetzt bei der Umstellung im Web.
KEY_BEARBEITUNG = "vertragstext.bearbeitung"
NUR_WEB = "web"
NUR_WEB_HINWEIS = ("Vertragstexte, Vorlagen und Textbausteine werden in der Web-Anwendung bearbeitet. "
                   "Hier können Sie sie ansehen und drucken.")


class VertragstextGesperrt(ValueError):
    """Änderung im Plugin, obwohl Vertragstexte nur noch im Web bearbeitet werden."""


#: Stammdaten: Angaben zum Verpächter (Gemeinde) für die Platzhalter «Verpächter.*»
KEY_VERPAECHTER = "vertragstext.verpaechter"
VERPAECHTER_FELDER = ("name", "anschrift", "ort", "vertreten")

#: Abschnittstypen (Schlüssel, Bezeichnung) – Vorlagen-Abschnitte und Bausteine passen über den Typ zusammen
ABSCHNITT_TYPEN = [
    ("VERTRAGSPARTEIEN", "Vertragsparteien"), ("PACHTGEGENSTAND", "Pachtgegenstand"), ("PACHTZEIT", "Pachtzeit"),
    ("PACHTZINS", "Pachtzins und Zahlung"), ("NUTZUNG", "Nutzung und Bewirtschaftung"),
    ("BAULICHE_ANLAGEN", "Bauliche Anlagen"), ("LASTEN", "Unterhaltung und Lasten"),
    ("WILDSCHADEN", "Wildschaden"), ("HAFTUNG", "Haftung"), ("KUENDIGUNG", "Kündigung"),
    ("RUECKGABE", "Rückgabe der Pachtsache"), ("SONSTIGES", "Sonstige Vereinbarungen"),
    ("SCHLUSS", "Schlussbestimmungen"),
]
TYP_TITEL = dict(ABSCHNITT_TYPEN)


def _hinweis(text: str) -> str:
    """Neutraler Hinweistext im Grundgerüst (grau, kursiv) – wird durch die eigene Regelung ersetzt."""
    return f'<p><span style="color:#7f7f7f; font-style:italic;">[{text}]</span></p>'


#: Neutrale Bausteine der Grundgerüste: Typ -> HTML. Nur Daten-Platzhalter und Hinweise, keine Rechtstexte.
GRUNDBAUSTEINE: dict[str, str] = {
    "VERTRAGSPARTEIEN": (
        "<p>Zwischen</p><p><b>«Verpächter.Name»</b>, «Verpächter.Anschrift», «Verpächter.Vertreten"
        "» – nachfolgend „Verpächter“ –</p><p>und</p><p><b>«Pächter.Name»</b>, «Pächter.Anschrift» – nachfolgend "
        "„Pächter“ –</p><p>wird folgender Vertrag geschlossen:</p>"),
    "PACHTGEGENSTAND": (
        "<p>Gegenstand des Vertrags sind die folgenden Flächen mit insgesamt «Fläche.ha» ha:</p>"
        "<p>«Flurstücke.Tabelle»</p>" + _hinweis("Ergänzende Beschreibung, z. B. Lage, Zustand, Anlage Lageplan")),
    "PACHTZEIT": (
        "<p>Der Vertrag beginnt am «Vertrag.Pachtbeginn» und endet am «Vertrag.Pachtende».</p>"
        + _hinweis("Regelung zu Verlängerung und Kündigungsfrist eintragen")),
    "PACHTZINS": (
        "<p>Der jährliche Pachtzins beträgt «Vertrag.Jahrespacht» €; Zahlungsweise: «Vertrag.Zahlungsweise».</p>"
        + _hinweis("Regelung zu Fälligkeit, Zahlung und Anpassung eintragen")),
}


class VertragstextService:
    """Vorlagen, Textbausteine, Entwürfe und Platzhalter-Werte des Vertragsgenerators."""

    def __init__(self, db: DatabaseManager, sperre_beachten: bool = True):
        self.db = db
        self._schema_ok = False
        #: False nur für die Web-Anwendung selbst – sie ist nach der Umstellung der Ort der Bearbeitung
        self.sperre_beachten = sperre_beachten

    def nur_im_web(self) -> bool:
        """Werden Vertragstexte nur noch in der Web-Anwendung bearbeitet?"""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_BEARBEITUNG,))
            r = cur.fetchone()
        return bool(r) and (r["wert"] or "").strip() == NUR_WEB

    def _schreiben_pruefen(self) -> None:
        if self.sperre_beachten and self.nur_im_web():
            raise VertragstextGesperrt(NUR_WEB_HINWEIS)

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
                raise DatenbankUpdateErforderlich("Vertragsgenerator") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    # Textbausteine
    # ------------------------------------------------------------------
    def liste_bausteine(self, abschnitt_typ: str | None = None, vertragsart: str | None = None,
                        nur_aktive: bool = True) -> list[dict[str, Any]]:
        """Bausteine mit aktueller Version; gefiltert nach Abschnittstyp und Vertragsart (leere Liste = alle Arten)."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT b.id, b.bezeichnung, b.abschnitt_typ, b.vertragsarten, b.aktiv,
                       v.version, v.inhalt_html, v.bearbeiter, v.erstellt_am AS geaendert_am
                FROM pacht.textbaustein b
                JOIN LATERAL (SELECT * FROM pacht.textbaustein_version x WHERE x.baustein_id = b.id
                              ORDER BY x.version DESC LIMIT 1) v ON TRUE
                WHERE (NOT %s OR b.aktiv)
                  AND (%s::text IS NULL OR b.abschnitt_typ = %s)
                  AND (%s::text IS NULL OR cardinality(b.vertragsarten) = 0 OR %s = ANY(b.vertragsarten))
                ORDER BY b.abschnitt_typ, b.bezeichnung, b.id;
                """,
                (nur_aktive, abschnitt_typ, abschnitt_typ, vertragsart, vertragsart),
            )
            return [dict(r) for r in cur.fetchall()]

    def baustein(self, baustein_id: int, version: int | None = None) -> dict[str, Any]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT b.id, b.bezeichnung, b.abschnitt_typ, b.vertragsarten, b.aktiv,
                       v.version, v.inhalt_html, v.bearbeiter, v.erstellt_am AS geaendert_am
                FROM pacht.textbaustein b
                JOIN pacht.textbaustein_version v ON v.baustein_id = b.id
                WHERE b.id = %s AND (%s::integer IS NULL OR v.version = %s)
                ORDER BY v.version DESC LIMIT 1;
                """,
                (baustein_id, version, version),
            )
            r = cur.fetchone()
        if not r:
            raise ValueError("Den Textbaustein gibt es nicht (mehr).")
        return dict(r)

    def versionen(self, baustein_id: int) -> list[dict[str, Any]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT version, bearbeiter, erstellt_am, inhalt_html FROM pacht.textbaustein_version "
                        "WHERE baustein_id = %s ORDER BY version DESC;", (baustein_id,))
            return [dict(r) for r in cur.fetchall()]

    def baustein_speichern(self, baustein_id: int | None, bezeichnung: str, abschnitt_typ: str, inhalt_html: str,
                           vertragsarten: list[str] | None = None, aktiv: bool = True, bearbeiter: str = "") -> int:
        """Neuer Baustein oder Änderung; ein geänderter Inhalt wird eine neue Version. Liefert die ID."""
        self._schreiben_pruefen()
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        if abschnitt_typ not in TYP_TITEL:
            raise ValueError(f"Unbekannter Abschnittstyp: {abschnitt_typ}")
        self.ensure_schema()
        arten = sorted(set(vertragsarten or []))
        with self.db.get_cursor(commit=True) as cur:
            if baustein_id is None:
                cur.execute("INSERT INTO pacht.textbaustein (bezeichnung, abschnitt_typ, vertragsarten, aktiv) "
                            "VALUES (%s, %s, %s, %s) RETURNING id;", (bezeichnung[:150], abschnitt_typ, arten, aktiv))
                baustein_id = cur.fetchone()["id"]
                letzte = None
            else:
                cur.execute("UPDATE pacht.textbaustein SET bezeichnung = %s, abschnitt_typ = %s, vertragsarten = %s, "
                            "aktiv = %s WHERE id = %s RETURNING id;",
                            (bezeichnung[:150], abschnitt_typ, arten, aktiv, baustein_id))
                if not cur.fetchone():
                    raise ValueError("Den Textbaustein gibt es nicht (mehr).")
                cur.execute("SELECT version, inhalt_html FROM pacht.textbaustein_version WHERE baustein_id = %s "
                            "ORDER BY version DESC LIMIT 1;", (baustein_id,))
                letzte = cur.fetchone()
            if letzte is None or letzte["inhalt_html"] != inhalt_html:
                cur.execute(
                    "INSERT INTO pacht.textbaustein_version (baustein_id, version, inhalt_html, bearbeiter) "
                    "VALUES (%s, %s, %s, COALESCE(NULLIF(%s, ''), session_user));",
                    (baustein_id, (letzte["version"] if letzte else 0) + 1, inhalt_html, bearbeiter or ""))
        return baustein_id

    # ------------------------------------------------------------------
    # Vorlagen
    # ------------------------------------------------------------------
    def liste_vorlagen(self, vertragsart: str | None = None, nur_aktive: bool = True) -> list[dict[str, Any]]:
        """Vorlagen (für eine Vertragsart: deren eigene und die für alle Arten)."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT v.id, v.bezeichnung, v.vertragsart_code, k.bezeichnung AS vertragsart, v.titel, v.aktiv,
                       (SELECT COUNT(*) FROM pacht.vertragsvorlage_abschnitt a WHERE a.vorlage_id = v.id)::integer
                           AS anzahl_abschnitte
                FROM pacht.vertragsvorlage v
                LEFT JOIN pacht.vertragsart_katalog k ON k.code = v.vertragsart_code
                WHERE (NOT %s OR v.aktiv)
                  AND (%s::text IS NULL OR v.vertragsart_code IS NULL OR v.vertragsart_code = %s)
                ORDER BY v.vertragsart_code IS NULL, k.sortierung, v.bezeichnung, v.id;
                """,
                (nur_aktive, vertragsart, vertragsart),
            )
            return [dict(r) for r in cur.fetchall()]

    def vorlage(self, vorlage_id: int) -> dict[str, Any]:
        """Vorlage mit Layout (Standardwerte ergänzt) und Abschnitten."""
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT id, bezeichnung, vertragsart_code, titel, layout, aktiv FROM pacht.vertragsvorlage "
                        "WHERE id = %s;", (vorlage_id,))
            v = cur.fetchone()
            if not v:
                raise ValueError("Die Vorlage gibt es nicht (mehr).")
            v = dict(v)
            cur.execute("SELECT id, position, titel, abschnitt_typ, pflicht, nummeriert, standard_baustein_id "
                        "FROM pacht.vertragsvorlage_abschnitt WHERE vorlage_id = %s ORDER BY position, id;",
                        (vorlage_id,))
            v["abschnitte"] = [dict(r) for r in cur.fetchall()]
        v["layout"] = {**vs.standard_layout(), **(v["layout"] or {})}
        return v

    def vorlage_speichern(self, vorlage: dict[str, Any]) -> int:
        """Vorlage samt Abschnitten speichern (Abschnitte werden ersetzt). Liefert die ID."""
        self._schreiben_pruefen()
        bezeichnung = (vorlage.get("bezeichnung") or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung angeben.")
        abschnitte = vorlage.get("abschnitte") or []
        if not abschnitte:
            raise ValueError("Eine Vorlage braucht mindestens einen Abschnitt.")
        for a in abschnitte:
            if not (a.get("titel") or "").strip():
                raise ValueError("Jeder Abschnitt braucht einen Titel.")
            if a.get("abschnitt_typ") not in TYP_TITEL:
                raise ValueError(f"Unbekannter Abschnittstyp: {a.get('abschnitt_typ')}")
        self.ensure_schema()
        layout = {k: v for k, v in (vorlage.get("layout") or {}).items() if k in vs.standard_layout()}
        with self.db.get_cursor(commit=True) as cur:
            werte = (bezeichnung[:150], vorlage.get("vertragsart_code") or None, (vorlage.get("titel") or "")[:200],
                     json.dumps(layout), bool(vorlage.get("aktiv", True)))
            if vorlage.get("id"):
                cur.execute("UPDATE pacht.vertragsvorlage SET bezeichnung = %s, vertragsart_code = %s, titel = %s, "
                            "layout = %s::jsonb, aktiv = %s, aktualisiert_am = NOW() WHERE id = %s RETURNING id;",
                            werte + (vorlage["id"],))
                if not cur.fetchone():
                    raise ValueError("Die Vorlage gibt es nicht (mehr).")
                vid = vorlage["id"]
                cur.execute("DELETE FROM pacht.vertragsvorlage_abschnitt WHERE vorlage_id = %s;", (vid,))
            else:
                cur.execute("INSERT INTO pacht.vertragsvorlage (bezeichnung, vertragsart_code, titel, layout, aktiv) "
                            "VALUES (%s, %s, %s, %s::jsonb, %s) RETURNING id;", werte)
                vid = cur.fetchone()["id"]
            for pos, a in enumerate(abschnitte, start=1):
                cur.execute(
                    "INSERT INTO pacht.vertragsvorlage_abschnitt (vorlage_id, position, titel, abschnitt_typ, pflicht, "
                    "nummeriert, standard_baustein_id) VALUES (%s, %s, %s, %s, %s, %s, %s);",
                    (vid, pos, a["titel"].strip()[:200], a["abschnitt_typ"], bool(a.get("pflicht", True)),
                     bool(a.get("nummeriert", True)), a.get("standard_baustein_id")))
        return vid

    def vorlage_loeschen(self, vorlage_id: int) -> None:
        self._schreiben_pruefen()
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.vertragsvorlage WHERE id = %s;", (vorlage_id,))

    # ------------------------------------------------------------------
    # Grundgerüste
    # ------------------------------------------------------------------
    #: Abschnitte je Vertragsart (Typen); VERTRAGSPARTEIEN steht unnummeriert vor § 1
    GRUNDGERUESTE: dict[str, tuple[str, list[str]]] = {
        "LANDPACHT": ("Landpachtvertrag", ["VERTRAGSPARTEIEN", "PACHTGEGENSTAND", "PACHTZEIT", "PACHTZINS", "NUTZUNG",
                                           "LASTEN", "KUENDIGUNG", "RUECKGABE", "SONSTIGES", "SCHLUSS"]),
        "KLEINGARTEN": ("Kleingartenpachtvertrag", ["VERTRAGSPARTEIEN", "PACHTGEGENSTAND", "PACHTZEIT", "PACHTZINS",
                                                     "NUTZUNG", "BAULICHE_ANLAGEN", "KUENDIGUNG", "RUECKGABE",
                                                     "SCHLUSS"]),
        "JAGDPACHT": ("Jagdpachtvertrag", ["VERTRAGSPARTEIEN", "PACHTGEGENSTAND", "PACHTZEIT", "PACHTZINS",
                                           "WILDSCHADEN", "KUENDIGUNG", "SCHLUSS"]),
        "GESTATTUNG": ("Gestattungsvertrag", ["VERTRAGSPARTEIEN", "PACHTGEGENSTAND", "PACHTZEIT", "PACHTZINS",
                                              "HAFTUNG", "KUENDIGUNG", "SCHLUSS"]),
        "SONSTIGES": ("Vertrag", ["VERTRAGSPARTEIEN", "PACHTGEGENSTAND", "PACHTZEIT", "PACHTZINS", "KUENDIGUNG",
                                  "SCHLUSS"]),
    }

    def grundgerueste_anlegen(self, bearbeiter: str = "") -> int:
        """
        Legt für jede vorhandene Vertragsart ohne eigene Vorlage ein Grundgerüst an (Vorlage „… (Grundgerüst)“ mit
        neutralen Bausteinen „Grundgerüst – …“). Idempotent; liefert die Zahl neuer Vorlagen.
        """
        self._schreiben_pruefen()
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT code FROM pacht.vertragsart_katalog WHERE aktiv ORDER BY sortierung, code;")
            arten = [r["code"] for r in cur.fetchall()]
            cur.execute("SELECT DISTINCT vertragsart_code FROM pacht.vertragsvorlage WHERE vertragsart_code IS NOT NULL;")
            mit_vorlage = {r["vertragsart_code"] for r in cur.fetchall()}
        neu = 0
        bausteine: dict[str, int] = {b["abschnitt_typ"]: b["id"] for b in self.liste_bausteine(nur_aktive=False)
                                     if b["bezeichnung"].startswith("Grundgerüst – ")}
        for art in arten:
            if art in mit_vorlage:
                continue
            titel, typen = self.GRUNDGERUESTE.get(art, self.GRUNDGERUESTE["SONSTIGES"])
            abschnitte = []
            for typ in typen:
                if typ not in bausteine:
                    inhalt = GRUNDBAUSTEINE.get(typ) or _hinweis(f"Regelung zu „{TYP_TITEL[typ]}“ eintragen")
                    bausteine[typ] = self.baustein_speichern(None, f"Grundgerüst – {TYP_TITEL[typ]}", typ, inhalt,
                                                             bearbeiter=bearbeiter)
                abschnitte.append({"titel": TYP_TITEL[typ], "abschnitt_typ": typ, "pflicht": True,
                                   "nummeriert": typ != "VERTRAGSPARTEIEN", "standard_baustein_id": bausteine[typ]})
            self.vorlage_speichern({"bezeichnung": f"{titel} (Grundgerüst)", "vertragsart_code": art, "titel": titel,
                                    "layout": {}, "abschnitte": abschnitte})
            neu += 1
        return neu

    # ------------------------------------------------------------------
    # Entwürfe
    # ------------------------------------------------------------------
    def entwurf_aus_vorlage(self, vorlage_id: int, auswahl: dict[int, int | None] | None = None) -> dict[str, Any]:
        """
        Neuer Entwurfsinhalt: je Abschnitt der Vorlage eine Kopie des gewählten Bausteins (`auswahl`: Abschnitt-ID
        -> Baustein-ID; None: leer), sonst des Standard-Bausteins. Herkunft (Baustein, Version) wird vermerkt.
        """
        v = self.vorlage(vorlage_id)
        auswahl = auswahl or {}
        abschnitte = []
        for a in v["abschnitte"]:
            bid = auswahl.get(a["id"], a["standard_baustein_id"])
            html_text, herkunft = "", None
            if bid:
                b = self.baustein(bid)
                html_text = b["inhalt_html"]
                herkunft = {"baustein_id": b["id"], "version": b["version"], "bezeichnung": b["bezeichnung"]}
            abschnitte.append({"titel": a["titel"], "abschnitt_typ": a["abschnitt_typ"], "nummeriert": a["nummeriert"],
                               "pflicht": a["pflicht"], "aktiv": True, "html": html_text, "herkunft": herkunft})
        return {"vorlage_id": v["id"], "vorlage": v["bezeichnung"], "titel": v["titel"] or "", "layout": v["layout"],
                "abschnitte": abschnitte, "anlagen": []}

    def entwurf(self, vertrag_id: int) -> dict[str, Any] | None:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT inhalt, bearbeiter, aktualisiert_am FROM pacht.vertragstext_entwurf "
                        "WHERE vertrag_id = %s;", (vertrag_id,))
            r = cur.fetchone()
        if not r:
            return None
        inhalt = dict(r["inhalt"])
        inhalt["layout"] = {**vs.standard_layout(), **(inhalt.get("layout") or {})}
        inhalt["_bearbeiter"], inhalt["_aktualisiert_am"] = r["bearbeiter"], r["aktualisiert_am"]
        return inhalt

    def entwurf_speichern(self, vertrag_id: int, inhalt: dict[str, Any], bearbeiter: str = "") -> None:
        self._schreiben_pruefen()
        self.ensure_schema()
        daten = {k: v for k, v in inhalt.items() if not k.startswith("_")}
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO pacht.vertragstext_entwurf (vertrag_id, vorlage_id, inhalt, bearbeiter)
                VALUES (%s, %s, %s::jsonb, COALESCE(NULLIF(%s, ''), session_user))
                ON CONFLICT (vertrag_id) DO UPDATE SET vorlage_id = EXCLUDED.vorlage_id, inhalt = EXCLUDED.inhalt,
                    bearbeiter = EXCLUDED.bearbeiter, aktualisiert_am = NOW();
                """,
                (vertrag_id, daten.get("vorlage_id"), json.dumps(daten, default=str), bearbeiter or ""),
            )

    def entwurf_loeschen(self, vertrag_id: int) -> None:
        self._schreiben_pruefen()
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.vertragstext_entwurf WHERE vertrag_id = %s;", (vertrag_id,))

    # ------------------------------------------------------------------
    # Platzhalter-Werte
    # ------------------------------------------------------------------
    def verpaechter(self) -> dict[str, str]:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_VERPAECHTER,))
            r = cur.fetchone()
        try:
            daten = json.loads(r["wert"]) if r and r["wert"] else {}
        except ValueError:
            daten = {}
        return {f: str(daten.get(f) or "") for f in VERPAECHTER_FELDER}

    def set_verpaechter(self, angaben: dict[str, str]) -> None:
        self._schreiben_pruefen()
        wert = json.dumps({f: (angaben.get(f) or "").strip() for f in VERPAECHTER_FELDER}, ensure_ascii=False)
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s) ON CONFLICT (schluessel) "
                        "DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();", (KEY_VERPAECHTER, wert))

    def werte(self, vertrag_id: int, logo_png: bytes | None = None, lageplan_png: bytes | None = None,
              heute: date | None = None) -> dict[str, Any]:
        """Platzhalter-Werte eines Vertrags (Schlüssel wie vs.PLATZHALTER) und `_flurstuecke` für die Tabelle."""
        from .repository import PachtRepository  # Jahrespacht wie in Liste und Übersicht

        v = next((x for x in PachtRepository(self.db).list_vertraege() if x["id"] == vertrag_id), None)
        if not v:
            raise ValueError("Den Vertrag gibt es nicht (mehr).")
        with self.db.get_cursor() as cur:
            cur.execute("SELECT * FROM pacht.partei WHERE id = %s;", (v["paechter_id"],))
            p = dict(cur.fetchone() or {})
            cur.execute("SELECT bezeichnung FROM pacht.vertragsart_katalog WHERE code = %s;", (v["vertragsart"],))
            art = cur.fetchone()
            cur.execute(
                """
                SELECT COALESCE(g.bezeichnung, f.gemarkungsnummer) AS gemarkung, f.flurnummer AS flur,
                       f.zaehler::text || COALESCE('/' || f.nenner::text, '') AS nummer,
                       ROUND(f.amtlicheflaeche::numeric, 0) AS flaeche_m2,
                       ROUND(SUM(ST_Area(ST_Intersection(pf.geom, f.wkb_geometry)))::numeric, 0) AS verpachtet_m2
                FROM pacht.pacht_flaeche pf
                JOIN public.ax_flurstueck f ON f.endet IS NULL AND ST_Intersects(pf.geom, f.wkb_geometry)
                LEFT JOIN public.ax_gemarkung g ON g.gemarkungsnummer = f.gemarkungsnummer AND g.endet IS NULL
                WHERE pf.vertrag_id = %s AND pf.aktiv
                  AND ST_Area(ST_Intersection(pf.geom, f.wkb_geometry)) >= 0.5
                GROUP BY g.bezeichnung, f.gemarkungsnummer, f.flurnummer, f.zaehler, f.nenner, f.amtlicheflaeche
                ORDER BY 1, f.flurnummer, f.zaehler, f.nenner;
                """,
                (vertrag_id,),
            )
            flst = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT COALESCE(SUM(flaeche_gis_m2), 0) AS m2 FROM pacht.pacht_flaeche "
                        "WHERE vertrag_id = %s AND aktiv;", (vertrag_id,))
            m2 = float(cur.fetchone()["m2"])
        vp = self.verpaechter()
        name = p.get("nachname_oder_firma") or ""
        if p.get("vorname"):
            name += f", {p['vorname']}"
        ort = " ".join(x for x in (p.get("plz"), p.get("ort")) if x)
        fmt = lambda d: d.strftime("%d.%m.%Y") if d else ""  # noqa: E731
        zahlungsweisen = {"JAEHRLICH": "jährlich", "HALBJAEHRLICH": "halbjährlich", "QUARTALSWEISE": "vierteljährlich",
                          "MONATLICH": "monatlich"}
        werte: dict[str, Any] = {
            "Vertrag.Nummer": v["vertragsnummer"],
            "Vertrag.Art": art["bezeichnung"] if art else v["vertragsart"],
            "Vertrag.Pachtbeginn": fmt(v.get("pachtbeginn")),
            "Vertrag.Pachtende": fmt(v.get("pachtende")) or "unbefristet",
            "Vertrag.Kündigungsfrist": v.get("kuendigungsfrist_monate"),
            "Vertrag.Verlängerung": v.get("auto_verlaengerung_jahre"),
            "Vertrag.Zahlungsweise": zahlungsweisen.get(v.get("zahlungsweise") or "", v.get("zahlungsweise")),
            "Vertrag.Jahrespacht": vs._zahl(v["jahrespacht_eur"]) if v.get("jahrespacht_eur") is not None else None,
            "Vertrag.Aktenzeichen": v.get("aktenzeichen"),
            "Vertrag.Vereinbarungen": v.get("besondere_vereinbarungen"),
            "Pächter.Name": name,
            "Pächter.Anrede": p.get("anrede"),
            "Pächter.Straße": p.get("strasse_hausnr"),
            "Pächter.Ort": ort,
            "Pächter.Anschrift": ", ".join(x for x in (p.get("strasse_hausnr"), ort) if x),
            "Pächter.Betriebsnummer": p.get("betriebsnummer_lw"),
            "Pächter.Nummer": p.get("partei_nr"),
            "Verpächter.Name": vp["name"],
            "Verpächter.Anschrift": vp["anschrift"],
            "Verpächter.Ort": vp["ort"],
            "Verpächter.Vertreten": vp["vertreten"],
            "Fläche.ha": vs._zahl(m2 / 10000, 4),
            "Fläche.m2": vs._zahl(m2, 0),
            "Flurstücke.Anzahl": len(flst),
            "Flurstücke.Liste": "; ".join(f"{f['gemarkung']}, Flur {f['flur']}, Flst. {f['nummer']}" for f in flst),
            "Datum.Heute": fmt(heute or date.today()),
            "Bild.Logo": vs.bild_html(logo_png, hoehe_mm=14) if logo_png else None,
            "Bild.Lageplan": vs.bild_html(lageplan_png, breite_mm=160) if lageplan_png else None,
            "_flurstuecke": flst,
        }
        return werte

    # ------------------------------------------------------------------
    # Endfassung (Teil 4)
    # ------------------------------------------------------------------
    @staticmethod
    def eingefrorene_werte(werte: dict[str, Any]) -> dict[str, Any]:
        """Werte zum Zeitpunkt der Endfassung (ohne eingebettete Bilder) – für die Nachvollziehbarkeit."""
        return {k: v for k, v in werte.items() if not k.startswith("Bild.")}

    def endfassung(self, vertrag_id: int, inhalt: dict[str, Any], werte: dict[str, Any], dokumente,
                   bearbeiter: str = "", *, pdf_erzeugen: Callable[[vs.Satz], bytes]) -> dict[str, Any]:
        """
        Endfassung: PDF mit den aktuellen Werten als neue aktive Version der Dokumentart VERTRAGSTEXT. In den
        Metadaten stehen Vorlage, Herkunft der Abschnitte, die eingefrorenen Werte, fehlende Angaben und der
        Entwurf selbst (Quelle, um später eine neue Fassung daraus zu bearbeiten). Der Entwurf wird mitgespeichert.
        `pdf_erzeugen` setzt den Satz als PDF (im Plugin der Qt-Satz, kommunal_pacht/core/vertragstext_satz.py).
        """
        from datetime import datetime

        from .dokumente import safe_filename

        self._schreiben_pruefen()
        quelle = {k: v for k, v in inhalt.items() if not k.startswith("_")}
        satz = self.satz(quelle, werte)
        daten = pdf_erzeugen(satz)
        nr = str(werte.get("Vertrag.Nummer") or vertrag_id)
        titel = f"{(quelle.get('titel') or 'Vertragstext').strip()} {nr}"
        meta = {
            "vorlage": quelle.get("vorlage"), "vorlage_id": quelle.get("vorlage_id"),
            "bausteine": [dict(a["herkunft"], abschnitt=a.get("titel")) for a in quelle.get("abschnitte") or []
                          if a.get("herkunft") and a.get("aktiv", True)],
            "werte": self.eingefrorene_werte(werte), "fehlend": satz.fehlend, "quelle": quelle,
        }
        dokument_id = dokumente.add_version(vertrag_id, DOKUMENT_ART, {
            "titel": titel[:255],
            "dateiname": f"Vertragstext_{safe_filename(nr)}_{datetime.now():%Y%m%d-%H%M%S}.pdf",
            "mime_type": "application/pdf", "inhalt": daten, "ersteller": bearbeiter or None,
            "metadaten": json.loads(json.dumps(meta, default=str)),
        })
        self.entwurf_speichern(vertrag_id, quelle, bearbeiter)
        with self.db.get_cursor() as cur:
            cur.execute("SELECT version FROM pacht.dokument WHERE id = %s;", (dokument_id,))
            version = cur.fetchone()["version"]
        return {"dokument_id": dokument_id, "version": version, "fehlend": satz.fehlend, "titel": titel}

    def entwurf_aus_dokument(self, vertrag_id: int, metadaten: dict[str, Any], bearbeiter: str = "") -> dict[str, Any]:
        """Den Entwurf einer abgelegten Fassung wieder als (aktuellen) Entwurf übernehmen."""
        quelle = (metadaten or {}).get("quelle")
        if not quelle or not quelle.get("abschnitte"):
            raise ValueError("Diese Fassung enthält keinen bearbeitbaren Entwurf.")
        self.entwurf_speichern(vertrag_id, quelle, bearbeiter)
        return quelle

    # ------------------------------------------------------------------
    # Satz
    # ------------------------------------------------------------------
    @staticmethod
    def satz(inhalt: dict[str, Any], werte: dict[str, Any]) -> vs.Satz:
        abschnitte = [vs.Abschnitt(titel=a.get("titel") or "", html=a.get("html") or "",
                                   nummeriert=bool(a.get("nummeriert", True)), aktiv=bool(a.get("aktiv", True)),
                                   herkunft=a.get("herkunft")) for a in inhalt.get("abschnitte") or []]
        return vs.zusammensetzen(abschnitte, inhalt.get("layout") or {}, werte, titel=inhalt.get("titel") or "",
                                 anlagen=inhalt.get("anlagen") or [])
