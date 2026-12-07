# 2 Kern

Der Kern ist das Python-Paket `pachtkern` im Repository Pachtverwaltung-Core. Er enthält die Fachdienste, das Datenbankschema und die Schema-Aktualisierung. Web-Anwendung und Plugin nutzen ihn als Bibliothek.

Dieses Kapitel beschreibt die Fachregeln, das Datenmodell, die Pflege des Schemas, die Module und die Schnittstellen des Kerns. Rollen und Rechte stehen in Kapitel 8, die Konfiguration steht in Kapitel 7.

## 2.1 Fachregeln

Die Fachregeln setzt die Datenbank durch. Sie gelten für jede Änderung, auch für Importe und für das Bearbeiten mit QGIS-Werkzeugen.

| Regel | Inhalt | Beleg |
| --- | --- | --- |
| Fläche | Die Fläche eines Pachtloses (`flaeche_gis_m2`) berechnet die Datenbank aus der Geometrie, gerundet auf zwei Stellen. | `04_triggers_spatial.sql` |
| Berechnungsfläche | Ist eine Vertragsfläche (`flaeche_vertrag_m2`) eingetragen, rechnet der Pachtzins mit ihr, sonst mit der Fläche aus der Geometrie. | `04_triggers_spatial.sql` |
| Pachtzins je Pachtlos | Modus `HEKTARPREIS`: Fläche in Hektar mal Preis. Modus `QM_PREIS`: Fläche in Quadratmetern mal Preis. Modus `PAUSCHAL`: der Preis selbst. | `04_triggers_spatial.sql` |
| Pauschalpacht am Vertrag | Hat der Vertrag eine Pauschalpacht (`pachtzins_pauschal_eur`), hat sie Vorrang vor der Summe der Pachtlose. | `03_schema_pacht.sql` |
| Verschnitt | Nach jeder Änderung der Geometrie verschneidet die Datenbank das Pachtlos mit den aktuellen Flurstücken und schreibt die Flurstücksbezüge neu. Historische Bezüge bleiben erhalten. | `04_triggers_spatial.sql` |
| Splitter | Schnittflächen unter 0,5 m² zählen nicht als Flurstücksbezug. So erzeugen Ungenauigkeiten beim Zeichnen keine falschen Nachbarflurstücke. | `04_triggers_spatial.sql` |
| Teilflächenbezug | Deckt ein Pachtlos weniger als 98 % eines Flurstücks ab, ist der Bezug ein Teilflächenbezug. | `04_triggers_spatial.sql` |
| Flurstücksgliederung | Die aktiven Teilflächen eines geteilten Flurstücks überdecken es lückenlos und ohne Überlappung. Eine Teilfläche ist verpachtet oder unverpachtet. Ein Trigger gleicht die Gliederung nach jeder Änderung an Pachtflächen ab. | `13_flurstuecksgliederung.sql` |
| Doppelverpachtung | Überlappen zwei aktive Pachtlose aktiver Verträge um mehr als 1 m², meldet die Datenbanksicht `v_doppelverpachtung_warnung` die Überlappung. | `05_fortfuehrung_engine.sql` |
| Katasterfortführung | Geht ein Flurstück unter (`endet` ist gesetzt), meldet die Datenbanksicht `v_alkis_fortfuehrung_konflikte` den Bezug. Die Übernahme setzt den alten Bezug auf `HISTORISCH_FORTGEFUEHRT` und verschneidet das Pachtlos mit den Nachfolgern. | `05_fortfuehrung_engine.sql` |
| Nachtrag | Ein Nachtrag ist ein eigener Vertrag, der auf seinen Vorgänger verweist. Aktuell ist die Version ohne Nachfolger. | `03_schema_pacht.sql` |
| Vertrag löschen | Die Anwendung löscht einen Vertrag nur, wenn keine Pachtflächen und keine Dokumente daran hängen und kein Nachtrag auf ihn verweist. Sie schreibt ein Löschprotokoll. Auf Ebene der Datenbank gehen beim Löschen eines Vertrags seine Pachtlose, Flurstücksbezüge, Einträge im Revisions-Log und Dokumente mit (`ON DELETE CASCADE`). | `vertrag_loeschen.py`, `03_schema_pacht.sql` |

Die genannten SQL-Dateien liegen in `pachtkern/schema/init/`, die Python-Datei in `pachtkern/`.

Feste Wertelisten:

| Feld | Werte |
| --- | --- |
| Rolle einer Partei | `PAECHTER`, `VERPAECHTER`, `BEWIRTSCHAFTER` |
| Status eines Vertrags | `ENTWURF`, `AKTIV`, `GEKUENDIGT`, `ABGELAUFEN`, `RUHEND` |
| Zahlungsweise | `JAEHRLICH`, `HALBJAEHRLICH`, `QUARTALSWEISE`, `MONATLICH` |
| Berechnungsmodus eines Pachtloses | `HEKTARPREIS`, `QM_PREIS`, `PAUSCHAL` |
| Status eines Flurstücksbezugs | `AKTIV`, `HISTORISCH_FORTGEFUEHRT`, `MANUELL_BEENDET` |

