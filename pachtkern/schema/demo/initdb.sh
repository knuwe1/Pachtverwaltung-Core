#!/bin/sh
# Basisschema (init/) und Demobestand (demo/) in einen frischen PostgreSQL-Container einspielen, sortiert nach dem
# Dateinamen (Core #15). Einbinden als /docker-entrypoint-initdb.d/pacht.sh, dazu init/ unter /pacht/init und demo/
# unter /pacht/demo. Ohne Demodaten genügt es, init/ selbst als docker-entrypoint-initdb.d einzubinden.
set -eu
for f in $(for g in /pacht/init/*.sql /pacht/demo/*.sql; do printf '%s %s\n' "${g##*/}" "$g"; done | sort | cut -d' ' -f2); do
  echo "pacht: $f"
  psql -v ON_ERROR_STOP=1 -q --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$f"
done
