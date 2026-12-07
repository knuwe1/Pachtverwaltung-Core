# 6 QGIS-Plugin: Technik

Das QGIS-Plugin `kommunal_pacht` ist die Oberfläche der Kommunalen Pachtverwaltung in QGIS Desktop. Es liegt im Repository Pachtverwaltung-QGIS und nutzt den Kern `pachtkern` als Bibliothek.

Dieses Kapitel beschreibt den Aufbau des Plugins, seinen Start, den Baukasten der Oberfläche, die Karte, die Verbindung, die Dialoge, die eingebaute Hilfe, die Icons, den Paketbau und das Entwickeln mit Tests. Die Bedienung steht in Kapitel 5, das Datenmodell in Kapitel 2, der Betrieb in Kapitel 7, die Sicherheit in Kapitel 8.

Alle Belege in diesem Kapitel beziehen sich auf das Repository Pachtverwaltung-QGIS (Kürzel Q). Pfade ohne Kürzel sind Pfade in diesem Repository. Pfade, die mit `core/` oder `ui/` beginnen, liegen in `qgis_plugin/kommunal_pacht/`.

## 6.1 Aufbau

### Verzeichnisse des Repositories

| Pfad | Inhalt |
| --- | --- |
| `qgis_plugin/kommunal_pacht/` | das Plugin |
| `kern/` | Git-Submodul Pachtverwaltung-Core mit dem Paket `pachtkern` (Kapitel 2) |
| `scripts/` | Paketbau, Bereitstellen der mitgelieferten Komponenten, Referenzbilder für die Web-Anwendung, Vergleich der GML-Umwandlung |
| `tests/` | Tests, Testkopie der Datenbank, Testdaten |
| `scripts/generate_manual.py` | erzeugt die Bildschirmfotos des Handbuchs |
| `scripts/iconsets/generate_iconsets.py` | erzeugt die Icons |
| `db/queries/simulate_alkis_fortfuehrung.sql` | simuliert eine Katasterfortführung für Tests von Hand (`make simulate-fortfuehrung`) |
| `.github/ISSUE_TEMPLATE/` | Vorlagen für Anforderung, Verbesserung und Fehler |
| `.github/workflows/plugin.yml` | CI des Plugins (Kapitel 7) |
| `Makefile` | Ziele für Entwicklung, Tests, Paket und Betrieb |
| `dist/` | erzeugte Plugin-Pakete; nicht versioniert |

`.gitignore` schließt aus: Katasterdateien (`*.xml`, `*.nas`, `*.gml`, `*.gfs`), Geodaten und Archive (`*.gpkg`, `*.shp`, `*.zip`), QGIS-Projekte (`*.qgs`, `*.qgz`), `.env`, `dist/`, die mitgelieferten Komponenten unter `vendor/python/` und `vendor/tesseract/` sowie die erzeugten Icon-Entwürfe.

### Verzeichnisse des Plugins

| Pfad in `qgis_plugin/kommunal_pacht/` | Inhalt |
| --- | --- |
| `metadata.txt` | Name, Version, QGIS-Mindestversion 3.28, Kategorie `Database` |
| `__init__.py` | bindet den Kern ein und liefert `classFactory` |
| `plugin.py` | Klasse `KommunalPachtPlugin`, die QGIS lädt |
| `icon.svg`, `icons/` | Plugin-Icon und 55 eigene Icons |
| `core/` | Teile der Fachdienste, die QGIS oder Qt brauchen, und plugin-eigene Logik ohne Oberfläche |
| `ui/controller.py` | `PachtUiController`: Dienste, Funktionen, Werkzeugleiste, Menü, Docks, Dialogaufrufe |
| `ui/docks.py` | `NavigatorDock` und `DetailDock` mit ihren Reitern (in der Oberfläche des Plugins Tabs) |
| `ui/framework/` | Baukasten der Oberfläche (Abschnitt 6.3) |
| `ui/panels/` | die Reiter der beiden Docks |
| `ui/*.py` | Dialoge, Fenster, Kartenwerkzeuge, Stammdaten-Seiten (Abschnitt 6.6) |
| `vendor/` | mitgelieferte Komponenten für die Texterkennung; nicht versioniert (Abschnitt 6.9) |

### Schichten

```mermaid
flowchart TB
    subgraph Plugin["Plugin kommunal_pacht"]
        UI["ui/<br/>Controller, Docks, Panels, Dialoge, Kartenwerkzeuge"]
        PC["core/<br/>Layer, Lageplan, Kartenkopie, Verbindung, Hilfe"]
    end
    KERN["Kern pachtkern<br/>Fachdienste ohne QGIS"]
    DB[("Datenbank<br/>Schemas pacht und public,<br/>Trigger, Funktionen, Datenbanksichten")]
    QGIS["QGIS<br/>Kartenfenster, Layer, Layout"]

    UI --> PC
    UI --> KERN
    PC --> KERN
    KERN -- SQL --> DB
    PC -- "Layer (PostGIS-Datenquelle)" --> QGIS
    QGIS -- SQL --> DB
```

| Schicht | Ort | Aufgabe |
| --- | --- | --- |
| Oberfläche | `ui/` | Bedienung, Nutzerführung, Kartenwerkzeuge |
| Plugin-Logik | `core/` | alles, was QGIS oder Qt braucht: Layer, Layout von Lageplan und Kartenkopie, Satz des Vertragstexts, Geometrie mit `QgsGeometry`, Verbindung aus dem QGIS-Profil |
| Kern | `kern/pachtkern/` | Fachdienste ohne QGIS: Datenzugriff, Dokumente, Importe, GeoPackage-Sicherung, Aufgaben, Statistik, Vorgänge (Kapitel 2.4) |
| Datenbank | PostgreSQL mit PostGIS | Speicherung und Fachregeln in Triggern, Funktionen und Datenbanksichten (Kapitel 2.1 und 2.2) |

Die Oberfläche ruft die Fachdienste des Kerns direkt auf. Den Weg über `core/` nimmt sie nur dort, wo QGIS beteiligt ist.

**Beispiel „Pachtfläche anlegen“.** Der Assistent `ui/teilflaeche_wizard.py` ruft `PachtRepository.create_pacht_flaechen_from_alkis()` des Kerns auf. Der Kern ruft je Pachtlos die Datenbankfunktion `pacht.fn_create_pacht_flaeche_from_alkis()` auf. Die Trigger der Datenbank berechnen Fläche, Pachtzins und Flurstücksbezüge (Kapitel 2.2). Danach sendet der Controller das Signal `data_changed`, und die Panels laden neu.

### Module in `core/`

| Modul | Aufgabe | Bezug zum Kern |
| --- | --- | --- |
| `db.py` | `DbConfig` mit den Verbindungsdaten aus dem QGIS-Profil; `DatabaseManager` mit `build_qgis_uri()` für PostGIS-Layer | Hülle um `pachtkern.db` |
| `layer_manager.py` | `PachtLayerManager`: Layer laden, gestalten, filtern, zoomen, Zeichenansicht | – |
| `lageplan.py` | `LageplanGenerator`: Lageplan als QGIS-Layout, Export als SVG, Ablage als Dokument; Logo | nutzt `pachtkern.lageplan_blatt` und `pachtkern.lageplan_daten` |
| `kartenkopie.py` | `KartenkopieGenerator`: Umrisse mit `QgsGeometry`, Layout und Export | Hülle um `pachtkern.kartenkopie` |
| `kartenfilter.py` | `gebiete_wkt()`: Gebiete aus `QgsGeometry` für räumliche Filterregeln | Hülle um `pachtkern.kartenfilter` |
| `statistik_karte.py` | `StatistikKarteService`: Statistik-Themen als QGIS-Layer und als GeoPackage | Hülle um `pachtkern.statistik_karte` |
| `vertragstext_satz.py` | `pdf()` und `odt()`: Vertragstext mit dem Textsatz von Qt | Hülle um `pachtkern.vertragstext_satz` |
| `raeumliche_abfrage.py` | Pachtlose in oder nahe Objekten eines QGIS-Layers finden; Export als CSV und XLSX | – |
| `teilflaeche_geometrie.py` | Flurstück mit Linien teilen, Fläche ausschneiden, Teile wählen; rechnet mit `QgsGeometry` | Grenzwerte aus `pachtkern.teilflaeche_teilen` |
| `datei_oeffnen.py` | Dokument als Kopie mit dem Standardprogramm öffnen (Kapitel 8) | nutzt `pachtkern.dokumente` |
| `parallelbetrieb.py` | Betriebsart beim Verbinden ermitteln (Abschnitt 6.2) | – |
| `hilfe.py` | Abschnitte des Handbuchs finden (Abschnitt 6.7) | – |

`parallelbetrieb.py` und `hilfe.py` brauchen weder QGIS noch Qt. Sie liegen im Plugin, weil nur das Plugin sie verwendet.

**Dünne Hüllen.** Die Module `db.py`, `kartenfilter.py`, `kartenkopie.py`, `statistik_karte.py` und `vertragstext_satz.py` übernehmen alle Namen des gleichnamigen Kern-Moduls und ergänzen den QGIS-Teil. Der Plugin-Code importiert deshalb nur das Plugin-Modul und erhält beides. Die übrigen Fachdienste importiert der Plugin-Code direkt aus `pachtkern`, zum Beispiel `from pachtkern.repository import PachtRepository`.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.2 Start

### Laden des Plugins

| Schritt | Was geschieht | Beleg |
| --- | --- | --- |
| 1 | Beim Import des Pakets macht `_kern_einbinden()` den Kern auffindbar. Es sucht `pachtkern` zuerst in `kommunal_pacht/_kern/` (Plugin-Paket), dann in `kern/` des Repositories (Entwicklung). | `__init__.py` |
| 2 | Dieselbe Funktion setzt `pachtkern.pdf_lesen.VENDOR_DIR` auf `kommunal_pacht/vendor/`. | `__init__.py` |
| 3 | QGIS ruft `classFactory(iface)` auf und erhält ein Objekt `KommunalPachtPlugin`. | `__init__.py`, `plugin.py` |
| 4 | `initGui()` erzeugt den `PachtUiController` und ruft `init_gui()` auf. | `plugin.py` |
| 5 | `unload()` ruft `PachtUiController.unload()` auf. Der Controller schließt Hilfefenster, Statistik und räumliche Abfrage und entfernt Docks, Werkzeugleiste, Menü und Funktionen. | `plugin.py`, `ui/controller.py` |

### Aufbau durch den Controller

Der Konstruktor von `PachtUiController` erzeugt die Dienste und den `AppContext`:

| Reihenfolge | Objekt | Klasse |
| --- | --- | --- |
| 1 | Datenbank | `DatabaseManager` (`core/db.py`) |
| 2 | Repository | `PachtRepository` (Kern) |
| 3 | Layer | `PachtLayerManager` (`core/layer_manager.py`) |
| 4 | gemeinsamer Zustand | `AppContext` mit Datenbank, Repository und Layer-Manager |
| 5 | Fachdienste | je ein Objekt am `AppContext` (Tabelle in Abschnitt 6.3) |
| 6 | Funktionen | `ActionRegistry` |

`init_gui()` baut danach die Oberfläche auf:

| Schritt | Methode | Ergebnis |
| --- | --- | --- |
| 1 | `_create_actions()` | 52 Funktionen in der `ActionRegistry` |
| 2 | `_create_toolbar()` | Werkzeugleiste „Pachtverwaltung“ (Objektname `KommunalPachtToolbar`) |
| 3 | `_create_menu()` | Menü „Pachtverwaltung“ (Objektname `KommunalPachtMenu`) vor dem Menü „Hilfe“ |
| 4 | Signale verbinden | `data_changed` löst `refresh_all()` aus; `vertrag_selected` und `flaeche_selected` aktualisieren die Funktionen; `flurstueck_aufteilen_requested` öffnet den Assistenten „Flurstück aufteilen“ |
| 5 | `neuigkeiten_hinweis()` | Hinweis „Was ist neu“, einmal je Version (Abschnitt 6.7) |

Die Docks entstehen erst beim ersten Bedarf in `_ensure_docks()`, zum Beispiel beim Einblenden des Navigators. Die Methode registriert die Standard-Panels, legt den `NavigatorDock` rechts und den `DetailDock` unten an und stellt den gespeicherten Karten- oder Datenmodus wieder her.

**Werkzeugleiste.** Sie enthält in dieser Folge: `toggle_navigator`, `toggle_detail`, `data_mode`, Trenner, `picker`, `pick_selection`, `auswahl_aufheben`, `zoom_vertrag`, Trenner, `load_layers`, den Knopf für den Kartenfilter, `refresh`. Der Knopf für den Kartenfilter baut sein Menü bei jedem Öffnen aus den gespeicherten Filtervorlagen neu auf (`ui/alkis_filter_service.py`).

**Menü.** Die Gliederung steht in der Konstante `MENUE` des Controllers. `menue_aufbauen()` erzeugt daraus das Menü mit Untermenüs.

| Eintrag | Funktionen |
| --- | --- |
| oberste Ebene | `toggle_navigator`, `toggle_detail`, `data_mode`, `statistik` |
| Verträge | `new_vertrag`, `edit_vertrag`, `vertrag_kopieren`, `merge_vertraege`, `vertrag_loeschen`, `vorgang`, `new_paechter`, `vertragstext`, `lageplan`, `vertragsscan`, `dokument_neu` |
| Pachtflächen | `add_flaeche`, `edit_flaeche`, `flaeche_verschmelzen`, `flaeche_beenden`, `flaeche_reaktivieren`, `flaeche_loeschen`, `gliederung`, `flurstueck_aufteilen` |
| Karte | `picker`, `pick_selection`, `auswahl_aufheben`, `zoom_vertrag`, `zoom_flaeche`, `raeumliche_abfrage`, `kartenkopie`, `load_layers` |
| Aufgaben | `aufgabe_neu`, `aufgabe_kriterien`, `aufgabe_pachtlose` |
| Kataster (ALKIS) | `fortfuehrung`, `alkis_rules` |
| Daten | `excel_import`, `ordner_import`, `dokument_pruefung`, `paechter_doubletten`, `paechter_paket`, `gpkg_transfer` |
| System | `stammdaten`, `db_setup`, `refresh`, `reset_layout`, `gliederung_reparatur`, `vorgang_journal` |
| Hilfe | `hilfe_handbuch`, `hilfe_neu`, `info` |

Vier Funktionen haben ein Tastenkürzel: `data_mode` (Strg+Umschalt+D), `picker` (Strg+Umschalt+P), `auswahl_aufheben` (Strg+Umschalt+X) und `focus_search` (Strg+Umschalt+F).

### Verbinden

`refresh_all()` läuft beim Einblenden des Navigators, nach dem Laden der Layer, nach dem Speichern der Verbindung, bei der Funktion „Aktualisieren“ und bei jedem Signal `data_changed`. Die Methode prüft die Verbindung und bringt Datenbank und Oberfläche auf Stand.

```mermaid
flowchart TB
    A["Verbindung prüfen<br/>db.test_connection()"] -->|keine Verbindung| X["Statuszeile: Keine Verbindung"]
    A -->|verbunden| B["Betriebsart ermitteln<br/>parallelbetrieb.pruefen()"]
    B --> C["Konto prüfen<br/>_konto_pruefen()"]
    C --> D{"Web-Datenbank?"}
    D -->|nein| E["ensure_schema() der Fachdienste,<br/>danach Vorgänge versiegeln"]
    D -->|ja, schreibbar| F["nur Vorgänge versiegeln"]
    D -->|ja, nur lesen| G["keine Änderung"]
    E --> H["Stichtagswerte sichern,<br/>Pachtzins-Einstellung lesen,<br/>fällige Aufgaben melden"]
    F --> H
    G --> H
    H --> I["Statuszeile setzen,<br/>Panels neu laden"]
    X --> I
```

| Schritt | Was geschieht | Beleg in `ui/controller.py` |
| --- | --- | --- |
| Layer der Pachtflächen | Der Controller beobachtet das Speichern im Layer der Pachtflächen und setzt dessen Filter. | `_verbinde_pachtflaechen_layer()` |
| Verbindung | `db.nur_lesen` wird zurückgesetzt, dann prüft `test_connection()` die Verbindung. | `refresh_all()` |
| fehlende persönliche Anmeldung | Ohne Verbindung und ohne Benutzer oder Passwort erscheint einmal je Sitzung der Hinweis, die persönliche Anmeldung unter „Datenbankverbindung …“ einzutragen. | `refresh_all()` |
| Betriebsart | `parallelbetrieb.pruefen()` erkennt eine Datenbank der Web-Anwendung und eine Anmeldung mit reinen Leserechten. Bei „nur lesen“ setzt der Controller `db.nur_lesen` und sperrt den Layer der Pachtflächen. Die Regeln stehen in Kapitel 1.4. | `_betriebsart_pruefen()`, `core/parallelbetrieb.py` |
| Kontoprüfung | Ist die Anmeldung Superuser oder Eigentümer des Schemas `pacht`, erscheint einmal je Sitzung eine Warnung. Die Rollen stehen in Kapitel 8. | `_konto_pruefen()` |
| Schema der Fachdienste | Nur wenn die Datenbank keine Web-Datenbank ist: `ensure_schema()` von 14 Fachdiensten in fester Folge (Tabelle unten). Fehlen die Rechte, meldet der Kern `DatenbankUpdateErforderlich`, und die Meldungsleiste zeigt den Text als Warnung (Kapitel 2.3). | `refresh_all()` |
| Vorgänge versiegeln | `ctx.vorgaenge.versiegeln()` hängt neue Vorgangseinträge an die Prüfkette an. In einer Web-Datenbank geschieht das nur, wenn sie nicht im Zustand „nur lesen“ ist. | `refresh_all()` |
| Stichtagswerte | `ctx.statistik.monatlich_sichern()` hält die Kennzahlen einmal im Monat fest. Im Zustand „nur lesen“ entfällt der Schritt. | `refresh_all()` |
| Pachtzins-Einstellung | Der Controller liest die Stammdaten-Einstellung „Pachtzinsberechnung“ und gibt sie an `AppContext` und Layer-Manager weiter. | `refresh_all()` |
| fällige Aufgaben | Beim ersten Verbinden einer Sitzung meldet der Controller die Zahl der fälligen Aufgaben. | `_aufgaben_melden()` |
| Statuszeile | Das Signal `connection_changed` trägt Datenbank, Host und Port, im Parallelbetrieb zusätzlich „Parallelbetrieb“ oder „nur lesen“. | `refresh_all()` |
| Panels | Beide Docks laden ihre Panels neu (Abschnitt 6.3). | `refresh_all()` |

Reihenfolge von `ensure_schema()`:

| Nr. | Attribut am `AppContext` | Fachdienst |
| --- | --- | --- |
| 1 | `stammdaten` | Dokumente und Stammdaten |
| 2 | `flaechen_protokoll` | Revisions-Log der Pachtflächen |
| 3 | `pachtflaeche_status` | Pachtflächen beenden und löschen |
| 4 | `aufgaben` | Aufgaben |
| 5 | `gliederung` | Flurstücksgliederung |
| 6 | `nutzungsarten` | Nutzungsarten |
| 7 | `vertragsarten` | Vertragsarten |
| 8 | `vertragstext` | Vertragstext |
| 9 | `vertrag_kopie` | Verträge kopieren |
| 10 | `vertrag_loeschen` | Verträge löschen |
| 11 | `dokument_pruefung` | Dokumentprüfung |
| 12 | `vorgaenge` | Vorgänge |
| 13 | `paechter_paket` | Pächter-Paket |
| 14 | `paechter_doubletten` | Pächter-Doubletten |

Für dieselben 14 Fachdienste prüft `_betriebsart_pruefen()` mit `schema_aktuell()`, ob der Schema-Stand zur Plugin-Version passt.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.3 Oberflächen-Baukasten

Die Oberfläche besteht aus zwei Docks. Der Navigator liegt rechts, die Vertragsdetails liegen unten. Die Reiter der Docks sind **Panels**. Panels kennen einander nicht. Sie lesen den gemeinsamen Zustand aus dem **AppContext** und reagieren auf dessen Signale. Jede Funktion ist genau eine **Aktion**, die Werkzeugleiste, Menü, Panel-Leisten und Kontextmenüs gemeinsam verwenden.

```mermaid
flowchart TB
    CTRL["PachtUiController<br/>Dienste, Funktionen, Docks"] --> CTX(("AppContext"))
    CTRL --> ACT["ActionRegistry"]
    CTRL --> NAV["NavigatorDock"] & DET["DetailDock"]
    NAV & DET -->|panels_for| REG["Panel-Registry"]
    REG --> P1["VertraegePanel …"] & P2["UebersichtPanel …"]
    P1 & P2 <-->|Signale| CTX
    P1 & P2 -->|build_panel_toolbar| ACT
```

| Baustein | Datei in `ui/framework/` |
| --- | --- |
| `AppContext` | `app_context.py` |
| `BasePanel` | `panel_base.py` |
| `register_panel`, `panels_for`, `TARGET_NAVIGATOR`, `TARGET_DETAIL` | `panel_registry.py` |
| `ActionRegistry`, `build_panel_toolbar`, `theme_icon` | `actions.py` |
| `ConfigurableTable`, `ColumnDef`, `fmt_num`, `fmt_betrag`, `fmt_date` | `table_utils.py` |
| `CollapsibleSection` | `collapsible.py` |

### AppContext

Jedes Panel erreicht den `AppContext` als `self.ctx`.

| Attribut | Inhalt |
| --- | --- |
| `iface` | Schnittstelle zu QGIS |
| `db` | `DatabaseManager` |
| `repo` | `PachtRepository` |
| `layer_manager` | `PachtLayerManager` |
| `actions` | `ActionRegistry` |
| `connected` | Datenbank erreichbar |
| `current_vertrag` | ausgewählter Vertrag als Wörterbuch aus dem Repository oder `None` |
| `current_flaeche` | ausgewähltes Pachtlos oder `None` |
| `ausgewaehlte_flaechen` | alle im Reiter „Pachtflächen“ markierten Pachtlose |
| `preferred_flaeche_id` | Pachtlos, das der Reiter „Pachtflächen“ nach dem Laden auswählen soll |
| `pachtzins_berechnet` | Stammdaten-Einstellung „Pachtzinsberechnung“ |

