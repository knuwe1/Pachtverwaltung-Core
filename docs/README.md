<!-- corporate-design:kopf -->
<div align="center">

<img src="assets/banner/banner-suite.svg" width="100%" alt="Pachtverwaltung">

</div>

<table align="center"><tr>
<td align="center" width="33%"><a href="https://github.com/knuwe1/Pachtverwaltung-Core"><img src="assets/logos/core.svg" width="28" height="28" alt=""><br>Pachtverwaltung-Core</a><br><sub>&nbsp;</sub></td>
<td align="center" width="33%"><a href="https://github.com/knuwe1/Pachtverwaltung-Web"><img src="assets/logos/web.svg" width="28" height="28" alt=""><br>Pachtverwaltung-Web</a><br><sub>&nbsp;</sub></td>
<td align="center" width="33%"><a href="https://github.com/knuwe1/Pachtverwaltung-QGIS"><img src="assets/logos/qgis.svg" width="28" height="28" alt=""><br>Pachtverwaltung-QGIS</a><br><sub>&nbsp;</sub></td>
</tr></table>
<!-- /corporate-design:kopf -->

# Dokumentation Kommunale Pachtverwaltung

Diese Dokumentation beschreibt das Gesamtsystem aus den drei Repositories **Pachtverwaltung-Core**, **Pachtverwaltung-Web** und **Pachtverwaltung-QGIS**. Sie ist die einzige Dokumentation des Systems.

## Kapitel

| Nr. | Kapitel | Inhalt | Vor allem für |
| --- | --- | --- | --- |
| 1 | [Systemüberblick und Architektur](01-systemueberblick.md) | Zweck, die drei Repositories, Zusammenspiel, Leitlinien, Versionen | alle |
| 2 | [Kern](02-kern.md) | Fachregeln, Datenmodell, Schema, Schnittstellen des Pakets `pachtkern` | Entwicklung, Architektur |
| 3 | [Web-Anwendung: Bedienung](03-web-bedienung.md) | Handbuch für die Arbeit im Browser und auf dem Tablet | Anwender |
| 4 | [Web-Anwendung: Technik](04-web-technik.md) | Aufbau, API, Mandanten, Migrationen, Hintergrundaufgaben, Tests | Entwicklung, Architektur |
| 5 | [QGIS-Plugin: Bedienung](05-plugin-bedienung.md) | Handbuch für die Arbeit in QGIS | Anwender |
| 6 | [QGIS-Plugin: Technik](06-plugin-technik.md) | Aufbau, Oberfläche, Verbindung, Paketierung, Tests | Entwicklung, Architektur |
| 7 | [Betrieb](07-betrieb.md) | Voraussetzungen, Build, Konfiguration, Einrichtung, Update, Überwachung, Datenbanksicherung, Fehlerbehebung | Betrieb, Rechenzentrum |
| 8 | [Sicherheit](08-sicherheit.md) | Anmeldung, Rechte, Verschlüsselung, Prüfspur, Datenschutz, Lieferkette | IT-Sicherheit, Prüfung |
| 9 | [Nachweise](09-nachweise.md) | BSI-Grundschutz, ASVS, Abnahmen, Barrierefreiheit | IT-Sicherheit, Prüfung |
| 10 | [Glossar](10-glossar.md) | Fach- und Technikbegriffe | alle |

Jedes Thema steht an genau einer Stelle. Betrieb steht nur in Kapitel 7, Sicherheit nur in Kapitel 8.

## Schreibweise

- **Belege.** Technische Aussagen nennen die Datei im Code oder in der Konfiguration, aus der sie stammen. `C` steht für Pachtverwaltung-Core, `W` für Pachtverwaltung-Web, `Q` für Pachtverwaltung-QGIS. Beispiel: W / `server/pachtserver/migration.py`.
- **Lücken** sind so markiert: `[TODO: Information in Quell-Repos nicht vorhanden – bitte durch Fachabteilung ergänzen]`.
- **Stand.** Beschrieben ist der Branch `dev` der drei Repositories (Core `d370a40`, Web `1c88399`, QGIS `5833d50`).
- **Keine Geheimnisse.** Die Dokumentation nennt Namen von Variablen und Konten, aber keine Passwörter.