Vertragsarten und Nutzungsarten sind Kataloge und werden in den Stammdaten gepflegt (`vertragsart_katalog`, `nutzungsart_katalog`).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 2.2 Datenmodell

Die Datenbank hat zwei Schemas. `public` enthält den ALKIS-Bestand, `pacht` die Fachdaten. Die Verbindung entsteht über die Geometrie: Die Datenbank verschneidet jedes Pachtlos mit den Flurstücken und hält das Ergebnis mit einem Abbild des Flurstücks fest. Zwischen den Schemas gibt es keine Fremdschlüssel.

```mermaid
erDiagram
    partei ||--o{ vertrag : "Pächter"
    partei |o--o{ pacht_flaeche : "Bewirtschafter"
    vertrag |o--o{ vertrag : "Vorgänger (Nachtrag)"
    vertrag ||--o{ pacht_flaeche : "Pachtlose"
    nutzungsart_katalog ||--o{ pacht_flaeche : "Nutzungsart"
    pacht_flaeche ||--o{ pacht_flurstueck_ref : "Verschnitt"
    ax_flurstueck ||--o{ pacht_flurstueck_ref : "gml_id, ohne Fremdschlüssel"
    vertrag ||--o{ fortfuehrung_historie : "Revisions-Log"
    pacht_flaeche ||--o{ fortfuehrung_historie : ""
    vertrag ||--o{ dokument : "Dokumente"
    dokument_art ||--o{ dokument : "Art"
    vertrag |o--o{ aufgabe : "Aufgaben am Vertrag"
    aufgabe ||--o{ aufgabe_objekt : "Checkliste"
    aufgabe ||--o{ aufgabe_notiz : "Notizen"
    aufgabe |o--o{ aufgabe : "Serie"
    pacht_flaeche |o--o{ teilflaeche : "verpachtet"
    ax_flurstueck ||--o{ teilflaeche : "gml_id, ohne Fremdschlüssel"
    teilflaeche |o--o{ teilflaeche : "Herkunft"
```

### Tabellen im Schema `pacht`

| Tabelle | Inhalt | Init-Skript |
| --- | --- | --- |
| `partei` | Pächter, Bewirtschafter oder Verpächter. `partei_nr` ist eindeutig. | 03 |
| `vertrag` | Pachtvertrag. Er gehört zu genau einem Pächter. `vertragsnummer` ist eindeutig. | 03 |
| `pacht_flaeche` | Pachtlos mit eigener Geometrie vom Typ `MultiPolygon` in EPSG:25832, mit GiST-Index. | 03 |
| `pacht_flurstueck_ref` | Flurstücksbezug: Ergebnis des Verschnitts mit Anteil, Kennzeichen für Teilflächenbezug, Abbild der Flurstücksgeometrie und Gültigkeit von/bis. | 03 |
| `fortfuehrung_historie` | Revisions-Log der Pachtflächen. Ein Eintrag bleibt erhalten, wenn das Pachtlos gelöscht wird. | 03, 08, 10, 11 |
| `nutzungsart_katalog` | Nutzungsarten: Standard aus ALKIS und eigene Einträge. | 03, 16 |
| `alkis_filter_preset` | gespeicherte Kartenfilter. Maßgeblich sind die Regeln in `rules_json`; das SQL in `sql_subset` wird daraus erzeugt. | 03 |
| `einstellung` | Einstellungen als Schlüssel und Wert, darunter die Versionsmarken `schema.*`. | 07 |
| `ersteller` | Personen oder Dienststellen, die auf erzeugten Dokumenten stehen. Höchstens einer ist Standard. | 07 |
| `dokument_art` | Dokumentarten mit den Merkmalen „versioniert“ und „einzeln“. | 07 |
| `dokument` | Dokument eines Vertrags. Der Inhalt liegt in der Datenbank (`inhalt`) oder im Dateisystem (`dateipfad`). | 07, 23 |
| `teilflaeche` | dauerhafte Teilfläche eines geteilten Flurstücks. | 13 |
| `vertragsart_katalog` | Vertragsarten. | 14 |
| `textbaustein`, `textbaustein_version` | Textbausteine des Vertragstexts, versioniert. | 15 |
| `vertragsvorlage`, `vertragsvorlage_abschnitt` | Vertragsvorlagen je Vertragsart mit Abschnitten und Seitenlayout. | 15 |
| `vertragstext_entwurf` | Entwurf des Vertragstexts je Vertrag. | 15 |
| `aufgabe`, `aufgabe_objekt`, `aufgabe_notiz` | Aufgaben, ihre Checkliste und ihre Notizen. | 17 |
| `aufgabe_pruefliste` | gespeicherter Stand einer Dokumentprüfung an einer Aufgabe. | 21 |
| `statistik_stichtag` | Kennzahlen je Stichtag. | 18 |
| `statistik_auswertung` | eigene Auswertungen (Baukasten oder SQL). | 18 |
| `vertrag_kopie` | Herkunft kopierter Verträge und das Kennzeichen „Klon – noch zu prüfen“. | 19 |
| `vertrag_loeschung` | Löschprotokoll gelöschter Verträge. | 20 |
| `vorgang` | ein Vorgang je Vertrag, Pächter oder Flurstück. Er wird nie gelöscht. | 22 |
| `vorgang_aktion` | Aktionen eines Vorgangs in zeitlicher Folge. Nur Anfügen ist möglich. | 22 |
| `vorgang_aktionsart`, `vorgang_feld` | Katalog der Aktionsarten und lesbare Feldnamen. | 22 |
| `partei_keine_doublette` | Pächter-Paare, die als „keine Doublette“ markiert sind. | 24 |
| `erinnerung` | Altbestand. Die Aufgaben haben die Erinnerungen abgelöst und ihre Einträge übernommen. | 12 |

