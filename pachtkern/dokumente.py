# -*- coding: utf-8 -*-
"""
Dokumentenverwaltung und Stammdaten der Fachschale (Issue #17).

- StammdatenService: Einstellungen (Schlüssel/Wert, z. B. Dokumentablage) und Ersteller
- DokumentService:   Dokumente am Pachtvertrag; Ablage in der Datenbank (BYTEA) oder im
                     Dateisystem (Verweis in der Datenbank), gesteuert über die Stammdaten.

Neue Dokumentarten werden als Zeile in pacht.dokument_art ergänzt; die Ablage ist
unabhängig von der Dokumentart. Eine Dokumentart ist
- „ersetzend“ (z. B. LAGEPLAN: Neuerzeugung ersetzt alle Blätter),
- „versioniert“ (z. B. VERTRAG_SCAN, Issue #22: mehrere Versionen je Vertrag, genau eine aktiv) oder
- „einzeln“ (SONSTIGES, Issue #69: frei bezeichnet, beliebig viele je Vertrag, jedes für sich).
"""

from datetime import date
import hashlib
import json
import logging
import mimetypes
import os
from pathlib import Path
import re
from typing import Any

from psycopg2 import Binary
from psycopg2.extras import Json

log = logging.getLogger(__name__)

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)

ABLAGE_DB = "DB"
ABLAGE_DATEISYSTEM = "DATEISYSTEM"
KEY_ABLAGE = "dokument.ablage"
KEY_ABLAGE_PFAD = "dokument.ablage_pfad"

#: Pachtzinsberechnung (Issue #91): VERTRAG = Jahrespacht wird am Vertrag eingegeben (Standard),
#: PACHTLOSE = aus den Pachtlosen berechnet (Fläche × Preis; eine Pauschalpacht hat Vorrang)
KEY_PACHTZINS = "pachtzins.berechnung"
#: Flurstück aufteilen (Issue #135): Lose, die leer ausgehen – "beenden" (Standard) oder "loeschen"
KEY_LEERE_LOSE = "aufteilung.leere_lose"
LEERE_LOSE_BEENDEN, LEERE_LOSE_LOESCHEN = "beenden", "loeschen"
PACHTZINS_VERTRAG, PACHTZINS_PACHTLOSE = "VERTRAG", "PACHTLOSE"


def pachtzins_berechnet(db) -> bool:
    """Einstellung „Pachtzinsberechnung“ für Dialoge ohne Kontext; im Zweifel der Standard (keine Berechnung)."""
    try:
        with db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_PACHTZINS,))
            row = cur.fetchone()
    except Exception:  # noqa: BLE001
        return False
    return bool(row) and row["wert"] == PACHTZINS_PACHTLOSE

#: Sonstige Dokumente (Issue #69): Dokumentart und Stammdaten-Schlüssel mit Vorbelegung (wie im Init-Skript)
SONSTIGES = "SONSTIGES"
KEY_SONSTIGE_ENDUNGEN = "dokument.sonstige.endungen"
KEY_SONSTIGE_MAX_MB = "dokument.sonstige.max_mb"
KEY_SONSTIGE_VORSCHLAEGE = "dokument.sonstige.vorschlaege"
SONSTIGE_ENDUNGEN_STANDARD = "pdf, jpg, jpeg, png, tif, tiff, gif, bmp, doc, docx, xls, xlsx, ppt, pptx, odt, ods, odp, rtf, txt"
SONSTIGE_MAX_MB_STANDARD = 25.0
SONSTIGE_VORSCHLAEGE_STANDARD = ["Kündigung", "Schriftwechsel", "Beschluss", "Protokoll", "Foto", "Bescheinigung"]

