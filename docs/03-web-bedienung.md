# 3 Web-Anwendung: Bedienung

Dieses Kapitel ist das Handbuch für die Arbeit mit der Web-Anwendung im Browser und auf dem Tablet. In der Anwendung steht es im Bereich **Hilfe**; die Taste F1 öffnet den Abschnitt zur aktuellen Seite.

Installation, Einrichtung einer Kommune und Betrieb beschreibt Kapitel 7.

## 3.1 Erste Schritte {#start}

Die Pachtverwaltung läuft im Browser, ohne Installation. Sie melden sich mit dem Konto Ihrer Verwaltung an. Welche Bereiche und Angaben Sie sehen, richtet sich nach Ihrer Rolle (siehe [Rollen und Rechte](#rechte)).

Der Bildschirm ist immer gleich aufgebaut:

- **Links** die Bereiche: Start, Verträge, Pächter, Flurstücke & Karte, Außendienst, Aufgaben, Auswertungen, Verwaltung, Hilfe. Was Ihre Rolle nicht darf, bietet die Anwendung nicht an. Mit **Seitenleiste einklappen** bleiben nur die Symbole stehen; jeder Bereich lässt sich auch in einem neuen Browser-Tab öffnen.
- **Oben** die Suche über alles (`Strg+K`), Ihr Name und *Abmelden*. Arbeiten Sie für mehrere Kommunen, wählen Sie oben die Kommune.
- **Rechts** der Inhalt des Bereichs. Listen und Details stehen nebeneinander. Ein Klick in der Liste öffnet das Detail, das Kreuz oben rechts schließt es.

Jede Ansicht hat eine eigene Adresse, z. B. `…/musterstadt/vertraege/PV-2024-001/pachtflaechen`. Sie können sie als Lesezeichen speichern oder per E-Mail weitergeben. *Zurück* im Browser funktioniert wie gewohnt.

Die **Startseite** zeigt Ihren **Arbeitskorb** – die nächsten fälligen Aufgaben, Ihre eigenen zuerst – und darunter die Hintergrundaufgaben. Je nach Rolle kommen Kästen dazu, z. B. neue Erfassungen aus dem Außendienst oder die Integrität der Vorgänge.

**Hintergrundaufgaben:** Lange Arbeiten wie Prüfläufe, Sicherungen oder Berichte laufen im Hintergrund, während Sie weiterarbeiten. Jede Aufgabe erscheint als Meldung mit Zustand (*Läuft*, *Fertig*, *Fehlgeschlagen*), Zeitpunkt und einem Satz zum Ergebnis. Was dabei entstanden ist, rufen Sie direkt aus der Meldung auf – z. B. **Herunterladen** bei Sicherung, Statistikbericht und Serien-Lageplänen oder **Zur Prüfliste**, **Zu den Befunden** bei Prüfläufen. Ist eine Aufgabe fehlgeschlagen, startet **Noch einmal** sie erneut (soweit sie von der Startseite aus startet). Gesehene Meldungen blenden Sie mit **×** aus, alle fertigen auf einmal mit **Erledigte ausblenden** – Fehlermeldungen bleiben dabei stehen, bis Sie sie einzeln ausblenden. **Ausgeblendete zeigen** holt sie zurück. Das gilt auf allen Geräten, mit denen Sie sich anmelden.

Die Web-Anwendung kann alles, was das QGIS-Plugin kann: ansehen, bearbeiten, Pachtflächen zeichnen, drucken, importieren und auswerten – dazu den Außendienst auf dem Tablet. Beide nutzen dieselben Fachdienste; die Web-Anwendung arbeitet mit einer eigenen Datenbank, in die der Bestand aus dem Plugin einmalig übernommen wird. Die wenigen Ausnahmen stehen unter [Was noch nicht geht](#grenzen). Version, Neuigkeiten, Systemangaben und die Lizenz (Apache License 2.0, mit den Lizenzen der Komponenten Dritter) finden Sie in der Hilfe unter **Was ist neu** und **Über die Pachtverwaltung**.

## 3.2 Suchen {#suche}

Das Suchfeld oben findet Verträge, Pächter und Flurstücke in einem Zug.

- `Strg+K` (Mac: `⌘K`) setzt den Cursor ins Suchfeld – von überall.
- Ab zwei Zeichen erscheinen die Treffer, nach Gruppen geordnet. Mit den **Pfeiltasten** wählen, mit **Enter** öffnen, mit **Esc** schließen. Ein Mausklick öffnet ebenfalls.
- **Verträge** werden über Vertragsnummer, Pächter, Aktenzeichen und die Flurstücke ihrer Lose gefunden. Eine genau passende Nummer steht oben. Hinter dem Treffer steht, warum er passt, z. B. „Treffer: Pächter“.
- **Pächter** über Name, Nummer, Ort, Betriebsnummer, E-Mail oder Telefon. Umlaute und Groß-/Kleinschreibung spielen keine Rolle.
- **Flurstücke** nur, wenn der Suchtext Ziffern enthält, z. B. `102/1`, `Flur 3 102` oder ein Flurstückskennzeichen.
- Gibt es mehr Verträge oder Pächter, als die Liste zeigt, öffnet **Alle … anzeigen** die Vertrags- bzw. Pächterliste mit diesem Suchtext.

Gibt es mehr als sechs Treffer in einer Gruppe, steht darunter „… und n weitere“. Fassen Sie den Suchtext dann genauer, oder suchen Sie im jeweiligen Bereich.

## 3.3 Verträge {#vertraege}

Die **Vertragsliste** zeigt die aktuelle Fassung jedes Vertrags.

- **Suchen** über Nummer, Pächter, Aktenzeichen oder Flurstück. **Status** und **Zusatzfilter** (z. B. „ohne Lageplan“, „Aufgabe fällig“) grenzen weiter ein.
- Ein Klick auf eine **Spaltenüberschrift** sortiert, ein zweiter dreht die Reihenfolge um.
- **Spalten** blendet Spalten ein und aus. **Karte ausblenden/zeigen** schaltet die Karte rechts. Beides merkt sich die Anwendung für Sie, auf jedem Rechner.
- Kennzeichen in der Liste: **Klon – prüfen** (Kopie, noch zu prüfen) · **Fortführung offen** (ALKIS-Fortführung) · **N fällig** (fällige Aufgaben). Der Status steht als farbiges Schild mit Text, z. B. *Aktiv* oder *Gekündigt*.
- Bei vielen Verträgen blättern Sie unten mit *Zurück* und *Weiter*.

Das **Detail** hat Reiter. Mit den Pfeiltasten wechseln Sie zwischen ihnen:

| Reiter | Inhalt |
| --- | --- |
| Übersicht | Laufzeit, Fristen, Fläche, Jahrespacht, Pächter, besondere Vereinbarungen |
| Pachtflächen | die Lose mit Nutzungsart, Fläche, Pachtzins und den Flurstücken |
| Dokumente | Scans, Lageplan, Vertragstext und sonstige Dokumente (siehe [Dokumente](#dokumente)) |
| Aufgaben | offene Aufgaben zu diesem Vertrag |
| Vorgang | der Vorgang des Vertrags (siehe [Vorgänge](#vorgaenge)) |

Die Karte rechts zoomt auf den gewählten Vertrag und umrandet ihn rot. Ein Klick auf eine Pachtfläche in der Karte öffnet deren Vertrag.

**Neuer Vertrag** (über der Liste): Die nächste freie Nummer (`PV-Jahr-Nummer`) und die übliche Laufzeit (1.10. bis 30.9. in sechs Jahren) sind vorgeschlagen. Wählen Sie den Pächter, prüfen Sie die Angaben und legen Sie an. Ein leeres **Pachtende** heißt unbefristet. Pachtflächen fügen Sie vorerst im QGIS-Plugin hinzu.

**Vertragsscan …** (über der Liste) legt einen unterschriebenen Vertrag aus seinem Scan an oder ordnet den Scan einem vorhandenen Vertrag zu:

1. PDF in das Feld ziehen oder **PDF wählen …**. Die Anwendung liest den Text im Hintergrund – bei Scans ohne Textebene per Texterkennung – und erkennt Vertragsnummer, Aktenzeichen, Pächter, Laufzeit, Pachtzins, Flurstücke und Unterschriften. Das dauert je Seite einige Sekunden.
2. **Prüfen:** Die Tabelle *Erkannte Angaben* zeigt je Angabe den Wert, wie sicher er erkannt ist (✓ erkannt, ? unsicher, – nicht gefunden) und die Fundstelle; **Scan ansehen** öffnet das PDF. Nichts wird ungeprüft übernommen.
3. **Neuen Vertrag anlegen:** Die Angaben sind aus dem Scan vorbelegt und lassen sich korrigieren. Pächter: ein ähnlicher vorhandener (mit Ähnlichkeit in %), ein beliebiger oder ein **neuer Pächter aus dem Scan**. Gefundene Flurstücke werden als Pachtlose aus ALKIS übernommen; mehrdeutige wählen Sie aus, bereits verpachtete sind gekennzeichnet. Der Vertrag entsteht als *Entwurf*, der Scan als aktive Version.
4. **Einem vorhandenen Vertrag zuordnen:** Passende Verträge (gleiche Nummer, Aktenzeichen, Pächter oder Flurstücke) sind vorgeschlagen. Der Scan wird eine neue Version, wahlweise die aktive. **Erkannte Angaben vergleichen** zeigt Abweichungen zum gespeicherten Vertrag; angehakte werden übernommen.
5. **Scan verwerfen** löscht die hochgeladene Datei. Nicht abgeschlossene Scans löscht die Anwendung nach sieben Tagen.

Der erkannte Text landet in der Volltextsuche.

**Dokumentenordner …** (über der Liste, nur Fachadministration) verarbeitet viele Dokumente auf einmal, z. B. einen Ordner mit eingescannten Verträgen und Schreiben:

1. **Ordner hochladen:** einen Ordner (mit Unterordnern) oder eine ZIP-Datei in das Feld ziehen oder **Ordner wählen …** bzw. **ZIP wählen …**. Geprüft werden nur PDF-Dateien. Ist für Ihre Kommune ein **Eingangsordner am Server** eingerichtet (z. B. vom Scanner befüllt), genügt **Eingangsordner jetzt prüfen**. Ist dazu ein Takt eingestellt, verarbeitet die Anwendung den Eingangsordner auch selbst – sobald neue Dateien da sind, und dann nur die eindeutigen Dokumente; die Seite zeigt den letzten Lauf.
2. **Prüfen:** Für jedes Dokument ermittelt die Anwendung im Hintergrund die Art (*Pachtvertrag* oder *sonstiges Dokument*), das Flurstück und den Pächter. Nur wenn alle drei eindeutig sind, ist klar, wohin es gehört: zu einem vorhandenen Vertrag dieses Pächters auf dem Flurstück – oder, bei einem Pachtvertrag, als **neuer Vertrag** (Entwurf, ggf. mit neuem Pächter). Alles andere **bleibt liegen**, mit Grund. Bei der Prüfung ändert sich noch nichts.
3. **… Dokument(e) ablegen** setzt das Prüfergebnis um. **Protokoll speichern** lädt das Protokoll herunter; im Eingangsordner liegt es zusammen mit den abgelegten Dateien in „Pachtverwaltung - bearbeitete Dokumente“.
4. Liegengebliebene hochgeladene Dokumente öffnen Sie mit **Im Vertragsscan prüfen** einzeln oder **verwerfen** sie.

Die Prüfung läuft auch weiter, wenn Sie die Seite verlassen; über die Adresse oder die Startseite kommen Sie zum Ergebnis zurück.

**Dokumentprüfung …** (über der Liste, oder im Vertrag im Reiter *Dokumente* mit **Dokumente prüfen …**) liest die abgelegten Vertragsscans und sonstigen Dokumente noch einmal und vergleicht sie mit ihrem Vertrag: Stimmt die Dokumentart, gehört der genannte Pächter zum Vertrag, liegt das Flurstück im Vertrag?

- Die Prüfung läuft im Hintergrund und ändert nichts. Ihr Ergebnis ist eine **Prüfliste an einer neuen Aufgabe** – eine Arbeitsliste, an der alle weiterarbeiten können, auch im QGIS-Plugin. Die Aufgabe öffnet die Liste mit **Prüfliste der Dokumentprüfung öffnen**.
- Je Dokument: ✓ *stimmt*, ⚠ *Abweichung* (mit Vorschlag, z. B. „Vertrag PV-2024-001“), ? *unklar* oder – *nicht prüfbar*. Ein Klick auf den Titel zeigt das Dokument.
- **Bearbeiten …** je Eintrag: Notiz, **anderem Vertrag zuordnen**, als Vertragsscan bzw. sonstiges Dokument **führen**, den **Pächter des Vertrags ändern** (auch auf einen im Dokument genannten, neu angelegten Pächter) oder **erneut lesen**. Jede Korrektur steht im Verlauf des Eintrags.
- **erledigt** hakt einen Eintrag ab; *Zeigen: offene* blendet Erledigtes aus. **Neu bewerten** gleicht die Liste mit dem aktuellen Stand ab, ohne die Dokumente erneut zu lesen.
- Ist die Aufgabe abgeschlossen, lässt sich die Liste nur noch lesen.

**Bearbeiten** im Detail ändert die Kopfdaten: Nummer, Pächter, Art, Status, Laufzeit, Fristen, Zahlungsweise, Jahrespacht, Aktenzeichen und Vereinbarungen – mit allem, was unter [Bearbeiten](#bearbeiten) steht. Ein Wechsel von Status oder Pächter steht als eigener Eintrag im Vorgang.

**Kopieren** erzeugt aus einem Vertrag neue:

- **ein neuer Vertrag** (Kopie), z. B. als **Folgevertrag**: Die Pachtflächen werden *umgehängt* – die Lose des alten Vertrags enden am Tag des Wechsels, der alte Vertrag am Vortag –, *kopiert* (der alte bleibt unverändert; Doppelverpachtung prüfen!) oder *nicht übernommen*. Dokumente lassen sich mitnehmen; sie gehören danach nur noch dem neuen Vertrag.
- **mehrere neue Verträge** (Vervielfältigung), je mit eigenem Pächter, ohne Pachtflächen – z. B. Kleingärten mit gleichem Vertrag.
- Welche Angaben übernommen werden, wählen Sie per Haken (Vorwahl aus den Stammdaten). Neue Verträge tragen das Kennzeichen „Klon – prüfen“; nach dem Durchsehen **Prüfung abgeschlossen** in der Übersicht.

**Zusammenführen** (nur Fachadministration) überführt fälschlich getrennt erfasste Verträge **desselben Pächters** in einen Zielvertrag: Pachtflächen, Dokumente und Revisionslog wechseln, die übrigen Verträge werden gelöscht (Begründung vorgeschrieben). Die Anwendung prüft vorher und warnt bei abweichenden Angaben oder Flurstücken in mehreren Verträgen.

**Löschen** (nur Fachadministration) geht nur bei Verträgen ohne Pachtflächen und Dokumente; die Anwendung nennt vorher, was im Weg steht und was mit dem Vertrag entfällt (Aufgaben, Historie, Entwurf des Vertragstexts). Eine Begründung ist Pflicht; der Vertrag steht danach im Löschprotokoll.

## 3.4 Bearbeiten {#bearbeiten}

Wer bearbeiten darf (*Sachbearbeitung*, *Fachadministration*), sieht im Detail den Knopf **Bearbeiten**. Das Formular öffnet sich rechts neben der Liste; alles andere bleibt bedienbar.

- **Speichern** übernimmt nur, was Sie geändert haben. Auf dem Knopf steht, wie viele Angaben das sind.
- **Begründung:** Sie können immer eine angeben; sie steht dann im Vorgang. Schreibt der Aktionskatalog eine Begründung vor (*Stammdaten → Vorgänge*), fragt die Anwendung beim Speichern danach.
- **Fehlt etwas oder passt etwas nicht** (z. B. Pachtende vor Pachtbeginn), steht der Hinweis direkt unter dem Feld, und oben im Formular fasst eine Übersicht alle Punkte zusammen – ein Klick darauf springt zum Feld. Sobald eine Angabe stimmt, verschwindet ihr Hinweis.
- **Nicht gespeichert?** Wollen Sie ein geändertes Formular verlassen – anderer Bereich, Zurück im Browser, Abbrechen oder Schließen des Fensters –, fragt die Anwendung nach, ob die Änderungen verworfen werden sollen.
- **Entwurf:** Was Sie tippen, wird nebenbei gespeichert. Schließen Sie das Fenster versehentlich, bietet die Anwendung beim nächsten Öffnen **Wiederherstellen** an.
- **Gleichzeitig bearbeitet?** Bearbeitet jemand anderes denselben Datensatz, steht im Detail „… bearbeitet gerade …“ mit einem Stift davor. Das ist nur ein Hinweis, niemand wird gesperrt.
- **Inzwischen geändert:** Hat jemand anderes – im Web oder im QGIS-Plugin – dieselbe Angabe geändert, während Sie bearbeitet haben, zeigt die Anwendung beide Werte nebeneinander. Wählen Sie je Angabe „Ihre Änderung“ oder „Aktueller Stand“ und **Übernehmen und speichern**. Hat jemand nur andere Angaben geändert, wird Ihre Änderung einfach übernommen.

## 3.5 Pachtflächen {#pachtflaechen}

**Pachtfläche anlegen** (Vertrag, Reiter *Pachtflächen*, Knopf **Pachtfläche anlegen …**; Recht *Bearbeiten*): Ein Pachtlos aus einem oder mehreren **ganzen Flurstücken** – wie der Assistent im Plugin.

1. **Los-Bezeichnung** eingeben, z. B. „Los 3 – Nordwiese“. Beim ersten gewählten Flurstück schlägt die Anwendung „Los Flst. …“ vor.
2. **Flurstücke** in der Liste anhaken oder in der Karte anklicken (blau markiert); ein zweiter Klick nimmt sie wieder heraus. Die Suche findet Flurstücksnummer, Kennzeichen und Eigentümer; „nur Eigentum der Gemeinde“ blendet fremde Flurstücke aus. In der Spalte *verpachtet* steht ein Warnzeichen mit „ganz“ bzw. der schon verpachteten Fläche, wenn ein Flurstück schon (ganz oder teilweise) verpachtet ist.
3. **Nutzungsart**: Die Anwendung schlägt die Nutzung vor, die laut ALKIS den größten Teil der Flurstücke einnimmt. Wählen Sie selbst, bleibt Ihre Wahl. Der **Hektarpreis** erscheint nur, wenn die Jahrespacht aus den Pachtlosen berechnet wird (*Verwaltung → Stammdaten → Pachtzins*); vorbelegt ist der Standardpreis der Nutzungsart.
4. **Folgen** prüfen: Fläche, betroffene Flurstücke, Überlappungen mit anderen Pachtflächen (Doppelverpachtung) und – vorher und nachher – Fläche und Jahrespacht des Vertrags. Die Karte zeigt die künftige Fläche blau gestrichelt. Die Zahlen kommen aus derselben Rechnung wie beim Speichern.
5. **Anlegen**. Die Pachtfläche steht danach im Reiter *Pachtflächen*, in der Karte und im Vorgang des Vertrags.

**Pachtfläche bearbeiten** (Reiter *Pachtflächen*, **Bearbeiten …** am Los): wie der Dialog im Plugin.

- **Umriss nachjustieren**: Die Stützpunkte des Umrisses erscheinen in der Karte; ziehen Sie sie an die richtige Stelle. Ein Klick auf eine Kante setzt einen neuen Punkt, `Alt`+Klick löscht einen.
- **Neu abschneiden**: eine Linie außerhalb beginnen, quer durch das Flurstück ziehen und außerhalb mit Doppelklick beenden. Danach in der Liste die **Teile** ankreuzen, die zur Pachtfläche gehören.
- **Neu ausschneiden**: eine Fläche innerhalb des Flurstücks zeichnen.
- Gezeichnet wird immer nur in der **freien Fläche** des Flurstücks: Was in andere Pachtflächen hineinragt, schneidet die Anwendung ab. Neu zuschneiden geht nur bei Pachtflächen aus genau einem Flurstück; nachjustieren nur bei einteiligen Flächen ohne Loch.
- **Angaben**: Los-Bezeichnung, Nutzungsart und Auflagen. Wird die Jahrespacht aus den Pachtlosen berechnet, bietet die Anwendung beim Wechsel der Nutzungsart deren Standardpreis an.
- **Folgen**: Fläche, Teilfläche und Pachtzins vorher und nachher, Fläche und Jahrespacht des Vertrags.
- Der **Grund der Änderung** ist Pflicht; er steht mit Ihrem Namen und der Fläche vorher und nachher unter **Bearbeitungen** und im Vorgang.
- Hat inzwischen jemand anderes die Pachtfläche geändert, auch im Plugin, meldet die Anwendung das, und die Karte zeigt den aktuellen Umriss gestrichelt. Sie entscheiden: **Meine Änderung trotzdem speichern** oder **Aktuellen Stand laden**.
- **Erweitert: gemeinsame Grenze verschieben**: Grenzt die Pachtfläche an eine andere (auch eines anderen Vertrags), öffnen Sie unter *Erweitert* **Gemeinsame Grenze mit einer Nachbarfläche verschieben …**. Wählen Sie die Nachbarfläche und ziehen Sie Stützpunkte auf der gemeinsamen Grenze – die Nachbarfläche folgt. Die Folgen zeigt die Seite für **beide** Flächen und Verträge (Fläche, Pachtzins, Jahrespacht). Gespeichert werden beide zusammen, mit Grund und Eintrag im Revisionslog jeder Fläche. Keine der beiden wächst über ihre gemeinsame Außengrenze hinaus; was die bearbeitete Fläche an anderer Stelle abgibt, wird frei.

**Ohne Zeichnen** (nur Tastatur, Bildschirmleser): Ohne Maus, Stift oder Finger erledigen Sie Pachtflächen aus **ganzen Flurstücken anlegen** (Flurstücke in der Liste anhaken), **Angaben** ändern, Lose **beenden**, **wieder aktivieren**, **verschmelzen** und einem **anderen Vertrag zuordnen**, die **Gliederung pflegen** (umbenennen, zusammenlegen, Vertrag zuordnen) und **prüfen** sowie Lageplan und Kartenkopie. Einen **Umriss nachjustieren**, **zuschneiden**, eine **gemeinsame Grenze** verschieben und ein Flurstück **neu aufteilen** gehen nur durch Zeichnen in der Karte. Wer nicht zeichnen kann, bittet dafür eine Kollegin oder einen Kollegen; die Karte selbst lässt sich mit den Pfeiltasten verschieben und mit Plus und Minus zoomen.

**Mehrere Lose auf einmal** (Reiter *Pachtflächen*): Lose ankreuzen, dann in der Leiste darüber

- **Beenden …**: Die Lose bleiben erhalten, zählen aber ab dem Datum nicht mehr mit; die Fläche ist danach unverpachtet. Die Anwendung zeigt Fläche (und Pachtzins) des Vertrags vorher und nachher und warnt, wenn der Vertrag danach keine aktive Pachtfläche mehr hat. Die Jahrespacht (bzw. eine Pauschalpacht) lässt sich gleich anpassen; leer lassen heißt unverändert.
- **Wieder aktivieren …**: beendete Lose zählen wieder.
- **Verschmelzen …**: zwei oder mehr aneinandergrenzende Lose desselben Vertrags werden eines. Sie wählen das **führende Los**; es behält Nutzungsart, Preis und Auflagen, die anderen werden gelöscht.
- **Endgültig löschen …** (nur *Fachadministration*): für Fehleingaben. Umriss und Grund bleiben im Protokoll.

**Anderem Vertrag …** am Los: **Weiterverpachten zum Datum** (das Los endet im bisherigen Vertrag und entsteht im neuen neu) oder **Fehlzuordnung korrigieren** (das Los gehört schon immer zum neuen Vertrag). Die Beträge beider Verträge lassen sich gleich anpassen.

Jede dieser Funktionen verlangt einen **Grund** und steht im Vorgang des Vertrags.

Nur ein **Teil** eines Flurstücks wird verpachtet – oder ein Teil, der über mehrere **aneinandergrenzende** Flurstücke reicht? In *Pachtfläche anlegen* die Flurstücke wählen (eines oder mehrere, in der Liste oder in der Karte) und **Teil davon als Pachtlos (aufteilen) …** wählen. Es öffnet sich [Flurstück aufteilen](#aufteilen) für diese Flurstücke, mit dem Vertrag als Vorgabe: In der Zuordnung steht oben **neues Pachtlos in Vertrag … (dieser Vertrag)**. Nach dem Speichern geht es zurück zum Reiter *Pachtflächen*. Grenzen die gewählten Flurstücke nicht aneinander, nennt ein Hinweis, welche es sind.

Ein Los, das schon auf mehreren Flurstücken liegt, hat im Reiter *Pachtflächen* den Knopf **Gebiet aufteilen …** (bei einem Flurstück: **Flurstück aufteilen …**); er öffnet den Assistenten für alle seine Flurstücke.

## 3.6 Pächter {#paechter}

Die **Pächterliste** zeigt zunächst die aktiven Pächter. Der Filter wechselt zu „aktive ohne Vertrag“, „inaktive“ oder „alle“. Gesucht wird über Name, Nummer, Ort, PLZ, Straße, Betriebsnummer, E-Mail und Telefon.

Das **Detail** zeigt Anschrift und Kontakt, die Kennzahlen (aktive Verträge, gepachtete Fläche, Jahrespacht, Fläche je Nutzungsart) und die Verträge des Pächters. Ein Klick auf einen Vertrag öffnet ihn. Unter **Vorgang** klappen Sie den Vorgang des Pächters auf.

**Bearbeiten** (Anschrift, Kontakt, Betriebsnummer) siehe [Bearbeiten](#bearbeiten).

**Neuer Pächter** (über der Liste): Die nächste freie Pächternummer ist vorgeschlagen (`P-Jahr-Nummer`). Vor dem Anlegen prüft die Anwendung, ob es den Pächter schon gibt – mit denselben Regeln wie die Doublettensuche (Name, Betriebsnummer, IBAN, Anschrift …). Gibt es ähnliche Einträge, werden sie angezeigt; ist es wirklich ein anderer, **Trotzdem anlegen**.

**Deaktivieren, reaktivieren, löschen:** im Detail oder für mehrere auf einmal – Kästchen vor den Zeilen anhaken, dann die Funktion in der Leiste wählen. Vorher zeigt die Anwendung die Bezüge:

- Pächter mit Vertrag (auch einem beendeten) bleiben bestehen und werden genannt.
- Beim Löschen werden Bewirtschafter-Angaben an Pachtflächen geleert; Einträge in Aufgabenlisten entfallen mit einer Notiz an der Aufgabe.
- Der Vorgang des Pächters bleibt mit allen Angaben erhalten und wird mit der Begründung abgeschlossen.
- **Löschen** darf nur die *Fachadministration*; deaktivierte Pächter lassen sich jederzeit reaktivieren.

**Doubletten** (Knopf über der Liste): Der **Suchlauf** vergleicht alle Pächter im Hintergrund – nach Name (ohne Rechtsform und Anrede, Umlaute gleichgesetzt, Reihenfolge egal), Betriebsnummer, IBAN, E-Mail, Telefon und Anschrift. Das Ergebnis ist eine **Arbeitsliste für alle**, die laufend kleiner wird: Was vereinigt oder als „keine Doublette“ markiert ist, verschwindet.

Ein Klick auf ein Paar zeigt den **Vergleich**:

1. Wählen Sie, **welcher Pächter bleibt** – vorgeschlagen ist der mit den meisten Verträgen und Angaben.
2. Prüfen Sie je Angabe, **welcher Wert übernommen** wird (abweichende Angaben sind hervorgehoben).
3. Unten stehen die **Folgen**: welche Verträge übergehen, Bewirtschafter-Angaben, Aufgabenlisten, Hinweise (z. B. unterschiedliche IBAN).
4. Der andere Pächter wird **deaktiviert** oder – nur Fachadministration – **gelöscht**. Eine Begründung ist laut Aktionskatalog vorgeschrieben.
5. **Vereinigen** – oder **Keine Doublette**, dann schlägt der Suchlauf das Paar nicht mehr vor. **IBAN und Kassenzeichen** sehen und ändern nur Rollen mit dem Recht dazu. In der Rolle *Auskunft* steht stattdessen „für Ihre Rolle nicht sichtbar“.

## 3.7 Pächter-Paket {#paechter-paket}

Das Pächter-Paket gibt einem Pächter **seine Daten als eine Datei**: Verträge, Pachtlose mit Flurstücken, Karte, Fristen und die Dokumente – wie im Plugin (*Pächter-Paket erzeugen*). Die Datei öffnet sich in jedem Browser (auch auf Tablet oder Handy), ohne Installation, und ist mit einem **Passwort** verschlüsselt. Eigentümer anderer Flurstücke stehen nicht darin. Recht: *Exporte mit personenbezogenen Daten* (Sachbearbeitung, Fach- und Mandantenadministration).

1. *Pächter* → **Pächter-Paket …** (über der Liste, oder nach dem Anhaken mehrerer Pächter in der Leiste). Gewählt werden können Pächter mit mindestens einem Vertrag.
2. **Passwort:** für jeden Pächter ein eigenes, zufälliges (empfohlen) oder ein gemeinsames für alle (mindestens 14 Zeichen; **Vorschlagen** erzeugt ein gut lesbares).
3. **Übergabe:** Die Pakete stehen danach als **ZIP** zum Herunterladen bereit. Ist für Ihre Kommune ein E-Mail-Versand eingerichtet, können Sie sie **zusätzlich per E-Mail** an die hinterlegte Adresse senden.
4. **Paket(e) erzeugen** – das läuft im Hintergrund. Danach: **Pakete herunterladen (ZIP)** und, getrennt davon, **Passwortliste herunterladen (CSV)**. Die Passwortliste lässt sich **nur einmal** herunterladen; danach wird sie auf dem Server gelöscht.

Das **Passwort wird nie mit der E-Mail versendet.** Geben Sie es auf anderem Weg weiter, z. B. telefonisch oder per Brief, und bewahren Sie die Passwortliste nicht zusammen mit den Paketen auf. Pächter ohne E-Mail-Adresse und sehr große Pakete (Grenze steht auf der Seite) erhalten ihr Paket nur als Download; das Ergebnis nennt es je Pächter. Jede Erzeugung und jeder Versand steht im **Vorgang des Pächters** („Pächter-Paket (Auskunft) erstellt“). Die Dateien stehen 7 Tage bereit, nur für Sie.

**Welche Dokumente?** Vertragsscan, Lageplan und Vertragstext gehören immer dazu. Sonstige Dokumente nur, wenn sie im Vertrag, Reiter *Dokumente*, in der Spalte **Pächter-Paket** angehakt sind (Recht *Bearbeiten*).

## 3.8 Flurstücke & Karte {#flurstuecke}

**Flurstück suchen** – die Eingabe versteht dieselbe Schreibweise wie das Plugin:

| Eingabe | findet |
| --- | --- |
| `102` oder `102/1` | Flurstück mit diesem Zähler bzw. Zähler/Nenner |
| `Flur 3 102` | nur in Flur 3 |
| `Musterstadt 102` oder `1245 102` | nur in dieser Gemarkung (Name oder Nummer) |
| `05124500300102______` | Flurstückskennzeichen |
| `Muster, Hans` | Eigentümer laut ALKIS |
| `101; 102; 105/2` | mehrere Flurstücke auf einmal |

Gibt es genau einen Treffer, öffnet er sich sofort. Was nicht gefunden wurde, steht unter dem Suchfeld.

Das **Detail** zeigt Kennzeichen, Gemarkung, amtliche Fläche, Nutzung und Eigentümer laut ALKIS, wie viel verpachtet ist, die **Lose** mit ihrem Anteil am Flurstück und – wenn das Flurstück geteilt ist – die **Gliederung** in Teilflächen. Ist Fläche doppelt verpachtet, steht ein Hinweis darüber. Ein Klick auf ein Los öffnet den Vertrag. Mit dem Recht *Bearbeiten* lässt sich die Gliederung dort pflegen und das Flurstück aufteilen (siehe [Flurstück aufteilen](#aufteilen)).

**Die Karte bedienen:**

- Verschieben mit gedrückter Maustaste, zoomen mit dem Mausrad oder mit **+** und **−**. Auf dem Tablet mit zwei Fingern.
- Ein Klick auf ein Flurstück wählt es aus (rot umrandet) und öffnet sein Detail.
- **Ansicht** blendet nur die passenden Flurstücke und Pachtflächen ein, z. B. nur kommunale Flurstücke. Die Wahl ist persönlich und gilt zugleich für die Vertrags- und die Pächterliste (dort ebenfalls unter *Ansicht* umzuschalten); sie bleibt bis zur nächsten Änderung. Ansichten legt die Fachadministration an, siehe [Ansichten](#ansichten). Vorlagen aus frei bearbeitetem SQL (aus dem Plugin) stehen im Web nicht zur Auswahl.
- **Hintergrund**: Grundkarte grau oder farbig (basemap.de), je nach Kommune auch ein Luftbild (siehe [Verwaltung](#verwaltung), *Kartendienste*).
- **Überlagerungen**: Hat Ihre Kommune Dienste wie Schutzgebiete oder Bebauungspläne eingeschaltet, legt **Überlagerungen** sie durchsichtig über den Hintergrund – unter Flurstücken und Pachtflächen. Je Überlagerung ein Häkchen und ein Regler für die **Deckkraft**; der Browser merkt sich die Wahl.
- Farben: grün = ganz verpachtet, orange gestrichelt = Teilfläche, grau = Vertrag nicht aktiv, rot umrandet = gewählt.

Die Karte ist eine Ergänzung: Alles, was sie zeigt, finden Sie auch über Suche und Listen.

**Fläche messen und prüfen** (Knopf unter dem Suchfeld): Zeichnen Sie in der Karte eine Fläche, Punkt für Punkt, ein Doppelklick oder ein Klick auf den ersten Punkt schließt sie. Gespeichert wird nichts. Links stehen sofort:

- Fläche in m² und ha, die betroffenen Flurstücke (ganz oder mit Anteil) und die Fläche außerhalb von Flurstücken;
- Pachtflächen, die die gezeichnete Fläche überlappt, mit Überlappung in m².

So zeichnen Sie genau:

- **Fangen:** Punkte rasten an Ecken und Kanten von Flurstücken, Pachtflächen und Teilflächen ein, auch dort, wo sich zwei Grenzen kreuzen. Zum Fangen weit genug hineinzoomen (Ausschnitt höchstens 3 km); **Fangen** in der Leiste schaltet es aus.
- **Rückgängig** (`Strg+Z`) und **Wiederholen** (`Strg+Y`) gelten für jeden Schritt. Beim Zeichnen nimmt `Rücktaste` den letzten Punkt zurück, `Esc` bricht ab. **Neu beginnen** verwirft die Fläche; Rückgängig holt sie zurück.
- Ist die Fläche fertig, lassen sich ihre **Stützpunkte ziehen**. Ein Klick auf eine Kante setzt einen neuen Punkt, `Alt`+Klick löscht einen.
- **Ohne Maus zeichnen** (Ausklappbox unter der Leiste): Die Karte mit `Tab` auswählen, mit den Pfeiltasten verschieben und mit `+` und `−` zoomen. `Enter` setzt einen Punkt im roten **Fadenkreuz** in der Kartenmitte (mit Fangen), `Umschalt`+`Enter` schließt die Fläche bzw. Linie ab. Punkte lassen sich auch als **Koordinate** eingeben (Rechts- und Hochwert, ETRS89 / UTM 32N, z. B. 405123,45 und 5755012,30). Bei einem fertigen Umriss steht die **Stützpunktliste** zur Verfügung: Werte ändern, Punkte einfügen oder löschen, dann **Stützpunkte übernehmen**. Jeder Schritt wird angesagt (Anzahl der Punkte, gefangen an Ecke oder Kante).

Mit denselben Werkzeugen zeichnen Sie Pachtflächen und Schnittlinien. Vor dem Speichern zeigt die Prüfung dann auch die Folgen: Fläche, Teilfläche und Pachtzins vorher und nachher.

## 3.9 Flurstück aufteilen {#aufteilen}

Ein Flurstück wird in einem Durchgang in **Teile** zerlegt; jedes Teil gehört danach genau einem Pachtlos oder ist unverpachtet – wie der Assistent im Plugin. Sie öffnen ihn im Detail eines Flurstücks mit **Flurstück aufteilen …** (Recht *Bearbeiten*). Mehrere **aneinandergrenzende** Flurstücke (höchstens 30) teilen Sie gemeinsam auf; ein Teil – und sein Los – kann dann über mehrere Flurstücke reichen.

**Mehrere Flurstücke gemeinsam aufteilen („Gebiet aufteilen“):** In *Flurstücke & Karte* oben **Gebiet aufteilen …** wählen und die Flurstücke in der Karte antippen – ein einfacher Klick bzw. Antippen genügt, erneutes Antippen nimmt ein Flurstück wieder heraus. Ebenso möglich:

- in der Trefferliste das **Häkchen** vor dem Flurstück setzen (auch mit der Leertaste),
- in der Karte mit **Strg-** oder **Umschalt-Klick**, ohne vorher *Gebiet aufteilen …* zu wählen,
- im Detail eines Flurstücks mit **Mit Nachbarflurstücken aufteilen …** – das Flurstück ist dann schon gewählt.

Der Kasten **Gebiet aufteilen – Auswahl** zeigt die gewählten Flurstücke und ob sie aneinandergrenzen – sonst, welche nicht angrenzen. Solange er offen ist, wählt ein Klick in der Karte aus, statt das Detail zu öffnen. **Ausgewählte gemeinsam aufteilen …** öffnet den Assistenten; die Auswahl bleibt bis zum Aufteilen erhalten, **Abbrechen** verwirft sie. Weiterhin möglich: alle suchen (z. B. `101; 104`) und **Treffer gemeinsam aufteilen …** wählen. Aus einem Vertrag heraus geht es über *Pachtfläche anlegen* (siehe [Pachtflächen](#pachtflaechen)); reicht ein Pachtlos über mehrere Flurstücke, steht **Gebiet aufteilen …** direkt am Los im Reiter *Pachtflächen*, ebenso in *Gliederung prüfen* bei doppelt verpachteten Flurstücken.

1. **Übersicht**: alle Lose aller Verträge auf dem Flurstück mit Fläche und Umfang; ein Hinweis, wenn Fläche doppelt verpachtet ist. Lose überlagernder Nutzungen (z. B. Jagd) bleiben unberührt.
2. **Schnittlinien** in der Karte zeichnen: Punkt für Punkt, ein Doppelklick beendet die Linie, dann die nächste. Jede Linie ganz hindurch, über den Rand hinaus oder bis an eine andere Linie; endet eine Linie an ihrem Anfang, entsteht ein **Ausschnitt**. Endpunkte rasten am Rand, an vorhandenen Kanten und an anderen Linien ein. **Rückgängig** nimmt die letzte Linie zurück. Ist das Flurstück schon gegliedert, gelten die vorhandenen Kanten mit – abgewählt wird es neu gegliedert. Beim Gebiet teilen auf Wunsch auch die Flurstücksgrenzen.
3. **Zuordnung** je Teil: ein vorhandenes Los (das Los *wird* dieses Teil), **unverpachtet** oder ein **neues Pachtlos** in einem Vertrag. Unveränderte Lose und Teilflächen sind schon vorgewählt. Ein Los kann nur ein Teil sein. Die Karte färbt die Teile nach Zuordnung (grün: Los, lila: neues Los, weiß: unverpachtet, orange: offen); die Zeile unter der Maus ist blau hervorgehoben.
4. **Folgen**: je Vertrag die Fläche vorher und nachher und je Los „bleibt“, „vorher → nachher“, „neu“ oder „geht leer aus“. Leer ausgehende Lose werden beendet (zum Datum) oder gelöscht – je nach *Verwaltung → Stammdaten*. Behält ein Vertrag danach **keine aktive Pachtfläche** mehr, nennt ihn ein Warnkasten (für ihn entsteht dann z. B. kein Lageplan); aufgeteilt wird erst mit dem Häkchen **Trotzdem so aufteilen**. Jahres- bzw. Pauschalpacht der betroffenen Verträge lässt sich gleich anpassen; leer lassen heißt unverändert.
5. **Grund** angeben (Pflicht, sobald sich Lose ändern) und **Aufteilen**. Alles geschieht in einem Schritt; die Änderungen stehen in den Vorgängen der Verträge und des Flurstücks.

**Gliederung pflegen** (Detail des Flurstücks, Tabelle *Gliederung*): Teilflächen ankreuzen, dann

- **Umbenennen …**: Bezeichnung (im Flurstück eindeutig) und Bemerkung;
- **Vertrag zuordnen …**: eine unverpachtete Teilfläche wird ein neues Pachtlos des Vertrags;
- **Zusammenlegen …**: benachbarte Teilflächen werden eine; ist eine davon verpachtet, wächst ihr Los – dann ist ein Grund Pflicht. Teilflächen verschiedener Lose lassen sich nicht zusammenlegen.

Die Karte zeigt die Teilflächen mit ihrer Bezeichnung; angekreuzte sind blau.

## 3.10 Gliederung prüfen, Doppelverpachtung {#gliederung-pruefen}

Im Bereich *Flurstücke & Karte* öffnet **Gliederung prüfen, Doppelverpachtung …** eine Arbeitsliste – wie *Wartung → Gliederung prüfen und reparieren* und der Abschnitt *Doppelt verpachtete Flurstücke* im Plugin.

**Gliederung prüfen** (Recht *Bearbeiten*): **Prüflauf starten** prüft im Hintergrund alle geteilten Flurstücke; Sie können derweil weiterarbeiten. Danach steht je Flurstück der Befund mit einer Empfehlung:

- **Gliederung auflösen** – übrig gebliebene Teilflächen, von denen keine mehr verpachtet ist, oder ein Flurstück, das es in ALKIS nicht mehr gibt (ist dort eine Fortführung offen, erst die [ALKIS-Fortführung](#fortfuehrungen) übernehmen);
- **neu abgleichen** – nur eine Teilfläche, eine verpachtete Teilfläche weicht vom Los ab, oder ein Los überdeckt das Flurstück teilweise, aber die Gliederung fehlt;
- **neu aufbauen** – Lücken oder Überlappungen zwischen den Teilflächen; Bezeichnungen unverpachteter Teilflächen gehen dabei verloren.

Reparierbare Zeilen sind angehakt. **Markierte reparieren …** führt je Flurstück die Empfehlung aus; Pachtlose und Verträge bleiben unverändert. Was nicht geht, steht mit Grund im **Bericht**; **Bericht kopieren** legt Befunde und Reparaturen als Text in die Zwischenablage. Erledigte Befunde verschwinden ohne neuen Prüflauf. Ein Klick auf die Flurstücksnummer öffnet das Flurstück mit seiner Gliederung.

**Doppelt verpachtete Flurstücke**: Flächen, die zugleich zu Losen verschiedener aktiver Verträge gehören. Überlagernde Nutzungsarten (z. B. Ökokonto, Jagd) zählen nicht. Die Karte zeigt die doppelt verpachtete Fläche orange, die gewählte Zeile blau. Von hier springen Sie zu den beteiligten Verträgen oder lösen die Doppelverpachtung mit **Aufteilen …** auf (siehe [Flurstück aufteilen](#aufteilen)): jedes Teil bekommt genau ein Los. Reicht ein beteiligtes Los über mehrere doppelt verpachtete, aneinandergrenzende Flurstücke, heißt der Knopf **Gebiet aufteilen …** und nimmt alle diese Flurstücke auf einmal.

**Hinweise im Detail:** Hat ein Flurstück einen Befund, steht er in seinem Detail mit der Empfehlung und einem Knopf **Reparieren**. Die Übersicht eines Vertrags nennt doppelt verpachtete Flurstücke und Befunde der Gliederung auf seinen Flurstücken, jeweils mit **Flurstück öffnen**.

## 3.11 ALKIS-Fortführungen {#fortfuehrungen}

Hat das Vermessungsamt Flurstücke geteilt, verschmolzen oder neu vermessen, passen die Flurstücksbezüge der Pachtlose nach dem [ALKIS-Import](#alkis-import) nicht mehr zum Kataster. Diese Lose sind **offene Fortführungen**: in der Vertragsliste mit „Fortführung offen“ gekennzeichnet (Filter *mit offener ALKIS-Fortführung*), auf der Startseite gezählt. Bearbeitet werden sie in *Flurstücke & Karte* → **ALKIS-Fortführungen …** – wie mit dem Fortführungs-Assistenten im Plugin.

Die Arbeitsliste zeigt je Pachtlos den Vertrag, den Pächter, das bisherige Flurstück und die **Nachfolger**, die das Los jetzt überdeckt, mit ihrem Anteil am Los. Ein Klick auf die Zeile öffnet das Detail mit Karte: bisheriges Flurstück orange, Nachfolger violett, das Los blau gestrichelt. Aus dem Vertrag (Übersicht oder Reiter *Pachtflächen*, **Fortführung …**) gelangen Sie direkt zum Fall.

Mit dem Recht *Bearbeiten*:

- **Übernehmen** – einzeln im Detail oder mehrere angehakte mit **Markierte übernehmen …**. Die alten Flurstücksbezüge werden historisiert, neue aus dem aktuellen ALKIS gebildet; die Geometrie des Loses und der Pachtzins bleiben. Der **Vermerk** steht im Revisionslog und im Vorgang (ohne Angabe: „Katasterfortführung übernommen“). Wird kein Nachfolger gefunden, weist der Dialog darauf hin – dann bitte erst die Geometrie des Loses prüfen.
- **Zurückstellen** – wenn noch etwas zu klären ist, z. B. eine Rückfrage beim Vermessungsamt. Ein **Vermerk** ist Pflicht, eine **Wiedervorlage** möglich. Zurückgestellte Fälle stehen unter **Zurückgestellt**, fällige Wiedervorlagen zählt die Startseite. **Markierte wieder öffnen** holt sie zurück. Das QGIS-Plugin kennt das Zurückstellen nicht und zeigt zurückgestellte Fälle weiter als offen.

Das **Revisionslog der Fortführungen** unten auf der Seite listet die übernommenen Fortführungen mit Zeitpunkt, alten und neuen Flurstücken, Flächendifferenz, Bearbeiter und Vermerk. Mit dem Recht *Lesen* (z. B. Auskunft) sehen Sie Liste, Detail und Revisionslog ohne Auswahl.

## 3.12 Räumliche Abfrage {#raeumliche-abfrage}

Welche Pachtflächen liegen in, an oder nahe einem Gebiet – etwa in oder bis 500 m an Wasserschutzgebieten? Das beantwortet *Flurstücke & Karte* → **Räumliche Abfrage …**, mit denselben Regeln wie die räumliche Abfrage im Plugin.

**1. Gebiet** – woher es kommt:

- **Datei:** GeoJSON, GeoPackage (`.gpkg`) oder Shape – bei Shape alle Teile (`.shp`, `.shx`, `.dbf`, `.prj`) zusammen als ZIP, höchstens 50 MB. Enthält die Datei mehrere Ebenen, wählen Sie eine. Das **Namensfeld** bestimmt, wie die einzelnen Gebiete im Ergebnis heißen (z. B. „Zone II“). Das Koordinatensystem steht meist in der Datei; fehlt es (z. B. Shape ohne `.prj`), wählen Sie es aus.
- **Kartendienst (WFS):** nur Dienste, die der Betrieb für Ihre Kommune eingerichtet hat. Geladen werden die Objekte im Umkreis der Pachtflächen.
- **Zeichnen:** Fläche in der Karte zeichnen, mit Doppelklick abschließen – oder ohne Maus mit Fadenkreuz bzw. Koordinaten (siehe [Fläche messen](#flurstuecke), „Ohne Maus zeichnen“).
- **Gespeichertes Gebiet:** von der Fachadministration für alle gespeichert.

Schon nach dem Laden zeigt eine **Vorschau** die Objekte der gewählten Ebene in der Karte („Passt die Lage?“); sie folgt jeder Änderung von Ebene, Namensfeld und Koordinatensystem. Liegen die Objekte nicht in Deutschland, stimmt meist das Koordinatensystem nicht – dann wählen Sie das richtige. Mit **Gebiet übernehmen** steht das Gebiet bereit – mit der Zahl der Objekte und der Fläche, in der Karte (lila, beschriftet mit dem Namensfeld) und als Liste der **Teile** mit Art und Fläche bzw. Länge; **Zeigen** hebt einen Teil in der Karte orange hervor. Flächen, Linien (z. B. Gewässer) und Punkte (z. B. Brunnen) sind möglich; Fläche und Anteil im Gebiet gibt es nur bei Flächen. Ohne Speichern gilt das Gebiet nur für Ihre Abfrage und wird nach einem Tag entfernt. Die **Fachadministration** kann es mit **Für alle speichern …** unter einem Namen ablegen; dann steht es allen zur Verfügung, auch als Lage in [Ansichten](#ansichten).

**2. Bedingung:**

- **schneidet das Gebiet** – optional mit **Mindestanteil** (z. B. nur Lose, die zu mindestens 50 % im Gebiet liegen). Linien und Punkte zählen, wenn sie das Los berühren.
- **liegt ganz im Gebiet** – kleine Abweichungen an gemeinsamen Grenzen (bis 0,5 m² bzw. 0,01 %) werden toleriert.
- **höchstens … m entfernt** – kleinster Abstand zum Gebiet; 0 m heißt berührt oder liegt darin.
- **nur aktive Verträge** blendet Entwürfe, gekündigte, abgelaufene und ruhende Verträge aus.

**3. Ergebnis:** je Pachtlos Vertrag, Pächter, Nutzungsart, Status, Fläche, Fläche und Anteil im Gebiet, kleinster Abstand und die betroffenen Gebiete; bei mehreren Gebieten zusätzlich eine Übersicht je Gebiet. Die Karte zeigt das Gebiet (lila) und die gefundenen Lose (grün), darunter eine Legende; ein Klick auf das Los in der Tabelle hebt es hervor, ein Klick auf die Vertragsnummer öffnet den Vertrag. Weiter mit dem Ergebnis:

- **Excel (XLSX)** oder **CSV** (mit dem Recht, Personendaten zu exportieren) – mit allen Losen, auch wenn die Tabelle nur die ersten 500 zeigt.
- **In der Vertragsliste zeigen** – die Vertragsliste zeigt dann nur diese Verträge (Hinweis über der Liste, **Abfrage aufheben**). Kartenkopie und Serien-Lagepläne „der Liste“ übernehmen das.
- **Aufgabe für die Verträge …** bzw. **für die Lose …** – öffnet *Neue Aufgabe* mit den gefundenen Verträgen bzw. Losen.
- **Kartenkopie …** – Kartenkopie der gefundenen Verträge.

## 3.13 Außendienst {#aussendienst}

Der Bereich **Außendienst** ist für das Tablet vor Ort (Rollen *Außendienst* und *Sachbearbeitung*). Er zeigt eine große Karte und die **Verträge in der Nähe**: aktive Verträge mit Pachtflächen im gewählten Umkreis (100 m bis 2 km), nach Entfernung sortiert, mit den Losen und ihrer Entfernung. „hier“ heißt: Sie stehen auf dem Los. Ein Tipp auf die Vertragsnummer öffnet den Vertrag.

- **Mein Standort** (Knopf über jeder großen Karte) zeigt Ihren Standort als blauen Punkt mit Genauigkeitskreis und zentriert die Karte. Beim ersten Mal fragt der Browser, ob er den Standort verwenden darf. **Zum Standort** holt die Karte zurück, **Folgen** hält den Standort in der Mitte, während Sie gehen.
- **Ohne Standort** (nicht freigegeben, kein GPS, Arbeitsplatz im Büro) gilt die **Kartenmitte**: Karte dorthin schieben, die Liste folgt.
- Auf schmalen Bildschirmen (Tablet hochkant) schalten **Karte** und **Liste** oben um; breit stehen beide nebeneinander.

**Als App installieren:** Die Pachtverwaltung lässt sich wie eine App auf den Startbildschirm legen und startet dann ohne Browserleiste in der zuletzt genutzten Kommune:

- **iPad** (Safari): Teilen-Symbol → *Zum Home-Bildschirm*.
- **Android** (Chrome): Menü ⋮ → *App installieren* bzw. *Zum Startbildschirm hinzufügen*.
- **Windows-Tablet und PC** (Edge, Chrome): Symbol *App installieren* in der Adressleiste.

Standort und Installation gehen nur über eine sichere Verbindung (`https`).

### 3.13.1 Eingang – Erfassungen übernehmen {#aussendienst-eingang}

Unter *Außendienst → Eingang* (Startseite: Kasten „Außendienst“) stehen die übertragenen Erfassungen. Übernehmen oder verwerfen darf die Sachbearbeitung und Fachadministration (Recht *Bearbeiten*); der Außendienst sieht den Eingang, ändert aber nichts. Nichts aus dem Außendienst ändert den Bestand ungeprüft:

- **Feststellung**: als Vermerk in die Vorgangsakte des Vertrags, als neue Aufgabe (Titel vorbelegt) oder nur zur Kenntnis; einzelne Fotos zusätzlich als Dokument an den Vertrag. Alle Fotos bleiben am Außendienst-Auftrag.
- **Notiz**: als Vermerk in die Vorgangsakte oder zur Kenntnis.
- **Aufgabe vor Ort erledigt**: die Aufgabe erledigen (eine wiederkehrende legt dabei die nächste an) oder zur Kenntnis.
- **Flächenvorschlag**: **Umriss von … bearbeiten …** öffnet die normale Bearbeitung des Loses mit dem Vorschlag als Entwurf, mit Prüfung (Fläche, Pachtzins, Überlappung) und vorbelegtem Grund; erst **Speichern** ändert das Los, danach geht es zurück in den Eingang. Für eine neue Fläche öffnet sich *Flurstück aufteilen* mit dem Vorschlag als Ausschnitt.
- **Verwerfen** geht immer, mit Grund.

Oben stehen **Hinweise**, wenn sich seit dem Paket etwas geändert hat: Los anders geschnitten (die Karte zeigt Paketstand, heute und Vorschlag), Los beendet oder gelöscht, Vertrag nicht mehr aktiv, Aufgabeneintrag schon abgehakt. Im Vorgang des Vertrags stehen „Im Außendienst erfasst“ (Quelle „Web-Außendienst (offline)“, mit Erfassungszeit, Gerät und Person) und die Übernahme bzw. das Verwerfen.

### 3.13.2 Aufträge und Pakete – arbeiten ohne Netz {#aussendienst-paket}

Unter *Außendienst → Aufträge und Pakete* bereiten Sie einen Termin vor:

1. **Neuer Auftrag …**: Titel, Termin und was ins Paket soll – **bestimmte Verträge** (Vertragsnummern), **alle aktiven Verträge in einem Gebiet** (sichtbarer Kartenausschnitt oder gespeichertes Gebiet aus der räumlichen Abfrage) oder **die Verträge einer Aufgabenliste**. Dazu der Hintergrund ohne Netz (Grundkarte grau oder farbig von basemap.de, oder keiner) und ob außer Lageplan und Vertragsscan auch die übrigen Dokumente mitkommen. **Umfang prüfen** zeigt Verträge, Kartenfläche, Kacheln, Dokumente und die ungefähre Größe; Obergrenzen der Kommune stehen dort als Hinweis.
2. **Paket packen**: Der Server stellt das Paket im Hintergrund zusammen (Fortschritt am Auftrag).
3. **Auf dieses Gerät laden …** – am besten in der installierten App auf dem Tablet. Arbeitet die Kommune ohne Geräteverwaltung, legen Sie dabei eine **PIN** aus Ziffern fest, mindestens so lang, wie die Kommune vorgibt (Vorgabe 12 Ziffern, einstellbar von 6 bis 20); sie wird nirgends gespeichert. Danach löscht der Server seine Kopie – ein Paket kommt auf genau ein Gerät.

Ins Paket kommen die Verträge mit Pächter (Name, Anschrift, Telefon, E-Mail – **keine Bankverbindung**), Pachtflächen mit Flurstücken, offene Aufgaben, die Dokumente und die Karte (Flurstücke, Pachtflächen, Grundkarte bis etwa 1:2.500, 200 m um die Pachtflächen). Die Vorgänge bleiben im Büro.

**Ohne Netz** startet die App direkt mit den Paketen auf dem Gerät. **Öffnen** (mit PIN) zeigt Karte mit Standort, die Verträge nach Entfernung und je Vertrag Pächter, Pachtflächen, offene Aufgaben und Dokumente. Oben steht „Ohne Netz – Stand …“.

**Erfassen** – mit und ohne Netz, im geöffneten Paket. Der Bestand ändert sich dabei nicht; das Büro übernimmt die Erfassungen später.

- **Feststellung …**: Kategorie, was festgestellt wurde, Bezug (Vertrag, Los, Flurstück) und Ort – Ihr Standort, die Kartenmitte (Fadenkreuz) oder ohne Ort. **Foto aufnehmen oder auswählen** fügt Fotos hinzu; sie werden auf dem Gerät verkleinert (Standard 2.048 Pixel an der längsten Kante), eingebettete Angaben wie GPS und Gerätename fallen dabei weg. Höchstens 10 Fotos je Feststellung und 50 je Auftrag (je Kommune einstellbar).
- **Fläche vorschlagen …**: die Fläche in der Karte zeichnen, z. B. die tatsächlich bewirtschaftete Grenze; Punkte rasten an Flurstücken und Pachtflächen ein. Ohne Maus: Karte fokussieren und Enter im Fadenkreuz, oder „Ohne Maus zeichnen“. Dazu Vertrag und Los (oder „neue Fläche“) und eine Bemerkung. Im Hochformat zeigt das Tablet Karte oder Angaben: Nach dem Zeichnen führt **Weiter zu den Angaben** zum Formular; die Zeichnung bleibt, über **Karte** lässt sie sich weiter ändern.
- Im Vertrag: **Notiz …** und die **offenen Aufgaben** – Einträge abhaken (mit Notiz) oder die ganze Aufgabe als „vor Ort erledigt“ melden.
- **Erfasst auf diesem Gerät** listet alles; bis zur Übertragung lässt es sich ändern und löschen. Oben zählt die App, was noch nicht übertragen ist.

**Übertragen:** Mit Netz überträgt die App die Erfassungen beim Öffnen des Pakets von selbst (angemeldet), sonst mit **Jetzt übertragen**. Was der Server bestätigt hat, löscht das Gerät; ändern lässt es sich danach nur noch im Büro. Mit Geräteverwaltung überträgt schon die Seite *Aufträge und Pakete*, bei PIN-Paketen erst das geöffnete Paket. Abgehakte Aufgabeneinträge übernimmt der Server sofort – außer der Eintrag wurde inzwischen im Büro geändert; dann landet er als Hinweis im Eingang. Bricht die Verbindung mitten in der Übertragung ab, bleibt der Rest auf dem Gerät; einfach später noch einmal übertragen – doppelt kommt nichts an.

Ist das Netz unterwegs weg, bleiben die Pakete auf der Seite *Aufträge und Pakete* erreichbar; die Aufträge erscheinen wieder, sobald das Gerät Verbindung hat.

Läuft ein Paket ab, lässt es sich nicht mehr ansehen; nicht übertragene Erfassungen bleiben aber bis zu 30 Tage auf dem Gerät, damit sie mit Netz übertragen werden können. Ein **Widerruf** (Verlust des Tablets) und 5 falsche PINs löschen alles, auch die Erfassungen.

- Ein Paket gilt nur bis zum angezeigten Datum (Standard 14 Tage); danach lässt es sich nicht mehr öffnen und wird gelöscht.
- Nach **5 falschen PINs** wird das Paket gelöscht.
- **Paket widerrufen** (am Auftrag, z. B. bei Verlust des Tablets): Das Gerät löscht es beim nächsten Kontakt mit dem Server. **Auftrag erledigt** widerruft alle Pakete des Auftrags.
- Wie viele Pakete auf ein Gerät passen und wie groß sie werden dürfen, stellt die Fachadministration unter *Verwaltung → Außendienst* ein.

## 3.14 Vertragstext {#vertragstext}

Vertragstexte schreiben Sie **nur noch im Web**. Nach der Umstellung (siehe [Verwaltung](#verwaltung)) zeigt das QGIS-Plugin sie nur noch an und druckt sie; Ändern ist dort gesperrt. Im Vertrag, Reiter **Vertragstext**:

- **Entwurf anlegen:** Vorlage wählen, je Abschnitt den Textbaustein (oder „leer“), dann **Entwurf anlegen**. Gibt es noch keine Vorlage, legt die Fachadministration mit **Grundgerüste anlegen** je Vertragsart eine neutrale an – die rechtlich verbindlichen Formulierungen hinterlegen Sie selbst.
- **Bearbeiten** öffnet den Editor: links die Abschnitte (Reihenfolge mit ↑ ↓, **+ Abschnitt**), rechts der Text des gewählten Abschnitts mit Titel, Art, „nummeriert (§)“ und „im Vertrag“ (Pflichtabschnitte bleiben drin).
- **Werkzeugleiste:** Rückgängig/Wiederholen, Text oder Überschrift, fett, kursiv, unterstrichen, durchgestrichen, Farbe, Ausrichtung, Aufzählung, Nummerierung, **Seitenumbruch** vor dem Absatz (gestrichelte Linie), Tabelle (mit Zeilen und Spalten hinzufügen und löschen), Bild.
- **Platzhalter** wie «Pächter.Name» oder «Flurstücke.Tabelle» setzt die Anwendung erst beim Erzeugen mit den Angaben des Vertrags ein. Einfügen mit **«…» Platzhalter** (Liste mit Suche) oder im Text **„{“** tippen und weiterschreiben, z. B. „{pächter na“ – dann mit ↑ ↓ wählen und **Enter**. Platzhalter sind blau hinterlegt; rot heißt unbekannt bzw. hier nicht zulässig (Seitenzahlen nur in Kopf- und Fußzeile).
- **Seite, Kopf- und Fußzeile:** Ränder, Schrift, Unterschriftenblock, Anlagenverzeichnis, eigener Kopf auf Seite 1 (Briefbogen); in Kopf und Fuß auch «Seite.Nummer» und «Seite.Anzahl». **Anlagen** listet die Anlagen für das Verzeichnis.
- **Speichern** (`Strg+S`). Hat jemand den Entwurf inzwischen geändert, wird nichts überschrieben: Sie können Ihren Stand als ODT sichern und neu laden.
- **Vorschau (PDF)** zeigt den Vertrag mit den aktuellen Angaben, auch ungespeichert; Angaben, die fehlen („…………“), werden genannt. **ODT** lädt den Text zur Weiterbearbeitung in LibreOffice oder Word herunter.
- **Endfassung erstellen** legt das PDF als neue aktive Version unter *Dokumente* ab. Aus jeder Fassung lässt sich der Entwurf mit **Als Entwurf** wiederholen.

## 3.15 Lageplan {#lageplan}

Den Lageplan eines Vertrags erzeugen Sie im Vertrag, Reiter **Lageplan** (mit dem Recht „drucken“, z. B. Sachbearbeitung). Er entsteht wie im QGIS-Plugin: DIN A4 hoch oder quer, Maßstab passend gerundet (z. B. 1:2.000), weit auseinanderliegende Flächen auf mehreren Blättern.

- **Vorschau:** Jedes Blatt erscheint sofort als Bild, darüber Format, Maßstab und die Flächen des Blatts.
- **Inhalt:** Der rote Umriss zeigt die Pachtflächen (Lose) des Vertrags oder – je nach Einstellung in den Stammdaten – seine Flurstücke; dann sind geteilte Flurstücke mit ihren Teilflächen eingezeichnet, die des Vertrags rot hinterlegt. Darunter liegen alle Flurstücke mit Nummer und Fläche, unten links ein kleines Übersichtsfenster der Gemarkung, unten rechts das Schriftfeld mit Nordpfeil, Maßstabsleiste und Angaben (mit Logo, falls hinterlegt).
- **Luftbild oder Hintergrundkarte:** Sind in den Stammdaten Kartenebenen gewählt (siehe [Verwaltung](#verwaltung)), liegen sie unter den Flurstücken, mit Quellenvermerk rechtsbündig im Blattrand unter dem Kartenausschnitt. Unter **Kartenebenen für diesen Druck** wählen Sie je Druck andere: alle Hintergründe und Überlagerungen Ihrer Kommune stehen zur Wahl, vorgewählt ist die Vorgabe aus den Stammdaten; ohne Häkchen entsteht der Plan ohne Kartenebenen. Antwortet ein Kartendienst nicht rechtzeitig, entsteht der Lageplan ohne diese Ebene – ein Hinweis über der Vorschau sagt es; versuchen Sie es dann später noch einmal.
- **Lange Bezeichnungen** werden an Wortgrenzen umgebrochen und notfalls etwas kleiner gesetzt, damit sie in der Fläche bzw. im Schriftfeld bleiben. Passt eine Beschriftung auch so nicht in ihre Fläche, steht sie wie im Plugin in voller Größe darüber hinaus.
- **Ersteller im Schriftfeld:** vorausgewählt ist Ihr Eintrag aus den Stammdaten (über den Anmeldenamen), sonst der Standard; gibt es keinen, steht Ihr Name aus der Anmeldung da.
- **Als PDF herunterladen** liefert alle Blätter, ohne etwas abzulegen.
- **Am Vertrag ablegen** speichert die Blätter unter *Dokumente* (wie im Plugin; ein vorhandener Lageplan wird nach Rückfrage ersetzt). Das Plugin zeigt ihn an und übernimmt ihn in den Vertragstext («Bild.Lageplan»).

### 3.15.1 Serien-Lagepläne {#serien-lageplaene}

Die Lagepläne vieler Verträge auf einmal erzeugen Sie in der Vertragsliste über **Serien-Lagepläne …** (mit dem Recht „drucken“). Ausgewählt sind die Verträge, die die Liste gerade zeigt (Suche, Status, Zusatzfilter – alle Seiten); mit **Liste nicht verwenden** wählen Sie stattdessen eine Ansicht oder geben Vertragsnummern ein. Die Seite nennt vorab, wie viele Verträge es sind (höchstens 500 auf einmal).

- Jeder Lageplan entsteht wie im Reiter *Lageplan*, mit dem gewählten Ersteller und auf Wunsch mit den Kartenebenen.
- **Als ZIP herunterladen** liefert ein PDF je Vertrag; das ZIP liegt 7 Tage bereit. **Am jeweiligen Vertrag ablegen** (mit dem Recht „bearbeiten“) ersetzt dort den vorhandenen Lageplan.
- Die Lagepläne entstehen im Hintergrund – Sie sehen den Fortschritt und können weiterarbeiten oder **abbrechen**; abgebrochen wird nichts abgelegt. Verträge, für die kein Lageplan entstehen konnte, stehen mit Grund im Ergebnis – etwa „hat keine aktiven Pachtflächen“, wenn die aktiven Pachtlose keine Fläche haben, oder „Technischer Fehler: …“. Die übrigen Verträge werden trotzdem erzeugt und abgelegt.
- **Prüflauf:** zeigt vorab, für welche Verträge ein Lageplan entstünde und für welche nicht (mit Grund). Er legt nichts ab, liefert kein ZIP und lässt die Kartenebenen weg; ob das Ablegen am Vertrag gelingt, prüft er nicht. **Lauf mit den … funktionierenden Verträgen vorbereiten** übernimmt die gelungenen Verträge unter *Nur diese Verträge*; danach **Lagepläne erzeugen**.

## 3.16 Kartenkopie {#kartenkopie}

Eine **Kartenkopie** zeigt beliebige Pachtflächen und/oder Flurstücke auf einer Karte – rot umrandet, mit Textblock unten rechts (mit dem Recht „drucken“). Sie erreichen sie über **Flurstücke & Karte → Kartenkopie …**, über **Kartenkopie …** in der Karte (übernimmt die gewählte Ansicht und den sichtbaren Ausschnitt) oder in der Vertragsliste über **Kartenkopie der Liste …** (alle Verträge, die Suche, Status und Zusatzfilter gerade zeigen – nicht nur die erste Seite).

- **Auswahl:** eine Ansicht (wie in der Karte), optional nur im Kartenausschnitt, und/oder bestimmte Verträge (Nummern mit „;“ getrennt). Darstellen lassen sich Pachtflächen, Flurstücke oder beides; bei Verträgen sind das ihre aktuell zugeordneten Flurstücke.
- **Rot umranden:** jedes Objekt einzeln oder den Umriss aneinanderliegender Objekte.
- **Papier und Maßstab:** DIN A4 oder A3; Ausrichtung und Maßstab ergeben sich so, dass alles möglichst groß und neben bzw. über dem Textblock Platz hat – die Ausrichtung lässt sich auch festlegen. Los-Bezeichnungen erscheinen bis 1:10.000, Flurstücksnummern bis 1:5.000.
- **Textblock:** Titel (mit Platzhaltern wie {datum}) und Ersteller wählen Sie hier; welche Angaben er sonst enthält, legt die Fachadministration fest (siehe [Verwaltung](#verwaltung)). Kartenebenen wie das Luftbild sind aus den Lageplan-Einstellungen vorgewählt und lassen sich unter **Kartenebenen für diesen Druck** ändern.
- Die **Vorschau** aktualisiert sich nach jeder Änderung. **Als PDF herunterladen**, **PNG** oder **SVG** speichert die Kartenkopie; abgelegt wird sie nicht.

## 3.17 Dokumente {#dokumente}

Im Vertrag, Reiter **Dokumente**:

- **Hochladen:** Dateien in das gestrichelte Feld ziehen oder **Dateien wählen …**. Je Datei die Art (*Sonstiges Dokument* oder *Pachtvertrag (Scan)*), Bezeichnung, Datum und Bemerkung angeben, dann **… hochladen**. Zugelassene Dateitypen und die Höchstgröße stehen in den Stammdaten.
- **Scans** sind versioniert: Ein neuer Scan wird Version 2, 3 … und – wenn angehakt – die aktive. **Frühere Versionen zeigen** blendet die älteren ein; **aktiv** macht eine davon wieder zur gültigen.
- Der **Stift** ändert Bezeichnung, Datum und Bemerkung eines sonstigen Dokuments, der **Papierkorb** löscht ein Dokument (mit Rückfrage).
- **Ansehen** öffnet eine Vorschau (PDF, Bilder, Text). **Esc** oder das Kreuz schließt sie.
- **⤓** lädt das Dokument herunter. Formate ohne Vorschau, z. B. Word-Dateien, werden gleich heruntergeladen.
- **Pächter-Paket:** Sonstige Dokumente anhaken, damit sie im [Pächter-Paket](#paechter-paket) mitgehen; Vertragsscan, Lageplan und Vertragstext sind immer dabei.
- **Frühere Versionen zeigen** blendet ältere Fassungen versionierter Dokumente (z. B. Lageplan) ein.

**Volltextsuche:** Die Suche oben (`Strg+K`) findet auch Wörter *in* Dokumenten – in der Gruppe *Dokumente (Volltext)*, mit deutschen Wortformen („Knickpflege“ findet auch „Knickpflegen“). Durchsucht wird der Text von PDFs mit Textebene sowie von Vertragsscans. Ältere Dokumente und hochgeladene Scans ohne Textebene nimmt die Hintergrundaufgabe *Dokumente für die Volltextsuche erschließen* (Startseite) auf – Scans per Texterkennung.

Kann ein Dokument nicht geöffnet werden, weil die Dateiablage nicht erreichbar ist, nennt die Meldung den Grund. Wenden Sie sich dann an Ihre IT.

## 3.18 Aufgaben {#aufgaben}

Der Bereich **Aufgaben** hat vier Ansichten:

- **Fällig (Arbeitskorb)** – alles, was jetzt ansteht (Vorlaufzeit erreicht), Ihre Aufgaben zuerst.
- **Meine offenen** – alle offenen Aufgaben, für die Sie zuständig sind.
- **Alle offenen** und **Abgeschlossene**.

Überfällige Aufgaben sind rot markiert, ❗ steht für hohe Priorität. Das **Detail** zeigt Beschreibung, Zuständigkeit, den Vertrag (anklickbar), die Checkliste und die Notizen.

**Neue Aufgabe** über der Liste, im Vertrag im Reiter *Aufgaben* („Neue Aufgabe am Vertrag“) oder in der Pächterliste für die angehakten Pächter („Aufgabe für Auswahl …“). Fällig wird eine Aufgabe an einem festen Datum, eine bestimmte Zahl von Monaten vor dem Pachtende oder vor Ablauf der Kündigungsfrist, oder sie hat keinen Termin. Mit **Wiederholung** entsteht beim Erledigen die nächste Aufgabe der Serie, die Checkliste wird übernommen.

Im Detail:

- **Bearbeiten** – alle Angaben, mit allem, was unter [Bearbeiten](#bearbeiten) steht.
- **Erledigt …** mit Vermerk, **Verwerfen …**, **Wiedervorlage …** (neues Datum), **Wieder öffnen**, **Löschen …**.
- **Checkliste:** Einträge abhaken, entfernen oder hinzufügen – einzeln über die Suche oder **nach Kriterien** (z. B. „aktive Verträge mit mehr als 2 ha“). **Treffer anzeigen** zeigt vorher, was dazukommt. Kriterien bleiben an der Aufgabe; **Liste neu ermitteln** nimmt neue Treffer auf.
- **Notizen** für alles, was unterwegs passiert.

Der **Außendienst** kann Einträge abhaken, Notizen schreiben und Aufgaben erledigen, aber nichts anderes ändern.

„Meine“ funktioniert, wenn Ihr Anmeldename in den Stammdaten unter *Ersteller* eingetragen ist. Fehlt der Eintrag, weist die Anwendung darauf hin. Bitte melden Sie sich dann bei der Fachadministration.

## 3.19 Vorgänge {#vorgaenge}

Jeder Vertrag, jeder Pächter und jedes Flurstück hat einen **Vorgang**. Er hält fest, was wann von wem geändert wurde, mit Begründung – auch Änderungen aus dem QGIS-Plugin.

- Im Vertrag im Reiter **Vorgang**, bei Pächter und Flurstück unter **Vorgang** zum Aufklappen.
- Die neuesten Einträge stehen oben. **Auch Bearbeitungsschritte zeigen** blendet kleinere Zwischenschritte ein.
- **Verknüpft** führt zu den Akten der zugehörigen Objekte, z. B. vom Vertrag zum Pächter.

- **Vorgangsauszug …** (Prüfung und Revision, Fach- und Mandantenadministration): Sicht (fachlich, mit Bearbeitung, alle Ebenen) und Zeitraum wählen, dann **Auszug (PDF)** zum Ansehen und Drucken oder **CSV** für die Tabellenkalkulation. Der Auszug nennt auch den Stand der Prüfkette. Beim Vertrag lässt er sich mit **Am Vertrag ablegen** als Dokument speichern (wer auch bearbeiten darf).

Das **Vorgangsjournal** über alle Vorgänge steht unter *Auswertungen* (siehe dort).

**Integrität der Vorgänge:** Jeder Eintrag wird mit einer Prüfsumme an den vorigen gekettet. Auf der Startseite zeigt der Kasten *Integrität der Vorgänge* (für Prüfung und Revision sowie die Administration) die letzte Prüfung – wann, von wem, mit welchem Ergebnis und Befunden – und wie viele neue Einträge noch nicht versiegelt sind. **Jetzt prüfen und versiegeln** rechnet die Kette im Hintergrund nach und versiegelt die neuen Einträge.

## 3.20 Auswertungen {#auswertungen}

Der Bereich hat bis zu fünf Reiter:

- **Kennzahlen** – aktive Verträge, verpachtete Fläche, Jahrespacht und mehr. Darunter steht die Änderung seit dem letzten Stichtag. „bitte prüfen“ mit Warnzeichen heißt: hier ist etwas zu tun (z. B. überfällige Aufgaben). Die ersten Kennzahlen stehen auch auf der Startseite. **Stichtage:** Einmal im Monat werden die Kennzahlen automatisch gespeichert – daraus entstehen die Verläufe und die Änderungen „seit …“. Die Fachadministration kann zusätzlich **Kennzahlen von heute als Stichtag speichern** oder einen Stichtag löschen.
- **Auswertungen** – links nach Gruppen wählen. Rechts erscheint das Ergebnis als Tabelle mit Summenzeile, darüber ein Balkendiagramm. Auch eigene Auswertungen der Fachadministration stehen hier. Mit dem Recht, Personendaten zu exportieren: **Excel (XLSX)** oder **CSV** – mit Einheit im Spaltentitel, Zahlen bleiben Zahlen, unten die Summe.
- **Eigene Auswertungen** – nur für die *Fachadministration* (siehe unten).
- **Kartenthemen** – siehe unten.
- **Vorgangsjournal** – nur für *Prüfung und Revision*, *Fach-* und *Mandantenadministration*. Filter nach Zeitraum, Objekt, Aktion, Akteur, Quelle und Text. **Als CSV exportieren** speichert die gefilterte Liste für Excel oder LibreOffice (höchstens 5.000 Zeilen).
- **Zugriffsprotokoll** – ebenfalls nur für *Prüfung und Revision*, *Fach-* und *Mandantenadministration*: wer wann Personendaten exportiert, ein Pächter-Paket (Auskunft) erstellt oder eine Bankverbindung angesehen hat. Hat die Kommune es eingeschaltet, stehen auch alle Aufrufe von Pächtern und Verträgen darin. Filter nach Zeitraum, Art des Zugriffs, Person und Objekt. Einträge lassen sich nicht ändern oder löschen; nach der Aufbewahrungsfrist der Kommune (Standard ein Jahr) entfernt das System sie selbst.

### 3.20.1 Statistikbericht {#statistikbericht}

Unter *Auswertungen* öffnet **Statistikbericht (PDF) …** (mit dem Recht „drucken“) die Auswahl: Überblick (Kennzahlen), Diagramme, Tabellen und die Auswertungen, vorausgewählt die üblichen. **Bericht erstellen** setzt das PDF im Hintergrund – mit Logo (aus den Lageplan-Stammdaten) und Name der Kommune im Kopf, je Auswertung eine Seite mit Diagramm und Tabelle (höchstens 60 Zeilen, der Rest steht im Export) und „Seite x von y“ in der Fußzeile. Danach **PDF herunterladen**.

### 3.20.2 Eigene Auswertungen {#eigene-auswertungen}

Die *Fachadministration* legt unter **Eigene Auswertungen** neue Auswertungen an, ändert und löscht sie. Sie erscheinen bei allen unter *Auswertungen* (Gruppe „Eigene Auswertungen“) und im QGIS-Plugin.

- **Baukasten:** Objekte (Verträge, Pächter oder Pachtlose) und Bedingungen wie bei den Kriterien der Aufgaben, dazu **Gruppieren nach** (z. B. Status oder Nutzungsart) und der **Wert im Diagramm**. Mit Gruppe zählt die Auswertung je Gruppe und summiert die Zahlen, ohne Gruppe listet sie die Treffer.
- **SQL-Abfrage:** eine einzelne SELECT- oder WITH-Abfrage. Sie läuft nur lesend über einen eigenen Datenbankbenutzer und kann nichts ändern. Spalten auf `_ha`, `_eur`, `_eur_ha` oder `_prozent` erscheinen als Hektar, Euro usw.
- **Vorschau** rechnet die Auswertung, ohne zu speichern. **Speichern** prüft sie vorher; der Titel muss eindeutig sein.

### 3.20.3 Kartenthemen {#kartenthemen}

Die Karte färbt die Flächen nach einem Thema ein, daneben steht die Legende mit Anzahl und Hektar je Klasse:

- **Pachtflächen nach Nutzungsart**, **nach Pachtpreis** (€/ha) und **nach Restlaufzeit** (Zeit bis zum Pachtende).
- **Flurstücke der Kommune: verpachtet oder nicht** – zeigt, welche Flurstücke der Kommune (noch) nicht verpachtet sind. Dafür gibt die Fachadministration einmal an, unter welchem Namen die Kommune in ALKIS als Eigentümer geführt wird (Vorschläge aus den häufigsten Eigentümern).

Mit dem Recht, Personendaten zu exportieren, lassen sich die Themen als **GeoPackage** herunterladen – eine Ebene je Thema, in QGIS gleich eingefärbt.

## 3.21 Immer aktuell {#live}

Ändert jemand einen Vertrag, Pächter oder ein Los – im Web oder im QGIS-Plugin –, sehen Sie es ohne Neuladen. Listen, das offene Detail und die Karte aktualisieren sich. Im Detail steht dann kurz „↻ Soeben geändert von … (Quelle)“.

War die Verbindung kurz unterbrochen, lädt die Anwendung danach einmal alles neu.

## 3.22 Verwaltung {#verwaltung}

Hier pflegt die **Fachadministration** die Stammdaten – dieselben wie in den Stammdaten des QGIS-Plugins. Hat jemand anderes (auch im Plugin) einen Eintrag inzwischen geändert, wird nichts überschrieben – bitte neu laden.

**Allgemein**

- **Ersteller:** erscheinen auf erzeugten Dokumenten; als Bearbeiter sind sie für Aufgaben zuständig. Der **Anmeldename** ordnet „meine Aufgaben“ zu. *Entfernen* blendet aus; erzeugte Dokumente bleiben unverändert.
- **Vertragsarten:** anlegen (das Kürzel ergibt sich aus der Bezeichnung), umbenennen, Reihenfolge (↑ ↓), deaktivieren (für neue Verträge nicht mehr wählbar). Löschen geht nur, wenn kein Vertrag die Art verwendet.
- **Nutzungsarten:** die aus ALKIS und eigene, mit Standardpreis je Hektar (Vorschlag für neue Pachtlose) und „überlagernd“ (z. B. Jagd). ALKIS-Arten lassen sich nur deaktivieren, eigene ohne Pachtlose löschen.
- **Pachtzins:** Jahrespacht wie am Vertrag erfasst oder aus den Pachtlosen berechnet (Pauschalpacht hat Vorrang).
- **Pachtflächen:** was mit Pachtlosen geschieht, die beim Aufteilen eines Flurstücks leer ausgehen (beenden oder löschen).
- **Aufgaben:** Standard-Vorlauf sowie Vorschläge für Titel und Kategorien.

**Dokumente und Abläufe**

- **Dokumentablage:** neue Dokumente in der Datenbank (empfohlen) oder im Dateisystem mit dem Basisverzeichnis aus Sicht der Arbeitsplätze (z. B. `Z:\Pacht`). Erreicht der Server dieses Verzeichnis nicht, weist die Seite darauf hin – dann richtet der Betrieb die Pfadzuordnung ein.
- **Sonstige Dokumente:** zugelassene Dateitypen, Höchstgröße und Vorschläge für Bezeichnungen.
- **Texterkennung:** zeigt, ob der Server Scans lesen kann (Tesseract mit deutschem Sprachpaket).
- **Namenserkennung:** eigene Einträge für das Regelwerk, das in Scans den Pächter erkennt (z. B. örtliche Vereine); **Ausprobieren** zeigt sofort, was aus einem Parteiblock erkannt wird.
- **Verträge:** Sortierung in Auswahllisten und welche Angaben beim Kopieren vorgewählt sind.
- **Vorgänge:** der Aktionskatalog – Bezeichnung und ob eine Begründung Pflicht, optional oder nicht vorgesehen ist. Pflicht-Begründungen verlangt die Datenbank selbst, im Web und im Plugin.

**Karte und Druck**

- **Kartendienste:** welche Hintergründe und Überlagerungen Karte, Lageplan und Kartenkopie anbieten. Die Grundkarten von basemap.de stehen immer zur Verfügung.
  - **Freie Kartendienste** schalten Sie für Ihre Kommune ein: TopPlusOpen (BKG), Schutzgebiete (BfN) als Überlagerung, die **Luftbilder der Länder** (jeweils nur für das eigene Land) und das **Luftbild von Esri**. Vorher Lizenz und Quellenvermerk beim Anbieter prüfen; in der Karte ruft der Browser die Bilder direkt beim Anbieter ab.
  - **Kartendienst hinzufügen …** bindet einen eigenen Dienst ein (WMS, WMTS oder ArcGIS-REST), z. B. das Luftbild oder die Bebauungspläne Ihrer Kommune: Art und Adresse angeben, **Dienst lesen**, Ebene wählen, Titel und Quellenvermerk eintragen, *Hintergrund* (deckend) oder *Überlagerung* (durchsichtig) wählen und bestätigen, dass die Nutzungsbedingungen das erlauben. Gespeichert wird erst, wenn der Dienst ein Probebild aus Ihrem Gemeindegebiet liefert. Eigene Dienste lassen sich bearbeiten, aus- und einschalten und löschen.
  - Möglich sind öffentliche Dienste mit `https://`. **Interne Dienste** Ihrer Kommune (im Rathausnetz) gibt der Betrieb frei; die Seite zeigt, welche Server freigegeben sind.
- **Kartenkopie:** die Elemente des Textblocks (Logo, Titel, Nordpfeil mit Maßstab, Texte mit Platzhaltern, Liste der dargestellten Objekte) an- und abhaken, Texte ändern, ordnen und weitere Textzeilen hinzufügen; dazu Vorgaben für Papier, Umriss und PNG-Auflösung. Gilt auch im Plugin.
- **Lageplan:** Inhalt (Pachtflächen oder Flurstücke des Vertrags), Übersichtsfenster und **Logo** im Schriftfeld (PNG, JPG oder SVG; die Vorschau zeigt die Logozeile wie im Druck) – gelten auch im Plugin. Dazu die **Kartenebenen** für Lagepläne aus dem Web, z. B. Luftbild oder Grundkarte: hinzufügen, Deckkraft wählen, mit ↑ ↓ ordnen (die oberste Ebene der Liste liegt oben) und mit **Prüfen** ausprobieren, ob der Dienst antwortet. Welche Kartendienste zur Auswahl stehen, legt der Betrieb für Ihre Kommune fest.

**Vertragstexte**

- **Vertragsvorlagen:** je Vertragsart (oder für alle) die Abschnitte mit Art, Pflicht, §-Nummer und **Standard-Textbaustein**, die Überschrift und die Seite (Ränder, Schrift, Unterschriftenblock, Anlagenverzeichnis, Briefbogen, Kopf- und Fußzeile). **Fehlende Grundgerüste anlegen** erzeugt je Vertragsart eine neutrale Vorlage. Bestehende Entwürfe ändern sich nicht – sie haben beim Anlegen eine Kopie bekommen.
- **Textbausteine:** Text mit Platzhaltern wie im Vertragstext-Editor, Abschnittsart und gültige Vertragsarten. Jede Änderung am Text wird eine **neue Version**; frühere Versionen lassen sich einsehen und wieder übernehmen.
- **Vorschau mit Musterwerten** zeigt Vorlage bzw. Baustein mit den Angaben des Demobestands.
- **Verpächter:** Name, Anschrift, Ort und „vertreten durch“ für alle Vertragstexte.
- **Vertragstexte im Web:** **Übernehmen und Editor im Plugin sperren** bringt einmalig alle Texte aus dem Plugin ins Format der Web-Anwendung (Textbausteine als neue Version, die alte bleibt) und sperrt das Bearbeiten im Plugin. Im Parallelbetrieb lässt es sich mit **Bearbeitung im Plugin wieder erlauben** zurücknehmen.

Speichert jemand anderes dieselbe Vorlage bzw. denselben Baustein dazwischen, wird nichts überschrieben – bitte neu laden.

### 3.22.1 Ansichten {#ansichten}

*Verwaltung → Karte und Druck → Ansichten* (Fachadministration). Eine Ansicht ist eine Auswahl nach **Regeln**; sie gilt für die Karte und für die Vertrags- und Pächterliste. Dieselben Ansichten nutzt das QGIS-Plugin als Filtervorlagen.

1. **Neue Ansicht** oder **Bearbeiten**. **Name** (Pflicht) und eine kurze **Beschreibung**.
2. **Regeln verknüpfen:** *alle müssen zutreffen* (UND) oder *eine genügt* (ODER).
3. Je **Regel** zuerst die Art:
   - **Pachtdaten** – ein Merkmal von Vertrag, Pachtlos oder Pächter (z. B. *Vertrag: Status ist einer von Aktiv*, *Vertrag: Pachtende in den nächsten 12 Monaten*) oder *verpachtet ja/nein*. Ein Flurstück passt, wenn ein aktives Pachtlos darauf die Bedingung erfüllt.
   - **ALKIS-Merkmal** des Flurstücks – Eigentümer, Nutzungsart, Gemarkung, Flur, Nummer, Fläche. Beim Wert schlägt die Anwendung vorkommende Werte vor.
   - **Lage** – *liegt (teilweise) in*, *liegt ganz in* oder *höchstens … m entfernt von* einem **Gebiet**: mit **Gebiet zeichnen …** in der Karte zeichnen (Punkte setzen, Doppelklick schließt ab, dann **Gebiet übernehmen**) oder mit **GeoJSON laden …** aus einer Datei (Flächen in EPSG:25832 oder WGS 84, z. B. ein Schutzgebiet) oder aus den **gespeicherten Gebieten** der [räumlichen Abfrage](#raeumliche-abfrage) (auch aus GeoPackage, Shape oder WFS). **Gebiet in der Karte zeigen** blendet es zur Kontrolle ein. Das Gebiet wird in der Ansicht gespeichert.
4. Unter den Regeln steht laufend, wie viele **Flurstücke und Pachtflächen** die Ansicht ergibt. Ist eine Regel noch unvollständig, steht dort, welche.
5. **Speichern.** In der Liste wählen Sie mit **Wählen** die Ansicht für sich selbst.

Ansichten, die im Plugin als frei bearbeitetes SQL gespeichert sind, tragen das Kennzeichen **nur im Plugin**; das Web wendet sie nicht an. Beim Bearbeiten im Web werden sie durch Regeln ersetzt. **Löschen** entfernt eine Ansicht für alle, auch aus der persönlichen Wahl.

### 3.22.2 Sicherung {#sicherung}

*Verwaltung → Bestand → Sicherung.* Eine Sicherung enthält den ganzen Bestand der Kommune als GeoPackage-Datei: Pächter, Verträge, Pachtflächen mit Gliederung, Dokumente, Aufgaben, Vorgänge und Statistik. Dieselbe Datei liest das QGIS-Plugin (*Daten → GeoPackage*) – Sicherungen lassen sich zwischen Plugin und Web austauschen. Die Datei enthält personenbezogene Daten: bitte sicher aufbewahren.

- **Sicherung jetzt erstellen** (Sachbearbeitung, Fachadministration, Mandantenadministration): läuft im Hintergrund, danach **Herunterladen**. Die Datei liegt 7 Tage zum Herunterladen bereit; die Liste zeigt Ihre letzten Sicherungen.
- **Sicherung einspielen** (nur Mandantenadministration): Datei wählen – die Anwendung zeigt, was darin steht (Stand, Verträge, Pächter, Dokumente, Fläche, Jahrespacht). Dann:
  - **Zusammenführen:** fehlende Pächter, Verträge und Dokumente kommen dazu, Vorhandenes bleibt (Abgleich über Pächter- und Vertragsnummer, Dokumente über ihren Inhalt).
  - **Ersetzen:** der ganze Bestand wird durch die Sicherung ersetzt – z. B. nach einer Fehlbedienung oder beim Umzug. Ein **Grund** und die ausdrückliche Bestätigung sind Pflicht. Vorher entsteht automatisch eine Sicherung des bisherigen Stands (**Stand vor dem Einspielen herunterladen**).
- Danach prüft die Anwendung die Prüfkette der Vorgänge und meldet das Ergebnis.
- Liegen die Dokumente im **Dateisystem** (*Dokumentablage*), gehen Sicherung und Wiederherstellung im Web noch nicht – dann im Plugin.
- Der ALKIS-Bestand ist nicht enthalten; dafür gibt es den ALKIS-Import.

### 3.22.3 Excel-Import {#excel-import}

*Verwaltung → Bestand → Excel-Import* (Fachadministration). Übernimmt Pachtverträge aus einer Tabelle (.xlsx, .ods oder .csv): eine Zeile je Vertrag mit Pächter, Buchungszeichen, Lage, Nutzung, Flurstück(en), Größe in Ar, Pacht je Ar bzw. Pachtzins und Beginn. Die Datei darf höchstens 50 MB groß sein und höchstens 100.000 Zeilen und 1.000 Spalten haben.

1. **Datei** wählen. Die Anwendung sucht die Kopfzeile (Spalten wie „Name“, „Flurst.-Nr.“, „Pachtzins“) und schlägt **Blatt, erste und letzte Datenzeile** sowie die **Zuordnung der Spalten** vor. Die Vorschau zeigt die ersten Zeilen – bitte prüfen und bei Bedarf ändern.
2. **ALKIS-Präfix** (Land, Gemarkung, Flur, z. B. `051245-003-`; vorgeschlagen aus dem Katasterbestand) und **Präfix der Vertragsnummern** (Nummer = Präfix-Z + Zeile, z. B. `IMP-2026-Z005`).
3. **Prüflauf starten:** Jede Zeile wird mit dem ALKIS-Bestand abgeglichen, gespeichert wird noch nichts. **Grün** = direkt übernehmbar, **gelb** = wird übernommen, braucht aber Nacharbeit (z. B. mehrere Pächter auf einem Flurstück: Teilfläche zuschneiden), **rot** = wird nicht übernommen (z. B. Pächter unbekannt, Flurstück nicht im Bestand). Mit den Knöpfen filtern Sie nach Ampel.
4. **Übernehmen:** Präfix neuer **Pächternummern** und (optional) Ort neuer Pächter angeben, dann
   - **Ergänzen:** neue Pächter und Verträge anlegen; Verträge mit gleicher Nummer werden aktualisiert, ihre Pachtflächen kommen aus der Tabelle.
   - **Ersetzen** (nur Mandantenadministration): alle Pächter, Verträge und Pachtflächen löschen und aus der Tabelle neu aufbauen. Ein **Grund** und die Bestätigung sind Pflicht; vorher entsteht automatisch eine Sicherung (**Stand vor dem Import herunterladen**).
5. Die **Nacharbeitsliste** (gelbe und rote Zeilen) steht danach auf der Seite – mit Link zum Vertrag – und als **CSV** zum Abarbeiten.

Die Vorgaben merkt sich die Anwendung für die Kommune. Alle Änderungen stehen mit dem Grund „Excel-Import …“ in den Vorgängen.

### 3.22.4 ALKIS-Import {#alkis-import}

*Verwaltung → Bestand → ALKIS-Import* (nur Mandantenadministration). Aktualisiert den Katasterbestand – Flurstücke, Buchungen, Eigentümer und Nutzung – aus einem Bestandsdatenauszug im NAS-Format, wie ihn das Vermessungsamt liefert.

1. **NAS-Datei** wählen. Nach dem Hochladen läuft der **Prüflauf** im Hintergrund: Er zählt die Objekte in der Datei und vergleicht die Flurstücke mit dem jetzigen Bestand – **neu**, **entfallen** (z. B. geteilt oder verschmolzen) und **fortgeführt** (z. B. neue Grenze). Die Listen klappen Sie mit einem Klick auf.
2. Darunter stehen die **betroffenen Pachtlose**: Lose auf entfallenen oder fortgeführten Flurstücken. Nach dem Import sind sie **offene Fortführungen** und in der Vertragsliste mit „Fortführung offen“ gekennzeichnet; bearbeitet werden sie in der Arbeitsliste [ALKIS-Fortführungen](#fortfuehrungen).
3. Bestätigen und **ALKIS-Bestand aktualisieren**. Verträge, Pächter und Pachtflächen ändern sich dabei nicht.

Den vorigen Kataster-Stand stellt das erneute Einspielen der früheren NAS-Datei her. Ein Neuaufbau mit Löschen aller Fachdaten geht nur auf der Kommandozeile.

## 3.23 Rollen und Rechte {#rechte}

| Rolle | darf |
| --- | --- |
| Auskunft | alles ansehen, ohne Bankverbindung |
| Sachbearbeitung | ansehen mit Bankverbindung; Verträge, Pächter, Pachtflächen, Dokumente und Aufgaben anlegen und ändern; ALKIS-Fortführungen übernehmen; Lageplan, Kartenkopie, Vertragstext und Berichte erzeugen; Exporte mit Personendaten (Pächter-Paket, Sicherung herunterladen, Listen mit Pächterangaben); Außendienst-Pakete und Eingang |
| Außendienst | ansehen ohne Bankverbindung; Außendienst-Pakete laden, Feststellungen erfassen, Aufgaben unterwegs erledigen |
| Fachadministration | wie Sachbearbeitung, aber ohne Außendienst-Pakete (Eingang ja); dazu endgültig löschen, Stammdaten, Vorlagen, Textbausteine und Ansichten pflegen, eigene Auswertungen, Excel-Import und Dokumentenordner, Vorgangsjournal und Integritätsprüfung |
| Mandantenadministration | ansehen mit Bankverbindung, Exporte mit Personendaten, Vorgangsjournal; ALKIS-Import, Sicherung einspielen, Bestand ersetzen |
| Prüfung und Revision | ansehen mit Bankverbindung; Vorgangsjournal, Integritätsprüfung und Vorgangsauszüge |

Eine Person kann mehrere Rollen haben; die Rechte addieren sich. Ihre Rollen stehen auf der Startseite. Vergeben werden sie im Anmeldedienst Ihrer Kommune – fehlt Ihnen ein Recht, melden Sie sich bei der Verwaltung Ihrer Kommune.

## 3.24 Tastatur {#tastatur}

Alles ist ohne Maus bedienbar.

| Taste | Wirkung |
| --- | --- |
| `Tab` / `Umschalt+Tab` | zum nächsten / vorigen Bedienelement |
| `Strg+K` | Suche über alles |
| `F1` | Hilfe zur aktuellen Seite ein- und ausblenden – im Formular zum Bearbeiten, im Vertragstext oder bei den Dokumenten mit dem passenden Abschnitt |
| `Enter` oder `Leertaste` | Zeile in einer Liste öffnen, Knopf auslösen |
| `Enter` in einem Eingabefeld | Formular speichern |
| `Strg+S` | Vertragstext als Entwurf speichern |
| `Strg+Z` / `Strg+Y` | beim Zeichnen in der Karte: Schritt rückgängig / wiederholen |
| `Rücktaste`, `Esc` | beim Zeichnen: letzten Punkt zurücknehmen, Zeichnen abbrechen |
| `Enter` / `Umschalt`+`Enter` auf der Karte | beim Zeichnen: Punkt im Fadenkreuz setzen / Fläche bzw. Linie abschließen |
| `Pfeil links/rechts` | Reiter wechseln (Verträge, Auswertungen) |
| `Pfeil hoch/runter` | Treffer in der Suche wählen |
| `Esc` | Suche, Vorschau oder Hilfe schließen |

Beim ersten `Tab` erscheint **Zum Inhalt springen**. Damit überspringen Sie Kopf und Bereichsleiste.

## 3.25 Barrierefreiheit {#barrierefreiheit}

Die Anwendung soll für alle nutzbar sein und richtet sich nach der BITV 2.0 bzw. WCAG 2.1, Stufe AA:

- vollständig per Tastatur bedienbar, sichtbarer Fokus, „Zum Inhalt springen“;
- Überschriften, Bereiche und Tabellen für Bildschirmleser ausgezeichnet; Meldungen werden vorgelesen;
- Farbe nie allein als Träger einer Information (Karte: zusätzlich Linienart; Listen: Kennzeichen wie „Klon – prüfen“ oder „Priorität hoch“ als Text mit Symbol);
- Listen öffnen ihre Einträge über einen Link in der ersten Spalte – mit `Tab` erreichbar, mit Enter zu öffnen, auf Wunsch in einem neuen Browser-Tab; beim Öffnen springt der Fokus auf die Überschrift des Details, beim Schließen zurück zur Zeile;
- die Seitenleiste lässt sich einklappen (Knopf unten in der Leiste), z. B. am Tablet oder für eine große Karte;
- Vergrößern bis 200 % ohne Verlust von Inhalten; Trefferflächen mindestens 44 px auf Touchgeräten.

Jede neue Version wird automatisch mit axe-core geprüft. Stoßen Sie trotzdem auf eine Barriere, melden Sie sie bitte der Verwaltung Ihrer Kommune.

## 3.26 Was noch nicht geht {#grenzen}

Die Web-Anwendung deckt die Arbeit mit dem QGIS-Plugin ab und arbeitet mit einer eigenen Datenbank; den Bestand aus dem Plugin übernimmt die Administration einmalig. Diese Ausnahmen gibt es noch:

- **Sicherung bei Dokumenten im Dateisystem:** Liegen die Dokumente nicht in der Datenbank, sondern in einer Dokumentablage, gehen Sicherung und Wiederherstellung nur im Plugin (siehe [Sicherung](#sicherung)).
- **Ansichten als SQL:** Ansichten, die im Plugin als frei bearbeitetes SQL gespeichert sind, wendet das Web nicht an; hier werden Ansichten mit Regeln gepflegt (siehe [Ansichten](#ansichten)).
- **Benutzer und Rollen** verwaltet der Anmeldedienst der Kommune, nicht die Anwendung. Neue Kommunen und ein ALKIS-Neuaufbau mit Löschen aller Fachdaten gehen über die Kommandozeile des Servers.
- **PDF-Dokumente** (Lageplan, Kartenkopie, Statistikbericht) sind noch nicht für Bildschirmleser ausgezeichnet. Die Inhalte gibt es zusätzlich in der Anwendung bzw. als Tabelle (CSV, XLSX).