Die Spalten stehen in den Init-Skripten der genannten Nummer in `pachtkern/schema/init/`.

### Tabellen im Schema `public`

`ax_gemarkung`, `ax_buchungsblatt`, `ax_buchungsstelle`, `ax_person`, `ax_namensnummer`, `ax_flurstueck`, `ax_flurstueck_historie`, `ax_landwirtschaft`. Der Aufbau entspricht dem von NorBIT alkisimport (PostNAS). Das Init-Skript 02 legt die Tabellen an, wenn noch kein ALKIS-Bestand vorhanden ist.

### Objekte im Einzelnen

**Pachtlos.** Ein Pachtlos hat eine eigene Geometrie. Ist `auto_alkis_clip` gesetzt, schneidet die Datenbank sie beim Speichern auf die aktuellen Flurstücke zu. Ein beendetes Pachtlos (`aktiv` ist falsch) bleibt mit Beendet-Datum erhalten und zählt nirgends mehr mit.

**Aufgabe.** Eine Aufgabe ist frei, hängt an einem Vertrag oder hat eine Checkliste. Jede Zeile der Checkliste bezieht sich auf genau einen Vertrag, Pächter oder ein Pachtlos und lässt sich abhaken. Die Fälligkeit ist ein festes Datum, ein Abstand zum Pachtende oder zur Kündigungsfrist, oder sie fehlt. Der Status ist offen, in Arbeit, zurückgestellt, erledigt oder verworfen. Abgeschlossene Aufgaben bleiben mit Datum, Bearbeiter und Notiz erhalten. Bei einer Wiederholung entsteht beim Erledigen eine Folgeaufgabe.

**Dokument.** Es gibt drei Arten von Dokumentarten:

| Art | Verhalten | Beispiel |
| --- | --- | --- |
| ersetzend | Ein neues Dokument ersetzt das alte. | Lageplan |
| versioniert | Je Vertrag ist genau eine Version aktiv. | Vertragsscan, Vertragstext |
| einzeln | Beliebig viele je Vertrag, mit Titel, Datum und Bemerkung. | sonstige Dokumente |

Bei der Ablage `DB` muss `inhalt` gefüllt sein, bei der Ablage `DATEISYSTEM` der `dateipfad`. Ein eindeutiger Index (`uq_dokument_aktive_version`) lässt höchstens eine aktive Version je Vertrag und versionierter Art zu. `dateiname` enthält nur einen Dateinamen ohne Pfad.

**Revisions-Log.** `fortfuehrung_historie` kennt zehn Ereignisarten:

| Ereignisart | Bedeutung |
| --- | --- |
| `KATASTER_FORTFUEHRUNG` | Katasterfortführung übernommen |
| `NACHTRAG_FLAECHEN_AENDERUNG` | Flächenänderung durch Nachtrag |
| `TEILFLAECHE_ZUSCHNITT` | Geometrie eines Pachtloses geändert; der Eintrag enthält die alte Geometrie |
| `VERTRAG_ZUSAMMENFUEHRUNG` | Pachtlos aus einem zusammengeführten Vertrag übernommen |
| `PACHTFLAECHE_BEENDET` | Pachtlos beendet |
| `PACHTFLAECHE_REAKTIVIERT` | Pachtlos wieder aktiviert |
| `PACHTFLAECHE_GELOESCHT` | Pachtlos endgültig gelöscht |
| `ANGABEN_GEAENDERT` | Bezeichnung, Nutzungsart, Auflagen oder Preis geändert |
| `VERTRAG_GEWECHSELT` | Zuordnung zum Vertrag korrigiert; der Eintrag steht in beiden Verträgen |
| `WEITERVERPACHTET` | neues Pachtlos im Zielvertrag |

**Fachliche Einstellungen.** `pacht.einstellung` enthält neben den Schlüsseln mit Betriebsbezug (Kapitel 7, Abschnitt 7.5) diese fachlichen Schlüssel. Die Fachadministration pflegt sie in den Stammdaten.

