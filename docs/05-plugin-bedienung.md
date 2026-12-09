# 5 QGIS-Plugin: Bedienung

Dieses Kapitel ist das Handbuch für die Arbeit mit dem QGIS-Plugin „Kommunale Pachtverwaltung (ALKIS / PostNAS)“. Im Plugin steht es unter *Pachtverwaltung → Hilfe → Handbuch …* in einem eigenen Hilfefenster.

Alle Beispiele und Abbildungen stammen aus dem Demobestand **Stadt Musterstadt** (Gemarkung `1245 Musterstadt-Nord`, Flur `3`). Installation, Datenbank und Administration beschreibt Kapitel 7.

## 5.1 Fachliches Grundprinzip: Wie funktioniert die Anwendung?

In einer Kommunalverwaltung (Liegenschaftsamt / Kämmerei) stehen Sachbearbeiter bei der Verwaltung von Landpacht-, Kleingarten- oder Ökokonto-Verträgen vor zwei großen Herausforderungen:
1. **Teilflächen-Problematik**: Ein kommunales Flurstück wird oft nicht als Ganzes an nur einen Pächter verpachtet, sondern in mehrere **Pachtlose** geteilt (im *Musterstadt*-Beispiel ist das `4,00 ha` große Flurstück `102` aufgeteilt in `60 %` Süd-Acker an *Hof Schulze-Berge GbR* und `40 %` Nord-Uferwiese an *Ökohof Brinkmann*). Umgekehrt kann ein einzelnes Pachtlos auch über mehrere benachbarte Flurstücke hinweggehen.
2. **ALKIS-Katasterfortführungen**: Wenn das Vermessungsamt Flurstücke teilt, verschmilzt oder eine Flurbereinigung durchführt und ein neuer ALKIS-Bestand (NAS-Datei) eingespielt wird, gehen alte Flurstücksnummern unter (`endet IS NOT NULL`). In herkömmlichen Listen oder einfachen GIS-Verknüpfungen gehen dadurch die Bezüge zu laufenden Pachtverträgen verloren.

### Unsere Lösung: Das 2-Ebenen-Geometriemodell in PostGIS

- **Jedes Pachtlos besitzt eine eigene Geometrie (`pacht.pacht_flaeche.geom`)**: Egal ob Sie ein ganzes Flurstück übernehmen oder eine Teilfläche abgrenzen – der Pachtvertrag hält seine vertraglich vereinbarte Fläche als eigenes Polygon fest.
- **Automatische Flurstücks-Verschneidung im Hintergrund**: Sobald ein Pachtlos gespeichert oder in QGIS verschoben wird, berechnet ein Datenbank-Trigger automatisch den exakten räumlichen Verschnitt (`ST_Intersection`) mit allen aktuellen ALKIS-Flurstücken (`public.ax_flurstueck WHERE endet IS NULL`).
- **Intelligenter Sliver-Filter (`0,50 m²`)**: Wenn Sie beim Zeichnen entlang einer Flurstücksgrenze minimal in das Nachbarflurstück geraten (`< 0,50 m²`), ignoriert die Datenbank diesen winzigen Splitter („Sliver“) automatisch, damit das Nachbarflurstück nicht fälschlicherweise im Pachtvertrag auftaucht.
- **Pachtzins wahlweise am Vertrag oder berechnet**: Standardmäßig gilt die **am Vertrag erfasste Jahrespacht**. In den Stammdaten (Seite *Pachtzins*, Abschnitt 5.9.1) lässt sich stattdessen die **Pachtzinsberechnung** einschalten: Dann berechnet die Datenbank den jährlichen Pachtzins je Pachtlos aus der Fläche (`m²` bzw. `ha`) und dem hinterlegten Hektar-, Quadratmeter- oder Pauschalpreis.
- **Freie Software**: QGIS und PostGIS sind freie Software. Weil PostGIS rechnet, sind Flächen und Verschnitte an allen Arbeitsplätzen gleich.

![Lageplan mit rot umrandeten Pachtflächen](bilder/13_lageplan.png)

*Abb. 1: Ergebnis des Modells – Lageplan zum Pachtvertrag PV-2024-001: die Pachtflächen des Vertrags sind rot umrandet und mit ihrer Los-Bezeichnung beschriftet, die Pachtlose farbig (grün = ganzes Flurstück, orange = Teilfläche); unten links das Übersichtsfenster mit dem Umriss der Gemarkung und der Lage der Pachtflächen.*

<!-- hilfe: db-verbindung -->
## 5.2 Plugin aktivieren und GIS-Layer laden

Das Plugin ist auf dem Arbeitsplatz installiert (Kapitel 7).

1. Starten Sie **QGIS Desktop**, öffnen Sie **Erweiterungen → Erweiterungen verwalten und installieren … → Installiert** und aktivieren Sie **„Kommunale Pachtverwaltung (ALKIS / PostNAS)“**. Es erscheinen die Werkzeugleiste und das Menü **„Pachtverwaltung“**.
2. Klicken Sie in der Werkzeugleiste auf das erste Symbol **„Pachtverwaltung anzeigen“**. Rechts öffnet sich der **Navigator**, unter der Karte der Bereich **Vertragsdetails**.
3. Tragen Sie unter **Pachtverwaltung → System → Datenbankverbindung …** Host, Port, Datenbank, Ihre **persönliche Anmeldung** (Benutzer und Passwort von der Administration) und die TLS-Stufe ein (von der Administration, für einen Server meist `verify-full` mit CA-Zertifikat), prüfen Sie mit **„Verbindung testen“** und speichern Sie. Ohne eingetragene Anmeldung verbindet sich das Plugin nicht. Die Statuszeile oben im Navigator zeigt die aktive Verbindung (● grün = verbunden).
4. Klicken Sie auf **„GIS-Layer laden“**. Das Plugin legt im Layerbaum die Gruppe **`Kommunale Pachtverwaltung (EPSG:25832)`** an, aktiviert das **Einrasten** (12 Pixel Toleranz auf Flurstücksecken und -kanten) und zoomt auf den Katasterbestand.
5. Fügen Sie eigene Hintergrundlayer (z. B. Luftbild, WMS) wie gewohnt hinzu und speichern Sie das **QGIS-Projekt**. Beim nächsten Öffnen verwendet **„GIS-Layer laden“** die vorhandenen Layer der Fachschale wieder und aktualisiert nur ihre Datenquelle und Darstellung.

Beim Verbinden kann das Plugin diese Hinweise zeigen:

| Hinweis | Bedeutung | Was zu tun ist |
| --- | --- | --- |
| Keine Datenbankverbindung eingerichtet | Es ist keine Anmeldung eingetragen. | Anmeldung eintragen (Schritt 3). |
| Angemeldet als … (Superuser bzw. Eigentümer des Schemas) | Dieses Konto ist für Installation und Datenbank-Update gedacht, nicht für die tägliche Arbeit. Der Hinweis erscheint einmal je Sitzung. | Die persönliche Anmeldung verwenden. |
| Nur lesen: Diese Anmeldung hat nur Leserechte | Die Anmeldung hat nur die Datenbankrolle `pacht_lesen`. Das Plugin zeigt alle Daten an und ändert nichts. | Für Änderungen eine Anmeldung der Rolle `pacht_arbeitsplatz` verwenden. |
| Datenbank-Update erforderlich | Die Datenbank passt nicht zur Plugin-Version, und der Anmeldung fehlen die Rechte, das Schema zu ändern. | Die Administration führt das Datenbank-Update aus (Kapitel 7). |

## 5.3 Aufbau der Benutzeroberfläche & Kartenlayer

![Gesamtansicht der Pachtverwaltung in QGIS](bilder/01_qgis_hauptansicht.png)

*Abb. 2: Gesamtansicht – oben die Werkzeugleiste „Pachtverwaltung“, in der Mitte die Karte, rechts der Navigator, unten die Vertragsdetails des ausgewählten Vertrags (Demobestand Musterstadt).*

### 5.3.1 Die automatisch geladenen GIS-Layer im Kartenfenster
In der Layergruppe `Kommunale Pachtverwaltung (EPSG:25832)` befinden sich von unten nach oben:

| Layername | Bedeutung & Darstellung | Editierbar in QGIS? |
| :--- | :--- | :--- |
| **ALKIS Flurstücke (aktuell)** | Alle aktuellen Flurstücke (`endet IS NULL`) inkl. Flurstücksnummer, Hektar-Angabe und Eigentümer aus dem Grundbuch/Kataster. | Nein (Amtlicher Katasterbestand) |
| **Teilflächen (Gliederung)** | Die Teilflächen geteilter Flurstücke (Abschnitt 5.5): **braun gestrichelt** = unverpachtete Teilfläche mit Bezeichnung (z. B. „TF 3“, „Weg“), **dünn grün** = verpachtete Teilfläche. An ihren Grenzen rastet das Zeichnen ein. | Nein (wird von der Datenbank gepflegt) |
| **Pachtflächen / Schläge (editierbar)** | Die verpachteten Flächen: **Grün mit durchgezogener Linie** = Ganzes Flurstück (Vollfläche); **Orange/Gelb mit gestrichelter Linie** = Teilfläche eines Flurstücks. Beschriftet mit Los-Name, Fläche (`ha`) und – bei eingeschalteter Pachtzinsberechnung – dem Pachtzins (`€`). | **Ja!** (Mit QGIS-Geometriewerkzeugen direkt bearbeitbar) |
| **WARNUNG: Doppelverpachtung / Überlappung** | Zeigt in **Violett** Flächen an, auf denen sich zwei aktive Pachtlose unbeabsichtigt um mehr als `1,0 m²` überlappen. | Nein (Datenbanksicht zur Prüfung) |
| **WARNUNG: ALKIS-Fortführung (Altbestand untergegangen)** | Zeigt in **roter Schraffur** den historischen Umring von Flurstücken an, die in einem laufenden Pachtvertrag stecken, im ALKIS aber inzwischen geteilt/beendet wurden. | Nein (Wird über den Fortführungs-Assistenten aufgelöst) |

### 5.3.2 Die Bereiche der Oberfläche im Überblick

| Bereich | Lage | Inhalt |
| :--- | :--- | :--- |
| **Werkzeugleiste „Pachtverwaltung“** | oben | die wichtigsten Funktionen für die Arbeit mit der Karte (siehe 5.3.3) |
| **Menü „Pachtverwaltung“** | Menüleiste | alle Funktionen, in Untermenüs gegliedert (siehe 5.3.3) |
| **Navigator** | rechts | Suchen und Auswählen: Tabs *Verträge*, *Pächter*, *Flurstücke*, *Aufgaben* (siehe 5.3.4) |
| **Vertragsdetails** | unter der Karte | alles zum ausgewählten Vertrag: Tabs *Übersicht*, *Pachtflächen*, *Dokumente*, *Vorgang*, *Aufgaben* (siehe 5.3.5) |

Der Navigator bestimmt, welcher Vertrag **ausgewählt** ist; die Vertragsdetails, die Kartenwerkzeuge und viele Menüfunktionen beziehen sich immer auf diesen Vertrag. Navigator und Vertragsdetails sind normale QGIS-Fenster: Sie lassen sich verschieben, abdocken und schließen. **Pachtverwaltung → System → Fensteranordnung zurücksetzen** stellt die Standardanordnung wieder her.

<!-- hilfe: werkzeugleiste -->
### 5.3.3 Werkzeugleiste & Menü „Pachtverwaltung“

![Werkzeugleiste Pachtverwaltung](bilder/14_werkzeugleiste.png)

*Abb. 3: Die Werkzeugleiste „Pachtverwaltung“.*

Von links nach rechts:

| Symbol | Funktion |
| :--- | :--- |
| Pachtverwaltung anzeigen | Navigator (und Vertragsdetails) ein- und ausblenden |
| Vertragsdetails anzeigen | Detailbereich unter der Karte ein- und ausblenden |
| Datenmodus | zwischen Karten- und Datenmodus umschalten (siehe 5.3.6) |
| Vertrag in Karte klicken | Kartenwerkzeug: Klick auf ein Flurstück oder eine Pachtfläche öffnet den zugehörigen Vertrag |
| Vertrag aus Kartenauswahl | öffnet den Vertrag zum ausgewählten Objekt im aktiven Layer |
| Auswahl aufheben | hebt die Kartenauswahl in **allen** Layern des Projekts auf (gelbe Markierung) und die Markierungen in den Navigator-Listen; der gewählte Vertrag und die Vertragsdetails bleiben (`Strg+Umschalt+X`) |
| Auf Vertrag zoomen | Karte auf alle Pachtflächen des ausgewählten Vertrags |
| GIS-Layer laden | Fachschalen-Layer ins Projekt laden (siehe 5.3.1) |
| ALKIS-Kartenfilter (▾) | gespeicherte Filtervorlage wählen, z. B. *Nur Eigentum Kommune*, oder alle Flurstücke zeigen |
| Aktualisieren | alle Listen neu aus der Datenbank laden |

Das **Menü „Pachtverwaltung“** enthält alle Funktionen in **zwei Ebenen**: Ganz oben stehen die Schalter *Pachtverwaltung anzeigen*, *Vertragsdetails anzeigen* und *Datenmodus* sowie **Statistik …** (Abschnitt 5.8.2); alle übrigen Funktionen liegen in Untermenüs:

| Untermenü | Funktionen |
| :--- | :--- |
| **Verträge** | Neuer Vertrag, Vertrag bearbeiten, Vertrag kopieren / vervielfältigen (Abschnitt 5.4.5), Verträge zusammenführen (Abschnitt 5.4.3), Vertrag löschen (Abschnitt 5.4.6), Vorgang des Vertrags (Abschnitt 5.9.11) · Neuer Pächter · Vertragstext (Abschnitt 5.9.8), Lageplan erzeugen (Abschnitt 5.9.2), Vertragsscan einlesen (Abschnitt 5.9.5), Dokument hinzufügen |
| **Pachtflächen** | Pachtfläche hinzufügen (Abschnitt 5.5), Pachtfläche bearbeiten, Pachtlose verschmelzen (Abschnitt 5.6) · Pachtfläche beenden, wieder aktivieren, endgültig löschen · Gliederung des Flurstücks, Flurstück aufteilen (Abschnitt 5.5) |
| **Karte** | Vertrag in Karte klicken, Vertrag aus Kartenauswahl, Auswahl aufheben · Auf Vertrag zoomen, Auf Pachtlos zoomen · Räumliche Abfrage (Abschnitt 5.8.1), Kartenkopie (Abschnitt 5.9.3) · GIS-Layer laden |
| **Aufgaben** | Neue Aufgabe, Aufgabe aus Kriterien, Aufgabe für Pachtlose (Abschnitt 5.4.4) |
| **Kataster (ALKIS)** | Fortführungs-Assistent (Abschnitt 5.7), Filterregeln für Flurstücke (ALKIS, Pachtdaten, Lage) |
| **Daten** | Import aus Excel/ODS/CSV, Dokumentenordner verarbeiten (Abschnitt 5.9.9), Dokumente der Verträge prüfen (Abschnitt 5.9.10), Pächter-Pakete erzeugen (Abschnitt 5.9.12), Pächter-Doubletten suchen (Abschnitt 5.9.13), Sicherung / Transfer (.gpkg) (Abschnitt 5.9.4) |
| **System** | Stammdaten (Abschnitt 5.9.1), Datenbankverbindung, Aktualisieren, Fensteranordnung zurücksetzen · Gliederung prüfen und reparieren (Abschnitt 5.5) · Vorgangsjournal (Abschnitt 5.9.11) |
| **Hilfe** | **Handbuch …** (diese Anleitung in einem eigenen Fenster mit Inhaltsverzeichnis, Zurück/Vor; Links im Text führen zu anderen Abschnitten), **Was ist neu in …** (Neuerungen und Hinweise zum Update der installierten Version), **Über die Pachtverwaltung …** (Abschnitt 5.3.7) |

![Menü Pachtverwaltung](bilder/42_menue_pachtverwaltung.png)

*Abb. 3a: Menü „Pachtverwaltung“ mit geöffnetem Untermenü „Verträge“.*

In den Texten dieser Anleitung steht der Weg als *Pachtverwaltung → Untermenü → Funktion*, z. B. *Pachtverwaltung → System → Stammdaten …*. Die meisten Funktionen erreichen Sie außerdem über die Leisten und das Kontextmenü (rechte Maustaste) im Navigator und in den Vertragsdetails.

### 5.3.4 Der Navigator (rechts)

Oben zeigt eine **Statuszeile** die Datenbankverbindung und – falls vorhanden – die Zahl offener ALKIS-Fortführungen und fälliger Aufgaben (⚠). Darunter liegen vier Tabs.

**Suchfelder beim Tabwechsel:** Wechseln Sie selbst den Tab, wird der Suchtext des verlassenen Tabs geleert; kehren Sie zurück, zeigt die Liste wieder alles. Status- und Dokumentfilter, der ALKIS-Kartenfilter und der Suchverlauf im Tab *Flurstücke* bleiben erhalten. Springt die Anwendung selbst in einen anderen Tab (z. B. *Verträge zum Flurstück* oder Doppelklick auf einen Pächter), bleibt die Suche stehen.

<!-- hilfe: navigator-vertraege -->
#### Tab „Verträge“

![Navigator, Tab Verträge](bilder/02_navigator_vertraege.png)

*Abb. 4: Tab „Verträge“ mit Suche, Status- und Dokumentfilter.*

Die zentrale Vertragsliste:
- **Suche** nach Vertragsnummer, Pächter, Aktenzeichen oder Flurstücksnummer (`Strg+Umschalt+F` setzt den Cursor direkt in das Suchfeld).
- **Statusfilter** (Alle, Aktiv, Entwurf, Gekündigt, Abgelaufen, Ruhend) und **Dokumentfilter** (mit/ohne Dokumente, ohne Vertragsscan, ohne Lageplan, ohne Vertragstext).
- Die Spalte **Dokumente** zeigt die hinterlegten Dokumente: 🗺 Lageplan, 📄 Vertragsscan, 📎 sonstige Dokumente; der Tooltip nennt Datum, Blattzahl, die aktive Version bzw. die Bezeichnungen. Ein **Doppelklick** wirkt je nach Spalte:
  - **Vertrag-Nr.:** wählt die **erste aktive Pachtfläche** des Vertrags in der Karte aus, zoomt darauf und zeigt sie im Detail-Tab *Pachtflächen*; ohne aktive Pachtfläche zoomt die Karte auf den Vertrag;
  - **Pächter:** wechselt in den Tab **Pächter** und wählt diesen Pächter aus;
  - **Dokumente:** öffnet den Detail-Tab *Dokumente*;
  - übrige Spalten: zoomt auf den ganzen Vertrag.
- Verträge mit offener ALKIS-Fortführung sind rot hinterlegt und mit ⚠ markiert.
- **Ⓚ** vor der Vertragsnummer kennzeichnet einen kopierten Vertrag, der noch zu prüfen ist (Abschnitt 5.4.5). Der Filter **„Ⓚ Klone, noch zu prüfen“** zeigt nur diese.
- **Die Karte folgt der Liste:** Ist die Liste durch Suche, Status- oder Dokumentfilter oder einen Filter wie „Vertragsliste filtern“ (Abschnitt 5.8.1) eingeschränkt, zeigt die Karte nur die Pachtflächen dieser Verträge; unter der Liste steht dann *Karte: nur diese Verträge*. Zusammen mit dem Kartenfilter gilt beides. Ein Lageplan zeigt immer alle Pachtflächen.
- Leiste: *Neu*, *Bearbeiten*, *Kopieren* (Abschnitt 5.4.5), *Zusammenführen*, *Zoom* und das Glocken-Symbol **Aufgabe …** für die markierten Verträge (Abschnitt 5.4.4); Rechtsklick öffnet ein Kontextmenü.
- Mit `Strg`- bzw. `Umschalt`-Klick markieren Sie **mehrere Verträge**, z. B. für eine gemeinsame Aufgabe.

<!-- hilfe: navigator-paechter -->
#### Tab „Pächter“

![Navigator, Tab Pächter](bilder/08_navigator_paechter.png)

*Abb. 5: Tab „Pächter“ mit den Verträgen und Kennzahlen des ausgewählten Pächters.*

Suche nach Name, Ort oder Partei-Nr.; zum ausgewählten Pächter erscheinen seine **Verträge** (Statusfilter wie oben; Doppelklick öffnet den Vertrag) und **Kennzahlen**. Unter jedem Vertrag stehen eingerückt seine **Flurstücke** (Flurstücksnummer; der Tooltip nennt Gemarkung und Flur). Der Pfeil vor dem Vertrag klappt sie auf bzw. zu; beim Sortieren per Spaltenkopf bleiben sie bei ihrem Vertrag. Zu den Kennzahlen gehören: Anzahl der Verträge, Fläche und Jahrespacht sowie je Nutzungsart die Fläche und ihr Anteil an der Gesamtfläche der Kommune. Mehrere Pächter markieren Sie mit `Strg`/`Umschalt`; **Aufgabe …** (Leiste) bzw. *Aufgabe für … markierte Pächter* (Rechtsklick) legt eine Aufgabe mit ihnen als Liste an (Abschnitt 5.4.4).

<!-- hilfe: navigator-flurstuecke -->
#### Tab „Flurstücke“

![Navigator, Tab Flurstücke](bilder/09_navigator_flurstuecke.png)

*Abb. 6: Tab „Flurstücke“ nach der Suche „102“: Das Flurstück ist in der Karte ausgewählt, darunter stehen die beiden Verträge auf seinen Teilflächen.*

Ganz oben die **Flurstückssuche**. Geben Sie in das Suchfeld ein und drücken Sie **Enter** oder klicken Sie auf *Suchen*:

| Eingabe | findet |
| :--- | :--- |
| `102`, `102/1`, `Flst. 102/1` | das Flurstück mit dieser Nummer; gibt es `102` ohne Nenner nicht, alle `102/…` |
| `Flur 3 102/1`, `Musterstadt 102/1`, `1234 102/1` | mit Flur bzw. Gemarkung (Name oder Nummer) eingegrenzt |
| `102, 103, 105/2` | mehrere Flurstücke auf einmal (Komma) |
| Flurstückskennzeichen, z. B. `081234___00102000100` | das Flurstück mit diesem Kennzeichen |
| Text, z. B. `Gemeinde` oder `Muster, Erika` | alle Flurstücke, deren Eigentümer den Text enthält |

Verschiedene Suchbegriffe trennen Sie mit **Semikolon**, z. B. `102, 103; Muster, Erika`.

**Ergebnis der Suche:**
- Gefundene Flurstücke werden in der Karte **ausgewählt**, und die Karte **zoomt** darauf. Darunter erscheinen die **Verträge mit Pächter**.
- Ist die Angabe nicht eindeutig (z. B. dieselbe Nummer in mehreren Gemarkungen) oder wurde nach einem Eigentümer gesucht, erscheint eine **Trefferliste**: Ein Klick wählt ein Flurstück, *Alle auswählen* wählt alle.
- Nicht gefundene Nummern nennt ein Hinweis unter dem Suchfeld.
- Flurstücke, die der **Kartenfilter ausblendet**, werden trotzdem gefunden. Ein Hinweis sagt, dass sie in der Karte nicht sichtbar sind; ihre Verträge werden angezeigt.
- Die **Liste am Suchfeld** enthält Ihre letzten 10 Suchen. Ein Klick darauf sucht erneut.