Der Controller hängt die Fachdienste an den `AppContext`:

| Attribut | Klasse | Herkunft |
| --- | --- | --- |
| `stammdaten` | `StammdatenService` | Kern |
| `dokumente` | `DokumentService` | Kern |
| `vertragsscan` | `VertragsscanService` | Kern |
| `zusammenfuehrung` | `ZusammenfuehrungService` | Kern |
| `flaechen_protokoll` | `FlaechenProtokollService` | Kern |
| `pachtflaeche_status` | `PachtflaecheStatusService` | Kern |
| `aufgaben` | `AufgabenService` | Kern |
| `statistik` | `StatistikService` | Kern |
| `statistik_karte` | `StatistikKarteService` | `core/statistik_karte.py` |
| `vertrag_kopie` | `VertragKopieService` | Kern |
| `vertrag_loeschen` | `VertragLoeschenService` | Kern |
| `vorgaenge` | `VorgangService` | Kern |
| `ordner_import` | `OrdnerImportService` | Kern |
| `dokument_pruefung` | `DokumentPruefungService` | Kern |
| `paechter_paket` | `PaechterPaketService` | Kern |
| `paechter_doubletten` | `PaechterDoublettenService` | Kern |
| `paechter_entfernen` | `PaechterEntfernenService` | Kern |
| `gliederung` | `GliederungService` | Kern |
| `vertragsarten` | `VertragsartService` | Kern |
| `nutzungsarten` | `NutzungsartService` | Kern |
| `vertragstext` | `VertragstextService` | Kern |

| Signal | Parameter | Bedeutung |
| --- | --- | --- |
| `vertrag_selected` | Vertrag oder `None` | Ein Vertrag ist ausgewählt. `ctx.set_vertrag()` sendet es. |
| `flaeche_selected` | Pachtlos oder `None` | Ein Pachtlos ist ausgewählt. `ctx.set_flaeche()` sendet es. |
| `show_vertrag_requested` | Vertrags-ID, Pachtlos-ID oder `None` | Vertrag anzeigen: Der Navigator wechselt zum Reiter „Verträge“ und wählt ihn aus. |
| `detail_panel_requested` | `panel_id` | Reiter der Vertragsdetails anzeigen, zum Beispiel `"dokumente"`. |
| `partei_requested` | Pächter-ID | Reiter „Pächter“ öffnen und den Pächter auswählen. |
| `search_requested` | Text | Vertragsliste nach Text filtern. |
| `vertrag_filter_requested` | Liste von Vertrags-IDs, Bezeichnung | Vertragsliste auf diese Verträge einschränken. |
| `flurstueck_aufteilen_requested` | `gml_id` | Assistent „Flurstück aufteilen“ für dieses Flurstück öffnen. |
| `flurstueck_picked` | Flurstück oder `None`, Liste der Verträge | Ein Flurstück wurde in der Karte abgefragt. |
| `data_changed` | – | Daten haben sich geändert. Der Controller führt `refresh_all()` aus. |
| `connection_changed` | Erfolg, Text | Verbindungsstatus für die Statuszeile des Navigators. |
| `tasks_count_changed` | Anzahl | Zähler in der Statuszeile: offene Fortführungen, fällige Aufgaben und Doppelverpachtungen (`ui/panels/aufgaben_panel.py`). |
| `alkis_filter_changed` | – | Der Kartenfilter hat sich geändert. |

`ctx.message(titel, text, stufe)` zeigt eine Meldung in der Meldungsleiste von QGIS, ohne die Arbeit zu unterbrechen. Die Stufen sind `info`, `success`, `warning` und `critical`.

### Panels

Ein Panel ist eine Unterklasse von `BasePanel`. Es setzt Klassenattribute und überschreibt Methoden nach Bedarf.

| Klassenattribut | Bedeutung |
| --- | --- |
| `panel_id` | eindeutige technische Kennung, zum Beispiel `"dokumente"` |
| `title` | Beschriftung des Reiters |
| `tooltip` | Tooltip des Reiters |
| `icon_name` | eigenes Icon ohne Endung (`icons/<name>.svg`) oder ein QGIS-Theme-Icon |
| `order` | Reihenfolge im Dock, Vorgabe 100 |
| `hilfe_id` | Steuermarke des Handbuch-Abschnitts für den Knopf „?“ der Reiterleiste |
| `always_refresh` | optional; `True` lädt das Panel auch dann neu, wenn sein Reiter nicht sichtbar ist |

| Methode oder Signal | Bedeutung |
| --- | --- |
| `refresh()` | Daten neu laden |
| `set_data_mode(data_mode)` | auf Kartenmodus (`False`) oder Datenmodus (`True`) umstellen |
| `suche_leeren()` | Suchtext leeren; der Reiter-Container ruft es beim Verlassen des Reiters auf |
| `auswahl_aufheben()` | Markierungen in den Listen des Panels aufheben |
| `badge_changed(str)` | Beschriftung des Reiters ändern, zum Beispiel „Aufgaben (3)“ |

`register_panel(ziel, klasse)` meldet ein Panel für ein Dock an. Eine zweite Registrierung derselben Klasse hat keine Wirkung. Die Docks bauen ihre Reiter beim Erzeugen aus der Registry auf, sortiert nach `order` und `title`. Die Standard-Panels meldet `register_default_panels()` in `ui/panels/__init__.py` an:

| Dock | `panel_id` | Klasse | Datei | `order` |
| --- | --- | --- | --- | --- |
| Navigator | `vertraege` | `VertraegePanel` | `ui/panels/vertraege_panel.py` | 10 |
| Navigator | `paechter` | `PaechterPanel` | `ui/panels/paechter_panel.py` | 20 |
| Navigator | `flurstuecke` | `FlurstueckePanel` | `ui/panels/flurstuecke_panel.py` | 30 |
| Navigator | `aufgaben` | `AufgabenPanel` | `ui/panels/aufgaben_panel.py` | 40 |
| Vertragsdetails | `uebersicht` | `UebersichtPanel` | `ui/panels/detail_panels.py` | 10 |
| Vertragsdetails | `flaechen` | `FlaechenPanel` | `ui/panels/detail_panels.py` | 20 |
| Vertragsdetails | `dokumente` | `DokumentePanel` | `ui/panels/dokumente_panel.py` | 25 |
| Vertragsdetails | `vorgang` | `VorgangPanel` | `ui/vorgang_dialog.py` | 30 |
| Vertragsdetails | `vertrag_aufgaben` | `VertragAufgabenPanel` | `ui/panels/vertrag_aufgaben_panel.py` | 35 |

`VertraegePanel` und `AufgabenPanel` setzen `always_refresh`. Alle anderen Panels lädt der Reiter-Container `_PanelTabs` (`ui/docks.py`) erst neu, wenn ihr Reiter sichtbar wird. Die Klasse `HistoriePanel` in `ui/panels/detail_panels.py` ist nicht angemeldet.

### Funktionen (QAction)

`ActionRegistry.add()` legt eine Funktion als `QAction` an.

| Parameter | Bedeutung |
| --- | --- |
| `action_id` | Kennung; der Objektname der Funktion ist `kommunal_pacht_<action_id>` |
| `text` | Beschriftung im Menü |
| `slot` | Methode, die die Funktion ausführt |
| `icon` | eigenes Icon ohne Endung oder QGIS-Theme-Icon |
| `tooltip` | Tooltip und Text der Statuszeile |
| `shortcut` | Tastenkürzel |
| `checkable` | Funktion mit Zustand an oder aus; der Slot erhält den neuen Zustand |
| `short` | Kurzbeschriftung für schmale Panel-Leisten |

```python
ctx.actions.add("lageplan", "Lageplan erzeugen …", self.create_lageplan, "lageplan",
                tooltip="…", short="Lageplan")
leiste = build_panel_toolbar(ctx.actions, ["lageplan", "vertragsscan", "", "dokument_neu"], parent)
```

Ein leerer Eintrag in der Liste von `build_panel_toolbar()` erzeugt einen Trenner. `theme_icon(name)` lädt `icons/<name>.svg`, wenn die Datei vorhanden ist, sonst ein QGIS-Theme-Icon. `_update_action_states()` im Controller schaltet Funktionen je nach Auswahl frei oder sperrt sie.

Bei Funktionen ohne Zustand ruft die Registry den Slot ohne Argument auf. So belegt Qt optionale Parameter eines Slots nicht mit `False`. Ein Test prüft dasselbe für Knöpfe in `ui/` (`tests/test_db_workflows.py`, `test_knoepfe_ohne_bool_parameter`).

### Konfigurierbare Tabellen

`ConfigurableTable` ist eine Tabelle für schmale Docks mit wählbaren Spalten.

```python
COLUMNS = [ColumnDef("nr", "Vertrag-Nr.", core=True),
           ColumnDef("ha", "Fläche (ha)", numeric=True),
           ColumnDef("paechter", "Pächter", core=True, stretch=True)]
tbl = ConfigurableTable("vertraege", COLUMNS, parent)
tbl.set_sortable(True)
tbl.set_rows(zeilen, payloads=datensaetze, highlight=lambda i: …, dim=lambda i: …)
datensatz = tbl.selected_payload()
zeile = tbl.find_row(lambda d: d["id"] == 7)
```

| Merkmal | Verhalten |
| --- | --- |
| `ColumnDef.core` | Die Spalte ist auch im Kartenmodus sichtbar. Im Datenmodus sind alle Spalten sichtbar. |
| `ColumnDef.numeric` | Die Spalte ist rechtsbündig. |
| `ColumnDef.stretch` | Die Spalte füllt den Rest der Breite. Der volle Text steht im Tooltip. |
| Spaltenauswahl | Ein Rechtsklick auf den Tabellenkopf blendet Spalten ein und aus. Die Auswahl wird je Tabelle und Modus gespeichert (Abschnitt 6.5). Die erste Spalte bleibt immer sichtbar. |
| Sortierung | `set_sortable()` schaltet das Sortieren per Klick auf den Spaltenkopf ein. Datumsangaben und deutsche Zahlen, auch mit %, €, ha oder m², sortiert die Tabelle numerisch. `sort_keys` in `set_rows()` gibt eigene Sortierschlüssel vor. |
| Datensätze | `payloads` legt je Zeile ein Objekt ab. `selected_payload()`, `selected_payloads()` und `find_row()` greifen darauf zu. |
| Hervorhebung | `highlight` markiert Zeilen als Warnung, `dim` zeigt Zeilen ausgegraut. |
| leere Liste | `set_leer_text()` setzt einen Hinweis, den die Tabelle zeigt, solange sie leer ist. |
| ausgeblendete Spalten | `set_ausgeblendet()` blendet Spalten unabhängig von Modus und Auswahl aus. |

> [!IMPORTANT]
> Datensätze immer über `payloads` ansprechen, nie über die Zeilennummer. Nach dem Sortieren stimmt die Zeilennummer nicht mehr mit der Reihenfolge der Daten überein.

`CollapsibleSection(section_id, titel, widget, expanded)` ist ein aufklappbarer Abschnitt. Er speichert seinen Zustand je `section_id`.

### Stammdaten-Seiten

