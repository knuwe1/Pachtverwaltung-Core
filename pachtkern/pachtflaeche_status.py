# -*- coding: utf-8 -*-
"""
Pachtflächen beenden, wieder aktivieren und endgültig löschen (Issue #75).

- Beenden ist der Normalfall: Das Los bleibt erhalten (aktiv = FALSE, beendet_am), zählt aber nirgends mehr mit.
- Endgültig löschen ist für Fehleingaben gedacht. Ein BEFORE-DELETE-Trigger protokolliert jedes Löschen –
  auch mit den QGIS-Werkzeugen – mit alter Geometrie im Revisions-Log.
- Das Revisions-Log überlebt das Löschen: pacht_flaeche_id wird NULL (ON DELETE SET NULL), die
  Los-Bezeichnung steht im Eintrag selbst.
- Bei Pauschalpacht kann der Betrag des Vertrags gleich angepasst werden; die Anpassung steht im Protokoll.
- Angaben eines Loses ändern (Bezeichnung, Nutzungsart, Auflagen, ggf. Preis) und das Los einem anderen Vertrag
  zuordnen – als Korrektur oder als Weiterverpachten zum Datum (Issue #110); jeweils mit Protokoll.
  Ohne Pachtzinsberechnung (Stammdaten, Issue #91) wird immer die Jahrespacht des Vertrags angeboten.

Die DDL steht identisch in schema/init/11_pachtflaeche_beenden.sql (Test) und wird in bestehenden Datenbanken
nur eingespielt, wenn die Versionsmarke fehlt (Issue #49).
"""

from datetime import date
from decimal import Decimal
import hashlib
from typing import Any

from .db import (
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)
from .dokumente import pachtzins_berechnet