Darunter der **ALKIS-Kartenfilter**: Filtervorlage wählen, eigene Regeln über *Regeln …* erstellen, *Alle zeigen* hebt den Filter auf. Das Plugin speichert die gewählte Filtervorlage in der Datenbank und wendet sie beim nächsten Laden der Layer wieder an. Die **Pachtflächen folgen dem Kartenfilter**: Sie erscheinen nur auf eingeblendeten Flurstücken. Für eine **Nutzungsart** zählt bei den Pachtflächen die Nutzungsart des einzelnen **Pachtloses** – mit „Nutzungsart enthält Ackerland“ sehen Sie nur Acker-Lose, auch wenn ein Flurstück zusätzlich Grünland hat. ALKIS-Begriffe wie *Grasland* finden dabei das Pachtlos *Grünland* (gleiche ALKIS-Kennzahl). Das Merkmal **Nutzungsart der Pachtfläche** blendet zusätzlich nur Flurstücke mit einem solchen Pachtlos ein.

**Regeln …** (Regel-Baukasten) kennt drei Arten von Merkmalen; jede Zeile wählt das Merkmal, den Vergleich und den passenden Wert, mehrere Zeilen verknüpfen Sie mit *UND* bzw. *ODER*:

| Merkmal | Beispiele | Wirkung |
| :--- | :--- | :--- |
| **ALKIS** (Flurstück) | Eigentümer enthält „Gemeinde“, Nutzungsart enthält „Grasland“, Flur, Fläche | Merkmal des Flurstücks |
| **Pachtdaten** (*+ Pachtdaten-Regel*) | *Vertrag:* Status, Vertragsart, Pachtende (z. B. *in den nächsten 6 Monaten*), Ablauf der Kündigungsfrist, Hauptnutzung, Fläche, Jahrespacht, Pächter, Aktenzeichen, hat Dokument; *Pachtlos:* Nutzungsart, Fläche, Bezeichnung, Teilfläche; *Pächter:* Ort, Anzahl aktiver Verträge, Fläche; **verpachtet** ja/nein | Flurstücke, auf denen ein aktives Pachtlos liegt, für das die Bedingung gilt (*verpachtet: nein* = Flurstücke ohne aktives Pachtlos); die Pachtflächen zeigen genau die passenden Lose |
| **Lage** (*+ Räumliche Regel*) | liegt (teilweise) in, liegt ganz in, höchstens *n* m entfernt von – Objekten eines Layers des Projekts (alle oder *nur ausgewählte*), z. B. Wasserschutzgebieten | Flurstücke bzw. Pachtflächen in dieser Lage; bloßes Angrenzen zählt nicht als „liegt in“ |

Auswahlwerte (Status, Nutzungsart, Gemarkung …) wählen Sie per Haken, auch mehrere. Relative Datumsangaben wie „in den nächsten 6 Monaten“ beziehen sich immer auf den heutigen Tag – auch in gespeicherten Vorlagen. Bei der Lage übernimmt die Regel die Gebiete des Layers; eine gespeicherte Vorlage gilt daher auch, wenn der Layer später nicht mehr im Projekt ist (die Zeile nennt Layer und Anzahl der Objekte; ein anderer Layer lässt sich jederzeit wählen). Sehr große Gebiete werden dafür leicht vereinfacht. Die Trefferzahl unter dem SQL-Ausdruck zeigt sofort, wie viele Flurstücke übrig bleiben.

Die Tabelle darunter zeigt die **Verträge zu den Flurstücken**:
- nach einer **Suche** die Verträge auf den gefundenen Flurstücken,
- sind Flurstücke in der Karte **ausgewählt**, die Verträge auf diesen Flurstücken,
- sonst bei aktivem **Kartenfilter** die Verträge auf allen gefilterten Flurstücken,
- nach einem Klick mit *Karte klicken* das Ergebnis dieser Abfrage (mit Flurstücksangaben und Eigentümer).

Jeder Vertrag erscheint mit seinem Pächter nur **einmal**; liegen mehrere Pachtlose desselben Vertrags auf den Flurstücken (z. B. nach dem Teilen), stehen sie gemeinsam in der Spalte *Pachtlose* (Datenmodus). Über der Tabelle steht, worauf sich die Liste bezieht. Ein Doppelklick öffnet den Vertrag. **Gliederung** öffnet die Teilflächen des ausgewählten bzw. abgefragten Flurstücks (Abschnitt 5.5, „Gliederung des Flurstücks pflegen“).

<!-- hilfe: navigator-aufgaben -->
#### Tab „Aufgaben“

![Navigator, Tab Aufgaben](bilder/10_navigator_aufgaben.png)

*Abb. 7: Tab „Aufgaben“ mit offener ALKIS-Fortführung und der Arbeitsliste „Aktive Verträge ohne Vertragsscan“.*

Der Abschnitt **Doppelt verpachtete Flurstücke** listet Flurstücke, auf denen sich Lose verschiedener Verträge überlappen – typisch nach dem Import, wenn mehrere Verträge dasselbe Flurstück als Ganzes führen. Doppelklick oder **„Aufteilen“** öffnet dafür **Flurstück aufteilen** (Abschnitt 5.5, Schritt 4); Lose überlagernder Nutzungsarten (Abschnitt 5.9.1) zählen nicht.

Die Arbeitsliste: **Aufgaben** (Abschnitt 5.4.4) – wahlweise *Fällige*, *Alle laufenden* oder *Abgeschlossene*, gefiltert nach *Zuständig* (auch „Meine“), *Kategorie* und *Priorität*; überfällige rot; *Neu* legt eine freie Aufgabe an (Pfeil daneben: *Aus Kriterien …*), dazu *Bearbeiten*, *Erledigt*, *Wiedervorlage*, *Verwerfen*, *Wieder öffnen* und *Löschen* – **ALKIS-Fortführungen** (Assistent öffnen, Abschnitt 5.7), **auslaufende Verträge** (Ende in höchstens 180 Tagen; bereits abgelaufene rot) und **aktive Verträge ohne Vertragsscan** (eingeklappt; Schaltfläche *Vertragsscan*, Abschnitt 5.9.5). Die Zahl im Tab-Titel zählt Fortführungen, fällige Aufgaben und auslaufende Verträge. Ein Doppelklick öffnet den Vertrag – bei einer freien Aufgabe die Aufgabe selbst.

<!-- hilfe: vertragsdetails -->
### 5.3.5 Die Vertragsdetails (unter der Karte)

Die Kopfzeile nennt Vertragsnummer, Pächter und Status des ausgewählten Vertrags.

![Vertragsdetails, Tab Übersicht](bilder/15_detail_uebersicht.png)

*Abb. 8: Tab „Übersicht“ des ausgewählten Vertrags.*

![Vertragsdetails, Tab Pachtflächen](bilder/11_detail_pachtflaechen.png)

*Abb. 9: Tab „Pachtflächen“ – links die Pachtlose des Vertrags, rechts der ALKIS-Flurstücksbezug des ausgewählten Loses.*

| Tab | Inhalt |
| :--- | :--- |
| **Übersicht** | vier Abschnitte: *Vertrag* (Nummer, Status, Art, Laufzeit …), *Summen* (Pachtlose, Gesamtfläche, Jahrespacht, Zahlungsweise), *Pächter* und *Besondere Vereinbarungen*; *Bearbeiten*, *Zoom* |
| **Pachtflächen** | die Pachtlose mit Nutzungsart, Fläche, Pachtzins (nur bei Pachtzinsberechnung), Flurstücken und **„Zuletzt bearbeitet“**; daneben der **ALKIS-Flurstücksbezug** des gewählten Loses mit Status, Pacht-Schnittfläche, Anteil und historisierten Vorgängern sowie seine **Bearbeitungen** (Abschnitt 5.6); *Fläche hinzufügen* (Abschnitt 5.5), *Fläche bearbeiten*, *Beenden*, *Wieder aktivieren*, *Löschen*, *Beendete anzeigen* (Abschnitt 5.6), *Zoom*; mehrere Lose mit Strg+Klick markieren |
| **Dokumente** | Lagepläne, Vertragsscans und sonstige Dokumente des Vertrags; *Dokument hinzufügen*, *Öffnen*, *Speichern unter*, *Angaben ändern*, *Löschen*, *Als aktive Version setzen*, *Ältere Versionen anzeigen* (Abschnitt 5.9) |
| **Aufgaben** | Aufgaben zum Vertrag – auch solche, in deren Liste der Vertrag steht – mit Fälligkeit, Status, Zuständigkeit, Priorität und Wiederholung; *Neu*, *Bearbeiten*, *Erledigt*, *Wiedervorlage*, *Verwerfen*, *Löschen*, *Abgeschlossene anzeigen* (Abschnitt 5.4.4) |
| **Vorgang** | die lückenlose Dokumentation des Vertrags (Abschnitt 5.9.11): alle Aktionen chronologisch – Katasterfortführungen, Flächenbearbeitungen (mit Grund und Fläche vorher/nachher), beendete, wieder aktivierte und gelöschte Pachtflächen (Abschnitt 5.6), Vertragswechsel, Zusammenführungen, Dokumente, Aufgaben und jede Änderung der Angaben; wahlweise nur fachlich, mit Bearbeitungen oder komplett. |

![Vertragsdetails, Tab Dokumente](bilder/12_detail_dokumente.png)

*Abb. 10: Tab „Dokumente“ mit einem Lageplan und einem sonstigen Dokument.*

### 5.3.6 Arbeitsmodi, Spalten, Sortierung & Tastenkürzel

- **Kartenmodus / Datenmodus** (`Strg+Umschalt+D`): Der Kartenmodus zeigt in den Listen nur die wichtigsten Spalten und lässt der Karte möglichst viel Platz. Der Datenmodus vergrößert Navigator und Vertragsdetails und blendet alle Spalten ein – etwa *Beginn*, *Ende*, *Fläche*, *Pacht/Jahr*, *Aktenzeichen*, *Lageplan* und *Vertragsscan* in der Vertragsliste.
- **Spalten wählen**: Rechtsklick auf einen Tabellenkopf blendet Spalten ein oder aus; die Auswahl wird je Modus gespeichert.
- **Sortieren**: Ein Klick auf einen Spaltenkopf sortiert die Tabelle, ein weiterer Klick kehrt die Reihenfolge um. Zahlen, Beträge, Prozente und Datumsangaben werden dabei numerisch sortiert. Das gilt für die Tabellen im Navigator und im Detail-Tab *Dokumente* (dort Größe nach Bytes, „Erstellt am“ mit Uhrzeit, Version als Zahl).
- **Abschnitte** mit ▸/▾ lassen sich auf- und zuklappen. Tabs, Modus und Fensteranordnung bleiben über Neustarts erhalten.
- **Hilfe an Ort und Stelle**: Jeder Dialog hat einen Knopf **„Hilfe“**; **F1** öffnet dieselbe Hilfe. Im Navigator und in den Vertragsdetails zeigt das **„?“** rechts neben den Tabs die Hilfe zum aktiven Tab. Die Hilfe erscheint in einem eigenen Fenster mit dem passenden Abschnitt dieser Anleitung und bleibt offen, während Sie weiterarbeiten (Menü *Pachtverwaltung → Hilfe → Handbuch …* zeigt das Inhaltsverzeichnis).
- **Nach einem Update** erscheint beim ersten Start einmal oben über der Karte der Hinweis *„Kommunale Pachtverwaltung – aktualisiert auf Version …“* mit den Knöpfen **„Was ist neu …“** und **„Handbuch …“**. Beides finden Sie auch später jederzeit im Menü *Pachtverwaltung*.
- **Leere Listen** nennen den nächsten Schritt, z. B. *„Noch keine Pachtfläche. „Fläche hinzufügen“ …“* oder *„Kein Vertrag passt zu Suche und Filter.“* Die Hinweistexte in den Dialogen sind kurz gehalten; Einzelheiten stehen jeweils unter **Hilfe** (F1).

| Tastenkürzel | Funktion |
| :--- | :--- |
| `Strg+Umschalt+F` | Vertragssuche |
| `Strg+Umschalt+P` | Vertrag in Karte klicken |
| `Strg+Umschalt+D` | Karten-/Datenmodus |
| `Strg+Umschalt+X` | Auswahl aufheben (Karte und Navigator) |

<!-- hilfe: info -->
### 5.3.7 Über die Pachtverwaltung
**Pachtverwaltung → Hilfe → Über die Pachtverwaltung …** nennt Programm und installierte Version, beschreibt kurz, was die Anwendung kann, und führt die Mitwirkenden auf:

| Name | Rolle |
| :--- | :--- |
| Knut Wehr | Software Engineer |
| Jens Rieso | Product Owner |

Der Abschnitt **Lizenz** nennt Copyright und Lizenz: Das Plugin ist freie Software unter der GNU General Public License, Version 3 oder später, und wird ohne jede Gewährleistung bereitgestellt. Die Links öffnen den Lizenztext (`LICENSE`), die Hinweise zu Urhebern und Ursprung (`NOTICE`) und die Lizenzen der mitgelieferten Komponenten Dritter (`THIRD-PARTY-NOTICES.md`); alle drei liegen im Plugin-Ordner.

Darunter stehen die **Systemangaben** – Version von Plugin, QGIS, Qt und Python, Betriebssystem sowie die verbundene Datenbank mit PostgreSQL- und PostGIS-Version. **Systemangaben kopieren** legt sie in die Zwischenablage, z. B. für eine Fehlermeldung. *Was ist neu …* und *Handbuch …* öffnen die Hilfe.

## 5.4 Pächter (Stammdaten) & Pachtverträge anlegen

Ein neuer Vertrag entsteht meist in vier Schritten: Pächter anlegen (5.4.1), Vertrag anlegen (5.4.2), Pachtflächen zuordnen (5.5) und Lageplan erzeugen (5.9.2). Alternativ lesen Sie den Vertrag aus dem Vertragsscan ein (5.9.5).

<!-- hilfe: paechter-anlegen -->
### 5.4.1 Neuen Pächter anlegen
1. Wählen Sie **„Neuer Pächter …“** – im Navigator-Tab *Pächter*, im Menü *Pachtverwaltung → Verträge* oder direkt im Vertragsdialog über `+ Neuer Pächter`.
2. Füllen Sie die Stammdaten aus (Pflichtfelder sind mit * markiert):
   - **Partei-Nr. / Debitor***: eindeutige Nummer, z. B. `P-2026-004` (das Jahr ist vorbelegt).
   - **Rolle**: `PAECHTER` (Standard), `BEWIRTSCHAFTER` (abweichender Bewirtschafter beim Pflugtausch) oder `VERPAECHTER` (falls die Kommune selbst Flächen zupachtet).
   - **Anrede, Nachname / Hofname*, Vorname**: z. B. `Hof Schulze-Berge GbR`.
   - **LW-Betriebsnummer**: landwirtschaftliche Betriebsnummer (InVeKoS).
   - **Anschrift, Telefon, E-Mail**.
   - **IBAN & HKR-Kassenzeichen**: Bankverbindung und Kassenzeichen für die Schnittstelle zur Stadtkasse/Kämmerei.
3. Klicken Sie auf **Speichern**. Der Pächter erscheint im Tab *Pächter* und steht in allen Verträgen zur Auswahl.

![Dialog Neuer Pächter](bilder/16_dialog_paechter.png)

*Abb. 11: Dialog „Neuen Pächter / Vertragspartei anlegen“.*

<!-- hilfe: vertrag-anlegen -->
### 5.4.2 Neuen Pachtvertrag anlegen oder bearbeiten

![Dialog Pachtvertrag bearbeiten](bilder/04_dialog_vertrag_bearbeiten.png)

*Abb. 12: Dialog zum Anlegen und Bearbeiten eines kommunalen Pachtvertrags.*

1. Klicken Sie im Navigator-Tab *Verträge* auf **„Neu“** bzw. – für einen ausgewählten Vertrag – auf **„Bearbeiten“** (auch im Menü *Pachtverwaltung → Verträge* und im Tab *Übersicht*).
2. Erfassen Sie die Vertragsdaten:
   - **Vertragsnummer**: z. B. `PV-2024-001`.
   - **Pächter**: Auswahl aus der Dropdown-Liste.
   - **Vertragsart**: z. B. Landpacht, Kleingarten, Jagdpacht, Gestattung oder Sonstiges – die Liste pflegen Sie in den Stammdaten (Seite *Vertragsarten*, Abschnitt 5.9.1).
   - **Status**: `ENTWURF`, `AKTIV`, `GEKUENDIGT`, `ABGELAUFEN` oder `RUHEND`.
   - **Pachtbeginn & Pachtende**: z. B. `01.10.2024` bis `30.09.2030`.
   - **Kündigungsfrist & Auto-Verlängerung**: z. B. `6 Monate` Frist, `1 Jahr` automatische Verlängerung.
   - **Zahlungsweise**: `JAEHRLICH`, `HALBJAEHRLICH`, `QUARTALSWEISE` oder `MONATLICH`.
   - **Jahrespacht**: der jährliche Pachtzins des Vertrags; „keine Angabe“ lässt das Feld leer. Ist in den Stammdaten die **Pachtzinsberechnung** eingeschaltet (Abschnitt 5.9.1), heißt das Feld **Pauschalpacht (optional)**: Lassen Sie es dann auf `0,00 €`, damit die Datenbank die Jahrespacht automatisch als Summe aller zugeordneten Pachtflächen berechnet.
   - **Aktenzeichen (DMS)**: Verweis auf die Akte im Dokumentenmanagement.
   - **Besondere Vereinbarungen**: Freitext für Pflegeauflagen, Gewässerrandstreifen, Knickpflege etc.
3. Klicken Sie auf **Speichern**. Die Pachtflächen ordnen Sie anschließend zu (Abschnitt 5.5).

> **Tipp:** Liegt der Vertrag nur auf Papier vor, kann er auch über **„Vertragsscan einlesen …“** angelegt werden – die Angaben werden dabei aus dem PDF ausgelesen und vorgeschlagen (Abschnitt 5.9.5).

<!-- hilfe: vertraege-zusammenfuehren -->
### 5.4.3 Einzeln erfasste Verträge zusammenführen
Wurden die Flächen eines Pächters fälschlich als mehrere Einzelverträge erfasst (z. B. ein Vertrag je Flurstück), lassen sie sich zu **einem** Vertrag zusammenführen.

1. Einen der Verträge auswählen und **„Verträge zusammenführen …“** wählen (Tab *Verträge* oder Menü *Pachtverwaltung → Verträge*).
2. Der Dialog zeigt alle aktuellen Verträge **dieses Pächters** mit Laufzeit, Losen, Fläche, Pauschalpacht und Dokumenten. In der Spalte **Ziel** den Vertrag wählen, der bestehen bleibt, und in **Einbeziehen** die Verträge ankreuzen, die in ihn übernommen werden („Alle einbeziehen“ hilft bei vielen Einzelverträgen).
3. **Pauschalpacht** wählen: Wert eines der Verträge, Summe aller Pauschalbeträge oder „Keine Pauschalpacht“ (dann gilt die Summe der Pachtlose). Ohne Pachtzinsberechnung heißt die Auswahl **Jahrespacht** (Wert eines Vertrags, Summe der Jahrespachten oder keine Angabe).
4. Hinweise prüfen und **„Zusammenführen …“** bestätigen.

![Dialog Verträge zusammenführen](bilder/23_dialog_zusammenfuehren.png)

*Abb. 13: Dialog „Verträge zusammenführen“ – Zielvertrag PV-2024-001, zwei Einzelverträge desselben Pächters werden einbezogen.*

**Was passiert:**
- Alle **Pachtflächen** (mit Flurstücksbezügen), das **Revisions-Log** und die **Dokumente** wechseln zum Zielvertrag. Gleichnamige Lose erhalten den Zusatz „(aus *Vertragsnummer*)“, z. B. „Los 1 (aus PV-2024-007)“.
- **Vertragsscans** werden als ältere Versionen angehängt; die aktive Version des Zielvertrags bleibt aktiv. **Lagepläne** der übrigen Verträge entfallen – die Anwendung bietet an, den Lageplan des Zielvertrags neu zu erzeugen.
- Vertragsnummer, Laufzeit, Status und Fristen bleiben die des Zielvertrags; Abweichungen werden vorher als Warnung angezeigt. Besondere Vereinbarungen der übrigen Verträge werden mit Herkunft angehängt, dazu der Vermerk „Zusammengeführt am … aus: …“.
- Die übrigen Verträge werden **gelöscht**. Im Revisions-Log des Zielvertrags steht je übernommener Fläche ein Eintrag `VERTRAG_ZUSAMMENFUEHRUNG`.

**Nicht möglich:** Verträge verschiedener Pächter sowie Verträge mit Vorversionen aus Nachträgen als Quellvertrag (sie können aber Zielvertrag sein). Das Zusammenführen lässt sich nicht rückgängig machen – vorher ggf. eine Sicherung (*Sicherung / Transfer*) anlegen.

<!-- hilfe: aufgaben-vertrag -->
### 5.4.4 Aufgaben
**Aufgaben** halten fest, was zu tun ist – z. B. „Pachtzins prüfen“ oder „Kündigungsfrist prüfen“. Werden sie fällig, erscheinen sie im Navigator-Tab **Aufgaben**. Es gibt
- **Aufgaben am Vertrag** – angelegt in den Vertragsdetails, Tab **Aufgaben**, mit **Neu …**. Ihre Fälligkeit kann sich auf das Pachtende beziehen.
- **freie Aufgaben** ohne Bezug auf einen Vertrag, z. B. „Flächenbegehung“ – angelegt im Navigator-Tab *Aufgaben* mit **Neu …** oder über **Pachtverwaltung → Aufgaben → Neue Aufgabe …**.

Die früheren **Erinnerungen** sind beim Update zu Aufgaben am Vertrag geworden; Vorschläge und Standard-Vorlauf wurden übernommen.

<!-- hilfe: aufgabe -->
#### Aufgabe anlegen und bearbeiten

| Angabe | Hinweis |
| :--- | :--- |
| **Titel*** | frei; die Liste bietet die Vorschläge aus den Stammdaten an |
| **Bezug** | der Vertrag bzw. „keiner (freie Aufgabe)“ |
| **Kategorie** | z. B. *Fristen*, *Kontrolle*; Liste aus den Stammdaten, frei ergänzbar |
| **Priorität**, **Status** | *hoch*, *normal*, *niedrig*; *offen*, *in Arbeit* oder *zurückgestellt*. Eine zurückgestellte Aufgabe erscheint erst ab dem Fälligkeitstag in den Aufgaben, nicht schon mit Vorlauf. |
| **Zuständig** | ein Bearbeiter aus den Stammdaten (Seite *Ersteller*); bei neuen Aufgaben vorbelegt mit Ihnen, wenn dort Ihr Anmeldename hinterlegt ist |
| **Fällig** | *festes Datum*, *ohne Termin* – oder bei Aufgaben am Vertrag relativ: *vor Pachtende* bzw. *vor Ablauf der Kündigungsfrist* (Pachtende minus Kündigungsfrist) mit *n Monate vorher*. Relative Fälligkeiten folgen Änderungen am Vertrag; bei unbefristeten Verträgen gibt es sie nicht. Die Vorschau zeigt das berechnete Datum. |
| **Vorlauf** | so viele Tage vor der Fälligkeit erscheint die Aufgabe im Tab Aufgaben (Vorgabe aus den Stammdaten); Aufgaben ohne Termin stehen sofort dort |
| **Wiederholung** | einmalig, jährlich, halbjährlich, vierteljährlich, monatlich oder alle *n* Jahre (nur bei festem Datum) |
| **Beschreibung** | optional: was zu tun ist |

