# 4 Web-Anwendung: Technik

Die Web-Anwendung liegt im Repository Pachtverwaltung-Web. Sie besteht aus dem Server `pachtserver` (API und Worker), dem Client für den Browser und den Migrationen der Datenbank. Die Fachlogik kommt aus dem Kern (Kapitel 2), den das Repository als Submodul `kern/` einbindet.

Dieses Kapitel beschreibt Aufbau, Ablauf einer Anfrage, API, Schreiben, Karte, Live-Aktualisierung, Hintergrundaufgaben, Fachmodule, Datenhaltung, Client und Tests. Starten, Konfiguration, Images und Überwachung stehen in Kapitel 7. Anmeldung, Rollen, Rechte, Datenbankbenutzer und der Schutz hochgeladener Dateien stehen in Kapitel 8. Die Bedienung steht in Kapitel 3.

**Belege.** Alle Pfade in diesem Kapitel gelten im Repository Pachtverwaltung-Web (Kürzel W). Ein Modulname ohne Verzeichnis, zum Beispiel `live.py`, liegt in `server/pachtserver/`. Belege aus dem Kern tragen das Kürzel C.

**Mandant.** Ein Mandant ist eine Kommune mit eigener Datenbank. Jeder Mandant hat eine Kennung, zum Beispiel `musterstadt`. Die Kennung besteht aus Kleinbuchstaben, Ziffern und Bindestrichen und ist 2 bis 41 Zeichen lang (`mandanten.py`, `KENNUNG`).

## 4.1 Aufbau

### Verzeichnisse

| Verzeichnis | Inhalt |
| --- | --- |
| `server/pachtserver/` | Python-Paket des Servers: API, Worker, Migrationslauf, Verwaltungsbefehle |
| `server/migrationen/` | nummerierte Migrationen der Mandanten-Datenbanken |
| `server/tests/` | Server-Tests mit Testdaten (`daten/`) und Referenzbildern (`referenz/`) |
| `server/lasttest/` | Lasttest mit erzeugtem Bestand |
| `client/src/` | Quelltext der Oberfläche |
| `client/public/` | Manifest, Service Worker und Symbole der installierbaren App |
| `client/e2e/` | Oberflächentests im Browser |
| `kern/` | Submodul Pachtverwaltung-Core mit dem Paket `pachtkern` |
| `deploy/` | Compose- und Betriebsdateien (Kapitel 7) |
| `scripts/` | Hilfsskripte für Testdaten und Abnahmemessungen |

### Bausteine

| Baustein | Aufgabe | Start | Beleg |
| --- | --- | --- | --- |
| API | nimmt Anfragen an, wählt die Datenbank des Mandanten und führt jede Anfrage als eine Transaktion aus. Sie läuft mit mehreren Prozessen. | `uvicorn pachtserver.main:app` | `main.py` |
| Worker | führt Hintergrundaufgaben aus und erledigt wiederkehrende Arbeiten je Mandant | `python -m pachtserver.worker` | `worker.py` |
| Einrichtung | legt Steuerdatenbank, technische Benutzer und Mandanten an und spielt Migrationen ein | `python -m pachtserver.verwaltung …`, `python -m pachtserver.migration …` | `verwaltung.py`, `migration.py` |
| Client | Oberfläche im Browser, auf Tablets als installierbare App | Build mit `npm run build`, Auslieferung durch nginx | `client/package.json` |

API, Worker und Einrichtung nutzen dasselbe Python-Paket. Der Client spricht nur über die API mit dem Server.

### Eingesetzte Technik

| Teil | Technik | Version | Zweck |
| --- | --- | --- | --- |
| Server | Python | ab 3.12 | Laufzeit |
| Server | FastAPI | 0.165.0 | API |
| Server | uvicorn | 0.55.0 | HTTP-Server der API |
| Server | psycopg2-binary | 2.9.13 | Zugriff auf PostgreSQL |
| Server | WeasyPrint | 70.0 | PDF-Satz für Vertragstext, Lageplan, Vorgangsauszug und Statistikbericht |
| Server | pypdfium2 | 5.15.2 | Textebene und Seitenbilder von PDF-Dateien |
| Server | Shapely | 2.0.6 | Geometrie für Lageplan und Kartenkopie |
| Server | Pillow | 13.0.0 | Kartenkacheln, Lageplan als PNG, Textmaße |
| Server | numpy | 2.1.2 | Texterkennung der Fachdienste |
| Server | PyJWT mit `crypto` | 2.15.1 | Prüfung der Zugriffstoken |
| Server | cryptography | 51.0.0 | Pächter-Paket, Prüfschlüssel des Lasttests |
| Server | pyshp | 2.3.1 | Shape-Dateien der räumlichen Abfrage |
| Server | openpyxl | 3.1.5 | Export als XLSX |
| Server | prometheus-client | 0.26.0 | Betriebskennzahlen |
| Server, nur Tests | pytest, httpx | 9.2.0, 0.29.0 | Server-Tests |
| Client | React, React DOM | 18.3.1 | Oberfläche |
| Client | TypeScript | 5.6.2 | Sprache |
| Client | Vite mit `@vitejs/plugin-react` | 6.4.6, 4.7.0 | Entwicklungsserver und Build |
| Client | OpenLayers (`ol`) | 10.2.1 | Karte |
| Client | proj4 | 2.12.1 | Koordinatensystem EPSG:25832 im Browser |
| Client | TipTap (`@tiptap/*`) | 2.27.3 | Editor des Vertragstexts |
| Client | oidc-client-ts | 3.1.0 | Anmeldung im Browser |
| Client | lucide-react | 0.453.0 | Symbole |

Belege: `server/pyproject.toml`, `client/package.json`. Die Version der Web-Anwendung steht in `server/pachtserver/__init__.py` (1.3.1).

Alle `@tiptap/*`-Pakete sind in `client/package.json` unter `overrides` auf dieselbe Version festgelegt. So zieht kein Unterpaket eine andere Fassung nach.

### Module des Servers

| Gruppe | Module | Aufgabe |
| --- | --- | --- |
| Grundgerüst | `main.py`, `config.py`, `mandanten.py`, `transaktion.py`, `anmeldung.py`, `rechte.py`, `protokoll.py`, `kennzahlen.py` | Anwendung mit allen Routen, Konfiguration, Mandanten und Verbindungspools, Transaktion je Anfrage, Anmeldung und Rechte, Protokoll, Betriebskennzahlen |
| Schreiben und Listen | `schreiben.py`, `listen.py`, `einstellungen.py`, `rumpf.py`, `live.py` | Konfliktschutz, seitenweise Listen, persönliche Einstellungen, Datei als Rumpf, Live-Aktualisierung |
| Hintergrund | `auftraege.py`, `worker.py`, `zwischenablage.py` | Warteschlange, Ausführung, Dateien der Hintergrundaufgaben |
| Datenbankpflege | `migration.py`, `verwaltung.py` | Migrationen, Einrichtung |
| Verträge und Pächter | `vertraege.py`, `vertrag_aktionen.py`, `paechter.py`, `doubletten.py`, `paechter_paket.py`, `bankdaten.py`, `suche.py` | Listen, Details, Pflege, Kopieren, Zusammenführen, Doubletten, Pächter-Paket, globale Suche |
| Flächen | `pachtflaechen.py`, `geometrie.py`, `gliederung.py`, `gliederung_pruefung.py`, `flurstuecke.py`, `fortfuehrungen.py`, `raeumliche_abfrage.py` | Pachtflächen, Kartenbearbeitung, Flurstücksgliederung, Flurstücke, ALKIS-Fortführung, räumliche Abfrage |
| Karte und Druck | `karte.py`, `kartendienste.py`, `ansichten.py`, `lageplan.py`, `kartenkopie.py`, `serien_lageplaene.py`, `pdf_satz.py` | Vektorkacheln, Kartendienste, Filtervorlagen (in der Oberfläche Ansichten), Lageplan, Kartenkopie, PDF-Erzeugung |
| Dokumente | `dokumente.py`, `ablage_pfade.py`, `dateipruefung.py`, `vertragsscan.py`, `dokumentenordner.py`, `dokumentpruefung.py` | Ablage, Pfadzuordnung, Prüfung hochgeladener Dateien, Vertragsscan, Dokumentenordner, Dokumentprüfung |
| Vertragstext | `vertragstext.py`, `vertragstext_format.py`, `vertragstext_druck.py` | Entwurf, Web-Format, Satz als PDF und ODT |
| Aufgaben, Vorgänge, Statistik | `aufgaben.py`, `vorgaenge.py`, `zugriffsprotokoll.py`, `statistik.py`, `statistik_bericht.py`, `statistik_karte.py` | Aufgaben, Vorgänge und Vorgangsjournal, Zugriffsprotokoll, Auswertungen, Bericht, Kartenthemen |
| Bestand und Stammdaten | `stammdaten.py`, `sicherung.py`, `excel_import.py`, `alkis_import.py` | Stammdaten, GeoPackage-Sicherung, Importe |
| Außendienst | `aussendienst.py` | Außendienst-Aufträge, Pakete, Erfassungen |

Die Module der Fachgebiete sind dünne Schichten über den Fachdiensten des Kerns. Was im Plugin QGIS braucht, hat die Web-Anwendung selbst: Lageplan, Kartenkopie, Satz des Vertragstexts, räumliche Abfrage und Teilflächen-Geometrie rechnen mit Shapely, PostGIS und WeasyPrint.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.2 Eine Anfrage

Jede fachliche Anfrage durchläuft dieselben Schritte.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant S as Steuerdatenbank
    participant M as Datenbank des Mandanten

    B->>A: Anfrage /api/m/{mandant}/…
    A->>S: Mandant nachschlagen (zwischengespeichert)
    A->>A: Zugriffstoken und Recht prüfen
    A->>A: Datei aus dem Rumpf lesen (nur bei Uploads)
    A->>M: Verbindung aus dem Pool, Transaktion beginnen
    A->>M: Bearbeiter, Quelle, Begründung setzen
    A->>M: Fachdienst arbeitet, je Block ein Savepoint
    alt kein Fehler
        A->>M: COMMIT
        A->>A: Arbeiten nach dem Commit, zum Beispiel Dateien löschen
        A-->>B: Antwort
    else Fehler
        A->>M: ROLLBACK
        A-->>B: Fehlerantwort
    end
```

### Mandantenwahl

Der Mandant steht im Pfad: `/api/m/{mandant}/…`. Die API liest die aktiven Mandanten aus der Tabelle `mandant` der Steuerdatenbank und hält die Liste 30 Sekunden vor. Fehlt eine Kennung in der Liste und ist die Liste älter als 2 Sekunden, liest die API sofort neu. So ist ein eben angelegter Mandant gleich erreichbar. Eine unbekannte Kennung ergibt 404 (`mandanten.py`, `Mandantenverzeichnis`).

### Verbindungspool

| Eigenschaft | Wert | Beleg |
| --- | --- | --- |
| Pools | einer je Mandant und API-Prozess | `mandanten.py`, `Mandantenverzeichnis.pool` |
| Größe | höchstens 10 Verbindungen, keine Mindestzahl | `mandanten.py`, `max_verbindungen` |
| Alle Verbindungen belegt | Die Anfrage wartet bis zu 10 Sekunden. Danach antwortet die API mit 503 „Die Datenbank ist ausgelastet“ und dem Kopf `Retry-After: 5`. | `mandanten.py`, `WartenderPool`; `main.py` |
| Verbindungsdaten geändert | Der Pool des Mandanten wird geschlossen und mit den aktuellen Daten geöffnet. | `mandanten.py`, `Mandantenverzeichnis.pool` |
| Zeitlimit beim Verbinden | 5 Sekunden | `mandanten.py` |

Mit welchem Datenbankbenutzer sich die API verbindet, steht in Kapitel 8.

### Eine Anfrage ist eine Transaktion

Die Abhängigkeit `db` in `main.py` öffnet für jede Anfrage genau eine Transaktion (`transaktion.py`, Funktion `transaktion`). Es gelten diese Regeln:

- Die Transaktion wird bestätigt, **bevor** die Antwort gesendet wird. Ein Erfolg beim Client bedeutet deshalb: Die Daten sind gespeichert.
- Jeder `get_cursor`-Block der Fachdienste läuft in einem Savepoint. Ein Fehler nimmt nur diesen Block zurück. Die Transaktion bleibt nutzbar.
- Ein Fehler, der die Anfrage beendet, verwirft die ganze Transaktion.
- Arbeiten außerhalb der Datenbank meldet der Code mit `db.nach_commit(…)` an. Sie laufen erst nach erfolgreichem Commit, zum Beispiel das Löschen von Dateien der Dateiablage. Bei einem Rollback bleibt alles, wie es war. Ein Fehler in diesen Arbeiten ändert die Antwort nicht und steht im Protokoll.
- Eine hochgeladene Datei liest die API vollständig, bevor sie eine Verbindung aus dem Pool nimmt. Ein langsamer Upload belegt so keine Verbindung.

Die Klasse `TransaktionsDB` bietet den Fachdiensten des Kerns dieselbe Schnittstelle wie der `DatabaseManager` des Kerns:

| Element | Bedeutung |
| --- | --- |
| `get_cursor()` | Cursor auf der Transaktion der Anfrage, in einem eigenen Savepoint |
| `sitzung(grund, quelle)` | Begründung und Quelle für die Änderungen in einem Block; innere Blöcke gehen vor |
| `config` | Verbindungsdaten der Mandanten-Datenbank |
| `benutzer` | angemeldete Person mit Kennung, Name und Rollen |
| `grund` | Begründung der Anfrage |
| `nach_commit(aufgabe)` | Arbeit, die erst nach dem Commit läuft |
| `neuer_geschaeftsvorfall()` | Kennung für einen Geschäftsvorfall über mehrere Anfragen |

### Bearbeiter, Quelle, Begründung, Geschäftsvorfall

Die API setzt vier Sitzungsvariablen mit `set_config(…, true)`. Sie gelten nur für die laufende Transaktion. In einer Verbindung aus dem Pool bleibt deshalb nichts für die nächste Anfrage zurück. Die Trigger der Vorgänge lesen diese Werte (Kapitel 2, Abschnitt 2.5).

| Variable | Wert | Herkunft |
| --- | --- | --- |
| `pacht.bearbeiter` | „Name (Kennung)“ der angemeldeten Person; nur die Kennung, wenn kein Name bekannt ist | Zugriffstoken |
| `pacht.quelle` | `Web` | fest in `main.py` |
| `pacht.aenderungsgrund` | Begründung | Kopf `X-Pacht-Begruendung` |
| `pacht.geschaeftsvorfall` | negative Kennung oder leer | Kopf `X-Pacht-Geschaeftsvorfall` |

Zusätzlich setzt die API `application_name` auf „Pachtverwaltung Web“.

Die Quelle zeigt in den Vorgängen, woher eine Änderung kommt:

| Quelle | Wann |
| --- | --- |
| `Web` | Anfrage der Oberfläche |
| `Web – <Name>` | Ein Fachdienst setzt eine eigene Quelle, zum Beispiel „Pächter löschen“. Die API stellt „Web – “ davor. So bleibt die Herkunft sichtbar, und die Begründungspflicht für Web-Quellen greift. |
| `Web-Hintergrund` | Hintergrundaufgabe im Worker; mit eigener Quelle des Fachdienstes `Web-Hintergrund – <Name>`, zum Beispiel „Web-Hintergrund – Excel-Import“ |
| `Web-Außendienst (offline)` | Abgleich von Erfassungen aus dem Außendienst |

Belege: `transaktion.py`, `worker.py` (`QUELLE`), `aussendienst.py` (`QUELLE_OFFLINE`).

### Fehler- und Statuscodes

Fehlerantworten sind JSON mit dem Feld `detail`. Der Text ist für Anwender geschrieben.

| Status | Bedeutung | Zusätzliche Felder | Beleg |
| --- | --- | --- | --- |
| 200 | Erfolg | | |
| 201 | Datensatz angelegt | | `main.py`, `status_code=201` |
| 202 | Hintergrundaufgabe angenommen; die Antwort ist die Hintergrundaufgabe | | `main.py`, `status_code=202` |
| 204 | Erfolg ohne Inhalt (Außendienst-Auftrag erledigt) | | `main.py` |
| 400 | ungültiger Parameter: Seite, Seitengröße, Sortierspalte, Filter, Schlüssel einer Einstellung, Kennung des Geschäftsvorfalls, unbekannte Auftragsart oder unbekannter Parameter einer Hintergrundaufgabe | | `listen.py`, `main.py` |
| 401 | Zugriffstoken fehlt oder ist ungültig | Kopf `WWW-Authenticate: Bearer` | `main.py`, `aktueller_benutzer` |
| 403 | Das Recht fehlt. Der Text nennt das Recht. | | `main.py`, `braucht` |
| 404 | Mandant, Datensatz, Hintergrundaufgabe oder Kachel nicht gefunden | | `main.py` |
| 409 | Konflikt beim Speichern (Abschnitt 4.4) oder Zustand passt nicht, zum Beispiel: Analyse läuft noch, laufende Hintergrundaufgabe lässt sich nicht ausblenden | bei Konflikt `konflikt`, `version`, `konflikte`, `aktuell` | `main.py`, `schreiben.py` |
| 413 | Datei oder Einstellung zu groß | | `rumpf.py`, `main.py` |
| 422 | fachlich unzulässig oder Begründung fehlt | bei fehlender Begründung `begruendung_noetig`, `aktion`, `aktion_text` | `main.py`, `schreiben.py` |
| 500 | Datenbankfehler oder unerwarteter Fehler; der Text nennt die Kennung der Anfrage | `anfrage` | `main.py` |
| 503 | Datenbank ausgelastet (mit `Retry-After: 5`), keine Steuerdatenbank oder kein Anmeldedienst eingerichtet, Anmeldebereich nicht eindeutig, eigene SQL-Auswertungen nicht eingerichtet | | `main.py`, `statistik.py` |

Die Ausnahmen `schreiben.Konflikt`, `schreiben.Unzulaessig`, `paechter.BegruendungFehlt`, `mandanten.Ausgelastet` und `psycopg2.Error` wandelt `main.py` an einer Stelle in diese Antworten um. Ein Modul löst die Ausnahme aus und baut keine eigene Fehlerantwort.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.3 API

### Konventionen

| Thema | Regel | Beleg |
| --- | --- | --- |
| Präfix | Alle fachlichen Endpunkte liegen unter `/api/m/{mandant}`. Ohne Mandant gibt es nur `/api/gesundheit`, `/api/bereit`, `/api/mandanten` und `/metrics`. | `main.py` |
| Format | Anfragen und Antworten sind JSON. Dateien kommen als Rumpf der Anfrage und gehen als Rumpf der Antwort. | `main.py` |
| Anmeldung | Kopf `Authorization: Bearer <Zugriffstoken>` (Kapitel 8) | `main.py`, `aktueller_benutzer` |
| Rechte | Jeder Endpunkt unter `/api/m/{mandant}` außer `/anmeldung` und `/ich` verlangt ein Recht. Die Namen der Rechte stehen in den Tabellen unten, ihre Bedeutung und die Zuordnung zu Rollen in Kapitel 8. | `main.py`, `braucht`, `braucht_eines`; `rechte.py` |
| Vertragsnummer im Pfad | `{nummer}` darf Schrägstriche enthalten. | `main.py`, `{nummer:path}` |
| Eigene Daten | Hintergrundaufgaben, Dateien der Server-Zwischenablage und persönliche Einstellungen sieht nur die Person, die sie angelegt hat. | `auftraege.py`, `zwischenablage.py`, `einstellungen.py` |
| Schnittstellenbeschreibung | `/docs`, `/redoc` und `/openapi.json` gibt es nur in den Umgebungen `entwicklung` und `test`. | `main.py`, `create_app` |
| Version | Die Pfade tragen keine Versionsnummer. Die Version der Anwendung liefert `GET /info`. | `main.py` |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Regel, wie die API bei Änderungen abwärtskompatibel bleibt und wie Abkündigungen angekündigt werden.

### Köpfe

| Kopf | Richtung | Inhalt | Beleg |
| --- | --- | --- | --- |
| `X-Pacht-Begruendung` | Anfrage | Begründung der Änderung, URL-kodiert, weil Kopfzeilen nur ISO-8859-1 erlauben | `main.py`, `db` |
| `X-Pacht-Geschaeftsvorfall` | Anfrage | negative Kennung aus `POST /geschaeftsvorfall`; ein anderer Wert ergibt 400 | `main.py`, `db` |
| `X-Pacht-Fehlend` | Antwort | fehlende Angaben in einer Vertragstext-Vorschau (Platzhalter ohne Wert), kommagetrennt und URL-kodiert | `main.py`, `_datei` |
| `X-Pacht-Hinweis` | Antwort | Hinweise zu einer erzeugten Datei, zum Beispiel „Kartendienst antwortet nicht“, zeilenweise und URL-kodiert | `main.py`, `_datei` |
| `X-Request-ID` | beide | Kennung der Anfrage (Kapitel 7) | `protokoll.py` |

Dateien in der Antwort tragen `Content-Disposition` mit dem Dateinamen, `X-Content-Type-Options: nosniff` und `Cache-Control: private, no-store` (`main.py`, `_datei`).

### Listen

Alle Listen kommen seitenweise und sind gleich aufgebaut (`listen.py`).

| Parameter | Bedeutung | Vorgabe |
| --- | --- | --- |
| `seite` | Seitennummer ab 1 | 1 |
| `groesse` | Zeilen je Seite, 1 bis 500 | 50 |
| `sortierung` | Spaltenname; ein vorangestelltes `-` sortiert absteigend | je Liste |

Dazu kommen Suche und Filter der jeweiligen Liste. Die Antwort hat immer diese Form:

```json
{"eintraege": [], "gesamt": 0, "seite": 1, "groesse": 50, "seiten": 1, "sortierung": "name"}
```

Sortierregeln:

- Texte werden nach DIN 5007 verglichen, Nummern natürlich: „PV-2“ steht vor „PV-10“.
- Leere Werte stehen immer am Ende, auch bei absteigender Sortierung.
- Eine Spalte, die die Liste nicht kennt, ergibt 400.
- In der Vertragsliste folgt die Sortierung `standard` der Einstellung `vertraege.sortierung` (nach Pächter oder nach Vertragsnummer).

Parameter der einzelnen Listen:

| Liste | Parameter | Werte | Beleg |
| --- | --- | --- | --- |
| Verträge | `suche` | Suchtext | `vertraege.py` |
| Verträge | `status` | `AKTIV`, `ENTWURF`, `GEKUENDIGT`, `ABGELAUFEN`, `RUHEND` | `vertraege.py`, `STATUS` |
| Verträge | `filter` | `alle`, `mit_dokumenten`, `ohne_dokumente`, `ohne_scan`, `ohne_lageplan`, `ohne_vertragstext`, `aufgabe_faellig`, `klon`, `fortfuehrung` | `vertraege.py`, `FILTER` |
| Verträge | `ansicht` | ID einer Filtervorlage (Abschnitt 4.5) | `ansichten.py` |
| Verträge | `raum` | Kurzform einer räumlichen Abfrage (Abschnitt 4.8) | `raeumliche_abfrage.py` |
| Verträge | `sortierung` | `standard`, `vertragsnummer`, `paechter_name`, `status`, `vertragsart`, `pachtbeginn`, `pachtende`, `gesamt_flaeche_ha`, `jahrespacht_eur`, `anzahl_lose`, `aktenzeichen`, `aufgaben_faellig` | `vertraege.py`, `SPALTEN` |
| Pächter | `suche` | alle Wörter in Name, Vorname, Nummer, Ort, PLZ, Straße, Betriebsnummer, E-Mail, Telefon. Umlaute und Groß- und Kleinschreibung spielen keine Rolle. | `paechter.py`, `SUCHFELDER` |
| Pächter | `filter` | `aktiv` (Vorgabe), `ohne_vertrag`, `inaktiv`, `alle` | `paechter.py`, `FILTER` |
| Pächter | `ansicht` | ID einer Filtervorlage | `ansichten.py` |
| Pächter | `sortierung` | `name`, `partei_nr`, `ort`, `rolle`, `vertraege_anzahl`, `aktiv`, `betriebsnummer_lw` | `paechter.py`, `SPALTEN` |
| Aufgaben | `ansicht` | `faellig` (Vorgabe), `meine`, `offen`, `abgeschlossen` | `aufgaben.py`, `ANSICHTEN` |
| Aufgaben | `suche` | Suchtext | `aufgaben.py` |
| Aufgaben | `sortierung` | `faellig`, `titel`, `zustaendig`, `status`, `prioritaet`, `vertragsnummer`, `kategorie`, `erledigt_am` | `aufgaben.py`, `SPALTEN` |
| Vorgangsjournal | `von`, `bis`, `objekt_art`, `sicht`, `aktion`, `akteur`, `quelle`, `suche` | Filter; keine wählbare Sortierung | `vorgaenge.py` |
| Zugriffsprotokoll | `von`, `bis`, `aktion`, `kennung`, `objekt_art`, `schluessel` | Filter; neueste Einträge zuerst | `zugriffsprotokoll.py` |

Die Auswahlwerte liefern die Endpunkte `/vertraege-filter`, `/paechter-filter`, `/aufgaben-ansichten` und `/journal-filter`.

### Dateien hochladen

Eine Datei kommt als Rumpf der Anfrage, nicht als Formular. Weitere Angaben wie `dateiname` stehen als Parameter in der Adresse. Es gelten diese Regeln (`rumpf.py`):

- Die Abhängigkeit `rumpf.bis(mb)` liest den Rumpf als Datenstrom mit harter Obergrenze. Sie zählt, was ankommt.
- Ist der Rumpf größer, antwortet die API mit 413 und liest den Rest nicht. Das gilt auch bei Chunked-Encoding.
- Die Endpunkte sind synchron und laufen im Thread-Pool. Das Verarbeiten einer Datei blockiert so die Ereignisschleife nicht.

| Endpunkt | Obergrenze | Beleg |
| --- | --- | --- |
| `POST /vertraege/{nummer}/dokumente`, `POST /vertragsscan`, `POST /dokumentenordner/stapel/{stapel}/datei` | Variable `PACHT_DOKUMENT_MAX_MB`, Vorgabe 100 MB. Danach gilt die Höchstgröße des Mandanten aus den Stammdaten. | `rumpf.py`, `DOKUMENT_OBERGRENZE_MB` |
| `POST /dokumentenordner/stapel/{stapel}/zip` | Variable `PACHT_ORDNER_ZIP_MAX_MB`, Vorgabe 1.000 MB. Danach gilt: das 20-Fache der Höchstgröße eines Dokuments, mindestens 200 MB. | `rumpf.py`, `main.py` |
| `POST /sicherung/pruefen` | Variable `PACHT_SICHERUNG_MAX_MB`, Vorgabe 500 MB | `sicherung.py`, `MAX_MB` |
| `POST /import/alkis/datei` | Variable `PACHT_NAS_MAX_MB`, Vorgabe 500 MB | `alkis_import.py`, `MAX_MB` |
| `POST /import/excel/datei` | 50 MB | `excel_import.py`, `MAX_MB` |
| `POST /raum/datei` | 50 MB | `raeumliche_abfrage.py`, `MAX_MB` |
| `PUT /aussendienst/erfassungen/{kennung}/fotos/{foto_kennung}` | 15 MB | `aussendienst.py`, `MAX_FOTO_BYTE` |
| `POST /stammdaten/lageplan/logo` | 1 MB | C / `pachtkern/lageplan_daten.py`, `LOGO_MAX_BYTES` |

Jede hochgeladene Datei durchläuft vor der Ablage die Dateiprüfung (`dateipruefung.py`, Kapitel 8). Hinweise der Prüfung stehen in der Antwort im Feld `pruefhinweise`.

### Endpunkte im Überblick

Die API hat 314 Routen. Alle stehen in `server/pachtserver/main.py`. Die folgenden Tabellen führen jede Route genau einmal auf, geordnet nach Fachgebiet. Ab der zweiten Tabelle sind die Pfade ohne das Präfix `/api/m/{mandant}` geschrieben.

| Fachgebiet | Routen |
| --- | --- |
| Dienst, Anmeldung und Sitzung | 15 |
| Verträge | 19 |
| Pächter | 18 |
| Pachtflächen, Gliederung und ALKIS-Fortführung | 34 |
| Flurstücke, Karte und Filtervorlagen | 17 |
| Räumliche Abfrage | 12 |
| Dokumente | 30 |
| Vertragstext | 28 |
| Lageplan, Kartenkopie und Serien-Lagepläne | 11 |
| Aufgaben | 13 |
| Vorgänge und Protokolle | 9 |
| Auswertungen | 22 |
| Stammdaten | 42 |
| Bestand: GeoPackage-Sicherung und Importe | 13 |
| Außendienst | 22 |
| Hintergrundaufgaben | 9 |
| **Summe** | **314** |

Zur Spalte „Recht“:

- Ein Name wie `lesen` heißt: Die angemeldete Person braucht dieses Recht.
- „`a` oder `b`“ heißt: Eines der beiden Rechte genügt. „`a` und `b`“ heißt: Beide sind nötig.
- „angemeldet“ heißt: Ein gültiges Zugriffstoken genügt.
- „–“ heißt: Der Endpunkt ist ohne Anmeldung erreichbar.

In der Spalte „Zweck“ steht der Statuscode nur, wenn er von 200 abweicht. Geschweifte Klammern mit Feldnamen zeigen den JSON-Rumpf der Anfrage.

### Endpunkte: Dienst, Anmeldung und Sitzung

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/api/gesundheit` | Lebt der Dienst? Immer 200. Version und Umgebung nur in den Umgebungen `entwicklung` und `test`. | – |
| GET | `/metrics` | Betriebskennzahlen im Textformat von Prometheus (Kapitel 7) | – (optional eigenes Token, Kapitel 7) |
| GET | `/api/bereit` | Ist die Steuerdatenbank erreichbar? Sonst 503, ohne Einzelheiten des Fehlers. | – |
| GET | `/api/mandanten` | Mandanten zur Auswahl: Kennung und Name, keine Verbindungsdaten | – |
| GET | `/api/m/{mandant}/anmeldung` | Angaben für die Anmeldung im Browser: `authority` (Aussteller) und `client_id` | – |
| GET | `/api/m/{mandant}/ich` | angemeldete Person mit Kennung, Name, Rollen und Rechten | angemeldet |
| GET | `/api/m/{mandant}/bereit` | Datenbank des Mandanten erreichbar, Schema vorhanden; zeigt den Bearbeiter der Transaktion | `lesen` |
| GET | `/api/m/{mandant}/info` | Systemangaben: Version der Web-Anwendung und des Kerns, Kommune, PostgreSQL, PostGIS, letzte Migration, Quellenvermerke der Kartendienste | `lesen` |
| GET | `/api/m/{mandant}/suche` | globale Suche (Parameter `text`, ab 2 Zeichen): je Gruppe die besten 6 Treffer und die Zahl weiterer | `lesen` |
| GET | `/api/m/{mandant}/aenderungen` | Live-Aktualisierung als Server-Sent Events (Abschnitt 4.6) | `lesen` |
| POST | `/api/m/{mandant}/geschaeftsvorfall` | neue Kennung für einen Geschäftsvorfall (Abschnitt 4.4) | `bearbeiten` |
| POST | `/api/m/{mandant}/bearbeitung` | „wird gerade bearbeitet“ melden: `objekt_art`, `schluessel`, `aktiv` (Abschnitt 4.4) | `bearbeiten` |
| GET | `/api/m/{mandant}/einstellungen/{schluessel}` | persönliche Einstellung der angemeldeten Person lesen | `lesen` |
| PUT | `/api/m/{mandant}/einstellungen/{schluessel}` | persönliche Einstellung speichern (`{wert}`), höchstens 20.000 Zeichen als JSON, sonst 413 | `lesen` |
| DELETE | `/api/m/{mandant}/einstellungen/{schluessel}` | persönliche Einstellung löschen, zum Beispiel einen Entwurf | `lesen` |

