"""Verbindungsdaten ohne Standardkonto, mit TLS und Secret-Dateien (Sicherheitsprüfung 12/2026, Core #10)."""
import pytest

from pachtkern.db import DbConfig, ZugangsdatenFehlen

VARIABLEN = ("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
             "POSTGRES_PASSWORD_FILE", "POSTGRES_SSLMODE", "POSTGRES_SSLROOTCERT")


@pytest.fixture
def leer(monkeypatch):
    for v in VARIABLEN:
        monkeypatch.delenv(v, raising=False)
    return monkeypatch


def test_kein_standardkonto(leer):
    cfg = DbConfig.from_env()
    assert (cfg.user, cfg.password) == ("", "")
    assert "geheim" not in repr(DbConfig())
    with pytest.raises(ZugangsdatenFehlen, match="POSTGRES_USER"):
        cfg.verbindungsparameter()


def test_tls_und_secret_datei(leer, tmp_path):
    datei = tmp_path / "pw"
    datei.write_text("aus-datei\n", encoding="utf-8")
    leer.setenv("POSTGRES_USER", "pacht_app")
    leer.setenv("POSTGRES_PASSWORD", "aus-umgebung")
    leer.setenv("POSTGRES_PASSWORD_FILE", str(datei))
    leer.setenv("POSTGRES_SSLMODE", "verify-full")
    leer.setenv("POSTGRES_SSLROOTCERT", "/etc/ssl/pacht-ca.pem")
    p = DbConfig.from_env().verbindungsparameter(connect_timeout=5)
    assert p["password"] == "aus-datei" and p["user"] == "pacht_app"
    assert (p["sslmode"], p["sslrootcert"], p["connect_timeout"]) == ("verify-full", "/etc/ssl/pacht-ca.pem", 5)


def test_ohne_tls_angabe_keine_schluessel(leer):
    p = DbConfig(user="u", password="p").verbindungsparameter()
    assert "sslmode" not in p and "sslrootcert" not in p


def test_kein_passwort_im_quelltext():
    from pathlib import Path

    import pachtkern
    funde = [str(d) for d in Path(pachtkern.__file__).parent.rglob("*.py") if "pacht_geheim" in d.read_text("utf-8")]
    assert not funde, funde