Der Dialog „Stammdaten“ (`ui/stammdaten_dialog.py`) zeigt je Stammdaten-Art eine Seite als Reiter. Eine Seite ist eine Unterklasse von `StammdatenSeite`.

```python
class MeineSeite(StammdatenSeite):
    titel = "Meine Einstellung"

    def laden(self): ...              # Werte aus der Datenbank anzeigen
    def speichern(self) -> bool: ...  # läuft bei „OK“; False hält den Dialog offen

register_stammdaten_seite(MeineSeite)                     # ans Ende
register_stammdaten_seite(MeineSeite, nach=LageplanSeite) # direkt hinter eine andere Seite
```

Die Seite erhält den `StammdatenService` als `self.stammdaten`. Werte liest und schreibt sie mit `get_einstellung()` und `set_einstellung()` in der Tabelle `pacht.einstellung`. Lehnt die Datenbank eine Änderung wegen fehlender Rechte ab, zeigt `rechtefehler_melden()` eine verständliche Meldung (Kapitel 8).

| Seite | Klasse | Datei |
| --- | --- | --- |
| Ersteller | `ErstellerSeite` | `ui/stammdaten_dialog.py` |
| Dokumentablage | `DokumentablageSeite` | `ui/stammdaten_dialog.py` |
| Sonstige Dokumente | `SonstigeDokumenteSeite` | `ui/stammdaten_dialog.py` |
| Aufgaben | `AufgabenSeite` | `ui/stammdaten_dialog.py` |
| Vertragsarten | `VertragsartenSeite` | `ui/stammdaten_dialog.py` |
| Vertragsvorlagen | `VertragsvorlagenSeite` | `ui/vertragstext_stammdaten.py` |
| Textbausteine | `TextbausteineSeite` | `ui/vertragstext_stammdaten.py` |
| Pachtzins | `PachtzinsSeite` | `ui/stammdaten_dialog.py` |
| Nutzungsarten | `NutzungsartenSeite` | `ui/stammdaten_dialog.py` |
| Pachtflächen | `PachtflaechenSeite` | `ui/stammdaten_dialog.py` |
| Lageplan | `LageplanSeite` | `ui/stammdaten_dialog.py` |
| Kartenkopie | `KartenkopieSeite` | `ui/kartenkopie_seite.py` |
| Vorgänge | `VorgangSeite` | `ui/vorgang_seite.py` |
| Texterkennung | `TexterkennungSeite` | `ui/stammdaten_dialog.py` |
| Verträge | `VertragKopieSeite` | `ui/vertrag_kopieren_dialog.py` |
| Namenserkennung | `NamensregelnSeite` | `ui/namensregeln_seite.py` |

Die Reihenfolge der Reiter ergibt sich aus der Reihenfolge der Registrierung und aus dem Parameter `nach`.

### Eine neue Funktion als Panel

Eine neue Anzeige entsteht als Panel. Die Docks übernehmen sie als Reiter, ohne dass `ui/docks.py` geändert wird.

```python
from kommunal_pacht.ui.framework import BasePanel, register_panel, TARGET_DETAIL


class AbrechnungPanel(BasePanel):
    panel_id = "abrechnung"
    title = "Abrechnung"
    icon_name = "tab_uebersicht"
    order = 40

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        ctx.vertrag_selected.connect(lambda _v: self.refresh())

    def refresh(self):
        vertrag = self.ctx.current_vertrag   # Daten über self.ctx.repo laden
        ...


register_panel(TARGET_DETAIL, AbrechnungPanel)   # oder TARGET_NAVIGATOR
```

| Regel | Grund |
| --- | --- |
| Das Panel vor dem ersten Einblenden des Navigators anmelden, am einfachsten in `register_default_panels()`. | Die Docks lesen die Registry nur einmal, beim Erzeugen. |
| `icon_name` auf eine Datei in `icons/` setzen. | Ein Test verlangt für jeden Reiter ein eigenes Icon (`tests/test_ui_smoke.py`, `test_01b_eigene_icons_feldlinie`). |
| Mit anderen Panels nur über Signale des `AppContext` sprechen. | Panels kennen einander nicht. |
| Neue Funktionen als `QAction` im Controller anlegen und in `MENUE` eintragen. | Jede Funktion gibt es genau einmal. |
| `hilfe_id` nur setzen, wenn das Handbuch die Steuermarke enthält. | Ein Test gleicht Kennungen und Steuermarken ab (Abschnitt 6.7). |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.4 Karte

### Layer

`PachtLayerManager.load_all_layers()` setzt das Koordinatensystem des Projekts auf EPSG:25832 und lädt fünf PostGIS-Layer in die Gruppe „Kommunale Pachtverwaltung (EPSG:25832)“. Ist ein Layer schon im Projekt, aktualisiert die Methode seine Datenquelle und seine Darstellung.

| Layer | Quelle | Geometriespalte | Schlüssel | Bearbeiten in QGIS |
| --- | --- | --- | --- | --- |
| WARNUNG: ALKIS-Fortführung (Altbestand untergegangen) | Datenbanksicht `pacht.v_alkis_fortfuehrung_konflikte` | `alt_flurstueck_geom` | `ref_id` | nicht vorgesehen (Datenbanksicht) |
| WARNUNG: Doppelverpachtung / Überlappung | Datenbanksicht `pacht.v_doppelverpachtung_warnung` | `geom` | `konflikt_id` | nicht vorgesehen (Datenbanksicht) |
| Pachtflächen / Schläge (editierbar) | Tabelle `pacht.pacht_flaeche` | `geom` | `id` | ja; im Zustand „nur lesen“ gesperrt |
| Teilflächen (Gliederung) | Datenbanksicht `pacht.v_teilflaeche` | `geom` | `id` | nicht vorgesehen (Datenbanksicht) |
| ALKIS Flurstücke (aktuell) | Datenbanksicht `public.v_alkis_flurstuecke_aktuell` | `wkb_geometry` | `ogc_fid` | nicht vorgesehen (Datenbanksicht) |

Beleg: `core/layer_manager.py`. Die Schemanamen kommen aus `DbConfig.schema_pacht` und `DbConfig.schema_alkis`.

| Thema | Verhalten | Methode |
| --- | --- | --- |
| Filter der Pachtflächen | Der Layer zeigt nur aktive Pachtlose (`"aktiv" = true`). Dazu kommen der Kartenfilter und die Verträge der Vertragsliste. Während einer Bearbeitung des Layers bleibt der Filter unverändert. | `pacht_subset()`, `pacht_flaechen_filter_sicherstellen()`, `set_vertrag_filter()` |
| Kartenfilter | Der Filter ist ein SQL-Ausdruck auf dem Layer der Flurstücke. Die Pachtflächen folgen: mit einem eigenen Ausdruck oder über die aktiven Flurstücksbezüge der eingeblendeten Flurstücke. | `apply_alkis_filter()` |
| Fangen | Fangen (in der Oberfläche des Plugins Einrasten) ist für alle Layer eingeschaltet: Stützpunkt und Segment, Toleranz 12 Pixel. | `_enable_snapping()` |
| Darstellung der Pachtflächen | Regelbasiert: Teilflächenbezug orange mit gestricheltem Rand, ganze Flurstücke grün. Die Beschriftung nennt Los-Bezeichnung und Fläche in Hektar, bei eingeschalteter Pachtzinsberechnung auch den berechneten Pachtzins. | `_style_pacht_flaechen_layer()`, `set_pachtzins_berechnet()` |
| Darstellung der Teilflächen | Nur Umrisse: unverpachtete Teilflächen gestrichelt mit Bezeichnung. | `_style_teilflaechen_layer()` |
| Zoom | Die Karte zoomt auf alle Pachtflächen eines Vertrags oder auf ein Pachtlos und wählt sie aus. | `zoom_to_vertrag()`, `zoom_to_pacht_flaeche()` |
| Zeichenansicht | Beim Zeichnen blendet der Layer-Manager die Füllungen der fünf Layer und die Auswahlfarbe aus. Umrisse und Beschriftungen bleiben. So bleibt ein Luftbild sichtbar. Danach stellt er die Darstellung wieder her. | `zeichenansicht_aktivieren()`, `zeichenansicht_beenden()` |

**Bearbeiten mit QGIS-Werkzeugen.** Der Layer der Pachtflächen lässt sich mit den Werkzeugen von QGIS bearbeiten. Die Trigger der Datenbank rechnen Fläche, Pachtzins und Flurstücksbezüge neu und protokollieren die Geometrieänderung (Kapitel 2.2). Der Controller beobachtet das Speichern des Layers, meldet die Zahl der protokollierten Änderungen und sendet `data_changed` (`ui/controller.py`, `_verbinde_pachtflaechen_layer()`).

### Statistik-Layer

`StatistikKarteService` (`core/statistik_karte.py`) legt die Themen der Statistik als Layer in die Gruppe „Statistik (Pachtverwaltung)“. Themen, SQL und Legenden kommen aus dem Kern (C / `pachtkern/statistik_karte.py`).

| Thema (Code) | Titel |
| --- | --- |
| `nutzungsart` | Pachtflächen nach Nutzungsart |
| `pachtpreis` | Pachtflächen nach Pachtpreis |
| `restlaufzeit` | Pachtflächen nach Restlaufzeit |
| `kommunal` | Flurstücke der Kommune: verpachtet oder nicht |

| Methode | Aufgabe |
| --- | --- |
| `layer(thema)` | Abfragelayer zum Thema mit kategorisierter Darstellung; der Layer ist schreibgeschützt |
| `in_karte(thema)` | Layer in die Gruppe legen; ein vorhandener Layer des Themas wird ersetzt |
| `aus_karte(thema)` | Layer eines Themas oder alle Statistik-Layer entfernen; eine leere Gruppe wird entfernt |
| `export_gpkg(themen, pfad)` | Themen als Layer in ein GeoPackage schreiben, mit der Darstellung als Standardstil |

Der Layername ist „Statistik: “ gefolgt vom Titel des Themas.

### Kartenwerkzeuge

| Werkzeug | Klasse | Datei | Aufgabe |
| --- | --- | --- | --- |
| Vertrag in Karte klicken | `VertragPickerMapTool` | `ui/vertrag_picker.py` | rechnet den Klick nach EPSG:25832 um; der Controller sucht dazu Flurstück und Verträge (`PachtRepository.find_vertraege_at_point()`) |
| Teilfläche zeichnen | `TeilflaecheMapTool`, `ZeichenSitzung` | `ui/teilflaeche_werkzeug.py` | Arten `abschneiden`, `ausschneiden` und `frei`; Punkte setzen, nachjustieren, Teile per Klick wählen |
| Flurstück aufteilen | `LinienMapTool`, `AufteilungSitzung` | `ui/aufteilung_werkzeug.py` | beliebig viele Schnittlinien über ein Flurstück; die entstehenden Teile erscheinen laufend |

Beide Zeichenwerkzeuge arbeiten in einer Sitzung: Der aufrufende Dialog wird verborgen, die Zeichenansicht ist aktiv, und nach dem Zeichnen erscheint der Dialog wieder. Die Geometrie rechnet `core/teilflaeche_geometrie.py`. Der Fangradius für das Ziehen, Löschen und Einfügen von Punkten beträgt 10 Pixel (`FANG_PX`). Liegen auf einem angeklickten Flurstück mehrere Verträge, bietet `MultiVertragSelectionDialog` die Auswahl an.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.5 Verbindung und lokale Einstellungen