| Schlüssel | Bedeutung | Vorgabe | Modul |
| --- | --- | --- | --- |
| `dokument.sonstige.vorschlaege` | Vorschläge für Bezeichnungen sonstiger Dokumente, JSON-Liste | Kündigung, Schriftwechsel, Beschluss, Protokoll, Foto, Bescheinigung | `dokumente.py` |
| `aufgabe.vorschlaege` | Vorschläge für Titel von Aufgaben, JSON-Liste | fünf Titel, z. B. „Pachtzins prüfen“ | `aufgaben.py` |
| `aufgabe.kategorien` | Kategorien von Aufgaben, JSON-Liste | Fristen, Kontrolle, Pachtzins, Verwaltung | `aufgaben.py` |
| `aufgabe.vorlauf_tage` | Vorlauf neuer Aufgaben in Tagen | 14 | `aufgaben.py` |
| `pachtzins.berechnung` | `VERTRAG`: Jahrespacht wie am Vertrag erfasst. `PACHTLOSE`: Summe der Pachtlose (Fläche × Preis); eine Pauschalpacht am Vertrag hat Vorrang. | `VERTRAG`, auch ohne Eintrag | `dokumente.py`, `repository.py` |
| `aufteilung.leere_lose` | Lose, die beim Aufteilen eines Flurstücks leer ausgehen: `beenden` oder `loeschen` | `beenden` | `dokumente.py` |
| `lageplan.zusatzlayer` | Namen der Zusatzlayer für den Lageplan, JSON-Liste | leer | `lageplan_daten.py` |
| `lageplan.inhalt` | Was der Lageplan umrandet: `PACHTFLAECHEN` oder `FLURSTUECKE` | `PACHTFLAECHEN` | `lageplan_daten.py` |
| `lageplan.uebersicht` | Übersichtsfenster unten links: `0` schaltet es ab | eingeschaltet | `lageplan_daten.py` |

### Trigger auf `pacht.pacht_flaeche`

| Trigger | Zeitpunkt | Wirkung | Init-Skript |
| --- | --- | --- | --- |
| `trg_pacht_flaeche_before_upsert` | vor Einfügen und Ändern | Geometrie reparieren, auf Wunsch zuschneiden, Fläche und Pachtzins berechnen, Änderungszeit setzen | 04 |
| `trg_pacht_flaeche_after_geom_change` | nach Einfügen und nach Änderung der Geometrie | Flurstücksbezüge neu berechnen (`fn_sync_flurstueck_refs`) | 04 |
| `trg_pacht_flaeche_geometrie_protokoll` | nach Änderung der Geometrie, nur wenn sie wirklich anders ist | Eintrag `TEILFLAECHE_ZUSCHNITT` im Revisions-Log mit alter Geometrie, Fläche vorher und nachher, Bearbeiter und Grund | 10 |
| `trg_pacht_flaeche_loesch_protokoll` | vor dem Löschen | Eintrag `PACHTFLAECHE_GELOESCHT` mit alter Geometrie, Fläche, Bearbeiter und Grund. Entfällt beim Löschen des ganzen Vertrags. | 11 |
| `trg_pacht_flaeche_gliederung` | nach Einfügen, Löschen und nach Änderung von Geometrie oder `aktiv` | Flurstücksgliederung der berührten Flurstücke abgleichen (`fn_gliederung_abgleichen`) | 13 |

### Funktionen

| Funktion | Aufgabe |
| --- | --- |
| `pacht.fn_create_pacht_flaeche_from_alkis(vertrag_id, los, nutzungsart, preis, gml_ids[], teilflaeche_wkt)` | legt ein Pachtlos aus ganzen Flurstücken an oder aus einer gezeichneten Fläche, die auf die Flurstücke zugeschnitten wird. Fehler bei leerer Geometrie oder unter 0,5 m². |
| `pacht.fn_sync_flurstueck_refs(pacht_flaeche_id, sliver_min_m2 = 0.5)` | verschneidet ein Pachtlos mit den aktuellen Flurstücken und schreibt die Flurstücksbezüge |
| `pacht.fn_resolve_alkis_fortfuehrung(pacht_flaeche_id, bearbeiter, bemerkung)` | übernimmt eine Katasterfortführung: alte Bezüge historisieren, neu verschneiden, Eintrag im Revisions-Log |
| `pacht.fn_gliederung_abgleichen(gml_id)` | gleicht die Gliederung eines Flurstücks ab und liefert die Anzahl der Teilflächen. Eine neue Lücke wird zur unverpachteten Teilfläche „TF n“. Bleibt nur eine Teilfläche, wird die Gliederung aufgelöst. |
| `pacht.fn_gliederung_uebernehmen()` | gleicht alle Flurstücke mit aktiven Pachtlosen ab |
| `pacht.fn_gliederung_pruefen(gml_id)` | liefert Anzahl, Flurstücksfläche, Summe, Überlappung und Lücke der Teilflächen in m² |
| `pacht.fn_ohne_splitter(geom, min_m2 = 0.5, breite_m = 0.05)` | entfernt Splitter: Flächen unter 0,5 m² oder schmaler als 10 cm |
| `public.fn_refresh_alkis_flurstueck_caches()` | füllt die Zwischenspeicher für Eigentümer und Nutzungsarten je Flurstück. Fehlen bei aktuellen Flurstücken die Nutzungsarten, ruft `PachtRepository.ensure_alkis_filter_schema()` die Funktion beim nächsten Zugriff auf den Kartenfilter selbst auf (`repository.py`). |

### Datenbanksichten