![Dialog Aufgabe](bilder/32_dialog_aufgabe.png)

*Abb. 13a: Freie Aufgabe ohne Termin, in Arbeit, mit Kategorie, Zuständigem und Beschreibung.*

Im Tab **Notizen** halten Sie den Verlauf fest, z. B. „Pächter angerufen, Rückruf bis Freitag“. **Notiz hinzufügen** speichert sofort mit Datum und Bearbeiter – auch ohne *Speichern*, bei einer neuen Aufgabe nach dem ersten Speichern. Darunter steht, wer die Aufgabe wann angelegt, zuletzt geändert und abgeschlossen hat. Abgeschlossene Aufgaben zeigt der Dialog schreibgeschützt; Notizen sind weiter möglich.

Ist an der Aufgabe eine **Prüfliste der Dokumentprüfung** gespeichert (Abschnitt 5.9.10), nennt *Bezug* sie, und **Prüfliste öffnen …** öffnet sie im gespeicherten Stand zum Weiterarbeiten.

![Vertragsdetails, Tab Aufgaben](bilder/25_detail_aufgaben.png)

*Abb. 14: Tab „Aufgaben“ am Vertrag mit einer jährlichen und einer relativ zur Kündigungsfrist berechneten Aufgabe.*

**Im Tab Aufgaben** steht eine Aufgabe in der Listenauswahl *Fällige* ab *Fällig am − Vorlauf*; überfällige stehen oben und sind rot. *Alle laufenden* zeigt auch künftige Aufgaben, *Abgeschlossene* die erledigten und verworfenen (zuletzt abgeschlossene zuerst; *Wieder öffnen* setzt eine davon zurück auf „offen“). **Zuständig: Meine** erscheint, sobald Ihr Anmeldename bei einem Bearbeiter hinterlegt ist (Stammdaten → Ersteller). Listenauswahl und Filter merkt sich die Anwendung. Dort und am Vertrag können Sie eine Aufgabe
- **erledigen** – mit optionaler Notiz. Bei einer Wiederholung legt die Anwendung gleich die nächste Aufgabe an, z. B. ein Jahr später;
- **wieder vorlegen** – in 7, 14 oder 30 Tagen oder zu einem gewählten Datum;
- **verwerfen** – wenn sie hinfällig ist; eine Wiederholung endet damit.

#### Aufgaben aus einer Auswahl
Soll dieselbe Aufgabe für viele Objekte erledigt werden – z. B. „Pachtzins anpassen“ für alle Verträge eines Gebiets –, legen Sie **eine** Aufgabe mit einer **Liste** an. Die Liste kann Verträge, Pächter oder Pachtlose enthalten:

| Auswahl | Weg |
| :--- | :--- |
| **Verträge** | im Tab *Verträge* mehrere markieren (`Strg`/`Umschalt`) → Glocken-Symbol **Aufgabe …** in der Leiste oder Rechtsklick → *Aufgabe für … markierte Verträge* |
| **Pächter** | im Tab *Pächter* markieren → **Aufgabe …** in der Leiste oder Rechtsklick |
| **Pachtlose** | im Detail-Tab *Pachtflächen* markieren – oder Pachtflächen in der Karte auswählen – → **Aufgabe für Pachtlose …** (Leiste oder Menü *Pachtverwaltung → Aufgaben*) |
| **Ergebnis der räumlichen Abfrage** | **Als Aufgabe …** → mit den betroffenen Verträgen bzw. den gefundenen Pachtlosen (Abschnitt 5.8.1) |

Der Dialog zeigt die übernommenen Objekte im Tab **Liste**; nicht gewünschte nehmen Sie mit **Entfernen** heraus. Gespeichert wird die Liste mit der Aufgabe.

![Dialog Aufgabe, Tab Liste](bilder/33_dialog_aufgabe_liste.png)

*Abb. 13b: Aufgabe mit zwei Verträgen in der Liste – einer ist erledigt.*

Bei einer gespeicherten Aufgabe ist die Liste eine **Checkliste**:
- **Haken** setzen, wenn ein Objekt erledigt ist – wird sofort mit Datum und Bearbeiter gespeichert. Der Tab zeigt den Fortschritt, z. B. *Liste (1/2)*; in den Listen der Aufgaben steht er unter *Bezug*.
- **Notiz …** hält das Ergebnis je Objekt fest, z. B. „Pächter verlängert“.
- **Vertrag öffnen** (oder Doppelklick) zeigt den Vertrag des Objekts im Navigator und in den Vertragsdetails.
- **Entfernen** nimmt Objekte aus der Liste.
- Die Aufgabe erscheint auch am Vertrag (Tab *Aufgaben*, Bezug „in der Liste“), wenn der Vertrag, sein Pächter oder eines seiner Pachtlose in der Liste steht.
- Bei einer **wiederkehrenden** Aufgabe übernimmt die Folgeaufgabe die Liste, alle Haken sind wieder offen – außer die Liste stammt aus Kriterien (siehe unten).

<!-- hilfe: aufgabe-kriterien -->
#### Aufgabe aus Kriterien
Statt Objekte einzeln zu markieren, beschreiben Sie, **welche** Verträge, Pächter oder Pachtlose gemeint sind – z. B. *alle Verträge, die in 2 Monaten auslaufen, der Nutzungsart Grünland zugeschrieben sind und mehr als 3 ha haben*. Aufruf: **Pachtverwaltung → Aufgaben → Aufgabe aus Kriterien …** oder im Tab *Aufgaben* der Pfeil neben **Neu** → *Aus Kriterien …*.

1. **Gesucht:** *Verträge*, *Pächter* oder *Pachtlose* – und ob **alle** Bedingungen oder **mindestens eine** erfüllt sein müssen.
2. **Bedingungen** zusammenstellen; **+ Bedingung** fügt eine Zeile hinzu, **✕** entfernt sie. Je Zeile: Merkmal, Vergleich, Wert.
3. Darunter stehen die Bedingungen als Satz und die **Treffer von heute**. Fehlt ein Wert, nennt ein roter Hinweis die Zeile.
4. **Aufgabe anlegen …** öffnet den Dialog *Aufgabe* mit den Treffern als Liste und einem Titelvorschlag.

| Gesucht | Merkmale (Auswahl) |
| :--- | :--- |
| **Verträge** | Status, Vertragsart, Pachtende, Ablauf der Kündigungsfrist, Pachtbeginn, **Hauptnutzung** (Nutzungsart mit der größten Fläche), *enthält Nutzungsart*, **Fläche (ha)** der aktiven Pachtlose, Jahrespacht, Gemarkung, *hat Dokument* (z. B. „ist keiner von: Pachtvertrag (Scan)“), Pächter, Aktenzeichen, aktuelle Version |
| **Pachtlose** | Nutzungsart, Fläche (ha), Gemarkung, Bezeichnung, Teilfläche eines Flurstücks, Vertragsstatus, Vertragsart, Pachtende, Pächter |
| **Pächter** | Name, Ort, Anzahl aktiver Verträge, Fläche aktiver Verträge, *pachtet Nutzungsart*, Pachtende eines aktiven Vertrags |

Datumsangaben vergleichen Sie relativ – *in den nächsten … Monaten*, *in den letzten … Monaten*, *liegt zurück* – oder mit einem festen Datum (*vor dem*, *ab dem*); *ist leer* findet z. B. unbefristete Verträge. Ihr Beispiel lautet: *Pachtende* in den nächsten 2 Monaten, *Hauptnutzung* ist einer von Grünland, *Fläche (ha)* größer als 3.

![Dialog Aufgabe aus Kriterien](bilder/34_dialog_kriterien.png)

*Abb. 13c: Kriterien für aktive Verträge mit Hauptnutzung Ackerland und mehr als 3 ha – zwei Treffer im Beispielbestand.*

Die **Kriterien bleiben an der Aufgabe gespeichert**. Im Tab *Liste* stehen sie über der Checkliste:
- **Neu ermitteln** hängt Objekte an, die die Kriterien inzwischen erfüllen; vorhandene behalten Haken und Notiz.
- **Kriterien ändern …** öffnet den Baukasten mit den gespeicherten Bedingungen; danach wird die Liste ergänzt.
- Bei einer **wiederkehrenden** Aufgabe ermittelt die Anwendung die Liste der Folgeaufgabe **neu**, sobald diese im Tab *Aufgaben* erscheint (ab *Fällig am − Vorlauf*). „In den nächsten 2 Monaten“ gilt dann ab diesem Tag – eine monatliche Aufgabe findet so jeden Monat die gerade auslaufenden Verträge.
- Erfüllt heute kein Objekt die Kriterien, fragt die Anwendung nach; für eine wiederkehrende Aufgabe kann die erste Liste leer sein.

Weitere Hinweise:
- Abgeschlossene Aufgaben bleiben mit Datum, Bearbeiter und Notiz erhalten (**Abgeschlossene anzeigen**).
- Fällige Aufgaben zählen in der Aufgaben-Zahl mit. In der **Vertragsliste** markiert 🔔 einen Vertrag mit fälliger Aufgabe; der Filter **„mit fälliger Aufgabe“** zeigt nur diese Verträge.
- Beim ersten Verbinden einer QGIS-Sitzung meldet die Anwendung die Zahl fälliger Aufgaben.
- Aufgaben an Verträgen mit Status *Abgelaufen* oder *Gekündigt* werden nicht ausgewertet. Beim Zusammenführen wandern sie zum Zielvertrag.
- Vorschläge für Titel, Kategorien und den Standard-Vorlauf pflegen Sie unter **Stammdaten → Aufgaben**, die Bearbeiter und ihren Anmeldenamen unter **Stammdaten → Ersteller**.

<!-- hilfe: vertrag-kopieren -->
### 5.4.5 Vertrag kopieren oder vervielfältigen
Aus einem bestehenden Vertrag entstehen neue Verträge mit denselben Konditionen – etwa ein **Folgevertrag** bei einem Pächterwechsel oder viele gleichartige **Kleingartenverträge**. Markieren Sie den Vertrag und wählen Sie **„Vertrag kopieren / vervielfältigen …“** (Leiste und Rechtsklick im Tab *Verträge*, Menü *Pachtverwaltung → Verträge*).

![Dialog Vertrag kopieren](bilder/40_dialog_vertrag_kopieren.png)

*Abb. 13a: Vervielfältigen auf drei Verträge – je Zeile Vertragsnummer und Pächter.*

**Einen neuen Vertrag erstellen:** Vertragsnummer und Pächter (derselbe oder ein anderer; **„+ Neuer Pächter“** legt einen an) angeben und wählen, was mit den **Pachtflächen** geschieht:
- **umhängen – Folgevertrag:** Am Tag **„Wechsel zum“** enden die Pachtlose im bisherigen Vertrag und gehen als neue Lose an den neuen Vertrag über (eine Gliederung des Flurstücks bleibt erhalten). Der bisherige Vertrag endet am Vortag; sein Status wird *Abgelaufen* – liegt der Wechsel in der Zukunft, *Gekündigt*. Beide Verträge vermerken den Wechsel im Revisions-Log.
- **kopieren:** Der neue Vertrag erhält Kopien der Pachtlose, der bisherige bleibt unverändert. Beide verpachten dann dieselben Flächen – die Prüfung meldet eine **Doppelverpachtung** (Abschnitt 5.8), bis Sie die Flächen anpassen.
- **nicht übernehmen:** Der neue Vertrag hat zunächst keine Pachtflächen.

**Vervielfältigen:** Die Anzahl der neuen Verträge wählen; je Zeile stehen Vertragsnummer und **Pächter**. Mit Tippen im Pächterfeld suchen Sie; **„Pächter der markierten Zeile für alle“** übernimmt einen Pächter in alle Zeilen. Vervielfältigte Verträge erhalten **keine Pachtflächen** – ordnen Sie sie danach je Vertrag zu (Abschnitt 5.5).

**Vertragsnummern** schlägt die Anwendung als Ursprung plus Zähler vor (aus `PV-2024-001` wird `PV-2024-001-1`, `-2`, …; vergebene Nummern werden übersprungen). Sie lassen sich vor dem Erstellen ändern.

**Für die neuen Verträge** gelten der gewählte **Status** (Vorgabe: *Entwurf*, beim Umhängen *Aktiv*) und – wenn die Laufzeit nicht übernommen wird – der **Pachtbeginn**. Unter **„Aus dem Vertrag übernehmen“** stehen die Angaben, die kopiert werden: Vertragsart, Pachtbeginn und Pachtende, Kündigungsfrist und Verlängerung, Zahlungsweise und Fälligkeit, Jahrespacht, Aktenzeichen, besondere Vereinbarungen und der Entwurf des Vertragstexts (Abschnitt 5.9.7). Die Vorauswahl stellen Sie unter **Stammdaten → Verträge** ein; im Dialog lässt sie sich bei jedem Kopieren ändern. Nicht übernommene Angaben erhalten die Vorgaben eines neuen Vertrags (unbefristet, sechs Monate Kündigungsfrist, jährliche Zahlung zum 01.10., keine Jahrespacht). Aufgaben und Historie werden nicht kopiert.

**Dokumente übertragen** (nur beim Erstellen eines einzelnen Vertrags): Unter **„Dokumente übertragen“** stehen die Dokumente des bisherigen Vertrags je Dokumentart, z. B. *Pachtvertrag (Scan) (2)* für zwei Versionen. Angehakte Dokumente **wechseln** mit allen Versionen zum neuen Vertrag – sie werden nicht kopiert und gehören danach nur noch dem neuen Vertrag; der bisherige Vertrag behält sie nicht. Dokumente in der Dateiablage bleiben dabei an ihrem Speicherort. Vorgabe ist, nichts zu übertragen.

**Ⓚ – noch zu prüfen:** Neue Verträge erhalten das Kennzeichen **„Klon – noch zu prüfen“**: In der Vertragsliste steht **Ⓚ** vor der Nummer, und der Filter **„Ⓚ Klone, noch zu prüfen“** findet alle auf einen Blick. Die Vertragsnummer selbst bleibt unverändert. Nach dem Durchsehen entfernen Sie das Kennzeichen im Dialog *Vertrag bearbeiten* (Haken **„Ⓚ Klon – noch zu prüfen“**) oder für mehrere markierte Verträge per Rechtsklick **„Klon geprüft …“**. Nach einem Vervielfältigen zeigt die Liste nur die neuen Verträge („Filter aufheben“ zeigt wieder alle).

<!-- hilfe: vertrag-loeschen -->
### 5.4.6 Vertrag löschen
Verträge, die irrtümlich oder doppelt angelegt wurden – etwa nicht benötigte Kopien –, löschen Sie mit **„Vertrag löschen …“** (Rechtsklick im Tab *Verträge*, Menü *Pachtverwaltung → Verträge*). Mehrere Verträge markieren Sie vorher mit `Strg` bzw. `Umschalt`.

Gelöscht wird ein Vertrag nur, wenn
- ihm **keine Pachtflächen** mehr zugeordnet sind – auch keine beendeten Lose. Pachtflächen beenden und endgültig löschen Sie im Tab *Pachtflächen* (Abschnitt 5.6), oder Sie ordnen sie einem anderen Vertrag zu.
- **keine Dokumente** mehr an ihm hängen – auch keine älteren Versionen (Tab *Dokumente*).
- er **nicht Vorgänger eines Nachtrags** ist.

![Dialog Vertrag löschen](bilder/41_dialog_vertrag_loeschen.png)

*Abb. 13b: PV-2024-001 hat noch Pachtflächen und Dokumente und bleibt; die nicht benötigte Kopie wird gelöscht.*

Der Dialog prüft jeden markierten Vertrag: Grün steht „löschbar“ – mit dem, was dabei mit entfällt (Aufgaben am Vertrag samt Einträgen in Aufgabenlisten, die Historie, der Entwurf des Vertragstexts) –, rot der Grund, warum ein Vertrag bleibt. Geben Sie einen **Grund** an und bestätigen Sie **„Löschen“**; gelöscht werden nur die löschbaren Verträge. Die Löschung lässt sich nicht rückgängig machen.

Jede Löschung steht mit Datum, Vertragsnummer, Pächter, Grund und Bearbeiter im **Löschprotokoll** (Knopf **„Löschprotokoll …“** im Dialog); die Vertragsdaten zum Zeitpunkt der Löschung bleiben dort gespeichert. Das Löschprotokoll ist Teil der GeoPackage-Sicherung.

<!-- hilfe: paechter-loeschen -->
### 5.4.7 Pächter löschen oder deaktivieren
Einen Pächter, der **keinem Vertrag** mehr zugeordnet ist, können Sie **deaktivieren** oder **löschen**. Dazu im Tab *Pächter* einen oder mehrere Pächter markieren und **„Löschen / deaktivieren …“** wählen (Knopf in der Leiste oder Rechtsklick).

Als Zuordnung zählt **jeder** Vertrag, auch ein abgelaufener, gekündigter oder ein älterer Vertragsstand, denn der Vertrag nennt den Pächter dauerhaft. Pächter mit Vertrag zeigt der Dialog rot und lässt sie unverändert. Vorher können Sie die Verträge einem anderen Pächter zuordnen oder die Pächter vereinigen (Abschnitt 5.9.13).

Der Dialog nennt außerdem, wovon die Pächter noch **Bewirtschafter** sind und in welchen **Aufgabenlisten** sie stehen. Wählen Sie dann:
- **Deaktivieren** (Standard): Der Pächter bleibt mit allen Angaben erhalten, wird aber in Auswahllisten (Vertrag, Kopieren, Dokumentprüfung …) nicht mehr angeboten. Über Rechtsklick **„Reaktivieren“** steht er wieder zur Verfügung.
- **Löschen**: Der Pächter wird entfernt. Ist er Bewirtschafter einer Pachtfläche, wird dieses Feld geleert (das steht im Vorgang des Vertrags). Einträge in Aufgabenlisten entfallen; jede betroffene Aufgabe erhält eine **Notiz** mit Name, Partei-Nr. und Grund. „Keine Doublette“-Markierungen entfallen.

Geben Sie eine **Begründung** an. Ob sie Pflicht ist, legt der Aktionskatalog fest (*Stammdaten → Vorgänge*: „Pächter gelöscht“ bzw. „Pächter aktiviert bzw. deaktiviert“).

**Was erhalten bleibt:** Der **Vorgang des Pächters** bleibt vollständig bestehen. Beim Löschen hält er alle Angaben des Pächters (Name, Nr., Anschrift, Bankverbindung …) als Momentaufnahme fest und wird mit „Pächter gelöscht: Grund“ abgeschlossen. Ebenso bleiben alle Einträge in den Vorgängen der Verträge, im Löschprotokoll und in den übrigen Protokollen lesbar. Wegen der **Aufbewahrungspflicht** werden personenbezogene Angaben dort nicht geschwärzt. Den Vorgang eines gelöschten Pächters finden Sie über das **Vorgangsjournal** (Abschnitt 5.9.11).

**Liste filtern:** Über die Auswahl neben dem Suchfeld zeigt der Tab *Pächter* **aktive Pächter** (Standard), **aktive ohne Vertrag** (Kandidaten zum Aufräumen), **inaktive** oder **alle** Pächter. Inaktive Pächter erscheinen ausgegraut mit dem Zusatz „(inaktiv)“.

<!-- hilfe: teilflaeche-assistent -->
## 5.5 Pachtflächen zuordnen (Ganze Flurstücke vs. Teilflächen)

Um einem Vertrag Flächen zuzuweisen, wählen Sie den Vertrag im Navigator aus und klicken in den Vertragsdetails im Tab *Pachtflächen* auf **„Fläche hinzufügen“** (oder im Menü auf **„Pachtfläche hinzufügen …“**). Es öffnet sich der Assistent: Bezeichnung und Nutzungsart, Art der Pachtfläche, Flurstück(e) – und bei einer Teilfläche der Schritt **Flurstück aufteilen**.

### Schritt 1: Bezeichnung, Nutzungsart & Pachtpreis
- Vergeben Sie eine sprechende **Los-Bezeichnung** (z. B. `Los 1b - Mittelacker Süd (Teilfläche Flst. 102)`).
- Wählen Sie die **Nutzungsart** aus dem Katalog (Stammdaten, Seite *Nutzungsarten*, Abschnitt 5.9.1). Sobald Flurstücke gewählt sind, schlägt der Assistent die Nutzungsart vor, die im **ALKIS** für den größten Teil der Fläche eingetragen ist („Vorschlag aus ALKIS: Grünland“). Wählen Sie selbst eine Nutzungsart, bleibt Ihre Wahl.
- Nur bei eingeschalteter **Pachtzinsberechnung** (Abschnitt 5.9.1) erscheint der **Hektarpreis**: Der Standardpreis der Nutzungsart wird automatisch eingetragen und kann angepasst werden.

### Schritt 2: Art der Pachtfläche
- **Ganze Flurstücke** (Standard): Ein oder mehrere Flurstücke werden vollständig übernommen.
- **Teilfläche eines Flurstücks**: Nur ein Teil eines Flurstücks wird verpachtet.

### Schritt 3: Flurstück(e) wählen
- **Filter „Nur Eigentum der Gemeinde/Kommune“** (standardmäßig aktiv): zeigt nur kommunale Eigentumsflurstücke.
- **Ganze Flurstücke:** Setzen Sie das **Häkchen** vor jedem Flurstück, das ganz übernommen wird. Suchen Sie dazu z. B. `102` im Suchfeld.
- **Teilfläche:** Die Liste hat **keine Häkchen**. **Klicken** Sie das eine Flurstück an, das aufgeteilt wird.
- **Aus der Karte:** Wählen Sie die Flurstücke vorab im QGIS-Kartenfenster aus. Der Assistent übernimmt die Auswahl beim Öffnen, beim Aufteilen und beim Speichern, und zusätzlich mit **„Aus QGIS-Kartenauswahl übernehmen“**.
  - Die Auswahl darf auch in einem eigenen ALKIS-Layer Ihres Projekts liegen (Feld `gml_id`).
  - Bei **Teilfläche** genügt es auch, eine **Pachtfläche** (Layer *Pachtflächen / Schläge*) oder eine **Teilfläche** (Layer *Teilflächen (Gliederung)*) auszuwählen: Der Assistent übernimmt deren Flurstück.
  - Flurstücke außerhalb des Filters werden dabei ergänzt.

Bei **ganzen Flurstücken** klicken Sie jetzt auf **Speichern**. Bei einer **Teilfläche** heißt der Knopf **„Flurstück aufteilen …“**: Der Assistent schließt sich und öffnet den Assistenten *Flurstück aufteilen* (Schritt 4) mit diesem Flurstück und diesem Vertrag als Vorgabe.

![Assistent Pachtfläche hinzufügen](bilder/06_dialog_teilflaechen_assistent.png)

*Abb. 15: Der Assistent in der Art „Teilfläche eines Flurstücks“: Flurstück 102 angeklickt; „Flurstück aufteilen …“ führt weiter zu Schritt 4.*

<!-- hilfe: flurstueck-aufteilen -->
### Schritt 4: Flurstück aufteilen
**Flurstücksgliederung:** Ein geteiltes Flurstück besteht aus dauerhaften **Teilflächen** („TF 1“, „TF 2“ …), die es lückenlos überdecken. Jede Teilfläche ist **verpachtet** (einem Pachtlos zugeordnet) oder **unverpachtet**, z. B. Weg, Graben, Gehölz oder vorerst frei; auch unverpachtete Teilflächen bleiben mit ihren Kanten gespeichert.

