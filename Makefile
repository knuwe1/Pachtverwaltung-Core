.PHONY: test schema-test pruefen

CONTAINER_ENGINE ?= $(shell command -v docker 2>/dev/null || command -v podman 2>/dev/null || echo docker)
POSTGIS_IMAGE = postgis/postgis:16-3.4@sha256:44126d872ac91993766c341e369c539e8196614321765d36a6f1bab0419a5fa5
GITLEAKS_IMAGE = ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f

# Tests ohne QGIS in einem schlanken Python-Container (Quelle nur lesend eingebunden)
test:
	$(CONTAINER_ENGINE) run --rm -v $(CURDIR):/kern:ro -e PYTHONPATH=/kern -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim \
		sh -c "pip install -q --root-user-action=ignore psycopg2-binary numpy pypdfium2 cryptography pytest && pytest -q -p no:cacheprovider /kern/tests"

# Basisschema in eine Wegwerf-PostGIS einspielen, danach die Schema-Aktualisierung zweimal ausführen
schema-test:
	$(CONTAINER_ENGINE) rm -f pachtkern_schema_test >/dev/null 2>&1 || true
	$(CONTAINER_ENGINE) run -d --name pachtkern_schema_test -e POSTGRES_DB=kommunal_pacht -e POSTGRES_USER=pacht_admin \
		-e POSTGRES_PASSWORD=pacht_geheim -v $(CURDIR)/pachtkern/schema/init:/pacht/init:ro -v $(CURDIR)/pachtkern/schema/demo:/pacht/demo:ro \
		-v $(CURDIR)/pachtkern/schema/demo/initdb.sh:/docker-entrypoint-initdb.d/pacht.sh:ro $(POSTGIS_IMAGE) >/dev/null
	@# bereit erst nach dem Neustart, der auf die Init-Skripte folgt (zweite Meldung „ready to accept connections“)
	until [ $$($(CONTAINER_ENGINE) logs pachtkern_schema_test 2>&1 | grep -c "ready to accept connections") -ge 2 ]; do \
		$(CONTAINER_ENGINE) logs pachtkern_schema_test 2>&1 | grep -q "ERROR" && { $(CONTAINER_ENGINE) logs --tail 20 pachtkern_schema_test; exit 1; }; \
		timeout 1 tail -f /dev/null || true; done
	$(CONTAINER_ENGINE) run --rm --network container:pachtkern_schema_test -v $(CURDIR):/kern:ro -e PYTHONPATH=/kern \
		-e POSTGRES_HOST=localhost -e POSTGRES_PORT=5432 -e POSTGRES_USER=pacht_admin -e POSTGRES_PASSWORD=pacht_geheim python:3.12-slim \
		sh -c "pip install -q --root-user-action=ignore psycopg2-binary numpy pypdfium2 cryptography && python -m pachtkern.schema && python -m pachtkern.schema --vorgaenge-bereinigen && python -m pachtkern.schema --pseudonymisieren --probelauf && python /kern/tests/db_protokoll.py"; \
	status=$$?; $(CONTAINER_ENGINE) rm -f pachtkern_schema_test >/dev/null; exit $$status

# Sicherheitsprüfung wie in der CI (Core #15): pip-audit der neuesten Abhängigkeiten, bandit, gitleaks
pruefen:
	$(CONTAINER_ENGINE) run --rm -v $(CURDIR):/kern:ro -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim sh -c "cp -r /kern /tmp/k && cd /tmp/k \
		&& pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore '.[alle]' pip-audit==2.10.1 bandit==1.9.4 \
		&& pip-audit && bandit -q -r pachtkern -ll -s B608"
	$(CONTAINER_ENGINE) run --rm -v $(CURDIR):/repo:ro -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory \
		-e GIT_CONFIG_VALUE_0=/repo $(GITLEAKS_IMAGE) git /repo --no-banner --redact --exit-code 1