### Wie die Verbindung entsteht

`DatabaseManager()` ohne Argument ruft `DbConfig.from_qsettings_or_env()` auf (`core/db.py`).

| Schritt | Quelle | Regel |
| --- | --- | --- |
| 1 | Umgebung | `DbConfig.from_env()` des Kerns liest Host, Port, Datenbank, Benutzer, Passwort und TLS-Angaben aus Umgebungsvariablen (C / `pachtkern/db.py`). Benutzer und Passwort haben keine Vorgabe. Die Variablen stehen in Kapitel 7. |
| 2 | QGIS-Profil | Sind in den QSettings Werte für Host, Port, Datenbank, Benutzer oder TLS gespeichert, ersetzen sie die Werte aus Schritt 1. Benutzer und Passwort kommen aus der Authentifizierungsdatenbank von QGIS, auf die `kommunal_pacht/db_authcfg` verweist. Ein Klartext-Passwort aus älteren Versionen wird dorthin übernommen. |
| 3 | Dialog | Der Dialog „Datenbankverbindung …“ (`ui/db_connection_dialog.py`) prüft die Verbindung und speichert sie mit `save_to_qsettings()`: Host, Port, Datenbank, Benutzer und TLS im QGIS-Profil, Benutzer und Passwort in der Authentifizierungsdatenbank. |

Jede Datenbankabfrage öffnet über `DatabaseManager.get_cursor()` eine eigene Verbindung und schließt sie danach. Die Verbindung trägt den Anwendungsnamen „Kommunale Pachtverwaltung“ und den Anmeldenamen des Arbeitsplatzes als Sitzungsvariable `pacht.bearbeiter` (C / `pachtkern/db.py`; Kapitel 2.5). Ist `db.nur_lesen` gesetzt, ist jede Sitzung schreibgeschützt.

Für die Layer baut `DatabaseManager.build_qgis_uri()` aus denselben Verbindungsdaten eine `QgsDataSourceUri`; `verbindung_setzen()` trägt Host, Port, Datenbank, `sslmode` und `authcfg` ein, aber weder Benutzer noch Passwort. Die Layer öffnet QGIS mit eigenen Verbindungen und holt die Zugangsdaten selbst aus der Authentifizierungsdatenbank.

Ein gespeicherter Port 5432 wird einmalig auf 55432 umgestellt, solange der Schlüssel `kommunal_pacht/db_port_migriert` nicht gesetzt ist. Nach dem ersten Laden oder nach dem Speichern im Dialog bleibt jeder Port erhalten, auch 5432.

Wie das Passwort gespeichert ist, steht in Kapitel 8.

### Schlüssel im QGIS-Profil

Das Plugin speichert lokale Einstellungen mit `QSettings` unter dem Präfix `kommunal_pacht/`. Fachliche Einstellungen stehen nicht hier, sondern in der Tabelle `pacht.einstellung` der Datenbank.