Bei der Art **Teilfläche eines Flurstücks** öffnet „Flurstück aufteilen …“ diesen Assistenten. Denselben Assistenten erreichen Sie auch ohne Vertrag: Liegen auf einem Flurstück **mehrere Verträge** – nach dem Import hat dann jeder ein Los „ganzes Flurstück“ – oder soll ein Flurstück in einem Durchgang unter mehreren Pächtern aufgeteilt werden, finden Sie ihn im Tab *Flurstücke*, im Tab *Pachtflächen* (Flurstück des markierten Loses), im Tab *Aufgaben* unter **Doppelt verpachtete Flurstücke**, im Dialog *Gliederung des Flurstücks* und im Menü *Pachtverwaltung → Pachtflächen*. Der Assistent sieht das Flurstück als Ganzes:

1. **Übersicht:** Oben stehen alle aktiven Lose aller Verträge auf dem Flurstück mit Fläche und Anteil; eine **Doppelverpachtung** wird genannt. Lose einer **überlagernden Nutzungsart** (z. B. Jagd) bleiben unberührt.
2. **Schnittlinien:** Mit **„Linien zeichnen …“** zeichnen Sie **alle Linien auf einmal** über das ganze Flurstück – jede Linie ganz hindurch, über den Rand hinaus oder bis an eine andere Linie (Linienenden rasten dort ein). Endet eine Linie an ihrem Anfang, entsteht ein **Ausschnitt**. Rechtsklick oder Enter beendet die Linie, ein weiterer Rechtsklick übernimmt alle Linien; zwischendurch lassen sich Punkte ziehen, einfügen (Strg+Klick) und löschen (Umschalt+Klick). Die entstehenden **Teile** werden beim Zeichnen farbig angezeigt. **Zoomen und Verschieben** geht jederzeit, ohne das Zeichnen zu unterbrechen: Mausrad, mittlere Maustaste oder Leertaste gedrückt halten, Pfeiltasten. Wählen Sie dafür ein Werkzeug aus der QGIS-Werkzeugleiste (z. B. Verschieben oder Zoomen), wird das Zeichnen nur **pausiert**: Alle Linien – auch eine begonnene – bleiben stehen, und die Meldungsleiste über der Karte bietet **„Weiterzeichnen“**, **„Übernehmen“** und **„Abbrechen“**. **Vorhandene Teilflächenkanten** gelten mit, solange das Häkchen gesetzt ist.
3. **Teile zuordnen:** Jedes Teil gehört genau **einem** Los: einem **vorhandenen Los** (das Los *wird* dieses Teil – es bleibt kein Rest übrig), einem **neuen Pachtlos** in einem beliebigen Vertrag oder es bleibt **unverpachtet**. Ein Los kann nur **ein** Teil sein. Unveränderte Teile sind vorbelegt; bei Doppelverpachtung müssen Sie wählen. Die Spalte *Bisher* zeigt, welche Lose das Teil bisher überdecken.
4. **Zusammenfassung und Speichern:** Unten steht je Vertrag die Fläche vorher und nachher. Lose, die **kein Teil** bekommen und nirgends sonst Fläche haben, werden je Einstellung in den Stammdaten **beendet** oder **gelöscht**. Behält ein Vertrag dadurch **keine aktive Pachtfläche** mehr, steht er rot in der Zusammenfassung (für ihn entsteht dann z. B. kein Lageplan), und die Rückfrage wird zur Warnung mit „Nein“ als Vorgabe. Nach der Rückfrage (und ggf. der Jahrespacht) wird alles in einer Transaktion gespeichert; jede Änderung steht im Revisions-Log. Danach gibt es auf dem Flurstück keine Doppelverpachtung mehr.

Auch ohne neue Linien lässt sich so die **Zuordnung vorhandener Teilflächen ändern**, z. B. eine versehentlich doppelt verpachtete Restfläche dem richtigen Los geben.

**Mehrere Flurstücke gemeinsam aufteilen:** Soll eine Linie oder ein Ausschnitt über **mehrere aneinandergrenzende Flurstücke** laufen, wählen Sie diese Flurstücke zusammen in der Karte aus (Auswahl im Layer *ALKIS Flurstücke* bzw. Tab *Flurstücke*) und rufen **„Flurstück aufteilen …“** auf. Liegt ein markiertes Pachtlos auf mehreren Flurstücken, bietet der Aufruf **„alle … Flurstücke gemeinsam“** an.
- Die Flurstücke bilden ein **Gebiet**; sie müssen zusammenhängen, höchstens 30 auf einmal.
- Linien und geschlossene Linien zeichnen Sie wie oben – **über die Flurstücksgrenzen hinweg**. Ein Teil kann mehrere Flurstücke umfassen; sein **Pachtlos reicht dann über diese Flurstücke**.
- Vorhandene Grenzen zwischen Losen und unverpachteten Teilflächen bleiben Kanten (*Vorhandene Grenzen der Lose und Teilflächen gelten mit*). Die Grenzen zwischen den Flurstücken teilen nur, wenn Sie **„Flurstücksgrenzen teilen mit“** ankreuzen.
- Ein vorhandenes Los wird im Gebiet genau sein Teil; seine Fläche auf anderen, nicht gewählten Flurstücken bleibt.
- Nach dem Speichern führt die Anwendung die Gliederung wie gewohnt **je Flurstück**: Jedes Teil erscheint dort als Teilfläche; ein Flurstück, das ganz in einem Teil liegt, bleibt ungeteilt.

![Assistent Flurstück aufteilen](bilder/27_dialog_flurstueck_aufteilen.png)

*Abb. 15a: „Flurstück aufteilen“ – Flurstück 104 mit zwei Losen „ganzes Flurstück“ (doppelt verpachtet), eine Schnittlinie, zwei Teile, je Teil ein vorhandenes Los; unten die Zusammenfassung je Vertrag.*

**Darstellung beim Zeichnen:** Die Anwendung blendet die Füllungen der Flurstücke und Pachtflächen sowie die gelbe Auswahlmarkierung aus; das Flurstück ist **gelb mit dunklem Rand umrandet**. So bleibt ein **Orthofoto** aus Ihrem QGIS-Projekt sichtbar, z. B. die Grenze zwischen Acker und Wald. Mit **„Einrasten“** (Standard) rastet ein Punkt an Flurstücks-, Teilflächen- und Pachtflächengrenzen ein; ein **magentafarbenes Quadrat** zeigt das an. **Esc** oder ein anderes Kartenwerkzeug bricht ab.

Die Datenbank schneidet die Teile zusätzlich exakt an den amtlichen Grenzen des Flurstücks ab und hält die Gliederung lückenlos und überlappungsfrei, auch wenn eine Pachtfläche später mit den QGIS-Werkzeugen geändert wird. Beenden oder Löschen eines Pachtloses (Abschnitt 5.6) macht dessen Teilfläche wieder **unverpachtet**; die Gliederung bleibt erhalten.

![Kartenansicht Teilflächen Flst. 102](bilder/03_karte_teilflaechen_flst102.png)

*Abb. 16: Ergebnis in der QGIS-Karte – Das kommunale Flurstück 102 (`4,00 ha`) in Musterstadt ist exakt in eine Süd-Teilfläche (`60,00 %` = `2,40 ha`, Vertrag `PV-2024-001`) und eine Nord-Teilfläche (`40,00 %` = `1,60 ha`, Vertrag `PV-2025-002`) aufgeteilt.*

<!-- hilfe: gliederung -->
### Gliederung des Flurstücks pflegen
Über **„Gliederung des Flurstücks …“** (Tab *Flurstücke* im Abschnitt *Verträge zu den Flurstücken* oder Menü *Pachtverwaltung → Pachtflächen*) sehen Sie alle Teilflächen eines Flurstücks: Bezeichnung, Fläche, Anteil, Zuordnung (Los, Vertrag, Pächter oder „unverpachtet“) und Bemerkung. Das Flurstück wählen Sie vorher in der Karte aus oder fragen es ab (Suche, Auswahl oder *Vertrag in Karte klicken*). Unter der Liste steht, ob die Teilflächen das Flurstück **lückenlos und überlappungsfrei** überdecken. Markierte Teilflächen sind in der Karte **blau** hervorgehoben.

- **Umbenennen …** (oder Doppelklick): Bezeichnung (im Flurstück eindeutig, z. B. „Weg“ statt „TF 3“) und Bemerkung ändern.
- **Vertrag zuordnen …**: eine **unverpachtete** Teilfläche als neues Pachtlos einem Vertrag zuordnen (Vertrag, Los-Bezeichnung, Nutzungsart).
- **Zusammenlegen …**: mehrere markierte, **aneinandergrenzende** Teilflächen (Strg+Klick) zu einer zusammenlegen. Höchstens eine davon darf verpachtet sein; deren Pachtlos wird dann um die übrigen größer. Die Anwendung fragt vorher nach; die Vergrößerung steht im Revisions-Log. Bleibt danach nur eine Teilfläche übrig, ist das Flurstück wieder ungeteilt.
- **Zoom**: auf die markierten Teilflächen zoomen.
- **Flurstück aufteilen …**: neue Schnittlinien ziehen oder die Zuordnung der Teilflächen ändern (Abschnitt 5.5, Schritt 4).
- **Auflösen …**: alle Teilflächen entfernen – nur wenn **keine** davon verpachtet ist. Das ist der Weg für **übrig gebliebene Teilflächen**: Wird ein Pachtlos beendet oder gelöscht, bleibt seine Teilfläche bewusst als *unverpachtet* stehen; sie einem Vertrag zuzuordnen und das neue Los wieder zu löschen, ändert daran nichts. Das Flurstück ist danach ungeteilt.
- **Neu aufbauen …**: Teilflächen verwerfen und aus den Pachtlosen neu bilden – bei Lücken, Überlappungen oder wenn eine Teilfläche nicht zum Los passt. Bezeichnungen und Bemerkungen unverpachteter Teilflächen gehen dabei verloren.

Stimmt die Gliederung nicht, nennt der Dialog unter der Liste den **Befund** und die empfohlene Reparatur.

![Dialog Gliederung des Flurstücks](bilder/26_dialog_gliederung.png)

*Abb. 17: Gliederung des Demo-Flurstücks 102 mit zwei verpachteten Teilflächen und dem ausgeschnittenen, unverpachteten Feldgehölz.*

<!-- hilfe: gliederung-reparatur -->
### Gliederung prüfen und reparieren
**Pachtverwaltung → System → Gliederung prüfen und reparieren …** prüft die Gliederungen **aller** geteilten Flurstücke und listet, was nicht stimmt:

| Befund | Empfehlung |
| :--- | :--- |
| Teilflächen, keine davon verpachtet (übrig geblieben) | Gliederung auflösen |
| Flurstück in ALKIS nicht mehr aktuell | Gliederung auflösen – bei noch offener Fortführung keine Reparatur, erst den Fortführungs-Assistenten (Abschnitt 5.7) |
| nur eine Teilfläche | neu abgleichen (das Flurstück wird ungeteilt) |
| Lücke oder Überlappung über 1 m² | neu aufbauen |
| verpachtete Teilfläche weicht vom Pachtlos ab | neu abgleichen |
| Pachtlos überdeckt das Flurstück teilweise, Gliederung fehlt | neu abgleichen |

1. Zeilen mit **Haken** werden repariert; Haken entfernen, was bleiben soll. **Zoom** (oder Doppelklick) zeigt das Flurstück, **Gliederung öffnen …** den Dialog oben.
2. **Markierte reparieren** führt die Empfehlungen aus und prüft erneut. Pachtlose und Verträge ändern sich dabei nicht.
3. **Bericht kopieren** legt Befunde und ausgeführte Reparaturen als Text in die Zwischenablage – z. B. für eine Rückfrage bei der Betreuung.

<!-- hilfe: pachtflaechen -->
## 5.6 Pachtflächen nachträglich bearbeiten, beenden oder löschen

Den Umriss einer Pachtfläche können Sie auf zwei Wegen ändern. In beiden Fällen gilt:
- Die Datenbank berechnet Fläche, **Pachtzins des Loses** (wirksam nur bei Pachtzinsberechnung) und Flurstücksbezüge neu.
- Jede Änderung steht im **Revisions-Log** mit Datum, Bearbeiter, Fläche vorher/nachher, Differenz und Grund; die alte Geometrie wird mitgespeichert. **Nachprüfen** können Sie das an zwei Stellen:
  - im Tab *Pachtflächen*: Die Spalte **„Zuletzt bearbeitet“** zeigt ✎ mit Datum; rechts listet der Abschnitt **„Bearbeitungen“** alle Änderungen des gewählten Loses;
  - im Tab *Vorgang*: alle Ereignisse des Vertrags, Änderungen als „Pachtfläche zugeschnitten“ mit Grund.
- Nach dem Speichern bestätigt eine Meldung oben in der Karte, dass die Änderung protokolliert wurde.
- Vertragsdaten ändern sich dabei nicht, und es entsteht kein Nachtrag.

<!-- hilfe: pachtflaeche-bearbeiten -->
### Weg A – Im Plugin: „Pachtfläche bearbeiten …“
1. Wählen Sie in den Vertragsdetails im Tab *Pachtflächen* das Pachtlos und klicken Sie auf **„Fläche bearbeiten“**. Die Funktion steht auch im Menü.
2. Wählen Sie, wie Sie den Umriss ändern:
   - **Umriss nachjustieren …**: Der bisherige Umriss erscheint mit allen Punkten in der Karte. Punkte ziehen, **Strg+Klick** fügt einen Punkt ein, **Umschalt+Klick** löscht ihn. Die Fläche wird auf die Flurstücke des Loses zugeschnitten.
   - **Neu abschneiden …** bzw. **Neu ausschneiden …**: Sie grenzen die Fläche aus dem Flurstück neu ab, wie in Abschnitt 5.5, Schritt 4. Das geht nur bei Pachtflächen aus genau einem Flurstück.
   - Nachjustieren und neu zuschneiden bleiben in der freien Fläche – die bearbeitete Fläche selbst zählt dabei als frei, andere Pachtflächen nicht.
3. Einrasten, Darstellung mit Orthofoto, Statusleiste, **Rechtsklick/Enter** zum Übernehmen und **Esc** zum Abbrechen funktionieren wie in Abschnitt 5.5.
4. Der Dialog zeigt die neue Fläche und die Differenz. Tragen Sie einen **Grund der Änderung** ein (z. B. „Grenze an Feldweg angepasst“) und klicken Sie auf **Speichern**. Die Meldung nennt die Flächendifferenz.

Mehrteilige Pachtflächen und Flächen mit Löchern bearbeiten Sie mit Weg B.

**Angaben und Zuordnung** (im selben Dialog):
- **Los-Bezeichnung**, **Nutzungsart** und **Auflagen** ändern und mit Grund **speichern**. Ist die Pachtzinsberechnung eingeschaltet (Abschnitt 5.9.1), bietet der Dialog beim Wechsel der Nutzungsart an, deren Standardpreis je Hektar zu übernehmen. Im Tab *Vorgang* steht „Angaben der Pachtfläche geändert“ mit Grund und – in der Sicht *fachlich und Bearbeitung* – den Werten vorher und nachher.
- **Anderem Vertrag zuordnen …**: Neuen Vertrag wählen (Vertragsnummer oder Pächter eintippen) und die Art festlegen:
  - **Weiterverpachten zum** Datum (Vorgabe): Das Los wird im bisherigen Vertrag zu diesem Datum **beendet**, im neuen Vertrag entsteht ein **neues Los** mit derselben Fläche, Nutzungsart und Bezeichnung. Die Teilfläche der Flurstücksgliederung geht mit Namen an das neue Los über. Revisions-Log: „Pachtfläche beendet“ bzw. „Weiterverpachtet“.
  - **Fehlzuordnung korrigieren**: Das Los wechselt rückwirkend den Vertrag. Beide Verträge zeigen im Revisions-Log „Vertrag gewechselt“.
  - Danach bietet der Dialog an, die **Jahrespacht** beider Verträge anzupassen (bei Pachtzinsberechnung nur eine vorhandene Pauschalpacht).
- **Als unverpachtet markieren …**: öffnet **Beenden** für dieses Los (siehe unten). Seine Teilfläche bleibt in der Gliederung als unverpachtet erhalten.

Lose über mehrere Flurstücke wechseln immer als Ganzes; einzelne Teile trennen Sie vorher im Assistenten ab (Abschnitt 5.5).

### Weg B – Mit den QGIS-Werkzeugen
1. Wählen Sie im QGIS-Layerbaum den Layer **`Pachtflächen / Schläge (editierbar)`**.
2. Klicken Sie auf den **Gelben Stift (Bearbeitungsmodus umschalten)**.
3. Verschieben Sie Stützpunkte mit dem **Knotenwerkzeug** oder teilen Sie Flächen.
4. Sobald Sie auf **Layeränderungen speichern** klicken, berechnet PostGIS automatisch `flaeche_gis_m2`, `pachtzins_berechnet_eur` sowie alle Flurstücks-Verschneidungen und Prozentanteile neu.
5. Navigator und Vertragsdetails zeigen danach automatisch die neuen Flächen und Beträge; eine Meldung nennt die Zahl der protokollierten Geometrieänderungen.

Auch diese Änderungen stehen im Revisions-Log. Als Bearbeiter erscheint dann der Datenbankbenutzer, als Grund „Geometrie der Pachtfläche geändert“.

<!-- hilfe: pachtflaeche-verschmelzen -->
### Pachtlose verschmelzen
Aus mehreren **angrenzenden** Pachtlosen **eines Vertrags** wird eines – z. B. wenn zwei Lose künftig als ein Los bewirtschaftet werden.

1. Im Tab *Pachtflächen* die Lose mit **Strg+Klick** markieren und **„Verschmelzen“** wählen (auch im Menü *Pachtverwaltung → Pachtflächen → Pachtlose verschmelzen …*).
2. Im Dialog das **führende Los** wählen (Vorgabe: das größte). Es behält **Nutzungsart, Preis und Auflagen** und bekommt die Gesamtfläche; die Bezeichnung lässt sich ändern. Haben die Lose verschiedene Nutzungsarten oder Preise, weist der Dialog darauf hin.
3. Einen **Grund** angeben und **„Verschmelzen“** klicken.

Die übrigen Lose werden **gelöscht**; gemeinsame Grenzen entfallen – auch die der **Teilflächen** in den Flurstücken. Schmale Fugen bis wenige Zentimeter (aus der Digitalisierung) werden dabei geschlossen. Deckt das Los danach ein Flurstück ganz ab, ist dieses wieder **ungeteilt**. Die Vergrößerung und die Löschungen stehen mit dem Grund im **Revisions-Log**. Nicht möglich sind Lose verschiedener Verträge, nicht aneinandergrenzende Lose, beendete Lose und das Mischen mit Losen einer überlagernden Nutzungsart.

<!-- hilfe: pachtflaeche-beenden -->
### Pachtfläche beenden, wieder aktivieren oder endgültig löschen
Im Tab *Pachtflächen* markieren Sie ein oder mehrere Pachtlose (**Strg+Klick** bzw. **Umschalt+Klick**) und wählen:

| Funktion | Wann | Wirkung |
| :--- | :--- | :--- |
| **Beenden** | Normalfall, z. B. Teilrückgabe | Das Los bleibt mit allen Angaben erhalten, ist aber **beendet** (mit Datum). Es zählt nirgends mehr mit: Fläche, Jahrespacht, Kennzahlen, Karte, Lageplan, Doppelverpachtung, Fortführungen. Eine Teilfläche des Loses bleibt als **unverpachtete** Teilfläche in der Gliederung (Abschnitt 5.5). |
| **Wieder aktivieren** | ein beendetes Los wird doch weiter verpachtet | Das Los zählt wieder mit. |
| **Endgültig löschen** | nur für Fehleingaben, z. B. doppelt erfasst | Das Los wird entfernt; Bezeichnung, Fläche und Umriss bleiben im Revisions-Log. |

**Der Dialog:**
- Er zeigt die betroffenen Lose sowie Fläche (bei Pachtzinsberechnung auch die berechnete Pacht) des Vertrags vorher und nachher.
- **Grund** ist Pflicht. Beim Beenden geben Sie zusätzlich das Datum **„Beendet zum“** an.
- Ohne Pachtzinsberechnung zeigt der Dialog die bisherige **Jahrespacht** des Vertrags; unter **„Neue Jahrespacht“** passen Sie sie gleich an. Mit Pachtzinsberechnung gilt das für Verträge mit **Pauschalpacht** („Neue Pauschalpacht“). Die Anpassung steht im Protokoll.
- Bleibt danach **keine aktive Fläche** am Vertrag, weist der Dialog darauf hin. Beenden bzw. Löschen ist trotzdem möglich.
- Vor dem endgültigen Löschen fragt die Anwendung noch einmal nach.

**Beendete anzeigen:** Normalerweise blendet der Tab beendete Lose aus; die Zahl steht am Schalter **„Beendete anzeigen“**. Eingeschaltet erscheinen sie ausgegraut mit dem Zusatz „(beendet *Datum*)“. Dann sind nur *Wieder aktivieren* und *Endgültig löschen* möglich.

**Protokoll:** Der Tab *Vorgang* zeigt „Pachtfläche beendet“, „Pachtfläche wieder aktiviert“ bzw. „Pachtfläche gelöscht“ mit Datum, Bearbeiter, Fläche und Grund. Frühere Einträge eines Loses – z. B. Bearbeitungen – bleiben auch nach dem Löschen erhalten. **Löschen mit den QGIS-Werkzeugen** wird ebenfalls protokolliert (Bearbeiter = Datenbankbenutzer, Quelle „QGIS (Kartenbearbeitung)“, Grund „Pachtfläche gelöscht“); besser ist aber der Weg über den Tab.

## 5.7 Umgang mit ALKIS-Katasterfortführungen & Historisierung

### Praxisszenario in Musterstadt
Das verpachtete Gemeindeflurstück **`101`** (`3,00 ha`, Vertrag `PV-2024-001`) wurde durch das Vermessungsamt beendet (`endet IS NOT NULL`) und in die beiden neuen Flurstücke **`101/1`** (`1,50 ha`) und **`101/2`** (`1,50 ha`) zerlegt.

![Kartenansicht ALKIS-Fortführung Flst. 101](bilder/05_karte_fortfuehrung_flst101.png)

*Abb. 18: Kartenansicht des offenen ALKIS-Fortführungsfalls auf Gemeindeflurstück `101` (rote Schraffur) mit den darunterliegenden neuen Flurstücken `101/1` und `101/2`.*

<!-- hilfe: fortfuehrung -->
### Geführte Auflösung im Fortführungs-Assistenten
1. Offene Fortführungen erkennen Sie am **⚠-Zähler** in der Statuszeile des Navigators, an den rot hinterlegten Verträgen in der Vertragsliste und im Tab **Aufgaben**. Öffnen Sie den Assistenten dort über **„Assistent öffnen“** oder im Menü über **„Fortführungs-Assistent …“**.
2. Im oberen Bereich sehen Sie das untergegangene Flurstück (`101`) und daneben sofort die räumlich von PostGIS ermittelten Nachfolge-Flurstücke (`101/1` und `101/2`).
3. Prüfen Sie den Fall bei Bedarf mit **„In Karte auf Konflikt zoomen“**, ergänzen Sie einen **Vermerk** und klicken Sie auf **„Ausgewählte Fortführung übernehmen & historisieren“**:
   - Das alte Flurstück `101` wird in `pacht.pacht_flurstueck_ref` auf `HISTORISCH_FORTGEFUEHRT` (mit `gueltig_bis = heute`) gesetzt.
   - Die neuen Flurstücke `101/1` und `101/2` werden als `AKTIV` übernommen.
   - Die gesamte Übernahme wird im **Revisions-Log (`pacht.fortfuehrung_historie`)** dokumentiert (in der unteren Tabelle sehen Sie bereits den historisierten Fall für das Flurstück `103/1 -> 103/2 + 103/3`). Die Übernahme steht im Tab *Vorgang* des Vertrags; die betroffenen Flurstücke zeigen in ihrem Vorgang „nicht mehr verpachtet (ALKIS-Fortführung)“ bzw. „verpachtet“.