| Datenbanksicht | Inhalt |
| --- | --- |
| `public.v_alkis_flurstuecke_aktuell` | aktuelle Flurstücke mit Gemarkungsname, Kurznummer, Eigentümer und Nutzungsarten |
| `pacht.v_pacht_flaechen_uebersicht` | Pachtlose mit Vertrag, Nutzungsart, Flächen in m² und ha, betroffenen Flurstücken und Fortführungs-Kennzeichen |
| `pacht.v_alkis_fortfuehrung_konflikte` | aktive Bezüge aktiver Pachtflächen auf untergegangene Flurstücke, mit vorgeschlagenen Nachfolgern |
| `pacht.v_doppelverpachtung_warnung` | Überlappungen aktiver Pachtlose aktiver Verträge über 1 m² |
| `pacht.v_teilflaeche` | aktive Teilflächen mit Status, Pachtlos, Vertrag, Pächter, Flurstücksnummer und Anteil |
| `pacht.v_aufgabe` | Aufgaben mit Vertrag, Pächter, wirksamem Fälligkeitsdatum und Fortschritt der Checkliste |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 2.3 Schema pflegen

### Init-Skripte

Die Init-Skripte in `pachtkern/schema/init/` bauen eine leere Datenbank auf. Sie werden in Nummernfolge eingespielt. Der Demobestand (Nr. 06) liegt getrennt in `pachtkern/schema/demo/` und wird nur für Demo- und Testumgebungen dazwischen eingereiht (`init_skripte(mit_demodaten=True)`, für Container `schema/demo/initdb.sh`).

| Nr. | Datei | Zweck |
| --- | --- | --- |
| 01 | `01_extensions.sql` | PostGIS und weitere Erweiterungen, Schema `pacht` |
| 02 | `02_public_alkis_mock.sql` | ALKIS-Tabellen im Schema `public`, falls noch kein Bestand vorhanden ist |
| 03 | `03_schema_pacht.sql` | Kerntabellen im Schema `pacht` |
| 04 | `04_triggers_spatial.sql` | Trigger für Fläche, Pachtzins und Verschnitt |
| 05 | `05_fortfuehrung_engine.sql` | Datenbanksichten und Funktionen für Übersicht, Fortführung und Doppelverpachtung |
| 06 | `../demo/06_seed_demo_data.sql` | Demobestand „Musterstadt“. Nur für Demo-Umgebungen. Er enthält die Flurstücke 101, 102, 103/1 und 104 der Gemarkung 1245 Musterstadt-Nord, Flur 3, drei Pächter und drei Verträge (`PV-2024-001`, `PV-2025-002`, `PV-2023-003`). Das Flurstück 102 ist auf zwei Pachtlose geteilt. Das Flurstück 103/1 ist in 103/2 und 103/3 zerlegt und bildet einen offenen Fortführungsfall. |
| 07 | `07_dokumente_stammdaten.sql` | Dokumente, Einstellungen, Ersteller |
| 08 | `08_vertrag_zusammenfuehrung.sql` | Ereignisart für das Zusammenführen von Verträgen |
| 09 | `09_rechte_arbeitsplatz.sql` | Versionsmarken, Rollen, Rechte und geschützte Einstellungen |
| 10 | `10_flaechen_protokoll.sql` | Protokoll der Geometrieänderungen |
| 11 | `11_pachtflaeche_beenden.sql` | Pachtflächen beenden und löschen |
| 12 | `12_erinnerungen.sql` | Erinnerungen (abgelöst durch Aufgaben) |
| 13 | `13_flurstuecksgliederung.sql` | Flurstücksgliederung |
| 14 | `14_vertragsarten.sql` | Katalog der Vertragsarten |
| 15 | `15_vertragstext.sql` | Vertragstext: Vorlagen, Textbausteine, Entwürfe |
| 16 | `16_nutzungsarten.sql` | Katalog der Nutzungsarten |
| 17 | `17_aufgaben.sql` | Aufgaben |
| 18 | `18_statistik.sql` | Statistik: Stichtagswerte und eigene Auswertungen |
| 19 | `19_vertrag_kopie.sql` | Verträge kopieren |
| 20 | `20_vertrag_loeschen.sql` | Löschprotokoll |
| 21 | `21_dokumentpruefung.sql` | Prüflisten der Dokumentprüfung |
| 22 | `22_vorgang.sql` | Vorgänge |
| 23 | `23_paechter_paket.sql` | Pächter-Paket |
| 24 | `24_paechter_doubletten.sql` | Pächter-Doubletten |

`pachtkern.schema.init_skripte(mit_demodaten=False)` liefert die Liste ohne das Skript 06.

### Laufzeit-DDL und Versionsmarken

Ab Skript 07 steht die DDL eines Fachdienstes zweimal im Kern: im Init-Skript und als Konstante `SCHEMA_DDL` im Modul des Fachdienstes. Mit der Konstante bringt der Kern eine bestehende Datenbank auf den aktuellen Stand, ohne sie neu aufzubauen.

Jeder Fachdienst hat eine Versionsmarke in `pacht.einstellung`. Ihr Wert sind die ersten 16 Zeichen der SHA-256-Prüfsumme seiner `SCHEMA_DDL`. `ensure_schema()` eines Fachdienstes führt die DDL nur aus, wenn die Marke fehlt oder abweicht. Prüfen und Setzen übernehmen die gemeinsamen Hilfen `versionsmarke_aktuell` und `versionsmarke_setzen` in `db.py`.

