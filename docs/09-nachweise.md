# 9 Nachweise

Dieses Kapitel sammelt die Nachweise für Prüfung, IT-Sicherheit, Datenschutz und Fachverantwortliche: zwei Prüflisten zur Sicherheit, die Abnahmen der Web-Anwendung und die Selbsttests zur Barrierefreiheit. Es beschreibt keine Maßnahmen. Maßnahmen für den Betrieb stehen in Kapitel 7, Maßnahmen zur Sicherheit in Kapitel 8.

## 9.1 Überblick

### Welche Nachweise es gibt

| Nachweis | Gegenstand | Stand | Abschnitt |
| --- | --- | --- | --- |
| BSI IT-Grundschutz | Web-Anwendung gegen sechs Bausteine des IT-Grundschutz-Kompendiums, Edition 2023, mit 100 Anforderungen | wird bei jeder Veröffentlichung geprüft | 9.2 |
| OWASP ASVS 4.0.3, Stufe 2 | Web-Anwendung gegen alle 259 Anforderungen der Stufe 2 | wird bei jeder Veröffentlichung geprüft | 9.3 |
| Technische Vorprüfungen | vier Prüfaufträge vor dem Bau der Web-Anwendung | 23.11.2026 | 9.4 |
| Abnahmen | fünf Ausbaustufen der Web-Anwendung, technisch und fachlich abgenommen | 23.11.2026 bis 30.11.2026 | 9.4 |
| Selbsttests Barrierefreiheit | Web-Anwendung gegen BITV 2.0 bzw. WCAG 2.1, Stufe AA, in fünf Selbsttests | 23.11.2026 bis 30.11.2026 | 9.5 |

Die beiden Prüflisten beschreiben den Stand, den der Einstieg dieser Dokumentation nennt. Abnahmen und Selbsttests sind datierte Nachweise. Sie beschreiben den Stand an ihrem Datum und werden nicht fortgeschrieben.

Alle Nachweise betreffen die Web-Anwendung. Prüflisten zur Sicherheit, Abnahmen und Selbsttests für das QGIS-Plugin gibt es in den Repositories nicht.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Sicherheits- und Barrierefreiheitsnachweise für das QGIS-Plugin.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Ergebnis des externen Penetrationstests. Er ist vor der Freigabe vorgesehen (Abschnitt 9.2, APP.3.1 A22). Umfang und Regeln stehen in W / `deploy/betrieb/PENTEST.md`, die Testkommunen in Kapitel 7, Abschnitt 7.4.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Datenschutz-Folgenabschätzung und Verzeichnis der Verarbeitungstätigkeiten der Kommune.

### Pflege der Prüflisten

Die Prüflisten werden bei jeder Veröffentlichung (Merge nach `main`) und bei jeder sicherheitsrelevanten Änderung geprüft. Betroffene Zeilen werden dabei angepasst. Die Vorlage für Pull Requests enthält dafür einen Prüfpunkt (W / `.github/pull_request_template.md`).

Ein Test prüft das Format der Prüflisten automatisch (W / `server/tests/test_pruefliste.py`):

| Prüfliste | Was der Test prüft |
| --- | --- |
| ASVS | Jede Anforderung der Stufe 2 steht genau einmal in der Tabelle, in der Reihenfolge des Standards. Die Liste der Kennungen steht in W / `server/tests/daten/asvs-4.0.3-stufe2.txt`. Jede Zeile hat einen gültigen Status und einen Nachweis. Die Anzahlen in der Zusammenfassung stimmen. Die Liste „Offen“ nennt genau die Anforderungen mit Status *offen*. |
| Grundschutz | Die Übersicht nennt genau die sechs Bausteine. Jeder Baustein hat so viele Anforderungen, wie die Übersicht angibt, keine doppelt. Jede Zeile hat eine gültige Umsetzung und eine Maßnahme. |

### Zusammenfassung in Zahlen

Die Zahlen sind aus den Tabellen in 9.2 und 9.3 nachgezählt.

**BSI IT-Grundschutz** nach Umsetzung:

| Baustein | Titel | Anforderungen | ja | teilweise | nein | entbehrlich |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| APP.3.1 | Webanwendungen und Webservices | 11 | 9 | 1 | 1 | 0 |
| APP.4.3 | Relationale Datenbanken | 17 | 7 | 8 | 1 | 1 |
| SYS.1.6 | Containerisierung | 26 | 18 | 7 | 1 | 0 |
| ORP.4 | Identitäts- und Berechtigungsmanagement | 24 | 15 | 7 | 1 | 1 |
| OPS.1.1.5 | Protokollierung | 11 | 5 | 4 | 2 | 0 |
| CON.3 | Datensicherungskonzept | 11 | 4 | 6 | 0 | 1 |
| **zusammen** | | **100** | **58** | **33** | **6** | **3** |

Nach Zuständigkeit: 41 Anforderungen liegen bei der Anwendung, 44 beim Betrieb und 14 bei beiden. Eine Anforderung (APP.4.3 A13) hat keine Zuständigkeit, weil sie entbehrlich ist.

**OWASP ASVS 4.0.3, Stufe 2** nach Status:

| Kapitel | Titel | Anforderungen | erfüllt | teilweise | Betrieb | offen | n. z. |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V1 | Architektur, Entwurf und Bedrohungsmodell | 38 | 27 | 10 | 1 | 0 | 0 |
| V2 | Authentisierung | 53 | 28 | 8 | 2 | 3 | 12 |
| V3 | Sitzungsverwaltung | 18 | 12 | 0 | 0 | 1 | 5 |
| V4 | Zugriffskontrolle | 9 | 8 | 1 | 0 | 0 | 0 |
| V5 | Validierung, Bereinigung und Kodierung | 30 | 27 | 2 | 0 | 0 | 1 |
| V6 | Kryptografie im Ruhezustand | 13 | 6 | 4 | 2 | 0 | 1 |
| V7 | Fehlerbehandlung und Protokollierung | 12 | 10 | 1 | 1 | 0 | 0 |
| V8 | Datenschutz | 15 | 7 | 6 | 0 | 1 | 1 |
| V9 | Kommunikation | 7 | 5 | 2 | 0 | 0 | 0 |
| V10 | Schadcode | 5 | 3 | 0 | 1 | 0 | 1 |
| V11 | Geschäftslogik | 8 | 4 | 4 | 0 | 0 | 0 |
| V12 | Dateien und Ressourcen | 15 | 13 | 2 | 0 | 0 | 0 |
| V13 | API und Webdienste | 13 | 6 | 2 | 0 | 0 | 5 |
| V14 | Konfiguration | 23 | 17 | 3 | 0 | 1 | 2 |
| **zusammen** | | **259** | **173** | **45** | **7** | **6** | **28** |

**Abnahmen und Selbsttests:**

| Nachweis | Datum | Ergebnis |
| --- | --- | --- |
| Technische Vorprüfungen | 23.11.2026 | alle vier Prüfaufträge geklärt; ein Fehler gefunden und behoben |
| Abnahme „Auskunft“ | 23.11.2026 | technisch und fachlich abgenommen |
| Abnahme „Sachdaten“ | 27.11.2026 | technisch und fachlich abgenommen; fachliche Abnahme ohne Befund |
| Abnahme „Geometrie und Druck“ | 28.11.2026 | technisch und fachlich abgenommen; fachliche Abnahme ohne Befund |
| Abnahme „Massenverarbeitung und Verwaltung“ | 29.11.2026 | technisch und fachlich abgenommen, ohne Mängel |
| Abnahme „Außendienst“ | 30.11.2026 | technisch und fachlich abgenommen; Feldtest auf echten Tablets erfolgreich |
| Selbsttests Barrierefreiheit | 23.11.2026 bis 30.11.2026 | axe-core in allen fünf Selbsttests ohne Befund; Test mit Bildschirmleser und weitere Punkte offen vor dem Echtbetrieb (9.5) |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 9.2 BSI IT-Grundschutz