### Endpunkte: Verträge

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/vertraege` | Vertragsliste seitenweise mit `suche`, `status`, `filter`, `ansicht` und `raum` | `lesen` |
| GET | `/vertraege-filter` | Auswahlwerte der Vertragsliste: Status, Zusatzfilter, Sortierspalten | `lesen` |
| GET | `/vertraege/{nummer}` | Vertrag (aktuelle Version) mit `flaechenhinweise` (Doppelverpachtung und Befunde der Gliederung) | `lesen` |
| GET | `/vertraege/{nummer}/pachtflaechen` | Pachtflächen des Vertrags | `lesen` |
| GET | `/vertraege/{nummer}/dokumente` | Dokumente des Vertrags, ohne Inhalt und Ablagepfad | `lesen` |
| GET | `/vertraege/{nummer}/aufgaben` | Aufgaben des Vertrags; `erledigte=true` zeigt auch erledigte | `lesen` |
| GET | `/vertraege/{nummer}/vorgang` | Vorgang des Vertrags; `bearbeitung=true` zeigt die Sicht der Bearbeitung | `lesen` |
| GET | `/vertraege/{nummer}/ausdehnung` | Ausdehnung der aktiven Pachtflächen in EPSG:25832 | `lesen` |
| GET | `/vertrag-neu` | Vorschläge für Vertragsnummer und Laufzeit, Auswahlwerte des Formulars | `bearbeiten` |
| POST | `/vertraege` | Vertrag anlegen (201) | `bearbeiten` |
| PATCH | `/vertraege/{nummer}` | Kopfdaten ändern mit `{version, aenderungen, basis}` (Abschnitt 4.4) | `bearbeiten` |
| POST | `/vertraege-loeschen/pruefen` | je Vertrag die Hindernisse (Pachtflächen, Dokumente, Nachträge) und was mit ihm entfällt | `endgueltig_loeschen` |
| POST | `/vertraege-loeschen` | Verträge löschen, mit Begründung und Eintrag im Löschprotokoll; nichts wird gelöscht, wenn einer nicht löschbar ist | `endgueltig_loeschen` |
| GET | `/vertrag-kopie` | Vorgaben für Kopie und Vervielfältigung (`nummer`, `anzahl`): Felder, Pachtflächen, Dokumente, Nummern | `bearbeiten` |
| POST | `/vertrag-kopie` | Vertrag kopieren (ein neuer Vertrag) oder vervielfältigen (mehrere, ohne Pachtflächen) (201) | `bearbeiten` |
| POST | `/vertrag-klon` | Kennzeichen „Klon – noch zu prüfen“ abschließen oder wieder setzen | `bearbeiten` |
| GET | `/vertrag-zusammenfuehren` | Verträge desselben Pächters zur Auswahl für das Zusammenführen | `endgueltig_loeschen` |
| POST | `/vertrag-zusammenfuehren/pruefen` | Zusammenführen prüfen (`ziel`, `quellen`) | `endgueltig_loeschen` |
| POST | `/vertrag-zusammenfuehren` | Quellverträge in den Zielvertrag überführen und löschen, in einer Transaktion | `endgueltig_loeschen` |

### Endpunkte: Pächter

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/paechter` | Pächterliste seitenweise mit `suche`, `filter` und `ansicht`; ohne Bankverbindung | `lesen` |
| GET | `/paechter-filter` | Auswahlwerte der Pächterliste: Filter, Sortierspalten | `lesen` |
| GET | `/paechter/{partei_id}` | Pächter mit Verträgen (aktuelle Versionen), Summen und Fläche je Nutzungsart | `lesen` |
| GET | `/paechter-neu` | Vorschlag der Partei-Nr. und Auswahl der Rollen | `bearbeiten` |
| POST | `/paechter-pruefen` | mögliche Doubletten zu den eingegebenen Angaben, vor dem Anlegen | `bearbeiten` |
| POST | `/paechter` | Pächter anlegen (201) | `bearbeiten` |
| PATCH | `/paechter/{partei_id}` | Angaben ändern mit `{version, aenderungen, basis}` (Abschnitt 4.4) | `bearbeiten` |
| POST | `/paechter-bezuege` | Bezüge je Pächter vor dem Entfernen: Verträge, Bewirtschafter-Angaben, Aufgabenlisten | `bearbeiten` |
| POST | `/paechter-entfernen/{aktion}` | `{aktion}` = `deaktivieren`, `reaktivieren` oder `loeschen`; nur für Pächter ohne Vertrag | `bearbeiten`; für `loeschen` zusätzlich `endgueltig_loeschen` |
| GET | `/doubletten` | Arbeitsliste der Doubletten aus dem jüngsten Suchlauf (Hintergrundaufgabe `paechter_doubletten`), laufend bereinigt | `bearbeiten` |
| POST | `/doubletten/vergleich` | Vergleich der gewählten Pächter mit Vorschlag für Ziel und Werte | `bearbeiten` |
| POST | `/doubletten/vorschau` | Folgen einer Vereinigung (`ziel`, `quellen`) | `bearbeiten` |
| POST | `/doubletten/keine` | zwei Pächter als „keine Doublette“ markieren | `bearbeiten` |
| POST | `/doubletten/vereinigen` | Quell-Pächter in den Ziel-Pächter vereinigen; Quellen löschen oder deaktivieren | `bearbeiten`; für das Löschen der Quellen zusätzlich `endgueltig_loeschen` |
| GET | `/paechter-paket/vorgaben` | Vorgaben des Pächter-Pakets: Pächter mit Vertrag, E-Mail-Adresse hinterlegt, Versand möglich | `personendaten_exportieren` |
| POST | `/paechter-paket` | Pächter-Pakete beauftragen: `{ids, gemeinsam, passwort, versand}` (202, Hintergrundaufgabe `paechter_paket`) | `personendaten_exportieren` |
| GET | `/paechter-paket/{auftrag_id}/{teil}` | Ergebnis der Hintergrundaufgabe: `{teil}` = `pakete` (ZIP) oder `passwoerter` (CSV); nur für die Person, die die Hintergrundaufgabe gestartet hat | `personendaten_exportieren` |
| PUT | `/dokumente/{dokument_id}/fuer-paechter` | Dokument für das Pächter-Paket freigeben: `{freigegeben}` | `bearbeiten` |

### Endpunkte: Pachtflächen, Gliederung und ALKIS-Fortführung

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/vertraege/{nummer}/pachtflaechen/vorgaben` | Vorgaben für eine neue Pachtfläche des Vertrags | `bearbeiten` |
| GET | `/flurstuecke-waehlbar` | Flurstücke für den Assistenten (gewählte zuerst), mit schon verpachteter Fläche und Nutzungsvorschlag | `bearbeiten` |
| POST | `/vertraege/{nummer}/pachtflaechen/vorschau` | Vorschau einer neuen Pachtfläche als Probelauf im Savepoint | `bearbeiten` |
| POST | `/vertraege/{nummer}/pachtflaechen` | Pachtfläche aus ganzen Flurstücken anlegen (201) | `bearbeiten` |
| GET | `/pachtflaechen/{pid}` | Pachtfläche zum Bearbeiten: Umriss, Version, freie Fläche, Angaben, Möglichkeiten, Revisions-Log | `bearbeiten` |
| POST | `/pachtflaechen/{pid}/zuschnitt` | Zuschnitt rechnen: `{art: frei\|abschneiden\|ausschneiden, punkte, klickpunkte \| gewaehlt}` | `bearbeiten` |
| PATCH | `/pachtflaechen/{pid}` | Umriss oder Angaben speichern: `{version, geometrie?, angaben?}`; 409 mit aktuellem Umriss und Angaben | `bearbeiten` |
| POST | `/pachtflaechen/status/vorschau` | Vorschau für Beenden, Reaktivieren oder Löschen: `{ids, aktion}` | `bearbeiten`; für `loeschen` zusätzlich `endgueltig_loeschen` |
| POST | `/pachtflaechen/status` | Pachtflächen beenden, reaktivieren oder löschen: `{ids, aktion, beendet_am, neue_pauschalpacht}` | `bearbeiten`; für `loeschen` zusätzlich `endgueltig_loeschen` |
| POST | `/pachtflaechen/verschmelzen/vorschau` | Vorschau für das Verschmelzen von Pachtflächen | `bearbeiten` |
| POST | `/pachtflaechen/verschmelzen` | Pachtflächen verschmelzen: `{ids, fuehrend_id, los_bezeichnung}` | `bearbeiten` |
| GET | `/pachtflaechen/{pid}/vertrag-wechsel` | Vorschau für den Wechsel einer Pachtfläche in den Vertrag `ziel` | `bearbeiten` |
| POST | `/pachtflaechen/{pid}/vertrag-wechsel` | Pachtfläche einem anderen Vertrag zuordnen: `{ziel, weiterverpachten_zum, pacht_neu}` | `bearbeiten` |
| GET | `/pachtflaechen/{pid}/nachbarn` | aktive Pachtflächen mit gemeinsamer Grenze (Geometrie, Version, gemeinsame Grenze) | `bearbeiten` |
| POST | `/pachtflaechen/{pid}/grenze/vorschau` | gemeinsame Grenze verschieben: Folgen für beide Flächen und Verträge als Probelauf | `bearbeiten` |
| POST | `/pachtflaechen/{pid}/grenze` | beide Flächen speichern, in einer Transaktion, mit `version` und `nachbar_version` | `bearbeiten` |
| GET | `/gliederung` | Gliederung eines oder mehrerer Flurstücke (`gml_ids` mit Komma): Lose, Teilflächen, Geometrien, Vorgaben für neue Lose | `lesen` |
| GET | `/gliederung/zusammenhang` | Grenzen die Flurstücke aneinander? Liefert je Flurstück die Gruppe und eine Meldung. | `lesen` |
| POST | `/gliederung/teile` | Teile aus Linien bilden: `{gml_ids, linien, mit_gliederung, flurstuecksgrenzen}` | `bearbeiten` |
| POST | `/gliederung/vorschau` | Vorschau des Aufteilens (`gml_ids`, `teile`) | `bearbeiten` |
| POST | `/gliederung/aufteilen` | Flurstücke aufteilen: `{gml_ids, teile, vorlage, pacht_neu, beendet_am}` | `bearbeiten` |
| PATCH | `/teilflaechen/{tid}` | Teilfläche umbenennen: `{bezeichnung, bemerkung}` | `bearbeiten` |
| POST | `/teilflaechen/{tid}/zuordnen` | Teilfläche einem Vertrag zuordnen: `{vertragsnummer, los_bezeichnung, vorlage}` | `bearbeiten` |
| POST | `/teilflaechen/zusammenlegen/vorschau` | Vorschau für das Zusammenlegen von Teilflächen | `bearbeiten` |
| POST | `/teilflaechen/zusammenlegen` | Teilflächen zusammenlegen | `bearbeiten` |
| GET | `/gliederung/befunde` | Arbeitsliste: Befunde des jüngsten Prüflaufs (Hintergrundaufgabe `gliederung_pruefen`), je Flurstück neu nachgesehen | `lesen` |
| POST | `/gliederung/reparieren` | Befunde reparieren: `{eintraege: [{gml, aktion}]}`, je Flurstück im eigenen Savepoint | `bearbeiten` |
| GET | `/doppelverpachtungen` | Doppelverpachtungen mit doppelt verpachteter Fläche als GeoJSON, Ausdehnung und `gebiet` | `lesen` |
| GET | `/fortfuehrungen` | ALKIS-Fortführungen: `status` = `offen`, `zurueckgestellt` oder `alle`, optional `vertrag`; mit Zählern | `lesen` |
| GET | `/fortfuehrungen/historie` | Revisions-Log der Fortführungen, optional je `vertrag` | `lesen` |
| GET | `/fortfuehrungen/{pacht_flaeche_id}` | Fortführung einer Pachtfläche mit Geometrien als GeoJSON: Los, Abbild der alten Flurstücke, aktuelle Flurstücke | `lesen` |
| POST | `/fortfuehrungen/uebernehmen` | Fortführungen übernehmen: `{ids, vermerk}`, höchstens 200 auf einmal | `bearbeiten` |
| POST | `/fortfuehrungen/zurueckstellen` | Fortführungen zurückstellen: `{ids, vermerk, wiedervorlage}` | `bearbeiten` |
| POST | `/fortfuehrungen/oeffnen` | zurückgestellte Fortführungen wieder öffnen: `{ids}` | `bearbeiten` |

### Endpunkte: Flurstücke, Karte und Filtervorlagen

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/flurstuecke` | Flurstückssuche (Parameter `suche`) mit der Syntax des Kerns | `lesen` |
| GET | `/flurstuecke/{gml_id}` | Flurstück: ALKIS-Angaben, Ausdehnung, Lose mit Anteil, Gliederung, `befunde` | `lesen` |
| GET | `/karte` | Kachelgitter, Startausdehnung und Kartendienste | `lesen` |
| GET | `/kacheln/{ebene}/{z}/{x}/{y}.mvt` | Vektorkachel; `{ebene}` = `flurstuecke` oder `pachtflaechen`, optional `ansicht` | `lesen` |
| GET | `/karte/ausschnitt` | Flurstücke, Pachtflächen und Teilflächen im Ausschnitt `bbox` als GeoJSON, zum Zeichnen und Fangen | `lesen` |
| POST | `/geometrie/pruefen` | Geometrie vor dem Speichern prüfen: `{geometrie, pacht_flaeche_id \| vertrag_id}` | `lesen`; Probelauf über die Trigger nur mit `bearbeiten` |
| POST | `/geometrie/teilen` | Flurstücke teilen (Vorschau, speichert nichts): `{gml_ids, art: linie\|ausschnitt\|linien, punkte, linien, frei}` | `lesen` |
| GET | `/ansichten` | Filtervorlagen für Karte und Kartenkopie; `anwendbar` nur mit gültigen gespeicherten Regeln | `lesen` |
| GET | `/ansichten/verwaltung` | Filtervorlagen mit Regeln und Kurztexten, dazu die persönlich gewählte Filtervorlage | `lesen` |
| PUT | `/ansicht-meine` | persönliche Filtervorlage für Karte, Vertrags- und Pächterliste setzen: `{ansicht}` | `lesen` |
| GET | `/ansichten/katalog` | Katalog der Felder und Vergleiche für Regeln | `stammdaten_pflegen` |
| GET | `/ansichten/vorschlaege` | Wertevorschläge für ein Feld (Parameter `feld`) | `stammdaten_pflegen` |
| POST | `/ansichten/zaehlen` | Treffer einer Regelmenge zählen: `{regeln, kombination}`, Zeitlimit 10 s | `stammdaten_pflegen` |
| POST | `/ansichten/gebiet` | Gebiet für eine räumliche Regel aus GeoJSON bilden: `{geojson, lage}` | `stammdaten_pflegen` |
| POST | `/ansichten` | Filtervorlage anlegen (201) | `stammdaten_pflegen` |
| PUT | `/ansichten/{ansicht_id}` | Filtervorlage ändern | `stammdaten_pflegen` |
| DELETE | `/ansichten/{ansicht_id}` | Filtervorlage löschen; nimmt die persönliche Wahl bei allen zurück | `stammdaten_pflegen` |

### Endpunkte: Räumliche Abfrage

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/raum/vorgaben` | Vorgaben: Modi, Koordinatensysteme, WFS-Dienste, Gebiete, `darf_speichern`, `darf_exportieren` | `lesen` |
| POST | `/raum/datei` | Gebietsdatei als Rumpf (GeoJSON, GeoPackage, Shape als ZIP) in die Server-Zwischenablage; liefert Ebenen und Felder | `lesen` |
| GET | `/raum/wfs/{dienst}` | Objektarten eines WFS-Dienstes | `lesen` |
| POST | `/raum/wfs/{dienst}` | Objektart eines WFS-Dienstes abrufen: `{typ}` | `lesen` |
| POST | `/raum/vorschau` | Objekte der geladenen Datei oder des WFS-Abrufs für die Karte, ohne zu speichern | `lesen` |
| POST | `/raum/gebiete` | Gebiet anlegen (201): aus Datei oder WFS-Abruf `{datei_id, ebene, namensfeld, srid, name}` oder aus einer Zeichnung `{geometrie, name}` | `lesen` |
| GET | `/raum/gebiete/{gebiet_id}` | Gebiet mit `liste` der Teile und `objekte` für die Kartenebene | `lesen` |
| PUT | `/raum/gebiete/{gebiet_id}` | Gebiet für alle speichern, auch für Filtervorlagen | `stammdaten_pflegen` |
| DELETE | `/raum/gebiete/{gebiet_id}` | gespeichertes Gebiet löschen | `stammdaten_pflegen` |
| POST | `/raum/gebiete/{gebiet_id}/ansicht` | gespeichertes Gebiet als Gebiet einer Lage-Regel einer Filtervorlage liefern: `{lage}` | `stammdaten_pflegen` |
| POST | `/raum/auswerten` | Abfrage auswerten: `{gebiet, modus, abstand_m, mindestanteil, nur_aktive}` | `lesen` |
| GET | `/raum/export` | Ergebnis exportieren: `raum` (Kurzform der Abfrage), `format` = `csv` oder `xlsx` | `personendaten_exportieren` |

### Endpunkte: Dokumente

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/dokument-vorgaben` | hochladbare Arten mit zugelassenen Endungen, Höchstgröße, Vorschläge für Bezeichnungen | `lesen` |
| POST | `/vertraege/{nummer}/dokumente` | Dokument hochladen (201): Datei als Rumpf, Angaben als Parameter `art`, `dateiname`, `bezeichnung`, `datum`, `bemerkung`, `aktiv` | `bearbeiten` |
| GET | `/dokumente/{dokument_id}/inhalt` | Inhalt zur Vorschau (PDF, Bilder, Text) oder mit `herunterladen=true` als Download | `lesen` |
| GET | `/dokumente/{dokument_id}/angaben` | Angaben eines Dokuments mit Version | `lesen` |
| PATCH | `/dokumente/{dokument_id}` | Bezeichnung, Datum und Bemerkung eines sonstigen Dokuments ändern, mit Konfliktschutz | `bearbeiten` |
| POST | `/dokumente/{dokument_id}/aktiv` | diese Version eines versionierten Dokuments zur aktiven machen | `bearbeiten` |
| DELETE | `/dokumente/{dokument_id}` | Dokument löschen; die Datei der Dateiablage entfällt erst nach dem Commit | `bearbeiten` |
| GET | `/dokumente-suche` | Volltextsuche im erkannten Text (Parameter `text`) | `lesen` |
| GET | `/vertragsscan-vorgaben` | Vertragsscan: nächste Nummern, Nutzungs- und Vertragsarten, übernehmbare Felder, Texterkennung verfügbar | `bearbeiten` |
| POST | `/vertragsscan` | Vertragsscan hochladen: PDF als Rumpf, Parameter `dateiname` (202 mit `datei_id` und Hintergrundaufgabe `vertragsscan_analysieren`) | `bearbeiten` |
| GET | `/vertragsscan/{datei_id}` | Ergebnis der Analyse; 409, solange sie läuft | `bearbeiten` |
| GET | `/vertragsscan/{datei_id}/inhalt` | PDF des Vertragsscans | `bearbeiten` |
| POST | `/vertragsscan/{datei_id}/anlegen` | aus dem Scan einen neuen Vertrag anlegen (201) | `bearbeiten` |
| POST | `/vertragsscan/{datei_id}/vergleich` | Abweichungen zwischen erkannten und gespeicherten Werten eines vorhandenen Vertrags | `bearbeiten` |
| POST | `/vertragsscan/{datei_id}/zuordnen` | Scan einem Vertrag als neue Version zuordnen: `{vertragsnummer, aktiv, uebernehmen}` | `bearbeiten` |
| DELETE | `/vertragsscan/{datei_id}` | Vertragsscan verwerfen | `bearbeiten` |
| GET | `/dokumentenordner` | Dokumentenordner: Eingangsordner eingerichtet? Höchstgröße, Höchstzahl, Texterkennung | `importieren` |
| POST | `/dokumentenordner/stapel` | neuen Stapel anlegen | `importieren` |
| POST | `/dokumentenordner/stapel/{stapel}/datei` | eine PDF-Datei als Rumpf in den Stapel; Parameter `relativ` (Pfad im Ordner) und `geaendert` (Änderungszeit in ms) | `importieren` |
| POST | `/dokumentenordner/stapel/{stapel}/zip` | ZIP-Archiv als Rumpf in den Stapel | `importieren` |
| DELETE | `/dokumentenordner/stapel/{stapel}` | Stapel verwerfen | `importieren` |
| POST | `/dokumentenordner/pruefen` | Stapel oder Eingangsordner prüfen (202, Hintergrundaufgabe `dokumentenordner_pruefen`) | `importieren` |
| POST | `/dokumentenordner/ausfuehren` | geprüften Plan umsetzen: `{plan_id}` (202, Hintergrundaufgabe `dokumentenordner_ausfuehren`); die Begründung aus dem Kopf gilt für alle Vorgänge | `importieren` |
| POST | `/dokumentenordner/datei/{datei_id}/vertragsscan` | liegengebliebene Datei einzeln im Vertragsscan prüfen (202) | `importieren` |
| GET | `/dokumentpruefung` | Dokumentprüfung: Aufgaben mit gespeicherter Prüfliste, neueste zuerst; `abgeschlossene=true` zeigt auch abgeschlossene | `bearbeiten` |
| POST | `/dokumentpruefung` | Dokumentprüfung starten, für alle Verträge oder `{vertragsnummer}` (202, Hintergrundaufgabe `dokumente_pruefen`) | `bearbeiten` |
| GET | `/dokumentpruefung/{aufgabe_id}` | Prüfliste einer Aufgabe, gegen den aktuellen Stand neu bewertet | `bearbeiten` |
| PATCH | `/dokumentpruefung/{aufgabe_id}/{dokument_id}` | Haken und Notiz eines Eintrags | `bearbeiten` |
| GET | `/dokumentpruefung/{aufgabe_id}/{dokument_id}/paechter` | Pächter-Kandidaten für einen Eintrag | `bearbeiten` |
| POST | `/dokumentpruefung/{aufgabe_id}/{dokument_id}/{aktion}` | Korrektur: `{aktion}` = `zuordnen`, `art`, `paechter` oder `neu_lesen`; liefert die ganze Liste | `bearbeiten` |

