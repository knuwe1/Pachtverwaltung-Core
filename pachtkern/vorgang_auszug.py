# -*- coding: utf-8 -*-
"""
Vorgangsauszug (Issue #312, aus ui/vorgang_auszug.py herausgelöst – ohne Qt, für Plugin und Web-Anwendung):

- `auszug_html`: Kopf mit Logo und Name der Gemeinde, Vorgang (Nummer, Objekt, eröffnet, abgeschlossen), Umfang
  (Sicht, Zeitraum) und die Einträge als Tabelle (Zeitpunkt, Aktion, Beschreibung, Begründung, Akteur); dazu die
  verknüpften Vorgänge und der Stand der Prüfsummen-Kette. Das Plugin setzt das HTML mit Qt (statistik_bericht),
  die Web-Anwendung mit WeasyPrint.
- `auszug_csv`: dieselben Einträge für die Tabellenkalkulation (Semikolon, UTF-8 mit BOM).
- `im_zeitraum`: Einträge auf einen Zeitraum begrenzen.
"""

from datetime import date, datetime
import html
import io
import json

from . import csv_sicher
from . import vertragstext_satz as satz
from . import vorgang as vg

#: Spalten des CSV-Exports (wie die Tabelle im Vorgangsfenster)
SPALTEN = ["Zeitpunkt", "Ebene", "Aktion", "Beschreibung", "Begründung", "Akteur", "Quelle"]


def _esc(text) -> str:
    return html.escape(str(text or ""))


def _zeit(z) -> str:
    return f"{z:%d.%m.%Y %H:%M:%S}" if z else ""


def im_zeitraum(eintraege: list[dict], von: date | None = None, bis: date | None = None) -> list[dict]:
    """Einträge mit Zeitpunkt von … bis (jeweils einschließlich; ohne Angabe offen)."""
    def tag(e):
        z = e["zeitpunkt"]
        return z.date() if isinstance(z, datetime) else z
    return [e for e in eintraege if (von is None or tag(e) >= von) and (bis is None or tag(e) <= bis)]


def zeitraum_text(von: date | None, bis: date | None) -> str:
    if von and bis:
        return f"{von:%d.%m.%Y} bis {bis:%d.%m.%Y}"
    if von:
        return f"ab {von:%d.%m.%Y}"
    if bis:
        return f"bis {bis:%d.%m.%Y}"
    return ""


def auszug_html(v: vg.Vorgang, eintraege: list[dict], sicht: str, verknuepfte: list[dict] | None = None,
                gemeinde: str = "", logo_png: bytes | None = None, integritaet: dict | None = None,
                stand: datetime | None = None, logo_html: str | None = None, zeitraum: str = "") -> str:
    """`logo_html`: fertiges <img> (z. B. SVG in der Web-Anwendung) statt `logo_png`."""
    stand = stand or datetime.now()
    bild = logo_html or (satz.bild_html(logo_png, hoehe_mm=16) if logo_png else "")
    logo = f'<td width="1%" valign="middle">{bild}&nbsp;&nbsp;</td>' if bild else ""
    status = (f"abgeschlossen am {v.abgeschlossen_am:%d.%m.%Y}" + (f" – {_esc(v.abschlussgrund)}" if v.abschlussgrund
                                                                     else "")) if v.abgeschlossen_am else "offen"
    umfang = f"{_esc(vg.SICHT_TEXT.get(sicht, sicht))}" + (f", {_esc(zeitraum)}" if zeitraum else "")
    teile = [
        f'<table width="100%" cellspacing="0" cellpadding="0"><tr>{logo}<td valign="middle">'
        f'<span style="font-size:17pt;"><b>Vorgangsauszug {_esc(v.vorgangsnummer)}</b></span><br>'
        f'<span style="font-size:10.5pt; color:#444;">{_esc(gemeinde)}{" · " if gemeinde else ""}'
        f"Stand {stand:%d.%m.%Y %H:%M}</span></td></tr></table><hr>",
        '<table cellspacing="0" cellpadding="2">'
        f"<tr><td><b>Objekt:</b></td><td>{_esc(vg.OBJEKT_TEXT[v.objekt_art])} {_esc(v.bezeichnung or v.objekt_schluessel)}"
        "</td></tr>"
        f"<tr><td><b>Eröffnet:</b></td><td>{v.eroeffnet_am:%d.%m.%Y}</td></tr>"
        f"<tr><td><b>Status:</b></td><td>{status}</td></tr>"
        f"<tr><td><b>Umfang:</b></td><td>{umfang} – {len(eintraege)} Einträge</td></tr>"
        "</table>",
    ]
    if eintraege:
        zeilen = "".join(
            "<tr>"
            f'<td style="white-space:nowrap;">{e["zeitpunkt"]:%d.%m.%Y %H:%M}</td>'
            f"<td>{_esc(e['aktion_text'])}</td><td>{_esc(e['text'])}</td><td>{_esc(e['grund'])}</td>"
            f"<td>{_esc(e['akteur_name'] or e['akteur'])}</td>"
            "</tr>" for e in eintraege)
        teile.append(
            '<h2 style="font-size:12pt;">Einträge</h2>'
            '<table width="100%" border="0.5" cellspacing="0" cellpadding="3" style="border-color:#999;">'
            '<tr style="background-color:#e8e8e8;"><th align="left">Zeitpunkt</th><th align="left">Aktion</th>'
            '<th align="left">Beschreibung</th><th align="left">Begründung</th><th align="left">Akteur</th></tr>'
            f"{zeilen}</table>")
    else:
        teile.append('<p style="color:#666;">Keine Einträge in dieser Sicht.</p>')
    if verknuepfte:
        teile.append('<h2 style="font-size:12pt;">Verknüpfte Vorgänge</h2><ul>' + "".join(
            f"<li>{_esc(x['beziehung'])}: {_esc(x['bezeichnung'] or x['schluessel'])}</li>" for x in verknuepfte)
            + "</ul>")
    if integritaet is not None:
        if integritaet.get("ok"):
            text = (f"Die Prüfsummen-Kette aller Vorgänge ist geprüft und vollständig ({integritaet['anzahl']} "
                    f"versiegelte Einträge; letzte Prüfsumme {_esc((integritaet.get('letzte') or '')[:16])}…).")
        else:
            text = (f"<b>Achtung:</b> Die Prüfung der Prüfsummen-Kette meldet {len(integritaet['befunde'])} "
                    "Auffälligkeit(en) – siehe Vorgangsjournal.")
        teile.append(f'<p style="font-size:8.5pt; color:#444;">{text}</p>')
    return "".join(teile)


def auszug_csv(v: vg.Vorgang, eintraege: list[dict]) -> str:
    """CSV der Einträge (Semikolon, mit BOM für Excel) – wie „Exportieren“ im Vorgangsfenster."""
    puffer = io.StringIO()
    puffer.write("﻿")
    w = csv_sicher.writer(puffer, delimiter=";", lineterminator="\r\n")
    w.writerow(["Vorgang", "Objekt"] + SPALTEN + ["Anmeldename", "Geschäftsvorfall", "Details"])
    for e in eintraege:
        w.writerow([v.vorgangsnummer, v.bezeichnung or v.objekt_schluessel, _zeit(e["zeitpunkt"]),
                    vg.EBENE_TEXT.get(e["ebene"], e["ebene"]), e["aktion_text"], e["text"] or "", e["grund"] or "",
                    e["akteur_name"] or e["akteur"], e["quelle"] or "", e["akteur"], e["geschaeftsvorfall"],
                    json.dumps(e["details"], ensure_ascii=False, default=str) if e.get("details") else ""])
    return puffer.getvalue()