#: Identisch mit schema/init/07_dokumente_stammdaten.sql (ab Abschnitt 1) – Test prüft die Gleichheit.
SCHEMA_DDL = """
-- 1. Allgemeine Einstellungen als Schlüssel/Wert (z. B. Dokumentablage)
CREATE TABLE IF NOT EXISTS pacht.einstellung (
    schluessel          VARCHAR(100) PRIMARY KEY,          -- z.B. dokument.ablage, dokument.ablage_pfad
    wert                TEXT,
    aktualisiert_am     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE pacht.einstellung IS
'Konfigurierbare Stammdaten/Einstellungen der Fachschale als Schlüssel-Wert-Paare (erweiterbar).';

INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('dokument.ablage', 'DB'), ('dokument.ablage_pfad', '')
ON CONFLICT (schluessel) DO NOTHING;

-- 2. Ersteller von Dokumenten (Sachbearbeiter / Dienststelle)
CREATE TABLE IF NOT EXISTS pacht.ersteller (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(150) NOT NULL,             -- z.B. "Max Mustermann"
    dienststelle        VARCHAR(200),                      -- z.B. "Liegenschaftsamt"
    telefon             VARCHAR(50),
    email               VARCHAR(150),
    ist_standard        BOOLEAN NOT NULL DEFAULT FALSE,    -- Vorauswahl beim Erzeugen von Dokumenten
    aktiv               BOOLEAN NOT NULL DEFAULT TRUE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ersteller_standard
    ON pacht.ersteller (ist_standard) WHERE ist_standard;

-- 3. Dokumentarten (erweiterbar)
CREATE TABLE IF NOT EXISTS pacht.dokument_art (
    code                VARCHAR(30) PRIMARY KEY,           -- z.B. LAGEPLAN, VERTRAG_SCAN, KUENDIGUNG
    bezeichnung         VARCHAR(100) NOT NULL,
    beschreibung        TEXT
);

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung)
VALUES ('LAGEPLAN', 'Lageplan', 'Automatisch erzeugter Lageplan der Vertragsflurstücke (DIN A4, SVG)')
ON CONFLICT (code) DO NOTHING;

-- 4. Dokumente am Pachtvertrag
CREATE TABLE IF NOT EXISTS pacht.dokument (
    id                  SERIAL PRIMARY KEY,
    vertrag_id          INTEGER NOT NULL REFERENCES pacht.vertrag(id) ON DELETE CASCADE,
    dokument_art_code   VARCHAR(30) NOT NULL REFERENCES pacht.dokument_art(code),
    titel               VARCHAR(255) NOT NULL,
    dateiname           VARCHAR(255) NOT NULL,
    mime_type           VARCHAR(100) NOT NULL,
    ablage              VARCHAR(20) NOT NULL DEFAULT 'DB'
                        CHECK (ablage IN ('DB', 'DATEISYSTEM')),
    inhalt              BYTEA,                             -- bei Ablage DB
    dateipfad           TEXT,                              -- bei Ablage DATEISYSTEM
    groesse_bytes       BIGINT NOT NULL DEFAULT 0,
    blatt_nr            INTEGER,
    blatt_anzahl        INTEGER,
    ersteller           VARCHAR(255),
    metadaten           JSONB NOT NULL DEFAULT '{}'::jsonb,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK ((ablage = 'DB' AND inhalt IS NOT NULL) OR (ablage = 'DATEISYSTEM' AND dateipfad IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_dokument_vertrag
    ON pacht.dokument (vertrag_id, dokument_art_code);

COMMENT ON TABLE pacht.dokument IS
'Dokumente zu Pachtverträgen (Lageplan, später weitere Arten). Inhalt in der DB oder als Verweis ins Dateisystem.';

-- Dateiname ohne Pfadanteil (Core #7): kein Schrägstrich oder Backslash (chr(92)), nicht „.“ oder „..“.
-- NOT VALID: gilt für neue und geänderte Dokumente, ältere Zeilen bleiben unberührt.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'dokument_dateiname_ohne_pfad'
                   AND conrelid = 'pacht.dokument'::regclass) THEN
        ALTER TABLE pacht.dokument ADD CONSTRAINT dokument_dateiname_ohne_pfad
            CHECK (strpos(dateiname, '/') = 0 AND strpos(dateiname, chr(92)) = 0 AND dateiname NOT IN ('.', '..'))
            NOT VALID;
    END IF;
END $$;

-- 5. Versionierte Dokumentarten (Issue #22): mehrere Versionen je Vertrag, genau eine aktiv.
--    Ersetzende Arten (z. B. LAGEPLAN) haben version = NULL; versionierte Arten zählen 1, 2, 3 …
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS versioniert BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE pacht.dokument
    ADD COLUMN IF NOT EXISTS version INTEGER,
    ADD COLUMN IF NOT EXISTS ist_aktiv BOOLEAN NOT NULL DEFAULT TRUE;

CREATE UNIQUE INDEX IF NOT EXISTS uq_dokument_aktive_version
    ON pacht.dokument (vertrag_id, dokument_art_code) WHERE ist_aktiv AND version IS NOT NULL;

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, versioniert)
VALUES ('VERTRAG_SCAN', 'Pachtvertrag (Scan)', 'Eingescannter Pachtvertrag in Papierform (PDF), versioniert', TRUE)
ON CONFLICT (code) DO NOTHING;

-- 6. Symbol je Dokumentart für die Vertragsliste (Issue #33)
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS symbol VARCHAR(8);

UPDATE pacht.dokument_art SET symbol = '🗺' WHERE code = 'LAGEPLAN' AND symbol IS NULL;
UPDATE pacht.dokument_art SET symbol = '📄' WHERE code = 'VERTRAG_SCAN' AND symbol IS NULL;

-- 7. Sonstige Dokumente (Issue #69): frei bezeichnet, beliebig viele je Vertrag, nicht versioniert.
--    Eine Dokumentart ist „ersetzend“ (Standard), „versioniert“ oder „einzeln“ (jedes Dokument für sich).
ALTER TABLE pacht.dokument_art
    ADD COLUMN IF NOT EXISTS einzeln BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE pacht.dokument
    ADD COLUMN IF NOT EXISTS dokument_datum DATE,
    ADD COLUMN IF NOT EXISTS bemerkung TEXT;

INSERT INTO pacht.dokument_art (code, bezeichnung, beschreibung, einzeln, symbol)
VALUES ('SONSTIGES', 'Sonstiges Dokument',
        'Weitere Unterlagen mit frei wählbarer Bezeichnung (nicht versioniert, beliebig viele je Vertrag)', TRUE, '📎')
ON CONFLICT (code) DO NOTHING;

-- Stammdaten für sonstige Dokumente: zugelassene Endungen, Höchstgröße (MB), Vorschläge für Bezeichnungen
INSERT INTO pacht.einstellung (schluessel, wert)
VALUES ('dokument.sonstige.endungen',
        'pdf, jpg, jpeg, png, tif, tiff, gif, bmp, doc, docx, xls, xlsx, ppt, pptx, odt, ods, odp, rtf, txt'),
       ('dokument.sonstige.max_mb', '25'),
       ('dokument.sonstige.vorschlaege',
        '["Kündigung", "Schriftwechsel", "Beschluss", "Protokoll", "Foto", "Bescheinigung"]')
ON CONFLICT (schluessel) DO NOTHING;
"""


