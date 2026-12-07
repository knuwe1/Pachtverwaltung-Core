"""
GML-Flächen der ALKIS-NAS ohne GDAL (#369): gml:Polygon, gml:Surface mit gml:PolygonPatch, gml:MultiSurface und
gml:CompositeSurface; Ringe aus gml:LinearRing oder gml:Ring mit gml:Curve-Segmenten (gml:LineStringSegment, gml:Arc,
gml:ArcString, gml:Circle). Kreisbögen werden wie bei GDAL (`GetLinearGeometry`, OGR_ARC_STEPSIZE = 4°) in gleich
große Schritte zerlegt – ungerade Anzahl, mindestens 7, bei großen Bögen gut 4° je Schritt. Höhenwerte (srsDimension 3) entfallen. Ergebnis: MultiPolygon als WKB.

Im Plugin bleibt GDAL der Weg (core/nas_importer.py); dieses Modul nutzt die Web-Anwendung, deren Image kein GDAL
enthält. tests/test_nas_geometrie.py vergleicht beide.
"""
from __future__ import annotations

import math
import struct
import xml.etree.ElementTree as ET

GML = "{http://www.opengis.net/gml/3.2}"
SCHRITT_GRAD = 4.0

Punkt = tuple[float, float]


def _koordinaten(elem: ET.Element, dim: int) -> list[Punkt]:
    """Punkte eines Elements aus gml:posList (Dimension aus srsDimension), gml:pos oder gml:coordinates – nur x, y."""
    liste = elem.find(f"{GML}posList")
    if liste is not None and liste.text:
        d = _dim(liste, dim)
        w = [float(x) for x in liste.text.split()]
        return [(w[i], w[i + 1]) for i in range(0, len(w) - d + 1, d)]
    pos = elem.findall(f"{GML}pos")
    if pos:
        return [tuple(float(x) for x in p.text.split()[:2]) for p in pos if p.text]  # type: ignore[misc]
    koord = elem.find(f"{GML}coordinates")
    if koord is not None and koord.text:
        return [tuple(float(x) for x in paar.split(",")[:2]) for paar in koord.text.split()]  # type: ignore[misc]
    return []


def _dim(elem: ET.Element, erbe: int = 2) -> int:
    wert = elem.attrib.get("srsDimension")
    if wert and wert.isdigit():
        return int(wert)
    for kind in elem:
        wert = kind.attrib.get("srsDimension")
        if kind.tag == f"{GML}posList" and wert and wert.isdigit():
            return int(wert)
    return erbe


def bogen(p0: Punkt, p1: Punkt, p2: Punkt, schritt_grad: float = SCHRITT_GRAD, voll: bool = False) -> list[Punkt]:
    """Kreisbogen von p0 über p1 nach p2 (bzw. Vollkreis) als Punktfolge mit Schritten von höchstens `schritt_grad`."""
    (x0, y0), (x1, y1), (x2, y2) = p0, p1, p2
    d = 2.0 * (x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1))
    if abs(d) < 1e-12:  # kollinear: Strecke
        return [p0, p2] if not voll else [p0, p1, p0]
    q0, q1, q2 = x0 * x0 + y0 * y0, x1 * x1 + y1 * y1, x2 * x2 + y2 * y2
    ux = (q0 * (y1 - y2) + q1 * (y2 - y0) + q2 * (y0 - y1)) / d
    uy = (q0 * (x2 - x1) + q1 * (x0 - x2) + q2 * (x1 - x0)) / d
    r = math.hypot(x0 - ux, y0 - uy)
    a0, a1, a2 = (math.atan2(y - uy, x - ux) for x, y in (p0, p1, p2))
    zwei_pi = 2.0 * math.pi
    links = (a1 - a0) % zwei_pi <= (a2 - a0) % zwei_pi  # gegen den Uhrzeigersinn über p1 nach p2
    if voll:
        bogenmass = zwei_pi if (a1 - a0) % zwei_pi < math.pi else -zwei_pi
    else:
        bogenmass = (a2 - a0) % zwei_pi if links else -((a0 - a2) % zwei_pi)
    # Schrittzahl wie GDAL (curveToLineString, OGR_ARC_STEPSIZE = 4°): ungerade, mindestens 7 – an 3000 Winkeln
    # nachgemessen (tests/test_nas_geometrie.py); auch flache Bögen langer Straßen bekommen so Zwischenpunkte
    grad = math.degrees(abs(bogenmass))
    n = (math.ceil(360.0 / schritt_grad) if voll  # gml:Circle: GDAL nimmt genau 4°-Schritte
         else max(7, 2 * math.floor(grad / (2 * schritt_grad) + 0.25) + 1))
    punkte = [p0] + [(ux + r * math.cos(a0 + bogenmass * i / n), uy + r * math.sin(a0 + bogenmass * i / n))
                     for i in range(1, n)]
    return punkte + [p0 if voll else p2]


