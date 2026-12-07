# -*- coding: utf-8 -*-
"""
Teilflächen bilden ohne QGIS (Phase 3, #333): dieselben Regeln wie `teilflaeche_geometrie.py`, gerechnet in PostGIS.
Plugin und Web-Anwendung nutzen damit eine Quelle für Konstanten und Meldungen; die Web-Anwendung rechnet nur hier.

- Abschneiden: Das Flurstück (bzw. die Ausgangsfläche) wird entlang einer Linie geteilt, die außen beginnt und endet.
- Ausschneiden / frei zeichnen: Eine geschlossene Fläche wird auf die Ausgangsfläche zugeschnitten.
- Aufteilen: beliebig viele Schnittlinien auf einmal, Enden rasten an Rand, Kanten und anderen Linien ein.

Geometrien kommen und gehen als WKT in EPSG:25832, Punkte als (x, y). `db` ist jedes Objekt mit `get_cursor()`
(DatabaseManager des Plugins, TransaktionsDB des Servers).
"""
from __future__ import annotations

from typing import Any, Sequence

#: Teile unterhalb dieser Größe gelten als Splitter (wie in der Datenbank, 04_triggers_spatial.sql)
MIN_TEIL_M2 = 0.5
#: Punkte so nah an der Grenze der Ausgangsfläche gelten als „außen“ (Einrasten, Rundung); Issue #87
GRENZ_TOLERANZ_M = 0.05
#: um so viel wird ein Linienende über die Grenze hinaus verlängert, damit die Linie sicher schneidet
VERLAENGERUNG_M = 1.0
#: Linienenden, die näher als so viel an Rand, Teilflächenkante oder einer anderen Linie liegen, rasten dort ein
FANG_LINIE_M = 0.5

Punkt = Sequence[float]


class TeilflaechenFehler(ValueError):
    """Die gezeichnete Linie bzw. Fläche ergibt keine gültige Teilfläche (Meldung für die Sachbearbeitung)."""


def _punkt_wkt(p: Punkt) -> str:
    return f"POINT({float(p[0])!r} {float(p[1])!r})"


def _linie_wkt(punkte: Sequence[Punkt]) -> str:
    return "LINESTRING(" + ", ".join(f"{float(p[0])!r} {float(p[1])!r}" for p in punkte) + ")"


def _verlaengert(von: Punkt, bis: Punkt) -> tuple[float, float]:
    """Punkt `bis`, um VERLAENGERUNG_M in Richtung von→bis hinausgeschoben."""
    dx, dy = bis[0] - von[0], bis[1] - von[1]
    laenge = (dx * dx + dy * dy) ** 0.5
    if laenge == 0:
        return float(bis[0]), float(bis[1])
    return bis[0] + dx / laenge * VERLAENGERUNG_M, bis[1] + dy / laenge * VERLAENGERUNG_M


#: Einzelne Polygone ohne Splitter aus einer beliebigen Geometrie (SQL-Ausdruck über :g)
_TEILE_SQL = """
    SELECT ST_AsText(d.geom) AS wkt, ST_Area(d.geom) AS flaeche_m2
    FROM ST_Dump(ST_CollectionExtract(ST_MakeValid({g}), 3)) d
    WHERE ST_Area(d.geom) >= %(min)s
"""


def _teile(cur, ausdruck: str, werte: dict) -> list[str]:
    cur.execute(_TEILE_SQL.format(g=ausdruck), {**werte, "min": MIN_TEIL_M2})
    return [r["wkt"] for r in cur.fetchall()]


def teile_mit_linie(db, ausgang_wkt: str, punkte: Sequence[Punkt]) -> list[str]:
    """Abschneiden: teilt die Ausgangsfläche entlang der Linie; kreuzt sie mehrfach, entstehen mehr Teile."""
    if len(punkte) < 2:
        raise TeilflaechenFehler("Für das Abschneiden sind mindestens zwei Punkte nötig.")
    with db.get_cursor() as cur:
        for name, pt in (("beginnen", punkte[0]), ("enden", punkte[-1])):
            cur.execute("""SELECT ST_Contains(a, p) AND ST_Distance(ST_Boundary(a), p) > %s AS innen
                           FROM (SELECT ST_GeomFromText(%s, 25832) AS a, ST_GeomFromText(%s, 25832) AS p) x;""",
                        (GRENZ_TOLERANZ_M, ausgang_wkt, _punkt_wkt(pt)))
            if cur.fetchone()["innen"]:
                raise TeilflaechenFehler(f"Die Schnittlinie muss außerhalb der Ausgangsfläche {name} "
                                         "(außen oder in einer anderen Teilfläche).")
        linie = [tuple(map(float, p)) for p in punkte]
        linie[0] = _verlaengert(linie[1], linie[0])
        linie[-1] = _verlaengert(linie[-2], linie[-1])
        teile = _teile(cur, "ST_Split(ST_GeomFromText(%(a)s, 25832), ST_GeomFromText(%(l)s, 25832))",
                       {"a": ausgang_wkt, "l": _linie_wkt(linie)})
    if len(teile) < 2:
        raise TeilflaechenFehler("Die Schnittlinie muss die Ausgangsfläche vollständig durchqueren.")
    return teile


