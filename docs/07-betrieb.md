# 7 Betrieb

Dieses Kapitel richtet sich an Betrieb und Rechenzentrum. Es beschreibt, wie das System installiert, eingerichtet, aktualisiert, überwacht und gesichert wird. Kenntnisse des Codes sind nicht nötig.

Sicherheitsthemen stehen in Kapitel 8: Rollen und Rechte, Anmeldung, TLS-Einstellungen, Netzregeln, Härtung, Geheimnisse und Prüfspur. Dieses Kapitel nennt dort, wo es nötig ist, nur den Schritt und verweist auf Kapitel 8.

**Schreibweise in Befehlen.** Spitze Klammern sind Platzhalter, zum Beispiel `<server>`, `<datenbank>` oder `<kennung>`. Passwörter stehen nie in einem Befehl. Programme der Datenbank (`psql`, `pg_dump`, `createdb`) fragen das Passwort ab oder lesen es aus der Datei `~/.pgpass`. Programme der Pachtverwaltung lesen es aus einer Datei, deren Pfad in einer Variable mit der Endung `_FILE` steht (Abschnitt 7.5).

**Belege.** `C` steht für Pachtverwaltung-Core, `W` für Pachtverwaltung-Web, `Q` für Pachtverwaltung-QGIS.

## 7.1 Betriebsmodelle und Voraussetzungen

### Betriebsmodelle

| Modell | Zweck | Datenbank | Anmeldung | Beleg |
| --- | --- | --- | --- | --- |
| Plugin-Arbeitsplatz mit Produktivdatenbank | Sachbearbeitung in QGIS | PostgreSQL/PostGIS-Server der Kommune, eine Datenbank | persönliche Anmeldung je Person | Q / `qgis_plugin/kommunal_pacht/core/db.py` |
| Plugin in Entwicklung und Test | Ausprobieren, Entwickeln, Fachtest; nicht für echte Daten | Container `pacht_postgis` mit Demobestand | Eigentümerkonto des Containers | Q / `docker-compose.yml` |
| Web-Anwendung mit Docker Compose | ein Server im Rathaus | Container `db` mit Steuerdatenbank und einer Datenbank je Kommune | Keycloak im Container, ein Anmeldebereich je Kommune | W / `deploy/betrieb/docker-compose.yml` |
| Web-Anwendung mit Kubernetes | Rechenzentrum | PostgreSQL des Rechenzentrums | Keycloak des Rechenzentrums | W / `deploy/helm/pachtverwaltung/` |
| Demo-Umgebung | Entwicklung, Vorführung, Abnahme mit einer Kopie | Container `db` mit Demobestand „Musterstadt“ | Keycloak im Entwicklungsmodus mit Demokonten | W / `deploy/compose/docker-compose.yml` |

Die Demo-Umgebung ist nicht für den Betrieb gedacht. Sie hat Demokonten, Keycloak im Entwicklungsmodus und kein TLS. Den Betrieb im Rathaus deckt `deploy/betrieb/` ab.

| Merkmal | Demo-Umgebung (`deploy/compose`) | Web-Betrieb (`deploy/betrieb`) |
| --- | --- | --- |
| Zugang | `http://localhost:8090`, nur vom eigenen Rechner | HTTPS auf Port 443; Port 80 leitet weiter |
| Anmeldedienst | Keycloak `start-dev` mit Demo-Anmeldebereich `musterstadt` | Keycloak `start` mit eigener PostgreSQL-Datenbank, ein Anmeldebereich je Kommune ohne Beispielkonten |
| Geheimnisse | Zufallswerte in `deploy/compose/.env` | Dateien in `deploy/betrieb/geheim/`, als Docker-Secrets eingebunden |
| Datenbank | Port 55436 am eigenen Rechner, ohne TLS | kein veröffentlichter Port, nur interne Netze, TLS mit Zertifikatsprüfung |
| Umgebung (`PACHT_UMGEBUNG`) | `entwicklung` | `betrieb` |
| Datenbanksicherung | keine | `sichern.sh`, Übung mit `wiederherstellung-ueben.sh` |

Belege: W / `deploy/compose/docker-compose.yml`, `deploy/betrieb/docker-compose.yml`.

Plugin und Web-Anwendung arbeiten mit getrennten Datenbanken. Wechselt eine Kommune ins Web, übernimmt der Betrieb den Bestand einmalig (Abschnitt 7.4).

### Software

| Modell | Voraussetzung | Beleg |
| --- | --- | --- |
| Plugin-Arbeitsplatz | QGIS Desktop ab 3.28 | Q / `qgis_plugin/kommunal_pacht/metadata.txt` |
| Plugin-Arbeitsplatz | Python-Bibliotheken `psycopg2` und GDAL. QGIS bringt sie mit. Unter Linux kommen sie aus den Paketen `python3-psycopg2` und `python3-gdal`. | C / `pachtkern/db.py`, `pachtkern/nas_importer.py` |
| Plugin-Arbeitsplatz unter Linux | Tesseract mit deutschem Sprachpaket für die Texterkennung; optional `pdftotext` aus poppler | C / `pachtkern/pdf_lesen.py` |
| Produktivdatenbank des Plugins | PostgreSQL ab 14 mit PostGIS ab 3. Geprüft ist PostgreSQL 16 mit PostGIS 3.4. Benötigte Erweiterungen: `postgis`, `uuid-ossp`, `btree_gist`. | C / `pachtkern/schema/init/01_extensions.sql`, `.github/workflows/ci.yml` |
| Web mit Compose | Linux-Server mit Docker Engine und Compose-Plugin ab 2.24, `openssl`, `python3` (für `realm.sh`), `git` | W / `deploy/betrieb/geheimnisse.sh`, `deploy/betrieb/realm.sh` |
| Web mit Compose | DNS-Name der Anwendung, der auf den Server zeigt; Zertifikat aus der PKI der Kommune oder über ACME | W / `deploy/betrieb/nginx-tls.conf` |
| Web mit Kubernetes | Kubernetes ab 1.27 mit einem CNI, das NetworkPolicies durchsetzt; Helm ab 3.8; Ingress-Controller (Vorgabe `nginx`); TLS-Zertifikat als Secret | W / `deploy/helm/pachtverwaltung/Chart.yaml`, `values.yaml` |
| Web mit Kubernetes | PostgreSQL 16 mit PostGIS 3.4; ein Eigentümerkonto, das Datenbanken und Rollen anlegen darf; Keycloak mit einem Anmeldebereich je Kommune; eigene Image-Registry | W / `deploy/helm/pachtverwaltung/values.yaml` |
| alle Web-Modelle | Lesezugriff auf das Repository Pachtverwaltung-Core, das als Submodul `kern/` eingebunden ist | W / `.gitmodules` |
| Tablets im Außendienst | HTTPS mit gültigem Zertifikat; Safari auf iPadOS ab 16.4, Chrome auf Android, Edge oder Chrome auf Windows, jeweils aktuell | – |
| Build-Rechner des Plugins | Python 3, `make`; für Tesseract unter Windows eine vorhandene Windows-Installation von Tesseract | Q / `Makefile`, `scripts/vendor_ocr.py` |

Die Werkzeuge für Container (`docker` oder `podman`) wählen die Makefiles selbst. Die Variable `CONTAINER_ENGINE` legt sie fest (C, Q und W / `Makefile`).

### Hardware und Mengengerüst

Richtwerte für einen Server der Web-Anwendung mit Docker Compose:

| | Minimum | Empfohlen |
| --- | --- | --- |
| CPU | 2 Kerne | 4 Kerne (API mit 4 Prozessen, Worker für Texterkennung) |
| Arbeitsspeicher | 4 GB | 8 GB; 16 GB bei mehreren Kommunen auf einem Server |
| Plattenplatz | 20 GB | 100 GB für Datenbanken, Dokumente und Datenbanksicherungen; Datenbanksicherungen am besten auf einem anderen Datenträger |

Bei mehreren Kommunen wachsen vor allem Datenbanken und Dokumente. API, Worker und Keycloak teilen sich alle Kommunen.

Gemessener Speicherbedarf der Dienste in der Demo-Umgebung:

| Dienst | Speicher |
| --- | --- |
| Keycloak | 615 MB |
| API unter Last, je Prozess | 190 bis 210 MB |
| PostgreSQL/PostGIS mit Demobestand | 71 MB; im Betrieb mehr durch Zwischenspeicher |
| Worker in Ruhe | 11 MB; mit Texterkennung deutlich mehr |
| nginx | 5 MB |

Ressourcengrenzen der Vorlagen:

| Dienst | Compose: CPU und Speicher (Vorgabe) | Helm: Anforderung | Helm: Grenze |
| --- | --- | --- | --- |
| Datenbank | 2 Kerne, 4 GB | extern | extern |
| API | 2 Kerne, 2 GB | 500m, 512 Mi | 2 Kerne, 2 Gi |
| Worker | 2 Kerne, 2 GB | 250m, 512 Mi | 2 Kerne, 2 Gi |
| Keycloak | 2 Kerne, 2 GB | extern | extern |
| Keycloak-Datenbank | 1 Kern, 1 GB | extern | extern |
| Einrichtung | 1 Kern, 1 GB | 100m, 256 Mi | 1 Kern, 1 Gi |
| nginx (`web`) | 1 Kern, 512 MB | 50m, 64 Mi | 1 Kern, 256 Mi |

Belege: W / `deploy/betrieb/docker-compose.yml` (Variablen `PACHT_GRENZE_…`), `deploy/helm/pachtverwaltung/values.yaml`.

Je API-Prozess hält die API höchstens 10 Datenbankverbindungen je Kommune. Ist keine Verbindung frei, wartet eine Anfrage 10 Sekunden und endet dann mit 503 und `Retry-After: 5` (W / `server/pachtserver/mandanten.py`, `main.py`). Die Zahl der API-Prozesse (`PACHT_API_PROZESSE`) richtet sich nach den CPU-Kernen.

Mengengerüst einer übernommenen Pilotdatenbank: 8.541 Flurstücke, 273 Verträge, 297 Pachtflächen, 107 Pächter, 86 MB. Gemessen wurde mit einem erzeugten Bestand derselben Größe bei den Flurstücken und etwa der vierfachen Menge an Fachdaten (8.500 Flurstücke, 1.000 Verträge, 1.333 Pachtflächen, 400 Pächter):

| Messung in der Datenbank | Ergebnis |
| --- | --- |
| alle Migrationen auf einer leeren Datenbank | 1,3 s |
| Bestand anlegen, mit Triggern | 11,3 s |
| Vertragsliste über den Fachdienst, 1.000 Verträge | 52 ms |
| Vektorkachel der ganzen Gemarkung, 8.500 Flurstücke | 52 ms, 590 KB |
| Vektorkachel 1 × 1 km, 324 Flurstücke | 2,2 ms, 23 KB |

Die Datenbank ist nicht der Engpass. Der Engpass ist ein einzelner Python-Prozess der API. Deshalb läuft die API mit mehreren Prozessen. Die Messwerte der API mit 1 und 4 Prozessen stehen in Kapitel 4, Abschnitt 4.11. Die Messung lässt sich mit `make web-lasttest` wiederholen (W / `server/lasttest/lasttest.py`).

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Sizing je Bestandsgröße (Zahl der Kommunen, Flurstücke, Verträge, Dokumentvolumen) für Server und Datenbank.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Hardware-Anforderungen an Plugin-Arbeitsplätze und an den Datenbankserver des Plugins.

### Ports

| Port | Dienst | Modell | Beleg |
| --- | --- | --- | --- |
| 443, 80 | nginx (`web`); 80 leitet auf HTTPS um und beantwortet ACME-Prüfungen. Einstellbar mit `PACHT_HTTPS_PORT`, `PACHT_HTTP_PORT`. | Web mit Compose | W / `deploy/betrieb/docker-compose.yml` |
| 8443, 8080 | nginx im Container (HTTPS, HTTP) | Web mit Compose | W / `deploy/betrieb/nginx-tls.conf` |
| 8080 | nginx im Pod, Service `<release>-web` | Web mit Kubernetes | W / `deploy/helm/pachtverwaltung/templates/web.yaml` |
| 8000 | API im Container bzw. Pod; Prometheus fragt hier `/metrics` ab | Web | W / `server/Dockerfile` |
| 8080 | Keycloak im internen Netz, Pfad `/auth` | Web | W / `deploy/betrieb/docker-compose.yml` |
| 5432 | PostgreSQL im internen Netz; nicht veröffentlicht | Web | W / `deploy/betrieb/docker-compose.yml` |
| 3310 | Virenscanner ClamAV (optional) | Web | W / `deploy/helm/pachtverwaltung/values.yaml` |
| 8090 | Oberfläche der Demo | Demo-Umgebung | W / `deploy/compose/docker-compose.yml` |
| 55436 | Datenbank der Demo | Demo-Umgebung | W / `deploy/compose/docker-compose.yml` |
| 8025 | Test-Mailserver Mailpit der Demo | Demo-Umgebung | W / `deploy/compose/docker-compose.yml` |
| 55432 | Datenbank-Container des Plugins (`POSTGRES_PORT`), nur an `127.0.0.1` (`POSTGRES_BIND`) | Plugin, Entwicklung und Test | Q / `docker-compose.yml` |
| 55433 | vorübergehender Demo-Container für `make handbuch` und `make lageplan-referenz`, nur an `127.0.0.1` | Plugin, Entwicklung | Q / `Makefile` |
| 8080 | pgAdmin (Profil `tools`, `PGADMIN_PORT`), nur an `127.0.0.1` (`PGADMIN_BIND`) | Plugin, Entwicklung | Q / `docker-compose.yml` |

Die Produktivdatenbank des Plugins nutzt den Port, den der Datenbankserver vorgibt. Welche Netze und Ports von außen erreichbar sein dürfen, regelt Kapitel 8.

### Zuständigkeiten

| Aufgabe | Zuständig | Nachweis |
| --- | --- | --- |
| Server, Betriebssystem, Docker oder Kubernetes, Netz, Zertifikate | Betrieb (IT der Kommune oder Rechenzentrum) | Härtungs-Checkliste (Kapitel 8) |
| Datenbanksicherung und Wiederherstellungsübung | Betrieb | Vorlage A (Abschnitt 7.12) |
| Updates der Web-Anwendung, des Plugin-Pakets und der Datenbank | Betrieb nach Freigabe durch die Fachadministration | Vorlage B (Abschnitt 7.12) |
| Datenbank des Plugins: Installation, Datenbank-Update, ALKIS-Import, persönliche Anmeldungen der Arbeitsplätze | Administration mit dem Eigentümerkonto der Datenbank | – |
| Konten und Rollen im Anmeldebereich der Kommune | Mandantenadministration | Vorlage C (Abschnitt 7.12) |
| Stammdaten, Vorlagen, Importe in der Anwendung | Fachadministration | Vorgang (bei Importen) |
| Auswertung von Zugriffsprotokoll und Vorgängen | Prüfung und Revision (Rechnungsprüfung, Datenschutz) | – |

Kleine Kommunen fassen Aufgaben zusammen. Getrennt bleiben Betrieb und Prüfung sowie die Vergabe von Rollen (Mandantenadministration) und deren Nutzung (Sachbearbeitung).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.2 QGIS-Plugin installieren

### Produktivdatenbank aufbauen

Die Produktivdatenbank entsteht aus den Init-Skripten des Kerns, ohne den Demobestand. Die Skripte liegen im Plugin-Repository unter `kern/pachtkern/schema/init/` und im Plugin-Paket unter `kommunal_pacht/_kern/pachtkern/schema/init/`. Ihren Inhalt beschreibt Kapitel 2, Abschnitt 2.3.

1. Ein Eigentümerkonto für die Datenbank festlegen. Es dient nur der Installation, dem Datenbank-Update, dem ALKIS-Import und dem Wiederherstellen. Das Skript `01_extensions.sql` legt Erweiterungen an; das Konto braucht dafür das Recht, Erweiterungen anzulegen.

2. Eine leere Datenbank anlegen:

   ```bash
   createdb -h <server> -p <port> -U <eigentuemer> <datenbank>
   ```

3. Die Init-Skripte in Nummernfolge einspielen. Der Demobestand liegt in einem eigenen Verzeichnis (`schema/demo/`) und kommt so nicht mit:

   ```bash
   for f in kern/pachtkern/schema/init/*.sql; do
     psql -h <server> -p <port> -U <eigentuemer> -d <datenbank> -v ON_ERROR_STOP=1 -q -f "$f"
   done
   ```

4. Den ALKIS-Bestand einspielen (Abschnitt 7.10). Das Skript `02_public_alkis_mock.sql` legt die ALKIS-Tabellen nur an, wenn sie fehlen. Ein Bestand aus NorBIT alkisimport im Schema `public` bleibt unverändert.

5. Für jede Person eine persönliche Anmeldung anlegen (nächster Abschnitt).

> [!IMPORTANT]
> `schema/demo/06_seed_demo_data.sql` legt den Demobestand „Musterstadt“ an. Es gehört nie in eine Produktivdatenbank. Deshalb liegt es nicht in `schema/init/`: Wer dieses Verzeichnis als `docker-entrypoint-initdb.d` einbindet, bekommt nur das Basisschema (C / `pachtkern/schema/__init__.py`, `init_skripte(mit_demodaten=False)`).

### Persönliche Anmeldungen anlegen

Das Skript `09_rechte_arbeitsplatz.sql` legt die Gruppenrollen `pacht_lesen`, `pacht_arbeitsplatz` und `pacht_verwaltung` an. Jede Person bekommt eine eigene Anmeldung in einer dieser Rollen. Was die Rollen dürfen, steht in Kapitel 8.

Als Eigentümer des Schemas in `psql`:

```sql
CREATE ROLE m_muster LOGIN IN ROLE pacht_arbeitsplatz;   -- oder pacht_lesen, pacht_verwaltung
\password m_muster
```

`\password` fragt das Passwort ab und überträgt es nicht im Klartext. Eine Anmeldung später hochstufen:

```sql
GRANT pacht_verwaltung TO m_muster;
```

Beleg: C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql`.

### Plugin-Paket installieren

Das Plugin-Paket ist die Datei `kommunal_pacht-<version>.zip`. Wie es entsteht, steht in Abschnitt 7.11.

1. QGIS ab Version 3.28 starten.
2. **Erweiterungen → Erweiterungen verwalten und installieren … → Aus ZIP installieren** öffnen.
3. Die ZIP-Datei wählen und **Erweiterung installieren** klicken.
4. Unter **Installiert** die Erweiterung „Kommunale Pachtverwaltung (ALKIS / PostNAS)“ aktivieren. Danach gibt es die Werkzeugleiste und das Menü **Pachtverwaltung**.

Ein neues ZIP ersetzt beim Installieren die alte Version. Danach QGIS neu starten.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verteilung des Plugin-ZIP an die Arbeitsplätze (Softwareverteilung, Ablageort, Freigabe).

### Linux-Arbeitsplätze

Unter Linux liefert das Paket Tesseract nicht mit. Das Systemprogramm wird installiert:

```bash
sudo apt install tesseract-ocr tesseract-ocr-deu poppler-utils
```

Unter Windows ist Tesseract im Paket enthalten, wenn es beim Bauen bereitgestellt wurde (Abschnitt 7.10). Den Stand am Arbeitsplatz zeigt **Pachtverwaltung → System → Stammdaten … → Texterkennung**.

### Verbindung eintragen

1. **Pachtverwaltung → System → Datenbankverbindung …** öffnen.
2. Host, Port, Datenbank, Benutzer und Passwort der persönlichen Anmeldung eintragen.
3. Unter **TLS (sslmode)** die Stufe wählen: für den Datenbankserver `verify-full` und unter **CA-Zertifikat** die CA des Servers (PEM). Ohne Angabe gilt für entfernte Server `require`.
4. **Verbindung testen** klicken und speichern. Beim ersten Speichern fragt QGIS nach dem Master-Passwort seiner Authentifizierungsdatenbank bzw. lässt eines festlegen.

Das Plugin speichert Host, Port, Datenbank und TLS im QGIS-Profil des Arbeitsplatzes, Benutzer und Passwort verschlüsselt in der Authentifizierungsdatenbank von QGIS (Kapitel 6, Abschnitt 6.5). Wie der Zugang zur Datenbank zu beschränken ist, steht in Kapitel 8.

Nach dem Umstieg von einer Version vor Q #446 enthalten gespeicherte QGIS-Projekte noch Layer-Quellen mit dem Passwort. **GIS-Layer laden** stellt sie auf `authcfg` um; danach das Projekt einmal speichern. Ältere Kopien der Projektdatei löschen oder das Datenbank-Passwort ändern.

Ohne gespeicherte Werte nimmt das Plugin die Umgebungsvariablen `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` und `POSTGRES_PASSWORD`. Fehlen auch sie, gelten Host `localhost`, Port 55432 und Datenbank `kommunal_pacht`. Für Benutzer und Passwort gibt es keine Vorgabe; ohne sie verbindet sich das Plugin nicht (C / `pachtkern/db.py`, `DbConfig.from_env`).

Nie das Eigentümer- oder ein Superuser-Konto am Arbeitsplatz eintragen. Mit diesem Konto warnt das Plugin beim Verbinden und spielt Schemaänderungen selbst ein (Kapitel 6, Abschnitt 6.2).

Ein im Profil gespeicherter Port 5432 wird einmalig auf 55432 umgestellt, solange der Schlüssel `kommunal_pacht/db_port_migriert` fehlt. Nach dem Speichern im Dialog bleibt jeder Port erhalten (Q / `qgis_plugin/kommunal_pacht/core/db.py`).

### Plugin aus dem Repository (Entwicklung und Test)

Dieser Weg ist nur für Entwicklung und Test. Die Datenbank im Container meldet sich mit einem Superuser-Konto an. Datenbank und pgAdmin sind nur von diesem Rechner aus erreichbar.

1. Repository mit Kern klonen. Der Branch richtet sich nach dem Zweck: `main` für den abgenommenen Stand, `test` für den Fachbereichstest, `dev` für die Entwicklung.

   ```bash
   git clone --recurse-submodules -b <branch> <adresse>/Pachtverwaltung-QGIS.git
   cd Pachtverwaltung-QGIS
   ```

   In einem bestehenden Klon ohne Kern: `git submodule update --init`.

2. Optional eigene Verbindungsdaten festlegen: `cp .env.example .env` und die Werte eintragen. Ohne `.env` legt `make up` sie beim ersten Aufruf an, mit Zufallspasswörtern für Datenbank und pgAdmin (Q / `scripts/env_anlegen.py`). Gibt es das Daten-Volume schon, übernimmt sie das bisherige Vorgabe-Passwort, mit dem das Volume angelegt wurde. Die Datei ist nur für den eigenen Benutzer lesbar und nicht versioniert.

3. Den Datenbank-Container starten:

   ```bash
   make up
   ```

   Beim ersten Start spielt der Container alle Init-Skripte ein, auch den Demobestand „Musterstadt“. `docker compose ps` zeigt den Container `pacht_postgis` als `healthy`.

4. Das Plugin in das QGIS-Profil verlinken:

   ```bash
   make install-plugin
   ```

   Unter Windows (PowerShell) das Verzeichnis kopieren:

   ```powershell
   Copy-Item -Recurse -Force .\qgis_plugin\kommunal_pacht "$env:APPDATA\QGIS\QGIS3\profiles\default\python\plugins\kommunal_pacht"
   ```

   Unter macOS verlinken:

   ```bash
   ln -sfn "$(pwd)/qgis_plugin/kommunal_pacht" "$HOME/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/kommunal_pacht"
   ```

5. In QGIS das Plugin aktivieren (Kapitel 5, Abschnitt 5.2).

| Merkmal | Wert | Beleg |
| --- | --- | --- |
| Image und Container | `postgis/postgis:16-3.4` mit festem Digest, `pacht_postgis` | Q / `docker-compose.yml` |
| Port am Rechner | 55432 (`POSTGRES_PORT`), damit andere PostgreSQL-Instanzen nicht stören; nur an `127.0.0.1`. `POSTGRES_BIND=0.0.0.0` öffnet ihn ins Netz, dann vorher ein eigenes Passwort setzen. | Q / `docker-compose.yml` |
| Datenbank und Benutzer | `kommunal_pacht`, `pacht_admin` (`POSTGRES_DB`, `POSTGRES_USER`) | Q / `docker-compose.yml` |
| Daten | Volume `pachtvertragapp_postgis_data`; bleibt bei `make down` erhalten. Der Projektname `pachtvertragapp` ist fest, damit ein umbenannter Ordner die Daten weiter findet. | Q / `docker-compose.yml` |
| Init-Skripte | nur beim ersten Start mit leerem Volume | Q / `docker-compose.yml` |
| Gesundheitsprüfung | `pg_isready` alle 5 Sekunden | Q / `docker-compose.yml` |
| Neustart | `restart: unless-stopped` | Q / `docker-compose.yml` |
| pgAdmin | nur mit `make up-all` (Profil `tools`), `http://localhost:8080`; feste Version mit Digest, Anmeldung mit `PGADMIN_EMAIL` und `PGADMIN_PASSWORD` aus `.env` (Server-Modus) | Q / `docker-compose.yml` |