def _segmente(kurve: ET.Element, dim: int) -> list[Punkt]:
    punkte: list[Punkt] = []

    def anhaengen(neu: list[Punkt]):
        if punkte and neu and punkte[-1] == neu[0]:
            neu = neu[1:]
        punkte.extend(neu)

    segmente = kurve.find(f"{GML}segments")
    for seg in (segmente if segmente is not None else []):
        sdim = _dim(seg, dim)
        p = _koordinaten(seg, sdim)
        if seg.tag == f"{GML}LineStringSegment":
            anhaengen(p)
        elif seg.tag in (f"{GML}Arc", f"{GML}ArcString"):
            folge = [p[0]]
            for i in range(0, len(p) - 2, 2):
                folge += bogen(p[i], p[i + 1], p[i + 2])[1:]
            anhaengen(folge)
        elif seg.tag == f"{GML}Circle":
            anhaengen(bogen(p[0], p[1], p[2], voll=True))
        else:
            raise ValueError(f"GML-Segment {seg.tag} wird nicht unterstützt")
    return punkte


def _kurve(elem: ET.Element, dim: int) -> list[Punkt]:
    """gml:Curve, gml:LineString, gml:OrientableCurve, gml:CompositeCurve → Punktfolge."""
    dim = _dim(elem, dim)
    if elem.tag == f"{GML}Curve":
        return _segmente(elem, dim)
    if elem.tag == f"{GML}LineString":
        return _koordinaten(elem, dim)
    if elem.tag in (f"{GML}OrientableCurve", f"{GML}CompositeCurve"):
        punkte: list[Punkt] = []
        for glied in elem:
            for kurve in glied:
                teil = _kurve(kurve, dim)
                if elem.tag == f"{GML}OrientableCurve" and elem.attrib.get("orientation") == "-":
                    teil = teil[::-1]
                punkte += teil[1:] if punkte and teil and punkte[-1] == teil[0] else teil
        return punkte
    raise ValueError(f"GML-Kurve {elem.tag} wird nicht unterstützt")


def _ring(elem: ET.Element, dim: int) -> list[Punkt]:
    dim = _dim(elem, dim)
    if elem.tag == f"{GML}LinearRing":
        punkte = _koordinaten(elem, dim)
    elif elem.tag == f"{GML}Ring":
        punkte = []
        for member in elem.findall(f"{GML}curveMember"):
            for kurve in member:
                teil = _kurve(kurve, dim)
                punkte += teil[1:] if punkte and teil and punkte[-1] == teil[0] else teil
    else:
        raise ValueError(f"GML-Ring {elem.tag} wird nicht unterstützt")
    if punkte and punkte[0] != punkte[-1]:
        punkte.append(punkte[0])
    return punkte


def _polygon(elem: ET.Element, dim: int) -> list[list[Punkt]]:
    """gml:Polygon bzw. gml:PolygonPatch → [Außenring, Innenringe …]"""
    dim = _dim(elem, dim)
    ringe = []
    for teil in ("exterior", "interior"):
        for huelle in elem.findall(f"{GML}{teil}"):
            for ring in huelle:
                ringe.append(_ring(ring, dim))
    return ringe


def _flaechen(elem: ET.Element, dim: int = 2) -> list[list[list[Punkt]]]:
    dim = _dim(elem, dim)
    tag = elem.tag
    if tag == f"{GML}Polygon":
        return [_polygon(elem, dim)]
    if tag == f"{GML}Surface":
        patches = elem.find(f"{GML}patches")
        return [_polygon(p, dim) for p in (patches if patches is not None else [])]
    if tag in (f"{GML}MultiSurface", f"{GML}CompositeSurface", f"{GML}MultiPolygon"):
        ergebnis = []
        for kind in elem:
            if kind.tag in (f"{GML}surfaceMember", f"{GML}polygonMember"):
                for flaeche in kind:
                    ergebnis += _flaechen(flaeche, dim)
            elif kind.tag == f"{GML}surfaceMembers":
                for flaeche in kind:
                    ergebnis += _flaechen(flaeche, dim)
        return ergebnis
    raise ValueError(f"GML-Fläche {tag} wird nicht unterstützt")


def _wkb_multipolygon(polygone: list[list[list[Punkt]]]) -> bytes:
    """MultiPolygon als WKB (little endian, 2D) – ohne Abhängigkeiten."""
    teile = [struct.pack("<BII", 1, 6, len(polygone))]
    for ringe in polygone:
        teile.append(struct.pack("<BII", 1, 3, len(ringe)))
        for ring in ringe:
            teile.append(struct.pack("<I", len(ring)))
            teile.append(b"".join(struct.pack("<dd", x, y) for x, y in ring))
    return b"".join(teile)


def gml_zu_wkb(elem: ET.Element) -> bytes | None:
    """GML-Flächengeometrie → MultiPolygon als WKB (2D, Bögen linearisiert); None, wenn leer."""
    polygone = [p for p in _flaechen(elem) if p and len(p[0]) >= 4]
    return _wkb_multipolygon(polygone) if polygone else None
