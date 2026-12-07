# -*- coding: utf-8 -*-
"""
Blattplanung für Lagepläne (Issue #17) – ohne QGIS-Abhängigkeit und damit direkt testbar:
- Wahl von Hoch-/Querformat und Rundung auf übliche Maßstäbe für DIN A4
- Aufteilung weit auseinanderliegender Flurstücke auf mehrere Blätter
"""

from dataclasses import dataclass, field

A4_KURZ_MM = 210.0
A4_LANG_MM = 297.0
#: Blattrand rund um den Kartenrahmen
RAND_MM = 10.0
#: Luft um die Flurstücke innerhalb des Kartenrahmens (Faktor auf die Ausdehnung)
PUFFER = 1.15
#: übliche Maßstabszahlen (aufsteigend)
STANDARD_MASSSTAEBE = [250, 500, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 7500, 10000, 15000, 20000, 25000, 50000]
#: kleinster Maßstab, bis zu dem Flurstücke noch gemeinsam auf ein Blatt gelegt werden
MAX_MASSSTAB_GEMEINSAM = 5000

HOCH = "hoch"
QUER = "quer"


def kartenrahmen_mm(format_: str) -> tuple[float, float]:
    """(Breite, Höhe) des Kartenrahmens in mm für Hoch- bzw. Querformat."""
    b, h = (A4_KURZ_MM, A4_LANG_MM) if format_ == HOCH else (A4_LANG_MM, A4_KURZ_MM)
    return b - 2 * RAND_MM, h - 2 * RAND_MM