| Schlüssel | Inhalt | Beleg |
| --- | --- | --- |
| `kommunal_pacht/db_host` | Host der Datenbank | `core/db.py` |
| `kommunal_pacht/db_port` | Port der Datenbank | `core/db.py` |
| `kommunal_pacht/db_name` | Name der Datenbank | `core/db.py` |
| `kommunal_pacht/db_user` | Benutzer der Datenbank | `core/db.py` |
| `kommunal_pacht/db_authcfg` | Kennung der Zugangsdaten in der Authentifizierungsdatenbank von QGIS (Kapitel 8) | `core/db.py` |
| `kommunal_pacht/db_sslmode`, `kommunal_pacht/db_sslrootcert` | TLS-Stufe und CA-Zertifikat (Kapitel 8) | `core/db.py` |
| `kommunal_pacht/db_password` | nur in Versionen vor Q #446: Passwort im Klartext; wird beim Laden übernommen und gelöscht | `core/db.py` |
| `kommunal_pacht/db_port_migriert` | Marke: Die einmalige Umstellung des Ports ist erledigt. | `core/db.py` |
| `kommunal_pacht/ui/data_mode` | Datenmodus an oder aus | `ui/controller.py` |
| `kommunal_pacht/ui/detail_visible` | Vertragsdetails sichtbar | `ui/controller.py` |
| `kommunal_pacht/ui/vertragsscan_dir` | zuletzt verwendeter Ordner für Vertragsscans | `ui/controller.py` |
| `kommunal_pacht/ui/tab/<dock>` | zuletzt gezeigter Reiter je Dock; `<dock>` ist `navigator` oder `detail` | `ui/docks.py` |
| `kommunal_pacht/ui/columns/<tabelle>/<modus>` | sichtbare Spalten je Tabelle; `<modus>` ist `karte` oder `daten` | `ui/framework/table_utils.py` |
| `kommunal_pacht/ui/sections/<abschnitt>` | aufklappbarer Abschnitt offen oder zu | `ui/framework/collapsible.py` |
| `kommunal_pacht/ui/aufgaben_liste/ansicht` | gewählte Listenauswahl der Aufgabenliste | `ui/aufgaben_liste.py` |
| `kommunal_pacht/ui/aufgaben_liste/prioritaet` | Filter „Priorität“ der Aufgabenliste | `ui/aufgaben_liste.py` |
| `kommunal_pacht/ui/aufgaben_liste/zustaendig` | Filter „Zuständig“ der Aufgabenliste | `ui/aufgaben_liste.py` |
| `kommunal_pacht/ui/aufgaben_liste/kategorie` | Filter „Kategorie“ der Aufgabenliste | `ui/aufgaben_liste.py` |
| `kommunal_pacht/ui/vertrag_aufgaben/erledigte_anzeigen` | erledigte Aufgaben am Vertrag anzeigen | `ui/panels/vertrag_aufgaben_panel.py` |
| `kommunal_pacht/ui/flaechen/beendete_anzeigen` | beendete Pachtlose anzeigen | `ui/panels/detail_panels.py` |
| `kommunal_pacht/ui/dokumente/alle_versionen` | alle Versionen der Dokumente anzeigen | `ui/panels/dokumente_panel.py` |
| `kommunal_pacht/flurstueck_suche_verlauf` | Verlauf der Flurstückssuche | `ui/panels/flurstuecke_panel.py` |
| `kommunal_pacht/paechter_paket/ordner` | Zielordner der Pächter-Pakete | `ui/paechter_paket_dialog.py` |
| `kommunal_pacht/hilfe/version_gesehen` | Version, für die der Hinweis „Was ist neu“ schon erschienen ist | `ui/hilfe_fenster.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.6 Dialoge und Fenster

Alle Dateien liegen in `ui/`. Der Controller öffnet die Dialoge aus den Funktionen. Nach einer Änderung sendet er `data_changed`.

**Verträge und Pächter**

| Datei | Zweck |
| --- | --- |
| `vertrag_dialog.py` | Vertrag und Pächter anlegen und bearbeiten (`VertragDialog`, `ParteiDialog`) |
| `vertrag_kopieren_dialog.py` | Vertrag kopieren oder vervielfältigen; enthält die Stammdaten-Seite „Verträge“ |
| `vertrag_loeschen_dialog.py` | Verträge prüfen und mit Grund löschen; Löschprotokoll anzeigen |
| `zusammenfuehrung_dialog.py` | Verträge desselben Pächters zusammenführen |
| `paechter_doubletten_dialog.py` | Suchlauf nach Pächter-Doubletten und Dialog zum Vereinigen |
| `paechter_entfernen_dialog.py` | Pächter ohne Vertrag löschen oder deaktivieren |
| `paechter_paket_dialog.py` | Pächter-Pakete als verschlüsselte HTML-Dateien erzeugen |

**Pachtflächen und Flurstücke**

| Datei | Zweck |
| --- | --- |
| `teilflaeche_wizard.py` | Assistent „Pachtfläche hinzufügen“: ganze Flurstücke oder Übergang zu „Flurstück aufteilen“ |
| `flurstueck_aufteilen_dialog.py` | Assistent „Flurstück aufteilen“: Teile bilden und jedes Teil einem Pachtlos zuordnen |
| `aufteilung_werkzeug.py` | Kartenwerkzeug für die Schnittlinien |
| `teilflaeche_werkzeug.py` | Kartenwerkzeug für Teilflächen |
| `pachtflaeche_bearbeiten_dialog.py` | Umriss, Angaben und Vertragszuordnung eines Pachtloses ändern |
| `pachtflaeche_status_dialog.py` | Pachtlose beenden, wieder aktivieren oder endgültig löschen |
| `pachtflaeche_verschmelzen_dialog.py` | angrenzende Pachtlose eines Vertrags verschmelzen |
| `gliederung_dialog.py` | Teilflächen eines geteilten Flurstücks umbenennen, zuordnen, zusammenlegen |
| `gliederung_reparatur_dialog.py` | Gliederungen aller Flurstücke prüfen und reparieren |
| `fortfuehrung_dialog.py` | Assistent für Katasterfortführungen |
| `jahrespacht.py` | Rückfrage „Jahrespacht anpassen“ nach Flächenänderungen |

**Karte**

| Datei | Zweck |
| --- | --- |
| `vertrag_picker.py` | Kartenwerkzeug „Vertrag in Karte klicken“ und Auswahl bei mehreren Verträgen |
| `alkis_filter_dialog.py` | Regel-Baukasten des Kartenfilters mit Filtervorlagen |
| `alkis_filter_service.py` | gemeinsame Logik des Kartenfilters für Werkzeugleiste und Reiter „Flurstücke“ |
| `raeumliche_abfrage_dialog.py` | Pachtflächen in oder nahe Objekten eines Layers finden; nicht modal |
| `kartenkopie_dialog.py` | Kartenkopie der gefilterten Flächen als PDF, SVG oder PNG |
| `lageplan_dialog.py` | Lageplan erzeugen: Vorschau der Blätter, Wahl des Erstellers |

**Dokumente**

| Datei | Zweck |
| --- | --- |
| `vertragsscan_dialog.py` | Vertragsscan einlesen, erkannte Daten prüfen, Vertrag anlegen oder zuordnen |
| `sonstiges_dokument_dialog.py` | sonstiges Dokument an einen Vertrag hängen |
| `ordner_import_dialog.py` | Dokumentenordner prüfen und verarbeiten |
| `dokument_pruefung_dialog.py` | abgelegte Dokumente gegen ihren Vertrag prüfen und neu zuordnen |
| `vertragstext_dialog.py` | Vertragstext aus Vorlage und Textbausteinen erstellen und bearbeiten |
| `texteditor.py` | formatierbarer Texteditor für Textbausteine, Kopf- und Fußzeilen und Vertragstext |
| `platzhalter_auswahl.py` | Platzhalter-Fenster und Vorschlagsliste im Texteditor |

**Aufgaben**

| Datei | Zweck |
| --- | --- |
| `aufgabe_dialog.py` | Aufgabe anlegen und bearbeiten; gemeinsame Schritte „Erledigt“, „Verwerfen“, „Wiedervorlage“ |
| `aufgaben_liste.py` | Aufgabenliste im Reiter „Aufgaben“ mit Filtern |
| `kriterien_dialog.py` | Kriterien-Baukasten: Aufgabe aus Bedingungen anlegen |

**Statistik**

| Datei | Zweck |
| --- | --- |
| `statistik_fenster.py` | Fenster „Statistik“ mit Überblick, Auswertungen und Export; nicht modal |
| `statistik_eigene_dialog.py` | eigene Auswertung per Baukasten oder SQL |
| `statistik_bericht.py` | Statistikbericht als PDF |
| `diagramm.py` | Diagramme, gezeichnet mit `QPainter` ohne Zusatzbibliothek |

**Vorgänge**

| Datei | Zweck |
| --- | --- |
| `vorgang_dialog.py` | Vorgang als Widget, als eigenes Fenster und als Panel „Vorgang“ |
| `vorgang_journal.py` | Vorgangsjournal über alle Vorgänge mit Integritätsprüfung; nicht modal |
| `vorgang_auszug.py` | Vorgangsauszug als PDF |
| `begruendung.py` | Begründung einholen, wenn der Aktionskatalog sie verlangt |

**Datenaustausch**

| Datei | Zweck |
| --- | --- |
| `excel_import_dialog.py` | Import-Assistent für XLSX, ODS und CSV |
| `geopackage_transfer_dialog.py` | GeoPackage-Sicherung und Übertragung |

**Stammdaten und System**

| Datei | Zweck |
| --- | --- |
| `stammdaten_dialog.py` | Dialog „Stammdaten“ mit Basisklasse und zehn Seiten |
| `vertragstext_stammdaten.py` | Stammdaten-Seiten „Vertragsvorlagen“ und „Textbausteine“ |
| `kartenkopie_seite.py` | Stammdaten-Seite „Kartenkopie“ |
| `namensregeln_seite.py` | Stammdaten-Seite „Namenserkennung“ |
| `vorgang_seite.py` | Stammdaten-Seite „Vorgänge“ |
| `db_connection_dialog.py` | Datenbankverbindung prüfen und speichern |
| `info_dialog.py` | Dialog „Über die Pachtverwaltung“ mit Version, Mitwirkenden, Lizenz (Angemessene rechtliche Hinweise nach GPL-3.0 § 0, mit Links auf LICENSE, NOTICE und THIRD-PARTY-NOTICES.md) und Systemangaben |
| `hilfe_fenster.py` | Hilfefenster und Hinweis „Was ist neu“ |

Jeder Dialog baut in seinem Konstruktor mit `hilfe_einbauen()` den Knopf „Hilfe“ ein. Ein Test prüft das für alle Unterklassen von `QDialog` und `QWizard` in `ui/` (`tests/test_db_workflows.py`, Klasse `TestStaticStructureAndSyntax`).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.7 Eingebaute Hilfe

Das Plugin zeigt das Handbuch als Hilfe an. Quelle ist Kapitel 5 dieser Dokumentation, die Datei `docs/05-plugin-bedienung.md` im Kern. Das Plugin liest sie aus dem Submodul `kern/`. `core/hilfe.py` findet darin Abschnitte, `ui/hilfe_fenster.py` zeigt sie an.

| Konstante in `core/hilfe.py` | Wert | Bedeutung |
| --- | --- | --- |
| `HANDBUCH` | `kern/docs/05-plugin-bedienung.md` | Datei des Handbuchs |
| `CHANGELOG` | `CHANGELOG.md` | Datei für „Was ist neu“ |

Beide Pfade sind relativ zu einem Basisverzeichnis. `hilfe_verzeichnis()` sucht es zuerst in `kommunal_pacht/hilfe/` (Plugin-Paket), dann im Wurzelverzeichnis des Repositories (Entwicklung). Bildpfade im Handbuch sind relativ zum Verzeichnis des Handbuchs, also `kern/docs/` (`handbuch_verzeichnis()`).

### Steuermarken

Eine Steuermarke steht als HTML-Kommentar direkt vor einer Überschrift des Handbuchs:

```markdown
<!-- hilfe: pachtflaeche-beenden -->
### Pachtfläche beenden, wieder aktivieren oder endgültig löschen
```

| Regel | Beleg |
| --- | --- |
| Die Kennung besteht aus Kleinbuchstaben, Ziffern und Bindestrichen. | `core/hilfe.py`, `MARKER` |
| Die Marke gilt für die nächste Überschrift. Leerzeilen dazwischen sind erlaubt. | `core/hilfe.py`, `ueberschriften()` |
| Der Abschnitt reicht bis zur nächsten Überschrift derselben oder einer höheren Ebene. Unterabschnitte gehören dazu. | `core/hilfe.py`, `_abschnitt_ab()` |
| In Codeblöcken gelten weder Marken noch Überschriften. | `core/hilfe.py`, `_zeilen_ohne_code()` |
| Jede Kennung im Code hat eine Marke im Handbuch, und jede Marke wird im Code verwendet. Keine Marke kommt doppelt vor. | `tests/test_db_workflows.py`, Klasse `TestStaticStructureAndSyntax` |

Der Code verwendet eine Kennung an drei Stellen:

| Stelle | Aufruf | Wirkung |
| --- | --- | --- |
| Panel | Klassenattribut `hilfe_id` | Der Knopf „?“ der Reiterleiste öffnet den Abschnitt zum aktiven Reiter. |
| Dialog | `hilfe_einbauen(self, "kennung")` | Knopf „Hilfe“ und Taste F1 öffnen den Abschnitt. |
| beliebig | `zeige_hilfe(parent, "kennung")` | öffnet den Abschnitt direkt |

### Hilfefenster

| Funktion in `ui/hilfe_fenster.py` | Aufgabe |
| --- | --- |
| `zeige_hilfe(parent, hilfe_id)` | Abschnitt zu einer Steuermarke zeigen |
| `zeige_handbuch(parent)` | das ganze Handbuch zeigen |
| `zeige_neuigkeiten(parent)` | Abschnitt des Changelogs zur installierten Version zeigen |
| `hilfe_einbauen(dialog, hilfe_id)` | Knopf „Hilfe“ und Taste F1 in einen Dialog einbauen |
| `neuigkeiten_hinweis(bar, parent)` | Hinweis in der Meldungsleiste, einmal je Version |
| `schliesse_hilfe()` | Fenster schließen und Hinweis entfernen; läuft beim Entladen des Plugins |

Es gibt ein gemeinsames Hilfefenster je Sitzung. Es ist nicht modal und bleibt bei der Arbeit offen. Ist ein modaler Dialog offen, hängt das Fenster an diesem Dialog, damit es bedienbar bleibt. Links auf Sprungmarken wechseln zum Abschnitt der Überschrift. Links mit `http`, `https` oder `mailto` öffnet das Standardprogramm. Andere Links führt das Fenster nicht aus und meldet, dass das Ziel in der Hilfe nicht enthalten ist. Bilder zeigt das Fenster höchstens in Fensterbreite.

### „Was ist neu“

`neuigkeiten_hinweis()` vergleicht die Version aus `metadata.txt` mit dem Schlüssel `kommunal_pacht/hilfe/version_gesehen`. Weicht sie ab, erscheint in der Meldungsleiste ein Hinweis mit dem Knopf „Handbuch …“. Den Knopf „Was ist neu …“ zeigt er nur, wenn der Changelog einen Abschnitt zur Version enthält. `neuigkeiten()` in `core/hilfe.py` findet diesen Abschnitt an einer Überschrift der Ebene 2, die mit der Versionsnummer beginnt.

### Wie das Handbuch ins Paket kommt

`scripts/package_plugin.py` legt das Handbuch, den Changelog und alle im Handbuch eingebundenen Bilder unter `kommunal_pacht/hilfe/` ins Plugin-Paket, mit denselben relativen Pfaden wie im Repository (`hilfe/kern/docs/05-plugin-bedienung.md`, `hilfe/kern/docs/bilder/…`, `hilfe/CHANGELOG.md`). Die Liste der Bilder liefert `bildpfade()` in `core/hilfe.py`. Fehlt eine dieser Dateien, bricht der Paketbau ab.

Die Bildschirmfotos des Handbuchs erzeugt `scripts/generate_manual.py` nach `kern/docs/bilder/`. Neue oder geänderte Bilder gehen deshalb über einen Pull Request im Kern. Der Aufruf `make handbuch` startet dafür einen vorübergehenden Datenbank-Container mit dem Demobestand und entfernt ihn danach. Der Generator bricht ab, wenn die verbundene Datenbank nicht ausschließlich den Demobestand „Musterstadt“ enthält (`pruefe_demobestand()`).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.8 Icons

Alle Funktionen und Reiter und das Plugin-Icon verwenden ein eigenes Icon-Set mit dem Namen „Feldlinie“. Ein Skript erzeugt es vollständig.

| Thema | Angabe | Beleg |
| --- | --- | --- |
| Generator | `scripts/iconsets/generate_iconsets.py` | – |
| Sets | Der Generator kennt fünf Sets: `A_flurstueck`, `B_feldlinie`, `C_parzelle`, `D_siegel`, `E_feldmark`. Das Plugin verwendet `B_feldlinie`. | `generate_iconsets.py`, `STYLES` |
| Anzahl | 55 Icons | `generate_iconsets.py`, `ICONS`; `tests/test_ui_smoke.py` |
| Ablage | `qgis_plugin/kommunal_pacht/icons/<name>.svg` | `ui/framework/actions.py`, `ICON_DIR` |
| Plugin-Icon | `icon.svg` ist das Motiv `app`. | `generate_iconsets.py`, `install()` |
| Format | SVG 64 × 64, verträglich mit SVG Tiny 1.2 für QtSvg | `generate_iconsets.py` |

Gestaltung von „Feldlinie“:

- Linien-Icons ohne Träger mit rundem Strich in Grün (`#2f8a43`), Flächen in Lime (`#a4de02`).
- Wiederkehrendes Zeichen: das unregelmäßige Flurstück mit der gestrichelten gelben Flurstücksgrenze.
- Abzeichen für Tätigkeiten, zum Beispiel Plus (neu), Stift (bearbeiten), Haken (aktiv), Pfeile (speichern, öffnen, importieren, tauschen, zusammenführen), Zahnrad und Synchronisieren.

Funktionen und Panels nennen nur den Namen ohne Endung, zum Beispiel `"vertrag_neu"` oder `icon_name = "tab_dokumente"`.

### Neues Icon hinzufügen

1. In `generate_iconsets.py` im Wörterbuch `ICONS` einen Eintrag ergänzen: `"name": (Titel, Funktion, Elemente, Abzeichen)`. Die Elemente entstehen aus den vorhandenen Bausteinen wie `doc()`, `contract()`, `parcel()`, `person()` und `magnifier()`. Rollen wie `"o"` (Linie), `"s"` (Fläche mit Kontur) oder `"a"` (gestrichelte Grenze) bestimmen das Aussehen.
2. Vorschau aller Sets erzeugen und prüfen. Die Vorschau ist nicht versioniert.

   ```bash
   python3 scripts/iconsets/generate_iconsets.py      # schreibt scripts/iconsets/vorschau.html
   ```

3. Das Set ins Plugin übernehmen.

   ```bash
   python3 scripts/iconsets/generate_iconsets.py --install B_feldlinie
   ```

4. Im Test `test_01b_eigene_icons_feldlinie` (`tests/test_ui_smoke.py`) die erwartete Anzahl anpassen.