| Versionsmarke | Modul | Init-Skript |
| --- | --- | --- |
| `schema.dokumente` | `dokumente.py` | 07 |
| `schema.alkis_filter` | `repository.py` | 02 |
| `schema.flaechen_protokoll` | `flaechen_protokoll.py` | 10 |
| `schema.pachtflaeche_status` | `pachtflaeche_status.py` | 11 |
| `schema.erinnerungen` | `erinnerungen.py` | 12 |
| `schema.gliederung` | `gliederung.py` | 13 |
| `schema.vertragsarten` | `vertragsarten.py` | 14 |
| `schema.vertragstext` | `vertragstext.py` | 15 |
| `schema.nutzungsarten` | `nutzungsarten.py` | 16 |
| `schema.aufgaben` | `aufgaben.py` | 17 |
| `schema.statistik` | `statistik.py` | 18 |
| `schema.vertrag_kopie` | `vertrag_kopie.py` | 19 |
| `schema.vertrag_loeschen` | `vertrag_loeschen.py` | 20 |
| `schema.dokumentpruefung` | `dokument_pruefung.py` | 21 |
| `schema.vorgang` | `vorgang.py` | 22 |
| `schema.paechter_paket` | `paechter_paket.py` | 23 |
| `schema.paechter_doubletten` | `paechter_doubletten.py` | 24 |

Das Zusammenführen von Verträgen (Skript 08, `zusammenfuehrung.py`) hat keine Marke. Es prüft stattdessen die Prüfbedingung der Ereignisarten im Katalog der Datenbank.

Eine Änderung am Schema eines Fachdienstes hat deshalb immer drei Teile:

1. die DDL im Init-Skript ändern,
2. dieselbe Änderung in `SCHEMA_DDL` des Moduls nachziehen,
3. den neuen Wert der Versionsmarke im Init-Skript eintragen. Jedes Init-Skript setzt die Marke seines Fachdienstes an seinem Ende. Die Marken `schema.dokumente` und `schema.alkis_filter` setzt das Skript 09.

> [!IMPORTANT]
> Die Tests des Plugins schlagen fehl, wenn Init-Skript, `SCHEMA_DDL` und Versionsmarke auseinanderlaufen.

### Datenbank-Update

```bash
python -m pachtkern.schema                 # Schema und Rechte
python -m pachtkern.schema --ohne-rechte   # nur Schema
```

Das Update läuft mit dem Eigentümer des Schemas. Die Verbindung kommt aus den Umgebungsvariablen `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` und `POSTGRES_PASSWORD`. Ohne Benutzer und Passwort bricht es ab.

Das Update führt die Laufzeit-DDL aller Fachdienste in fester Reihenfolge aus, setzt die Versionsmarken und spielt am Ende `09_rechte_arbeitsplatz.sql` ein. Ein zweiter Lauf ändert nichts (C / `pachtkern/schema/aktualisieren.py`).

Fehlen einer Anmeldung die Rechte für eine Schemaänderung (PostgreSQL-Fehler 42501) oder ist die Sitzung schreibgeschützt (Fehler 25006), meldet der Kern die Ausnahme `DatenbankUpdateErforderlich`. Dann führt die Administration das Datenbank-Update aus.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 2.4 Module

Alle Module liegen in `pachtkern/`.

**Grundlagen**

| Modul | Aufgabe |
| --- | --- |
| `db.py` | Verbindung zur Datenbank (`DbConfig`, `DatabaseManager`), Versionsmarken, Sitzungsvariablen. `tabellen_leeren` leert Tabellen samt abhängigen Tabellen ohne `RESTART IDENTITY`, weil das den Eigentümer der Sequenzen voraussetzt. `sequenzen_nachfuehren` setzt die Sequenzen danach auf den höchsten Wert + 1. So genügt für ersetzende Läufe (Excel-Import „Ersetzen“, NAS-Import, GeoPackage-Wiederherstellung) das Recht TRUNCATE der Rolle `pacht_bestand` statt des Eigentümers des Schemas. |
| `rechte.py` | fragt ab, was die Anmeldung darf (`darf_schreiben`, `darf_verwalten`) |
| `repository.py` | `PachtRepository`: Pächter, Verträge, Pachtflächen, Verschnitt, Fortführung |
| `schema/` | Init-Skripte und Datenbank-Update |
| `csv_sicher.py` | CSV-Export, der Formeln in Tabellenprogrammen verhindert |

**Verträge und Pächter**

| Modul | Aufgabe |
| --- | --- |
| `vertragsarten.py` | Katalog der Vertragsarten |
| `vertrag_kopie.py` | Vertrag kopieren oder vervielfältigen |
| `vertrag_loeschen.py` | Vertrag löschen mit Löschprotokoll |
| `vertrag_sortierung.py` | Sortierung der Vertragsauswahl nach Pächter oder Vertragsnummer |
| `zusammenfuehrung.py` | Verträge desselben Pächters zusammenführen |
| `paechter_doubletten.py` | Pächter-Doubletten finden und vereinigen |
| `paechter_entfernen.py` | Pächter ohne Vertrag löschen, deaktivieren oder reaktivieren |
| `kennzahlen.py` | Fläche je Nutzungsart eines Pächters und ihr Anteil am Bestand der Kommune |
| `namensregeln.py` | Regelwerk für das Erkennen von Pächtern in Dokumenten |

