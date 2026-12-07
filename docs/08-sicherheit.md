# 8 Sicherheit

Dieses Kapitel beschreibt das Sicherheitskonzept des Gesamtsystems. Es richtet sich an IT-Sicherheit, Datenschutz und Prüfung. Es nennt für jede Maßnahme die Stelle im Code oder in der Konfiguration, an der sie umgesetzt ist.

Befehle, Umgebungsvariablen und Abläufe des Betriebs stehen in Kapitel 7. Die Nachweise nach BSI IT-Grundschutz und OWASP ASVS stehen in Kapitel 9.

## 8.1 Sicherheitsarchitektur

### Schutzziele

| Schutzziel | Was geschützt wird | Wichtigste Maßnahmen | Abschnitt |
| --- | --- | --- | --- |
| Vertraulichkeit | Daten der Pächter, Bankverbindungen, Dokumente, Eigentümer aus ALKIS | Rollen und Rechte, Schwärzung der Bankverbindung, TLS, verschlüsselte Pakete | 8.3, 8.4, 8.10 |
| Integrität | Verträge, Pachtflächen, berechnete Werte | Fachregeln und Rechte in der Datenbank, Prüfung aller Eingaben | 8.3, 8.7 |
| Nachvollziehbarkeit | Wer hat wann was geändert, angesehen oder exportiert | Vorgänge mit Prüfkette, Zugriffsprotokoll, Anmeldeereignisse | 8.9 |
| Trennung der Kommunen | Daten jeder Kommune | eigene Datenbank, eigener Datenbankbenutzer, eigener Anmeldebereich | 8.3 |
| Verfügbarkeit | Bestand und Dokumente | Datenbanksicherung und Wiederherstellung | Kapitel 7 |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Schutzbedarfsfeststellung je Datenart (normal, hoch, sehr hoch).

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Bedrohungsmodell mit Angreifern, Angriffswegen und bewerteten Risiken.

### Vertrauensgrenzen

Das Diagramm zeigt die Web-Anwendung im Betrieb mit Docker Compose und daneben das Plugin mit seiner Datenbank.

```mermaid
flowchart LR
    subgraph NUTZER["Netz der Nutzer"]
        BR["Browser"]
        TB["Tablet<br/>(installierte App)"]
    end
    subgraph SERVER["Server der Web-Anwendung"]
        subgraph MITTE["Netz mitte"]
            NG["web (nginx)<br/>einziger Zugang von außen"]
            API["api"]
            WK["worker"]
            KC["keycloak"]
        end
        subgraph DATEN["Netz daten (intern)"]
            DB[("Steuerdatenbank,<br/>Datenbanken der Kommunen")]
        end
        subgraph KDATEN["Netz keycloak_daten (intern)"]
            KDB[("Datenbank des<br/>Anmeldedienstes")]
        end
    end
    subgraph AP["Arbeitsplatz mit QGIS"]
        QP["QGIS-Plugin"]
    end
    PDB[("Datenbank des Plugins")]
    EXT["Kartendienste, Mailserver,<br/>Virenscanner"]

    BR -- "HTTPS" --> NG
    TB -- "HTTPS" --> NG
    NG -- "HTTP /api/" --> API
    NG -- "HTTP /auth/" --> KC
    API -- "TLS verify-full" --> DB
    WK -- "TLS verify-full" --> DB
    API -- "HTTP: Signaturschlüssel" --> KC
    KC --> KDB
    API -- "ausgehend" --> EXT
    WK -- "ausgehend" --> EXT
    BR -. "Kartenbilder direkt" .-> EXT
    QP -- "SQL" --> PDB
```

| Nr. | Grenze | Was sie überquert | Schutz | Abschnitt |
| --- | --- | --- | --- | --- |
| 1 | Netz der Nutzer → nginx | alle Anfragen von Browser und Tablet | TLS, Sicherheits-Header, Anfragelimits, Größengrenzen | 8.4, 8.5 |
| 2 | nginx → API | Anfragen mit Zugriffstoken | Prüfung des Tokens, Prüfung des Rechts je Endpunkt | 8.2, 8.3 |
| 3 | API und Worker → Datenbank | SQL | eigener Datenbankbenutzer je Kommune, TLS mit Zertifikatsprüfung, Datenbankrechte, Trigger | 8.3, 8.4 |
| 4 | API und Worker → außen | Kartendienste, Mailserver, Virenscanner | Adressprüfung, TLS | 8.5, 8.7 |
| 5 | Server → Tablet | Außendienst-Paket | TLS, Verschlüsselung auf dem Gerät | 8.4 |
| 6 | Server → Pächter | Pächter-Paket | Verschlüsselung mit Passwort, Passwort auf anderem Weg | 8.4 |
| 7 | Plugin-Arbeitsplatz → Datenbank | SQL | persönliche Anmeldung, Datenbankrollen, Netzbeschränkung | 8.2, 8.3 |
| 8 | Datenbank, Dateiablage, GeoPackage-Sicherung → Anwendung | gespeicherte Pfade, Dateinamen, Dateien aus GeoPackage-Sicherungen | gelten als nicht vertrauenswürdig: Pfadprüfung, bereinigte Dateinamen, Öffnen nur als Kopie | 8.7 |

Die Verbindungen innerhalb des Netzes `mitte` (nginx → API, nginx → Keycloak, API → Keycloak) laufen ohne TLS (W / `deploy/betrieb/nginx-tls.conf`, `deploy/betrieb/docker-compose.yml`).

### Grundsätze

| Grundsatz | QGIS-Plugin | Web-Anwendung |
| --- | --- | --- |
| Wer setzt Rechte durch? | die Datenbank: jede Person meldet sich mit einer persönlichen Anmeldung in einer Datenbankrolle an | die API prüft bei jeder Anfrage das Recht der Rolle aus dem Anmeldedienst; die Datenbank setzt Mandantentrennung, Protokolle und Fachregeln durch |
| Wer steht im Vorgang? | `db_benutzer` ist die persönliche Anmeldung; `akteur` ist der Anmeldename am Rechner | `akteur` ist Name und Kennung aus dem geprüften Token; `db_benutzer` ist der technische Benutzer der Kommune |
| Fachregeln | Trigger in der Datenbank | dieselben Trigger |
| Nicht vertrauenswürdige Eingaben | Dateien, Pfade und Dateinamen aus Datenbank und GeoPackage-Sicherungen | zusätzlich alle Uploads und alle Anfragen |

> [!IMPORTANT]
> In der Web-Anwendung arbeitet jede Anfrage mit dem technischen Datenbankbenutzer der Kommune. Dieser hat die Datenbankrolle `pacht_verwaltung`. Die feinen Rechte der sechs Rollen setzt deshalb die API durch, nicht die Datenbank (W / `server/pachtserver/main.py`, `braucht`; `server/pachtserver/verwaltung.py`, `mandant_anlegen`).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.2 Anmeldung

### Web-Anwendung: Ablauf

Die Web-Anwendung nutzt OpenID Connect mit Authorization Code Flow und PKCE. Mitgeliefert ist Keycloak. Die API nutzt nur Standard-OIDC: Aussteller, Signaturschlüssel (JWKS) und die Claims `sub`, `preferred_username`, `name` und `realm_access.roles`. Ein anderer Anmeldedienst kann Keycloak deshalb ersetzen (W / `server/pachtserver/anmeldung.py`).

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant K as Anmeldedienst (Anmeldebereich der Kommune)

    B->>A: GET /api/m/{mandant}/anmeldung
    A-->>B: Aussteller und Client-ID
    B->>K: Anmeldung (Code Flow mit PKCE)
    K-->>B: Zugriffstoken
    B->>A: Anfrage mit Authorization: Bearer <Token>
    A->>K: Signaturschlüssel holen (zwischengespeichert)
    A->>A: Token prüfen, Recht prüfen
    A-->>B: Antwort oder 401 / 403
```

| Thema | Regel | Beleg |
| --- | --- | --- |
| Client | öffentlicher Client `pachtverwaltung-web`, nur Standard-Flow, PKCE mit `S256`, keine Passwort-Anmeldung über die API (`directAccessGrantsEnabled: false`) | W / `deploy/compose/keycloak/musterstadt-realm.json`, `deploy/betrieb/realm.sh` |
| Bibliothek im Browser | `oidc-client-ts`, `response_type: code`, Scope `openid profile`, automatische Erneuerung | W / `client/src/anmeldung.ts` |
| Speicher des Tokens | `sessionStorage`; endet mit dem Browser-Tab | W / `client/src/anmeldung.ts` |
| Übertragung | Kopf `Authorization: Bearer …` bei jeder Anfrage, auch bei Dateien und Live-Meldungen | W / `client/src/anmeldung.ts` |
| Abmelden | beendet die Sitzung beim Anmeldedienst (`signoutRedirect`) | W / `client/src/anmeldung.ts` |
| Ablauf ohne gültiges Token | API antwortet 401 mit `WWW-Authenticate: Bearer`; der Client leitet zur Anmeldung | W / `server/pachtserver/main.py`, `aktueller_benutzer` |
| Fehlendes Recht | API antwortet 403 mit dem Namen des fehlenden Rechts | W / `server/pachtserver/main.py`, `braucht` |

### Prüfung des Zugriffstokens

Die API prüft jedes Token gegen den Anmeldebereich der Kommune, deren Daten angefragt werden (W / `server/pachtserver/anmeldung.py`, `Anmeldung.pruefe`).

| Prüfung | Regel |
| --- | --- |
| Algorithmus | nur `RS256` |
| Signatur | Schlüssel des Anmeldebereichs aus dem JWKS-Endpunkt `…/realms/<bereich>/protocol/openid-connect/certs`, über die interne Adresse geholt (`PACHT_OIDC_INTERN_URL`) |
| Zwischenspeicher der Schlüssel | 300 Sekunden; eine unbekannte Schlüssel-ID löst höchstens alle 30 Sekunden einen neuen Abruf aus |
| Aussteller (`iss`) | muss `<PACHT_OIDC_URL>/realms/<Anmeldebereich der Kommune>` sein; ein Token einer anderen Kommune gilt nicht |
| Pflicht-Claims | `exp`, `iat`, `iss`, `sub` |
| Ablauf | geprüft, Toleranz 30 Sekunden |
| Client (`azp`) | muss in `PACHT_OIDC_CLIENTS` stehen; Vorgabe `pachtverwaltung-web` |
| Zielgruppe (`aud`) | wird nicht geprüft; die Bindung an den Client leistet `azp` |
| Token-Art (`typ`) | ist der Claim vorhanden, muss er `Bearer` sein; ID- und Refresh-Token werden abgewiesen |
| Rollen | nur die sechs Rollen der Anwendung aus `realm_access.roles`; andere Rollen des Anmeldebereichs werden ignoriert |
| Kennung der Person | `preferred_username`, sonst `sub`. Im Betrieb an die Konto-ID `sub` gebunden: Die erste Anmeldung bindet die Kennung je Anmeldebereich an `sub`. Kommt derselbe Name später mit einer anderen ID, etwa weil ein gelöschter Benutzername neu vergeben wurde, wird die Anmeldung abgewiesen. Die neue Person übernimmt so keine Aufträge, Dateien, Außendienstaufträge, Gebiete oder Einstellungen der alten (Abschnitt „Bindung der Kennung“). |
| Fehlgründe | werden je Grund als Betriebskennzahl gezählt (fehlt, abgelaufen, Aussteller, Client, kein Zugriffstoken, Bindung, ungültig) |

Einen festen Prüfschlüssel statt JWKS lässt die API nur in der Umgebung `test` zu (Lasttest). In jeder anderen Umgebung bricht der Start mit Fehler ab (W / `server/pachtserver/main.py`, `_anmeldung_aus`).

### Bindung der Kennung

Die Kennung einer Person ist ihr Benutzername. Sie bestimmt, wem Aufträge, Dateien der Zwischenablage, Außendienstaufträge, Gebiete und persönliche Einstellungen gehören, und sie steht als Akteur in den Vorgängen. Der Benutzername ist im Anmeldebereich nicht änderbar (Abschnitt „Einstellungen des Anmeldebereichs“). Ein gelöschter Name lässt sich aber neu vergeben. Deshalb bindet die API die Kennung an die unveränderliche Konto-ID (W / `server/pachtserver/bindung.py`, Migration `0029_anmeldung_bindung.sql`).

| Regel | Umsetzung |
| --- | --- |
| Erste Anmeldung | trägt Anmeldebereich, Kennung und `sub` in `pacht_protokoll.anmeldung_bindung` der Kommune ein |
| Spätere Anmeldungen | gleiche `sub`: zugelassen; andere `sub`: 401 „Diese Kennung gehört zu einem anderen Konto“, Kennzahl mit Grund `bindung` |
| Zwischenspeicher | eine bestätigte Bindung gilt 60 Sekunden ohne neue Abfrage; eine abweichende `sub` fragt immer die Datenbank |
| Rechte | die technischen Benutzer der Web-Anwendung (Rolle `pacht_protokoll`) dürfen lesen und eintragen, nicht ändern oder löschen; QGIS-Arbeitsplätze haben keinen Zugriff |
| Lösen | nur der Betrieb, wenn dieselbe Person ein neues Konto mit ihrem alten Namen bekommen hat: `verwaltung bindung-loesen --kennung <kommune> --person <benutzername>` (Kapitel 7) |
| Umgebungen | Pflicht in der Umgebung `betrieb`. In Demo und Tests aus, denn die Demo-Konten bekommen bei jedem Neuaufbau des Anmeldedienstes neue IDs. Die Tests schalten die Prüfung einzeln ein (W / `server/tests/test_bindung.py`). |

Wechselt eine Kommune den Anmeldebereich, entstehen neue Bindungen, weil der Bereich Teil des Schlüssels ist. Ein neuer Name derselben Person bekommt die Besitzrechte des alten nicht. Aufträge und Außendienstaufträge übernimmt dann die Sachbearbeitung.

### Einstellungen des Anmeldebereichs

`realm.sh` erzeugt den Anmeldebereich einer Kommune aus der Vorlage des Demo-Anmeldebereichs. Es entfernt dabei alle Demokonten und den Test-Client `pachtverwaltung-test` mit Passwort-Anmeldung, der nur der Demo und den automatischen Tests dient. Übrig bleibt der Client `pachtverwaltung-web` (W / `deploy/betrieb/realm.sh`, `deploy/compose/keycloak/musterstadt-realm.json`).

| Einstellung | Wert | Beleg |
| --- | --- | --- |
| Transport | nur HTTPS für alle Anfragen (`sslRequired: all`) | `realm.sh` |
| Passwortregel | 12 bis 128 Zeichen, nicht gleich Benutzername oder E-Mail, keines der letzten 5 Passwörter; keine Regeln zu Zeichenarten | `realm.sh` |
| Sperre nach Fehlversuchen | nach 10 Fehlversuchen vorübergehend; Wartezeit steigt in Schritten von 60 Sekunden bis höchstens 15 Minuten; keine dauerhafte Sperre; der Zähler verfällt nach 12 Stunden; schnelle Wiederholung unter 1 Sekunde sperrt 60 Sekunden | Vorlage `musterstadt-realm.json` |
| Zwei-Faktor-Anmeldung | Pflicht für neue Konten: Einrichtung einer Authenticator-App (TOTP) beim ersten Anmelden. Abweichung nur nach Abwägung mit `PACHT_MFA=freiwillig` | `realm.sh` |
| Sitzung | endet nach 30 Minuten ohne Aktivität, spätestens nach 10 Stunden | `realm.sh` |
| Zugriffstoken | 5 Minuten gültig; geänderte Rollen wirken spätestens dann | Vorlage `musterstadt-realm.json` |
| Anmeldeereignisse | eingeschaltet, Ablauf nach 90 Tagen | `realm.sh` |
| Verwaltungsereignisse | eingeschaltet, ohne Einzelheiten der Konten, ohne Ablauf | `realm.sh` |
| Benutzername | nicht änderbar (`editUsernameAllowed: false`); Anmeldung nicht mit E-Mail; keine Selbstregistrierung | Vorlage `musterstadt-realm.json` |
| Rollen im Token | nur die Rollen der Anwendung (`fullScopeAllowed: false`, eigene Scope-Zuordnung) | `realm.sh` |
| Rückkehr-Adressen | nur `https://<PACHT_DOMAIN>/*` | `realm.sh` |
| Weitere Faktoren | WebAuthn und Wiederherstellungscodes sind als Aktionen aktiviert, aber nicht vorgeschrieben | `realm.sh` |

Für Anmeldebereiche, die nicht mit `realm.sh` angelegt wurden, stellt die Keycloak-Administration Zwei-Faktor-Pflicht, Sitzungsdauer und Ereignisse in der Verwaltungsoberfläche wie in der Tabelle ein. Bestehende Konten erhalten die Zwei-Faktor-Anmeldung über die Aktion „Configure OTP“ am Konto.

| Einstellung | Ort in der Verwaltungsoberfläche von Keycloak |
| --- | --- |
| Passwortregel | Authentication → Policies → Password policy |
| Sperre nach Fehlversuchen | Realm settings → Security defenses → Brute force detection |
| Zwei-Faktor-Anmeldung | Authentication → Required actions → „Configure OTP“, *Set as default action* |
| Sitzung und Zugriffstoken | Realm settings → Sessions bzw. Tokens |
| Anmelde- und Verwaltungsereignisse | Realm settings → Events |
| Transport | Realm settings → General → Require SSL |
| Zwei-Faktor-Anmeldung für ein bestehendes Konto | Users → Konto → Required user actions → „Configure OTP“ |

Ein Anmeldebereich gehört genau einer Kommune. Die Regeln dazu stehen unter „Mandantentrennung“ in Abschnitt 8.3.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Anbindung des Anmeldedienstes an Active Directory bzw. LDAP der Kommune: Vorgaben und Konfiguration.

### Anmeldebereich `master` und Verwaltungsoberfläche

| Regel | Beleg |
| --- | --- |
| Keycloak läuft im Produktionsmodus (`kc.sh start`) mit fester Adresse `https://<PACHT_DOMAIN>/auth` und eigener PostgreSQL-Datenbank. HTTP ist nur im internen Netz hinter nginx offen. | W / `deploy/betrieb/docker-compose.yml` |
| Das Startkonto (Vorgabe `pacht-admin`) erhält sein Passwort aus einer Secret-Datei. Nach der Einrichtung legt der Betrieb ein persönliches Administratorkonto je Person mit Zwei-Faktor-Anmeldung an und deaktiviert das Startkonto. | W / `deploy/betrieb/docker-compose.yml` |
| Die Verwaltungsoberfläche `/auth/admin/` ist im Betrieb mit Compose nur aus den Netzen in `nginx-verwaltung.conf` erreichbar (Vorgabe `10.0.0.0/8`, `192.168.0.0/16`). Im Helm-Chart ist sie über die Anwendung immer gesperrt (403). | W / `deploy/betrieb/nginx-tls.conf`, `nginx-verwaltung.conf`; `deploy/helm/pachtverwaltung/templates/web-konfiguration.yaml` |

> [!CAUTION]
> Docker-Netze (`172.16.0.0/12`) dürfen in `nginx-verwaltung.conf` nicht freigegeben werden. Läuft Docker rootless oder mit Userland-Proxy, sieht nginx statt der Adresse des Browsers die Adresse des Docker-Gateways. Eine Freigabe dafür öffnet die Verwaltungsoberfläche für alle. Welche Adresse nginx sieht, steht im Protokoll von `web` (W / `deploy/betrieb/nginx-verwaltung.conf`).

### QGIS-Plugin: Anmeldung an der Datenbank

