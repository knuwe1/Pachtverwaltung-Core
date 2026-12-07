# -*- coding: utf-8 -*-
"""
Datenbank-Verbindungsmanager für die Kommunale Pachtverwaltung (ohne QGIS).
Verbindungsdaten aus Umgebungsvariablen (Standard: Container localhost:55432). Das QGIS-Plugin ergänzt
in kommunal_pacht/core/db.py die Einstellungen aus dem QGIS-Profil (QSettings) und die Layer-URIs.
"""

from contextlib import contextmanager
from dataclasses import dataclass
import os

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None
    RealDictCursor = None


def umgebung(name: str, standard: str = "") -> str:
    """Wert einer Umgebungsvariable; ist `name_FILE` gesetzt, der Inhalt dieser Datei (Docker-/Kubernetes-Secrets)."""
    datei = os.environ.get(f"{name}_FILE", "")
    if datei:
        try:
            with open(datei, encoding="utf-8") as f:
                return f.read().rstrip("\r\n")
        except OSError as exc:
            raise RuntimeError(f"{name}_FILE: Datei nicht lesbar ({type(exc).__name__}).") from exc
    return os.environ.get(name, standard)


class ZugangsdatenFehlen(RuntimeError):
    """Benutzer oder Passwort der Datenbank sind nicht angegeben (kein stiller Rückfall auf ein Standardkonto)."""


@dataclass
class DbConfig:
    host: str = "localhost"
    port: int = 55432
    database: str = "kommunal_pacht"
    #: kein Vorgabe-Konto (Sicherheitsprüfung 12/2026, Core #10): früher still pacht_admin mit bekanntem Passwort
    user: str = ""
    password: str = ""
    schema_pacht: str = "pacht"
    schema_alkis: str = "public"
    srid: int = 25832
    #: TLS zur Datenbank (libpq): leer = Vorgabe von libpq bzw. PGSSLMODE; im Betrieb "verify-full" mit sslrootcert
    sslmode: str = ""
    sslrootcert: str = ""

    @classmethod
    def from_env(cls) -> "DbConfig":
        """Verbindungsdaten aus POSTGRES_HOST, _PORT, _DB, _USER, _PASSWORD (auch _PASSWORD_FILE), _SSLMODE, _SSLROOTCERT.
        Benutzer und Passwort haben keine Vorgabe – fehlen sie, scheitert die Verbindung mit klarer Meldung."""
        return cls(
            host=umgebung("POSTGRES_HOST", "localhost"),
            port=int(umgebung("POSTGRES_PORT", "55432")),
            database=umgebung("POSTGRES_DB", "kommunal_pacht"),
            user=umgebung("POSTGRES_USER"),
            password=umgebung("POSTGRES_PASSWORD"),
            sslmode=umgebung("POSTGRES_SSLMODE"),
            sslrootcert=umgebung("POSTGRES_SSLROOTCERT"),
        )

    def zugangsdaten_pruefen(self) -> None:
        if not self.user or not self.password:
            raise ZugangsdatenFehlen("Datenbankbenutzer und Passwort fehlen (POSTGRES_USER, POSTGRES_PASSWORD bzw. "
                                     "die Verbindungseinstellungen).")

    def verbindungsparameter(self, **weitere) -> dict:
        """Schlüsselwörter für psycopg2.connect – mit TLS-Einstellungen, wenn angegeben."""
        self.zugangsdaten_pruefen()
        p = {"host": self.host, "port": self.port, "dbname": self.database, "user": self.user,
             "password": self.password, **weitere}
        if self.sslmode:
            p["sslmode"] = self.sslmode
        if self.sslrootcert:
            p["sslrootcert"] = self.sslrootcert
        return p


class DatenbankUpdateErforderlich(RuntimeError):
    """Das Datenbankschema muss vom Eigentümer aktualisiert werden (`make db-update`, Issue #49)."""

    def __init__(self, was: str):
        super().__init__(
            f"Datenbank-Update erforderlich ({was}). Der angemeldete Datenbankbenutzer darf das Schema nicht "
            "ändern. Bitte die Administration bitten, das Update mit dem Eigentümer auszuführen "
            "(make db-update bzw. python -m pachtkern.schema)."
        )


#: Fehlercode der Datenbank, wenn eine laut Katalog vorgeschriebene Begründung fehlt (pacht.fn_vorgang_aktion_begruendung)
BEGRUENDUNG_FEHLT = "PB001"