### Endpunkte: Vertragstext

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/vertragstext-platzhalter` | Platzhalter nach Gruppen und Musterwerte | `lesen` |
| GET | `/vertragstext-typen` | Abschnittsarten und Standardlayout für die Formulare der Vorlagen und Bausteine | `lesen` |
| GET | `/vertraege/{nummer}/vertragstext` | Entwurf im Web-Format mit Version, passende Vorlagen, abgelegte Fassungen | `lesen` |
| POST | `/vertraege/{nummer}/vertragstext` | Entwurf aus einer Vorlage anlegen (201); `auswahl`: Abschnitt → Baustein oder leer | `bearbeiten` |
| PUT | `/vertraege/{nummer}/vertragstext` | Entwurf speichern: `{version, inhalt}`; 409 bei Konflikt | `bearbeiten` |
| DELETE | `/vertraege/{nummer}/vertragstext` | Entwurf löschen | `bearbeiten` |
| GET | `/vertraege/{nummer}/vertragstext.pdf` | PDF-Vorschau des gespeicherten Entwurfs mit den aktuellen Werten | `drucken` |
| POST | `/vertraege/{nummer}/vertragstext/vorschau` | PDF-Vorschau des Editor-Stands, auch ungespeichert | `drucken` |
| POST | `/vertraege/{nummer}/vertragstext/odt` | Vertragstext als ODT | `drucken` |
| POST | `/vertraege/{nummer}/vertragstext/endfassung` | Endfassung: PDF als neue aktive Version der Dokumentart `VERTRAGSTEXT` (201); der Entwurf wird mitgespeichert | `bearbeiten` und `drucken` |
| POST | `/vertraege/{nummer}/vertragstext/aus-fassung/{dokument_id}` | Entwurf aus einer abgelegten Fassung herstellen | `bearbeiten` |
| GET | `/vertragsvorlagen/{vorlage_id}` | Vorlage mit wählbaren Bausteinen je Abschnitt | `bearbeiten` |
| GET | `/vertragsvorlagen` | Vorlagen; `inaktive=true` zeigt auch inaktive | `stammdaten_pflegen` |
| POST | `/vertragsvorlagen` | Vorlage anlegen (201) | `stammdaten_pflegen` |
| GET | `/vertragsvorlagen/{vorlage_id}/bearbeiten` | Vorlage zum Bearbeiten: Version, Layout im Web-Format, Bausteine je Abschnitt | `stammdaten_pflegen` |
| PUT | `/vertragsvorlagen/{vorlage_id}` | Vorlage ändern mit `version`; 409 bei Konflikt | `stammdaten_pflegen` |
| DELETE | `/vertragsvorlagen/{vorlage_id}` | Vorlage löschen | `stammdaten_pflegen` |
| POST | `/vertragsvorlagen/vorschau` | PDF-Vorschau einer Vorlage mit Musterwerten und den Standard-Bausteinen | `stammdaten_pflegen` |
| POST | `/vertragsvorlagen/grundgerueste` | je Vertragsart ohne Vorlage ein Grundgerüst mit neutralen Bausteinen anlegen | `stammdaten_pflegen` |
| GET | `/vertragsbausteine` | Textbausteine; Filter `typ`, `art`, `inaktive` | `stammdaten_pflegen` |
| GET | `/vertragsbausteine/{baustein_id}` | Baustein mit allen Versionen | `stammdaten_pflegen` |
| POST | `/vertragsbausteine` | Baustein anlegen (201) | `stammdaten_pflegen` |
| PUT | `/vertragsbausteine/{baustein_id}` | Baustein ändern; geänderter Text wird eine neue Version; `version` = Stand beim Laden, sonst 409 | `stammdaten_pflegen` |
| POST | `/vertragsbausteine/vorschau` | PDF-Vorschau eines Bausteintexts mit Musterwerten | `stammdaten_pflegen` |
| GET | `/vertragstext-verpaechter` | Angaben des Verpächters lesen | `stammdaten_pflegen` |
| PUT | `/vertragstext-verpaechter` | Angaben des Verpächters speichern | `stammdaten_pflegen` |
| GET | `/vertragstext-umstellung` | Stand der Umstellung: Bearbeitung nur im Web? Zahl der Texte, die noch nicht im Web-Format sind | `stammdaten_pflegen` |
| POST | `/vertragstext-umstellung` | Texte ins Web-Format übernehmen und den Editor des Plugins sperren oder wieder freigeben: `{aktiv}` | `stammdaten_pflegen` |

### Endpunkte: Lageplan, Kartenkopie und Serien-Lagepläne

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/vertraege/{nummer}/lageplan` | Lageplan: Inhalt, Kartenebenen, Blätter (Format, Maßstab), Ersteller zur Auswahl, abgelegte Lagepläne | `drucken` |
| GET | `/vertraege/{nummer}/lageplan/blatt/{nr}.{format}` | ein Blatt als `svg`, `png` oder `pdf`, ohne es abzulegen; Parameter `ersteller_id`, `ebenen`, `auswahl` | `drucken` |
| GET | `/vertraege/{nummer}/lageplan.pdf` | alle Blätter als ein PDF, ohne sie abzulegen | `drucken` |
| POST | `/vertraege/{nummer}/lageplan` | alle Blätter als Lageplan am Vertrag ablegen (201); ersetzt die vorhandenen | `bearbeiten` und `drucken` |
| GET | `/kartenkopie` | Kartenkopie: Filtervorlagen, Ersteller, Vorgaben aus den Stammdaten, Kartenebenen zur Wahl | `drucken` |
| POST | `/kartenkopie/planen` | Kartenkopie planen: Anzahl, zusammenhängende Gruppen, Format und Maßstab, ohne Bild | `drucken` |
| POST | `/kartenkopie/vorschau.png` | Vorschau der Kartenkopie als PNG | `drucken` |
| POST | `/kartenkopie/kartenkopie.{format}` | Kartenkopie als `pdf`, `png` oder `svg` zum Herunterladen | `drucken` |
| POST | `/serien-lageplaene/pruefen` | Serien-Lagepläne: Zahl der Verträge der Auswahl und die ersten 50 Nummern | `drucken` |
| POST | `/serien-lageplaene` | Serien-Lagepläne starten (202, Hintergrundaufgabe `serien_lageplaene`); mit `pruefen` als Prüflauf ohne Ablage und ZIP, Ergebnis mit `vertraege_ok` | `drucken`; für das Ablegen zusätzlich `bearbeiten` |
| GET | `/serien-lageplaene/{auftrag_id}.zip` | ZIP der Serien-Lagepläne; nur für die Person, die die Hintergrundaufgabe gestartet hat | `drucken` |

### Endpunkte: Aufgaben

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/aufgaben` | Aufgaben seitenweise; `ansicht` = `faellig`, `meine`, `offen` oder `abgeschlossen`, dazu `suche` | `lesen` |
| GET | `/aufgaben-ansichten` | Auswahlwerte der Aufgabenliste: Listenauswahl, Sortierspalten | `lesen` |
| GET | `/aufgaben/{aufgabe_id}` | Aufgabe mit Checkliste, Notizen und Version | `lesen` |
| GET | `/aufgabe-vorgaben` | Vorschläge, Kategorien, Bearbeiter, Auswahlwerte und Katalog des Kriterien-Baukastens | `lesen` |
| POST | `/aufgaben` | Aufgabe anlegen (201), optional mit Checkliste aus einer Auswahl (`objekte`) oder aus Kriterien (`abfrage`) | `bearbeiten` |
| PATCH | `/aufgaben/{aufgabe_id}` | Aufgabe ändern mit `{version, aenderungen, basis}` (Abschnitt 4.4) | `bearbeiten` |
| POST | `/aufgaben/{aufgabe_id}/{art}` | `{art}` = `erledigen`, `verwerfen`, `wieder_oeffnen`, `wiedervorlage` oder `loeschen` | `bearbeiten`; `erledigen` auch mit `aussendienst` |
| POST | `/aufgaben/{aufgabe_id}/notizen` | Notiz anfügen (201) | `bearbeiten` oder `aussendienst` |
| POST | `/aufgaben/{aufgabe_id}/objekte` | Einträge zur Checkliste hinzufügen: `{art, ids}` | `bearbeiten` |
| PATCH | `/aufgaben/{aufgabe_id}/objekte/{objekt_id}` | Eintrag der Checkliste abhaken oder Notiz setzen | `bearbeiten` oder `aussendienst` |
| DELETE | `/aufgaben/{aufgabe_id}/objekte/{objekt_id}` | Eintrag aus der Checkliste entfernen | `bearbeiten` |
| PUT | `/aufgaben/{aufgabe_id}/kriterien` | Kriterien speichern (`null` entfernt sie) und die Liste ermitteln | `bearbeiten` |
| POST | `/aufgabe-kriterien/pruefen` | Kriterien prüfen, ohne zu speichern | `bearbeiten` |

### Endpunkte: Vorgänge und Protokolle

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/vorgaenge/{objekt_art}/{schluessel}` | Vorgang mit verknüpften Vorgängen; `{objekt_art}` = `VERTRAG`, `PAECHTER` oder `FLURSTUECK`; Schlüssel = Vertrags-ID, Pächter-ID oder gml_id; Parameter `sicht` | `lesen`; Sichten `komplett` und `technisch` nur mit `vorgaenge_pruefen` |
| GET | `/vorgaenge/{objekt_art}/{schluessel}/auszug.pdf` | Vorgangsauszug als PDF; Parameter `sicht`, `von`, `bis` | `vorgaenge_pruefen` |
| GET | `/vorgaenge/{objekt_art}/{schluessel}/auszug.csv` | Vorgangsauszug als CSV; Parameter `sicht`, `von`, `bis` | `vorgaenge_pruefen` |
| POST | `/vorgaenge/VERTRAG/{vertrag_id}/auszug/ablegen` | Vorgangsauszug als sonstiges Dokument am Vertrag ablegen (201) | `vorgaenge_pruefen` und `bearbeiten` |
| GET | `/journal` | Vorgangsjournal seitenweise; Filter `von`, `bis`, `objekt_art`, `sicht`, `aktion`, `akteur`, `quelle`, `suche` | `vorgaenge_pruefen` |
| GET | `/journal-filter` | Auswahlwerte des Vorgangsjournals | `vorgaenge_pruefen` |
| GET | `/journal.csv` | Vorgangsjournal als CSV (Semikolon, UTF-8 mit BOM), höchstens 5.000 Zeilen | `vorgaenge_pruefen` |
| GET | `/integritaet` | letzte Integritätsprüfung des Mandanten und Zahl der noch nicht versiegelten Einträge | `vorgaenge_pruefen` |
| GET | `/zugriffe` | Zugriffsprotokoll seitenweise; Filter `von`, `bis`, `aktion`, `kennung`, `objekt_art`, `schluessel` (Kapitel 8) | `vorgaenge_pruefen` |

### Endpunkte: Auswertungen

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/statistik/kennzahlen` | Kennzahlen mit Vergleich zum letzten Stichtag | `lesen` |
| GET | `/statistik/auswertungen` | Katalog der Auswertungen | `lesen` |
| GET | `/statistik/auswertungen/{code}` | Ergebnis einer Auswertung: Spalten, Zeilen, Summen, Diagrammdaten | `lesen` |
| GET | `/statistik/auswertungen/{code}/export` | Auswertung exportieren; `format` = `csv` oder `xlsx` | `personendaten_exportieren` |
| GET | `/statistik/eigene` | eigene Auswertungen | `eigene_auswertungen` |
| GET | `/statistik/baukasten` | Vorgaben des Baukastens | `eigene_auswertungen` |
| POST | `/statistik/eigene/vorschau` | eigene Auswertung aus der ungespeicherten Definition ausführen (Baukasten oder SQL) | `eigene_auswertungen` |
| POST | `/statistik/eigene` | eigene Auswertung anlegen (201) | `eigene_auswertungen` |
| PUT | `/statistik/eigene/{auswertung_id}` | eigene Auswertung ändern | `eigene_auswertungen` |
| DELETE | `/statistik/eigene/{auswertung_id}` | eigene Auswertung löschen | `eigene_auswertungen` |
| GET | `/statistik/stichtage` | gespeicherte Stichtage | `lesen` |
| POST | `/statistik/stichtage` | Kennzahlen von heute unter dem Stichtag speichern (201); ein vorhandener wird ersetzt | `eigene_auswertungen` |
| DELETE | `/statistik/stichtage/{stichtag}` | Stichtag löschen | `eigene_auswertungen` |
| GET | `/statistik/bericht` | Vorgaben des Statistikberichts | `drucken` |
| POST | `/statistik/bericht` | Statistikbericht als PDF beauftragen (202, Hintergrundaufgabe `statistik_bericht`) | `drucken` |
| GET | `/statistik/bericht/{auftrag_id}.pdf` | PDF des Statistikberichts | `drucken` |
| GET | `/statistik/themen` | Kartenthemen | `lesen` |
| GET | `/statistik/themen/{code}` | Legende eines Kartenthemas: Klassen mit Farbe, Anzahl und Hektar | `lesen` |
| GET | `/statistik/themen/{code}/kacheln/{z}/{x}/{y}.mvt` | Vektorkachel eines Kartenthemas | `lesen` |
| POST | `/statistik/themen.gpkg` | Kartenthemen als GeoPackage: `{codes}` | `personendaten_exportieren` |
| GET | `/statistik/eigentuemer` | „Eigentümer der Kommune“ für das Kartenthema der kommunalen Flurstücke, mit Vorschlägen aus ALKIS | `stammdaten_pflegen` |
| PUT | `/statistik/eigentuemer` | „Eigentümer der Kommune“ speichern | `stammdaten_pflegen` |

### Endpunkte: Stammdaten

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/stammdaten/ersteller` | Ersteller; `inaktive=true` zeigt auch ausgeblendete | `stammdaten_pflegen` |
| POST | `/stammdaten/ersteller` | Ersteller anlegen (201) | `stammdaten_pflegen` |
| PUT | `/stammdaten/ersteller/{ersteller_id}` | Ersteller ändern mit `version` | `stammdaten_pflegen` |
| DELETE | `/stammdaten/ersteller/{ersteller_id}` | Ersteller ausblenden; erzeugte Dokumente behalten ihren Ersteller-Text | `stammdaten_pflegen` |
| GET | `/stammdaten/vertragsarten` | Vertragsarten | `stammdaten_pflegen` |
| POST | `/stammdaten/vertragsarten` | Vertragsart anlegen (201) | `stammdaten_pflegen` |
| PUT | `/stammdaten/vertragsarten-reihenfolge` | Reihenfolge der Vertragsarten festlegen: `{codes}` | `stammdaten_pflegen` |
| PUT | `/stammdaten/vertragsarten/{code}` | Vertragsart ändern mit `version` | `stammdaten_pflegen` |
| DELETE | `/stammdaten/vertragsarten/{code}` | Vertragsart löschen | `stammdaten_pflegen` |
| GET | `/stammdaten/nutzungsarten` | Nutzungsarten | `stammdaten_pflegen` |
| POST | `/stammdaten/nutzungsarten` | Nutzungsart anlegen (201) | `stammdaten_pflegen` |
| PUT | `/stammdaten/nutzungsarten/{code}` | Nutzungsart ändern mit `version` | `stammdaten_pflegen` |
| DELETE | `/stammdaten/nutzungsarten/{code}` | Nutzungsart löschen | `stammdaten_pflegen` |
| GET | `/stammdaten/einstellungen` | Einstellungen: Pachtzins-Berechnung, leer ausgehende Lose, Aufgaben (Vorlauf, Vorschläge, Kategorien) | `stammdaten_pflegen` |
| PUT | `/stammdaten/einstellungen` | Einstellungen speichern; nur die übergebenen Teile | `stammdaten_pflegen` |
| GET | `/stammdaten/ablage` | Dokumentablage und `server_erreichbar` (Pfadzuordnung) | `stammdaten_pflegen` |
| PUT | `/stammdaten/ablage` | Dokumentablage speichern: `{art, pfad}` | `stammdaten_pflegen` |
| GET | `/stammdaten/sonstige-dokumente` | Einstellungen für sonstige Dokumente | `stammdaten_pflegen` |
| PUT | `/stammdaten/sonstige-dokumente` | Einstellungen für sonstige Dokumente speichern | `stammdaten_pflegen` |
| GET | `/stammdaten/texterkennung` | Texterkennung des Servers | `stammdaten_pflegen` |
| GET | `/stammdaten/namensregeln` | eigene Namensregeln | `stammdaten_pflegen` |
| PUT | `/stammdaten/namensregeln` | eigene Namensregeln speichern | `stammdaten_pflegen` |
| POST | `/stammdaten/namensregeln/probe` | Namensregeln ausprobieren, ohne zu speichern: `{eigene, text}` | `stammdaten_pflegen` |
| GET | `/stammdaten/vertraege` | Sortierung der Verträge in Auswahllisten, Vorwahl der Angaben beim Kopieren | `stammdaten_pflegen` |
| PUT | `/stammdaten/vertraege` | Einstellungen zu Verträgen speichern | `stammdaten_pflegen` |
| GET | `/stammdaten/aktionskatalog` | Aktionskatalog der Vorgänge mit Ebene und Begründungsregel (`PFLICHT`, `OPTIONAL`, `KEINE`) | `stammdaten_pflegen` |
| PUT | `/stammdaten/aktionskatalog` | Aktionskatalog speichern: `{eintraege}` | `stammdaten_pflegen` |
| GET | `/stammdaten/kartendienste` | Kartendienste des Mandanten | `stammdaten_pflegen` |
| PUT | `/stammdaten/kartendienste` | optionale Kartendienste ein- und ausschalten: `{an}` | `stammdaten_pflegen` |
| POST | `/stammdaten/kartendienste/erkunden` | Ebenen eines Dienstes aus dessen Capabilities lesen: `{typ, url}` | `stammdaten_pflegen` |
| POST | `/stammdaten/kartendienste/eigen` | eigenen Kartendienst anlegen (201) | `stammdaten_pflegen` |
| PUT | `/stammdaten/kartendienste/eigen/{dienst_id}` | eigenen Kartendienst ändern | `stammdaten_pflegen` |
| PUT | `/stammdaten/kartendienste/eigen/{dienst_id}/aktiv` | eigenen Kartendienst ein- oder ausschalten: `{an}` | `stammdaten_pflegen` |
| DELETE | `/stammdaten/kartendienste/eigen/{dienst_id}` | eigenen Kartendienst löschen | `stammdaten_pflegen` |
| GET | `/stammdaten/lageplan` | Einstellungen des Lageplans: Inhalt, Übersicht, Ebenen | `stammdaten_pflegen` |
| PUT | `/stammdaten/lageplan` | Einstellungen des Lageplans speichern | `stammdaten_pflegen` |
| POST | `/stammdaten/lageplan/logo` | Logo als Rumpf (PNG, JPG, SVG), höchstens 1 MB | `stammdaten_pflegen` |
| DELETE | `/stammdaten/lageplan/logo` | Logo entfernen | `stammdaten_pflegen` |
| GET | `/stammdaten/lageplan/logozeile.png` | Vorschau der Logozeile wie im Druck | `stammdaten_pflegen` |
| POST | `/stammdaten/lageplan/dienst-pruefen` | Kartendienst mit einem kleinen Ausschnitt ausprobieren, am Zwischenspeicher vorbei: `{dienst}` | `stammdaten_pflegen` |
| GET | `/stammdaten/kartenkopie` | Einstellungen der Kartenkopie | `stammdaten_pflegen` |
| PUT | `/stammdaten/kartenkopie` | Einstellungen der Kartenkopie speichern | `stammdaten_pflegen` |

### Endpunkte: Bestand: GeoPackage-Sicherung und Importe

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| POST | `/sicherung` | GeoPackage-Sicherung beauftragen (202, Hintergrundaufgabe `sicherung_erstellen`) | `personendaten_exportieren` |
| GET | `/sicherung/{auftrag_id}.gpkg` | GeoPackage-Sicherung herunterladen; nur die eigene; `teil=vorher` liefert die GeoPackage-Sicherung, die vor dem Einspielen oder vor einem ersetzenden Excel-Import entstanden ist | `personendaten_exportieren` |
| POST | `/sicherung/pruefen` | GeoPackage als Rumpf prüfen: Metadaten, Zähler, Vorschau; bleibt in der Server-Zwischenablage | `bestand_verwalten` |
| POST | `/sicherung/einspielen` | GeoPackage-Sicherung einspielen: `{datei_id, modus}` mit `modus` = `ersetzen` oder `zusammenfuehren` (202, Hintergrundaufgabe `sicherung_einspielen`) | `bestand_verwalten` |
| GET | `/import/excel/vorgaben` | Vorgaben des Excel-Imports | `importieren` |
| POST | `/import/excel/datei` | Tabelle als Rumpf (Parameter `dateiname`): Blätter, Vorschlag für Kopfzeile, Zellbereich und Spaltenzuordnung, Vorschau | `importieren` |
| POST | `/import/excel/blatt` | Blatt wechseln: `{datei_id, blatt}` | `importieren` |
| POST | `/import/excel/pruefen` | Prüflauf starten (202, Hintergrundaufgabe `excel_pruefen`) | `importieren` |
| POST | `/import/excel/import` | denselben Prüflauf übernehmen: `{pruef_auftrag_id, modus, paechter_praefix, ort}` mit `modus` = `ergaenzen` oder `ersetzen` (202, Hintergrundaufgabe `excel_import` oder `excel_import_ersetzen`) | `importieren`; für `ersetzen` zusätzlich `bestand_verwalten` und eine Begründung |
| GET | `/import/excel/{auftrag_id}/nacharbeit.csv` | Nacharbeitsliste als CSV | `importieren` |
| POST | `/import/alkis/datei` | NAS-Datei als Rumpf in die Server-Zwischenablage (Parameter `dateiname`) | `bestand_verwalten` |
| POST | `/import/alkis/pruefen` | Prüflauf starten: `{datei_id}` (202, Hintergrundaufgabe `alkis_pruefen`) | `bestand_verwalten` |
| POST | `/import/alkis/import` | denselben Prüflauf einspielen: `{pruef_auftrag_id}` (202, Hintergrundaufgabe `alkis_import`) | `bestand_verwalten` |