**Flächen und Kataster**

| Modul | Aufgabe |
| --- | --- |
| `pachtflaeche_status.py` | Pachtflächen beenden, wieder aktivieren, endgültig löschen |
| `flaechen_protokoll.py` | Protokoll der Geometrieänderungen |
| `gliederung.py` | Flurstücksgliederung |
| `teilflaeche_teilen.py` | Teilflächen bilden, gerechnet in PostGIS |
| `nutzungsarten.py` | Katalog der Nutzungsarten |
| `flurstueck_suche.py` | Flurstückssuche aus einem Textfeld |
| `nas_importer.py` | Import einer ALKIS-Datei im Format NAS 7.1 in das Schema `public` |
| `gml_geometrie.py` | wandelt GML-Flächen der NAS-Datei ohne GDAL um |

**Karte und Druck**

| Modul | Aufgabe |
| --- | --- |
| `kartenfilter.py`, `kartenfilter_regeln.py` | Regeln des Kartenfilters als geprüftes SQL |
| `kartenkopie.py` | Planung und Texte der Kartenkopie |
| `lageplan_blatt.py` | Blattplanung des Lageplans für DIN A4 |
| `lageplan_daten.py` | Einstellungen, Daten und Schriftfeldtexte des Lageplans |
| `statistik_karte.py` | thematische Karten der Statistik |

**Dokumente**

| Modul | Aufgabe |
| --- | --- |
| `dokumente.py` | `StammdatenService` (Einstellungen, Ersteller) und `DokumentService` (Ablage in Datenbank oder Dateisystem) |
| `pdf_lesen.py` | PDF-Seiten lesen und Text erkennen, ausschließlich lokal |
| `vertragsscan.py`, `vertragsscan_extraktion.py` | eingescannte Verträge einlesen, Vertragsdaten erkennen, zuordnen |
| `ordner_import.py` | Dokumentenordner durchsuchen, Dokumente klassifizieren und ablegen |
| `dokument_pruefung.py` | abgelegte Dokumente gegen den Vertrag prüfen |
| `vertragstext.py`, `vertragstext_satz.py` | Vertragstext aus Vorlagen und Textbausteinen |

**Aufgaben, Statistik, Vorgänge**

| Modul | Aufgabe |
| --- | --- |
| `aufgaben.py` | Aufgaben mit Checkliste und Wiederholung |
| `aufgaben_abfrage.py` | Kriterien-Baukasten für Aufgaben |
| `erinnerungen.py` | Altbestand der Erinnerungen |
| `statistik.py` | Kennzahlen, Auswertungen, Stichtagswerte |
| `statistik_eigene.py` | eigene Auswertungen per Baukasten oder SQL |
| `statistik_export.py` | Export einer Auswertung als CSV oder XLSX |
| `vorgang.py` | Vorgänge, Aktionen und ihre Prüfkette |
| `vorgang_auszug.py` | Auszug eines Vorgangs als HTML oder CSV |

**Datenaustausch**

| Modul | Aufgabe |
| --- | --- |
| `excel_importer.py` | Import von Pächtern und Verträgen aus XLSX, ODS oder CSV. `execute_import` nimmt `partei_praefix` (Nummernpräfix neuer Pächter, Vorgabe `P-`), `ort` und einen Rückruf `fortschritt`; gibt der Rückruf `False` zurück, bricht der Import ab und die Transaktion wird verworfen. Plugin und Web-Anwendung übergeben die Vorgaben der Kommune aus `import.*` (Kapitel 1, Abschnitt 1.4). |
| `geopackage_transfer.py` | GeoPackage-Sicherung und Übertragung des Bestands |
| `paechter_paket.py`, `paket_krypto.py` | Pächter-Paket: die Daten eines Pächters als verschlüsselte HTML-Datei |
| `web/` | HTML-Vorlage des Pächter-Pakets (`paechter_paket.html`) und die mitgelieferte Leaflet-Bibliothek (`web/leaflet/`), die `paechter_paket.py` in die Datei einbettet |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 2.5 Schnittstellen

Der Kern hat keine Netzwerkschnittstelle. Plugin und Web-Anwendung rufen seine Klassen und Funktionen direkt auf. Die Datenbank reicht der Aufrufer als Objekt mit der Methode `get_cursor()` herein: das Plugin einen `DatabaseManager`, die Web-Anwendung ihre `TransaktionsDB`.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Festlegung, welche Klassen und Funktionen des Kerns als stabile Schnittstelle gelten.

### Kommandozeile

| Befehl | Zweck |
| --- | --- |
| `python -m pachtkern.schema [--ohne-rechte]` | Datenbank-Update |
| `python3 kern/pachtkern/nas_importer.py <datei> [--fachdaten-loeschen] [--demo-vertraege] [--ja]` | ALKIS-Import |

### Sitzungsvariablen der Datenbank

Über Sitzungsvariablen teilt die Anwendung den Triggern mit, wer aus welchem Grund ändert.

