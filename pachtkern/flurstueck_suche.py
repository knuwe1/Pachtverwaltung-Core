# -*- coding: utf-8 -*-
"""
Flurstückssuche aus einem einzigen Textfeld (Issue #66) – ohne Oberfläche.

Die Eingabe kann mehrere Teile enthalten. Das Semikolon trennt immer; das Komma trennt nur, wenn alle Teile
Flurstücke bzw. Kennzeichen sind (``102, 103, 105/2``) – sonst gehört es zum Text, denn ALKIS schreibt
Eigentümer als „Nachname, Vorname“. Jeder Teil wird gedeutet als
- Flurstück: ``102``, ``102/1``, ``102/ 1``, optional mit Gemarkung (Name oder vierstellige Nummer) und/oder
  Flur davor: ``Musterstadt 102/1``, ``Flur 3 102/1``, ``Gemarkung 1245 Flur 3 102``;
- Flurstückskennzeichen: lange Folge aus Ziffern und ``_``, z. B. ``051245___00102000000``;
- sonst Eigentümer (Teil des Namens).
Findet eine Flurstücksangabe mit Text nichts, wird derselbe Text als Eigentümer gesucht.
"""

from dataclasses import dataclass, field
import re
from typing import Any

STICHWORT = re.compile(r"\b(?:flst\.?|flurstück|flurstueck)(?:\s+|$)", re.IGNORECASE)
KENNZEICHEN = re.compile(r"^[\d_]{10,}$")
FLURSTUECK = re.compile(
    r"^(?:(?:gemarkung|gmk\.?)\s*)?"
    r"(?:(?P<gem>\d{4}|[^\d\s/][^\d/]*?)\s*)?"
    r"(?:flur\s*(?P<flur>\d+)\s*)?"
    r"(?P<z>\d+)\s*(?:/\s*(?P<n>\d+))?$",
    re.IGNORECASE,
)

FLURSTUECK_ART, KENNZEICHEN_ART, EIGENTUEMER_ART = "flurstueck", "kennzeichen", "eigentuemer"


@dataclass
class Suchteil:
    roh: str
    art: str
    gemarkung: str | None = None
    flur: int | None = None
    zaehler: int | None = None
    nenner: int | None = None

    def kurz(self) -> str:
        if self.art != FLURSTUECK_ART:
            return self.roh
        return f"{self.zaehler}/{self.nenner}" if self.nenner is not None else str(self.zaehler)


@dataclass
class SuchErgebnis:
    text: str
    treffer: list[dict[str, Any]] = field(default_factory=list)
    nicht_gefunden: list[str] = field(default_factory=list)
    #: True, wenn jede Flurstücksangabe genau ein Flurstück ergab -> direkt auswählen statt Trefferliste
    eindeutig: bool = True
    beschreibung: str = ""
    #: True, wenn eine Teilsuche an die Höchstzahl der Treffer stieß (genauer suchen)
    begrenzt: bool = False


def deute(roh: str) -> Suchteil:
    """Deutet einen einzelnen Suchbegriff."""
    roh = " ".join(roh.split())
    if KENNZEICHEN.match(roh):
        return Suchteil(roh, KENNZEICHEN_ART)
    m = FLURSTUECK.match(STICHWORT.sub("", roh).strip())
    if not m:
        return Suchteil(roh, EIGENTUEMER_ART)
    gem = (m.group("gem") or "").strip() or None
    return Suchteil(roh, FLURSTUECK_ART, gemarkung=gem,
                    flur=int(m.group("flur")) if m.group("flur") else None,
                    zaehler=int(m.group("z")),
                    nenner=int(m.group("n")) if m.group("n") else None)


def zerlege(text: str) -> list[Suchteil]:
    teile = []
    for abschnitt in (text or "").split(";"):
        if not abschnitt.strip():
            continue
        stuecke = [deute(x) for x in abschnitt.split(",") if x.strip()]
        if not stuecke:
            continue
        if len(stuecke) > 1 and all(t.art != EIGENTUEMER_ART for t in stuecke):
            teile += stuecke
        else:
            teile.append(deute(abschnitt))
    return teile


#: Höchstzahl der Treffer je Suchbegriff
MAX_TREFFER = 500


def suche(repo, text: str) -> SuchErgebnis:
    """Sucht alle Teile der Eingabe in den aktuellen Flurstücken (repo.suche_flurstuecke)."""
    erg = SuchErgebnis(text=text)
    gesehen: set[str] = set()
    beschreibungen = []
    for teil in zerlege(text):
        if teil.art == KENNZEICHEN_ART:
            rows = repo.suche_flurstuecke(limit=MAX_TREFFER, kennzeichen=teil.roh)
            art = "Kennzeichen"
        elif teil.art == FLURSTUECK_ART:
            rows = repo.suche_flurstuecke(limit=MAX_TREFFER, zaehler=teil.zaehler, nenner=teil.nenner,
                                          flur=teil.flur, gemarkung=teil.gemarkung, nenner_exakt=True)
            if not rows and teil.nenner is None:
                # „102“ ohne Flurstück 102 ohne Nenner: alle 102/… anbieten
                rows = repo.suche_flurstuecke(limit=MAX_TREFFER, zaehler=teil.zaehler, flur=teil.flur,
                                              gemarkung=teil.gemarkung)
            art = "Flurstück"
            if not rows and teil.gemarkung:
                rows = repo.suche_flurstuecke(limit=MAX_TREFFER, eigentuemer=teil.roh)
                art = "Eigentümer"
        else:
            rows = repo.suche_flurstuecke(limit=MAX_TREFFER, eigentuemer=teil.roh)
            art = "Eigentümer"

        if not rows:
            erg.nicht_gefunden.append(teil.roh)
            continue
        if art == "Eigentümer" or len(rows) > 1:
            erg.eindeutig = False
        if len(rows) >= MAX_TREFFER:
            erg.begrenzt = True
        beschreibungen.append(f"{art} „{teil.roh}“: {len(rows)}")
        for r in rows:
            if r["gml_id"] not in gesehen:
                gesehen.add(r["gml_id"])
                erg.treffer.append(dict(r))
    erg.beschreibung = " · ".join(beschreibungen)
    return erg