SCHEMA_DDL = """
-- Beendet-Datum (aktiv = FALSE: Pachtfläche beendet)
ALTER TABLE pacht.pacht_flaeche
    ADD COLUMN IF NOT EXISTS beendet_am DATE;

-- Revisions-Log überlebt das Löschen einer Pachtfläche: Verweis wird NULL, Los-Bezeichnung bleibt im Eintrag
ALTER TABLE pacht.fortfuehrung_historie
    ALTER COLUMN pacht_flaeche_id DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS los_bezeichnung VARCHAR(255);

UPDATE pacht.fortfuehrung_historie h SET los_bezeichnung = pf.los_bezeichnung
FROM pacht.pacht_flaeche pf
WHERE pf.id = h.pacht_flaeche_id AND h.los_bezeichnung IS NULL;

ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_pacht_flaeche_id_fkey;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_pacht_flaeche_id_fkey
    FOREIGN KEY (pacht_flaeche_id) REFERENCES pacht.pacht_flaeche(id) ON DELETE SET NULL;

-- Neue Ereignisarten
ALTER TABLE pacht.fortfuehrung_historie
    DROP CONSTRAINT IF EXISTS fortfuehrung_historie_ereignis_typ_check;
ALTER TABLE pacht.fortfuehrung_historie
    ADD CONSTRAINT fortfuehrung_historie_ereignis_typ_check
    CHECK (ereignis_typ IN ('KATASTER_FORTFUEHRUNG', 'NACHTRAG_FLAECHEN_AENDERUNG', 'TEILFLAECHE_ZUSCHNITT',
                            'VERTRAG_ZUSAMMENFUEHRUNG', 'PACHTFLAECHE_BEENDET', 'PACHTFLAECHE_REAKTIVIERT',
                            'PACHTFLAECHE_GELOESCHT', 'ANGABEN_GEAENDERT', 'VERTRAG_GEWECHSELT',
                            'WEITERVERPACHTET'));

-- Los-Bezeichnung in jedem neuen Eintrag festhalten (auch aus älteren Triggern und Funktionen)
CREATE OR REPLACE FUNCTION pacht.trg_fn_historie_los_bezeichnung()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.los_bezeichnung IS NULL AND NEW.pacht_flaeche_id IS NOT NULL THEN
        SELECT los_bezeichnung INTO NEW.los_bezeichnung FROM pacht.pacht_flaeche WHERE id = NEW.pacht_flaeche_id;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_historie_los_bezeichnung ON pacht.fortfuehrung_historie;
CREATE TRIGGER trg_historie_los_bezeichnung
BEFORE INSERT ON pacht.fortfuehrung_historie
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_historie_los_bezeichnung();

-- Protokolle pflegen bzw. abschalten (Core #8) darf nur der Eigentümer des Schemas pacht und die Rolle pacht_bestand
-- (Wiederherstellen einer Sicherung, Importe mit „Bestand ersetzen“). Maßgeblich ist der angemeldete Benutzer
-- (session_user) – auch innerhalb einer SECURITY-DEFINER-Funktion. Für alle anderen bleiben die Schalter
-- pacht.vorgang und pacht.protokoll = 'aus' wirkungslos.
CREATE OR REPLACE FUNCTION pacht.fn_protokoll_pflege_erlaubt() RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF pg_has_role(session_user, (SELECT nspowner FROM pg_namespace WHERE nspname = 'pacht'), 'MEMBER') THEN
        RETURN TRUE;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pacht_bestand') THEN
        RETURN pg_has_role(session_user, 'pacht_bestand', 'MEMBER');
    END IF;
    RETURN FALSE;
END $$;

CREATE OR REPLACE FUNCTION pacht.fn_protokoll_aus(p_schalter TEXT) RETURNS BOOLEAN LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF COALESCE(current_setting(p_schalter, true), '') <> 'aus' THEN
        RETURN FALSE;
    END IF;
    RETURN pacht.fn_protokoll_pflege_erlaubt();
END $$;

-- Jedes Löschen einer Pachtfläche protokollieren – auch mit den QGIS-Werkzeugen. Nicht beim Löschen des
-- ganzen Vertrags (der Eintrag würde mitgelöscht) und nicht, wenn Eigentümer bzw. pacht_bestand das Protokoll
-- ausschalten (pacht.protokoll = 'aus', z. B. beim Ersetzen der Flächen durch einen Import, Core #8).
CREATE OR REPLACE FUNCTION pacht.trg_fn_pacht_flaeche_loesch_protokoll()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_alt NUMERIC(12, 2) := ROUND(ST_Area(OLD.geom)::numeric, 2);
BEGIN
    IF pacht.fn_protokoll_aus('pacht.protokoll')
       OR NOT EXISTS (SELECT 1 FROM pacht.vertrag WHERE id = OLD.vertrag_id) THEN
        RETURN OLD;
    END IF;
    INSERT INTO pacht.fortfuehrung_historie (
        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
        differenz_flaeche_m2, bearbeiter, bemerkung, alt_geom, alt_flaeche_m2, neu_flaeche_m2, los_bezeichnung
    ) VALUES (
        OLD.vertrag_id, OLD.id, 'PACHTFLAECHE_GELOESCHT',
        'Fläche vorher: ' || v_alt || ' m²', 'Pachtfläche gelöscht',
        -v_alt,
        COALESCE(NULLIF(current_setting('pacht.bearbeiter', true), ''), session_user),
        COALESCE(NULLIF(current_setting('pacht.aenderungsgrund', true), ''), 'Pachtfläche gelöscht'),
        OLD.geom, v_alt, 0, OLD.los_bezeichnung
    );
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS trg_pacht_flaeche_loesch_protokoll ON pacht.pacht_flaeche;
CREATE TRIGGER trg_pacht_flaeche_loesch_protokoll
BEFORE DELETE ON pacht.pacht_flaeche
FOR EACH ROW
EXECUTE FUNCTION pacht.trg_fn_pacht_flaeche_loesch_protokoll();

-- Fortführungen nur für aktive Pachtflächen (wie 05_fortfuehrung_engine.sql, zusätzlich pf.aktiv)
CREATE OR REPLACE VIEW pacht.v_alkis_fortfuehrung_konflikte AS
SELECT
    r.id AS ref_id,
    pf.id AS pacht_flaeche_id,
    pf.los_bezeichnung,
    v.id AS vertrag_id,
    v.vertragsnummer,
    pa.nachname_oder_firma || COALESCE(', ' || pa.vorname, '') AS paechter_name,
    r.alkis_gml_id AS alt_gml_id,
    r.flurstueckskennzeichen AS alt_kennzeichen,
    r.gemarkungsnummer,
    r.flurnummer,
    r.zaehler::text || COALESCE('/' || r.nenner::text, '') AS alt_flurstueck_nr,
    r.flaeche_alkis_amtlich_m2 AS alt_amtliche_flaeche_m2,
    r.flaeche_schnitt_gis_m2 AS alt_pacht_schnitt_m2,
    r.anteil_prozent AS alt_anteil_prozent,
    ax_alt.endet AS alkis_untergegangen_am,
    COALESCE(
        STRING_AGG(
            ax_neu.zaehler::text || COALESCE('/' || ax_neu.nenner::text, '') ||
            ' (' || ROUND(ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry))::numeric, 1) || ' m²)',
            ', ' ORDER BY ax_neu.zaehler, ax_neu.nenner
        ),
        'Kein aktuelles Nachfolge-Flurstück gefunden'
    ) AS vorgeschlagene_nachfolger,
    ROUND(
        COALESCE(SUM(ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry))), 0)::numeric,
        2
    ) AS neu_pacht_schnitt_summe_m2,
    r.flurstueck_geom_snapshot AS alt_flurstueck_geom
FROM pacht.pacht_flurstueck_ref r
JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv
JOIN pacht.vertrag v ON v.id = pf.vertrag_id
JOIN pacht.partei pa ON pa.id = v.paechter_id
LEFT JOIN public.ax_flurstueck ax_alt
    ON ax_alt.gml_id = r.alkis_gml_id AND ax_alt.beginnt = r.alkis_beginnt
LEFT JOIN public.ax_flurstueck ax_neu
    ON ax_neu.endet IS NULL
   AND ST_Intersects(pf.geom, ax_neu.wkb_geometry)
   AND ST_Area(ST_Intersection(pf.geom, ax_neu.wkb_geometry)) >= 0.50
   AND ST_Intersects(r.schnitt_geom, ax_neu.wkb_geometry)
   AND ST_Area(ST_Intersection(r.schnitt_geom, ax_neu.wkb_geometry)) >= 0.50
WHERE r.status_zuordnung = 'AKTIV'
  AND v.status IN ('AKTIV', 'ENTWURF')
  AND (ax_alt.ogc_fid IS NULL OR ax_alt.endet IS NOT NULL)
GROUP BY
    r.id, pf.id, v.id, pa.id, ax_alt.endet;
"""

