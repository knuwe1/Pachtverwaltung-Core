# 10 Glossar

Das Glossar erklärt die Fach- und Technikbegriffe der Kapitel 1 bis 9. Die Spalte „Kapitel“ nennt den Abschnitt, in dem der Begriff ausführlich beschrieben ist. Begriffe in Codeschrift sind Namen aus Code, Datenbank oder Konfiguration.

## 10.1 Kataster und Geodaten

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Abbild des Flurstücks** | Kopie der Flurstücksgeometrie, die die Datenbank mit jedem Flurstücksbezug speichert. So bleibt ein Bezug nachvollziehbar, auch wenn sich das Kataster später ändert. | 2.2 |
| **ALKIS-Fortführung** | siehe Fortführung | 3.11 |
| **ALKIS-Import** | Einlesen eines Bestandsdatenauszugs im NAS-Format in das Schema `public`. Verträge, Pächter und Pachtflächen ändern sich dabei nicht; Pachtlose auf entfallenen oder fortgeführten Flurstücken werden zu offenen Fortführungen. | 3.22.4 |
| **alkisimport** | Werkzeug von NorBIT, das NAS-Daten in eine PostgreSQL/PostGIS-Datenbank lädt. Die ALKIS-Tabellen im Schema `public` folgen seinem Aufbau; der Kern bringt einen eigenen Importer mit. | 2.2 |
| **basemap.de** | amtliche Grundkarte des Bundesamts für Kartographie und Geodäsie, grau oder farbig. Sie steht in der Web-Anwendung immer als Hintergrund bereit und liegt Außendienst- und Pächter-Paket zugrunde. | 3.8 |
| **Bestandsdatenauszug** | Lieferung des Katasteramts mit Flurstücken, Buchungen, Eigentümern und Nutzung im NAS-Format. | 3.22.4 |
| **Eigentümer (ALKIS)** | im Kataster geführter Eigentümer eines Flurstücks. Suche, Kartenfilter und Filtervorlagen können danach auswählen; im Pächter-Paket stehen keine Eigentümer. Nicht gemeint ist der Eigentümer des Schemas. | 3.8 |
| **EPSG:25832** | Koordinatenreferenzsystem ETRS89 / UTM Zone 32N. Alle Geometrien des Systems werden darin gespeichert. | 1.1 |
| **Flur** | Teil einer Gemarkung; ein Flurstück liegt in genau einer Flur. | 3.8 |
| **Flurstück** | kleinste Einheit des Katasters mit einer Nummer aus Zähler und gegebenenfalls Nenner, z. B. `255/2`. Aktuell ist ein Flurstück, solange sein Ende-Datum (`endet`) leer ist. | 3.8 |
| **Flurstücksbezug** | von der Datenbank berechnete Zuordnung eines Pachtloses zu einem Flurstück mit Anteil, Kennzeichen für Teilflächenbezug, Abbild des Flurstücks und Gültigkeit. Sein Status ist `AKTIV`, `HISTORISCH_FORTGEFUEHRT` oder `MANUELL_BEENDET`. | 2.2 |
| **Flurstückskennzeichen** | eindeutige amtliche Bezeichnung eines Flurstücks aus Land, Gemarkung, Flur, Zähler und Nenner. | 3.8 |
| **Flurstückssuche** | Suche nach Flurstücken über Nummer, Flur, Gemarkung, Flurstückskennzeichen oder Eigentümer; mehrere Suchbegriffe trennt ein Semikolon. Plugin und Web-Anwendung verstehen dieselbe Schreibweise. | 3.8 |
| **Fortführung** | Änderung des Katasters, z. B. Teilung, Verschmelzung oder neue Vermessung von Flurstücken. Das alte Flurstück erhält ein Ende-Datum (`endet`), neue Flurstücke entstehen. | 5.7 |
| **Fortführung übernehmen** | Die alten Flurstücksbezüge eines Pachtloses werden historisiert, und das Los wird mit den aktuellen Flurstücken neu verschnitten. Geometrie und Pachtzins des Loses bleiben gleich. | 3.11 |
| **Gebiet** | Flächen, Linien oder Punkte, gegen die die räumliche Abfrage prüft, z. B. Wasserschutzgebiete. Ein Gebiet, das die Fachadministration nicht für alle speichert, entfernt die Web-Anwendung nach einem Tag. | 3.12 |
| **Gemarkung** | Katasterbezirk, der sich in Fluren gliedert, z. B. `1245 Musterstadt-Nord` im Demobestand. | 3.8 |
| **GeoPackage** | offenes Dateiformat des OGC für Geodaten (`.gpkg`). Es dient als Format der GeoPackage-Sicherung, der Kartenthemen und als Quelle von Gebieten. | 5.9.4 |
| **gml_id** | technische Kennung eines ALKIS-Objekts; sie kann sich bei einem Neuimport ändern. Fachdaten verweisen über sie auf Flurstücke, ohne Fremdschlüssel. | 2.2 |
| **Grundkarte** | siehe basemap.de | 3.8 |
| **Historisierung** | Nach einer Fortführung bleiben die alten Flurstücksbezüge mit Gültigkeitszeitraum und Status `HISTORISCH_FORTGEFUEHRT` erhalten. | 5.7 |
| **Kartenfilter** | Regel oder SQL-Ausdruck, der Flurstücke in der Karte des Plugins ausblendet, z. B. „Nur Eigentum Kommune“; die Pachtflächen folgen den eingeblendeten Flurstücken. Ein gespeicherter Kartenfilter ist eine Filtervorlage, in der Web-Anwendung eine Ansicht. | 5.3.4 |
| **Katasterfortführung** | siehe Fortführung | 5.7 |
| **Nachfolger** | Flurstücke, die nach einer Fortführung an die Stelle eines untergegangenen Flurstücks treten und ein Pachtlos jetzt überdecken. | 3.11 |
| **Offene Fortführung** | Pachtlos mit aktivem Flurstücksbezug auf ein untergegangenes Flurstück; die Datenbanksicht `v_alkis_fortfuehrung_konflikte` meldet es. In der Vertragsliste der Web-Anwendung trägt der Vertrag das Kennzeichen „Fortführung offen“. | 3.11 |
| **Räumliche Abfrage** | Suche nach Pachtlosen, die ein Gebiet schneiden, ganz darin liegen oder höchstens einen Abstand davon haben. Das Plugin nimmt die Gebiete aus einem Layer des Projekts, die Web-Anwendung aus Datei, WFS-Dienst, Zeichnung oder gespeichertem Gebiet. | 3.12 |
| **Sliver** | siehe Splitter | 5.1 |
| **Splitter** | winzige Schnittfläche unter 0,5 m², die durch ungenaues Zeichnen entsteht. Sie zählt nicht als Flurstücksbezug, damit kein Nachbarflurstück fälschlich im Vertrag erscheint. | 2.1 |
| **Untergegangenes Flurstück** | Flurstück, dessen Ende-Datum (`endet`) nach einer Fortführung gesetzt ist. | 5.7 |
| **Verschnitt** | Berechnung der Schnittflächen eines Pachtloses mit den aktuellen Flurstücken. Die Datenbank führt ihn nach jeder Geometrieänderung aus und schreibt die Flurstücksbezüge neu. | 2.1 |
| **Zurückstellen (Fortführung)** | Vormerken einer offenen Fortführung mit Pflicht-Vermerk und möglicher Wiedervorlage, wenn noch etwas zu klären ist. Das gibt es nur in der Web-Anwendung. | 3.11 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.2 Pachtverwaltung

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **ALKIS-Präfix** | Vorgabe aus Land, Gemarkung und Flur, z. B. `051245-003-`, mit der der Excel-Import Flurstücksangaben einer Tabelle zu Flurstückskennzeichen ergänzt. | 3.22.3 |
| **Ampel** | Bewertung jeder Zeile im Prüflauf des Excel-Imports: grün direkt übernehmbar, gelb mit Nacharbeit, rot nicht übernehmbar. | 3.22.3 |
| **Arbeitskorb** | Liste der jetzt fälligen Aufgaben in der Web-Anwendung, die eigenen zuerst; er steht auf der Startseite und im Bereich Aufgaben. | 3.18 |
| **Aufgabe** | etwas zu Erledigendes: frei, an einem Vertrag oder mit einer Checkliste von Verträgen, Pächtern oder Pachtlosen. Ihr Status ist offen, in Arbeit, zurückgestellt, erledigt oder verworfen. | 2.2 |
| **Aufgabe aus Kriterien** | Aufgabe, deren Checkliste aus gespeicherten Bedingungen entsteht, z. B. „aktive Verträge mit mehr als 2 ha“. „Neu ermitteln“ nimmt später hinzukommende Treffer auf. | 5.4.4 |
| **Auswertung** | Tabelle mit Summenzeile und Diagramm über den Bestand, eingebaut oder selbst angelegt; exportierbar als XLSX oder CSV. | 3.20 |
| **Bankverbindung** | IBAN, SEPA-Mandat und Kassenzeichen eines Pächters. Sie sieht nur, wer das Recht `bankverbindung_sehen` hat. | 8.10 |
| **Baukasten** | Werkzeug zum Zusammenstellen von Bedingungen über Verträge, Pächter oder Pachtlose ohne SQL. Es dient für Aufgaben aus Kriterien und eigene Auswertungen. | 5.4.4 |
| **Beendete Pachtfläche** | Pachtlos, das ab einem Datum nicht mehr verpachtet ist, z. B. nach einer Teilrückgabe. Es bleibt mit allen Angaben erhalten, zählt nirgends mehr mit und lässt sich wieder aktivieren. | 5.6 |
| **Berechnungsfläche** | Fläche, mit der der Pachtzins eines Loses rechnet: die eingetragene Vertragsfläche (`flaeche_vertrag_m2`), sonst die Fläche aus der Geometrie. | 2.1 |
| **Berechnungsmodus** | Art der Pachtzinsrechnung eines Loses: `HEKTARPREIS` (Fläche in ha mal Preis), `QM_PREIS` (Fläche in m² mal Preis) oder `PAUSCHAL` (der Preis selbst). | 2.1 |
| **Betriebsnummer** | landwirtschaftliche Betriebsnummer eines Pächters (LW-Betriebsnummer, InVeKoS); sie dient auch der Suche nach Doubletten. | 5.4.1 |
| **Bewirtschafter** | Partei, die eine Fläche anstelle des Pächters bewirtschaftet (Pflugtausch); sie kann je Pachtlos hinterlegt werden. | 2.2 |
| **Checkliste** | Liste von Verträgen, Pächtern oder Pachtlosen an einer Aufgabe; jede Zeile lässt sich abhaken und mit einer Notiz versehen. | 5.4.4 |
| **Doppelverpachtung** | Überlappung zweier aktiver Pachtlose aktiver Verträge um mehr als 1 m². Lose überlagernder Nutzungsarten zählen nicht. | 2.1 |
| **Doublette** | Pächter, der mehrfach angelegt ist. Der Suchlauf vergleicht Name, Betriebsnummer, IBAN, E-Mail, Telefon und Anschrift; ein Paar lässt sich vereinigen oder als „keine Doublette“ markieren. | 5.9.13 |
| **Eigene Auswertung** | selbst angelegte Auswertung aus dem Baukasten oder als einzelne SELECT- bzw. WITH-Abfrage, die nur lesend läuft. Sie steht in Plugin und Web-Anwendung zur Verfügung. | 3.20.2 |
| **Endgültig löschen** | Entfernen eines Pachtloses, Vertrags oder Pächters, gedacht für Fehleingaben. Umriss und Grund eines gelöschten Loses bleiben im Revisions-Log. | 5.6 |
| **Erinnerung** | Vorgänger der Aufgaben. Die Einträge wurden in Aufgaben am Vertrag übernommen; die Tabelle `erinnerung` ist Altbestand. | 2.2 |
| **Excel-Import** | Übernahme von Pächtern und Verträgen aus einer Tabelle (XLSX, ODS, CSV) mit Spaltenzuordnung, Prüflauf und Nacharbeitsliste. „Ergänzen“ legt an bzw. aktualisiert, „Ersetzen“ baut Pächter, Verträge und Pachtflächen neu auf. | 3.22.3 |
| **Fälligkeit** | Zeitpunkt, an dem eine Aufgabe ansteht: festes Datum, Abstand zum Pachtende oder zum Ablauf der Kündigungsfrist, oder ohne Termin. | 5.4.4 |
| **Fehlzuordnung korrigieren** | Zuordnung eines Loses zu einem anderen Vertrag rückwirkend; beide Verträge zeigen „Vertrag gewechselt“. | 5.6 |
| **Flurstück aufteilen** | Assistent, der ein Flurstück mit Schnittlinien in Teile zerlegt und jedes Teil einem vorhandenen Los, einem neuen Pachtlos oder „unverpachtet“ zuordnet. Alle Änderungen werden in einem Schritt gespeichert. | 3.9 |
| **Flurstücksgliederung** | Aufteilung eines Flurstücks in dauerhafte Teilflächen („TF 1“, „TF 2“ …), die es lückenlos und ohne Überlappung überdecken. Ein Trigger gleicht sie nach jeder Änderung an Pachtflächen ab. | 2.1 |
| **Folgevertrag** | neuer Vertrag beim Kopieren mit „umhängen“: Die Lose enden im bisherigen Vertrag am Tag des Wechsels und gehen als neue Lose an den neuen Vertrag; der bisherige Vertrag endet am Vortag. | 5.4.5 |
| **Freie Aufgabe** | Aufgabe ohne Bezug auf einen Vertrag. | 5.4.4 |
| **Freie Fläche** | Teil eines Flurstücks, der zu keiner anderen Pachtfläche gehört. Zeichnen und Zuschneiden einer Pachtfläche bleiben darin. | 3.5 |
| **Führendes Los** | Los, das beim Verschmelzen Nutzungsart, Preis und Auflagen behält und die Gesamtfläche bekommt. | 5.6 |
| **Gebiet aufteilen** | gemeinsames Aufteilen mehrerer aneinandergrenzender Flurstücke (höchstens 30) in einem Durchgang. Ein Teil und sein Los können dann über mehrere Flurstücke reichen. Der Name meint die gewählten Flurstücke, nicht ein Gebiet der räumlichen Abfrage. | 3.9 |
| **Gemeinsame Grenze** | Grenze zweier angrenzender Pachtflächen, auch verschiedener Verträge. Wird sie verschoben, folgt die Nachbarfläche, und beide werden zusammen gespeichert. | 3.5 |
| **GeoPackage-Sicherung** | fachlicher Export des ganzen Bestands einer Datenbank als GeoPackage mit Pächtern, Verträgen, Pachtflächen, Gliederung, Dokumenten, Aufgaben, Vorgängen und Statistik, ohne ALKIS-Bestand. Sie lässt sich als Wiederherstellung (Bestand ersetzen) oder als Zusammenführen einspielen und ersetzt die Datenbanksicherung nicht. | 3.22.2 |
| **Gliederung** | siehe Flurstücksgliederung | 2.1 |
| **Gliederung prüfen** | Prüflauf über alle geteilten Flurstücke mit Empfehlung je Befund: „Gliederung auflösen“, „neu abgleichen“ oder „neu aufbauen“. Das Reparieren ändert Pachtlose und Verträge nicht. | 3.10 |
| **Hauptnutzung** | Nutzungsart mit der größten Fläche eines Vertrags. | 5.8.2 |
| **Hektarpreis** | Preis je Hektar eines Pachtloses, vorbelegt mit dem Standardpreis der Nutzungsart. Er erscheint nur bei eingeschalteter Pachtzinsberechnung. | 3.5 |
| **Jahrespacht** | jährlicher Pachtzins eines Vertrags. Ohne Pachtzinsberechnung gilt der am Vertrag erfasste Betrag, sonst die Summe der Pachtlose; eine Pauschalpacht hat Vorrang. | 5.4.2 |
| **Kartenthema** | Einfärbung der Karte nach Nutzungsart, Pachtpreis, Restlaufzeit oder „Flurstücke der Kommune: verpachtet oder nicht“, mit Legende. Ein Kartenthema lässt sich als GeoPackage speichern. | 3.20.3 |
| **Kennzahlen** | Überblickswerte der Statistik, z. B. aktive Verträge, verpachtete Fläche und Jahrespacht, mit der Änderung seit dem letzten Stichtag. Die Betriebswerte für Prometheus heißen Betriebskennzahlen. | 3.20 |
| **Klon – noch zu prüfen** | Kennzeichen eines kopierten Vertrags, bis ihn jemand durchgesehen hat; im Plugin „Ⓚ“, in der Web-Anwendung „Klon – prüfen“. | 5.4.5 |
| **Kommune** | Gemeinde oder Stadt, deren Pachtverträge das System verwaltet. In der Web-Anwendung heißt sie Mandant. | 1.1 |
| **Listenauswahl** | Auswahl der Aufgabenliste: fällige, alle laufenden oder abgeschlossene Aufgaben. Die Web-Anwendung beschriftet sie mit „Ansicht“. | 3.18 |
| **Los** | siehe Pachtlos | 2.2 |
| **Nacharbeitsliste** | Liste der gelben und roten Zeilen eines Excel-Imports zum Abarbeiten von Hand, auch als CSV. | 3.22.3 |
| **Nachtrag** | geänderter Vertrag als eigener Datensatz, der auf seinen Vorgänger verweist. Aktuell ist die Version ohne Nachfolger. | 2.1 |
| **Nutzungsart** | Art der Nutzung eines Pachtloses, z. B. Ackerland oder Grünland, mit Standardpreis je Hektar. Der Katalog enthält die Arten aus ALKIS und eigene Einträge. | 5.9.1 |
| **Pächter** | Person, Betrieb oder Verein, der Flächen pachtet; gespeichert als Partei mit der Rolle `PAECHTER`. | 2.2 |
| **Pächternummer** | siehe Partei-Nr. | 3.6 |
| **Pachtfläche** | siehe Pachtlos | 2.2 |
| **Pachtlos** | räumlich abgegrenzte Fläche eines Vertrags mit eigener Geometrie, Nutzungsart und Preis (Tabelle `pacht.pacht_flaeche`). Die Datenbank berechnet daraus Fläche, Pachtzins und Flurstücksbezüge. | 2.2 |
| **Pachtvertrag** | Vertrag zwischen Kommune und Pächter mit Laufzeit, Fristen, Zahlungsweise und Pachtlosen. Er gehört zu genau einem Pächter. | 2.2 |
| **Pachtzins** | Betrag je Pachtlos, den die Datenbank nach dem Berechnungsmodus aus Fläche und Preis rechnet. Auf die Jahrespacht wirkt er nur bei eingeschalteter Pachtzinsberechnung. | 2.1 |
| **Pachtzinsberechnung** | Einstellung der Stammdaten: Jahrespacht wie am Vertrag erfasst (Standard) oder aus den Pachtlosen berechnet. Sie gilt für alle Arbeitsplätze. | 5.9.1 |
| **Partei** | Datensatz in `pacht.partei` mit der Rolle Pächter, Verpächter oder Bewirtschafter. | 2.2 |
| **Partei-Nr.** | eindeutige Nummer einer Partei (`partei_nr`), z. B. `P-2026-004`. Die Web-Anwendung nennt sie Pächternummer, das Plugin auch Pächter-Nr. oder Debitor. | 5.4.1 |
| **Pauschalpacht** | fester Jahresbetrag am Vertrag (`pachtzins_pauschal_eur`). Er hat Vorrang vor der Summe der Pachtlose. | 2.1 |
| **Prüflauf** | Durchgang, der prüft und zeigt, aber noch nichts speichert, z. B. beim Excel-Import, ALKIS-Import, Dokumentenordner oder bei „Gliederung prüfen“. Das Plugin nennt ihn beim Excel-Import auch „Dry-Run“. | 3.22.3 |
| **Schlag** | siehe Pachtlos | 5.5 |
| **Schnittlinie** | im Assistenten „Flurstück aufteilen“ gezeichnete Linie, die ein Flurstück in Teile zerlegt. Endet sie an ihrem Anfang, entsteht ein Ausschnitt. | 3.9 |
| **Stammdaten** | gemeinsame Einstellungen und Kataloge einer Datenbank, z. B. Ersteller, Vertragsarten, Nutzungsarten, Dokumentablage, Vorlagen und Aktionskatalog. Die Web-Anwendung pflegt sie im Bereich Verwaltung. | 3.22 |
| **Statistik-Bericht** | siehe Statistikbericht; so heißt der Dialog im Plugin | 5.8.2 |
| **Statistikbericht** | PDF mit Kennzahlen, Diagrammen und Tabellen ausgewählter Auswertungen, mit Logo und Name der Kommune. | 3.20.1 |
| **Stichtag** | gespeicherter Stand der Kennzahlen, einmal im Monat automatisch oder von Hand; daraus entstehen Verläufe und Änderungen „seit …“. Nicht gemeint ist der Übernahmestichtag. | 3.20 |
| **Tabellenimport** | siehe Excel-Import | 7.10 |
| **Teilfläche** | dauerhafter Teil eines gegliederten Flurstücks (Tabelle `pacht.teilflaeche`), verpachtet oder unverpachtet. Die Oberflächen nennen auch ein Pachtlos unter 98 % eines Flurstücks „Teilfläche“; gemeint ist dann ein Teilflächenbezug. | 2.1 |
| **Teilflächenbezug** | Flurstücksbezug eines Pachtloses, das weniger als 98 % eines Flurstücks abdeckt; Gegenstück der Vollfläche. | 2.1 |
| **Überlagernde Nutzungsart** | Nutzungsart wie Jagd, deren Lose andere Lose überdecken dürfen. Sie nehmen an Gliederung, Aufteilung und Doppelverpachtungs-Warnung nicht teil und zählen in Flächensummen nicht mit. | 5.9.1 |
| **Unverpachtete Teilfläche** | Teilfläche einer Gliederung ohne Pachtlos, z. B. Weg, Graben oder Gehölz. Sie bleibt mit Bezeichnung erhalten, auch wenn ihr bisheriges Los beendet wird. | 5.5 |
| **Vereinigen** | Zusammenlegen doppelt angelegter Pächter zu einem Ziel-Pächter; Verträge, Bewirtschafter-Angaben und Aufgabenlisten wechseln auf das Ziel. Der andere Pächter wird gelöscht oder deaktiviert, sein Vorgang bleibt erhalten. | 5.9.13 |
| **Verpächter** | Partei, die Flächen verpachtet; im Vertragstext die Kommune mit Name, Anschrift und „vertreten durch“. | 2.2 |
| **Verschmelzen** | Zusammenlegen mehrerer aneinandergrenzender Pachtlose desselben Vertrags zu einem; die übrigen Lose werden gelöscht. | 5.6 |
| **Vertragsart** | Eintrag im Katalog der Vertragsarten, z. B. Landpacht, Kleingarten, Jagdpacht oder Gestattung; gepflegt in den Stammdaten. | 5.9.1 |
| **Vertragsnummer** | eindeutige Nummer eines Vertrags, z. B. `PV-2024-001`. | 2.2 |
| **Vertragsstatus** | Zustand eines Vertrags: `ENTWURF`, `AKTIV`, `GEKUENDIGT`, `ABGELAUFEN` oder `RUHEND`. Auswertungen zählen als aktiv nur Verträge mit Status Aktiv und ihre aktiven Pachtlose. | 2.1 |
| **Vervielfältigen** | Erzeugen mehrerer neuer Verträge aus einem Vertrag, je mit eigenem Pächter und ohne Pachtflächen, z. B. für Kleingärten. | 5.4.5 |
| **Vollfläche** | Pachtlos über ein ganzes Flurstück, also mindestens 98 % seiner Fläche. | 5.3.1 |
| **Vorlauf** | Zahl der Tage vor der Fälligkeit, ab der eine Aufgabe als fällig erscheint. | 5.4.4 |
| **Weiterverpachten** | Zuordnung eines Loses zu einem anderen Vertrag zu einem Datum: Das Los endet im bisherigen Vertrag, im neuen entsteht ein neues Los mit derselben Fläche. | 5.6 |
| **Wiederholung** | Regel, nach der beim Erledigen einer Aufgabe die nächste Aufgabe der Serie entsteht, z. B. jährlich; die Checkliste wird übernommen. | 5.4.4 |
| **Wiedervorlage** | Verschieben einer Aufgabe oder einer zurückgestellten Fortführung auf ein neues Datum. | 3.18 |
| **Zusammenführen** | (1) Überführen fälschlich einzeln erfasster Verträge desselben Pächters in einen Zielvertrag; die übrigen Verträge werden gelöscht. (2) Einspielen einer GeoPackage-Sicherung, bei dem Fehlendes hinzukommt und Vorhandenes bleibt. | 5.4.3 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.3 Dokumente und Druck

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Dateisystem-Ablage** | Dokumentablage `DATEISYSTEM`: Die Datenbank speichert den Pfad aus Sicht der Arbeitsplätze, z. B. `Z:\Pacht\…`. Die Web-Anwendung übersetzt ihn über die Pfadzuordnung und kann den Bestand dann nicht als GeoPackage sichern. | 7.4 |
| **Dokument** | Datei an einem Vertrag (Tabelle `pacht.dokument`) mit Dokumentart; der Inhalt liegt in der Datenbank oder im Dateisystem. | 2.2 |
| **Dokumentablage** | Speicherort neuer Dokumente: Datenbank (Standard, empfohlen) oder Verzeichnis bzw. Netzlaufwerk. Die Einstellung ist geschützt. | 5.9.1 |
| **Dokumentart** | Art eines Dokuments mit festem Verhalten: ersetzend (Lageplan), versioniert (Vertragsscan, Vertragstext) oder einzeln (sonstige Dokumente). | 2.2 |
| **Dokumentenordner** | Funktion, die viele PDF-Dokumente aus einem Ordner oder ZIP auf einmal klassifiziert und die eindeutigen ablegt. Nicht eindeutige Dokumente bleiben mit Grund liegen. | 5.9.9 |
| **Dokumentprüfung** | erneutes Lesen abgelegter Vertragsscans und sonstiger Dokumente und Vergleich mit ihrem Vertrag, ohne etwas zu ändern. Die Bewertung lautet stimmt, Abweichung, unklar oder nicht prüfbar. | 5.9.10 |
| **Druckebene** | Kartendienst, den die Web-Anwendung bei Lageplan und Kartenkopie unter die Flurstücke legt, z. B. ein Luftbild. Die Vorgabe steht in den Stammdaten und lässt sich je Druck ändern. | 4.5 |
| **Eingangsordner** | Ordner am Server, z. B. vom Scanner befüllt, den der Worker im eingestellten Takt wie einen Dokumentenordner verarbeitet. Seine Dateien durchlaufen die Dateiprüfung nicht. | 7.4 |
| **Endfassung** | Vertragstext als PDF mit eingefrorenen Werten, abgelegt als neue aktive Version der Dokumentart Vertragstext. | 3.14 |
| **Entwurf (Vertragstext)** | bearbeitbarer Vertragstext eines Vertrags, entstanden als Kopie der gewählten Textbausteine. Platzhalter zeigen darin immer die aktuellen Daten. | 5.9.8 |
| **Ersteller** | Person oder Dienststelle, die auf erzeugten Dokumenten steht; zugleich die Bearbeiter, die für Aufgaben zuständig sein können. Der hinterlegte Anmeldename ordnet „meine“ Aufgaben zu. | 5.9.1 |
| **Grundgerüst** | neutrale Vertragsvorlage je Vertragsart, die die Anwendung anlegt. Die rechtlich verbindlichen Formulierungen hinterlegt die Kommune selbst. | 5.9.7 |
| **Kartenkopie** | druckfertige Karte beliebiger Pachtflächen oder Flurstücke nach Kartenfilter, Filtervorlage oder Vertragsliste, rot umrandet und mit Textblock. Sie entsteht als PDF, SVG oder PNG und wird nicht am Vertrag abgelegt. | 3.16 |
| **Klassifiziert** | Ein Dokument ist klassifiziert, wenn Dokumentart, Flurstück und Pächter eindeutig feststehen; nur dann legt der Dokumentenordner es ab. | 5.9.9 |
| **Lageplan** | automatisch erzeugter Plan der Pachtflächen oder Flurstücke eines Vertrags auf DIN A4, je Blatt als SVG, mit Schriftfeld und Übersichtsfenster. Ein neuer Lageplan ersetzt den bisherigen. | 5.9.2 |
| **Namenserkennung** | Regelwerk, mit dem Vertragsscan, Dokumentenordner und Dokumentprüfung den Pächter in einem Text erkennen. Die Kommune ergänzt es um eigene Einträge, z. B. örtliche Vereine. | 5.9.1 |
| **Pächter-Paket** | mit Passwort verschlüsselte HTML-Datei mit den Daten eines Pächters: Verträge, Pachtlose, Karte, Fristen, Dokumente und alle gespeicherten Angaben zur Person samt Vorgängen; sie öffnet sich ohne Installation in jedem Browser. Das Paket dient als Auskunft nach Art. 15 DSGVO; jede Erzeugung steht im Vorgang des Pächters. | 3.7 |
| **Passwortliste** | CSV-Datei mit den Passwörtern erzeugter Pächter-Pakete. Sie wird getrennt von den Paketen weitergegeben und aufbewahrt. | 3.7 |
| **Pfadzuordnung** | Variable `PACHT_ABLAGE_ZUORDNUNG`, die Pfade der Arbeitsplätze Pfaden am Server zuordnet, z. B. `Z:\Pacht=/mnt/pacht`. Ohne sie lehnt die Web-Anwendung die Dateisystem-Ablage ab. | 7.4 |
| **Platzhalter** | Feld wie «Pächter.Name» in Vorlage, Textbaustein oder Vertragstext, das beim Erzeugen mit den Angaben des Vertrags gefüllt wird. Ein Platzhalter ohne Wert erscheint als „…………“. | 5.9.7 |
| **Prüfliste (Dokumentprüfung)** | gespeicherter Stand einer Dokumentprüfung an einer Aufgabe (`pacht.aufgabe_pruefliste`), an dem mehrere Personen in Plugin und Web weiterarbeiten. | 5.9.10 |
| **Schriftfeld** | Feld unten rechts auf dem Lageplan mit Nordpfeil, Maßstab, Gemarkung, Flächenangaben, Vertragsnummer, Ersteller und Datum, auf Wunsch mit Logo. | 5.9.2 |
| **Serien-Lagepläne** | Lagepläne vieler Verträge auf einmal (höchstens 500) als Hintergrundaufgabe der Web-Anwendung. Das Ergebnis ist ein ZIP oder die Ablage an den Verträgen. | 3.15.1 |
| **Sonstiges Dokument** | weitere Unterlage am Vertrag mit frei wählbarer Bezeichnung, Dokumentdatum und Bemerkung; beliebig viele, nicht versioniert. | 5.9.6 |
| **Textbaustein** | versionierter Text eines Abschnitts mit Platzhaltern, gültig für bestimmte Vertragsarten. Jede Änderung am Text wird eine neue Version. | 5.9.7 |
| **Texterkennung** | Umwandlung eingescannter Seiten in Text mit Tesseract und deutschem Sprachpaket. Im Plugin läuft sie lokal am Arbeitsplatz, in der Web-Anwendung auf dem Server. | 5.9.5 |
| **Übersichtsfenster** | kleine Karte unten links im Lageplan mit dem Umriss der Gemarkung und roten Markern an der Lage der Flächen. | 5.9.2 |
| **Version (Dokument)** | Fassung eines versionierten Dokuments. Je Vertrag und Dokumentart ist genau eine Version aktiv. | 2.2 |
| **Vertragsgenerator** | siehe Vertragstext | 5.9.7 |
| **Vertragsscan** | eingescannter Papiervertrag als PDF. Die Anwendung liest die Angaben aus, legt sie zur Prüfung vor und legt danach einen Vertrag als Entwurf an oder ordnet den Scan einem vorhandenen Vertrag zu. | 5.9.5 |
| **Vertragstext** | aus Vertragsvorlage und Textbausteinen zusammengesetzter Vertrag, bearbeitet als Entwurf und abgelegt als Endfassung. Nach der Umstellung auf das Web-Format wird er nur noch in der Web-Anwendung bearbeitet. | 3.14 |
| **Vertragsvorlage** | Aufbau eines Vertrags je Vertragsart: Abschnitte mit Standard-Baustein, Pflicht und §-Nummer sowie das Seitenlayout. | 5.9.7 |
| **Volltextsuche** | Suche nach Wörtern in Dokumenten mit deutschen Wortformen über die globale Suche der Web-Anwendung. Der Text stammt aus der Textebene des PDF oder aus der Texterkennung. | 3.17 |
| **Web-Format** | bereinigtes HTML, in dem die Web-Anwendung Vertragstexte speichert (`format: "web-1"`). Die Umstellung bringt alle Texte einmalig in dieses Format und sperrt das Bearbeiten im Plugin. | 4.8 |
| **Zusatzlayer** | Layer des QGIS-Projekts, die laut Stammdaten in den Lageplan des Plugins gedruckt werden, z. B. ein Luftbild. | 5.9.1 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.4 Vorgänge und Prüfung

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Akteur** | handelnde Person in einem Vorgangseintrag: in der Web-Anwendung Name und Kennung aus dem geprüften Token, im Plugin der Anmeldename des Rechners. Im Plugin ist nur `db_benutzer` verlässlich. | 8.9 |
| **Aktion** | einzelner Eintrag eines Vorgangs (`pacht.vorgang_aktion`) mit Zeitpunkt, Akteur, Quelle, Begründung und Details. Aktionen lassen sich nur anfügen. Die Funktionen des Plugins (`QAction`) heißen nicht Aktion. | 2.2 |
| **Aktionskatalog** | Katalog `pacht.vorgang_aktionsart` mit Bezeichnung, Ebene und Begründungsregel (`PFLICHT`, `OPTIONAL`, `KEINE`) je Aktionsart. Ändern darf ihn nur `pacht_verwaltung`. | 4.4 |
| **Altbestand (Vorgang)** | Einträge „aus dem Altbestand übernommen“ für Verträge, Pächter und Flurstücksbezüge aus der Zeit vor Einführung der Vorgänge. | 5.9.11 |
| **Anker** | festgehaltener Stand einer früheren Integritätsprüfung aus Anzahl bzw. Nummer und Prüfsumme. Mit ihm fällt auch ein gekürztes Ende der Prüfkette auf; die Web-Anwendung schreibt ihn ins Betriebsprotokoll, das Plugin arbeitet ohne Anker. | 8.9 |
| **Anmeldeereignisse** | von Keycloak je Anmeldebereich gespeicherte Anmeldungen, Fehlversuche, Abmeldungen und Passwortänderungen; sie verfallen nach 90 Tagen. | 8.9 |
| **Begründungspflicht** | Regel des Aktionskatalogs, dass eine Aktion nur mit Begründung gespeichert wird. Die Datenbank setzt sie für Aktionen aus Plugin und Web-Anwendung durch (Fehlercode `PB001`); Geometrie- und Systemaktionen sowie Importe sind ausgenommen. | 8.9 |
| **Geschäftsvorfall** | Bündel der Vorgangseinträge eines Arbeitsschritts, auch über mehrere Vorgänge hinweg. Ohne weitere Angabe bündelt die Datenbank eine Transaktion; Assistenten der Web-Anwendung verbinden mehrere Anfragen über eine negative Kennung. | 4.4 |
| **Integritätsprüfung** | Nachrechnen der Prüfkette mit Meldung jedes nachträglich veränderten, entfernten oder eingeschobenen Eintrags. Die Web-Anwendung führt sie als Hintergrundaufgabe aus, das Plugin im Vorgangsjournal. | 8.9 |
| **Journal** | siehe Vorgangsjournal | 4.8 |
| **Löschprotokoll** | nur anfügbares Protokoll gelöschter Verträge (`pacht.vertrag_loeschung`) mit Vertragsdaten, Grund, Zeitpunkt und Bearbeiter. | 8.9 |
| **Pflegemodus** | Sitzungsvariable `pacht.vorgang_pflege = an`, die Ändern und Löschen von Vorgangseinträgen erlaubt, aber nur dem Eigentümer des Schemas und `pacht_bestand`. Sie dient dem Einspielen einer GeoPackage-Sicherung. | 8.9 |
| **Prüfkette** | Verkettung aller Vorgangseinträge: Jeder versiegelte Eintrag trägt eine laufende Nummer und eine SHA-256-Prüfsumme über seine Felder und die Prüfsumme des Vorgängers. | 8.9 |
| **Prüfspur** | Gesamtheit der Nachweise, wer wann was geändert, angesehen oder exportiert hat: Vorgänge mit Prüfkette, Zugriffsprotokoll, Revisions-Log, Löschprotokoll und Anmeldeereignisse. | 8.9 |
| **Prüfsummenkette** | siehe Prüfkette | 3.19 |
| **Quelle** | Herkunft einer Änderung in den Vorgängen, z. B. „QGIS“, „Web“, „Web-Hintergrund“ oder „GeoPackage-Import“. | 4.2 |
| **Revisions-Log** | nur anfügbares Protokoll der Pachtflächen in `pacht.fortfuehrung_historie`: Katasterfortführungen, Geometrieänderungen mit alter Geometrie und Grund, Beenden, Löschen, Vertragswechsel und Zusammenführungen. Jeder Eintrag erscheint zusätzlich im Vorgang. | 2.2 |
| **Revisionslog** | siehe Revisions-Log; so schreibt es die Web-Anwendung | 3.11 |
| **Sicht (Vorgang)** | Auswahl der angezeigten Ebenen eines Vorgangs: fachlich, fachlich und Bearbeitung (mit alten und neuen Werten), komplett oder nur technisch. Die Sichten „komplett“ und „technisch“ enthalten ganze Datenbankzeilen. | 5.9.11 |
| **Verknüpfte Vorgänge** | Vorgänge zugehöriger Objekte, z. B. beim Vertrag die Vorgänge des Pächters und der Flurstücke. | 5.9.11 |
| **Versiegeln** | Anhängen neuer Vorgangseinträge an die Prüfkette (`pacht.fn_vorgang_versiegeln()`). Das Plugin versiegelt beim Verbinden, die Web-Anwendung bei der Integritätsprüfung. | 8.9 |
| **Vorgang** | Akte je Vertrag, Pächter und Flurstück mit allen Aktionen in zeitlicher Folge und einer Nummer (`VG-V-…`, `VG-P-…`, `VG-F-…`). Er wird nie gelöscht und überdauert das Objekt; die Trigger der Datenbank erfassen auch Änderungen aus QGIS, Importen und SQL. | 5.9.11 |
| **Vorgangsakte** | siehe Vorgang | 3.19 |
| **Vorgangsauszug** | Auszug der Einträge eines Vorgangs in einer gewählten Sicht als PDF oder CSV, mit dem Stand der Prüfkette. Beim Vertrag lässt er sich als Dokument ablegen. | 3.19 |
| **Vorgangsjournal** | Liste der Aktionen aller Vorgänge mit Filtern nach Zeitraum, Objekt, Aktion, Akteur, Quelle und Text; der Export umfasst höchstens 5.000 Einträge. | 3.20 |
| **Zugriffsprotokoll** | nur anfügbares Protokoll der Web-Anwendung (`pacht_protokoll.zugriff`), wer Personendaten exportiert, ein Pächter-Paket erstellt oder eine Bankverbindung angesehen hat; auf Wunsch auch alle Lesezugriffe. Die Einträge bleiben in der Vorgabe 365 Tage. | 8.9 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.5 Datenbank und Schema

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Basisschema** | Datenbankschema aus den Init-Skripten des Kerns ohne Demobestand. | 4.9 |
| **Datenbank-Update** | Befehl `python -m pachtkern.schema`, der die Laufzeit-DDL aller Fachdienste einspielt, die Versionsmarken setzt und die Rechte erneuert. Er läuft mit dem Eigentümer des Schemas; ein zweiter Lauf ändert nichts. | 2.3 |
| **Datenbankrolle** | Gruppenrolle in PostgreSQL, die festlegt, was eine Anmeldung in der Datenbank darf. Der Kern legt `pacht_lesen`, `pacht_arbeitsplatz` und `pacht_verwaltung` an, die Web-Anwendung ergänzt `pacht_bestand`, `pacht_protokoll` und `pacht_auswertung`. | 8.3 |
| **Datenbanksicht** | gespeicherte Abfrage der Datenbank (View), z. B. `pacht.v_doppelverpachtung_warnung`. | 2.2 |
| **Eigentümer des Schemas** | Rolle, der Datenbank und Schemas gehören, z. B. `pacht_admin`. Nur sie ändert das Schema, führt Datenbank-Update und Wiederherstellung aus und darf Protokolle abschalten. Nicht gemeint ist der Eigentümer eines Flurstücks (Eigentümer (ALKIS)). | 8.3 |
| **Einstellung** | Eintrag der Schlüssel-Wert-Tabelle `pacht.einstellung` einer Datenbank, z. B. Dokumentablage, Pachtzinsberechnung oder Versionsmarke; er gilt für alle, die mit dieser Datenbank arbeiten. | 2.2 |
| **Fachdienst** | Klasse oder Modul des Kerns für ein Fachgebiet, z. B. Aufgaben, Dokumente oder Vorgänge. Plugin und Web-Anwendung rufen die Fachdienste direkt auf. | 2.4 |
| **Fremdschlüssel** | Verweis einer Tabelle auf eine andere, den die Datenbank prüft. Zwischen den Schemas `public` und `pacht` gibt es bewusst keinen, damit ein Kataster-Update nie blockiert. | 1.1 |
| **Geschützte Einstellung** | Schlüssel in `pacht.einstellung`, dessen Änderung ein Trigger nur bestimmten Rollen erlaubt. Stufe „verwaltung“ (z. B. `dokument.ablage`, `plugin.modus`) dürfen `pacht_verwaltung`, `pacht_bestand` und der Eigentümer des Schemas ändern, Stufe „eigentuemer“ (`schema.*`, `vorgang.altbestand`) nur der Eigentümer des Schemas. | 8.3 |
| **Init-Skript** | nummerierte SQL-Datei in `pachtkern/schema/init/` für den Erstaufbau einer leeren Datenbank. Der Demobestand (Nr. 06) liegt getrennt in `pachtkern/schema/demo/` und gehört nie in eine Produktivdatenbank. | 2.3 |
| **Kern** | Python-Paket `pachtkern` im Repository Pachtverwaltung-Core mit Fachdiensten, Datenbankschema und Schema-Aktualisierung, ohne QGIS und Qt. Plugin und Web-Anwendung binden ihn als Git-Submodul `kern/` ein. | 1.2 |
| **Laufzeit-DDL** | Schemabeschreibung eines Fachdienstes als Konstante `SCHEMA_DDL` im Modul des Kerns; sie steht zusätzlich im Init-Skript. Mit ihr bringt das Datenbank-Update eine bestehende Datenbank auf den Stand, ohne sie neu aufzubauen. | 2.3 |
| **Migration** | nummerierte, nur vorwärts laufende Schemaänderung der Web-Anwendung in `server/migrationen/`, eingespielt mit `python -m pachtserver.migration hochziehen`. Jede eingespielte Migration steht mit Prüfsumme in `pacht_migration.angewendet`. | 4.9 |
| `pacht_arbeitsplatz` | Datenbankrolle für die tägliche Arbeit im Plugin: enthält `pacht_lesen` und darf Fachdaten lesen und schreiben. Schema, Vorgangseinträge, Kataloge der Aktionen und Ersteller sowie geschützte Einstellungen ändert sie nicht. | 8.3 |
| `pacht_auswertung` | Datenbankrolle der Web-Anwendung, die alle Tabellen in `pacht` und `public` liest und nicht schreibt; mit ihr läuft frei geschriebenes SQL eigener Auswertungen. | 8.3 |
| `pacht_bestand` | Datenbankrolle der Web-Anwendung für Bestandsaufgaben: enthält `pacht_verwaltung`, darf Tabellen leeren, Vorgänge im Pflegemodus schreiben und ALKIS-Tabellen ersetzen. Das Schema ändert sie nicht. | 8.3 |
| `pacht_lesen` | Datenbankrolle, die alle Tabellen in `pacht` und `public` liest und nichts ändert. Eine Anmeldung nur mit dieser Rolle arbeitet im Plugin im Zustand „nur lesen“. | 8.3 |
| `pacht_protokoll` | Datenbankrolle der Web-Anwendung, die das Zugriffsprotokoll liest, Einträge anfügt und nach Ablauf der Frist bereinigt. | 8.3 |
| `pacht_verwaltung` | Datenbankrolle für die Verwaltung: enthält `pacht_arbeitsplatz` und ändert zusätzlich geschützte Einstellungen der Stufe „verwaltung“, die Kataloge `vorgang_aktionsart` und `ersteller` sowie SQL-Auswertungen; nur sie löscht Verträge und Pächter endgültig. Der technische Datenbankbenutzer der Web-Anwendung hat diese Rolle. | 8.3 |
| **PostGIS** | Erweiterung von PostgreSQL für Geometrien. Fläche, Verschnitt und Pachtzins rechnet die Datenbank damit selbst; geprüft ist PostgreSQL 16 mit PostGIS 3.4. | 1.6 |
| **Probelauf** | Vorschau, die eine Änderung in einem Savepoint mit denselben Triggern wie beim Speichern ausführt, das Ergebnis liest und zurücknimmt. Nicht gemeint ist die Auftragsart `probelauf`, eine Testaufgabe nur für Entwicklung und Test. | 4.4 |
| **Savepoint** | Zwischenstand innerhalb einer Transaktion, auf den sich zurückrollen lässt, ohne die ganze Transaktion zu verwerfen. | 4.2 |
| **Schema** | Bereich einer Datenbank: `public` für den ALKIS-Bestand und `pacht` für die Fachdaten, beide im Besitz des Kerns; dazu in der Web-Anwendung `pacht_job`, `pacht_protokoll` und `pacht_migration`. | 2.2 |
| **Schema nur erweitern** | Regel, dass die Schemas `pacht` und `public` nur Tabellen, Spalten, Trigger und Datenbanksichten hinzubekommen und nichts umbenannt oder entfernt wird. Die Migration der Web-Anwendung prüft das (`pruefe_erweiternd`). | 1.5 |
| **Sitzungsvariable** | Wert, den die Anwendung für eine Datenbanksitzung oder Transaktion setzt, z. B. `pacht.bearbeiter`, `pacht.aenderungsgrund` oder `pacht.quelle`. Die Trigger lesen ihn für Protokoll und Vorgänge. | 2.5 |
| **Transaktion** | Folge von Datenbankänderungen, die ganz oder gar nicht gespeichert wird. In der Web-Anwendung ist jede Anfrage genau eine Transaktion. | 4.2 |
| **Trigger** | Datenbankfunktion, die bei einer Änderung automatisch läuft, z. B. für Fläche, Pachtzins, Verschnitt, Gliederung und Vorgänge. | 2.2 |
| **Versionsmarke** | Eintrag `schema.<name>` in `pacht.einstellung` je Fachdienst mit den ersten 16 Zeichen der SHA-256-Prüfsumme seiner Laufzeit-DDL. Stimmt sie, ist das Schema dieses Fachdienstes aktuell. | 2.3 |
| **View** | siehe Datenbanksicht | 2.2 |
| **Web-Datenbank** | Datenbank einer Kommune in der Web-Anwendung. Das Plugin erkennt sie an der Tabelle `pacht_migration.angewendet` und ändert ihr Schema nie. | 1.4 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.6 Web-Anwendung

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Anmeldebereich** | Realm im Anmeldedienst mit den Rollen und Konten genau einer Kommune; in der Vorgabe heißt er wie die Kennung des Mandanten. Die API nimmt nur Zugriffstoken aus dem Anmeldebereich der angefragten Kommune an. | 8.2 |
| **Anmeldedienst** | Dienst, über den sich Personen an der Web-Anwendung anmelden (OpenID Connect). Mitgeliefert ist Keycloak; ein anderer Dienst mit Standard-OIDC kann ihn ersetzen. | 8.2 |
| **Ansicht** | siehe Filtervorlage; so heißt sie in der Web-Anwendung. In der Aufgabenliste der Web-Anwendung beschriftet „Ansicht“ außerdem die Listenauswahl. | 3.22.1 |
| **Auftrag** | im Außendienst Kurzwort für Außendienst-Auftrag. Code und API nennen auch die Hintergrundaufgaben so (`pacht_job.auftrag`, `/auftraege`). | 3.13.2 |
| **Auftragsart** | im Code mit `@aufgabe` angemeldete Funktion für eine Hintergrundaufgabe, z. B. `sicherung_erstellen`. Jede Auftragsart verlangt ein Recht. | 4.7 |
| **Auskunft (Rolle)** | Rolle zum Ansehen aller Daten ohne Bankverbindung, z. B. für Bürgerbüro, Bauamt oder Ortsvorsteher. | 8.3 |
| **Außendienst** | Bereich der Web-Anwendung für die Arbeit vor Ort auf dem Tablet: Verträge in der Nähe, Außendienst-Pakete und Erfassen auch ohne Netz. | 3.13 |
| **Außendienst (Rolle)** | Rolle zum Ansehen ohne Bankverbindung, Laden von Außendienst-Paketen, Erfassen von Feststellungen und Erledigen von Aufgaben unterwegs. | 8.3 |
| **Außendienst-Auftrag** | Vorbereitung eines Termins mit Titel, Termin und Umfang (bestimmte Verträge, Verträge in einem Gebiet oder einer Aufgabenliste). Aus ihm wird ein Außendienst-Paket gepackt. | 3.13.2 |
| **Außendienst-Paket** | Daten eines Außendienst-Auftrags für die Arbeit ohne Netz: Verträge mit Pächter ohne Bankverbindung, Pachtflächen, offene Aufgaben, Dokumente und Karte. Es kommt auf genau ein Gerät, liegt dort verschlüsselt und gilt nur bis zum angezeigten Datum. | 3.13.2 |
| **Bereich** | Hauptteil der Oberfläche in der linken Leiste, z. B. Verträge, Außendienst oder Verwaltung. Der Realm des Anmeldedienstes heißt Anmeldebereich. | 3.1 |
| **Client** | Oberfläche der Web-Anwendung im Browser, auf Tablets als installierbare App; sie spricht nur über die API mit dem Server. | 4.10 |
| **Eingang** | Liste der übertragenen Erfassungen aus dem Außendienst im Büro. Die Sachbearbeitung übernimmt oder verwirft sie; ungeprüft ändert sich am Bestand nichts. | 3.13.1 |
| **Einrichtung** | Dienst `einrichtung`, der einmal je Start Steuerdatenbank, technische Benutzer und Mandanten anlegt und die Migrationen einspielt. | 4.1 |
| **Entwurf (Formular)** | nebenbei gespeicherter Stand eines Formulars je Person. Nach versehentlichem Schließen bietet die Anwendung ihn zum Wiederherstellen an. | 3.4 |
| **Erfassung** | auf dem Gerät erfasste Feststellung, Notiz, Flächenvorschlag oder erledigte Aufgabe. Sie wird an den Server übertragen und im Eingang übernommen oder verworfen. | 3.13.2 |
| **Fachadministration** | Rolle der Leitung bzw. Schlüsselperson der Fachabteilung: alles wie die Sachbearbeitung ohne Außendienst-Pakete, dazu endgültig löschen, Stammdaten, Vorlagen, Filtervorlagen, eigene Auswertungen, Importe, Vorgangsjournal und Integritätsprüfung. | 8.3 |
| **Fangen** | Einrasten gezeichneter Punkte an Ecken und Kanten von Flurstücken, Pachtflächen und Teilflächen. Das Plugin nennt es Einrasten. | 3.8 |
| **Feststellung** | Erfassung im Außendienst mit Kategorie, Beschreibung, Bezug, Ort und Fotos. | 3.13.2 |
| **Flächenvorschlag** | im Außendienst gezeichnete Fläche, z. B. die tatsächlich bewirtschaftete Grenze. Erst die Bearbeitung im Büro ändert das Los. | 3.13.1 |
| **Geräteverwaltung** | zentrale Verwaltung der Tablets einer Kommune (MDM), die Verschlüsselung und Gerätesperre erzwingt. Mit ihr brauchen Außendienst-Pakete keine PIN. | 8.4 |
| **Globale Suche** | Suchfeld im Kopf (`Strg+K`), das Verträge, Pächter, Flurstücke und den Volltext der Dokumente in einem Zug durchsucht. | 3.2 |
| **Hintergrund** | deckender Kartendienst unter den Flurstücken, z. B. Grundkarte oder Luftbild. | 4.5 |
| **Hintergrundaufgabe** | lange Arbeit wie Prüflauf, GeoPackage-Sicherung oder Bericht, die der Worker als Lauf einer Auftragsart ausführt, während die Oberfläche bedienbar bleibt. Jede Person sieht nur ihre eigenen Hintergrundaufgaben mit Fortschritt und Ergebnis. | 4.7 |
| **Hintergrundauftrag** | siehe Hintergrundaufgabe | 4.7 |
| **Installierbare App** | Web-Anwendung, die aus dem Browser auf den Startbildschirm gelegt wird und über den Service Worker auch ohne Netz startet. Eine App aus einem App-Store gibt es nicht. | 4.10 |
| **Kachelgitter** | festes Raster der Kartenkacheln in EPSG:25832, gleich dem Gitter von basemap.de und um zwei feinere Stufen verlängert: 16 Stufen, 256 Pixel je Kachel. So liegen eigene Kacheln und Hintergrundkarte genau übereinander. | 4.5 |
| **Kartendienst** | fremder Dienst für Hintergründe und Überlagerungen (WMS, WMTS oder ArcGIS-REST). Die Liste einer Kommune entsteht aus Standarddiensten, eingeschalteten freien Diensten, eigenen Diensten der Fachadministration und Diensten des Betriebs. | 4.5 |
| **Konfliktschutz** | Schutz vor gleichzeitigem Bearbeiten ohne Sperre: Der Server vergleicht die Zeilenversion und je Feld den Stand beim Laden. Nur widersprüchliche Änderungen ergeben einen Konflikt, über den die Person je Feld entscheidet. | 4.4 |
| **Kontexthilfe** | nicht modales Seitenpanel mit dem Abschnitt des Handbuchs zur aktuellen Seite, geöffnet mit `F1` oder `?`. | 4.10 |
| **Live-Aktualisierung** | Anzeige fremder Änderungen ohne Neuladen. Die Datenbank meldet neue Vorgangseinträge beim Commit, die API gibt sie als Server-Sent Events an alle offenen Oberflächen weiter. | 4.6 |
| **Mandant** | Kommune in der Web-Anwendung mit eigener Datenbank und einer Kennung aus Kleinbuchstaben, Ziffern und Bindestrichen (2 bis 41 Zeichen), z. B. `musterstadt`. Die Steuerdatenbank verzeichnet alle Mandanten. | 4.9 |
| **Mandantenadministration** | Rolle der IT-Koordination einer Kommune: ansehen mit Bankverbindung, Exporte mit Personendaten, Vorgangsjournal, ALKIS-Import, GeoPackage-Sicherung einspielen und Bestand ersetzen. Konten und Rollen verwaltet sie im Anmeldedienst. | 8.3 |
| **Ohne Maus zeichnen** | Zeichnen in der Karte nur mit der Tastatur: Punkte im roten Fadenkreuz der Kartenmitte setzen oder als Koordinaten eingeben. | 3.8 |
| **Persönliche Einstellung** | auf dem Server je Person gespeicherte Einstellung, z. B. gewählte Spalten, Filtervorlage oder Formular-Entwurf; sie gilt auf allen Geräten. | 4.10 |
| **PIN** | persönliche Identifikationsnummer: Ziffernfolge, mit der ein Außendienst-Paket ohne Geräteverwaltung geschützt wird; die Mindestlänge legt die Kommune fest (6 bis 20, Vorgabe 12). Nach 5 falschen PINs löscht die App das Paket. | 8.4 |
| **Prüfung und Revision** | Rolle für Rechnungsprüfung und Datenschutz: ansehen mit Bankverbindung, Vorgangsjournal, Integritätsprüfung, Vorgangsauszüge und Zugriffsprotokoll; sie ändert nichts. | 8.3 |
| **Realm** | siehe Anmeldebereich | 8.3 |
| **Recht** | einzelne Berechtigung der Web-Anwendung, z. B. `lesen`, `bearbeiten` oder `bestand_verwalten`. Die Rechte einer Person ergeben sich aus ihren Rollen und addieren sich. | 8.3 |
| **Reiter** | Registerkarte in einem Detail der Web-Anwendung, z. B. Übersicht oder Pachtflächen; das Plugin nennt sie Tab. Die technischen Kapitel sagen auch beim Plugin „Reiter“. | 3.3 |
| **Rolle** | im Anmeldebereich vergebene fachliche Rolle einer Person: Auskunft, Sachbearbeitung, Außendienst, Fachadministration, Mandantenadministration oder Prüfung und Revision. Die API prüft bei jeder Anfrage das Recht der Rolle. | 8.3 |
| **Sachbearbeitung** | Rolle der Liegenschafts- bzw. Pachtverwaltung: ansehen mit Bankverbindung, anlegen und ändern, drucken, Exporte mit Personendaten und Außendienst. | 8.3 |
| **Server-Zwischenablage** | Tabelle `pacht_job.datei` für hochgeladene Dateien und Ergebnisse von Hintergrundaufgaben; nur die anlegende Person liest sie, nach 7 Tagen werden sie gelöscht. | 4.7 |
| **Service Worker** | Skript im Browser, das die App-Hülle vorhält, damit die installierte App auch ohne Netz startet. Anfragen an die API fasst er nicht an. | 4.10 |
| **Steuerdatenbank** | Datenbank `pacht_steuerung` mit genau einer Tabelle `mandant`: Verbindung, Anmeldebereich und Einstellungen des Betriebs je Kommune, aber keine Passwörter. | 4.9 |
| **Überlagerung** | durchsichtiger Kartendienst zwischen Hintergrund und Flurstücken, z. B. Schutzgebiete oder Bebauungspläne, mit wählbarer Deckkraft. | 4.5 |
| **Umgebung** | Betriebsart des Servers nach `PACHT_UMGEBUNG`: `betrieb` (Vorgabe), `entwicklung` oder `test`. Schnittstellenbeschreibung und Auftragsart `probelauf` gibt es nur in den beiden letzten. | 8.6 |
| **Vektorkachel** | Kartenkachel mit Geometrien statt eines Bildes, die PostGIS für Flurstücke und Pachtflächen erzeugt. | 4.5 |
| **Verbindungspool** | je Mandant und API-Prozess bereitgehaltene Datenbankverbindungen, höchstens 10. Sind alle belegt, wartet eine Anfrage bis zu 10 Sekunden und endet dann mit 503. | 4.2 |
| **Verträge in der Nähe** | Liste aktiver Verträge mit Pachtflächen im gewählten Umkreis um den Standort oder die Kartenmitte, nach Entfernung sortiert. | 3.13 |
| **Wegwerf-Mandant** | frische Datenbank mit allen Migrationen und dem Demobestand, die ein Test anlegt und danach vollständig löscht. Schreibende Tests laufen nur darauf. | 4.11 |
| **Widerruf** | Sperre eines Außendienst-Pakets, z. B. bei Verlust des Tablets; das Gerät löscht es beim nächsten Kontakt mit dem Server. „Auftrag erledigt“ widerruft alle Pakete eines Außendienst-Auftrags. | 3.13.2 |
| **„Wird gerade bearbeitet“** | Hinweis, wer denselben Datensatz gerade bearbeitet. Er ist keine Sperre. | 4.4 |
| **Worker** | Dienst der Web-Anwendung, der Hintergrundaufgaben ausführt und je Mandant wiederkehrende Arbeiten erledigt, z. B. den monatlichen Stichtag und den Eingangsordner. | 4.7 |
| **Zeilenversion** | Systemspalte `xmin` einer Zeile in PostgreSQL, an der die Web-Anwendung gleichzeitige Änderungen erkennt. Sie ändert sich bei jeder Änderung der Zeile, egal aus welchem Programm. | 4.4 |
| **Zugriffstoken** | signierter Nachweis der Anmeldung aus dem Anmeldedienst, den der Browser bei jeder Anfrage mitsendet. Die API prüft ihn gegen den Anmeldebereich der angefragten Kommune. | 8.2 |
| **Zwischenablage** | Zwischenablage des Betriebssystems zum Kopieren und Einfügen, z. B. für den Bericht von „Gliederung prüfen“. Die Dateien der Hintergrundaufgaben liegen in der Server-Zwischenablage. | 3.10 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.7 QGIS-Plugin

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **AppContext** | gemeinsamer Zustand des Plugins mit Datenbank, Repository, Fachdiensten, ausgewähltem Vertrag und Signalen. Panels sprechen nur über ihn miteinander. | 6.3 |
| **Betriebsart** | beim Verbinden ermittelter Zustand des Plugins: normal, Parallelbetrieb oder nur lesen. | 6.2 |
| **Controller** | Klasse `PachtUiController`, die Dienste, Funktionen, Werkzeugleiste, Menü und Docks aufbaut und die Dialoge öffnet. | 6.2 |
| **Datenmodus** | Arbeitsmodus mit vergrößertem Navigator und Vertragsdetails und allen Spalten der Listen (`Strg+Umschalt+D`). | 5.3.6 |
| **Dock** | verschiebbares Seitenfenster von QGIS. Das Plugin hat zwei: den Navigator und die Vertragsdetails. | 6.3 |
| **Einrasten** | siehe Fangen | 5.5 |
| **Filtervorlage** | gespeicherter Kartenfilter aus Regeln über ALKIS-Merkmale, Pachtdaten und Lage (`pacht.alkis_filter_preset`). Die Web-Anwendung nutzt dieselben Vorlagen als Ansichten; Vorlagen aus frei bearbeitetem SQL wendet sie nicht an. | 5.3.4 |
| **Fortführungs-Assistent** | Dialog des Plugins zum Übernehmen offener Fortführungen mit Anzeige des untergegangenen Flurstücks, der Nachfolger und des Revisions-Logs. | 5.7 |
| **Funktion (Plugin)** | Funktion des Plugins als `QAction`, die Werkzeugleiste, Menü, Panel-Leisten und Kontextmenüs gemeinsam nutzen. Jede Funktion gibt es genau einmal. | 6.3 |
| **GIS-Layer laden** | Funktion, die die fünf Layer der Pachtverwaltung in der Gruppe „Kommunale Pachtverwaltung (EPSG:25832)“ anlegt und das Einrasten einschaltet. | 5.2 |
| **Kartenmodus** | Arbeitsmodus mit den wichtigsten Spalten und möglichst großer Karte. | 5.3.6 |
| **Mitgelieferte Komponenten** | pypdfium2 und unter Windows Tesseract im Plugin-Paket (`vendor/`) zum Lesen von PDF und zur Texterkennung. Fehlen sie, nimmt der Kern andere verfügbare Werkzeuge; ohne Tesseract werden die Angaben eines Scans von Hand eingetragen. | 6.9 |
| **Navigator** | Seitenfenster rechts zum Suchen und Auswählen mit den Reitern Verträge, Pächter, Flurstücke und Aufgaben. Er bestimmt, welcher Vertrag ausgewählt ist. | 5.3.4 |
| **Nur lesen** | Zustand, in dem das Plugin alle Daten zeigt, aber nichts ändert: bei unpassendem Schema-Stand einer Web-Datenbank, bei `plugin.modus = nur_lesen` oder bei einer Anmeldung nur mit `pacht_lesen`. Eine Sicherheitsgrenze ist nur die Datenbankrolle `pacht_lesen`. | 1.4 |
| **Panel** | Reiter eines Docks als Unterklasse von `BasePanel`. Panels kennen einander nicht und reagieren auf Signale des AppContext. | 6.3 |
| **Parallelbetrieb** | Zustand des Plugins an einer Web-Datenbank, deren Schema-Stand zur Plugin-Version passt: normale Arbeit, aber keine Schemaänderung durch das Plugin. Die Statuszeile zeigt „Parallelbetrieb“. | 1.4 |
| **Plugin-Paket** | ZIP-Datei `kommunal_pacht-<version>.zip` mit Plugin, Kopie des Kerns, Handbuch und mitgelieferten Komponenten; installiert über „Aus ZIP installieren“. | 6.9 |
| **QGIS-Profil** | Einstellungen von QGIS am Arbeitsplatz (QSettings). Das Plugin speichert dort unter `kommunal_pacht/` die Datenbankverbindung mit Passwort im Klartext und den Zustand der Oberfläche. | 6.5 |
| **Snapping** | siehe Fangen | 5.2 |
| **Statuszeile** | Zeile oben im Navigator mit Datenbankverbindung, Zahl offener Fortführungen und fälliger Aufgaben sowie gegebenenfalls „Parallelbetrieb“ oder „nur lesen“. | 5.3.4 |
| **Steuermarke** | HTML-Kommentar `<!-- hilfe: kennung -->` vor einer Überschrift des Handbuchs. Über ihn öffnen Reiter und Dialoge den passenden Abschnitt der Hilfe. | 6.7 |
| **Tab** | siehe Reiter | 5.3.2 |
| **Vertrag in Karte klicken** | Kartenwerkzeug, das per Klick auf ein Flurstück oder eine Pachtfläche den zugehörigen Vertrag öffnet (`Strg+Umschalt+P`). | 5.3.3 |
| **Vertragsdetails** | Dock unter der Karte mit allem zum ausgewählten Vertrag: Reiter Übersicht, Pachtflächen, Dokumente, Vorgang und Aufgaben. | 5.3.5 |
| **Warn-Layer** | Layer „WARNUNG: Doppelverpachtung / Überlappung“ und „WARNUNG: ALKIS-Fortführung (Altbestand untergegangen)“, die Konflikte aus Datenbanksichten zeigen. | 5.3.1 |
| **Zeichenansicht** | Darstellung beim Zeichnen ohne Füllungen und Auswahlfarbe, damit ein Luftbild des Projekts sichtbar bleibt. | 6.4 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.8 Betrieb und Sicherheit