![ALKIS-Fortführungs-Assistent](bilder/07_dialog_fortfuehrung_assistent.png)

*Abb. 19: Der ALKIS-Fortführungs-Assistent mit offenem Konflikt (`101 -> 101/1 + 101/2`) oben und dem revisionssicheren Revisions-Log (`103/1 -> 103/2 + 103/3`) unten.*

## 5.8 Qualitätskontrolle & Schutz vor Doppelverpachtung

Die Datenbanksicht **`pacht.v_doppelverpachtung_warnung`** prüft kontinuierlich alle aktiven Pachtflächen (`pf.aktiv = TRUE`) in aktiven Verträgen (`v.status = 'AKTIV'`) per `ST_Intersects` und `ST_Intersection` gegeneinander. Beträgt die Schnittfläche zwischen zwei verschiedenen Pachtlosen mehr als **`1,00 m²`**, wird die überlappende Teilgeometrie automatisch im Warn-Layer **„WARNUNG: Doppelverpachtung / Überlappung“** in **Violett** auf der Karte dargestellt.

Weitere Prüfungen in den Arbeitsabläufen:
- Beim **Vertragsscan** (Abschnitt 5.9.5) weist der Prüfdialog auf Flurstücke hin, die bereits in einem anderen Vertrag verpachtet sind.
- Beim **Zusammenführen** (Abschnitt 5.4.3) warnt der Dialog, wenn ein Flurstück in mehreren der beteiligten Verträge liegt.
- Der Tab **Flurstücke** zeigt zu ausgewählten oder gefilterten Flurstücken alle Verträge – so lassen sich Mehrfachvergaben gezielt prüfen (Abschnitt 5.3.4).

<!-- hilfe: raeumliche-abfrage -->
### 5.8.1 Räumliche Abfrage: Pachtflächen in oder nahe Gebieten
Welche Pachtflächen liegen in einem **Wasserschutzgebiet**, einem Naturschutzgebiet oder höchstens **500 m** von einem Gewässer entfernt? Dafür gibt es **„Räumliche Abfrage …“** (Menü *Pachtverwaltung → Karte* oder Tab *Flurstücke*). Der Dialog bleibt offen, während Sie in der Karte arbeiten.

1. **Gebiete:**
   - Wählen Sie den **Layer** mit den Gebieten. Das kann jeder Vektorlayer Ihres QGIS-Projekts sein (Shapefile, GeoPackage, WFS, PostGIS), auch in einem anderen Koordinatensystem; Flächen, Linien und Punkte sind möglich.
   - Mit **„nur ausgewählte Objekte“** zählen nur die in der Karte ausgewählten Gebiete; die Zahl in Klammern zeigt, wie viele es sind.
   - **„Name aus Feld“** bestimmt, welche Angabe des Layers in der Ergebnisliste steht (z. B. der Name des Schutzgebiets).
2. **Bedingung:**
   - **ganz oder teilweise darin** – optional **„mit mindestens … % der Pachtfläche“**, um kleine Randberührungen auszublenden;
   - **vollständig darin**;
   - **darin oder höchstens … m entfernt**.
   - **„nur Verträge mit Status aktiv“** schränkt zusätzlich ein. Berücksichtigt werden nur aktive (nicht beendete) Pachtlose.
3. **„Abfragen“** zeigt die Liste je Pachtlos: Vertrag, Pächter, Los, Nutzungsart, Fläche, Fläche im Gebiet, Anteil, Abstand (0 = darin) und das bzw. die Gebiete. Darunter steht die Summe.
   - Bei **Linien** (z. B. Gewässer) zählt bei „teilweise“ die Berührung; Fläche und Anteil bleiben 0.
4. **Weiterarbeiten:**
   - Markierte Zeilen werden in der Karte ausgewählt; **„Alle in der Karte auswählen“** wählt alle und zoomt darauf. **Doppelklick** öffnet den Vertrag.
   - **„Vertragsliste filtern“** zeigt im Navigator nur die betroffenen Verträge. Eine Hinweiszeile nennt den Filter; **„Filter aufheben“** zeigt wieder alle.
   - **„Exportieren …“** speichert die Liste als **Excel-Datei** (.xlsx) oder **CSV** (Semikolon, für Excel), z. B. für Anschreiben an die Pächter.
   - **„Als Aufgabe …“** legt eine Aufgabe an, deren Liste die **betroffenen Verträge** bzw. die **gefundenen Pachtlose** enthält (Abschnitt 5.4.4).

![Räumliche Abfrage](bilder/30_dialog_raeumliche_abfrage.png)

*Abb. 14a: Räumliche Abfrage – Pachtflächen ganz oder teilweise im (erfundenen) Beispiel-Wasserschutzgebiet des Demobestands.*

<!-- hilfe: statistik -->
### 5.8.2 Statistik und Auswertungen
**Pachtverwaltung → Statistik …** öffnet ein eigenes Fenster mit Kennzahlen und Auswertungen über den ganzen Pachtbestand. Es bleibt neben der Karte offen; **Aktualisieren** liest die Zahlen neu.

![Statistik, Überblick](bilder/35_statistik_ueberblick.png)

*Abb. 14b: Überblick mit den Kennzahlen und vier Diagrammen – ein Klick auf ein Diagramm öffnet die Auswertung.*

**Überblick:** Die Kacheln nennen aktive Verträge, verpachtete Fläche, Jahrespacht, den Durchschnitt je Hektar, die Zahl der Pächter, unbefristete und in zwölf Monaten auslaufende Verträge, Verträge ohne Pachtangabe, offene und überfällige Aufgaben, offene ALKIS-Fortführungen und Doppelverpachtungen. Werte, die Handlungsbedarf anzeigen, sind **rot**. Unter dem Wert steht, sobald ein älterer Stichtag vorliegt, die **Änderung seit dem letzten Stichtag** (z. B. „+3 seit 01.10.2026“).

**Auswertungen** wählen Sie links, geordnet nach Gruppen:

| Gruppe | Auswertungen |
| :--- | :--- |
| **Flächen** | nach Nutzungsart, Gemarkung und Vertragsart; Verträge nach Größenklasse; unverpachtete Teilflächen |
| **Pacht** | Jahrespacht nach Nutzungsart, Vertragsart und Zahlungsweise; **Pachtpreisspiegel** (€/ha je Hauptnutzung: Mittel, Median, niedrigster und höchster Wert); Verträge ohne Pachtangabe |
| **Verträge** | nach Status und Vertragsart; Pachtende je Jahr; Laufzeit; Pachtbeginn nach Jahrzehnt; Kündigungsfristen |
| **Pächter** | größte Pächter mit Anteil an der Fläche; Verträge je Pächter; Pächter nach Ort |
| **Vollständigkeit** | aktive Verträge ohne Vertragsscan, Lageplan, Vertragstext, Pachtlos, Pachtangabe oder Aktenzeichen; überschrittenes Pachtende |
| **Aufgaben** | laufende Aufgaben nach Status, Zuständigem und Kategorie; abgeschlossene und neu angelegte je Monat |
| **Verlauf** | Verträge über die Jahre (laufende Verträge, Zugänge, Abgänge); Stichtagswerte |
| **Vorgänge** | Aktionen je Monat und Ebene; Aktionen je Bearbeiter; fachliche Schritte nach Art; Änderungen nach Quelle; Schritte ohne Begründung; aktive Verträge ohne fachlichen Schritt seit drei Jahren (Abschnitt 5.9.11) |

Jede Auswertung zeigt ein **Diagramm**, die **Tabelle** und darunter die **Summen**:
- **Diagramm:** Art (Balken, Balken quer, Kreis, Linie, kein Diagramm) und **Wert** (welche Spalte) lassen sich umstellen. Bei vielen Einträgen fasst das Diagramm die kleinsten als „übrige“ zusammen; die Tabelle zeigt alle.
- **Tabelle:** Ein Klick auf den Spaltenkopf sortiert; Zahlen und Beträge werden als Zahlen sortiert.
- **Excel …** und **CSV …** speichern die Tabelle mit Summenzeile. Zahlen stehen ohne Einheit in der Zelle, die Einheit steht im Spaltentitel.
- **Bild …** speichert das gezeigte Diagramm als Bild (PNG) oder als Vektorgrafik (SVG) – z. B. für eine Sitzungsvorlage.

![Statistik, Auswertung](bilder/36_statistik_auswertung.png)

*Abb. 14c: Auswertung „Fläche nach Nutzungsart“ mit Kreisdiagramm, Tabelle und Summen.*

**Verlauf und Stichtage:** *Verträge über die Jahre* leitet die Anwendung aus Pachtbeginn und Pachtende ab – das geht auch rückwirkend. Wie sich Fläche und Pacht entwickeln, lässt sich dagegen nur festhalten: Die Anwendung speichert die Kennzahlen des Überblicks **einmal im Monat** von selbst (beim ersten Verbinden im Monat). **Stichtag speichern** im Überblick hält den heutigen Stand zusätzlich fest, etwa zum Jahresabschluss. Die Auswertung *Stichtagswerte* zeigt diese Reihe; sie beginnt mit dem ersten gespeicherten Monat. Die Stichtage sind Teil der GeoPackage-Sicherung.

<!-- hilfe: statistik-bericht -->
#### Bericht als PDF
**Bericht (PDF) …** fasst die Statistik in einem Dokument zusammen. Im Dialog haken Sie an, was hinein soll: den **Überblick** mit den Kennzahlen und beliebige **Auswertungen** (ein Haken an der Gruppe wählt alle darin; **Alle** / **Keine**). Der Bericht beginnt mit Logo und Name der Gemeinde aus den Stammdaten und dem Stand; jede weitere Auswertung steht auf einer neuen Seite mit Diagramm, Tabelle und Summen. Ohne **Tabellen mit ausgeben** enthält er nur die Diagramme. Lange Tabellen enden nach 60 Zeilen – vollständig stehen sie im Excel- bzw. CSV-Export.

![Statistik-Bericht](bilder/37_statistik_bericht.png)

*Abb. 14d: Auswahl für den PDF-Bericht.*

<!-- hilfe: statistik-eigene -->
#### Eigene Auswertungen
Unter der Liste der Auswertungen legen Sie mit **Neu …** eigene an; sie erscheinen in der Gruppe *Eigene Auswertungen*, stehen allen Arbeitsplätzen zur Verfügung und lassen sich wie die eingebauten exportieren und in den Bericht aufnehmen. **Bearbeiten …** und **Löschen** gelten für die markierte eigene Auswertung.

![Eigene Auswertung](bilder/39_statistik_eigene.png)

*Abb. 14f: Eigene Auswertung aus dem Baukasten – aktive Verträge, gruppiert nach Vertragsart.*

**Baukasten** – ohne Datenbankkenntnisse:
1. **Kriterien …** öffnet den Baukasten, den Sie von den Aufgaben kennen (Abschnitt 5.4.4): Verträge, Pächter oder Pachtlose mit beliebigen Bedingungen, z. B. *Status ist Aktiv* und *Hauptnutzung ist Grünland*. Ohne Bedingung zählen alle.
2. **Gruppieren nach** wählt das Merkmal, nach dem zusammengefasst wird – etwa Vertragsart, Status, Pächter oder Pachtende (dann je Jahr). Die Auswertung nennt je Gruppe die Anzahl und die Summen von Fläche und Jahrespacht. *Keine* liefert stattdessen die Liste der Treffer.
3. **Wert im Diagramm** und **Diagramm** legen fest, was die Grafik zeigt.

**Vorschau** rechnet die Auswertung und zeigt die ersten Zeilen. Angaben wie „in den nächsten 12 Monaten“ gelten bei jedem Aufruf ab dem aktuellen Tag.

**SQL-Abfrage** – für die Verwaltung: Wer die Datenbankrolle `pacht_verwaltung` hat, kann statt des Baukastens eine SELECT-Abfrage hinterlegen. An den übrigen Arbeitsplätzen sind solche Auswertungen nutzbar, aber nicht änderbar. Die Abfrage läuft **nur lesend** und immer mit den Rechten der Rolle `pacht_lesen`, egal wer sie ausführt. Die Datenbank prüft vorher, dass es genau eine Abfrage ist; mehrere Anweisungen sind nicht möglich. Die erste Spalte beschriftet das Diagramm, die erste Zahlenspalte liefert den Wert. Spalten, deren Name auf `_ha`, `_eur`, `_eur_ha` oder `_prozent` endet, erhalten die Einheit; Hektar- und Euro-Spalten werden summiert.

Eigene Auswertungen sind Teil der GeoPackage-Sicherung.

#### Statistik in der Karte
Unter **Karte** stehen links thematische Layer, die den Bestand in der Karte einfärben:

| Thema | Zeigt |
| :--- | :--- |
| **Pachtflächen nach Nutzungsart** | jedes Pachtlos in der Farbe seiner Nutzungsart |
| **Pachtflächen nach Pachtpreis** | Jahrespacht je Hektar in fünf Stufen; Lose ohne Pachtangabe grau |
| **Pachtflächen nach Restlaufzeit** | Zeit bis zum Pachtende: überschritten, bis 1 Jahr, 1 bis 3, 3 bis 5, über 5 Jahre, unbefristet |
| **Flurstücke der Kommune: verpachtet oder nicht** | alle Flurstücke der Kommune – nicht verpachtet (unter 5 % der Fläche), teilweise, verpachtet (ab 95 %) |

Die Seite zeigt zu jedem Thema die **Legende** mit Anzahl und Fläche je Klasse und ein Kreisdiagramm in denselben Farben.
- **In Karte anzeigen** legt das Thema als Layer in die Gruppe *Statistik (Pachtverwaltung)* oben im Layerbaum. Der Layer liest immer den aktuellen Stand aus der Datenbank; mit dem QGIS-Werkzeug *Objekte abfragen* sehen Sie Vertrag, Pächter, Fläche und Pacht der Fläche. **Aus Karte entfernen** nimmt ihn wieder heraus.
- **GeoPackage …** speichert das Thema als Datei mit seiner Darstellung – zum Weitergeben oder für ein anderes QGIS-Projekt. **Alle Themen als GeoPackage …** schreibt alle Themen in eine Datei.

Die Themen zeigen aktive Pachtlose aktiver Verträge, ohne überlagernde Nutzungsarten. Kartenfilter und Vertragsliste wirken auf diese Layer nicht.

**Flurstücke der Kommune:** Die Anwendung erkennt sie am Eigentümer aus ALKIS. Wählen Sie bei **Eigentümer laut ALKIS** einmalig den Namen, unter dem die Kommune dort geführt wird – die Liste schlägt die häufigsten Eigentümer vor –, und bestätigen Sie mit **Übernehmen**. Ein Teil des Namens genügt; mehrere Schreibweisen trennen Sie mit Semikolon. Das Thema zeigt auch Wege, Gräben und bebaute Grundstücke der Kommune als „nicht verpachtet“; die Spalte *nutzung_alkis* des Layers hilft beim Einordnen.

![Statistik, Kartenthema](bilder/38_statistik_karte.png)

*Abb. 14e: Kartenthema „Pachtflächen nach Nutzungsart“ mit Legende.*

**So sind die Zahlen gemeint:**
- **Aktiv** sind Verträge mit Status *Aktiv* und ihre aktiven Pachtlose.
- **Flächen** zählen ohne Lose überlagernder Nutzungsarten (z. B. Jagd), damit keine Fläche doppelt erscheint.
- Die **Jahrespacht** folgt der Einstellung *Pachtzins* (Abschnitt 5.9.1): der Betrag am Vertrag oder die Summe der Pachtlose. Für Auswertungen je Nutzungsart wird ein Betrag am Vertrag nach Fläche auf seine Lose verteilt.
- Die **Hauptnutzung** eines Vertrags ist die Nutzungsart mit der größten Fläche.

<!-- hilfe: dokumente -->
## 5.9 Dokumente, Lageplan, Vertragsscan & Stammdaten

Zu jedem Pachtvertrag können Dokumente abgelegt werden. Sie erscheinen im Detailbereich im Tab **„Dokumente“** und lassen sich dort per Doppelklick **öffnen**, **speichern unter …** oder **löschen**. Die Anwendung erzeugt den **Lageplan** und liest **eingescannte Pachtverträge** (PDF) ein. Weitere Unterlagen hängen Sie als **sonstige Dokumente** mit frei wählbarer Bezeichnung an (Abschnitt 5.9.6).

**Öffnen** startet nur Dateien dieser Typen mit dem Standardprogramm: PDF, Text (`txt`, `csv`, `rtf`), Office-Dokumente ohne Makros (`odt`, `ods`, `odg`, `doc`, `docx`, `xls`, `xlsx`) und Bilder (`png`, `jpg`, `jpeg`, `gif`, `bmp`, `tif`, `tiff`, `webp`). Für alle anderen Dateitypen nutzen Sie **Speichern unter**. Geöffnet wird immer eine Kopie in einem eigenen temporären Verzeichnis; sie wird beim Beenden von QGIS entfernt. Liegt die Datei eines Dokuments außerhalb der Dokumentablage, öffnet das Plugin sie nicht.

<!-- hilfe: stammdaten -->
### 5.9.1 Stammdaten pflegen (Menü *Pachtverwaltung → System → Stammdaten …*)

Ersteller, Dokumentablage, zugelassene Dateitypen der sonstigen Dokumente, das Logo des Lageplans und den Aktionskatalog der Vorgänge ändert nur, wer die Datenbankrolle `pacht_verwaltung` hat. Ohne diese Rolle meldet der Dialog „Dafür fehlt die Berechtigung“; dann hilft die Administration.

**Endgültig löschen** – *Vertrag löschen*, *Verträge zusammenführen* (die Quellverträge werden gelöscht) und das Löschen von Pächtern (*Pächter löschen oder deaktivieren*, *Pächter-Doubletten* mit „Quell-Pächter löschen“) stehen nur Anmeldungen mit der Rolle `pacht_verwaltung` zur Verfügung. An den übrigen Arbeitsplätzen sind diese Menüpunkte gesperrt; Pächter lassen sich dort deaktivieren. Die Datenbank setzt das selbst durch.

- **Ersteller:** Personen bzw. Dienststellen, die auf erzeugten Dokumenten genannt werden. Ein Ersteller kann als **Standard** markiert werden und ist dann beim Erzeugen vorausgewählt. Entfernte Ersteller bleiben auf bereits erzeugten Dokumenten erhalten. Ersteller sind zugleich die **Bearbeiter**, die für Aufgaben zuständig sein können; ihr **Anmeldename** (Windows- bzw. Linux-Benutzer) ordnet ihnen beim Anlegen einer Aufgabe die Zuständigkeit zu.
- **Dokumentablage:** Standardmäßig werden Dokumente **in der Datenbank** gespeichert (gesichert und an allen Arbeitsplätzen verfügbar). Alternativ kann ein **Verzeichnis bzw. Netzlaufwerk** gewählt werden; je Vertrag wird dort ein Unterordner mit der Vertragsnummer angelegt. Die Einstellung gilt für neu erzeugte Dokumente.
- **Aufgaben:** **Standard-Vorlauf** neuer Aufgaben, **Vorschläge für Titel** und **Kategorien** (siehe 5.4.4).
- **Namenserkennung:** das **Regelwerk**, mit dem beim Einlesen von Vertragsscans (Abschnitt 5.9.5), beim Verarbeiten von Dokumentenordnern (Abschnitt 5.9.9) und bei der Dokumentprüfung (Abschnitt 5.9.10) der **Pächter erkannt** wird. Eingebaut sind umfangreiche Listen; je Kategorie ergänzen Sie **eigene Einträge**:
  - **Kein Name:** Artikel, Anreden und Füllwörter („der“, „Firma“, „vertreten durch“ …). Ein Pächtername besteht nie nur daraus; „der Firma“ leitet lediglich die Bezeichnung in der nächsten Zeile ein.
  - **Rechtsformen und Firmenzusätze:** GmbH, AG, GbR, KG, OHG, UG, eG, e. K., GmbH & Co. KG … – die Zeile mit dem Kürzel ist der Firmenname.
  - **Vereine, Einrichtungen und Betriebe:** „e. V.“, Musikverein, Sportverein, TSV, Narrenzunft; Freiwillige Feuerwehr, Kirchengemeinde, Zweckverband, Schule; Hof, Landwirtschaftsbetrieb, Gärtnerei, Schäferei … Eigene Einträge gelten auch als Wortteil (z. B. „Backhaus“ für „Dorfbackhaus Musterstadt“).
  - **Kennwörter für Ansprechpartner:** „Ansprechpartner“, „vertreten durch“, „z. Hd.“, „Inhaber“, „Vorsitzender“ … – die Person dahinter ist nicht der Pächter; sie wird als Ansprechpartner festgehalten (beim Anlegen eines neuen Pächters in dessen Bemerkung). Steht neben einer Firma oder einem Verein eine Person ohne Kennwort, gilt sie ebenfalls als Ansprechpartner; steht die Person zuerst und der Betrieb erst danach, ist die Person der Pächter.

  ![Stammdaten, Seite Namenserkennung](bilder/45_stammdaten_namenserkennung.png)

  *Abb. 20a: Stammdaten – Seite „Namenserkennung“ mit eigenen Einträgen und dem Ergebnis für einen Probetext.*

  Unter **Ausprobieren** fügen Sie einen Parteiblock aus einem Dokument ein und sehen sofort, was erkannt wird – auch mit Ihren noch nicht gespeicherten Einträgen. Beim Abgleich mit dem Bestand zählen Rechtsform und Anrede nicht („Müller Agrar GmbH“ passt zu „Firma Müller Agrar“).