def flaeche_ausschneiden(db, ausgang_wkt: str, punkte: Sequence[Punkt], innen_beginnen: bool = True) -> str:
    """Ausschneiden: geschlossene Fläche aus den Punkten, auf die Ausgangsfläche zugeschnitten. Beim Ausschneiden
    beginnt sie innerhalb; beim freien Zeichnen (innen_beginnen=False) ist das egal."""
    if len(punkte) < 3:
        raise TeilflaechenFehler("Für eine Fläche sind mindestens drei Punkte nötig.")
    ring = list(punkte) + [punkte[0]]
    flaeche = "POLYGON((" + ", ".join(f"{float(p[0])!r} {float(p[1])!r}" for p in ring) + "))"
    with db.get_cursor() as cur:
        if innen_beginnen:
            cur.execute("SELECT ST_Contains(ST_GeomFromText(%s, 25832), ST_GeomFromText(%s, 25832)) AS innen;",
                        (ausgang_wkt, _punkt_wkt(punkte[0])))
            if not cur.fetchone()["innen"]:
                raise TeilflaechenFehler("Beim Ausschneiden beginnt die Fläche innerhalb der Ausgangsfläche.")
        teile = _teile(cur, "ST_Intersection(ST_MakeValid(ST_GeomFromText(%(f)s, 25832)), ST_GeomFromText(%(a)s, 25832))",
                       {"f": flaeche, "a": ausgang_wkt})
        if not teile:
            raise TeilflaechenFehler("Die gezeichnete Fläche liegt nicht in der Ausgangsfläche.")
        return vereinigen(db, teile, cur=cur)


def vereinigen(db, teile: Sequence[str], cur=None) -> str | None:
    if not teile:
        return None
    if cur is None:
        with db.get_cursor() as c:
            return vereinigen(db, teile, cur=c)
    cur.execute("SELECT ST_AsText(ST_UnaryUnion(ST_Collect(ST_GeomFromText(w, 25832)))) AS wkt FROM unnest(%s::text[]) w;",
                (list(teile),))
    return cur.fetchone()["wkt"]


def teile_waehlen(db, teile: Sequence[str], klickpunkte: Sequence[Punkt]) -> tuple[list[int], list[int]]:
    """Indizes der gewählten und der übrigen Teile: gewählt ist ein Teil mit ungerader Zahl von Klickpunkten
    (erneuter Klick hebt die Wahl auf). So bleibt die Wahl erhalten, wenn sich die Teile beim Nachjustieren neu bilden."""
    gewaehlt, uebrig = [], []
    with db.get_cursor() as cur:
        for i, teil in enumerate(teile):
            cur.execute("""SELECT count(*) AS n FROM unnest(%s::text[]) p
                           WHERE ST_Contains(ST_GeomFromText(%s, 25832), ST_GeomFromText(p, 25832));""",
                        ([_punkt_wkt(p) for p in klickpunkte], teil))
            (gewaehlt if cur.fetchone()["n"] % 2 else uebrig).append(i)
    return gewaehlt, uebrig


def flaeche_m2(db, wkt: str) -> float:
    with db.get_cursor() as cur:
        cur.execute("SELECT ST_Area(ST_GeomFromText(%s, 25832)) AS a;", (wkt,))
        return float(cur.fetchone()["a"])


def anteil_prozent(db, teil_wkt: str, ausgang_wkt: str) -> float:
    gesamt = flaeche_m2(db, ausgang_wkt)
    return round(100.0 * flaeche_m2(db, teil_wkt) / gesamt, 1) if gesamt else 0.0