class BegruendungFehlt(ValueError):
    """Die Datenbank hat eine Änderung abgelehnt: Der Katalog der Aktionen schreibt eine Begründung vor (#463).
    aktion/bezeichnung nennen die Aktion; pgcode und diag wie beim ursprünglichen Fehler."""

    def __init__(self, exc: Exception):
        self.pgcode = BEGRUENDUNG_FEHLT
        self.diag = getattr(exc, "diag", None)
        self.aktion = getattr(self.diag, "message_detail", None)
        self.bezeichnung = getattr(self.diag, "message_hint", None) or self.aktion or "diese Aktion"
        super().__init__(f"Für „{self.bezeichnung}“ ist eine Begründung vorgeschrieben. Bitte den Vorgang "
                         "wiederholen und einen Grund angeben.")


def ist_rechtefehler(exc: Exception) -> bool:
    """PostgreSQL-Fehler 42501 (insufficient_privilege, z. B. „must be owner“, „permission denied“) oder 25006
    (Schreibschutz der Sitzung im Parallelbetrieb, Issue #273)."""
    return getattr(exc, "pgcode", None) in ("42501", "25006")


def versionsmarke_aktuell(cur, schluessel: str, stand: str) -> bool:
    """Liest nur: Steht in pacht.einstellung die Versionsmarke einer Laufzeit-DDL in dieser Fassung?"""
    cur.execute("SELECT to_regclass('pacht.einstellung') IS NOT NULL AS vorhanden;")
    if not cur.fetchone()["vorhanden"]:
        return False
    cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (schluessel,))
    row = cur.fetchone()
    return bool(row) and row["wert"] == stand


def versionsmarke_setzen(cur, schluessel: str, stand: str) -> None:
    """Setzt die Versionsmarke nach dem Einspielen der Laufzeit-DDL (sofern pacht.einstellung existiert)."""
    cur.execute("SELECT to_regclass('pacht.einstellung') IS NOT NULL AS vorhanden;")
    if cur.fetchone()["vorhanden"]:
        cur.execute(
            """
            INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s)
            ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
            """,
            (schluessel, stand),
        )


#: Name der Anwendung in der Datenbank (application_name) – Quelle der Vorgangseinträge (core/vorgang.py)
ANWENDUNG = "Kommunale Pachtverwaltung"


def anmeldename() -> str:
    """Anmeldename am Arbeitsplatz (Windows- bzw. Linux-Benutzer) – der Akteur der Vorgänge."""
    import getpass

    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 – kein Benutzername ermittelbar
        return ""


def _option(wert: str) -> str:
    return wert.replace("\\", "\\\\").replace(" ", "\\ ")


def sitzungsoptionen() -> str:
    """Einstellungen jeder Verbindung: Akteur (pacht.bearbeiter) für die Vorgänge; mit der Umgebungsvariablen
    KOMMUNAL_PACHT_VORGANG=aus keine Erfassung (z. B. Tests) – nur für den Eigentümer wirksam (Core #8)."""
    teile = []
    login = anmeldename()
    if login:
        teile.append(f"-c pacht.bearbeiter={_option(login)}")
    if os.environ.get("KOMMUNAL_PACHT_VORGANG", "").lower() == "aus":
        teile.append("-c pacht.vorgang=aus")
    return " ".join(teile)


def _qualifiziert(tabelle: str) -> str:
    return tabelle if "." in tabelle else f"pacht.{tabelle}"


def tabellen_leeren(cur, tabellen: list[str]) -> set[str]:
    """Tabellen mit allen abhängigen leeren (TRUNCATE … CASCADE) und die Namen aller betroffenen Tabellen liefern
    (ohne Schema = pacht; Ergebnis wie übergeben: im Schema pacht ohne, sonst mit Schema). Ohne RESTART IDENTITY –
    das verlangt, Eigentümer der Sequenzen zu sein; die Sequenzen führt `sequenzen_nachfuehren` nach. So genügt für
    ersetzende Läufe der Web-Anwendung die Rolle pacht_bestand (Recht TRUNCATE) statt des Eigentümers (#367–#369)."""
    cur.execute(
        """
        WITH RECURSIVE abh(oid) AS (
            SELECT unnest(%s::regclass[])
            UNION
            SELECT c.conrelid FROM pg_constraint c JOIN abh ON c.confrelid = abh.oid WHERE c.contype = 'f'
        )
        SELECT DISTINCT n.nspname, r.relname FROM abh JOIN pg_class r ON r.oid = abh.oid
        JOIN pg_namespace n ON n.oid = r.relnamespace;
        """,
        ([_qualifiziert(t) for t in tabellen],),
    )
    betroffen = set()
    for r in cur.fetchall():
        schema, name = (r["nspname"], r["relname"]) if isinstance(r, dict) else (r[0], r[1])
        betroffen.add(name if schema == "pacht" else f"{schema}.{name}")
    cur.execute(f"TRUNCATE TABLE {', '.join(_qualifiziert(t) for t in tabellen)} CASCADE;")
    return betroffen