Derselbe Test prüft, dass jedes Icon ein gültiges SVG ist und dass jede Funktion und jeder Reiter ein Icon hat. Ausgenommen sind die Funktionen `reset_layout` und `focus_search`.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.9 Paket bauen

### Plugin-Paket

```bash
make vendor-ocr                                   # mitgelieferte Komponenten bereitstellen
make package                                      # dist/kommunal_pacht-<version>.zip und .sha256
make release                                      # dasselbe, nur auf dem Tag v<version> ohne Änderungen
```

`make package` ruft `scripts/package_plugin.py` auf. Das Skript liest die Version aus `metadata.txt` und schreibt das ZIP nach `dist/`, daneben `<zip>.sha256` mit der SHA-256-Prüfsumme. `make release` (`--release`) baut nur, wenn Plugin und Kern keine nicht eingecheckten Änderungen haben und `HEAD` auf dem Tag `v<version>` steht.

| Pfad im ZIP | Inhalt | Quelle |
| --- | --- | --- |
| `kommunal_pacht/` | die in Git versionierten Dateien des Plugins | `qgis_plugin/kommunal_pacht/` |
| `kommunal_pacht/_kern/pachtkern/` | die in Git versionierten Dateien des Kerns mit Init-Skripten und Paketdaten, ohne den Demobestand `schema/demo/` | `kern/pachtkern/` |
| `kommunal_pacht/vendor/` | mitgelieferte Komponenten, soweit sie bereitgestellt sind, mit ihren Prüfsummenlisten `SHA256SUMS` | `qgis_plugin/kommunal_pacht/vendor/` |
| `kommunal_pacht/hilfe/` | Handbuch, Changelog und die eingebundenen Bilder | Wurzelverzeichnis und `docs/` |
| `kommunal_pacht/LICENSE`, `NOTICE`, `THIRD-PARTY-NOTICES.md` | Lizenz (GPL-3.0-or-later), Urheber und Ursprung, Komponenten Dritter | Wurzelverzeichnis |
| `kommunal_pacht/_kern/LICENSE`, `_kern/NOTICE` | Lizenz (Apache-2.0) und Hinweise des Kerns | `kern/` |

Das Skript nimmt aus Plugin und Kern nur Dateien, die `git ls-files` nennt; lokale, nicht versionierte Dateien bleiben draußen, ebenso `__pycache__` sowie Dateien mit den Endungen `.pyc` und `.pyo`. Fehlt eine versionierte Datei, bricht es ab. Mitgelieferte Komponenten übernimmt es nur, wie sie in ihrer Prüfsummenliste `SHA256SUMS` stehen; fehlt die Liste, fehlt eine Datei oder stimmt eine Prüfsumme nicht, bricht es ab. Fehlt eine Lizenz- oder Hinweisdatei, bricht es ebenfalls ab: GPL-3.0 und Apache-2.0 verlangen sie bei jeder Weitergabe. Am Ende meldet es Größe, Stand des Kerns, die Lizenzdateien und die Zahl der Hilfe-Dateien. Fehlen pypdfium2 oder Tesseract für Windows, nennt die Meldung das als „FEHLT“; das Paket entsteht trotzdem.

QGIS installiert das ZIP über „Erweiterungen verwalten → Aus ZIP installieren“. Die Einrichtung an den Arbeitsplätzen und der Release-Ablauf stehen in Kapitel 7.

### Mitgelieferte Komponenten

Die Texterkennung für eingescannte Verträge läuft nur lokal. Die Komponenten dafür liegen nicht im Repository. `scripts/vendor_ocr.py` stellt sie vor dem Paketbau bereit.

| Verzeichnis in `vendor/` | Inhalt | Lizenz | Erzeugen |
| --- | --- | --- | --- |
| `python/win_amd64/`, `python/linux_x86_64/` | pypdfium2 5.15.2: Textebene und Seitenbilder von PDF-Dateien | Apache-2.0 oder BSD-3-Clause, dazu die Lizenzen der Bibliotheken in PDFium | `make vendor-ocr` |
| `tesseract/win64/` | Tesseract OCR für Windows mit den Sprachmodellen `deu`, `eng`, `osd` | Apache-2.0 | `make vendor-ocr TESSERACT_WIN="<Pfad>"` |

| Schritt | Verhalten von `scripts/vendor_ocr.py` |
| --- | --- |
| pypdfium2 | lädt die beiden Wheels von PyPI über feste Adressen, prüft die SHA-256-Prüfsumme und entpackt die Pakete `pypdfium2`, `pypdfium2_raw` und `pypdfium2_cfg` samt Lizenzdateien, nicht das Kommandozeilenwerkzeug. Stimmt die Prüfsumme nicht, bricht das Skript ab. |
| Tesseract für Windows | übernimmt aus einer vorhandenen Installation `tesseract.exe`, die DLLs, die Lizenzdateien, die drei Sprachmodelle und `tessdata/configs`. Das Verzeichnis muss `tesseract.exe` und `tessdata/deu.traineddata` enthalten. Gibt die Prüfsumme von `tesseract.exe` aus. |
| Prüfsummenliste | schreibt in jedes Zielverzeichnis `SHA256SUMS` (Format von `sha256sum`); `make package` prüft sie |
| `--anforderungen` | gibt pypdfium2 mit Version und Prüfsummen als Anforderungsdatei aus; die CI installiert und prüft damit dieselbe Fassung |

Tesseract für Windows bereitstellen:

1. Auf einem Windows-Rechner den Tesseract-Installer der UB Mannheim ausführen und dabei die Sprache „German“ auswählen.
2. Das Installationsverzeichnis auf den Build-Rechner kopieren.
3. `make vendor-ocr TESSERACT_WIN=/pfad/zu/Tesseract-OCR` ausführen.

Unter Linux liefert das Plugin Tesseract nicht mit. Es verwendet ein installiertes Systemprogramm (Kapitel 7).

Das Plugin arbeitet auch ohne die mitgelieferten Komponenten. Der Kern nimmt je Aufgabe das erste verfügbare Werkzeug (C / `pachtkern/pdf_lesen.py`):

| Aufgabe | Reihenfolge der Werkzeuge |
| --- | --- |
| Textebene lesen | pypdfium2, dann `pdftotext` |
| Seitenbild erzeugen | pypdfium2, dann der PDF-Treiber von GDAL aus QGIS |
| Text erkennen | Tesseract: zuerst der Pfad aus der Umgebungsvariable `KOMMUNAL_PACHT_TESSERACT` (nur absolut), dann unter Windows `vendor/tesseract/win64/`, dann ein Programm `tesseract` im Suchpfad |