| Begriff | Bedeutung | Kapitel |
| --- | --- | --- |
| **Abnahme** | technische und fachliche Prüfung einer Ausbaustufe der Web-Anwendung mit datiertem Ergebnis. Sie beschreibt den Stand an ihrem Datum und wird nicht fortgeschrieben. | 9.4 |
| **Anfrage-Kennung** | Kennung einer Anfrage (`X-Request-ID`) in Betriebsprotokoll und Fehlermeldungen. | 7.8 |
| **Ausbaustufe** | eine der fünf Stufen, in denen die Web-Anwendung entstand: Auskunft, Sachdaten, Geometrie und Druck, Massenverarbeitung und Verwaltung, Außendienst. | 9.4 |
| **Betriebskennzahlen** | Betriebswerte der API unter `/metrics` im Format von Prometheus, z. B. Anfragen, Dauer, Hintergrundaufgaben, Pool und Fehlanmeldungen. | 7.8 |
| **Betriebsmodell** | Form des Betriebs: Plugin-Arbeitsplatz mit Produktivdatenbank, Plugin in Entwicklung und Test, Web-Anwendung mit Docker Compose oder mit Kubernetes, Demo-Umgebung. | 7.1 |
| **Betriebsprotokoll** | Protokoll von API und Worker als JSON-Zeilen auf der Standardausgabe, ohne personenbezogene Daten. | 7.8 |
| **Branch** | Entwicklungszweig eines Repositories: `dev` für die Entwicklung, `test` für den Fachbereichstest, `main` für den abgenommenen Stand, der in den Betrieb geht. | 1.6 |
| **CSV-Formelschutz** | Regel, dass CSV-Exporte Textzellen, die mit `=`, `+`, `-`, `@`, Tabulator oder Wagenrücklauf beginnen, ein `'` voranstellen. So führen Tabellenprogramme keine Formeln aus. | 8.7 |
| **Dateiprüfung** | Prüfung jeder hochgeladenen Datei vor der Ablage: Art aus dem Inhalt, Programme und HTML immer abgelehnt, passende Endung und passender Zweck, optional Virenscanner. | 8.7 |
| **Datenbankanmeldung** | siehe Persönliche Anmeldung | 7.2 |
| **Datenbanksicherung** | Sicherung der Datenbanken durch den Betrieb, in der Web-Anwendung mit `sichern.sh`, beim Plugin mit `pg_dump`. Die GeoPackage-Sicherung ersetzt sie nicht. | 7.9 |
| **Demo-Umgebung** | Web-Anwendung auf einem Entwicklungsrechner mit Demobestand, Demokonten, Keycloak im Entwicklungsmodus und ohne TLS. Sie ist nicht für den Betrieb gedacht. | 7.3 |
| **Demobestand „Musterstadt“** | erfundener Beispielbestand für Tests, Schulung, Demo und Screenshots; die Repositories enthalten keine anderen Daten. Er gehört nie in eine Produktivdatenbank. | 1.2 |
| **Docker Compose** | Werkzeug, das die Dienste der Web-Anwendung auf einem Server als Container startet; die Vorlage für den Betrieb liegt in `deploy/betrieb/`. | 7.3 |
| **Eigentümerkonto** | Datenbankkonto mit Eigentümerrechten, z. B. `pacht_admin`. Es dient nur Installation, Datenbank-Update, Import und Wiederherstellung und wird nie am Arbeitsplatz eingetragen. | 7.2 |
| `_FILE`-Variable | Umgebungsvariable `X_FILE` mit dem Pfad einer Datei, deren Inhalt der Wert von `X` ist. So stehen Passwörter nicht in der Prozessumgebung. | 7.5 |
| **Funktionstrennung** | Grundsatz, dass Rollenvergabe, Bearbeitung, Prüfung und Betrieb getrennt bleiben, auch in kleinen Kommunen. | 8.3 |
| **Geheimnis** | Passwort, Schlüssel oder Token des Betriebs. Es liegt in `deploy/betrieb/geheim/` oder in einem Tresor und kommt nur über Dateien in die Dienste. | 8.8 |
| **Härtung** | Einstellungen, die Betriebssystem, Container, Datenbank, Anmeldedienst und Kubernetes gegen Angriffe absichern, z. B. nur lesbares Dateisystem und entzogene Capabilities. | 8.6 |
| **Helm-Chart** | Paket zur Installation der Web-Anwendung in Kubernetes; seine Wertedatei legt unter anderem Kommunen, Images und Netze fest. | 7.3 |
| **Keycloak** | mitgelieferter Anmeldedienst mit einem Anmeldebereich je Kommune. | 8.2 |
| **Kubernetes** | Plattform für Container im Rechenzentrum; die Web-Anwendung wird dort mit dem Helm-Chart installiert. | 7.3 |
| **Lieferkette** | Herkunft und Prüfung aller fremden Bestandteile: Images per Digest, Lock-Dateien mit Prüfsummen, Schwachstellenprüfung und SBOM. | 8.11 |
| `mandanten_schluessel` | Geheimnis, aus dem die Passwörter der Datenbankbenutzer je Kommune mit HMAC-SHA256 abgeleitet werden. Ohne ihn erreichen API und Worker nach einer Wiederherstellung die Datenbanken der Kommunen nicht mehr. | 8.8 |
| **Mandantentrennung** | Trennung der Kommunen durch eigene Datenbank, eigenen Datenbankbenutzer `pacht_app_<kennung>` und eigenen Anmeldebereich. | 8.3 |
| **nginx** | Webserver der Web-Anwendung (Dienst `web`) und einziger Zugang von außen; er liefert den Client aus und leitet `/api/` an die API und `/auth/` an Keycloak weiter. | 1.3 |
| `pacht_admin` | Eigentümerkonto der Datenbanken der Web-Anwendung für Einrichtung, Migrationen und Datenbanksicherung, nie in API oder Worker. | 8.3 |
| `pacht_app` | technischer Benutzer von API und Worker in der Steuerdatenbank. Für Kommunen ohne eigenen Benutzer ist er der gemeinsame Benutzer. | 8.3 |
| `pacht_app_<kennung>` | technischer Datenbankbenutzer von API und Worker für genau eine Kommune mit den Rollen `pacht_arbeitsplatz`, `pacht_verwaltung` und `pacht_protokoll`; sein Passwort ist aus dem `mandanten_schluessel` abgeleitet. | 8.3 |
| `pacht_auswertung_login` | technischer Benutzer mit der Rolle `pacht_auswertung`, über den die API frei geschriebenes SQL eigener Auswertungen schreibgeschützt ausführt. | 8.3 |
| `pacht_bestand_login` | technischer Benutzer mit der Rolle `pacht_bestand` für Bestandsaufgaben des Workers: GeoPackage-Sicherung einspielen, ALKIS-Import, ersetzende Importe. Die API kennt diesen Zugang nicht. | 8.3 |
| **Paralleltest** | Test, in dem Plugin und Web-Anwendung dieselben Abläufe ausführen und dasselbe Ergebnis liefern müssen; Teil der technischen Abnahmen. | 9.4 |
| **Persönliche Anmeldung** | eigene Anmeldung einer Person an der Datenbank des Plugins in genau einer der Rollen `pacht_lesen`, `pacht_arbeitsplatz` oder `pacht_verwaltung`. Sie macht `db_benutzer` im Vorgang aussagekräftig. | 8.3 |
| **Pilotkommune** | Kommune, deren Bestand als Kopie für fachliche Abnahmen und Messungen diente; ihre Daten liegen in keinem Repository. | 9.4 |
| **Plugin-Arbeitsplatz** | Rechner mit QGIS Desktop und installiertem Plugin. | 7.1 |
| **Produktivdatenbank** | Datenbank des Plugins für echte Daten, aufgebaut aus den Init-Skripten ohne Demobestand. | 7.2 |
| **Prüfliste (Nachweis)** | Tabelle der Anforderungen nach BSI IT-Grundschutz bzw. OWASP ASVS mit Umsetzung und Nachweis, geprüft bei jeder Veröffentlichung. | 9.1 |
| **Release** | Tag `vX.Y.Z` auf dem Branch `main` eines Repositories. | 1.6 |
| **Schwärzung** | Ausblenden von IBAN, Kassenzeichen und SEPA-Mandat für Personen ohne das Recht `bankverbindung_sehen`, auch in Vorgängen, Vorgangsjournal und Vorgangsauszug. | 8.10 |
| **Selbsttest (Barrierefreiheit)** | Prüfung der Web-Anwendung gegen BITV 2.0 bzw. WCAG 2.1, Stufe AA, zu jeder Abnahme. Er ersetzt keine Prüfung durch eine Prüfstelle. | 9.5 |
| **Sicherheits-Header** | HTTP-Kopfzeilen, die nginx jeder Antwort mitgibt, z. B. CSP, HSTS und `X-Frame-Options`. | 8.5 |
| **Technisches Konto** | Konto, das keine Person ist, z. B. `pacht_admin`, `pacht_app` oder `pacht_app_<kennung>`. Seine Passwörter liegen in `geheim/` bzw. im Tresor. | 8.3 |
| **Übernahme aus dem Plugin** | einmaliges Kopieren der Datenbank des Plugins in eine neue Datenbank einer Kommune der Web-Anwendung. Die Quelle wird nur gelesen; ab dem Übernahmestichtag wird nur noch im Web gearbeitet. | 7.4 |
| **Übernahmestichtag** | Tag, ab dem eine Kommune nach der Übernahme aus dem Plugin nur noch im Web arbeitet. Nicht gemeint ist der Stichtag der Statistik. | 7.4 |
| **Virenscanner** | optionaler ClamAV-Dienst, an den die Web-Anwendung hochgeladene Dateien schickt. Ein Fund lehnt die Datei ab und steht im Zugriffsprotokoll. | 8.7 |
| **Web-Demo** | siehe Demo-Umgebung | 7.1 |
| **Wiederherstellungsübung** | regelmäßiges Einspielen einer Datenbanksicherung zur Probe, in der Web-Anwendung mit `wiederherstellung-ueben.sh` vierteljährlich und nach jedem Update. | 7.12 |
| **Zwei-Faktor-Anmeldung** | Anmeldung mit Passwort und zusätzlichem Code aus einer Authenticator-App (TOTP); Pflicht für neue Konten im Anmeldebereich. | 8.2 |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 10.9 Abkürzungen

