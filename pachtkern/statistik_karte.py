# -*- coding: utf-8 -*-
"""
Statistik in der Karte (Issue #202, Teil 3): thematische Layer, die die Pachtflächen nach Nutzungsart, Pachtpreis
oder Restlaufzeit einfärben bzw. die Flurstücke der Kommune zeigen, die nicht (oder nur teilweise) verpachtet sind.

- Ein **Kartenthema** ist eine Abfrage, die je Fläche `id`, `geom`, Sachspalten und eine Textspalte `klasse` liefert,
  dazu die Klassen mit Farbe. Neue Themen kommen als weiterer Eintrag in `THEMEN` hinzu.
- Im Plugin sind die Layer PostGIS-Abfragelayer (immer aktueller Stand) in einer eigenen Gruppe im Layerbaum, mit
  Darstellung als GeoPackage exportierbar (kommunal_pacht/core/statistik_karte.py); die Web-Anwendung zeigt sie als
  Kacheln.
- „Flurstücke der Kommune“ erkennt die Anwendung am Eigentümer aus ALKIS: Die Einstellung
  `statistik.eigentuemer_kommune` nennt den Namen (oder Teile davon, mehrere durch Semikolon getrennt).
"""

from dataclasses import dataclass, field
from typing import Any

from . import statistik as st

KEY_EIGENTUEMER = "statistik.eigentuemer_kommune"
GRUPPE = "Statistik (Pachtverwaltung)"
LAYER_PRAEFIX = "Statistik: "
#: Farben frei benannter Klassen (z. B. Nutzungsarten) – wie in den Diagrammen
PALETTE = ["#2e7d32", "#f39c12", "#2980b9", "#8e44ad", "#c0392b", "#16a085", "#7f8c8d", "#d35400", "#27ae60",
           "#34495e", "#e67e22", "#1abc9c", "#9b59b6", "#95a5a6", "#b7950b"]
#: Anteil der verpachteten Fläche, unter dem ein Flurstück als unverpachtet bzw. über dem es als verpachtet gilt
SCHWELLE_UNVERPACHTET, SCHWELLE_VERPACHTET = 5, 95


@dataclass
class Klasse:
    wert: str  # Inhalt der Spalte „klasse“ (zugleich Text der Legende)
    farbe: str


@dataclass
class Kartenthema:
    code: str
    titel: str
    sql: str  # liefert id, geom, klasse und Sachspalten; {eigentuemer} wird durch die Bedingung ersetzt
    beschreibung: str = ""
    klassen: list[Klasse] = field(default_factory=list)  # leer: Klassen aus den Daten, Farben aus PALETTE
    braucht_eigentuemer: bool = False
    deckkraft: float = 0.75


_LOSE = f"""WITH {st.LOSE}
    SELECT pf.id, ST_Multi(pf.geom) AS geom, pf.los_bezeichnung AS los, v.vertragsnummer,
           p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter, lo.nutzungsart,
           ROUND(lo.ha::numeric, 4) AS ha, ROUND(lo.pacht::numeric, 2) AS pacht_eur,
           ROUND((lo.pacht / NULLIF(lo.ha, 0))::numeric, 2) AS eur_je_ha, v.pachtende, {{klasse}} AS klasse
    FROM lo
    JOIN pacht.pacht_flaeche pf ON pf.id = lo.id
    JOIN pacht.vertrag v ON v.id = lo.vertrag_id
    JOIN pacht.partei p ON p.id = v.paechter_id
    WHERE NOT lo.ueberlagernd"""

_PREIS = "lo.pacht / NULLIF(lo.ha, 0)"