#: Versionsmarke in pacht.einstellung (Issue #49)
KEY_SCHEMA = "schema.pachtflaeche_status"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

BEENDET, REAKTIVIERT, GELOESCHT = "PACHTFLAECHE_BEENDET", "PACHTFLAECHE_REAKTIVIERT", "PACHTFLAECHE_GELOESCHT"
#: Issue #110: Angaben geändert, Vertrag gewechselt (Korrektur), weiterverpachtet (neues Los im Zielvertrag)
ANGABEN, GEWECHSELT, WEITERVERPACHTET = "ANGABEN_GEAENDERT", "VERTRAG_GEWECHSELT", "WEITERVERPACHTET"
BEENDEN, REAKTIVIEREN, LOESCHEN = "beenden", "reaktivieren", "loeschen"


class PachtflaecheStatusService:
    """Pachtflächen beenden, wieder aktivieren und endgültig löschen – jeweils protokolliert."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._schema_ok = False

    def schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA, SCHEMA_STAND)

    def ensure_schema(self, erzwingen: bool = False) -> None:
        if self._schema_ok and not erzwingen:
            return
        if not erzwingen and self.schema_aktuell():
            self._schema_ok = True
            return
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(SCHEMA_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA, SCHEMA_STAND)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Pachtflächen beenden und löschen") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    def vorschau(self, flaeche_ids: list[int], aktion: str) -> dict[str, Any]:
        """
        Betroffene Lose, Vertrag mit Pauschalpacht, Fläche und Jahrespacht vorher/nachher (aktive Lose) und
        ob danach keine aktive Fläche mehr bleibt. Alle Lose müssen zum selben Vertrag gehören.
        """
        if not flaeche_ids:
            raise ValueError("Bitte mindestens eine Pachtfläche auswählen.")
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT u.pacht_flaeche_id, u.vertrag_id, u.los_bezeichnung, u.flaeche_gis_m2,
                       u.pachtzins_berechnet_eur, u.betroffene_flurstuecke, u.aktiv, pf.beendet_am
                FROM pacht.v_pacht_flaechen_uebersicht u
                JOIN pacht.pacht_flaeche pf ON pf.id = u.pacht_flaeche_id
                WHERE u.pacht_flaeche_id = ANY(%s)
                ORDER BY u.pacht_flaeche_id;
                """,
                (list(flaeche_ids),),
            )
            lose = [dict(r) for r in cur.fetchall()]
            if len(lose) != len(set(flaeche_ids)):
                raise ValueError("Mindestens eine Pachtfläche existiert nicht mehr.")
            vertraege = {lo["vertrag_id"] for lo in lose}
            if len(vertraege) != 1:
                raise ValueError("Die Pachtflächen müssen zum selben Vertrag gehören.")
            vid = vertraege.pop()
            cur.execute(
                """
                SELECT v.id, v.vertragsnummer, v.pachtzins_pauschal_eur,
                       COALESCE(SUM(pf.flaeche_gis_m2) FILTER (WHERE pf.aktiv), 0) AS flaeche_m2,
                       COALESCE(SUM(pf.pachtzins_berechnet_eur) FILTER (WHERE pf.aktiv), 0) AS pacht_lose_eur,
                       COUNT(pf.id) FILTER (WHERE pf.aktiv) AS aktive
                FROM pacht.vertrag v LEFT JOIN pacht.pacht_flaeche pf ON pf.vertrag_id = v.id
                WHERE v.id = %s GROUP BY v.id;
                """,
                (vid,),
            )
            vertrag = dict(cur.fetchone())
        if aktion == REAKTIVIEREN:
            if any(lo["aktiv"] for lo in lose):
                raise ValueError("Nur beendete Pachtflächen lassen sich wieder aktivieren.")
            vorzeichen = 1
        else:
            if aktion == BEENDEN and not all(lo["aktiv"] for lo in lose):
                raise ValueError("Beendete Pachtflächen lassen sich nicht erneut beenden.")
            vorzeichen = -1
        betroffen = [lo for lo in lose if lo["aktiv"] != (aktion == REAKTIVIEREN)]
        diff_m2 = sum(float(lo["flaeche_gis_m2"] or 0) for lo in betroffen)
        diff_eur = sum(float(lo["pachtzins_berechnet_eur"] or 0) for lo in betroffen)
        aktive_nachher = int(vertrag["aktive"]) + vorzeichen * len(betroffen)
        berechnet = pachtzins_berechnet(self.db)
        return {
            "lose": lose,
            "vertrag": vertrag,
            "pachtzins_berechnet": berechnet,
            # Betrag am Vertrag anpassbar: Pauschalpacht bzw. ohne Berechnung immer die Jahrespacht (Issue #91)
            "pauschal": vertrag["pachtzins_pauschal_eur"] is not None or not berechnet,
            "betrag_bezeichnung": "Pauschalpacht" if berechnet else "Jahrespacht",
            "flaeche_vorher_m2": float(vertrag["flaeche_m2"]),
            "flaeche_nachher_m2": float(vertrag["flaeche_m2"]) + vorzeichen * diff_m2,
            "pacht_lose_vorher_eur": float(vertrag["pacht_lose_eur"]),
            "pacht_lose_nachher_eur": float(vertrag["pacht_lose_eur"]) + vorzeichen * diff_eur,
            "keine_aktive_mehr": aktion != REAKTIVIEREN and aktive_nachher <= 0,
        }

    def ausfuehren(self, flaeche_ids: list[int], aktion: str, grund: str, bearbeiter: str = "",
                   beendet_am: date | None = None, neue_pauschalpacht: Decimal | float | None = None) -> dict:
        """
        Beendet, aktiviert oder löscht die Pachtflächen in einer Transaktion und protokolliert jede.
        `neue_pauschalpacht` (bei Pauschalpacht bzw. ohne Pachtzinsberechnung) setzt den Betrag des Vertrags neu;
        ohne Pachtzinsberechnung bedeutet 0 „keine Angabe“ (wie im Vertragsdialog).
        """
        grund = (grund or "").strip()
        if not grund:
            raise ValueError("Bitte einen Grund angeben.")
        if aktion not in (BEENDEN, REAKTIVIEREN, LOESCHEN):
            raise ValueError(f"Unbekannte Aktion: {aktion}")
        self.ensure_schema()
        info = self.vorschau(flaeche_ids, aktion)
        vertrag = info["vertrag"]
        bemerkung = grund
        alt_pauschal = vertrag["pachtzins_pauschal_eur"]
        pauschal_neu, angepasst = None, False
        if neue_pauschalpacht is not None and info["pauschal"]:
            pauschal_neu = Decimal(str(neue_pauschalpacht)).quantize(Decimal("0.01"))
            if not info["pachtzins_berechnet"] and pauschal_neu == 0:
                pauschal_neu = None
            angepasst = pauschal_neu != (Decimal(alt_pauschal) if alt_pauschal is not None else None)
        if angepasst:
            bemerkung += (f" – {info['betrag_bezeichnung']} {self._eur(alt_pauschal)} → "
                          f"{self._eur(pauschal_neu)}")

        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true);",
                        (bearbeiter or "", bemerkung))
            for lo in info["lose"]:
                fid, m2 = lo["pacht_flaeche_id"], round(float(lo["flaeche_gis_m2"] or 0), 2)
                if aktion == LOESCHEN:
                    cur.execute("DELETE FROM pacht.pacht_flaeche WHERE id = %s;", (fid,))  # Trigger protokolliert
                    continue
                if aktion == BEENDEN:
                    datum = beendet_am or date.today()
                    cur.execute("UPDATE pacht.pacht_flaeche SET aktiv = FALSE, beendet_am = %s WHERE id = %s;",
                                (datum, fid))
                    ereignis, texte, diff = BEENDET, (f"Fläche: {m2} m²", f"beendet zum {datum:%d.%m.%Y}"), -m2
                else:
                    cur.execute("UPDATE pacht.pacht_flaeche SET aktiv = TRUE, beendet_am = NULL WHERE id = %s;", (fid,))
                    ereignis, texte, diff = REAKTIVIERT, ("beendet", f"wieder aktiv, Fläche: {m2} m²"), m2
                cur.execute(
                    """
                    INSERT INTO pacht.fortfuehrung_historie (
                        vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
                        differenz_flaeche_m2, bearbeiter, bemerkung, alt_flaeche_m2, neu_flaeche_m2, los_bezeichnung
                    ) VALUES (%s, %s, %s, %s, %s, %s,
                              COALESCE(NULLIF(%s, ''), session_user), %s, %s, %s, %s);
                    """,
                    (vertrag["id"], fid, ereignis, texte[0], texte[1], diff, bearbeiter or "", bemerkung,
                     m2 if aktion == BEENDEN else 0, 0 if aktion == BEENDEN else m2, lo["los_bezeichnung"]),
                )
            if angepasst:
                cur.execute("UPDATE pacht.vertrag SET pachtzins_pauschal_eur = %s WHERE id = %s;",
                            (pauschal_neu, vertrag["id"]))
        return {"anzahl": len(info["lose"]), "vertrag_id": vertrag["id"], "pauschal_neu": pauschal_neu,
                "pacht_angepasst": angepasst, "betrag_bezeichnung": info["betrag_bezeichnung"],
                "flaeche_nachher_m2": info["flaeche_nachher_m2"]}

    @staticmethod
    def _eur(wert) -> str:
        if wert is None:
            return "keine Angabe"
        return f"{float(wert):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")

    # ------------------------------------------------------------------
    # Pachtlose verschmelzen (Issue #146)
    # ------------------------------------------------------------------
    #: Lücken bis zu dieser Breite (m) zwischen angrenzenden Losen werden beim Verschmelzen geschlossen
    VERSCHMELZEN_FUGE_M = 0.05

    def verschmelzen_vorschau(self, flaeche_ids: list[int]) -> dict[str, Any]:
        """
        Prüft das Verschmelzen: mindestens zwei aktive Lose desselben Vertrags, nicht gemischt überlagernd/normal,
        zusammenhängend. Liefert `lose` (mit Fläche, Nutzungsart, Preis, berechnetem Pachtzins), `vertrag`,
        `flaeche_m2` (Summe) und `flurstuecke` (berührte gml_ids).
        """
        ids = sorted(set(int(i) for i in flaeche_ids))
        if len(ids) < 2:
            raise ValueError("Bitte mindestens zwei Pachtlose markieren (Strg+Klick).")
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT pf.id, pf.vertrag_id, pf.los_bezeichnung, pf.nutzungsart_code, nk.bezeichnung AS nutzungsart,
                       COALESCE(nk.ueberlagernd, FALSE) AS ueberlagernd, pf.berechnungsmodus, pf.preis_pro_einheit_eur,
                       pf.flaeche_gis_m2, pf.flaeche_vertrag_m2, pf.pachtzins_berechnet_eur, pf.auflagen, pf.aktiv,
                       v.vertragsnummer
                FROM pacht.pacht_flaeche pf
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                LEFT JOIN LATERAL (SELECT k.bezeichnung, to_jsonb(k) ->> 'ueberlagernd' = 'true' AS ueberlagernd
                                   FROM pacht.nutzungsart_katalog k WHERE k.code = pf.nutzungsart_code) nk ON TRUE
                WHERE pf.id = ANY(%s) ORDER BY pf.id;
                """,
                (ids,),
            )
            lose = [dict(r) for r in cur.fetchall()]
            if len(lose) != len(ids):
                raise ValueError("Mindestens ein Pachtlos existiert nicht mehr – bitte neu laden.")
            if len({lo["vertrag_id"] for lo in lose}) != 1:
                raise ValueError("Verschmelzen geht nur mit Pachtlosen desselben Vertrags.")
            if not all(lo["aktiv"] for lo in lose):
                raise ValueError("Beendete Pachtlose lassen sich nicht verschmelzen – bitte vorher wieder aktivieren.")
            if len({bool(lo["ueberlagernd"]) for lo in lose}) != 1:
                raise ValueError("Lose einer überlagernden Nutzungsart (z. B. Jagd) lassen sich nicht mit anderen "
                                 "Losen verschmelzen.")
            cur.execute(
                """
                SELECT ST_NumGeometries(pacht.fn_ohne_splitter(ST_Union(ST_Buffer(geom, %s)))) AS teile
                FROM pacht.pacht_flaeche WHERE id = ANY(%s);
                """,
                (self.VERSCHMELZEN_FUGE_M, ids),
            )
            if cur.fetchone()["teile"] != 1:
                raise ValueError("Die Pachtlose grenzen nicht aneinander – verschmolzen werden nur zusammenhängende "
                                 "Flächen.")
            cur.execute(
                """
                SELECT DISTINCT f.gml_id FROM public.ax_flurstueck f
                JOIN pacht.pacht_flaeche pf ON pf.id = ANY(%s) AND ST_Intersects(f.wkb_geometry, pf.geom)
                WHERE f.endet IS NULL AND ST_Area(ST_Intersection(f.wkb_geometry, pf.geom)) >= 0.5
                ORDER BY f.gml_id;
                """,
                (ids,),
            )
            flurstuecke = [r["gml_id"] for r in cur.fetchall()]
            cur.execute("SELECT id, vertragsnummer, pachtzins_pauschal_eur FROM pacht.vertrag WHERE id = %s;",
                        (lose[0]["vertrag_id"],))
            vertrag = dict(cur.fetchone())
        return {"lose": lose, "vertrag": vertrag, "flurstuecke": flurstuecke,
                "flaeche_m2": round(sum(float(lo["flaeche_gis_m2"] or 0) for lo in lose), 2)}

    def verschmelzen(self, flaeche_ids: list[int], fuehrend_id: int, grund: str, bearbeiter: str = "",
                     los_bezeichnung: str | None = None) -> dict[str, Any]:
        """
        Verschmilzt die Lose zum führenden Los: Es bekommt die vereinigte Fläche (Fugen bis VERSCHMELZEN_FUGE_M
        geschlossen) und behält Nutzungsart, Preis und Auflagen; die übrigen werden gelöscht. Die Gliederung der
        berührten Flurstücke wird abgeglichen. Revisions-Log: Vergrößerung (Geometrie-Trigger) und Löschungen
        (Lösch-Trigger), jeweils mit dem Grund.
        """
        grund = (grund or "").strip()
        if not grund:
            raise ValueError("Bitte einen Grund angeben.")
        info = self.verschmelzen_vorschau(flaeche_ids)
        ids = [lo["id"] for lo in info["lose"]]
        if int(fuehrend_id) not in ids:
            raise ValueError("Das führende Los muss eines der markierten Lose sein.")
        fuehrend = next(lo for lo in info["lose"] if lo["id"] == int(fuehrend_id))
        andere = [lo for lo in info["lose"] if lo["id"] != fuehrend["id"]]
        name = (los_bezeichnung or "").strip() or fuehrend["los_bezeichnung"]
        bemerkung = f"{grund} – verschmolzen zu „{name}“: " + ", ".join(lo["los_bezeichnung"] for lo in info["lose"])
        vertrag_m2 = None
        if any(lo["flaeche_vertrag_m2"] is not None for lo in info["lose"]):
            vertrag_m2 = round(sum(float(lo["flaeche_vertrag_m2"] if lo["flaeche_vertrag_m2"] is not None
                                         else lo["flaeche_gis_m2"] or 0) for lo in info["lose"]), 2)
        fuge = self.VERSCHMELZEN_FUGE_M
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true), "
                        "set_config('pacht.gliederung', 'aus', true);", (bearbeiter or "", bemerkung))
            cur.execute("SELECT id FROM pacht.pacht_flaeche WHERE id = ANY(%s) FOR UPDATE;", (ids,))
            # vereinigen; schmale Fugen (Digitalisierung) schließen, ohne die Außengrenze zu verändern
            cur.execute(
                """
                WITH u AS (SELECT ST_Union(geom) AS g FROM pacht.pacht_flaeche WHERE id = ANY(%s)),
                zu AS (SELECT ST_Buffer(ST_Buffer(u.g, %s, 'join=mitre'), -%s, 'join=mitre') AS g FROM u)
                SELECT ST_Multi(pacht.fn_ohne_splitter(ST_Union(u.g, ST_Intersection(zu.g, ST_ConvexHull(u.g))))) AS g
                FROM u, zu;
                """,
                (ids, fuge, fuge),
            )
            vereinigt = cur.fetchone()["g"]
            cur.execute("DELETE FROM pacht.pacht_flaeche WHERE id = ANY(%s);", ([lo["id"] for lo in andere],))
            cur.execute(
                "UPDATE pacht.pacht_flaeche SET geom = %s::geometry, los_bezeichnung = %s, "
                "flaeche_vertrag_m2 = %s WHERE id = %s;",
                (vereinigt, name[:100], vertrag_m2, fuehrend["id"]),
            )
            for gml in info["flurstuecke"]:
                cur.execute("SELECT pacht.fn_gliederung_abgleichen(%s);", (gml,))
            cur.execute("SELECT flaeche_gis_m2 FROM pacht.pacht_flaeche WHERE id = %s;", (fuehrend["id"],))
            m2 = float(cur.fetchone()["flaeche_gis_m2"])
        return {"pacht_flaeche_id": fuehrend["id"], "geloescht": [lo["id"] for lo in andere],
                "flaeche_m2": m2, "los_bezeichnung": name}

    # ------------------------------------------------------------------
    # Angaben und Zuordnung eines Loses (Issue #110)
    # ------------------------------------------------------------------
    def weiterverpachten(self, cur, alt: dict[str, Any], ziel_vertrag_id: int, ziel_nummer: str, datum: date,
                         grund: str, bearbeiter: str = "") -> int:
        """Im offenen Cursor: Los `alt` (aus `los_angaben`) zum Datum beenden und im Zielvertrag als neues Los mit
        derselben Fläche anlegen; beide Verträge protokollieren. Liefert die ID des neuen Loses."""
        fid, m2, los = alt["id"], float(alt["flaeche_gis_m2"]), alt["los_bezeichnung"]
        cur.execute("UPDATE pacht.pacht_flaeche SET aktiv = FALSE, beendet_am = %s WHERE id = %s;", (datum, fid))
        self._protokoll(cur, alt["vertrag_id"], fid, BEENDET, f"Fläche: {round(m2, 2)} m²",
                        f"beendet zum {datum:%d.%m.%Y} – weiterverpachtet an Vertrag {ziel_nummer}",
                        grund, bearbeiter, m2, 0, los)
        # neues Los mit derselben Fläche; der Abgleich übernimmt die vorhandene Teilfläche (#90)
        cur.execute(
            """
            INSERT INTO pacht.pacht_flaeche (
                vertrag_id, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur,
                flaeche_vertrag_m2, auflagen, geom)
            SELECT %s, los_bezeichnung, nutzungsart_code, berechnungsmodus, preis_pro_einheit_eur,
                   flaeche_vertrag_m2, auflagen, geom
            FROM pacht.pacht_flaeche WHERE id = %s
            RETURNING id;
            """,
            (ziel_vertrag_id, fid),
        )
        neu_id = cur.fetchone()["id"]
        self._protokoll(cur, ziel_vertrag_id, neu_id, WEITERVERPACHTET, f"Vertrag {alt['vertragsnummer']}",
                        f"übernommen zum {datum:%d.%m.%Y}", grund, bearbeiter, 0, m2, los)
        return neu_id

    @staticmethod
    def _protokoll(cur, vertrag_id: int, fid: int | None, ereignis: str, vorher: str, nachher: str, bemerkung: str,
                   bearbeiter: str, alt_m2: float, neu_m2: float, los: str) -> None:
        cur.execute(
            """
            INSERT INTO pacht.fortfuehrung_historie (
                vertrag_id, pacht_flaeche_id, ereignis_typ, alt_flurstuecke_text, neu_flurstuecke_text,
                differenz_flaeche_m2, bearbeiter, bemerkung, alt_flaeche_m2, neu_flaeche_m2, los_bezeichnung
            ) VALUES (%s, %s, %s, %s, %s, %s, COALESCE(NULLIF(%s, ''), session_user), %s, %s, %s, %s);
            """,
            (vertrag_id, fid, ereignis, vorher, nachher, round(neu_m2 - alt_m2, 2), bearbeiter or "", bemerkung,
             round(alt_m2, 2), round(neu_m2, 2), los),
        )

    def los_angaben(self, pacht_flaeche_id: int) -> dict[str, Any]:
        """Angaben eines Loses mit Vertrag (Nummer, Pauschal- bzw. Jahrespacht)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT pf.id, pf.vertrag_id, pf.los_bezeichnung, pf.nutzungsart_code, pf.auflagen, pf.aktiv,
                       pf.berechnungsmodus, pf.preis_pro_einheit_eur, pf.flaeche_gis_m2,
                       v.vertragsnummer, v.pachtzins_pauschal_eur
                FROM pacht.pacht_flaeche pf JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                WHERE pf.id = %s;
                """,
                (pacht_flaeche_id,),
            )
            row = cur.fetchone()
        if not row:
            raise ValueError("Die Pachtfläche gibt es nicht mehr.")
        return dict(row)

    def angaben_aendern(self, pacht_flaeche_id: int, los_bezeichnung: str, nutzungsart_code: str,
                        auflagen: str | None, grund: str, bearbeiter: str = "",
                        preis_pro_einheit_eur: float | None = None) -> list[str]:
        """
        Bezeichnung, Nutzungsart, Auflagen und ggf. den Preis eines Loses ändern; liefert die geänderten Angaben
        (leer: nichts geändert). Wird mit Grund protokolliert.
        """
        los_bezeichnung = (los_bezeichnung or "").strip()
        if not los_bezeichnung:
            raise ValueError("Bitte eine Los-Bezeichnung angeben.")
        alt = self.los_angaben(pacht_flaeche_id)
        neu = {"los_bezeichnung": los_bezeichnung[:100], "nutzungsart_code": nutzungsart_code,
               "auflagen": (auflagen or "").strip() or None}
        if preis_pro_einheit_eur is not None:
            neu["preis_pro_einheit_eur"] = Decimal(str(preis_pro_einheit_eur)).quantize(Decimal("0.01"))
        namen = {"los_bezeichnung": "Bezeichnung", "nutzungsart_code": "Nutzungsart", "auflagen": "Auflagen",
                 "preis_pro_einheit_eur": "Preis"}
        geaendert = [k for k, w in neu.items() if w != alt[k]]
        if not geaendert:
            return []
        grund = (grund or "").strip()
        if not grund:
            raise ValueError("Bitte einen Grund angeben.")
        self.ensure_schema()
        with self.db.get_cursor(commit=True) as cur:
            # Grund und Bearbeiter auch für die Vorgänge – wie beim Umriss, Beenden, Verschmelzen (Abnahme Phase 3, #343)
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true);",
                        (bearbeiter or "", grund))
            cur.execute(
                "UPDATE pacht.pacht_flaeche SET " + ", ".join(f"{k} = %s" for k in geaendert) + " WHERE id = %s;",
                [neu[k] for k in geaendert] + [pacht_flaeche_id],
            )
            m2 = float(alt["flaeche_gis_m2"])
            self._protokoll(
                cur, alt["vertrag_id"], pacht_flaeche_id, ANGABEN,
                "; ".join(f"{namen[k]}: {alt[k] if alt[k] is not None else '–'}" for k in geaendert),
                "; ".join(f"{namen[k]}: {neu[k] if neu[k] is not None else '–'}" for k in geaendert),
                grund, bearbeiter, m2, m2, neu["los_bezeichnung"],
            )
        return [namen[k] for k in geaendert]

    def vertrag_wechseln(self, pacht_flaeche_id: int, ziel_vertrag_id: int, grund: str, bearbeiter: str = "",
                         weiterverpachten_zum: date | None = None,
                         pacht_neu: dict[int, Any] | None = None) -> dict[str, Any]:
        """
        Los einem anderen Vertrag zuordnen. Ohne Datum als Korrektur (das Los wechselt den Vertrag), mit Datum als
        Weiterverpachten: im bisherigen Vertrag zum Datum beendet, im Zielvertrag als neues Los mit derselben
        Fläche angelegt (die Teilfläche der Gliederung geht an das neue Los über). Beide Verträge protokollieren
        den Vorgang. `pacht_neu`: {vertrag_id: neuer Betrag am Vertrag (None = keine Angabe)}.
        """
        grund = (grund or "").strip()
        if not grund:
            raise ValueError("Bitte einen Grund angeben.")
        alt = self.los_angaben(pacht_flaeche_id)
        if not alt["aktiv"]:
            raise ValueError("Beendete Pachtflächen lassen sich keinem anderen Vertrag zuordnen.")
        if int(ziel_vertrag_id) == int(alt["vertrag_id"]):
            raise ValueError("Bitte einen anderen Vertrag wählen.")
        self.ensure_schema()
        m2, los = float(alt["flaeche_gis_m2"]), alt["los_bezeichnung"]
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("SELECT vertragsnummer FROM pacht.vertrag WHERE id = %s;", (ziel_vertrag_id,))
            ziel = cur.fetchone()
            if not ziel:
                raise ValueError("Der Zielvertrag existiert nicht.")
            von, nach = alt["vertragsnummer"], ziel["vertragsnummer"]
            cur.execute("SELECT set_config('pacht.bearbeiter', %s, true), set_config('pacht.aenderungsgrund', %s, true);",
                        (bearbeiter or "", grund))
            neu_id = pacht_flaeche_id
            if weiterverpachten_zum is None:
                cur.execute("UPDATE pacht.pacht_flaeche SET vertrag_id = %s WHERE id = %s;",
                            (ziel_vertrag_id, pacht_flaeche_id))
                for vid, vorzeichen in ((alt["vertrag_id"], -1), (ziel_vertrag_id, 1)):
                    self._protokoll(cur, vid, pacht_flaeche_id, GEWECHSELT, f"Vertrag {von}", f"Vertrag {nach}",
                                    grund, bearbeiter, m2 if vorzeichen < 0 else 0, m2 if vorzeichen > 0 else 0, los)
            else:
                neu_id = self.weiterverpachten(cur, alt, ziel_vertrag_id, nach, weiterverpachten_zum, grund,
                                               bearbeiter)
            for vid, betrag in (pacht_neu or {}).items():
                cur.execute("UPDATE pacht.vertrag SET pachtzins_pauschal_eur = %s WHERE id = %s;", (betrag, vid))
        return {"pacht_flaeche_id": neu_id, "von": von, "nach": nach}