Das Plugin hat keinen eigenen Anmeldedienst. Jede Person meldet sich mit einer persönlichen Anmeldung an der Datenbank an.

| Regel | Beleg |
| --- | --- |
| Es gibt kein Standardkonto. Fehlen Benutzer oder Passwort, scheitert die Verbindung mit der Meldung `ZugangsdatenFehlen`. | C / `pachtkern/db.py`, `DbConfig.zugangsdaten_pruefen` |
| Ohne eingetragene Anmeldung meldet das Plugin beim Start, dass die persönliche Anmeldung fehlt. | Q / `qgis_plugin/kommunal_pacht/ui/controller.py` |
| Benutzer und Passwort liegen verschlüsselt in der Authentifizierungsdatenbank von QGIS (Methode „Basic“); im QGIS-Profil steht nur deren Kennung `kommunal_pacht/db_authcfg`. Die Layer-Quellen verweisen mit `authcfg` darauf und enthalten kein Passwort, auch nicht in gespeicherten Projektdateien. Ein Klartext-Passwort aus älteren Versionen (`kommunal_pacht/db_password`) übernimmt das Plugin beim Laden dorthin und löscht es aus dem Profil. Ist die Authentifizierungsdatenbank nicht nutzbar (Master-Passwort abgebrochen), speichert es das Passwort nicht und nutzt es nur bis zum Beenden von QGIS. | Q / `qgis_plugin/kommunal_pacht/core/db.py`, `save_to_qsettings` |
| Ist die Anmeldung Superuser oder Mitglied der Eigentümerrolle des Schemas `pacht`, warnt das Plugin einmal je Sitzung. Für die Tagesarbeit gehört eine persönliche Anmeldung mit `pacht_arbeitsplatz` bzw. `pacht_verwaltung`. | Q / `qgis_plugin/kommunal_pacht/ui/controller.py`, `_konto_pruefen` |
| Als `akteur` setzt das Plugin den Anmeldenamen des Rechners (`pacht.bearbeiter`). Verlässlich ist nur `db_benutzer`, den die Datenbank setzt. | C / `pachtkern/db.py`, `sitzungsoptionen`; `pachtkern/schema/init/22_vorgang.sql` |

> [!CAUTION]
> Die Authentifizierungsdatenbank schützt das Passwort mit dem Master-Passwort von QGIS. Wer das Master-Passwort kennt oder es im Schlüsselbund des Betriebssystems ablegt, entsperrt sie. Den Zugang zur Datenbank beschränkt der Betrieb deshalb zusätzlich über das Netz (`pg_hba.conf`, Firewall) auf die Arbeitsplätze.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Vorgaben zu Passwortlänge, Wechsel und Sperre der persönlichen Anmeldungen des Plugins.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.3 Rollen und Rechte

### Rollen der Web-Anwendung

Die Rollen kommen aus dem Anmeldebereich der Kommune (Keycloak, Realm-Rollen). Die Anwendung prüft das Recht bei jedem Aufruf. Die einzige Quelle der Zuordnung ist W / `server/pachtserver/rechte.py`. Ein Test prüft die Tabelle (W / `server/tests/test_anmeldung.py`, `test_rechtematrix`).

| Rolle | Aufgabe in der Kommune (Beispiele) |
| --- | --- |
| `auskunft` | Bürgerbüro, Bauamt, Ortsvorsteher: Auskunft zu Flächen und Verträgen |
| `sachbearbeitung` | Liegenschafts- bzw. Pachtverwaltung |
| `aussendienst` | Bauhof, Feldbegehung |
| `fachadministration` | Leitung bzw. Schlüsselperson der Fachabteilung |
| `mandantenadministration` | IT-Koordination der Kommune |
| `pruefung` | Rechnungsprüfung, Datenschutzbeauftragte |

### Rechtematrix

| Recht | Bedeutung | Auskunft | Sachbearbeitung | Außendienst | Fachadministration | Mandantenadministration | Prüfung und Revision |
| --- | --- | :-: | :-: | :-: | :-: | :-: | :-: |
| `lesen` | Verträge, Pächter, Flächen, Dokumente, Aufgaben, Vorgänge und Statistik ansehen | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `bankverbindung_sehen` | IBAN und Kassenzeichen von Pächtern sehen | – | ✓ | – | ✓ | ✓ | ✓ |
| `bearbeiten` | Verträge, Pächter, Pachtflächen, Dokumente und Aufgaben anlegen und ändern | – | ✓ | – | ✓ | – | – |
| `drucken` | Lageplan, Kartenkopie, Vertragstext und Berichte erzeugen | – | ✓ | – | ✓ | – | – |
| `personendaten_exportieren` | Exporte mit personenbezogenen Daten: Pächter-Paket, GeoPackage-Sicherung, Listen mit Pächterangaben, Auskunft nach Art. 15 DSGVO | – | ✓ | – | ✓ | ✓ | – |
| `aussendienst` | Außendienst-Paket laden, Feststellungen erfassen, Aufgaben unterwegs erledigen | – | ✓ | ✓ | – | – | – |
| `endgueltig_loeschen` | Verträge, Pächter und Pachtflächen endgültig löschen | – | – | – | ✓ | – | – |
| `stammdaten_pflegen` | Stammdaten, Vorlagen, Textbausteine und Filtervorlagen pflegen | – | – | – | ✓ | – | – |
| `eigene_auswertungen` | eigene Auswertungen anlegen, auch als SQL (nur lesend) | – | – | – | ✓ | – | – |
| `importieren` | Excel-Import, Dokumentenordner verarbeiten | – | – | – | ✓ | – | – |
| `vorgaenge_pruefen` | Vorgangsjournal, Integritätsprüfung, Vorgangsauszüge, Zugriffsprotokoll | – | – | – | ✓ | ✓ | ✓ |
| `bestand_verwalten` | ALKIS-Import und Fortführung, GeoPackage-Sicherung wiederherstellen, Bestand ersetzen | – | – | – | – | ✓ | – |

Mehrere Rollen je Person sind möglich. Die Rechte addieren sich (W / `server/pachtserver/rechte.py`, `rechte_von`).

Ergänzende Regeln einzelner Themen:

| Thema | Regel | Beleg |
| --- | --- | --- |
| Vorgang | Die Sichten „komplett“ und „technisch“ enthalten ganze Datenbankzeilen. Sie gibt es nur mit `vorgaenge_pruefen`. | W / `server/pachtserver/main.py` |
| Außendienst-Paket laden | nur die zuständige Person und wer den Außendienst-Auftrag angelegt hat | W / `server/pachtserver/aussendienst.py`, `_beteiligt` |
| Außendienst: packen, widerrufen, erledigen | Beteiligte des Außendienst-Auftrags und Personen mit `bearbeiten`; andere Außendienstkräfte nicht | W / `server/pachtserver/aussendienst.py`, `_steuern_pruefen` |
| Außendienst: Erfassungen übertragen | nur aus eigenen Außendienst-Aufträgen; Verweise auf Verträge, Pachtflächen und Aufgaben außerhalb des Pakets entfernt der Server und vermerkt das | W / `server/pachtserver/aussendienst.py`, `_eigener_auftrag`, `_im_umfang` |
| Pächter-Paket: Ergebnis | ZIP der Pakete und Passwortliste nur für die Person, die die Hintergrundaufgabe gestartet hat | W / `server/pachtserver/paechter_paket.py`, `datei` |
| Server-Zwischenablage | Dateien anderer Personen liefern 404 | W / `server/pachtserver/zwischenablage.py` |
| Konten und Rollen | Konten und Rollen verwaltet die Mandantenadministration im Anmeldedienst (Keycloak), nicht in der Anwendung; ein eigenes Recht dafür gibt es in der API nicht. | W / `server/pachtserver/rechte.py`; Abschnitt 8.2 |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Festlegung, welche Personen in Keycloak Konten und Rollen des Anmeldebereichs einer Kommune verwalten dürfen, und wie diese Verwaltungsrechte vergeben werden.

### Grundsätze der Rollenvergabe

| Grundsatz | Regel |
| --- | --- |
| So wenig wie möglich | Jede Person erhält nur die Rollen für ihre Aufgabe. |
| Funktionstrennung | Wer Rollen vergibt (Mandantenadministration), bearbeitet keine Verträge. Wer bearbeitet, verwaltet keine Konten. Die Rolle Prüfung und Revision ändert nichts. Betrieb und Prüfung bleiben getrennt, auch in kleinen Kommunen. |
| Persönliche Konten | keine Sammelkonten; der Vorgang nennt die handelnde Person |
| Ausscheiden | Konto am letzten Arbeitstag deaktivieren, nicht löschen. So bleibt der Name im Vorgang zuordenbar. |
| Überprüfung | jährlich alle Konten und Rollen mit der Personalliste abgleichen; Vorlage in Kapitel 7 |

### Datenbankrollen

Der Kern legt drei abgestufte Gruppenrollen an. Jede enthält die vorige. Die Web-Anwendung ergänzt drei Rollen für ihre technischen Benutzer (C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql`; W / `server/pachtserver/migration.py`, `server/migrationen/0012_bestand_rolle.sql`, `0021_zugriffsprotokoll.sql`).

| Rolle | enthält | darf | darf nicht |
| --- | --- | --- | --- |
| Eigentümer des Schemas (z. B. `pacht_admin`) | – | besitzt die Schemas; Schemaänderung, Datenbank-Update, NAS-Import, Wiederherstellung aus GeoPackage und Excel-Import mit „Bestand ersetzen“ im Plugin; Protokolle abschalten und pflegen | – |
| `pacht_lesen` | – | alle Tabellen in `pacht` und `public` lesen; Funktionen ohne Eigentümerrechte ausführen | nichts ändern; `fn_vorgang_aktion` nicht ausführen |
| `pacht_arbeitsplatz` | `pacht_lesen` | Fachdaten lesen und schreiben, Sequenzen nutzen, alle Funktionen in `pacht` ausführen, ALKIS lesen, Zwischenspeicher `eigentuemer_cache` und `nutzungsarten_cache` auffrischen | Schema ändern; Verträge (`pacht.vertrag`) und Pächter (`pacht.partei`) löschen; `vorgang_aktion` ändern oder direkt schreiben; Vorgänge löschen; `fortfuehrung_historie` ändern (außer `vertrag_id`); `vertrag_loeschung` ändern; Kataloge `vorgang_aktionsart` und `ersteller` ändern; geschützte Einstellungen ändern |
| `pacht_verwaltung` | `pacht_arbeitsplatz` | zusätzlich geschützte Einstellungen der Stufe „verwaltung“, Kataloge `vorgang_aktionsart` und `ersteller`, SQL-Auswertungen anlegen und ändern, Verträge und Pächter endgültig löschen (entspricht dem Recht `endgueltig_loeschen` im Web) | Einstellungen der Stufe „eigentuemer“ |
| `pacht_bestand` (Web) | `pacht_verwaltung` | Tabellen in `pacht` leeren (`TRUNCATE`), Vorgänge im Pflegemodus schreiben und löschen, ALKIS-Tabellen `public.ax_*` ersetzen, geschützte Einstellungen der Stufe „verwaltung“ | Schema ändern; Einstellungen der Stufe „eigentuemer“ (die Wiederherstellung übernimmt `schema.*` und `vorgang.altbestand` nicht aus der Sicherung) |
| `pacht_protokoll` (Web) | – | Zugriffsprotokoll lesen und anfügen, `zugriff_bereinigen` ausführen | Zugriffsprotokoll ändern |
| `pacht_auswertung` (Web) | – | Tabellen in `pacht` und `public` lesen, ohne Bankdaten (`iban`, `sepa_mandat_ref`, `kassenzeichen_hkr`) und Dateiinhalte (`bytea`); Funktionen in `pacht` ohne Eigentümerrechte ausführen | schreiben; Bankdaten und Dateiinhalte lesen |

Die Rechte gelten auch für später angelegte Tabellen (`ALTER DEFAULT PRIVILEGES`). Funktionen im Schema `pacht` sind nicht für `PUBLIC` ausführbar. Das Skript `09_rechte_arbeitsplatz.sql` setzt die Rechte am Ende jedes Datenbank-Updates und nach jeder Migration der Web-Anwendung neu (C / `pachtkern/schema/aktualisieren.py`; W / `server/pachtserver/migration.py`, `_rechte_erneuern`). Dabei erhält `pacht_lesen` auch `USAGE` auf das Schema `pacht_migration` und Leserecht auf `pacht_migration.angewendet`, aber keine Schemarechte. So lesen auch Anmeldungen nur mit `pacht_lesen` den Stand der Migrationen, etwa für die Erkennung einer Datenbank der Web-Anwendung im Plugin.

> [!IMPORTANT]
> „Nur lesen“ im Plugin heißt: Anmeldung nur in `pacht_lesen`. Die Einstellung `plugin.modus = nur_lesen` steuert nur die Oberfläche und die Sitzungen des Plugins (`default_transaction_read_only`). Sie ist keine Sicherheitsgrenze (Q / `qgis_plugin/kommunal_pacht/core/parallelbetrieb.py`).

### Technische Konten

Technische Konten sind keine Personen. Ihre Passwörter liegen in `geheim/` bzw. im Tresor (Abschnitt 8.8).

| Konto | Wofür | Datenbankrollen und Rechte | Beleg |
| --- | --- | --- | --- |
| `pacht_admin` | Eigentümer des Schemas: Einrichtung, Migrationen, Datenbanksicherung | alle; nur in den Diensten `einrichtung` und `sicherung`, nie in API oder Worker | W / `deploy/betrieb/docker-compose.yml` |
| `pacht_app` | API und Worker in der Steuerdatenbank | `SELECT` auf `mandant`; für Kommunen ohne eigenen Benutzer zusätzlich `pacht_arbeitsplatz`, `pacht_verwaltung`, `pacht_protokoll` | W / `server/pachtserver/verwaltung.py`, `migration.py` |
| `pacht_app_<kennung>` | API und Worker in der Datenbank einer Kommune; Bindestriche der Kennung werden im Namen zu `_` | `pacht_arbeitsplatz`, `pacht_verwaltung`, `pacht_protokoll`; `CONNECT` nur auf diese Datenbank; Passwort abgeleitet (Abschnitt 8.8) | W / `server/pachtserver/verwaltung.py`, `mandant_anlegen` |
| `pacht_auswertung_login` | frei geschriebenes SQL eigener Auswertungen (nur API) | `pacht_auswertung`; jede Transaktion schreibgeschützt (`default_transaction_read_only = on`), Zeitlimit 30 Sekunden | W / `server/pachtserver/verwaltung.py`, `app_benutzer_einrichten` |
| `pacht_bestand_login` | Worker bei Bestandsaufgaben: GeoPackage-Sicherung einspielen, ALKIS-Import, ersetzende Importe | `pacht_bestand`; nur Hintergrundaufgaben mit Recht `bestand_verwalten`; die API kennt den Zugang nicht | W / `server/migrationen/0012_bestand_rolle.sql`, `server/pachtserver/worker.py` |
| `keycloak` | Keycloak in seiner Datenbank | nur diese Datenbank | W / `deploy/betrieb/docker-compose.yml` |
| Administratorkonten im Anmeldebereich `master` | Verwaltung von Keycloak | persönlich, mit Zwei-Faktor-Anmeldung | Abschnitt 8.2 |

`pacht_auswertung_login` und `pacht_bestand_login` sind je Server einmal vorhanden und erhalten `CONNECT` auf die Datenbank jeder Kommune (W / `server/pachtserver/verwaltung.py`).

### Geschützte Einstellungen

Einige Schlüssel in `pacht.einstellung` steuern Dateipfade, Schutzmechanismen oder das Schema. Ein Trigger lässt ihre Änderung nur bestimmten Rollen zu (C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql`, `fn_einstellung_stufe`, `fn_rolle_erlaubt`, `trg_einstellung_schutz`).

| Stufe | Schlüssel | Wer ändern darf |
| --- | --- | --- |
| verwaltung | `dokument.ablage`, `dokument.ablage_pfad`, `dokument.sonstige.endungen`, `dokument.sonstige.max_mb`, `plugin.modus`, `vertragstext.bearbeitung`, `lageplan.logo`, `datenschutz.pseudonymisieren_jahre` | `pacht_verwaltung`, `pacht_bestand`, Eigentümer des Schemas |
| eigentuemer | `schema.*`, `vorgang.altbestand` | nur Eigentümer des Schemas |
| keine | alle übrigen Schlüssel | jede Rolle mit Schreibrecht |

Maßgeblich ist der angemeldete Benutzer (`session_user`). Wer einen Wert unverändert speichert, wird nicht abgewiesen. Lehnt die Datenbank eine Änderung ab, zeigt der Stammdaten-Dialog des Plugins eine verständliche Meldung (Q / `qgis_plugin/kommunal_pacht/ui/stammdaten_dialog.py`, `rechtefehler_melden`).

Die Web-Anwendung lässt zusätzlich einige Dateiendungen nie zu, auch wenn sie in `dokument.sonstige.endungen` stehen (Abschnitt 8.7).

### Mandantentrennung

Jede Kommune hat eine eigene Datenbank. Die Steuerdatenbank verzeichnet die Kommunen und enthält keine Passwörter (W / `server/pachtserver/mandanten.py`). Die Mandantenwahl je Anfrage beschreibt Kapitel 4, Abschnitt 4.2.

| Schutz | Regel | Beleg |
| --- | --- | --- |
| Kennung | nur `^[a-z0-9][a-z0-9-]{1,40}$`; unbekannte Kennung ergibt 404 | W / `server/pachtserver/mandanten.py`, `main.py` |
| Eigener Datenbankbenutzer | `pacht_app_<kennung>` je Kommune. Ein Fehler in der Mandantenwahl oder ein bekannt gewordenes Passwort öffnet so nur eine Kommune. | W / `server/pachtserver/mandanten.py` |
| `CONNECT` | `mandant-anlegen --connect-einschraenken` entzieht `PUBLIC` das Recht `CONNECT` auf die Datenbank. Ohne die Option warnt der Befehl. QGIS-Arbeitsplätze werden danach einzeln freigegeben. Das Helm-Chart schränkt ein, solange `connectEinschraenken` nicht `false` ist. | W / `server/pachtserver/verwaltung.py`; `deploy/helm/pachtverwaltung/templates/einrichtung.yaml` |
| Anmeldebereich | Ein Anmeldebereich gehört genau einer Kommune. Ein eindeutiger Index auf `coalesce(anmeldebereich, kennung)` verhindert Doppelungen. `mandant-anlegen` verweigert einen schon vergebenen Anmeldebereich. | W / `server/pachtserver/mandanten.py`, `STEUER_INDEX`; `verwaltung.py` |
| Doppelt genutzter Anmeldebereich | Nutzen trotzdem mehrere Kommunen einen Anmeldebereich, darf sich nur die Kommune anmelden, deren Kennung wie der Anmeldebereich heißt. Alle anderen erhalten 503. Die Ausnahme `anmeldebereich_mitnutzen` gilt nur in den Umgebungen `entwicklung` und `test`. | W / `server/pachtserver/mandanten.py`, `bereich_eindeutig`; `main.py` |
| Aussteller des Tokens | Das Token muss aus dem Anmeldebereich der angefragten Kommune stammen (Abschnitt 8.2). | W / `server/pachtserver/anmeldung.py` |
| Verbindungspool | ein Pool je Kommune | W / `server/pachtserver/mandanten.py` |
| Hintergrundaufgaben | Einstellungen der Kommune kommen nie aus den Parametern einer Hintergrundaufgabe; Parameter werden nach Name und Typ geprüft | W / `server/pachtserver/auftraege.py`, `parameter_pruefen` |
| Warnung im Betrieb | Nutzt eine Kommune noch den gemeinsamen Benutzer, schreibt die API beim ersten Verbinden eine Warnung ins Protokoll. | W / `server/pachtserver/mandanten.py`, `pool` |