### Endpunkte: Außendienst

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/aussendienst/naehe` | aktive Verträge mit Pachtflächen im Umkreis um einen Punkt (`x`, `y`, `radius`), nach Entfernung | `lesen` |
| GET | `/aussendienst/einstellungen` | Einstellungen des Außendienstes (Schlüssel `aussendienst.*` in `pacht.einstellung`) | `lesen` |
| PUT | `/aussendienst/einstellungen` | Einstellungen des Außendienstes speichern | `stammdaten_pflegen` |
| GET | `/aussendienst/auftraege` | Außendienst-Aufträge; `nur_meine=true` zeigt nur die eigenen | `aussendienst` |
| POST | `/aussendienst/umfang` | Umfang eines Pakets mit dieser Auswahl, vor dem Anlegen des Außendienst-Auftrags | `aussendienst` |
| POST | `/aussendienst/auftraege` | Außendienst-Auftrag anlegen (201) | `aussendienst` |
| GET | `/aussendienst/auftraege/{auftrag_id}/umfang` | Umfang des Pakets eines Außendienst-Auftrags | `aussendienst` |
| POST | `/aussendienst/auftraege/{auftrag_id}/erledigt` | Außendienst-Auftrag als erledigt kennzeichnen (204) | `aussendienst` |
| POST | `/aussendienst/auftraege/{auftrag_id}/paket` | Paket packen (202, Hintergrundaufgabe `aussendienst_paket`) | `aussendienst` |
| POST | `/aussendienst/pakete/status` | Stand mehrerer Pakete für den Abgleich des Geräts: `{ids}` | `aussendienst` |
| GET | `/aussendienst/pakete/{paket_id}` | Paket: Status, Größe, Zahl der Blöcke, gültig bis | `aussendienst` |
| GET | `/aussendienst/pakete/{paket_id}/bloecke/{nr}` | ein Block des Pakets | `aussendienst` |
| POST | `/aussendienst/pakete/{paket_id}/erhalten` | Erhalt des Pakets bestätigen: `{geraet}` | `aussendienst` |
| POST | `/aussendienst/pakete/{paket_id}/widerrufen` | Paket widerrufen | `aussendienst` |
| POST | `/aussendienst/pakete/{paket_id}/erfassungen` | eine Erfassung vom Gerät übertragen; wiederholt mit derselben Kennung ändert nichts | `aussendienst` |
| PUT | `/aussendienst/erfassungen/{kennung}/fotos/{foto_kennung}` | Foto als Rumpf (JPEG) zu einer übertragenen Erfassung; wiederholt ändert nichts | `aussendienst` |
| GET | `/aussendienst/eingang` | Eingang der Erfassungen; Parameter `status`, `auftrag_id` | `bearbeiten` oder `aussendienst` |
| GET | `/aussendienst/eingang/anzahl` | Zahl neuer Erfassungen im Eingang | `bearbeiten` oder `aussendienst` |
| GET | `/aussendienst/erfassungen/{erfassung_id}` | Erfassung mit Konflikten, `geometrie_heute` und berührten Flurstücken | `bearbeiten` oder `aussendienst` |
| GET | `/aussendienst/fotos/{foto_id}` | Foto einer Erfassung | `bearbeiten` oder `aussendienst` |
| POST | `/aussendienst/erfassungen/{erfassung_id}/uebernehmen` | Erfassung übernehmen: `{aktion, daten}` | `bearbeiten` |
| POST | `/aussendienst/erfassungen/{erfassung_id}/verwerfen` | Erfassung verwerfen: `{grund}` | `bearbeiten` |

### Endpunkte: Hintergrundaufgaben

| Methode | Pfad | Zweck | Recht |
| --- | --- | --- | --- |
| GET | `/aufgaben-arten` | Auftragsarten, die die angemeldete Person direkt starten darf | `lesen` |
| POST | `/auftraege` | Hintergrundaufgabe anlegen: `{art, parameter}` (202) | `lesen` und das Recht der Auftragsart |
| GET | `/auftraege` | die eigenen Hintergrundaufgaben, neueste zuerst; `ausgeblendete` = `alle`, `ohne` oder `nur` | `lesen` |
| GET | `/auftraege/{auftrag_id}` | eine eigene Hintergrundaufgabe | `lesen` |
| GET | `/auftraege/{auftrag_id}/verlauf` | Fortschritt als Server-Sent Events, bis die Hintergrundaufgabe beendet ist | `lesen` |
| POST | `/auftraege/{auftrag_id}/abbrechen` | Hintergrundaufgabe abbrechen | `lesen` |
| POST | `/auftraege/{auftrag_id}/ausblenden` | Meldung einer beendeten Hintergrundaufgabe ausblenden oder wieder einblenden: `{aus}`; sonst 409 | `lesen` |
| POST | `/auftraege/erledigte-ausblenden` | alle fertigen und abgebrochenen Hintergrundaufgaben ausblenden; Fehler bleiben | `lesen` |
| GET | `/auftraege-ausgeblendet` | Zahl der ausgeblendeten Hintergrundaufgaben | `lesen` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.4 Schreiben und Konfliktschutz

### Zeilenversion

Die Web-Anwendung sperrt beim Bearbeiten nichts. Sie erkennt gleichzeitige Änderungen an der Zeilenversion. Die Zeilenversion ist die Systemspalte `xmin` der Zeile in PostgreSQL (`schreiben.py`).

- Sie ändert sich bei jeder Änderung der Zeile, egal ob die Änderung aus der Web-Anwendung oder aus einem anderen Programm kommt.
- Lesen ändert sie nicht.
- Sie gilt je Zeile: Vertrag, Pächter und Pachtfläche sind getrennt geschützt. Ändert ein Trigger nach einer Geometrieänderung die Pachtfläche, bleiben Vertrag und Pächter unverändert.
- Sie bleibt nach `VACUUM (FREEZE)` erhalten.

Diese Eigenschaften prüft `server/tests/test_pruefauftraege.py`.

Jede Detailansicht liefert die Zeilenversion im Feld `version`. Nur der Vertrag liefert sie als `zeilenversion`, weil `version` dort die Fassung des Vertrags ist (`vertraege.py`).

### Ablauf beim Speichern

Der Client sendet `{version, aenderungen, basis}`:

| Feld | Inhalt |
| --- | --- |
| `version` | Zeilenversion beim Laden |
| `aenderungen` | nur die geänderten Felder mit ihren neuen Werten |
| `basis` | der Stand dieser Felder beim Laden |

Der Server arbeitet in dieser Reihenfolge (`schreiben.py`, `sperren_und_pruefen` und `aendern`):

1. Er weist Felder ab, die an dieser Stelle nicht änderbar sind (422).
2. Er sperrt die Zeile mit `FOR UPDATE`. Zwischen Prüfen und Schreiben kann niemand dazwischenkommen.
3. Stimmt die Zeilenversion, schreibt er.
4. Stimmt sie nicht, vergleicht er je Feld den aktuellen Wert mit `basis` und mit dem neuen Wert. Hat jemand nur andere Felder geändert, schreibt er trotzdem. Hat jemand dieselben Felder auf einen anderen Wert geändert, antwortet er mit 409.
5. Er schreibt nur Felder, deren Wert sich wirklich ändert. Eine Änderung ohne neuen Inhalt erzeugt keine neue Zeilenversion und damit keine Schein-Konflikte für andere.

Beim Vergleich gilt: Leer ist gleich `NULL`. Zahlen werden als Dezimalzahlen verglichen, auch wenn eine Seite sie als Text liefert. Texte bleiben Texte: „01234“ ist nicht „1234“.

Die Antwort bei einem Konflikt:

```json
{"detail": "Der Datensatz wurde inzwischen von jemand anderem geändert. Bitte je Feld entscheiden.",
 "konflikt": true, "version": "…",
 "konflikte": [{"feld": "…", "ihr_wert": "…", "basis": "…", "aktuell": "…"}],
 "aktuell": {}}
```

Die Oberfläche zeigt damit die Konfliktansicht. Die Person entscheidet je Feld und sendet mit der neuen `version` erneut.

### Schutz je Objekt

| Objekt | Endpunkt | Schutz | Beleg |
| --- | --- | --- | --- |
| Pächter | `PATCH /paechter/{partei_id}` | `{version, aenderungen, basis}` | `paechter.py` |
| Vertrag | `PATCH /vertraege/{nummer}` | `{version, aenderungen, basis}` | `vertraege.py` |
| Aufgabe | `PATCH /aufgaben/{aufgabe_id}` | `{version, aenderungen, basis}`; danach speichert der Fachdienst den ganzen Datensatz | `aufgaben.py` |
| Dokument | `PATCH /dokumente/{dokument_id}` | Zeilenversion | `dokumente.py` |
| Pachtfläche | `PATCH /pachtflaechen/{pid}` | `{version, …}`; 409 mit aktuellem Umriss und Angaben | `pachtflaechen.py` |
| Gemeinsame Grenze | `POST /pachtflaechen/{pid}/grenze` | `version` und `nachbar_version` | `pachtflaechen.py` |
| Ersteller, Vertragsarten, Nutzungsarten | `PUT /stammdaten/…` | `version` | `stammdaten.py` |
| Entwurf des Vertragstexts | `PUT /vertraege/{nummer}/vertragstext` | Zeilenversion des Entwurfs | `vertragstext.py` |
| Vertragsvorlage | `PUT /vertragsvorlagen/{vorlage_id}` | Zeilenversion | `vertragstext.py` |
| Textbaustein | `PUT /vertragsbausteine/{baustein_id}` | Versionsnummer des Bausteins | `vertragstext.py` |
| Eintrag einer Prüfliste | `PATCH`/`POST /dokumentpruefung/…` | Jede Änderung trifft genau einen Eintrag der gespeicherten Liste unter `FOR UPDATE`. Wer parallel arbeitet, überschreibt nichts. Abgeschlossene Aufgaben sind schreibgeschützt (422). | `dokumentpruefung.py` |

### Begründungspflicht

Der Aktionskatalog `pacht.vorgang_aktionsart` legt je Aktion fest, ob eine Begründung nötig ist: `PFLICHT`, `OPTIONAL` oder `KEINE`. Die Datenbank setzt die Pflicht durch.

| Baustein | Verhalten | Beleg |
| --- | --- | --- |
| Trigger `trg_vorgang_aktion_begruendung` auf `pacht.vorgang_aktion` | lehnt einen Eintrag ab, wenn die Quelle mit „Web“ beginnt (oder die Verbindung vom Plugin stammt), die Aktion `PFLICHT` verlangt und keine Begründung angegeben ist. Der Fehlercode ist `PB001`. Geometrie- und Systemaktionen sowie Importe sind ausgenommen (Kapitel 8, Abschnitt 8.9). | `server/migrationen/0006_begruendungspflicht.sql`, `0013_begruendung_pflegemodus.sql`, `0028_begruendungspflicht_kern.sql` |
| Ausnahme | Im Pflegemodus der Vorgänge (`pacht.vorgang_pflege = an`) gilt die Pflicht nicht für den Eigentümer der Tabelle und für die Rolle `pacht_bestand`. Das Einspielen einer GeoPackage-Sicherung schreibt die Vorgänge so unverändert zurück. | `0013_begruendung_pflegemodus.sql` |
| API | erkennt `PB001` und antwortet mit 422 und `{detail, begruendung_noetig: true, aktion, aktion_text}` | `schreiben.py`, `begruendung_fehlt` |
| Fachdienst verlangt selbst eine Begründung | Die API antwortet ebenfalls mit 422 und `begruendung_noetig`. | `main.py`, Behandlung von `BegruendungFehlt` |
| Prüfung vorab | `schreiben.begruendung_pruefen(db, aktion)` prüft gegen den Aktionskatalog, wo die Datenbank sonst einen Standardtext einsetzt, zum Beispiel beim Ändern einer Geometrie (`PACHTFLAECHE_GEOMETRIE`). | `schreiben.py` |
| Oberfläche | fragt bei 422 mit `begruendung_noetig` nach der Begründung und sendet die Anfrage mit dem Kopf `X-Pacht-Begruendung` erneut | `client/src/bearbeiten/schreiben.ts`, `Bearbeitung.tsx` |

### Geschäftsvorfall

Ein Geschäftsvorfall bündelt die Vorgangseinträge eines Arbeitsschritts. Ohne weitere Angabe bündelt die Datenbank die Einträge einer Transaktion. Ein Assistent besteht aus mehreren Anfragen und damit aus mehreren Transaktionen. Er verbindet sie so:

1. `POST /geschaeftsvorfall` liefert eine negative Kennung aus der Sequenz `pacht.geschaeftsvorfall_web_seq`.
2. Der Client sendet die Kennung in jeder weiteren Anfrage im Kopf `X-Pacht-Geschaeftsvorfall`.
3. Der Trigger `trg_vorgang_aktion_geschaeftsvorfall` schreibt die Kennung in jeden neuen Vorgangseintrag. Er nimmt nur negative Werte an. Eine Kennung fällt deshalb nie mit einer Transaktionsnummer zusammen.

Belege: `server/migrationen/0004_geschaeftsvorfall.sql`, `transaktion.py`, `main.py`.

### „Wird gerade bearbeitet“

Der Hinweis ist keine Sperre. Er zeigt nur, wer denselben Datensatz gerade bearbeitet.

| Schritt | Verhalten | Beleg |
| --- | --- | --- |
| Melden | Das Formular ruft beim Öffnen und danach alle 30 Sekunden `POST /bearbeitung` mit `{objekt_art, schluessel, aktiv: true}` auf, beim Schließen mit `aktiv: false`. | `client/src/bearbeiten/Bearbeitung.tsx` |
| Objektarten | `VERTRAG`, `PAECHTER`, `FLURSTUECK`, `AUFGABE`, `DOKUMENT`; der Schlüssel hat höchstens 60 Zeichen, sonst 422 | `main.py`, `bearbeitung_melden` |
| Verteilen | Die API sendet die Meldung mit `pg_notify` auf dem Kanal `pacht_bearbeitung`. Sie erreicht alle Oberflächen als Ereignis `bearbeitung` (Abschnitt 4.6). | `main.py`, `live.py` |
| Anzeigen | Die Oberfläche zeigt die Namen der anderen Personen. Ein Eintrag verfällt nach 75 Sekunden ohne Erneuerung. | `client/src/live.ts`, `useBearbeiter` |

### Formulare im Client

`Bearbeitung` in `client/src/bearbeiten/Bearbeitung.tsx` ist der gemeinsame Rahmen jedes Formulars.

| Aufgabe | Umsetzung |
| --- | --- |
| Entwurf | Der Rahmen speichert den Stand des Formulars je Person als persönliche Einstellung `entwurf.<art>.<schluessel>`. Beim nächsten Öffnen bietet er den Entwurf zum Wiederherstellen an. Verwerfen löscht die Einstellung. |
| Begründung | Feld für die Begründung, wahlweise oder vorgeschrieben |
| Konflikt | Konfliktansicht mit Wahl je Feld |
| Meldung | „wird gerade bearbeitet“ alle 30 Sekunden |
| Ungespeicherte Änderungen | Beim Schließen des Browser-Tabs fragt der Browser nach. Beim Wechsel innerhalb der Anwendung fragt `App.tsx` über `verlassenErlaubt()` (`client/src/ungespeichert.ts`). |
| Pflichtfelder | `*` im Label, Erklärung über `PflichtHinweis` (`pflicht.tsx`) unter dem Kopf des Formulars |

Jedes Formular hat eine eigene Adresse, zum Beispiel `/{mandant}/paechter/1/bearbeiten`.

### Probelauf

Vorschauen rechnen mit denselben Triggern wie das Speichern. Der Server führt die Änderung in einem Savepoint aus, liest das Ergebnis und nimmt den Savepoint zurück (`ROLLBACK TO SAVEPOINT`). Sperren, Vorgangseinträge und Sitzungswerte gehen mit zurück. Nur Sequenzen rücken weiter. Fläche, Teilflächenbezug, Flurstücksbezüge und Pachtzins der Vorschau kommen so aus derselben Rechnung wie beim Speichern.

| Vorschau | Endpunkt | Beleg |
| --- | --- | --- |
| Geometrie prüfen | `POST /geometrie/pruefen` | `geometrie.py` |
| Neue Pachtfläche | `POST /vertraege/{nummer}/pachtflaechen/vorschau` | `pachtflaechen.py` |
| Gemeinsame Grenze | `POST /pachtflaechen/{pid}/grenze/vorschau` | `pachtflaechen.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.5 Karte

### Kachelgitter

| Eigenschaft | Wert | Beleg |
| --- | --- | --- |
| Koordinatensystem | EPSG:25832 | `karte.py` |
| Gitter | wie das Gitter `DE_EPSG_25832_ADV` von basemap.de, um zwei feinere Stufen verlängert. Eigene Kacheln und Hintergrundkarte liegen genau übereinander. | `karte.py` |
| Ursprung | oben links bei (−46133,17 / 6301219,54) | `karte.py`, `URSPRUNG` |
| Stufen | 16 (0 bis 15); die Auflösung halbiert sich je Stufe; feinste Stufe rund 0,15 m je Pixel | `karte.py`, `STUFEN`, `AUFLOESUNGEN` |
| Kachelgröße | 256 Pixel | `karte.py`, `KACHEL_PX` |

`GET /karte` liefert Gitter, Startausdehnung (Ausdehnung aller aktuellen Flurstücke) und Kartendienste an den Client.

### Vektorkacheln

Die eigenen Kartenebenen entstehen in PostGIS mit `ST_AsMVT` (`karte.py`).

| Ebene | Inhalt | Attribute | Beschriftungsebene |
| --- | --- | --- | --- |
| `flurstuecke` | aktuelle Flurstücke | `gml_id`, `kennzeichen`, `flur`, `nr` | `flurstuecke_beschriftung` |
| `pachtflaechen` | aktive Pachtflächen | `id`, `vertrag_id`, `vertragsnummer`, `status`, `los`, `teil`, `nutzungsart` | `pachtflaechen_beschriftung` |

- Die Beschriftungsebene enthält je Fläche einen Punkt (`ST_PointOnSurface`). Der Punkt liegt in genau einer Kachel. So erscheint jede Beschriftung einmal.
- Der Parameter `ansicht` schränkt beide Ebenen auf eine Filtervorlage ein.
- Die Antwort trägt `Cache-Control: private, max-age=30`. Der Client lädt Kacheln mit dem Zugriffstoken.
- Nach einer Live-Meldung lädt der Client die Kacheln der Pachtflächen neu und hängt dafür den Parameter `stand` an die Adresse. So greift der Zwischenspeicher des Browsers nicht.
- Flurstücke haben im Client eine fast unsichtbare Füllung (`rgba(255,255,255,0.01)`). Ohne sie träfe ein Klick ins Innere nichts (`client/src/karte/Karte.tsx`).

Die Kartenthemen der Statistik kommen als eigene Vektorkacheln unter `/statistik/themen/{code}/kacheln/{z}/{x}/{y}.mvt` (`statistik_karte.py`).

### Kartendienste: Hintergründe und Überlagerungen

Kartendienste sind fremde Dienste für Hintergrundkarten und Überlagerungen. Die Liste eines Mandanten entsteht aus vier Quellen (`kartendienste.py`, `dienste`). Eine Kennung kommt nur einmal vor.

| Quelle | Inhalt | Wo festgelegt | Beleg |
| --- | --- | --- | --- |
| Standard | basemap.de grau (`basemap_grau`) und farbig (`basemap_farbe`) als WMTS | im Code | `karte.py`, `HINTERGRUND_STANDARD` |
| Optionale Dienste | 16 Dienste: Esri World Imagery (`esri_luftbild`) und 15 freie Dienste von Bund und Ländern (TopPlusOpen, Schutzgebiete, Luftbilder der Länder). Jeder Mandant schaltet sie einzeln ein. | Liste im Code; eingeschaltete Kennungen in `pacht.einstellung`, Schlüssel `karte.optionale_dienste` | `karte.py`, `OPTIONALE_DIENSTE`; `kartendienste.py`, `KEY_OPTIONAL` |
| Eigene Dienste | Dienste, die die Fachadministration in den Stammdaten einrichtet; Kennung `eigen_<n>` | `pacht.einstellung`, Schlüssel `karte.eigene_dienste` | `kartendienste.py`, `KEY_EIGEN` |
| Dienste des Betriebs | weitere Dienste je Mandant, zum Beispiel ein Luftbild des Landes | Steuerdatenbank, `mandant.einstellungen`, Schlüssel `hintergrund` | `kartendienste.py` |

Felder eines Dienstes:

| Feld | Bedeutung |
| --- | --- |
| `id`, `titel` | Kennung und Anzeigename |
| `typ` | `wms`, `wmts` oder `arcgis` (ArcGIS-REST-MapServer) |
| `url`, `layer` | Adresse und Ebene |
| `quelle` | Quellenvermerk |
| `art` | `hintergrund` (Vorgabe) oder `ueberlagerung` |
| `matrixset`, `format`, `stil` | optional |
| `dpi` | Druckauflösung, Vorgabe 200 |
| `max_px` | größte Bildkante eines Abrufs, Vorgabe 4.000 |
| `zeitlimit` | Sekunden je Abruf |

In der Karte gilt (`client/src/karte/Karte.tsx`):

- Die Hintergrundauswahl zeigt nur Dienste der Art `hintergrund`. Überlagerungen schaltet das Menü *Überlagerungen*.
- Die Wahl der Überlagerungen merkt der Browser im `localStorage` unter `pacht-ueberlagerung-<mandant>`.
- Die Ebenen liegen so übereinander: Hintergrund (zIndex −2), Überlagerungen (zIndex −1), darüber die Vektorebenen.
- Die Bilder der Dienste lädt der Browser direkt beim Anbieter. ArcGIS-Dienste bindet er über `ol/source/TileArcGISRest` ein.

Eigene Dienste pflegt die Fachadministration über `/stammdaten/kartendienste/…`. `erkunden` liest die Ebenen aus den Capabilities des Dienstes und meldet mit `passt`, ob eine Ebene EPSG:25832 anbietet. Beim Anlegen und Ändern holt der Server ein Probebild aus der Mitte des Gemeindegebiets. Gelingt das nicht, antwortet er mit 422 (`stammdaten.py`). Die Prüfung der Adressen eigener Dienste steht in Kapitel 8.

### Filtervorlagen

Eine Filtervorlage ist ein gespeicherter Kartenfilter in der Tabelle `pacht.alkis_filter_preset` (Kapitel 2). Sie gilt für Karte, Vertrags- und Pächterliste, Kartenkopie und Serien-Lagepläne.

| Thema | Regel | Beleg |
| --- | --- | --- |
| Anwenden | Angewendet werden nur die gespeicherten Regeln (`rules_json`). Der Kern übersetzt sie in SQL. Werte werden maskiert, Felder und Vergleiche stammen aus Katalogen. | `karte.py`, `ansicht_sql`; C / `pachtkern/kartenfilter_regeln.py` |
| Frei bearbeitetes SQL | Eine Filtervorlage ohne Regeln wendet die Web-Anwendung nicht an (422). So gelangt über gespeicherte Filtervorlagen kein SQL in die API. | `karte.py`, `ansicht_sql` |
| Prüfung | Die Regeln werden vor jeder Übersetzung so geprüft wie beim Speichern. Das gilt auch für Filtervorlagen aus einer eingespielten GeoPackage-Sicherung. Ungültige ergeben 422 und erscheinen in `/ansichten` mit `anwendbar: false`. | `karte.py`, `gueltige_regeln`; `ansichten.py`, `pruefen` |
| Regelarten | ALKIS-Merkmal, Pachtdaten (`pacht:…`), räumlich (`raum` mit `wkt` in EPSG:25832) | `ansichten.py` |
| Grenzen | höchstens 30 Regeln je Filtervorlage; Zählen mit Zeitlimit 10 s; WKT eines Gebiets höchstens 400.000 Zeichen | `ansichten.py`, `MAX_REGELN`, `ZEITLIMIT_MS`, `MAX_WKT` |
| Gebiete | Der Server bildet die Vereinigung in PostGIS und vereinfacht sie, bis das WKT unter der Grenze liegt. GeoJSON kommt in EPSG:25832 (Angabe `crs`) oder in WGS 84. | `ansichten.py`, `gebiet` |
| Speichern | schreibt zusätzlich `sql_subset` aus den Regeln; `ist_aktiv` bleibt unberührt | `ansichten.py`, `speichern` |
| Persönliche Wahl | persönliche Einstellung `ansicht`; das Löschen einer Filtervorlage nimmt sie bei allen zurück | `ansichten.py`, `EINSTELLUNG`; `client/src/ansicht.ts` |
| Listen | `GET /vertraege?ansicht=` liefert Verträge mit mindestens einer aktiven Pachtfläche der Filtervorlage, `GET /paechter?ansicht=` deren Pächter. | `ansichten.py`, `vertrag_ids`, `paechter_ids` |

### Zeichnen in der Karte

Angezeigt wird immer aus den Kacheln. Zum Zeichnen und Fangen lädt der Client die Geometrien des Ausschnitts vollständig.