Die Prüfliste ordnet die Anforderungen aus dem [IT-Grundschutz-Kompendium, Edition 2023](https://www.bsi.bund.de/DE/Themen/Unternehmen-und-Organisationen/Standards-und-Zertifizierung/IT-Grundschutz/IT-Grundschutz-Kompendium/it-grundschutz-kompendium_node.html) den Maßnahmen und Fundstellen der Web-Anwendung zu. Sie dient der Kommune bzw. dem Rechenzentrum als Vorlage für den IT-Grundschutz-Check. Den Teil **Anwendung** belegt der Lieferumfang. Den Teil **Betrieb** setzt die Kommune um und trägt ihren Stand ein. Die anwendungsnahen Nachweise im Einzelnen stehen in Abschnitt 9.3.

### Spalten

| Spalte | Bedeutung |
| --- | --- |
| Anforderung | Kennung der Anforderung im Baustein (z. B. „A1“), Titel und Stufe in Klammern: B = Basis, S = Standard, H = erhöhter Schutzbedarf |
| Maßnahme und Fundstelle | Wie die Anforderung umgesetzt ist. Fundstellen sind Pfade im Repository der Web-Anwendung oder Kapitel dieser Dokumentation. |
| Umsetzung | wie im Grundschutz-Check: *ja*, *teilweise*, *nein*, *entbehrlich* |
| Zuständig | *Anwendung* (Code und Lieferumfang: Compose, Helm, Skripte, Dokumentation) oder *Betrieb* (Kommune bzw. Rechenzentrum); bei geteilter Zuständigkeit beide |

Entfallene Anforderungen der Edition 2023 sind nicht aufgeführt.

### Bausteine

| Baustein | Titel | Anforderungen (ohne entfallene) |
|---|---|---|
| [APP.3.1](#app31-webanwendungen-und-webservices) | Webanwendungen und Webservices | 11 |
| [APP.4.3](#app43-relationale-datenbanken) | Relationale Datenbanken | 17 |
| [SYS.1.6](#sys16-containerisierung) | Containerisierung | 26 |
| [ORP.4](#orp4-identitäts--und-berechtigungsmanagement) | Identitäts- und Berechtigungsmanagement | 24 |
| [OPS.1.1.5](#ops115-protokollierung) | Protokollierung | 11 |
| [CON.3](#con3-datensicherungskonzept) | Datensicherungskonzept | 11 |

### APP.3.1 Webanwendungen und Webservices

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Authentisierung (B) | OpenID Connect mit Keycloak je Kommune; Passwortregel, Sperre nach Fehlversuchen, Zwei-Faktor-Pflicht (`deploy/betrieb/realm.sh`); Token-Prüfung in `server/pachtserver/anmeldung.py` | ja | Anwendung |
| A4 Kontrolliertes Einbinden von Dateien und Inhalten (B) | Uploads mit Grenzen, Typprüfung nach Inhalt, optional Virenscanner (`rumpf.py`, `dateipruefung.py`); Dokumentablage nur unter Freigaben; CSP `script-src 'self'`, keine fremden Skripte | ja | Anwendung |
| A7 Schutz vor unerlaubter automatisierter Nutzung (B) | Anfragelimits je Adresse in nginx (`client/nginx-grenzen.conf`), Keycloak-Sperre; Betriebskennzahlen und Alarme | ja | Anwendung |
| A14 Schutz vertraulicher Daten (B) | TLS nach außen und zur Datenbank; Bankverbindung nur mit Recht; keine Personendaten in Protokollen; Downloads `no-store` | ja | Anwendung |
| A8 Systemarchitektur (S) | Architektur und Netze dokumentiert (Kapitel 1, Kapitel 7); Kapitel 8 | ja | Anwendung |
| A9 Beschaffung von Webanwendungen und Webservices (S) | Sicherheitsanforderungen und Nachweise: diese Prüfliste, ASVS Stufe 2 (Abschnitt 9.3) | ja | Betrieb |
| A11 Sichere Anbindung von Hintergrundsystemen (S) | Datenbank nur im internen Netz mit TLS `verify-full` und eigenem Benutzer je Kommune; Kartendienste nur freigegebene Server (`kartendienste.py`); SMTP mit TLS einstellbar | ja | Anwendung |
| A12 Sichere Konfiguration (S) | `PACHT_UMGEBUNG=betrieb` (ohne Schnittstellenbeschreibung, mit Warnungen), sichere Voreinstellungen in Compose/Helm, `geheimnisse.sh pruefen` | ja | Anwendung |
| A21 Sichere HTTP-Konfiguration (S) | CSP, HSTS, `nosniff`, `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy` (`client/nginx-sicherheit.conf`); TLS 1.2/1.3 (`nginx-tls.conf`) | ja | Anwendung |
| A22 Penetrationstest und Revision (S) | externer Penetrationstest vor der Freigabe vorgesehen; Umfang, Regeln und Testkommunen vorbereitet (`PENTEST.md`, `pentest.sh`) | teilweise | Anwendung / Betrieb |
| A20 Einsatz von Web Application Firewalls (H) | keine WAF im Lieferumfang; bei erhöhtem Schutzbedarf vor nginx bzw. am Ingress | nein | Betrieb |

### APP.4.3 Relationale Datenbanken

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Sicherheitsrichtlinie für Datenbanksysteme (B) | Vorgaben in Kapitel 8; die Richtlinie selbst erstellt die Kommune | teilweise | Betrieb |
| A3 Basishärtung des DBMS (B) | kein veröffentlichter Port, `pg_hba.conf` nur `hostssl` mit SCRAM (`deploy/betrieb/postgres/`), Container ohne Netz nach außen, nur nötige Capabilities | ja | Anwendung |
| A4 Geregeltes Anlegen neuer Datenbanken (B) | `verwaltung datenbank-anlegen` und `mandant-anlegen` (eigene Datenbank, eigener Benutzer, CONNECT eingeschränkt), im Helm-Chart über `mandanten` | ja | Anwendung |
| A9 Datensicherung eines Datenbanksystems (B) | `sichern.sh` (pg_dump je Kommune, Steuerdatenbank, Rollen, Keycloak, Prüfsummen), Übung mit `wiederherstellung-ueben.sh` | ja | Anwendung / Betrieb |
| A11 Ausreichende Dimensionierung der Hardware (S) | Richtwerte in Kapitel 7 (Voraussetzungen), Ressourcengrenzen je Container; Betriebskennzahlen zur Auslastung | teilweise | Betrieb |
| A12 Einheitlicher Konfigurationsstandard (S) | Konfiguration als Code (Compose, `pg_hba.conf`, Helm-Werte) | ja | Anwendung |
| A13 Restriktive Handhabung von Datenbank-Links (S) | keine Datenbank-Links (`dblink`/`postgres_fdw` nicht genutzt) | entbehrlich | – |
| A16 Verschlüsselung der Datenbankanbindung (S) | TLS mit Zertifikatsprüfung `verify-full` gegen eigene CA (`test_tls.py`) | ja | Anwendung |
| A17 Datenübernahme oder Migration (S) | versionierte Migrationen mit Prüfsumme, Kernschema nur erweiternd (`server/pachtserver/migration.py`); Übernahme aus dem Plugin dokumentiert (Kapitel 7) | ja | Anwendung |
| A18 Überwachung des DBMS (S) | Healthchecks; Pool-Auslastung und Erreichbarkeit je Kommune als Betriebskennzahl; Datenbankprotokoll im Container-Protokoll | teilweise | Betrieb |
| A19 Schutz vor schädlichen Datenbank-Skripten (S) | nur parametrisierte Abfragen; Regeln gespeicherter Filtervorlagen (in der Web-Anwendung Ansichten) vor jeder Anwendung geprüft; eigene SQL-Auswertungen nur lesend mit eigener Rolle | ja | Anwendung |
| A20 Regelmäßige Audits (S) | Prüfkette der Vorgänge (`fn_vorgang_pruefen`), Zugriffsprotokoll; Audit der Datenbankkonfiguration durch den Betrieb | teilweise | Betrieb |
| A21 Einsatz von Datenbank Security Tools (H) | nicht im Lieferumfang | nein | Betrieb |
| A22 Notfallvorsorge (H) | Wiederherstellung im Ernstfall und auf neuem Server beschrieben (Kapitel 7) | teilweise | Betrieb |
| A23 Archivierung (H) | Vorgänge dauerhaft; Archivierung ausgeschiedener Verträge nach Vorgaben der Kommune | teilweise | Betrieb |
| A24 Datenverschlüsselung in der Datenbank (H) | keine Spaltenverschlüsselung; Verschlüsselung des Datenträgers durch den Betrieb (Kapitel 8) | teilweise | Betrieb |
| A25 Sicherheitsprüfungen von Datenbanksystemen (H) | Prüfung der Instanz durch den Betrieb | teilweise | Betrieb |

### SYS.1.6 Containerisierung

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Planung des Container-Einsatzes (B) | Compose für einen Server (`deploy/betrieb`), Helm-Chart für Rechenzentren (`deploy/helm`); Planung in Kapitel 7 | ja | Anwendung |
| A2 Planung der Verwaltung von Containern (B) | Einrichten, Aktualisieren, Überwachen und Zuständigkeiten in Kapitel 7 | ja | Betrieb |
| A3 Sicherer Einsatz containerisierter IT-Systeme (B) | nur lesbares Dateisystem, keine Capabilities, `no-new-privileges`, PodSecurity `restricted` | ja | Anwendung |
| A4 Planung der Bereitstellung und Verteilung von Images (B) | Images aus dem Repository gebaut bzw. in eigener Registry (Kapitel 7), Basis-Images per Digest | ja | Anwendung / Betrieb |
| A5 Separierung der Administrations- und Zugangsnetze (B) | interne Netze `daten`, `keycloak_daten`; Keycloak-Verwaltung nur aus dem Verwaltungsnetz (`nginx-verwaltung.conf`); NetworkPolicies (Helm) | ja | Anwendung |
| A6 Verwendung sicherer Images (B) | offizielle Basis-Images per Digest, Trivy in der CI, Ziel `betrieb` ohne Testpakete | ja | Anwendung |
| A7 Persistenz von Protokollierungsdaten (B) | Protokolle auf stdout; Docker-Protokolle rotiert (5 × 20 MB); Weiterleitung an zentrales System in Kapitel 7 | teilweise | Betrieb |
| A8 Sichere Speicherung von Zugangsdaten (B) | Docker-Secrets bzw. Kubernetes-Secrets als Dateien (`…_FILE`), nicht in Umgebungsvariablen oder Images | ja | Anwendung |
| A9 Eignung für Container-Betrieb (S) | Anwendung zustandslos (API), Daten in der Datenbank; Worker horizontal teilbar | ja | Anwendung |
| A10 Richtlinie für Images und Container-Betrieb (S) | Vorgaben in dieser Prüfliste und in Kapitel 7; Richtlinie der Kommune | teilweise | Betrieb |
| A11 Nur ein Dienst pro Container (S) | je Container ein Dienst (API, Worker, nginx, Keycloak, Datenbank) | ja | Anwendung |
| A12 Verteilung sicherer Images (S) | Images per Digest in Compose/Helm; Images selbst nicht signiert | teilweise | Anwendung |
| A13 Freigabe von Images (S) | Freigabe über Pull Request und CI; Freigabe im Betrieb nach Update-Verfahren (Kapitel 7) | ja | Anwendung / Betrieb |
| A14 Aktualisierung von Images (S) | Dependabot für Docker und Compose, Trivy; Update-Verfahren in Kapitel 7 | ja | Anwendung / Betrieb |
| A15 Limitierung der Ressourcen pro Container (S) | CPU, Speicher, Prozesse (`PACHT_GRENZE_…`), im Helm-Chart `resources` | ja | Anwendung |
| A16 Administrativer Fernzugriff auf Container (S) | keine SSH-Dienste in Containern; Verwaltung nur über Docker bzw. `kubectl` | ja | Anwendung |
| A17 Ausführung von Containern ohne Privilegien (S) | ohne root (UID 101 bzw. eigene UID), keine privilegierten Container | ja | Anwendung |
| A18 Accounts der Anwendungsdienste (S) | eigene Datenbank-Benutzer je Dienst und Kommune, kein ServiceAccount-Token in Pods | ja | Anwendung |
| A19 Einbinden von Datenspeichern in Container (S) | nur nötige Volumes, Konfiguration und Secrets nur lesend; Dokumentablage nur ausdrücklich eingebunden | ja | Anwendung |
| A20 Absicherung von Konfigurationsdaten (S) | Konfiguration versioniert, Geheimnisse getrennt in `geheim/` (0700) bzw. Tresor | ja | Anwendung |
| A21 Erweiterte Sicherheitsrichtlinien (H) | seccomp `RuntimeDefault` (Helm); kein AppArmor-/SELinux-Profil im Lieferumfang | teilweise | Betrieb |
| A22 Vorsorge für Untersuchungen (H) | Protokolle zentral sichern (Kapitel 7); Abbild von Containern nicht vorgesehen | teilweise | Betrieb |
| A23 Unveränderlichkeit der Container (H) | nur lesbares Dateisystem (außer Keycloak), Images per Digest | ja | Anwendung |
| A24 Hostbasierte Angriffserkennung (H) | nicht im Lieferumfang | nein | Betrieb |
| A25 Hochverfügbarkeit (H) | Helm: mehrere API-Pods, PodDisruptionBudgets; Datenbank-HA beim Rechenzentrum | teilweise | Betrieb |
| A26 Weitergehende Isolation und Kapselung (H) | interne Netze und NetworkPolicies; keine Sandbox-Laufzeit (gVisor, Kata) | teilweise | Betrieb |

### ORP.4 Identitäts- und Berechtigungsmanagement

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Regelung für Einrichtung und Löschung von Benutzenden (B) | Grundsätze in Kapitel 8 (persönliche Konten, Ausscheiden: deaktivieren); Verfahren der Kommune | teilweise | Betrieb |
| A2 Einrichtung, Änderung und Entzug von Berechtigungen (B) | Rollen im Anmeldebereich, verwaltet von der Mandantenadministration im Anmeldedienst; Änderungen als Verwaltungsereignis protokolliert | ja | Anwendung / Betrieb |
| A3 Dokumentation der Kennungen und Rechteprofile (B) | Rechteprofile: Matrix in `rechte.py` und Kapitel 8 (per Test gleich gehalten), Rollenkonzept in Kapitel 8; Kontenliste in Keycloak | ja | Anwendung / Betrieb |
| A4 Aufgabenverteilung und Funktionstrennung (B) | Rollen mit getrennten Aufgaben (Kapitel 8) | ja | Anwendung |
| A5 Vergabe von Zutrittsberechtigungen (B) | Räume und Serverraum der Kommune | entbehrlich | Betrieb |
| A6 Vergabe von Zugangsberechtigungen (B) | Zugang nur mit Konto im Anmeldebereich der Kommune; technische Konten mit Zufallspasswörtern (`geheimnisse.sh`) | ja | Anwendung / Betrieb |
| A7 Vergabe von Zugriffsrechten (B) | Rechte über Rollen, geprüft bei jedem Aufruf (`braucht(...)`) | ja | Anwendung |
| A8 Regelung des Passwortgebrauchs (B) | Passwortregel in Keycloak; Regelung für Mitarbeitende durch die Kommune | teilweise | Betrieb |
| A9 Identifikation und Authentisierung (B) | persönliche Konten, OIDC, Zwei-Faktor-Pflicht | ja | Anwendung |
| A22 Regelung zur Passwortqualität (B) | mindestens 12 Zeichen, höchstens 128, nicht Benutzername/E-Mail, keine Zeichenregeln (`realm.sh`) | ja | Anwendung |
| A23 Regelung für passwortverarbeitende Anwendungen (B) | Passwörter nur in Keycloak (Hash), Anwendung sieht keine Passwörter; Dienstpasswörter als Secret-Dateien | ja | Anwendung |
| A10 Schutz von Kennungen mit weitreichenden Berechtigungen (S) | Keycloak-`master` mit persönlichem Konto und 2FA, nur aus Verwaltungsnetz; `pacht_admin` nur für Einrichtung, Migration, Datenbanksicherung | ja | Anwendung / Betrieb |
| A11 Zurücksetzen von Passwörtern (S) | über Keycloak mit temporärem Passwort bzw. E-Mail-Link (bei SMTP); Identitätsprüfung durch Mandantenadministration | teilweise | Betrieb |
| A12 Authentisierungskonzept (S) | Kapitel 8 | ja | Anwendung |
| A13 Geeignete Auswahl von Authentisierungsmechanismen (S) | Passwort + TOTP, WebAuthn möglich; Sperre nach Fehlversuchen | ja | Anwendung |
| A14 Kontrolle der Wirksamkeit der Benutzendentrennung (S) | Tests der Rechte und Mandantentrennung (`test_anmeldung.py`, `test_mandanten.py`, `test_db_benutzer.py`) | ja | Anwendung |
| A15 Prozesse beim Identitäts- und Berechtigungsmanagement (S) | jährliche Überprüfung mit Vorlage (Kapitel 8) | teilweise | Betrieb |
| A16 Richtlinien für Zugriffs- und Zugangskontrolle (S) | Rollenkonzept in Kapitel 8; Richtlinie der Kommune | teilweise | Betrieb |
| A17 Auswahl von IAM-Systemen (S) | Keycloak (verbreitet, OIDC-Standard, Föderation mit dem Verzeichnis der Kommune möglich) | ja | Anwendung |
| A18 Einsatz eines zentralen Authentisierungsdienstes (S) | Keycloak als zentraler Dienst; Anbindung an das Verzeichnis (AD/LDAP) der Kommune möglich | ja | Anwendung / Betrieb |
| A19 Einweisung in Authentisierungsverfahren (S) | Einrichtung der Authenticator-App beim ersten Anmelden; Einweisung durch die Kommune | teilweise | Betrieb |
| A20 Notfallvorsorge für das IAM-System (H) | Keycloak-Datenbank in der täglichen Datenbanksicherung, Wiederherstellung beschrieben (Kapitel 7) | teilweise | Betrieb |
| A21 Mehr-Faktor-Authentisierung (H) | Pflicht für neue Konten (`realm.sh`) | ja | Anwendung |
| A24 Vier-Augen-Prinzip für administrative Tätigkeiten (H) | nicht technisch erzwungen; Begründungspflicht und Vorgänge | nein | Betrieb |

### OPS.1.1.5 Protokollierung

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Sicherheitsrichtlinie für die Protokollierung (B) | Übersicht der Protokolle mit Inhalt, Aufbewahrung, Zugriff (Kapitel 7); Richtlinie der Kommune | teilweise | Betrieb |
| A3 Konfiguration der Protokollierung auf System- und Netzebene (B) | Anwendung, Webserver, Keycloak, Datenbank, Datenbanksicherung protokollieren voreingestellt; Betriebssystem und Netz durch den Betrieb | teilweise | Betrieb |
| A4 Zeitsynchronisation der IT-Systeme (B) | NTP in der Härtungs-Checkliste (Kapitel 8); Zeitangaben in UTC | ja | Betrieb |
| A5 Einhaltung rechtlicher Rahmenbedingungen (B) | keine Personendaten im Anwendungsprotokoll, nginx ohne Abfrageteil, Fristen für Zugriffsprotokoll und Keycloak-Ereignisse; Verzeichnis der Verarbeitungstätigkeiten durch die Kommune | ja | Anwendung / Betrieb |
| A6 Aufbau einer zentralen Protokollierungsinfrastruktur (S) | JSON-Zeilen für die Übernahme; zentrales System durch den Betrieb | teilweise | Betrieb |
| A8 Archivierung von Protokollierungsdaten (S) | Vorgänge dauerhaft; übrige nach Frist (Kapitel 7) | teilweise | Betrieb |
| A9 Bereitstellung von Protokollierungsdaten für die Auswertung (S) | Zugriffsprotokoll und Vorgänge in der Anwendung (Recht `vorgaenge_pruefen`), Betriebskennzahlen für Prometheus | ja | Anwendung |
| A10 Zugriffsschutz für Protokollierungsdaten (S) | Zugriffsprotokoll nur anfügbar (Migration 0021), Auswertung nur mit Recht; Container-Protokolle nur für den Betrieb | ja | Anwendung / Betrieb |
| A11 Steigerung des Protokollierungsumfangs (H) | Lesezugriffe je Kommune zuschaltbar (`zugriffsprotokoll_lesen`) | ja | Anwendung |
| A12 Verschlüsselung der Protokollierungsdaten (H) | Übertragung an das zentrale System verschlüsselt einrichten | nein | Betrieb |
| A13 Hochverfügbare Protokollierungsinfrastruktur (H) | Sache des zentralen Systems | nein | Betrieb |

### CON.3 Datensicherungskonzept

| Anforderung | Maßnahme und Fundstelle | Umsetzung | Zuständig |
|---|---|---|---|
| A1 Erhebung der Einflussfaktoren (B) | Was gesichert werden muss (Datenbanken, Keycloak, Geheimnisse, Dokumente im Dateisystem): Kapitel 7; Datenmengen und Zeiten erhebt der Betrieb | teilweise | Betrieb |
| A2 Festlegung der Verfahrensweisen (B) | `sichern.sh` täglich, Aufbewahrung, außer Haus verschlüsselt (Kapitel 7) | ja | Anwendung / Betrieb |
| A4 Erstellung von Datensicherungsplänen (B) | Tabelle Was/Wie/Wann/Aufbewahrung und cron-Beispiel in Kapitel 7 | ja | Betrieb |
| A5 Regelmäßige Datensicherung (B) | täglich per cron (`sichern.sh`), Prüfsummen | ja | Betrieb |
| A12 Sichere Aufbewahrung der Speichermedien (B) | anderer Datenträger, außer Haus verschlüsselt; Geheimnisse getrennt | teilweise | Betrieb |
| A14 Schutz von Datensicherungen (B) | Rechte 0700/0600, Prüfsummen; Verschlüsselung außer Haus (`restic`, `borg`) | teilweise | Betrieb |
| A15 Regelmäßiges Testen der Datensicherungen (B) | `wiederherstellung-ueben.sh` vierteljährlich und nach jedem Update, Protokollvorlage (Kapitel 7) | ja | Anwendung / Betrieb |
| A6 Entwicklung eines Datensicherungskonzepts (S) | Bausteine in Kapitel 7; Konzept der Kommune | teilweise | Betrieb |
| A7 Beschaffung eines geeigneten Datensicherungssystems (S) | Ziel für die Sicherungsdateien beim Betrieb | entbehrlich | Betrieb |
| A9 Voraussetzungen für die Online-Datensicherung (S) | bei Datenbanksicherung zu einem Dienstleister: Vertrag, Verschlüsselung vor der Übertragung | teilweise | Betrieb |
| A13 Einsatz kryptografischer Verfahren bei der Datensicherung (H) | Verschlüsselung außer Haus empfohlen; die Datenbanksicherung am Server ist nicht verschlüsselt | teilweise | Betrieb |
<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 9.3 OWASP ASVS Stufe 2

Die Prüfliste weist die Web-Anwendung gegen den [OWASP Application Security Verification Standard 4.0.3](https://github.com/OWASP/ASVS/tree/v4.0.3) nach, Stufe 2. Sie enthält alle 259 Anforderungen der Stufe in der Reihenfolge des Standards. Die Anforderungen stehen in deutscher Kurzfassung. Maßgeblich ist der englische Text des Standards (CC BY-SA 4.0).

### Spalten und Status

| Spalte | Bedeutung |
| --- | --- |
| Nr. | Nummer der Anforderung im Standard (z. B. „2.1.7“) |
| Anforderung (Kurzfassung) | Inhalt der Anforderung in deutscher Kurzfassung |
| Status | einer der fünf Werte aus der folgenden Tabelle |
| Nachweis / Bemerkung | Fundstellen im Repository der Web-Anwendung (`server/pachtserver/…`, `client/…`, `deploy/…`), Tests (`server/tests/…`) und Kapitel dieser Dokumentation; bei *teilweise* und *offen* der Rest bzw. das Restrisiko |

Keycloak-Einstellungen gelten für Anmeldebereiche aus `deploy/betrieb/realm.sh`.

| Status | Bedeutung | Anzahl |
|---|---|---|
| erfüllt | von Anwendung und Lieferumfang erfüllt; Nachweis genannt | 173 |
| teilweise | zum Teil erfüllt; der Rest steht in der Bemerkung | 45 |
| Betrieb | erfüllt, wenn der Betrieb die genannte Vorgabe aus Kapitel 7 oder 8 umsetzt | 7 |
| offen | nicht erfüllt; Restrisiko oder geplante Maßnahme in der Bemerkung | 6 |
| n. z. | nicht zutreffend (Technik wird nicht verwendet) | 28 |
| | **zusammen** | **259** |

### Offene Anforderungen

Sechs Anforderungen sind nicht erfüllt. Restrisiko bzw. geplante Maßnahme stehen in der Zeile der Anforderung.

**Offen**: 2.1.7 (Abgleich mit kompromittierten Passwörtern), 2.1.8 (Anzeige der Passwortstärke), 2.4.5 (Zusätzliche Ableitung mit geheimem Salz (Pepper)), 3.7.1 (Erneute Anmeldung vor sensiblen Aktionen), 8.3.6 (Schutzbedürftige Daten im Speicher überschrieben), 14.4.2 (API-Antworten mit `Content-Disposition: attachment`).

### V1 Architektur, Entwurf und Bedrohungsmodell

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 1.1.1 | Sicherer Entwicklungsprozess über alle Phasen | erfüllt | Branches `dev` → `test` → `main` mit Pull Requests und Pflicht-CI (`.github/workflows/web.yml`) |
| 1.1.2 | Bedrohungsmodell bei jeder Entwurfsänderung | teilweise | Bedrohungsbetrachtung in Kapitel 8; nicht je Änderung – Prüfpunkt in der PR-Vorlage |
| 1.1.3 | Sicherheitsbedingungen in allen Anforderungen | teilweise | Rechte je Funktion in `rechte.py`; nicht systematisch je Anforderung formuliert |
| 1.1.4 | Vertrauensgrenzen, Komponenten und Datenflüsse dokumentiert | erfüllt | Kapitel 1; Netze in Kapitel 8; Netzwerktabelle für Kubernetes in Kapitel 7 |
| 1.1.5 | Architektur und angebundene Dienste analysiert | erfüllt | Kapitel 8; externe Dienste (Karten, SMTP, Virenscanner) in `networkPolicy.ausgehend` benannt |
| 1.1.6 | Zentrale, geprüfte Sicherheitsfunktionen | erfüllt | Anmeldung `anmeldung.py`, Rechte `rechte.py` (`braucht(...)`), Transaktion je Anfrage `transaktion.py`, Uploads `rumpf.py`/`dateipruefung.py` |
| 1.1.7 | Sicherheits-Checkliste für Entwicklung und Test | teilweise | PR-Vorlage (Definition of Done) und diese Prüfliste; keine eigene Secure-Coding-Richtlinie |
| 1.2.1 | Eigene Konten mit geringen Rechten je Komponente | erfüllt | Container ohne root, je Kommune eigener Datenbank-Benutzer, getrennte Konten für Auswertung und Bestand |
| 1.2.2 | Kommunikation zwischen Komponenten authentisiert | erfüllt | Datenbank: SCRAM + TLS `verify-full`; Betriebskennzahlen mit Token; API prüft jedes Token |
| 1.2.3 | Ein geprüftes Anmeldeverfahren, erweiterbar, überwacht | erfüllt | OpenID Connect mit Keycloak, Zwei-Faktor-Anmeldung, Ereignisprotokoll, Betriebskennzahl `pacht_anmeldung_fehler_total` |
| 1.2.4 | Alle Anmeldewege gleich stark | erfüllt | nur der Client `pachtverwaltung-web` (Authorization Code + PKCE); Test-Client mit Passwort-Grant im Betrieb entfernt (`realm.sh`); Außendienst nutzt dasselbe Token |
| 1.4.1 | Zugriffskontrolle nur auf dem Server | erfüllt | jede Route mit `braucht(recht)` bzw. Prüfung im Dienst; die Oberfläche blendet nur aus (`test_anmeldung.py`) |
| 1.4.4 | Ein einziger Mechanismus für Zugriffskontrolle | erfüllt | `rechte.py` als einzige Quelle; Test gleicht Matrix und Doku ab (`test_anmeldung.py`) |
| 1.4.5 | Rechte je Funktion statt nur je Rolle | erfüllt | Rechte (z. B. `bankverbindung_sehen`, `personendaten_exportieren`) werden geprüft, Rollen nur zugeordnet |
| 1.5.1 | Vorgaben zum Umgang mit Ein- und Ausgaben nach Art und Recht | teilweise | Pydantic-Modelle, Upload-Grenzen und Dateiprüfung; Personendaten-Regeln in Kapitel 8; keine geschlossene Datenklassifikation |
| 1.5.2 | Keine Serialisierung gegenüber nicht vertrauenswürdigen Clients | erfüllt | nur JSON; GeoPackage/Excel/NAS werden als Daten gelesen, nicht deserialisiert (kein pickle) |
| 1.5.3 | Eingabeprüfung auf vertrauenswürdiger Ebene | erfüllt | Prüfung in der API (Pydantic, Fachdienste des Kerns), nicht nur im Browser |
| 1.5.4 | Ausgabekodierung nahe am Interpreter | erfüllt | React kodiert beim Rendern; SQL nur parametrisiert; PDF über eigenen Satz ohne Datei- und Netzzugriff |
| 1.6.1 | Richtlinie für Schlüsselverwaltung | teilweise | Schlüssel und Passwörter in `geheim/` bzw. Tresor, Erneuerung des DB-Zertifikats in Kapitel 7; keine Richtlinie nach NIST SP 800-57 |
| 1.6.2 | Geheimnisse in Tresor oder API statt im Code | erfüllt | Docker-Secrets bzw. External Secrets Operator, `…_FILE` |
| 1.6.3 | Schlüssel und Passwörter austauschbar | teilweise | Passwörter und Zertifikate tauschbar (Secret-Datei ersetzen, Neustart); Wechsel von `mandanten_schluessel` nicht beschrieben |
| 1.6.4 | Geheimnisse im Client gelten als unsicher | erfüllt | keine Geheimnisse im Browser; öffentlicher Client mit PKCE; Außendienst-Schlüssel nur aus PIN/Token abgeleitet |
| 1.7.1 | Einheitliches Protokollformat | erfüllt | JSON-Zeilen in API und Worker, nginx als JSON |
| 1.7.2 | Protokolle sicher an ein entferntes System | Betrieb | Docker-Treiber `journald`/`syslog` bzw. Loki; Kapitel 7 |
| 1.8.1 | Schutzbedürftige Daten erkannt und eingestuft | teilweise | Personendaten, Bankverbindungen, Dokumente benannt (Rechte, Zugriffsprotokoll); keine formale Schutzbedarfsfeststellung – Aufgabe der Kommune |
| 1.8.2 | Schutzanforderungen je Stufe festgelegt und umgesetzt | teilweise | Bankverbindung nur mit Recht, Zugriffsprotokoll, Aufbewahrung in Kapitel 7; keine Stufen |
| 1.9.1 | Verschlüsselte Kommunikation zwischen Komponenten | teilweise | Browser–nginx TLS, API–Datenbank TLS; nginx–API und API–Keycloak im internen Netz unverschlüsselt (nur interne Docker-/Kubernetes-Netze) |
| 1.9.2 | Gegenseite wird geprüft (Zertifikate) | erfüllt | `sslmode=verify-full` mit eigener CA; Keycloak-JWKS über internes Netz, Token-Signatur geprüft |
| 1.10.1 | Versionsverwaltung mit Nachvollziehbarkeit | erfüllt | Git/GitHub, geschützter Branch `dev`, PRs mit Issue-Bezug |
| 1.11.1 | Komponenten mit Fach- und Sicherheitsfunktion dokumentiert | erfüllt | Kapitel 4 |
| 1.11.2 | Kein ungesicherter gemeinsamer Zustand in kritischen Abläufen | erfüllt | zustandslose API (Token je Anfrage), Transaktion je Anfrage, Hintergrundaufgaben mit `SKIP LOCKED` |
| 1.12.2 | Hochgeladene Dateien als Download oder mit CSP ausgeliefert | erfüllt | `dokumente.py`: `attachment` außer sicheren Vorschauformaten, dazu `Content-Security-Policy: sandbox; default-src 'none'` |
| 1.14.1 | Trennung von Komponenten unterschiedlichen Vertrauens | erfüllt | interne Netze `daten`/`keycloak_daten`, NetworkPolicies (Helm), nur nginx veröffentlicht |
| 1.14.2 | Signierte Binärdateien und geprüfte Wege bei der Verteilung | teilweise | Images per Digest, Actions per SHA; Images selbst nicht signiert |
| 1.14.3 | Build warnt vor veralteten oder unsicheren Komponenten | erfüllt | pip-audit, npm audit, Trivy in der CI; Dependabot |
| 1.14.4 | Build prüft das sichere Deployment | erfüllt | CI baut Images, prüft Compose, nginx mit TLS, Skripte und Helm (lint, kubeconform) |
| 1.14.5 | Isolation durch Container und Netze | erfüllt | Container mit nur lesbarem Dateisystem, ohne Capabilities, Netze getrennt; PDF-Erzeugung ohne Datei-/Netzzugriff |
| 1.14.6 | Keine veralteten Client-Techniken | erfüllt | React/TypeScript, keine Plugins |

### V2 Authentisierung

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 2.1.1 | Passwörter mindestens 12 Zeichen | erfüllt | Keycloak (Anmeldebereich aus `deploy/betrieb/realm.sh`): `length(12)` |
| 2.1.2 | Mindestens 64 Zeichen erlaubt, über 128 abgelehnt | erfüllt | Keycloak (Anmeldebereich aus `deploy/betrieb/realm.sh`): `maxLength(128)` |
| 2.1.3 | Keine Kürzung von Passwörtern | erfüllt | Keycloak kürzt nicht |
| 2.1.4 | Alle druckbaren Unicode-Zeichen erlaubt | erfüllt | Keycloak-Standard, keine Zeichenregeln |
| 2.1.5 | Benutzer können ihr Passwort ändern | erfüllt | Keycloak-Kontoverwaltung |
| 2.1.6 | Änderung verlangt altes und neues Passwort | erfüllt | Keycloak-Kontoverwaltung (erneute Anmeldung) |
| 2.1.7 | Abgleich mit kompromittierten Passwörtern | offen | Keycloak bietet `passwordBlacklist(<datei>)`; Liste und Einbindung noch nicht vorgesehen |
| 2.1.8 | Anzeige der Passwortstärke | offen | Keycloak-Standard-Theme ohne Stärkeanzeige |
| 2.1.9 | Keine Zusammensetzungsregeln | erfüllt | nur Länge, nicht Benutzername/E-Mail |
| 2.1.10 | Kein erzwungener Wechsel, keine Passwort-Historie | teilweise | kein periodischer Wechsel; `passwordHistory(5)` ist gesetzt (verhindert nur die Rückkehr zu alten Passwörtern) – bewusste Abweichung |
| 2.1.11 | Einfügen und Passwortmanager erlaubt | erfüllt | Keycloak-Anmeldeseite ohne Sperren |
| 2.1.12 | Passwort kann sichtbar gemacht werden | erfüllt | Keycloak-Anmeldeseite (Augen-Symbol) |
| 2.2.1 | Schutz gegen Durchprobieren, höchstens 100 Fehlversuche je Stunde | erfüllt | Keycloak (Anmeldebereich aus `deploy/betrieb/realm.sh`): Sperre nach 10 Fehlversuchen, Wartezeit 1–15 min; nginx-Limit `anmeldung` 10/s je Adresse |
| 2.2.2 | Schwache Verfahren (SMS, E-Mail) nur ergänzend | erfüllt | keine SMS/E-Mail als Faktor; TOTP bzw. WebAuthn |
| 2.2.3 | Benachrichtigung bei Änderung von Anmeldedaten | teilweise | möglich mit Event-Listener `email` und SMTP im Anmeldebereich; nicht voreingestellt |
| 2.3.1 | Startpasswörter zufällig, befristet, nicht dauerhaft | erfüllt | Konten werden mit „Temporary“-Passwort angelegt; Keycloak verlangt beim ersten Anmelden ein neues (Kapitel 8) |
| 2.3.2 | Eigene Authentisierungsgeräte (FIDO/U2F) möglich | teilweise | Keycloak unterstützt WebAuthn (`webauthn-register` aktiv); Ablauf dafür nicht voreingestellt |
| 2.3.3 | Hinweis vor Ablauf befristeter Authentisierungsmittel | n. z. | keine befristeten Authentisierungsmittel |
| 2.4.1 | Passwörter gesalzen mit Passwort-Hash-Funktion | erfüllt | Keycloak-Standard (Argon2 bzw. PBKDF2) |
| 2.4.2 | Salz mindestens 32 Bit, je Passwort | erfüllt | Keycloak-Standard |
| 2.4.3 | PBKDF2 mit mindestens 100 000 Iterationen | erfüllt | Keycloak-Standard (210 000 bei PBKDF2-SHA512, sonst Argon2) |
| 2.4.4 | bcrypt mit Arbeitsfaktor mindestens 10 | n. z. | kein bcrypt |
| 2.4.5 | Zusätzliche Ableitung mit geheimem Salz (Pepper) | offen | von Keycloak nicht unterstützt |
| 2.5.1 | Start- oder Wiederherstellungsgeheimnis nicht im Klartext versenden | Betrieb | Startpasswort persönlich bzw. über getrennten Weg übergeben (Kapitel 8); E-Mail-Links von Keycloak sind befristet |
| 2.5.2 | Keine Passworthinweise oder Sicherheitsfragen | erfüllt | nicht vorhanden |
| 2.5.3 | Wiederherstellung zeigt kein Passwort | erfüllt | Keycloak setzt nur neu |
| 2.5.4 | Keine gemeinsamen oder Standardkonten | erfüllt | keine Demokonten im Betrieb (`realm.sh`), Startkonto `pacht-admin` wird deaktiviert (Kapitel 8) |
| 2.5.5 | Benachrichtigung bei geändertem Faktor | teilweise | wie 2.2.3 (Event-Listener `email`) |
| 2.5.6 | Sichere Wege für vergessene Passwörter | teilweise | „Passwort vergessen“ nur mit SMTP im Anmeldebereich; sonst setzt die Mandantenadministration zurück |
| 2.5.7 | Bei verlorenem Faktor Identitätsprüfung wie beim Einrichten | Betrieb | Mandantenadministration setzt OTP nach persönlicher Prüfung zurück (Kapitel 8) |
| 2.6.1 | Nachschlage-Geheimnisse nur einmal nutzbar | erfüllt | Keycloak-Wiederherstellungscodes (`CONFIGURE_RECOVERY_AUTHN_CODES`) |
| 2.6.2 | Nachschlage-Geheimnisse mit ausreichend Zufall | erfüllt | Keycloak-Wiederherstellungscodes |
| 2.6.3 | Nachschlage-Geheimnisse offline nicht erratbar | erfüllt | Keycloak speichert sie gehasht |
| 2.7.1 | Kein SMS/Telefon als Standard | n. z. | kein Out-of-Band-Verfahren |
| 2.7.2 | Out-of-Band-Codes laufen nach 10 Minuten ab | n. z. | kein Out-of-Band-Verfahren |
| 2.7.3 | Out-of-Band-Codes einmalig | n. z. | kein Out-of-Band-Verfahren |
| 2.7.4 | Out-of-Band über sicheren eigenen Kanal | n. z. | kein Out-of-Band-Verfahren |
| 2.7.5 | Out-of-Band-Code nur gehasht gespeichert | n. z. | kein Out-of-Band-Verfahren |
| 2.7.6 | Out-of-Band-Code mit mindestens 20 Bit Zufall | n. z. | kein Out-of-Band-Verfahren |
| 2.8.1 | TOTP mit festgelegter Gültigkeit | erfüllt | Keycloak-OTP-Richtlinie: 30 s |
| 2.8.2 | OTP-Schlüssel geschützt gespeichert | teilweise | in der Keycloak-Datenbank (internes Netz, Datenbanksicherung verschlüsselt); kein HSM |
| 2.8.3 | Zugelassene Verfahren für OTP | erfüllt | TOTP nach RFC 6238 (HMAC) |
| 2.8.4 | TOTP innerhalb der Gültigkeit nur einmal | erfüllt | Keycloak verhindert Wiederverwendung |
| 2.8.5 | Wiederverwendetes TOTP protokolliert und gemeldet | teilweise | Fehlversuch im Ereignisprotokoll; keine Benachrichtigung |
| 2.8.6 | Verlorener OTP-Generator sofort widerrufbar | erfüllt | Mandantenadministration entfernt das OTP-Merkmal; Sitzungen lassen sich beenden |
| 2.8.7 | Biometrie nur als zweiter Faktor | n. z. | keine Biometrie |
| 2.9.1 | Kryptografische Schlüssel sicher gespeichert | n. z. | kein kryptografischer Verifizierer (außer WebAuthn im Browser/Gerät) |
| 2.9.2 | Challenge-Nonce mindestens 64 Bit | n. z. | wie 2.9.1 (WebAuthn: Keycloak) |
| 2.9.3 | Zugelassene Verfahren beim kryptografischen Verifizierer | n. z. | wie 2.9.1 |
| 2.10.1 | Dienst-Geheimnisse nicht unveränderlich | teilweise | Datenbank-Passwörter sind statisch, aber tauschbar und je Kommune getrennt |
| 2.10.2 | Keine Standardzugangsdaten für Dienstkonten | erfüllt | `geheimnisse.sh anlegen` erzeugt Zufallswerte; Demo mit eigenen Zufallswerten |
| 2.10.3 | Passwörter gegen Offline-Angriffe geschützt | erfüllt | Secret-Dateien mit 0600/0700, PostgreSQL speichert SCRAM-Hashes |
| 2.10.4 | Geheimnisse nicht im Quellcode | erfüllt | gitleaks in der CI, `geheim/` und `.env` nicht versioniert |

### V3 Sitzungsverwaltung

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 3.1.1 | Keine Sitzungstoken in URL-Parametern | erfüllt | Token nur im Header `Authorization`; auch die Live-Aktualisierung (SSE) per `fetch` mit Header |
| 3.2.1 | Neues Token bei der Anmeldung | erfüllt | Keycloak stellt bei jeder Anmeldung neue Token aus |
| 3.2.2 | Token mit mindestens 64 Bit Zufall | erfüllt | signierte JWT von Keycloak |
| 3.2.3 | Token im Browser nur sicher gespeichert | erfüllt | `oidc-client-ts` mit `sessionStorage` (`client/src/anmeldung.ts`), CSP `script-src 'self'` |
| 3.2.4 | Token mit zugelassenen Verfahren erzeugt | erfüllt | RS256; die API akzeptiert nur RS256 (`anmeldung.py`) |
| 3.3.1 | Abmelden und Ablauf beenden die Sitzung | erfüllt | Abmeldung über Keycloak (end session); Zugriffstoken 5 min |
| 3.3.2 | Erneute Anmeldung nach Zeit bzw. Inaktivität | erfüllt | Keycloak (Anmeldebereich aus `deploy/betrieb/realm.sh`): 30 min ohne Aktivität, höchstens 10 h |
| 3.3.3 | Nach Passwortänderung andere Sitzungen beenden | erfüllt | Keycloak bietet beim Ändern „Von anderen Geräten abmelden“ |
| 3.3.4 | Aktive Sitzungen ansehen und beenden | erfüllt | Keycloak-Kontoverwaltung „Geräteaktivität“ |
| 3.4.1 | Cookie-Token mit `Secure` | n. z. | Anwendung nutzt keine Sitzungscookies; Keycloak setzt seine Cookies mit `Secure` (`sslRequired=all`) |
| 3.4.2 | Cookie-Token mit `HttpOnly` | n. z. | wie 3.4.1 |
| 3.4.3 | Cookie-Token mit `SameSite` | n. z. | wie 3.4.1 |
| 3.4.4 | Cookie-Präfix `__Host-` | n. z. | wie 3.4.1 |
| 3.4.5 | Cookie-Pfad möglichst genau | n. z. | wie 3.4.1 |
| 3.5.1 | OAuth-Token verknüpfter Anwendungen widerrufbar | erfüllt | Keycloak-Kontoverwaltung „Anwendungen“ bzw. Sitzungen beenden |
| 3.5.2 | Sitzungstoken statt statischer API-Schlüssel | erfüllt | OIDC-Token; einziger statischer Schlüssel ist das Token der Betriebskennzahlen (nur Prometheus, internes Netz) |
| 3.5.3 | Zustandslose Token signiert und geprüft | erfüllt | Signatur, Aussteller, Ablauf, `azp`, Token-Typ (`anmeldung.py`; `test_anmeldung.py`) |
| 3.7.1 | Erneute Anmeldung vor sensiblen Aktionen | offen | Begründungspflicht für Bestand ersetzen und Löschen, aber keine erneute Anmeldung (step-up) |

### V4 Zugriffskontrolle

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 4.1.1 | Zugriffskontrolle auf vertrauenswürdiger Ebene | erfüllt | API (`braucht`, Dienste); Worker prüft das Recht erneut |
| 4.1.2 | Attribute der Zugriffskontrolle nicht manipulierbar | erfüllt | Rollen nur aus dem signierten Token, Kommune aus dem Anmeldebereich |
| 4.1.3 | Geringste Rechte | erfüllt | Rollen mit Rechten nach Aufgabe (Kapitel 8), Bankverbindung nur mit eigenem Recht |
| 4.1.5 | Zugriffskontrolle schlägt sicher fehl | erfüllt | Ausnahme → 401/403/500 ohne Daten; Transaktion wird zurückgenommen |
| 4.2.1 | Schutz gegen IDOR | erfüllt | jede Kommune eigene Datenbank und eigener DB-Benutzer; Dateien der Server-Zwischenablage nur mit eigener Kennung (`zwischenablage.py`) |
| 4.2.2 | Schutz gegen CSRF | erfüllt | Bearer-Token im Header statt Cookies; keine CORS-Freigabe |
| 4.3.1 | Verwaltungsoberflächen mit Mehr-Faktor-Anmeldung | erfüllt | Zwei-Faktor-Pflicht in den Anmeldebereichen, Keycloak-`master` mit persönlichem Konto und 2FA, Verwaltung nur aus dem Verwaltungsnetz |
| 4.3.2 | Kein Verzeichnislisting, keine Metadateien | erfüllt | nginx ohne `autoindex`, Image enthält nur das Build-Ergebnis |
| 4.3.3 | Zusätzliche Freigabe bzw. Funktionstrennung bei hohem Wert | teilweise | Funktionstrennung der Rollen, Begründungspflicht, Vorgänge mit Prüfkette; kein Vier-Augen-Prinzip |

### V5 Validierung, Bereinigung und Kodierung

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 5.1.1 | Schutz gegen HTTP-Parameter-Pollution | erfüllt | FastAPI bindet jeden Parameter an genau eine Quelle mit Typ |
| 5.1.2 | Schutz gegen Mass Assignment | erfüllt | Pydantic-Modelle mit festen Feldern; unbekannte Felder werden ignoriert |
| 5.1.3 | Positive Prüfung aller Eingaben | teilweise | Typen, Aufzählungen und Längen in Modellen; Freitexte nur nach Länge |
| 5.1.4 | Strukturierte Daten gegen Schema geprüft | erfüllt | Pydantic; Fachregeln (IBAN, Flurstückskennzeichen, Geometrie) im Kern |
| 5.1.5 | Weiterleitungen nur zu erlaubten Zielen | erfüllt | Weiterleitungen nur über Keycloak (`redirectUris` = eigene Domain) |
| 5.2.1 | HTML aus Editoren bereinigt | erfüllt | Vertragstexte: Allowlist-Bereinigung `vertragstext_format.normalisieren()` (Tags, Attribute, nur eingebettete Bilder) |
| 5.2.2 | Unstrukturierte Daten bereinigt | teilweise | Längengrenzen, Dateinamen bereinigt; keine Zeichenfilter für Freitexte (Kodierung bei der Ausgabe) |
| 5.2.3 | Schutz gegen SMTP-Injektion | erfüllt | `email.message.EmailMessage` (lehnt Zeilenumbrüche in Kopfzeilen ab), Empfänger aus den Stammdaten |
| 5.2.4 | Kein `eval` bzw. dynamischer Code | erfüllt | kein `eval`/`new Function` im Client, kein `eval`/`exec` mit Eingaben im Server; CSP ohne `unsafe-eval` |
| 5.2.5 | Schutz gegen Template-Injektion | erfüllt | keine Template-Engine mit Eingaben; Platzhalter im Vertragstext werden nur ersetzt |
| 5.2.6 | Schutz gegen SSRF | erfüllt | Kartendienste nur öffentlich bzw. `PACHT_KARTEN_ERLAUBTE_SERVER` (`kartendienste.py`); NetworkPolicy `ausgehend` ohne private Netze |
| 5.2.7 | Hochgeladene SVG entschärft | erfüllt | SVG nur mit `Content-Security-Policy: sandbox; default-src 'none'` (`dokumente.py`) |
| 5.2.8 | Skriptfähige Inhalte (Markdown, CSS, XSL) entschärft | erfüllt | keine solchen Eingaben |
| 5.3.1 | Ausgabekodierung passend zum Kontext | erfüllt | React (HTML), parametrisiertes SQL, `Content-Disposition` mit `filename*` (RFC 5987); CSV-Exporte schützen Zellen gegen Formeln (`pachtkern/csv_sicher.py`, Kapitel 8) |
| 5.3.2 | Zeichensatz bleibt erhalten | erfüllt | UTF-8 durchgängig |
| 5.3.3 | Schutz gegen XSS (reflektiert, gespeichert, DOM) | erfüllt | React ohne `dangerouslySetInnerHTML`, CSP `script-src 'self'` |
| 5.3.4 | Parametrisierte Datenbankabfragen | erfüllt | psycopg2 mit Parametern, Bezeichner über `psycopg2.sql`; Regeln der Filtervorlagen vor jeder Anwendung geprüft |
| 5.3.5 | Kontextabhängige Kodierung, wo keine Parameter möglich | erfüllt | `sql.Identifier`/`sql.Literal`; eigene Auswertungen laufen nur lesend mit eigener Rolle |
| 5.3.6 | Schutz gegen JSON-Injektion | erfüllt | JSON nur über Serialisierer, `JSON.parse` im Browser |
| 5.3.7 | Schutz gegen LDAP-Injektion | n. z. | kein LDAP in der Anwendung (Keycloak-Föderation ist Sache des Betriebs) |
| 5.3.8 | Schutz gegen Befehlsinjektion | erfüllt | Texterkennung über `subprocess.run` mit Argumentliste, ohne Shell (`pachtkern/pdf_lesen.py`) |
| 5.3.9 | Schutz gegen LFI/RFI | erfüllt | Dokumentablage nur unter eingebundenen Freigaben, Pfade geprüft (`ablage_pfade.py`) |
| 5.3.10 | Schutz gegen XPath/XML-Injektion | erfüllt | kein XPath mit Eingaben; XML nur gelesen |
| 5.4.1 | Speichersichere Verarbeitung | erfüllt | Python und TypeScript |
| 5.4.2 | Keine Formatstrings aus Eingaben | erfüllt | f-Strings mit festen Vorlagen; Protokoll mit Feldern statt Formatierung |
| 5.4.3 | Schutz gegen Ganzzahl-Überlauf | erfüllt | Python-Ganzzahlen; Grenzen in Modellen und der Datenbank |
| 5.5.1 | Serialisierte Objekte mit Integritätsschutz | erfüllt | Außendienst-Pakete AES-GCM; sonst keine serialisierten Objekte |
| 5.5.2 | XML-Parser ohne externe Entitäten (XXE) | erfüllt | `xml.etree` (Python ≥ 3.7.1 löst keine externen Entitäten auf; Expat ≥ 2.4 begrenzt Entity-Expansion) |
| 5.5.3 | Keine unsichere Deserialisierung | erfüllt | kein `pickle`/`yaml.load`; GeoPackage nur echte Tabellen mit Zeitlimit |
| 5.5.4 | `JSON.parse` statt `eval` | erfüllt | nur `JSON.parse`/`fetch().json()` |

### V6 Kryptografie im Ruhezustand

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 6.1.1 | Personendaten verschlüsselt gespeichert | Betrieb | Verschlüsselung des Datenträgers (Kapitel 8) und der Datenbanksicherungen; keine Spaltenverschlüsselung |
| 6.1.2 | Gesundheitsdaten verschlüsselt gespeichert | n. z. | keine Gesundheitsdaten |
| 6.1.3 | Finanzdaten verschlüsselt gespeichert | Betrieb | Bankverbindungen wie 6.1.1; Zugriff nur mit Recht und protokolliert |
| 6.2.1 | Kryptomodule schlagen sicher fehl | erfüllt | Standardbibliotheken (OpenSSL, WebCrypto) |
| 6.2.2 | Bewährte Verfahren und Bibliotheken | erfüllt | TLS über OpenSSL, AES-GCM über WebCrypto, JWT über PyJWT/cryptography |
| 6.2.3 | IV und Modi sicher konfiguriert | erfüllt | AES-GCM mit zufälligem IV je Teil (`client/src/aussendienst/speicher.ts`) |
| 6.2.4 | Verfahren austauschbar | teilweise | TLS-Konfiguration und Token-Verfahren einstellbar; Außendienst-Pakete mit fester Version |
| 6.2.5 | Keine unsicheren Modi und Hashes | teilweise | keine für Sicherheit; MD5 nur als Prüfsumme für gleiche Dateien im Dokumentenordner (kein Schutzzweck) |
| 6.2.6 | Nonces/IVs nicht wiederverwendet | erfüllt | zufälliger IV je Verschlüsselung |
| 6.3.1 | Zufallswerte aus kryptografischem Generator | erfüllt | `secrets`, `uuid4`, `crypto.getRandomValues` |
| 6.3.2 | GUIDs als Version 4 aus CSPRNG | erfüllt | `uuid.uuid4()` |
| 6.4.1 | Tresor für Geheimnisse | teilweise | Kubernetes: External Secrets Operator; Compose: Secret-Dateien mit Rechten |
| 6.4.2 | Schlüsselmaterial nicht in der Anwendung | teilweise | Datenbank-Passwörter und `mandanten_schluessel` liegen als Datei im Container; kein HSM |

### V7 Fehlerbehandlung und Protokollierung

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 7.1.1 | Keine Zugangsdaten oder Zahlungsdaten im Protokoll | erfüllt | keine Token, Passwörter oder IBAN (`test_protokoll.py`) |
| 7.1.2 | Keine sonstigen schutzbedürftigen Daten im Protokoll | erfüllt | Routen-Vorlagen statt Adressen, Datenbankfehler ohne Werte; nginx ohne Abfrageteil |
| 7.1.3 | Sicherheitsereignisse werden protokolliert | erfüllt | Anmeldefehler (API und Keycloak-Ereignisse), 401/403 im Anfrageprotokoll, Virenfunde im Zugriffsprotokoll |
| 7.1.4 | Einträge erlauben eine Zeitlinie | erfüllt | Zeit (UTC), Anfrage-Kennung, Mandant, Route, Status |
| 7.2.1 | Alle Anmeldeentscheidungen protokolliert | erfüllt | Keycloak-Ereignisse (90 Tage); API: Anfrage mit 401 im Protokoll, Grund als Betriebskennzahl `pacht_anmeldung_fehler_total` |
| 7.2.2 | Zugriffsentscheidungen protokollierbar, Ablehnungen immer | erfüllt | 403 im Anfrageprotokoll; Zugriffe auf Personendaten im Zugriffsprotokoll |
| 7.3.1 | Schutz gegen Log-Injektion | erfüllt | JSON-Kodierung aller Felder (API, nginx `escape=json`) |
| 7.3.3 | Protokolle gegen Zugriff und Änderung geschützt | teilweise | Zugriffsprotokoll nur anfügbar (Migration 0021), Vorgänge mit Prüfkette; beim Einspielen einer GeoPackage-Sicherung darf `pacht_bestand` Vorgänge ersetzen; Container-Protokolle beim Betrieb (Kapitel 7) |
| 7.3.4 | Zeitquellen synchronisiert | Betrieb | NTP (Kapitel 8), Protokolle in UTC |
| 7.4.1 | Allgemeine Fehlermeldung mit Kennung | erfüllt | unerwartete Fehler: allgemeine Meldung mit Anfrage-Kennung (`main.py`) |
| 7.4.2 | Fehlerbehandlung im ganzen Code | erfüllt | eigene Ausnahmen der Fachdienste mit Handlern (Konflikt, Unzulässig, Datenbank) |
| 7.4.3 | Letzte Auffangbehandlung | erfüllt | `@app.exception_handler(Exception)` in `main.py` |

### V8 Datenschutz

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 8.1.1 | Keine schutzbedürftigen Daten in Server-Caches | erfüllt | nginx ohne Proxy-Cache; Dokumente und Exporte mit `Cache-Control: private, no-store` |
| 8.1.2 | Temporäre Kopien geschützt bzw. gelöscht | erfüllt | Server-Zwischenablage nur für die eigene Kennung, nach 7 Tagen gelöscht; Arbeitsdateien in `TemporaryDirectory` |
| 8.1.3 | Wenige Parameter je Anfrage | erfüllt | REST-Schnittstelle ohne versteckte Felder |
| 8.1.4 | Erkennen ungewöhnlich vieler Anfragen | erfüllt | Betriebskennzahlen und Beispiel-Alarme, nginx-Limits |
| 8.2.1 | Anti-Caching-Header für schutzbedürftige Daten | teilweise | Dokumente, Exporte, Bankverbindung mit `no-store`; übrige JSON-Antworten ohne `Cache-Control` |
| 8.2.2 | Keine schutzbedürftigen Daten im Browserspeicher | teilweise | Token im `sessionStorage`; Außendienst-Pakete verschlüsselt in IndexedDB; `localStorage` nur Einstellungen |
| 8.2.3 | Browserdaten nach Sitzungsende gelöscht | teilweise | `sessionStorage` endet mit dem Browser-Tab; Außendienst-Pakete bleiben verschlüsselt bis zum Abgleich (gewollt, offline) |
| 8.3.1 | Schutzbedürftige Daten nicht in der Abfrage-URL | teilweise | Suchbegriffe stehen in `?q=…`; sie landen in keinem Protokoll und nicht im `Referer` (`strict-origin-when-cross-origin`) |
| 8.3.2 | Daten auf Anfrage exportieren oder löschen | erfüllt | Betroffene sind Pächter: Auskunft nach Art. 15 DSGVO (Pächter-Paket), Löschen/Deaktivieren von Pächtern |
| 8.3.3 | Information und Einwilligung | n. z. | Verarbeitung zur Erfüllung öffentlicher Aufgaben (Art. 6 Abs. 1 e DSGVO); Informationspflicht bei der Kommune |
| 8.3.4 | Schutzbedürftige Daten erkannt, Regeln vorhanden | teilweise | wie 1.8.1 |
| 8.3.5 | Zugriffe auf schutzbedürftige Daten protokolliert | erfüllt | Zugriffsprotokoll, Lesezugriffe je Kommune zuschaltbar |
| 8.3.6 | Schutzbedürftige Daten im Speicher überschrieben | offen | in Python/JavaScript nicht steuerbar; Risiko durch Container-Isolation begrenzt |
| 8.3.7 | Verschlüsselung mit Vertraulichkeit und Integrität | erfüllt | TLS, AES-GCM |
| 8.3.8 | Aufbewahrungsfristen, automatisches Löschen | teilweise | Server-Zwischenablage 7 Tage, Zugriffsprotokoll 365 Tage, Datenbanksicherungen 14 Tage; Löschfristen für Pächter ohne Vertrag nicht automatisch |

### V9 Kommunikation

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 9.1.1 | TLS für alle Verbindungen der Clients | erfüllt | HTTP leitet auf HTTPS weiter, HSTS (`nginx-tls.conf`) |
| 9.1.2 | Nur starke Cipher-Suites | erfüllt | nur ECDHE mit AES-GCM/ChaCha20 (`nginx-tls.conf`); Prüfung mit `testssl.sh` nach der Einrichtung empfohlen |
| 9.1.3 | Nur TLS 1.2 und 1.3 | erfüllt | `ssl_protocols TLSv1.2 TLSv1.3` |
| 9.2.1 | Vertrauenswürdige Zertifikate, interne CA nur gezielt | erfüllt | Datenbank gegen eigene CA (`db_ca.pem`), keine Abschaltung der Prüfung |
| 9.2.2 | TLS für alle ein- und ausgehenden Verbindungen | teilweise | Browser und Datenbank mit TLS; interne Verbindungen nginx→API, API→Keycloak, Prometheus→API im internen Netz ohne TLS; SMTP je nach Einstellung auch ohne |
| 9.2.3 | Verbindungen zu externen Systemen authentisiert | erfüllt | Kartendienste und SMTP über HTTPS bzw. TLS mit Zertifikatsprüfung (`ssl.create_default_context`) |
| 9.2.4 | Widerrufsprüfung (OCSP-Stapling) | teilweise | nicht eingestellt; Let's Encrypt bietet seit 2025 kein OCSP mehr (kurze Laufzeiten); bei eigener PKI im Betrieb ergänzen |

### V10 Schadcode

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 10.2.1 | Keine unerlaubte Datenübertragung („phone home“) | erfüllt | keine Telemetrie; ausgehend nur konfigurierte Karten- und Mail-Server |
| 10.2.2 | Keine unnötigen Berechtigungen (Kamera, Ort …) | erfüllt | `Permissions-Policy`: Ort und Kamera nur für den Außendienst, Mikrofon/Zahlung/USB aus |
| 10.3.1 | Automatische Updates signiert | n. z. | keine automatische Aktualisierung; Update-Verfahren in Kapitel 7 |
| 10.3.2 | Integritätsschutz, kein Code aus fremden Quellen | erfüllt | alle Skripte vom eigenen Server (CSP `script-src 'self'`), Lock-Dateien mit Prüfsummen |
| 10.3.3 | Schutz gegen Subdomain-Übernahme | Betrieb | DNS-Einträge der Kommune regelmäßig prüfen |

### V11 Geschäftslogik

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 11.1.1 | Abläufe nur in richtiger Reihenfolge | erfüllt | mehrstufige Abläufe mit Prüfung des Zwischenstands (z. B. GeoPackage-Sicherung prüfen → einspielen, Dokumentenordner prüfen → ausführen mit Plan der prüfenden Person) |
| 11.1.2 | Abläufe in realistischer Zeit | teilweise | Anfragelimits; keine Mindestzeiten |
| 11.1.3 | Grenzen für Fachaktionen je Benutzer | teilweise | Grenzen je Hintergrundaufgabe (z. B. 500 Lagepläne, Uploadgrößen); keine Kontingente je Benutzer |
| 11.1.4 | Schutz gegen Massenabfluss, Uploads, Dienstverweigerung | teilweise | nginx-Limits je Adresse, Seitengrößen, Upload-Grenzen; Zeitlimit je Hintergrundaufgabe noch offen |
| 11.1.5 | Grenzen gegen erkannte Geschäftsrisiken | erfüllt | Begründungspflicht, Prüfkette der Vorgänge, GeoPackage-Sicherung vor dem Ersetzen |
| 11.1.6 | Keine TOCTOU- bzw. Race-Probleme | erfüllt | Transaktion je Anfrage, Versionsprüfung beim Speichern (Konflikt 409), `SKIP LOCKED` |
| 11.1.7 | Überwachung ungewöhnlicher Fachaktivität | teilweise | Zugriffsprotokoll und Betriebskennzahlen; keine automatische Erkennung |
| 11.1.8 | Einstellbare Alarme | erfüllt | Prometheus-Alarme (Beispiele in Kapitel 7) |

### V12 Dateien und Ressourcen

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 12.1.1 | Keine zu großen Dateien | erfüllt | Grenzen je Upload (`rumpf.py`, `PACHT_*_MAX_MB`), nginx `client_max_body_size` |
| 12.1.2 | Archive vor dem Entpacken geprüft | erfüllt | ZIP: Gesamtgröße, Anzahl, Verhältnis (`dokumentenordner.py`) |
| 12.1.3 | Kontingent je Benutzer | teilweise | Grenzen je Datei und Stapel, Server-Zwischenablage 7 Tage; kein Kontingent je Benutzer |
| 12.2.1 | Dateityp nach Inhalt geprüft | erfüllt | Prüfung der Signatur (PDF, GeoPackage, NAS, Excel) und `dateipruefung.py` |
| 12.3.1 | Dateinamen nicht direkt im Dateisystem | erfüllt | Dateien in der Datenbank bzw. unter bereinigtem Namen |
| 12.3.2 | Dateinamen gegen LFI geprüft | erfüllt | wie 12.3.1, `ablage_pfade.py` |
| 12.3.3 | Dateinamen gegen RFI/SSRF geprüft | erfüllt | Dateinamen werden nie als Adresse genutzt |
| 12.3.4 | Schutz gegen Reflective File Download | erfüllt | feste Dateinamen der Exporte, `Content-Disposition` gesetzt, `nosniff` |
| 12.3.5 | Dateimetadaten nicht an Systembefehle | erfüllt | Texterkennung mit Argumentliste auf temporärer Kopie |
| 12.3.6 | Keine Funktionen aus fremden Quellen | erfüllt | keine CDN, Abhängigkeiten aus Lock-Dateien |
| 12.4.1 | Hochgeladene Dateien außerhalb des Web-Roots | erfüllt | in der Datenbank bzw. der Dokumentablage, nie unter dem nginx-Root |
| 12.4.2 | Virenprüfung hochgeladener Dateien | teilweise | ClamAV optional einbindbar (`dateipruefung.py`); im Betrieb einschalten |
| 12.5.1 | Webserver liefert nur erwartete Dateitypen | erfüllt | nginx liefert nur das Build-Ergebnis; API liefert Dateien nur über Routen |
| 12.5.2 | Hochgeladene Dateien nie als HTML/JS ausgeführt | erfüllt | `attachment` bzw. CSP `sandbox`, `nosniff` |
| 12.6.1 | Erlaubte Ziele für Server-Anfragen | erfüllt | wie 5.2.6; NetworkPolicy `ausgehend` (Helm) |

### V13 API und Webdienste

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 13.1.1 | Gleiche Parser in allen Komponenten | erfüllt | nginx leitet unverändert weiter, Pfade nur in FastAPI ausgewertet |
| 13.1.3 | Keine Geheimnisse in API-Adressen | erfüllt | Token nur im Header |
| 13.1.4 | Berechtigung an Route und Ressource | erfüllt | Route: `braucht(recht)`; Ressource: Kommune über die Datenbank, Server-Zwischenablage über Kennung |
| 13.1.5 | Unerwarteter Content-Type abgelehnt (406/415) | teilweise | abgelehnt, aber mit 422 statt 415 (FastAPI) |
| 13.2.1 | Nur passende HTTP-Methoden | erfüllt | FastAPI antwortet auf nicht definierte Methoden mit 405 |
| 13.2.2 | JSON-Schema-Prüfung | erfüllt | Pydantic-Modelle |
| 13.2.3 | CSRF-Schutz bei Cookies | n. z. | keine Cookies (Bearer-Token) |
| 13.2.5 | Content-Type wird geprüft | teilweise | JSON-Rümpfe nur mit JSON-Typ; Uploads nach Inhalt statt Typ geprüft |
| 13.2.6 | Kopfzeilen und Nutzdaten unverändert (TLS) | erfüllt | TLS |
| 13.3.1 | XSD-Prüfung (SOAP) | n. z. | kein SOAP |
| 13.3.2 | WS-Security-Signatur | n. z. | kein SOAP |
| 13.4.1 | Grenzen für GraphQL-Abfragen | n. z. | kein GraphQL |
| 13.4.2 | Berechtigung in der Geschäftslogik statt GraphQL | n. z. | kein GraphQL |

### V14 Konfiguration

| Nr. | Anforderung (Kurzfassung) | Status | Nachweis / Bemerkung |
|---|---|---|---|
| 14.1.1 | Sicherer, wiederholbarer Build und Deploy | erfüllt | CI-Builds, Compose/Helm, Images per Digest |
| 14.1.2 | Compiler-Schutzoptionen | n. z. | kein eigener nativer Code |
| 14.1.3 | Serverkonfiguration gehärtet | erfüllt | nginx, PostgreSQL (`pg_hba.conf`), Keycloak im Produktionsmodus |
| 14.1.4 | Wiederherstellbar per Skript bzw. aus Datenbanksicherung | erfüllt | Compose/Helm, `sichern.sh`, `wiederherstellung-ueben.sh` |
| 14.2.1 | Komponenten aktuell (Prüfung im Build) | erfüllt | Dependabot, pip-audit, npm audit, Trivy |
| 14.2.2 | Unnötige Funktionen, Beispiele, Doku entfernt | erfüllt | Ziel `betrieb` ohne Testpakete; Schnittstellenbeschreibung nur in Entwicklung/Test; keine Demokonten |
| 14.2.3 | SRI für extern geladene Assets | n. z. | keine externen Assets |
| 14.2.4 | Komponenten aus vertrauenswürdigen Quellen | erfüllt | PyPI/npm mit Lock-Dateien und Prüfsummen, offizielle Images per Digest |
| 14.2.5 | Stückliste (SBOM) | erfüllt | CycloneDX in der CI (Artefakt `sbom`) |
| 14.2.6 | Fremdbibliotheken gekapselt | teilweise | PDF-Erzeugung ohne Datei-/Netzzugriff, Texterkennung als eigener Prozess; sonst im Prozess |
| 14.3.2 | Debug-Modi im Betrieb aus | erfüllt | `PACHT_UMGEBUNG=betrieb`, keine Schnittstellenbeschreibung, Fehler ohne Stacktrace |
| 14.3.3 | Keine Versionsangaben in Antworten | erfüllt | `server_tokens off`; nginx ersetzt den Server-Kopf der API |
| 14.4.1 | Content-Type mit Zeichensatz | erfüllt | FastAPI (`application/json`), nginx `charset` der statischen Dateien |
| 14.4.2 | API-Antworten mit `Content-Disposition: attachment` | offen | nur bei Dateien gesetzt; für JSON-Antworten nicht |
| 14.4.3 | Content-Security-Policy | erfüllt | `client/nginx-sicherheit.conf` |
| 14.4.4 | `X-Content-Type-Options: nosniff` | erfüllt | `client/nginx-sicherheit.conf` |
| 14.4.5 | HSTS für alle Antworten und Subdomains | teilweise | `max-age=31536000` ohne `includeSubDomains` (Subdomains der Kommune gehören nicht zur Anwendung) |
| 14.4.6 | Referrer-Policy | erfüllt | `strict-origin-when-cross-origin` |
| 14.4.7 | Kein Einbetten durch fremde Seiten | erfüllt | `frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN` |
| 14.5.1 | Nur genutzte HTTP-Methoden | teilweise | API 405 für fremde Methoden; kein eigener Alarm darauf |
| 14.5.2 | `Origin` nicht für Zugriffskontrolle | erfüllt | nicht genutzt |
| 14.5.3 | CORS mit strenger Liste | erfüllt | keine CORS-Freigabe (nur gleiche Herkunft) |
| 14.5.4 | Kopfzeilen vom Proxy authentisiert | erfüllt | `X-Forwarded-For` nur von vertrauten Proxies (`real_ip`), Token immer selbst geprüft |
<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 9.4 Abnahmen

Die Web-Anwendung entstand in fünf Ausbaustufen. Jede Stufe wurde technisch und fachlich abgenommen:

- **Technisch** heißt: automatische Tests, Lasttests und Paralleltests gegen das Plugin, zusammengefasst in einem Abnahmebericht. Die technischen Prüfungen liefen mit dem Demobestand und mit synthetischen Daten. Wo eine Prüfung die Kopie der Pilotdaten nutzt, ist das genannt. Solche Prüfungen lesen nur und geben nur Messwerte aus.
- **Fachlich** heißt: Der Auftraggeber prüft die Funktionen mit einer Kopie der Pilotdaten als eigenem Mandanten, parallel zum Plugin. `make web-pilot` legt die Kopie an bzw. frischt sie auf. Die Quelle wird dabei nur gelesen. Änderungen aus der Abnahme gehen beim nächsten Auffrischen verloren. Die echte Datenbank bleibt unberührt.

Vor der ersten Stufe klärten vier technische Vorprüfungen offene Annahmen.

Jede Abnahme beschreibt den Stand an ihrem Datum. Damals arbeiteten Plugin und Web-Anwendung gemeinsam auf derselben Datenbank. Heute haben sie getrennte Datenbanken (Kapitel 1, Abschnitt 1.4).

Die Lasttests der Abnahmen nutzen denselben synthetischen Bestand. Er ist bei den Flurstücken so groß wie der Bestand der Pilotkommune und bei den Fachdaten etwa viermal so groß: 8.500 Flurstücke, 1.000 Verträge, 1.333 Pachtflächen, 400 Pächter, 2.800 Vorgangseinträge. Die Lasttests laufen mit `make web-lasttest`.

### Technische Vorprüfungen (23.11.2026)

**Gegenstand.** Vor dem Bau der Web-Anwendung waren vier Annahmen des Konzepts zu prüfen. Die Messungen liegen als Tests bzw. Skript im Repository und lassen sich wiederholen: `server/tests/test_pruefauftraege.py`, `server/tests/test_ablage_pfade.py`, `make web-lasttest`.

**Ergebnis.** Alle vier Prüfaufträge sind geklärt. Zwei Annahmen tragen unverändert (`xmin`, Kacheln in EPSG:25832). Zwei wurden mit kleinen Bausteinen gelöst (Geschäftsvorfall, Pfade). Der Lasttest fand einen Fehler im Verbindungspool. Er ist behoben.

| Prüfauftrag | Ergebnis | Folge |
| --- | --- | --- |
| `xmin` als Versionskennung | geeignet | optimistische Sperre beim Bearbeiten der Sachdaten ohne Schemaänderung |
| Geschäftsvorfall über mehrere Schritte | gelöst (Migration 0004) | Assistenten bündeln ihre Schritte, Prüfsummen bleiben gültig |
| Dateisystem-Ablage, gleiche Pfade | gelöst (Pfadzuordnung) | Der Server liest und schreibt Dateien, die das Plugin findet. Die Pilotkommune nutzt Datenbank-Ablage. |
| Lasttest, Mindestanforderungen | gemessen, Fehler behoben | mehrere API-Prozesse und seitenweise Listen ab der Auskunft |

**Prüfauftrag 1: `xmin` als Versionskennung.** PostgreSQL vergibt jeder Zeilenversion eine Transaktionsnummer (`xmin`). Gemessen wurde in einer frischen Datenbank mit Demobestand.

| Frage | Ergebnis |
| --- | --- |
| Ändert Lesen den Wert? | nein |
| Ändert jede Änderung den Wert? | ja, auch eine Änderung ohne neuen Inhalt (`SET status = status`) |
| Erkennt bedingtes Speichern (`… WHERE id = $1 AND xmin = $2::xid`) eine Änderung dazwischen? | ja, 0 Zeilen; mit aktuellem Stand 1 Zeile |
| Ändern Trigger-Folgeänderungen andere Zeilen? | Geometrie einer Pachtfläche geändert: neue Version der Fläche; Vertrag und Pächter unverändert |
| Bleibt der Wert nach `VACUUM (FREEZE)`? | ja |

Daraus folgten vier Festlegungen:

1. Die API liefert `xmin` je Datensatz als ETag und speichert nur mit passendem `If-Match`.
2. Sie schreibt nur geänderte Felder. Sonst erzeugt eine leere Änderung einen neuen Stand und damit Schein-Konflikte für andere.
3. Die Kennung gilt je Zeile. Vertrag, Pächter und Pachtfläche werden getrennt geschützt.
4. `xmin` hat 32 Bit und beginnt nach rund vier Milliarden Transaktionen von vorn. Dass ein gelesener Stand genau dann wieder denselben Wert trägt, ist praktisch ausgeschlossen. Sollte es je nötig werden, kommt eine eigene Versionsspalte als Erweiterung hinzu.

**Prüfauftrag 2: Geschäftsvorfall über mehrere Schritte.** Bisher bündelte `pacht.vorgang_aktion.geschaeftsvorfall` die Einträge einer Transaktion (`txid_current()`). Die Prüfsumme rechnet mit dem gespeicherten Wert. Die Lösung ist die Migration `0004_geschaeftsvorfall.sql`:

1. Ein zusätzlicher `BEFORE INSERT`-Trigger übernimmt den Wert aus der Sitzungsvariable `pacht.geschaeftsvorfall`. Er akzeptiert nur negative Werte aus der Sequenz `pacht.geschaeftsvorfall_web_seq`. Dadurch fällt keine Kennung je mit einer Transaktionsnummer zusammen. Positive Werte werden ignoriert.
2. In der API liefert `db.neuer_geschaeftsvorfall()` die Kennung. `transaktion(…, geschaeftsvorfall=…)` setzt sie für jede weitere Anfrage des Assistenten.
3. Das Plugin setzt die Variable nie und verhält sich wie bisher.

Gemessen: Zwei getrennte Anfragen mit derselben Kennung ergeben Einträge mit gleichem Geschäftsvorfall. Eine Anfrage ohne Kennung bekommt wie bisher die Transaktionsnummer. Nach dem Versiegeln meldet `fn_vorgang_pruefen()` keinen Befund.

**Prüfauftrag 3: Dateisystem-Ablage mit gleichen Pfaden für Server und Arbeitsplätze.** Bei Ablage `DATEISYSTEM` speichert das Plugin den vollständigen Pfad aus Sicht des Arbeitsplatzes, z. B. `Z:\Pacht\PV-1\scan.pdf` oder `\\server\freigabe\Pacht\PV-1\scan.pdf`. Ein Linux-Server findet die Datei darunter nicht. Die Lösung steht in `server/pachtserver/ablage_pfade.py`:

1. Der Server bindet die Freigabe ein, z. B. per SMB unter `/mnt/pacht`.
2. `PACHT_ABLAGE_ZUORDNUNG` ordnet die Pfade zu, z. B. `Z:\Pacht=/mnt/pacht;\\srv\daten\Pacht=/mnt/pacht`.
3. Beim Lesen wird der gespeicherte Pfad auf den Server übersetzt. Beim Schreiben wird der Pfad so gespeichert, wie ihn das Plugin erwartet (erster Eintrag).
4. Groß- und Kleinschreibung spielen bei Windows-Pfaden keine Rolle. Die längste passende Zuordnung gilt.
5. Ohne Zuordnung bricht der Zugriff mit einer verständlichen Meldung ab.

Die Pilotkommune nutzt Ablage `DB` mit 9 Dokumenten. Dort ist nichts einzurichten. Die Zuordnung wird erst gebraucht, wenn eine Kommune mit Dateiablage hinzukommt.

**Prüfauftrag 4: Lasttest und Mindestanforderungen.** Die Datenbank der Pilotkommune hat 8.541 Flurstücke, 273 Verträge, 297 Pachtflächen und 107 Pächter. Sie ist 86 MB groß. Gemessen wurde mit einem synthetischen Bestand in derselben Größe bei den Flurstücken und etwa der vierfachen Menge an Fachdaten: 8.500 Flurstücke, 1.000 Verträge, 1.333 Pachtflächen, 400 Pächter. Die Trigger rechnen dabei wie im Betrieb.

| Messung an der Datenbank (Median aus 5 Läufen) | Ergebnis |
| --- | --- |
| Migrationen auf leerer Datenbank | 1,3 s |
| Bestand anlegen, mit Triggern | 11,3 s |
| Vertragsliste (Fachdienst `list_vertraege`, 1.000 Verträge) | 52 ms |
| Vektorkachel ganze Gemarkung, 8.500 Flurstücke (`ST_AsMVT`, EPSG:25832) | 52 ms, 590 KB |
| Vektorkachel Ausschnitt 1 × 1 km, 324 Flurstücke | 2,2 ms, 23 KB |

| Szenario an der API (ein Prozess, Vertragsliste mit allen 1.000 Verträgen) | Vertragsliste Median / 95 % | `/bereit` Median / 95 % | Durchsatz |
| --- | --- | --- | --- |
| eine Anfrage, ohne Last | 134 ms | 19 ms | – |
| 20 Benutzer, 2 s Denkpause | 810 / 917 ms | 80 / 349 ms | 9 Anfragen/s |
| 20 Benutzer ohne Pause (Überlast) | 1.404 / 2.072 ms | 875 / 1.422 ms | 24 Anfragen/s |

Befunde:

1. **Fehler gefunden und behoben:** Der Verbindungspool brach bei mehr gleichzeitigen Anfragen als Verbindungen mit „pool exhausted“ ab. Er wartet jetzt (`WartenderPool`). Nach 10 s antwortet die API mit 503 „ausgelastet“ und `Retry-After`. Unter Last gibt es keine Fehler mehr.
2. Die Datenbank ist nicht der Engpass: 52 ms für die Liste, Kacheln in 2 bis 52 ms. Das Kachelgitter in EPSG:25832 über einen eigenen Endpunkt trägt.
3. Der Engpass ist ein einzelner Python-Prozess, der 1.000 Verträge je Anfrage in JSON umwandelt. Von den 134 ms ohne Last entfallen 52 ms auf die Datenbank und rund 10 ms auf die Anmeldeprüfung (`/ich`), der Rest auf die Umwandlung. Unter Last stauen sich die Anfragen.

Vorgaben für die Auskunft (Ziel: jede Seite unter 1 s):

1. Die API läuft mit mehreren Prozessen (Anhaltswert: so viele wie CPU-Kerne). Der Durchsatz steigt dann etwa im selben Verhältnis.
2. Listen werden seitenweise abgerufen (z. B. 100 Zeilen), mit Suche und Filter auf dem Server.
3. Die Karte nutzt Vektorkacheln: ganze Gemarkung in 52 ms, Arbeitsmaßstab in 2 ms.
4. Der Lasttest wird um Kacheln und Detailansichten erweitert.

| Speicherbedarf der Dienste (Demo-Umgebung, nach der Messung) | Speicher |
| --- | --- |
| Keycloak | 615 MB |
| API, unter Last (je Prozess) | 190–210 MB |
| PostgreSQL/PostGIS (Demobestand) | 71 MB, im Betrieb mehr durch Zwischenspeicher |
| Worker, ruhend | 11 MB; mit Texterkennung deutlich mehr (Tesseract) |
| Webserver (nginx) | 5 MB |

Daraus ergeben sich Mindestanforderungen für einen Server im Rathaus:

| | Minimum | Empfohlen |
| --- | --- | --- |
| CPU | 2 Kerne | 4 Kerne (API mit 4 Prozessen, Worker für Texterkennung) |
| Arbeitsspeicher | 4 GB | 8 GB; 16 GB bei mehreren Kommunen auf einem Server |
| Speicher | 20 GB | 100 GB (Datenbank 86 MB, Dokumente wachsen mit Scans, Datenbanksicherungen) |

Bei mehreren Kommunen wachsen vor allem Datenbank und Dokumente. API, Worker und Keycloak werden gemeinsam genutzt.

### Abnahme „Auskunft“ (23.11.2026)

**Gegenstand.** Die Web-Anwendung wird zur vollständigen Auskunft: alles ansehen, nichts bearbeiten.

**Ergebnis.** Abgenommen am 23.11.2026, technisch und fachlich durch den Auftraggeber mit einer Kopie der Pilotdaten.

| Kriterium | Ergebnis | Nachweis |
| --- | --- | --- |
| Jede Seite unter 1 s bei 8.500 Flurstücken | **bestanden**: 95 % jeder Seite unter 410 ms, 20 Benutzer, keine Fehler | `make web-lasttest ARGS=--abnahme` |
| Änderungen aus dem Plugin erscheinen live | **bestanden**: im Median 20 ms vom Speichern bis zur Meldung im Browser | Lasttest (Schreibweg des Plugins), `test_live.py` |
| Barrierefreiheit geprüft | **bestanden**: axe-core ohne Befund auf 19 Seiten, Tastaturbedienung vollständig; Test mit Bildschirmleser offen | Abschnitt 9.5 |

**Umfang.**

| Teil | Inhalt |
| --- | --- |
| Listen | seitenweise, Sortierung wie im Plugin, mehrere API-Prozesse |
| Verträge | Liste mit Filtern und Spaltenwahl, Detail mit 5 Reitern, eigene Adresse je Seite |
| Karte | Vektorkacheln im Gitter von basemap.de, Filtervorlagen, mit der Liste gekoppelt |
| Pächter und Flurstücke | Listen und Detail, Flurstückssuche des Plugins, Bankverbindung nach Recht |
| Globale Suche | ein Feld für alles, Strg+K |
| Dokumente, Aufgaben, Vorgänge, Statistik | Vorschau und Download, Arbeitskorb, Vorgänge und Vorgangsjournal, Kennzahlen und 32 Auswertungen |
| Live-Aktualisierung | NOTIFY aus den Vorgängen, Server-Sent Events |
| Hilfe, Barrierefreiheit, Abnahme | Handbuch mit Suche, Kontexthilfe (F1), axe-core in der CI, Abnahmebericht |

**Messwerte.** Lasttest mit dem synthetischen Bestand. Die API lief mit 4 Prozessen. 20 Benutzer gingen mit 2 s Denkpause 60 s lang reihum durch alle Seiten. Das ergab 580 Anfragen und **0 Fehler**.

| Seite | Median | 95 % | max |
| --- | ---: | ---: | ---: |
| Vertragsliste (Seite 50) | 212 ms | 314 ms | 671 ms |
| Vertragsliste gesucht | 58 ms | 140 ms | 428 ms |
| Vertrag: Übersicht | 50 ms | 122 ms | 358 ms |
| Vertrag: Pachtflächen | 58 ms | 107 ms | 401 ms |
| Vertrag: Dokumente | 66 ms | 167 ms | 452 ms |
| Vertrag: Aufgaben | 69 ms | 230 ms | 442 ms |
| Vertrag: Vorgang | 45 ms | 129 ms | 390 ms |
| Pächterliste | 87 ms | 218 ms | 338 ms |
| Pächter: Detail mit Kennzahlen | 255 ms | 408 ms | 640 ms |
| Flurstückssuche | 37 ms | 74 ms | 386 ms |
| Flurstück: Detail mit Gliederung | 72 ms | 223 ms | 482 ms |
| Globale Suche | 150 ms | 274 ms | 508 ms |
| Aufgaben (Arbeitskorb) | 30 ms | 129 ms | 319 ms |
| Kennzahlen | 103 ms | 206 ms | 482 ms |
| Auswertung Fläche nach Nutzungsart | 26 ms | 121 ms | 227 ms |
| Auswertung Pächter nach Fläche | 100 ms | 161 ms | 440 ms |
| Vorgangsjournal | 31 ms | 79 ms | 239 ms |
| Karte: Ausdehnung des Vertrags | 75 ms | 127 ms | 428 ms |
| Kachel Flurstücke, ganze Gemarkung | 83 ms | 199 ms | 383 ms |
| Kachel Flurstücke, Arbeitsmaßstab | 48 ms | 108 ms | 300 ms |
| Kachel Pachtflächen, Arbeitsmaßstab | 37 ms | 88 ms | 129 ms |

| Weitere Messung | Ergebnis |
| --- | --- |
| Live-Meldung: Änderung eines Vertrags über den Schreibweg des Plugins (`DatabaseManager` mit Quelle „QGIS-Plugin“, `PachtRepository.save_vertrag`), gemessen bis zum Eintreffen im Ereignisstrom, 5 Runden | Median 20 ms, höchstens 39 ms |
| Im Browser (Demo-Umgebung, ohne Last; vom Aufruf der Adresse, bis der Inhalt sichtbar ist): Vertragsliste mit Karte | 430 ms beim ersten Aufruf, 150 ms danach |
| Im Browser: alle anderen Seiten | 90–180 ms |

Die langsamste Seite ist das Pächter-Detail mit Kennzahlen über alle Flächen, 255 ms im Median. Es bleibt deutlich unter dem Ziel. Die Pilotkommune hat weniger Fachdaten als der Testbestand.

**Funde und Behebung.** Der Abnahmebericht nennt keine Funde.

**Nicht abgedeckt.**

- Die echten Daten der Pilotkommune: Mengen, Sonderfälle, Altbestand. Die technische Prüfung lief nur mit Demo- und synthetischen Daten.
- Netz und Hardware der Kommune. Gemessen wurde auf einem Entwicklungsrechner, Server und Datenbank im selben Netz.
- Test mit Bildschirmleser und Erklärung zur Barrierefreiheit (Abschnitt 9.5).

**Fachliche Abnahme.** Am 23.11.2026 durch den Auftraggeber, mit der Kopie der Pilotdaten und dem Plugin auf derselben Kopie. Geprüft wurde in diesen Schritten:

1. Je Bereich stichprobenhaft mit dem Plugin vergleichen: 10 Verträge (alle Reiter), 10 Pächter, 10 Flurstücke, Kennzahlen und 5 Auswertungen.
2. Im Plugin einen Vertrag ändern und prüfen, dass Liste, Detail und Karte im Web sofort folgen.
3. Mit der Rolle *Auskunft* prüfen, dass keine Bankverbindung erscheint.
4. Den Arbeitskorb mit den eigenen Aufgaben prüfen (Anmeldename in den Stammdaten *Ersteller* eingetragen).

Ergebnis: abgenommen.

### Abnahme „Sachdaten“ (27.11.2026)

**Gegenstand.** Die Sachdaten lassen sich im Web bearbeiten: Pächter, Verträge, Aufgaben, Dokumente, Vertragstexte und Stammdaten. Die Geometrie blieb bis zur Abnahme „Geometrie und Druck“ im Plugin. Das Plugin lief parallel auf derselben Datenbank weiter.

**Ergebnis.** Abgenommen am 27.11.2026, technisch und fachlich durch den Auftraggeber mit einer Kopie der Pilotdaten.

| Kriterium | Ergebnis | Nachweis |
| --- | --- | --- |
| Paralleltests Plugin ↔ API auf derselben Datenbank | **bestanden**: Plugin und Web lesen gegenseitig ihre Änderungen; Konflikte in beide Richtungen erkannt; Vorgänge beider Quellen in einer gültigen Prüfkette | `server/tests/test_parallelbetrieb.py`, `test_schreiben.py`, `test_vertrag_pflege.py` |
| Fachregeln aus `tests/test_db_workflows.py` gegen die API | **bestanden**: 19 Fälle des Plugins mit API-Tests abgedeckt (Tabelle unten) | `make web-test` (178 Tests) |
| Konfliktschutz gegenüber dem Plugin | **bestanden**: Änderung im Plugin während der Bearbeitung im Web führt zur Konfliktansicht (409), nicht zum Überschreiben | `test_schreiben.py`, `test_parallelbetrieb.py`, Browser: `client/e2e/test_schreiben.py` |
| Dokumente aus dem Web im Plugin lesbar und umgekehrt | **bestanden**: Inhalt, Versionen und Angaben über den Fachdienst des Plugins gelesen | `test_parallelbetrieb.py`, `test_dokumente_pflege.py` |
| Begründungspflicht und Prüfspur | **bestanden**: Begründung nach Aktionskatalog, Quelle „Web …“ und Person aus der Anmeldung in jedem Vorgang; Prüfkette nach jedem Lauf ohne Befund | `test_schreiben.py`, Lasttest |
| Schreiben unter Last | **bestanden**: Lesen und Schreiben gemischt, 95 % jeder Anfrage unter 360 ms, keine Fehler | `make web-lasttest ARGS=--abnahme2` |
| Auskunft nicht verschlechtert | **bestanden**: alle Seiten 95 % unter 450 ms, Live-Meldung im Median 16 ms | `make web-lasttest ARGS=--abnahme` |
| Barrierefreiheit der Formulare | **bestanden**: axe-core ohne Befund auf 39 Formularen und Seiten, Bearbeiten nur mit der Tastatur; Test mit Bildschirmleser offen | Abschnitt 9.5 |
| Handbuch und Kontexthilfe | **bestanden**: Abschnitte zu Bearbeiten, Vertragstext, Dokumenten, Aufgaben, Vorgängen und Verwaltung; F1 zeigt je Bereich und Unterseite (Formular, Vertragstext, Dokumente, Vorgang) den passenden Abschnitt | `client/src/hilfe/Hilfe.tsx`, `client/e2e/test_schreiben.py` |

**Umfang.**

| Teil | Inhalt |
| --- | --- |
| Schreiben | Konfliktschutz über `xmin`, Begründungspflicht auf dem Server, Bearbeiten im Seitenbereich, Entwurf, „wird gerade bearbeitet“ |
| Pächter | anlegen mit Doublettenhinweis, bearbeiten mit IBAN-Prüfung, deaktivieren, reaktivieren, löschen |
| Pächter-Doubletten | Suchlauf als Arbeitsliste, Vergleich, Vorschau, Vereinigen |
| Verträge | anlegen, bearbeiten, löschen mit Begründung |
| Verträge kopieren | Kopie, Vervielfältigen, Folgevertrag, Klon-Kennzeichen, Zusammenführen |
| Aufgaben | anlegen, erledigen, Wiederholung, Checklisten aus Auswahl und Kriterien |
| Dokumente | Hochladen, Versionen, Angaben, Löschen, Volltextsuche |
| Scan, Ordner, Prüfung | Vertragsscan mit Texterkennung, Dokumentenordner und Eingangsordner, Dokumentprüfung |
| Vertragstext | Editor, Vorlagen, Textbausteine, PDF (WeasyPrint) und ODT, Umstellung „Vertragstexte im Web“ |
| Stammdaten | Ersteller, Vertrags- und Nutzungsarten, Einstellungen, Ablage, Texterkennung, Namensregeln, Aktionskatalog |
| Vorgangsauszug, Integrität | Auszug als PDF und CSV, am Vertrag ablegen, Integritätsprüfung im Arbeitskorb |
| Abnahme | Paralleltests, Schreib-Lasttest, axe-core auf den Formularen, Abnahmebericht |

Die Fälle aus `tests/test_db_workflows.py` des Plugins, die Sachdaten betreffen, laufen auch gegen die API. Fälle zu Geometrie, Lageplan, NAS- und GeoPackage-Import gehören zu den Abnahmen „Geometrie und Druck“ und „Massenverarbeitung und Verwaltung“.

| Fall im Plugin | Regel | API-Test (`server/tests/`) |
| --- | --- | --- |
| 07 Stammdaten und Dokumente | Dokumentarten, Ablage | `test_stammdaten.py::test_ablage_und_sonstige`, `test_dokumente_pflege.py` |
| 09 Dokument-Versionen | neue Version statt Überschreiben | `test_dokumente_pflege.py::test_scan_versionen` |
| 10 Vertragsscan-Übernahme | Vertrag aus Scan, Partei erkennen | `test_vertragsscan.py` |
| 12 Verträge zusammenführen | Flächen, Dokumente, Pauschale | `test_vertrag_aktionen.py::test_zusammenfuehren` |
| 16 Sonstige Dokumente | Kategorien, Zuordnung | `test_stammdaten.py::test_ablage_und_sonstige` |
| 17d Vertrag kopieren | Kopie, Klon, Folgevertrag | `test_vertrag_aktionen.py` |
| 17e Vertrag löschen | nur mit Recht und Begründung | `test_vertrag_pflege.py::test_loeschen` |
| 17f Vertragssortierung | Sortierung wie im Plugin | `test_listen.py` |
| 17g Dokumentprüfung | Prüflisten je Pächter | `test_dokumentpruefung.py` |
| 17h Vorgänge | Vorgangseintrag je Änderung | `test_schreiben.py::test_aendern_nur_geaenderte_felder_mit_vorgang` |
| 17i Begründung und Quelle | Pflicht nach Aktionskatalog für Web und Plugin, Quelle „Web …“ | `test_schreiben.py::test_begruendungspflicht_web_und_plugin` |
| 17j Integrität und Vorgangsjournal | Prüfkette, Integritätsprüfung | `test_vorgangsauszug.py::test_integritaet_im_arbeitskorb`, `test_schreiben.py::test_pruefkette_bleibt_gueltig` |
| 17l Pächter-Doubletten | Bewertung, Vereinigen | `test_doubletten.py` |
| 17m Pächter löschen, deaktivieren | Bezüge, Recht, Begründung | `test_paechter_pflege.py` |
| 18 Aufgaben | anlegen, erledigen, Wiederholung | `test_aufgaben_pflege.py` |
| 18b Aufgaben aus Kriterien | Checkliste aus Kriterien | `test_aufgaben_pflege.py::test_checkliste_aus_auswahl_und_kriterien` |
| 19 Pachtzinsberechnung | Einstellung wirkt auf Jahrespacht | `test_parallelbetrieb.py::test_pachtzins_berechnung_wirkt_in_der_api` |
| 26 Vertragsarten verwalten | anlegen, umbenennen, in Gebrauch | `test_stammdaten.py::test_vertragsarten` |
| 28 Vertragsgenerator | Vorlage, Bausteine, Platzhalter | `test_vertragstext.py`, `test_vertragstext_stammdaten.py` |
| 29 Nutzungsarten | Pflege, Bezüge | `test_stammdaten.py::test_nutzungsarten` |

Der Paralleltest `test_parallelbetrieb.py` arbeitet auf einem Wegwerf-Mandanten. Das Plugin schreibt über seine eigenen Fachdienste (`DatabaseManager` mit Quelle „QGIS-Plugin“, `PachtRepository`, `AufgabenService`, `DokumentService`, `VertragstextService`), das Web über die API. Er prüft sieben Abläufe:

1. Pächter im Plugin geändert: Die API liefert den neuen Stand, die alte Version führt zu 409.
2. Vertrag im Plugin gespeichert, im Web geändert: Beide Änderungen sind sichtbar, der Konflikt wird erkannt.
3. Aufgabe im Plugin angelegt, im Web erledigt: Das Plugin sieht sie erledigt.
4. Dokument im Web hochgeladen: Das Plugin liest denselben Inhalt. Dokument im Plugin abgelegt: Das Web liefert es.
5. Vertragstext gleichzeitig bearbeitet: Konflikt. Nach der Umstellung „Vertragstexte im Web“ verweigert das Plugin das Speichern.
6. Vertragsart in beiden geändert: Konflikt.
7. Der Vorgang enthält Einträge beider Quellen, die Integritätsprüfung ist ohne Befund.

**Messwerte.** Lasttest mit dem synthetischen Bestand. Die API lief mit 4 Prozessen. 20 Benutzer arbeiteten mit 2 s Denkpause 60 s lang. Jeder Benutzer wechselte zwischen Lesen (alle Seiten der Auskunft reihum) und Schreiben an eigenem Pächter und Vertrag: Telefonnummer ändern, Aktenzeichen ändern, PDF hochladen. Jede Änderung lief mit Begründung und Versionsprüfung. Das ergab 550 Anfragen und **0 Fehler**.

| Anfrage | Median | 95 % | max |
| --- | ---: | ---: | ---: |
| Lesen (alle Seiten) | 64 ms | 354 ms | 628 ms |
| Pächter ändern | 93 ms | 225 ms | 354 ms |
| Vertrag ändern | 118 ms | 190 ms | 230 ms |
| Dokument hochladen | 84 ms | 157 ms | 185 ms |

Danach gab es 540 Vorgangseinträge aus dem Web. Die Prüfkette war ohne Befund.

Gegenprobe Auskunft (`--abnahme`, nur Lesen): alle 21 Seiten 95 % unter 450 ms, Live-Meldung im Median 16 ms. Das liegt im Rahmen der Werte aus der Abnahme „Auskunft“.

**Funde und Behebung.**

| Befund | Ursache | Behebung |
| --- | --- | --- |
| Speichern einer Telefonnummer wie „0000-16-26“ scheiterte mit Serverfehler (Lasttest) | `fn_vorgang_wert` hielt den Wert für ein Datum und wandelte ihn um | Die Funktion wandelt nur gültige Datumsangaben um; Migration 0010, Plugin-Schema mit neuer Versionsmarke; Test `test_telefonnummer_wie_datum` |
| Pächter speichern dauerte unter Last bis zu 2 s | Die Antwort rechnete das volle Detail mit Verträgen und Kennzahlen | Antwort nur mit den Angaben des Pächters; 95 % jetzt 225 ms |
| Dokumente über 1 MB abgelehnt (413) | Grenze des Webservers | `client_max_body_size 512m`, ohne Zwischenpuffer |
| Rechte zu weit bzw. zu eng | Dokumentenordner und Druck hingen am Recht „bearbeiten“ | Dokumentenordner mit dem Recht „importieren“; Vorschau, PDF und ODT mit „drucken“ |

**Nicht abgedeckt.**

- Die echten Daten der Pilotkommune. Die technische Prüfung lief nur mit Demo- und synthetischen Daten.
- Netz und Hardware der Kommune.
- Geometrie: Pachtflächen anlegen und ändern blieb bis zur Abnahme „Geometrie und Druck“ im Plugin.
- Test mit Bildschirmleser (Abschnitt 9.5).

**Fachliche Abnahme.** Am 27.11.2026 durch den Auftraggeber, mit der Kopie der Pilotdaten und dem Plugin auf derselben Kopie. Geprüft wurde in diesen Schritten:

1. Im Web je einen Pächter und einen Vertrag anlegen, ändern und wieder löschen; Vorgang und Begründung prüfen.
2. Denselben Vertrag gleichzeitig im Plugin und im Web ändern und prüfen, dass das Web den Konflikt zeigt.
3. Ein Dokument im Web hochladen und im Plugin öffnen; einen Vertragsscan im Web übernehmen.
4. Eine Aufgabe mit Wiederholung anlegen und erledigen; eine Checkliste aus Kriterien bilden.
5. Einen Vertragstext im Web bearbeiten und als PDF und ODT mit dem Plugin vergleichen.
6. Stammdaten stichprobenhaft mit dem Plugin vergleichen; den Vorgangsauszug eines Vertrags erzeugen.
7. Mit den Rollen *Auskunft* und *Prüfung und Revision* prüfen, dass nur erlaubte Knöpfe erscheinen.

Ergebnis: alle Schritte ohne Befund, abgenommen.

### Abnahme „Geometrie und Druck“ (28.11.2026)

**Gegenstand.** Pachtflächen lassen sich im Web anlegen, ändern, aufteilen und verschmelzen. Lagepläne, Kartenkopien und Serien-Lagepläne entstehen ohne QGIS. Geometrie blieb bis zur Ablösung des Plugins in Plugin und Web bearbeitbar. Widersprüche verhindern die gemeinsamen Trigger und der Konfliktschutz.

**Ergebnis.** Abgenommen am 28.11.2026, technisch und fachlich durch den Auftraggeber mit einer Kopie der Pilotdaten.

| Kriterium | Ergebnis | Nachweis |
| --- | --- | --- |
| Flächen und Pachtzins identisch mit dem Plugin | **bestanden**: acht Geometrieschritte einmal im Plugin, einmal im Web, auf zwei gleichen Datenbanken. Danach sind Lose, Flurstücksbezüge, Gliederung, Revisions-Log, Verträge samt Jahrespacht und Vorgänge gleich, die Umrisse auf unter 0,01 m² | `server/tests/test_parallel_geometrie.py` |
| 20 echte Lagepläne im Bildvergleich | **bestanden**: 20 von 20 Verträgen der Kopie der Pilotdaten. Format, Maßstab und Blattzahl gleich, Abweichung 1,08–1,89 (Grenze 3,5), Überdeckung der roten Umrisse 0,80–0,95 (Grenze 0,8). Demo in der CI: 4 von 4, Abweichung 1,39–1,62 | `make lageplan-pilot-vergleich`, `server/tests/test_lageplan_bildvergleich.py` |
| Fachregeln aus `tests/test_db_workflows.py` gegen die API | **bestanden mit Nacharbeit**: Die Hauptregeln der 11 Geometrie-Fälle haben API-Tests (Tabelle unten). Randfälle liefen im Web über dieselben Fachdienste und Trigger; ihre eigenen API-Tests wurden nachgeliefert (siehe unten) | `make web-test` (236 Tests) |
| Paralleltests Plugin ↔ API | **bestanden**: das Plugin über seine Fachdienste, das Web über die API. Gleiches Ergebnis, Quellen richtig vermerkt, Prüfkette gültig | `test_parallel_geometrie.py`, `test_parallelbetrieb.py` |
| Geometrie unter Last | **bestanden**: siehe Messwerte | `make web-lasttest ARGS=--abnahme3` |
| Barrierefreiheit der Assistenten | **bestanden**: axe-core ohne Befund. Alle 12 Assistenten vollständig mit der Tastatur erreichbar, Fokus sichtbar. Zeichnen damals nur mit Zeiger; Test mit Bildschirmleser offen | Abschnitt 9.5 |
| UX-Richtlinien | **bestanden mit Nacharbeit**: Lade-, Fehler- und Leer-Zustände, Fehler am Feld und 12 kleinere Punkte behoben, 10 Punkte als Nacharbeit festgehalten | Abschnitt 9.5 |

**Umfang.**

| Teil | Inhalt |
| --- | --- |
| Kartenbearbeitung | Fangen an Stützpunkten und Kantenschnitten, Rückgängig, Prüfung vor dem Speichern |
| Pachtfläche anlegen | Assistent aus ganzen Flurstücken |
| Pachtfläche bearbeiten | Umriss, abschneiden, ausschneiden, Losangaben, Revisions-Log |
| Gemeinsame Grenze | Grenze zweier Pachtflächen gemeinsam verschieben |
| Lose umhängen, verschmelzen, beenden | beenden, wieder aktivieren, löschen, verschmelzen, anderem Vertrag zuordnen |
| Flurstück aufteilen | Teile bilden, zuordnen, Gliederung pflegen, auch über mehrere Flurstücke |
| Gliederung prüfen | Befunde, Reparatur, Doppelverpachtung |
| Lageplan | SVG-Renderer, Beschriftung, PDF/PNG, Bildvergleich |
| Luftbild, Einstellungen | Kartendienste je Kommune im Druck, Lageplan-Einstellungen |
| Kartenkopie | Kartenkopie, Esri-Luftbild je Kommune |
| Serien-Lagepläne | als Hintergrundaufgabe, ZIP |
| Zustände, Fehler am Feld | Lade-, Fehler- und Leer-Zustände; Fehler am Feld, Rückfrage bei ungespeicherten Änderungen |
| Abnahme | Paralleltest, Bildvergleich echter Lagepläne, Lasttest, Tastaturtest, UX-Prüfung, Abnahmebericht |

Der Paralleltest `test_parallel_geometrie.py` legt zwei Wegwerf-Mandanten aus dem Demobestand an. Auf dem einen arbeitet das Plugin über seine eigenen Fachdienste (`DatabaseManager` mit Quelle „QGIS (Paralleltest)“), auf dem anderen das Web über die API. Beide führen dieselben acht Schritte aus:

1. Pachtfläche aus einem ganzen Flurstück anlegen.
2. Gemeinsame Grenze zweier Lose verschieben.
3. Umriss eines Loses ändern (Westrand 10 m nach innen).
4. Losangaben ändern.
5. Ein Los beenden und wieder aktivieren.
6. Ein Flurstück mit einer Linie in vier Teile aufteilen. Dabei gibt es zwei bestehende Lose, ein neues Los an einem anderen Vertrag und einen unverpachteten Rest.
7. Zwei Lose verschmelzen.
8. Ein Los einem anderen Vertrag zuordnen.

Danach werden beide Datenbanken verglichen: Lose mit Fläche und Pachtzins, Flurstücksbezüge, Gliederung, Revisions-Log, Verträge mit Jahrespacht und Vorgänge. Die Umrisse müssen sich bis auf weniger als 0,01 m² decken (`ST_SymDifference`). Das Ergebnis ist in allen Punkten gleich. Die Vorgänge tragen auf der Web-Seite die Quelle „Web …“, auf der Plugin-Seite nicht. Die Prüfkette ist auf beiden Seiten gültig.

Die Geometrie-Fälle aus `tests/test_db_workflows.py` laufen auch gegen die API. Die Web-API nutzt dafür dieselben Fachdienste des Plugins (`GliederungService`, `PachtflaecheStatusService`, `teilflaeche_teilen`, `lageplan_daten`) und dieselben Trigger. Die API-Tests sichern den Weg über die API ab: Rechte, Begründung, Konfliktschutz, Fehlermeldung als 422.

| Fall im Plugin | Regel | API-Test (`server/tests/`) |
| --- | --- | --- |
| 15 Revisions-Log | jede Umrissänderung mit alter und neuer Fläche, Person und Grund; Pachtzins folgt der Fläche | `test_pachtflaeche_bearbeiten.py::test_speichern_mit_konfliktschutz_wie_im_plugin`, `test_gemeinsame_grenze.py::test_speichern_konflikt_und_zurueck` |
| 17 Pachtfläche beenden, löschen | Datum und neue Jahrespacht, wieder aktivieren, löschen, Grund Pflicht | `test_pachtflaechen_aktionen.py::test_beenden_und_wieder_aktivieren`, `::test_endgueltig_loeschen` |
| 20 Flurstücksgliederung | Teilflächen lückenlos und ohne Überlappung, eindeutige Namen | `test_flurstueck_aufteilen.py::test_vorschau_und_aufteilen`, `::test_uebersicht` |
| 21 Schneiden in einer Ausgangsfläche | Teile zuordnen, Los kleiner, Jahrespacht | `test_flurstueck_aufteilen.py::test_teile_bilden`, `::test_vorschau_und_aufteilen` (das Web schneidet über „Aufteilen“) |
| 22 Gliederung pflegen | umbenennen, zusammenlegen, zuordnen, „bereits verpachtet“ | `test_flurstueck_aufteilen.py::test_gliederung_pflegen` |
| 22b Gliederung reparieren | Befund, Reparatur, Auflösen nur ohne verpachtete Teile | `test_gliederung_pruefen.py::test_befund_und_reparatur` |
| 24 Losangaben, Vertragswechsel | Grund Pflicht; Korrektur oder Weiterverpachten zum Datum | `test_pachtflaeche_bearbeiten.py::test_losangaben`, `test_pachtflaechen_aktionen.py::test_anderem_vertrag_zuordnen` |
| 25 Flurstück aufteilen | lückenlos, je Los ein Teil, keine Doppelverpachtung, Protokoll | `test_flurstueck_aufteilen.py::test_teile_bilden`, `::test_vorschau_und_aufteilen`, `test_gliederung_pruefen.py::test_doppelverpachtung` |
| 25b Gemeinsam aufteilen | nur aneinandergrenzende Flurstücke, Linie über die Grenze | `test_flurstueck_aufteilen.py::test_uebersicht`, `test_kartenbearbeitung.py::test_teilen` |
| 26 Lageplan je Flurstück | verpachtete Fläche je Flurstück, je Los Name und Fläche | `test_lageplan.py::test_ersteller_einstellungen_und_umbruch`, `::test_vorschau_und_rechte` |
| 27 Pachtlose verschmelzen | angrenzend, selber Vertrag, führendes Los, Grund, Protokoll | `test_pachtflaechen_aktionen.py::test_verschmelzen` |

Fall 23 (Lose in einer Anweisung ersetzen) betrifft das Zusammenführen einer GeoPackage-Sicherung und gehört zur Abnahme „Massenverarbeitung und Verwaltung“, ebenso die GeoPackage-Teile von 17 und 20. Randfälle wie „grenzen nicht aneinander“ oder ein beendetes Los im Lageplan hatten zur Abnahme noch keinen eigenen API-Test. Nachgeliefert prüft `server/tests/test_geometrie_randfaelle.py` sie über die API, je Fall auf einem eigenen Wegwerf-Mandanten (Fälle 20, 22, 22b, 24, 25, 25b, 26, 27).

**Messwerte.** Bildvergleich mit echten Lageplänen: `make lageplan-pilot-vergleich` wählt 20 Verträge mit aktiven Pachtflächen gleichmäßig verteilt aus der Kopie der Pilotdaten. Es setzt ihre Lagepläne einmal mit dem QGIS-Layout des Plugins und einmal mit dem Renderer der Web-Anwendung (100 dpi, ohne Hintergrundbild, Logo aus den Stammdaten). Beide Seiten lesen nur. Bilder und Zuordnung bleiben lokal außerhalb des Repositorys. Festgehalten sind nur Messwerte.

| Maß | Ergebnis | Grenze |
| --- | --- | --- |
| Format, Maßstab, Blattzahl | in allen 20 Fällen gleich (20 Blätter) | gleich |
| Mittlere Abweichung des Seitenbilds, ohne Flurstücksbeschriftung | 1,08–1,89 | < 3,5 |
| Überdeckung der roten Umrisse | 0,80–0,95 | > 0,8 |
| Mittlere Abweichung mit Flurstücksbeschriftung (Messgröße) | 1,56–6,51 | – |

Die Flurstücksbeschriftung zählt für die Grenze nicht mit. QGIS setzt sie mit eigenen Regeln: am Schwerpunkt, mit eigener Kollisionsprüfung und die Fläche als „0.1 ha“. Die Web-Anwendung setzt sie am Innenpunkt und schreibt „0,10 ha“. In dicht parzellierten Gebieten liegen deshalb viele Beschriftungen an anderer Stelle. Das bestimmte im ersten Lauf die Abweichung (8 von 20 unter 3,5), obwohl Rahmen, Umrisse, Schriftfeld, Übersicht und Los-Bezeichnung übereinstimmten. Los-Bezeichnung, Gliederung, Schriftfeld und Übersicht sind in beiden Messungen enthalten.

Lasttest mit dem synthetischen Bestand. Die API lief mit 4 Prozessen. 20 Benutzer starteten versetzt und arbeiteten mit 1,5–2,5 s Denkpause 60 s lang. Jeder Benutzer bearbeitete seine eigene Pachtfläche: Kacheln laden, Ausschnitt zum Fangen, Prüfung vor dem Speichern, Umriss mit Begründung und Versionsprüfung speichern, dazwischen die Lageplan-Vorschau. Das ergab 541 Anfragen und **0 Fehler**.

| Anfrage | Median | 95 % | max | Ziel 95 % |
| --- | ---: | ---: | ---: | ---: |
| Kachel Flurstücke | 29 ms | 115 ms | 225 ms | 1.000 ms |
| Kachel Pachtflächen | 31 ms | 76 ms | 177 ms | 1.000 ms |
| Ausschnitt (Fangen) | 36 ms | 178 ms | 247 ms | 1.000 ms |
| Prüfung vor dem Speichern | 76 ms | 253 ms | 445 ms | 1.000 ms |
| Umriss speichern | 119 ms | 230 ms | 340 ms | 1.000 ms |
| Lageplan-Vorschau (PNG) | 1.375 ms | 1.742 ms | 2.079 ms | 5.000 ms |

Danach waren 90 Umrisse gespeichert, mit 90 Einträgen im Revisions-Log samt Begründung. Die Prüfkette war ohne Befund.

| Messgröße ohne Abnahmeziel | Ergebnis |
| --- | --- |
| Lageplan-Vorschau ohne Last | 1,1–1,6 s |
| Ungünstigster Fall: alle 20 Benutzer fordern im selben Moment einen Lageplan an | Median 9,0 s, längster 10,2 s |

Ein Blatt braucht ohne Last gut eine Sekunde. Die 4 Prozesse der API arbeiten 20 gleichzeitige Anfragen deshalb nacheinander in mehreren Runden ab. Für viele Lagepläne auf einmal gibt es die Serien-Lagepläne als Hintergrundaufgabe.

**Funde und Behebung.**

| Befund | Ursache | Behebung |
| --- | --- | --- |
| Beim Ändern der Losangaben im Plugin fehlten Grund und Bearbeiter im Vorgang (Paralleltest) | `angaben_aendern` setzte die Angaben nur für das Revisions-Log, nicht für die Vorgänge | Grund und Bearbeiter je Transaktion wie beim Umriss, Beenden und Verschmelzen |
| Lageplan-Vorschau im Lasttest deutlich über den Werten ohne Last | Messfehler des Lasttests: Alle Benutzer liefen im Gleichschritt und forderten den Lageplan im selben Moment an | versetzter Start, gestreute Denkpause; der ungünstigste Fall „alle zugleich“ wird getrennt als Messgröße gemessen |
| Beschriftung kleiner Flächen im Lageplan in Bruchstücken bzw. gekürzt (echte Lagepläne) | Der Umbruch zerlegte zu breite Wörter Zeichen für Zeichen | Umbruch nur an Wortgrenzen, Verkleinern bis zur Mindestgröße; passt sie dann noch nicht, steht sie wie im Plugin in voller Größe über die Fläche hinaus, sofern sie nichts verdeckt |
| Fehler der globalen Suche erschien als „Nichts gefunden“ | Fehler und leeres Ergebnis wurden gleich behandelt | eigene Fehlermeldung, Trefferzahl als Statusmeldung |
| Kontrast, Umbruch, Trefferflächen, Symbole ohne Text u. a. (UX-Prüfung) | – | behoben: Kontrast der Feldrahmen, beendete Einträge nicht nur blasser, Umbruch bei 800 und 1100 px, deaktivierte leise Knöpfe erkennbar, Trefferflächen am Tablet, aktive Option der globalen Suche, Mindestschriftgrößen, reduzierte Bewegung in der Karte, Symbole mit Textalternative, Sortierpfeile nur bei sortierbaren Spalten, Fehler der globalen Suche nicht mehr als „Nichts gefunden“, Trefferzahl als Statusmeldung |

**Nicht abgedeckt.**

- Bedienung mit echten Daten durch die Fachabteilung. Der Bildvergleich lief mit echten Lageplänen, die Bearbeitung nur mit Demo- und synthetischen Daten.
- Luftbild im Druck mit dem Dienst der Kommune. Der Bildvergleich lief ohne Hintergrund, weil Kacheln je nach Zeitpunkt abweichen.
- Netz und Hardware der Kommune.
- Test mit Bildschirmleser und Zeichnen ohne Maus (Abschnitt 9.5; „Ohne Maus zeichnen“ ist inzwischen umgesetzt).

**Fachliche Abnahme.** Am 28.11.2026 durch den Auftraggeber, mit der Kopie der Pilotdaten und dem Plugin auf derselben Kopie. Geprüft wurde in diesen Schritten:

1. Eine Pachtfläche aus ganzen Flurstücken anlegen und eine zweite zeichnen. Prüfung vor dem Speichern, Fläche und Jahrespacht ansehen.
2. Den Umriss einer Pachtfläche ändern, die gemeinsame Grenze zweier Lose verschieben. Revisions-Log und Vorgang prüfen.
3. Ein Flurstück aufteilen, Teile zuordnen. Ein Los beenden, wieder aktivieren, zwei Lose verschmelzen. Danach „Gliederung prüfen“ ohne Befund.
4. Dieselbe Pachtfläche gleichzeitig im Plugin und im Web ändern und prüfen, dass der Konflikt erkannt wird. Fläche und Pachtzins im Plugin mit dem Web vergleichen.
5. Lagepläne einiger Verträge im Web und im Plugin nebeneinanderlegen, mit und ohne Luftbild. Eine Kartenkopie und Serien-Lagepläne für mehrere Verträge erzeugen.
6. Mit den Rollen *Auskunft* und *Prüfung und Revision* prüfen, dass keine Bearbeitungsknöpfe erscheinen.

Ergebnis: alle Schritte ohne Befund, abgenommen.

### Abnahme „Massenverarbeitung und Verwaltung“ (29.11.2026)

**Gegenstand.** GeoPackage-Sicherung, Excel- und ALKIS-Import, ALKIS-Fortführungen, Pächter-Paket, Filtervorlagen, räumliche Abfrage und Statistik laufen im Web, ohne QGIS. Lange Arbeiten laufen als Hintergrundaufgaben mit Fortschritt. Bestandsaufgaben laufen mit der eigenen Rolle `pacht_bestand`.

**Ergebnis.** Abgenommen am 29.11.2026, technisch und fachlich durch den Auftraggeber mit einer Kopie der Pilotdaten, ohne Mängel.

| Kriterium | Ergebnis | Nachweis |
| --- | --- | --- |
| Prüflauf-Ergebnisse identisch mit dem Plugin | **bestanden**: Excel-Prüflauf und Import, ALKIS-Fortführung, räumliche Abfrage und Statistik liefern im Web dasselbe wie das Plugin, auf zwei gleichen Datenbanken bzw. mit dem Plugin-Code selbst (Tabelle unten). Auf der Kopie der Pilotdaten: räumliche Abfrage gleich in 5 von 5 Bedingungen bei 299 echten Losen | `make web-test`, `make test`, `make web-pilot-abnahme4` |
| Wiederherstellung je Mandant getestet | **bestanden**: Rundlauf Sichern → Prüfen → Einspielen („ersetzen“) auf demselben Mandanten mit 1.000 Verträgen und 8.500 Flurstücken; der Bestand ist danach gleich. Dazu: Einspielen auf einem anderen Mandanten, Zusammenführen, GeoPackage-Sicherung des Plugins im Web und umgekehrt | `make web-lasttest ARGS=--abnahme4`, `server/tests/test_sicherung.py` |
| Lasttest der Hintergrundaufgaben (große Dateien) | **bestanden mit Befund**: Jede Hintergrundaufgabe ist in höchstens 10 s fertig, und das Lesen bleibt bei 95 % unter 1 s. Beim Ersetzen des ganzen Bestands warten Leser auf die Sperren, bis zu 7,6 s (siehe Messwerte) | `make web-lasttest ARGS=--abnahme4` |
| Barrierefreiheit (axe, Tastatur), BITV-Selbsttest | **bestanden**: axe-core ohne Befund an 31 Prüfstellen. Alle 13 Seiten vollständig mit der Tastatur erreichbar, Fokus sichtbar. Test mit Bildschirmleser offen | Abschnitt 9.5, `client/e2e/test_tastatur_phase4.py` |
| Fachliche Abnahme mit `make web-pilot` | **bestanden**: durch den Auftraggeber am 29.11.2026, ohne Mängel | siehe unten |

**Umfang.**

| Teil | Inhalt |
| --- | --- |
| GeoPackage-Sicherung und Wiederherstellung | GeoPackage je Mandant, ersetzen und zusammenführen, Rolle `pacht_bestand` |
| Excel-Import | Prüflauf mit Ampel, ergänzen, ersetzen (nur Mandantenadministration), Nacharbeitsliste |
| ALKIS-Import | NAS ohne GDAL, Prüflauf, nur ALKIS aktualisieren |
| ALKIS-Fortführungen | Arbeitsliste, übernehmen, zurückstellen mit Wiedervorlage |
| Pächter-Paket | ZIP je Pächter mit eigenem Passwort, Versand ohne Passwort in derselben Mail |
| Filtervorlagen | Regeln pflegen, Gebiete, persönliche Filtervorlage für Karte und Listen |
| Räumliche Abfrage | Gebiete aus Datei, WFS, Zeichnung; Export, Aufgabe, Vertragsliste, Kartenkopie |
| Statistik | eigene Auswertungen, Export, Bericht, Stichtage, Kartenthemen |
| Lageplan mit Esri-Luftbild | Luftbild in großem Maßstab (Fehler 500 des Dienstes) |
| Abnahme | Referenztests, Lasttest, Tastaturtest, Prüfung auf der Kopie der Pilotdaten, Abnahmebericht |

Wo der Fachdienst des Plugins ohne QGIS läuft, rechnet das Web mit demselben Code. Dann vergleicht der Test das Plugin auf einem Wegwerf-Mandanten mit dem Web auf einem zweiten, gleichen Mandanten. Wo das Plugin QGIS braucht (räumliche Abfrage), gibt es eine gemeinsame Referenzdatei, die beide Seiten prüfen.

| Funktion | Vergleich | Test |
| --- | --- | --- |
| Excel-Prüflauf und Import | dieselbe Tabelle einmal mit dem Fachdienst des Plugins, einmal über API und Worker: gleiche Ampel je Zeile, gleicher Bestand nach „ergänzen“ und „ersetzen“ | `server/tests/test_excel_import.py::test_ergaenzen_wie_im_plugin`, `::test_ersetzen_wie_im_plugin` |
| NAS-Import | dasselbe `nas_lesen` des Plugins. Die GML-Flächen wandelt das Web ohne GDAL um, mit demselben Ergebnis wie GDAL, auch bei Kreisbögen, Bogenfolgen, Vollkreisen und Löchern. Rundlauf: Der Bestand bleibt unverändert | `tests/test_nas_geometrie.py` (mit GDAL), `server/tests/test_alkis_import.py` |
| ALKIS-Fortführung | dieselben Fälle einmal mit `PachtRepository.resolve_alkis_fortfuehrung` (Plugin), einmal über die API übernommen: gleiche Flurstücksbezüge, gleiches Revisions-Log | `server/tests/test_fortfuehrungen.py::test_uebernehmen_wie_im_plugin` |
| Räumliche Abfrage | (1) Die Lose und Gebiete des Plugin-Tests, im Web um einen festen Versatz verschoben: gleiche Treffer, Flächen, Anteile, Abstände und Gebietsnamen. (2) Referenzdatei aus dem Web mit 10 Bedingungen (Flächen, Linie, Punkt), vom Plugin mit `QgsGeometry` nachgerechnet: gleich. (3) Kopie der Pilotdaten, 299 Lose, 36 Gebiete: 5 von 5 Bedingungen gleich | `server/tests/test_raeumliche_abfrage.py`, `tests/test_raeumliche_abfrage_referenz.py`, `make web-pilot-abnahme4` |
| Statistik | derselbe `StatistikService`. Baukasten-Auswertungen gleich den Bausteinen des Plugins, Export mit `statistik_export.tabelle`, Kartenthemen mit den Abfragen des Plugins. Eigenes SQL nur lesend | `server/tests/test_statistik_pflege.py`, `make web-pilot-abnahme4` |

**Messwerte.** Lasttest mit dem synthetischen Bestand. Die API lief mit 4 Prozessen, ein Worker als eigener Prozess. Die Hintergrundaufgaben liefen nacheinander. Gleichzeitig lasen 20 Benutzer mit 2 s Denkpause durch alle Seiten.

| Hintergrundaufgabe | Dauer | Ergebnis |
| --- | ---: | --- |
| GeoPackage-Sicherung erstellen | 1,8 s | GeoPackage 4,4 MB |
| Excel-Prüflauf (1.000 Zeilen) | 0,8 s | 1.000 Zeilen geprüft |
| NAS-Prüflauf und -Import (14,3 MB, 8.500 Flurstücke) | 6,8 s | Bestand unverändert |
| Statistikbericht mit allen 32 Auswertungen | 4,8 s | PDF 107 KB |
| Räumliche Abfrage, Gebiet aus 500 Teilen | 1,2 s | 1.302 Lose, Auswertung 0,4 s, XLSX 66 KB |
| GeoPackage-Sicherung einspielen, „ersetzen“ (Rundlauf) | 8,1–8,6 s | Bestand gleich |

| Lesen nebenher | Median | 95 % | max |
| --- | ---: | ---: | ---: |
| während aller Aufgaben außer „ersetzen“ | 92 ms | 657 ms | 1.189 ms |
| während „ersetzen“ | 2,7 s | 6,8 s | 7,6 s |

Danach gab es keine Fehler, die Prüfkette war ohne Befund. Speicher nach dem Lauf: API 361 MB, Worker 108 MB, Datenbank 189 MB.

Befund beim Ersetzen: Einspielen „ersetzen“ tauscht den ganzen Bestand in einer Transaktion. Lesende Anfragen warten in dieser Zeit auf die Sperren. Sie bekommen keinen Fehler und sehen keinen halben Bestand. Die Wartezeit ist höchstens so lang wie das Ersetzen selbst, beim Lasttest-Bestand etwa 8 s. Das ist so gewollt: Ersetzen ist eine seltene Wartungsaktion der Mandantenadministration, mit Begründung und vorheriger GeoPackage-Sicherung. Der Bericht empfiehlt für den Betrieb, außerhalb der Arbeitszeit bzw. nach Ankündigung zu ersetzen. Das Abnahmeziel des Lasttests lautet dafür: kein Fehler und Wartezeit höchstens so lang wie das Ersetzen.

Prüfung auf der Kopie der Pilotdaten (`make web-pilot-abnahme4`): 273 Verträge, 299 aktive Pachtflächen, 8.541 Flurstücke. Alles läuft in einer Transaktion, die am Ende verworfen wird. Ausgegeben werden nur Messwerte. Ergebnis: **14 von 14 Prüfungen bestanden**.

| Thema | Ergebnis |
| --- | --- |
| Statistik | alle 32 Auswertungen in 0,2 s, Kennzahlen; der Baukasten stimmt mit den Plugin-Bausteinen überein; Bericht aller Auswertungen in 3,5 s, Export |
| Kartenthemen | Legende gleich der Abfrage des Plugins, Kachel, GeoPackage |
| Räumliche Abfrage | 5 von 5 Bedingungen gleich wie das Plugin, Export |
| ALKIS-Fortführungen | Arbeitsliste |
| GeoPackage-Sicherung | GeoPackage mit 41 MB in 0,8 s, Inhalt wie der Bestand |

Das Kartenthema „Flurstücke der Kommune“ fehlt in der Prüfung, weil auf der Kopie noch kein Eigentümer der Kommune eingetragen war.

**Funde und Behebung.**

| Befund | Ursache | Behebung |
| --- | --- | --- |
| Lagepläne kleiner Flächen ohne Esri-Luftbild, Hinweis „Fehler 500“ (gemeldet vom Auftraggeber) | Der Dienst `export` von Esri liefert feiner als etwa 0,3 m je Pixel einen Serverfehler statt eines Bildes | höchstens in der Auflösung des Dienstes abrufen und vergrößern; nach Serverfehler gröber erneut |
| Lesen im Lasttest während der Hintergrundaufgaben scheinbar bei 6–7 s | Messfehler: Der Worker lief als Thread im Prozess der Leser, seine Rechenlast verzögerte über das GIL auch die Zeitmessung | Worker als eigener Prozess wie im Betrieb; Lesezeiten je Hintergrundaufgabe. Danach: 95 % unter 1 s, Wartezeit nur beim Ersetzen (Befund oben) |
| Tastaturtest meldete auf der Berichtsseite eine Falle | Kontrollkästchen ohne Name und Wert waren im HTML gleich | `name` und `value` ergänzt |
| Monatliche Stichtage würden in die Kopie der Pilotdaten schreiben | Der Worker sichert die Kennzahlen je Mandant | je Mandant abschaltbar, für die Kopie der Pilotdaten abgeschaltet |
| Kurztexte und Layout (Filtervorlagen, räumliche Abfrage, Statistik) | – | behoben: Auswahlfelder in den Regelzeilen der Filtervorlagen mit derselben Höhe und demselben Rahmen wie die übrigen Felder; in der räumlichen Abfrage lief die Auswahl „Gruppieren nach“ nicht mehr über das Nachbarfeld, die doppelte Überschrift der Vorschau ist entfernt |

**Nicht abgedeckt.**

- Bedienung mit echten Daten durch die Fachabteilung (fachliche Abnahme).
- Excel- und NAS-Import mit Dateien der Kommune. Getestet wurde mit erfundenen Dateien aus Demo- und synthetischem Bestand. Die echte NAS-Datei im Repository-Verzeichnis ist ausgeschlossen (gitignored) und wird nur lokal gelesen.
- E-Mail-Versand des Pächter-Pakets über den Mailserver der Kommune. Getestet wurde mit einem Test-Mailserver; die Kopie der Pilotdaten hat keinen SMTP-Eintrag.
- WFS der Kommune. Getestet wurde mit einem nachgebildeten Dienst (GML 3.2).
- Netz und Hardware der Kommune.
- Test mit Bildschirmleser (Abschnitt 9.5).

**Fachliche Abnahme.** Am 29.11.2026 durch den Auftraggeber, mit der Kopie der Pilotdaten und dem Plugin. Geprüft wurde in diesen Schritten:

1. GeoPackage-Sicherung: erstellen und herunterladen; mit „zusammenführen“ auf der Kopie einspielen. Danach Verträge, Pächter und Lose mit dem Plugin vergleichen.
2. Excel-Import: eine echte Pachtliste prüfen lassen und die Ampel mit dem Prüflauf des Plugins vergleichen. Den Import auf der Kopie mit „ergänzen“ ausführen, die Nacharbeitsliste ansehen.
3. ALKIS-Import: die aktuelle NAS-Datei prüfen lassen und importieren. Die Arbeitsliste der Fortführungen mit dem Fortführungs-Assistenten des Plugins vergleichen; einen Fall übernehmen, einen zurückstellen.
4. Pächter-Paket für einige Pächter herunterladen und öffnen. Den Versand nur mit einem Test-Postfach prüfen.
5. Filtervorlagen: eine Filtervorlage mit Regeln und Lage-Gebiet anlegen; sie in Karte, Vertragsliste und Plugin prüfen.
6. Räumliche Abfrage mit einem echten Gebiet (z. B. Wasserschutzgebiete als Shape oder GeoPackage): Treffer mit der räumlichen Abfrage des Plugins vergleichen, Excel-Export, Vertragsliste.
7. Statistik: Kennzahlen und Auswertungen mit dem Plugin vergleichen, eine eigene Auswertung anlegen, den Statistikbericht erstellen, ein Kartenthema ansehen, auch „Flurstücke der Kommune“ nach Eintrag des Eigentümers.
8. Mit den Rollen *Auskunft* und *Sachbearbeitung* prüfen, dass Import, Ersetzen, Pflege von Filtervorlagen und eigenen Auswertungen nicht angeboten werden.

Ergebnis: alle Schritte ohne Mängel, abgenommen.

### Abnahme „Außendienst“ (30.11.2026)

**Gegenstand.** Die Pachtverwaltung arbeitet auf dem Tablet ohne Netz. Vor dem Termin packt ein Außendienst-Auftrag Verträge, Pachtflächen, Aufgaben, Dokumente und die Grundkarte in ein verschlüsseltes Paket. Geschützt ist es mit einer PIN oder über die Geräteverwaltung. Vor Ort werden ohne Netz Feststellungen mit Fotos, Flächenvorschläge, Notizen und abgehakte Aufgaben erfasst. Danach gehen die Erfassungen mit Netz in den Eingang im Büro. Dort übernimmt oder verwirft die Sachbearbeitung sie. Den Bestand ändert nichts ungeprüft.

**Ergebnis.** Technisch abgenommen am 30.11.2026. Feldtest auf echten Tablets und fachliche Abnahme durch den Auftraggeber am 30.11.2026 erfolgreich. Damit ist der Außendienst abgenommen.

| Kriterium | Ergebnis | Nachweis |
| --- | --- | --- |
| Feldtest mit dokumentierten Konfliktfällen auf iPad, Android- und Windows-Tablet | **bestanden**: Die Konfliktfälle laufen auf drei Geräteprofilen (Tabelle unten); Feldtest auf echten Tablets nach der Checkliste durch den Auftraggeber am 30.11.2026 erfolgreich | `client/e2e/test_abnahme_phase5.py` |
| Beide Sicherheitsvarianten (PIN, Geräteverwaltung) | **bestanden**: iPad- und Windows-Profil mit PIN, Android-Profil mit Geräteverwaltung; dazu die Einzeltests zu Paket, Erfassen und Abgleich | `test_abnahme_phase5.py`, `test_aussendienst_paket.py`, `test_aussendienst_abgleich.py` |
| BITV-Selbsttest (Tablet, Touch, Bildschirmleser) | **bestanden**: axe-core ohne Befund in 21 Prüfläufen; Tastaturtest auf 11 Seiten; Touch-Ziele ab 44 px und kein waagerechtes Scrollen in Hoch- und Querformat. Bildschirmleser offen | Abschnitt 9.5, `test_tastatur_phase5.py` |
| Messung: Paketgröße, Dauer von Packen und Abgleich, Speicher auf dem Gerät | **bestanden**: alle Pakete unter den Grenzen der Kommune. Ist das ganze Gebiet zu groß, lehnt der Server es ab. Der Abgleich von 50 Fotos dauert unter 1 s auf dem Server (siehe Messwerte) | `make web-pilot-abnahme5`, `make web-messung5` |
| Fachliche Abnahme | **bestanden**: durch den Auftraggeber am 30.11.2026 | siehe unten |

**Umfang.**

| Teil | Inhalt |
| --- | --- |
| Tablet-Oberfläche | installierbare App, Mein Standort, Verträge in der Nähe, Touch-Größen |
| Außendienst-Paket | Außendienst-Aufträge, Packen im Hintergrund mit Grundkarte, verschlüsselt aufs Gerät, PIN oder Geräteverwaltung, Widerruf |
| Erfassen | Feststellungen mit Fotos, Flächenvorschläge, Notizen, Aufgaben abhaken, ohne Netz |
| Abgleich und Übernahme | Übertragen, Eingang im Büro, Übernahme über die normale Bearbeitung, Konflikte, Vorgänge |
| Abnahme | Feldtest-Ablauf auf drei Geräteprofilen, Tastaturtest, Messungen, Abnahmebericht |

Konfliktfälle: Der Test durchläuft je Gerät einen Ablauf in dieser Reihenfolge: Paket laden und öffnen, ohne Netz erfassen, inzwischen im Büro ändern, abgleichen. Alle Fälle prüft der Test automatisch, einschließlich der Datenbank danach.

| Fall | Was passiert | Ergebnis |
| --- | --- | --- |
| Aufgabe im Büro geändert: Ein Eintrag wurde im Büro abgehakt, während er auf dem Tablet ebenfalls abgehakt wurde | Der Server überschreibt nichts. Das Tablet meldet „Hinweis: Der Eintrag ist inzwischen schon abgehakt (von …)“, und der Eintrag landet als Hinweis im Eingang. Der andere, nur auf dem Tablet abgehakte Eintrag ist sofort übernommen. | bestanden |
| Fläche inzwischen neu geschnitten: Der Umriss des Loses wurde nach dem Packen geändert | Der Flächenvorschlag kommt an. Der Eingang meldet „Der Umriss des Loses wurde seit dem Stand des Pakets geändert“ und zeigt Paketstand, heute und Vorschlag in einer Karte. | bestanden |
| Paket abgelaufen (ohne Netz, mit offener Notiz) | Ansehen geht nicht mehr. Die Notiz bleibt auf dem Gerät und lässt sich mit Netz übertragen. Danach löscht das Gerät das Paket. | bestanden |
| Paket widerrufen (offene Notiz auf dem Gerät) | Der Server lehnt die Übertragung ab („Das Paket wurde widerrufen.“), die Notiz kommt nicht in den Eingang. Beim nächsten Kontakt löscht das Gerät das Paket („Gelöscht, weil abgelaufen oder widerrufen“). So ist es gewollt, und die Rückfrage im Büro sagt es vorher. | bestanden |
| Abgleich abgebrochen und wiederholt: Die Verbindung reißt beim zweiten von drei Fotos ab | Das Tablet meldet „Keine Verbindung zum Server – die Erfassungen bleiben auf dem Gerät.“ Was angekommen ist, ist vom Gerät gelöscht. Die zweite Übertragung bringt den Rest: danach 4 Erfassungen und 3 Fotos, keine doppelt. | bestanden |

Geräteprofile (Playwright 1.47, Touch-Emulation):

| Profil | Browser | Format | Schutz | Gerätename im Büro |
| --- | --- | --- | --- | --- |
| iPad (7. Gen.) | WebKit (Safari-Engine) | Hochformat 810 × 1080 | PIN | „iPad, Safari“ |
| Galaxy Tab S4 | Chromium | quer 1138 × 712, gedreht hoch | Geräteverwaltung | „Android, Chrome“ |
| Windows-Tablet | Chromium mit Touch, Edge-Kennung | quer 1280 × 800, gedreht hoch | PIN | „Windows, Edge“ |

**Messwerte.** Prüfung auf der Kopie der Pilotdaten (`make web-pilot-abnahme5`): 266 aktive Verträge, 297 aktive Pachtflächen, 8.541 Flurstücke. Alles läuft in einer verworfenen Transaktion. Die Kacheln kommen echt von basemap.de (grau). Ausgegeben werden nur Messwerte.

| Paket | Verträge | Fläche | Kacheln | Dokumente | Größe | Packen | Schätzung vorher |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ein Vertrag (mittlere Fläche) | 1 | 0,19 km² | 32 | 0 | 0,6 MB | 4,9 s | 1,4 MB |
| Ortsteil 2 × 2 km | 153 | 6,49 km² | 459 | 8 | 47,6 MB | 39,9 s | 63,8 MB |
| ganzes Gebiet | 266 | 25,93 km² | 1.636 | – | – | – | 114,1 MB |

| Weitere Messung auf der Kopie der Pilotdaten | Ergebnis |
| --- | --- |
| Ganzes Gebiet | Der Server lehnt es ab, weil es über der Grenze von 25 km² liegt. Für das ganze Gemeindegebiet braucht es also zwei Pakete oder eine höhere Grenze unter *Verwaltung → Außendienst*. |
| Schätzung | Sie liegt bei der grauen Grundkarte über der tatsächlichen Größe, hier beim 1,3- bis 2,3-Fachen; sie rechnet mit 40 KB je Kachel (farbig). Zu groß geschätzt ist hier die sichere Seite. |
| Herunterladen | Der Server liest die 6 Blöcke des Ortsteil-Pakets (47,6 MB) in 0,36 s. |
| Abgleich auf dem Server | 5 Feststellungen mit zusammen 50 Fotos (29,3 MB) nimmt er in 0,9 s an. Die Wiederholung dauert 0,1 s, danach gibt es 5 Erfassungen und 50 Fotos, nichts doppelt. |

Im Browser (`make web-messung5`, Chromium, Demodaten, lokales Netz):

| Messung | Ergebnis |
| --- | --- |
| Paket Ortsteil 2 × 2 km mit Grundkarte (394 Kacheln, 12,3 MB) | packen 41 s, laden aufs Gerät 0,9 s, Speicher auf dem Gerät 12,3 MB (verschlüsselt, ohne Mehrbedarf) |
| 50 Fotos (2.400 × 1.800, fotoähnlich) erfassen | verkleinern auf 2.048 px: 0,19 s je Foto; Speicher auf dem Gerät 19,1 MB (im Mittel 392 KB je Foto) |
| 50 Fotos übertragen | 19,1 MB in 2,9 s lokal. Bei 5 Mbit/s im Mobilfunk sind es etwa 32 s, bei 1 Mbit/s etwa 2,5 min. |

Einordnung im Bericht: Ein Ortsteil-Paket der Pilotkommune mit 48 MB und ein voller Außendienst-Auftrag mit 50 Fotos brauchen zusammen unter 70 MB auf dem Gerät. Das passt auf jedes Tablet. Die Grenze von 500 MB je Paket erreicht man eher über Dokumente als über die Karte. Das Laden aufs Gerät dauert im Feld so lange, wie das Netz für die Paketgröße braucht. Deshalb sollte man es im Büro im WLAN tun.

**Funde und Behebung.**

| Befund | Ursache | Behebung |
| --- | --- | --- |
| Hochformat: Nach dem Zeichnen eines Flächenvorschlags waren Formular und „Speichern“ nicht zu sehen | Unter 1100 px zeigt das Paket Karte oder Liste; das Formular steht in der Liste | Über der Karte steht jetzt **Weiter zu den Angaben** (bei Feststellungen **Zurück zum Formular**), die Zeichnung bleibt |
| Netz bei offener App weg: „Paket schließen“ zeigte dauerhaft „Lädt …“, die Pakete auf dem Gerät waren erst nach dem Neuladen erreichbar | Die Seite *Aufträge und Pakete* wartete auf die Liste der Außendienst-Aufträge vom Server | Die Pakete auf dem Gerät erscheinen sofort; die Außendienst-Aufträge laden, sobald das Netz zurück ist |
| Telefon- und E-Mail-Links im Paket sowie die Auswahlfelder beim Erfassen waren auf Touch-Geräten unter 44 px | Die Touch-Regeln der Tablet-Oberfläche galten nur für Knöpfe und Kartenwerkzeuge | Im Außendienst sind auf Touch-Geräten alle Links, Auswahl- und Eingabefelder mindestens 44 px hoch |
| Foto nicht lesbar: englische Meldung „Loading error.“ | Fehlertext des Browsers | Das Foto wird direkt aus der Datei gelesen (`createImageBitmap`, mit Rückfall); bei einem Fehler kommt eine deutsche Meldung mit Empfehlung |
| Ein Browser, der kein JPEG erzeugen kann, hätte den Abgleich blockiert: Der Server nahm nur JPEG an | Fotos wurden immer als JPEG erwartet | Der Server nimmt JPEG und PNG an, geprüft am Dateiinhalt. Aufgefallen ist das mit der WebKit-Emulation, die PNG liefert; Safari selbst erzeugt JPEG |

**Nicht abgedeckt.** Die Geräteprofile emulieren Größe, Touch, Kennung und Browser-Engine, nicht das Gerät. Nicht abgedeckt sind:

- Echte Hardware: GPS-Genauigkeit im Feld, Kamera, Bildschirmtastatur, Lesbarkeit bei Sonne, Akku. Dazu Speicherdruck: iPadOS kann den Speicher nicht installierter Websites leeren. Deshalb gehören Pakete in die installierte App (Kapitel 7).
- WebKit-Emulation, Dateien ohne Netz: Ohne Netz liest sie keine Dateien (Blob). Im iPad-Profil werden die Fotos deshalb mit Netz aufgenommen; ohne Netz prüft das der Chromium-Test.
- WebKit-Emulation, Service Worker: Anfragen durch den Service Worker fängt Playwright nur in Chromium ab. Im iPad-Profil läuft der Ablauf deshalb ohne Service Worker. Den Start ohne Netz aus der App-Hülle prüft `test_aussendienst_paket.py` in Chromium.
- WebKit-Emulation, Drehen: Ein Drehen zur Laufzeit rechnet die Emulation nicht neu. Das iPad läuft im Hochformat, gedreht wird in den beiden Chromium-Profilen.
- Mobilfunk: Übertragungszeiten sind lokal gemessen und für 5 bzw. 1 Mbit/s hochgerechnet.
- Test mit Bildschirmleser (Abschnitt 9.5).

**Fachliche Abnahme.** Am 30.11.2026 durch den Auftraggeber, mit der Kopie der Pilotdaten als eigenem Mandanten oder einer Testkommune, parallel zum Plugin. Geprüft wurde in diesen Schritten:

1. Einen Außendienst-Auftrag für einen echten Begehungstermin anlegen (Gebiet oder Aufgabenliste), Umfang prüfen, packen.
2. Feldtest nach der Checkliste unten.
3. Im Büro alle Erfassungen abarbeiten: Vermerk im Vorgang, neue Aufgabe, Flächenvorschlag über die Bearbeitung des Loses. Danach Vorgang und Lose im Plugin ansehen.
4. Mit den Rollen *Auskunft* (kein Außendienst) und *Fachadministration* (nur Eingang) prüfen, was angeboten wird.

Die Checkliste für den Feldtest galt je Gerät: iPad mit Safari, Android-Tablet mit Chrome, Windows-Tablet mit Edge. Dazu eine Testkommune bzw. die Kopie der Pilotdaten; Fotos ohne erkennbare Personen.

1. Als App installieren (iPad: Teilen → *Zum Home-Bildschirm*; Android und Windows: *App installieren*). Start aus dem Symbol, Anmeldung, zuletzt genutzte Kommune.
2. Paket im WLAN laden, einmal mit PIN und einmal mit Geräteverwaltung (Einstellung der Kommune umstellen). Dauer und Größe notieren.
3. Ohne Netz (Flugmodus): App neu starten, Paket öffnen; einmal eine falsche PIN eingeben; Karte mit Standort draußen (Genauigkeit notieren).
4. Ohne Netz erfassen: eine Feststellung mit 3 Fotos aus der Kamera, im Hoch- und im Querformat; einen Flächenvorschlag mit dem Finger, im Hochformat mit **Weiter zu den Angaben**; eine Notiz und zwei Aufgabeneinträge.
5. Inzwischen im Büro einen der beiden Einträge abhaken und den Umriss des Loses ändern.
6. Funkloch: Flugmodus aus, während der Übertragung wieder an. Dann erneut übertragen; im Eingang darf nichts doppelt sein.
7. Eingang: Hinweis beim Eintrag, Konflikt beim Flächenvorschlag, Fotos lesbar. Je einen Fall übernehmen und verwerfen.
8. Ablauf und Widerruf: Ein zweites Paket mit offener Notiz im Büro widerrufen; das Gerät löscht es beim nächsten Kontakt. Für den Ablauf die Gültigkeit unter *Verwaltung → Außendienst* auf 1 Tag stellen und das Paket am nächsten Tag öffnen.
9. Sonne und Handschuhe: Lesbarkeit und Treffsicherheit der Knöpfe draußen.
10. Ergebnis je Gerät festhalten: Gerät und Version, Paketgröße, Dauer von Laden und Übertragen, Auffälligkeiten.

Ergebnis: Feldtest und fachliche Abnahme erfolgreich, abgenommen.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Protokoll des Feldtests je Gerät (Gerät und Version, Paketgröße, Dauer von Laden und Übertragen, Auffälligkeiten).

### Prüfung des Helm-Charts in k3s

**Gegenstand.** Das Helm-Chart (W / `deploy/helm/pachtverwaltung/`) wurde in k3s mit erzwungenem PodSecurity `restricted` und aktiven NetworkPolicies installiert und danach aktualisiert. PostgreSQL lief mit TLS `verify-full`, Keycloak im Cluster.

**Geprüft.** Einrichtung mit zwei Kommunen, Worker-Gruppen, Anmeldung und API über die Oberfläche, Sperre von `/metrics` und der Verwaltungsoberfläche von Keycloak, kein Zugang aus fremden Namespaces. In der CI prüfen zusätzlich `helm lint`, `helm template` und kubeconform das Chart (Kapitel 7, Abschnitt 7.11).

**Ergebnis.** Installation und Update erfolgreich.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Datum und Protokoll der Prüfung in k3s.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 9.5 Barrierefreiheit

### Vorgehen

Zu jeder Abnahme gehört ein Selbsttest der Web-Anwendung gegen BITV 2.0 bzw. WCAG 2.1, Stufe AA. Jeder Selbsttest prüft die Seiten, die mit seiner Ausbaustufe neu hinzukamen. Die Seiten früherer Stufen prüft die CI bei jeder Änderung weiter mit axe-core.

Die Selbsttests ersetzen keine Prüfung nach BITV-Test durch eine Prüfstelle und keinen Test mit Menschen, die Hilfstechnik nutzen. Beides ist vor dem Echtbetrieb vorzusehen. Dokumente selbst (Scans, PDFs) sind nicht Gegenstand der Selbsttests. Ihre Barrierefreiheit hängt von der Quelle ab.

| Selbsttest | Datum | axe-core 4.10.2 (Regeln WCAG 2.0/2.1 A und AA) | Tastaturtest (Playwright) | Weitere Methoden |
| --- | --- | --- | --- | --- |
| Auskunft | 23.11.2026 | 19 Seiten, kein Befund (`client/e2e/test_barrierefreiheit.py`) | „Zum Inhalt springen“ als erstes Element; Strg+K; F1 öffnet die Kontexthilfe, Esc schließt; Reiter mit Pfeiltasten; Listenzeilen mit Enter; Suche mit Pfeiltasten, Enter, Esc; Vorschau mit Esc | Vergrößerung: 720 px Fensterbreite bei doppelter Pixeldichte (entspricht 200 % auf einem 1440-px-Bildschirm); Sichtprüfung über Bildschirmfotos |
| Sachdaten | 26.11.2026 | 39 Seiten und Formulare im ausgefüllten bzw. geöffneten Zustand, kein Befund (`make web-e2e`) | Pächter bearbeiten nur mit der Tastatur; Begründung bekommt den Fokus; F1 im Formular; Vertragstext mit Tippen, Enter und Strg+S; Stammdaten mit Enter | Sichtprüfung: Fokusrahmen, Pflichtfelder, Fehlermeldungen, Konfliktansicht, Editor-Werkzeugleiste, Begründungsfeld |
| Geometrie und Druck | 28.11.2026 | 32 Prüfstellen in Assistenten und Seiten, kein Befund | 12 Assistenten nur mit Tab und Umschalt+Tab (`client/e2e/test_tastatur_phase3.py`); dazu Esc, Strg+Z und Strg+Y in der Kartenbearbeitung | UX-Prüfliste „UI UX Pro Max“ (Accessibility, Forms, Feedback, Navigation, Layout); Sichtprüfung bei 800 und 1100 px Breite und am Tablet |
| Massenverarbeitung und Verwaltung | 29.11.2026 | 31 Prüfstellen, auch mit Fehlern, kein Befund | 13 Seiten nur mit Tab und Umschalt+Tab, als Fach- und Mandantenadministration (`client/e2e/test_tastatur_phase4.py`) | Formulare: Pflichtangaben und Fehler am Feld mit `aria-invalid` und Fehlerübersicht; Sichtprüfung bei 1440 px und unter 1000 px |
| Außendienst | 30.11.2026 | 13 Prüfstellen; die 4 Prüfstellen des Feldtest-Ablaufs auf drei Geräteprofilen, zusammen 21 Prüfläufe, kein Befund | 11 Seiten bzw. Zustände nur mit Tab und Umschalt+Tab (`client/e2e/test_tastatur_phase5.py`) | Touch und Format auf drei Geräteprofilen (`client/e2e/test_abnahme_phase5.py`): kein waagerechtes Scrollen, Bedienelemente mindestens 44 px hoch; Umbruch bei 320 px; Sichtprüfung |

Jeder Tastaturtest prüft: Jedes sichtbare Bedienelement im Inhaltsbereich ist erreichbar, der Fokus ist sichtbar, es gibt keine Tastaturfalle und Umschalt+Tab führt zurück.

Nach dem Selbsttest „Geometrie und Druck“ bekam die Oberfläche ein neues Erscheinungsbild mit Design-Tokens. Danach liefen alle Oberflächentests mit axe-core erneut, dazu der Tastaturtest der Assistenten und `test_oberflaeche.py`. Nach dem Selbsttest „Massenverarbeitung und Verwaltung“ kam „Ohne Maus zeichnen“ hinzu. Es ist mit `client/e2e/test_zeichnen_ohne_zeiger.py` nachgewiesen, ohne einen Mausklick in die Karte. Geprüft werden drei Abläufe: ein Umriss über die Stützpunktliste (gespeichert, neue Fläche in der Datenbank), ein Gebiet nur aus Koordinaten (ausgewertet) und eine Fläche mit Fadenkreuz und Enter. axe-core meldet dabei keinen Befund.

### Ergebnis je Anforderung

Die Tabelle führt die fünf Selbsttests zusammen. Maßgeblich ist je Anforderung der jüngste Stand. Die Spalte „Geprüft in“ nennt die Selbsttests, die die Anforderung bewertet haben. Anforderungen, die kein Selbsttest nennt, sind nicht aufgeführt.

| WCAG | Anforderung | Ergebnis | Geprüft in | Umsetzung, Anmerkung |
| --- | --- | --- | --- | --- |
| 1.1.1 | Nicht-Text-Inhalte | erfüllt | allen fünf | Symbole (lucide) sind `aria-hidden`. Kennzeichen wie Klon, Fortführung, Fälligkeit, Priorität und Vertragsstatus stehen als Schild mit Text. Bedienknöpfe, Editor-Werkzeuge und Kartenwerkzeuge haben Namen. Suche, Listen und Detail zeigen alles, was die Karte zeigt. Lageplan- und Kartenkopie-Vorschau haben eine Textalternative. Kartenthemen haben die Legende als Tabelle; Diagramme im Statistikbericht haben eine Textalternative und eine Wertetabelle. Fotos im Außendienst haben einen Namen. Unter der Vergleichskarte im Eingang steht in Textform, welcher Umriss was ist. |
| 1.3.1 | Info und Beziehungen | erfüllt | allen fünf | Überschriften-Hierarchie, `nav`/`main`/`aside`; Tabellen mit Kopfzellen, sortierbare Spalten mit `aria-sort`; Reiter als `tablist`; Suche als Combobox mit Listbox. Jedes Feld hat ein `label`, Pflichtfelder „*“ im Namen. Gruppen als `fieldset`/`legend`. Fehler am Feld mit `aria-invalid` und `aria-describedby`. Ergebnisse als Tabellen mit Namen. |
| 1.3.2 | Bedeutungstragende Reihenfolge | erfüllt | Auskunft | DOM-Reihenfolge = Lesereihenfolge (Liste vor Detail). |
| 1.3.4 | Ausrichtung | erfüllt | Außendienst | Hoch- und Querformat ohne Einschränkung. Im schmalen Format zeigt das Paket Karte oder Liste. Beim Zeichnen führt **Weiter zu den Angaben** zum Formular. |
| 1.3.5 | Zweck von Eingaben | nicht anwendbar | Sachdaten | Die Formulare erfassen Angaben über Dritte (Pächter), nicht über die angemeldete Person. |
| 1.4.1 | Benutzung von Farbe | erfüllt | Auskunft, Geometrie und Druck, Massenverarbeitung und Verwaltung, Außendienst | Lose mit Teilflächenbezug zusätzlich gestrichelt, Status als Text, „überfällig seit …“ als Text. Beendete Lose kursiv und mit „beendet …“ im Text. Fangen und Fehler in der Karte zusätzlich als Text. Kartenthemen: jede Farbe mit Text in der Legende; Befunde als Schild mit Text. Vergleichskarte: Vorschlag gestrichelt, Umrisse beschriftet. |
| 1.4.3 | Kontrast (Minimum) | erfüllt | Auskunft, Sachdaten, Geometrie und Druck | axe-core ohne Befund. Alle Textfarben erreichen auf allen hellen Flächen mindestens 4,5 : 1; „leise“ ist #5b6577. Platzhalter nur als Beispiel, nie als einzige Beschriftung. Hinweise und Fehlertexte mindestens 13 bzw. 14 px. |
| 1.4.4 | Text vergrößern | erfüllt | Auskunft | relative Schriftgrößen, Test bei 200 %. |
| 1.4.10 | Umbruch (Reflow) | Außendienst erfüllt; Büroseiten teilweise | allen außer Sachdaten | Bei 200 % erfüllt. Die Inhaltsspalte schrumpft mit (kein waagerechter Bildlauf bei 820 px), die Seitenleiste zeigt unter 1100 px nur Symbole. Mehrere Seiten werden unter 1100, 1000 bzw. 800 px einspaltig. Breite Tabellen scrollen in ihrem Rahmen. Die Außendienst-Seiten haben bei 320 px kein waagerechtes Scrollen. Auf den Büroseiten liegen bei 320 px in Listen wie der Vertragsliste Teile außerhalb des Fensters (offen). |
| 1.4.11 | Nicht-Text-Kontrast | erfüllt | Auskunft, Geometrie und Druck | Feldrahmen #7c8796 (3,3 : 1 auch auf dem grauen Seitenhintergrund); Fokusrahmen 2 px im Akzentblau. |
| 1.4.13 | Eingeblendete Inhalte | erfüllt | Auskunft | Die Trefferliste der Suche bleibt bei Mauszeiger und schließt mit Esc. |
| 2.1.1 | Tastatur | erfüllt | allen fünf | Tastaturtests ohne Befund. Breite Tabellen sind per Tab erreichbar und mit den Pfeiltasten verschiebbar. Der Vertragstext-Editor ist samt Werkzeugleiste per Tastatur bedienbar. Gebiete lassen sich aus Datei, Kartendienst oder als gespeichertes Gebiet übernehmen. Zeichnen geht ohne Maus: Fadenkreuz mit Pfeiltasten und Enter, Eingabe von Koordinaten, Stützpunktliste, Statusmeldung nach jedem Schritt. Der Selbsttest „Geometrie und Druck“ bewertete 2.1.1 noch „erfüllt mit Einschränkung“, weil Zeichnen nur mit der Maus ging; „Ohne Maus zeichnen“ hebt diese Einschränkung auf. |
| 2.1.2 | Keine Tastaturfalle | erfüllt; Vertragstext-Editor zu bestätigen | allen fünf | Tab verlässt jede Seite und jeden Assistenten samt Karte; Esc schließt Dialoge, Kontexthilfe und Bausteinmenü und bricht das Zeichnen ab. Im Vertragstext-Editor rückt Tab in Aufzählungen ein, wie in einer Textverarbeitung; Umschalt+Tab rückt aus. Das ist beim Test mit Bildschirmleser zu bestätigen. |
| 2.2.1 | Zeitbegrenzung anpassbar | erfüllt | Sachdaten | keine Zeitgrenze beim Bearbeiten; ein Entwurf wird nebenbei gespeichert und nach Neuladen angeboten. |
| 2.3.3 (AAA, freiwillig) | Animation durch Interaktion | erfüllt | Geometrie und Druck | Kartenbewegungen ohne Animation, wenn „Bewegung reduzieren“ eingestellt ist. |
| 2.4.1 | Blöcke überspringen | erfüllt | Auskunft | „Zum Inhalt springen“. |
| 2.4.2 | Seitentitel | erfüllt | Auskunft | je Bereich und Objekt, z. B. „Verträge – PV-2024-001 – Pachtverwaltung“. |
| 2.4.3 | Fokus-Reihenfolge | erfüllt | allen fünf | Die Reihenfolge folgt dem Ablauf. Beim Öffnen eines Formulars steht der Fokus im ersten Feld, bei vorgeschriebener Begründung im Begründungsfeld. Beim Öffnen eines Datensatzes, eines Ergebnisses, einer Feststellung oder einer Erfassung springt der Fokus auf die Überschrift, beim Schließen zurück zur Zeile. Die Kontexthilfe gibt ihn an den Hilfe-Knopf zurück. |
| 2.4.4, 2.4.5 | Linkzweck, Mehrere Wege | ohne eigene Bewertung | Fortschreibung zu Geometrie und Druck | Bereiche und Listeneinträge sind Links (auch in neuem Browser-Tab); „Alle … anzeigen“ in der globalen Suche. |
| 2.4.6 | Überschriften und Beschriftungen | erfüllt | Auskunft, Sachdaten, Massenverarbeitung und Verwaltung | Alle Eingabefelder mit sichtbarer Beschriftung bzw. `aria-label`, Hinweise unter dem Feld. Formulare mit Überschrift; der Speichern-Knopf nennt die Zahl der Änderungen. Schritte sind nummeriert („1. Gebiet“, „2. Bedingung“, „3. Ergebnis“). |
| 2.4.7 | Fokus sichtbar | erfüllt | Auskunft, Geometrie und Druck, Massenverarbeitung und Verwaltung | eigener Fokusrahmen für Knöpfe, Zeilen, Reiter, Karte; die Tastaturtests prüfen den Fokusrahmen jedes Schritts. |
| 2.4.11 (WCAG 2.2, freiwillig) | Fokus nicht verdeckt | ohne eigene Bewertung | Fortschreibung zu Geometrie und Druck | Detail und rechte Spalte scrollen selbst, wenn sie höher als das Fenster sind; „Speichern“ verschwindet nicht hinter dem Fensterrand. |
| 2.5.1 | Zeigergesten | erfüllt | Geometrie und Druck | Kein Ablauf braucht Mehrfingergesten; Zoom auch über die Knöpfe „Hineinzoomen“ und „Herauszoomen“. |
| 2.5.2 | Zeigerabbruch | erfüllt | Geometrie und Druck | Jeder gesetzte Punkt lässt sich mit Rücktaste, „Rückgängig“ bzw. Strg+Z zurücknehmen; gespeichert wird erst nach Prüfung und Bestätigung. |
| 2.5.5 (AAA, Ziel für Tablets) | Zielgröße | erfüllt im Außendienst | Geometrie und Druck, Außendienst | Auf Touch-Geräten sind im Außendienst Knöpfe, Links, Auswahl- und Eingabefelder mindestens 44 px hoch, geprüft auf drei Geräteprofilen in beiden Formaten. Bei grobem Zeiger: 24 px Kontrollkästchen, 16 px Schrift in Feldern. |
| 3.1.1 | Sprache der Seite | erfüllt | Auskunft | `lang="de"`. |
| 3.2.1 | Bei Fokus | erfüllt | Auskunft | kein Kontextwechsel ohne Aktion. |
| 3.2.2 | Bei Eingabe | erfüllt | Auskunft, Sachdaten | Gespeichert wird nur mit Speichern oder Enter; Auswahlfelder lösen nichts aus; die Suche öffnet erst mit Enter oder Klick. |
| 3.3.1 | Fehlererkennung | erfüllt | allen fünf | Meldungen im Klartext als `role="alert"`, z. B. „Die IBAN ist ungültig (Prüfziffer stimmt nicht).“, „Die Fläche überlappt andere Pachtflächen (Doppelverpachtung).“, „Die PINs stimmen nicht überein.“ |
| 3.3.2 | Beschriftungen oder Anweisungen | erfüllt | Auskunft, Sachdaten, Fortschreibung zu Geometrie und Druck | Hinweise unter dem Feld, mit `aria-describedby` verknüpft. „Pflichtangaben sind mit * markiert“ in jedem Bearbeitungsformular. Gründe deaktivierter Knöpfe als sichtbarer Text. |
| 3.3.3 | Fehlerempfehlung | erfüllt | Sachdaten, Geometrie und Druck, Massenverarbeitung und Verwaltung, Außendienst | Die Meldung nennt die Abhilfe, z. B. „Bitte eine Begründung angeben.“, „Die Datei nennt kein Koordinatensystem – bitte eines wählen.“, „Das Foto ließ sich nicht lesen – bitte noch einmal aufnehmen oder ein anderes wählen.“ |
| 3.3.4 | Fehlervermeidung (rechtlich, finanziell, Daten) | erfüllt | Sachdaten, Geometrie und Druck, Massenverarbeitung und Verwaltung, Außendienst | Löschen nur nach Bestätigung mit Begründung; Konfliktansicht statt stillem Überschreiben; Vorschau vor Zusammenführen, Vereinigen und Übernehmen; jede Geometrieänderung mit Vorschau, Prüfung und Begründung; Prüflauf mit Ampel vor jeder Massenverarbeitung; Ersetzen nur mit Begründung und vorheriger GeoPackage-Sicherung; Widerrufen, Löschen vom Gerät und Verwerfen nur nach Rückfrage. |
| 4.1.2 | Name, Rolle, Wert | erfüllt; Karte zu bestätigen | Auskunft, Sachdaten, Geometrie und Druck | axe-core ohne Befund. Konfliktansicht als `alertdialog`, Editor als beschriftetes Textfeld. Die Kartenfläche ist eine Region mit der Rollenbeschreibung „Karte“, einem Namen und einem Bedienhinweis; das ist mit dem Bildschirmleser zu bestätigen. Listenzeilen öffnen über einen echten Link, die gewählte Zeile trägt `aria-current`. |
| 4.1.3 | Statusmeldungen | erfüllt | allen fünf | Trefferzahlen, „lädt …“, „Soeben geändert von …“, „Gespeichert“, Fortschritt der Hintergrundaufgaben, Prüfergebnisse und der Zähler nicht übertragener Erfassungen stehen in `role="status"` bzw. `aria-live`, Fehler in `role="alert"`. |

### Offen vor dem Echtbetrieb

| Nr. | Offener Punkt | Erläuterung |
| --- | --- | --- |
| 1 | Test mit Bildschirmleser | durch eine geübte Person, am Arbeitsplatz mit NVDA und Firefox sowie JAWS und Chrome, auf dem Tablet mit VoiceOver (iPad) und TalkBack (Android). Schwerpunkte: Vertragstext-Editor, Konfliktansicht, Karte mit Kartenthemen, Geometrie-Assistenten, Regelzeilen der Filtervorlagen, Erfassen ohne Netz, Eingang mit Vergleichskarte. Dabei sind 2.1.2 (Editor) und 4.1.2 (Karte) zu bestätigen. Nicht automatisierbar. |
| 2 | Prüfung durch eine Prüfstelle und Test mit Menschen, die Hilfstechnik nutzen | Die Selbsttests ersetzen beides nicht. |
| 3 | Erklärung zur Barrierefreiheit | nach § 12b BGG und BITV § 7, mit Feedback-Möglichkeit und Schlichtungsstelle. Der Kontakt ist je Kommune festzulegen. Das Handbuch (*Hilfe → Barrierefreiheit*) enthält einen Platzhalter. |
| 4 | Umbruch bei 400 % auf den Büroseiten | Bei 320 px liegen in Listen wie der Vertragsliste Teile außerhalb des Fensters. Das bleibt mit der Ablösung des Plugins zu prüfen. |
| 5 | Windows-Kontrastmodus (`forced-colors`) | nur stichprobenhaft geprüft; beim Test mit Bildschirmleser mitprüfen. |
| 6 | Erzeugte PDF-Dokumente ohne Tags (kein PDF/UA) | betrifft Vertragstext, Vorgangsauszug, Statistikbericht, Lageplan und Kartenkopie. Die Inhalte gibt es zusätzlich in der Anwendung und als CSV/XLSX. Für Vertragstexte ist das zu prüfen, wenn Verträge barrierefrei an Pächter gehen sollen. Eine Karte lässt sich ohnehin nur eingeschränkt barrierefrei darstellen; die Angaben stehen zusätzlich als Text im Schriftfeld und in der Anwendung. |
| 7 | Echte Tablets | Touch, Hoch- und Querformat, Bildschirmtastatur und Kamera sind in den Selbsttests emuliert. Der Feldtest auf echten Tablets ist laut Abnahme „Außendienst“ am 30.11.2026 erfolgreich erfolgt (Abschnitt 9.4). |
