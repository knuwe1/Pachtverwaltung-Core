# 1 Systemüberblick und Architektur

Dieses Kapitel erklärt, wozu die Kommunale Pachtverwaltung dient, aus welchen drei Repositories sie besteht und wie diese zusammenarbeiten.

## 1.1 Zweck

Die Kommunale Pachtverwaltung verwaltet die Pachtverträge einer Kommune zusammen mit den verpachteten Flächen: Landpacht, Kleingärten, Gestattungen und Ökokonto-Flächen. Die Flächen liegen als Geometrien in einer PostgreSQL/PostGIS-Datenbank im Koordinatensystem EPSG:25832 und beziehen sich auf den amtlichen Katasterbestand ALKIS.

Drei Grundsätze gelten im ganzen System:

- **Kataster und Fachdaten sind getrennt.** Der ALKIS-Bestand liegt im Schema `public`, die Pachtdaten liegen im Schema `pacht`. Zwischen beiden gibt es keine Fremdschlüssel, damit ein Kataster-Update nie blockiert wird.
- **Jedes Pachtlos hat eine eigene Geometrie.** Die Datenbank verschneidet sie mit den Flurstücken und berechnet Fläche, Pachtzins und Flurstücksbezüge.
- **Die Fachregeln stehen in der Datenbank.** Trigger rechnen immer gleich, egal woher eine Änderung kommt.

Das System gibt es in zwei Ausprägungen mit derselben Fachlogik:

| Ausprägung | Arbeitsplatz | Merkmale |
| --- | --- | --- |
| **QGIS-Plugin** | Rechner mit QGIS Desktop | Bedienung in QGIS, direkte Verbindung zur Datenbank, alle Verarbeitung lokal am Arbeitsplatz |
| **Web-Anwendung** | Browser im Büro, Tablet im Außendienst | keine Installation, Anmeldung über den Anmeldedienst der Kommune, mehrere Kommunen je Server, Außendienst auch ohne Netz |

Die Web-Anwendung löst das Plugin schrittweise ab. Sie hebt Grenzen auf, die QGIS setzt: Installation an jedem Arbeitsplatz, Datenbank-Passwort im QGIS-Profil, keine fachlichen Rollen, kein Schutz bei gleichzeitigem Bearbeiten.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 1.2 Die drei Repositories

| Repository | Inhalt | Aufgabe | Version | Beleg |
| --- | --- | --- | --- | --- |
| **Pachtverwaltung-Core** | Python-Paket `pachtkern` | Fachdienste ohne QGIS, Basisschema der Datenbank, Schema-Aktualisierung | 1.2.1 | C / `pachtkern/__init__.py` |
| **Pachtverwaltung-Web** | Server `pachtserver`, Client, Bereitstellung | Web-Anwendung: API, Hintergrunddienst, Oberfläche, Mandanten, Anmeldung und Rechte | 1.3.1 | W / `server/pachtserver/__init__.py` |
| **Pachtverwaltung-QGIS** | Plugin `kommunal_pacht` | Oberfläche in QGIS, Kartenwerkzeuge und alles, was QGIS oder Qt braucht | 1.2.1 | Q / `qgis_plugin/kommunal_pacht/metadata.txt` |

Der Kern ist eine Bibliothek, kein Dienst. Web-Anwendung und Plugin binden ihn als Git-Submodul `kern/` ein:

| Nutzer | Wie der Kern zur Laufzeit ankommt | Beleg |
| --- | --- | --- |
| Server-Image der Web-Anwendung | `PYTHONPATH` enthält `/app/kern` | W / `server/Dockerfile` |
| Plugin als ZIP | Kopie unter `kommunal_pacht/_kern/` | Q / `scripts/package_plugin.py` |
| Plugin in der Entwicklung | Verzeichnis `kern/` des Repositories | Q / `qgis_plugin/kommunal_pacht/__init__.py` |

Für die Aufgabenteilung gelten vier Regeln:

1. **Im Kern gibt es kein QGIS und kein Qt.** Ein Test prüft das (C / `tests/test_kern.py`).
2. **Was QGIS braucht, liegt im Plugin:** Layer, Layout von Lageplan und Kartenkopie, Statistik-Layer, PDF und ODT des Vertragstexts, räumliche Abfrage, Teilflächen-Geometrie, Verbindung aus dem QGIS-Profil. Die Web-Anwendung hat dafür eigene Module.
3. **Das Schema des Kerns wird nur erweitert.** Die Schemas `pacht` und `public` gehören dem Kern. Die Web-Anwendung darf dort nur ergänzen (W / `server/pachtserver/migration.py`, Funktion `pruefe_erweiternd`). Ihre eigenen Schemas `pacht_job`, `pacht_protokoll` und `pacht_migration` verwaltet sie selbst.
4. **Die Repositories enthalten keine echten Daten**, nur den Demobestand „Musterstadt“.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 1.3 Komponenten

Das Diagramm zeigt links das Plugin mit seiner Datenbank und rechts die Web-Anwendung im Betrieb.

```mermaid
flowchart TB
    subgraph Arbeitsplatz["Arbeitsplatz mit QGIS"]
        QP["QGIS-Plugin<br/>mit pachtkern"]
    end
    PDB[("Datenbank des Plugins<br/>Schemas pacht, public")]

    subgraph Nutzer["Browser und Tablet"]
        BR["Web-Client"]
    end
    subgraph WebBetrieb["Web-Anwendung"]
        NG["web (nginx)"]
        API["api<br/>pachtserver mit pachtkern"]
        WK["worker"]
        ER["einrichtung"]
        KC["keycloak"]
        ST[("Steuerdatenbank")]
        M1[("Datenbank Kommune A")]
        M2[("Datenbank Kommune B")]
    end
    EXT["optional: Virenscanner,<br/>Mailserver, Kartendienste"]

    QP -- SQL --> PDB
    BR -- HTTPS --> NG
    NG --> API
    NG --> KC
    API --> ST
    API --> M1 & M2
    WK --> M1 & M2
    ER --> ST
    ER --> M1 & M2
    API -. prüft Anmeldung .-> KC
    API & WK -.-> EXT
    classDef qgis stroke:#2f7d3f,stroke-width:2px
    classDef web stroke:#0f766e,stroke-width:2px
    class QP qgis
    class BR,NG,API,WK,ER,KC web
```

| Komponente | Aufgabe | Beleg |
| --- | --- | --- |
| QGIS-Plugin | Oberfläche und Kartenwerkzeuge in QGIS; ruft die Fachdienste des Kerns auf und spricht direkt mit seiner Datenbank | Q / `qgis_plugin/kommunal_pacht/` |
| Web-Client | Oberfläche im Browser, auf Tablets als installierbare App | W / `client/` |
| `web` | nginx: liefert den Client aus, leitet `/api/` an die API und `/auth/` an Keycloak weiter | W / `client/nginx-orte.conf` |
| `api` | prüft Anmeldung und Rechte, wählt die Datenbank der Kommune, führt jede Anfrage als eine Transaktion aus | W / `server/pachtserver/main.py`, `transaktion.py` |
| `worker` | führt Hintergrundaufgaben aus; gleiches Image wie die API | W / `server/pachtserver/worker.py` |
| `einrichtung` | legt Steuerdatenbank und technische Benutzer an und spielt Migrationen ein; läuft einmal je Start | W / `deploy/betrieb/docker-compose.yml` |
| `keycloak` | Anmeldedienst (OpenID Connect) mit einem Anmeldebereich je Kommune | W / `deploy/betrieb/docker-compose.yml` |
| Steuerdatenbank | Verzeichnis der Kommunen mit Verbindung und Einstellungen; enthält keine Passwörter | W / `server/pachtserver/mandanten.py` |
| Datenbank je Kommune | Fachdaten, ALKIS, Trigger, Vorgänge einer Kommune | W / `server/pachtserver/mandanten.py` |
| Virenscanner, Mailserver, Kartendienste | optionale Dienste außerhalb des Systems | W / `server/pachtserver/dateipruefung.py`, `paechter_paket.py`, `kartendienste.py` |

