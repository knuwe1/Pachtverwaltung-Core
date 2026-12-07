<!-- corporate-design:kopf -->
<div align="center">

<img src="docs/assets/banner/banner-core.svg" width="100%" alt="Pachtverwaltung-Core">

<img src="docs/assets/badges/version-core.svg" alt="Version 1.2.1"> <img src="docs/assets/badges/python.svg" alt="Python ab 3.10"> <img src="docs/assets/badges/postgis.svg" alt="PostgreSQL 16 / PostGIS 3.4">

</div>

<table align="center"><tr>
<td align="center" width="33%"><img src="docs/assets/logos/core.svg" width="28" height="28" alt=""><br><b>Pachtverwaltung-Core</b><br><sub>hier</sub></td>
<td align="center" width="33%"><a href="https://github.com/knuwe1/Pachtverwaltung-Web"><img src="docs/assets/logos/web.svg" width="28" height="28" alt=""><br>Pachtverwaltung-Web</a><br><sub>&nbsp;</sub></td>
<td align="center" width="33%"><a href="https://github.com/knuwe1/Pachtverwaltung-QGIS"><img src="docs/assets/logos/qgis.svg" width="28" height="28" alt=""><br>Pachtverwaltung-QGIS</a><br><sub>&nbsp;</sub></td>
</tr></table>
<!-- /corporate-design:kopf -->

# Pachtverwaltung-Core

Kern der Kommunalen Pachtverwaltung: Python-Paket `pachtkern` mit den Fachdiensten ohne QGIS, dem Basisschema der Datenbank und der Schema-Aktualisierung. Die Web-Anwendung (**Pachtverwaltung-Web**) und das QGIS-Plugin (**Pachtverwaltung-QGIS**) binden dieses Repository als Git-Submodul `kern/` ein.

**Dokumentation:** [docs/README.md](docs/README.md) – die Dokumentation des Gesamtsystems aus allen drei Repositories.

```bash
make test          # Tests in einem Python-Container
make schema-test   # Basisschema und Datenbank-Update gegen eine Wegwerf-Datenbank
```

Branches: `dev` (Entwicklung, Pull Requests), `test`, `main`.

## Lizenz

Copyright 2026 Knut Wehr und Jens Rieso. Lizenziert unter der [Apache License 2.0](LICENSE); Urheber, Ursprung und Komponenten Dritter stehen in [NOTICE](NOTICE). Wer das Paket weitergibt, gibt `LICENSE` und `NOTICE` mit.

Leaflet 1.9.4 liegt unter `pachtkern/web/leaflet/` bei (BSD-2-Clause, Lizenztext dort). Jedes Pächter-Paket enthält den vollständigen Lizenztext von Leaflet und den Lizenzhinweis des Kerns im Kommentar am Anfang der HTML-Datei.