- **Verträge:** wie Verträge in **Auswahllisten sortiert** werden – **nach Pächter** (Nachname bzw. Firma oder Hofname, dann Vorname, dann Vertragsnummer; Standard) oder **nach Vertragsnummer**. Das gilt für die Vertragsliste im Navigator, die Auswahl von Verträgen in den Dialogen (z. B. Pachtfläche einem anderen Vertrag zuordnen, Vertragsscan, Gliederung) und die Auswahl beim Klick in die Karte; bei Sortierung nach Pächter steht der Pächter vorn („Schulze-Berge, Heinrich – PV-2024-001“). Außerdem: welche Angaben „Vertrag kopieren / vervielfältigen …“ standardmäßig aus dem Ursprungsvertrag übernimmt (siehe 5.4.5).
- **Vertragsvorlagen** und **Textbausteine:** Aufbau und Texte für den Vertragsgenerator, dazu die Angaben zum Verpächter (Abschnitt 5.9.7).
- **Vertragsarten:** Die im Vertrag wählbaren Vertragsarten. **Neu …** legt eine Art an (das Kürzel entsteht aus der Bezeichnung und ist danach fest), **Umbenennen …** ändert die Bezeichnung – sie erscheint überall, wo die Art angezeigt wird –, **▲/▼** ändern die Reihenfolge in der Auswahl. **Deaktivieren** nimmt eine Art aus der Auswahl für neue Verträge; bestehende Verträge behalten sie. **Löschen** geht nur, solange kein Vertrag die Art verwendet (Spalte *Verträge*). Importe (Excel, Vertragsscan, GeoPackage) ergänzen unbekannte Arten automatisch.
- **Pachtzins:** **Keine Pachtzinsberechnung** (Standard) – es gilt die am Vertrag erfasste Jahrespacht; Hektarpreise und berechnete Pachtzinsen der Pachtflächen werden nicht angezeigt. Oder **Pachtzins aus den Pachtlosen berechnen** – die Jahrespacht ist die Summe der Pachtlose (Fläche × Preis), eine Pauschalpacht am Vertrag hat Vorrang. Die Einstellung gilt für alle Arbeitsplätze und wirkt auf Vertragsliste, Übersicht, Kartenabfrage, Pächter-Kennzahlen und Kartenbeschriftung.
- **Sonstige Dokumente:** zugelassene **Dateitypen** (Endungen, durch Komma getrennt; *Vorbelegung* stellt PDF, Bilder, Office-Dokumente und `txt` wieder her), **Höchstgröße** je Datei in MB und die **Vorschläge für Bezeichnungen** (hinzufügen, per Doppelklick ändern, entfernen, sortieren) – siehe 5.9.6.
- **Nutzungsarten:** Standard sind die Nutzungsarten aus **ALKIS**: die Vegetationsmerkmale der Landwirtschaft (Ackerland, Streuobstacker, Hopfen, Spargel, Grünland, Streuobstwiese, Gartenland, Baumschule, Weingarten, Obstplantage, Obstbaum- und Obststrauchplantage, Brachland) und die übrigen Vegetationsflächen (Wald, Gehölz, Heide, Moor, Sumpf, Unland). Die Spalte *Herkunft* zeigt die ALKIS-Zuordnung, z. B. „ALKIS: Landwirtschaft 1020“.
  - **Neu …** legt eine **eigene** Nutzungsart an (z. B. Ausgleichsfläche, Blühstreifen). **Bearbeiten …** ändert Bezeichnung, **Standardpreis** (Vorschlag für den Hektarpreis neuer Lose, nur bei Pachtzinsberechnung), **überlagernd** und Beschreibung.
  - **Überlagernd** (z. B. Jagd): Lose dieser Art dürfen andere Lose überdecken und nehmen an Gliederung, Aufteilung und Doppelverpachtungs-Warnung nicht teil.
  - **Deaktivieren** nimmt eine Nutzungsart aus der Auswahl für neue Lose; bestehende Lose behalten sie. ALKIS-Nutzungsarten lassen sich nur deaktivieren, eigene auch **löschen**, solange kein Pachtlos sie verwendet (Spalte *Pachtlose*).
- **Pachtflächen:** Was mit Losen geschieht, die beim **Aufteilen eines Flurstücks** (Abschnitt 5.5) leer ausgehen – **beenden** (Teilrückgabe, Revisions-Log) oder **löschen** (Korrektur).
- **Lageplan:** was der Lageplan **rot umrandet und im Textblock aufführt** – die **Pachtflächen** des Vertrags (Umriss der Lose, beschriftet mit der Los-Bezeichnung; im Textblock je Los Bezeichnung und Fläche; Standard) oder die **Flurstücke** des Vertrags (Umriss der Flurstücke; im Textblock Flurstücksnummer und Anteil an der Pachtfläche). Ob unten links das **Übersichtsfenster** erscheint (Abschnitt 5.9.2; Standard: ja). Dazu die Zusatzlayer für den Lageplan-Druck. Die ALKIS-Flurstücke werden immer gedruckt; zusätzlich alle hier angekreuzten Layer des Projekts – Rasterlayer (z. B. Luftbild) unter den Flurstücken, Vektorlayer darüber. Die Auswahl wird über den Layernamen gespeichert; die Layer müssen deshalb in den Projekten aller Arbeitsplätze gleich heißen. Fehlt ein festgelegter Layer im geöffneten Projekt, weist der Lageplan-Dialog darauf hin.
  - **Logo im Schriftfeld:** Mit **„Logo wählen …“** hinterlegen Sie z. B. das Wappen oder Logo der Gemeinde (PNG, JPG oder SVG, höchstens 1 MB). Das Logo erscheint in einer eigenen Zeile über dem Schriftfeld – im **Hoch- oder Querformat**, automatisch so groß wie möglich und **ohne Verzerrung**. Die Vorschau zeigt die Logozeile wie im Druck, darunter Dateiname, Ausrichtung und Größe. **„Entfernen“** nimmt das Logo wieder heraus. Das Logo wird in der Datenbank gespeichert und gilt damit an allen Arbeitsplätzen.
- **Kartenkopie:** Aufbau des **Textblocks** unten rechts auf Kartenkopien (Abschnitt 5.9.3). Die Tabelle listet die Elemente in ihrer Reihenfolge – **Logo** (das Logo der Seite *Lageplan*), **Titel**, **Nordpfeil mit Maßstab und Maßstabsleiste**, **Texte** und die **Liste der dargestellten Objekte** (mit Höchstzahl an Zeilen). Der Haken schaltet ein Element ein oder aus; Texte ändern Sie direkt in der Tabelle, **▲/▼** ändern die Reihenfolge, **+ Text** fügt eine weitere Textzeile ein (z. B. Aktenzeichen oder Hinweis), **Entfernen** nimmt eine Textzeile heraus, **Vorgabe wiederherstellen** setzt alles zurück. Texte können **Platzhalter** enthalten: `{datum}`, `{massstab}`, `{format}`, `{filter}` (Name der Filtervorlage), `{inhalt}` (z. B. „12 Pachtflächen (3,45 ha)“), `{anzahl_pachtflaechen}`, `{anzahl_flurstuecke}`, `{flaeche_ha}`, `{gemarkungen}`, `{ersteller}`. Dazu die Vorgaben für **Papier** (DIN A4/A3), **Umrandung** und die **Auflösung** von PNG-Dateien.
- **Vorgänge:** der **Aktionskatalog** der Vorgänge (Abschnitt 5.9.11) – je Aktion die Ebene, die **Bezeichnung** im Vorgang (änderbar) und ob beim Speichern eine **Begründung** verlangt wird: *Pflicht* (der Dialog fragt danach und speichert erst mit Begründung), *optional* oder *keine* (es wird nicht gefragt). So lässt sich z. B. festlegen, dass jede Statusänderung oder jeder Pächterwechsel eines Vertrags begründet werden muss. Dialoge mit eigenem Feld „Grund“ (Pachtfläche beenden, löschen, bearbeiten, Vertrag löschen) verlangen ihn weiterhin.
- **Texterkennung:** zeigt, ob auf diesem Arbeitsplatz PDF-Dateien gelesen und eingescannte Seiten per Texterkennung (Tesseract, deutsches Sprachpaket) ausgelesen werden können (siehe 5.9.5).

![Stammdaten, Seite Lageplan](bilder/17_dialog_stammdaten.png)

*Abb. 20: Stammdaten – Seite „Lageplan“ mit den Zusatzlayern für den Druck und dem Logo für das Schriftfeld.*

<!-- hilfe: lageplan -->
### 5.9.2 Lageplan erzeugen
1. Vertrag auswählen. Die Karte des Lageplans besteht immer aus den **ALKIS-Flurstücken** – ohne einen eventuell gesetzten Kartenfilter, damit auch die Nachbarflurstücke erscheinen – und den in den Stammdaten (Seite *Lageplan*) festgelegten **Zusatzlayern**. Die gerade sichtbare Karte übernimmt der Lageplan nicht: Ein Luftbild erscheint nur, wenn es in *Stammdaten → Lageplan* als Zusatzlayer angekreuzt ist. Die **Pachtflächen** des Vertrags werden mit einem **dicken roten Rand** hervorgehoben und mit ihrer Los-Bezeichnung beschriftet. Ist in den Stammdaten (Seite *Lageplan*) stattdessen **Flurstücke** eingestellt, umrandet der Lageplan die Flurstücke des Vertrags; ist eines davon **gegliedert** (Abschnitt 5.5), zeigt er dann alle seine Teilflächen mit Bezeichnung, die Teilflächen dieses Vertrags rot hinterlegt.
2. **„Lageplan erzeugen …“** im Tab *Dokumente* oder im Menü wählen.
3. Der Dialog zeigt die ermittelten **Pachtflächen** (bzw. Flurstücke) und die geplanten **Blätter** (Hoch- oder Querformat und Maßstab werden automatisch so gewählt, dass die Flächen das DIN-A4-Blatt bestmöglich füllen; der Maßstab wird auf übliche Werte wie 1:500, 1:1.000, 1:2.500 gerundet). Liegen Flächen weit auseinander, werden **mehrere Blätter** erzeugt.
4. **Ersteller** wählen und **„Lageplan erzeugen“** klicken.

![Dialog Lageplan erzeugen](bilder/18_dialog_lageplan.png)

*Abb. 21: Dialog „Lageplan erzeugen“ mit Pachtflächen, Blattplanung, Kartendarstellung und Ersteller.*

Jedes Blatt wird als SVG-Dokument gespeichert. Es enthält einen Blattrand und unten rechts ein weißes Schriftfeld – ist in den Stammdaten ein Logo hinterlegt, darüber mit einer Logozeile – mit Nordpfeil, Maßstab und Maßstabsleiste, Gemarkung (Name), je **Pachtfläche** ihre Los-Bezeichnung und **„Fläche: … m²“** in vollen Quadratmetern (bei der Einstellung *Flurstücke*: Flur, Flurstücksnummer und der Anteil des Flurstücks an der Pachtfläche des Vertrags), Vertragsnummer, Ersteller und Datum (Beispiel: Abb. 1).

Unten links zeigt ein kleines **Übersichtsfenster** – ganz ohne Text – den **Umriss der Gemarkung** (bei mehreren Gemarkungen des Vertrags alle) und einen **roten Marker** an der Lage jeder Pachtfläche bzw. jedes Flurstücks des Blatts. Der Umriss wird aus den aktuellen ALKIS-Flurstücken der Gemarkung gebildet; ohne ALKIS-Flurstücke entfällt das Fenster. Wie dem Schriftfeld weicht die Karte auch dem Fenster aus, es verdeckt keine Pachtflächen. Abschalten lässt es sich in den Stammdaten, Seite *Lageplan*.

Ein erneut erzeugter Lageplan **ersetzt** den bisherigen Lageplan des Vertrags (alle Blätter).

<!-- hilfe: kartenkopie -->
### 5.9.3 Kartenkopie: gefilterte Flächen als Karte
Eine **Kartenkopie** zeigt die Pachtflächen und/oder Flurstücke, die der **Kartenfilter** bzw. eine **Filtervorlage** auswählt (Abschnitt 5.3.4, Tab *Flurstücke*: Regeln über ALKIS-Merkmale, Pachtdaten und Lage), auf einer druckfertigen Karte – z. B. „alle Grünland-Lose mit Pachtende in den nächsten 12 Monaten“ oder „alle Flurstücke der Gemeinde im Wasserschutzgebiet“. Aufruf: **„Kartenkopie …“** im Tab *Flurstücke* (Kartenfilter) oder Menü *Pachtverwaltung → Karte*.

1. **Filter:** *aktueller Kartenfilter (wie in der Karte)* – dann gelten auch eine Einschränkung der Pachtflächen über die Vertragsliste – oder eine **gespeicherte Vorlage**.
2. **Darstellen:** **Pachtflächen** und/oder **Flurstücke**. Flurstücke sind nur vorgewählt, wenn der Filter sie einschränkt (sonst wären es alle). Darunter stehen Anzahl und Fläche.
3. **Rot umranden:** Die ausgewählten Objekte erhalten einen **dicken roten Rahmen**. Liegen Objekte **direkt aneinander**, wählen Sie, ob **jedes einzeln** umrandet wird oder nur der **Umriss aneinanderliegender Objekte** (die Angabe darunter nennt, wie viele zusammenhängende Gruppen es sind). Pachtflächen werden mit ihrer Los-Bezeichnung beschriftet (bis 1:10.000; abschaltbar).
4. **Papier:** **DIN A4** oder **DIN A3**. **Hoch- oder Querformat** und den **Maßstab** ermittelt die Kartenkopie selbst, sodass die Objekte das Blatt bestmöglich füllen und – wenn möglich – der Textblock sie nicht verdeckt. Die Zeile darunter nennt Format und Maßstab.
5. **Textblock:** Titel (für diese Kopie änderbar) und Ersteller; welche Angaben der Textblock enthält, steht in den Stammdaten (Seite *Kartenkopie*, Abschnitt 5.9.1).
6. **Speichern als** PDF, SVG und/oder PNG – **Speichern …** fragt nach Ordner und Dateiname und legt je Format eine Datei an.

Rechts zeigt die **Vorschau** das Blatt so, wie es gespeichert wird; sie folgt jeder Änderung. Die Karte enthält wie der Lageplan einen **Blattrand**, die **ALKIS-Flurstücke** (ungefiltert, damit die Umgebung erscheint; Flurstücksnummern bis 1:5.000) und die Zusatzlayer der Stammdaten-Seite *Lageplan*.

![Dialog Kartenkopie](bilder/46_dialog_kartenkopie.png)

*Abb. 21a: Dialog „Kartenkopie“: Pachtflächen nach Filtervorlage, rot umrandet, DIN A4 im Querformat mit Vorschau.*

<!-- hilfe: geopackage -->
### 5.9.4 Sicherung & Transfer (GeoPackage)
Über **Pachtverwaltung → Daten → Sicherung / Transfer (.gpkg) …** wird der gesamte Pachtbestand als OGC-GeoPackage gesichert bzw. in eine andere Datenbank übertragen: Pächter, Verträge, Pachtflächen mit Geometrien, Flurstücksbezüge, die Gliederung geteilter Flurstücke (Teilflächen, auch unverpachtete), Revisions-Log, die Herkunft kopierter Verträge (Ⓚ), das Löschprotokoll gelöschter Verträge, Aufgaben (mit Objektlisten und Notizen; ältere Sicherungen mit Erinnerungen werden als Aufgaben eingespielt), Nutzungsarten, Filtervorlagen sowie alle Dokumente mit Inhalt (auch aus der Dateisystem-Ablage), Dokumentarten, Ersteller und Einstellungen.

![Dialog Sicherung und Transfer](bilder/21_dialog_geopackage.png)

*Abb. 22: Dialog „GIS-Bestandssicherung & Systemtransfer“.*

- **Tab „1. Bestand exportieren“**: Zielort wählen und **„Aktuellen Pachtbestand jetzt als GeoPackage (.gpkg) sichern“** klicken. Die Datei lässt sich auch direkt in QGIS öffnen.
- **Tab „2. Bestand importieren“**: Datei auswählen – die Vorschau zeigt die enthaltenen Verträge und Pächter sowie die Zahl der Dokumente –, Modus wählen und einspielen. Die Datenbank wird dabei in **einer Transaktion** geändert; bei einem Fehler bleibt der Bestand unverändert.

Für die **Dokumente** gilt:
- **Wiederherstellung (Modus 1 – vollständige 1:1-Wiederherstellung):** Ersetzt den gesamten Bestand durch die Sicherung (Original-IDs). Dokumente und Ersteller werden 1:1 wiederhergestellt. Abgelegt werden die Dokumente gemäß der **Dokumentablage des Zielsystems**; dessen Ablage-Einstellung bleibt unverändert.
- **Zusammenführen (Modus 2 – Merge / Upsert):** Verträge und Pächter werden über Vertrags- bzw. Partei-Nr. ergänzt oder aktualisiert, vorhandene bleiben erhalten. Dokumente einer ersetzenden Art (z. B. Lageplan) am Zielvertrag werden durch die Dokumente aus der Sicherung **ersetzt**. Versionen des **Vertragsscans** werden dagegen **angehängt** (fortlaufend nummeriert); eine in der Sicherung aktive Version wird auch im Ziel aktiv, bereits vorhandene identische Versionen werden nicht doppelt angelegt. **Sonstige Dokumente** werden ebenfalls angehängt; ein inhaltsgleiches Dokument mit gleicher Bezeichnung wird nicht doppelt angelegt. Fehlende Ersteller werden ergänzt.
- Sicherungen aus älteren Versionen enthalten keine Dokumente – vor einer Wiederherstellung damit erscheint eine Warnung, da vorhandene Dokumente gelöscht würden. Nicht lesbare Dateien aus der Dateisystem-Ablage werden beim Export gemeldet.

<!-- hilfe: vertragsscan -->
### 5.9.5 Eingescannten Pachtvertrag einlesen (Vertragsscan)
Ältere Pachtverträge liegen oft nur auf Papier vor. Mit **„Vertragsscan einlesen …“** (Menü *Pachtverwaltung → Verträge* oder Tab *Dokumente*) wird der eingescannte Vertrag als PDF eingelesen, sein Inhalt automatisch ausgelesen und das PDF einem Vertrag zugeordnet.

1. **PDF auswählen.** Die Anwendung liest jede Seite: eine vorhandene Textebene direkt, reine Scans per **Texterkennung**. Die Texterkennung läuft ausschließlich **lokal** – es werden keine Daten übertragen.
2. **Prüfdialog:** Links stehen die Seiten (Vorschau) und der erkannte Text, rechts die erkannten Angaben. Jedes Feld ist markiert: **✔ erkannt**, **? unsicher**, **– nicht gefunden**; der Tooltip zeigt die Fundstelle im Vertrag. Erkannt werden u. a. Pächter (Name, Anschrift, Betriebsnummer), Verpächter, Flurstücke (Gemarkung, Flur, Nummer, Fläche), Vertragsart und Nutzung, Pachtbeginn/-ende bzw. unbefristet, Pachtzins (pauschal, je ha, je Ar, je m²), Zahlungsweise, Fälligkeit, Kündigungsfrist, Verlängerung, Vertragsnummer, Aktenzeichen, Vertragsdatum, besondere Vereinbarungen und ob **Unterschriften** vorhanden sind.
   - **Nichts wird ungeprüft übernommen** – bitte alle Angaben kontrollieren und ggf. korrigieren. Da Altverträge keine einheitliche Form haben, wird nicht jede Angabe gefunden.
   - **Unterschriften** sind nur ein Vorschlag (Tinte über bzw. neben „Pächter“/„Verpächter“) und müssen bestätigt werden.
3. **Ziel wählen:**
   - **Neuen Pachtvertrag anlegen:** Der Vertrag wird im Status **ENTWURF** angelegt. Als **Pächter** schlägt der Dialog vorhandene Pächter mit ähnlichem Namen bzw. gleicher Anschrift vor (★); alternativ wird ein neuer Pächter mit den erkannten Daten angelegt. Je zugeordnetem **ALKIS-Flurstück** entsteht ein Pachtlos aus der Flurstücksgeometrie (ganzes Flurstück; Teilflächen anschließend wie gewohnt im GIS anpassen). Ein erkannter Gesamtbetrag wird als **Pauschalpacht** übernommen, ein Betrag je ha/m² als Preis der Pachtlose.
   - **Bestehendem Pachtvertrag zuordnen:** Passende Verträge (gleiche Vertragsnummer oder gleiches Aktenzeichen, gleiche Flurstücke, gleicher Pächter) werden mit ★ vorgeschlagen, um Doppelanlagen zu vermeiden. Abweichungen zwischen Scan und gespeichertem Vertrag werden angezeigt; nur angehakte Werte werden übernommen.
4. **Flurstücke:** Jede Angabe wird mit dem aktuellen ALKIS-Bestand abgeglichen. Mehrdeutige Nummern sind auszuwählen; nur noch historisch vorhandene Flurstücke (Fortführung) und bereits anderweitig verpachtete Flurstücke werden als Hinweis gezeigt. Fehlende Flurstücke lassen sich mit **„Flurstück hinzufügen …“** suchen.
5. **Übernehmen.** Kann eine Datei nicht ausgelesen werden (z. B. schlechte Scanqualität), lässt sie sich trotzdem einem Vertrag zuordnen bzw. ein Vertrag manuell erfassen.

![Prüfdialog Vertragsscan](bilder/19_dialog_vertragsscan.png)

*Abb. 23: Prüfdialog „Vertragsscan einlesen“ – links das PDF, rechts die erkannten Angaben; die gleiche Vertragsnummer führt zum Vorschlag „Bestehendem Pachtvertrag zuordnen“.*

**Versionen:** Zu einem Vertrag kann es mehrere Scans geben (z. B. besserer Scan, unterschriebene Fassung). **Genau eine Version ist aktiv** – eine neu zugeordnete Version wird standardmäßig aktiv, die bisherige bleibt als ältere Version erhalten. Im Tab *Dokumente* zeigt die Spalte **Version** z. B. „2 – aktiv“; ältere Versionen werden über **„Ältere Versionen anzeigen“** eingeblendet und können mit **„Als aktive Version setzen“** wieder aktiv gemacht werden. Wird die aktive Version gelöscht, fragt die Anwendung, welche Version aktiv werden soll. Gespeichert wird gemäß der Dokumentablage (Datenbank oder Dateisystem); Öffnen, Speichern unter und Löschen funktionieren wie beim Lageplan. Zusätzlich werden die erkannten und die bestätigten Werte am Dokument gespeichert, damit nachvollziehbar bleibt, was erkannt und was korrigiert wurde.

![Tab Dokumente mit Versionen](bilder/20_detail_dokumente_versionen.png)

*Abb. 24: Tab „Dokumente“ mit zwei Versionen des Vertragsscans („Ältere Versionen anzeigen“ ist eingeschaltet).*

**Voraussetzungen:** Unter Windows sind die Komponenten für PDF und Texterkennung im Plugin-Paket enthalten. Unter Linux wird Tesseract als Systempaket benötigt: `sudo apt install tesseract-ocr tesseract-ocr-deu`. Den Stand zeigt *Stammdaten → Texterkennung*.

<!-- hilfe: sonstige-dokumente -->
### 5.9.6 Sonstige Dokumente
Weitere Unterlagen zum Vertrag – z. B. Schriftwechsel, Kündigung, Gemeinderatsbeschluss, Protokoll, Foto oder Bescheinigung – hängen Sie als **sonstiges Dokument** an:

1. Vertrag auswählen, im Tab *Dokumente* auf **„Dokument hinzufügen“** klicken (auch im Menü).
2. Im Dialog angeben:

| Angabe | Pflicht | Hinweis |
| :--- | :--- | :--- |
| **Datei** | ja | eine Datei je Dokument; zugelassene Dateitypen und Höchstgröße stehen unter dem Formular (Stammdaten, Abschnitt 5.9.1) |
| **Bezeichnung** | ja | frei wählbar; die Liste bietet die Vorschläge aus den Stammdaten an, die Sie ergänzen können, z. B. „Kündigung vom 12.03.2026“ |
| **Dokumentdatum** | ja | Datum des Dokuments, z. B. des Schreibens; vorbelegt mit heute |
| **Bemerkung** | nein | freier Text |

3. **Speichern.** Ein nicht zugelassener Dateityp oder eine zu große Datei wird mit einem Hinweis abgelehnt.

![Dialog Dokument hinzufügen](bilder/24_dialog_sonstiges_dokument.png)

*Abb. 25: Dialog „Dokument hinzufügen“ mit Bezeichnung aus der Vorschlagsliste, Dokumentdatum und Bemerkung.*