| Variable | Bedeutung |
| --- | --- |
| `pacht.bearbeiter` | Name des Bearbeiters für Protokoll und Vorgänge |
| `pacht.aenderungsgrund` | Begründung der Änderung |
| `pacht.quelle` | Herkunft der Änderung, zum Beispiel „QGIS“, „Web“ oder „GeoPackage-Import“ |
| `pacht.vorgang` | Wert `aus` schaltet die Erfassung der Vorgänge ab |
| `pacht.protokoll` | Wert `aus` schaltet das Löschprotokoll der Pachtflächen ab |
| `pacht.gliederung` | Wert `aus` schaltet den Abgleich der Flurstücksgliederung ab |
| `pacht.vorgang_pflege` | Wert `an` erlaubt die Pflege bestehender Vorgangseinträge |

Wer die Variablen `pacht.vorgang`, `pacht.protokoll` und `pacht.vorgang_pflege` wirksam setzen darf, steht in Kapitel 8.

### Dateiformate

| Format | Richtung | Inhalt | Modul |
| --- | --- | --- | --- |
| GeoPackage (`.gpkg`) | lesen und schreiben | alle Fachtabellen mit Geometrien, Dokumenten, Einstellungen, Vorgängen und Statistik. Einspielen als Wiederherstellung (Bestand ersetzen) oder als Zusammenführen über Partei-Nr. und Vertragsnummer. | `geopackage_transfer.py` |
| ALKIS NAS 7.1 (`.xml`, `.nas`) | lesen | Katasterbestand für das Schema `public` | `nas_importer.py` |
| XLSX, ODS, CSV | lesen | Pächter- und Vertragslisten mit Spaltenzuordnung und Prüflauf vor dem Import | `excel_importer.py` |
| CSV, XLSX | schreiben | Auswertungen der Statistik. CSV mit Semikolon, UTF-8 mit BOM und Dezimalkomma. | `statistik_export.py` |
| PDF | lesen | Textebene oder Texterkennung mit Tesseract | `pdf_lesen.py` |
| HTML, CSV | schreiben | Auszug eines Vorgangs | `vorgang_auszug.py` |
| Pächter-Paket (`.html`) | schreiben | Daten und Dokumente eines Pächters, verschlüsselt, mit Karte | `paechter_paket.py` |

Grenzen beim Lesen fremder Dateien:

| Format | Grenze | Beleg |
| --- | --- | --- |
| XLSX, ODS, CSV | 50 MB je Datei oder entpacktem Teil, 100.000 Zeilen, 1.000 Spalten | `excel_importer.py` |
| PDF | 500 Seiten; 60 Millionen Pixel je Seitenbild | `pdf_lesen.py` |
| GeoPackage | wird nur lesend geöffnet; gelesen werden nur Tabellen | `geopackage_transfer.py` |
| Dokumentenordner | Verknüpfungen auf Dateien werden übergangen | `ordner_import.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 2.6 Bauen und Testen

| Thema | Angabe | Beleg |
| --- | --- | --- |
| Paket | `pachtkern`, Python ab 3.10, ohne Pflichtabhängigkeiten | `pyproject.toml` |
| Extra `alle` | `psycopg2-binary`, `numpy`, `pypdfium2`, `cryptography` | `pyproject.toml` |
| Extra `test` | `pytest` | `pyproject.toml` |
| Werkzeuge außerhalb von Python | Tesseract, poppler (`pdftotext`, `pdfinfo`) und GDAL, jeweils optional | `pdf_lesen.py`, `statistik_export.py` |

```bash
make test          # Tests in einem Python-Container
make schema-test   # Basisschema und Datenbank-Update gegen eine Wegwerf-Datenbank
```

| Test | Prüft |
| --- | --- |
| `tests/test_kern.py` | kein Import von QGIS oder Qt, alle Module ladbar, Basisschema und Paketdaten vorhanden, keine echten Daten |
| `tests/test_ablage.py` | Pfadprüfung der Dokumentablage |
| `tests/test_csv_sicher.py` | CSV-Export ohne Formeln |
| `tests/test_db_config.py` | Verbindungsdaten: keine Vorgabe für Benutzer und Passwort, Werte aus Dateien |
| `tests/test_kartenfilter_sql.py` | Kartenfilter erzeugt nur geprüftes SQL |
| `tests/test_parser_grenzen.py` | Grenzen beim Lesen fremder Dateien |
| `tests/test_statistik_sql.py` | Prüfung eigener SQL-Auswertungen |
| `tests/db_protokoll.py` | Rollen, Rechte und Protokolle mit echten Anmeldungen gegen eine Datenbank; läuft in `make schema-test` |

Die Fachlogik der Dienste testen die Web-Anwendung und das Plugin gegen eine Datenbank (Kapitel 4 und 6).

Die CI (`.github/workflows/ci.yml`) läuft bei jedem Push auf `dev`, `test` und `main` und bei Pull Requests. Der Job `test` führt die Tests aus. Der Job `schema` spielt die Init-Skripte in eine PostGIS-Datenbank ein, führt das Datenbank-Update zweimal aus und startet `tests/db_protokoll.py`.