THEMEN: list[Kartenthema] = [
    Kartenthema(
        "nutzungsart", "Pachtflächen nach Nutzungsart", _LOSE.format(klasse="lo.nutzungsart"),
        "Aktive Pachtlose aktiver Verträge, eingefärbt nach der Nutzungsart des Pachtloses (ohne überlagernde "
        "Nutzungsarten wie Jagd)."),
    Kartenthema(
        "pachtpreis", "Pachtflächen nach Pachtpreis", _LOSE.format(klasse=f"""CASE
            WHEN lo.pacht IS NULL OR COALESCE(lo.ha, 0) = 0 THEN 'ohne Pachtangabe'
            WHEN {_PREIS} < 50 THEN 'unter 50 €/ha' WHEN {_PREIS} < 100 THEN '50 bis 100 €/ha'
            WHEN {_PREIS} < 200 THEN '100 bis 200 €/ha' WHEN {_PREIS} < 400 THEN '200 bis 400 €/ha'
            ELSE 'über 400 €/ha' END"""),
        "Jahrespacht je Hektar des Pachtloses; pauschale Jahrespachten sind nach Fläche auf die Lose verteilt. "
        "So fallen ungewöhnlich günstig oder teuer verpachtete Flächen auf.",
        [Klasse("unter 50 €/ha", "#ffffcc"), Klasse("50 bis 100 €/ha", "#c2e699"), Klasse("100 bis 200 €/ha", "#78c679"),
         Klasse("200 bis 400 €/ha", "#31a354"), Klasse("über 400 €/ha", "#006837"), Klasse("ohne Pachtangabe", "#bdbdbd")]),
    Kartenthema(
        "restlaufzeit", "Pachtflächen nach Restlaufzeit", _LOSE.format(klasse="""CASE
            WHEN v.pachtende IS NULL THEN 'unbefristet'
            WHEN v.pachtende < CURRENT_DATE THEN 'Pachtende überschritten'
            WHEN v.pachtende < CURRENT_DATE + INTERVAL '1 year' THEN 'bis 1 Jahr'
            WHEN v.pachtende < CURRENT_DATE + INTERVAL '3 years' THEN '1 bis 3 Jahre'
            WHEN v.pachtende < CURRENT_DATE + INTERVAL '5 years' THEN '3 bis 5 Jahre'
            ELSE 'über 5 Jahre' END"""),
        "Zeit bis zum Pachtende des Vertrags – zeigt, wo in den nächsten Jahren Flächen frei werden oder neu zu "
        "verhandeln sind.",
        [Klasse("Pachtende überschritten", "#7f0000"), Klasse("bis 1 Jahr", "#d7301f"), Klasse("1 bis 3 Jahre", "#fc8d59"),
         Klasse("3 bis 5 Jahre", "#fdcc8a"), Klasse("über 5 Jahre", "#74a9cf"), Klasse("unbefristet", "#bdc9e1")]),
    Kartenthema(
        "kommunal", "Flurstücke der Kommune: verpachtet oder nicht", f"""
    SELECT f.ogc_fid AS id, f.wkb_geometry AS geom, f.gemarkung_name AS gemarkung, f.flurnummer AS flur,
           f.flurstuecksnummer_kurz AS flurstueck, f.nutzungsarten_alkis AS nutzung_alkis,
           ROUND((f.gis_flaeche_m2 / 10000.0)::numeric, 4) AS ha,
           ROUND((x.m2 / 10000.0)::numeric, 4) AS verpachtet_ha,
           ROUND((100.0 * x.m2 / NULLIF(f.gis_flaeche_m2, 0))::numeric, 0) AS verpachtet_prozent,
           CASE WHEN 100.0 * x.m2 / NULLIF(f.gis_flaeche_m2, 0) >= {SCHWELLE_VERPACHTET} THEN 'verpachtet'
                WHEN 100.0 * x.m2 / NULLIF(f.gis_flaeche_m2, 0) >= {SCHWELLE_UNVERPACHTET} THEN 'teilweise verpachtet'
                ELSE 'nicht verpachtet' END AS klasse
    FROM public.v_alkis_flurstuecke_aktuell f
    CROSS JOIN LATERAL (
        SELECT COALESCE(SUM(ST_Area(ST_Intersection(pf.geom, f.wkb_geometry))), 0) AS m2
        FROM pacht.pacht_flaeche pf
        JOIN pacht.vertrag v ON v.id = pf.vertrag_id AND v.status = 'AKTIV'
        LEFT JOIN pacht.nutzungsart_katalog nk ON nk.code = pf.nutzungsart_code
        WHERE pf.aktiv AND NOT COALESCE(nk.ueberlagernd, FALSE) AND pf.geom && f.wkb_geometry
          AND ST_Intersects(pf.geom, f.wkb_geometry)) x
    WHERE {{eigentuemer}}""",
        "Alle Flurstücke, die laut ALKIS der Kommune gehören: nicht verpachtet (unter "
        f"{SCHWELLE_UNVERPACHTET} % der Fläche), teilweise oder ganz verpachtet (ab {SCHWELLE_VERPACHTET} %). "
        "Zeigt das Potenzial – enthält aber auch Wege, Gräben und bebaute Grundstücke; die Spalte „Nutzung laut "
        "ALKIS“ hilft beim Einordnen.",
        [Klasse("nicht verpachtet", "#e6550d"), Klasse("teilweise verpachtet", "#fdd835"), Klasse("verpachtet", "#a5d6a7")],
        braucht_eigentuemer=True),
]