Eigene ALKIS-Daten spielt `nas_importer.py` ein (Abschnitt 7.10). Eine Katasterfortführung zum Ausprobieren erzeugt `make simulate-fortfuehrung`: Das erste aktiv verpachtete Vollflächen-Flurstück wird in zwei Nachfolger geteilt (Q / `db/queries/simulate_alkis_fortfuehrung.sql`). `make reset-db CONFIRM=ja` löscht die Datenbank und legt den Demobestand neu an.

`make reset-db`, `make uninstall` und `make simulate-fortfuehrung` laufen nur, wenn der Container ausschließlich den Demobestand „Musterstadt“ enthält; die beiden löschenden Ziele brauchen außerdem `CONFIRM=ja`. Läuft der Container nicht oder enthält er eigene Daten, brechen sie ab. Bewusst trotzdem: `ECHTDATEN=ja` (Q / `Makefile`).

### Deinstallieren

1. QGIS schließen oder die Erweiterung unter **Erweiterungen → Erweiterungen verwalten und installieren … → Installiert** deaktivieren.
2. Das Plugin-Verzeichnis aus dem QGIS-Profil entfernen.

   Linux:

   ```bash
   rm -rf ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/kommunal_pacht
   ```

   Windows (PowerShell):

   ```powershell
   Remove-Item -Recurse -Force "$env:APPDATA\QGIS\QGIS3\profiles\default\python\plugins\kommunal_pacht"
   ```

   macOS:

   ```bash
   rm -rf "$HOME/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/kommunal_pacht"
   ```

3. Optional die gespeicherten Einstellungen des Plugins aus dem QGIS-Profil löschen. In der Python-Konsole von QGIS:

   ```python
   from qgis.PyQt.QtCore import QSettings; QSettings().remove("kommunal_pacht")
   ```

4. Nur in der Entwicklungs- und Testumgebung: Container, Netz und Datenbank-Volume löschen. Das löscht alle Daten des Containers.

   ```bash
   make uninstall CONFIRM=ja
   ```

   Mit eigenen Daten im Container bricht das Ziel ab; bewusst löschen: `make uninstall CONFIRM=ja ECHTDATEN=ja`. `make uninstall` führt `docker compose --profile tools down -v --remove-orphans` aus und entfernt die Verknüpfung im QGIS-Profil (Q / `Makefile`). Das Image entfernt `docker rmi postgis/postgis:16-3.4`. Danach lässt sich der Klon löschen.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.3 Web-Anwendung installieren

### Installation mit Docker Compose

Im Betrieb laufen nur Stände aus dem Branch `main`, also Release-Tags `vX.Y.Z` (Kapitel 1, Abschnitt 1.6). Alle Befehle ab Schritt 2 laufen im Verzeichnis `deploy/betrieb/`.

1. Repository mit Kern klonen und den Release-Stand auschecken:

   ```bash
   git clone --recurse-submodules <adresse>/Pachtverwaltung-Web.git
   cd Pachtverwaltung-Web
   git checkout <vX.Y.Z>
   git submodule update --init
   cd deploy/betrieb
   ```

2. Die Einstellungen anlegen und `PACHT_DOMAIN` eintragen, ohne `https://`:

   ```bash
   cp .env.beispiel .env
   ```

   Die Datei enthält keine Passwörter. Alle Einstellungen stehen in Abschnitt 7.5.

3. Die Geheimnisse anlegen:

   ```bash
   ./geheimnisse.sh anlegen
   ```

   Das Skript legt in `geheim/` (Rechte 0700) Zufallswerte für den Eigentümer des Schemas, den technischen Benutzer der API, den Auswertungsbenutzer, den Bestandsbenutzer, Keycloak und seine Datenbank an, dazu den Schlüssel `mandanten_schluessel`, das Token `kennzahlen_token`, eine eigene CA für die Datenbank (10 Jahre gültig) und das TLS-Zertifikat der Datenbank (825 Tage gültig). Vorhandene Dateien bleiben unverändert. Außerdem trägt es `PACHT_DATEI_GID` (Gruppe des Benutzers) in `.env` ein (W / `deploy/betrieb/geheimnisse.sh`). Was die Geheimnisse schützen, steht in Kapitel 8.