**So verhalten sich sonstige Dokumente:**
- Ein Vertrag kann **beliebig viele** sonstige Dokumente haben, auch mit gleicher Bezeichnung. Sie werden **nicht versioniert** und ersetzen nichts – anders als Lageplan (ersetzend) und Vertragsscan (versioniert).
- Der Tab *Dokumente* zeigt sie mit Dokumentart „Sonstiges Dokument“, Bezeichnung, Dokumentdatum und Bemerkung. **Öffnen**, **Speichern unter** und **Löschen** funktionieren wie bei den anderen Dokumenten.
- **„Angaben ändern“** ändert Bezeichnung, Dokumentdatum und Bemerkung. Die Datei selbst lässt sich nicht austauschen; dafür das Dokument löschen und neu hinzufügen.
- Abgelegt wird gemäß der Dokumentablage (Abschnitt 5.9.1). Bei Ablage im Verzeichnis erhalten gleichnamige Dateien automatisch den Zusatz `_2`, `_3` …
- In der **Vertragsliste** zeigt 📎 mit Anzahl die sonstigen Dokumente, der Tooltip ihre Bezeichnungen.
- Beim **Zusammenführen von Verträgen** wandern sie zum Zielvertrag.

### 5.9.7 Vertragstexte: Vorlagen und Textbausteine
Mit dem **Vertragsgenerator** entsteht der Vertragstext im Plugin. Er setzt sich aus einer **Vertragsvorlage** (Aufbau je Vertragsart) und **Textbausteinen** (Inhalt der Abschnitte) zusammen. **Platzhalter** wie «Pächter.Name» werden aus dem Vertrag gefüllt. Beides pflegen Sie in den Stammdaten.

<!-- hilfe: vertragsvorlagen -->
#### Vertragsvorlagen
Seite **Vertragsvorlagen** in den Stammdaten:
- **Verpächter:** Name, Anschrift, Ort und „vertreten durch“ der Gemeinde – sie füllen die Platzhalter «Verpächter.…» und den Unterschriftenblock. Gespeichert wird mit **OK**.
- **Vorlagen:** Bei der ersten Nutzung legt die Anwendung je Vertragsart ein **Grundgerüst** an, z. B. „Landpachtvertrag (Grundgerüst)“. Es enthält die üblichen Abschnitte (Vertragsparteien, § 1 Pachtgegenstand, § 2 Pachtzeit, § 3 Pachtzins …) und neutrale Hinweise in eckigen Klammern. Die **rechtlich verbindlichen Formulierungen** hinterlegen Sie selbst als Textbausteine. **„Fehlende Grundgerüste anlegen“** ergänzt Grundgerüste für später angelegte Vertragsarten.
- **Neu …, Bearbeiten …, Kopieren …, Löschen:** Eine Vorlage hat Bezeichnung, Vertragsart (oder „alle“), Titel (Überschrift des Vertrags) und zwei Register:
  - **Abschnitte:** Titel, Abschnittsart, **Standard-Baustein**, *Pflicht* und *§-Nummer*. Vertragsparteien stehen z. B. ohne Nummer vor § 1. Mit ▲/▼ ändern Sie die Reihenfolge.
  - **Seitenlayout:**
    - Ränder, Höhe von Kopf- und Fußzeile, Schrift und Schriftgröße
    - **Kopfzeile** und **Fußzeile** für jede Seite, z. B. Logo bzw. „Pachtvertrag «Vertrag.Nummer» – Seite «Seite.Nummer» von «Seite.Anzahl»“
    - optional ein eigener **Kopf der ersten Seite** (Briefbogen)
    - **Unterschriftenblock** und **Anlagenverzeichnis**
- **Vorschau (PDF) …** zeigt den Vertrag aus den Standard-Bausteinen mit Musterwerten.

![Vorlagendialog](bilder/28_dialog_vertragsvorlage.png)

*Abb. 22a: Grundgerüst „Landpachtvertrag“ – Abschnitte mit Standard-Baustein, Pflicht und §-Nummer.*

<!-- hilfe: textbausteine -->
#### Textbausteine
Seite **Textbausteine** in den Stammdaten. Filter nach Abschnitt und Vertragsart; inaktive Bausteine lassen sich einblenden.
- Ein Baustein hat eine **Bezeichnung**, einen **Abschnitt** (passt zu den Abschnitten der Vorlagen) und die **Vertragsarten**, für die er gilt. Ohne Häkchen gilt er für alle.
- Den **Text** bearbeiten Sie im Editor (siehe unten). **Platzhalter** fügen Sie über **«Platzhalter»** oder beim Schreiben mit „«“ ein (siehe *Platzhalter einfügen*); im Text sind sie blau hinterlegt.
- Jede Änderung am Text wird eine neue **Version** mit Datum und Bearbeiter. Über *Version* laden Sie eine ältere Fassung; gespeichert wird sie wieder als neue Version. Verträge behalten die Kopie, mit der ihr Text erstellt wurde.
- **Deaktivieren** nimmt einen Baustein aus der Auswahl im Vertragstext; gelöscht wird nichts.

<!-- hilfe: vertragstext-editor -->
#### Der Editor
- **Bearbeiten:**
  - Rückgängig/Wiederholen, Ausschneiden/Kopieren/Einfügen
  - **Suchen und Ersetzen** (Strg+F)
- **Zeichen:**
  - Schriftart, Größe
  - **F** fett, **K** kursiv, **U** unterstrichen (Strg+B/I/U)
  - Farbe
- **Absatz:**
  - Format (Text, Überschrift 1–3), Ausrichtung
  - Aufzählung, Nummerierung, Einzug
  - **Seitenumbruch** vor dem aktuellen Absatz
- **Einfügen:**
  - **Tabelle**
  - **Bild** (Datei; wird in den Text eingebettet)
  - **Logo** aus den Stammdaten
  - **«Platzhalter»**: Klick öffnet das Fenster mit allen Platzhaltern, der Pfeil daneben eine Schnellauswahl nach Gruppen (siehe unten). «Flurstücke.Tabelle» allein in einer Zeile wird zur Flurstückstabelle.
- **Bildgröße** ändern Sie per Rechtsklick auf das Bild.

| Gruppe | Platzhalter |
| :--- | :--- |
| Vertrag | Nummer, Art, Pachtbeginn, Pachtende, Kündigungsfrist, Verlängerung, Zahlungsweise, Jahrespacht, Aktenzeichen, Vereinbarungen |
| Pächter | Name, Anrede, Straße, Ort, Anschrift, Betriebsnummer, Nummer |
| Verpächter | Name, Anschrift, Ort, Vertreten |
| Fläche / Flurstücke | Fläche.ha, Fläche.m2, Flurstücke.Anzahl, Flurstücke.Liste, Flurstücke.Tabelle |
| Sonstiges | Datum.Heute, Bild.Logo, Bild.Lageplan, Seite.Nummer und Seite.Anzahl (nur Kopf-/Fußzeile) |

<!-- hilfe: platzhalter -->
#### Platzhalter einfügen
Platzhalter wie «Pächter.Name» stehen im Text für Angaben aus dem Vertrag. Es gibt drei Wege, sie einzufügen:

1. **Fenster „Platzhalter“** – Klick auf **«Platzhalter»** in der Werkzeugleiste:
   - Alle Platzhalter nach Gruppen, mit **Bedeutung** und **Wert**: im Vertragstext die Angaben des Vertrags, bei Textbausteinen und Vorlagen ein Beispiel.
   - **Suchen** findet Wörter in Name, Bedeutung und Wert, z. B. „ende“ oder „Pächter Ort“.
   - **Doppelklick**, **Enter** oder **Einfügen** setzt den Platzhalter an die Schreibmarke im Text.
   - Mit der Maus **ziehen** Sie ihn direkt an die gewünschte Stelle im Text.
   - Das Fenster bleibt offen, während Sie weiterschreiben.
2. **Beim Schreiben:** Tippen Sie **„«“**, **„<<“** oder drücken Sie **Strg+Leertaste**. Es öffnet sich eine Vorschlagsliste, die beim Weitertippen filtert, z. B. „«jahresp“. **Enter** oder **Tab** übernimmt den markierten Vorschlag, **Esc** bricht ab.
3. **Schnellauswahl:** der Pfeil neben **«Platzhalter»** zeigt die Gruppen als Menü.

Platzhalter, die an der Stelle keinen Wert bekommen, sind ausgegraut – z. B. «Seite.Nummer» außerhalb von Kopf- und Fußzeile. Im Text erscheinen solche und **falsch geschriebene** Platzhalter **rot mit Wellenlinie**; im Vertrag stünde dort „…………“. Fährt die Maus über einen Platzhalter, nennt ein Hinweis Bedeutung und Wert.

![Platzhalter](bilder/31_dialog_platzhalter.png)

*Abb. 22b: Fenster „Platzhalter“ im Vertragstext – Bedeutung und Wert des Beispielvertrags; ziehen oder per Doppelklick einfügen.*

<!-- hilfe: vertragstext -->
### 5.9.8 Vertragstext erstellen
Vertrag auswählen und im Tab *Dokumente* (oder im Menü *Pachtverwaltung → Verträge*) **„Vertragstext …“** wählen.

![Vertragstext bearbeiten](bilder/29_dialog_vertragstext.png)

*Abb. 22c: Vertragstext zum Beispielvertrag – links die Gliederung, rechts der Text von § 1 mit Platzhaltern; unten die Angaben ohne Wert.*

1. **Vorlage und Bausteine wählen** (nur beim ersten Mal):
   - Die Liste zeigt die Vorlagen zur Vertragsart des Vertrags und die für alle Vertragsarten.
   - Je Abschnitt ist der Standard-Baustein vorbelegt; einen anderen wählen Sie aus der Liste (nur passende Bausteine).
   - Optionale Abschnitte lassen sich abwählen.
   - **„Entwurf erstellen“** übernimmt die Bausteine als **Kopie**. Danach ändern Sie den Text frei; die Bausteine in den Stammdaten bleiben unverändert.
2. **Bearbeiten:**
   - Links steht die **Gliederung** mit §-Nummern. Ein Haken nimmt einen optionalen Abschnitt in den Vertrag auf oder heraus.
   - ▲/▼ ändern die Reihenfolge, **„Abschnitt …“** fügt einen eigenen Abschnitt hinzu, **„Entfernen“** löscht einen optionalen Abschnitt.
   - **„Anderen Baustein …“** ersetzt den Text des Abschnitts durch einen anderen Textbaustein.
   - Rechts bearbeiten Sie Titel und Text des Abschnitts im Editor (Abschnitt 5.9.7), auch mit **Lageplan** (erstes Blatt des aktuellen Lageplans als Bild).
   - Unter dem Text steht, aus welchem Baustein und welcher Version er stammt.
3. **Platzhalter** zeigen im Entwurf immer die aktuellen Daten des Vertrags, z. B. nach einer Änderung von Pacht oder Flächen. Soll ein Wert fest im Text stehen und änderbar sein: Rechtsklick auf den Platzhalter → **„… durch den Wert ersetzen“**.
4. **„Lageplan als Anlage“** nimmt den Lageplan ins Anlagenverzeichnis auf.
5. **Vorschau (PDF) …** zeigt den Vertrag mit Kopf- und Fußzeile und den aktuellen Werten. Darunter nennt der Dialog Platzhalter **ohne Wert**; sie erscheinen als „…………“. Ergänzen Sie diese Angaben am Vertrag, beim Pächter oder in den Stammdaten (Verpächter).
6. **Als ODT speichern …** erzeugt eine Datei zum Weiterbearbeiten in LibreOffice oder Word. Die Kopfzeile der ersten Seite ist enthalten, Kopf- und Fußzeilen je Seite nicht.
7. **Speichern** sichert den Entwurf; er steht beim nächsten Öffnen wieder bereit. **„Entwurf verwerfen“** löscht ihn; danach lässt sich ein neuer aus einer Vorlage erstellen. Beim Schließen mit Änderungen fragt der Dialog nach.
8. **Endfassung erstellen …**
   - Legt den Vertragstext als **PDF** mit den aktuellen Werten im Tab *Dokumente* ab, als neue **aktive Version** der Dokumentart *Vertragstext* (📝 in der Vertragsliste).
   - Fehlen noch Angaben, nennt die Rückfrage sie.
   - Die Werte sind in dieser Fassung **eingefroren**. Mitgespeichert werden Vorlage, Herkunft der Bausteine und die Werte zum Zeitpunkt der Endfassung.
   - Der Entwurf bleibt erhalten; jede weitere Endfassung wird eine neue Version.
   - Ältere Versionen zeigt der Tab *Dokumente* mit „Ältere Versionen anzeigen“; „Als aktive Version setzen“ wirkt wie beim Vertragsscan.
   - Mit **„Als Entwurf übernehmen …“** im Tab *Dokumente* wird eine ältere Fassung wieder zum Entwurf, z. B. für einen Nachtrag. Ein vorhandener Entwurf wird dabei ersetzt; das Plugin fragt vorher nach.

Den **unterschriebenen** Vertrag legen Sie wie bisher als **Vertragsscan** ab (Abschnitt 5.9.5). Der Filter **„ohne Vertragstext“** in der Vertragsliste zeigt Verträge ohne Endfassung. Entwürfe gehören nicht zur GeoPackage-Sicherung; die Endfassungen als Dokumente schon.

<!-- hilfe: dokumentenordner -->
### 5.9.9 Dokumentenordner verarbeiten
Viele Dokumente auf einmal – etwa ein Ordner mit eingescannten Altverträgen – lassen sich mit **„Dokumentenordner verarbeiten …“** (Menü *Pachtverwaltung → Daten*) einlesen. Die Anwendung durchsucht den gewählten Ordner **mit allen Unterordnern** nach **PDF-Dokumenten**, klassifiziert jedes Dokument und legt die eindeutig klassifizierten automatisch ab. Andere Dateitypen werden übersprungen.

**Klassifiziert** ist ein Dokument, wenn alle drei Angaben **eindeutig** feststehen:

| Angabe | Eindeutig, wenn … |
| :--- | :--- |
| **Dokumentart** | **Pachtvertrag** (Verpächter und Pächter sind als Vertragsparteien genannt) oder **sonstiges Dokument** (z. B. ein Schreiben) |
| **Flurstück** | jedes im Dokument genannte Flurstück im aktuellen ALKIS-Bestand genau einmal vorkommt |
| **Pächter** | genau ein Pächter des Bestands sicher passt – oder, bei einem Pachtvertrag, der genannte Pächter im Bestand noch fehlt und neu angelegt werden kann. Den Namen bestimmt das Regelwerk der **Namenserkennung** (Abschnitt 5.9.1): Firma, Verein, Einrichtung oder Person; ein Ansprechpartner ist nicht der Pächter, und Wörter wie „der“ oder „Firma“ allein sind kein Name |

Was dann geschieht:
- Gibt es **genau einen Vertrag** dieses Pächters auf dem Flurstück, wird das Dokument dort abgelegt: ein Pachtvertrag als **Vertragsscan** (Abschnitt 5.9.5; hat der Vertrag schon einen, als weitere Version – die bisherige bleibt aktiv), ein sonstiges Dokument als **sonstiges Dokument** (Abschnitt 5.9.6) mit dem Dateinamen als Bezeichnung.
- Gibt es zu einem **Pachtvertrag noch keinen Vertrag**, wird er im Status **Entwurf** angelegt – mit den erkannten Vertragsdaten, je Flurstück einer Pachtfläche aus ALKIS und, falls nötig, einem **neuen Pächter**. Mehrere Dokumente zum selben neuen Vertrag (z. B. eine Zweitschrift) landen am selben Vertrag.
- **Sonstige Dokumente** werden nur einem bestehenden Vertrag zugeordnet; ohne passenden Vertrag bleiben sie liegen.
- Abgelegte Dateien werden in den Ordner **„Pachtverwaltung - bearbeitete Dokumente“** im gewählten Ordner **verschoben** – jeweils in einen **Unterordner mit der Nummer des Vertrags**, dem sie zugeordnet wurden (z. B. `Pachtverwaltung - bearbeitete Dokumente/PV-2019-017/`). Zeichen, die in Ordnernamen nicht erlaubt sind (etwa `/`), werden durch `_` ersetzt; gleichnamige Dateien erhalten den Zusatz `_2`, `_3` … Dieser Ordner wird bei späteren Läufen nicht mehr durchsucht.
- **Nicht klassifizierte Dokumente bleiben, wo sie sind.** Die Spalte *Begründung / Hinweis* nennt den Grund – z. B. kein Flurstück erkannt, Flurstücksnummer mehrfach vorhanden, Pächter nur ähnlich, mehrere Verträge passen oder das Flurstück ist bereits anderweitig verpachtet. Solche Dokumente lesen Sie einzeln über *Vertragsscan einlesen …* (Abschnitt 5.9.5) ein.

**Ablauf – zuerst nur eine Prüfung:**
1. **Ordner wählen …** (oder den Pfad eintragen) und dann **Prüfen** klicken – die Auswahl des Ordners allein startet noch nichts. Die Anwendung liest und klassifiziert alle Dokumente; dabei wird **nichts angelegt und nichts verschoben**. Ein **Fortschrittsbalken** im Dialog zeigt, wie viele Dokumente geprüft sind und welche Datei bzw. Seite gerade gelesen wird. Bei vielen Dateien oder Scans dauert das eine Weile: Der Knopf *Prüfen* heißt währenddessen **Abbrechen** und beendet die Prüfung kontrolliert – auch mitten in einer Datei. Nach einem Abbruch zeigt der Dialog die bis dahin geprüften Dokumente; durchführen lässt sich erst eine vollständige Prüfung.
2. Der Dialog zeigt die **Zusammenfassung** (geprüft, klassifiziert, neue Verträge und Pächter, liegen bleibende Dokumente) und je Dokument Art, Flurstück, Pächter und das vorgesehene Ergebnis. *Nur klassifizierte Dokumente zeigen* blendet die übrigen aus.
3. **Durchführen …** fragt nach, ob die Dokumente wirklich verarbeitet werden sollen. Bei **Nein** endet der Ablauf; bei **Ja** werden die Verträge angelegt, die Dokumente abgelegt und die Dateien verschoben – wieder mit Fortschrittsbalken. **Abbrechen** beendet hier nach dem laufenden Dokument; bereits Abgelegtes bleibt abgelegt, der Rest bleibt liegen, und das Protokoll hält den Stand fest.
4. Danach stehen **Protokoll öffnen** und **Zielordner öffnen** bereit.

![Dialog Dokumentenordner verarbeiten](bilder/43_dialog_dokumentenordner.png)

*Abb. 28a: Ergebnis der Prüfung – ein neuer Vertrag mit neuem Pächter, ein Dokument zu einem bestehenden Vertrag, ein Rundschreiben bleibt liegen.*

**Protokoll:** Jeder Schritt – gefundene und übersprungene Dateien, das Ergebnis der Klassifizierung mit Begründung, angelegte Verträge und Pächter, abgelegte Dokumente, verschobene Dateien und Fehler – steht in der Textdatei `Protokoll_JJJJ-MM-TT_HHMMSS.txt` im Ordner „Pachtverwaltung - bearbeitete Dokumente“.

**Gut zu wissen:**
- Automatisch angelegte Verträge sind **Entwürfe** – bitte durchsehen (Statusfilter *Entwurf* in der Vertragsliste). Fehlt im Dokument der Pachtbeginn, trägt die Anwendung das Vertragsdatum bzw. das Tagesdatum ein und vermerkt das im Protokoll.
- Liegt dieselbe Datei schon am Vertrag, wird sie nicht noch einmal abgelegt.
- Schlägt bei einem Dokument etwas fehl, bleibt die Datei liegen; die übrigen werden weiter verarbeitet.
- Eingescannte PDFs ohne Textebene brauchen die **Texterkennung** (siehe 5.9.5, *Voraussetzungen*); das Lesen vieler Scans dauert entsprechend.

<!-- hilfe: dokumentpruefung -->
### 5.9.10 Dokumente der Verträge prüfen
Sind die Dokumente den richtigen Verträgen zugeordnet? **„Dokumente der Verträge prüfen …“** (Menü *Pachtverwaltung → Daten*) liest die an den Verträgen abgelegten **Vertragsscans und sonstigen Dokumente** (PDF) noch einmal und erkennt – wie beim Verarbeiten eines Dokumentenordners (Abschnitt 5.9.9) – Dokumentart, Pächter und Flurstück. Das Ergebnis wird mit dem Vertrag verglichen, an dem das Dokument hängt. Erzeugte Dokumente (Lageplan, Vertragstext) bleiben außen vor. **Die Prüfung selbst ändert nichts.**

1. Umfang wählen: **alle Verträge** oder **nur den gewählten Vertrag**, dann **Prüfen**. Ein Fortschrittsbalken zeigt den Stand; *Prüfen* heißt währenddessen **Abbrechen**. Wer an einer früher gespeicherten Prüfliste weiterarbeiten will, wählt stattdessen **Gespeicherte Prüfliste laden …** (siehe unten).
2. Die Liste zeigt je Dokument den Vertrag und seinen Pächter, wie es abgelegt ist, und was **im Dokument erkannt** wurde. Die **Bewertung**:

| Bewertung | Bedeutung |
| :--- | :--- |
| **stimmt** | Pächter bzw. Flurstück im Dokument passen zum Vertrag |
| **Abweichung** | als andere Dokumentart erkannt, anderer Pächter, das Flurstück gehört nicht zum Vertrag oder ein anderer Vertrag passt – mit **Vorschlag** |
| **unklar** | weder Pächter noch Flurstück erkannt |
| **nicht prüfbar** | kein PDF, kein lesbarer Text (Scan ohne Texterkennung) oder die Datei fehlt |

3. **Anzeigen** filtert die Liste, z. B. auf *nur Abweichungen* oder *nur nicht abgehakte*. Ein Doppelklick bzw. **Dokument öffnen** zeigt das Dokument, **Vertrag zeigen** springt zum Vertrag.
4. Für das markierte Dokument:
   - **Vorschlag übernehmen** setzt um, was die Prüfung vorschlägt (anderer Vertrag, andere Art bzw. anderer Pächter des Vertrags).
   - **Neu zuordnen …** hängt das Dokument an einen anderen Vertrag (Auswahl mit Suche). Ein Vertragsscan wird dort die nächste Version – aktiv, wenn der Vertrag noch keinen aktiven hat; am bisherigen Vertrag wird gegebenenfalls die jüngste verbleibende Version aktiv.
   - **Art ändern …** stellt einen Vertragsscan auf *sonstiges Dokument* um bzw. umgekehrt (als Vertragsscan nur PDF).
   - **Pächter ändern …** ändert den **Pächter des Vertrags**, an dem das Dokument hängt – etwa nach einer Hofübergabe, wenn das Dokument zum richtigen Vertrag gehört, der Vertrag aber noch den früheren Pächter führt. Wählen Sie einen Pächter aus dem Bestand (vorbelegt mit dem im Dokument erkannten) oder legen Sie den im Dokument benannten **neu an** (Angaben vorbelegt und änderbar; Partei-Nr. *P-Jahr-lfd. Nr.*). Der neue Pächter gilt für den ganzen Vertrag.
   - **Notiz …** hält eine Bemerkung zum Eintrag fest; das Kästchen in der ersten Spalte **hakt** einen Eintrag als erledigt ab.
   Nach jeder Änderung werden alle Einträge gegen den neuen Stand bewertet (ohne die Dokumente erneut zu lesen); die Spalte *Notiz / Bearbeitung* zeigt, was wann von wem geändert wurde. Die Änderung ist außerdem am Dokument vermerkt.