Zwischen den drei Repositories gibt es zur Laufzeit keine Netzwerkschnittstelle. Plugin und Web-Anwendung arbeiten mit getrennten Datenbanken.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 1.4 Zusammenspiel

Plugin und Web-Anwendung berühren sich an vier Stellen: beim Schema, bei der einmaligen Übernahme eines Bestands, beim Schutz einer Web-Datenbank vor dem Plugin und bei gemeinsamen Dateien und Einstellungen.

### Schema

Der Kern liefert das Datenbankschema in zwei Formen:

- **Init-Skripte** in `pachtkern/schema/init/`, nummeriert, für den Erstaufbau.
- **Laufzeit-DDL** der Fachdienste. Zu jeder gehört eine Versionsmarke `schema.<name>` in der Tabelle `pacht.einstellung`. Die Marke ist eine Prüfsumme der DDL. Stimmt sie, ist das Schema dieses Fachdienstes aktuell.

| | Plugin | Web-Anwendung |
| --- | --- | --- |
| Erstaufbau | Init-Skripte des Kerns | Migration `0001_ausgangsstand` spielt das Basisschema des Kerns ein |
| Änderung | Als Eigentümer des Schemas spielt das Plugin die Laufzeit-DDL beim Verbinden ein. Sonst führt die Administration `python -m pachtkern.schema` aus. | nummerierte Migrationen: `python -m pachtserver.migration hochziehen` |
| Wenn das Schema nicht passt | Meldung „Datenbank-Update erforderlich“ | Die Migration bricht ab, wenn eine eingespielte Datei nachträglich geändert wurde oder das Kern-Schema nicht nur erweitert wird. |
| Beleg | C / `pachtkern/schema/aktualisieren.py`, `pachtkern/db.py` | W / `server/pachtserver/migration.py` |

```mermaid
sequenceDiagram
    participant P as Plugin
    participant PD as Datenbank des Plugins
    participant A as Administration

    P->>PD: beim Verbinden Versionsmarken prüfen
    alt Marken stimmen
        PD-->>P: nichts zu tun
    else Marken weichen ab und Anmeldung ist Eigentümer des Schemas
        P->>PD: Laufzeit-DDL einspielen
    else Marken weichen ab und Anmeldung hat keine Schemarechte
        PD-->>P: „Datenbank-Update erforderlich“
        A->>PD: python -m pachtkern.schema
    end
```

### Übernahme eines Bestands vom Plugin ins Web

Wechselt eine Kommune vom Plugin ins Web, übernimmt der Betrieb den Bestand einmalig. Die Datenbank des Plugins wird dabei nur gelesen. Ab dem Übernahmestichtag wird nur noch im Web gearbeitet.

```mermaid
sequenceDiagram
    participant PD as Datenbank des Plugins
    participant B as Betrieb
    participant WD as neue Datenbank der Kommune
    participant V as pachtserver

    B->>PD: pg_dump
    B->>WD: Datenbank anlegen und Dump einspielen
    B->>WD: Anzahlen vergleichen, Prüfkette der Vorgänge prüfen
    B->>V: Kommune als Mandant anlegen
    V->>WD: Migrationen einspielen
```

Die Befehle stehen in Kapitel 7 „Betrieb“.

### Schutz einer Web-Datenbank vor dem Plugin

Verbindet sich das Plugin mit einer Datenbank der Web-Anwendung, erkennt es sie an der Tabelle `pacht_migration.angewendet` und ändert ihr Schema nicht, auch nicht als Eigentümer des Schemas.