Programme im Suchpfad (`tesseract`, `pdftotext`, `pdfinfo`) sucht `pdf_lesen.programm()` nur in absoluten Verzeichnissen von `PATH`, unter Windows nur als `.exe`. Anders als `shutil.which` und die Programmsuche von Windows nimmt sie nie das Arbeitsverzeichnis; dort könnte ein Ordner mit fremden Dateien liegen (Q #451).

Fehlt Tesseract, lassen sich Scans weiter einlesen und zuordnen. Die Vertragsdaten trägt der Anwender dann von Hand ein. Den Stand am Arbeitsplatz zeigt die Stammdaten-Seite „Texterkennung“.

### Referenzbilder für die Web-Anwendung

| Skript | Aufruf | Ergebnis |
| --- | --- | --- |
| `scripts/lageplan_referenz.py` | `make lageplan-referenz` | Lagepläne des Demobestands als PNG und `lageplan.json` |
| `scripts/vertragstext_referenz.py` | `python3 scripts/vertragstext_referenz.py` | Vertragstexte aller Vertragsarten als PDF |
| `scripts/nas_vergleich.py` | `python3 scripts/nas_vergleich.py <datei>` | Vergleichswerte der GML-Umwandlung des Kerns mit GDAL; liest nur die Datei |

Die beiden ersten Skripte schreiben nach `server/tests/referenz/` im Klon von Pachtverwaltung-Web. Den Ort gibt die Umgebungsvariable `PACHT_WEB_REPO` vor, sonst gilt das Nachbarverzeichnis `Pachtverwaltung-Web` (Kapitel 1.4). `scripts/lageplan_referenz.py` bricht ab, wenn die Datenbank nicht nur den Demobestand enthält.

> [!NOTE]
> `scripts/vertragstext_referenz.py` importiert das Modul `vertragstext_muster` aus `server/tests/` des eigenen Repositories. Das Modul liegt aber in `server/tests/` von Pachtverwaltung-Web. Das Skript läuft deshalb nur, wenn dieses Verzeichnis im Python-Suchpfad steht.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 6.10 Entwickeln und Testen

### Entwicklungsumgebung

`make install-plugin` verlinkt `qgis_plugin/kommunal_pacht` in das Plugin-Verzeichnis des QGIS-Profils (`QGIS_PLUGIN_DIR`). QGIS lädt das Plugin dann direkt aus dem Repository, und der Kern kommt aus `kern/`. `make uninstall-plugin` entfernt die Verknüpfung. Die Datenbank für die Entwicklung und die übrigen Ziele des `Makefile` stehen in Kapitel 7.

### Testarten und Aufruf

```bash
make test                                                          # alle Tests des Plugins, ausführlich
PYTHONPATH=kern python3 -m unittest tests.test_db_workflows        # ein Testmodul
make kern-test                                                     # Tests des Kerns ohne QGIS (Kapitel 2.6)
```

`make test` führt `python3 -m unittest discover -s tests -v` mit `PYTHONPATH=kern` aus. Die Tests brauchen die Python-Bindungen von QGIS und `psycopg2`. Die Tests der Oberfläche laufen ohne Bildschirm; `tests/test_ui_smoke.py` setzt dafür `QT_QPA_PLATFORM=offscreen`.

| Testklasse | Datei | Prüft | Datenbank |
| --- | --- | --- | --- |
| `TestStaticStructureAndSyntax` | `test_db_workflows.py` | Init-Skripte, Gleichstand von Init-Skript und Laufzeit-DDL, Versionsmarken, Syntax aller Plugin-Module, Parser für Excel-Import und Vertragsscan, Blattplanung des Lageplans, Kennzahlen, Hilfe und Paket, Links der Dokumentation, CSV-Export ohne Formeln, keine Ortsangaben außerhalb des Demobestands | nein |
| `TestLivePostGISWorkflows` | `test_db_workflows.py` | Verschnitt, Fortführung, Kartenfilter, GeoPackage, Dokumente und Versionen, Vertragsscan, Zusammenführen, Pachtflächen, Gliederung, Aufgaben, Statistik, Vorgänge, Pächter-Paket, Doubletten, Parallelbetrieb, Rechte eines Arbeitsplatzes | ja |
| `UiSmokeTest` | `test_ui_smoke.py` | Werkzeugleiste, Menü, Docks, Signalfluss, Modi, Dialoge, Icons | ja |
| `TeilflaecheTeilenTest` | `test_teilflaeche_teilen.py` | `pachtkern.teilflaeche_teilen` (PostGIS) liefert dieselben Teile wie `core/teilflaeche_geometrie.py` (QGIS) | ja, nur lesend |
| `RaeumlicheAbfrageReferenz` | `test_raeumliche_abfrage_referenz.py` | `core/raeumliche_abfrage.py` liefert dieselben Treffer wie die Web-Anwendung; Referenz in `tests/referenz/raeumliche_abfrage.json` | nein |
| `GmlGeometrieTest` | `test_nas_geometrie.py` | GML-Umwandlung des Kerns gegen GDAL | nein |
| `DateiOeffnenTest` | `test_datei_oeffnen.py` | `core/datei_oeffnen.py`: erlaubte Dateitypen, Pfadprüfung, Kopie | nein |

`TestLivePostGISWorkflows` und `TeilflaecheTeilenTest` werden übersprungen, wenn die Datenbank nicht erreichbar ist.

Die Tests zum Vertragsscan nutzen Texte aus `tests/fixtures/vertragsscan/` und erzeugen daraus PDF-Dateien mit `tests/vertragsscan_pdf.py`: mit Textebene oder als reines Seitenbild. Den Pfad zu Tesseract gibt bei Bedarf `KOMMUNAL_PACHT_TESSERACT` vor.

Die Testmodule setzen `KOMMUNAL_PACHT_VORGANG=aus`. Damit erzeugen Testdaten keine Vorgänge; Tests zu Vorgängen schalten die Erfassung gezielt ein.

Die CI führt `make test` gegen eine Datenbank aus dem Basisschema des Kerns aus und prüft, ob sich alle Module des gebauten Pakets in QGIS laden lassen (Kapitel 7).

### Testkopie der Datenbank

Die Tests mit Datenbank laufen nie gegen die Arbeitsdatenbank. Sie laufen gegen eine Kopie auf demselben Server. Das stellt `tests/testdatenbank.py` sicher. So bleiben Kennungen, Zeitstempel und Inhalte der Arbeitsdatenbank unberührt, auch bei Tests, die eine GeoPackage-Sicherung wiederherstellen.

| Schritt | Verhalten | Funktion |
| --- | --- | --- |
| Name | Die Kopie heißt wie die Quelle mit der Endung `_testlauf`. | `bereitstellen()` |
| Umlenken | `POSTGRES_DB` zeigt ab dem Aufruf auf die Kopie, auch wenn das Anlegen scheitert. Die Variable `KOMMUNAL_PACHT_TESTKOPIE` merkt sich den Namen. | `bereitstellen()` |
| Kopieren, erster Weg | `CREATE DATABASE … TEMPLATE <Quelle>`. Das gelingt nur, wenn niemand mit der Quelle verbunden ist. | `bereitstellen()` |
| Kopieren, zweiter Weg | Ist die Quelle in Benutzung, zum Beispiel durch QGIS, kopiert der Server selbst mit `pg_dump` und `psql` über `COPY … TO PROGRAM`. Dafür braucht die Testanmeldung Superuser-Rechte oder die Rolle `pg_execute_server_program`. | `bereitstellen()` |
| Testbestand | In die Kopie kommen zwölf freie, aneinandergrenzende Flurstücke der Kommune (Flur 9, Nummern 901 bis 912, je 120 m × 100 m) und ein einzelnes Flurstück in 2 km Abstand mit erfundenem privatem Eigentümer (`FERNES_FLURSTUECK`). | `_testbestand_ergaenzen()` |
| Rechte | Die Kopie erhält Rollen und Rechte aus dem Rechte-Skript des Kerns. | `_rechte_erneuern()` |
| Schutz | Jede Testklasse mit Datenbank ruft `pruefen()` auf. Zeigt die Verbindung nicht auf die Kopie, werden die Tests übersprungen. | `pruefen()` |
| Aufräumen | Am Ende des Testlaufs wird die Kopie entfernt. | `_entfernen()` |

Der eigene Testbestand hat einen Grund: Im Demobestand des Kerns sind alle Flurstücke verpachtet. Viele Tests brauchen freie, große und aneinandergrenzende Flurstücke. Mit dem Testbestand laufen die Tests gegen jeden Ausgangsbestand gleich. Die Quelle bleibt unverändert.

### Regeln für Tests mit Datenbank

Die Kopie enthält den Bestand der Quelle, und alle Tests eines Laufs teilen sie.

| Regel | Grund |
| --- | --- |
| Eigene Testdaten anlegen und in `finally` wieder entfernen, mit eindeutigen Kennungen wie `MERGE-…` oder `SCANTEST-…`. | Tests beeinflussen einander nicht. |
| Nur Verträge ohne Dokumente verwenden. | Ein neu erzeugter Lageplan ersetzt die Lagepläne des Vertrags. Die Dokumentablage im Dateisystem teilt die Kopie mit der Arbeitsdatenbank. |
| Einstellungen vorher lesen und hinterher wiederherstellen, zum Beispiel Dokumentablage oder Zusatzlayer des Lageplans. | Der nächste Test findet den Ausgangszustand vor. |
| Tests zur GeoPackage-Wiederherstellung spielen den zuvor exportierten Stand zurück. | Kennungen und Anlagezeiten bleiben erhalten; die Kennungen von Dokumenten können sich ändern. |

### Programmierregeln

Neuer Code folgt dem Stil der umgebenden Dateien.

**Sprache und Benennung**

| Regel | Beispiel |
| --- | --- |
| Fachliches heißt wie im Fachbereich, auf Deutsch: Module, Klassen, Funktionen, Variablen. | `vertrag`, `pacht_flaeche`, `lese_zusatzlayer` |
| Umlaute in Bezeichnern sind umschrieben. Einzige Ausnahme ist die Spalte `vertrag.vorgänger_vertrag_id`. | `ae`, `oe`, `ue`, `ss` |
| Das technische Gerüst darf englisch sein, wenn es den Gewohnheiten von Qt und QGIS folgt. | `refresh`, `set_data_mode`, `panel_id` |
| Docstrings, Kommentare, Texte der Oberfläche und Fehlermeldungen sind deutsch. | – |
| Tabellen und Spalten der Datenbank stehen in `snake_case`. Fachdaten liegen im Schema `pacht`. | – |

**Python**

| Regel | Anmerkung |
| --- | --- |
| Typangaben wie `dict \| None` und `list[str]`, f-Strings, `pathlib`. | Der Kern verlangt Python ab 3.10 (Kapitel 1.6). |
| Zeilen bis etwa 120 Zeichen. | – |
| Jedes Modul hat einen Docstring, der seinen Zweck nennt. | – |
| Keine Python-Abhängigkeiten außer denen, die QGIS mitbringt: Qt, GDAL, psycopg2, numpy. | pypdfium2 wird wahlweise mitgeliefert. Der Code muss ohne es arbeiten. |
| Logik, die ohne QGIS auskommt, gehört in den Kern. | Ein Test des Kerns verbietet dort QGIS und Qt (Kapitel 1.2). |
| `core/` enthält keine Fenster und Dialoge. Es nutzt QGIS und Qt nur für Layer, Layout, Textsatz und Geometrie. | – |
| `except Exception` nur an den Grenzen zur Oberfläche, mit `# noqa: BLE001` und einer verständlichen Meldung. | – |
| CSV-Dateien schreibt das Plugin nur über `pachtkern.csv_sicher`. | Test `test_csv_exporte_ohne_formeln` |

**SQL und Datenbank**

| Regel | Anmerkung |
| --- | --- |
| SQL immer mit Parametern (`%s`, `%(name)s`). Werte nie in den SQL-Text einsetzen. | Einzige Ausnahme sind die gespeicherten Ausdrücke des Kartenfilters; dort ist `%` für psycopg2 zu maskieren. |
| Änderungen in mehreren Schritten laufen in einer Transaktion: `with db.get_cursor(commit=True)`. | Dabei geschriebene Dateien bei einem Fehler wieder entfernen. Alte Dateien erst nach dem Commit löschen. |
| Fachregeln, die für alle Werkzeuge gelten, gehören in Trigger und Funktionen der Datenbank. | Fläche, Pachtzins, Verschnitt (Kapitel 2.1) |
| Neue Tabellen und Spalten stehen im Init-Skript und in der Laufzeit-DDL des Kerns. | Regeln und Versionsmarken in Kapitel 2.3; die Tests des Plugins prüfen den Gleichstand. |

**Oberfläche**

| Regel | Verweis |
| --- | --- |
| Neue Funktionen legt der Controller als `QAction` an. Werkzeugleiste, Menü und Panel-Leisten verwenden sie gemeinsam. | Abschnitt 6.3 |
| Neue Anzeigen sind Panels. Panels sprechen nur über Signale des `AppContext` miteinander. | Abschnitt 6.3 |
| Tabellen sind `ConfigurableTable`. Datensätze hängen als `payloads` an den Zeilen. | Abschnitt 6.3 |
| Jeder Dialog baut die Hilfe ein. | Abschnitt 6.7 |
| Icons kommen aus dem Set „Feldlinie“. | Abschnitt 6.8 |

**Datenschutz**

Echte Katasterdaten, Pächterdaten und Vertragsscans gehören nicht ins Repository, auch nicht in Tests, Testdaten oder Screenshots. Beispiele nutzen den Demobestand „Musterstadt“ oder frei erfundene Daten. Ein Test durchsucht die versionierten Dateien nach Ortsangaben außerhalb des Demobestands (`test_keine_ortsangaben_der_pilotkommune`).

### Vom Anliegen zur Änderung

1. **Anliegen anlegen** mit der passenden Vorlage: „Neue Anforderung“ (Label `type: requirement`), „Verbesserung vorschlagen“ (`type: improvement`) oder „Fehler melden“ (`type: bug`). Ein Label `priority: …` ist möglich (`.github/ISSUE_TEMPLATE/`).
2. **Offene Fragen im Anliegen klären.** Entscheidungen stehen dort in einem Abschnitt „Entscheidungen“.
3. **Branch von `dev` anlegen:** `feature/issue-NN-kurzbeschreibung`, `fix/…` oder `docs/…`.
4. **Umsetzen** nach den Programmierregeln, mit Tests. Der Betreff eines Commits ist deutsch, sein Text erklärt das Warum.
5. **Pull Request nach `dev` stellen.** Er nennt Inhalt, Tests und offene Punkte und enthält die Definition of Done (`.github/pull_request_template.md`).
6. Der Weg von `dev` über `test` nach `main` steht in Kapitel 1.6, der Release-Ablauf in Kapitel 7.

### Definition of Done

Ein Pull Request ist fertig, wenn alle Punkte erfüllt sind:

| Nr. | Punkt |
| --- | --- |
| 1 | Die Tests laufen ohne Fehler (`make test`). Neue Funktionen haben eigene Tests. |
| 2 | Änderungen an der Datenbank stehen im Init-Skript und in der Laufzeit-DDL. |
| 3 | Die Dokumentation ist angepasst: das Handbuch bei geänderten Abläufen und die betroffenen Kapitel dieser Dokumentation. |
| 4 | Bei Änderungen an der Oberfläche ist das Plugin in QGIS ausprobiert, und die betroffenen Screenshots sind neu erzeugt (`make handbuch`). |
| 5 | Die betroffenen Kapitel dieser Dokumentation sind im Kern angepasst. Dessen Test `tests/test_doku.py` prüft Links, Sprungmarken und Bilder. |
| 6 | Der Pull Request enthält keine echten personenbezogenen Daten und keine Katasterdaten. |