def thema(code: str) -> Kartenthema:
    for t in THEMEN:
        if t.code == code:
            return t
    raise KeyError(code)


def _like(muster: str) -> str:
    """Suchtext als SQL-Literal für ILIKE '%…%' (Hochkomma und Platzhalter maskiert)."""
    text = muster.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("'", "''")
    return f"'%{text}%'"


def eigentuemer_bedingung(einstellung: str) -> str:
    """SQL-Bedingung auf f.eigentuemer_alkis aus „Name 1; Name 2“; „“ ohne Angabe."""
    teile = [t.strip() for t in (einstellung or "").split(";") if t.strip()]
    return "(" + " OR ".join(f"f.eigentuemer_alkis ILIKE {_like(t)}" for t in teile) + ")" if teile else ""


class EigentuemerFehlt(ValueError):
    def __init__(self):
        super().__init__("Bitte zuerst angeben, unter welchem Namen die Kommune in ALKIS als Eigentümer geführt wird.")


class StatistikKarteService:
    def __init__(self, db):
        self.db = db

    # --- Einstellung „Eigentümer der Kommune“ ---------------------------
    def eigentuemer(self) -> str:
        with self.db.get_cursor() as cur:
            cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (KEY_EIGENTUEMER,))
            r = cur.fetchone()
        return (r["wert"] or "") if r else ""

    def set_eigentuemer(self, text: str) -> None:
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("INSERT INTO pacht.einstellung (schluessel, wert) VALUES (%s, %s) ON CONFLICT (schluessel) "
                        "DO UPDATE SET wert = EXCLUDED.wert, aktualisiert_am = NOW();", (KEY_EIGENTUEMER, text.strip()))

    def eigentuemer_vorschlaege(self, anzahl: int = 8) -> list[tuple[str, int]]:
        """Die häufigsten Eigentümer laut ALKIS (Name, Anzahl Flurstücke) – die Kommune steht meist oben."""
        with self.db.get_cursor() as cur:
            cur.execute("SELECT eigentuemer_cache AS name, COUNT(*) AS n FROM public.ax_flurstueck "
                        "WHERE endet IS NULL AND eigentuemer_cache IS NOT NULL AND eigentuemer_cache NOT LIKE 'Unbekannt%%' "
                        "GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT %s;", (anzahl,))
            return [(r["name"], r["n"]) for r in cur.fetchall()]

    # --- Abfrage und Legende --------------------------------------------
    def sql(self, t: Kartenthema | str) -> str:
        t = thema(t) if isinstance(t, str) else t
        if not t.braucht_eigentuemer:
            return t.sql
        bedingung = eigentuemer_bedingung(self.eigentuemer())
        if not bedingung:
            raise EigentuemerFehlt()
        return t.sql.format(eigentuemer=bedingung)

    def legende(self, t: Kartenthema | str) -> list[dict[str, Any]]:
        """Klassen mit Farbe, Anzahl Flächen und Hektar – feste Klassen in ihrer Reihenfolge (auch leere),
        sonst nach Fläche absteigend."""
        t = thema(t) if isinstance(t, str) else t
        with self.db.get_cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY;")
            cur.execute(f"SELECT klasse, COUNT(*) AS anzahl, COALESCE(SUM(ha), 0) AS ha FROM ({self.sql(t)}) q "
                        "GROUP BY klasse ORDER BY 3 DESC, 1;")
            zeilen = {r["klasse"]: r for r in cur.fetchall()}
        if t.klassen:
            return [{"klasse": k.wert, "farbe": k.farbe, "anzahl": int(zeilen[k.wert]["anzahl"]) if k.wert in zeilen else 0,
                     "ha": float(zeilen[k.wert]["ha"]) if k.wert in zeilen else 0.0} for k in t.klassen]
        return [{"klasse": k or "(ohne)", "farbe": PALETTE[i % len(PALETTE)], "anzahl": int(r["anzahl"]),
                 "ha": float(r["ha"])} for i, (k, r) in enumerate(zeilen.items())]

    # --- Layer -----------------------------------------------------------
    def layername(self, t: Kartenthema | str) -> str:
        return LAYER_PRAEFIX + (thema(t) if isinstance(t, str) else t).titel