5. **Liste speichern (CSV) …** speichert die angezeigte Liste für Excel.

**Prüfliste als Aufgabe speichern und später weiterarbeiten:** Eine Prüfung aller Verträge dauert, und die Abweichungen lassen sich selten in einem Zug klären. **Als Aufgabe speichern …** legt eine Aufgabe an (Titel, Zuständig, Fälligkeit wie in Abschnitt 5.4.4; vorgeschlagen *„Dokumentprüfung vom …“* ohne Termin) und speichert daran den **Stand der Liste** – je Dokument das Erkannte, Haken, Notiz und Bearbeitungen. Später öffnen Sie die Liste wieder
- in der Aufgabe (Tab *Aufgaben*, *Bearbeiten*) mit **Prüfliste öffnen …** oder
- hier im Dialog mit **Gespeicherte Prüfliste laden …** (Auswahl der laufenden Aufgaben mit Prüfliste).

Beim Laden werden die Einträge **gegen den aktuellen Stand der Datenbank** neu bewertet, ohne die Dokumente noch einmal zu lesen – was inzwischen umgehängt oder geändert wurde, ist berücksichtigt; gelöschte Dokumente entfallen (mit Hinweis). Ist eine Prüfliste geladen, heißt der Knopf **In Aufgabe speichern**; beim Schließen mit ungespeicherten Änderungen fragt der Dialog nach. Jedes Speichern steht in den Notizen der Aufgabe. Ein erneutes **Prüfen** liest die Dokumente neu und behält Haken und Notizen. Die Prüfliste einer erledigten Aufgabe lässt sich nur noch ansehen.

![Dialog Dokumente der Verträge prüfen](bilder/44_dialog_dokumentpruefung.png)

*Abb. 28b: Auswertungsliste der Dokumentprüfung mit Bewertung und Vorschlag.*

> **Hinweis:** Die Erkennung arbeitet mit Mustern und dem Regelwerk der Namenserkennung (Abschnitt 5.9.1). Eine *Abweichung* ist ein Hinweis zum Nachsehen, kein Beweis – öffnen Sie das Dokument, bevor Sie es umhängen.

<!-- hilfe: vorgang -->
### 5.9.11 Vorgänge: lückenlose Dokumentation
Jeder **Vertrag**, jeder **Pächter** und jedes **Flurstück** hat genau einen **Vorgang** – eine Akte für seinen ganzen Lebenszyklus mit einer eindeutigen Nummer (`VG-V-…` Vertrag, `VG-P-…` Pächter, `VG-F-…` Flurstück). Darin steht **chronologisch jede Aktion** an dem Objekt: wann, wer (Anmeldename, aufgelöst auf Name und Dienststelle aus *Stammdaten → Ersteller*), was – und je nach Aktion die Begründung, alte und neue Werte, die Quelle und weitere Angaben. Der Vorgang **überdauert das Objekt**: Wird ein Vertrag gelöscht, wird sein Vorgang mit Datum und Grund **abgeschlossen**, aber nie gelöscht. Einträge lassen sich weder ändern noch löschen.

**Wo:** Tab **Vorgang** in den Vertragsdetails (er enthält auch die Einträge des Revisions-Logs); Menü *Pachtverwaltung → Verträge → Vorgang des Vertrags …*; im Tab *Pächter* per Rechtsklick **Vorgang des Pächters …**; im Tab *Flurstücke* **Vorgang des Flurstücks …** (für das abgefragte bzw. ausgewählte Flurstück).

**Drei Ebenen** – die **Sicht** wählt, welche angezeigt werden:

| Sicht | zeigt | für |
| :--- | :--- | :--- |
| **fachliche Sicht** (Standard) | Prozessschritte: Vertrag angelegt, Status geändert, Pächterwechsel, Pachtfläche angelegt, beendet, gelöscht, anderem Vertrag zugeordnet, Zuschnitt, ALKIS-Fortführung, Dokument abgelegt bzw. entfernt, Vertrag gelöscht; beim Flurstück: verpachtet bzw. nicht mehr verpachtet (mit Vertrag, Los und Pächter) | Sachbearbeitung, Akte, Auskunft |
| **fachlich und Bearbeitung** | zusätzlich jede Änderung von Angaben mit **altem und neuem Wert**, z. B. „Pachtende: 31.12.2026 → 31.12.2030; Aktenzeichen: – → AZ 23/4“ | Nachvollziehen von Änderungen |
| **Komplettsicht** | zusätzlich die **technischen** Einträge: jede Änderung in der Datenbank (Tabelle, Operation INSERT/UPDATE/DELETE, geänderte Spalten) | Administration, Analyse |
| **technische Sicht** | nur die Datenbankänderungen | Fehlersuche, Prüfung |

Ein Klick auf einen Eintrag zeigt darunter alle **Details** – Akteur mit Anmelde- und Datenbankname, Quelle (z. B. *Kommunale Pachtverwaltung*, *QGIS* bei Bearbeitung direkt in der Karte, *GeoPackage-Import*), Begründung, die Angaben als Liste – und alle Einträge, die **im selben Geschäftsvorfall** in anderen Vorgängen entstanden sind (z. B. beim Pächterwechsel die Einträge bei beiden Pächtern). Rechts stehen die **verknüpften Vorgänge** – beim Vertrag Pächter und Flurstücke, beim Pächter seine Verträge, beim Flurstück die Verträge darauf; ein Doppelklick öffnet sie, **◀ Zurück** kehrt zurück. Das Suchfeld filtert nach Aktion, Beschreibung, Begründung und Akteur; **CSV …** speichert die angezeigten Einträge.

**Begründungen:** Ist für eine Aktion in den Stammdaten (Seite *Vorgänge*) eine Begründung **Pflicht**, fragt der Dialog beim Speichern danach – z. B. der Vertragsdialog bei einem Statuswechsel, Pächterwechsel oder einer Änderung der Angaben, das Anlegen eines Pächters oder einer Pachtfläche, das Ändern oder Löschen eines Dokuments und die Dokumentprüfung. *Abbrechen* speichert nichts. Die Begründung steht bei allen Einträgen, die beim Speichern entstehen. Gründe aus eigenen Feldern (Pachtfläche beenden, Vertrag löschen …) und Notizen beim Erledigen einer Aufgabe erscheinen ebenso als Begründung. Die Datenbank prüft die Pflicht zusätzlich: Fehlt eine vorgeschriebene Begründung, speichert sie nichts, und das Plugin meldet „Für „…“ ist eine Begründung vorgeschrieben“. Ausgenommen sind die Bearbeitung der Geometrie (auch direkt in der Karte), die ALKIS-Fortführung und Importe. *Verträge zusammenführen* fragt nach der Begründung, weil dabei die Quellverträge gelöscht werden.

**Quelle:** Neben *Kommunale Pachtverwaltung* (Dialoge) und *QGIS (Kartenbearbeitung)* nennt der Vorgang, woher eine Änderung kam: *Excel-Import*, *GeoPackage-Import*, *Dokumentenordner*, *Vertragsscan*, *Dokumentprüfung*, *Vertrag kopieren*, *Verträge zusammenführen*, *ALKIS-Fortführung*, *Flurstück aufteilen*, *Gliederung*, *Lageplan*.

> **Hinweis:** Erfasst wird in der Datenbank selbst – auch Änderungen, die direkt in QGIS, durch Importe oder per SQL vorgenommen werden. Das Revisions-Log und das Löschprotokoll stehen ebenfalls im Vorgang; Verträge, Pächter und Flurstücksbezüge aus der Zeit vor Einführung der Vorgänge erscheinen mit dem Eintrag *aus dem Altbestand übernommen*.

**Vorgangsauszug:** **Auszug (PDF) …** im Vorgang setzt die angezeigten Einträge der gewählten Sicht als PDF – mit Logo und Namen der Gemeinde (wie der Statistik-Bericht), Vorgangsnummer, Objekt, Status, einer Tabelle aus Zeitpunkt, Aktion, Beschreibung, Begründung und Akteur, den verknüpften Vorgängen und dem Ergebnis der Integritätsprüfung – etwa für die Akte, eine Auskunft oder die Rechnungsprüfung. Beim Vertrag lässt sich der Auszug zusätzlich als sonstiges Dokument am Vertrag ablegen.

<!-- hilfe: vorgang-journal -->
#### Vorgangsjournal und Integrität
**Pachtverwaltung → System → Vorgangsjournal …** zeigt die Aktionen **aller** Vorgänge, die neuesten zuerst – die Komplettsicht für Administration, Analyse und Prüfung. Filter: Zeitraum (*von*, *bis*), Objekt (Vertrag, Pächter, Flurstück), **Sicht** (fachlich, mit Bearbeitung, komplett, technisch), Aktion, Akteur, Quelle und ein Suchtext (Beschreibung, Begründung, Objekt, Vorgangsnummer, Akteur). Ein Doppelklick bzw. **Vorgang öffnen** zeigt die Akte; **CSV …** speichert die angezeigten Einträge mit allen Angaben (auch Datenbankbenutzer, Geschäftsvorfall und Details). Angezeigt werden höchstens 5.000 Einträge.

**Integrität:** Jeder Eintrag wird – beim Verbinden und vor jeder Prüfung – **versiegelt**: Er erhält eine laufende Nummer und eine **Prüfsumme** (SHA-256) über seinen Inhalt und die Prüfsumme des vorherigen Eintrags. **Integrität prüfen …** rechnet diese Kette nach und meldet, wenn ein Eintrag nachträglich verändert, entfernt oder eingeschoben wurde. Die angezeigte **letzte Prüfsumme** kann z. B. in einer Akte vermerkt werden – jede spätere Veränderung früherer Einträge fällt dann bei der Prüfung auf.

**Auswertungen:** Die Statistik (Abschnitt 5.8.2) enthält die Gruppe **Vorgänge**: Aktionen je Monat und Ebene, Aktionen je Bearbeiter, fachliche Schritte nach Art, Änderungen nach Quelle, **Schritte ohne Begründung** (für die eine Begründung vorgesehen ist) und **aktive Verträge ohne fachlichen Schritt seit drei Jahren**.

<!-- hilfe: paechter-paket -->
### 5.9.12 Pächter-Paket: Pachtdaten für den Pächter
Ein **Pächter-Paket** gibt einem Pächter seine eigenen Daten an die Hand – als **eine Datei** (HTML), die sich ohne Installation in jedem Browser öffnet: am PC unter Windows und Linux ebenso wie auf dem **Android-Handy oder -Tablet**. Die Datei ist mit einem **Passwort verschlüsselt** und wird nur auf dem Gerät des Pächters entschlüsselt.

**Inhalt für den Pächter:**
- **Übersicht:** aktive Verträge, Pachtfläche, Zahl der Pachtflächen, Jahrespacht, die nächsten Fristen (Pachtende, Ende der Kündigungsfrist), seine Angaben.
- **Karte:** die eigenen Pachtflächen farbig nach Nutzung mit Los-Bezeichnung (Antippen zeigt Nutzung, Fläche, Pachtzins und Flurstücke), dazu die **Flurstücksgrenzen** der Umgebung (Nummern ab höherem Zoom). **Online** liegt darunter die amtliche Hintergrundkarte **basemap.de** (BKG, farbig oder grau); **offline** erscheinen nur die Flurstücksgrenzen. Nachbarflurstücke zeigen nur Nummer und Gemarkung – **keine Eigentümer**, keine fremden Verträge.
- **Verträge:** je Vertrag Laufzeit, Kündigungsfrist (mit „Kündigung bis …“), Verlängerung, Jahrespacht, Zahlungsweise, Aktenzeichen und die Pachtflächen mit Flurstücken.
- **Flächen:** Liste aller Pachtflächen, filterbar nach Vertrag und Nutzung, mit Summen; **CSV** (Excel) und **GeoJSON** (GIS- und Betriebsprogramme) zum Speichern.
- **Dokumente:** je Vertrag der **Vertragsscan**, der **Lageplan** und der **Vertragstext** (jeweils die aktive Version) und **sonstige Dokumente, die für den Pächter freigegeben sind** – zum Öffnen und Speichern. Sehr große Dokumente (über 25 MB) liegen nicht bei; das Paket sagt das.
- **Auswertung:** Fläche nach Nutzung, Fläche und Jahrespacht je Vertrag, Laufzeiten im Zeitstrahl, Pacht je Hektar.
- **Gespeicherte Angaben:** alles, was die Pachtverwaltung zur Person speichert – Kontaktdaten, Bankverbindung, SEPA-Mandat, Kassenzeichen, Bemerkung – und die Vorgänge zum Pächter und zu seinen Verträgen (Datum, Aktion, Beschreibung, Begründung; ohne Namen der Bearbeiter, höchstens die neuesten 2000). Damit ist das Paket eine Auskunft nach Art. 15 DSGVO.

**Sonstige Dokumente freigeben:** im Dialog *Dokument hinzufügen* bzw. *Angaben ändern* (Tab *Dokumente*) das Kästchen **„im Pächter-Paket mitgeben“** setzen.

**Erzeugen:** *Pachtverwaltung → Daten → Pächter-Pakete erzeugen …* oder im Tab *Pächter* per Rechtsklick *Pächter-Paket für … markierte Pächter*. Im Dialog die Pächter ankreuzen (Suche, *alle*, *keine*), das **Passwort** wählen und den **Zielordner**:
- **je Pächter ein eigenes, zufälliges Passwort** (Empfehlung, z. B. `Kp7m-W4xr-Z9tf`): Die Passwörter stehen in einer **Passwortliste** (CSV) an einem eigenen Ablageort, den Sie unter **Passwortliste** wählen, zum Beispiel in einem persönlichen Ordner. Er darf nicht im Zielordner der Pakete liegen; sonst bleibt **Erzeugen** gesperrt. Übermitteln Sie Datei und Passwort **getrennt** – etwa die Datei per E-Mail oder auf USB-Stick, das Passwort per Brief – und verwahren bzw. löschen Sie die Liste danach.
- **ein Passwort für alle** (mindestens 14 Zeichen), z. B. für eine Übergabe vor Ort.

Je Pächter entsteht `Pachtdaten_<Pächter-Nr.>_<Datum>.html` – ohne Namen, weil die Datei weitergegeben wird; welche Datei zu wem gehört, zeigen Ergebnis und Passwortliste. Die Datei zeigt den **Stand zum Erstellungsdatum**; für einen neuen Stand wird sie neu erzeugt (z. B. jährlich mit dem Pachtzinsbescheid). Jede Erzeugung steht im **Vorgang des Pächters** („Pächter-Paket (Auskunft) erstellt“, mit Datei, Stand und Verträgen) – das dokumentiert z. B. auch eine Auskunft nach Art. 15 DSGVO.

> **Hinweis für Pächter:** Datei öffnen (Doppelklick bzw. auf dem Handy über *Dateien* oder *Downloads* mit Chrome, Firefox oder Edge), Passwort eingeben. Ohne Internet funktioniert alles außer der Hintergrundkarte. Maßgeblich sind die unterzeichneten Verträge.

<!-- hilfe: paechter-doubletten -->
### 5.9.13 Pächter-Doubletten finden und vereinigen
Ist ein Pächter mehrfach angelegt – etwa „Muster Agrar GmbH“ und „Firma Muster Agrar“ oder „Mühlmuster, Hans“ und „Hans Muehlmuster“ –, führt die Vereinigung die Einträge zu **einem** Pächter zusammen. Seine Verträge gehen dabei auf den Pächter über, den **Sie** als Ziel wählen.

**Automatischer Suchlauf:** *Pachtverwaltung → Daten → Pächter-Doubletten suchen …* vergleicht alle Pächter und listet mögliche Doubletten paarweise mit **Ähnlichkeit** und **Grund**:
- **Name:** verglichen wird ohne Rechtsform, Anrede und Füllwörter (Regelwerk der Namenserkennung, *Stammdaten → Namenserkennung*), Umlaute gleich geschrieben (ä = ae, ß = ss) und unabhängig von der Reihenfolge von Vor- und Nachname. Ein gleicher Name allein ergibt höchstens 92 % – es gibt Namensvettern.
- **Merkmale:** gleiche **Betriebsnummer** (100 %) oder **IBAN** (95 %) gelten als sicher (rote Prozentzahl); gleiche **E-Mail**, **Telefonnummer** oder **Anschrift** erhöhen die Ähnlichkeit eines ähnlichen Namens.

Die **Schwelle** (Standard 75 %) legt fest, ab welcher Ähnlichkeit ein Paar erscheint. Für das markierte Paar:
- **Vereinigen …** öffnet den Vereinigungsdialog (siehe unten).
- **Keine Doublette** merkt sich das Paar; es erscheint in keinem weiteren Suchlauf (z. B. Vater und Sohn mit gleichem Namen). Der Vermerk steht in den Vorgängen beider Pächter.
- **Pächter A zeigen** springt in den Tab *Pächter*.

**Manuell:** Im Tab *Pächter* zwei oder mehr Pächter markieren und per Rechtsklick **„Pächter vereinigen …“** wählen. Bei nur einem markierten Pächter heißt der Eintrag **„Mit anderem Pächter vereinigen …“**; dann wählen Sie den zweiten Pächter mit Suche aus der Liste.

**Vereinigungsdialog:**
1. **Ziel-Pächter wählen** – vorgeschlagen ist der Pächter mit den meisten Verträgen; die Entscheidung liegt bei Ihnen. Das Ziel behält seine Pächter-Nummer.
2. **Angaben des Ziels festlegen** – je Feld (Name, Anschrift, Telefon, E-Mail, Betriebsnummer, IBAN, SEPA-Mandat, Kassenzeichen, Bemerkung) stehen die Werte aller beteiligten Pächter zur Auswahl; gelb hinterlegte Felder haben unterschiedliche Angaben. Leere Felder des Ziels werden aus den anderen Pächtern vorbelegt, Bemerkungen zusammengefasst. Jedes Feld lässt sich auch frei überschreiben.
3. Die **Vorschau** nennt, welche Verträge übergehen, bei wie vielen Pachtflächen der Pächter **Bewirtschafter** ist und wie viele Einträge in **Aufgabenlisten** umgestellt werden.
4. **Quell-Pächter:** **löschen** (Standard; sein Vorgang bleibt erhalten und wird mit „vereinigt mit …“ abgeschlossen) oder nur **deaktivieren**.
5. **Begründung** eintragen (Pflicht, solange im Aktionskatalog unter *Stammdaten → Vorgänge* so eingestellt) und **Vereinigen**.

Die Vereinigung läuft in einem Schritt: Verträge, Bewirtschafter-Angaben und Aufgabenlisten wechseln auf das Ziel, die Angaben des Ziels werden gesetzt, die Quell-Pächter gelöscht bzw. deaktiviert. Im **Vorgang** des Ziels und jedes Quell-Pächters steht die Aktion **„Pächter vereinigt“** mit Begründung und den übertragenen Verträgen; die Vorgänge der Verträge zeigen den Pächterwechsel.

## 5.10 Excel-Import; Plugin und Web-Anwendung

<!-- hilfe: excel-import -->
### 5.10.1 Excel-Import (Excel / ODS / CSV)
Vorhandene Pacht- und Pächterlisten lassen sich über **Pachtverwaltung → Daten → Import aus Excel/ODS/CSV …** übernehmen (`.xlsx`, `.ods`, `.csv`; keine zusätzliche Software nötig). Die Datei darf höchstens 50 MB groß sein und höchstens 100.000 Zeilen und 1.000 Spalten haben.

![Import-Assistent](bilder/22_dialog_excel_import.png)

*Abb. 26: Datei-Import-Assistent für Pächter und Pachtverträge.*

1. **Quelldatei, Tabellenblatt & Zeilenbereich auswählen**, z. B. Zeile 7 bis 308.
   Darunter stehen die **Vorgaben der Kommune**: *ALKIS-Präfix* (Land, Gemarkung, Flur, z. B. `051245-003-`; vorgeschlagen wird das häufigste Präfix des Katasterbestands), *Vertrags-Präfix* (Vorgabe `IMP-<Jahr>`), *Pächter-Nr.-Präfix* (Vorgabe `P-`) und *Ort neuer Pächter* (leer = kein Ort). Nach einem erfolgreichen Import werden sie gemerkt – dieselben Einstellungen nutzt auch die Web-Anwendung.
2. **Spalten-Zuordnung prüfen** – sie wird beim Laden automatisch erkannt und kann angepasst werden.
3. **„1. Prüflauf (Dry-Run) starten & Daten validieren“** – jede Zeile erhält eine Ampel: GRÜN (direkt importierbar), GELB (Import mit Nacharbeitshinweis), ROT (nicht importierbar). Pächter werden dabei als Person, Gemeinschaft oder Verein/Firma erkannt und über Name und Buchungszeichen zusammengefasst; Flurstücksangaben wie `255/2`, `727/2 + 728/1+2` oder `2830-40` werden in einzelne amtliche Flurstücke aufgelöst, Fläche und Pachtzins anteilig verteilt.
4. **Import-Modus** wählen: *Modus A – Ergänzen / Aktualisieren (Upsert)* oder *Modus B – Bestehende Verträge löschen & Bestand komplett neu aufbauen*, dann **„2. Gültige Daten jetzt in Datenbank importieren“**. Modus B löscht auch die Dokumente der Verträge, bei Ablage im Dateisystem samt Dateien. Die Erfolgsmeldung nennt die Zahl der gelöschten Dateien und die Dateien, die von Hand zu entfernen sind.
5. **„Nacharbeitsliste speichern (.csv & .md)“** sichert die Zeilen, die noch von Hand nachzuarbeiten sind.

### 5.10.2 Plugin und Web-Anwendung

Die Pachtverwaltung gibt es auch als Web-Anwendung (eigenes Repository *Pachtverwaltung-Web*). Beide nutzen dieselben Fachdienste, arbeiten aber mit **getrennten Datenbanken**: Wechselt eine Kommune ins Web, übernimmt der Betrieb den Bestand einmalig aus der Datenbank des Plugins (Kapitel 7.4, Abschnitt „Übernahme aus dem Plugin“); danach wird nur noch im Web gearbeitet.

Wird das Plugin dennoch mit einer Datenbank der Web-Anwendung verbunden, erkennt es das beim Verbinden selbst und schützt sie:

- **Datenbank der Web-Anwendung:** Die Meldungsleiste weist einmal darauf hin, die Statuszeile im Navigator zeigt *· Parallelbetrieb*. Das Plugin arbeitet wie gewohnt, ändert aber das **Datenbankschema nicht mehr selbst** – auch nicht mit Eigentümerrechten. Schemaänderungen spielt die Administration mit der Web-Anwendung ein (`python -m pachtserver.migration hochziehen`), nicht mehr mit `make db-update`.
- **Nur lesen:** Passt der Stand der Datenbank nicht zur installierten Plugin-Version, oder hat die Administration das Plugin ausdrücklich auf „nur lesen“ gestellt (Einstellung `plugin.modus = nur_lesen`, z. B. bei der Ablösung), zeigt das Plugin alle Daten weiter an, **ändert aber nichts**. Die Meldung nennt den Grund, die Statuszeile zeigt *· nur lesen*. Die Datenbank selbst verweigert dann jede Änderung, und der Pachtflächen-Layer lässt sich nicht bearbeiten. Abhilfe: die passende Plugin-Version installieren bzw. die Migrationen einspielen lassen.
- Änderungen aus Plugin und Web-Anwendung erscheinen gemeinsam in den **Vorgängen**; die Quelle zeigt, woher eine Änderung kam (*QGIS*, *Web*, *Web-Hintergrund*).