def sequenzen_nachfuehren(cur, tabellen) -> None:
    """Sequenzen der Tabellen (Spalten mit Sequenz, z. B. id oder ogc_fid) auf den höchsten Wert + 1 – wie RESTART
    IDENTITY bei leeren Tabellen, aber passend zu eingespielten Werten."""
    for tbl in sorted(tabellen):
        q = _qualifiziert(tbl)
        cur.execute("SELECT a.attname, pg_get_serial_sequence(%s, a.attname) AS seq FROM pg_attribute a "
                    "WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped;", (q, q))
        for zeile in cur.fetchall():
            spalte, seq = (zeile["attname"], zeile["seq"]) if isinstance(zeile, dict) else (zeile[0], zeile[1])
            if seq:
                cur.execute(f'SELECT setval(%s, COALESCE((SELECT MAX("{spalte}") FROM {q}), 0) + 1, false);', (seq,))


def mit_quelle(quelle: str):
    """Methoden-Dekorator: Datenbankänderungen der Methode (self.db) tragen in den Vorgängen diese Quelle."""
    import functools

    def deko(methode):
        @functools.wraps(methode)
        def huelle(self, *args, **kwargs):
            db = getattr(self, "db", None)
            if db is None or not hasattr(db, "sitzung"):
                return methode(self, *args, **kwargs)
            with db.sitzung(quelle=quelle):
                return methode(self, *args, **kwargs)
        return huelle
    return deko


class DatabaseManager:
    """Verwaltet PostgreSQL/PostGIS-Verbindungen."""

    def __init__(self, config: DbConfig = None):
        self.config = config or self.standard_config()
        #: Sitzungsangaben für die Vorgänge (siehe sitzung): Liste von {einstellung: wert}
        self._sitzung: list[dict[str, str]] = []
        #: Parallelbetrieb mit der Web-Anwendung, Stand passt nicht: alle Sitzungen schreibgeschützt (Issue #273)
        self.nur_lesen = False

    @staticmethod
    def standard_config() -> DbConfig:
        """Verbindungsdaten ohne ausdrückliche Angabe – im Plugin aus dem QGIS-Profil (überschrieben)."""
        return DbConfig.from_env()

    @contextmanager
    def sitzung(self, grund: str | None = None, quelle: str | None = None):
        """Begründung bzw. Quelle für alle Datenbankänderungen innerhalb des Blocks – die Trigger der Vorgänge
        übernehmen sie (pacht.aenderungsgrund, pacht.quelle). Verschachtelbar; innere Angaben gehen vor."""
        werte = {}
        if grund and grund.strip():
            werte["pacht.aenderungsgrund"] = grund.strip()
        if quelle:
            werte["pacht.quelle"] = quelle
        self._sitzung.append(werte)
        try:
            yield self
        finally:
            self._sitzung.pop()

    def _sitzungswerte(self) -> dict[str, str]:
        werte: dict[str, str] = {}
        for w in getattr(self, "_sitzung", []):
            werte.update(w)
        return werte

    def test_connection(self) -> tuple[bool, str]:
        """Prüft die Verbindung zum PostGIS-Container und gibt Status + PostGIS-Version zurück."""
        if psycopg2 is None:
            return False, "Python-Paket 'psycopg2' ist in dieser Python-Umgebung nicht installiert."
        try:
            with self.get_cursor() as cur:
                cur.execute("SELECT PostGIS_Full_Version();")
                row = cur.fetchone()
                version_info = row["postgis_full_version"] if row else "Unbekannt"
                return True, f"Verbunden mit {self.config.database}@{self.config.host}:{self.config.port}\n{version_info[:90]}..."
        except Exception as exc:
            return False, f"Verbindungsfehler ({self.config.host}:{self.config.port}): {exc}"

    @contextmanager
    def get_cursor(self, commit: bool = False):
        """Kontextmanager für Datenbankabfragen mit RealDictCursor."""
        if psycopg2 is None:
            raise RuntimeError("psycopg2 ist nicht verfügbar.")
        conn = psycopg2.connect(**self.config.verbindungsparameter(
            connect_timeout=5,
            application_name=ANWENDUNG,
            options=sitzungsoptionen() + (" -c default_transaction_read_only=on" if self.nur_lesen else ""),
        ))
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                for name, wert in self._sitzungswerte().items():  # Begründung/Quelle für die Vorgänge
                    cur.execute("SELECT set_config(%s, %s, false);", (name, wert))
                yield cur
            if commit:
                conn.commit()
        except Exception as exc:
            conn.rollback()
            if getattr(exc, "pgcode", None) == BEGRUENDUNG_FEHLT:
                raise BegruendungFehlt(exc) from exc
            raise
        finally:
            conn.close()