| Abkürzung | Bedeutung |
| --- | --- |
| ACME | Automatic Certificate Management Environment: Verfahren zum automatischen Bezug von TLS-Zertifikaten, z. B. bei Let's Encrypt |
| AdV | Arbeitsgemeinschaft der Vermessungsverwaltungen der Länder der Bundesrepublik Deutschland |
| AES | Advanced Encryption Standard: symmetrisches Verschlüsselungsverfahren |
| ALKIS | Amtliches Liegenschaftskatasterinformationssystem: amtliche Beschreibung der Flurstücke, Gebäude, Eigentümer und Nutzungen |
| API | Application Programming Interface: Programmierschnittstelle; hier auch der Dienst `api` der Web-Anwendung |
| ASVS | Application Security Verification Standard der OWASP |
| BfN | Bundesamt für Naturschutz |
| BGG | Behindertengleichstellungsgesetz |
| BITV | Barrierefreie-Informationstechnik-Verordnung |
| BKG | Bundesamt für Kartographie und Geodäsie |
| BOM | Byte Order Mark: Kennung am Anfang einer UTF-8-Datei |
| BSI | Bundesamt für Sicherheit in der Informationstechnik |
| CA | Certificate Authority: Zertifizierungsstelle |
| CI | Continuous Integration: automatische Prüfung jeder Änderung im Repository |
| CNI | Container Network Interface: Netzwerk-Plugin von Kubernetes |
| CORS | Cross-Origin Resource Sharing: Freigabe von Abrufen aus fremden Webseiten |
| CSP | Content Security Policy: Regeln, welche Inhalte ein Browser laden und ausführen darf |
| CSRF | Cross-Site Request Forgery: untergeschobene Anfrage im Namen einer angemeldeten Person |
| CSV | Comma-Separated Values: Textformat für Tabellen; hier mit Semikolon getrennt |
| CTR | Counter Mode: Betriebsart einer Blockverschlüsselung |
| DBMS | Datenbankmanagementsystem |
| DDL | Data Definition Language: SQL-Anweisungen, die Tabellen, Trigger und Funktionen anlegen oder ändern |
| DIN | Deutsches Institut für Normung, z. B. DIN A4 |
| DMS | Dokumentenmanagementsystem |
| DSGVO | Datenschutz-Grundverordnung |
| EPSG | Kennung im Verzeichnis der Koordinatenreferenzsysteme der European Petroleum Survey Group |
| ETRS89 | Europäisches Terrestrisches Referenzsystem 1989 |
| EXIF | Exchangeable Image File Format: in Fotos eingebettete Angaben wie GPS-Position und Gerät |
| GCM | Galois/Counter Mode: Betriebsart einer Blockverschlüsselung mit Echtheitsprüfung |
| GDAL | Geospatial Data Abstraction Library: Bibliothek zum Lesen und Schreiben von Geodaten |
| GIN | Generalized Inverted Index: Indexart von PostgreSQL, hier für die Volltextsuche |
| GIS | Geoinformationssystem |
| GiST | Generalized Search Tree: Indexart von PostgreSQL, hier für Geometrien |
| GML | Geography Markup Language: XML-Format für Geometrien |
| GPS | Global Positioning System: satellitengestützte Ortung |
| HKR | Haushalts-, Kassen- und Rechnungswesen; das HKR-Kassenzeichen dient der Schnittstelle zur Stadtkasse bzw. Kämmerei |
| HMAC | Keyed-Hash Message Authentication Code: Prüfwert mit geheimem Schlüssel |
| HSTS | HTTP Strict Transport Security: Anweisung an den Browser, nur HTTPS zu verwenden |
| IBAN | International Bank Account Number |
| IDOR | Insecure Direct Object Reference: Zugriff auf fremde Daten über eine geratene Kennung |
| InVeKoS | Integriertes Verwaltungs- und Kontrollsystem der Agrarförderung |
| IV | Initialisierungsvektor einer Verschlüsselung |
| JSON | JavaScript Object Notation: Textformat für strukturierte Daten; GeoJSON ist die Form für Geodaten |
| JWKS | JSON Web Key Set: veröffentlichte Schlüssel, mit denen die API Zugriffstoken prüft |
| JWT | JSON Web Token: Format der Zugriffstoken |
| LDAP | Lightweight Directory Access Protocol: Zugriff auf Verzeichnisdienste wie Active Directory |
| LW | landwirtschaftlich, z. B. LW-Betriebsnummer |
| MD5 | Message-Digest Algorithm 5: Prüfsummenverfahren, hier nur zum Wiedererkennen von Dateien |
| MDM | Mobile Device Management: Geräteverwaltung |
| MVT | Mapbox Vector Tile: Format der Vektorkacheln |
| NAS | Normbasierte Austauschschnittstelle: XML-Format, in dem das Katasteramt ALKIS-Daten liefert |
| NTP | Network Time Protocol: Zeitsynchronisation |
| OCR | Optical Character Recognition: Texterkennung |
| ODS | OpenDocument Spreadsheet: Tabellenformat, z. B. von LibreOffice |
| ODT | OpenDocument Text: Textformat, z. B. von LibreOffice |
| OGC | Open Geospatial Consortium: Normungsgremium für Geodaten |
| OIDC | OpenID Connect: Standard für die Anmeldung über einen Anmeldedienst |
| OWASP | Open Worldwide Application Security Project |
| PBKDF2 | Password-Based Key Derivation Function 2: Ableitung eines Schlüssels aus einem Passwort oder einer PIN |
| PDF | Portable Document Format |
| PKCE | Proof Key for Code Exchange: Schutz des Anmeldeablaufs im Browser |
| PKI | Public-Key-Infrastruktur: Ausgabe und Verwaltung von Zertifikaten |
| PostNAS | Werkzeuge zum Laden von NAS-Daten in PostgreSQL/PostGIS, u. a. alkisimport von NorBIT; das Schema `public` folgt ihrem Tabellenaufbau |
| RPO | Recovery Point Objective: höchstens hinnehmbarer Datenverlust bei einer Wiederherstellung |
| RTO | Recovery Time Objective: höchstens hinnehmbare Dauer bis zur Wiederherstellung |
| SBOM | Software Bill of Materials: Stückliste der Bestandteile eines Images |
| SCRAM | Salted Challenge Response Authentication Mechanism: Verfahren für Datenbank-Passwörter |
| SEPA | Single Euro Payments Area; das SEPA-Mandat erlaubt den Einzug der Pacht |
| SHA-256 | Secure Hash Algorithm mit 256 Bit: Prüfsummenverfahren |
| SMB | Server Message Block: Protokoll für Netzwerkfreigaben |
| SMTP | Simple Mail Transfer Protocol: Versand von E-Mails |
| SQL | Structured Query Language: Abfragesprache der Datenbank |
| SSE | Server-Sent Events: Ereignisstrom vom Server zum Browser |
| SSH | Secure Shell: verschlüsselter Fernzugang zum Server |
| SSL | Secure Sockets Layer: Vorgänger von TLS; Einstellung beim Mailversand |
| SSRF | Server-Side Request Forgery: Missbrauch des Servers für Abrufe interner Systeme |
| STARTTLS | Umschalten einer Mailverbindung auf TLS |
| SVG | Scalable Vector Graphics: Vektorgrafikformat |
| TF | Teilfläche, z. B. „TF 1“ in einer Flurstücksgliederung |
| TLS | Transport Layer Security: Verschlüsselung von Verbindungen |
| TOTP | Time-based One-Time Password: zeitbasierter Einmalcode der Zwei-Faktor-Anmeldung |
| UID | User Identifier: Benutzerkennung im Betriebssystem |
| UNC | Universal Naming Convention: Windows-Pfad auf eine Netzwerkfreigabe, z. B. `\\server\freigabe` |
| UTM | Universal Transverse Mercator: Kartenprojektion; Zone 32N in EPSG:25832 |
| UUID | Universally Unique Identifier: weltweit eindeutige Kennung |
| VG | Vorgang; Anfang der Vorgangsnummer, z. B. `VG-V-…` |
| WCAG | Web Content Accessibility Guidelines: Richtlinien für barrierefreie Webinhalte |
| WFS | Web Feature Service: Kartendienst, der Geometrien und Sachdaten liefert |
| WKT | Well-Known Text: Textform von Geometrien |
| WMS | Web Map Service: Kartendienst, der Kartenbilder liefert |
| WMTS | Web Map Tile Service: Kartendienst, der Kartenkacheln liefert |
| XLSX | Tabellenformat von Microsoft Excel (Office Open XML) |
| XSS | Cross-Site Scripting: Einschleusen von Skripten in eine Webseite |
| XXE | XML External Entity: Angriff über Verweise in XML-Dateien |