| Lage | Verhalten des Plugins |
| --- | --- |
| Schema-Stand passt zur Plugin-Version | normale Arbeit; die Statuszeile zeigt „Parallelbetrieb“ |
| Schema-Stand passt nicht | nur lesen |
| Einstellung `plugin.modus` hat den Wert `nur_lesen` | nur lesen |
| Anmeldung hat nur die Datenbankrolle `pacht_lesen` | nur lesen |

Im Zustand „nur lesen“ sind die Datenbanksitzungen des Plugins schreibgeschützt, und der Layer der Pachtflächen lässt sich nicht bearbeiten (Q / `qgis_plugin/kommunal_pacht/core/parallelbetrieb.py`).

### Gemeinsame Dateien und Einstellungen

| Was | Regel | Beleg |
| --- | --- | --- |
| GeoPackage-Sicherung | Plugin und Web-Anwendung lesen und schreiben dasselbe Format. Eine GeoPackage-Sicherung aus dem einen lässt sich im anderen einspielen. | C / `pachtkern/geopackage_transfer.py` |
| Vorgaben für den Excel-Import | Die Schlüssel `import.alkis_praefix`, `import.vertrags_praefix`, `import.paechter_praefix` und `import.ort` in `pacht.einstellung` gelten in beiden Anwendungen. | W / `server/pachtserver/excel_import.py` |
| Referenzbilder für Lageplan und Vertragstext | Sie entstehen mit QGIS im Plugin-Repository und werden in das Web-Repository geschrieben (Variable `PACHT_WEB_REPO`). | Q / `scripts/lageplan_referenz.py`, `scripts/vertragstext_referenz.py` |
| Referenz der räumlichen Abfrage | `tests/referenz/raeumliche_abfrage.json` im Plugin ist eine Kopie von `server/tests/referenz/raeumliche_abfrage.json` der Web-Anwendung. Nach einer gewollten Änderung in der Web-Anwendung zieht man die Kopie von Hand nach. Das Plugin rechnet dieselben Fälle und muss dieselben Treffer liefern. | Q / `tests/test_raeumliche_abfrage_referenz.py`; W / `server/tests/test_raeumliche_abfrage.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 1.5 Leitlinien

| Leitlinie | Bedeutung | Gilt für |
| --- | --- | --- |
| Geometrie und Berechnungen in PostGIS | Trigger berechnen Fläche, Pachtzins und Flurstücksbezüge. Die Anwendungen rechnen nicht selbst. | alle |
| Kataster getrennt von Fachdaten | Das Schema `public` ändert nur der ALKIS-Import. Bezüge auf Flurstücke werden mit einem Abbild des Flurstücks historisiert. | alle |
| Schema nur erweitern | Tabellen, Spalten, Trigger und Datenbanksichten kommen hinzu. Nichts wird umbenannt oder entfernt. | Kern, Web |
| Keine echten Daten im Repository | Tests und Beispiele nutzen nur den Demobestand „Musterstadt“. | alle |
| Eine Datenbank je Kommune | Die Daten der Kommunen sind getrennt. Die Steuerdatenbank verzeichnet sie. So bleibt das Schema `pacht` unverändert, das Plugin kann parallel weiterarbeiten, und Datenbanksicherung, Löschung und Übergabe gehen je Kommune. Verworfen wurden eine Mandantenspalte mit Row Level Security und ein Schema je Mandant. | Web |
| Schemaänderungen nur über Migrationen | Die Web-Anwendung ändert das Schema beim Update des Servers, nie im laufenden Programm. | Web |
| Eine Anfrage ist eine Transaktion | Bearbeiter, Quelle und Begründung gelten nur für diese Transaktion. | Web |
| Fachsprache statt GIS-Begriffen | Die Oberfläche spricht von Ansichten (gespeicherten Filtervorlagen), Pachtflächen und Flurstücken, nicht von Layern. Jede Funktion geht auch ohne Karte. Liste, Detail und Karte sind gekoppelt. Expertenfunktionen stehen unter „Erweitert“. | Web |
| Lose gekoppelte Oberfläche | Die Panels der Oberfläche kennen einander nicht. Sie tauschen sich über Signale aus. | Plugin |
| Alles lokal | Texterkennung, PDF-Verarbeitung und Lageplan laufen am Arbeitsplatz, ohne Cloud-Dienste. | Plugin |

Vor dem Bau der Web-Anwendung wurden drei andere Wege geprüft und verworfen:

| Weg | Vorteil | Grund der Ablehnung |
| --- | --- | --- |
| Plugin weiterführen und auf QGIS 4 portieren | geringster Aufwand | Alle Grenzen von QGIS bleiben, Installation an jedem Arbeitsplatz. |
| QGIS Server mit Web-Kartenclient | Kartenteil schnell verfügbar | QGIS bleibt im Betrieb, die Fachdialoge müssen trotzdem neu entstehen. |
| Fachverfahren vom Markt | keine Eigenentwicklung | Funktionsumfang, Datenübernahme und Prüfspur sind offen. |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Entscheidungsprotokoll mit Datum und Entscheidern je Architekturentscheidung.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 1.6 Versionen und Branches

Jedes Repository zählt seine Version selbst, nach Semantic Versioning (`MAJOR.MINOR.PATCH`).

| Repository | Version | Wo sie steht | Tags |
| --- | --- | --- | --- |
| Core | 1.2.1 | `pachtkern/__init__.py`, `pyproject.toml` | ab `v1.2.1` |
| Web | 1.3.1 | `server/pachtserver/__init__.py` | ab `v1.3.1` |
| QGIS | 1.2.1 | `qgis_plugin/kommunal_pacht/metadata.txt` | ab `v1.2.1` |

**Öffentliche Repositories und Archiv.** Seit dem 07.12.2026 sind die drei Repositories öffentlich. Sie beginnen mit einem bereinigten Stand (Core 1.2.1, Web 1.3.1, QGIS 1.2.1); die Entwicklung davor liegt in nicht öffentlichen Archiv-Repositories. Nummern von Issues und Pull Requests aus dieser Zeit, etwa „#451“, „Core #11“ oder „Q #463“ in Doku, Changelogs und Kommentaren, beziehen sich auf das Archiv, nicht auf die Issues der öffentlichen Repositories. Ältere Versionen und Tags gibt es nur im Archiv.

Alle drei Repositories haben dieselben Branches:

| Branch | Zweck |
| --- | --- |
| `dev` | Entwicklung; Ziel aller Pull Requests |
| `test` | Fachbereichstest |
| `main` | abgenommener Stand; nur dieser geht in den Betrieb |

Ein Release ist ein Tag `vX.Y.Z` auf `main`.

**Den Kern anheben.** Web-Anwendung und Plugin legen den Stand des Kerns im eigenen Repository fest:

```bash
git -C kern fetch --tags
git -C kern checkout vX.Y.Z
git add kern && git commit
```

Ein Stand der Web-Anwendung oder des Plugins passt immer zu genau einem Stand des Kerns, nämlich dem eingebundenen. Welcher das ist, zeigt `git submodule status`:

| Repository | Branch `main` | Branch `dev` |
| --- | --- | --- |
| Web | Kern `v1.2.1` | Kern `v1.2.1`, bis ein neuerer Stand des Kerns eingebunden wird |
| QGIS | Kern `v1.2.1` | Kern `v1.2.1`, bis ein neuerer Stand des Kerns eingebunden wird |

**Unterstützte Umgebungen**

| Thema | Angabe | Beleg |
| --- | --- | --- |
| QGIS | ab 3.28 | Q / `qgis_plugin/kommunal_pacht/metadata.txt` |
| Python (Kern) | ab 3.10 | C / `pyproject.toml` |
| Datenbank | Image `postgis/postgis:16-3.4` (PostgreSQL 16, PostGIS 3.4) | W / `deploy/betrieb/docker-compose.yml`; Q / `docker-compose.yml` |