| Thema | Regel | Beleg |
| --- | --- | --- |
| Ausschnitt | `GET /karte/ausschnitt?bbox=x1,y1,x2,y2` liefert Flurstücke, aktive Pachtflächen (mit `version`) und Teilflächen als GeoJSON. | `geometrie.py`, `ausschnitt` |
| Grenzen | höchstens 3.000 m Kantenlänge und 4.000 Objekte je Ebene, sonst 422 „weiter hineinzoomen“ | `geometrie.py`, `MAX_KANTE_M`, `MAX_OBJEKTE` |
| Zeichenebene | Der Client legt alle Fangobjekte und die Schnittpunkte ihrer Kanten in eine einzige Fangquelle. So gewinnt der nächste Punkt. Rückgängig und Wiederholen arbeiten auf einer Liste von Geometrie-Ständen. Das Werkzeug `linien` zeichnet mehrere Linien. | `client/src/karte/zeichnen.ts` |
| Neustart | Die Zeichenebene startet neu, wenn sich `zeichnen.schluessel` ändert. | `client/src/karte/Karte.tsx` |
| Prüfung | `POST /geometrie/pruefen` prüft Fläche, Gültigkeit, betroffene Flurstücke, Fläche außerhalb von Flurstücken und Überlappung mit anderen Pachtflächen. Ein Flurstück gilt ab 98 % Überdeckung als ganz betroffen. | `geometrie.py`, `GANZ_ANTEIL`; `client/src/karte/Pruefung.tsx` |
| Ohne Maus zeichnen | Zeichnen mit der Tastatur | `client/src/karte/OhneZeiger.tsx` |
| Standort | OpenLayers-Geolocation in EPSG:25832 mit Genauigkeitskreis, „Zum Standort“ und „Folgen“. Die Komponente `Karte` meldet Positionen über `onStandort` und die Kartenmitte nach jeder Bewegung über `onMitte`. | `client/src/karte/standort.ts`, `Karte.tsx` |
| Mehrfachauswahl | `Karte.onFlurstueck(gml, zusatz)` meldet einen Klick auf ein Flurstück und ob Strg, Umschalt oder Cmd gedrückt war. Der Hook `useZusammenhang` fragt `GET /gliederung/zusammenhang`. Die Eigenschaft `teile` zeigt die Teile einer Aufteilung. | `client/src/karte/Karte.tsx`, `client/src/flurstuecke/FlurstueckAufteilen.tsx` |

### Druckebenen

Lageplan und Kartenkopie holen die Kartendienste auf dem Server in Druckauflösung (`kartendienste.py`).

| Thema | Regel | Beleg |
| --- | --- | --- |
| Auswahl | `pacht.einstellung`, Schlüssel `lageplan.web_ebenen`, enthält die Vorgabe `[{"id", "deckkraft"}]` von unten nach oben. Je Druck lässt sich die Auswahl ersetzen: Lageplan mit `?auswahl=id,id` oder `ebenen: [ids]` beim Ablegen, Kartenkopie mit `ebenen: [ids]`. | `lageplan.py`, `KEY_EBENEN`, `druck_ebenen` |
| Reihenfolge | Hintergründe liegen unten. Ohne Angabe in den Stammdaten gilt die Deckkraft 1,0 für Hintergründe und 0,7 für Überlagerungen. | `lageplan.py`, `STANDARD_DECKKRAFT` |
| Abschalten | `?ebenen=false` oder `{"ebenen": false}` druckt ohne Kartendienste. | `main.py`, `lageplan.py` |
| WMS | ein GetMap 1.3.0 in EPSG:25832 über den Kartenrahmen | `kartendienste.py` |
| WMTS | Capabilities lesen, passende Stufe wählen, Kacheln zusammensetzen und zuschneiden; höchstens 400 Kacheln je Ausschnitt | `kartendienste.py`, `MAX_KACHELN` |
| ArcGIS | `export` in EPSG:25832. Ausschnitte über 1.024 Pixel Kantenlänge holt der Server in Stücken parallel. Nach einem Serverfehler wiederholt er mit halber Auflösung, bis zu drei Versuche. | `kartendienste.py`, `ARCGIS_STUECK_PX`, `ARCGIS_VERSUCHE` |
| Einbetten | als JPEG (deckend) oder PNG (mit Transparenz) im SVG, darüber der Quellenvermerk | `lageplan.py` |
| Zwischenspeicher | je Abruf-Adresse auf dem Dateisystem (Konfiguration in Kapitel 7) | `kartendienste.py` |
| Zeitlimit | je Abruf einstellbar, Vorgabe 10 s; 30 s für den ganzen Ausschnitt | `kartendienste.py`, `GESAMT_S` |
| Gestörter Dienst | Nach einem Fehler fragt der Server den Dienst 60 s lang nicht erneut. Der Druck entsteht ohne diese Ebene. Der Hinweis steht im Kopf `X-Pacht-Hinweis` oder im Feld `hinweise`. | `kartendienste.py`, `GESTOERT_S` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.6 Live-Aktualisierung

Änderungen erscheinen in allen offenen Oberflächen ohne Neuladen. Quelle sind die Vorgänge: Jede Änderung, die einen Vorgangseintrag erzeugt, wird gemeldet.

```mermaid
flowchart LR
  P[Anwendung speichert] --> T[Trigger der Vorgänge<br/>schreibt pacht.vorgang_aktion]
  T --> N[Trigger trg_vorgang_aktion_melden:<br/>pg_notify auf Kanal pacht_aenderung]
  N -- beim COMMIT --> L[API: LISTEN-Thread<br/>je Mandant und Prozess]
  L --> S[GET /aenderungen<br/>Server-Sent Events]
  S --> C[Oberfläche: Listen, Details,<br/>Karte laden neu]
```

### Datenbank

| Thema | Regel |
| --- | --- |
| Trigger | `trg_vorgang_aktion_melden` läuft je Anweisung und fasst alle neuen Einträge der Anweisung zu einer Meldung zusammen. |
| Nutzlast | `{"objekte": [{"art", "schluessel", "bezeichnung"}], "akteur", "quelle", "ebenen"}` |
| Große Änderungen | Ist die Nutzlast länger als 7.000 Zeichen, lautet sie `{"viele": true, "objekte": []}`. |
| Zustellung | PostgreSQL stellt die Meldung erst beim Commit zu. Zurückgerollte Änderungen werden nie gemeldet. |
| Nicht gemeldet | Änderungen ohne Vorgangseintrag, zum Beispiel an Aufgaben |

Beleg: `server/migrationen/0005_aenderungsmeldung.sql`.

### API

| Thema | Regel | Beleg |
| --- | --- | --- |
| Verbindung | Je Mandant und API-Prozess hält ein Thread eine eigene Verbindung mit `LISTEN` auf den Kanälen `pacht_aenderung` und `pacht_bearbeitung`. Sie kommt nicht aus dem Pool und entsteht beim ersten Abonnenten. | `live.py`, `Lauscher` |
| Ereignisarten | `aenderung`, `bearbeitung`, `neu_laden` | `live.py` |
| Warteschlange | Jeder Ereignisstrom hat eine eigene Warteschlange mit 200 Plätzen. Ist sie voll, verwirft die API die offenen Meldungen und sendet einmal `neu_laden`. | `live.py`, `Abonnent` |
| Herzschlag | alle 25 Sekunden eine Kommentarzeile. Der Webserver trennt eine stille Verbindung nach 120 Sekunden. | `live.py`, `strom`; `client/nginx-orte.conf` |
| Abbruch der Datenbankverbindung | Der Thread verbindet neu. Die Wartezeit verdoppelt sich bis 30 Sekunden. Danach sendet er `neu_laden`, weil Meldungen in der Lücke fehlen. | `live.py`, `Lauscher.run` |
| Format | `text/event-stream`; je Ereignis eine Zeile `data:` mit JSON | `live.py`, `strom` |

### Client

| Thema | Regel | Beleg |
| --- | --- | --- |
| Strom | ein Strom je Mandant. Der Client liest ihn mit `fetch`, weil `EventSource` kein Zugriffstoken mitsenden kann. | `client/src/anmeldung.ts`, `ereignisse` |
| Neuverbindung | Wartezeit ab 1 Sekunde, verdoppelt bis 30 Sekunden; nach einer stabilen Minute wieder 1 Sekunde. Nach jeder Neuverbindung gilt `neu_laden`. | `client/src/live.ts`, `verbinden` |
| Bündeln | `useLive` fasst Meldungen zusammen, die innerhalb von 400 ms eintreffen. | `client/src/live.ts`, `useLive` |
| Was neu lädt | Vertrags- und Pächterliste, das offene Detail (nur wenn es selbst oder einer seiner Verträge betroffen ist), Vorgänge, Kennzahlen und die Kacheln der Pachtflächen | `client/src/live.ts`, `betrifft` |
| Hinweis | Im Detail steht 8 Sekunden lang „Soeben geändert von … (Quelle)“. | `client/src/LiveHinweis.tsx` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.7 Hintergrundaufgaben und Worker

Lange Arbeiten laufen als **Hintergrundaufgabe**. Die Oberfläche bleibt bedienbar. Eine **Auftragsart** ist eine Funktion, die im Code mit `@aufgabe` angemeldet ist. Eine Hintergrundaufgabe ist ein Lauf einer Auftragsart.

### Warteschlange

Die Warteschlange ist die Tabelle `pacht_job.auftrag` in der Datenbank des Mandanten. Hintergrundaufgaben und Ergebnisse bleiben so bei den Daten des Mandanten.

```mermaid
stateDiagram-v2
    [*] --> wartend: Hintergrundaufgabe anlegen (202)
    wartend --> laeuft: Worker übernimmt
    wartend --> abgebrochen: Abbrechen
    laeuft --> fertig: Ergebnis gespeichert
    laeuft --> abgebrochen: Abbrechen beim nächsten Fortschritt
    laeuft --> fehler: Fehler oder Herzschlag bleibt aus
    fertig --> [*]
    abgebrochen --> [*]
    fehler --> [*]
```

| Thema | Regel | Beleg |
| --- | --- | --- |
| Übernehmen | Der Worker holt die älteste wartende Hintergrundaufgabe mit `FOR UPDATE SKIP LOCKED`. Mehrere Worker für denselben Mandanten stören sich nicht. | `worker.py`, `_naechster` |
| Im Namen der Person | Der Worker führt die Hintergrundaufgabe mit Kennung, Name und Rollen der Person aus, die sie gestartet hat. Sie steht als Akteur in den Vorgängen. Die Quelle ist „Web-Hintergrund“. | `worker.py`, `ausfuehren` |
| Rechte | Das Recht der Auftragsart wird beim Anlegen und bei der Ausführung geprüft. | `main.py`, `auftrag_anlegen`; `worker.py`, `ausfuehren` |
| Eine Transaktion | Die Arbeit läuft in einer Transaktion. Abbruch oder Fehler verwerfen sie vollständig. | `worker.py`, `ausfuehren` |
| Fortschritt | Die Auftragsart ruft `fortschritt(i, n, text)` auf. Der Worker schreibt den Stand über eine eigene Verbindung, höchstens alle 0,25 Sekunden. Er ist sofort sichtbar. | `worker.py`, `fortschritt` |
| Abbruch | `POST /auftraege/{id}/abbrechen` beendet eine wartende Hintergrundaufgabe sofort. Bei einer laufenden Hintergrundaufgabe liefert der nächste Aufruf von `fortschritt` den Wert `False`. Die Auftragsart löst dann `Abgebrochen` aus. | `auftraege.py`, `abbrechen`; `worker.py` |
| Herzschlag | Der Worker schreibt alle 30 Sekunden einen Herzschlag. Läuft eine Hintergrundaufgabe 600 Sekunden ohne Herzschlag, beendet sie der nächste Worker als Fehler „Der Auftrag wurde unterbrochen“. | `worker.py`, `HERZSCHLAG_ALLE_S`, `HERZSCHLAG_FRIST_S`, `aufraeumen` |
| Fehlertext | An der Hintergrundaufgabe steht die erste Zeile der Fehlermeldung. | `worker.py`, `ausfuehren` |
| Verlauf | `GET /auftraege/{id}/verlauf` sendet den Stand als Server-Sent Events. Die API fragt ihn alle 0,5 Sekunden ab und sendet nur Änderungen, höchstens 30 Minuten lang. | `main.py`, `auftrag_verlauf` |
| Eigene Hintergrundaufgaben | Jede Person sieht nur ihre eigenen Hintergrundaufgaben. Die Liste zeigt die 20 neuesten. | `auftraege.py`, `lesen`, `liste` |
| Ausblenden | Die Spalte `ausgeblendet_am` hält fest, wann eine Meldung ausgeblendet wurde. Die Hintergrundaufgabe und ihr Ergebnis bleiben. Nur beendete Hintergrundaufgaben lassen sich ausblenden. | `auftraege.py`, `ausblenden` |
| Passwörter | Der Parameter `passwort` wird nie ausgegeben. Der Worker entfernt ihn beim Abschluss jeder Hintergrundaufgabe aus den Parametern. | `auftraege.py`, `oeffentlich`; `worker.py` |

### Auftragsarten

| Art | Titel | Recht | Start | Parameter | Modul |
| --- | --- | --- | --- | --- | --- |
| `integritaet_pruefen` | Integrität der Vorgänge prüfen | `vorgaenge_pruefen` | direkt | `versiegeln` | `auftraege.py` |
| `paechter_doubletten` | Pächter-Doubletten suchen | `bearbeiten` | direkt | `schwelle`, `nur_aktive` | `doubletten.py` |
| `dokumente_erschliessen` | Dokumente für die Volltextsuche erschließen | `bearbeiten` | direkt | `ocr` | `dokumente.py` |
| `dokumente_pruefen` | Dokumente der Verträge prüfen | `bearbeiten` | direkt und `POST /dokumentpruefung` | `vertragsnummer` | `dokumentpruefung.py` |
| `gliederung_pruefen` | Gliederung der Flurstücke prüfen | `bearbeiten` | direkt | keine | `gliederung_pruefung.py` |
| `sicherung_erstellen` | Sicherung erstellen (GeoPackage) | `personendaten_exportieren` | direkt und `POST /sicherung` | keine | `sicherung.py` |
| `sicherung_einspielen` | Sicherung einspielen | `bestand_verwalten` | `POST /sicherung/einspielen` | | `sicherung.py` |
| `vertragsscan_analysieren` | Vertragsscan lesen und erkennen | `bearbeiten` | `POST /vertragsscan` | | `vertragsscan.py` |
| `dokumentenordner_pruefen` | Dokumentenordner prüfen | `importieren` | `POST /dokumentenordner/pruefen` | | `dokumentenordner.py` |
| `dokumentenordner_ausfuehren` | Dokumentenordner ausführen | `importieren` | `POST /dokumentenordner/ausfuehren` | | `dokumentenordner.py` |
| `eingangsordner_verarbeiten` | Eingangsordner verarbeiten (automatisch) | `importieren` | vom Worker geplant | | `dokumentenordner.py` |
| `serien_lageplaene` | Serien-Lagepläne | `drucken` | `POST /serien-lageplaene` | | `serien_lageplaene.py` |
| `excel_pruefen` | Excel-Import: Prüflauf | `importieren` | `POST /import/excel/pruefen` | | `excel_import.py` |
| `excel_import` | Excel-Import: Bestand ergänzen | `importieren` | `POST /import/excel/import` | | `excel_import.py` |
| `excel_import_ersetzen` | Excel-Import: Bestand ersetzen | `bestand_verwalten` | `POST /import/excel/import` | | `excel_import.py` |
| `alkis_pruefen` | ALKIS-Import: Prüflauf | `bestand_verwalten` | `POST /import/alkis/pruefen` | | `alkis_import.py` |
| `alkis_import` | ALKIS-Import: Bestand aktualisieren | `bestand_verwalten` | `POST /import/alkis/import` | | `alkis_import.py` |
| `paechter_paket` | Pächter-Pakete erzeugen | `personendaten_exportieren` | `POST /paechter-paket` | | `paechter_paket.py` |
| `aussendienst_paket` | Außendienst-Paket packen | `aussendienst` | `POST /aussendienst/auftraege/{id}/paket` | | `aussendienst.py` |
| `statistik_bericht` | Statistikbericht (PDF) | `drucken` | `POST /statistik/bericht` | | `statistik_bericht.py` |
| `probelauf` | Probelauf (zählt in Schritten) | `lesen` | direkt; nur in den Umgebungen `entwicklung` und `test` | `schritte` (höchstens 100), `pause` (höchstens 0,5 s), `fehler_bei` | `auftraege.py` |

„direkt“ heißt: Die Auftragsart steht in `GET /aufgaben-arten` und lässt sich über `POST /auftraege` starten. Dieser Endpunkt nimmt nur die genannten Parameter mit passendem Typ an, dazu immer `grund`. Alles andere ergibt 400. Die übrigen Auftragsarten brauchen Angaben aus ihrer Seite, zum Beispiel eine hochgeladene Datei. Nur ihr eigener Endpunkt startet sie. Dort prüft das Fachmodul die Angaben. `POST /auftraege` lehnt sie mit 400 ab.

### Eine Auftragsart hinzufügen

1. Funktion `(db, parameter, fortschritt) -> dict` schreiben und mit `@auftraege.aufgabe(art, titel, recht)` anmelden. `direkt=False` nimmt sie aus der Liste zum Starten. `parameter={"name": typ}` nennt die Parameter für den direkten Start.
2. Das Modul in `worker.py` importieren. Der Worker kennt nur Auftragsarten aus geladenen Modulen.
3. `fortschritt(i, n, text)` regelmäßig aufrufen. Bei Rückgabe `False` die Ausnahme `auftraege.Abgebrochen` auslösen.
4. Hat die Auftragsart ein sichtbares Ergebnis, in `client/src/Auftraege.tsx` ergänzen: `zusammenfassung()` macht aus dem Ergebnis einen Satz, `ziele()` liefert die Knöpfe zum Ergebnis.

Im Worker stehen die Einstellungen des Mandanten als `db.mandant_einstellungen` und die Nummer der Hintergrundaufgabe als `db.auftrag_id` bereit. Pfade und Zugänge nimmt eine Auftragsart von dort, nie aus den Parametern.

### Worker

| Thema | Regel | Beleg |
| --- | --- | --- |
| Ein Thread je Mandant | Ein Worker-Prozess bearbeitet jeden zuständigen Mandanten in einem eigenen Thread. Eine lange Hintergrundaufgabe eines Mandanten hält die anderen nicht auf. | `worker.py`, `laufen` |
| Zeitlimit | Eine Hintergrundaufgabe läuft höchstens `PACHT_AUFTRAG_MAX_MIN` Minuten, Vorgabe 120. Danach meldet die nächste Fortschrittsmeldung einen Abbruch. Einen einzelnen langen Datenbankbefehl beendet `statement_timeout`, das der Worker auf die verbleibende Zeit setzt. Die Hintergrundaufgabe endet mit dem Fehler „Zeitlimit … überschritten“, ihre Transaktion wird verworfen. | `worker.py`, `ausfuehren`, `AUFTRAG_MAX_MIN` |
| Neue und entfernte Mandanten | Der Worker prüft alle 30 Sekunden. Ein neuer Mandant bekommt einen Thread. Ein entfernter oder deaktivierter beendet seinen Thread. | `worker.py`, `laufen`, `_kommune_laufen` |
| Worker-Gruppen | `PACHT_WORKER_MANDANTEN=a,b` beschränkt einen Worker auf diese Mandanten. `PACHT_WORKER_AUSSER=a,b` nimmt sie aus. Ohne beide bearbeitet er alle. So bekommt ein großer Mandant eigene Worker. | `worker.py`, `main` |
| Beenden | `SIGTERM` beendet den Worker sofort. Eine laufende Hintergrundaufgabe wird verworfen und nach Ablauf der Herzschlag-Frist als unterbrochen gemeldet. | `worker.py`, `_beenden` |
| Nicht erreichbarer Mandant | Der Worker schreibt eine Warnung, verwirft den Pool und bearbeitet die anderen Mandanten weiter. | `worker.py`, `schritt` |
| Bestandsaufgaben | Auftragsarten mit dem Recht `bestand_verwalten` laufen über eine eigene Verbindung mit dem Benutzer aus `PACHT_BESTAND_DB_USER`. Fehlt er am Worker, endet die Hintergrundaufgabe mit einer Fehlermeldung. Die API kennt diesen Zugang nicht (Kapitel 8). | `worker.py`, `_arbeitszugang` |

Neben den Hintergrundaufgaben erledigt der Worker je Mandant wiederkehrende Arbeiten:

| Arbeit | Takt | Beleg |
| --- | --- | --- |
| Hintergrundaufgaben ohne Herzschlag als Fehler beenden | vor jeder Hintergrundaufgabe | `worker.py`, `aufraeumen` |
| Dateien der Server-Zwischenablage löschen, die älter als 7 Tage sind | vor jeder Hintergrundaufgabe | `vertragsscan.py`, `aufraeumen` |
| Eingangsordner verarbeiten | nach `eingangsordner_takt_minuten` des Mandanten | `worker.py`, `_eingang_planen` |
| Kennzahlen als Stichtag des Monats speichern | Prüfung stündlich, Speichern einmal je Monat; abschaltbar mit `statistik_stichtag_monatlich: false` | `worker.py`, `_stichtag_planen` |
| Zugriffsprotokoll nach Ablauf der Frist bereinigen | einmal am Tag | `worker.py`, `_zugriffe_bereinigen` |

### Server-Zwischenablage

Hochgeladene Dateien, die eine Hintergrundaufgabe verarbeitet, und Ergebnisdateien einer Hintergrundaufgabe liegen in der Server-Zwischenablage `pacht_job.datei`.

| Thema | Regel | Beleg |
| --- | --- | --- |
| Besitz | Eine Datei liest nur die Person, die sie angelegt hat. | `zwischenablage.py`, `lesen` |
| Große Dateien | Der Inhalt liegt in Teilen von 16 MB in `pacht_job.datei_teil`. Ein einzelner `bytea`-Wert scheitert über psycopg2 ab rund 256 MB. | `zwischenablage.py`, `TEIL` |
| Zweck | Die Spalte `zweck` trennt die Verwendungen. Der Vertragsscan sieht nur eigene Zeilen mit `zweck = 'vertragsscan'`. Fremde Uploads ergeben 404. | `vertragsscan.py`, `ZWECK` |
| Stapel | Die Dateien eines hochgeladenen Ordners tragen dieselbe Kennung in `stapel` und ihren Pfad im Ordner in `relativ`. | `dokumentenordner.py` |
| Aufbewahrung | 7 Tage. Danach löscht der Worker die Datei. | `vertragsscan.py`, `AUFBEWAHRUNG_TAGE` |
| Inhalt | Vertragsscans, Stapel und Pläne des Dokumentenordners, GeoPackage-Sicherungen, NAS- und Excel-Dateien, Gebietsdateien, ZIP der Serien-Lagepläne, Pächter-Pakete mit Passwortliste, Statistikberichte | Fachmodule |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.8 Fachmodule

Dieser Abschnitt hält fest, was ein Fachmodul technisch über den Kern hinaus tut. Die Fachregeln selbst stehen in Kapitel 2.

### Suche und Auswertungen

| Thema | Regel | Beleg |
| --- | --- | --- |
| Globale Suche | sucht ab 2 Zeichen in einem Zug in Verträgen, Pächtern, Flurstücken und im Volltext der Dokumente. Je Gruppe kommen die besten 6 Treffer und die Zahl weiterer. | `suche.py`, `JE_GRUPPE`, `MINDESTLAENGE` |
| Verträge in der Suche | Vertragsnummer, Pächter, Aktenzeichen und Flurstücke der Lose; nur aktuelle Versionen. Die genaue Nummer steht zuerst, dann Nummern mit diesem Anfang. Der Grund des Treffers steht dabei. | `suche.py` |
| Flurstücke in der Suche | nur, wenn der Text Ziffern enthält. Reiner Text gälte sonst als Eigentümer. | `suche.py` |
| Flurstückssuche | Syntax des Kerns: `102`, `102/1`, `Flur 3 102`, Gemarkungsname oder -nummer davor, Flurstückskennzeichen oder Eigentümer; mehrere Teile mit „;“ | `flurstuecke.py`; C / `pachtkern/flurstueck_suche.py` |
| Doubletten | Arbeitsliste ist das Ergebnis des jüngsten Suchlaufs, bereinigt um gelöschte, als „keine Doublette“ markierte und seit dem Lauf vereinigte Pächter (Aktion `PAECHTER_VEREINIGT`). | `doubletten.py` |
| Auswertungen | Eingebaute und Baukasten-Auswertungen erzeugt der Code mit Parametern. Sie laufen in der Transaktion der Anfrage mit Zeitlimit 30 s und höchstens 5.000 Zeilen. | `statistik.py`, `ZEITLIMIT_MS`, `ZEILEN_MAX` |
| Frei geschriebenes SQL | läuft über eine eigene, schreibgeschützte Verbindung des Auswertungsbenutzers (Kapitel 8). Ohne diesen Benutzer antwortet die API mit 503, bei einem Fehler der Abfrage mit 422. | `statistik.py`; `main.py`, `auswertung_verbinder` |
| Fachdienst der Statistik | `WebStatistik` erbt vom Fachdienst des Kerns. Es ändert zur Laufzeit kein Schema. `darf_sql` entspricht dem Recht `eigene_auswertungen`. | `statistik.py`, `WebStatistik` |
| Statistikbericht | HTML mit WeasyPrint; Diagramme als SVG: Balken, Balken quer, Kreis, Linie | `statistik_bericht.py` |
| Kartenthemen | Abfragen aus dem Kern; Export als GeoPackage über `sqlite3` mit der Tabelle `layer_styles` (QML, kategorisiert nach `klasse`) | `statistik_karte.py`; C / `pachtkern/statistik_karte.py` |
| Vorgangsjournal | CSV mit Semikolon, UTF-8 mit BOM, höchstens 5.000 Zeilen | `vorgaenge.py`, `JOURNAL_MAX` |
| Vorgangsauszug | Inhalt aus dem Kern, PDF mit WeasyPrint | `vorgaenge.py`; C / `pachtkern/vorgang_auszug.py` |
| Integrität | `GET /integritaet` liefert die letzte Prüfung des Mandanten (Hintergrundaufgabe `integritaet_pruefen`, gleich von wem) und die Zahl der unversiegelten Einträge. Die Prüfung vergleicht Anzahl und letzte Prüfsumme mit der vorigen erfolgreichen Prüfung. | `vorgaenge.py`, `letzte_pruefung`; `auftraege.py`, `integritaet_pruefen` |
| Aufgaben | „Meine“ Aufgaben sind die, deren zuständiger Bearbeiter (Stammdaten *Ersteller*) den Anmeldenamen der angemeldeten Person trägt. Die Listenauswahl `faellig` zeigt die eigenen zuerst. | `aufgaben.py` |
| Stammdaten | Die Pflege von Erstellern, Vertragsarten, Nutzungsarten und Einstellungen erzeugt keine Vorgangseinträge. | `stammdaten.py` |
| Stammdaten, Einstellungen | `PUT /stammdaten/einstellungen` nimmt `pachtzins_berechnet`, `leere_lose` (`beenden` oder `loeschen`) und `aufgaben` (`vorlauf_tage`, `vorschlaege`, `kategorien`) an und ändert nur die übergebenen Teile. | `stammdaten.py` |
| Aktionskatalog | Änderbar sind Bezeichnung und Begründungsregel. Technische Einträge haben keine Begründungsregel (422). | `stammdaten.py` |

