"""Prüfung frei geschriebener SQL-Auswertungen im Client (Core #6) – nur eine zusätzliche Hürde; maßgeblich ist die
Prüfung in der Datenbank (tests/db_protokoll.py)."""
import pytest

from pachtkern import statistik_eigene as se


def test_einfache_abfrage_bleibt():
    assert se.sql_pruefen(" SELECT 'a;b' AS x FROM pacht.vertrag; ") == "SELECT 'a;b' AS x FROM pacht.vertrag"
    assert se.sql_pruefen("WITH v AS (SELECT 1 AS n) SELECT n FROM v").startswith("WITH")


@pytest.mark.parametrize("sql", [
    "DELETE FROM pacht.vertrag",
    "SELECT 1; DELETE FROM pacht.vertrag",
    "SELECT $$'$$; COMMIT; DELETE FROM pacht.vertrag; --'",
    "SELECT $x$ a $x$",
    "SELECT set_config('role', 'none', true)",
    "SELECT query_to_xml('select 1', true, false, '')",
    "SELECT * FROM dblink('host=x', 'select 1') AS t(a int)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_sleep(100)",
    "SELECT nextval('pacht.vertrag_id_seq')",
])
def test_abgelehnt(sql):
    with pytest.raises(ValueError):
        se.sql_pruefen(sql)