def runde_massstab(massstabszahl: float) -> int:
    """Nächstgrößere übliche Maßstabszahl (1:1.234 -> 1:1.500); jenseits der Liste auf 10.000er."""
    for m in STANDARD_MASSSTAEBE:
        if massstabszahl <= m:
            return m
    return int(-(-massstabszahl // 10000) * 10000)


def benoetigter_massstab(breite_m: float, hoehe_m: float, format_: str) -> float:
    rb, rh = kartenrahmen_mm(format_)
    return max(breite_m * PUFFER * 1000.0 / rb, hoehe_m * PUFFER * 1000.0 / rh, 1.0)


#: Abstand der Flurstücke zum Schriftfeld bzw. Kartenrand (mm), siehe kartenmitte()
ABSTAND_MM = 4.0


def freie_bereiche(format_: str, schriftfeld_mm: tuple[float, float],
                  uebersicht_mm: tuple[float, float] | None = None) -> list[tuple[float, float, float, float]]:
    """
    Bereiche des Kartenrahmens (x0, y0, x1, y1 in mm, y nach unten), die weder das Schriftfeld (unten rechts) noch
    das Übersichtsfenster (unten links, Issue #261) verdecken – in der Reihenfolge, in der kartenmitte() sie
    probiert.
    """
    rb, rh = kartenrahmen_mm(format_)
    sb, sh = schriftfeld_mm
    if not uebersicht_mm:
        return [(0.0, 0.0, rb, rh - sh), (0.0, 0.0, rb - sb, rh)]
    ub, uh = uebersicht_mm
    return [(0.0, 0.0, rb, rh - max(sh, uh)),      # über beiden
            (ub, 0.0, rb - sb, rh),                 # zwischen beiden
            (0.0, 0.0, rb - sb, rh - uh),           # über dem Fenster, links vom Schriftfeld
            (ub, 0.0, rb, rh - sh)]                 # rechts vom Fenster, über dem Schriftfeld


def massstab_neben_schriftfeld(breite_m: float, hoehe_m: float, format_: str,
                               schriftfeld_mm: tuple[float, float],
                               uebersicht_mm: tuple[float, float] | None = None) -> float:
    """
    Kleinste Maßstabszahl, bei der die Ausdehnung in den Rahmen passt (mit Puffer, wie benoetigter_massstab) und
    zugleich in einem der freien_bereiche() Platz hat – mit dem Abstand, mit dem kartenmitte() die Karte
    verschiebt. Schriftfeld und Übersichtsfenster verdecken dann keine Flurstücke.
    """
    b, h = breite_m * 1000.0, hoehe_m * 1000.0
    a = 2 * ABSTAND_MM
    bereich = min(max(b / max(1.0, x1 - x0 - a), h / max(1.0, y1 - y0 - a))
                  for x0, y0, x1, y1 in freie_bereiche(format_, schriftfeld_mm, uebersicht_mm))
    return max(benoetigter_massstab(breite_m, hoehe_m, format_), bereich, 1.0)


def waehle_format(breite_m: float, hoehe_m: float, schriftfeld_mm: tuple[float, float] | None = None,
                  uebersicht_mm: tuple[float, float] | None = None) -> tuple[str, int]:
    """
    Wählt das Format, in dem die Ausdehnung am größten (blattfüllend) dargestellt wird,
    und den zugehörigen gerundeten Maßstab. Bei Gleichstand entscheidet das Seitenverhältnis.
    Mit `schriftfeld_mm` (Breite, Höhe) muss die Ausdehnung über oder links neben das Schriftfeld passen, mit
    `uebersicht_mm` zudem am Übersichtsfenster unten links vorbei.
    """
    kandidaten = []
    for f in (HOCH, QUER):
        exakt = (massstab_neben_schriftfeld(breite_m, hoehe_m, f, schriftfeld_mm, uebersicht_mm) if schriftfeld_mm
                 else benoetigter_massstab(breite_m, hoehe_m, f))
        kandidaten.append((runde_massstab(exakt), exakt, f))
    hoch, quer = kandidaten
    if hoch[0] != quer[0]:
        best = min(kandidaten)
    else:
        best = hoch if hoehe_m > breite_m else quer
    return best[2], best[0]


@dataclass
class Bbox:
    xmin: float
    ymin: float
    xmax: float
    ymax: float

    @property
    def breite(self) -> float:
        return self.xmax - self.xmin

    @property
    def hoehe(self) -> float:
        return self.ymax - self.ymin

    @property
    def mitte(self) -> tuple[float, float]:
        return (self.xmin + self.xmax) / 2.0, (self.ymin + self.ymax) / 2.0

    def vereinigt(self, other: "Bbox") -> "Bbox":
        return Bbox(min(self.xmin, other.xmin), min(self.ymin, other.ymin),
                    max(self.xmax, other.xmax), max(self.ymax, other.ymax))


@dataclass
class Blatt:
    #: Indizes der Flurstücke (bezogen auf die Eingabeliste)
    indizes: list[int] = field(default_factory=list)
    bbox: Bbox | None = None
    format: str = HOCH
    massstab: int = 1000


def plane_blaetter(bboxes: list[Bbox], max_massstab: int = MAX_MASSSTAB_GEMEINSAM,
                   schriftfeld_mm: tuple[float, float] | None = None,
                   uebersicht_mm: tuple[float, float] | None = None) -> list[Blatt]:
    """
    Fasst Flurstücke zu Blättern zusammen: ein Flurstück kommt zu einem bestehenden Blatt,
    solange die gemeinsame Ausdehnung noch mit höchstens 1:max_massstab auf A4 passt.
    Einzelne sehr große Flurstücke erhalten ein eigenes Blatt mit kleinerem Maßstab.
    Mit `schriftfeld_mm` (und `uebersicht_mm`) wird der Maßstab so gewählt, dass Schriftfeld und Übersichtsfenster
    keine Flurstücke verdecken.
    Die Blätter sind von West nach Ost bzw. Nord nach Süd sortiert.
    """
    reihenfolge = sorted(range(len(bboxes)), key=lambda i: (bboxes[i].xmin, -bboxes[i].ymax))
    blaetter: list[Blatt] = []
    for i in reihenfolge:
        bb = bboxes[i]
        bester = None
        for blatt in blaetter:
            neu = blatt.bbox.vereinigt(bb)
            _, m = waehle_format(neu.breite, neu.hoehe, schriftfeld_mm, uebersicht_mm)
            if m <= max_massstab and (bester is None or m < bester[0]):
                bester = (m, blatt, neu)
        if bester:
            bester[1].indizes.append(i)
            bester[1].bbox = bester[2]
        else:
            blaetter.append(Blatt(indizes=[i], bbox=bb))
    for blatt in blaetter:
        blatt.format, blatt.massstab = waehle_format(blatt.bbox.breite, blatt.bbox.hoehe, schriftfeld_mm,
                                                     uebersicht_mm)
        blatt.indizes.sort()
    blaetter.sort(key=lambda b: (b.bbox.xmin, -b.bbox.ymax))
    return blaetter


def kartenmitte(blatt: Blatt, schriftfeld_mm: tuple[float, float], abstand_mm: float = ABSTAND_MM,
                uebersicht_mm: tuple[float, float] | None = None) -> tuple[float, float]:
    """
    Mittelpunkt des Kartenausschnitts: Die Flurstücke werden – wenn es der Maßstab erlaubt – in den ersten der
    freien_bereiche() gelegt, in den sie passen (oberhalb oder links des Schriftfelds unten rechts, mit
    Übersichtsfenster auch an diesem unten links vorbei), damit nichts sie verdeckt.
    """
    rb, rh = kartenrahmen_mm(blatt.format)
    mm_in_m = blatt.massstab / 1000.0
    b, h = blatt.bbox.breite / mm_in_m, blatt.bbox.hoehe / mm_in_m
    cx, cy = blatt.bbox.mitte
    for x0, y0, x1, y1 in freie_bereiche(blatt.format, schriftfeld_mm, uebersicht_mm):
        if b + 2 * abstand_mm <= x1 - x0 and h + 2 * abstand_mm <= y1 - y0:
            dx, dy = (x0 + x1 - rb) / 2.0, (y0 + y1 - rh) / 2.0   # Bereichsmitte relativ zur Rahmenmitte
            return cx - dx * mm_in_m, cy + dy * mm_in_m
    return cx, cy