### Dokumente

| Thema | Regel | Beleg |
| --- | --- | --- |
| Hochladbare Arten | `SONSTIGES` und `VERTRAG_SCAN`. Lageplan und Vertragstext entstehen in der Anwendung. | `dokumente.py`, `HOCHLADBAR` |
| Vorschau | nur für PDF, Bilder und Text. Alle anderen Formate werden heruntergeladen. | `dokumente.py`, `VORSCHAU` |
| Dateiablage, Pfade | Bei der Ablage `DATEISYSTEM` steht in der Datenbank der Pfad aus Sicht des Arbeitsplatzes, zum Beispiel `Z:\Pacht\…`. Der Server übersetzt ihn über die Pfadzuordnung auf seinen eigenen Pfad. Beim Schreiben speichert er wieder den Pfad des Arbeitsplatzes. | `ablage_pfade.py`, `dokumente.py` |
| Dateiablage, Zuordnung | Bei Windows-Pfaden spielt Groß- und Kleinschreibung keine Rolle. Beim Lesen gilt die längste passende Zuordnung, beim Schreiben der erste Eintrag. Ohne Zuordnung gibt es keine Dateisystem-Ablage (409 mit verständlicher Meldung). Die Konfiguration steht in Kapitel 7, der Schutz der Pfade in Kapitel 8. | `ablage_pfade.py`, `dokumente.py` |
| Löschen | Die Datei der Dateiablage entfällt erst nach dem Commit. | `dokumente.py`; `transaktion.py`, `nach_commit` |
| Volltext | Beim Hochladen liest der Server die Textebene eines PDF mit pypdfium2 und schreibt sie nach `pacht.dokument_text`. Die Hintergrundaufgabe `dokumente_erschliessen` holt das für vorhandene Dokumente nach, bei Scans ohne Textebene mit Texterkennung. Der Parameter `ocr: false` schaltet die Texterkennung ab. | `dokumente.py` |
| Volltextsuche | `websearch_to_tsquery('german', …)` auf der Spalte `suchvektor`; Auszug mit « » um die Treffer | `dokumente.py` |
| Vertragsscan, Analyse | Das PDF kommt in die Server-Zwischenablage. Die Hintergrundaufgabe `vertragsscan_analysieren` liest es mit Texterkennung (Tesseract mit deutschem Sprachpaket). Das Ergebnis enthält erkannte Felder mit Sicherheit und Fundstelle, Flurstücke mit ALKIS-Kandidaten sowie Vorschläge für Pächter und Vertrag. | `vertragsscan.py`; C / `pachtkern/vertragsscan.py`; `server/Dockerfile` |
| Vertragsscan, Übernahme | `anlegen` erzeugt einen neuen Vertrag im Status Entwurf, bei Bedarf mit neuem Pächter und Pachtlosen aus ALKIS. `zuordnen` legt den Scan als neue Version an einem vorhandenen Vertrag ab und übernimmt die gewählten Werte. Danach steht der Text in `pacht.dokument_text`, und die Server-Zwischenablage ist leer. Die Quelle der Vorgänge ist „Web – Vertragsscan“. | `vertragsscan.py` |
| Dokumentenordner, Quelle | ein hochgeladener Ordner als Stapel (einzelne PDF mit Pfad oder ein ZIP, aus dem der Server nur PDF mit bereinigten Pfaden entpackt) oder der Eingangsordner des Mandanten am Server | `dokumentenordner.py` |
| Dokumentenordner, Grenzen | höchstens 2.000 Dateien je Durchgang | `dokumentenordner.py`, `MAX_DATEIEN` |
| Dokumentenordner, Plan | `dokumentenordner_pruefen` speichert den Plan mit dem erkannten Text als private Zeile der Server-Zwischenablage. Nur die prüfende Person kann ihn ausführen. Er gilt 24 Stunden. | `dokumentenordner.py`, `PLAN_GUELTIG` |
| Dokumentenordner, Ausführen | `dokumentenordner_ausfuehren` setzt genau diesen Plan um. Es arbeitet auf Kopien in einem Arbeitsordner und prüft jede Datei per MD5 gegen die Prüfung. Es speichert den Volltext und bei Dateiablage den Pfad des Arbeitsplatzes. | `dokumentenordner.py` |
| Eingangsordner, Planung | Den Pfad nimmt der Worker aus `mandant.einstellungen`, nie aus Parametern. Mit Takt plant er die Hintergrundaufgabe `eingangsordner_verarbeiten` selbst, aber nur, wenn sich der Fingerabdruck der PDF (Pfad, Größe, Änderungszeit) seit dem letzten Lauf geändert hat. | `dokumentenordner.py`, `automatisch_planen` |
| Eingangsordner, Lauf | Die Hintergrundaufgabe prüft und führt gleich aus, nur für eindeutig klassifizierte Dokumente. Akteur ist „Eingangsordner automatisch“. | `dokumentenordner.py`, `automatisch`, `AUTO_AKTEUR` |
| Eingangsordner, Ablage | Abgelegte Dateien verschiebt der Worker erst nach dem Commit nach „Pachtverwaltung - bearbeitete Dokumente/<Vertrag>/“ und legt dort das Protokoll ab. Ein Abbruch verwirft alles. | `dokumentenordner.py` |
| Dokumentprüfung | Die Hintergrundaufgabe `dokumente_pruefen` legt eine Aufgabe an und speichert das Ergebnis als ihre Prüfliste in `pacht.aufgabe_pruefliste`. Beim Öffnen bewertet der Server die Liste gegen den aktuellen Stand neu. | `dokumentpruefung.py`; C / `pachtkern/dokument_pruefung.py` |

### Vertragstext