def linien_einrasten(db, ausgang_wkt: str, linien: Sequence[Sequence[Punkt]],
                     kanten_wkt: Sequence[str] | None = None) -> list[str]:
    """Schnittlinien als WKT. Endpunkte nahe am Rand, an einer Teilflächenkante oder an einer anderen Linie werden
    genau dorthin gerückt (T-Stück ohne Lücke); endet eine Linie nahe ihrem Anfang, wird sie geschlossen."""
    roh = [[tuple(map(float, p)) for p in linie] for linie in linien if len(linie) >= 2]
    ergebnis = []
    with db.get_cursor() as cur:
        cur.execute("SELECT ST_AsText(ST_Boundary(ST_GeomFromText(w, 25832))) AS r FROM unnest(%s::text[]) w;",
                    ([ausgang_wkt] + [k for k in kanten_wkt or [] if k],))
        raender = [r["r"] for r in cur.fetchall() if r["r"]]
        linien_wkt = [_linie_wkt(pts) for pts in roh]
        for i, pts in enumerate(roh):
            dx, dy = pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]
            if len(pts) >= 3 and (dx * dx + dy * dy) ** 0.5 <= FANG_LINIE_M:
                pts[-1] = pts[0]
            else:
                andere = raender + [g for j, g in enumerate(linien_wkt) if j != i]
                for k in (0, -1):
                    cur.execute("""SELECT ST_X(q) AS x, ST_Y(q) AS y FROM (
                                     SELECT ST_ClosestPoint(g, p) AS q, ST_Distance(g, p) AS d
                                     FROM (SELECT ST_GeomFromText(w, 25832) AS g, ord FROM unnest(%s::text[])
                                           WITH ORDINALITY AS u(w, ord)) a,
                                          (SELECT ST_GeomFromText(%s, 25832) AS p) b
                                     ORDER BY d, a.ord LIMIT 1) t WHERE d <= %s;""",
                                (andere, _punkt_wkt(pts[k]), FANG_LINIE_M))
                    r = cur.fetchone()
                    if r:
                        pts[k] = (r["x"], r["y"])
            ergebnis.append(_linie_wkt(pts))
    return ergebnis


def teile_aus_linien(db, ausgang_wkt: str, linien: Sequence[Sequence[Punkt]],
                     kanten_wkt: Sequence[str] | None = None) -> list[str]:
    """Teile der Ausgangsfläche an den Schnittlinien und den Kanten der übergebenen Teilflächen (Polygonisierung
    wie `GliederungService.teile_bilden`). Linien dürfen über den Rand hinausragen; Linien, die innen enden, teilen
    nichts. Reihenfolge: von oben nach unten, links nach rechts."""
    netz = [ausgang_wkt] + [k for k in kanten_wkt or [] if k]
    gerastet = linien_einrasten(db, ausgang_wkt, linien, kanten_wkt)
    with db.get_cursor() as cur:
        cur.execute(
            """
            WITH a AS (SELECT ST_GeomFromText(%(a)s, 25832) AS g),
                 netz AS (SELECT ST_Boundary(ST_GeomFromText(w, 25832)) AS g FROM unnest(%(netz)s::text[]) w
                          UNION ALL SELECT ST_GeomFromText(w, 25832) FROM unnest(%(linien)s::text[]) w),
                 poly AS (SELECT (ST_Dump(ST_Polygonize(n.g))).geom AS g
                          FROM (SELECT ST_UnaryUnion(ST_Collect(g)) AS g FROM netz) n),
                 teil AS (SELECT (ST_Dump(ST_CollectionExtract(ST_MakeValid(ST_Intersection(p.g, a.g)), 3))).geom AS g
                          FROM poly p, a WHERE ST_Contains(a.g, ST_PointOnSurface(p.g)))
            SELECT ST_AsText(g) AS wkt FROM teil WHERE ST_Area(g) >= %(min)s
            ORDER BY -ST_YMax(g), ST_XMin(g);
            """,
            {"a": ausgang_wkt, "netz": netz, "linien": gerastet, "min": MIN_TEIL_M2})
        return [r["wkt"] for r in cur.fetchall()]


def teile_beschreiben(db, teile: Sequence[str], ausgang_wkt: str) -> list[dict[str, Any]]:
    """Teile mit Nummer, Fläche und Anteil an der Ausgangsfläche (für Vorschau und Auswahl)."""
    gesamt = flaeche_m2(db, ausgang_wkt)
    erg = []
    for i, w in enumerate(teile, start=1):
        a = flaeche_m2(db, w)
        erg.append({"nr": i, "wkt": w, "flaeche_m2": round(a, 2),
                    "anteil_prozent": round(100.0 * a / gesamt, 1) if gesamt else 0.0})
    return erg