### Persönliche Anmeldungen

Für das Plugin legt die Administration je Person eine persönliche Anmeldung in genau einer der Gruppenrollen an: `pacht_lesen`, `pacht_arbeitsplatz` oder `pacht_verwaltung`. Den Befehl dazu beschreibt Kapitel 7. Die Anmeldung ist persönlich, damit `db_benutzer` im Vorgang die handelnde Person nennt (C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql`).

Ein direkter Zugang von Arbeitsplätzen (QGIS, Excel) zu einer Datenbank der Web-Anwendung ist nicht vorgesehen. Wird er doch gebraucht, richtet ihn der Betrieb bewusst ein: mit einem eigenen Port, der nur im Verwaltungsnetz erreichbar ist, und eigenen Anmeldenamen. Er gibt `CONNECT` einzeln frei (Kapitel 7, Abschnitt 7.4) und dokumentiert den Zugang.

### Tests der Rechte

| Test | Prüft | Beleg |
| --- | --- | --- |
| Rollen und Protokolle mit echten Anmeldungen | Schalter `pacht.vorgang = 'aus'` am Arbeitsplatz ohne Wirkung, beim Eigentümer des Schemas wirksam; `db_benutzer` gesetzt; kein `INSERT`, `UPDATE`, `DELETE` auf `vorgang_aktion`; Pflegemodus am Arbeitsplatz wirkungslos; früherer Zeitpunkt vom Arbeitsplatz ignoriert; Historie und Löschprotokoll nur anfügen; keine Funktion für `PUBLIC`; Prüfkette und Anker; Bankverbindung und Kontakt nur als „geändert“, Bereinigung älterer Einträge mit gültiger Kette; `pacht_lesen` liest, ändert nichts, schreibt keine Vorgänge; geschützte Einstellungen und Kataloge nur für `pacht_verwaltung`; `schema.*` auch für sie gesperrt; SQL-Auswertungen nur Verwaltung, Ausführung als `pacht_lesen`; Verträge und Pächter löscht nur die Verwaltung, die Kaskade nimmt die abhängigen Zeilen mit; Mehrfach-Anweisung scheitert; Dateinamen mit Pfad abgewiesen | C / `tests/db_protokoll.py` (läuft in `make schema-test` und in der CI) |
| Rechte eines Arbeitsplatzes im Plugin | temporärer Benutzer in `pacht_arbeitsplatz` hat nur Datenrechte | Q / `tests/test_db_workflows.py`, `test_14_arbeitsplatz_nur_datenrechte…` |
| Token und Rechtematrix | gültige und ungültige Token, Token-Art, Drosselung des Schlüsselabrufs, eindeutiger Anmeldebereich, fremde Rollen ignoriert, Matrix | W / `server/tests/test_anmeldung.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.4 Verschlüsselung

### Übersicht

| Strecke oder Daten | Verfahren | Beleg |
| --- | --- | --- |
| Browser und Tablet → nginx | TLS 1.2 und 1.3 | W / `deploy/betrieb/nginx-tls.conf` |
| Ingress → nginx (Kubernetes) | TLS endet am Ingress-Controller; danach HTTP im Cluster | W / `deploy/helm/pachtverwaltung/templates/web-konfiguration.yaml` |
| API, Worker, Einrichtung → Datenbanken | TLS mit `verify-full` gegen eigene CA | W / `deploy/betrieb/docker-compose.yml`, `server/pachtserver/mandanten.py` |
| nginx → API, nginx → Keycloak, API → Keycloak, Prometheus → API | HTTP im internen Netz | W / `deploy/betrieb/nginx-tls.conf`, `docker-compose.yml` |
| Keycloak → seine Datenbank | ohne TLS-Einstellung, nur im internen Netz `keycloak_daten` | W / `deploy/betrieb/docker-compose.yml` |
| Worker → Mailserver | SSL oder STARTTLS je nach Einstellung der Kommune; sonst unverschlüsselt | W / `server/pachtserver/paechter_paket.py`, `_senden` |
| Plugin → Datenbank | siehe „TLS zur Datenbank“ | C / `pachtkern/db.py` |
| Pächter-Paket | AES-256-CTR mit HMAC-SHA256, Schlüssel aus Passwort (PBKDF2) | C / `pachtkern/paket_krypto.py` |
| Außendienst-Paket auf dem Tablet | AES-GCM 256 Bit, Schlüssel mit PIN (PBKDF2) oder nicht exportierbar | W / `client/src/aussendienst/speicher.ts` |
| Passwörter der Datenbankbenutzer je Kommune | abgeleitet mit HMAC-SHA256 | Abschnitt 8.8 |
| Datenbankkonten | gespeichert als SCRAM-SHA-256 | W / `deploy/betrieb/docker-compose.yml` |

### TLS nach außen

| Einstellung | Wert | Beleg |
| --- | --- | --- |
| Protokolle | TLS 1.2 und TLS 1.3 | W / `deploy/betrieb/nginx-tls.conf` |
| Verschlüsselungsverfahren | `ECDHE-ECDSA-AES128-GCM-SHA256`, `ECDHE-RSA-AES128-GCM-SHA256`, `ECDHE-ECDSA-AES256-GCM-SHA384`, `ECDHE-RSA-AES256-GCM-SHA384`, `ECDHE-ECDSA-CHACHA20-POLY1305`, `ECDHE-RSA-CHACHA20-POLY1305` (Mozilla „intermediate“) | `nginx-tls.conf` |
| Sitzungen | Sitzungs-Cache 10 MB, 1 Tag; Session-Tickets aus | `nginx-tls.conf` |
| HTTP | Port 80 nur für ACME-Prüfungen und Weiterleitung auf HTTPS (301) | `nginx-tls.conf` |
| HSTS | `max-age=31536000`, ohne `includeSubDomains` | W / `client/nginx-sicherheit.conf` |
| Zertifikat | eigenes Zertifikat mit vollständiger Kette oder Let's Encrypt über ACME. nginx lädt es spätestens alle 6 Stunden neu. Schlüssel und Zertifikat liegen mit Rechten `0640` in einem Verzeichnis mit `0750`. | W / `deploy/betrieb/docker-compose.yml`, `acme-haken.sh`, `geheimnisse.sh` |
| Vorläufiges Zertifikat | `geheimnisse.sh selbstsigniert`: EC P-256, 30 Tage, nur bis das echte vorliegt | W / `deploy/betrieb/geheimnisse.sh` |
| Ablaufwarnung | `geheimnisse.sh pruefen` warnt, wenn das Zertifikat in weniger als 14 Tagen abläuft | W / `deploy/betrieb/geheimnisse.sh` |

Einrichtung und Erneuerung der Zertifikate als Ablauf stehen in Kapitel 7.

Tablets brauchen HTTPS mit gültigem Zertifikat. Ohne sichere Verbindung bieten die Browser weder Installation noch Standort an.

### TLS zur Datenbank

| Verbindung | Regel | Beleg |
| --- | --- | --- |
| Datenbankserver (Compose) | `ssl=on`, mindestens TLS 1.2, Passwörter als SCRAM-SHA-256 | W / `deploy/betrieb/docker-compose.yml` |
| Zugang über das Netz | `hostssl … scram-sha-256`; Verbindungen ohne TLS werden abgewiesen (`hostnossl … reject`) | W / `deploy/betrieb/postgres/pg_hba.conf` |
| Zugang im Container | über den Socket ohne Passwort (`local … trust`), nur für Start, Einrichtung und Wartung mit `docker compose exec` | W / `deploy/betrieb/postgres/pg_hba.conf` |
| Zertifikat des Servers | eigene CA (EC P-256, 10 Jahre); Serverzertifikat EC P-256, 825 Tage, Namen `db` und `localhost`, Zweck `serverAuth` | W / `deploy/betrieb/geheimnisse.sh` |
| Datenbanken der Kommunen | `PACHT_DB_SSLMODE` und `PACHT_DB_SSLROOTCERT`; je Kommune überschreibbar mit `db_sslmode` und `db_sslrootcert` in den Einstellungen der Steuerdatenbank | W / `server/pachtserver/mandanten.py`, `Mandant.config` |
| Steuerdatenbank | `sslmode` und `sslrootcert` in `PACHT_STEUER_DSN` | W / `deploy/betrieb/docker-compose.yml` |
| Verwaltung und Migration | dieselbe Vorgabe `PACHT_DB_SSLMODE`; sonst die libpq-Vorgabe | W / `server/pachtserver/mandanten.py`, `tls_vorgabe` |
| Ohne Angabe | Vorgabe von libpq (`prefer`, ohne Zertifikatsprüfung) | C / `pachtkern/db.py`, `DbConfig` |
| Warnung | Im Betrieb ohne `verify-ca` oder `verify-full` schreibt die API eine Warnung ins Protokoll. | W / `server/pachtserver/mandanten.py`, `pool` |
| Helm-Chart | Vorgabe `sslmode: verify-full`; CA als Secret-Schlüssel `db_ca.pem` | W / `deploy/helm/pachtverwaltung/values.yaml`, `templates/_helpers.tpl` |
| Plugin | Der Verbindungsdialog stellt `sslmode` und ein CA-Zertifikat ein (Profil: `kommunal_pacht/db_sslmode`, `kommunal_pacht/db_sslrootcert`). Ohne Angabe gilt für entfernte Server `require`, für den lokalen Container die Vorgabe von libpq. Fachdienste (psycopg2) und Layer (`QgsDataSourceUri`) nutzen dieselbe Stufe. Das CA-Zertifikat übernimmt das Plugin zusätzlich in den Zertifikatsspeicher von QGIS, aus dem die Layer bei `verify-ca` und `verify-full` prüfen. Ohne Profilwerte gelten `POSTGRES_SSLMODE` und `POSTGRES_SSLROOTCERT`. | C / `pachtkern/db.py`; Q / `qgis_plugin/kommunal_pacht/core/db.py`, `verbindung_setzen` |

Die Demo-Umgebung läuft ohne TLS.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verbindliche Vorgabe für TLS zwischen Plugin-Arbeitsplatz und Datenbank des Plugins.

### Pächter-Paket

Das Pächter-Paket enthält die Daten eines Pächters als eine verschlüsselte HTML-Datei. Der Browser entschlüsselt sie mit Bordmitteln (WebCrypto).

| Thema | Regel | Beleg |
| --- | --- | --- |
| Schlüssel | PBKDF2-HMAC-SHA256 aus dem Passwort, Salz 16 Byte, 600.000 Runden (ältere Pakete nennen ihre Zahl in der Hülle), 64 Byte: 32 für AES-256, 32 für HMAC-SHA256 | C / `pachtkern/paket_krypto.py` |
| Verschlüsselung | AES-256-CTR; Zählerblock aus 8 Byte Zufall und 8 Byte Zähler | C / `pachtkern/paket_krypto.py` |
| Echtheit | HMAC-SHA256 über Salz, IV und Geheimtext (Encrypt-then-MAC); Vergleich in konstanter Zeit | C / `pachtkern/paket_krypto.py` |
| Formatkennung | `PP1-AES256CTR-HMACSHA256-PBKDF2` | C / `pachtkern/paket_krypto.py` |
| AES ohne `cryptography` | reine Python-Umsetzung; vor der ersten Verschlüsselung Selbsttest am Testvektor NIST SP 800-38A F.5.5 (CTR-AES256), bei Abweichung kein Paket | C / `pachtkern/paket_krypto.py`, `_selbsttest` |
| Klartext in der Datei | nur Format, Salz, IV, Rundenzahl und MAC; Name, Gemeinde und Stand stehen nur im verschlüsselten Teil. Seitentitel vor dem Entsperren „Pachtdaten“ | C / `pachtkern/paechter_paket.py`, `html` |
| Dateiname | `Pachtdaten_<Pächter-Nr.>_<Datum>.html` (ohne Pächter-Nr. `P<interne Nummer>`), kein Name | C / `pachtkern/paechter_paket.py`, `dateiname` |
| Dokumente im Browser | direkt angezeigt nur PDF, PNG und JPEG; alle anderen Arten nur zum Speichern (`application/octet-stream`) | C / `pachtkern/paechter_paket.py`, `MIME_ANZEIGEN`; `pachtkern/web/paechter_paket.html` |
| Content-Security-Policy | `<meta>` in der Datei: keine Verbindungen außer Kacheln von `sgx.geodatenzentrum.de`, keine fremden Skripte, keine Formularziele | C / `pachtkern/web/paechter_paket.html` |
| Einbetten | Daten in einem Durchgang in die Vorlage gesetzt; JSON mit `\u003c`, `\u003e`, `\u0026` | C / `pachtkern/paechter_paket.py`, `_einsetzen`, `_json_im_skript` |
| Passwortregel | mindestens 14 Zeichen, mindestens 5 verschiedene Zeichen | C / `pachtkern/paechter_paket.py`, `passwort_pruefen` |
| Erzeugtes Passwort | 3 Gruppen zu 4 Zeichen aus 56 gut lesbaren Zeichen (rund 70 Bit), mit `secrets` | C / `pachtkern/paechter_paket.py`, `passwort_erzeugen` |
| Web: Passwörter | je Pächter zufällig oder ein gemeinsames. Ein gemeinsames Passwort entfernt der Worker nach dem Lauf aus den Parametern. Passwörter stehen nie im Ergebnis der Hintergrundaufgabe. | W / `server/pachtserver/paechter_paket.py` |
| Plugin: Passwortliste | eigene CSV-Datei an einem eigenen Ablageort; liegt er im Zielordner der Pakete (oder umgekehrt), erzeugt das Plugin nichts. Unter Linux und macOS nur für den eigenen Benutzer lesbar (Modus 600) | Q / `qgis_plugin/kommunal_pacht/ui/paechter_paket_dialog.py` |
| Web: Passwortliste | eigene CSV-Datei, getrennt vom ZIP der Pakete, nur für die beauftragende Person; lässt sich nur einmal herunterladen und wird danach aus der Server-Zwischenablage gelöscht, sonst nach 7 Tagen | W / `server/pachtserver/paechter_paket.py`, `datei` |
| Web: E-Mail | Paket als Anhang an die hinterlegte Adresse, ohne Passwort; höchstens 20 MB (`PACHT_MAIL_MAX_MB`) | W / `server/pachtserver/paechter_paket.py` |
| Web: Adresse im Protokoll | im Vorgang des Pächters vollständig, im Ergebnis der Hintergrundaufgabe maskiert | W / `server/pachtserver/paechter_paket.py`, `_maskiert` |

Den Inhalt des Pakets beschreibt Abschnitt 8.10.

### Außendienst-Pakete

Ein Außendienst-Paket enthält die Daten eines Außendienst-Auftrags für die Arbeit ohne Netz. Es liegt im Browser-Speicher (IndexedDB `pacht-aussendienst`) der installierten App (W / `client/src/aussendienst/speicher.ts`).

| Thema | Regel | Beleg |
| --- | --- | --- |
| Verschlüsselung auf dem Gerät | jeder Teil einzeln mit AES-GCM, 256 Bit, eigener IV je Teil; Erfassungen und Fotos mit demselben Schlüssel | W / `client/src/aussendienst/speicher.ts` |
| Schutzart „pin“ (ohne Geräteverwaltung, Vorgabe) | Paketschlüssel mit einem Schlüssel aus der PIN verpackt (`wrapKey`); PBKDF2 mit SHA-256, 310.000 Durchläufe, Salz 16 Byte. Die PIN wird nirgends gespeichert. | W / `client/src/aussendienst/speicher.ts` |
| PIN-Regeln | nur Ziffern; Mindestlänge je Kommune 6 bis 20, Vorgabe 12; keine Folgen aus einer Ziffer, keine auf- oder absteigenden Folgen | W / `client/src/aussendienst/speicher.ts`, `pinPruefen`; `server/pachtserver/aussendienst.py`, `GRENZEN` |
| Fehlversuche | nach 5 falschen PINs löscht die App das Paket mit allen Erfassungen | W / `client/src/aussendienst/speicher.ts`, `MAX_FEHLVERSUCHE` |
| Schutzart „mdm“ (mit Geräteverwaltung) | keine PIN; Schlüssel als nicht exportierbarer `CryptoKey` im Speicher der App. Die Geräteverwaltung muss Verschlüsselung und Gerätesperre erzwingen. | W / `client/src/aussendienst/speicher.ts` |
| Gültigkeit | Vorgabe 14 Tage, einstellbar 1 bis 90 | W / `server/pachtserver/aussendienst.py`, `GRENZEN` |
| Ablauf | Server und Gerät löschen abgelaufene Pakete. Nicht übertragene Erfassungen bleiben höchstens 30 Tage für den Abgleich. | W / `client/src/aussendienst/speicher.ts` |
| Widerruf | Der Server meldet widerrufene und unbekannte Pakete als widerrufen; das Gerät löscht sie beim nächsten Kontakt. | W / `server/pachtserver/aussendienst.py` |
| Ein Gerät | Ein Paket kommt auf genau ein Gerät. Danach löscht der Server seine Blöcke; ein zweites Herunterladen ergibt 409. | W / `server/pachtserver/aussendienst.py`, `erhalten` |
| Auf dem Server | Bis zum Herunterladen liegt das Paket in Blöcken in `pacht.aussendienst_paket_block`, je Block mit AES-256-GCM verschlüsselt. Der Schlüssel ist `HMAC-SHA256(mandanten_schluessel, "pacht-aussendienst:" + Datenbank + ":" + Paket)` und liegt nicht in der Datenbank; Datenbank und Sicherungen enthalten die Pakete also nur verschlüsselt. Der Server entschlüsselt beim Herunterladen. Fehlt `PACHT_MANDANTEN_SCHLUESSEL`, bleiben die Blöcke mit einer Warnung im Betriebsprotokoll unverschlüsselt. | W / `server/pachtserver/aussendienst.py`, `_blockschluessel` |
| Fotos | auf dem Gerät verkleinert (Vorgabe 2.048 px) und neu gespeichert; eingebettete EXIF-Angaben (GPS, Gerät) fallen weg | W / `client/src/aussendienst/Erfassen.tsx` |
| Nicht auf dem Gerät | Anmeldedaten und Kartenkacheln außerhalb der Pakete; der Service Worker hält nur die App-Hülle vor | W / `client/public/sw.js` |

> [!CAUTION]
> Die Löschung nach 5 Fehlversuchen wirkt nur in der App. Wer den Speicher des Geräts kopiert (entsperrtes oder unverschlüsseltes Gerät, Gerätesicherung), kann die PIN offline durchprobieren. 6 Ziffern sind in Minuten gefunden. 12 Ziffern dauern auch mit spezieller Hardware Jahrzehnte. Deshalb gilt: Tablets über eine Geräteverwaltung mit erzwungener Verschlüsselung und Gerätesperre betreiben. Ohne Geräteverwaltung die PIN-Länge nicht unter 12 setzen und die Geräte mit Gerätesperre und eingeschalteter Verschlüsselung ausgeben.

### Ruhende Daten

| Daten | Schutz | Beleg |
| --- | --- | --- |
| Datenbanken auf dem Server | keine Verschlüsselung in der Datenbank; Datenträger des Servers verschlüsselt (Härtung des Betriebssystems, Abschnitt 8.6) | W / `deploy/betrieb/docker-compose.yml` |
| Datenbanksicherungen am Server | nicht verschlüsselt; Verzeichnis `0700`, Dateien mit `umask 077`, SHA-256-Prüfsummen; außer Haus zusätzlich verschlüsseln (Kapitel 7) | W / `deploy/betrieb/sichern.sh`, `sichern-im-container.sh` |
| Dokumente im Dateisystem der Kommune | Schutz durch die Ablage der Kommune | – |
| Geheimnisse in `geheim/` | Dateirechte (Abschnitt 8.8) | W / `deploy/betrieb/geheimnisse.sh` |
| Passwort des Plugins | Authentifizierungsdatenbank von QGIS, verschlüsselt mit dem Master-Passwort | Q / `qgis_plugin/kommunal_pacht/core/db.py` |
| Server-Zwischenablage der Web-Anwendung | unverschlüsselt in `pacht_job.datei`, nach 7 Tagen gelöscht | W / `server/pachtserver/vertragsscan.py`, `aufraeumen` |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Konzept zur Verschlüsselung ruhender Daten (Datenbank, Dateiablage, Datenbanksicherungen am Server) mit Verfahren, Schlüsselverwaltung und Zuständigkeit; Kryptokonzept.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.5 Netz und Schnittstellen

### Exposition

| Dienst | Erreichbar von | Port im Container | Beleg |
| --- | --- | --- | --- |
| `web` (nginx) | außen: einziger veröffentlichter Dienst; HTTPS auf 443, HTTP auf 80 | 8443, 8080 | W / `deploy/betrieb/docker-compose.yml` |
| `api` | nginx und Prometheus im Netz `mitte` | 8000 | W / `deploy/betrieb/docker-compose.yml` |
| `worker` | nimmt nichts an | – | W / `deploy/betrieb/docker-compose.yml` |
| `keycloak` | nginx (`/auth/`) und API im Netz `mitte` | 8080 | W / `deploy/betrieb/docker-compose.yml` |
| `db` | nur Netz `daten`, kein veröffentlichter Port | 5432 | W / `deploy/betrieb/docker-compose.yml` |
| `keycloak-db` | nur Netz `keycloak_daten` | 5432 | W / `deploy/betrieb/docker-compose.yml` |
| Datenbank des Plugins | Arbeitsplätze mit QGIS; über `pg_hba.conf` und Firewall auf diese beschränken | 5432 | – |

Die veröffentlichte Adresse legt `PACHT_ADRESSE` fest (Vorgabe alle Adressen).

### Netze (Docker Compose)

| Netz | Dienste | Weg nach außen | Beleg |
| --- | --- | --- | --- |
| `mitte` | `web`, `api`, `worker`, `keycloak`, `certbot` | ja: Kartendienste, Mailserver der Kommune, ACME | W / `deploy/betrieb/docker-compose.yml` |
| `daten` | `db`, `einrichtung`, `api`, `worker`, `sicherung` | nein (`internal: true`) | W / `deploy/betrieb/docker-compose.yml` |
| `keycloak_daten` | `keycloak-db`, `keycloak`, `sicherung` | nein (`internal: true`) | W / `deploy/betrieb/docker-compose.yml` |

### NetworkPolicies (Kubernetes)

Das Helm-Chart legt NetworkPolicies an (Vorgabe `networkPolicy.enabled: true`). Ohne Angabe der Ziele für Datenbank und Keycloak bricht die Installation ab (W / `deploy/helm/pachtverwaltung/templates/networkpolicy.yaml`).

| Komponente | Eingehend | Ausgehend |
| --- | --- | --- |
| `web` | nur vom Ingress-Controller (Vorgabe Namespace `ingress-nginx`), Port 8080 | API Port 8000, DNS; Keycloak nur bei `keycloak.ueberWeb` |
| `api` | von `web` und den Peers in `networkPolicy.prometheus` (Vorgabe: niemand), Port 8000 | DNS, Datenbank, Keycloak, Einträge in `networkPolicy.ausgehend` |
| `worker` | nichts | DNS, Datenbank, Einträge in `networkPolicy.ausgehend` |
| `einrichtung` | nichts | DNS, Datenbank; die Policy besteht nur während der Einrichtung |

Die Vorgabe für `networkPolicy.ausgehend` erlaubt nur TCP 443 zu Adressen außerhalb von `10.0.0.0/8`, `172.16.0.0/12` und `192.168.0.0/16` (W / `deploy/helm/pachtverwaltung/values.yaml`). Einen Mailserver, einen Virenscanner oder interne Kartendienste ergänzt der Betrieb dort.

### Verwaltungszugang

| Zugang | Regel | Beleg |
| --- | --- | --- |
| Verwaltungsoberfläche von Keycloak | Compose: nur aus den Netzen in `nginx-verwaltung.conf`; Helm: über die Anwendung immer 403 | Abschnitt 8.2 |
| Betriebskennzahlen `/metrics` | nginx liefert für `/metrics` immer 404. Ist `PACHT_KENNZAHLEN_TOKEN` gesetzt, verlangt die API zusätzlich dieses Bearer-Token (Vergleich in konstanter Zeit). Ohne Token schützt nur das interne Netz. | W / `client/nginx-orte.conf`; `server/pachtserver/kennzahlen.py`, `zugelassen` |
| SSH | nur aus dem Verwaltungsnetz (Abschnitt 8.6) | – |

### Sicherheits-Header

nginx setzt die Header auf Server-Ebene und in jedem `location`-Block mit eigenen Headern (W / `client/nginx-sicherheit.conf`, `client/nginx-orte.conf`).

| Header | Wert |
| --- | --- |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; connect-src 'self' https:; font-src 'self' data:; worker-src 'self' blob:; frame-src 'self' blob:; object-src 'self' blob:; manifest-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | `geolocation=(self), camera=(self), microphone=(), payment=(), usb=(), interest-cohort=()` |
| `X-Frame-Options` | `SAMEORIGIN` |
| `Strict-Transport-Security` | `max-age=31536000` |
| Server-Version | `server_tokens off` |

| Besonderheit | Regel | Beleg |
| --- | --- | --- |
| CSP: Bilder und Verbindungen zu `https:` | Hintergrundkarten werden je Kommune eingetragen; die Karte lädt deren Bilder und Capabilities im Browser. | W / `client/nginx-sicherheit.conf` |
| CSP: `blob:` | Vorschauen von PDFs und Bildern | W / `client/nginx-sicherheit.conf` |
| `/auth/` | behält die CSP von Keycloak; nginx setzt nur `nosniff`, `Referrer-Policy` und HSTS | W / `client/nginx-orte.conf` |
| Dokumente aus der API | eigene CSP `sandbox; default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'`, `nosniff`, `Cache-Control: private, no-store` | W / `server/pachtserver/dokumente.py`, `inhalt` |
| Dateien aus der API | `nosniff`, `Cache-Control: private, no-store` | W / `server/pachtserver/main.py`, `_datei` |
| `sw.js`, `index.html`, Manifest | `Cache-Control: no-cache`, damit Updates ankommen | W / `client/nginx-orte.conf` |

Der Oberflächentest der Karte schlägt bei einem Verstoß gegen die CSP fehl (W / `client/e2e/test_karte.py`). Weil die CSP `eval` blockiert, warten die Oberflächentests mit eigener Hilfsfunktion statt `wait_for_function` (W / `client/e2e/warten.py`).

### Anfragelimits und Größen

| Grenze | Wert | Beleg |
| --- | --- | --- |
| Anfragen an `/api/` je Adresse | 50 je Sekunde, Spitze 400 | W / `client/nginx-grenzen.conf`, `nginx-orte.conf` |
| Anfragen an `/auth/` je Adresse | 10 je Sekunde, Spitze 60 | W / `client/nginx-grenzen.conf`, `nginx-orte.conf` |
| Gleichzeitige Verbindungen je Adresse | 100 | W / `client/nginx-orte.conf` |
| Antwort bei Überschreitung | 429 | W / `client/nginx-grenzen.conf` |
| Rumpf einer Anfrage an `/api/` | 512 MB in nginx; ohne Pufferung an die API | W / `client/nginx-orte.conf` |
| Zeitlimit an die API | 120 Sekunden | W / `client/nginx-orte.conf` |
| Dokument und Vertragsscan | harte Obergrenze 100 MB (`PACHT_DOKUMENT_MAX_MB`), gelesen vor Beginn der Transaktion; danach die Grenze der Kommune `dokument.sonstige.max_mb` (Vorgabe 25 MB) | W / `server/pachtserver/rumpf.py`; C / `pachtkern/dokumente.py` |
| ZIP eines Dokumentenordners | harte Obergrenze 1.000 MB (`PACHT_ORDNER_ZIP_MAX_MB`); danach das 20-Fache der Dokumentgrenze, mindestens 200 MB | W / `server/pachtserver/rumpf.py`, `main.py` |
| Ingress (Kubernetes) | `proxy-body-size 512m`, Zeitlimit 120 Sekunden | W / `deploy/helm/pachtverwaltung/values.yaml` |

Die Grenze zählt die tatsächlich empfangenen Bytes. Chunked Encoding umgeht sie nicht. Ein übergroßer Upload belegt keine Datenbankverbindung (W / `server/pachtserver/rumpf.py`).

Die Limits sind großzügig, weil die Karte viele Kacheln auf einmal lädt und im Rathaus oft alle Arbeitsplätze hinter einer Adresse stehen. Sie richten sich gegen Massenanfragen. Hinter einem vorgeschalteten Proxy übernimmt nginx die Browser-Adresse aus `X-Forwarded-For` nur von vertrauten Proxies (Helm: `web.vertrauteProxies`, W / `deploy/helm/pachtverwaltung/templates/web-konfiguration.yaml`).

### Öffentliche Endpunkte

| Endpunkt | Regel | Beleg |
| --- | --- | --- |
| `/docs`, `/redoc`, `/openapi.json` | nur in den Umgebungen `entwicklung` und `test` | W / `server/pachtserver/main.py` |
| `/api/gesundheit` | im Betrieb nur `{"status": "ok"}`, ohne Version | W / `server/pachtserver/main.py` |
| `/api/bereit` | ohne Einzelheiten des Fehlers; Host und Benutzer nur im Protokoll | W / `server/pachtserver/main.py` |
| `/api/mandanten` | ohne Anmeldung; nur Kennung und Name, keine Verbindungsdaten | W / `server/pachtserver/main.py` |
| `/api/m/{mandant}/anmeldung` | ohne Anmeldung; nur Aussteller und Client-ID | W / `server/pachtserver/main.py` |
| Fehlermeldungen | Datenbankfehler und unerwartete Fehler ohne Einzelheiten, nur mit Anfrage-Kennung | W / `server/pachtserver/main.py` |
| Technische Fehler in Fachdiensten | Geometrie, Excel- und GeoPackage-Dateien, Regeln: feste Meldung mit Anfrage-Kennung, nie der Rohtext der Ausnahme; ein Zeitlimit wird genannt. Datenbankmeldungen eigener SQL-Auswertungen nur mit dem Recht `eigene_auswertungen` | W / `server/pachtserver/schreiben.py`, `technischer_fehler`; `statistik.py` |
| Ereignisströme (Server-Sent Events) | enden spätestens mit dem Ablauf des Tokens, höchstens nach 15 Minuten; der Client verbindet sich mit frischem Token neu, Anmeldung und Rechte werden dabei neu geprüft | W / `server/pachtserver/main.py`, `strom_ende`; `live.py`; `client/src/live.ts`, `anmeldung.ts` |
| Kopf `X-Pacht-Geschaeftsvorfall` | nur eine ausgegebene Kennung, unter der noch keine andere Person gespeichert hat | W / `server/pachtserver/transaktion.py`, `geschaeftsvorfall_passt` |

Alle anderen Endpunkte unter `/api/m/{mandant}` verlangen ein gültiges Token, alle außer `/anmeldung` und `/ich` zusätzlich ein Recht (Kapitel 4, Abschnitt 4.3).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.6 Härtung

### Betriebssystem

Die Härtung des Betriebssystems liegt beim Betrieb. Die Anwendung setzt sie voraus.

- [ ] eigener Server bzw. eigene VM nur für die Pachtverwaltung, Datenträger verschlüsselt
- [ ] Sicherheitsupdates automatisch (z. B. `unattended-upgrades`), Neustart geplant
- [ ] Firewall: eingehend nur 443 und 80 (Weiterleitung, ACME), SSH nur aus dem Verwaltungsnetz
- [ ] SSH nur mit Schlüssel, keine Anmeldung als `root`
- [ ] Zeitsynchronisation (NTP): Ohne richtige Uhrzeit scheitern Zwei-Faktor-Codes, und Protokolle sind nicht verwertbar.
- [ ] Docker Engine aktuell; Mitglieder der Gruppe `docker` haben faktisch root-Rechte, deshalb nur der Betrieb
- [ ] `deploy/betrieb/geheim/` nur für den Betriebsbenutzer lesbar (`./geheimnisse.sh pruefen`)

### Container

Diese Einstellungen sind in `deploy/betrieb` umgesetzt. Sie dürfen nicht abgeschaltet werden.

| Dienst | Härtung | Beleg |
| --- | --- | --- |
| `einrichtung`, `api`, `worker`, `web` | Dateisystem nur lesbar, alle Capabilities entzogen, `no-new-privileges`; schreibbar nur `/tmp` und der Kachel-Zwischenspeicher | W / `deploy/betrieb/docker-compose.yml` (`x-haertung`) |
| `db`, `keycloak-db`, `sicherung` | Dateisystem nur lesbar, `no-new-privileges`; nur die Capabilities `CHOWN`, `DAC_OVERRIDE`, `FOWNER`, `SETUID`, `SETGID` für den Start von PostgreSQL; `sicherung` ohne zusätzliche Capabilities und unter eigener Benutzerkennung | W / `deploy/betrieb/docker-compose.yml` (`x-postgres`) |
| `keycloak` | alle Capabilities entzogen, `no-new-privileges` | W / `deploy/betrieb/docker-compose.yml` |
| Grenzen | CPU, Speicher und Prozesse je Dienst (z. B. `pids: 512`) | W / `deploy/betrieb/docker-compose.yml` |
| Protokolldateien | je Dienst 5 × 20 MB | W / `deploy/betrieb/docker-compose.yml` |
| Server-Image | eigener Benutzer `pacht` (UID 10001); Programmdateien gehören root; ohne Testpakete im Ziel `betrieb`; ohne Ghostscript; Sicherheitsupdates beim Bau | W / `server/Dockerfile` |
| Client-Image | `nginx-unprivileged` (UID 101), Port 8080 im Container; Sicherheitsupdates beim Bau | W / `client/Dockerfile` |
| Geheimnisse | als Dateien unter `/run/secrets`, nicht in Umgebungsvariablen | Abschnitt 8.8 |
| Umgebung | `PACHT_UMGEBUNG=betrieb`; ohne Angabe gilt ebenfalls `betrieb` | W / `server/pachtserver/config.py` |

Die API schreibt beim ersten Verbinden je Kommune Warnungen zu unsicheren Einstellungen ins Protokoll: Datenbank ohne geprüftes TLS, gemeinsamer Datenbankbenutzer. Der Betrieb prüft das Protokoll von `api` nach jedem Update (W / `server/pachtserver/mandanten.py`, `pool`).

### Datenbank

- [ ] Anmeldung über das Netz nur mit TLS und SCRAM; API und Worker prüfen das Zertifikat (`verify-full`)
- [ ] je Kommune eine eigene Datenbank und ein eigener technischer Benutzer; `--connect-einschraenken` beim Anlegen
- [ ] kein direkter Zugang für Arbeitsplätze (QGIS, Excel) zu Datenbanken der Web-Anwendung; Ausnahmen bewusst einrichten und dokumentieren
- [ ] das Eigentümerkonto `pacht_admin` nur für Einrichtung, Migrationen und Datenbanksicherung
- [ ] Datenbank des Plugins: Zugang über `pg_hba.conf` und Firewall auf die Arbeitsplätze beschränken; persönliche Anmeldungen statt Eigentümerkonto

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Sicherheitsrichtlinie für Datenbanksysteme der Kommune bzw. des Rechenzentrums (Konfiguration der Instanz, Audit der Datenbankkonfiguration).

### Anmeldedienst

- [ ] jeden Anmeldebereich einer Kommune mit `realm.sh` anlegen (Einstellungen in Abschnitt 8.2)
- [ ] Zwei-Faktor-Anmeldung als Pflicht lassen; `PACHT_MFA=freiwillig` nur nach dokumentierter Abwägung
- [ ] im Anmeldebereich `master` ein persönliches Administratorkonto je Person mit Zwei-Faktor-Anmeldung; Startkonto deaktivieren
- [ ] Verwaltungsoberfläche nur aus den Netzen in `nginx-verwaltung.conf`
- [ ] Keycloak im Produktionsmodus mit eigener Datenbank im internen Netz

### Kubernetes

Das Helm-Chart setzt für alle eigenen Pods die Vorgaben von PodSecurity „restricted“ um (W / `deploy/helm/pachtverwaltung/templates/_helpers.tpl`, `api.yaml`, `worker.yaml`, `web.yaml`, `einrichtung.yaml`):

| Einstellung | Wert |
| --- | --- |
| Pod | `runAsNonRoot: true`; UID und GID 10001 (API, Worker, Einrichtung) bzw. 101 (Web); `seccompProfile: RuntimeDefault` |
| Container | `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, alle Capabilities entzogen |
| Dienstkonto | `automountServiceAccountToken: false`, `enableServiceLinks: false` |
| Geheimnisse | als Dateien unter `/run/secrets` mit Rechten `0440`; das Secret des Eigentümers des Schemas nur im Job `einrichtung` |
| Schreibbare Verzeichnisse | `emptyDir` für `/tmp` und den Kachel-Zwischenspeicher (Größengrenze 2 GiB) |

Zusätzlich im Rechenzentrum:

- [ ] PodSecurity `restricted` für den Namespace erzwingen
- [ ] ein CNI-Plugin, das NetworkPolicies durchsetzt
- [ ] Geheimnisse aus einem Tresor über External Secrets (Abschnitt 8.8)
- [ ] Images aus der eigenen Registry per Digest festlegen (`images.*.digest`)

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.7 Eingaben und Dateien

### Prüfung hochgeladener Dateien

Jede hochgeladene Datei durchläuft vor der Ablage `dateipruefung.pruefen` (W / `server/pachtserver/dateipruefung.py`).

| Schritt | Regel |
| --- | --- |
| 1. Art aus dem Inhalt | Die Art ergibt sich aus der Signatur der ersten Bytes, nicht aus Endung oder Angabe des Browsers. |
| 2. Immer abgelehnt | Programme (Windows-PE, ELF, Mach-O, Java-Klassen, Skripte mit `#!`) und HTML |
| 3. Passt zur Endung | Eine Endung verlangt die passende Art, z. B. `.pdf` ein PDF, `.docx` einen ZIP-Container (`ENDUNG_ART`). |
| 4. Passt zum Zweck | Je Zweck sind nur bestimmte Arten zulässig (Tabelle unten). |
| 5. SVG | nur ohne Skript, Ereignis-Attribute, `javascript:`, `foreignObject`, Entitäten, interne DTD und Verweise nach außen; erlaubt sind Verweise auf `#…` und `data:image/` |
| 6. Aktive PDF-Inhalte | JavaScript, eingebettete Dateien, Programmstart (`/Launch`), RichMedia und XFA werden gemeldet, nicht abgelehnt. Gesucht wird in den Bytes und mit pdfium. Der Hinweis steht in der Antwort (`pruefhinweise`) und als Warnung im Protokoll. |
| 7. Virenscanner | optional, siehe unten |

| Zweck | Zulässige Arten |
| --- | --- |
| `dokument` | jede Art außer Programmen und HTML, sofern sie zur Endung passt |
| `scan` | PDF, PNG, JPEG, TIFF |
| `pdf` | PDF |
| `foto` | JPEG, PNG |
| `logo` | PNG, JPEG, SVG |
| `sicherung` | SQLite (GeoPackage) |
| `zip` | ZIP |
| `tabelle` | ZIP (XLSX, ODS), Text (CSV) |
| `nas` | XML |
| `gebiet` | JSON, SQLite, ZIP |

XML aus Tabellen (XLSX, ODS) und NAS-Dateien liest der Kern nur ohne Dokumenttyp-Deklaration: Enthält eine Datei vor dem Wurzelelement `<!DOCTYPE …>` oder `<!ENTITY …>`, bricht der Import mit einer Meldung ab. Das schützt vor der Expansion von Entitäten unabhängig von der expat-Version der Laufzeit (C / `pachtkern/sicheres_xml.py`; Test `tests/test_sicheres_xml.py`).

Dateien aus dem Eingangsordner am Server (`mandant.einstellungen.eingangsordner`) und jedes PDF aus einem hochgeladenen ZIP-Archiv durchlaufen dieselbe Prüfung wie einzeln hochgeladene Dateien (Zweck `pdf`, mit Virenscanner). Abgelehnte Dateien aus dem Eingangsordner bleiben dort liegen und werden mit dem Grund „Dateiprüfung: …“ nicht verarbeitet; abgelehnte Dateien aus einem ZIP stehen unter „übersprungen“ (W / `server/pachtserver/dokumentenordner.py`, `_eingang_pruefen`, `zip_hinzufuegen`).

### Virenscanner

| Thema | Regel | Beleg |
| --- | --- | --- |
| Anbindung | ClamAV (`clamd`) über TCP mit dem Protokoll INSTREAM; Adresse `PACHT_VIRENSCANNER` (`rechner:port`) | W / `server/pachtserver/dateipruefung.py` |
| Fund | Datei abgelehnt (422); Eintrag `virenfund` im Zugriffsprotokoll über eine eigene Verbindung, weil die Anfrage selbst scheitert; Warnung im Protokoll | W / `server/pachtserver/dateipruefung.py`, `_fund_protokollieren` |
| Scanner nicht erreichbar | `PACHT_VIRENSCANNER_NICHT_ERREICHBAR=ablehnen` (Vorgabe) lehnt die Datei ab. `annehmen` nimmt sie mit Hinweis und Warnung im Protokoll an. Ein Fehler des Scanners zählt wie „nicht erreichbar“. | W / `server/pachtserver/dateipruefung.py` |
| Zeitlimit | `PACHT_VIRENSCANNER_ZEITLIMIT`, Vorgabe 60 Sekunden | W / `server/pachtserver/dateipruefung.py` |
| Größe | `clamd` prüft höchstens `StreamMaxLength` (Vorgabe 25 MB). Für große GeoPackage-Sicherungen und ZIP-Ordner stellt der Betrieb den Wert höher; sonst meldet der Scanner einen Fehler. | W / `server/pachtserver/dateipruefung.py` |
| Ohne Angabe | keine Virenprüfung | W / `server/pachtserver/dateipruefung.py` |

> [!CAUTION]
> Der Virenscanner ist optional. Im Betrieb schaltet ihn der Betrieb ein.

### Größen und Parser-Grenzen

Die Grenzen des Kerns beim Lesen fremder Dateien (Tabellen, PDF, GeoPackage, Dokumentenordner) stehen in Kapitel 2, Abschnitt 2.5. Die Grenzen beim Hochladen stehen in Abschnitt 8.5. Ergänzend gilt:

| Eingabe | Schutz | Beleg |
| --- | --- | --- |
| ZIP eines Dokumentenordners | nur PDF-Dateien werden übernommen; jede höchstens so groß wie die Dokumentgrenze; entpackt insgesamt höchstens das 20-Fache der ZIP-Datei bzw. 2 GB; Pfade bereinigt | W / `server/pachtserver/dokumentenordner.py`, `zip_hinzufuegen` |
| Fremdes GeoPackage | nur lesend (`mode=ro`), `PRAGMA trusted_schema = OFF`, `PRAGMA query_only = ON`; gelesen werden nur Tabellen | C / `pachtkern/geopackage_transfer.py`, `gpkg_lesend_oeffnen` |
| GeoPackage der räumlichen Abfrage | nur Tabellen, `trusted_schema = OFF`, Zeitlimit 20 Sekunden | W / `server/pachtserver/raeumliche_abfrage.py` |
| Tabellen (XLSX, ODS, CSV) | Grenze je entpacktem Teil wird vor dem Lesen und beim Lesen geprüft | C / `pachtkern/excel_importer.py` |
| PDF | große Seiten mit geringerer Auflösung statt Abbruch | C / `pachtkern/pdf_lesen.py` |
| Dokumentenordner im Plugin | symbolische Verknüpfungen werden übergangen | C / `pachtkern/ordner_import.py` |

### Dateinamen und Ablagepfade

Dateinamen und Pfade aus Datenbank, Uploads und GeoPackage-Sicherungen gelten als nicht vertrauenswürdig.

| Schutz | Regel | Beleg |
| --- | --- | --- |
| Dateiname | nur der letzte Teil; Pfadtrenner, Steuerzeichen und die unter Windows unzulässigen Zeichen (Doppelpunkt, Stern, Fragezeichen, Anführungszeichen, spitze Klammern, senkrechter Strich) werden ersetzt; nicht `.` oder `..`; höchstens 200 Zeichen | C / `pachtkern/dokumente.py`, `sicherer_dateiname` |
| Bedingung in der Datenbank | `dateiname` ohne `/`, ohne `\`, nicht `.` oder `..` (`dokument_dateiname_ohne_pfad`, gilt für neue und geänderte Zeilen) | W / `server/migrationen/0027_dateiname_ohne_pfad.sql` |
| Pfad der Ablage | absolut, ohne `..`, und auch nach Auflösen symbolischer Verknüpfungen unter dem Basisverzeichnis; geprüft vor jedem Lesen, Schreiben und Löschen | C / `pachtkern/dokumente.py`, `ablage_pfad_pruefen` |
| Basisverzeichnis | geschützte Einstellung `dokument.ablage_pfad` (Stufe „verwaltung“) | C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql` |
| Web: Zuordnung zum Server | ohne `PACHT_ABLAGE_ZUORDNUNG` keine Ablage im Dateisystem (409). Ein neues Ablageverzeichnis muss unter einer eingebundenen Freigabe liegen (422). Jeder Pfad wird nach Auflösen symbolischer Verknüpfungen gegen die Freigabe geprüft. | W / `server/pachtserver/ablage_pfade.py`, `_unterhalb`; `stammdaten.py` |
| Löschen von Dateien | nur über `StammdatenService.datei_entfernen`; in der Web-Anwendung erst nach dem Commit | C / `pachtkern/dokumente.py` |
| Gesperrte Endungen (Web) | nie zulässig, auch wenn sie in den Stammdaten stehen: `pth py pyc pyo pyw pyz pyd so dylib dll exe com scr cpl msi msp msc bat cmd ps1 psm1 psd1 vb vbs vbe js jse mjs wsf wsh hta jar class war php php3 php4 php5 phtml phar cgi pl pm rb sh bash zsh ksh csh fish run bin elf appimage desktop service timer lnk url reg inf sys drv ko htaccess htpasswd` | W / `server/pachtserver/dokumente.py`, `GESPERRTE_ENDUNGEN` |

### Vorschau im Browser

Die API zeigt nur PDF, PNG, JPEG, GIF, WebP, SVG und Text im Browser an. Alle anderen Arten werden heruntergeladen. Jede Antwort trägt eine Sandbox-CSP und `nosniff`. So führt auch ein SVG oder HTML keine Skripte aus (W / `server/pachtserver/dokumente.py`, `VORSCHAU`).

### Dokumente öffnen im Plugin

Dateiname, Pfad und Inhalt eines Dokuments stammen aus der Datenbank bzw. aus GeoPackage-Sicherungen (Q / `qgis_plugin/kommunal_pacht/core/datei_oeffnen.py`).

| Regel | Umsetzung |
| --- | --- |
| Feste Liste | Direkt geöffnet werden nur `pdf`, `txt`, `csv`, `rtf`, `odt`, `ods`, `odg`, `doc`, `docx`, `xls`, `xlsx`, `png`, `jpg`, `jpeg`, `gif`, `bmp`, `tif`, `tiff`, `webp` (`OEFFNEN_ERLAUBT`, fest im Code). Für alles andere gibt es „Speichern unter“. |
| Nur als Kopie | Geöffnet wird eine Kopie mit bereinigtem Namen in einem frischen temporären Verzeichnis (`mkdtemp`), nie die Datei der Ablage und nie ein Pfad aus der Datenbank. Die Verzeichnisse werden beim Beenden gelöscht. |
| Pfad zuerst als Text prüfen | Der Pfad der Ablage wird ohne Dateisystemzugriff gegen das Basisverzeichnis geprüft. Ein fremder UNC-Pfad löst so keine Netzwerkanmeldung aus. Danach prüft der Kern beim Lesen erneut. |

### Eigene SQL-Auswertungen

| Schutz | QGIS-Plugin | Web-Anwendung |
| --- | --- | --- |
| Wer anlegt und ändert | nur `pacht_verwaltung`, Eigentümer des Schemas, `pacht_bestand` (Trigger `trg_statistik_auswertung_schutz`) | Recht `eigene_auswertungen` (Fachadministration); dazu derselbe Trigger |
| Mit welchen Rechten ausgeführt | `SET LOCAL ROLE pacht_lesen` | eigene Verbindung mit `pacht_auswertung_login`; ohne diesen Benutzer 503 |
| Schreibschutz | `SET TRANSACTION READ ONLY` | Datenbankkonto mit `default_transaction_read_only = on` |
| Zeitlimit | 60 Sekunden | 30 Sekunden |
| Genau eine Abfrage | `pacht.fn_abfrage_pruefen` in der Datenbank (`EXPLAIN` über `EXECUTE` nimmt nur eine Anweisung an) | dasselbe |
| Zusätzliche Hürde | Text muss mit `SELECT` oder `WITH` beginnen; kein `;` und kein `$` außerhalb von Zeichenketten; verbotene Funktionen (`set_config`, `*_to_xml`, `dblink*`, `pg_read_*`, `pg_ls_*`, `pg_stat_file`, `lo_*`, `pg_sleep*`, `pg_terminate_backend`, `pg_cancel_backend`, `pg_reload_conf`, `pg_notify`, `nextval`, `setval`) | dasselbe |
| Gesperrte Spalten | – | Bankdaten (`iban`, `sepa_mandat_ref`, `kassenzeichen_hkr`) und Dateiinhalte (`bytea`) in Tabellen und Sichten des Schemas `pacht`: nur Spaltenrechte auf die übrigen, bei jeder Migration erneuert |
| Beleg | C / `pachtkern/statistik.py`, `fremdes_sql_vorbereiten`; `statistik_eigene.py`, `sql_pruefen`; `schema/init/18_statistik.sql` | W / `server/pachtserver/statistik.py`, `verwaltung.py`; `migration.py`, `AUSWERTUNG_SPALTEN`; `server/migrationen/0026_sql_auswertungen.sql` |

Maßgeblich sind Rolle, Schreibschutz und Prüfung in der Datenbank. Die Liste verbotener Funktionen ist nur eine zusätzliche Hürde. Beim Zusammenführen eines GeoPackage werden SQL-Auswertungen nicht übernommen.

> [!IMPORTANT]
> Frei geschriebenes SQL liest alle Fachtabellen, auch die Bankverbindungen der Pächter. Deshalb hat nur die Fachadministration das Recht `eigene_auswertungen`.

### Kartenfilter und Filtervorlagen

| Regel | Beleg |
| --- | --- |
| Merkmale und Vergleiche kommen nur aus festen Katalogen; Werte werden maskiert, Zahlen umgewandelt. | C / `pachtkern/kartenfilter_regeln.py`, `_pruefe_merkmal`, `build_rule_sql` |
| Filtervorlagen: Das SQL entsteht immer aus den Regeln, nie aus der Spalte `sql_subset`. | C / `pachtkern/kartenfilter_regeln.py`, `vorlage_sql` |
| Frei bearbeiteter Filterausdruck im Plugin: höchstens 4.000 Zeichen; außerhalb von Zeichenketten kein `;`, keine Kommentare, kein `$`; Zeichenketten geschlossen. Ausgeführt in einem Savepoint mit `transaction_read_only`. | C / `pachtkern/kartenfilter_regeln.py`, `pruefe_filterausdruck`, `nur_lesend` |
| Web: Filtervorlagen nur mit frei bearbeitetem SQL führt die Web-Anwendung nicht aus („nur im Plugin“). | W / `server/pachtserver/ansichten.py` |

### CSV-Formelschutz

Alle CSV-Exporte von Kern, Plugin und Web schreiben über `csv_sicher`. Textzellen, die mit `=`, `+`, `-`, `@`, Tabulator oder Wagenrücklauf beginnen, erhalten ein vorangestelltes `'`. Reine Zahlen wie `-1,5` und einzelne Zeichen bleiben unverändert (C / `pachtkern/csv_sicher.py`; Test C / `tests/test_csv_sicher.py`).

### Kartendienste (Schutz vor Abrufen interner Systeme)

Der Server ruft Kartendienste selbst ab: für Lageplan, Kartenkopie und Außendienst-Paket. Fest hinterlegte Dienste und Dienste aus der Steuerdatenbank gelten als vertrauenswürdig. Eigene Dienste der Fachadministration prüft `kartendienste.adresse_pruefen` (W / `server/pachtserver/kartendienste.py`).

| Regel | Umsetzung |
| --- | --- |
| Nur HTTPS | `http://` nur für freigegebene Server |
| Keine Zugangsdaten | Benutzer oder Passwort in der Adresse werden abgewiesen |
| Nur öffentliche Server | Alle aufgelösten IP-Adressen müssen global sein. Private Netze, `localhost` und Link-Local sind gesperrt. |
| Freigabe interner Server | nur durch den Betrieb über `PACHT_KARTEN_ERLAUBTE_SERVER` in API und Worker: Servername, IP-Adresse oder `.endung` für alle Server darunter |
| Wann geprüft | vor jedem Abruf und bei jeder Weiterleitung; verbunden wird mit der geprüften IP-Adresse (Zertifikat für den Namen), damit der Name nicht zwischen Prüfung und Abruf auf eine interne Adresse umgelenkt werden kann |
| Größe | Antwort höchstens `PACHT_KARTEN_MAX_MB`, Vorgabe 25 MB |
| Keine frei eingegebenen Adressen | Lageplan-Ebenen kommen nur aus der Liste der Dienste. Beim Anlegen holt der Server ein Probebild; scheitert es, wird nicht gespeichert (422). |
| Zeitlimit | `PACHT_KARTEN_ZEITLIMIT`, Vorgabe 10 Sekunden je Abruf |

### PDF-Erzeugung und Vertragstext

| Regel | Beleg |
| --- | --- |
| Jedes PDF der Web-Anwendung entsteht über `pdf_satz.html_zu_pdf`. Der `url_fetcher` lädt nur `data:`-Adressen, ohne Weiterleitungen und ohne Basisadresse. Verweise auf `file://` oder `http(s)://` bleiben leer, auch in eingebettetem SVG. So holt kein Druck Serverdateien ins PDF oder ruft interne Dienste ab. | W / `server/pachtserver/pdf_satz.py`; Test `server/tests/test_pdf_sicherheit.py` |
| Die Parameter `stylesheets` und `xmp_metadata` sind gesperrt, weil sie den Fetcher umgehen könnten. | W / `server/pachtserver/pdf_satz.py` |
| Text in einem `<style>`-Element (Schriftname, Fußzeile) geht nur über `css_text` hinein. Schriftnamen sind auf Buchstaben, Ziffern, Leerzeichen, Punkt und Bindestrich mit höchstens 60 Zeichen beschränkt. | W / `server/pachtserver/pdf_satz.py` |
| Vertragstexte im Web-Format sind bereinigtes HTML aus einer festen Teilmenge: Absätze, Überschriften, Listen, Tabellen, Hervorhebungen, Farbe, Bilder nur eingebettet (`data:image/…`). Skripte, Ereignis-Attribute und fremde Adressen fallen weg. | W / `server/pachtserver/vertragstext_format.py` |

### Hintergrundaufgaben und Server-Zwischenablage

| Regel | Beleg |
| --- | --- |
| Der allgemeine Endpunkt nimmt nur bekannte Parameter mit passendem Typ an. | W / `server/pachtserver/auftraege.py`, `parameter_pruefen` |
| Jede Auftragsart verlangt ein Recht. Die Auftragsart `probelauf` ist nur in Entwicklung und Test verfügbar. | W / `server/pachtserver/auftraege.py` |
| Eine Hintergrundaufgabe läuft höchstens `PACHT_AUFTRAG_MAX_MIN` Minuten (Vorgabe 120), auch bei einem einzelnen langen Datenbankbefehl (`statement_timeout`). So belegt sie den Thread ihrer Kommune im Worker nicht unbegrenzt. | W / `server/pachtserver/worker.py`, `ausfuehren` |
| Dateien der Server-Zwischenablage gehören der Person, die sie angelegt hat; andere erhalten 404. Der Worker löscht sie nach 7 Tagen. | W / `server/pachtserver/zwischenablage.py`, `vertragsscan.py` |

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.8 Geheimnisse

### Geheimnisse des Betriebs

`geheimnisse.sh anlegen` erzeugt alle Geheimnisse in `deploy/betrieb/geheim/`. Vorhandene Dateien bleiben unverändert. Passwörter und Schlüssel sind 32 zufällige Bytes als Hex-Text (`openssl rand -hex 32`). Das Skript gibt keine Passwörter aus (W / `deploy/betrieb/geheimnisse.sh`).

| Datei | Inhalt | Eingehängt in |
| --- | --- | --- |
| `db_admin_passwort` | Passwort von `pacht_admin` | `db`, `einrichtung`, `sicherung` |
| `app_db_passwort` | Passwort von `pacht_app` | `einrichtung`, `api`, `worker` |
| `mandanten_schluessel` | Schlüssel für die Passwörter je Kommune | `einrichtung`, `api`, `worker` |
| `auswertung_db_passwort` | Passwort von `pacht_auswertung_login` | `einrichtung`, `api` |
| `bestand_db_passwort` | Passwort von `pacht_bestand_login` | `einrichtung`, `worker` |
| `keycloak_db_passwort` | Passwort der Keycloak-Datenbank | `keycloak-db`, `keycloak`, `sicherung` |
| `keycloak_admin_passwort` | Passwort des Startkontos von Keycloak | `keycloak` |
| `kennzahlen_token` | Bearer-Token für `/metrics` | `api` |
| `db_ca.pem` | CA der Datenbank (öffentlich) | `einrichtung`, `api`, `worker`, `sicherung` |
| `db_ca_schluessel.pem` | Schlüssel der CA; Rechte `0600` | nirgends |
| `db_tls_zertifikat.pem` | Serverzertifikat der Datenbank | `db` |
| `db_tls_schluessel.pem` | Schlüssel des Serverzertifikats; Rechte `0600`; beim Start mit `0600` für `postgres` kopiert | `db` |

Belege: W / `deploy/betrieb/docker-compose.yml` (`secrets`), `geheimnisse.sh`.

| Regel | Beleg |
| --- | --- |
| `geheim/` hat Rechte `0700`. Die Dateien darin sind `0644`, weil Docker sie einzeln in Container einhängt, deren Dienste unter eigenen Benutzerkennungen laufen. | W / `deploy/betrieb/geheimnisse.sh` |
| `geheimnisse.sh pruefen` meldet fehlende Dateien und falsche Rechte. | W / `deploy/betrieb/geheimnisse.sh` |
| `geheim/`, `zertifikate/`, `sicherung/`, `.env` und erzeugte Realm-Dateien sind von Git ausgeschlossen. | W / `deploy/betrieb/.gitignore` |
| Die Kopie von `geheim/` liegt getrennt von den Datenbanksicherungen. Wer beides hat, hat alles. | – |
| Ohne `mandanten_schluessel` kommen API und Worker nach einer Wiederherstellung nicht mehr in die Datenbanken der Kommunen. | W / `server/pachtserver/mandanten.py` |

Das Anlegen als Schritt der Einrichtung steht in Kapitel 7.

### Übergabe an die Dienste

| Mechanismus | Regel | Beleg |
| --- | --- | --- |
| `_FILE` | Für eine Variable `X` darf statt des Werts `X_FILE` mit dem Pfad einer Datei gesetzt sein, wenn das Programm sie über `wert` (Server) bzw. `umgebung` (Kern) liest. Das gilt für die Zugangsdaten der Datenbankkonten, `PACHT_STEUER_DSN`, `PACHT_MANDANTEN_SCHLUESSEL`, `PACHT_KENNZAHLEN_TOKEN`, die Variablen `POSTGRES_*` des Kerns, in der Verwaltung `PACHT_STEUER_HOST`, `PACHT_STEUER_PORT` und `PACHT_STEUER_DB` sowie die in `smtp.passwort_variable` genannte Variable, nicht für die übrigen Variablen. Welche Variable `_FILE` kennt, zeigt die Spalte `_FILE` der Konfigurationsreferenz (Kapitel 7, Abschnitt 7.5). Der Inhalt ist der Wert; `X_FILE` hat Vorrang. Eine nicht lesbare Datei ist ein Fehler. So stehen Passwörter nicht in der Prozessumgebung (`/proc`, `docker inspect`, Absturzberichte). | W / `server/pachtserver/config.py`, `wert`; C / `pachtkern/db.py`, `umgebung` |
| Docker Secrets | Dateien unter `/run/secrets` | W / `deploy/betrieb/docker-compose.yml` |
| Keycloak | liest Passwörter nur aus Variablen; der Startbefehl setzt sie aus den Secret-Dateien. Sie stehen so nicht in der Konfiguration des Containers. | W / `deploy/betrieb/docker-compose.yml` |
| Kubernetes Secrets | Secret `pachtverwaltung` für die Laufzeit; Secret `pachtverwaltung-admin` mit dem Passwort des Eigentümers des Schemas nur für den Job `einrichtung`; eingehängt mit `0440` | W / `deploy/helm/pachtverwaltung/values.yaml`, `templates/*.yaml` |
| External Secrets | optional: der External Secrets Operator (`external-secrets.io/v1`) erzeugt beide Secrets aus einem Tresor (Vorgabe `ClusterSecretStore` „tresor“, Abgleich jede Stunde). Die Secrets bleiben beim Neuanlegen bestehen (`creationPolicy: Orphan`). | W / `deploy/helm/pachtverwaltung/templates/externalsecret.yaml` |
| Steuerdatenbank | enthält keine Passwörter; für den Mailserver nur den Namen der Umgebungsvariablen mit dem Kennwort (`smtp.passwort_variable`) | W / `server/pachtserver/mandanten.py`, `paechter_paket.py` |
| Kommandozeile | Passwörter gehen nie als Befehlsargument an Programme | W / `deploy/compose/zugangsdaten.sh` |

### Datenbank-Passwörter je Kommune

| Regel | Beleg |
| --- | --- |
| Das Passwort von `pacht_app_<kennung>` ist `HMAC-SHA256(mandanten_schluessel, "pacht-db:" + Benutzername)` als Hex-Text. API, Worker und Verwaltung kommen ohne gemeinsame Passwortliste zum selben Wert. | W / `server/pachtserver/mandanten.py`, `mandanten_passwort` |
| Eine Datei `<PACHT_MANDANTEN_PASSWOERTER>/<kennung>` hat Vorrang. So lässt sich das Passwort einer einzelnen Kommune wechseln. | W / `server/pachtserver/mandanten.py` |
| `mandant-anlegen` setzt das Passwort bei jedem Aufruf neu. Nach einem Wechsel des Schlüssels läuft `mandant-anlegen` für alle Kommunen. | W / `server/pachtserver/verwaltung.py`, `_login_setzen` |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Fristen und Verfahren für den Wechsel aller Passwörter und Schlüssel (technische Konten, `mandanten_schluessel`, persönliche Anmeldungen des Plugins, Keycloak); Schlüsselverwaltungsrichtlinie.

### Weitere Geheimnisse

| Geheimnis | Wo | Schutz | Beleg |
| --- | --- | --- | --- |
| Kennwort des Mailservers | Umgebungsvariable des Workers, Name in `smtp.passwort_variable` | nur im Worker | W / `server/pachtserver/paechter_paket.py` |
| Datenbank-Passwort des Plugins | Authentifizierungsdatenbank von QGIS am Arbeitsplatz | verschlüsselt mit dem Master-Passwort; Netzbeschränkung (Abschnitt 8.2) | Q / `qgis_plugin/kommunal_pacht/core/db.py` |
| Passwörter der Pächter-Pakete | Passwortliste in der Server-Zwischenablage bis zum ersten Herunterladen, höchstens 7 Tage | nur für die beauftragende Person; nie im Ergebnis der Hintergrundaufgabe | W / `server/pachtserver/paechter_paket.py` |
| Zugriff auf den Kern in der CI | kein eigenes Token: Pachtverwaltung-Core ist öffentlich | Zugangsdaten bleiben nicht im Arbeitsverzeichnis (`persist-credentials: false`) | W / `.github/workflows/web.yml`; Q / `.github/workflows/plugin.yml` |
| Passwort-Hashes der Datenbankkonten | Datenbanksicherung `rollen.sql` | Rechte der Datenbanksicherung | W / `deploy/betrieb/sichern-im-container.sh` |

### Standardpasswörter in Entwicklungsvorlagen

Einige Vorlagen für Entwicklung, Demo und CI enthalten bekannte Standardpasswörter. Sie dürfen nie für eine Datenbank mit echten Daten verwendet werden.

| Repository | Dateien mit bekanntem Standardpasswort |
| --- | --- |
| Web | `deploy/compose/keycloak/musterstadt-realm.json` (Demokonten), `.github/workflows/web.yml` (Wegwerf-Datenbank der CI) |
| Kern | `Makefile`, `.github/workflows/ci.yml` |
| Plugin | `Makefile` (vorübergehender Demo-Container, nur an `127.0.0.1`), `scripts/env_anlegen.py` (bisheriges Vorgabe-Passwort für schon bestehende Volumes), `.github/workflows/plugin.yml` |

Der Datenbank-Container des Plugins hat seit Q #448 kein Vorgabe-Passwort mehr: `make up` legt `.env` mit Zufallswerten an, und Datenbank und pgAdmin hören nur an `127.0.0.1` (Q / `docker-compose.yml`). Die Demo-Umgebung der Web-Anwendung nutzt keine Standardpasswörter. `zugangsdaten.sh` erzeugt Zufallswerte je Rechner in einer nicht versionierten Datei (W / `deploy/compose/zugangsdaten.sh`). Der Anmeldebereich einer Kommune aus `realm.sh` enthält keine Demokonten.

### Schutz vor Geheimnissen im Repository

| Maßnahme | Beleg |
| --- | --- |
| gitleaks prüft bei jedem Push und Pull Request die gesamte Git-Historie der Web-Anwendung; Funde lassen den Lauf scheitern, die Ausgabe ist geschwärzt (`--redact`). | W / `.github/workflows/web.yml`, Job `geheimnisse` |
| Bestätigte Fehlalarme stehen mit Commit, Datei, Regel und Zeile in `.gitleaksignore`. Der einzige Eintrag ist eine Adresse, kein Geheimnis. | W / `.gitleaksignore` |
| `.env` und lokale Varianten sind in allen drei Repositories von Git ausgeschlossen. | `.gitignore` der drei Repositories |

Kern und Plugin haben keine Prüfung auf Geheimnisse in der CI.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.9 Prüfspur

### Vorgänge

Jede fachliche Änderung an Verträgen, Pächtern, Pachtflächen, Dokumenten, Flurstücksbezügen und Teilflächen erfassen Trigger in `pacht.vorgang_aktion`. Je Vertrag, Pächter und Flurstück gibt es einen Vorgang, der nie gelöscht wird (C / `pachtkern/schema/init/22_vorgang.sql`). Das Datenmodell steht in Kapitel 2.

| Spalte | Herkunft | verlässlich? |
| --- | --- | --- |
| `zeitpunkt` | setzt die Datenbank (`clock_timestamp()`); einen früheren Zeitpunkt dürfen nur Eigentümer des Schemas und `pacht_bestand` angeben | ja |
| `db_benutzer` | setzt die Datenbank (`session_user`) | ja |
| `akteur` | Angabe der Anwendung: im Web Name und Kennung aus dem geprüften Token; im Plugin der Anmeldename des Rechners | Web ja, Plugin nein |
| `grund` | Begründung aus der Anwendung (`pacht.aenderungsgrund`) | – |
| `quelle` | z. B. „Web“, „QGIS“, „GeoPackage-Import“ | – |
| `details` | Änderung je Feld bzw. ganze Zeile; Bankverbindung und Kontaktdaten der Pächter ohne Werte (Abschnitt 8.10) | – |
| `kette`, `pruefsumme` | Prüfkette | ja |
| `bereinigt_pruefsumme` | Prüfsumme eines nachträglich bereinigten Eintrags (Abschnitt 8.10) | ja |

### Prüfkette

| Schritt | Regel | Beleg |
| --- | --- | --- |
| Versiegeln | `pacht.fn_vorgang_versiegeln()` hängt alle noch nicht versiegelten Einträge in der Reihenfolge ihrer ID an die Kette: laufende Nummer `kette` und SHA-256 über die Prüfsumme des Vorgängers und alle Felder des Eintrags. Die Funktion läuft mit Eigentümerrechten und unter einer Sperre. | C / `pachtkern/schema/init/22_vorgang.sql` |
| Wer versiegelt | das Plugin beim Verbinden; die Web-Anwendung in der Hintergrundaufgabe „Integrität der Vorgänge prüfen“ (Vorgabe: vorher versiegeln) | Q / `qgis_plugin/kommunal_pacht/ui/controller.py`; W / `server/pachtserver/auftraege.py` |
| Prüfen | `pacht.fn_vorgang_pruefen()` rechnet die Kette nach. Je Auffälligkeit eine Zeile: Lücke, Prüfsumme stimmt nicht, bereinigter Eintrag verändert oder ohne Vermerk der Bereinigung. Leer heißt in Ordnung. | C / `pachtkern/schema/init/22_vorgang.sql` |
| Anker | Ein gekürztes Ende der Kette fällt beim Nachrechnen nicht auf. `pacht.fn_vorgang_anker_pruefen(kette, pruefsumme)` prüft, ob der Eintrag einer früheren Prüfung unverändert vorhanden ist. | C / `pachtkern/schema/init/22_vorgang.sql`; `pachtkern/vorgang.py`, `integritaet` |
| Anker im Web | Die Prüfung nimmt den neuesten Anker aus der Steuerdatenbank (Tabelle `pruefspur_anker`, nur anfügbar; der technische Benutzer darf nur lesen und anfügen) und hält nach Erfolg den neuen Stand dort fest, zusätzlich als Feld `anker` im Betriebsprotokoll. Ohne die Tabelle gilt die vorige erfolgreiche Prüfung in der Auftragsverwaltung. Recht: `vorgaenge_pruefen`. | W / `server/pachtserver/auftraege.py`, `integritaet_pruefen`; `mandanten.py`, `PruefspurAblage` |
| Anker im Plugin | Die Integritätsprüfung im Vorgangsjournal und im Vorgangsauszug nimmt Anzahl und letzte Prüfsumme der vorigen unauffälligen Prüfung als Anker. Den Stand hält sie im QGIS-Profil des Arbeitsplatzes je Datenbank fest; ein auffälliges Ergebnis überschreibt ihn nicht (Q #463). | Q / `qgis_plugin/kommunal_pacht/core/vorgang_anker.py` |
| Nach Wiederherstellung und Importen | Die Web-Anwendung zählt nach dem Einspielen einer GeoPackage-Sicherung, nach ALKIS-Import und Excel-Import die Befunde der Kette. | W / `server/pachtserver/sicherung.py`, `alkis_import.py`, `excel_import.py` |
| Wiederherstellung festgehalten | Jede eingespielte Sicherung steht in `pruefspur_anker` der Steuerdatenbank: Person, Grund, Modus, SHA-256 der Datei, Kettenstand vorher und nachher, Befunde. Dazu der Abgleich mit dem letzten Prüfanker, den die eingespielte Kette enthalten müsste: Eine Sicherung mit neu aufgebauter Kette fällt so auf, außer sie ist älter als jeder Anker. | W / `server/pachtserver/sicherung.py`, `_pruefspur_festhalten` |

> [!CAUTION]
> Die Steuerdatenbank liegt meist auf demselben Datenbankserver. Gegen jemanden mit Eigentümerrechten am Server hilft nur ein Anker außerhalb: Den Anker aus dem Betriebsprotokoll hält der Betrieb deshalb zusätzlich im zentralen Protokollsystem fest.

### Schutz gegen Abschalten und Ändern

| Schutz | Regel | Beleg |
| --- | --- | --- |
| Nur anfügen | Ändern und Löschen in `vorgang_aktion` und Löschen in `vorgang` verweigert der Trigger `fn_vorgang_schutz`. Am Vorgang dürfen sich nur Bezeichnung, Abschluss und einmalig die Nummer ändern. | C / `pachtkern/schema/init/22_vorgang.sql` |
| Einträge schreiben | nur `pacht.fn_vorgang_aktion` (Eigentümerrechte); Arbeitsplätze haben kein `INSERT` auf `vorgang_aktion` | C / `pachtkern/schema/init/09_rechte_arbeitsplatz.sql` |
| Schalter `pacht.vorgang = 'aus'`, `pacht.protokoll = 'aus'` | wirken nur für den Eigentümer des Schemas und `pacht_bestand`; für alle anderen ohne Wirkung. Maßgeblich ist `session_user`, auch in Funktionen mit Eigentümerrechten. | C / `pachtkern/schema/init/11_pachtflaeche_beenden.sql`, `fn_protokoll_aus`, `fn_protokoll_pflege_erlaubt` |
| Pflegemodus `pacht.vorgang_pflege = 'an'` | erlaubt Ändern und Löschen nur dem Eigentümer der Tabelle und `pacht_bestand` | C / `pachtkern/schema/init/22_vorgang.sql`; W / `server/migrationen/0012_bestand_rolle.sql` |
| `KOMMUNAL_PACHT_VORGANG=aus` (Plugin, Tests) | setzt den Schalter für die Verbindung; wirksam nur beim Eigentümer des Schemas | C / `pachtkern/db.py`, `sitzungsoptionen` |
| `pacht.gliederung = 'aus'` | kein Protokoll, sondern Abgleich der Teilflächen; für alle frei | C / `pachtkern/schema/init/13_flurstuecksgliederung.sql` |

`pacht_bestand` darf beim Einspielen einer GeoPackage-Sicherung die Vorgänge im Pflegemodus ersetzen (W / `server/pachtserver/migration.py`, `BESTAND_RECHTE`).

### Begründungspflicht

Der Katalog `pacht.vorgang_aktionsart` legt je Aktion fest, ob eine Begründung `PFLICHT`, `OPTIONAL` oder `KEINE` ist. Den Katalog ändert nur `pacht_verwaltung` (C / `pachtkern/schema/init/22_vorgang.sql`).

| Wo | Regel | Beleg |
| --- | --- | --- |
| Datenbank | Der Trigger `trg_vorgang_aktion_begruendung` lehnt Einträge ohne Begründung ab, wenn die Aktion sie verlangt (Fehlercode `PB001`). Er gilt für Aktionen aus den Anwendungen: Verbindungen des Plugins (`application_name` „Kommunale Pachtverwaltung“) und Quellen „Web…“. | C / `pachtkern/schema/init/22_vorgang.sql`; W / `server/migrationen/0028_begruendungspflicht_kern.sql` |
| Ausnahmen | Geometrie- und Systemaktionen: Zuschnitt (`PACHTFLAECHE_GEOMETRIE`, jede Geometrieänderung), ALKIS-Fortführung, Altbestand und technische Einträge. Quellen ohne Dialog: Importe (Quelle mit „Import“), Kartenbearbeitung in QGIS und Skripte mit eigener Verbindung. Im Pflegemodus Eigentümer des Schemas und `pacht_bestand`, damit eine GeoPackage-Sicherung mit älteren Einträgen eingespielt werden kann. | C / `pachtkern/schema/init/22_vorgang.sql` |
| API | prüft vor der Änderung und antwortet 422 mit dem Kennzeichen `begruendung_noetig`; die Oberfläche fragt dann nach | W / `server/pachtserver/main.py`; `schreiben.py` |
| Plugin | Die Dialoge fragen vorab nach der Begründung. Fehlt sie trotzdem, wird nichts gespeichert; der Kern meldet `BegruendungFehlt` mit der Aktion. | C / `pachtkern/db.py`, `BegruendungFehlt` |

Die Begründungspflicht im Web beschreibt Kapitel 4, Abschnitt 4.4, im Einzelnen.

### Zugriffsprotokoll

Das Zugriffsprotokoll hält fest, wer welche Personendaten angesehen oder exportiert hat. Es ist von den Vorgängen getrennt (W / `server/migrationen/0021_zugriffsprotokoll.sql`, `0022_zugriff_virenfund.sql`; `server/pachtserver/zugriffsprotokoll.py`).

| Thema | Regel |
| --- | --- |
| Tabelle | `pacht_protokoll.zugriff`: Zeit, Kennung, Rollen, Art, Objektart, Objektschlüssel, Beschreibung, Quelle, Anfrage-Kennung |
| Art `export` | GeoPackage-Sicherung beauftragen und herunterladen, Pächter-Paket herunterladen, Nacharbeitsliste des Excel-Imports, Vorgangsauszug als PDF oder CSV, Vorgangsjournal als CSV, Export einer Auswertung, Kartenthemen als GeoPackage, Export der räumlichen Abfrage |
| Art `auskunft` | Pächter-Paket beauftragt; ein Eintrag je Pächter |
| Art `bankverbindung` | Pächter-Detail, Doubletten-Vergleich und Vorgang eines Pächters, jeweils nur wenn die Person das Recht `bankverbindung_sehen` hat |
| Art `lesen` | Pächter- und Vertragsdetail; nur wenn die Kommune `zugriffsprotokoll_lesen: true` gesetzt hat (Vorgabe aus) |
| Art `virenfund` | abgelehnte Datei mit Fund |
| Zeitpunkt des Eintrags | in der Transaktion der Anfrage: Scheitert die Anfrage, gab es keinen Zugriff und keinen Eintrag. Ausnahme: der Virenfund. |
| Nur anfügen | `UPDATE`, `DELETE` und `TRUNCATE` verweigert ein Trigger, auch dem Eigentümer des Schemas. |
| Bereinigung | nur über `pacht_protokoll.zugriff_bereinigen(tage)`; der Worker ruft sie täglich je Kommune auf |
| Aufbewahrung | `zugriffsprotokoll_tage` in den Einstellungen der Kommune; Vorgabe 365, mindestens 30 |
| Rechte in der Datenbank | nur Rolle `pacht_protokoll` (technische Benutzer der Web-Anwendung); QGIS-Arbeitsplätze sehen das Protokoll nicht |
| Auswertung | Recht `vorgaenge_pruefen`, Bereich Auswertungen, Reiter „Zugriffsprotokoll“ |
| Plugin | schreibt kein Zugriffsprotokoll |

Die Einstellungen der Kommune pflegt der Betrieb in der Steuerdatenbank (Kapitel 7).

### Löschprotokoll und Revisions-Log

| Protokoll | Regel | Beleg |
| --- | --- | --- |
| Löschprotokoll der Verträge `pacht.vertrag_loeschung` | Vertragsnummer, Pächter, Grund (Pflicht), Daten des Vertrags, Zeitpunkt, Bearbeiter; nur anfügen | C / `pachtkern/schema/init/20_vertrag_loeschen.sql`, `09_rechte_arbeitsplatz.sql` |
| Revisions-Log der Pachtflächen `pacht.fortfuehrung_historie` | nur anfügen; nur `vertrag_id` bleibt fürs Zusammenführen änderbar. Das Löschen einer Pachtfläche wird mit alter Geometrie protokolliert, auch mit QGIS-Werkzeugen. Jeder Eintrag erscheint zusätzlich im Vorgang. | C / `pachtkern/schema/init/11_pachtflaeche_beenden.sql`, `22_vorgang.sql` |
| Pächter löschen | Der Vorgang des Pächters bleibt; der Trigger hält die ganze Zeile fest, und der Vorgang wird mit Grund abgeschlossen. | C / `pachtkern/paechter_entfernen.py` |

### Anmeldeereignisse

Keycloak speichert je Anmeldebereich Anmeldungen, Fehlversuche, Abmeldungen und Passwortänderungen 90 Tage. Verwaltungsereignisse (wer welches Konto oder welche Rolle geändert hat) speichert es ohne Einzelheiten der Konten und ohne Ablauf (W / `deploy/betrieb/realm.sh`). Die Ereignisse sieht die Keycloak-Administration.

### Übersicht aller Protokolle

| Protokoll | Inhalt | Personendaten | Aufbewahrung | Zugriff |
| --- | --- | --- | --- | --- |
| Betriebsprotokoll von API und Worker | eine JSON-Zeile je Anfrage bzw. Ereignis: Zeit, Kommune, Routen-Vorlage, Status, Dauer, Anfrage-Kennung; Fehler nur mit SQLSTATE und Aufrufstelle; Anker der Integritätsprüfung | keine: keine Feldwerte, Suchbegriffe oder Kennungen aus der Adresse | Compose: 5 × 20 MB je Dienst, rotiert | Betrieb |
| Protokoll des Webservers | JSON: Zeit, IP-Adresse, Methode, Pfad ohne Abfrageteil, Status, Größe, Dauer | IP-Adresse | 5 × 20 MB | Betrieb |
| Anmeldeereignisse (Keycloak) | Anmeldung, Fehlversuch, Abmeldung, Passwortänderung: Konto, IP-Adresse, Zeit | Konto, IP-Adresse | 90 Tage | Keycloak-Administration |
| Verwaltungsereignisse (Keycloak) | Änderungen an Konten und Rollen | Konto der verwaltenden Person | ohne Ablauf | Keycloak-Administration |
| Vorgänge `pacht.vorgang_aktion` | jede fachliche Änderung: was, wer, wann, Begründung; ganze Zeilen in technischen Einträgen | ja, auch Bankverbindungen | dauerhaft | lesen: alle mit `lesen` (Bankfelder geschwärzt ohne `bankverbindung_sehen`); Vorgangsjournal, Integritätsprüfung, Auszüge: `vorgaenge_pruefen`; Plugin: alle Datenbankrollen |
| Zugriffsprotokoll `pacht_protokoll.zugriff` | Exporte mit Personendaten, Auskünfte, angesehene Bankverbindungen, Virenfunde, auf Wunsch Lesezugriffe | Kennung und Rollen der Beschäftigten | Vorgabe 365 Tage, mindestens 30 | `vorgaenge_pruefen` |
| Revisions-Log, Löschprotokoll | Änderungen an Pachtflächen, gelöschte Verträge | Bearbeiter, Pächter | dauerhaft | alle mit Leserecht |
| Datenbankprotokoll | Start, Verbindungsfehler, fehlgeschlagene Anweisungen | möglich: PostgreSQL schreibt bei Fehlern die Anweisung mit | 5 × 20 MB | Betrieb |
| Protokoll der Datenbanksicherung | Lauf, Dateien, Prüfsummen, Fehler | nein | über `logrotate`, z. B. 12 Monate | Betrieb |
| Betriebskennzahlen (Prometheus) | Anfragen, Dauer, Hintergrundaufgaben, Pool, Fehlanmeldungen je Kommune und Grund | nein | nach Prometheus | Betrieb |
| Liste der Hintergrundaufgaben | Art, Status, Zähler, Ergebnis; beauftragende Kennung | Kennung | bleibt stehen | eigene Hintergrundaufgaben |

Belege: W / `server/pachtserver/protokoll.py`, `client/nginx-grenzen.conf`, `deploy/betrieb/docker-compose.yml`, `deploy/betrieb/realm.sh`, `server/pachtserver/zugriffsprotokoll.py`, `server/pachtserver/kennzahlen.py`; C / `pachtkern/schema/init/22_vorgang.sql`.

Format, Ebenen und Rotation des Betriebsprotokolls beschreibt Kapitel 7. Die Container-Protokolle rotieren nach Größe, nicht nach Zeit. Wer eine feste Frist braucht (Empfehlung: 90 Tage für Webserver und Anwendung), leitet sie an ein zentrales Protokollsystem und legt dort Frist und Zugriff fest. Alle Protokolle mit Personendaten gehören in das Verzeichnis der Verarbeitungstätigkeiten der Kommune (Zweck: Sicherheit und Nachvollziehbarkeit).

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.10 Datenschutz

### Personendaten im System

| Daten | Wo | Betroffene | Beleg |
| --- | --- | --- | --- |
| Name, Vorname, Anrede, Anschrift, Telefon, E-Mail, Betriebsnummer, Bemerkung | `pacht.partei` | Pächter, Bewirtschafter | C / `pachtkern/schema/init/03_schema_pacht.sql` |
| IBAN, SEPA-Mandat, Kassenzeichen | `pacht.partei` | Pächter | W / `server/pachtserver/bankdaten.py` |
| Eigentümer aus ALKIS | `public.ax_person`, `ax_namensnummer`, Zwischenspeicher `eigentuemer_cache` | Eigentümer von Flurstücken | C / `pachtkern/schema/init/02_public_alkis_mock.sql` |
| Verträge, Scans, sonstige Dokumente | `pacht.dokument` oder Dateiablage der Kommune | Pächter | C / `pachtkern/schema/init/07_dokumente_stammdaten.sql` |
| Vorgänge, Revisions-Log, Löschprotokoll | `pacht.vorgang_aktion`, `fortfuehrung_historie`, `vertrag_loeschung` | Pächter, Beschäftigte | C / `pachtkern/schema/init/22_vorgang.sql` |
| Namen und Anmeldenamen der Bearbeiter | `pacht.ersteller` | Beschäftigte | C / `pachtkern/schema/init/07_dokumente_stammdaten.sql` |
| Zugriffsprotokoll | `pacht_protokoll.zugriff` | Beschäftigte | W / `server/migrationen/0021_zugriffsprotokoll.sql` |
| Außendienst: Außendienst-Aufträge, Erfassungen, Fotos, Standort, Gerät | Tabellen `pacht.aussendienst_*` und Tablets | Beschäftigte, Pächter | W / `server/pachtserver/aussendienst.py` |
| Uploads und Ergebnisse von Hintergrundaufgaben | Server-Zwischenablage `pacht_job.datei` | Pächter | W / `server/pachtserver/zwischenablage.py` |
| Konten, Ereignisse mit IP-Adresse | Keycloak | Beschäftigte | W / `deploy/betrieb/realm.sh` |
| IP-Adressen | Protokoll des Webservers | Beschäftigte, Pächter beim Abruf | W / `client/nginx-grenzen.conf` |
| Persönliche Anmeldung | QGIS-Profil des Arbeitsplatzes | Beschäftigte | Q / `qgis_plugin/kommunal_pacht/core/db.py` |

### Bankverbindung

| Regel | Beleg |
| --- | --- |
| IBAN, Kassenzeichen und SEPA-Mandat sieht nur, wer das Recht `bankverbindung_sehen` hat. Die Felder sind an einer Stelle festgelegt. | W / `server/pachtserver/bankdaten.py` |
| Ohne das Recht schwärzt die API die Felder in Vorgängen, Vertragsvorgang, Vorgangsjournal und Vorgangsauszug: in Texten („IBAN: alt → neu“), Begründungen und Details. | W / `server/pachtserver/bankdaten.py`, `aktionen_schwaerzen` |
| Die Pächterliste liefert nie eine Bankverbindung. | W / `server/pachtserver/main.py`, `paechter_liste` |
| Jedes Ansehen einer Bankverbindung steht im Zugriffsprotokoll. | W / `server/pachtserver/main.py` |
| Außendienst-Pakete enthalten keine Bankverbindung. | W / `server/pachtserver/aussendienst.py` |

### Auskunft

Die Auskunft nach Art. 15 DSGVO erfolgt über das Pächter-Paket (Recht `personendaten_exportieren`). Jede Erzeugung steht im Vorgang des Pächters (Aktion `PAECHTER_AUSKUNFT`) und im Zugriffsprotokoll (Art `auskunft`) (W / `server/pachtserver/paechter_paket.py`, `main.py`).

| Im Pächter-Paket | Nicht im Pächter-Paket |
| --- | --- |
| Name, Nummer, Anrede, Anschrift, Betriebsnummer | Telefon, E-Mail, Bemerkung |
| Verträge mit Pachtlosen, Flächen, Jahrespacht, Fristen | Bankverbindung (IBAN, SEPA-Mandat, Kassenzeichen) |
| Karte mit eigenen Pachtflächen und Flurstücksgrenzen der Umgebung (nur Nummer und Gemarkung) | Eigentümer der Flurstücke |
| Vertragsscan, Lageplan, Vertragstext; sonstige Dokumente nur nach Freigabe (`fuer_paechter`); Dokumente bis 25 MB | Vorgänge |

Beleg: C / `pachtkern/paechter_paket.py`.

Das Paket enthält auf der Seite *Gespeicherte Angaben* auch Kontaktdaten, Bankverbindung, SEPA-Mandat, Kassenzeichen, Bemerkung und die Vorgänge zum Pächter und zu seinen Verträgen, ohne Namen der Bearbeiter (C / `pachtkern/paechter_paket.py`, `daten`).

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verfahren für Auskünfte an Beschäftigte und ALKIS-Eigentümer.

### Aufbewahrung und Löschung

| Daten | Regel | Beleg |
| --- | --- | --- |
| Pächter ohne Vertrag | löschen oder deaktivieren, mit Prüfung aller Bezüge; nur ohne jeden Vertrag, auch ohne älteren Vertragsstand; Begründung laut Aktionskatalog | C / `pachtkern/paechter_entfernen.py` |
| Leeren der Fachdaten (Excel-Import „Bestand ersetzen“, NAS-Import mit `--fachdaten-loeschen`, Wiederherstellung aus GeoPackage) | Dokumente gehen mit. Bei Ablage im Dateisystem werden ihre Dateien nach dem Commit gelöscht, nur unterhalb des Ablageverzeichnisses. Was nicht gelöscht werden kann, meldet der Import. | C / `pachtkern/dokumente.py`, `ablage_dateien` |
| Vorgänge und Protokolle | bleiben vollständig. Bankverbindung und Kontaktdaten stehen darin nicht (nächster Abschnitt). Name und Anschrift bleiben, weil die Aufbewahrungspflicht vorgeht. | C / `pachtkern/paechter_entfernen.py` |
| Konten ausgeschiedener Beschäftigter | deaktivieren, nicht löschen | Abschnitt 8.3 |
| Server-Zwischenablage | 7 Tage | W / `server/pachtserver/vertragsscan.py` |
| Zugriffsprotokoll | Vorgabe 365 Tage, mindestens 30 | W / `server/pachtserver/zugriffsprotokoll.py` |
| Anmeldeereignisse | 90 Tage | W / `deploy/betrieb/realm.sh` |
| Außendienst-Pakete | Server: nach dem Herunterladen, beim Widerruf, beim Ablauf. Gerät: beim Ablauf, Widerruf oder nach 5 falschen PINs; nicht übertragene Erfassungen höchstens 30 Tage nach Ablauf | W / `server/pachtserver/aussendienst.py`, `client/src/aussendienst/speicher.ts` |
| Datenbanksicherungen am Server | Kapitel 7 | – |

Eine automatische Löschfrist für Pächter ohne Vertrag gibt es nicht.

### Personendaten im Vorgangsprotokoll

Vorgänge sind unveränderlich und überdauern den gelöschten Pächter. Damit Bankverbindung und Kontaktdaten nicht mit ihnen stehen bleiben, hält das Protokoll diese Felder nur als Tatsache fest (Core #11; C / `pachtkern/schema/init/22_vorgang.sql`).

| Regel | Umsetzung |
| --- | --- |
| Geschützte Felder | `iban`, `sepa_mandat_ref`, `kassenzeichen_hkr`, `telefon`, `email` der Tabelle `partei` (`pacht.fn_vorgang_geschuetzt`) |
| Neue Einträge | Änderung: „(alter Wert)“ bzw. „(neuer Wert)“, ein leerer Wert bleibt „–“; ganze Zeile (Anlegen, Löschen): „(erfasst)“. Erkannt wird die Änderung am echten Wert, auch ein Wechsel von einer IBAN zur anderen. |
| Ältere Einträge | `pacht.fn_vorgang_personendaten_bereinigen()` entfernt die Werte nachträglich. Nur der Eigentümer des Schemas; vorher muss die Kette ohne Befund sein. Aufruf im Plugin-Betrieb: `python -m pachtkern.schema --vorgaenge-bereinigen` bzw. `make db-update ARGS=--vorgaenge-bereinigen`; in der Web-Anwendung: `python -m pachtserver.verwaltung vorgaenge-bereinigen --kennung <kommune>` (Kapitel 7). Ein zweiter Lauf ändert nichts. |
| Kette bei der Bereinigung | Ein bereinigter Eintrag behält seine Prüfsumme; die Kette und festgehaltene Anker bleiben gültig. Er bekommt eine zweite Prüfsumme über den bereinigten Inhalt (`bereinigt_pruefsumme`). Je Vorgang hält ein neuer, sofort versiegelter Eintrag „Personendaten im Protokoll bereinigt“ (`VORGANG_BEREINIGT`) die bereinigten Einträge und ihre Summe fest. `fn_vorgang_pruefen` meldet einen später veränderten bereinigten Eintrag und jeden als bereinigt gekennzeichneten Eintrag ohne diesen Vermerk. |
| Nicht erfasst | Name, Anschrift, Betriebsnummer und Bemerkung bleiben im Protokoll, bis die Frist zum Pseudonymisieren abgelaufen ist (nächster Abschnitt). |
| Belege | Test: C / `tests/db_protokoll.py`, Abschnitt 13 |

Die Frist für Name und Anschrift steht im Entwurf des Löschkonzepts (nächster Abschnitt).

### Löschkonzept (Entwurf)

**Status: Entwurf (Core #11).** Die Frist von 10 Jahren ist ein Vorschlag des Projekts, keine Festlegung. Verbindlich wird sie erst, wenn die Kommune als Verantwortliche sie beschließt, nach Anhörung ihres Datenschutzbeauftragten und Abgleich mit ihrem Aktenplan. Danach gehört sie ins Verzeichnis der Verarbeitungstätigkeiten (Art. 30 DSGVO).

**Grundsatz:** Personendaten bleiben so lange, wie die Akte zum Pachtverhältnis aufzubewahren ist. Vorschlag: 10 Jahre nach Ende des Kalenderjahres, in dem der letzte Vertrag des Pächters endete. Das orientiert sich an der Aufbewahrung von Buchungsbelegen (z. B. § 147 AO, Haushaltsrecht des Landes); die Pacht ist eine Einnahme der Kommune. Danach werden die Daten gelöscht oder, wo die Prüfkette sie braucht, pseudonymisiert.

| Datenart | Frist (Vorschlag) | Danach | Stand |
| --- | --- | --- | --- |
| Pächter mit Vertrag | solange ein Vertrag läuft | – | umgesetzt: Löschen nur ohne Vertrag (C / `pachtkern/paechter_entfernen.py`) |
| Beendete Verträge, Pachtlose, Revisions-Log | 10 Jahre nach Vertragsende | Vertrag löschen (Löschprotokoll bleibt) | Löschen von Hand möglich (C / `pachtkern/vertrag_loeschen.py`); keine Erinnerung an die Frist |
| Pächter ohne Vertrag | 10 Jahre nach Ende des letzten Vertrags; ohne je einen Vertrag: 1 Jahr nach Anlage | löschen | Löschen von Hand möglich; keine Erinnerung an die Frist |
| Dokumente (Vertragsscan, Lageplan, Vertragstext, sonstige) | wie der Vertrag | mit dem Vertrag löschen, samt Dateien der Ablage | umgesetzt für Leeren der Fachdaten und Löschen einzelner Dokumente |
| Bankverbindung, Kontaktdaten | wie der Pächter; nicht im Vorgangsprotokoll | mit dem Pächter löschen | umgesetzt (vorheriger Abschnitt) |
| Name und Anschrift gelöschter Pächter in Vorgängen, Aufgabennotizen und Löschprotokoll | 10 Jahre nach der Löschung des Pächters (Einstellung, Vorgabe 10) | pseudonymisieren zu „<Partei-Nr.> (gelöscht)“ | umgesetzt, Aufruf von Hand (unten) |
| Vorgänge ohne Personenbezug | dauerhaft (Nachvollziehbarkeit, Prüfkette) | – | umgesetzt |
| Fotos und Erfassungen des Außendienstes | übernommen: wie das Dokument bzw. der Vertrag; nicht übernommen: 30 Tage nach Ablauf des Pakets | löschen | Gerät umgesetzt; Server: nicht übernommene Erfassungen ohne Frist |
| Namen der Bearbeiter (`ersteller`, Vorgänge) | solange die Vorgänge bestehen | – | Konten werden deaktiviert, nicht gelöscht (8.3) |
| Zugriffsprotokoll, Anmeldeereignisse, Server-Zwischenablage | 365 Tage, 90 Tage, 7 Tage | automatisch löschen | umgesetzt (Tabelle oben) |
| ALKIS-Eigentümer | Stand des letzten NAS-Imports | wird beim nächsten Import ersetzt | umgesetzt |
| Datenbanksicherungen | Kapitel 7 | überschreiben bzw. löschen | Betrieb der Kommune |

### Pseudonymisieren gelöschter Pächter

Ein Pächter lässt sich erst löschen, wenn er keinen Vertrag mehr hat. Sein Vorgang bleibt. Nach Ablauf der Frist ersetzt `pacht.fn_paechter_pseudonymisieren()` Name und Anschrift durch „<Partei-Nr.> (gelöscht)“, z. B. „P-2026-001 (gelöscht)“. Die Partei-Nr. bleibt: Über sie findet die Kommune die Papierakte, solange es sie gibt (C / `pachtkern/schema/init/22_vorgang.sql`).

| Regel | Umsetzung |
| --- | --- |
| Frist | Einstellung `datenschutz.pseudonymisieren_jahre`, Vorgabe 10 Jahre, gerechnet ab dem Eintrag „Pächter gelöscht“. Geschützte Einstellung: ändern dürfen nur die Verwaltung und der Eigentümer (Abschnitt 8.3). |
| Fällig | Pächter gelöscht, Löschung älter als die Frist, noch nicht pseudonymisiert. Ein Pächter mit derselben ID in `partei` (z. B. nach einer Wiederherstellung) ist nicht fällig. |
| Vorgang des Pächters | Bezeichnung, Abschlussgrund, Texte und Begründungen: jeder Name, unter dem der Pächter dort stand, auch vor einer Namensänderung. Details: Anrede, Name, Vorname, Betriebsnummer, Anschrift und Bemerkung werden „(pseudonymisiert)“. Änderungstexte werden neu gebildet. |
| Andere Vorgänge | Einträge, die den Pächter über `paechter_id`, `alt`, `neu`, `von` oder `nach` nennen: Vertrag angelegt, Pächterwechsel, Vertrag übernommen bzw. abgegeben, Altbestand. Der Name eines anderen Pächters bleibt. |
| Aufgabennotizen | „Pächter <Name> (<Nr.>) gelöscht …“ wird „Pächter <Nr.> gelöscht …“. |
| Löschprotokoll | Spalte `paechter` gelöschter Verträge des Pächters |
| Prüfkette | wie bei der Bereinigung: neue Prüfsumme über den geänderten Inhalt, je Vorgang ein versiegelter Vermerk „Personendaten im Protokoll bereinigt“ (Anlass `pseudonymisierung`). War ein Eintrag schon bereinigt, hält der neue Vermerk die frühere Prüfsumme fest (`vorher`); so bleibt auch der ältere Vermerk nachprüfbar. Vorher muss die Kette ohne Befund sein. |
| Rechte | nur der Eigentümer des Schemas, auch für den Probelauf |
| Aufruf im Plugin-Betrieb | `make db-update ARGS="--pseudonymisieren --probelauf"` listet die fälligen Pächter, `make db-update ARGS=--pseudonymisieren` führt aus; `--pseudonym-frist <Jahre>` ändert vorher die Frist (Kapitel 7) |
| Aufruf in der Web-Anwendung | `python -m pachtserver.verwaltung pseudonymisieren --kennung <kommune> [--probelauf] [--frist <Jahre>]` (Kapitel 7) |
| Grenzen | Frei geschriebene Texte (Begründungen, Notizen) ändern sich nur, wo der Name wörtlich steht. Namen unter 3 Zeichen bleiben. Datenbanksicherungen und GeoPackage-Sicherungen von vor dem Lauf enthalten die Namen weiter (Kapitel 7). Einen automatischen Auftrag gibt es nicht. |
| Belege | Test: C / `tests/db_protokoll.py`, Abschnitt 14; W / `server/tests/test_vorgang_personendaten.py` |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Beschluss der Frist durch die Kommune, Stellungnahme des Datenschutzbeauftragten, Eintrag im Verzeichnis der Verarbeitungstätigkeiten und Abgleich mit den Aufbewahrungsfristen des Aktenplans.

### Datenabflüsse nach außen

| Abruf | Wer ruft ab | Was der Anbieter sieht | Beleg |
| --- | --- | --- | --- |
| Grundkarte basemap.de (`sgx.geodatenzentrum.de`) | Server beim Packen von Außendienst-Paketen und im Druck; Browser in der Karte | Server: Adresse des Servers und Kartenausschnitt. Browser: IP-Adresse und Kartenausschnitt | W / `server/pachtserver/karte.py` |
| Freie Dienste (TopPlusOpen, Schutzgebiete, Luftbilder der Länder, Esri-Luftbild) | Browser und Server; je Kommune einschaltbar, Vorgabe aus | IP-Adresse und Kartenausschnitt | W / `server/pachtserver/kartendienste.py` |
| Eigene Kartendienste | Browser und Server | IP-Adresse und Kartenausschnitt; interne Dienste sind nur im Netz der Kommune sichtbar | W / `server/pachtserver/kartendienste.py` |
| Pächter-Paket online | Browser des Pächters | IP-Adresse und Kartenausschnitt bei basemap.de; ohne Netz nur Flurstücksgrenzen | C / `pachtkern/web/paechter_paket.html` |
| E-Mail des Pächter-Pakets | Worker an den Mailserver der Kommune | Paket (verschlüsselt), Adresse des Pächters | W / `server/pachtserver/paechter_paket.py` |
| Plugin | keine Cloud-Dienste; Texterkennung, PDF-Verarbeitung und Lageplan laufen am Arbeitsplatz | – | Kapitel 1, Abschnitt 1.5 |

Vor dem Einschalten eines freien Dienstes prüft die Fachadministration Lizenz und Quellenvermerk beim Anbieter.

### Keine echten Daten in den Repositories

| Regel | Beleg |
| --- | --- |
| Keine echten Katasterdaten, Pächterdaten oder Vertragsscans in den Repositories, auch nicht in Tests, Fixtures oder Screenshots. Beispiele nutzen den Demobestand „Musterstadt“ oder frei erfundene Daten. | – |
| Von Git ausgeschlossen: ALKIS- und NAS-Rohdaten (`*.xml`, `*.nas`, `*.gml`, `*.gfs`), Archive (`*.zip`, `*.gz`, `*.7z`), Shape-Dateien, GeoPackages, `data/`, `alkis_data/`, QGIS-Projekte (`*.qgs`, `*.qgz`) und Muster für Pachtlisten einer Pilotkommune. Ausnahme: erfundene NAS-Testdateien des Demobestands. | `.gitignore` der drei Repositories |
| Ein Test sucht im Kern-Repository nach Ortsangaben der Pilotkommune. Die Begriffe stehen kodiert im Test. | C / `tests/test_kern.py`, `test_keine_pilotdaten` |

### Verzeichnis, Folgenabschätzung, Auftragsverarbeitung

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verzeichnis der Verarbeitungstätigkeiten (Zwecke, Rechtsgrundlagen, Empfänger, Fristen) einschließlich Außendienst und Protokollen.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Schwellwertprüfung bzw. Datenschutz-Folgenabschätzung.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Muster für einen Vertrag zur Auftragsverarbeitung, wenn ein Rechenzentrum betreibt.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.11 Lieferkette

### Web-Anwendung

| Thema | Regel | Beleg |
| --- | --- | --- |
| Basis-Images | per Digest: `python:3.12-slim`, `node:22-alpine`, `nginxinc/nginx-unprivileged:1.31-alpine`; Sicherheitsupdates beim Bau (`apt-get upgrade`, `apk upgrade`) | W / `server/Dockerfile`, `client/Dockerfile` |
| Images im Betrieb | per Digest: `postgis/postgis:16-3.4`, `quay.io/keycloak/keycloak:26.8.2`, `certbot/certbot:v5.10.0` | W / `deploy/betrieb/docker-compose.yml` |
| Images im Helm-Chart | aus der eigenen Registry; per Digest, wenn `images.*.digest` gesetzt ist, sonst Tag | W / `deploy/helm/pachtverwaltung/values.yaml`, `templates/_helpers.tpl` |
| Python-Pakete | Lock-Dateien mit SHA-256-Prüfsummen (`requirements.txt`, `requirements-test.txt`, erzeugt mit `uv pip compile --generate-hashes`); Installation mit `--require-hashes --no-deps` | W / `server/requirements.txt`, `server/Dockerfile` |
| Datenbanktreiber | `psycopg2-binary` (2.9.13) statt eines Baus aus dem Quelltext. Die Wheels bringen eine aktuelle libpq und OpenSSL mit; `pip-audit` und Trivy prüfen sie. Ein Bau aus dem Quelltext bräuchte Compiler und Header im Image und brächte im Container keinen Vorteil. Bei einem Betrieb ohne Container ist die Wahl erneut zu prüfen. | W / `server/pyproject.toml`, `server/requirements.txt` |
| npm-Pakete | `package-lock.json`, Installation mit `npm ci` | W / `client/Dockerfile` |
| Kern | Git-Submodul mit festem Commit | Kapitel 1, Abschnitt 1.6 |
| GitHub Actions | per Commit-SHA; Werkzeug-Images (Trivy, Helm, kubeconform, gitleaks) per Digest; Rechte des Workflows nur `contents: read`; `persist-credentials: false` | W / `.github/workflows/web.yml` |
| Schwachstellen in Abhängigkeiten | `pip-audit` gegen die Lock-Datei, `npm audit --audit-level=moderate`; ein Fund lässt den Lauf scheitern | W / `.github/workflows/web.yml`, Job `abhaengigkeiten` |
| Schwachstellen in Images | Trivy prüft beide Betriebs-Images; behebbare hohe und kritische Schwachstellen (Betriebssystem und Python-Pakete) lassen den Lauf scheitern | W / `.github/workflows/web.yml`, Job `images` |
| Stückliste (SBOM) | je Image CycloneDX, als Artefakt 90 Tage aufbewahrt | W / `.github/workflows/web.yml`, Job `images` |
| Geheimnisse | gitleaks über die ganze Historie | Abschnitt 8.8 |
| Betriebsdateien | CI prüft Skripte, Compose-Datei, nginx-Konfiguration mit TLS und Helm-Chart (lint, template, kubeconform) | W / `.github/workflows/web.yml`, Job `images` |
| Dependabot | wöchentlich montags, Ziel `dev`: pip (`/server`), npm (`/client`), Docker (`/server`, `/client`), Docker Compose (`/deploy/compose`, `/deploy/betrieb`), GitHub Actions; Minor- und Major-Wechsel von PostGIS nur von Hand | W / `.github/dependabot.yml` |

Trivy läuft als Image per Digest, nicht über die GitHub Action (Lieferketten-Vorfall bei der Action, GHSA-69fq-xp46-6x23). Die Images selbst werden nicht signiert.

### Kern

| Thema | Stand | Beleg |
| --- | --- | --- |
| Pflichtabhängigkeiten | keine | C / `pyproject.toml` |
| Optionale Abhängigkeiten | Extra `alle`: `psycopg2-binary` ab 2.9.6, `numpy` ab 1.24, `pypdfium2` ab 4.25, `cryptography` ab 42; keine Lock-Datei (die Fassungen legen Web-Anwendung und QGIS fest) | C / `pyproject.toml` |
| Mitgelieferte Bibliothek | Leaflet 1.9.4 für das Pächter-Paket | C / `pachtkern/web/leaflet/leaflet.js` |
| GitHub Actions | per Commit-SHA; Rechte des Workflows nur `contents: read`; `persist-credentials: false` | C / `.github/workflows/ci.yml` |
| Images der CI | per Digest (`postgis/postgis:16-3.4`, gitleaks) | C / `.github/workflows/ci.yml`, `Makefile` |
| Schwachstellen, SBOM | `pip-audit` der jeweils neuesten Fassungen des Extras `alle`, Stückliste CycloneDX als Artefakt (90 Tage); ein Fund lässt den Lauf scheitern | C / `.github/workflows/ci.yml`, Job `pruefung`; `make pruefen` |
| Codeprüfung | `bandit` ab mittlerer Schwere, ohne B608 (SQL aus Tabellen- und Spaltennamen des Quelltexts; die Stellen stehen im Bericht als Artefakt); ein Fund lässt den Lauf scheitern | C / `.github/workflows/ci.yml`, Job `pruefung` |
| Geheimnisse | gitleaks über die ganze Historie | C / `.github/workflows/ci.yml`, Job `pruefung` |
| Dependabot | wöchentlich montags, Ziel `dev`: GitHub Actions | C / `.github/dependabot.yml` |
| Demobestand | getrennt vom Basisschema in `pachtkern/schema/demo/`; `schema/init/` als `docker-entrypoint-initdb.d` ergibt eine Datenbank ohne Demodaten | C / `pachtkern/schema/__init__.py` |

Die Web-Anwendung legt die Fassungen der Abhängigkeiten des Kerns in ihren eigenen Lock-Dateien fest. Im Plugin bringt QGIS die Bibliotheken mit.

### Plugin

| Thema | Stand | Beleg |
| --- | --- | --- |
| Kern | Git-Submodul mit festem Commit; im ZIP als Kopie | Kapitel 1, Abschnitt 1.2 |
| pypdfium2 | Version 5.15.2, Wheels von festen PyPI-Adressen, SHA-256 geprüft; die CI installiert dieselbe Fassung mit `--require-hashes` | Q / `scripts/vendor_ocr.py` |
| Tesseract unter Windows | wird aus einer lokalen Installation (Installer der UB Mannheim) übernommen; die Herkunft prüft die Person, die das Paket baut (Prüfsumme des Installers). Das Skript gibt die Prüfsumme von `tesseract.exe` aus | Q / `scripts/vendor_ocr.py` |
| Mitgelieferte Komponenten im Paket | nur Dateien aus der Prüfsummenliste `SHA256SUMS`, jede beim Paketbau geprüft | Q / `scripts/package_plugin.py` |
| Inhalt des Pakets | nur in Git versionierte Dateien von Plugin und Kern, ohne Demobestand; `make release` nur auf dem Tag ohne lokale Änderungen; SHA-256 neben dem ZIP, keine Signatur | Q / `scripts/package_plugin.py` |
| Programmsuche der Texterkennung | `tesseract`, `pdftotext`, `pdfinfo` nur aus absoluten Verzeichnissen von `PATH`, nie aus dem Arbeitsverzeichnis | C / `pachtkern/pdf_lesen.py` |
| Tesseract unter Linux | Systempaket der Distribution | Kapitel 6.9 |
| GitHub Actions | per Commit-SHA; Rechte des Workflows nur `contents: read`; `persist-credentials: false` | Q / `.github/workflows/plugin.yml` |
| Container der CI | per Digest (`qgis/qgis:3.40`, `postgis/postgis:16-3.4`, gitleaks) | Q / `.github/workflows/plugin.yml` |
| Python-Pakete der CI | Kern mit Extra `alle` ohne Versionsangabe (Job `paket`); pypdfium2 mit Version und Prüfsumme (Job `tests`) | Q / `.github/workflows/plugin.yml` |
| Schwachstellen, SBOM | `pip-audit` der mitgelieferten Python-Pakete, Stückliste CycloneDX als Artefakt (90 Tage); `bandit` über Plugin und Skripte ab mittlerer Schwere; ein Fund lässt den Lauf scheitern | Q / `.github/workflows/plugin.yml`, Job `pruefung`; `make pruefen` |
| Geheimnisse | gitleaks über die ganze Historie | Q / `.github/workflows/plugin.yml`, Job `pruefung` |
| Dependabot | wöchentlich montags, Ziel `dev`: GitHub Actions, Docker Compose (`docker-compose.yml`); Minor- und Major-Wechsel von PostGIS nur von Hand. Die Images der CI und pypdfium2 hebt, wer den PR bearbeitet, mit an | Q / `.github/dependabot.yml` |

Das Plugin-ZIP trägt eine SHA-256-Prüfsumme (`.sha256`), aber keine Signatur. [TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Weg der Verteilung an die Arbeitsplätze und wer dort die Prüfsumme abgleicht.

<p align="center"><img src="assets/elemente/trenner.svg" width="720" alt=""></p>

## 8.12 Bekannte Grenzen und offene Punkte

Die Tabelle nennt Grenzen, die Code oder Konfiguration zeigen. Die Bewertung nach ASVS und Grundschutz steht in Kapitel 9.

| Teil | Grenze | Abschnitt |
| --- | --- | --- |
| Plugin | Das Datenbank-Passwort ist nur so gut geschützt wie das Master-Passwort von QGIS. | 8.2 |
| Plugin | `akteur` im Vorgang ist der Anmeldename des Rechners; verlässlich ist nur `db_benutzer`. Sammelkonten entwerten die Prüfspur. | 8.2, 8.9 |
| Plugin | Für den lokalen Container gilt ohne Angabe die Vorgabe von libpq (`prefer`), nicht `require`. | 8.4 |
| Plugin, Web | Die Datenbank prüft die Begründungspflicht nur für Verbindungen der Anwendungen. Kartenbearbeitung in QGIS und Skripte mit eigener Verbindung sind ausgenommen, ebenso Geometrie- und Systemaktionen. Jeder nicht leere Text gilt als Begründung. | 8.9 |
| Plugin | Der Anker der Integritätsprüfung liegt im QGIS-Profil des Arbeitsplatzes. Wer dort schreiben kann, kann ihn ändern; an einem anderen Arbeitsplatz beginnt die Prüfung ohne Anker. | 8.9 |
| Plugin | Exporte und Lesezugriffe am Plugin stehen in keinem Zugriffsprotokoll. | 8.9 |
| Web | Die feinen Rechte der Rollen setzt die API durch; der technische Datenbankbenutzer hat `pacht_verwaltung`. | 8.1 |
| Web | Verbindungen im internen Netz (nginx → API, nginx → Keycloak, API → Keycloak, Prometheus → API) und zur Keycloak-Datenbank laufen ohne TLS. | 8.4 |
| Web | Vor sensiblen Aktionen (Bestand ersetzen, Löschen) gibt es Begründungspflicht, aber keine erneute Anmeldung und kein Vier-Augen-Prinzip. | 8.9 |
| Web | Die Passwortregel von Keycloak gleicht nicht mit Listen kompromittierter Passwörter ab. | 8.2 |
| Web | `pacht_auswertung_login` und `pacht_bestand_login` sind je Server einmal vorhanden und haben Zugang zu allen Kommunen des Servers. | 8.3 |
| Web | Ohne `PACHT_MANDANTEN_SCHLUESSEL` nutzt eine Kommune den gemeinsamen Benutzer `pacht_app`. | 8.3 |
| Web | `pacht_bestand` darf beim Einspielen einer GeoPackage-Sicherung die Vorgänge ersetzen. | 8.9 |
| Web | Der Virenscanner ist optional. | 8.7 |
| Web | Lesezugriffe stehen nur im Zugriffsprotokoll, wenn die Kommune es einschaltet. | 8.9 |
| Web | Ohne `PACHT_KENNZAHLEN_TOKEN` schützt nur das interne Netz die Betriebskennzahlen. | 8.5 |
| Web | Ohne Geräteverwaltung ist die PIN eines Außendienst-Pakets offline angreifbar. | 8.4 |
| Web | Die Images werden nicht signiert. | 8.11 |
| Alle | Die Datenbanken und Datenbanksicherungen am Server sind nicht verschlüsselt; Schutz nur über die Verschlüsselung des Datenträgers. | 8.4 |
| Alle | Für Pächter ohne Vertrag gibt es keine automatische Löschfrist. | 8.10 |
| Kern | Abhängigkeiten nur mit Untergrenze, ohne Lock-Datei; bandit-Regel B608 nicht im Prüftor. | 8.11 |
| Plugin | Das Plugin-ZIP ist nicht signiert, nur mit Prüfsumme versehen. Die Herkunft von Tesseract für Windows prüft das Skript nicht selbst. | 8.11 |

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Ergebnis eines externen Penetrationstests.

[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen] Verfahren für Sicherheitsvorfälle (Meldewege, Zuständigkeiten, Fristen) und für die Meldung von Schwachstellen.