#: Versionsmarke der Laufzeit-DDL in pacht.einstellung (Issue #49): stimmt sie, wird keine DDL ausgeführt
KEY_SCHEMA = "schema.dokumente"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]


class StammdatenService:
    """Einstellungen und Ersteller (erweiterbare Stammdaten)."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        """Liest nur: Ist die Laufzeit-DDL in dieser Fassung bereits eingespielt?"""
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        """
        Legt die Tabellen für Stammdaten und Dokumente in bestehenden Installationen an. Ist die
        aktuelle Fassung schon eingespielt (Versionsmarke), wird keine DDL ausgeführt – so genügen
        für die Arbeitsplätze reine Datenrechte. Fehlen dem Benutzer die Rechte für ein nötiges
        Update, folgt DatenbankUpdateErforderlich.
        """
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
                raise DatenbankUpdateErforderlich("Dokumente und Stammdaten") from exc
            raise
        self._schema_ok = True

    # --- Einstellungen ----------------------------------------------------
    def get_einstellung(self, schluessel: str, default: str = "") -> str:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (schluessel,))
            row = cur.fetchone()
        return row["wert"] if row and row["wert"] is not None else default

    def set_einstellung(self, schluessel: str, wert: str) -> None:
        """Schreibt nur Änderungen – einen unveränderten geschützten Wert darf auch speichern, wer ihn nicht ändern
        darf (Stammdaten-Dialog speichert alle Seiten, Core #9)."""
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (schluessel,))
            row = cur.fetchone()
            if row is not None and row["wert"] == wert:
                return
            cur.execute(
                """
                INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s)
                ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();
                """,
                (schluessel, wert),
            )

    # --- Ersteller --------------------------------------------------------
    def list_ersteller(self, nur_aktive: bool = True) -> list[dict[str, Any]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT *  -- inkl. anmeldename (Aufgaben, Issue #177), sofern eingerichtet
                FROM pacht.ersteller
                WHERE (%s = FALSE OR aktiv = TRUE)
                ORDER BY ist_standard DESC, name ASC;
                """,
                (nur_aktive,),
            )
            return [dict(r) for r in cur.fetchall()]

    def save_ersteller(self, data: dict[str, Any]) -> int:
        """Legt einen Ersteller an (ohne id) oder aktualisiert ihn. Nur ein Ersteller kann Standard sein."""
        self.ensure_schema()
        values = {
            "id": data.get("id"),
            "name": (data.get("name") or "").strip(),
            "dienststelle": data.get("dienststelle") or None,
            "telefon": data.get("telefon") or None,
            "email": data.get("email") or None,
            "ist_standard": bool(data.get("ist_standard")),
        }
        if not values["name"]:
            raise ValueError("Der Name des Erstellers ist ein Pflichtfeld.")
        with self.db.get_cursor(commit=True) as cur:
            if values["ist_standard"]:
                cur.execute("UPDATE pacht.ersteller SET ist_standard = FALSE WHERE ist_standard;")
            if values["id"]:
                cur.execute(
                    """
                    UPDATE pacht.ersteller
                    SET name = %(name)s, dienststelle = %(dienststelle)s, telefon = %(telefon)s,
                        email = %(email)s, ist_standard = %(ist_standard)s
                    WHERE id = %(id)s
                    RETURNING id;
                    """,
                    values,
                )
            else:
                cur.execute(
                    """
                    INSERT INTO pacht.ersteller (name, dienststelle, telefon, email, ist_standard)
                    VALUES (%(name)s, %(dienststelle)s, %(telefon)s, %(email)s, %(ist_standard)s)
                    RETURNING id;
                    """,
                    values,
                )
            ersteller_id = cur.fetchone()["id"]
            if "anmeldename" in data:  # Spalte aus dem Aufgaben-Schema (Issue #177)
                cur.execute("SELECT 1 FROM information_schema.columns WHERE table_schema = 'pacht' "
                            "AND table_name = 'ersteller' AND column_name = 'anmeldename';")
                if cur.fetchone():
                    cur.execute("UPDATE pacht.ersteller SET anmeldename = %s WHERE id = %s;",
                                ((data.get("anmeldename") or "").strip() or None, ersteller_id))
            return ersteller_id

    def deactivate_ersteller(self, ersteller_id: int) -> None:
        """Ersteller ausblenden (bereits erzeugte Dokumente behalten ihren Ersteller-Text)."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE pacht.ersteller SET aktiv = FALSE, ist_standard = FALSE WHERE id = %s;", (ersteller_id,)
            )

    # --- Pachtzins (Issue #91) ---------------------------------------------
    def pachtzins_berechnet(self) -> bool:
        """True, wenn die Jahrespacht aus den Pachtlosen berechnet wird; Standard: Wert am Vertrag."""
        return self.get_einstellung(KEY_PACHTZINS, PACHTZINS_VERTRAG) == PACHTZINS_PACHTLOSE

    def set_pachtzins_berechnet(self, berechnet: bool) -> None:
        self.set_einstellung(KEY_PACHTZINS, PACHTZINS_PACHTLOSE if berechnet else PACHTZINS_VERTRAG)

    # --- Flurstück aufteilen (Issue #135) ---------------------------------
    def leere_lose_aktion(self) -> str:
        """Was mit Losen geschieht, die beim Aufteilen leer ausgehen: beenden (Standard) oder löschen."""
        wert = self.get_einstellung(KEY_LEERE_LOSE, LEERE_LOSE_BEENDEN)
        return wert if wert in (LEERE_LOSE_BEENDEN, LEERE_LOSE_LOESCHEN) else LEERE_LOSE_BEENDEN

    def set_leere_lose_aktion(self, aktion: str) -> None:
        if aktion not in (LEERE_LOSE_BEENDEN, LEERE_LOSE_LOESCHEN):
            raise ValueError(f"Unbekannte Einstellung: {aktion}")
        self.set_einstellung(KEY_LEERE_LOSE, aktion)

    # --- Sonstige Dokumente (Issue #69) -----------------------------------
    def sonstige_einstellungen(self) -> dict[str, Any]:
        """Zugelassene Endungen, Höchstgröße in MB und Vorschläge für Bezeichnungen."""
        endungen = endungen_liste(self.get_einstellung(KEY_SONSTIGE_ENDUNGEN, SONSTIGE_ENDUNGEN_STANDARD))
        try:
            max_mb = float(self.get_einstellung(KEY_SONSTIGE_MAX_MB, str(SONSTIGE_MAX_MB_STANDARD)).replace(",", "."))
        except ValueError:
            max_mb = SONSTIGE_MAX_MB_STANDARD
        try:
            vorschlaege = [str(v) for v in json.loads(self.get_einstellung(KEY_SONSTIGE_VORSCHLAEGE, "[]"))]
        except ValueError:
            vorschlaege = []
        return {"endungen": endungen, "max_mb": max_mb, "vorschlaege": vorschlaege}

    def set_sonstige_einstellungen(self, endungen: list[str] | str, max_mb: float, vorschlaege: list[str]) -> None:
        liste = endungen_liste(", ".join(endungen) if isinstance(endungen, list) else endungen)
        if not liste:
            raise ValueError("Bitte mindestens einen zugelassenen Dateityp angeben.")
        if not max_mb or max_mb <= 0:
            raise ValueError("Die Höchstgröße muss größer als 0 MB sein.")
        bereinigt = []
        for v in vorschlaege:
            v = (v or "").strip()
            if v and v not in bereinigt:
                bereinigt.append(v)
        bisher = self.sonstige_einstellungen()
        if liste != bisher["endungen"]:  # Vorgaben ohne gespeicherten Wert nicht festschreiben (geschützt, Core #9)
            self.set_einstellung(KEY_SONSTIGE_ENDUNGEN, ", ".join(liste))
        if max_mb != bisher["max_mb"]:
            self.set_einstellung(KEY_SONSTIGE_MAX_MB, f"{max_mb:g}")
        self.set_einstellung(KEY_SONSTIGE_VORSCHLAEGE, json.dumps(bereinigt, ensure_ascii=False))

    # --- Dokumentablage ---------------------------------------------------
    def dokument_ablage(self) -> tuple[str, str]:
        """(Ablageart, Basisverzeichnis) – Standard: Datenbank."""
        art = self.get_einstellung(KEY_ABLAGE, ABLAGE_DB) or ABLAGE_DB
        pfad = self.get_einstellung(KEY_ABLAGE_PFAD, "")
        return (art if art in (ABLAGE_DB, ABLAGE_DATEISYSTEM) else ABLAGE_DB), pfad

    def set_dokument_ablage(self, art: str, pfad: str = "") -> None:
        if art not in (ABLAGE_DB, ABLAGE_DATEISYSTEM):
            raise ValueError(f"Unbekannte Ablageart: {art}")
        if art == ABLAGE_DATEISYSTEM and not (pfad or "").strip():
            raise ValueError("Für die Ablage im Dateisystem muss ein Verzeichnis angegeben werden.")
        if (art, (pfad or "").strip()) == self.dokument_ablage():
            return  # unverändert, auch die Vorgabe ohne gespeicherten Wert (geschützt, Core #9)
        self.set_einstellung(KEY_ABLAGE, art)
        self.set_einstellung(KEY_ABLAGE_PFAD, (pfad or "").strip())

    def datei(self, gespeichert: str) -> Path:
        """
        Datei eines Dokuments im Dateisystem (Pfad aus pacht.dokument.dateipfad) – nur, wenn sie unter dem
        Basisverzeichnis der Ablage liegt (Core #7). Der Pfad steht in der Datenbank und in Sicherungen (GeoPackage)
        und ist damit nicht vertrauenswürdig: Ohne diese Prüfung ließen sich beliebige Dateien lesen, überschreiben
        oder löschen. ValueError, wenn der Pfad nicht zulässig ist. Die Web-Anwendung übersetzt hier zusätzlich
        zwischen Arbeitsplatz und Server.
        """
        _art, basis = self.dokument_ablage()
        return ablage_pfad_pruefen(gespeichert, basis)

    def datei_entfernen(self, gespeichert: str) -> bool:
        """Datei eines gelöschten oder ersetzten Dokuments entfernen; ein unzulässiger oder nicht erreichbarer Pfad
        wird nur protokolliert (die Datenbank ist zu diesem Zeitpunkt schon bestätigt)."""
        try:
            self.datei(gespeichert).unlink(missing_ok=True)
            return True
        except (ValueError, OSError) as exc:
            log.warning("Datei der Dokumentablage nicht entfernt (%s): %s", gespeichert, exc)
            return False


def endungen_liste(text: str) -> list[str]:
    """„PDF, .jpg; txt“ -> ["pdf", "jpg", "txt"] (klein, ohne Punkt, ohne Doppelungen)."""
    liste = []
    for e in re.split(r"[\s,;]+", text or ""):
        e = e.strip().lstrip(".").lower()
        if e and e not in liste:
            liste.append(e)
    return liste


def safe_filename(text: str) -> str:
    """Dateisystem-taugliche Kurzform (Vertragsnummern, Titel) – nie „.“ oder „..“ (Core #7)."""
    name = re.sub(r"[^A-Za-z0-9ÄÖÜäöüß._-]+", "_", text or "").strip("_")
    return name if name.strip(".") else "dokument"


def sicherer_dateiname(name: str) -> str:
    """Dateiname eines Dokuments für die Ablage: nur der letzte Teil, ohne Pfadtrenner und Steuerzeichen, nicht „..“
    (Dateinamen kommen auch aus Sicherungen und Uploads, Core #7)."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", (name or "").strip()).strip(" .")
    return name[:200] or "dokument"


def _echt(pfad: str | Path) -> str:
    return os.path.normcase(os.path.realpath(pfad))


def _spalte(zeile):
    """erste Spalte einer Ergebniszeile – für einfache und für Wörterbuch-Cursor"""
    return next(iter(zeile.values())) if isinstance(zeile, dict) else zeile[0]


def ablage_dateien(cur) -> tuple[str, list[str]]:
    """
    Vor dem Leeren der Fachdaten (Core #11): (Basisverzeichnis der Dateisystem-Ablage, gespeicherte Pfade aller
    Dokumente mit Datei). Die Zeilen verschwinden mit dem Leeren (TRUNCATE … CASCADE), die Dateien nicht – nach dem
    Commit mit `ablage_dateien_entfernen` bzw. `StammdatenService.datei_entfernen` löschen. In derselben Transaktion
    wie das Leeren lesen.
    """
    cur.execute("SELECT to_regclass('pacht.dokument') IS NOT NULL;")
    if not _spalte(cur.fetchone()):
        return "", []  # Datenbank ohne Dokumenttabellen
    cur.execute("SELECT dateipfad FROM pacht.dokument WHERE dateipfad IS NOT NULL ORDER BY id;")
    pfade = [_spalte(r) for r in cur.fetchall()]
    cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_ABLAGE_PFAD,))
    zeile = cur.fetchone()
    return (_spalte(zeile) or "") if zeile else "", pfade


def ablage_dateien_entfernen(pfade: list[str], basis: str) -> list[str]:
    """Dateien der Ablage nach dem Leeren der Fachdaten löschen (Core #11), nur unter `basis` (Core #7). Liefert die
    Pfade, die bleiben mussten (unzulässig oder nicht erreichbar); eine schon fehlende Datei gilt als entfernt."""
    geblieben = []
    for pfad in pfade:
        try:
            ablage_pfad_pruefen(pfad, basis).unlink(missing_ok=True)
        except (ValueError, OSError) as exc:
            log.warning("Datei der Dokumentablage nicht entfernt (%s): %s", pfad, exc)
            geblieben.append(pfad)
    return geblieben


def ablage_pfad_pruefen(pfad: str | Path, basis: str) -> Path:
    """
    `pfad` muss absolut sein, darf kein „..“ enthalten und muss – auch nach Auflösen symbolischer Verknüpfungen –
    unter `basis` (Basisverzeichnis der Ablage) liegen. Liefert den Pfad, sonst ValueError.
    """
    text = str(pfad or "")
    p = Path(text)
    if not (basis or "").strip():
        raise ValueError(f"„{text}“: Für die Dokumentablage ist kein Verzeichnis eingestellt (Stammdaten → Ablage).")
    if not p.is_absolute() or ".." in text.replace("\\", "/").split("/"):
        raise ValueError(f"„{text}“ ist kein zulässiger Pfad der Dokumentablage.")
    echt, wurzel = _echt(p), _echt(basis.strip())
    if echt != wurzel and not echt.startswith(wurzel.rstrip(os.sep) + os.sep):
        raise ValueError(f"„{text}“ liegt außerhalb der Dokumentablage ({basis}) und wird nicht verwendet.")
    return p


def freier_pfad(ziel: Path) -> Path:
    """
    Ablage im Dateisystem: Ist der Name vergeben, wird „_2“, „_3“ … angehängt – gleichnamige Dateien
    (sonstige Dokumente, Scan-Versionen) überschreiben sich so nicht gegenseitig.
    """
    if not ziel.exists():
        return ziel
    n = 2
    while (kandidat := ziel.with_name(f"{ziel.stem}_{n}{ziel.suffix}")).exists():
        n += 1
    return kandidat


class DokumentService:
    """Dokumente am Pachtvertrag speichern, lesen, ersetzen und löschen."""

    LIST_COLUMNS = """
        d.id, d.vertrag_id, d.dokument_art_code, a.bezeichnung AS dokument_art,
        d.titel, d.dateiname, d.mime_type, d.ablage, d.dateipfad, d.groesse_bytes,
        d.blatt_nr, d.blatt_anzahl, d.ersteller, d.metadaten, d.erstellt_am,
        d.version, d.ist_aktiv, a.versioniert, a.einzeln, d.dokument_datum, d.bemerkung
    """

    def __init__(self, db: DatabaseManager, stammdaten: StammdatenService):
        self.db = db
        self.stammdaten = stammdaten

    def list_dokumente(self, vertrag_id: int) -> list[dict[str, Any]]:
        self.stammdaten.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute(
                f"""
                SELECT {self.LIST_COLUMNS}
                FROM pacht.dokument d
                JOIN pacht.dokument_art a ON a.code = d.dokument_art_code
                WHERE d.vertrag_id = %s
                ORDER BY a.bezeichnung, d.blatt_nr NULLS FIRST, d.version DESC NULLS LAST, d.erstellt_am DESC;
                """,
                (vertrag_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def read_inhalt(self, dokument_id: int) -> bytes:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT ablage, inhalt, dateipfad FROM pacht.dokument WHERE id = %s;", (dokument_id,))
            row = cur.fetchone()
        if not row:
            raise KeyError(f"Dokument {dokument_id} existiert nicht.")
        if row["ablage"] == ABLAGE_DB:
            return bytes(row["inhalt"])
        return self.stammdaten.datei(row["dateipfad"]).read_bytes()

    def replace_dokumente(self, vertrag_id: int, art_code: str, dokumente: list[dict[str, Any]]) -> list[int]:
        """
        Ersetzt alle Dokumente einer Art am Vertrag (z. B. alle Lageplan-Blätter) durch `dokumente`.
        Jedes Element: titel, dateiname, mime_type, inhalt (bytes) und optional
        blatt_nr, blatt_anzahl, ersteller, metadaten.
        """
        self.stammdaten.ensure_schema()
        ablage, basis = self.stammdaten.dokument_ablage()
        geschrieben: list[Path] = []
        alte_dateien: list[str] = []
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vertrag_id,))
                row = cur.fetchone()
                if not row:
                    raise KeyError(f"Vertrag {vertrag_id} existiert nicht.")
                cur.execute(
                    """
                    DELETE FROM pacht.dokument
                    WHERE vertrag_id = %s AND dokument_art_code = %s
                    RETURNING dateipfad;
                    """,
                    (vertrag_id, art_code),
                )
                alte_dateien = [r["dateipfad"] for r in cur.fetchall() if r["dateipfad"]]
                ids = [
                    self.insert_dokument(cur, vertrag_id, row["vertragsnummer"], art_code, d, ablage, basis, geschrieben)
                    for d in dokumente
                ]
        except Exception:
            for p in geschrieben:
                p.unlink(missing_ok=True)
            raise
        neue = {str(p) for p in geschrieben}
        for alt in alte_dateien:
            if alt not in neue:
                self.stammdaten.datei_entfernen(alt)
        return ids

    @staticmethod
    def insert_dokument(cur, vertrag_id: int, vertragsnummer: str, art_code: str, d: dict[str, Any],
                        ablage: str, basis: str, geschrieben: list[Path]) -> int:
        """
        Legt ein Dokument im laufenden Cursor an; bei Dateisystem-Ablage wird die Datei geschrieben
        und in `geschrieben` vermerkt (für Aufräumen bei Rollback). Optional übernimmt `d` die
        Originalwerte `id` und `erstellt_am` (Wiederherstellung aus einer Sicherung) sowie
        `version` und `ist_aktiv` (versionierte Dokumentarten).
        """
        inhalt = d["inhalt"]
        dateipfad = None
        if ablage == ABLAGE_DATEISYSTEM:
            ziel = freier_pfad(Path(basis) / safe_filename(vertragsnummer) / sicherer_dateiname(d["dateiname"]))
            ablage_pfad_pruefen(ziel, basis)  # auch über Verknüpfungen nicht aus der Ablage hinaus (Core #7)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_bytes(inhalt)
            geschrieben.append(ziel)
            dateipfad = str(ziel)
        cur.execute(
            """
            INSERT INTO pacht.dokument (
                id, vertrag_id, dokument_art_code, titel, dateiname, mime_type, ablage,
                inhalt, dateipfad, groesse_bytes, blatt_nr, blatt_anzahl, ersteller, metadaten, erstellt_am,
                version, ist_aktiv, dokument_datum, bemerkung
            ) VALUES (
                COALESCE(%s, nextval(pg_get_serial_sequence('pacht.dokument', 'id'))),
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s, NOW()), %s, %s, %s, %s
            )
            RETURNING id;
            """,
            (
                d.get("id"), vertrag_id, art_code, d["titel"], sicherer_dateiname(d["dateiname"]), d["mime_type"],
                ablage,
                Binary(inhalt) if ablage == ABLAGE_DB else None, dateipfad, len(inhalt),
                d.get("blatt_nr"), d.get("blatt_anzahl"), d.get("ersteller"),
                Json(d.get("metadaten") or {}), d.get("erstellt_am"),
                d.get("version"), d.get("ist_aktiv", True), d.get("dokument_datum"), d.get("bemerkung") or None,
            ),
        )
        return cur.fetchone()["id"]

    def delete_dokument(self, dokument_id: int, neue_aktive_id: int | None = None) -> None:
        """
        Löscht ein Dokument. Wird die aktive Version einer versionierten Art gelöscht, wird
        `neue_aktive_id` aktiv, ersatzweise die jüngste verbleibende Version.
        """
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                "DELETE FROM pacht.dokument WHERE id = %s RETURNING vertrag_id, dokument_art_code, version, ist_aktiv, dateipfad;",
                (dokument_id,),
            )
            row = cur.fetchone()
            if row and row["version"] is not None and row["ist_aktiv"]:
                self._aktiviere(cur, row["vertrag_id"], row["dokument_art_code"], neue_aktive_id)
        if row and row["dateipfad"]:
            self.stammdaten.datei_entfernen(row["dateipfad"])

    # --- Sonstige Dokumente (Issue #69) -----------------------------------
    def pruefe_datei(self, pfad: str | Path) -> None:
        """Prüft Dateityp und Größe gegen die Stammdaten; ValueError mit verständlicher Meldung."""
        pfad = Path(pfad)
        regeln = self.stammdaten.sonstige_einstellungen()
        endung = pfad.suffix.lstrip(".").lower()
        if endung not in regeln["endungen"]:
            raise ValueError(
                f"Der Dateityp „.{endung or '(ohne Endung)'}“ ist für sonstige Dokumente nicht zugelassen.\n"
                f"Zugelassen: {', '.join(regeln['endungen'])} (Stammdaten → Sonstige Dokumente)."
            )
        mb = pfad.stat().st_size / 1024 / 1024
        if mb > regeln["max_mb"]:
            raise ValueError(
                f"Die Datei ist {mb:.1f} MB groß; erlaubt sind höchstens {regeln['max_mb']:g} MB "
                "(Stammdaten → Sonstige Dokumente)."
            )

    @staticmethod
    def _angaben_pruefen(bezeichnung: str, dokument_datum) -> str:
        bezeichnung = (bezeichnung or "").strip()
        if not bezeichnung:
            raise ValueError("Bitte eine Bezeichnung für das Dokument angeben.")
        if len(bezeichnung) > 255:
            raise ValueError("Die Bezeichnung darf höchstens 255 Zeichen lang sein.")
        if not isinstance(dokument_datum, date):
            raise ValueError("Bitte das Dokumentdatum angeben.")
        return bezeichnung

    def add_sonstiges(self, vertrag_id: int, pfad: str | Path, bezeichnung: str, dokument_datum: date,
                      bemerkung: str = "", ersteller: str | None = None) -> int:
        """
        Hängt ein sonstiges Dokument an den Vertrag: frei bezeichnet, nicht versioniert, ersetzt nichts.
        Dateityp und Größe werden gegen die Stammdaten geprüft.
        """
        self.stammdaten.ensure_schema()
        bezeichnung = self._angaben_pruefen(bezeichnung, dokument_datum)
        pfad = Path(pfad)
        self.pruefe_datei(pfad)
        d = {
            "titel": bezeichnung,
            "dateiname": pfad.name,
            "mime_type": mimetypes.guess_type(pfad.name)[0] or "application/octet-stream",
            "inhalt": pfad.read_bytes(),
            "ersteller": ersteller,
            "dokument_datum": dokument_datum,
            "bemerkung": (bemerkung or "").strip(),
        }
        ablage, basis = self.stammdaten.dokument_ablage()
        geschrieben: list[Path] = []
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vertrag_id,))
                row = cur.fetchone()
                if not row:
                    raise KeyError(f"Vertrag {vertrag_id} existiert nicht.")
                return self.insert_dokument(cur, vertrag_id, row["vertragsnummer"], SONSTIGES, d,
                                            ablage, basis, geschrieben)
        except Exception:
            for p in geschrieben:
                p.unlink(missing_ok=True)
            raise

    def update_angaben(self, dokument_id: int, bezeichnung: str, dokument_datum: date, bemerkung: str = "") -> None:
        """Ändert Bezeichnung, Dokumentdatum und Bemerkung eines sonstigen Dokuments (nicht die Datei)."""
        bezeichnung = self._angaben_pruefen(bezeichnung, dokument_datum)
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE pacht.dokument d SET titel = %s, dokument_datum = %s, bemerkung = %s
                FROM pacht.dokument_art a
                WHERE d.id = %s AND a.code = d.dokument_art_code AND a.einzeln
                RETURNING d.id;
                """,
                (bezeichnung, dokument_datum, (bemerkung or "").strip() or None, dokument_id),
            )
            if not cur.fetchone():
                raise ValueError("Nur bei sonstigen Dokumenten lassen sich die Angaben ändern.")

    # --- Versionierte Dokumentarten (Issue #22) ----------------------------
    def add_version(self, vertrag_id: int, art_code: str, d: dict[str, Any], aktiv: bool = True) -> int:
        """
        Fügt eine neue Version eines versionierten Dokuments hinzu (Felder wie bei
        `replace_dokumente`). Mit `aktiv` wird sie die aktive Version; sonst wird sie nur dann
        aktiv, wenn es noch keine aktive Version gibt.
        """
        self.stammdaten.ensure_schema()
        ablage, basis = self.stammdaten.dokument_ablage()
        geschrieben: list[Path] = []
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (vertrag_id,))
                row = cur.fetchone()
                if not row:
                    raise KeyError(f"Vertrag {vertrag_id} existiert nicht.")
                return self.insert_version(cur, vertrag_id, row["vertragsnummer"], art_code, d, aktiv,
                                           ablage, basis, geschrieben)
        except Exception:
            for p in geschrieben:
                p.unlink(missing_ok=True)
            raise

    @classmethod
    def insert_version(cls, cur, vertrag_id: int, vertragsnummer: str, art_code: str, d: dict[str, Any],
                       aktiv: bool, ablage: str, basis: str, geschrieben: list[Path]) -> int:
        """Neue Version im laufenden Cursor anlegen (fortlaufende Nummer, höchstens eine aktive)."""
        # Sperre auf den Vertrag: parallele Versionen desselben Vertrags werden nacheinander nummeriert
        cur.execute("SELECT id FROM pacht.vertrag WHERE id = %s FOR UPDATE;", (vertrag_id,))
        cur.execute(
            """
            SELECT COALESCE(MAX(version), 0) + 1 AS naechste, BOOL_OR(ist_aktiv) AS hat_aktive
            FROM pacht.dokument WHERE vertrag_id = %s AND dokument_art_code = %s;
            """,
            (vertrag_id, art_code),
        )
        info = cur.fetchone()
        aktiv = aktiv or not info["hat_aktive"]
        if aktiv:
            cur.execute(
                "UPDATE pacht.dokument SET ist_aktiv = FALSE WHERE vertrag_id = %s AND dokument_art_code = %s;",
                (vertrag_id, art_code),
            )
        return cls.insert_dokument(
            cur, vertrag_id, vertragsnummer, art_code,
            {**d, "version": info["naechste"], "ist_aktiv": aktiv}, ablage, basis, geschrieben,
        )

    def set_aktiv(self, dokument_id: int) -> None:
        """Macht eine (ältere) Version zur aktiven Version ihres Vertrags."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(
                "SELECT vertrag_id, dokument_art_code, version FROM pacht.dokument WHERE id = %s;", (dokument_id,)
            )
            row = cur.fetchone()
            if not row:
                raise KeyError(f"Dokument {dokument_id} existiert nicht.")
            if row["version"] is None:
                raise ValueError("Nur versionierte Dokumente haben eine aktive Version.")
            self._aktiviere(cur, row["vertrag_id"], row["dokument_art_code"], dokument_id)

    @staticmethod
    def _aktiviere(cur, vertrag_id: int, art_code: str, dokument_id: int | None) -> None:
        """Setzt `dokument_id` (ersatzweise die jüngste Version) als einzige aktive Version."""
        cur.execute(
            "UPDATE pacht.dokument SET ist_aktiv = FALSE WHERE vertrag_id = %s AND dokument_art_code = %s;",
            (vertrag_id, art_code),
        )
        cur.execute(
            """
            UPDATE pacht.dokument SET ist_aktiv = TRUE
            WHERE id = COALESCE(
                (SELECT id FROM pacht.dokument
                 WHERE id = %s AND vertrag_id = %s AND dokument_art_code = %s),
                (SELECT id FROM pacht.dokument
                 WHERE vertrag_id = %s AND dokument_art_code = %s
                 ORDER BY version DESC LIMIT 1)
            );
            """,
            (dokument_id, vertrag_id, art_code, vertrag_id, art_code),
        )