| Thema | Regel | Beleg |
| --- | --- | --- |
| Web-Format | Der Entwurf trägt die Kennung `format: "web-1"`. Der Inhalt ist bereinigtes HTML: `p`, `h1` bis `h4` (mit Ausrichtung und Seitenumbruch davor), Listen, Tabellen, `strong`, `em`, `u`, `s`, Farbe und eingebettete Bilder. Alles andere entfällt. | `vertragstext_format.py`, `FORMAT` |
| Fremdes HTML | Qt-HTML wird beim Laden umgewandelt und beim Speichern bereinigt. Farben in der Schreibweise `rgb()` rechnet die Bereinigung in `#rrggbb` um. | `vertragstext_format.py` |
| Platzhalter | Schreibweise «Gruppe.Feld». Platzhalter, Nummerierung und Zusammensetzen sind die des Kerns. | C / `pachtkern/vertragstext.py` |
| PDF | WeasyPrint mit CSS-Seitenregeln: Ränder, Kopf- und Fußzeile als laufende Elemente, eigener Kopf der ersten Seite, „Seite x von y“ über Seitenzähler. Ein Umbruch am ersten Absatz eines Abschnitts gilt für dessen Überschrift. | `vertragstext_druck.py` |
| ODT | erzeugt der Server selbst, mit Kopf- und Fußzeile und Seitenfeldern | `vertragstext_druck.py` |
| Schriftname | Der Schriftname des Layouts steht im Stylesheet. Erlaubt sind Buchstaben, Ziffern, Leerzeichen, Punkt und Bindestrich. Beim Speichern ergibt ein anderer Name 422. Im Satz gilt für einen ungültigen Namen die Standardschrift. | `vertragstext.py`, `pdf_satz.py` |
| Tabellenrahmen | sind im Stylesheet fest angegeben und hängen nicht von den Voreinstellungen von WeasyPrint ab. | `vertragstext_druck.py` |
| Endfassung | neue aktive Version der Dokumentart `VERTRAGSTEXT` mit Metadaten (Vorlage, Bausteine, eingefrorene Werte, Entwurf als Quelle, `satz: "web"`), dazu der Volltext | `vertragstext.py` |
| Umstellung auf das Web-Format | `POST /vertragstext-umstellung` mit `{"aktiv": true}` bringt Bausteine (als neue Version), Kopf- und Fußzeilen der Vorlagen und Entwürfe ins Web-Format und setzt in `pacht.einstellung` den Schlüssel `vertragstext.bearbeitung` auf `web`. | `vertragstext.py` |
| Bearbeitung nur im Web | Steht `vertragstext.bearbeitung` auf `web`, lehnt der Fachdienst des Kerns jedes Schreiben aus anderen Programmen ab (`VertragstextGesperrt`). Der Server ruft ihn mit `sperre_beachten=False` auf. `{"aktiv": false}` hebt die Sperre auf. | `vertragstext.py`; C / `pachtkern/vertragstext.py` |
| Editor | TipTap. Der Seitenumbruch ist ein Attribut von Absatz und Überschrift (`page-break-before: always`). Platzhalter sind Text mit Hervorhebung und Autovervollständigung (`@tiptap/suggestion`, Auslöser „{“). | `client/src/vertragstext/TextEditor.tsx` |
| PDF-Erzeugung allgemein | Jedes PDF entsteht über `pdf_satz.html_zu_pdf()`, nie direkt über `weasyprint.HTML`. Die Funktion lädt nur eingebettete Inhalte (`data:`). Text, der in ein `<style>`-Element gelangt, geht nur über `css_text()` hinein. Die Begründung steht in Kapitel 8. | `pdf_satz.py` |

### Pachtflächen und Gliederung

| Thema | Regel | Beleg |
| --- | --- | --- |
| Pachtfläche anlegen | aus ganzen Flurstücken, als ein Los, über `pacht.fn_create_pacht_flaeche_from_alkis`. Ohne Pachtzinsberechnung aus den Pachtlosen gilt der Standardpreis der Nutzungsart. | `pachtflaechen.py` |
| Zuschnitt | rechnet in der freien Fläche: `frei`, `abschneiden`, `ausschneiden` | `pachtflaechen.py`; C / `pachtkern/teilflaeche_teilen.py` |
| Umriss speichern | prüft die Zeilenversion, schneidet erneut auf die freie Fläche zu und speichert über die Fachdienste des Kerns. Die Trigger schreiben Revisions-Log und Vorgang. | `pachtflaechen.py`, `aendern` |
| Status und Verschmelzen | Beenden, Reaktivieren, Löschen, Verschmelzen und Vertragswechsel sind dünne Schichten über den Fachdiensten des Kerns. Der Fachdienst verlangt immer einen Grund (422 mit `begruendung_noetig`). | `pachtflaechen.py` |
| Reihenfolge der Routen | Die festen Routen `/pachtflaechen/status…` und `/pachtflaechen/verschmelzen…` stehen in `main.py` vor `/pachtflaechen/{pid}`. | `main.py` |
| Gemeinsame Grenze, Nachbarn | aktive Pachtflächen mit mindestens 0,5 m gemeinsamer Grenze, Toleranz 0,05 m | `pachtflaechen.py`, `GRENZE_MIN_M`, `GRENZE_TOLERANZ_M` |
| Gemeinsame Grenze, Rechnung | A' = Eingabe ∩ (A ∪ B). B' = (B − A') ∪ die an B grenzenden Teile von (A − A'). Splitter unter 0,5 m² entfallen. Zuerst wird die kleiner werdende Fläche gesetzt. | `pachtflaechen.py` |
| Teilen | `POST /geometrie/teilen` und `POST /gliederung/teile` rechnen in PostGIS (`ST_Split`, `ST_Polygonize`). | C / `pachtkern/teilflaeche_teilen.py` |
| Aufteilen | Das `wkt` der Teile geht unverändert vom Server zum Client und zurück. Der Fachdienst prüft Überdeckung, Lücken und Zuordnung. Eine Begründung ist nur nötig, wenn Lose kleiner werden oder leer ausgehen. | `gliederung.py` |
| Zusammenhang | `GET /gliederung/zusammenhang` prüft, ob die Vereinigung der Flurstücke eine Fläche ist, und nennt Flurstücke, die nicht angrenzen. „Gebiet aufteilen“ umfasst höchstens 30 Flurstücke. | `gliederung.py`; `gliederung_pruefung.py`, `MAX_GEBIET` |
| Gliederung prüfen | Die Hintergrundaufgabe `gliederung_pruefen` speichert höchstens 500 Befunde. `GET /gliederung/befunde` sieht je Flurstück neu nach. Erledigtes fällt heraus. | `gliederung_pruefung.py`, `MAX_BEFUNDE` |
| Reparieren | je Flurstück im eigenen Savepoint, höchstens 200 Flurstücke je Aufruf. Ein Fehler steht im Ergebnis, die übrigen laufen weiter. | `gliederung_pruefung.py`, `MAX_REPARATUR` |
| Hinweise am Vertrag | `flaechenhinweise` prüft höchstens 60 Flurstücke eines Vertrags. | `gliederung_pruefung.py`, `MAX_FLURSTUECKE_VERTRAG` |
| ALKIS-Fortführung | Erkennen über die Datenbanksicht `pacht.v_alkis_fortfuehrung_konflikte`, in der API zu einem Fall je Pachtfläche gruppiert. Übernehmen mit `pacht.fn_resolve_alkis_fortfuehrung`. Der Vermerk ist der Grund im Vorgang. Höchstens 200 Fälle je Aufruf. | `fortfuehrungen.py`, `MAX_SAMMEL` |
| Zurückstellen | Arbeitsstand nur der Web-Anwendung in `pacht.fortfuehrung_zurueckgestellt`. Die Zeile entfällt mit der Übernahme oder dem Löschen der Pachtfläche. Sie gehört nicht zur GeoPackage-Sicherung. | `fortfuehrungen.py`; `server/migrationen/0014_fortfuehrung_zurueckgestellt.sql` |

### Lageplan, Kartenkopie, Serien-Lagepläne

| Thema | Regel | Beleg |
| --- | --- | --- |
| Blattplanung und Texte | aus dem Kern | C / `pachtkern/lageplan_blatt.py`, `lageplan_daten.py`, `kartenkopie.py` |
| Renderer | schreibt das Blatt als SVG in Papier-Millimetern. Shapely rechnet den Beschnitt. Den Beschriftungspunkt einer Fläche bestimmt `polylabel`. | `lageplan.py` |
| Beschriftung | gemessen mit der Schrift DejaVu Sans über Pillow. Sie bricht an Wortgrenzen um und verkleinert in halben Punkten bis zur Mindestgröße. Passt die Beschriftung einer Fläche dann noch nicht, steht sie in voller Größe über die Fläche hinaus, sofern sie nichts anderes verdeckt. `textblock()` passt das Schriftfeld in seine Höhe ein. | `lageplan.py`, `SCHRIFT`, `umbrechen`, `beschriftung_zeilen`, `textblock` |
| Ausgabe | PDF über WeasyPrint (SVG als Bild je Seite, Vektor), PNG daraus über pdfium | `lageplan.py` |
| Ablegen | `POST /vertraege/{nummer}/lageplan` legt je Blatt ein SVG der Dokumentart `LAGEPLAN` ab und ersetzt die vorhandenen. Die Metadaten tragen `renderer: web`. | `lageplan.py`, `ablegen` |
| Ersteller | gewählt, sonst über den Anmeldenamen, sonst Standard, sonst Name aus dem Zugriffstoken | `lageplan.py` |
| Kartenkopie, Auswahl | `ansicht`, `bbox`, `vertraege` (Nummern), `liste` (`{suche, status, filter}`, löst die Vertragsliste vollständig auf), `pachtflaechen` oder `flurstuecke`; höchstens 20.000 Objekte | `kartenkopie.py`, `Anfrage`, `MAX_OBJEKTE` |
| Kartenkopie, Kartenteil | gemeinsam mit dem Lageplan. Flurstücke sind bis 1:5.000 beschriftet. In kleineren Maßstäben werden sie vereinfacht (0,1 mm auf dem Papier) und nicht beschriftet. | `kartenkopie.py`, `lageplan.py` |
| Kartenkopie, Aufbau | Einstellungen (`kartenkopie.textblock`), Platzhalter und Texte kommen aus dem Kern. Im Server entstehen die Auswahl, die zusammenhängenden Gruppen (`gruppen()` mit Shapely), der Umbruch des Textblocks mit gemessener Schriftbreite, Nordpfeil und Maßstabsleiste. Das PDF setzt jede Seite in der Größe ihres Blatts. | `kartenkopie.py`, `lageplan.py`; C / `pachtkern/kartenkopie.py` |
| Kartenkopie, Formate | `pdf`, `png`, `svg` | `kartenkopie.py`, `FORMATE` |
| Serien-Lagepläne | Auswahl wie die Kartenkopie; Verträge mit aktiven Pachtflächen, höchstens 500. Beim Ausführen bestimmt die Hintergrundaufgabe die Auswahl neu. Das Ergebnis ist ein ZIP in der Server-Zwischenablage oder die Ablage an den Verträgen. Eine Transaktion: Nach einem Abbruch ist nichts abgelegt. Jeder Vertrag läuft in einem eigenen Savepoint; ein fachlicher oder technischer Fehler nimmt nur diesen Vertrag zurück, nur Abbrechen, Zeitlimit und eine verlorene Datenbankverbindung beenden den ganzen Auftrag. Der Prüflauf (`pruefen`) plant, zeichnet und setzt jeden Vertrag als PDF, ohne Kartenebenen, ZIP und Ablage. | `serien_lageplaene.py`, `MAX_VERTRAEGE` |
| Übergabe im Client | Karte und Vertragsliste geben ihre Auswahl über `client/src/uebergabe.ts` an Kartenkopie und Serien-Lagepläne weiter. | `client/src/uebergabe.ts` |

### Importe, GeoPackage-Sicherung, räumliche Abfrage, Pächter-Paket

| Thema | Regel | Beleg |
| --- | --- | --- |
| Excel-Import, Ablauf | Datei hochladen → Blatt und Spalten wählen → Prüflauf → denselben Prüflauf übernehmen. Der Import nimmt die Datei und Zuordnung des Prüflaufs. | `excel_import.py` |
| Excel-Import, Formate | `.xlsx`, `.ods`, `.csv` | `excel_import.py`, `ENDUNGEN` |
| Excel-Import, Vorgaben | je Mandant in `pacht.einstellung`: `import.alkis_praefix`, `import.vertrags_praefix`, `import.paechter_praefix`, `import.ort`. Das ALKIS-Präfix schlägt der Server aus dem häufigsten Kennzeichen vor. | `excel_import.py`, `VORGABEN` |
| Excel-Import, Vorgänge | Grund „Excel-Import „Datei““, wenn keine Begründung angegeben ist; Quelle „Web-Hintergrund – Excel-Import“ | `excel_import.py`, `transaktion.py` |
| Excel-Import, Ersetzen | verlangt `bestand_verwalten` und eine Begründung. Vorher entsteht automatisch eine GeoPackage-Sicherung. | `excel_import.py`, `import_beauftragen` |
| ALKIS-Import | Der Importer des Kerns ist geteilt in `nas_lesen` (ohne Datenbank, Fortschritt über die Dateiposition) und `alkis_schreiben`. Der Import schreibt nur den ALKIS-Bestand. Das Ergebnis nennt die offenen Fortführungen. | `alkis_import.py`; C / `pachtkern/nas_importer.py` |
| GML ohne GDAL | Der Kern wandelt GML-Flächen selbst um und übernimmt für Kreisbögen die Schrittregel von GDAL: Schritte von höchstens 4°, ungerade Anzahl, mindestens 7. | C / `pachtkern/gml_geometrie.py` |
| GeoPackage-Sicherung | `sicherung_erstellen` schreibt ein GeoPackage in die Server-Zwischenablage. `sicherung_einspielen` führt zusammen oder ersetzt. Beim Ersetzen entsteht vorher automatisch eine GeoPackage-Sicherung, und eine Begründung ist nötig. Danach prüft die Hintergrundaufgabe die Prüfkette. | `sicherung.py`; C / `pachtkern/geopackage_transfer.py` |
| GeoPackage-Sicherung, Grenze | nur bei Dokumentablage in der Datenbank. Bei Dateisystem-Ablage antwortet die API mit 422. | `sicherung.py`, `_ablage_pruefen` |
| Räumliche Abfrage, Gebiete | `pacht.gebiet` mit Teilen in `pacht.gebiet_teil`. Ein Gebiet ohne `gespeichert` gehört der anlegenden Person und wird nach einem Tag entfernt. | `raeumliche_abfrage.py`; `server/migrationen/0015_gebiete.sql` |
| Räumliche Abfrage, Dateien | GeoJSON (`crs` oder WGS 84), GeoPackage über `sqlite3`, Shape im ZIP über pyshp (Kodierung aus `.cpg`, Koordinatensystem aus `.prj`, sonst zur Wahl). Höchstens 50 Ebenen und 5.000 Teile. Ein GeoPackage liest der Server mit Zeitlimit 20 s. | `raeumliche_abfrage.py`, `MAX_EBENEN`, `MAX_TEILE`, `GPKG_FRIST_S` |
| Räumliche Abfrage, WFS | nur Dienste aus `mandant.einstellungen`, Schlüssel `wfs`. GetFeature 2.0.0 im Ausschnitt um die Pachtflächen mit 2.000 m Rand, erst als GeoJSON, sonst als GML. Zeitlimit 30 s. | `raeumliche_abfrage.py`, `WFS_RAND_M`, `WFS_ZEITLIMIT_S` |
| Räumliche Abfrage, Auswertung | in PostGIS mit Zeitlimit 30 s; Abstand höchstens 50.000 m. Bei „vollständig im Gebiet“ gilt eine Toleranz von 0,5 m² oder 0,01 % der Fläche, je nachdem, was größer ist. Die Kurzform `gebiet:modus:abstand:mindestanteil:nur_aktive` ist der Parameter `raum` der Vertragsliste und der Listenauswahl von Kartenkopie und Serien-Lageplänen. | `raeumliche_abfrage.py`, `ZEITLIMIT_MS`, `MAX_ABSTAND_M`, `als_text` |
| Räumliche Abfrage, Anzeige | Ab 50.000 Stützpunkten vereinfacht der Server die Geometrie für die Karte. | `raeumliche_abfrage.py`, `ANZEIGE_MAX_PUNKTE` |
| Pächter-Paket | höchstens 200 Pächter je Hintergrundaufgabe. ZIP und Passwortliste liegen in der Server-Zwischenablage. Passwörter stehen nie im Ergebnis. | `paechter_paket.py`, `MAX_PAECHTER` |
| Pächter-Paket, Versand | nur mit dem Schlüssel `smtp` in `mandant.einstellungen`, sonst 422. Der Anhang ist höchstens so groß wie `PACHT_MAIL_MAX_MB` (Vorgabe 20). Die Nachricht nennt das Passwort nicht. | `paechter_paket.py`, `MAX_ANHANG_MB` |

### Außendienst

| Thema | Regel | Beleg |
| --- | --- | --- |
| Nähe | `GET /aussendienst/naehe` liefert aktive Verträge mit aktiven Pachtflächen im Umkreis, nach Entfernung, höchstens 50. Erlaubte Radien: 50, 100, 250, 500, 1.000 und 2.000 m. | `aussendienst.py`, `RADIEN`, `MAX_VERTRAEGE` |
| Einstellungen | Schlüssel `aussendienst.*` in `pacht.einstellung` mit Vorgabe und Grenzen: `gueltig_tage` 14 (1–90), `max_mb` 500 (10–2.000), `max_km2` 25 (0,5–500), `max_vertraege` 500 (1–5.000), `max_pakete_geraet` 3 (1–10), `fotos_je_auftrag` 50 (0–500), `fotos_je_feststellung` 10 (0–50), `foto_kante_px` 2.048 (800–4.096), `pin_min` 12 (6–20) | `aussendienst.py`, `GRENZEN` |
| Paket packen | Hintergrundaufgabe `aussendienst_paket`: Kacheln des AdV-Gitters der Stufen 6 bis 13 für die basemap.de-Hintergründe, Geometrien als GeoJSON aus PostGIS, Dokumente. Um Pachtflächen oder Gebiet kommt ein Rand von 200 m mit. | `aussendienst.py`, `STUFEN`, `PUFFER_M`, `HINTERGRUENDE` |
| Paketformat | Die Datei beginnt mit `PACHTPAKET1\n`. Es folgen Datensätze aus 4 Byte Kopflänge (big endian), Kopf als JSON `{"n": Name, "t": Medientyp, "l": Länge}` und Inhalt. `kopf.json` steht zuerst, `index.json` zuletzt, danach `{"n": "ende"}`. | `aussendienst.py`, `MAGIE` |
| Namen im Paket | `kopf.json`, `daten.json`, `pachtflaechen.geojson`, `flurstuecke.geojson`, `gebiet.geojson`, `k/{stufe}/{spalte}/{zeile}` (Kacheln), `d/{dokument_id}` (Dokumente), `index.json` | `aussendienst.py` |
| Paketkopf | `kopf.json` enthält unter `erfassen` die Einstellungen für das Erfassen: `kategorien`, `fotos_je_auftrag`, `fotos_je_feststellung`, `foto_kante_px`. | `aussendienst.py` |
| Ablage des Pakets | in Blöcken von 8 MB in `pacht.aussendienst_paket_block`, bis das Gerät es geladen hat | `aussendienst.py`, `BLOCK` |
| Abgleich | `POST /aussendienst/pakete/{id}/erfassungen` nimmt nur Erfassungen zu eigenen Außendienst-Aufträgen an. Die Kennung vom Gerät (UUID) macht den Abgleich wiederholbar. Abgehakte Einträge einer Aufgabe gehen direkt an den Fachdienst der Aufgaben. Bei einem Konflikt steht ein `hinweis` an der Erfassung. | `aussendienst.py` |
| Vorgänge | Aktionen `AUSSENDIENST_ERFASST`, `AUSSENDIENST_UEBERNOMMEN`, `AUSSENDIENST_VERWORFEN`, `AUSSENDIENST_VERMERK`; Quelle beim Abgleich „Web-Außendienst (offline)“ | `server/migrationen/0018_aussendienst_abgleich.sql`; `aussendienst.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.9 Datenhaltung

Die Web-Anwendung nutzt zwei Arten von Datenbanken: eine Steuerdatenbank und je Mandant eine eigene Datenbank.

### Steuerdatenbank

Die Steuerdatenbank heißt in der Vorgabe `pacht_steuerung`. Sie enthält genau eine Tabelle, `mandant`, und keine Passwörter (`mandanten.py`, `STEUER_SCHEMA`).

| Spalte | Typ | Bedeutung |
| --- | --- | --- |
| `kennung` | `text`, Primärschlüssel | Kennung des Mandanten |
| `name` | `text` | Anzeigename der Kommune |
| `db_host`, `db_port`, `db_name` | `text`, `integer` (Vorgabe 5432), `text` | Datenbank des Mandanten |
| `anmeldebereich` | `text` | Anmeldebereich; ohne Eintrag gleich der Kennung |
| `db_user` | `text` | technischer Datenbankbenutzer des Mandanten; ohne Eintrag gilt der gemeinsame Benutzer (Kapitel 8) |
| `einstellungen` | `jsonb`, Vorgabe `{}` | Einstellungen des Betriebs für diesen Mandanten |
| `aktiv` | `boolean`, Vorgabe `true` | Nur aktive Mandanten sind erreichbar. |
| `erstellt_am` | `timestamptz` | Zeitpunkt des Anlegens |

Der eindeutige Index `mandant_anmeldebereich_eindeutig` liegt auf `coalesce(anmeldebereich, kennung)`. Ein Anmeldebereich gehört damit genau einem Mandanten (Kapitel 8).

Schlüssel in `einstellungen`:

| Schlüssel | Inhalt | Gelesen von |
| --- | --- | --- |
| `hintergrund` | Liste weiterer Kartendienste, Felder wie in Abschnitt 4.5 | `kartendienste.py` |
| `wfs` | Liste der WFS-Dienste für die räumliche Abfrage: `[{"id", "titel", "url", "typen"}]`, `typen` ist optional | `raeumliche_abfrage.py` |
| `smtp` | Mailversand der Pächter-Pakete: `{"host", "port", "absender", "absender_name", "starttls"` oder `"ssl", "benutzer", "passwort_variable"}`. `passwort_variable` nennt die Umgebungsvariable mit dem Kennwort. | `paechter_paket.py` |
| `eingangsordner` | Pfad des Eingangsordners am Server | `dokumentenordner.py` |
| `eingangsordner_takt_minuten` | Takt der automatischen Verarbeitung | `dokumentenordner.py`, `worker.py` |
| `statistik_stichtag_monatlich` | `false` schaltet den monatlichen Stichtag ab | `worker.py` |
| `zugriffsprotokoll_lesen` | `true` protokolliert auch Lesezugriffe (Kapitel 8) | `zugriffsprotokoll.py` |
| `zugriffsprotokoll_tage` | Aufbewahrung des Zugriffsprotokolls in Tagen, Vorgabe 365, mindestens 30 | `zugriffsprotokoll.py` |
| `db_sslmode`, `db_sslrootcert` | TLS zur Datenbank des Mandanten (Kapitel 8) | `mandanten.py` |
| `anmeldebereich_mitnutzen` | nur für Wegwerf-Mandanten der Tests (Abschnitt 4.11) | `mandanten.py` |

### Datenbank des Mandanten

Die Schemas `pacht` und `public` gehören dem Kern (Kapitel 2). Die Web-Anwendung ergänzt sie und führt drei eigene Schemas.

**Schema `pacht_job`**

| Tabelle | Inhalt | Wichtige Spalten | Migration |
| --- | --- | --- | --- |
| `auftrag` | Warteschlange der Hintergrundaufgaben | `art`, `parameter`, `status` (`wartend`, `laeuft`, `fertig`, `fehler`, `abgebrochen`), `fortschritt_i`, `fortschritt_n`, `fortschritt_text`, `ergebnis`, `fehler`, `abbrechen`, `angelegt_kennung`, `angelegt_akteur`, `angelegt_rollen`, `angelegt_am`, `begonnen_am`, `beendet_am`, `worker`, `herzschlag`, `ausgeblendet_am` | 0003, 0019 |
| `datei` | Server-Zwischenablage | `dateiname`, `inhalt`, `groesse`, `text`, `ergebnis`, `angelegt_kennung`, `angelegt_am`, `stapel`, `relativ`, `geaendert_am`, `zweck` | 0008, 0009, 0020, 0023 |
| `datei_teil` | Inhalt großer Dateien in Teilen von 16 MB; entfällt mit der Zeile in `datei` | `datei_id`, `nr`, `inhalt` | 0023 |

**Schema `pacht_protokoll`**

| Objekt | Inhalt | Migration |
| --- | --- | --- |
| Tabelle `zugriff` | Zugriffsprotokoll mit den Spalten `zeit`, `kennung`, `rollen`, `aktion` (`export`, `auskunft`, `bankverbindung`, `lesen`, `virenfund`), `objekt_art`, `objekt_schluessel`, `beschreibung`, `quelle`, `anfrage` | 0021, 0022 |
| Trigger `zugriff_unveraenderlich`, `zugriff_nicht_leeren` | verweigern Ändern, Löschen und Leeren | 0021 |
| Funktion `zugriff_bereinigen(tage)` | löscht Einträge nach Ablauf der Frist | 0021 |

Inhalt und Auswertung des Zugriffsprotokolls stehen in Kapitel 8.

**Schema `pacht_migration`**

| Tabelle | Inhalt | Spalten | Beleg |
| --- | --- | --- | --- |
| `angewendet` | eingespielte Migrationen | `nummer`, `name`, `pruefsumme`, `angewendet_am`, `angewendet_von` | `migration.py`, `STEUER_SQL` |

**Ergänzungen im Schema `pacht`**

| Objekt | Inhalt | Migration |
| --- | --- | --- |
| Tabelle `benutzer_einstellung` | persönliche Einstellungen je Kennung und Schlüssel (`benutzer`, `schluessel`, `wert`, `geaendert_am`) | 0002 |
| Sequenz `geschaeftsvorfall_web_seq`, Trigger `trg_vorgang_aktion_geschaeftsvorfall` | Geschäftsvorfall über mehrere Anfragen | 0004 |
| Trigger `trg_vorgang_aktion_melden` | Live-Meldung | 0005 |
| Trigger `trg_vorgang_aktion_begruendung` | Begründungspflicht | 0006, 0013, 0028 |
| Tabelle `dokument_text` | Volltext je Dokument: `text`, `quelle` (`TEXTEBENE`, `TEXTERKENNUNG`), `seiten`, `erkannt_am`, `suchvektor` (deutsch, GIN-Index). Abgeleitete Daten, jederzeit neu erzeugbar. Sie entfallen mit dem Dokument. | 0007 |
| Tabelle `fortfuehrung_zurueckgestellt` | zurückgestellte ALKIS-Fortführungen je Pachtfläche: `vermerk`, `wiedervorlage`, `akteur` | 0014 |
| Tabellen `gebiet`, `gebiet_teil` | Gebiete der räumlichen Abfrage; Teile mit Name und Geometrie in EPSG:25832 (Flächen, Linien oder Punkte) | 0015 |
| Tabellen `aussendienst_auftrag`, `aussendienst_paket`, `aussendienst_paket_block` | Außendienst-Aufträge (Art `gebiet`, `vertraege` oder `aufgabe`), Pakete (Status `packt`, `fertig`, `auf_geraet`, `widerrufen`, `fehler`) und ihr Inhalt in Blöcken | 0016 |
| Tabellen `aussendienst_erfassung`, `aussendienst_foto` | Erfassungen vom Gerät (Art `feststellung`, `flaeche`, `aufgabe_objekt`, `aufgabe`, `notiz`; Status `neu`, `uebernommen`, `verworfen`) mit der Kennung vom Gerät als UUID, und ihre Fotos | 0017, 0018 |

Schlüssel in `pacht.einstellung`, die die Web-Anwendung führt:

| Schlüssel | Inhalt | Beleg |
| --- | --- | --- |
| `karte.optionale_dienste` | Kennungen der eingeschalteten optionalen Kartendienste | `kartendienste.py` |
| `karte.eigene_dienste` | eigene Kartendienste | `kartendienste.py` |
| `lageplan.web_ebenen` | Kartenebenen des Lageplans mit Deckkraft | `lageplan.py` |
| `vertragstext.bearbeitung` | `web`: Vertragstexte werden nur im Web bearbeitet | `vertragstext.py` |
| `aussendienst.*` | Einstellungen des Außendienstes | `aussendienst.py` |

### Migrationen

Schemaänderungen kommen nur über nummerierte Migrationen in `server/migrationen/`. Das laufende Programm ändert das Schema nicht.

| Nr. | Datei | Zweck |
| --- | --- | --- |
| 0001 | `0001_ausgangsstand.py` | Basisschema des Kerns ohne Demodaten, wenn `pacht.vertrag` fehlt; danach in jedem Fall das Datenbank-Update des Kerns mit Versionsmarken |
| 0002 | `0002_benutzer_einstellung.sql` | Tabelle `pacht.benutzer_einstellung` |
| 0003 | `0003_hintergrundaufgaben.sql` | Schema `pacht_job` mit der Warteschlange `auftrag` |
| 0004 | `0004_geschaeftsvorfall.sql` | Geschäftsvorfall über mehrere Anfragen: Sequenz und Trigger |
| 0005 | `0005_aenderungsmeldung.sql` | Trigger für die Live-Meldung per `NOTIFY` |
| 0006 | `0006_begruendungspflicht.sql` | Begründungspflicht in der Datenbank, Fehlercode `PB001` |
| 0007 | `0007_dokument_text.sql` | Tabelle `pacht.dokument_text` für den Volltext |
| 0008 | `0008_dateiablage_auftraege.sql` | Server-Zwischenablage `pacht_job.datei` |
| 0009 | `0009_dokumentenordner.sql` | Server-Zwischenablage für Ordner: Spalten `stapel`, `relativ`, `geaendert_am` |
| 0010 | `0010_vorgang_wert.sql` | `pacht.fn_vorgang_wert` wandelt nur gültige Kalenderdaten um; Versionsmarke `schema.vorgang` |
| 0011 | `0011_vorgang_flurstueck_typen.sql` | `pacht.fn_vorgang_flurstueck` mit festen Typen; Versionsmarke `schema.vorgang` |
| 0012 | `0012_bestand_rolle.sql` | Rolle `pacht_bestand`; Schutzfunktion `pacht.fn_vorgang_schutz` lässt das Neuschreiben der Vorgänge im Pflegemodus zu |
| 0013 | `0013_begruendung_pflegemodus.sql` | Ausnahme von der Begründungspflicht im Pflegemodus |
| 0014 | `0014_fortfuehrung_zurueckgestellt.sql` | Tabelle `pacht.fortfuehrung_zurueckgestellt` |
| 0015 | `0015_gebiete.sql` | Tabellen `pacht.gebiet` und `pacht.gebiet_teil` |
| 0016 | `0016_aussendienst.sql` | Außendienst: Außendienst-Aufträge, Pakete, Blöcke |
| 0017 | `0017_aussendienst_erfassung.sql` | Außendienst: Erfassungen und Fotos |
| 0018 | `0018_aussendienst_abgleich.sql` | Außendienst: Spalten `fotos_erwartet`, `geom_paket`, `hinweis`; vier Aktionen im Aktionskatalog |
| 0019 | `0019_auftrag_ausblenden.sql` | Spalte `pacht_job.auftrag.ausgeblendet_am` |
| 0020 | `0020_zwischenablage_zweck.sql` | Spalte `pacht_job.datei.zweck` |
| 0021 | `0021_zugriffsprotokoll.sql` | Schema `pacht_protokoll` mit Tabelle `zugriff`, Rolle `pacht_protokoll` |
| 0022 | `0022_zugriff_virenfund.sql` | Aktion `virenfund` im Zugriffsprotokoll |
| 0023 | `0023_zwischenablage_teile.sql` | Tabelle `pacht_job.datei_teil`; `datei.inhalt` darf leer sein |
| 0024 | `0024_vorgang_schutz.sql` | Schutz des Vorgangsprotokolls: Schalter nur für Eigentümer des Schemas und `pacht_bestand`, Einträge nur über `pacht.fn_vorgang_aktion`, Anker der Integritätsprüfung; Versionsmarken |
| 0025 | `0025_rollen_abstufen.sql` | Versionsmarke `schema.vorgang` zum Stand der abgestuften Datenbankrollen |
| 0026 | `0026_sql_auswertungen.sql` | `pacht.fn_abfrage_pruefen` und Trigger `trg_statistik_auswertung_schutz`; Versionsmarke `schema.statistik` |
| 0027 | `0027_dateiname_ohne_pfad.sql` | Prüfbedingung `dokument_dateiname_ohne_pfad` an `pacht.dokument`; Versionsmarke `schema.dokumente` |
| 0028 | `0028_begruendungspflicht_kern.sql` | Begründungspflicht wie im Kern (#463): auch für Verbindungen des Plugins, Geometrie- und Systemaktionen sowie Importe ausgenommen; Versionsmarke `schema.vorgang` |

Die Migrationen 0010, 0011, 0012 und 0024 bis 0027 bringen Funktionen und Bedingungen des Kerns auf den Stand des eingebundenen Kerns und setzen dessen Versionsmarken (Kapitel 2, Abschnitt 2.3). Die Rollen und Rechte dazu stehen in Kapitel 8.

### Regeln der Migration

| Regel | Inhalt | Beleg |
| --- | --- | --- |
| Dateiname | `NNNN_name.sql` oder `NNNN_name.py`; lückenlos ab 0001 nummeriert, sonst bricht der Lauf ab | `migration.py`, `DATEINAME`, `migrationen` |
| Nur vorwärts | Es gibt kein Zurück. Eine Korrektur ist eine neue Migration. | `migration.py` |
| Reines SQL | Alle Migrationen nach 0001 sind reines SQL und wiederholbar formuliert (`IF NOT EXISTS`, `CREATE OR REPLACE`). 0001 ist der einzige Python-Schritt. | `server/migrationen/` |
| Prüfsumme | Jede eingespielte Migration steht mit SHA-256-Prüfsumme der Datei in `pacht_migration.angewendet`. Weicht die Datei später ab, bricht der Lauf ab. Der Zustand heißt in der Statusausgabe „GEÄNDERT“. | `migration.py`, `hochziehen`, `status` |
| Sperre | Ein Advisory Lock (`7271001`) lässt nur einen Migrationslauf je Datenbank zu. | `migration.py`, `SPERRE` |
| Eine Transaktion je Migration | Jede Migration wird einzeln bestätigt. | `migration.py`, `hochziehen` |
| Schema des Kerns nur erweitern | `pruefe_erweiternd` lehnt in SQL-Migrationen `DROP TABLE`, `DROP COLUMN`, `DROP SCHEMA`, `RENAME`, Typänderungen einer Spalte und `TRUNCATE` ab, wenn die Anweisung `pacht.` oder `public.` nennt oder kein Schema nennt. Kommentare zählen nicht. Die Prüfung läuft vor dem ersten Schritt über alle Dateien. | `migration.py`, `pruefe_erweiternd`, `VERBOTEN` |
| Ausnahme `-- art: contract` | Eine Datei mit dieser Kommentarzeile ist von der Prüfung ausgenommen. Sie ist nur zusammen mit einer passenden Fassung des Kerns zulässig. | `migration.py`, `pruefe_erweiternd` |
| Eigene Schemas | In `pacht_job`, `pacht_protokoll` und `pacht_migration` ist auch Rückbau erlaubt. | `migration.py` |
| Rechte erneuern | Nach jedem Lauf spielt die Migration `09_rechte_arbeitsplatz.sql` des Kerns ein, setzt damit Rechte und Versionsmarken und berechtigt die technischen Benutzer (Kapitel 8). | `migration.py`, `_rechte_erneuern` |
| Ausgangsstand | Die Migration 0001 ist eingespielt und unveränderlich. Sie erwartet die Pfade `db/init` und `scripts/db_update.py`. Die Klasse `Ausgangsstand` bildet diese Pfade auf das Kern-Paket ab. | `migration.py`, `Ausgangsstand` |
| Verzeichnis | Vorgabe `server/migrationen/`; die Variable `PACHT_MIGRATIONEN` setzt ein anderes. | `migration.py`, `VERZEICHNIS` |

Eine neue Migration bekommt die nächste Nummer, ist reines SQL und wiederholbar formuliert.

### Kommandozeile

Beide Befehle laufen mit den Zugangsdaten des Eigentümers des Schemas. Die Variablen dazu stehen in Kapitel 7.

| Befehl | Wirkung |
| --- | --- |
| `python -m pachtserver.migration status [--mandant KENNUNG]` | zeigt je Migration „eingespielt“, „offen“ oder „GEÄNDERT“ |
| `python -m pachtserver.migration hochziehen [--mandant KENNUNG]` | spielt alle offenen Migrationen ein und erneuert die Rechte. Ohne `--mandant` für alle Mandanten. Endet mit Status 1, wenn ein Mandant scheitert. |
| `python -m pachtserver.verwaltung steuerung-einrichten` | legt die Steuerdatenbank und die Tabelle `mandant` an und legt den eindeutigen Index an, wenn kein Anmeldebereich doppelt vorkommt |
| `python -m pachtserver.verwaltung app-benutzer-einrichten` | legt die technischen Benutzer an (Kapitel 8) |
| `python -m pachtserver.verwaltung datenbank-anlegen --db-host H --db-name N [--db-port P]` | legt eine leere Datenbank für einen neuen Mandanten an und spielt das Basisschema des Kerns ohne Demodaten ein |
| `python -m pachtserver.verwaltung mandant-anlegen --kennung K --name N --db-host H --db-name D [--db-port P] [--anmeldebereich B] [--connect-einschraenken]` | trägt den Mandanten in die Steuerdatenbank ein und berechtigt seine Datenbank (Kapitel 8) |
| `python -m pachtserver.verwaltung einrichten-demo` | führt `steuerung-einrichten`, `app-benutzer-einrichten` und `mandant-anlegen` für den Mandanten `musterstadt` aus |

Ein neuer Mandant entsteht in drei Schritten: `datenbank-anlegen`, `mandant-anlegen`, `migration hochziehen --mandant …`. Die Abläufe im Betrieb stehen in Kapitel 7.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.10 Client

### Aufbau von `client/src`

| Pfad | Inhalt |
| --- | --- |
| `main.tsx`, `App.tsx` | Einstieg, Rahmen der Anwendung, Adressen, Startseite |
| `anmeldung.ts` | Anmeldung im Browser; `api()` für JSON, `datei()` für Dateien, `ereignisse()` für Server-Sent Events |
| `rechte.ts` | Rechte der angemeldeten Person als React-Kontext (`useRechte`) |
| `live.ts`, `LiveHinweis.tsx` | Live-Aktualisierung |
| `Auftraege.tsx` | Hintergrundaufgaben auf der Startseite |
| `GlobaleSuche.tsx` | Suchfeld im Kopf |
| `bearbeiten/` | gemeinsamer Rahmen der Formulare, Schreiben mit Begründung, Feldfehler, Pflichtfelder |
| `vertraege/` | Vertragsliste und -detail, Pflege, Pachtflächen, Lageplan, Vertragsscan, Dokumentenordner, Dokumentprüfung, Serien-Lagepläne |
| `paechter/` | Pächterliste und -detail, Pflege, Doubletten, Pächter-Paket |
| `flurstuecke/` | Flurstücke und Karte, Aufteilen, Gliederung, Fortführungen, räumliche Abfrage |
| `karte/` | Karte, Zeichenebene, Prüfung, Kartenkopie, Standort, Ebenenwahl |
| `aufgaben/`, `dokumente/`, `vorgang/`, `auswertungen/` | Aufgaben, Dokumentvorschau und -pflege, Vorgang und Integrität, Auswertungen |
| `vertragstext/` | Editor und Seite des Vertragstexts |
| `verwaltung/` | Stammdaten, Filtervorlagen, Einstellungen für Karte und Druck, GeoPackage-Sicherung, Importe |
| `aussendienst/` | Bereich Außendienst, Pakete auf dem Gerät, Erfassen ohne Netz |
| `hilfe/` | Handbuch, Kontexthilfe, „Über die Pachtverwaltung“ |
| `ansicht.ts`, `uebergabe.ts`, `ungespeichert.ts` | persönlich gewählte Filtervorlage, Übergabe zwischen Bereichen, Warnung bei ungespeicherten Änderungen |
| `badge.tsx`, `symbole.tsx`, `zeilenlink.tsx`, `zustand.tsx`, `format.ts`, `fokus.ts`, `scrollbereich.ts`, `styles.css` | gemeinsame Bausteine und Gestaltung |

Der Client hat keine Bibliothek für Adressen und keine für den Zustand. `App.tsx` liest die Adresse selbst und reicht sie an die Bereiche weiter.

### Adressen

Jede Adresse hat die Form `/{mandant}/{bereich}/{rest …}`. Ohne Bereich zeigt die Anwendung die Startseite (`client/src/App.tsx`, `adresse`).

| Bereich | Adresse | Unterseiten (Auswahl) |
| --- | --- | --- |
| Start | `/{mandant}` | |
| Verträge | `/{mandant}/vertraege[/{nummer}]` | `neu`, `scan`, `ordner`, `dokumentpruefung`, `serien-lageplaene`; am Vertrag `pachtflaeche-neu`, `pachtflaeche/{id}`, `pachtflaeche/{id}/grenze`, `pachtflaeche/{id}/vertrag`, `pachtflaechen-aktion/…`, `aufteilen/{gml_ids}`, `vertragstext-bearbeiten` |
| Pächter | `/{mandant}/paechter[/{id}]` | `neu`, `doubletten`, `paket`; am Pächter `bearbeiten` |
| Flurstücke & Karte | `/{mandant}/flurstuecke[/{gml_id}]` | `kartenkopie`, `pruefen`, `fortfuehrungen`, `abfrage`, `aufteilen/{gml_ids}`, `messen` |
| Außendienst | `/{mandant}/aussendienst` | `auftraege`, `eingang[/{id}]` |
| Aufgaben | `/{mandant}/aufgaben[/{id}]` | `neu` |
| Auswertungen | `/{mandant}/auswertungen` | `bericht` |
| Verwaltung | `/{mandant}/verwaltung` | je Seite der Stammdaten eine Adresse |
| Hilfe | `/{mandant}/hilfe/{abschnitt}` | |

Weitere Regeln:

- Die Adresse `/anmeldung-rueckkehr` nimmt die Rückkehr vom Anmeldedienst an. Ein Aufruf einer tiefen Adresse führt über die Anmeldung zurück an dieselbe Stelle (`client/src/anmeldung.ts`).
- Ein Start ohne Mandant in der Adresse wählt den zuletzt genutzten Mandanten (`localStorage`, Schlüssel `pacht.mandant`), sonst den ersten der Liste.
- Zurück und Vor im Browser fragen bei ungespeicherten Änderungen nach.
- Der Client blendet Bereiche und Knöpfe nach den Rechten aus `GET /ich` ein. Der Bereich Außendienst erscheint mit `aussendienst` oder `bearbeiten`. Mit `bearbeiten` allein zeigt er nur den Eingang. Die Rechte prüft immer der Server.

### Persönliche Einstellungen und Speicher im Browser

Persönliche Einstellungen liegen auf dem Server in `pacht.benutzer_einstellung`, je Kennung und Schlüssel. Ein Schlüssel beginnt mit einem Kleinbuchstaben und besteht aus Kleinbuchstaben, Ziffern, `_`, `.` und `-`, 2 bis 81 Zeichen. Ein Wert ist als JSON höchstens 20.000 Zeichen lang (`einstellungen.py`).

| Schlüssel | Inhalt | Beleg |
| --- | --- | --- |
| `vertraege.spalten` | gewählte Spalten der Vertragsliste | `client/src/vertraege/VertraegeBereich.tsx` |
| `vertraege.karte` | Karte im Bereich Verträge ein- oder ausgeblendet | `client/src/vertraege/VertraegeBereich.tsx` |
| `ansicht` | persönlich gewählte Filtervorlage | `ansichten.py` |
| `entwurf.<art>.<schluessel>` | Entwurf eines Formulars | `client/src/bearbeiten/Bearbeitung.tsx` |

Nur im Browser liegt, was reiner Komfort ist:

| Speicher | Schlüssel | Inhalt |
| --- | --- | --- |
| `localStorage` | `pacht.mandant` | zuletzt genutzter Mandant |
| `localStorage` | `pacht.seitenleiste` | Seitenleiste eingeklappt oder offen |
| `localStorage` | `pacht-ueberlagerung-<mandant>` | gewählte Überlagerungen der Karte |
| `sessionStorage` | `pacht-aufteilen-auswahl:<mandant>` | Mehrfachauswahl von Flurstücken zum Aufteilen |
| nur im Arbeitsspeicher | | Übergaben zwischen Bereichen (`uebergabe.ts`); nach dem Neuladen sind sie weg |

### Hilfe-Einbindung

| Thema | Umsetzung | Beleg |
| --- | --- | --- |
| Handbuch | Kapitel 3 dieser Dokumentation (`kern/docs/03-web-bedienung.md`), je Abschnitt eine Überschrift `## 3.n Titel {#id}`. Der Build bindet die Datei aus dem Submodul `kern/` ein (`?raw`). Die Hilfe braucht deshalb keinen Server und funktioniert ohne Netz. | `client/src/hilfe/Hilfe.tsx` |
| Darstellung | kleine Markdown-Teilmenge: Absätze, `###`-Überschriften, Listen, Tabellen, fett, kursiv, `Code` (als Taste dargestellt), Links auf Abschnitte (`#id`) und externe Links (neuer Browser-Tab). Es entstehen React-Elemente, kein `innerHTML`. | `client/src/hilfe/markdown.tsx` |
| Bereich Hilfe | Inhaltsverzeichnis und Suche über alle Abschnitte. Umlaute spielen keine Rolle, Treffer im Titel stehen zuerst. | `client/src/hilfe/Hilfe.tsx` |
| Kontexthilfe | `?` im Kopf oder `F1` blendet ein nicht modales Seitenpanel mit dem Abschnitt zur aktuellen Seite ein. `KONTEXT` ordnet Bereiche zu, `UNTERSEITE` die Unterseiten. | `client/src/hilfe/Hilfe.tsx`, `client/src/App.tsx` |
| Was ist neu | die ersten beiden Abschnitte von `client/CHANGELOG.md`, beim Build eingebunden | `client/src/hilfe/Ueber.tsx` |
| Über die Pachtverwaltung | Version, Beschreibung, Mitwirkende, Kartenquellen, Open-Source-Komponenten, Lizenz (Links auf `LICENSE.txt`, `NOTICE.txt`, `THIRD-PARTY-NOTICES.txt`) und Systemangaben zum Kopieren aus `GET /info` | `client/src/hilfe/Ueber.tsx` |

Eine neue Seite braucht drei Dinge: einen Abschnitt im Handbuch, die Zuordnung in `KONTEXT` oder `UNTERSEITE` und einen Eintrag in `client/e2e/test_barrierefreiheit.py`.

### Gestaltungskonzept

Das Erscheinungsbild steckt in Design-Tokens am Anfang von `client/src/styles.css` (`:root`). Komponenten nutzen nur diese Variablen und keine festen Farbwerte. Ausnahmen sind die Kartenlegende (Farben wie die Kartensymbole) und das Grau des Editors. Lageplan und Kartenkopie haben einen eigenen Renderer und sind davon unabhängig.

| Token | Wert | Zweck | Kontrast auf der ungünstigsten hellen Fläche |
| --- | --- | --- | --- |
| `--text` | `#0f172a` | Text | mindestens 15,8 : 1 |
| `--text-2` | `#475569` | Sekundärtext, Tabellenkopf | mindestens 6,7 : 1 |
| `--leise` | `#5b6577` | Hinweise, Beschriftungen | mindestens 5,2 : 1 |
| `--akzent` | `#0f766e` | Akzent Petrol, Links, Hauptknopf | mindestens 4,8 : 1 |
| `--akzent-dunkel` | `#115e59` | dunkler Akzent | nicht angegeben |
| `--warnung` | `#b91c1c` | Fehler, kritisch | mindestens 5,7 : 1 |
| `--hinweis` | `#92400e` | Hinweis, „bitte prüfen“ | mindestens 6,2 : 1 |
| `--erfolg` | `#166534` | erledigt, gespeichert | mindestens 6,3 : 1 |
| `--rand-feld` | `#7c8796` | Rand von Eingabefeldern (WCAG 1.4.11) | mindestens 3,3 : 1 |
| `--linie`, `--rand` | `#e2e8f0`, `#cbd5e1` | Trennlinien und Kartenränder; nie einziger Rand eines Bedienelements | |
| `--hintergrund`, `--flaeche`, `--hover` | `#f8fafc`, `#fff`, `#f1f5f9` | Seite, Karten, Hover | |

Die Kontrastwerte stehen im Kopfkommentar von `styles.css`. Gerechnet ist gegen Weiß, Seitenhintergrund, Hover, Auswahl (`--akzent-wahl`) und die hellen Hinweisflächen. Wer ein Token ändert, rechnet neu und passt den Kommentar und diese Tabelle an.

| Thema | Regel | Beleg |
| --- | --- | --- |
| Schrift | `system-ui`, keine Webfonts. Schriften von fremden Servern sind aus Datenschutzgründen ausgeschlossen. | `client/src/styles.css` |
| Symbole | Outline-Symbole aus `lucide-react`, im Bundle. Sie sind immer `aria-hidden`. Die Bedeutung steht als Text daneben oder im `aria-label` des Knopfs. Emoji und Sonderzeichen tragen keine Bedeutung. | `client/src/symbole.tsx` |
| Badges | immer mit Text. Rot ist in Karte und Lageplan für die Umrisse der Pachtflächen vergeben. „Kritisch“ erscheint deshalb immer mit Symbol und Text. | `client/src/badge.tsx` |
| Zahlen | in Tabellen rechtsbündig (`.rechts`), gleich breite Ziffern (`tabular-nums`), deutsches Format | `client/src/format.ts` |
| Seitenleiste | echte Links, einklappbar. Unter 1.100 px Breite zeigt sie nur Symbole, unter 800 px steht sie oben. | `client/src/App.tsx`, `styles.css` |
| Seitenpanels | Detail und Kontexthilfe sind nicht modal: keine Abdunkelung, keine Fokusfalle. Assistenten laufen als eigene Seite mit Karte. | `client/src/App.tsx` |
| Listen | Die erste Zelle enthält einen Link. Die gewählte Zeile trägt `aria-current`. | `client/src/zeilenlink.tsx` |
| Zustände | einheitliche Bausteine für „lädt“, Ladefehler und „leer“ | `client/src/zustand.tsx` |
| Prüfung | `client/e2e/test_oberflaeche.py` prüft Links, Einklappen, Fokus, „Alle anzeigen“ und axe. | `client/e2e/test_oberflaeche.py` |

### Barrierefreiheit

| Thema | Umsetzung | Beleg |
| --- | --- | --- |
| Grundgerüst | „Zum Inhalt springen“, Seitentitel je Bereich und Objekt, `lang="de"`, Live-Regionen für Meldungen | `client/src/App.tsx`, `client/index.html` |
| Fokus | `useDetailFokus` setzt den Fokus beim Öffnen auf die Überschrift des Details und beim Schließen zurück. | `client/src/fokus.ts` |
| Scrollbare Tabellen | `useScrollbereiche` macht nur Tabellenrahmen fokussierbar, die wirklich scrollen. Sie bekommen die Rolle `region` und den Namen der Tabelle. Breite Tabellen scrollen in ihrem Rahmen, nicht die ganze Seite. | `client/src/scrollbereich.ts` |
| Globale Suche | WAI-ARIA-Combobox mit Listbox und Gruppen. `Strg+K` oder `⌘K` setzt den Fokus, Pfeiltasten wählen, Enter springt zum Objekt, Escape schließt. Trefferzeilen sind mindestens 44 px hoch. | `client/src/GlobaleSuche.tsx`, `styles.css` |
| Touch | Unter `pointer: coarse` sind Knöpfe, Auswahlfelder der Karte und Zoomknöpfe mindestens 44 px hoch. | `client/src/styles.css` |
| Bewegung | Mit `prefers-reduced-motion` entfällt die Animation laufender Hintergrundaufgaben. | `client/src/styles.css` |
| Zeichnen | Die Karte lässt sich auch ohne Maus bedienen. | `client/src/karte/OhneZeiger.tsx` |
| Prüfung | `client/e2e/test_barrierefreiheit.py` prüft die Seiten mit axe-core 4.10.2 (WCAG 2.1 A und AA) sowie Tastatur und Vergrößerung auf 200 %. | `client/e2e/test_barrierefreiheit.py` |

Der Stand der Barrierefreiheit gegenüber den Anforderungen steht in Kapitel 9.

### Außendienst als installierbare App

| Thema | Umsetzung | Beleg |
| --- | --- | --- |
| Manifest | `client/public/manifest.webmanifest`: Name „Pachtverwaltung“, Start `/`, Anzeige `standalone`, Symbole in `client/public/icons/` (192 px, 512 px, 512 px maskierbar) | `client/public/manifest.webmanifest` |
| Registrierung | Der Service Worker wird nur im fertigen Build und im sicheren Kontext registriert (HTTPS oder `localhost`). | `client/src/main.tsx` |
| Service Worker, Umfang | hält nur die App-Hülle vor (Zwischenspeicher `pacht-huelle-v1`). Anfragen an `/api/` und `/auth/`, fremde Adressen und alles außer `GET` fasst er nicht an. | `client/public/sw.js` |
| Installation | Der Service Worker legt `/index.html`, das Manifest und alle in `index.html` genannten Dateien unter `/assets/` ab. Die App startet so auch ohne Netz. | `client/public/sw.js` |
| Seitenaufrufe | zuerst über das Netz; ohne Netz die gespeicherte `index.html` | `client/public/sw.js` |
| `/assets/`, `/icons/` | aus dem Speicher, sonst laden und ablegen. Die Dateinamen unter `/assets/` tragen eine Prüfsumme und ändern sich mit dem Inhalt. | `client/public/sw.js` |
| Neue Fassung | Ein Service Worker mit anderem Namen des Zwischenspeichers löscht beim Aktivieren die alten Zwischenspeicher `pacht-huelle-*`. | `client/public/sw.js` |
| Auslieferung | nginx liefert `sw.js`, `index.html` und das Manifest mit `Cache-Control: no-cache`. | `client/nginx-orte.conf` |
| Start ohne Netz | Erreicht die Anwendung `/api/mandanten` nicht und liegt ein vollständiges Paket auf dem Gerät, zeigt sie nur die Pakete des Geräts. | `client/src/App.tsx`, `client/src/aussendienst/OhneNetz.tsx` |

Die Technik der Pakete auf dem Gerät:

| Modul in `client/src/aussendienst/` | Aufgabe |
| --- | --- |
| `paketformat.ts` | liest das Paketformat blockweise |
| `laden.ts` | holt die Blöcke, speichert sie, meldet `erhalten`, legt die App-Hülle in den Zwischenspeicher, gleicht mit `pakete/status` ab (`abgleichen`) und überträgt Erfassungen (`uebertragen`: Erfassung, dann Fotos, dann lokal löschen) |
| `speicher.ts` | IndexedDB mit den Speichern `pakete`, `teile` (Schlüssel `[paket, name]`), `erfassungen` und `fotos` (Schlüssel `[paket, id]`). Die IndexedDB hat die Version 2. Jeder Teil ist einzeln mit AES-GCM verschlüsselt. Nach Ablauf löscht das Gerät nur den Paketinhalt. Offene Erfassungen bleiben bis zum Abgleich, höchstens 30 Tage (`ERFASSUNG_FRIST_TAGE`). `oeffnen` liefert dann `nurErfassungen`. |
| `OfflineKarte.tsx` | Karte ohne Netz; die Kacheln kommen über `tileLoadFunction` aus der IndexedDB |
| `OfflineAnsicht.tsx`, `AuftraegeSeite.tsx` | Anzeige eines Pakets ohne Netz, Außendienst-Aufträge und Pakete |
| `Erfassen.tsx` | Feststellung mit Fotos (verkleinert über Canvas, als JPEG ohne EXIF), Flächenvorschlag (Zeichenebene mit Fangobjekten aus dem Paket), Notiz, Abhaken von Aufgaben |
| `EingangSeite.tsx`, `vorschlag.ts` | Eingang im Büro mit Vergleichskarte und Übernahme; Flächenvorschlag an die Bearbeitung der Pachtfläche oder an „Flurstück aufteilen“ |

Der Schutz der Daten auf dem Gerät (PIN, Geräteverwaltung, Fehlversuche, Widerruf) steht in Kapitel 8.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 4.11 Entwickeln und Testen

### Entwicklung ohne Container

```bash
cd client && npm install && npm run dev                  # Oberfläche mit Vite
PYTHONPATH=kern:server uvicorn pachtserver.main:app      # API auf Port 8000
```

Vite leitet `/api` an `http://localhost:8000` weiter (`client/vite.config.ts`). Beim Build legt das Plugin `client/lizenzhinweise.ts` `LICENSE.txt`, `NOTICE.txt` und `THIRD-PARTY-NOTICES.txt` neben `index.html`; die letzte nennt jedes npm-Paket im Bundle mit Version, Lizenz und Lizenztext (Übersicht: `THIRD-PARTY-NOTICES.md` im Web-Repository). Die API braucht eine Steuerdatenbank und einen Anmeldedienst. Die Variablen dazu und die Demo-Umgebung stehen in Kapitel 7.

Nach einer Änderung an `server/pyproject.toml` oder `client/package.json` erzeugt `make web-lock` die Lock-Dateien neu (Kapitel 7).

### Make-Ziele für Tests

| Ziel | Wirkung | Beleg |
| --- | --- | --- |
| `make web-test` | Server-Tests mit pytest im API-Container gegen die Demo-Datenbank, in der Umgebung `test`. Der Worker ist dabei angehalten, weil die Tests ihre Hintergrundaufgaben selbst ausführen. | `Makefile` |
| `make web-e2e` | Oberflächentests mit Playwright 1.47.0 gegen die laufende Demo-Umgebung. Vorher entsteht der Wegwerf-Mandant `e2e-schreiben`, danach wird er entfernt. Die Testliste steht in `E2E_TESTS`. | `Makefile` |
| `make web-e2e-schleife N=10 E2E_TESTS="…"` | Wiederholt die gewählten Oberflächentests N-mal (Vorgabe 10), jeden Durchlauf auf einem frischen Wegwerf-Mandanten, und zählt die grünen Durchläufe. Für wacklige Tests. | `Makefile` |
| `make web-lasttest` | Lasttest mit erzeugtem Bestand; `ARGS=--abnahme`, `--abnahme2`, `--abnahme3` oder `--abnahme4` wählt einen einzelnen Schritt | `Makefile`, `server/lasttest/lasttest.py` |
| `make lageplan-pilot-vergleich AUSGABE=/pfad` | Bildvergleich von Lageplänen eines übernommenen Bestands. Der Ordner `AUSGABE` muss außerhalb des Repositories liegen. Braucht QGIS und das Plugin-Repository. | `Makefile`, `scripts/lageplan_pilot_vergleich.py` |

### Server-Tests

`server/tests/` enthält 68 Testdateien. Sie laufen ohne QGIS.

| Baustein | Aufgabe | Beleg |
| --- | --- | --- |
| `conftest.py` | setzt `PACHT_UMGEBUNG=test` vor dem ersten Import von `pachtserver`. Ohne die Variable gilt `betrieb`, und die Auftragsart `probelauf` fehlt. | `server/tests/conftest.py` |
| `wegwerf.py` | legt einen Wegwerf-Mandanten an und entfernt ihn | `server/tests/wegwerf.py` |
| `tokens.py` | Zugriffstoken für Tests | `server/tests/tokens.py` |
| `daten/` | `alkis_musterstadt.xml`, `alkis_musterstadt_fortfuehrung.xml` (erzeugt von `scripts/demo_nas.py` aus dem Demobestand), `excel_musterstadt.csv` | `server/tests/daten/` |
| `referenz/` | Referenzbilder und -werte für Lageplan, Vertragstext und räumliche Abfrage | `server/tests/referenz/` |

Gleichzeitige Änderungen aus einem anderen Programm stellen die Tests über den `DatabaseManager` des Kerns nach.

Viele Tests vergleichen das Ergebnis der Web-Anwendung mit dem des Kerns oder mit Referenzen aus dem Plugin:

| Test | Vergleich |
| --- | --- |
| `test_pachtflaeche_anlegen.py` | dieselbe Fläche über API und Fachdienst: Fläche, Teilflächenbezug, Flurstücksbezüge, Pachtzins |
| `test_parallel_geometrie.py` | Geometrie-Abläufe gegen die Fachdienste des Kerns |
| `test_excel_import.py` | Excel-Import auf zwei Mandanten, ergänzen und ersetzen |
| `test_alkis_import.py` | Rundlauf und Fortführung mit den NAS-Dateien |
| `test_fortfuehrungen.py` | Übernahme über Fachdienst und API auf zwei Mandanten: gleiche Bezüge, gleiches Revisions-Log |
| `test_sicherung.py` | Rundlauf auf einen zweiten Mandanten mit Fingerabdruck, Zusammenführen, Austausch in beide Richtungen |
| `test_raeumliche_abfrage.py` | Treffer und Werte gegen `referenz/raeumliche_abfrage.json`; Dateiformate, WFS mit GML 3.2 |
| `test_ansichten.py` | Zähler gleich den Bausteinen des Kerns, Maskierung, Gebiete in beiden Koordinatensystemen |
| `test_statistik_pflege.py` | Baukasten, SQL nur lesend, Export, Stichtage, Bericht, Kartenthemen |
| `test_paechter_paket.py` | Inhalt nach dem Entschlüsseln, Passwortliste, Versand an einen SMTP-Empfänger im Test |
| `test_lageplan_ebenen.py` | Kartenebenen im Druck mit einem WMS und WMTS im Testprozess |
| `test_pruefauftraege.py` | Eigenschaften von `xmin` als Zeilenversion, Geschäftsvorfall über mehrere Anfragen |
| `test_migration.py` | Regeln der Migration |
| `test_live.py` | Trigger auf einer frischen Datenbank mit echten Änderungen |

### Referenzbilder

| Gegenstand | Referenz | Vergleich | Beleg |
| --- | --- | --- | --- |
| Lageplan | PNG mit 100 dpi in `server/tests/referenz/`, erzeugt mit dem QGIS-Layout des Plugins aus dem Demobestand (`make lageplan-referenz` im Plugin-Repository) | Format, Maßstab, Blattzahl; mittlere Abweichung der unscharfen Graustufenbilder unter 3,5; Überdeckung der roten Umrisse über 0,8 | `server/tests/test_lageplan_bildvergleich.py`; Q / `scripts/lageplan_referenz.py` |
| Vertragstext | PDF je Vertragsart in `server/tests/referenz/`, erzeugt mit dem Satz des Plugins | Seitenzahl, Text und Seitenbild der Grundgerüste mit Musterwerten. Die Abstände im CSS folgen den Voreinstellungen des Satzes im Plugin. | `server/tests/test_vertragstext_bildvergleich.py`; Q / `scripts/vertragstext_referenz.py` |
| Lagepläne eines übernommenen Bestands | 20 Verträge, mit dem Plugin und mit dem Web-Renderer erzeugt | dieselben Maße, das Seitenbild ohne Flurstücksbeschriftung (`blatt_svg(…, flst_beschriften=False)`), weil QGIS diese Beschriftung nach eigenen Regeln setzt. Ausgegeben werden nur laufende Nummern. | `scripts/lageplan_pilot_vergleich.py` |

Nach einer gewollten Änderung am Lageplan oder am Satz des Plugins werden die Referenzen neu erzeugt. Nach einem Update von WeasyPrint ist der Bildvergleich des Vertragstexts zu beachten.

### Oberflächentests

`client/e2e/` enthält 56 Testdateien. `make web-e2e` führt alle aus, in einem Playwright-Container mit Zugriff auf die Demo-Umgebung.

| Thema | Regel | Beleg |
| --- | --- | --- |
| Warten | Die Tests warten mit `warten()` aus `client/e2e/warten.py`, nicht mit `page.wait_for_function`. Die Sicherheitsregeln der Seite verbieten `eval` (Kapitel 8). | `client/e2e/warten.py` |
| axe-core | Die Tests spielen axe-core mit `page.evaluate` ein, nicht über ein Skript-Element. | `client/e2e/test_barrierefreiheit.py` |
| Tablet | `test_aussendienst.py` prüft mit 820 × 1180 Pixel, Touch und Geolocation. | `client/e2e/test_aussendienst.py` |
| Reihenfolge | `test_fortfuehrungen.py` läuft nach `test_alkis_import.py`. | `Makefile` |
| Spuren | Jeder Browser-Kontext zeichnet eine Playwright-Spur auf. Scheitert ein Test, bleiben seine Spuren als `client/e2e-spuren/<test>-<n>.zip` liegen, sonst werden sie gelöscht. Ansehen mit `npx playwright show-trace` oder trace.playwright.dev. Die CI lädt sie bei Fehlschlag als Artefakt `playwright-spuren` hoch (7 Tage). | `client/e2e/spur/sitecustomize.py` |
| Kein Neuladen nach Wechsel | Eine Seite, die beim Öffnen etwas erledigt und meldet (z. B. den Abgleich der Pakete), wird nach dem Wechsel nicht neu geladen. Sonst hängt das Ergebnis davon ab, ob die erste Runde schon fertig war. | `client/e2e/test_abnahme_phase5.py` |
| Tippen nach Sprung | Nach Strg+K tippt der Test erst, wenn das Suchfeld den Fokus hat und leer ist. Er klickt den gesuchten Treffer, nicht den ersten. | `client/e2e/test_suche.py` |
| CI | Der Job `oberflaeche` führt die Oberflächentests gegen die Compose-Umgebung aus. | `.github/workflows/web.yml` |

### Wegwerf-Mandanten

Ein Wegwerf-Mandant ist eine frische Datenbank mit allen Migrationen und dem Demobestand. Er steht kurz in der Steuerdatenbank und wird danach vollständig gelöscht. Seine Datenbank heißt `pacht_wegwerf_<kennung>` (`server/tests/wegwerf.py`).

```python
with wegwerf_mandant() as (kennung, cfg):   # in pytest
    ...
```

```bash
python tests/wegwerf.py anlegen e2e-schreiben     # für die Oberflächentests
python tests/wegwerf.py entfernen e2e-schreiben
```

Ein Wegwerf-Mandant trägt die Einstellung `anmeldebereich_mitnutzen` und nutzt so den Anmeldebereich der Demo mit. Das wirkt nur in den Umgebungen `entwicklung` und `test` (`mandanten.py`, `bereich_eindeutig`).

### Regeln für Tests

1. **Schreibende Tests laufen nur auf einem Wegwerf-Mandanten.** Vorgangseinträge bleiben wegen der Prüfkette für immer. Auf der Demo-Datenbank blieben sie dauerhaft stehen.
2. **Lesende Tests auf der Demo-Datenbank hinterlassen nichts.** Brauchen sie Dokumente oder Aufgaben, legen sie diese als Eigentümer des Schemas ohne Trigger an (`session_replication_role = replica`) und entfernen sie wieder. So entstehen keine Vorgangseinträge (`server/tests/test_auskunft.py`).
3. **Live-Aktualisierung gegen die Demo nur mit `pg_notify` prüfen.** So entstehen keine Vorgangseinträge.
4. **Keine echten Daten.** Tests nutzen nur den Demobestand „Musterstadt“ und erzeugte Daten.
5. **Jede neue Seite kommt in `test_barrierefreiheit.py`.**
6. **Ein Fachmodul, das den Kern nachbildet, bekommt einen Vergleichstest** gegen den Fachdienst des Kerns oder gegen eine Referenz.

### Lasttest

`server/lasttest/lasttest.py` legt eine Wegwerf-Datenbank an, füllt sie mit erfundenen Daten und räumt am Ende auf.

| Thema | Angabe |
| --- | --- |
| Bestand | 8.500 Flurstücke, 400 Pächter, 1.000 Verträge, rund 1.300 Pachtflächen. Die Trigger rechnen wie im Betrieb. |
| Last | 20 gleichzeitige Benutzer, 2 Sekunden Denkpause |
| Schritt Datenbank | Vertragsliste und Vektorkachel der Flurstücke |
| Schritt API | Vertragsliste als große Seite (500) und seitenweise (50), mit 1 und 4 Prozessen, mit Denkpause und als Überlast |
| `--abnahme` | alle Seiten der Auskunft; Ziel: jede unter 1 s (95 %). Dazu eine Änderung über den Schreibweg des Kerns bis zur Meldung im Strom `/aenderungen`. |
| `--abnahme2` | Lesen und Schreiben gemischt; Ziel: unter 1 s (95 %), keine Fehler, Prüfkette danach gültig |
| `--abnahme3` | Geometrie bearbeiten und Lageplan-Vorschau; Ziel: Bearbeiten 95 % unter 1 s, Vorschau 95 % unter 5 s |
| `--abnahme4` | Hintergrundaufgaben mit großen Dateien, während 20 Benutzer lesen; Ziel: jede Hintergrundaufgabe fertig und unter 5 Minuten, Lesen weiter 95 % unter 1 s |

Gemessene Werte für die Vertragsliste mit 50 Zeilen je Seite, 20 Benutzern und 2 Sekunden Denkpause:

| API-Prozesse | Median | 95 % | Durchsatz unter Dauerlast |
| --- | --- | --- | --- |
| 1 | 393 ms | 565 ms | 37 Anfragen/s, ohne Fehler |
| 4 | 228 ms | 423 ms | 72 Anfragen/s, ohne Fehler |

Eine Vektorkachel der ganzen Gemarkung mit 8.500 Flurstücken braucht in der Datenbank 52 ms, ein Ausschnitt von 1 × 1 km 2 ms (`karte.py`, Kopfkommentar). Die Messung lässt sich mit `make web-lasttest` wiederholen.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Datum und Hardware der gemessenen Werte des Lasttests.