4. Das Zertifikat für nginx in `zertifikate/` ablegen. Dafür gibt es drei Wege:

   | Weg | Vorgehen |
   | --- | --- |
   | eigenes Zertifikat | `zertifikat.pem` (Zertifikat mit Zwischenzertifikaten) und `schluessel.pem` ablegen, dann `chgrp <PACHT_DATEI_GID> zertifikate/*.pem` und `chmod 640 zertifikate/*.pem` |
   | ACME (Let's Encrypt) | nächster Abschnitt |
   | vorläufig | `./geheimnisse.sh selbstsigniert` erzeugt ein selbst signiertes Zertifikat für 30 Tage; Browser warnen davor |

5. Vollständigkeit und Rechte prüfen:

   ```bash
   ./geheimnisse.sh pruefen
   ```

   Das Skript meldet fehlende Dateien, falsche Rechte und ein Zertifikat, das in weniger als 14 Tagen abläuft.

6. Starten:

   ```bash
   docker compose up -d --build
   ```

   Der Dienst `einrichtung` legt beim ersten Start die Steuerdatenbank, die technischen Benutzer und die Rollen an. Bei jedem Start spielt er fällige Migrationen ein. API und Worker starten erst, wenn er erfolgreich beendet ist (W / `deploy/betrieb/docker-compose.yml`).

7. Den Anmeldedienst einrichten. Die Verwaltungsoberfläche ist `https://<PACHT_DOMAIN>/auth/admin/`. Der erste Administrator heißt `pacht-admin` (oder wie in `PACHT_KEYCLOAK_ADMIN` angegeben); sein Passwort steht in `geheim/keycloak_admin_passwort`. Die Oberfläche ist nur aus den Netzen erreichbar, die `nginx-verwaltung.conf` freigibt; die Vorgabe ist 10.0.0.0/8 und 192.168.0.0/16. Nach dem ersten Anmelden im Anmeldebereich `master` ein persönliches Administratorkonto anlegen und `pacht-admin` deaktivieren. Die Anforderungen an dieses Konto stehen in Kapitel 8.

8. Die tägliche Datenbanksicherung einrichten (Abschnitt 7.9) und die erste Kommune anlegen (Abschnitt 7.4).

> [!IMPORTANT]
> `geheim/` und `.env` müssen ebenfalls gesichert werden, aber getrennt von den Datenbanksicherungen. Ohne die Datei `mandanten_schluessel` kommen API und Worker nach einer Wiederherstellung nicht mehr in die Datenbanken der Kommunen.

Die Netzfreigabe in `nginx-verwaltung.conf` ändert der Betrieb in der Datei und lädt nginx danach neu: `docker compose exec web nginx -s reload`. Docker-Netze (172.16.0.0/12) dürfen dort nicht stehen (Kapitel 8).

### Zertifikat über ACME

Voraussetzung: `PACHT_DOMAIN` zeigt öffentlich auf den Server, Port 80 ist aus dem Internet erreichbar, `PACHT_ACME_EMAIL` steht in `.env`.

1. Ein vorläufiges Zertifikat erzeugen, damit nginx startet, und nginx starten:

   ```bash
   ./geheimnisse.sh selbstsigniert
   docker compose up -d web
   ```

2. Das Zertifikat ausstellen lassen:

   ```bash
   docker compose --profile acme run --rm --entrypoint certbot certbot certonly --webroot -w /var/www/acme \
     -d "$(sed -n 's/^PACHT_DOMAIN=//p' .env)" --email "$(sed -n 's/^PACHT_ACME_EMAIL=//p' .env)" --agree-tos \
     --no-eff-email --deploy-hook /acme-haken.sh
   docker compose exec web nginx -s reload
   ```

3. Die Erneuerung starten. Der Dienst `certbot` prüft alle 12 Stunden:

   ```bash
   docker compose --profile acme up -d certbot
   ```

4. `COMPOSE_PROFILES=acme` in `.env` eintragen. Sonst muss jeder spätere `docker compose`-Befehl `--profile acme` enthalten.

`acme-haken.sh` legt Zertifikat und Schlüssel nach jeder Ausstellung in `zertifikate/` ab. nginx lädt sie spätestens nach 6 Stunden neu (W / `deploy/betrieb/acme-haken.sh`, `docker-compose.yml`).

### Automatischer Start

Datenbanken, API, Worker, Keycloak, nginx und `certbot` haben `restart: unless-stopped`. Sie starten nach einem Neustart des Rechners von selbst, wenn Docker beim Systemstart startet (`systemctl is-enabled docker`). Der Dienst `einrichtung` läuft nur bei `docker compose up`. `docker compose down` hält alles dauerhaft an (W / `deploy/betrieb/docker-compose.yml`).

### Installation mit Kubernetes

Das Helm-Chart `deploy/helm/pachtverwaltung` enthält API, Worker und Oberfläche. PostgreSQL und Keycloak betreibt das Rechenzentrum selbst; das Chart verbindet sich nur mit ihnen.

| Teil des Charts | Inhalt |
| --- | --- |
| API | Deployment (Vorgabe 2 Pods mit je 2 uvicorn-Prozessen), Probes auf `/api/gesundheit` (Start, Leben) und `/api/bereit` (Bereitschaft), Service `<release>-api` auf Port 8000 |
| Worker | ein Deployment je Gruppe aus `worker.gruppen`, ohne Service |
| Oberfläche | nginx aus dem Web-Image mit eigener Konfiguration (ConfigMap), Service `<release>-web` auf Port 8080, Ingress mit TLS |
| Einrichtung | Job vor Installation und vor jedem Update (Helm-Hook `pre-install,pre-upgrade`): Steuerdatenbank, technische Benutzer, Kommunen aus `mandanten`, Migrationen; API und Worker starten erst danach |
| Schutz | NetworkPolicies je Teil, PodSecurity `restricted`, Ressourcengrenzen, PodDisruptionBudgets (`minAvailable: 1`), kein ServiceAccount-Token in den Pods (Kapitel 8) |
| Geheimnisse | zwei Kubernetes-Secrets, von außen angelegt oder über den External Secrets Operator |

Belege: W / `deploy/helm/pachtverwaltung/templates/`.

1. Die Images bauen und in die eigene Registry übertragen. Für die API gilt das Ziel `betrieb` (Abschnitt 7.11):

   ```bash
   docker build -f server/Dockerfile --target betrieb -t <registry>/pachtverwaltung/api:<version> .
   docker build -f client/Dockerfile -t <registry>/pachtverwaltung/web:<version> .
   ```

2. Den Namespace anlegen und PodSecurity `restricted` erzwingen:

   ```bash
   kubectl create namespace pacht
   kubectl label namespace pacht pod-security.kubernetes.io/enforce=restricted
   ```

3. Die Secrets anlegen. Die Werte liegen in Dateien, nicht im Befehl:

   ```bash
   kubectl -n pacht create secret generic pachtverwaltung \
     --from-file=app_db_passwort=<datei> --from-file=mandanten_schluessel=<datei> \
     --from-file=auswertung_db_passwort=<datei> --from-file=bestand_db_passwort=<datei> \
     --from-file=kennzahlen_token=<datei> --from-file=db_ca.pem=<datei>
   kubectl -n pacht create secret generic pachtverwaltung-admin --from-file=admin_passwort=<datei>
   ```

   | Secret | Schlüssel | genutzt von |
   | --- | --- | --- |
   | `pachtverwaltung` (`secrets.name`) | `app_db_passwort`, `mandanten_schluessel`, `auswertung_db_passwort`, `bestand_db_passwort`, `kennzahlen_token`, `db_ca.pem` (nur bei `sslmode` `verify-ca` oder `verify-full`) | API, Worker, Einrichtung; jeder Pod bekommt nur die Schlüssel, die er braucht |
   | `pachtverwaltung-admin` (`secrets.adminName`) | `admin_passwort` (Eigentümer des Schemas) | nur der Einrichtungs-Job |

   Mit dem External Secrets Operator (`external-secrets.io/v1`) stattdessen `externalSecrets.enabled: true`, `secretStore` und je Schlüssel die Quelle unter `laufzeit` bzw. `admin` setzen. Die ExternalSecrets entstehen vor der Einrichtung. Die erzeugten Secrets bleiben bei `helm uninstall` stehen und werden von Hand gelöscht.

4. Eine Wertedatei `werte.yaml` schreiben. Alle Werte stehen in Abschnitt 7.5. Beispiel:

   ```yaml
   images:
     api: { repository: <registry>/pachtverwaltung/api, digest: "sha256:…" }
     web: { repository: <registry>/pachtverwaltung/web, digest: "sha256:…" }
   domain: <domain>
   datenbank:
     host: <datenbankserver>
     sslmode: verify-full
     ziele: [{ namespaceSelector: { matchLabels: { kubernetes.io/metadata.name: datenbanken } } }]
   keycloak:
     oeffentlichUrl: https://<anmeldedienst>/auth
     intern: http://<keycloak-service>:8080
     ziele: [{ namespaceSelector: { matchLabels: { kubernetes.io/metadata.name: keycloak } } }]
   mandanten:
     - { kennung: <kennung-a>, name: <Name A>, dbName: pacht_<kennung_a>, neu: true }
     - { kennung: <kennung-b>, name: <Name B>, dbName: pacht_<kennung_b> }   # aus dem Plugin übernommen
   worker:
     gruppen:
       - { name: alle, replicas: 1 }
       - { name: <kennung-a>, replicas: 2, mandanten: [<kennung-a>] }
   networkPolicy:
     prometheus: [{ namespaceSelector: { matchLabels: { kubernetes.io/metadata.name: monitoring } } }]
   ```

5. Installieren und das Protokoll der Einrichtung prüfen:

   ```bash
   helm install pacht deploy/helm/pachtverwaltung -n pacht -f werte.yaml --wait
   kubectl -n pacht logs job/pacht-einrichtung
   ```

> [!IMPORTANT]
> `mandanten_schluessel` muss zusätzlich mit dem Tresor gesichert werden. Ohne ihn kommen API und Worker nicht mehr in die Datenbanken der Kommunen.

**Anmeldung.** In der Vorgabe erreichen Browser Keycloak unter einer eigenen Adresse (`keycloak.oeffentlichUrl`). Soll Keycloak unter `https://<domain>/auth` erscheinen, `keycloak.ueberWeb: true` setzen und `oeffentlichUrl` passend eintragen.

**TLS und Proxy.** TLS endet am Ingress. nginx übernimmt die Adresse des Browsers aus `X-Forwarded-For` nur von den Adressen in `web.vertrauteProxies` (Kapitel 8).

**Worker je Kommune.** Jeder Worker bearbeitet jede seiner Kommunen in einem eigenen Thread. Eine große Kommune bekommt eine eigene Gruppe mit eigenem Deployment und eigener Zahl von Pods. Die Gruppe ohne `mandanten` übernimmt alle übrigen Kommunen; `PACHT_WORKER_AUSSER` setzt das Chart selbst. Mehrere Pods derselben Gruppe teilen sich die Hintergrundaufgaben (W / `deploy/helm/pachtverwaltung/templates/worker.yaml`; Kapitel 4, Abschnitt 4.7).

Das Chart wird in der CI mit `helm lint`, `helm template` und kubeconform geprüft (Abschnitt 7.11).

### Demo-Umgebung

Die Demo läuft auf einem Entwicklungsrechner mit Docker. Sie nutzt eine eigene Datenbank mit dem Demobestand „Musterstadt“, getrennt von der Datenbank des Plugins.

1. Repository mit Kern klonen:

   ```bash
   git clone --recurse-submodules <adresse>/Pachtverwaltung-Web.git
   cd Pachtverwaltung-Web
   ```

2. Starten:

   ```bash
   make web-up
   ```

3. `http://localhost:8090/musterstadt` im Browser öffnen und mit einem Demokonto des Anmeldebereichs `musterstadt` anmelden (Kapitel 8).

| Thema | Regel | Beleg |
| --- | --- | --- |
| Zugangsdaten | Beim ersten Aufruf legt `deploy/compose/zugangsdaten.sh anlegen` die Datei `deploy/compose/.env` mit Zufallswerten an (Rechte 600, nicht versioniert). Ohne die Datei bricht Compose ab. | W / `Makefile`, `deploy/compose/zugangsdaten.sh` |
| Passwort des Eigentümers des Schemas | Vor jedem Start setzt `zugangsdaten.sh abgleichen` das Passwort von `pacht_admin` in der Demo-Datenbank auf den Wert aus `.env`. | W / `deploy/compose/zugangsdaten.sh` |
| Einrichtung | Der Dienst `einrichtung` ruft `verwaltung einrichten-demo` auf. Der Befehl trägt die Kommune `musterstadt` mit der Datenbank `kommunal_pacht` ein und entzieht `PUBLIC` dabei das Recht `CONNECT` auf diese Datenbank (wie `--connect-einschraenken`). | W / `deploy/compose/docker-compose.yml`, `server/pachtserver/verwaltung.py` |
| Erreichbarkeit | Datenbank (55436) und Oberfläche (8090) hören nur an `127.0.0.1`. `PACHT_DEMO_ADRESSE=0.0.0.0` öffnet beide für das Netz; dann verweigert `make web-pilot` echte Daten. | W / `deploy/compose/docker-compose.yml`, `pilot_kopie.sh` |
| Test-Mailserver | Mailpit nimmt alle E-Mails an und stellt keine zu. Anzeige unter `http://localhost:8025`. `einrichten-demo` trägt ihn für Musterstadt als Mailversand ein, wenn `PACHT_DEMO_SMTP_HOST` gesetzt ist. | W / `deploy/compose/docker-compose.yml`, `server/pachtserver/verwaltung.py` |
| Neustart | Alle Dienste außer `einrichtung` starten nach einem Neustart des Rechners von selbst. `make web-down` hält alles dauerhaft an. | W / `deploy/compose/docker-compose.yml` |
| Interne Kartendienste | `PACHT_KARTEN_ERLAUBTE_SERVER=<liste> make web-up` übernimmt die Freigabe aus der Shell. | W / `deploy/compose/docker-compose.yml` |

**Pilotkopie.** `make web-pilot` kopiert die Arbeitsdatenbank des Plugins in die Demo und trägt sie als Kommune `pilot` mit eigenem Anmeldebereich `pilot` ein. Das Skript liest die Quelle nur. Es bricht ab, wenn die Demo keine eigenen Zugangsdaten hat, aus dem Netz erreichbar ist, Quelle und Ziel derselbe Container sind oder die Quelle schon Migrationen der Web-Anwendung hat. Nach dem Kopieren vergleicht es Anzahlen und Prüfkette, spielt die Migrationen ein und prüft, dass die Quelle unverändert ist. Die Kopie erhält keinen Eintrag für den Mailversand und versendet keine Pächter-Pakete per E-Mail. `make web-pilot-entfernen` löscht Kopie, Kommune und Anmeldebereich wieder (W / `deploy/compose/pilot_kopie.sh`).

> [!IMPORTANT]
> Die Pilotkopie enthält echte Daten. Nach der Abnahme `make web-pilot-entfernen` ausführen.

Das Plugin lässt sich für einen Test mit der Kopie verbinden: Host `localhost`, Port 55436, Datenbank `pacht_pilot`, Benutzer `pacht_admin`, Passwort aus der Variable `PACHT_DEMO_DB_PASSWORT` in `deploy/compose/.env`.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.4 Kommune einrichten

Eine Kommune heißt in der Web-Anwendung Mandant. Sie hat eine Kennung aus Kleinbuchstaben, Ziffern und Bindestrichen (Kapitel 4). Die Kennung ist in der Vorgabe auch der Name ihres Anmeldebereichs in Keycloak.

### Kommune anlegen mit Docker Compose

Alle Befehle laufen in `deploy/betrieb/`. Der Dienst `einrichtung` hat die Zugangsdaten des Eigentümers des Schemas.

1. Den Anmeldebereich erzeugen:

   ```bash
   ./realm.sh <kennung> "<Name der Kommune>"
   ```

   Das Skript schreibt `keycloak/<kennung>-realm.json` mit den Rollen und dem Client der Anwendung, ohne Konten. Die Sicherheitseinstellungen des Anmeldebereichs stehen in Kapitel 8 (W / `deploy/betrieb/realm.sh`).

2. In der Verwaltungsoberfläche von Keycloak **Create realm** wählen, die Datei hochladen, danach die Konten anlegen und Rollen zuweisen.

3. Die Datenbank anlegen. Für eine Kommune ohne Bestand entsteht eine leere Datenbank mit Basisschema, ohne Demodaten:

   ```bash
   docker compose run --rm einrichtung python -m pachtserver.verwaltung datenbank-anlegen --db-host db --db-name pacht_<kennung>
   ```

   Kommt der Bestand aus dem Plugin, stattdessen die Schritte 2 bis 4 der Übernahme ausführen (nächster Abschnitt).

4. Die Kommune eintragen. Dabei entsteht ihr eigener Datenbankbenutzer `pacht_app_<kennung>`:

   ```bash
   docker compose run --rm einrichtung python -m pachtserver.verwaltung mandant-anlegen --kennung <kennung> \
     --name "<Name der Kommune>" --db-host db --db-name pacht_<kennung> --anmeldebereich <kennung> --connect-einschraenken
   ```

   Was `--connect-einschraenken` bewirkt, steht in Kapitel 8. Sollen QGIS-Arbeitsplätze diese Datenbank danach direkt nutzen, gibt man jede Anmeldung einzeln frei:

   ```sql
   GRANT CONNECT ON DATABASE "pacht_<kennung>" TO <anmeldename>;
   ```

5. Die Migrationen einspielen:

   ```bash
   docker compose run --rm einrichtung python -m pachtserver.migration hochziehen --mandant <kennung>
   ```

6. Anmelden und einen Vertrag oder die Karte öffnen.

### Kommune anlegen mit Kubernetes

Jeder Eintrag unter `mandanten` in der Wertedatei wird bei jeder Einrichtung angelegt bzw. aktualisiert. Der Lauf ist wiederholbar.

1. Den Anmeldebereich in Keycloak anlegen. Als Vorlage dient `deploy/betrieb/realm.sh`; die Adressen sind anzupassen.
2. Den Eintrag ergänzen. Mit `neu: true` entsteht eine leere Datenbank mit Basisschema (`verwaltung datenbank-anlegen`). Ohne `neu` muss die Datenbank schon bestehen, zum Beispiel aus der Übernahme aus dem Plugin.
3. `helm upgrade` ausführen.

| Feld | Bedeutung | Vorgabe |
| --- | --- | --- |
| `kennung` | Kennung der Kommune; ohne Apostroph | Pflicht |
| `name` | Anzeigename; ohne Apostroph | Pflicht |
| `dbName` | Name der Datenbank | Pflicht |
| `dbHost`, `dbPort` | Datenbankserver der Kommune; dessen Adresse gehört auch in `datenbank.ziele` | `datenbank.host`, `datenbank.port` |
| `neu` | leere Datenbank mit Basisschema anlegen | nein |
| `anmeldebereich` | Anmeldebereich in Keycloak | die Kennung |
| `connectEinschraenken` | `false` lässt `--connect-einschraenken` weg (Kapitel 8) | eingeschaltet |

Beleg: W / `deploy/helm/pachtverwaltung/templates/einrichtung.yaml`. Eine Kommune zu entfernen ist bewusst kein Teil des Charts.

### Übernahme aus dem Plugin

Plugin und Web-Anwendung nutzen getrennte Datenbanken. Wechselt eine Kommune ins Web, kopiert der Betrieb die Datenbank des Plugins einmalig, trägt sie als Kommune ein und bringt sie mit den Migrationen auf den Stand der Web-Anwendung. Die Quelle wird nur gelesen.

Vorher klären:

| Punkt | Regel |
| --- | --- |
| Übernahmestichtag | Ab der Übernahme wird nur noch im Web gearbeitet. Spätere Änderungen im Plugin kommen nicht mehr mit. |
| Stand der Quelle | Die Datenbank des Plugins ist mit dem Datenbank-Update auf dem Stand der installierten Plugin-Version (Abschnitt 7.7). |
| Dokumentablage | Liegen Dokumente im Dateisystem, braucht der Server Zugriff auf die Freigabe und die Zuordnung `PACHT_ABLAGE_ZUORDNUNG` (Abschnitt „Dateisystem-Ablage“ unten). Dateitypen, die die Web-Anwendung nie annimmt, nennt Kapitel 8. |
| Anmeldebereich | Für die Kommune gibt es einen Anmeldebereich mit den Rollen und Konten. |

Ablauf:

1. Die Arbeitsplätze melden sich im Plugin ab. Zur Sicherheit eine Datenbanksicherung der Quelle ziehen (Abschnitt 7.9).

2. Die Quelle kopieren, nur lesend:

   ```bash
   pg_dump -h <quellserver> -U <eigentuemer> -d <quelldatenbank> -Fc --no-owner --no-privileges -f plugin.dump
   ```

3. Eine leere Datenbank anlegen und den Dump einspielen. `pg_dump` setzt einen leeren Suchpfad; Trigger mit Bedingungen auf Geometrien fänden die PostGIS-Operatoren dann nicht. Deshalb mit Suchpfad `public` einspielen.

   Auf einem Datenbankserver mit Netzzugang:

   ```bash
   createdb -h <zielserver> -U <eigentuemer> pacht_<kennung>
   pg_restore -f - --no-owner --no-privileges plugin.dump \
     | sed "s/^SELECT pg_catalog.set_config('search_path', '', false);/SELECT pg_catalog.set_config('search_path', 'public', false);/" \
     | psql -h <zielserver> -U <eigentuemer> -d pacht_<kennung> -v ON_ERROR_STOP=1 -q
   ```

   Mit Docker Compose hat die Datenbank keinen veröffentlichten Port. Dann in `deploy/betrieb/`:

   ```bash
   docker compose exec -T db createdb -U pacht_admin pacht_<kennung>
   pg_restore -f - --no-owner --no-privileges plugin.dump \
     | sed "s/^SELECT pg_catalog.set_config('search_path', '', false);/SELECT pg_catalog.set_config('search_path', 'public', false);/" \
     | docker compose exec -T db psql -U pacht_admin -d pacht_<kennung> -v ON_ERROR_STOP=1 -q
   ```

4. Die Vollständigkeit prüfen. Die Anzahl der Flurstücke, Verträge, Pächter, Pachtflächen, Dokumente und Vorgangseinträge ist in Quelle und Kopie gleich. Die Prüfkette der Vorgänge hat keinen Befund:

   ```sql
   SELECT count(*) FROM pacht.fn_vorgang_pruefen();   -- 0 erwartet
   ```

5. Die Kommune eintragen und die Migrationen einspielen. Mit Compose wie in den Schritten 4 und 5 von „Kommune anlegen mit Docker Compose“. Außerhalb von Compose mit den Variablen `PACHT_ADMIN_USER`, `PACHT_ADMIN_PASSWORT_FILE` und `PACHT_STEUER_HOST`:

   ```bash
   python -m pachtserver.verwaltung mandant-anlegen --kennung <kennung> --name "<Name der Kommune>" \
     --db-host <zielserver> --db-name pacht_<kennung> --anmeldebereich <kennung> --connect-einschraenken
   python -m pachtserver.migration hochziehen --mandant <kennung>
   ```

   Mit Kubernetes: Eintrag unter `mandanten` ohne `neu` und `helm upgrade`.

6. Anmelden und stichprobenartig Verträge, Karte, Dokumente und Vorgänge prüfen. Danach die Datenbank des Plugins archivieren oder nur noch lesend vorhalten.

Die Migrationen ergänzen das Schema nur. Eine erneute Übernahme in eine neue, leere Zieldatenbank ist jederzeit möglich. Dieselben Schritte führt `make web-pilot` in der Demo aus (Abschnitt 7.3).

### Kommune auf eigenen Datenbankbenutzer umstellen

Eine Kommune ohne Eintrag in `mandant.db_user` nutzt den gemeinsamen technischen Benutzer `PACHT_APP_DB_USER`; im Betrieb warnt die API dann im Protokoll (Kapitel 8, Abschnitt 8.3). So erhält sie ihren eigenen Benutzer `pacht_app_<kennung>`:

1. `PACHT_MANDANTEN_SCHLUESSEL` bzw. `PACHT_MANDANTEN_SCHLUESSEL_FILE` für Einrichtung, API und Worker bereitstellen (Abschnitt 7.5).
2. `python -m pachtserver.verwaltung steuerung-einrichten` ausführen. Der Befehl ergänzt die Spalte `db_user` in der Steuerdatenbank.
3. `mandant-anlegen` mit denselben Angaben wie beim Anlegen wiederholen (Abschnitt „Kommune anlegen mit Docker Compose“, Schritt 4). Der Befehl legt den Benutzer an und trägt ihn in `mandant.db_user` ein.
4. API und Worker neu starten, mit Docker Compose `docker compose restart api worker`.

Danach verbinden sich API und Worker mit der Datenbank der Kommune nur noch über deren eigenen Benutzer. Den gemeinsamen Benutzer brauchen sie für diese Kommune nur noch zum Lesen der Steuerdatenbank (W / `server/pachtserver/mandanten.py`, `server/pachtserver/verwaltung.py`).

### Plugin von einer Web-Datenbank fernhalten

Das Plugin erkennt eine Datenbank der Web-Anwendung an der Tabelle `pacht_migration.angewendet` und ändert ihr Schema nicht (Kapitel 1, Abschnitt 1.4). Für eine dauerhafte Sperre schaltet der Betrieb das Plugin in dieser Datenbank auf „nur lesen“:

```sql
INSERT INTO pacht.einstellung (schluessel, wert) VALUES ('plugin.modus', 'nur_lesen')
ON CONFLICT (schluessel) DO UPDATE SET wert = EXCLUDED.wert;
```

Die Einstellung wirkt nur in einer Datenbank der Web-Anwendung (Q / `qgis_plugin/kommunal_pacht/core/parallelbetrieb.py`). Wer sie setzen darf, steht in Kapitel 8.

### Einstellungen einer Kommune setzen

Einstellungen des Betriebs je Kommune stehen in der Steuerdatenbank, Tabelle `mandant`, Spalte `einstellungen` (JSON). Alle Schlüssel stehen in Abschnitt 7.5. Mit Docker Compose in `deploy/betrieb/`:

```bash
docker compose exec -T db psql -U pacht_admin -d pacht_steuerung -c \
  "UPDATE mandant SET einstellungen = einstellungen || '{\"statistik_stichtag_monatlich\": false}'::jsonb WHERE kennung = '<kennung>';"
```

Die API liest das Verzeichnis der Kommunen mit einem Zwischenspeicher von 30 Sekunden (W / `server/pachtserver/mandanten.py`). Der Worker prüft alle 30 Sekunden auf neue und entfernte Kommunen (Kapitel 4, Abschnitt 4.7).

### Kartendienste

Die Fachadministration schaltet freie Dienste ein und richtet eigene Dienste ein (Kapitel 3). Der Betrieb hat drei Aufgaben:

| Aufgabe | Vorgehen | Beleg |
| --- | --- | --- |
| Dienste des Betriebs je Kommune | Schlüssel `hintergrund` in `mandant.einstellungen`, zum Beispiel ein Luftbild des Landes. Felder wie in Kapitel 4, Abschnitt 4.5. | W / `server/pachtserver/kartendienste.py` |
| interne Server freigeben | `PACHT_KARTEN_ERLAUBTE_SERVER` an API und Worker setzen. Einträge durch Komma getrennt: Servername, IP-Adresse oder `.endung` für alle Server darunter. Freigegebene Server dürfen auch `http://` nutzen. Die Seite *Verwaltung → Kartendienste* zeigt die Freigaben. | W / `server/pachtserver/kartendienste.py` |
| ausgehende Verbindungen | Der Server braucht HTTPS zu `sgx.geodatenzentrum.de` (Grundkarte, Außendienst-Pakete) und zu den Anbietern der eingeschalteten Dienste. | W / `server/pachtserver/karte.py` |

Beispiel für einen Dienst des Betriebs:

```sql
UPDATE mandant SET einstellungen = einstellungen || '{"hintergrund": [{"id": "dop", "titel": "Luftbild",
  "typ": "wms", "url": "https://<dienst>/wms", "layer": "<ebene>", "quelle": "<Quellenvermerk>"}]}'::jsonb
WHERE kennung = '<kennung>';
```

In der Karte lädt der Browser die Bilder direkt beim Anbieter. Interne Dienste sind dann nur im Netz der Kommune sichtbar. WMTS-Dienste müssen dafür CORS erlauben. Für Lageplan, Kartenkopie und Außendienst-Paket ruft der Server die Dienste selbst ab; seine Kartenausschnitte hält er im Zwischenspeicher (`PACHT_KARTEN_ZWISCHENSPEICHER`, Abschnitt 7.5). Wie der Server Adressen eigener Dienste prüft, steht in Kapitel 8.

Für Niedersachsen, Hamburg und Bremen enthält die Liste der freien Dienste kein Luftbild. Diese Kommunen binden ein Luftbild als eigenen Dienst oder als Dienst des Betriebs ein. Lizenz und Quellenvermerk prüft die Kommune vor dem Einschalten beim Anbieter.

### WFS-Dienste der räumlichen Abfrage

Der Schlüssel `wfs` in `mandant.einstellungen` nennt die WFS-Dienste, die die räumliche Abfrage anbietet: `[{"id": "…", "titel": "…", "url": "…", "typen": […]}]`; `typen` ist optional. Das Zeitlimit je Abruf setzt `PACHT_WFS_ZEITLIMIT` (Vorgabe 30 Sekunden) (W / `server/pachtserver/raeumliche_abfrage.py`).

### Mailversand der Pächter-Pakete

Der Worker versendet Pächter-Pakete über den SMTP-Server der Kommune. Der Schlüssel `smtp` in `mandant.einstellungen` enthält `host`, `port`, `absender`, `absender_name`, `starttls` oder `ssl`, `benutzer` und `passwort_variable`.

1. Den Namen einer Umgebungsvariable für das Kennwort festlegen, zum Beispiel `PACHT_SMTP_PASSWORT_<KENNUNG>`, und ihn als `passwort_variable` eintragen.
2. Die Variable am Worker setzen, im Betrieb als `<NAME>_FILE` mit dem Pfad einer Secret-Datei. Mit Compose gehört sie in den Abschnitt `environment` des Dienstes `worker`.
3. Ein Pächter-Paket an eine Testadresse senden.

Der größte Anhang ist `PACHT_MAIL_MAX_MB` (Vorgabe 20 MB). Beleg: W / `server/pachtserver/paechter_paket.py`. In der Demo trägt `einrichten-demo` den Test-Mailserver ein, wenn `PACHT_DEMO_SMTP_HOST` gesetzt ist (W / `server/pachtserver/verwaltung.py`).

### Eingangsordner

Der Worker verarbeitet Dokumente aus einem Ordner am Server automatisch.

1. Den Ordner in den Dienst `worker` einhängen, lesbar für die Benutzerkennung 10001, zum Beispiel `/srv/pacht/eingang:/daten/eingang:ro`.
2. Pfad und Takt eintragen:

   ```sql
   UPDATE mandant SET einstellungen = einstellungen || '{"eingangsordner": "/daten/eingang/<kennung>",
     "eingangsordner_takt_minuten": 60}'::jsonb WHERE kennung = '<kennung>';
   ```

Ohne Takt verarbeitet der Worker den Ordner nur auf Knopfdruck (W / `deploy/compose/docker-compose.yml`, `server/pachtserver/dokumentenordner.py`). Dateien aus dem Eingangsordner prüft der Virenscanner nicht (Kapitel 8).

### Dateisystem-Ablage

Liegen Dokumente einer Kommune im Dateisystem (Einstellung `dokument.ablage = DATEISYSTEM`), braucht der Server dieselbe Freigabe.

1. Die Freigabe am Server einhängen, zum Beispiel per SMB unter `/mnt/pacht`, und in die Dienste `api` und `worker` einbinden. Die Benutzerkennung 10001 muss lesen und schreiben können.
2. `PACHT_ABLAGE_ZUORDNUNG` an API und Worker setzen. Sie ordnet Pfade der Arbeitsplätze Pfaden im Server zu, zum Beispiel `Z:\Pacht=/mnt/pacht;\\srv\daten\Pacht=/mnt/pacht`. Mehrere Einträge trennt `;`. Der erste Eintrag gilt beim Schreiben. Groß- und Kleinschreibung zählt bei Windows-Pfaden nicht. Die längste passende Zuordnung gilt.
3. Sehen Arbeitsplätze und Server denselben Linux-Pfad, trotzdem eine Zuordnung setzen, zum Beispiel `/srv/pacht=/srv/pacht`.

Ohne Zuordnung lehnt der Server die Dateisystem-Ablage ab (W / `server/pachtserver/ablage_pfade.py`). GeoPackage-Sicherung und Wiederherstellung gehen im Web nur bei Ablage in der Datenbank (W / `server/pachtserver/sicherung.py`).

### Virenscanner

Die Web-Anwendung kann hochgeladene Dateien an einen ClamAV-Dienst (clamd) schicken. Was die Prüfung tut, steht in Kapitel 8.

1. ClamAV bereitstellen, zum Beispiel als Container `clamav/clamav` mit Port 3310 im Netz von API und Worker. Das Signatur-Update läuft im Container selbst.
2. `PACHT_VIRENSCANNER=<rechner>:3310` setzen. Mit Compose steht die Variable in `.env`.
3. In clamd `StreamMaxLength` anheben, dazu `MaxScanSize` und `MaxFileSize`. clamd prüft in der Vorgabe höchstens 25 MB. GeoPackage-Sicherungen und ZIP-Ordner sind größer; ohne Anpassung meldet clamd `INSTREAM size limit exceeded`, und das gilt wie „nicht erreichbar“.

Verhalten bei nicht erreichbarem Scanner und Zeitlimit: `PACHT_VIRENSCANNER_NICHT_ERREICHBAR`, `PACHT_VIRENSCANNER_ZEITLIMIT` (Abschnitt 7.5; W / `server/pachtserver/dateipruefung.py`).

### Tablets im Außendienst

Die Web-Anwendung läuft auf iPad, Android- und Windows-Tablets. Sie wird aus dem Browser als App installiert (Kapitel 3, Abschnitt 3.13). Es gibt keine App aus einem App-Store.

| Thema | Regel |
| --- | --- |
| HTTPS | Ohne gültiges Zertifikat bieten Browser weder Installation noch Standort an. Ausnahme ist `localhost` beim Entwickeln. |
| Browser | Safari auf iPadOS ab 16.4, Chrome auf Android, Edge oder Chrome auf Windows, jeweils aktuell |
| Rolle | Außendienst oder Sachbearbeitung (Recht `aussendienst`), Kapitel 8 |
| Verteilung | Mit einer Geräteverwaltung (MDM) lässt sich die Adresse als Web-App oder Verknüpfung verteilen. |
| Netz für das Packen | Die Kacheln der Grundkarte holt der Server bei `sgx.geodatenzentrum.de`, nicht das Tablet. Ohne Internetzugang des Servers lassen sich Pakete nur ohne Hintergrundkarte packen. |
| Updates | Die App holt die neue Fassung beim nächsten Start mit Netz. nginx liefert `sw.js`, `index.html` und das Manifest ohne Zwischenspeicherung aus (W / `client/nginx-orte.conf`). |
| Schutz der Pakete | PIN oder Geräteverwaltung, Kapitel 8 |

Unterschiede der Geräte:

| Thema | iPad (Safari) | Android (Chrome) | Windows (Edge, Chrome) |
| --- | --- | --- | --- |
| Standort | Freigabe je App oder Website unter *Einstellungen → Datenschutz → Ortungsdienste* | Freigabe je Website; die Ortung des Geräts muss an sein | Freigabe je Website; Ortung in den Windows-Einstellungen; ohne GPS nur ungenau |
| Speicher | eigener Speicher je installierter App. Safari löscht Daten nicht installierter Websites nach längerer Nichtnutzung; vor dem Feldtest prüfen. | dauerhaft nach Freigabe | dauerhaft nach Freigabe |
| Anmeldung | eigene Anmeldung der App, getrennt von Safari | gemeinsam mit Chrome | gemeinsam mit dem Browser |

Pakete gehören auf installierte Apps, nicht in einen Browser-Tab. Die Einstellungen der Pakete (Gültigkeit, Größe, Fotos) pflegt die Fachadministration unter *Verwaltung → Außendienst*; ihre Grenzen stehen in Abschnitt 7.5. Messwerte und die Checkliste für den Feldtest stehen in Kapitel 9.

### Testkommunen für den Penetrationstest

Für den externen Penetrationstest legt der Betrieb zwei Testkommunen an. Mit zwei Kommunen lässt sich die Mandantentrennung prüfen. Umfang, Schwerpunkte und Regeln für die prüfende Stelle stehen in W / `deploy/betrieb/PENTEST.md`. Mit Docker Compose in `deploy/betrieb/`:

```bash
./pentest.sh anlegen     # Pentest A (pt-a) und Pentest B (pt-b)
./pentest.sh entfernen   # nach dem Test, auch nach einem Abbruch
```

`anlegen` erzeugt je Kommune:

- den Anmeldebereich mit `realm.sh` (Zwei-Faktor-Anmeldung Pflicht) und spielt ihn über `kcadm.sh` im Container `keycloak` ein;
- die Datenbank mit `datenbank-anlegen --testmandant <kennung>`: Basisschema mit den erfundenen Demodaten, an jedem Pächternamen die Markierung `[<kennung>]`, als Testdatenbank gekennzeichnet (Kommentar der Datenbank);
- den Eintrag mit `mandant-anlegen … --connect-einschraenken` und die Migrationen;
- ein Konto je Rolle und je ein zweites Konto Sachbearbeitung und Außendienst, mit zufälligen Passwörtern.

Die Zugangsdaten stehen in `geheim/pentest-zugaenge.txt` (nur für den eigenen Benutzer lesbar). Der Betrieb übergibt sie verschlüsselt und getrennt von `PENTEST.md`. Für `kcadm.sh` braucht das Skript ein Konto mit Verwaltungsrechten im Bereich `master`: `PACHT_KEYCLOAK_ADMIN` (Standard `pacht-admin`). Das Passwort liest es aus `geheim/keycloak_admin_passwort` oder fragt es ab.

`entfernen` löscht die Anmeldebereiche und trägt die Kommunen aus (`mandant-entfernen --testdatenbank-loeschen`). Die Datenbank und den Benutzer `pacht_app_<kennung>` löscht der Befehl nur, wenn die Datenbank als Testdatenbank derselben Kennung gekennzeichnet ist. Die Datenbank einer echten Kommune bleibt damit auch bei einem Tippfehler erhalten (W / `server/pachtserver/verwaltung.py`, `mandant_entfernen`).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.5 Konfigurationsreferenz

Die Pachtverwaltung liest ihre Einstellungen aus Umgebungsvariablen, aus der Wertedatei des Helm-Charts, aus der Steuerdatenbank (je Kommune) und aus der Tabelle `pacht.einstellung` (je Datenbank). Die Tabellen nennen Vorgaben, aber nie Werte von Passwörtern oder Schlüsseln.

### Geheimnisse aus Dateien

Zu vielen Variablen `X` darf statt des Werts `X_FILE` mit dem Pfad einer Datei gesetzt sein. Der Inhalt der Datei ist der Wert; ein abschließender Zeilenumbruch wird entfernt. `X_FILE` hat Vorrang vor `X`. Ist die Datei nicht lesbar, bricht das Programm mit der Meldung `X_FILE: Datei nicht lesbar` ab (C / `pachtkern/db.py`, Funktion `umgebung`; W / `server/pachtserver/config.py`, Funktion `wert`).

Im Betrieb kommen Passwörter, Schlüssel und Tokens nur über `_FILE`. Die Spalte `_FILE` der Tabellen zeigt, wo das möglich ist. Warum, steht in Kapitel 8.

### Kern und Plugin

| Variable | `_FILE` | Gelesen von | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- | --- | --- |
| `POSTGRES_HOST` | ja | Datenbank-Update, NAS-Import, Plugin (wenn im QGIS-Profil nichts steht) | Host der Datenbank | `localhost` | C / `pachtkern/db.py` |
| `POSTGRES_PORT` | ja | wie oben | Port der Datenbank | 55432 | C / `pachtkern/db.py` |
| `POSTGRES_DB` | ja | wie oben | Name der Datenbank | `kommunal_pacht` | C / `pachtkern/db.py` |
| `POSTGRES_USER` | ja | wie oben | Datenbankbenutzer; für Datenbank-Update und NAS-Import der Eigentümer des Schemas | keine; ohne Wert bricht das Programm ab | C / `pachtkern/db.py` |
| `POSTGRES_PASSWORD` | ja | wie oben | Passwort des Benutzers | keine; ohne Wert bricht das Programm ab | C / `pachtkern/db.py` |
| `POSTGRES_SSLMODE` | ja | wie oben | TLS-Modus der Verbindung (Kapitel 8) | leer: Vorgabe von libpq bzw. `PGSSLMODE` | C / `pachtkern/db.py` |
| `POSTGRES_SSLROOTCERT` | ja | wie oben | Zertifikat der ausstellenden Stelle | leer | C / `pachtkern/db.py` |
| `KOMMUNAL_PACHT_TESSERACT` | nein | Texterkennung | Pfad zum Programm `tesseract`; geht dem mitgelieferten und dem installierten Programm vor | leer | C / `pachtkern/pdf_lesen.py` |
| `PACHTKERN_VENDOR` | nein | Texterkennung | Verzeichnis der mitgelieferten Komponenten. Das Plugin setzt es selbst auf `kommunal_pacht/vendor/`. | leer | C / `pachtkern/pdf_lesen.py`; Q / `qgis_plugin/kommunal_pacht/__init__.py` |

Die Layer der Karte öffnet QGIS mit den Verbindungsdaten aus dem QGIS-Profil (Kapitel 6, Abschnitt 6.5). Die Schlüssel im QGIS-Profil stehen ebenfalls dort.

### Plugin-Repository: Entwicklungs-Container und Makefile

| Variable | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Datenbank, Eigentümer des Schemas und Passwort des Containers `pacht_postgis` beim ersten Start; `make db-update` liest sie aus `.env` | `kommunal_pacht`, `pacht_admin`; das Passwort hat keine Vorgabe, `make up` legt es in `.env` an | Q / `docker-compose.yml`, `.env.example` |
| `POSTGRES_PORT` | Port des Containers am Rechner | 55432 | Q / `docker-compose.yml` |
| `POSTGRES_BIND`, `PGADMIN_BIND` | Adresse, an der Datenbank und pgAdmin hören | `127.0.0.1` | Q / `docker-compose.yml` |
| `PGADMIN_PORT` | Port von pgAdmin | 8080 | Q / `docker-compose.yml` |
| `PGADMIN_EMAIL`, `PGADMIN_PASSWORD` | Anmeldung an pgAdmin | `admin@kommune.de`; Passwort ohne Vorgabe, `make up` legt es in `.env` an | Q / `docker-compose.yml` |
| `CONTAINER_ENGINE` | `docker` oder `podman` | das erste gefundene Programm | Q / `Makefile` |
| `DB_CONTAINER` | Container der Datenbank für `make psql` und `make simulate-fortfuehrung`; nur als Argument von `make` änderbar (`make psql DB_CONTAINER=<name>`) | `pacht_postgis` | Q / `Makefile` |
| `DB_USER`, `DB_NAME` | Benutzer und Datenbank für `make psql` und `make simulate-fortfuehrung` | `pacht_admin`, `kommunal_pacht` | Q / `Makefile` |
| `CONFIRM`, `ECHTDATEN` | Freigaben für `make reset-db` und `make uninstall` (`CONFIRM=ja`) und für diese Ziele und `make simulate-fortfuehrung` mit anderen Daten als dem Demobestand (`ECHTDATEN=ja`) | nicht gesetzt | Q / `Makefile` |
| `QGIS_PLUGIN_DIR` | Plugin-Verzeichnis des QGIS-Profils für `make install-plugin` | `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins` | Q / `Makefile` |
| `TESSERACT_WIN` | Installationsverzeichnis von Tesseract für Windows, für `make vendor-ocr` | leer: ohne Tesseract | Q / `Makefile` |

### Web-Anwendung: Server

Die Variablen gelten für API, Worker und die Befehle `pachtserver.verwaltung` und `pachtserver.migration`. Die Spalte „Wer“ nennt, wer sie liest.

| Variable | `_FILE` | Wer | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- | --- | --- |
| `PACHT_UMGEBUNG` | nein | API, Worker | `entwicklung`, `test`, `pilot` oder `betrieb`. Nur in `entwicklung` und `test`: Schnittstellenbeschreibung, Version in `/api/gesundheit`, Testauftrag `probelauf`, Mitnutzen eines Anmeldebereichs. Nur in `betrieb`: Warnungen zu unsicherer Konfiguration. | `betrieb` | `config.py`, `main.py`, `mandanten.py`, `auftraege.py` |
| `PACHT_STEUER_DSN` | ja | API, Worker | Verbindung zur Steuerdatenbank, zum Beispiel `host=db dbname=pacht_steuerung user=pacht_app sslmode=verify-full sslrootcert=…`. Ohne Passwort in der DSN gilt `PACHT_APP_DB_PASSWORT`. | keine; ohne Wert antwortet `/api/bereit` mit 503 | `config.py`, `mandanten.py` |
| `PACHT_APP_DB_USER` | ja | API, Worker, Verwaltung, Migration | gemeinsamer technischer Benutzer: liest die Steuerdatenbank; arbeitet in Kommunen ohne eigenen Benutzer | keine | `config.py`, `verwaltung.py`, `migration.py` |
| `PACHT_APP_DB_PASSWORT` | ja | API, Worker, Verwaltung | Passwort dazu | keine | `config.py` |
| `PACHT_MANDANTEN_SCHLUESSEL` | ja | API, Worker, Verwaltung | Schlüssel, aus dem die Passwörter der Benutzer `pacht_app_<kennung>` abgeleitet werden; in allen drei gleich (Kapitel 8) | keine | `mandanten.py` |
| `PACHT_MANDANTEN_PASSWOERTER` | nein | API, Worker, Verwaltung | Ordner mit einer Passwortdatei je Kommune (Dateiname = Kennung); geht dem Schlüssel vor | leer | `mandanten.py` |
| `PACHT_ADMIN_USER` | ja | Verwaltung, Migration | Eigentümer des Schemas; nur für Einrichtung und Migration | keine; ohne Wert Abbruch | `verwaltung.py`, `migration.py` |
| `PACHT_ADMIN_PASSWORT` | ja | Verwaltung, Migration | Passwort dazu | keine; ohne Wert Abbruch | `verwaltung.py`, `migration.py` |
| `PACHT_STEUER_HOST` | nur Verwaltung | Verwaltung, Migration | Host der Steuerdatenbank | keine; Pflicht | `verwaltung.py`, `migration.py` |
| `PACHT_STEUER_PORT` | nur Verwaltung | Verwaltung, Migration | Port der Steuerdatenbank | 5432 | `verwaltung.py`, `migration.py` |
| `PACHT_STEUER_DB` | nur Verwaltung | Verwaltung, Migration | Name der Steuerdatenbank | `pacht_steuerung` | `verwaltung.py`, `migration.py` |
| `PACHT_AUSWERTUNG_DB_USER` | ja | API, Verwaltung, Migration | nur lesender Benutzer für eigene SQL-Auswertungen (Kapitel 8) | leer: eigene SQL-Auswertungen antworten mit 503 | `config.py`, `statistik.py` |
| `PACHT_AUSWERTUNG_DB_PASSWORT` | ja | API, Verwaltung | Passwort dazu | keine | `config.py` |
| `PACHT_BESTAND_DB_USER` | ja | Worker, Verwaltung, Migration; nie an der API | Benutzer für Bestandsaufgaben: GeoPackage-Sicherung einspielen, ersetzende Importe (Kapitel 8) | leer: Bestandsaufgaben enden mit Fehler | `worker.py` |
| `PACHT_BESTAND_DB_PASSWORT` | ja | Worker, Verwaltung | Passwort dazu | keine | `worker.py`, `verwaltung.py` |
| `PACHT_DB_SSLMODE` | nein | API, Worker, Verwaltung, Migration | TLS-Modus zu den Datenbanken der Kommunen und für Verwaltung und Migration; je Kommune überschreibbar mit `db_sslmode` (Kapitel 8) | leer: libpq bzw. `PGSSLMODE` | `mandanten.py` |
| `PACHT_DB_SSLROOTCERT` | nein | wie oben | Zertifikat der ausstellenden Stelle; je Kommune `db_sslrootcert` | leer | `mandanten.py` |
| `PGSSLMODE`, `PGSSLROOTCERT` | nein | libpq | Vorgaben von libpq für Verbindungen ohne eigene Angabe | leer | `mandanten.py` |
| `PACHT_OIDC_URL` | nein | API | Anmeldedienst, wie Browser ihn sehen (Aussteller), zum Beispiel `https://<PACHT_DOMAIN>/auth` | leer: `/api/m/<kennung>/anmeldung` antwortet mit 503 | `config.py`, `main.py` |
| `PACHT_OIDC_INTERN_URL` | nein | API | Anmeldedienst aus Sicht der API, zum Beispiel `http://keycloak:8080/auth` | leer | `config.py` |
| `PACHT_OIDC_CLIENTS` | nein | API | erlaubte Clients, durch Komma getrennt | `pachtverwaltung-web` | `config.py` |
| `PACHT_API_PROZESSE` | nein | Start der API im Image | Zahl der uvicorn-Prozesse; Anhaltswert: Zahl der CPU-Kerne | 2 | `server/Dockerfile` |
| `PROMETHEUS_MULTIPROC_DIR` | nein | API | Verzeichnis, in dem die Prozesse ihre Zähler zusammenführen. Der Start im Image setzt und leert es. | `/tmp/pacht-kennzahlen` | `server/Dockerfile`, `kennzahlen.py` |
| `PACHT_KENNZAHLEN_TOKEN` | ja | API | Token für `/metrics`; mit Wert nur mit `Authorization: Bearer <Token>` | leer: kein Token nötig | `kennzahlen.py` |
| `PACHT_PROTOKOLL_FORMAT` | nein | API, Worker | `json` (eine Zeile je Eintrag) oder `text` (lesbar, für Entwicklung) | `json` | `protokoll.py` |
| `PACHT_PROTOKOLL_EBENE` | nein | API, Worker | `INFO`, `WARNING` oder `DEBUG` | `INFO` | `protokoll.py` |
| `PACHT_ABLAGE_ZUORDNUNG` | nein | API, Worker | Pfade der Arbeitsplätze → Pfade im Server für die Dateisystem-Ablage (Abschnitt 7.4) | leer: keine Dateisystem-Ablage | `ablage_pfade.py`, `dokumente.py` |
| `PACHT_KARTEN_ERLAUBTE_SERVER` | nein | API, Worker | freigegebene interne Kartendienste: Namen, IP-Adressen, `.endung` | leer | `kartendienste.py` |
| `PACHT_KARTEN_ZWISCHENSPEICHER` | nein | API, Worker | Verzeichnis für abgerufene Kartenausschnitte | im Image `/var/cache/pacht-karten`, sonst `<tmp>/pacht-karten` | `kartendienste.py`, `server/Dockerfile` |
| `PACHT_KARTEN_ZWISCHENSPEICHER_TAGE` | nein | API, Worker | Aufbewahrung im Zwischenspeicher in Tagen | 7 | `kartendienste.py` |
| `PACHT_KARTEN_ZWISCHENSPEICHER_MB` | nein | API, Worker | Größe des Zwischenspeichers in MB | 500 | `kartendienste.py` |
| `PACHT_KARTEN_ZEITLIMIT` | nein | API, Worker | Sekunden je Abruf eines Kartendienstes; je Dienst überschreibbar mit `zeitlimit` | 10 | `kartendienste.py` |
| `PACHT_WFS_ZEITLIMIT` | nein | API | Sekunden je Abruf eines WFS-Dienstes der räumlichen Abfrage | 30 | `raeumliche_abfrage.py` |
| `PACHT_VIRENSCANNER` | nein | API | `rechner:port` des clamd | leer: keine Virenprüfung | `dateipruefung.py` |
| `PACHT_VIRENSCANNER_NICHT_ERREICHBAR` | nein | API | `ablehnen` oder `annehmen`, wenn der Scanner nicht antwortet (Kapitel 8) | `ablehnen` | `dateipruefung.py` |
| `PACHT_VIRENSCANNER_ZEITLIMIT` | nein | API | Sekunden je Prüfung | 60 | `dateipruefung.py` |
| `PACHT_DOKUMENT_MAX_MB` | nein | API | Obergrenze für Dokumente, Vertragsscans und Dateien eines Dokumentenordners; die Höchstgröße der Kommune liegt nie darüber | 100 | `rumpf.py` |
| `PACHT_ORDNER_ZIP_MAX_MB` | nein | API | Obergrenze für das ZIP eines Dokumentenordners | 1000 | `rumpf.py` |
| `PACHT_AUFTRAG_MAX_MIN` | nein | Worker | Höchste Laufzeit einer Hintergrundaufgabe in Minuten, mindestens 1. Danach bricht sie ab, ohne Änderungen zu speichern (Kapitel 4, Abschnitt 4.7). | 120 | `worker.py` |
| `PACHT_SICHERUNG_MAX_MB` | nein | API | Höchstgröße einer hochgeladenen GeoPackage-Sicherung | 500 | `sicherung.py` |
| `PACHT_NAS_MAX_MB` | nein | API | Höchstgröße einer hochgeladenen NAS-Datei | 500 | `alkis_import.py` |
| `PACHT_MAIL_MAX_MB` | nein | Worker | größter E-Mail-Anhang beim Versand der Pächter-Pakete | 20 | `paechter_paket.py` |
| SMTP-Kennwort, Name frei | ja | Worker | Kennwort des SMTP-Zugangs; der Name steht in `smtp.passwort_variable` der Kommune | keine | `paechter_paket.py` |
| `PACHT_WORKER_MANDANTEN` | nein | Worker | nur diese Kommunen bearbeiten, durch Komma getrennt | leer: alle | `worker.py` |
| `PACHT_WORKER_AUSSER` | nein | Worker | diese Kommunen nicht bearbeiten | leer | `worker.py` |
| `PACHT_MIGRATIONEN` | nein | Migration | Verzeichnis der Migrationen | `server/migrationen/` | `migration.py` |
| `PACHT_DEMO_SMTP_HOST` | nein | Verwaltung, nur `einrichten-demo` | Test-Mailserver der Demo-Kommune `musterstadt` | leer: kein Eintrag | `verwaltung.py` |
| `PACHT_DEMO_SMTP_PORT` | nein | Verwaltung, nur `einrichten-demo` | Port des Test-Mailservers | 1025 | `verwaltung.py` |

Alle Belege dieser Tabelle liegen in W / `server/pachtserver/`, außer `server/Dockerfile`.

Grenzen außerhalb der Variablen: nginx nimmt Anfragen bis 512 MB an und wartet höchstens 120 Sekunden auf die API (W / `client/nginx-orte.conf`). Das Helm-Chart setzt am Ingress dieselben Werte (`proxy-body-size: 512m`, `proxy-read-timeout: "120"`). Eine höher eingestellte Obergrenze greift deshalb nur bis 512 MB.

### Web-Anwendung mit Docker Compose

Diese Variablen stehen in `deploy/betrieb/.env`. Vorlage ist `deploy/betrieb/.env.beispiel`.

| Variable | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- |
| `PACHT_DOMAIN` | Adresse der Anwendung ohne `https://`; Pflicht | keine; ohne Wert bricht Compose ab | `docker-compose.yml`, `realm.sh` |
| `PACHT_ACME_EMAIL` | E-Mail-Adresse für Let's Encrypt, nur mit ACME | leer | `.env.beispiel` |
| `COMPOSE_PROFILES` | `acme` schaltet den Dienst `certbot` dauerhaft ein | leer | `.env.beispiel` |
| `PACHT_DATEI_GID` | Gruppe, über die nginx die Zertifikate liest; `./geheimnisse.sh anlegen` trägt sie ein | keine; ohne Wert bricht Compose ab | `docker-compose.yml`, `geheimnisse.sh` |
| `PACHT_ADRESSE` | Adresse, an der nginx Port 80 und 443 veröffentlicht | `0.0.0.0` | `docker-compose.yml` |
| `PACHT_HTTP_PORT` | veröffentlichter HTTP-Port | 80 | `docker-compose.yml` |
| `PACHT_HTTPS_PORT` | veröffentlichter HTTPS-Port | 443 | `docker-compose.yml` |
| `PACHT_API_PROZESSE` | Prozesse der API | 2 | `docker-compose.yml` |
| `PACHT_GRENZE_DB_CPU`, `PACHT_GRENZE_DB_SPEICHER` | Grenzen der Datenbank | 2, `4g` | `docker-compose.yml` |
| `PACHT_GRENZE_API_CPU`, `PACHT_GRENZE_API_SPEICHER` | Grenzen der API | 2, `2g` | `docker-compose.yml` |
| `PACHT_GRENZE_WORKER_CPU`, `PACHT_GRENZE_WORKER_SPEICHER` | Grenzen des Workers | 2, `2g` | `docker-compose.yml` |
| `PACHT_GRENZE_KEYCLOAK_CPU`, `PACHT_GRENZE_KEYCLOAK_SPEICHER` | Grenzen von Keycloak | 2, `2g` | `docker-compose.yml` |
| `PACHT_KARTEN_ERLAUBTE_SERVER` | freigegebene interne Kartendienste, an API und Worker | leer | `docker-compose.yml` |
| `PACHT_VIRENSCANNER` | clamd als `rechner:port`, an API, Worker und Einrichtung | leer | `docker-compose.yml` |
| `PACHT_SICHERUNG_ORDNER` | Zielordner der Datenbanksicherung | `./sicherung` | `sichern.sh`, `docker-compose.yml` |
| `PACHT_SICHERUNG_TAGE` | Aufbewahrung der Datenbanksicherungen am Server in Tagen | 14 | `docker-compose.yml`, `sichern-im-container.sh` |
| `PACHT_KEYCLOAK_ADMIN` | Name des ersten Administrators im Anmeldebereich `master` | `pacht-admin` | `docker-compose.yml` |
| `PACHT_SICHERUNG_UID`, `PACHT_SICHERUNG_GID` | Benutzer und Gruppe, unter denen die Datenbanksicherung schreibt; `sichern.sh` setzt sie auf den aufrufenden Benutzer | 1000 | `docker-compose.yml`, `sichern.sh` |
| `PACHT_MFA` | nur für `realm.sh`: `pflicht` oder `freiwillig` (Kapitel 8) | `pflicht` | `realm.sh` |

Alle Belege liegen in W / `deploy/betrieb/`.

Fest gesetzt sind in der Compose-Datei unter anderem `PACHT_UMGEBUNG=betrieb`, `PACHT_PROTOKOLL_FORMAT=json`, `PACHT_DB_SSLMODE=verify-full`, die Benutzernamen `pacht_admin`, `pacht_app`, `pacht_auswertung_login`, `pacht_bestand_login` und alle Passwörter als `_FILE` unter `/run/secrets/`. Andere Variablen des Servers, zum Beispiel `PACHT_ABLAGE_ZUORDNUNG` oder ein SMTP-Kennwort, reicht die Compose-Datei nicht durch. Der Betrieb trägt sie im Abschnitt `environment` der Dienste `api` und `worker` ein.

Dateien in `deploy/betrieb/geheim/`, angelegt von `./geheimnisse.sh anlegen`:

| Datei | Inhalt | Eingebunden in |
| --- | --- | --- |
| `db_admin_passwort` | Eigentümer des Schemas `pacht_admin` | Datenbank, Einrichtung, Datenbanksicherung |
| `app_db_passwort` | technischer Benutzer `pacht_app` | Einrichtung, API, Worker |
| `mandanten_schluessel` | Schlüssel für die Benutzer je Kommune | Einrichtung, API, Worker |
| `auswertung_db_passwort` | Auswertungsbenutzer | Einrichtung, API |
| `bestand_db_passwort` | Bestandsbenutzer | Einrichtung, Worker |
| `keycloak_db_passwort` | Datenbank von Keycloak | Keycloak-Datenbank, Keycloak, Datenbanksicherung |
| `keycloak_admin_passwort` | erster Administrator von Keycloak | Keycloak |
| `kennzahlen_token` | Token für `/metrics` | API |
| `db_ca.pem`, `db_ca_schluessel.pem` | CA der Datenbank; der Schlüssel wird nicht eingebunden | Einrichtung, API, Worker, Datenbanksicherung |
| `db_tls_zertifikat.pem`, `db_tls_schluessel.pem` | TLS-Zertifikat der Datenbank | Datenbank |

Beleg: W / `deploy/betrieb/docker-compose.yml`, Abschnitt `secrets`.

**nginx.** Das Image des Clients bringt die Konfiguration von nginx in vier Dateien mit (W / `client/Dockerfile`):

| Datei | Inhalt |
| --- | --- |
| `client/nginx-grenzen.conf` | http-Ebene: Anfragelimits je Adresse und Protokollformat `pacht` |
| `client/nginx-orte.conf` | die Orte `/api/`, `/auth/` und die Oberfläche; eingebunden in jeden server-Block |
| `client/nginx-sicherheit.conf` | Sicherheits-Header (Kapitel 8, Abschnitt 8.5) |
| `client/nginx.conf` | server-Block der Demo: Port 8080 ohne TLS. Im Betrieb mit Compose ersetzt ihn `deploy/betrieb/nginx-tls.conf` (HTTPS, Weiterleitung von HTTP, ACME), im Helm-Chart `templates/web-konfiguration.yaml`. |

An `/api/` und `/auth/` gibt nginx die Köpfe `Host`, `X-Forwarded-For`, `X-Forwarded-Proto` und `X-Forwarded-Host` weiter. Den Wert von `X-Forwarded-Proto` legt der server-Block fest: in der Demo und mit Compose das Protokoll der Anfrage, hinter dem Ingress des Helm-Charts immer `https`, weil TLS dort am Ingress endet (W / `client/nginx-orte.conf`, `deploy/helm/pachtverwaltung/templates/web-konfiguration.yaml`).

### Demo-Umgebung

| Variable | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- |
| `PACHT_DEMO_ADRESSE` | Adresse, an der Datenbank und Oberfläche der Demo veröffentlicht werden | `127.0.0.1` | W / `deploy/compose/docker-compose.yml` |
| `PACHT_DEMO_DB_PASSWORT`, `PACHT_DEMO_APP_PASSWORT`, `PACHT_DEMO_AUSWERTUNG_PASSWORT`, `PACHT_DEMO_BESTAND_PASSWORT`, `PACHT_DEMO_KEYCLOAK_PASSWORT`, `PACHT_DEMO_MANDANTEN_SCHLUESSEL` | Zugangsdaten der Demo; `zugangsdaten.sh anlegen` erzeugt Zufallswerte in `deploy/compose/.env` | Zufallswerte | W / `deploy/compose/zugangsdaten.sh` |
| `PACHT_DEMO_DB_PORT` | Port der Demo-Datenbank für `make lageplan-pilot-vergleich` | 55436 | W / `Makefile` |
| `PACHT_QUELLE_CONTAINER`, `PACHT_QUELLE_DB` | Quelle der Pilotkopie | `pacht_postgis`, `kommunal_pacht` | W / `deploy/compose/pilot_kopie.sh` |
| `PACHT_PILOT_KENNUNG`, `PACHT_PILOT_NAME`, `PACHT_PILOT_DB`, `PACHT_PILOT_ANMELDEBEREICH` | Kennung, Name, Datenbank und Anmeldebereich der Pilotkopie | `pilot`, „Pilot (Kopie aus QGIS)“, `pacht_pilot`, `pilot` | W / `deploy/compose/pilot_kopie.sh` |
| `CONTAINER_ENGINE` | `docker` oder `podman` | das erste gefundene Programm | W / `Makefile` |
| `ARGS` | Auswahl eines Schritts von `make web-lasttest`, zum Beispiel `--abnahme` | leer | W / `Makefile` |
| `AUSGABE` | Zielordner von `make lageplan-pilot-vergleich`; außerhalb des Repositories | keine | W / `Makefile` |

### Helm-Werte

Alle Werte mit Erläuterung stehen in W / `deploy/helm/pachtverwaltung/values.yaml`.

| Wert | Bedeutung | Vorgabe |
| --- | --- | --- |
| `images.api`, `images.web` | `repository`, `tag`, `digest` der Images. Mit `digest` wird `tag` ignoriert; ohne beides gilt die Version des Charts. | Repository als Beispiel, `tag` und `digest` leer |
| `images.pullPolicy`, `imagePullSecrets` | Abrufregel und Zugangsdaten der Registry | `IfNotPresent`, leer |
| `domain` | öffentliche Adresse ohne `https://` | Beispielwert |
| `datenbank.host`, `datenbank.port` | Server der Steuerdatenbank | Beispielwert, 5432 |
| `datenbank.steuerDb` | Name der Steuerdatenbank | `pacht_steuerung` |
| `datenbank.adminBenutzer` | Eigentümer des Schemas, nur im Einrichtungs-Job | `pacht_admin` |
| `datenbank.appBenutzer`, `datenbank.auswertungBenutzer`, `datenbank.bestandBenutzer` | technische Benutzer | `pacht_app`, `pacht_auswertung_login`, `pacht_bestand_login` |
| `datenbank.sslmode` | TLS-Modus; bei `verify-ca` oder `verify-full` braucht das Secret `db_ca.pem` | `verify-full` |
| `datenbank.ziele`, `datenbank.ports` | Ziele der NetworkPolicy zur Datenbank; Pflicht bei `networkPolicy.enabled` | leer, `[5432]` |
| `keycloak.oeffentlichUrl` | Adresse des Anmeldedienstes für Browser (Aussteller) | Beispielwert |
| `keycloak.intern`, `keycloak.pfad` | Adresse für die API im Cluster und Pfad | Beispielwert, `/auth` |
| `keycloak.ueberWeb` | `true`: Browser erreichen Keycloak unter `https://<domain>/auth` | `false` |
| `keycloak.ziele`, `keycloak.ports` | Ziele der NetworkPolicy zu Keycloak; Pflicht bei `networkPolicy.enabled` | leer, `[8080]` |
| `secrets.name`, `secrets.adminName` | Namen der beiden Secrets | `pachtverwaltung`, `pachtverwaltung-admin` |
| `externalSecrets.enabled`, `refreshInterval`, `secretStore`, `laufzeit`, `admin` | External Secrets Operator und Quellen je Schlüssel | `false`, `1h`, `tresor` (`ClusterSecretStore`), leer, leer |
| `umgebung` | weitere Umgebungsvariablen für API, Worker und Einrichtung, zum Beispiel `PACHT_KARTEN_ERLAUBTE_SERVER` oder `PACHT_VIRENSCANNER` | leer |
| `api.replicas`, `api.prozesse` | Pods und uvicorn-Prozesse je Pod | 2, 2 |
| `api.resources` | Anforderung und Grenze | Abschnitt 7.1 |
| `api.kartenZwischenspeicher` | Größe des Kartenspeichers je Pod (`emptyDir`) | `2Gi` |
| `worker.gruppen` | Liste mit `name`, `replicas` und optional `mandanten`; je Gruppe ein Deployment | eine Gruppe `alle` mit 1 Pod |
| `worker.resources` | Anforderung und Grenze | Abschnitt 7.1 |
| `web.replicas`, `web.resources` | Pods und Ressourcen der Oberfläche | 2; Abschnitt 7.1 |
| `web.resolver` | DNS-Server für die Ziele von nginx | `kube-dns.kube-system.svc.cluster.local` |
| `web.vertrauteProxies` | Absender, deren `X-Forwarded-For` nginx übernimmt | private Netze 10/8, 172.16/12, 192.168/16 |
| `ingress.enabled`, `className`, `annotations`, `tlsSecret` | Ingress, Klasse, Größen- und Zeitgrenzen, TLS-Secret | `true`, `nginx`, 512m und 120 s, `pachtverwaltung-tls` |
| `einrichtung.enabled`, `resources`, `backoffLimit`, `activeDeadlineSeconds` | Einrichtungs-Job | `true`, Abschnitt 7.1, 1, 1800 |
| `mandanten` | Kommunen (Abschnitt 7.4) | leer |
| `networkPolicy.enabled` | NetworkPolicies anlegen (Kapitel 8) | `true` |
| `networkPolicy.ingressController` | wer die Oberfläche erreichen darf | Namespace `ingress-nginx` |
| `networkPolicy.prometheus` | wer `/metrics` abfragen darf | leer: niemand |
| `networkPolicy.dns` | DNS im Cluster | `kube-dns` in `kube-system` |
| `networkPolicy.ausgehend` | ausgehende Verbindungen von API und Worker für Kartendienste, SMTP und Virenscanner | HTTPS ins Internet, keine privaten Netze |
| `podDisruptionBudget.enabled` | PodDisruptionBudgets anlegen | `true` |

Interne Kartendienste gehören zusätzlich in `networkPolicy.ausgehend` und in `umgebung.PACHT_KARTEN_ERLAUBTE_SERVER`.

### Einstellungen je Kommune in der Steuerdatenbank

Die Schlüssel stehen in `mandant.einstellungen` (Abschnitt 7.4). Die technische Beschreibung der Tabelle steht in Kapitel 4, Abschnitt 4.9.

| Schlüssel | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- |
| `hintergrund` | weitere Kartendienste des Betriebs | keine | `kartendienste.py` |
| `wfs` | WFS-Dienste der räumlichen Abfrage | keine | `raeumliche_abfrage.py` |
| `smtp` | Mailversand der Pächter-Pakete | kein Versand | `paechter_paket.py` |
| `eingangsordner` | Pfad des Eingangsordners im Worker | keiner | `dokumentenordner.py` |
| `eingangsordner_takt_minuten` | Takt der automatischen Verarbeitung | ohne Wert nur auf Knopfdruck | `worker.py` |
| `statistik_stichtag_monatlich` | `false` schaltet den monatlichen Stichtag der Statistik ab | eingeschaltet | `worker.py` |
| `zugriffsprotokoll_lesen` | `true` protokolliert auch Lesezugriffe (Kapitel 8) | aus | `zugriffsprotokoll.py` |
| `zugriffsprotokoll_tage` | Aufbewahrung des Zugriffsprotokolls in Tagen, mindestens 30 (Kapitel 8) | 365 | `zugriffsprotokoll.py` |
| `db_sslmode`, `db_sslrootcert` | TLS zur Datenbank dieser Kommune (Kapitel 8) | `PACHT_DB_SSLMODE`, `PACHT_DB_SSLROOTCERT` | `mandanten.py` |
| `anmeldebereich_mitnutzen` | nur für Wegwerf-Kommunen der Tests; wirkt nur in `entwicklung` und `test` | aus | `mandanten.py` |

Alle Belege liegen in W / `server/pachtserver/`. Die Spalten `anmeldebereich`, `db_user` und `aktiv` der Tabelle `mandant` setzt `mandant-anlegen` (Kapitel 4, Abschnitt 4.9).

### Einstellungen in `pacht.einstellung` mit Betriebsbezug

Die Tabelle `pacht.einstellung` steht in jeder Datenbank der Pachtverwaltung. Fachliche Einstellungen pflegt die Fachadministration in den Stammdaten. Die folgenden Schlüssel betreffen den Betrieb.

| Schlüssel | Bedeutung | Vorgabe | Beleg |
| --- | --- | --- | --- |
| `schema.*` | Versionsmarken der Laufzeit-DDL (Kapitel 2, Abschnitt 2.3); setzt das Datenbank-Update | – | C / `pachtkern/schema/aktualisieren.py` |
| `dokument.ablage` | `DB` oder `DATEISYSTEM` | `DB` | C / `pachtkern/dokumente.py` |
| `dokument.ablage_pfad` | Basisverzeichnis bei Dateisystem-Ablage | leer | C / `pachtkern/dokumente.py` |
| `dokument.sonstige.endungen` | zugelassene Endungen sonstiger Dokumente, durch Komma getrennt | `SONSTIGE_ENDUNGEN_STANDARD` (PDF, Bilder, Office- und OpenDocument-Formate, RTF, TXT) | C / `pachtkern/dokumente.py` |
| `dokument.sonstige.max_mb` | Höchstgröße je sonstigem Dokument in MB; im Web höchstens `PACHT_DOKUMENT_MAX_MB` | 25 | C / `pachtkern/dokumente.py` |
| `plugin.modus` | `nur_lesen` schaltet das Plugin in einer Web-Datenbank auf „nur lesen“ | leer | Q / `qgis_plugin/kommunal_pacht/core/parallelbetrieb.py` |
| `vertragstext.bearbeitung` | `web`: Vertragstexte nur im Web bearbeiten | leer | C / `pachtkern/vertragstext.py` |
| `import.alkis_praefix`, `import.vertrags_praefix`, `import.paechter_praefix`, `import.ort` | Vorgaben des Excel-Imports, in Plugin und Web gleich | häufigstes ALKIS-Präfix des Bestands, `IMP-<Jahr>`, `P-`, kein Ort | W / `server/pachtserver/excel_import.py` |
| `karte.optionale_dienste`, `karte.eigene_dienste` | eingeschaltete freie und eigene Kartendienste der Web-Anwendung | leer | W / `server/pachtserver/kartendienste.py` |
| `aussendienst.sicherheit` | Schutz der Außendienst-Pakete: `pin` oder `mdm` (Kapitel 8) | `pin` | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.gueltig_tage` | Gültigkeit eines Pakets in Tagen, 1 bis 90 | 14 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.max_mb` | Größe eines Pakets in MB, 10 bis 2.000 | 500 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.max_km2` | Kartenfläche eines Pakets in km², 0,5 bis 500 | 25 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.max_vertraege` | Verträge je Paket, 1 bis 5.000 | 500 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.max_pakete_geraet` | Pakete je Gerät, 1 bis 10 | 3 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.fotos_je_auftrag`, `aussendienst.fotos_je_feststellung` | Fotos je Außendienst-Auftrag (0 bis 500) und je Feststellung (0 bis 50) | 50, 10 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.foto_kante_px` | Kantenlänge der Fotos, 800 bis 4.096 | 2.048 | W / `server/pachtserver/aussendienst.py` |
| `aussendienst.pin_min` | Mindestlänge der PIN, 6 bis 20 (Kapitel 8) | 12 | W / `server/pachtserver/aussendienst.py` |

Welche dieser Schlüssel nur die Rolle `pacht_verwaltung` ändern darf, steht in Kapitel 8.

### Variablen nur für Entwicklung und Tests

| Variable | Bedeutung | Beleg |
| --- | --- | --- |
| `KOMMUNAL_PACHT_VORGANG` | `aus` schaltet die Erfassung der Vorgänge ab; wirkt nur für den Eigentümer des Schemas (Kapitel 8). Die Tests setzen sie. | C / `pachtkern/db.py` |
| `KOMMUNAL_PACHT_TESTKOPIE` | Name der Testkopie der Datenbank; setzen die Tests selbst | Q / `tests/testdatenbank.py` |
| `PACHT_WEB_REPO` | Klon von Pachtverwaltung-Web für die Referenzbilder; Vorgabe `../Pachtverwaltung-Web` | Q / `scripts/lageplan_referenz.py`, `scripts/vertragstext_referenz.py` |
| `PACHT_PLUGIN_REPO` | Klon des Plugins für `make lageplan-pilot-vergleich` | W / `scripts/lageplan_pilot_vergleich.py` |
| `PACHT_TEST_PRUEFSCHLUESSEL_DATEI` | Prüfschlüssel für Tokens, nur in der Umgebung `test` | W / `server/pachtserver/main.py` |
| `PACHT_REFERENZ_NEU` | schreibt die Referenz der räumlichen Abfrage neu | W / `server/tests/test_raeumliche_abfrage.py` |
| `PILOT_DB` | Datenbank der Abnahmemessungen auf der Pilotkopie; Vorgabe `pacht_pilot` | W / `scripts/abnahme_phase4_pilot.py` |
| `QT_QPA_PLATFORM` | `offscreen` für Tests der Oberfläche ohne Bildschirm | Q / `tests/test_ui_smoke.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.6 Befehle

### Make-Ziele: Pachtverwaltung-Core

| Ziel | Wirkung |
| --- | --- |
| `make test` | Tests des Kerns in einem Container `python:3.12-slim`; die Quelle ist nur lesend eingebunden |
| `make schema-test` | startet eine Wegwerf-PostGIS (`pachtkern_schema_test`, `postgis/postgis:16-3.4`) mit allen Init-Skripten, führt das Datenbank-Update zweimal aus, startet `tests/db_protokoll.py` und entfernt den Container |

Beleg: C / `Makefile`.

### Make-Ziele: Pachtverwaltung-QGIS

| Ziel | Wirkung |
| --- | --- |
| `make up` | legt `.env` an, falls sie fehlt, und startet den Datenbank-Container `pacht_postgis` |
| `make up-all` | startet zusätzlich pgAdmin (Profil `tools`) |
| `make down` | hält die Container an; die Daten bleiben |
| `make reset-db` | löscht das Datenbank-Volume und startet den Container mit Demobestand neu; nur mit `CONFIRM=ja` und nur mit Demobestand (sonst `ECHTDATEN=ja`) |
| `make logs` | zeigt das Protokoll des Containers fortlaufend |
| `make psql` | öffnet `psql` im Container als `DB_USER` auf `DB_NAME` |
| `make db-update` | Datenbank-Update als Eigentümer des Schemas: `python3 -m pachtkern.schema` mit den Werten aus `.env` bzw. `POSTGRES_*` |
| `make simulate-fortfuehrung` | erzeugt im Container eine künstliche Katasterfortführung; nur mit Demobestand (sonst `ECHTDATEN=ja`) |
| `make install-plugin` | verlinkt `qgis_plugin/kommunal_pacht` nach `QGIS_PLUGIN_DIR` |
| `make uninstall-plugin` | entfernt die Verknüpfung |
| `make uninstall` | entfernt Container, Netz, Datenbank-Volume und die Verknüpfung; nur mit `CONFIRM=ja` und nur mit Demobestand (sonst `ECHTDATEN=ja`) |
| `make test` | alle Tests des Plugins (Kapitel 6, Abschnitt 6.10), mit den Verbindungsdaten aus `.env` |
| `make kern-test` | `make test` im Submodul `kern/` |
| `make vendor-ocr` | stellt pypdfium2 bereit; mit `TESSERACT_WIN=<pfad>` zusätzlich Tesseract für Windows |
| `make package` | baut `dist/kommunal_pacht-<version>.zip` |
| `make handbuch` | erzeugt die Bildschirmfotos der Anleitung aus einem vorübergehenden Demo-Container `pacht_postgis_demo` auf Port 55433; die Arbeitsdatenbank bleibt unberührt |
| `make lageplan-referenz` | erzeugt die Referenzbilder des Lageplans für die Web-Anwendung im selben vorübergehenden Container |

Beleg: Q / `Makefile`.

### Make-Ziele: Pachtverwaltung-Web

| Ziel | Wirkung |
| --- | --- |
| `make web-up` | legt bei Bedarf die Zugangsdaten der Demo an, startet die Demo-Datenbank, gleicht das Passwort des Eigentümers des Schemas ab und startet alle Dienste der Demo |
| `make web-down` | hält die Demo dauerhaft an |
| `make demo-db` | nur die Demo-Datenbank starten und das Passwort abgleichen |
| `make web-test` | Server-Tests im API-Container gegen die Demo-Datenbank; der Worker ist dabei angehalten |
| `make web-e2e` | Oberflächentests mit Playwright auf einem Wegwerf-Mandanten |
| `make web-e2e-schleife` | ausgewählte Oberflächentests N-mal hintereinander, z. B. `N=10 E2E_TESTS="test_suche"` |
| `make web-lasttest` | Lasttest; `ARGS=…` wählt einen Schritt; danach Speicher und CPU der Container |
| `make web-lock` | erzeugt die Lock-Dateien `server/requirements*.txt` (mit `uv`) und `client/package-lock.json` (im Node-Container) neu |
| `make web-pilot` | Pilotkopie der Plugin-Datenbank anlegen oder auffrischen |
| `make web-pilot-entfernen` | Pilotkopie, Kommune und Anmeldebereich löschen |
| `make web-pilot-abnahme4`, `make web-pilot-abnahme5`, `make web-messung5` | Abnahmemessungen auf der Pilotkopie bzw. im Browser (Kapitel 9) |
| `make lageplan-pilot-vergleich AUSGABE=<ordner>` | Bildvergleich der Lagepläne der Pilotkopie zwischen Plugin und Web; braucht QGIS und das Plugin-Repository |

Beleg: W / `Makefile`. Die Testziele beschreibt Kapitel 4, Abschnitt 4.11.

### Kommandozeilen

| Befehl | Wirkung | Zugang |
| --- | --- | --- |
| `python -m pachtkern.schema [--ohne-rechte] [--vorgaenge-bereinigen]` | Datenbank-Update: Laufzeit-DDL aller Fachdienste, Versionsmarken, danach die Rechte aus `09_rechte_arbeitsplatz.sql`; `--ohne-rechte` lässt die Rechte aus. `--vorgaenge-bereinigen` entfernt danach Bankverbindung und Kontaktdaten der Pächter aus älteren Vorgangseinträgen (Kapitel 8, Abschnitt 8.10). Ein zweiter Lauf ändert nichts. `--pseudonymisieren` ersetzt Name und Anschrift gelöschter Pächter nach Ablauf der Frist, mit `--probelauf` nur auflisten; `--pseudonym-frist <Jahre>` ändert die Frist (Vorgabe 10). | `POSTGRES_*` des Eigentümers des Schemas |
| `python3 kern/pachtkern/nas_importer.py <datei> [--fachdaten-loeschen] [--demo-vertraege] [--ja]` | ALKIS-Import (Abschnitt 7.10). `--keep-contracts` ist veraltet und wird mit einem Hinweis angenommen. | `POSTGRES_*` des Eigentümers des Schemas |
| `python -m pachtserver.migration status [--mandant <kennung>]` | zeigt je Migration „eingespielt“, „offen“ oder „GEÄNDERT“ | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.migration hochziehen [--mandant <kennung>]` | spielt offene Migrationen ein und erneuert die Rechte; ohne `--mandant` für alle Kommunen; Status 1, wenn eine Kommune scheitert | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung steuerung-einrichten` | legt Steuerdatenbank und Tabelle `mandant` an | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung app-benutzer-einrichten` | legt die technischen Benutzer an (Kapitel 8) | dazu `PACHT_APP_DB_*`, `PACHT_AUSWERTUNG_DB_*`, `PACHT_BESTAND_DB_*` |
| `python -m pachtserver.verwaltung datenbank-anlegen --db-host <h> --db-name <n> [--db-port <p>] [--testmandant <k>]` | leere Datenbank mit Basisschema des Kerns, ohne Demodaten; mit `--testmandant` mit markierten Demodaten und als Testdatenbank gekennzeichnet (Abschnitt 7.4) | `PACHT_ADMIN_*` |
| `python -m pachtserver.verwaltung mandant-anlegen --kennung <k> --name <n> --db-host <h> --db-name <d> [--db-port <p>] [--anmeldebereich <b>] [--connect-einschraenken]` | trägt die Kommune ein, legt ihren Benutzer `pacht_app_<kennung>` an und berechtigt ihre Datenbank; wiederholbar | dazu `PACHT_MANDANTEN_SCHLUESSEL` |
| `python -m pachtserver.verwaltung mandant-entfernen --kennung <k> [--testdatenbank-loeschen]` | trägt die Kommune aus; mit `--testdatenbank-loeschen` auch ihre Datenbank und ihren Benutzer, nur bei einer Testdatenbank derselben Kennung | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung vorgaenge-bereinigen --kennung <k>` | entfernt Bankverbindung und Kontaktdaten der Pächter aus älteren Vorgangseinträgen der Kommune; die Prüfkette bleibt gültig (Kapitel 8, Abschnitt 8.10); wiederholbar | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung pseudonymisieren --kennung <k> [--probelauf] [--frist <Jahre>]` | ersetzt Name und Anschrift gelöschter Pächter der Kommune nach Ablauf der Frist (Vorgabe 10 Jahre ab der Löschung); `--probelauf` listet nur; `--frist` ändert vorher die Frist; die Prüfkette bleibt gültig (Kapitel 8, Abschnitt 8.10); wiederholbar | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung bindung-loesen --kennung <k> --person <benutzername>` | löst die Bindung eines Benutzernamens an seine Konto-ID, wenn dieselbe Person ein neues Konto mit demselben Namen bekommen hat; die nächste Anmeldung bindet neu (Kapitel 8, „Bindung der Kennung“) | `PACHT_ADMIN_*`, `PACHT_STEUER_*` |
| `python -m pachtserver.verwaltung einrichten-demo` | Steuerdatenbank, technische Benutzer und Kommune `musterstadt` der Demo | wie oben |
| `./geheimnisse.sh anlegen \| selbstsigniert \| pruefen` | Geheimnisse und Datenbank-Zertifikate anlegen; vorläufiges Zertifikat für nginx; Vollständigkeit, Rechte und Ablauf prüfen | in `deploy/betrieb/` |
| `./realm.sh <kennung> "<Name>"` | Anmeldebereich einer Kommune als Datei | `PACHT_DOMAIN` |
| `./pentest.sh anlegen \| entfernen` | Testkommunen für den Penetrationstest (Abschnitt 7.4) | in `deploy/betrieb/` |
| `./sichern.sh` | Datenbanksicherung aller Datenbanken (Abschnitt 7.9) | in `deploy/betrieb/` |
| `./wiederherstellung-ueben.sh [<ordner>]` | Wiederherstellungsübung mit der neuesten oder der genannten Datenbanksicherung | in `deploy/betrieb/` |
| `deploy/compose/zugangsdaten.sh anlegen \| abgleichen` | Zugangsdaten der Demo anlegen bzw. das Passwort des Eigentümers des Schemas abgleichen | Demo |
| `deploy/compose/pilot_kopie.sh [entfernen]` | Pilotkopie anlegen oder entfernen; aufgerufen von `make web-pilot` | Demo |
| `python3 scripts/package_plugin.py` | Plugin-Paket bauen; aufgerufen von `make package` | Plugin-Repository |
| `python3 scripts/vendor_ocr.py --pypdfium2 [--tesseract-win <pfad>]` | mitgelieferte Komponenten bereitstellen; aufgerufen von `make vendor-ocr` | Plugin-Repository |

Die Befehle `pachtserver.*` laufen mit `PYTHONPATH` auf `kern` und `server`, in den Images schon gesetzt. Mit Docker Compose stehen sie über `docker compose run --rm einrichtung …` bereit. Belege: C / `pachtkern/schema/aktualisieren.py`, `pachtkern/nas_importer.py`; W / `server/pachtserver/migration.py`, `verwaltung.py`, `deploy/`; Q / `scripts/`.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.7 Aktualisieren

### Plugin aktualisieren

1. Das neue Paket bauen (Abschnitt 7.11).
2. Eine Datenbanksicherung ziehen: `pg_dump` der Datenbank und zusätzlich eine GeoPackage-Sicherung (Abschnitt 7.9).
3. Auf den Arbeitsplätzen das neue ZIP über **Erweiterungen → Erweiterungen verwalten und installieren … → Aus ZIP installieren** einspielen und QGIS neu starten.
4. Das Datenbank-Update als Eigentümer des Schemas einspielen (nächster Abschnitt). Bis dahin meldet das Plugin auf Arbeitsplätzen mit reinen Datenrechten „Datenbank-Update erforderlich“.
5. Auf einem Arbeitsplatz *Stammdaten → Texterkennung* und die Statuszeile im Navigator prüfen.

Die Release-Hinweise in `CHANGELOG.md` des Plugins nennen Schemaänderungen und nötige Rechte. Die Version steht in `qgis_plugin/kommunal_pacht/metadata.txt`.

In Entwicklungs- und Testumgebungen mit verlinktem Plugin genügt `git pull` auf dem gewünschten Branch, `git submodule update` und ein Neustart von QGIS.

### Datenbank des Plugins aktualisieren

Das Datenbank-Update läuft mit dem Eigentümerkonto. Es läuft aus einem Klon des Plugin-Repositories auf dem Stand des installierten Plugins, mit Python und den Paketen des Kerns (`pip install "./kern[alle]"`).

```bash
export POSTGRES_HOST=<server> POSTGRES_PORT=<port> POSTGRES_DB=<datenbank> POSTGRES_USER=<eigentuemer>
export POSTGRES_PASSWORD_FILE=<datei-mit-passwort>
PYTHONPATH=kern python3 -m pachtkern.schema
```

`make db-update` macht dasselbe und liest die Werte aus `.env` im Repository. Das Update ist wiederholbar und erneuert die Rechte der Rollen `pacht_lesen`, `pacht_arbeitsplatz` und `pacht_verwaltung`, auch für neue Tabellen (C / `pachtkern/schema/aktualisieren.py`).

Nach dem Update auf einen Stand mit geschützten Feldern im Vorgangsprotokoll (Core #11) einmal ältere Einträge bereinigen: `make db-update ARGS=--vorgaenge-bereinigen`. Bankverbindung und Kontaktdaten der Pächter verschwinden dann auch aus Einträgen vor dem Update; die Prüfkette bleibt gültig (Kapitel 8, Abschnitt 8.10).

Einmal im Jahr gelöschte Pächter pseudonymisieren, deren Löschung länger als die Frist zurückliegt: erst `make db-update ARGS="--pseudonymisieren --probelauf"`, dann `make db-update ARGS=--pseudonymisieren`. Vorher eine Sicherung anlegen; ältere Sicherungen enthalten die Namen weiter und sind nach ihrer eigenen Frist zu löschen (Kapitel 8, Abschnitt 8.10).

> [!IMPORTANT]
> Eine Datenbank der Web-Anwendung wird nicht mit `pachtkern.schema` aktualisiert, sondern mit `python -m pachtserver.migration hochziehen`.

Nach großen Importen beschleunigt ein `ANALYZE;` die ersten Abfragen. `VACUUM` und `ANALYZE` erledigt sonst der Autovacuum von PostgreSQL.

### Web-Anwendung aktualisieren mit Docker Compose

Migrationen laufen nur vorwärts, jede in einer eigenen Transaktion. Das Schema des Kerns wird nur erweitert. Ausnahmen tragen die Kennzeichnung `-- art: contract` und stehen in den Versionshinweisen (Kapitel 4, Abschnitt 4.9). Der Dienst `einrichtung` spielt die Migrationen bei jedem Start ein. Bricht eine Migration ab, wird nur sie zurückgenommen, und die neuen API- und Worker-Container starten nicht.

1. Die Versionshinweise (`client/CHANGELOG.md`) lesen und auf Migrationen mit `-- art: contract` achten. Die Fachadministration gibt das Update frei.
2. Den aktuellen Stand notieren und eine Datenbanksicherung ziehen:

   ```bash
   git rev-parse HEAD
   ./sichern.sh
   ```

3. Das Update am besten zuerst auf einem Testsystem mit einer eingespielten Datenbanksicherung ausprobieren.
4. Aktualisieren:

   ```bash
   git fetch --tags
   git checkout <vX.Y.Z>
   git submodule update --init
   docker compose up -d --build
   ```

5. Prüfen: `docker compose ps` (alle Dienste laufen), `docker compose logs einrichtung` (Migrationen), Warnungen in `docker compose logs api`, Anmeldung und ein Vertrag in der Anwendung, `./geheimnisse.sh pruefen`.
6. Die Wiederherstellung mit der neuen Version üben (Abschnitt 7.9) und das Update mit Vorlage B festhalten (Abschnitt 7.12).

Rückweg:

| Fall | Vorgehen |
| --- | --- |
| Migration gescheitert | Meldung in `docker compose logs einrichtung` lesen; den alten Stand auschecken und `docker compose up -d --build`. Bereits eingespielte Migrationen bleiben; da sie nur erweitern, läuft der alte Stand darauf. |
| Fehler nach dem Update | ebenso zum alten Stand zurück |
| Update enthielt eine Migration `-- art: contract` | Rückweg nur über die Datenbanksicherung aus Schritt 2. Änderungen seit dem Update gehen verloren; vorher aus den Vorgängen festhalten. |

Beleg: W / `deploy/betrieb/docker-compose.yml`, `server/pachtserver/migration.py`.

### Web-Anwendung aktualisieren mit Kubernetes

1. Vorher eine Datenbanksicherung ziehen.
2. Die neuen Images bauen und in der Wertedatei eintragen.
3. Aktualisieren:

   ```bash
   helm upgrade pacht deploy/helm/pachtverwaltung -n pacht -f werte.yaml --wait
   ```

   Der Einrichtungs-Job spielt fällige Migrationen ein, bevor neue Pods starten. Schlägt er fehl, bricht das Update ab, und die alten Pods laufen weiter.

4. Rückweg: `helm rollback`. Für Migrationen gilt dasselbe wie bei Compose.

### Kern anheben

Web-Anwendung und Plugin binden den Kern als Submodul auf einem festen Stand ein. Wie die Entwicklung den Stand anhebt, steht in Kapitel 1, Abschnitt 1.6. Für den Betrieb heißt das:

| Anwendung | Folge eines neuen Kernstands |
| --- | --- |
| Web | Der Kern steckt im Server-Image. Ein Update der Web-Anwendung bringt ihn mit. Ändert er das Schema, liefert die Web-Anwendung dazu eine Migration. |
| Plugin | Der Kern steckt im Plugin-Paket unter `_kern/`. Ein neues Paket bringt ihn mit. Ändert er das Schema, folgt das Datenbank-Update. |

`git submodule status` zeigt, welcher Kernstand in einem Klon eingebunden ist.

### Images und Abhängigkeiten

Alle Basis-Images sind per Digest festgelegt. Neue Versionen kommen mit dem Repository. Dependabot schlägt wöchentlich neue Stände für die Lock-Dateien, die Dockerfiles, `deploy/compose/docker-compose.yml`, `deploy/betrieb/docker-compose.yml` (PostgreSQL, Keycloak, certbot) und die GitHub Actions vor (W / `.github/dependabot.yml`). Die Prüfung der Abhängigkeiten beschreibt Kapitel 8.

### PostgreSQL und PostGIS

| Wechsel | Vorgehen | Beleg |
| --- | --- | --- |
| Hauptversion von PostgreSQL | nicht über das Image allein: Datenbanksicherung ziehen, neue Datenbank anlegen, Datenbanksicherung einspielen, wie beim Umzug auf einen neuen Server (Abschnitt 7.9) | – |
| Nebenversion von PostGIS | in jeder bestehenden Datenbank `ALTER EXTENSION postgis UPDATE;` ausführen. Dependabot schlägt solche Wechsel bewusst nicht vor. | W / `deploy/compose/docker-compose.yml`, `.github/dependabot.yml` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.8 Überwachen und Protokolle

### Zustand prüfen

| Prüfung | Wie | Erwartung | Beleg |
| --- | --- | --- | --- |
| Dienste (Compose) | `docker compose ps` | alle Dienste laufen, `db` und `keycloak-db` sind `healthy` | W / `deploy/betrieb/docker-compose.yml` |
| API lebt | `GET /api/gesundheit` | immer 200, solange der Prozess läuft; Version und Umgebung nur in `entwicklung` und `test` | W / `server/pachtserver/main.py` |
| API bereit | `GET /api/bereit` | 200 mit `"bereit": true`; 503, wenn die Steuerdatenbank fehlt oder nicht erreichbar ist | W / `server/pachtserver/main.py` |
| Datenbank einer Kommune | `GET /api/m/<kennung>/bereit` mit Anmeldung | Schema vorhanden | W / `server/pachtserver/main.py` |
| Betriebskennzahlen | `GET /metrics` an Port 8000 der API | Abschnitt „Betriebskennzahlen für Prometheus“ | W / `server/pachtserver/kennzahlen.py` |
| Datenbank des Plugins | `docker compose ps` (Container `healthy`) bzw. `pg_isready -h <server> -p <port>` | erreichbar | Q / `docker-compose.yml` |
| Zertifikate | `./geheimnisse.sh pruefen` | keine Warnung | W / `deploy/betrieb/geheimnisse.sh` |
| letzte Datenbanksicherung | Alter und Größe des neuesten Ordners bzw. der neuesten Datei | nicht älter als ein Tag | – |

Kubernetes prüft `/api/gesundheit` als Start- und Lebensprobe und `/api/bereit` als Bereitschaftsprobe (W / `deploy/helm/pachtverwaltung/templates/api.yaml`).

### Betriebskennzahlen für Prometheus

Die API liefert unter `/metrics` Betriebskennzahlen im Textformat von Prometheus. nginx reicht `/metrics` nicht weiter (`location = /metrics { return 404; }`). Prometheus fragt die API direkt im internen Netz ab, mit dem Token aus `kennzahlen_token`.

| Modell | Ziel | Voraussetzung |
| --- | --- | --- |
| Compose | `api:8000` | Prometheus im Netz `<projekt>_mitte`, in der Vorgabe `pacht-betrieb_mitte` |
| Kubernetes | `http://<release>-api.<namespace>.svc:8000/metrics` | Namespace von Prometheus in `networkPolicy.prometheus` |

| Betriebskennzahl | Labels | Bedeutung |
| --- | --- | --- |
| `pacht_http_anfragen_total` | `methode`, `route`, `status` | Anfragen je Routen-Vorlage |
| `pacht_http_dauer_sekunden` (Histogramm) | `methode`, `route` | Bearbeitungsdauer, ohne `/api/gesundheit`, `/api/bereit`, `/metrics` |
| `pacht_anmeldung_fehler_total` | `grund` | abgelehnte Zugriffstoken: `fehlt`, `abgelaufen`, `aussteller` (falsche Kommune), `ungueltig`, `client`, `kein_zugriffstoken` |
| `pacht_db_pool_belegt`, `pacht_db_pool_groesse` | `mandant` | belegte bzw. höchstens mögliche Datenbankverbindungen, über alle Prozesse |
| `pacht_db_pool_ausgelastet_total` | `mandant` | Anfragen ohne freie Verbindung (503) |
| `pacht_auftraege` | `mandant`, `status` | Hintergrundaufgaben `wartend` und `laeuft` |
| `pacht_auftrag_wartezeit_max_sekunden` | `mandant` | Alter der ältesten wartenden Hintergrundaufgabe |
| `pacht_auftraege_beendet_letzte_stunde` | `mandant`, `art`, `status` | in der letzten Stunde beendete Hintergrundaufgaben |
| `pacht_auftrag_laufzeit_max_sekunden` | `mandant`, `art` | längste Laufzeit der in der letzten Stunde fertigen Hintergrundaufgaben |
| `pacht_mandant_erreichbar` | `mandant` | Datenbank der Kommune bei der Abfrage erreichbar (1) oder nicht (0) |

Beleg: W / `server/pachtserver/kennzahlen.py`, `protokoll.py`. Adressen ohne passende Route erscheinen im Label `route` als `(unbekannt)`. Die Labels enthalten keine personenbezogenen Daten (Kapitel 8). Die Zahlen der Hintergrundaufgaben liest jede Abfrage aus den Datenbanken der Kommunen, mit einem Zeitlimit von 3 Sekunden je Kommune. Ein Abfrage-Intervall von 30 bis 60 Sekunden genügt.

Beispiel für die Abfrage:

```yaml
# prometheus.yml
scrape_configs:
  - job_name: pachtverwaltung
    scrape_interval: 30s
    static_configs: [{ targets: ["api:8000"] }]
    authorization: { credentials_file: /etc/prometheus/pacht-kennzahlen.token }
```

### Alarme

Beispielregeln; die Schwellen passt der Betrieb an die eigene Umgebung an.

```yaml
# regeln/pachtverwaltung.yml
groups:
  - name: pachtverwaltung
    rules:
      - alert: PachtServerfehler
        expr: sum(rate(pacht_http_anfragen_total{status=~"5.."}[5m])) / sum(rate(pacht_http_anfragen_total[5m])) > 0.02
        for: 10m
        annotations: { summary: "Mehr als 2 % der Anfragen enden mit Serverfehler" }
      - alert: PachtLangsam
        expr: histogram_quantile(0.95, sum by (le) (rate(pacht_http_dauer_sekunden_bucket[5m]))) > 2
        for: 15m
        annotations: { summary: "95 % der Anfragen brauchen länger als 2 s" }
      - alert: PachtPoolAusgelastet
        expr: increase(pacht_db_pool_ausgelastet_total[10m]) > 0
        annotations: { summary: "Kommune {{ $labels.mandant }}: Anfragen ohne freie Datenbankverbindung" }
      - alert: PachtPoolKnapp
        expr: pacht_db_pool_belegt / pacht_db_pool_groesse > 0.8
        for: 10m
        annotations: { summary: "Kommune {{ $labels.mandant }}: Datenbankverbindungen zu über 80 % belegt" }
      - alert: PachtMandantNichtErreichbar
        expr: pacht_mandant_erreichbar == 0
        for: 5m
        annotations: { summary: "Datenbank der Kommune {{ $labels.mandant }} nicht erreichbar" }
      - alert: PachtWarteschlangeStaut
        expr: pacht_auftrag_wartezeit_max_sekunden > 900
        for: 5m
        annotations: { summary: "Kommune {{ $labels.mandant }}: Auftrag wartet seit über 15 Minuten (Worker läuft?)" }
      - alert: PachtAuftraegeScheitern
        expr: sum by (mandant, art) (pacht_auftraege_beendet_letzte_stunde{status="fehler"}) >= 3
        annotations: { summary: "Kommune {{ $labels.mandant }}: Aufträge {{ $labels.art }} scheitern wiederholt" }
      - alert: PachtAnmeldefehlerHaeufen
        expr: sum(increase(pacht_anmeldung_fehler_total{grund=~"ungueltig|client|aussteller|kein_zugriffstoken"}[10m])) > 50
        annotations: { summary: "Viele ungültige Zugriffstoken – Fehlkonfiguration oder Angriffsversuch" }
      - alert: PachtApiFehlt
        expr: up{job="pachtverwaltung"} == 0
        for: 2m
        annotations: { summary: "API antwortet nicht auf /metrics" }
```

Abgelaufene Anmeldungen (`grund="abgelaufen"`) sind im Alltag normal und deshalb nicht im Alarm.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Anbindung an das Monitoring des Betreibers: Prometheus-Instanz, Dashboards, Alertmanager, Empfänger und Bereitschaft der Alarme.

### Prüfungen der Plugin-Datenbank

Das Plugin hat keinen eigenen Überwachungsdienst. Die folgenden Abfragen lassen sich in ein vorhandenes Monitoring übernehmen oder mit `psql` ausführen.

Technischer Zustand:

```sql
-- Größe der Datenbank: wächst gleichmäßig, Sprünge nach Importen
SELECT pg_size_pretty(pg_database_size(current_database()));

-- Größe der Dokumente je Art: Vertragsscans sind die größten Posten
SELECT dokument_art_code, count(*), pg_size_pretty(sum(groesse_bytes)) FROM pacht.dokument GROUP BY 1;
```

Freien Speicher prüft der Betrieb am Datenbankserver bzw. am Volume `pachtvertragapp_postgis_data`, bei Dateisystem-Ablage zusätzlich am Ablageverzeichnis.

Fachlicher Zustand:

```sql
-- offene ALKIS-Fortführungen (Pachtflächen auf untergegangenen Flurstücken)
SELECT count(*) FROM pacht.v_alkis_fortfuehrung_konflikte;

-- Doppelverpachtungen (Überlappung aktiver Pachtflächen über 1 m²)
SELECT count(*) FROM pacht.v_doppelverpachtung_warnung;

-- aktive Verträge, die in den nächsten 180 Tagen enden oder abgelaufen sind
SELECT vertragsnummer, pachtende FROM pacht.vertrag
WHERE status = 'AKTIV' AND pachtende <= CURRENT_DATE + 180 ORDER BY pachtende;

-- aktive Verträge ohne Vertragsscan
SELECT count(*) FROM pacht.vertrag v
WHERE v.status = 'AKTIV'
  AND NOT EXISTS (SELECT 1 FROM pacht.dokument d
                  WHERE d.vertrag_id = v.id AND d.dokument_art_code = 'VERTRAG_SCAN' AND d.ist_aktiv);
```

| Befund | Bedeutung | Reaktion |
| --- | --- | --- |
| offene Fortführungen über 0 | Das Kataster wurde aktualisiert. | Fachbereich bearbeitet sie im Fortführungs-Assistenten (Kapitel 5, Abschnitt 5.7). |
| Doppelverpachtungen über 0 | Pachtflächen überlappen. | Fachbereich prüft und korrigiert die Flächen (Kapitel 5, Abschnitt 5.8). |
| auslaufende Verträge | Verlängerung oder Kündigung steht an. | Fachbereich informieren. |
| Verträge ohne Scan | Papierverträge sind noch nicht digitalisiert. | Arbeitsliste für den Fachbereich |

Belege der Datenbanksichten: C / `pachtkern/schema/init/05_fortfuehrung_engine.sql`.

### Betriebsprotokoll

API und Worker schreiben eine JSON-Zeile je Eintrag auf die Standardausgabe. Die Zeilen enthalten keine personenbezogenen Daten; die Regeln dazu stehen in Kapitel 8.

| Feld | Inhalt |
| --- | --- |
| `zeit` | Zeitpunkt in UTC, ISO 8601 mit Millisekunden |
| `ebene` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `logger` | Name des Programmteils, zum Beispiel `pachtserver` |
| `meldung` | Meldung |
| `anfrage` | Anfrage-Kennung |
| `mandant` | Kennung der Kommune |
| `methode`, `route`, `status`, `dauer_ms` | Methode, Routen-Vorlage, Status und Dauer einer Anfrage |
| `auftrag`, `art` | Nummer und Art einer Hintergrundaufgabe |
| `fehler` | Art des Fehlers, bei Datenbankfehlern mit SQLSTATE, Constraint, Tabelle und Spalte |
| `anker` | Anker der Integritätsprüfung |
| `ausnahme` | Art und Aufrufstellen einer Ausnahme, ohne Meldungstext |

Beleg: W / `server/pachtserver/protokoll.py`. Das Format setzt `PACHT_PROTOKOLL_FORMAT`, die Ebene `PACHT_PROTOKOLL_EBENE`. Prüfungen von `/api/gesundheit` und `/api/bereit` stehen nur auf Ebene `DEBUG` im Protokoll. Das Zugriffsprotokoll von uvicorn ist abgeschaltet. Jede Anfrage erscheint stattdessen als eigene Zeile „Anfrage“ mit Routen-Vorlage statt der aufgerufenen Adresse, Status und Dauer; Anfragen mit Status ab 500 stehen auf Ebene `WARNING`.

**Anfrage-Kennung.** Jede Anfrage hat eine Kennung. Ein mitgeschickter Kopf `X-Request-ID` wird übernommen, wenn er 8 bis 64 Zeichen aus `A–Z`, `a–z`, `0–9`, `.`, `_` und `-` hat; sonst entsteht eine neue Kennung. Sie steht in der Antwort und in der Fehlermeldung bei Status 500. So findet die Betreuung den Eintrag im Protokoll.

**Webserver.** nginx schreibt eine JSON-Zeile je Anfrage im Format `pacht` mit den Feldern `zeit`, `adresse`, `methode`, `pfad` (ohne Abfrageteil), `status`, `bytes` und `dauer` (W / `client/nginx-grenzen.conf`, `deploy/betrieb/nginx-tls.conf`).

**Keycloak** schreibt im Betrieb JSON (`KC_LOG_CONSOLE_OUTPUT: json`).

**Protokolle lesen und aufbewahren:**

| Protokoll | Befehl | Aufbewahrung |
| --- | --- | --- |
| Anwendung | `docker compose logs api worker` | 5 Dateien zu je 20 MB je Dienst |
| Einrichtung und Migrationen | `docker compose logs einrichtung` | wie oben |
| Webserver | `docker compose logs web` | wie oben |
| Datenbank | `docker compose logs db` | wie oben; PostgreSQL schreibt bei Fehlern die Anweisung mit |
| Datenbanksicherung | Datei aus dem cron-Eintrag, zum Beispiel `/var/log/pacht-sicherung.log` | über `logrotate`, zum Beispiel 12 Monate |

Die Docker-Protokolle rotieren nach Größe, nicht nach Zeit (W / `deploy/betrieb/docker-compose.yml`, Abschnitt `x-protokoll`). Wer eine feste Frist braucht oder zentral auswertet, leitet die Protokolle an das zentrale Protokollsystem weiter (Docker-Treiber `journald` oder `syslog`) und legt dort Frist und Zugriff fest. Empfohlen sind 90 Tage für Webserver und Anwendung. Die Protokolle mit Personendaten und ihre Aufbewahrung listet Kapitel 8.

**Warnungen beachten.** Nach jedem Start und Update `docker compose logs api worker` auf Warnungen prüfen:

| Warnung | Bedeutung |
| --- | --- |
| „Verbindung zur Datenbank ohne geprüftes TLS“ | Für die Kommune ist weder `verify-ca` noch `verify-full` eingestellt (nur in `betrieb`). |
| „Kommune nutzt den gemeinsamen Datenbank-Benutzer“ | Die Kommune hat keinen eigenen Benutzer; `mandant-anlegen` mit `PACHT_MANDANTEN_SCHLUESSEL` ausführen (nur in `betrieb`). |
| „Bereitschaft: Steuerdatenbank nicht erreichbar“ | `/api/bereit` antwortet mit 503. |
| „Kommune nicht erreichbar“ (Worker) | Der Worker bearbeitet die anderen Kommunen weiter. |
| „Stichtag nicht gespeichert“, „Zugriffsprotokoll nicht bereinigt“ (Worker) | Eine wiederkehrende Arbeit ist für die Kommune gescheitert. |

Belege: W / `server/pachtserver/mandanten.py`, `main.py`, `worker.py`.

### Zertifikate

| Zertifikat | Gültigkeit | Erneuern | Beleg |
| --- | --- | --- | --- |
| nginx, eigenes | nach Aussteller | Dateien in `zertifikate/` ersetzen; nginx lädt spätestens nach 6 Stunden neu, sofort mit `docker compose exec web nginx -s reload`. `./geheimnisse.sh pruefen` warnt 14 Tage vor Ablauf. | W / `deploy/betrieb/geheimnisse.sh`, `docker-compose.yml` |
| nginx, ACME | nach Let's Encrypt | `certbot` erneuert selbst (Prüfung alle 12 Stunden) | W / `deploy/betrieb/docker-compose.yml` |
| nginx, vorläufig | 30 Tage | durch ein echtes Zertifikat ersetzen | W / `deploy/betrieb/geheimnisse.sh` |
| TLS der Datenbank | 825 Tage | `geheim/db_tls_zertifikat.pem` löschen, `./geheimnisse.sh anlegen`, `docker compose restart db` | W / `deploy/betrieb/geheimnisse.sh` |
| CA der Datenbank | 10 Jahre | [TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verfahren zur Erneuerung der Datenbank-CA | W / `deploy/betrieb/geheimnisse.sh` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.9 Sichern und Wiederherstellen

### Was gesichert wird

| Was | Wie | Wann | Aufbewahrung |
| --- | --- | --- | --- |
| Web: Datenbanken der Kommunen, Steuerdatenbank, Rollen, Keycloak | `./sichern.sh` | täglich per cron | 14 Tage am Server (`PACHT_SICHERUNG_TAGE`), länger außer Haus |
| Web: `geheim/` und `.env` | Kopie in einen Tresor oder verschlüsselt | nach jeder Änderung | solange Datenbanksicherungen damit eingespielt werden sollen |
| Plugin: Datenbank (Schema `pacht` und ALKIS-Bestand in `public`) | `pg_dump` | täglich, automatisiert | – |
| Plugin: GeoPackage-Sicherung | im Plugin (Kapitel 5, Abschnitt 5.9.4) | vor größeren Änderungen: NAS-Import, Excel-Import mit „Bestand ersetzen“, Zusammenführen vieler Verträge, Plugin-Update | – |
| Dokumente im Dateisystem der Kommune (Ablage, Eingangsordner) | Dateisicherung der Kommune | nach Plan der Kommune | nach Plan der Kommune |

Datenbanksicherungen enthalten Personendaten. Sie liegen auf einem anderen Datenträger und zusätzlich verschlüsselt außer Haus, zum Beispiel mit `restic` oder `borg` auf den Sicherungsordner. Geheimnisse liegen getrennt von den Datenbanksicherungen: Wer beides hat, hat alles.

Die GeoPackage-Sicherung in der Web-Anwendung (Kapitel 3, Abschnitt 3.22.2) ist ein fachlicher Export einer Kommune. Sie ersetzt die Datenbanksicherung nicht. Den ALKIS-Bestand enthält sie nicht.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Wiederherstellungsziele RPO und RTO je Betriebsmodell.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Aufbewahrungsfrist der Datenbanksicherungen außer Haus und Ort der Auslagerung.

### Sichern mit Docker Compose

`./sichern.sh` in `deploy/betrieb/` startet den Dienst `sicherung` (Profil `werkzeuge`). Er schreibt je Lauf einen Ordner `JJJJ-MM-TT_HHMMSS` in den Zielordner `PACHT_SICHERUNG_ORDNER` (Vorgabe `./sicherung`). Der Zielordner hat die Rechte 0700, die Dateien entstehen mit `umask 077`.

| Datei | Inhalt |
| --- | --- |
| `mandant_<kennung>.dump` | Datenbank einer Kommune (`pg_dump`, Format custom); alle Kommunen der Steuerdatenbank |
| `steuerung.dump` | Steuerdatenbank |
| `mandanten.txt` | Kennung, Host, Port und Datenbank je Kommune |
| `rollen.sql` | Rollen mit Passwort-Hashes (`pg_dumpall --roles-only`) |
| `keycloak.dump` | Datenbank des Anmeldedienstes mit Anmeldebereichen, Konten und Einstellungen; vollständiger als ein Export eines Anmeldebereichs |
| `PRUEFSUMMEN` | SHA-256 aller Dateien |

Ein laufender Lauf heißt `….unvollstaendig`. Erst am Ende bekommt der Ordner seinen Namen. Vollständige Läufe älter als `PACHT_SICHERUNG_TAGE` löscht das Skript, abgebrochene nach einem Tag (W / `deploy/betrieb/sichern.sh`, `sichern-im-container.sh`).

Täglich per cron, zum Beispiel:

```cron
15 2 * * *  /srv/pachtverwaltung/deploy/betrieb/sichern.sh >> /var/log/pacht-sicherung.log 2>&1
```

### Wiederherstellung üben

```bash
./wiederherstellung-ueben.sh                          # neueste Sicherung
./wiederherstellung-ueben.sh sicherung/<JJJJ-MM-TT_HHMMSS>
```

Das Skript prüft die Prüfsummen und spielt alles in eine leere Wegwerf-Datenbank ohne Netz ein. Es gibt je Kommune nur Anzahlen aus: Verträge, Pächter, Pachtflächen, Dokumente, Vorgänge. Dazu prüft es die Prüfkette der Vorgänge (erwartet: 0 Befunde) und zählt Anmeldebereiche und Konten des Anmeldedienstes. Der laufende Betrieb bleibt unberührt (W / `deploy/betrieb/wiederherstellung-ueben.sh`).

Die Übung läuft vierteljährlich und nach jedem Update. Das Ergebnis hält Vorlage A fest (Abschnitt 7.12). Die Anzahlen werden mit der Anwendung verglichen (Statistik).

### Wiederherstellen einer Kommune mit Docker Compose

Beispiel: Kommune `<kennung>`, Datenbank `pacht_<kennung>`, Datenbanksicherung `S=sicherung/<JJJJ-MM-TT_HHMMSS>`. Alle Befehle in `deploy/betrieb/`.

1. API und Worker anhalten:

   ```bash
   docker compose stop api worker
   ```

2. Die Datenbank neu anlegen und die Datenbanksicherung mit Suchpfad `public` einspielen:

   ```bash
   docker compose exec -T db psql -U pacht_admin -d postgres -c 'DROP DATABASE pacht_<kennung> WITH (FORCE);' \
     -c 'CREATE DATABASE pacht_<kennung>;'
   docker compose exec -T db pg_restore -f - < "$S/mandant_<kennung>.dump" \
     | sed "s/^SELECT pg_catalog.set_config('search_path', '', false);/SELECT pg_catalog.set_config('search_path', 'public', false);/" \
     | docker compose exec -T db psql -U pacht_admin -d pacht_<kennung> -v ON_ERROR_STOP=1 -q
   ```

3. Die Kommune mit denselben Angaben erneut eintragen. Die Rechte auf die Datenbank selbst (`CONNECT`) stehen nicht im Dump.

   ```bash
   docker compose run --rm einrichtung python -m pachtserver.verwaltung mandant-anlegen --kennung <kennung> \
     --name "<Name der Kommune>" --db-host db --db-name pacht_<kennung> --anmeldebereich <kennung> --connect-einschraenken
   ```

4. API und Worker starten:

   ```bash
   docker compose start api worker
   ```

### Wiederherstellen auf einem neuen Server

1. Das Repository wie bei der Installation klonen (Abschnitt 7.3, Schritt 1).
2. `geheim/` und `.env` aus ihrer Kopie zurücklegen.
3. Die Datenbanken starten:

   ```bash
   docker compose up -d db keycloak-db
   ```

4. Die Rollen einspielen. Meldungen zu schon vorhandenen Rollen sind harmlos.

   ```bash
   docker compose exec -T db psql -U pacht_admin -d postgres < "$S/rollen.sql"
   ```

5. Die Steuerdatenbank (`steuerung.dump`, Datenbank `pacht_steuerung`) und jede Kommune wie im vorigen Abschnitt einspielen.

6. Keycloak einspielen:

   ```bash
   docker compose stop keycloak
   docker compose exec -T keycloak-db dropdb -U keycloak --if-exists --force keycloak
   docker compose exec -T keycloak-db createdb -U keycloak keycloak
   docker compose exec -T keycloak-db pg_restore -U keycloak -d keycloak --no-owner --exit-on-error < "$S/keycloak.dump"
   docker compose up -d
   ```

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Notfallhandbuch: Meldewege, Ansprechpartner, Reihenfolge des Wiederanlaufs, Entscheidung über Wiederherstellung und Information der Fachbereiche.

### Sichern mit Kubernetes

Die Datenbanksicherung der Kommunen und des Keycloak gehört zum Betrieb von PostgreSQL und Keycloak im Rechenzentrum: `pg_dump` je Kommune, Steuerdatenbank, Rollen und die Datenbank von Keycloak. Vorgehen und Übung entsprechen dem Compose-Betrieb. Nach dem Zurückspielen einer Kommune setzt `helm upgrade` die `CONNECT`-Rechte wieder, die nicht im Dump stehen.

### Sichern der Plugin-Datenbank

Im Entwicklungs-Container:

```bash
docker exec pacht_postgis pg_dump -U pacht_admin -d kommunal_pacht -Fc > pacht_$(date +%F).dump
docker exec -i pacht_postgis pg_restore -U pacht_admin -d kommunal_pacht --clean --if-exists < pacht_<datum>.dump
```

Auf einem Datenbankserver:

```bash
pg_dump -h <server> -U <eigentuemer> -d <datenbank> -Fc -f pacht_$(date +%F).dump
pg_restore -h <server> -U <eigentuemer> -d <datenbank> --clean --if-exists pacht_<datum>.dump
```

> [!IMPORTANT]
> Bei Dateisystem-Ablage liegen die Dokumente außerhalb der Datenbank. `pg_dump` sichert dann nur die Verweise. Das Ablageverzeichnis wird zusätzlich gesichert. Die GeoPackage-Sicherung des Plugins enthält die Dokumente vollständig, auch aus der Dateisystem-Ablage.

Die GeoPackage-Sicherung hat zwei Modi beim Einspielen: **Wiederherstellung** ersetzt den Fachbestand der Zieldatenbank in einer Transaktion; **Zusammenführen** ergänzt über Vertragsnummer und Partei-Nr. Dokumente landen in der Dokumentablage des Zielsystems. Der ALKIS-Bestand ist nicht enthalten; die Zieldatenbank braucht denselben Katasterbestand. Die Wiederherstellung leert Tabellen und ist dem Eigentümerkonto vorbehalten (C / `pachtkern/geopackage_transfer.py`; Kapitel 8). Vor dem Einspielen einer älteren GeoPackage-Sicherung ohne Dokumente warnt das Plugin.

Die Wiederherstellung der Plugin-Datenbank wird monatlich in eine Testdatenbank geübt, zum Beispiel in einen zweiten Container.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.10 Importe und Texterkennung

### ALKIS-Import mit der Kommandozeile

Der Import liest eine NAS-Datei (ALKIS NAS 7.1, `*.xml` oder `*.nas`) und ersetzt den gesamten ALKIS-Bestand im Schema `public`: Flurstücke, Gemarkungen, Buchung, Personen, Nutzung. Fachdaten bleiben in der Vorgabe erhalten. Er läuft mit dem Eigentümerkonto.

```bash
export POSTGRES_HOST=<server> POSTGRES_PORT=<port> POSTGRES_DB=<datenbank> POSTGRES_USER=<eigentuemer>
export POSTGRES_PASSWORD_FILE=<datei-mit-passwort>

# Kataster importieren oder aktualisieren; Fachdaten bleiben erhalten
python3 kern/pachtkern/nas_importer.py <datei.xml>

# zum Ausprobieren: zusätzlich drei Beispielverträge auf kommunalen Flurstücken; leert dafür die Fachdaten
python3 kern/pachtkern/nas_importer.py <datei.xml> --demo-vertraege

# Neuaufbau: alle Fachdaten löschen (Verträge, Pächter, Pachtflächen, Historie, Dokumente)
python3 kern/pachtkern/nas_importer.py <datei.xml> --fachdaten-loeschen
```

| Regel | Inhalt | Beleg |
| --- | --- | --- |
| Löschen nur mit Bestätigung | Mit `--fachdaten-loeschen` oder `--demo-vertraege` nennt der Import, wie viele Verträge, Parteien und Dokumente verloren gehen, und verlangt die Eingabe `LÖSCHEN`. Ohne Terminal bricht er ohne Änderung ab, außer `--ja` ist angegeben. | C / `pachtkern/nas_importer.py`, `pruefe_loeschung` |
| Dateien der Ablage | Dokumente aus der Dateisystem-Ablage bleiben beim Löschen als Dateien im Ablageverzeichnis zurück. | C / `pachtkern/nas_importer.py` |
| Nacharbeiten im Import | Am Ende füllt der Import die Zwischenspeicher für Eigentümer und Nutzungsarten und führt `ANALYZE` aus. Von Hand: `SELECT public.fn_refresh_alkis_flurstueck_caches();` | C / `pachtkern/nas_importer.py` |
| Verbindung | Variablen `POSTGRES_*` (Abschnitt 7.5); ohne Benutzer und Passwort Abbruch | C / `pachtkern/db.py` |
| Geometrie | Ist GDAL vorhanden, wandelt der Import die GML-Flächen mit GDAL um, sonst mit dem Kern. Das Ergebnis ist gleich. | C / `pachtkern/nas_importer.py`, `gml_geometrie.py` |
| Alternative | NorBIT alkisimport schreibt in dasselbe Schema `public`. | Q / `qgis_plugin/kommunal_pacht/metadata.txt` |
| Personendaten | NAS-Dateien enthalten personenbezogene Daten. `*.xml` und `*.nas` sind per `.gitignore` aus den Repositories ausgeschlossen. | Q / `.gitignore` |

Vor dem Import mit Löschoption eine Datenbanksicherung ziehen. Nach einem Kataster-Update bearbeitet der Fachbereich die offenen Fortführungen (Kapitel 5, Abschnitt 5.7; Kapitel 3, Abschnitt 3.11).

### ALKIS-Import in der Web-Anwendung

Die Mandantenadministration lädt die NAS-Datei unter *Verwaltung → Bestand → ALKIS-Import* hoch (Kapitel 3, Abschnitt 3.22.4). Prüflauf und Import laufen als Hintergrundaufgaben des Workers mit dem Bestandsbenutzer.

| Thema | Angabe | Beleg |
| --- | --- | --- |
| Höchstgröße | `PACHT_NAS_MAX_MB`, Vorgabe 500 MB; über nginx höchstens 512 MB | W / `server/pachtserver/alkis_import.py`, `client/nginx-orte.conf` |
| Leistung | Eine Bestandsdatei von 341 MB mit 8.541 Flurstücken liest der Worker in etwa 13 Sekunden mit unter 400 MB Speicher. | – |
| Voraussetzung | `PACHT_BESTAND_DB_USER` am Worker | W / `server/pachtserver/worker.py` |
| Löschen der Fachdaten | gibt es im Web nicht; dafür bleibt die Kommandozeile | W / `server/pachtserver/alkis_import.py` |
| Datenbanksicherung vorher | nicht nötig: Der Import ändert die Fachdaten nicht, und die GeoPackage-Sicherung enthält den ALKIS-Bestand nicht. Den vorigen Stand stellt das erneute Einspielen der vorigen NAS-Datei her. | – |

### Excel-Import

Pächter- und Vertragslisten (`.xlsx`, `.ods`, `.csv`) importiert die Fachadministration in der Anwendung (Kapitel 3, Abschnitt 3.22.3; Kapitel 5, Abschnitt 5.10.1). Für den Betrieb gilt:

| Regel | Inhalt |
| --- | --- |
| Prüflauf zuerst | Immer zuerst den Prüflauf ausführen. Rote Zeilen werden nicht übernommen, gelbe mit Nacharbeitshinweis. |
| Bestand ersetzen | nur für den Erstaufbau; vorher sichern. Im Plugin nur mit dem Eigentümerkonto. Im Web nur mit dem Recht `bestand_verwalten` und mit `PACHT_BESTAND_DB_USER` am Worker; vorher entsteht dort automatisch eine GeoPackage-Sicherung. |
| Nacharbeitsliste | enthält Namen und Flurstücke aus der Quelldatei; so vertraulich wie die Quelldatei behandeln |
| Vorgaben | `import.*` in `pacht.einstellung` (Abschnitt 7.5); in Plugin und Web gleich |
| Grenzen | 50 MB je Datei oder entpacktem Teil, 100.000 Zeilen, 1.000 Spalten (Kapitel 2, Abschnitt 2.5) |

Nach einem großen Import beschleunigt `ANALYZE;` die ersten Abfragen.

### Grenzen für hochgeladene Dateien

| Datei | Grenze | Beleg |
| --- | --- | --- |
| jede Anfrage über nginx | 512 MB, Lesezeit der API 120 s | W / `client/nginx-orte.conf` |
| Dokument, Vertragsscan, Datei eines Dokumentenordners | `PACHT_DOKUMENT_MAX_MB` (100 MB) und die Höchstgröße der Kommune | W / `server/pachtserver/rumpf.py` |
| ZIP eines Dokumentenordners | `PACHT_ORDNER_ZIP_MAX_MB` (1.000 MB) | W / `server/pachtserver/rumpf.py` |
| GeoPackage-Sicherung | `PACHT_SICHERUNG_MAX_MB` (500 MB) | W / `server/pachtserver/sicherung.py` |
| NAS-Datei | `PACHT_NAS_MAX_MB` (500 MB) | W / `server/pachtserver/alkis_import.py` |
| Anhang einer E-Mail | `PACHT_MAIL_MAX_MB` (20 MB) | W / `server/pachtserver/paechter_paket.py` |
| Grenzen beim Lesen fremder Dateien | Kapitel 2, Abschnitt 2.5 | C / `pachtkern/excel_importer.py`, `pdf_lesen.py` |

### Texterkennung bereitstellen

Der Vertragsscan liest PDF-Dateien und erkennt den Text eingescannter Seiten. Alles läuft lokal; es werden keine Daten übertragen. Die Reihenfolge der Werkzeuge steht in Kapitel 6, Abschnitt 6.9.

| Plattform | pypdfium2 | Tesseract |
| --- | --- | --- |
| Plugin unter Windows | im Paket (`make vendor-ocr`) | im Paket (`make vendor-ocr TESSERACT_WIN=<installationsverzeichnis>`) |
| Plugin unter Linux | im Paket oder aus dem Repository (`make vendor-ocr`) | Systempaket: `sudo apt install tesseract-ocr tesseract-ocr-deu` |
| Web-Anwendung | im Server-Image | im Server-Image (`tesseract-ocr`, `tesseract-ocr-deu`) |

Belege: Q / `scripts/vendor_ocr.py`, `scripts/package_plugin.py`; W / `server/Dockerfile`.

Tesseract für Windows bereitstellen:

1. Auf einem Windows-Rechner den Tesseract-Installer der UB Mannheim (`https://github.com/UB-Mannheim/tesseract/wiki`) ausführen und die Sprache „German“ wählen.
2. Das Installationsverzeichnis, zum Beispiel `C:\Program Files\Tesseract-OCR`, auf den Build-Rechner kopieren. Es muss `tesseract.exe` und `tessdata/deu.traineddata` enthalten.
3. Ausführen:

   ```bash
   make vendor-ocr TESSERACT_WIN=<pfad>/Tesseract-OCR
   ```

Das Skript übernimmt Programm, DLLs, Lizenzdateien und die Sprachmodelle `deu`, `eng`, `osd` und gibt die Prüfsumme von `tesseract.exe` aus. Den Installer der UB Mannheim vor der Installation mit der dort genannten Prüfsumme abgleichen und die Tesseract-Version im Release vermerken. pypdfium2 5.15.2 lädt das Skript für Windows x64 und Linux x86_64 von PyPI und prüft die SHA-256-Prüfsumme. Je Zielverzeichnis legt es eine Prüfsummenliste `SHA256SUMS` an, gegen die `make package` prüft. pypdfium2 verarbeitet fremde PDF-Dateien: bei jedem Plugin-Release die aktuelle Version auf PyPI prüfen und `PYPDFIUM2_VERSION` samt Prüfsummen in `scripts/vendor_ocr.py` anheben. Die Dateien liegen unter `qgis_plugin/kommunal_pacht/vendor/` und nicht im Repository. Ein verlinktes Plugin findet sie dort ebenfalls (Q / `scripts/vendor_ocr.py`).

Ohne Tesseract lassen sich PDF-Dateien weiter einlesen und zuordnen. Angaben aus reinen Scans trägt der Anwender dann von Hand ein. Den Stand am Arbeitsplatz zeigt *Stammdaten → Texterkennung*, den Stand am Server die gleichnamige Seite der Web-Anwendung. Den Pfad zu Tesseract kann `KOMMUNAL_PACHT_TESSERACT` vorgeben. Mit Texterkennung braucht der Worker deutlich mehr Speicher (Abschnitt 7.1).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.11 Bauen und Ausliefern

### CI-Workflows

Alle drei Repositories prüfen jeden Push auf `dev`, `test` und `main` sowie jeden Pull Request mit GitHub Actions. Plugin und Web-Anwendung holen den Kern als Submodul aus dem öffentlichen Repository Pachtverwaltung-Core, ohne eigenes Token; Zugangsdaten bleiben nicht im Arbeitsverzeichnis (`persist-credentials: false`).

| Repository | Workflow | Job | Inhalt |
| --- | --- | --- | --- |
| Core | `.github/workflows/ci.yml` („Kern“) | `test` | `pip install ".[alle,test]"` mit Python 3.12, danach `pytest` |
| Core | | `schema` | PostGIS `postgis/postgis:16-3.4` als Dienst, alle Init-Skripte einspielen, Datenbank-Update zweimal, `tests/db_protokoll.py` |
| QGIS | `.github/workflows/plugin.yml` („Plugin“) | `paket` | Plugin-ZIP mit `scripts/package_plugin.py` bauen, prüfen, dass der Kern und nicht der Demobestand im ZIP liegt und die Prüfsumme stimmt, Artefakt `plugin-zip` (ZIP und `.sha256`, 7 Tage) hochladen. Die mitgelieferten Komponenten (`make vendor-ocr`) fehlen in diesem ZIP. |
| QGIS | | `tests` | `make test` im Container `qgis/qgis:3.40` ohne Bildschirm gegen eine PostGIS aus dem Basisschema; höchstens 30 Minuten |
| QGIS | | `qgis` | Prüfsumme des Artefakts prüfen, alle Module des ZIP in QGIS 3.40 laden; scheitert bei einem Importfehler |
| QGIS | | `pruefung` | `pip-audit` der mitgelieferten Python-Pakete mit Stückliste (Artefakt `sbom`, 90 Tage), `bandit` über Plugin und Skripte ab mittlerer Schwere, gitleaks über die Git-Historie (Kapitel 8); lokal `make pruefen` |
| Web | `.github/workflows/web.yml` („Web-Anwendung“) | `server` | Server-Tests ohne Datenbank |
| Web | | `server-db` | Server-Tests gegen eine PostGIS mit Demobestand, Steuerdatenbank und Migrationen |
| Web | | `client` | `npm ci` und `npm run build` mit Node 22 |
| Web | | `abhaengigkeiten` | Prüfung der Python- und npm-Abhängigkeiten (Kapitel 8) |
| Web | | `images` | Images mit Ziel `betrieb` bauen; `deploy/betrieb` prüfen (Syntax der Skripte, `geheimnisse.sh`, `docker compose config`, `nginx -t` mit TLS); Helm-Chart mit `helm lint`, `helm template` und kubeconform prüfen; Schwachstellenprüfung und Stückliste (Artefakt `sbom`, 90 Tage, Kapitel 8) |
| Web | | `geheimnisse` | Suche nach Geheimnissen in der Git-Historie (Kapitel 8) |
| Web | | `oberflaeche` | `make web-up` und `make web-e2e`; bei Fehlern die Protokolle der Container und die Playwright-Spuren (Artefakt `playwright-spuren`, 7 Tage) |

Belege: C / `.github/workflows/ci.yml`; Q / `.github/workflows/plugin.yml`; W / `.github/workflows/web.yml`. Die CI veröffentlicht keine Images und keine Releases. Dependabot öffnet in Web- und Plugin-Repository wöchentlich am Montag Pull Requests nach `dev` (W / `.github/dependabot.yml`, Q / `.github/dependabot.yml`).

Die Tests des Plugins lassen sich lokal gegen eine frische Datenbank mit Demobestand nachstellen; `schema/demo/initdb.sh` spielt Basisschema und Demobestand in Nummernfolge ein. Das Passwort des Wegwerf-Containers kommt aus einer Datei in die Umgebung:

```bash
export POSTGRES_PASSWORD="$(cat <datei-mit-passwort>)"
docker run -d --name pacht_kern_test -e POSTGRES_DB=kommunal_pacht -e POSTGRES_USER=pacht_admin -e POSTGRES_PASSWORD \
  -p 55437:5432 -v "$PWD/kern/pachtkern/schema/init:/pacht/init:ro" -v "$PWD/kern/pachtkern/schema/demo:/pacht/demo:ro" \
  -v "$PWD/kern/pachtkern/schema/demo/initdb.sh:/docker-entrypoint-initdb.d/pacht.sh:ro" postgis/postgis:16-3.4
POSTGRES_PORT=55437 POSTGRES_USER=pacht_admin make test
docker rm -f pacht_kern_test
```

Die Tests brauchen die Python-Bindungen von QGIS (`python3 -c "import qgis"`) und `psycopg2`. Tests mit Datenbank werden übersprungen, wenn keine Datenbank erreichbar ist (Kapitel 6, Abschnitt 6.10).

### Release-Ablauf

Änderungen kommen nur über Pull Requests nach `dev`, `test` und `main`. Ein Release ist ein Tag `vX.Y.Z` auf `main` (Kapitel 1, Abschnitt 1.6).

1. Den Stand in `test` abnehmen (Fachbereich).
2. Die Version erhöhen: Core in `pachtkern/__init__.py` und `pyproject.toml`, Web in `server/pachtserver/__init__.py`, Plugin in `qgis_plugin/kommunal_pacht/metadata.txt` (`version=`).
3. Die Versionshinweise ergänzen: Plugin in `CHANGELOG.md`, Web in `client/CHANGELOG.md`. Sie nennen neue Funktionen, Fehlerbehebungen und Hinweise zum Update, zum Beispiel neue Init-Skripte, Migrationen mit `-- art: contract` und nötige Rechte.
4. Plugin: die Bedienungsanleitung prüfen; bei Änderungen der Oberfläche `make handbuch`.
5. Pull Request `test` → `main`; nach dem Merge den Tag `vX.Y.Z` setzen und ein GitHub-Release anlegen.
6. Plugin: das Paket mit `make release` bauen (nächster Abschnitt) und mit der Datei `.sha256` am Release anhängen oder intern verteilen.
7. Web: die Images bauen (Compose auf dem Server, Kubernetes in die Registry).

Ein neuer Stand des Kerns wird zuerst im Core-Repository getaggt. Danach heben Web-Anwendung und Plugin ihn an (Kapitel 1, Abschnitt 1.6).

### Plugin-Paket bauen

Auf dem Build-Rechner im Plugin-Repository, auf dem Release-Tag und mit Submodul:

```bash
make vendor-ocr TESSERACT_WIN=<pfad>/Tesseract-OCR
make release
```

`make release` schreibt `dist/kommunal_pacht-<version>.zip` und `dist/kommunal_pacht-<version>.zip.sha256`; es bricht ab, wenn Plugin oder Kern nicht eingecheckte Änderungen haben oder `HEAD` nicht auf dem Tag `v<version>` steht. Für Zwischenstände baut `make package` ohne diese Prüfung. Die Arbeitsplätze prüfen die Prüfsumme vor der Installation (`sha256sum -c`, unter Windows `Get-FileHash`). Signiert wird das ZIP nicht. Das Paket enthält das Plugin, den Kern unter `_kern/pachtkern/`, die mitgelieferten Komponenten unter `vendor/` und die Hilfe unter `hilfe/` (Kapitel 6, Abschnitt 6.9). Am Ende meldet das Skript Größe, Kernversion, Zahl der Hilfe-Dateien und für pypdfium2 und Tesseract für Windows „enthalten“ oder „FEHLT“.

> [!IMPORTANT]
> Ein Paket für Windows-Arbeitsplätze braucht beide Komponenten. Meldet `make package` „FEHLT“, entsteht das Paket trotzdem, aber ohne Texterkennung unter Windows.

Das Skript bricht mit „Hilfe unvollständig“ ab, wenn das Handbuch (`kern/docs/05-plugin-bedienung.md`), `CHANGELOG.md` oder ein im Handbuch eingebundenes Bild fehlt (Q / `scripts/package_plugin.py`, `qgis_plugin/kommunal_pacht/core/hilfe.py`).

### Images bauen

| Image | Dockerfile | Ziel | Inhalt |
| --- | --- | --- | --- |
| API, Worker, Einrichtung | `server/Dockerfile` | `betrieb` (Vorgabe) | Python 3.12, Pakete aus der Lock-Datei mit Prüfsummen, Kern unter `/app/kern`, Tesseract mit Deutsch, Schriften für den PDF-Satz; Benutzer `pacht` (UID 10001) |
| API für Demo und CI | `server/Dockerfile` | `entwicklung` | zusätzlich Testwerkzeuge und Tests |
| Oberfläche | `client/Dockerfile` | – | Build mit Node 22, Auslieferung mit `nginx-unprivileged` (UID 101, Port 8080) |

Der Build-Kontext ist das Wurzelverzeichnis des Repositories mit Submodul. Mit Docker Compose baut `docker compose up -d --build` die Images auf dem Server. Für Kubernetes baut der Betrieb sie selbst und überträgt sie in die eigene Registry (Abschnitt 7.3). Schreibbar sind im Container nur `/tmp` und `/var/cache/pacht-karten` (W / `server/Dockerfile`, `client/Dockerfile`; Kapitel 8).

Nach einer Änderung an `server/pyproject.toml` oder `client/package.json` erzeugt `make web-lock` die Lock-Dateien neu. Dafür braucht der Rechner `uv`.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.12 Regelmäßige Aufgaben und Nachweise

### Regelmäßige Aufgaben

| Aufgabe | Häufigkeit | Modell | Wer | Nachweis |
| --- | --- | --- | --- | --- |
| Datenbanksicherung (`sichern.sh` bzw. `pg_dump`) | täglich, automatisiert | alle | Betrieb | Sicherungsprotokoll |
| prüfen, ob die letzte Datenbanksicherung gelaufen ist | täglich | alle | Betrieb | – |
| Wiederherstellung üben (`wiederherstellung-ueben.sh`) | vierteljährlich und nach jedem Update | Web | Betrieb | Vorlage A |
| Wiederherstellung der Plugin-Datenbank in eine Testdatenbank üben | monatlich | Plugin | Administration | Vorlage A |
| Startwarnungen in `docker compose logs api` prüfen | nach jedem Start und Update | Web | Betrieb | Vorlage B |
| `./geheimnisse.sh pruefen` | nach jedem Update | Web mit Compose | Betrieb | Vorlage B |
| TLS-Zertifikat der Datenbank erneuern | vor Ablauf der 825 Tage | Web mit Compose | Betrieb | – |
| Konten und Rollen mit der Personalliste abgleichen | jährlich | Web | Mandantenadministration | Vorlage C |
| ALKIS-Bestand aktualisieren und Fortführungen bearbeiten | je Lieferung des Katasteramts | alle | Administration bzw. Mandantenadministration, danach Fachbereich | Vorgang |
| Speicherplatz der Datenbank und der Dokumentablage prüfen | vierteljährlich | alle | Betrieb | – |
| auslaufende Verträge im Reiter *Aufgaben* prüfen | monatlich | Plugin | Fachbereich | – |
| Ersteller und Stammdaten pflegen, zum Beispiel ausgeschiedene Personen entfernen | bei Bedarf | alle | Fachadministration | – |
| Kopie der Geheimnisse (`geheim/`, `.env`) erneuern | nach jeder Änderung | Web mit Compose | Betrieb | – |

### Nach Änderungen prüfen

| Nach | Prüfen |
| --- | --- |
| einem NAS-Import | offene Fortführungen und Doppelverpachtungen (Abschnitt 7.8) |
| einem Excel-Import | Nacharbeitsliste abarbeiten |
| einem Plugin-Update | *Stammdaten → Texterkennung* auf den Arbeitsplätzen, Statuszeile im Navigator |
| einem Update der Web-Anwendung | Schritt 5 des Update-Ablaufs (Abschnitt 7.7), danach Wiederherstellungsübung |

### Vorlage A: Wiederherstellungsübung

| Feld | Eintrag |
| --- | --- |
| Datum, Uhrzeit | |
| durchgeführt von | |
| Version der Anwendung (`git rev-parse --short HEAD`) | |
| Datenbanksicherung (Ordner) | |
| Prüfsummen in Ordnung | ja / nein |
| je Kommune: Verträge, Pächter, Pachtflächen, Dokumente, Vorgänge (Ausgabe) | |
| dieselben Zahlen in der Anwendung (Stand der Datenbanksicherung) | stimmen / Abweichung: |
| Prüfkette der Vorgänge: Befunde | (erwartet 0) |
| Anmeldedienst: Anmeldebereiche, Konten | |
| Dauer der Übung | |
| Geheimnisse aus dem Tresor geholt und passend | ja / nein |
| Auffälligkeiten, Maßnahmen | |
| Unterschrift | |

### Vorlage B: Update

| Feld | Eintrag |
| --- | --- |
| Datum, durchgeführt von, freigegeben von | |
| alter Stand → neuer Stand (Commit bzw. Version) | |
| Datenbanksicherung vor dem Update (Ordner) | |
| eingespielte Migrationen (`docker compose logs einrichtung`) | |
| Migration mit `-- art: contract` enthalten | ja / nein |
| Prüfungen nach Schritt 5 | in Ordnung / Befund: |
| Wiederherstellungsübung danach (Datum) | |
| Auffälligkeiten | |

### Vorlage C: Überprüfung der Konten und Rollen

Die Mandantenadministration gleicht jährlich alle Konten des Anmeldebereichs mit der Personalliste ab. In Keycloak zeigt *Realm roles → Rolle → Users in role* die Konten einer Rolle. Die Rollen erklärt Kapitel 8.

| Konto | Person, Stelle | Rollen | noch benötigt | Änderung |
| --- | --- | --- | --- | --- |
| | | | ja / nein | |

Ergebnis: Datum, Mandantenadministration, Kenntnisnahme durch den Datenschutz.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 7.13 Fehlerbehebung

### Plugin-Arbeitsplatz

| Problem | Ursache | Lösung |
| --- | --- | --- |
| Menü und Werkzeugleiste „Pachtverwaltung“ fehlen | Plugin nicht aktiviert oder Verknüpfung im falschen QGIS-Profil | unter *Erweiterungen → Installiert* aktivieren; `make install-plugin` legt die Verknüpfung im Profil `default` an (`QGIS_PLUGIN_DIR`) |
| Änderungen nach Update oder `git pull` nicht sichtbar | QGIS hat die alte Fassung geladen | QGIS neu starten oder das Plugin neu laden |
| Statuszeile „Keine Verbindung“ | Datenbank nicht erreichbar oder Verbindungsdaten falsch | Container mit `make up` starten bzw. Server prüfen (`docker compose ps`, `pg_isready`); unter *Pachtverwaltung → System → Datenbankverbindung …* mit „Verbindung testen“ prüfen |
| Hinweis, die persönliche Anmeldung einzutragen | weder im QGIS-Profil noch in der Umgebung stehen Benutzer und Passwort | persönliche Anmeldung im Dialog eintragen (Abschnitt 7.2) |
| Port springt nach einem Update von 5432 auf 55432 | einmalige Umstellung eines alten Profils | im Dialog den richtigen Port eintragen und speichern; danach bleibt er erhalten |
| Layer nach Portwechsel ungültig | Datenquellen der Layer zeigen auf den alten Port | **GIS-Layer laden** erneut ausführen |
| Dokument lässt sich nicht öffnen | Ablageverzeichnis oder Netzlaufwerk bei Dateisystem-Ablage nicht erreichbar | Freigabe prüfen; sonst das Dokument über *Speichern unter …* exportieren |

### Datenbank des Plugins

| Problem | Ursache | Lösung |
| --- | --- | --- |
| Meldung „Datenbank-Update erforderlich“ | Das Plugin braucht eine Schemaergänzung; die Anmeldung darf das Schema nicht ändern. | Datenbank-Update als Eigentümer des Schemas (Abschnitt 7.7) |
| Fehler „permission denied“ oder „must be owner“ | Anmeldung gehört zu keiner Gruppenrolle, oder Rechte fehlen für neue Tabellen | Rolle zuweisen (Abschnitt 7.2); das Datenbank-Update erneuert die Rechte. Wiederherstellen und „Bestand ersetzen“ sind dem Eigentümer des Schemas vorbehalten. |
| `python -m pachtkern.schema` bricht sofort ab | `POSTGRES_USER` und `POSTGRES_PASSWORD` fehlen; es gibt keine Vorgabe | Variablen oder `POSTGRES_PASSWORD_FILE` setzen |
| Nach dem NAS-Import sind alle Verträge weg | Import mit `--fachdaten-loeschen` oder `--demo-vertraege` und Bestätigung | aus der letzten Datenbanksicherung wiederherstellen (Abschnitt 7.9); zum Aktualisieren des Katasters den Import ohne diese Optionen aufrufen |
| NAS-Import bricht ohne Änderung ab | Löschoption ohne Terminal und ohne `--ja` | bewusst bestätigen: im Terminal `LÖSCHEN` eingeben oder `--ja` angeben |
| Plugin arbeitet nur lesend und zeigt „Parallelbetrieb“ oder „nur lesen“ | Datenbank der Web-Anwendung; Schemastand passt nicht, `plugin.modus = nur_lesen` oder Anmeldung nur in `pacht_lesen` | Kapitel 1, Abschnitt 1.4; Migrationen mit `pachtserver.migration hochziehen` statt `pachtkern.schema` |

### Texterkennung und Vertragsscan

| Problem | Ursache | Lösung |
| --- | --- | --- |
| „Es wurde kein Text erkannt“ | reiner Scan ohne Textebene, und keine Texterkennung verfügbar | *Stammdaten → Texterkennung* prüfen; unter Linux `sudo apt install tesseract-ocr tesseract-ocr-deu`; unter Windows ein Paket mit Tesseract verteilen |
| „pypdfium2 nicht mitgeliefert“ | Paket ohne `make vendor-ocr` gebaut | optional: ohne pypdfium2 nutzt der Kern GDAL und `pdftotext`. Für das Paket `make vendor-ocr` ausführen. |
| `make vendor-ocr` meldet „Prüfsumme stimmt nicht“ | heruntergeladene Datei weicht ab | nicht weiterverwenden; Download und Netz prüfen |
| `make vendor-ocr` meldet, das Verzeichnis enthalte nicht `tesseract.exe` und `tessdata/deu.traineddata` | falsches Verzeichnis oder Installation ohne Deutsch | Tesseract mit Sprache „German“ installieren und das Installationsverzeichnis angeben |
| Angaben werden schlecht erkannt | schlechte Scanqualität | mit 300 dpi neu scannen; fehlende Angaben im Prüfdialog ergänzen |

### Handbuch und Paket bauen

| Problem | Ursache | Lösung |
| --- | --- | --- |
| `generate_manual.py` bricht mit „nicht (nur) der Demobestand“ ab | Bildschirmfotos entstehen nur aus dem Demobestand | `make handbuch` verwenden; es startet einen eigenen Demo-Container |
| `make package` bricht mit „Hilfe unvollständig“ ab | Anleitung, Changelog oder ein eingebundenes Bild fehlt | fehlende Datei ergänzen |
| `make package` meldet „FEHLT“ | mitgelieferte Komponenten nicht bereitgestellt | `make vendor-ocr` bzw. `make vendor-ocr TESSERACT_WIN=…` vor `make package` |

### Web-Anwendung: Start und Einrichtung

| Problem | Ursache | Lösung |
| --- | --- | --- |
| `docker compose` bricht mit „fehlt – .env anlegen (.env.beispiel)“ ab | `PACHT_DOMAIN` fehlt | `.env` aus `.env.beispiel` anlegen und `PACHT_DOMAIN` eintragen |
| `docker compose` bricht mit „fehlt – ./geheimnisse.sh anlegen“ ab | `PACHT_DATEI_GID` fehlt | `./geheimnisse.sh anlegen` |
| Demo bricht mit „fehlt – make web-up“ ab | `deploy/compose/.env` fehlt | `make web-up` statt `docker compose up` verwenden |
| ein Dienst startet nicht, Meldung „…_FILE: Datei nicht lesbar“ | Secret-Datei fehlt oder ist nicht lesbar | `./geheimnisse.sh pruefen`; Datei anlegen bzw. Rechte korrigieren |
| nginx startet nicht | Zertifikat in `zertifikate/` fehlt oder hat falsche Gruppe oder Rechte | `./geheimnisse.sh pruefen`; Zertifikat ablegen, `chgrp <PACHT_DATEI_GID>`, `chmod 640` |
| API und Worker starten nach einem Update nicht | eine Migration ist gescheitert | `docker compose logs einrichtung`; Rückweg in Abschnitt 7.7 |
| `migration status` zeigt „GEÄNDERT“, die Migration bricht ab | eine eingespielte Migrationsdatei wurde nachträglich geändert | den passenden Release-Stand auschecken; eingespielte Migrationen nie ändern (Kapitel 4, Abschnitt 4.9) |
| `verwaltung` oder `migration` bricht mit „Umgebungsvariable … fehlt“ bzw. „PACHT_ADMIN_USER und PACHT_ADMIN_PASSWORT … fehlen“ ab | Zugang des Eigentümers des Schemas oder der Steuerdatenbank fehlt | Befehl über `docker compose run --rm einrichtung …` aufrufen oder die Variablen setzen |
| „Kein Passwort für den Datenbank-Benutzer der Kommune …“ | `PACHT_MANDANTEN_SCHLUESSEL` fehlt an API, Worker oder Verwaltung | Schlüssel an allen drei setzen, in allen gleich |
| Verwaltungsoberfläche von Keycloak nicht erreichbar | Adresse des Browsers nicht in `nginx-verwaltung.conf` freigegeben | in `docker compose logs web` die Adresse ablesen, die nginx sieht; Netz eintragen und nginx neu laden (Kapitel 8) |
| `make web-pilot` verweigert die Kopie | Demo ohne eigene Zugangsdaten, aus dem Netz erreichbar, Quelle und Ziel gleich oder Quelle mit Web-Migrationen | Demo mit `make web-up` ohne `PACHT_DEMO_ADRESSE` starten; Quell-Container prüfen |

### Web-Anwendung: laufender Betrieb

| Problem | Ursache | Lösung |
| --- | --- | --- |
| `/api/bereit` antwortet mit 503 „Steuerdatenbank nicht erreichbar“ | Datenbank aus, Netz oder Zugang falsch | `docker compose ps`, `docker compose logs db api`; `PACHT_STEUER_DSN` prüfen |
| Anmeldeseite meldet „Kein Anmeldedienst konfiguriert (PACHT_OIDC_URL)“ | `PACHT_OIDC_URL` fehlt an der API | Variable setzen |
| Anfragen enden mit 503 „ausgelastet“ und `Retry-After` | keine freie Datenbankverbindung nach 10 Sekunden | Betriebskennzahl `pacht_db_pool_ausgelastet_total` prüfen; mehr API-Prozesse oder Ressourcen; lange Abfragen suchen |
| Hintergrundaufgaben bleiben in „wartend“ | Worker läuft nicht oder ist auf andere Kommunen beschränkt | `docker compose ps worker`, `docker compose logs worker`; `PACHT_WORKER_MANDANTEN` und `PACHT_WORKER_AUSSER` prüfen |
| Hintergrundaufgabe endet mit „Der Auftrag wurde unterbrochen“ | Worker wurde während der Hintergrundaufgabe beendet; der Herzschlag blieb 600 Sekunden aus (Kapitel 4, Abschnitt 4.7) | Hintergrundaufgabe neu starten |
| GeoPackage-Sicherung einspielen, ALKIS-Import oder „Ersetzen“ scheitert mit „Für Bestandsaufgaben ist kein Datenbankzugang eingerichtet“ | `PACHT_BESTAND_DB_USER` oder das Passwort fehlt am Worker | Variablen am Worker setzen |
| eigene SQL-Auswertungen antworten mit 503 | `PACHT_AUSWERTUNG_DB_USER` fehlt an der API | Variablen setzen und `app-benutzer-einrichten` ausführen |
| „Für den Ablagepfad … ist keine Zuordnung eingerichtet (PACHT_ABLAGE_ZUORDNUNG)“ | Dateisystem-Ablage ohne Zuordnung | Freigabe einhängen und Zuordnung an API und Worker setzen (Abschnitt 7.4) |
| GeoPackage-Sicherung im Web nicht möglich | Dokumente liegen im Dateisystem | GeoPackage-Sicherung im Plugin oder Ablage in der Datenbank |
| Uploads scheitern mit 413 | Datei größer als die Obergrenze oder als 512 MB bei nginx | Grenzen in Abschnitt 7.10; Variable anheben, höchstens bis 512 MB |
| Uploads scheitern, obwohl die Datei sauber ist; im Protokoll steht der Virenscanner | clamd nicht erreichbar oder `INSTREAM size limit exceeded` | clamd prüfen; `StreamMaxLength` anheben (Abschnitt 7.4) |
| Pächter-Pakete werden nicht versendet | `smtp` fehlt in `mandant.einstellungen` oder Kennwortvariable fehlt am Worker | Abschnitt 7.4, „Mailversand der Pächter-Pakete“ |
| Pakete für Tablets nur ohne Hintergrundkarte | Server erreicht `sgx.geodatenzentrum.de` nicht | ausgehendes HTTPS freigeben |
| Tablet bietet keine Installation und keinen Standort an | kein gültiges HTTPS-Zertifikat | gültiges Zertifikat einrichten |
| Daten des Außendienstes auf dem iPad verschwunden | Safari löscht Daten nicht installierter Websites nach längerer Nichtnutzung | Pakete nur in der installierten App nutzen |

### Kartendienste

| Meldung | Ursache | Lösung |
| --- | --- | --- |
| „… ist ein interner Server …“ | Der Name löst auf eine private Adresse auf. | Der Betrieb gibt den Server mit `PACHT_KARTEN_ERLAUBTE_SERVER` an API und Worker frei. |
| „Nur verschlüsselte Adressen (https://) sind erlaubt …“ | `http://` an einen nicht freigegebenen Server | HTTPS nutzen oder den Server freigeben |
| „Keine Ebene des Dienstes liefert in EPSG:25832 …“ | Der Dienst bietet nur andere Koordinatensysteme an. | anderen Dienst oder andere Ebene wählen |
| „Nicht gespeichert – Kartendienst … antwortet nicht (Zeitlimit … s)“ | Das Probebild kam nicht rechtzeitig. | Erreichbarkeit vom Server prüfen; `PACHT_KARTEN_ZEITLIMIT` (Vorgabe 10 s) oder `zeitlimit` des Dienstes anheben |
| Lageplan entsteht ohne Kartenebene, mit Hinweis | Der Dienst antwortete beim Druck nicht rechtzeitig. | später erneut versuchen; Erreichbarkeit prüfen |
| interner Dienst in der Karte am Tablet unsichtbar | Der Browser lädt die Bilder direkt; das Gerät ist nicht im Netz der Kommune. | Gerät im Netz der Kommune nutzen |
| WMTS-Dienst zeigt im Browser nichts | Der Dienst erlaubt kein CORS. | Anbieter fragen oder WMS nutzen |

Belege: W / `server/pachtserver/kartendienste.py`, `stammdaten.py`, `client/src/verwaltung/KartendiensteEinstellungen.tsx`.

### Häufige Fragen des Betriebs

| Frage | Antwort |
| --- | --- |
| Wie sichere ich die Daten des Plugins? | täglich per `pg_dump`, vor größeren Änderungen zusätzlich als GeoPackage (Abschnitt 7.9) |
| Kann ich das Plugin mit echten Katasterdaten nutzen? | Ja, über den NAS-Import (Abschnitt 7.10). Vorhandene Verträge bleiben erhalten; Löschoptionen fragen vorher nach. |
| Wie kommt das Plugin auf viele Arbeitsplätze? | als ZIP-Paket (`make package`), installiert über *Erweiterungen → Aus ZIP installieren* (Abschnitt 7.2) |
| Werden Vertragsscans an einen Dienst im Internet geschickt? | Nein. PDF-Verarbeitung und Texterkennung laufen am Arbeitsplatz bzw. am eigenen Server. |
| Kann das Plugin mit der Datenbank der Web-Anwendung arbeiten? | Vorgesehen ist es nicht. Das Plugin erkennt eine Web-Datenbank und ändert ihr Schema nicht (Abschnitt 7.4). |
| Wie viele Kommunen passen auf einen Server? | Die Dienste teilen sich alle Kommunen; Datenbanken und Dokumente wachsen je Kommune. Richtwerte stehen in Abschnitt 7.1. |
