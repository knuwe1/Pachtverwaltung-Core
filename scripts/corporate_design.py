"""Erzeugt die SVG-Assets des Corporate Designs „Pachtverwaltung“ nach docs/assets/: Signet, Modul-Icons, Banner,
Trenner und Badges. Jedes SVG trägt die hellen Farben als Attribute und schaltet per prefers-color-scheme auf die
dunklen um. Aufruf: python3 scripts/corporate_design.py

Pachtverwaltung-Web und Pachtverwaltung-QGIS tragen eine Kopie ihres Banners, der drei Modul-Icons und ihrer Badges
unter .github/assets/ (GitHub zeigt in einer README keine Bilder aus dem Submodul kern/). Nach einer Änderung hier –
etwa einer neuen Version in den Badges und Bannern – die Kopien dort ersetzen.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "assets"
FONT = "Inter, 'Segoe UI', system-ui, -apple-system, Roboto, 'Helvetica Neue', Arial, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, 'SFMono-Regular', Consolas, 'DejaVu Sans Mono', monospace"

# Palette (hell / dunkel)
P = dict(
    ink=("#0f172a", "#e2e8f0"), ink2=("#475569", "#94a3b8"), ground=("#f8fafc", "#0d1117"),
    surface=("#ffffff", "#161b22"), line=("#e2e8f0", "#30363d"), tint=("#eef2f7", "#1c2430"),
    core=("#2f4b7c", "#93b4e6"), web=("#0f766e", "#5eead4"), qgis=("#2f7d3f", "#86d39a"),
    gold=("#b7791f", "#f5c451"),
)
MODUL = {"core": ("Core", "core"), "web": ("Web", "web"), "qgis": ("QGIS", "qgis")}

# Flurstück-Umriss (aus dem Icon-Set „Feldlinie“: unregelmäßiges Sechseck im 64er-Raster) und innere Grenze
PARZELLE = "7,15 31,4 59,13 60,49 35,60 4,51"
GRENZE = "12,18 31,9.5 54,17 54.5,46 34,54.5 9.5,47"


def stil(klassen: dict[str, tuple[str, str, str]]) -> str:
    """Nur die dunkle Variante als CSS (prefers-color-scheme); die hellen Farben stehen als Attribute am Element,
    damit auch Renderer ohne CSS (QtSvg, Vorschauen) das Bild richtig zeigen."""
    dunkel = "".join(f".{k}{{{eig}:{P[f][1]}}}" for k, (eig, f, _) in klassen.items())
    return f"<style>@media (prefers-color-scheme:dark){{{dunkel}}}</style>"


def signet(x=0, y=0, s=1.0, modul=None) -> str:
    """Signet: Flurstück mit gestrichelter Grenze; Modul-Icons mit einem Zeichen im Inneren."""
    farbe = f"m-{modul}" if modul else "m-ink"
    innen = ""
    if modul == "core":    # Datenbasis: drei Schichten
        innen = "".join(f'<rect class="fill-{modul}" x="21" y="{y0}" width="22" height="5" rx="2.5"/>' for y0 in (23, 31, 39))
    elif modul == "web":   # Fachanwendung im Browser: Fenster mit Kopfleiste
        innen = (f'<rect class="str-{modul}" x="19" y="22" width="26" height="22" rx="3" fill="none" stroke-width="3"/>'
                 f'<line class="str-{modul}" x1="19" y1="29" x2="45" y2="29" stroke-width="3"/>')
    elif modul == "qgis":  # Geodaten: Kartennadel
        innen = (f'<path class="fill-{modul}" d="M32 20c-6.1 0-10.5 4.6-10.5 10.4 0 7.4 10.5 16.1 10.5 16.1s10.5-8.7 10.5-16.1C42.5 24.6 38.1 20 32 20z"/>'
                 f'<circle class="fill-ground" cx="32" cy="30.5" r="3.8"/>')
    return (f'<g transform="translate({x} {y}) scale({s})">'
            f'<polygon class="{farbe}" points="{PARZELLE}" fill="none" stroke-width="4.2" stroke-linejoin="round"/>'
            f'<polygon class="str-gold" points="{GRENZE}" fill="none" stroke-width="2" stroke-dasharray="4 3.2" stroke-linejoin="round"/>'
            f'{innen}</g>')


KLASSEN = {
    "m-ink": ("stroke", "ink", ""), "m-core": ("stroke", "core", ""), "m-web": ("stroke", "web", ""), "m-qgis": ("stroke", "qgis", ""),
    "str-gold": ("stroke", "gold", ""), "str-core": ("stroke", "core", ""), "str-web": ("stroke", "web", ""), "str-qgis": ("stroke", "qgis", ""),
    "str-line": ("stroke", "line", ""), "fill-core": ("fill", "core", ""), "fill-web": ("fill", "web", ""), "fill-qgis": ("fill", "qgis", ""),
    "fill-ground": ("fill", "ground", ""), "fill-surface": ("fill", "surface", ""), "fill-tint": ("fill", "tint", ""),
    "fill-ink": ("fill", "ink", ""), "fill-ink2": ("fill", "ink2", ""), "fill-gold": ("fill", "gold", ""),
}


def schreibe(pfad: str, inhalt: str) -> None:
    import re
    def hell(m):
        eig, f, _ = KLASSEN[m.group(1)]
        return f'{eig}="{P[f][0]}" class="{m.group(1)}"'
    inhalt = re.sub(r'class="([a-z0-9-]+)"', hell, inhalt)
    p = OUT / pfad
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(inhalt, encoding="utf-8")


def icon(modul=None, titel="Pachtverwaltung") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" role="img" aria-label="{titel}">'
            f'<title>{titel}</title>{stil(KLASSEN)}{signet(modul=modul)}</svg>\n')


# Hintergrundmuster der Banner: Flurstücksraster aus unregelmäßigen Polygonen (Liniengrafik)
FLUR = [
    "0,40 70,18 150,34 140,110 60,124 0,100", "150,34 238,10 300,52 282,120 196,128 140,110",
    "300,52 380,30 440,70 420,146 332,150 282,120", "60,124 140,110 196,128 190,206 100,222 40,196",
    "196,128 282,120 332,150 320,226 236,240 190,206", "332,150 420,146 470,190 452,240 320,240 320,226",
    "0,100 60,124 40,196 0,214", "440,70 500,60 520,150 470,190 420,146",
]


def banner(modul: str, untertitel: str, zeile2: str) -> str:
    name, farbe = MODUL[modul]
    flaechen = "".join(f'<polygon class="str-line" points="{pts}" fill="none" stroke-width="1.5" stroke-linejoin="round"/>' for pts in FLUR)
    hervor = (f'<polygon class="fill-tint" points="{FLUR[4]}"/>'
              f'<polygon class="m-{farbe}" points="{FLUR[4]}" fill="none" stroke-width="3" stroke-linejoin="round"/>'
              f'<polygon class="str-gold" points="204,136 280,129 324,155 313,220 239,232 198,203" fill="none" stroke-width="1.6" stroke-dasharray="6 5" stroke-linejoin="round"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 240" width="1200" height="240" role="img" aria-label="Pachtverwaltung-{name}">
<title>Pachtverwaltung-{name}</title>{stil(KLASSEN)}
<rect class="fill-ground" width="1200" height="240" rx="12"/>
<defs><clipPath id="ausschnitt"><rect x="0" y="0" width="520" height="240" rx="12"/></clipPath></defs>
<g transform="translate(680 0)" clip-path="url(#ausschnitt)">{flaechen}{hervor}</g>
<rect class="fill-{farbe}" x="0" y="0" width="8" height="240"/>
{signet(64, 64, 1.75, modul)}
<text x="200" y="110" font-family="{FONT}" font-size="46" font-weight="650" letter-spacing="-0.5" class="fill-ink">Pachtverwaltung<tspan class="fill-{farbe}" font-weight="400">-{name}</tspan></text>
<text x="202" y="148" font-family="{FONT}" font-size="19" class="fill-ink2">{untertitel}</text>
<text x="202" y="178" font-family="{MONO}" font-size="14" letter-spacing="0.4" class="fill-ink2">{zeile2}</text>
</svg>
'''


def suite() -> str:
    """Zusammenhang der drei Repositories: Web und QGIS binden Core als Git-Submodul kern/ ein."""
    def knoten(x, modul, zeile):
        name, f = MODUL[modul]
        return (f'<rect class="fill-surface" x="{x}" y="{70 if modul != "core" else 150}" width="300" height="64" rx="10"/>'
                f'<rect class="m-{f}" x="{x}" y="{70 if modul != "core" else 150}" width="300" height="64" rx="10" fill="none" stroke-width="2"/>'
                f'{signet(x + 14, (70 if modul != "core" else 150) + 9, 0.72, modul)}'
                f'<text x="{x + 76}" y="{(70 if modul != "core" else 150) + 30}" font-family="{FONT}" font-size="20" font-weight="650" class="fill-ink">{name}</text>'
                f'<text x="{x + 76}" y="{(70 if modul != "core" else 150) + 50}" font-family="{FONT}" font-size="13" class="fill-ink2">{zeile}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 240" width="1200" height="240" role="img" aria-label="Pachtverwaltung: Core, Web und QGIS">
<title>Pachtverwaltung: Core, Web und QGIS</title>{stil(KLASSEN)}
<rect class="fill-ground" width="1200" height="240" rx="12"/>
{signet(48, 40, 1.25, None)}
<text x="140" y="74" font-family="{FONT}" font-size="30" font-weight="650" class="fill-ink">Pachtverwaltung</text>
<text x="140" y="100" font-family="{FONT}" font-size="15" class="fill-ink2">Kommunale Pachtverwaltung</text>
{knoten(470, "web", "Web-Anwendung")}
{knoten(850, "qgis", "QGIS-Plugin")}
{knoten(660, "core", "Paket pachtkern")}
<path class="str-line" d="M620 134 V168 H660 M1000 134 V168 H960" fill="none" stroke-width="2"/>
<text x="140" y="196" font-family="{MONO}" font-size="13" class="fill-ink2">Web und QGIS binden Core als Git-Submodul kern/ ein</text>
</svg>
'''


def trenner() -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 24" width="1200" height="24" role="presentation" aria-hidden="true">{stil(KLASSEN)}
<line class="str-line" x1="0" y1="12" x2="560" y2="12" stroke-width="1.5"/>
<line class="str-line" x1="640" y1="12" x2="1200" y2="12" stroke-width="1.5"/>
<polygon class="str-gold" points="586,9 598,4 612,8 613,17 601,21 585,18" fill="none" stroke-width="1.6" stroke-dasharray="3 2.4" stroke-linejoin="round"/>
</svg>
'''


def badge(label: str, wert: str, farbe: str) -> str:
    bl, bw = 7 * len(label) + 20, 7 * len(wert) + 20
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{bl + bw}" height="22" role="img" aria-label="{label}: {wert}"><title>{label}: {wert}</title>{stil(KLASSEN)}
<rect class="fill-tint" width="{bl + bw}" height="22" rx="4"/>
<rect class="fill-{farbe}" x="{bl}" width="{bw}" height="22" rx="4"/><rect class="fill-{farbe}" x="{bl}" width="6" height="22"/>
<text x="10" y="15" font-family="{FONT}" font-size="12" class="fill-ink2">{label}</text>
<text x="{bl + 10}" y="15" font-family="{FONT}" font-size="12" font-weight="600" class="fill-ground">{wert}</text>
</svg>
'''


schreibe("logos/signet.svg", icon())
for m, (name, _) in MODUL.items():
    schreibe(f"logos/{m}.svg", icon(m, f"Pachtverwaltung-{name}"))
schreibe("banner/banner-core.svg", banner("core", "Fachdienste, Basisschema und Schema-Aktualisierung", "Python-Paket pachtkern · Version 1.2.1"))
schreibe("banner/banner-web.svg", banner("web", "Kommunale Pachtverwaltung als Web-Anwendung im Browser", "Server pachtserver · Client · Bereitstellung · Version 1.3.1"))
schreibe("banner/banner-qgis.svg", banner("qgis", "QGIS-Plugin „Kommunale Pachtverwaltung (ALKIS / PostNAS)“", "Plugin kommunal_pacht · QGIS ab 3.28 · Version 1.2.1"))
schreibe("banner/banner-suite.svg", suite())
schreibe("elemente/trenner.svg", trenner())
for name, (l, w, f) in {"version-core": ("Version", "1.2.1", "core"), "version-web": ("Version", "1.3.1", "web"),
                        "version-qgis": ("Version", "1.2.1", "qgis"), "python": ("Python", "ab 3.10", "core"),
                        "postgis": ("PostgreSQL / PostGIS", "16 / 3.4", "core"), "qgis-min": ("QGIS", "ab 3.28", "qgis")}.items():
    schreibe(f"badges/{name}.svg", badge(l, w, f))
print(f"SVG-Dateien geschrieben nach {OUT}")
