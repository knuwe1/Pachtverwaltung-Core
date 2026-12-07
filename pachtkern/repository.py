# -*- coding: utf-8 -*-
"""
Repository-Klasse für alle fachlichen Datenbankoperationen:
- Abfrage und Anlage von Pächtern (pacht.partei)
- Abfrage und Anlage von Pachtverträgen (pacht.vertrag)
- Abfrage und Anlage von Pachtflächen / Teilflächen (pacht.pacht_flaeche)
- ALKIS-Flurstücksverschneidung und Fortführungs-Management
"""

import hashlib
from typing import Any
from psycopg2.extras import Json

from . import kartenfilter_regeln as kfr
from . import vertrag_sortierung as vs
from .db import (
    mit_quelle,
    DatabaseManager,
    DatenbankUpdateErforderlich,
    ist_rechtefehler,
    versionsmarke_aktuell,
    versionsmarke_setzen,
)


#: Laufzeit-DDL für Kartenfilter und ALKIS-Caches (auch von scripts/db_update.py ausgeführt)
ALKIS_FILTER_DDL = """
    ALTER TABLE public.ax_flurstueck
        ADD COLUMN IF NOT EXISTS eigentuemer_cache TEXT,
        ADD COLUMN IF NOT EXISTS nutzungsarten_cache TEXT;

    CREATE OR REPLACE FUNCTION public.fn_refresh_alkis_flurstueck_caches()
    RETURNS VOID
    LANGUAGE plpgsql
    AS $$
    BEGIN
        UPDATE public.ax_flurstueck f
        SET eigentuemer_cache = COALESCE(eig.eigentuemer_alkis, 'Unbekannt / Mehrere')
        FROM (
            SELECT
                f_inner.ogc_fid,
                STRING_AGG(
                    DISTINCT (p.nachnameoderfirma || COALESCE(', ' || p.vorname, '')),
                    ' / '
                ) AS eigentuemer_alkis
            FROM public.ax_flurstueck f_inner
            LEFT JOIN public.ax_buchungsstelle bs
                ON bs.gml_id = f_inner.istgebucht AND bs.endet IS NULL
            LEFT JOIN public.ax_buchungsblatt bb
                ON bb.gml_id = bs.istbestandteilvon AND bb.endet IS NULL
            LEFT JOIN public.ax_namensnummer nn
                ON nn.istbestandteilvon = bb.gml_id AND nn.endet IS NULL
            LEFT JOIN public.ax_person p
                ON p.gml_id = nn.benennt AND p.endet IS NULL
            WHERE f_inner.endet IS NULL
            GROUP BY f_inner.ogc_fid
        ) eig
        WHERE f.ogc_fid = eig.ogc_fid;

        UPDATE public.ax_flurstueck f
        SET nutzungsarten_cache = COALESCE(lw.nutzungsarten_alkis, 'Sonstige Fläche / Siedlung / Wald')
        FROM (
            SELECT
                f_inner.ogc_fid,
                STRING_AGG(
                    DISTINCT CASE l.vegetationsmerkmal
                        WHEN 1010 THEN 'Ackerland (1010)'
                        WHEN 1020 THEN 'Grasland / Grünland (1020)'
                        WHEN 1030 THEN 'Gartenland (1030)'
                        WHEN 1040 THEN 'Weingarten (1040)'
                        WHEN 1050 THEN 'Obstplantage / Streuobst (1050)'
                        WHEN 1200 THEN 'Landwirtschaftliche Betriebsfläche / Brachland (1200)'
                        ELSE 'Landwirtschaft (' || COALESCE(l.vegetationsmerkmal::text, 'unbestimmt') || ')'
                    END,
                    ', '
                ) AS nutzungsarten_alkis
            FROM public.ax_flurstueck f_inner
            LEFT JOIN public.ax_landwirtschaft l
                ON l.endet IS NULL
               AND f_inner.wkb_geometry && l.wkb_geometry
               AND ST_Intersects(f_inner.wkb_geometry, l.wkb_geometry)
               AND NOT ST_Touches(f_inner.wkb_geometry, l.wkb_geometry)
            WHERE f_inner.endet IS NULL
            GROUP BY f_inner.ogc_fid
        ) lw
        WHERE f.ogc_fid = lw.ogc_fid;
    END;
    $$;

    CREATE OR REPLACE VIEW public.v_alkis_flurstuecke_aktuell AS
    SELECT
        f.ogc_fid,
        f.gml_id,
        f.beginnt,
        f.land,
        f.gemarkungsnummer,
        COALESCE(g.bezeichnung, 'Gemarkung ' || f.gemarkungsnummer) AS gemarkung_name,
        COALESCE(f.flurnummer, 0) AS flurnummer,
        f.zaehler,
        f.nenner,
        CASE
            WHEN f.nenner IS NOT NULL AND f.nenner > 0 THEN f.zaehler::text || '/' || f.nenner::text
            ELSE f.zaehler::text
        END AS flurstuecksnummer_kurz,
        f.flurstueckskennzeichen,
        f.amtlicheflaeche,
        ROUND(ST_Area(f.wkb_geometry)::numeric, 2) AS gis_flaeche_m2,
        COALESCE(
            f.eigentuemer_cache,
            eig.eigentuemer_alkis,
            'Unbekannt / Mehrere'
        ) AS eigentuemer_alkis,
        f.wkb_geometry,
        COALESCE(
            f.nutzungsarten_cache,
            'Sonstige Fläche / Siedlung / Wald'
        ) AS nutzungsarten_alkis
    FROM public.ax_flurstueck f
    LEFT JOIN public.ax_gemarkung g
        ON g.land = f.land AND g.gemarkungsnummer = f.gemarkungsnummer AND g.endet IS NULL
    LEFT JOIN LATERAL (
        SELECT STRING_AGG(
            DISTINCT (p.nachnameoderfirma || COALESCE(', ' || p.vorname, '')),
            ' / '
        ) AS eigentuemer_alkis
        FROM public.ax_buchungsstelle bs
        JOIN public.ax_buchungsblatt bb ON bb.gml_id = bs.istbestandteilvon AND bb.endet IS NULL
        JOIN public.ax_namensnummer nn ON nn.istbestandteilvon = bb.gml_id AND nn.endet IS NULL
        JOIN public.ax_person p ON p.gml_id = nn.benennt AND p.endet IS NULL
        WHERE f.eigentuemer_cache IS NULL
          AND bs.gml_id = f.istgebucht
          AND bs.endet IS NULL
    ) eig ON (f.eigentuemer_cache IS NULL)
    WHERE f.endet IS NULL;

    CREATE TABLE IF NOT EXISTS pacht.alkis_filter_preset (
        id                      SERIAL PRIMARY KEY,
        name                    VARCHAR(120) UNIQUE NOT NULL,
        beschreibung            TEXT,
        combine_mode            VARCHAR(10) NOT NULL DEFAULT 'AND'
                                CHECK (combine_mode IN ('AND', 'OR')),
        rules_json              JSONB NOT NULL DEFAULT '[]'::jsonb,
        sql_subset              TEXT NOT NULL,
        ist_aktiv               BOOLEAN NOT NULL DEFAULT FALSE,
        erstellt_am             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        aktualisiert_am         TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    INSERT INTO pacht.alkis_filter_preset (name, beschreibung, combine_mode, rules_json, sql_subset, ist_aktiv)
    VALUES
        (
            '1. Nur Eigentum Kommune',
            'Zeigt ausschließlich Flurstücke im Eigentum der Kommune/Gemeinde/Stadt an (AC 1).',
            'AND',
            '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}]'::jsonb,
            '"eigentuemer_alkis" ILIKE ''%Gemeinde%''',
            FALSE
        ),
        (
            '2. Nur Nutzungsart Grasland',
            'Zeigt ausschließlich Flurstücke mit der ALKIS-Nutzungsart Grasland / Grünland (1020) an (AC 2).',
            'AND',
            '[{"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
            '"nutzungsarten_alkis" ILIKE ''%Grasland%''',
            FALSE
        ),
        (
            '3. Eigentum Kommune UND Grasland',
            'Kombination (UND): Nur Flurstücke im Eigentum der Kommune, die zugleich Grasland sind (AC 3).',
            'AND',
            '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}, {"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
            '("eigentuemer_alkis" ILIKE ''%Gemeinde%'') AND ("nutzungsarten_alkis" ILIKE ''%Grasland%'')',
            FALSE
        ),
        (
            '4. Eigentum Kommune ODER Grasland',
            'Kombination (ODER): Alle Flurstücke im Eigentum der Kommune oder mit Nutzungsart Grasland (AC 4).',
            'OR',
            '[{"field": "eigentuemer_alkis", "operator": "ILIKE", "value": "Gemeinde"}, {"field": "nutzungsarten_alkis", "operator": "ILIKE", "value": "Grasland"}]'::jsonb,
            '("eigentuemer_alkis" ILIKE ''%Gemeinde%'') OR ("nutzungsarten_alkis" ILIKE ''%Grasland%'')',
            FALSE
        )
    ON CONFLICT (name) DO NOTHING;
"""

#: Versionsmarke in pacht.einstellung (Issue #49): stimmt sie, wird keine DDL ausgeführt
KEY_SCHEMA_ALKIS = "schema.alkis_filter"
SCHEMA_STAND_ALKIS = hashlib.sha256(ALKIS_FILTER_DDL.encode("utf-8")).hexdigest()[:16]


class PachtRepository:
    """Kapselt alle SQL-Zugriffe auf die Schemas 'pacht' und 'public' (ALKIS)."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self._alkis_schema_ok = False

    # -------------------------------------------------------------------------
    # 1. Verträge & Übersicht
    # -------------------------------------------------------------------------
    def list_vertraege(self, search_text: str = "", status_filter: str = "") -> list[dict[str, Any]]:
        """
        Liefert alle Pachtverträge inkl. Summen (Anzahl Lose, Gesamtfläche ha, Jahrespacht EUR, Fortführungsstatus)
        und den aktiven Dokumenten je Art (`dokumente`: Liste mit art, bezeichnung, symbol, anzahl, version,
        erstellt_am). Voraussetzung: Dokumenten-Schema (StammdatenService.ensure_schema).
        """
        query = """
            SELECT
                v.id,
                v.vertragsnummer,
                v.version,
                v.vertragsart,
                v.status,
                v.pachtbeginn,
                v.pachtende,
                v.kuendigungsfrist_monate,
                v.auto_verlaengerung_jahre,
                v.zahlungsweise,
                v.pachtzins_pauschal_eur,
                v.aktenzeichen,
                v.besondere_vereinbarungen,
                p.id AS paechter_id,
                p.partei_nr AS paechter_nr,
                p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                p.nachname_oder_firma AS paechter_nachname,
                p.vorname AS paechter_vorname,
                p.ort AS paechter_ort,
                COUNT(pf.id) AS anzahl_lose,
                COALESCE(ROUND((SUM(pf.flaeche_gis_m2) / 10000.0)::numeric, 4), 0) AS gesamt_flaeche_ha,
                COALESCE(ROUND(SUM(pf.flaeche_gis_m2)::numeric, 2), 0) AS gesamt_flaeche_m2,
                -- Jahrespacht je nach Stammdaten (#91): berechnet oder Wert am Vertrag
                    CASE WHEN (SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung') = 'PACHTLOSE'
                     THEN COALESCE(v.pachtzins_pauschal_eur, COALESCE(SUM(pf.pachtzins_berechnet_eur), 0))
                     ELSE v.pachtzins_pauschal_eur END AS jahrespacht_eur,
                COALESCE(BOOL_OR(u.hat_alkis_fortfuehrung), FALSE) AS hat_fortfuehrung,
                NOT EXISTS (
                    SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id
                ) AS ist_aktuelle_version,
                -- aktive Dokumente je Art (Issue #33), ohne Inhalte zu lesen
                (
                    SELECT COALESCE(json_agg(x ORDER BY x.art), '[]'::json)
                    FROM (
                        SELECT d.dokument_art_code AS art, a.bezeichnung, a.symbol,
                               COUNT(*) AS anzahl, MAX(d.version) AS version,
                               TO_CHAR(MAX(d.erstellt_am), 'DD.MM.YYYY') AS erstellt_am,
                               -- Bezeichnungen sonstiger Dokumente für den Tooltip (Issue #69)
                               ARRAY_AGG(d.titel ORDER BY d.dokument_datum DESC NULLS LAST, d.erstellt_am DESC)
                                   FILTER (WHERE a.einzeln) AS titel
                        FROM pacht.dokument d
                        JOIN pacht.dokument_art a ON a.code = d.dokument_art_code
                        WHERE d.vertrag_id = v.id AND d.ist_aktiv
                        GROUP BY d.dokument_art_code, a.bezeichnung, a.symbol
                    ) x
                ) AS dokumente
            FROM pacht.vertrag v
            JOIN pacht.partei p ON p.id = v.paechter_id
            LEFT JOIN pacht.pacht_flaeche pf ON pf.vertrag_id = v.id AND pf.aktiv = TRUE
            LEFT JOIN pacht.v_pacht_flaechen_uebersicht u ON u.pacht_flaeche_id = pf.id
            WHERE (%s = '' OR v.status = %s)
              AND (
                  %s = ''
                  OR v.vertragsnummer ILIKE %s
                  OR p.nachname_oder_firma ILIKE %s
                  OR COALESCE(p.vorname, '') ILIKE %s
                  OR COALESCE(v.aktenzeichen, '') ILIKE %s
                  OR COALESCE(u.betroffene_flurstuecke, '') ILIKE %s
              )
            GROUP BY v.id, p.id
            ORDER BY v.vertragsnummer ASC;
        """
        like_pattern = f"%{search_text.strip()}%"
        with self.db.get_cursor() as cur:
            cur.execute(
                query,
                (
                    status_filter,
                    status_filter,
                    search_text.strip(),
                    like_pattern,
                    like_pattern,
                    like_pattern,
                    like_pattern,
                    like_pattern,
                ),
            )
            vertraege = [dict(r) for r in cur.fetchall()]
        # Reihenfolge und Anzeigetext laut Stammdaten (nach Pächter oder Vertragsnummer)
        sortierung = vs.lese_sortierung(self.db)
        for v in vertraege:
            v["auswahl_text"] = vs.auswahl_text(v, sortierung)
        return vs.sortieren(vertraege, sortierung)

    def list_nutzungsart_flaechen(self) -> list[dict[str, Any]]:
        """
        Liefert je Vertrag und Nutzungsart die Pachtfläche (Vertragsfläche, ersatzweise GIS-Fläche)
        aller aktiven Pachtlose. Durch Nachträge abgelöste Vertragsversionen werden nicht berücksichtigt.
        """
        query = """
            SELECT
                v.id AS vertrag_id,
                v.paechter_id,
                v.status,
                pf.nutzungsart_code,
                nk.bezeichnung AS nutzungsart_bezeichnung,
                SUM(COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2)) AS flaeche_m2
            FROM pacht.vertrag v
            JOIN pacht.pacht_flaeche pf ON pf.vertrag_id = v.id AND pf.aktiv = TRUE
            JOIN pacht.nutzungsart_katalog nk ON nk.code = pf.nutzungsart_code
            WHERE NOT EXISTS (
                SELECT 1 FROM pacht.vertrag n WHERE n.vorgänger_vertrag_id = v.id
            )
            GROUP BY v.id, pf.nutzungsart_code, nk.bezeichnung;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query)
            return [dict(r) for r in cur.fetchall()]

    def list_flaechen_for_vertrag(self, vertrag_id: int) -> list[dict[str, Any]]:
        """Liefert alle Pachtlose / Teilflächen zu einem Vertrag inkl. verschnittener ALKIS-Flurstücke."""
        query = """
            SELECT
                pacht_flaeche_id,
                vertrag_id,
                vertragsnummer,
                los_bezeichnung,
                nutzungsart_code,
                nutzungsart_bezeichnung,
                ist_teilflaeche,
                berechnungsmodus,
                preis_pro_einheit_eur,
                flaeche_gis_m2,
                flaeche_gis_ha,
                flaeche_vertrag_m2,
                pachtzins_berechnet_eur,
                betroffene_flurstuecke,
                anzahl_flurstuecke,
                hat_alkis_fortfuehrung,
                auflagen,
                aktiv,
                (SELECT pf.beendet_am FROM pacht.pacht_flaeche pf WHERE pf.id = u.pacht_flaeche_id) AS beendet_am,
                -- letzte protokollierte Bearbeitung der Geometrie (Issue #72)
                (SELECT MAX(h.ausgefuehrt_am) FROM pacht.fortfuehrung_historie h
                 WHERE h.pacht_flaeche_id = u.pacht_flaeche_id
                   AND h.ereignis_typ = 'TEILFLAECHE_ZUSCHNITT') AS zuletzt_bearbeitet
            FROM pacht.v_pacht_flaechen_uebersicht u
            WHERE vertrag_id = %s
            ORDER BY pacht_flaeche_id ASC;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (vertrag_id,))
            return [dict(r) for r in cur.fetchall()]

    def list_flurstueck_refs_for_flaeche(self, pacht_flaeche_id: int) -> list[dict[str, Any]]:
        """Liefert die detaillierten Flurstücks-Verschneidungen (aktiv & historisch) eines Pachtloses."""
        query = """
            SELECT
                r.id,
                r.alkis_gml_id,
                r.flurstueckskennzeichen,
                r.gemarkungsnummer,
                r.flurnummer,
                r.zaehler::text || COALESCE('/' || r.nenner::text, '') AS flurstueck_nr,
                r.flaeche_alkis_amtlich_m2,
                r.flaeche_schnitt_gis_m2,
                r.anteil_prozent,
                r.ist_teilflaeche_von_fs,
                r.status_zuordnung,
                r.gueltig_von,
                r.gueltig_bis,
                ax.endet AS alkis_endet
            FROM pacht.pacht_flurstueck_ref r
            LEFT JOIN public.ax_flurstueck ax
                ON ax.gml_id = r.alkis_gml_id AND ax.beginnt = r.alkis_beginnt
            WHERE r.pacht_flaeche_id = %s
            ORDER BY r.status_zuordnung ASC, r.zaehler ASC, r.nenner ASC NULLS FIRST;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (pacht_flaeche_id,))
            return [dict(r) for r in cur.fetchall()]

    # -------------------------------------------------------------------------
    # 2. Parteien (Pächter) & Nutzungsarten
    # -------------------------------------------------------------------------
    def list_parteien(self, nur_aktive: bool = True) -> list[dict[str, Any]]:
        """Pächter (Standard: nur aktive – für Auswahllisten); mit aktiv und Zahl der Verträge (alle Stände)."""
        query = f"""
            SELECT
                p.id, p.partei_nr, p.rolle, p.anrede, p.nachname_oder_firma, p.vorname,
                p.betriebsnummer_lw, p.strasse_hausnr, p.plz, p.ort, p.telefon, p.email,
                p.iban, p.kassenzeichen_hkr, p.aktiv,
                (SELECT COUNT(*) FROM pacht.vertrag v WHERE v.paechter_id = p.id) AS vertraege_anzahl
            FROM pacht.partei p
            {"WHERE p.aktiv = TRUE" if nur_aktive else ""}
            ORDER BY p.nachname_oder_firma ASC;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query)
            return [dict(r) for r in cur.fetchall()]

    def create_partei(self, data: dict[str, Any]) -> int:
        query = """
            INSERT INTO pacht.partei (
                partei_nr, rolle, anrede, nachname_oder_firma, vorname,
                betriebsnummer_lw, strasse_hausnr, plz, ort, telefon, email,
                iban, kassenzeichen_hkr
            ) VALUES (
                %(partei_nr)s, %(rolle)s, %(anrede)s, %(nachname_oder_firma)s, %(vorname)s,
                %(betriebsnummer_lw)s, %(strasse_hausnr)s, %(plz)s, %(ort)s, %(telefon)s, %(email)s,
                %(iban)s, %(kassenzeichen_hkr)s
            ) RETURNING id;
        """
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(query, data)
            return cur.fetchone()["id"]

    def list_nutzungsarten(self, auch: str | None = None) -> list[dict[str, Any]]:
        """Aktive Nutzungsarten in der Reihenfolge der Stammdaten (Issue #165); `auch`: dieses Kürzel auch dann,
        wenn es inaktiv ist (z. B. die Nutzungsart eines vorhandenen Loses)."""
        query = """
            SELECT k.code, k.bezeichnung, k.alkis_veg_merkmal, k.standard_preis_ha, k.beschreibung
            FROM pacht.nutzungsart_katalog k
            WHERE COALESCE((to_jsonb(k) ->> 'aktiv')::boolean, TRUE) OR k.code = %s
            ORDER BY COALESCE((to_jsonb(k) ->> 'sortierung')::integer, 100), k.bezeichnung, k.code;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (auch or "",))
            return [dict(r) for r in cur.fetchall()]

    # -------------------------------------------------------------------------
    # 3. Vertrag anlegen / bearbeiten
    # -------------------------------------------------------------------------
    def save_vertrag(self, data: dict[str, Any]) -> int:
        if data.get("id"):
            query = """
                UPDATE pacht.vertrag
                SET vertragsnummer = %(vertragsnummer)s,
                    paechter_id = %(paechter_id)s,
                    vertragsart = %(vertragsart)s,
                    status = %(status)s,
                    pachtbeginn = %(pachtbeginn)s,
                    pachtende = %(pachtende)s,
                    kuendigungsfrist_monate = %(kuendigungsfrist_monate)s,
                    auto_verlaengerung_jahre = %(auto_verlaengerung_jahre)s,
                    zahlungsweise = %(zahlungsweise)s,
                    pachtzins_pauschal_eur = %(pachtzins_pauschal_eur)s,
                    aktenzeichen = %(aktenzeichen)s,
                    besondere_vereinbarungen = %(besondere_vereinbarungen)s,
                    aktualisiert_am = NOW()
                WHERE id = %(id)s
                RETURNING id;
            """
        else:
            query = """
                INSERT INTO pacht.vertrag (
                    vertragsnummer, paechter_id, vertragsart, status,
                    pachtbeginn, pachtende, kuendigungsfrist_monate, auto_verlaengerung_jahre,
                    zahlungsweise, pachtzins_pauschal_eur, aktenzeichen, besondere_vereinbarungen
                ) VALUES (
                    %(vertragsnummer)s, %(paechter_id)s, %(vertragsart)s, %(status)s,
                    %(pachtbeginn)s, %(pachtende)s, %(kuendigungsfrist_monate)s, %(auto_verlaengerung_jahre)s,
                    %(zahlungsweise)s, %(pachtzins_pauschal_eur)s, %(aktenzeichen)s, %(besondere_vereinbarungen)s
                ) RETURNING id;
            """
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(query, data)
            return cur.fetchone()["id"]

    # -------------------------------------------------------------------------
    # 4. Teilflächen & ALKIS-Flurstücksübernahme
    # -------------------------------------------------------------------------
    def list_aktuelle_alkis_flurstuecke(
        self,
        search_text: str = "",
        gemeinde_only: bool = True,
        gml_ids: list[str] = None,
        limit: int = 250,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT
                ogc_fid,
                gml_id,
                gemarkungsnummer,
                gemarkung_name,
                flurnummer,
                flurstuecksnummer_kurz,
                flurstueckskennzeichen,
                amtlicheflaeche,
                gis_flaeche_m2,
                eigentuemer_alkis,
                COALESCE(nutzungsarten_alkis, '') AS nutzungsarten_alkis
            FROM public.v_alkis_flurstuecke_aktuell
            WHERE (
                (%s IS NOT NULL AND gml_id = ANY(%s))
                OR (
                    (%s = FALSE OR eigentuemer_alkis ILIKE '%%Gemeinde%%' OR eigentuemer_alkis ILIKE '%%Stadt%%')
                    AND (
                        %s = ''
                        OR flurstuecksnummer_kurz ILIKE %s
                        OR flurstueckskennzeichen ILIKE %s
                        OR eigentuemer_alkis ILIKE %s
                    )
                )
            )
            ORDER BY
                CASE WHEN %s IS NOT NULL AND gml_id = ANY(%s) THEN 0 ELSE 1 END,
                zaehler, nenner NULLS FIRST
            LIMIT %s;
        """
        s = search_text.strip()
        like_pat = f"%{s}%"
        gml_list = gml_ids if gml_ids else None
        with self.db.get_cursor() as cur:
            cur.execute(
                query,
                (
                    gml_list,
                    gml_list,
                    gemeinde_only,
                    s,
                    like_pat,
                    like_pat,
                    like_pat,
                    gml_list,
                    gml_list,
                    limit,
                ),
            )
            return [dict(r) for r in cur.fetchall()]

    def create_pacht_flaeche_from_alkis(
        self,
        vertrag_id: int,
        los_bezeichnung: str,
        nutzungsart_code: str,
        preis_pro_einheit_eur: float,
        flurstueck_gml_ids: list[str],
        teilflaeche_wkt: str = None,
    ) -> int:
        """Ruft die PostGIS-Funktion pacht.fn_create_pacht_flaeche_from_alkis auf."""
        return self.create_pacht_flaechen_from_alkis([{
            "vertrag_id": vertrag_id,
            "los_bezeichnung": los_bezeichnung,
            "nutzungsart_code": nutzungsart_code,
            "preis_pro_einheit_eur": preis_pro_einheit_eur,
            "flurstueck_gml_ids": flurstueck_gml_ids,
            "teilflaeche_wkt": teilflaeche_wkt,
        }])[0]

    def create_pacht_flaechen_from_alkis(self, eintraege: list[dict[str, Any]]) -> list[int]:
        """
        Legt mehrere Pachtflächen in einer Transaktion an (z. B. Teilfläche und Restfläche beim
        Abschneiden, Issue #59) – entweder alle oder keine.
        """
        query = """
            SELECT pacht.fn_create_pacht_flaeche_from_alkis(
                %(vertrag_id)s, %(los_bezeichnung)s, %(nutzungsart_code)s, %(preis_pro_einheit_eur)s,
                %(flurstueck_gml_ids)s, %(teilflaeche_wkt)s
            ) AS new_id;
        """
        ids = []
        with self.db.get_cursor(commit=True) as cur:
            for e in eintraege:
                cur.execute(query, dict({"teilflaeche_wkt": None}, **e))
                ids.append(cur.fetchone()["new_id"])
        return ids

    # -------------------------------------------------------------------------
    # 5. ALKIS-Fortführungs-Management & Historisierung
    # -------------------------------------------------------------------------
    def list_fortfuehrung_konflikte(self) -> list[dict[str, Any]]:
        """Liefert alle Pachtflächen, deren referenzierte ALKIS-Flurstücke untergegangen sind."""
        query = """
            SELECT
                ref_id,
                pacht_flaeche_id,
                los_bezeichnung,
                vertrag_id,
                vertragsnummer,
                paechter_name,
                alt_gml_id,
                alt_kennzeichen,
                gemarkungsnummer,
                flurnummer,
                alt_flurstueck_nr,
                alt_amtliche_flaeche_m2,
                alt_pacht_schnitt_m2,
                alt_anteil_prozent,
                alkis_untergegangen_am,
                vorgeschlagene_nachfolger,
                neu_pacht_schnitt_summe_m2
            FROM pacht.v_alkis_fortfuehrung_konflikte
            ORDER BY vertragsnummer ASC, pacht_flaeche_id ASC;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query)
            return [dict(r) for r in cur.fetchall()]

    @mit_quelle("ALKIS-Fortführung")
    def resolve_alkis_fortfuehrung(
        self,
        pacht_flaeche_id: int,
        bearbeiter: str = "",
        bemerkung: str = "Katasterfortführung per Assistent übernommen",
    ) -> dict[str, Any]:
        """Übernimmt die neuen ALKIS-Nachfolgeflurstücke für eine Pachtfläche und historisiert den Altbestand.
        Ohne Bearbeiter gilt der Anmeldename (wie in den Vorgängen)."""
        from .db import anmeldename

        bearbeiter = bearbeiter or anmeldename() or "Sachbearbeitung (QGIS)"
        query = """
            SELECT *
            FROM pacht.fn_resolve_alkis_fortfuehrung(%s, %s, %s);
        """
        with self.db.get_cursor(commit=True) as cur:
            cur.execute(query, (pacht_flaeche_id, bearbeiter, bemerkung))
            row = cur.fetchone()
            return dict(row) if row else {}

    def list_fortfuehrung_historie(self, vertrag_id: int = None) -> list[dict[str, Any]]:
        """Liefert das Revisions-Log aller durchgeführten Katasterfortführungen und Flächenänderungen."""
        query = """
            SELECT
                h.id,
                h.vertrag_id,
                v.vertragsnummer,
                h.pacht_flaeche_id,
                COALESCE(pf.los_bezeichnung, h.los_bezeichnung) AS los_bezeichnung,
                h.ereignis_typ,
                h.alt_flurstuecke_text,
                h.neu_flurstuecke_text,
                h.differenz_flaeche_m2,
                h.bearbeiter,
                h.bemerkung,
                TO_CHAR(h.ausgefuehrt_am, 'DD.MM.YYYY HH24:MI') AS ausgefuehrt_am_fmt
            FROM pacht.fortfuehrung_historie h
            JOIN pacht.vertrag v ON v.id = h.vertrag_id
            LEFT JOIN pacht.pacht_flaeche pf ON pf.id = h.pacht_flaeche_id  -- Los kann gelöscht sein (#75)
            WHERE (%s IS NULL OR h.vertrag_id = %s)
            ORDER BY h.ausgefuehrt_am DESC, h.id DESC;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (vertrag_id, vertrag_id))
            return [dict(r) for r in cur.fetchall()]

    # -------------------------------------------------------------------------
    # 6. ALKIS-Flurstücksfilter & Persistenz (Issue #2)
    # -------------------------------------------------------------------------
    def suche_flurstuecke(
        self,
        zaehler: int | None = None,
        nenner: int | None = None,
        flur: int | None = None,
        gemarkung: str | None = None,
        kennzeichen: str | None = None,
        eigentuemer: str | None = None,
        nenner_exakt: bool = False,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """
        Exakte Suche in den aktuellen Flurstücken (Issue #66): nach Zähler/Nenner (nenner_exakt: ohne Nenner
        heißt „kein Nenner“), eingegrenzt durch Flur und Gemarkung (Name enthält bzw. Nummer), nach
        Flurstückskennzeichen (Anfang, „_“ wird ignoriert) oder nach Eigentümer (enthält). Mit Ausdehnung
        für das Zoomen.
        """
        bedingungen, werte = [], []
        if zaehler is not None:
            bedingungen.append("zaehler = %s")
            werte.append(zaehler)
            if nenner is not None:
                bedingungen.append("nenner = %s")
                werte.append(nenner)
            elif nenner_exakt:
                bedingungen.append("(nenner IS NULL OR nenner = 0)")
        if flur is not None:
            bedingungen.append("flurnummer = %s")
            werte.append(flur)
        if gemarkung:
            bedingungen.append("(gemarkung_name ILIKE %s OR gemarkungsnummer::text = %s)")
            werte += [f"%{gemarkung}%", gemarkung]
        if kennzeichen:
            bedingungen.append("REPLACE(flurstueckskennzeichen, '_', '') LIKE %s")
            werte.append(kennzeichen.replace("_", "") + "%")
        if eigentuemer:
            bedingungen.append("eigentuemer_alkis ILIKE %s")
            werte.append(f"%{eigentuemer}%")
        if not bedingungen:
            return []
        query = f"""
            SELECT gml_id, flurstuecksnummer_kurz, gemarkungsnummer, gemarkung_name, flurnummer, zaehler, nenner,
                   flurstueckskennzeichen, amtlicheflaeche, eigentuemer_alkis, nutzungsarten_alkis,
                   ST_XMin(wkb_geometry) AS xmin, ST_YMin(wkb_geometry) AS ymin,
                   ST_XMax(wkb_geometry) AS xmax, ST_YMax(wkb_geometry) AS ymax
            FROM public.v_alkis_flurstuecke_aktuell
            WHERE {" AND ".join(bedingungen)}
            ORDER BY gemarkung_name, flurnummer, zaehler, nenner NULLS FIRST
            LIMIT %s;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, werte + [limit])
            return [dict(r) for r in cur.fetchall()]

    def flurstueck_umrisse_wkt(self, gml_ids: list[str]) -> list[str]:
        """Geometrien (WKT, EPSG:25832) aktueller Flurstücke – z. B. für die Umrandung beim Zeichnen."""
        if not gml_ids:
            return []
        with self.db.get_cursor() as cur:
            cur.execute(
                "SELECT ST_AsText(wkb_geometry) AS wkt FROM public.v_alkis_flurstuecke_aktuell WHERE gml_id = ANY(%s);",
                (list(gml_ids),),
            )
            return [r["wkt"] for r in cur.fetchall()]

    def flurstuecke_je_vertrag(self, vertrag_ids: list[int] | None = None) -> dict[int, list[dict[str, Any]]]:
        """
        Aktuell zugeordnete Flurstücke der aktiven Pachtlose je Vertrag (eindeutig, nach Nummer sortiert):
        {vertrag_id: [{"nummer": "255/2", "flurnummer": 3, "gemarkungsnummer": "1245"}, …]}.
        """
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT pf.vertrag_id, r.gemarkungsnummer, r.flurnummer, r.zaehler, r.nenner
                FROM pacht.pacht_flurstueck_ref r
                JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv
                WHERE r.status_zuordnung = 'AKTIV' AND (%s::int[] IS NULL OR pf.vertrag_id = ANY(%s::int[]))
                ORDER BY pf.vertrag_id, r.gemarkungsnummer, r.flurnummer, r.zaehler, r.nenner NULLS FIRST;
                """,
                (vertrag_ids, vertrag_ids),
            )
            ergebnis: dict[int, list[dict[str, Any]]] = {}
            for r in cur.fetchall():
                nummer = f"{r['zaehler']}" + (f"/{r['nenner']}" if r["nenner"] is not None else "")
                ergebnis.setdefault(r["vertrag_id"], []).append(
                    {"nummer": nummer, "flurnummer": r["flurnummer"], "gemarkungsnummer": r["gemarkungsnummer"]})
            return ergebnis

    def flurstuecke_der_pachtflaechen(self, pacht_flaeche_ids: list[int]) -> list[str]:
        """gml_ids der aktuellen Flurstücke, auf denen die Pachtflächen liegen (z. B. für die Kartenauswahl)."""
        if not pacht_flaeche_ids:
            return []
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT r.alkis_gml_id, MAX(r.flaeche_schnitt_gis_m2) AS m2
                FROM pacht.pacht_flurstueck_ref r
                WHERE r.pacht_flaeche_id = ANY(%s) AND r.status_zuordnung = 'AKTIV'
                GROUP BY r.alkis_gml_id ORDER BY m2 DESC;
                """,
                ([int(i) for i in pacht_flaeche_ids],),
            )
            return [r["alkis_gml_id"].strip() for r in cur.fetchall()]

    def freie_flaeche_wkt(self, gml_ids: list[str], ausser_flaeche_id: int | None = None) -> str | None:
        """
        Noch freie Fläche der Flurstücke (WKT): Flurstücke ohne die aktiven Pachtflächen – Grundlage für
        Abschneiden/Ausschneiden (Issue #87). `ausser_flaeche_id` lässt eine Pachtfläche unberücksichtigt
        (beim Bearbeiten die Fläche selbst). None, wenn nichts mehr frei ist.
        """
        if not gml_ids:
            return None
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                WITH fs AS (
                    SELECT ST_Union(wkb_geometry) AS geom FROM public.v_alkis_flurstuecke_aktuell
                    WHERE gml_id = ANY(%s)
                ), belegt AS (
                    SELECT ST_Union(pf.geom) AS geom FROM pacht.pacht_flaeche pf, fs
                    WHERE pf.aktiv AND ST_Intersects(pf.geom, fs.geom) AND pf.id IS DISTINCT FROM %s
                )
                SELECT ST_AsText(CASE WHEN belegt.geom IS NULL THEN fs.geom
                                      ELSE ST_CollectionExtract(ST_Difference(fs.geom, belegt.geom), 3) END) AS wkt
                FROM fs, belegt;
                """,
                (list(gml_ids), ausser_flaeche_id),
            )
            row = cur.fetchone()
        wkt = row["wkt"] if row else None
        return wkt if wkt and "EMPTY" not in wkt.upper() else None

    def _alkis_filter_schema_aktuell(self) -> bool:
        with self.db.get_cursor() as cur:
            return versionsmarke_aktuell(cur, KEY_SCHEMA_ALKIS, SCHEMA_STAND_ALKIS)

    def update_alkis_filter_schema(self) -> None:
        """Spielt die Laufzeit-DDL der Kartenfilter ein und setzt die Versionsmarke (Eigentümerrechte)."""
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(ALKIS_FILTER_DDL)
                versionsmarke_setzen(cur, KEY_SCHEMA_ALKIS, SCHEMA_STAND_ALKIS)
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Kartenfilter und ALKIS-Zusatzspalten") from exc
            raise
        self._alkis_schema_ok = True

    def ensure_alkis_filter_schema(self) -> None:
        """
        Stellt sicher, dass die Tabelle pacht.alkis_filter_preset, die Spalte nutzungsarten_alkis
        im View public.v_alkis_flurstuecke_aktuell und die Standard-Filtervorlagen (AC 1-4)
        auch in bereits bestehenden Datenbank-Installationen vorhanden sind. DDL läuft nur, wenn die
        Versionsmarke fehlt oder veraltet ist (Issue #49); danach genügen reine Datenrechte.
        """
        if not self._alkis_schema_ok:
            self._alkis_schema_ok = self._alkis_filter_schema_aktuell()
        if not self._alkis_schema_ok:
            self.update_alkis_filter_schema()
        try:
            with self.db.get_cursor(commit=True) as cur:
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM public.ax_flurstueck WHERE endet IS NULL AND nutzungsarten_cache IS NULL;"
                )
                missing = cur.fetchone()["cnt"]
                if missing and int(missing) > 0:
                    cur.execute("SELECT public.fn_refresh_alkis_flurstueck_caches();")
        except Exception as exc:
            if ist_rechtefehler(exc):
                raise DatenbankUpdateErforderlich("Zwischenspeicher der ALKIS-Eigentümer und -Nutzungsarten") from exc
            raise

    def list_alkis_filter_presets(self) -> list[dict[str, Any]]:
        """Liefert alle gespeicherten ALKIS-Flurstücksfilter-Vorlagen. `sql_subset` wird aus den Regeln erzeugt, der
        gespeicherte Wert nie ausgeführt (Core #5: die Tabelle ist für Arbeitsplätze schreibbar und kommt auch aus
        fremden GeoPackage-Dateien). Vorlagen ohne gültige Regeln (z. B. altes freies SQL) haben `ungueltig` und
        einen leeren Filter."""
        self.ensure_alkis_filter_schema()
        query = """
            SELECT
                id,
                name,
                COALESCE(beschreibung, '') AS beschreibung,
                combine_mode,
                rules_json,
                sql_subset,
                ist_aktiv
            FROM pacht.alkis_filter_preset
            ORDER BY name ASC;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query)
            vorlagen = [dict(r) for r in cur.fetchall()]
        for v in vorlagen:
            try:
                v["sql_subset"] = kfr.vorlage_sql(v.get("rules_json"), v.get("combine_mode") or "AND")
            except ValueError:
                v["sql_subset"] = ""
            v["ungueltig"] = not v["sql_subset"]
        return vorlagen

    def save_alkis_filter_preset(
        self,
        name: str,
        combine_mode: str,
        rules: list[dict[str, Any]],
        sql_subset: str,
        beschreibung: str = "",
        set_active: bool = True,
    ) -> int:
        """Speichert oder aktualisiert einen ALKIS-Flurstücksfilter in der Datenbank. Gespeichert wird das aus den
        Regeln erzeugte SQL (Core #5); weicht `sql_subset` davon ab (frei bearbeitet), wird nicht gespeichert –
        freies SQL lässt sich nur anwenden."""
        erzeugt = kfr.vorlage_sql(rules, combine_mode)
        if not erzeugt:
            raise ValueError("Eine Vorlage braucht mindestens eine vollständige Regel.")
        if sql_subset and " ".join(sql_subset.split()) != " ".join(erzeugt.split()):
            raise ValueError("Frei bearbeitete Filter lassen sich anwenden, aber nicht als Vorlage speichern. "
                             "Bitte die Regeln verwenden.")
        sql_subset = erzeugt
        self.ensure_alkis_filter_schema()
        with self.db.get_cursor(commit=True) as cur:
            if set_active:
                cur.execute("UPDATE pacht.alkis_filter_preset SET ist_aktiv = FALSE WHERE ist_aktiv = TRUE;")
            cur.execute(
                """
                INSERT INTO pacht.alkis_filter_preset (
                    name, beschreibung, combine_mode, rules_json, sql_subset, ist_aktiv, aktualisiert_am
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, NOW()
                )
                ON CONFLICT (name) DO UPDATE
                SET beschreibung = EXCLUDED.beschreibung,
                    combine_mode = EXCLUDED.combine_mode,
                    rules_json = EXCLUDED.rules_json,
                    sql_subset = EXCLUDED.sql_subset,
                    ist_aktiv = EXCLUDED.ist_aktiv,
                    aktualisiert_am = NOW()
                RETURNING id;
                """,
                (name.strip(), beschreibung.strip(), combine_mode, Json(rules), sql_subset.strip(), set_active),
            )
            return int(cur.fetchone()["id"])

    def set_active_alkis_filter_preset(self, preset_id: int | None) -> None:
        """Markiert einen Filter als aktiv (oder deaktiviert alle bei preset_id=None)."""
        self.ensure_alkis_filter_schema()
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("UPDATE pacht.alkis_filter_preset SET ist_aktiv = FALSE WHERE ist_aktiv = TRUE;")
            if preset_id is not None:
                cur.execute(
                    "UPDATE pacht.alkis_filter_preset SET ist_aktiv = TRUE, aktualisiert_am = NOW() WHERE id = %s;",
                    (int(preset_id),),
                )

    def delete_alkis_filter_preset(self, preset_id: int) -> None:
        """Löscht eine gespeicherte Filter-Vorlage."""
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM pacht.alkis_filter_preset WHERE id = %s;", (int(preset_id),))

    def get_alkis_attribute_suggestions(self, field_name: str, limit: int = 40) -> list[str]:
        """Liefert die häufigsten im aktuellen ALKIS-Bestand vorkommenden Werte eines Attributs als Eingabehilfe."""
        if field_name == "pacht_nutzungsart":  # Nutzungsarten der Pachtlose (Katalog), häufigste zuerst
            with self.db.get_cursor() as cur:
                cur.execute(
                    """
                    SELECT n.bezeichnung AS val, COUNT(pf.id) AS cnt FROM pacht.nutzungsart_katalog n
                    LEFT JOIN pacht.pacht_flaeche pf ON pf.nutzungsart_code = n.code AND pf.aktiv
                    GROUP BY n.bezeichnung ORDER BY cnt DESC, val LIMIT %s;
                    """,
                    (limit,),
                )
                return [str(r["val"]) for r in cur.fetchall()]
        allowed_fields = {
            "eigentuemer_alkis",
            "nutzungsarten_alkis",
            "gemarkung_name",
            "gemarkungsnummer",
            "flurnummer",
            "flurstuecksnummer_kurz",
        }
        if field_name not in allowed_fields:
            return []
        query = f"""
            SELECT {field_name}::text AS val, COUNT(*) AS cnt
            FROM public.v_alkis_flurstuecke_aktuell
            WHERE {field_name} IS NOT NULL AND {field_name}::text <> ''
            GROUP BY {field_name}::text
            ORDER BY cnt DESC, val ASC
            LIMIT %s;
        """
        with self.db.get_cursor() as cur:
            cur.execute(query, (limit,))
            vals = [str(r["val"]) for r in cur.fetchall()]
        if field_name == "nutzungsarten_alkis":
            for extra in ("Grasland", "Grünland", "Ackerland", "Gartenland", "Obstplantage"):
                if extra not in vals:
                    vals.insert(0, extra)
        elif field_name == "eigentuemer_alkis":
            for extra in ("Gemeinde", "Stadt"):
                if extra not in vals:
                    vals.insert(0, extra)
        return vals

    def count_alkis_flurstuecke_matching(self, sql_subset: str = "") -> tuple[int, int]:
        """
        Prüft einen SQL-Filterausdruck gegen public.v_alkis_flurstuecke_aktuell und gibt
        (treffer_anzahl, gesamt_anzahl) zurück. Wirft eine Exception bei ungültiger SQL-Syntax. Nur ein Ausdruck,
        schreibgeschützt ausgeführt (Core #5).
        """
        ausdruck = kfr.pruefe_filterausdruck(sql_subset)
        with self.db.get_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM public.v_alkis_flurstuecke_aktuell;")
            total = int(cur.fetchone()["total"])
            if not ausdruck:
                return total, total
            with kfr.nur_lesend(cur):
                cur.execute("SELECT COUNT(*) AS matched FROM public.v_alkis_flurstuecke_aktuell WHERE (" + ausdruck + ");")
                matched = int(cur.fetchone()["matched"])
            return matched, total

    # -------------------------------------------------------------------------
    # 7. Visueller Pachtvertrag-Picker (Kartenklick & Layer-Auswahl, Issue #7)
    # -------------------------------------------------------------------------
    def find_vertraege_by_alkis_flurstueck(
        self, ogc_fid: int | None = None, gml_id: str | None = None
    ) -> dict[str, Any]:
        """
        Ermittelt zu einem ALKIS-Flurstück (anhand ogc_fid oder gml_id) die Flurstücks-Stammdaten
        sowie alle darauf liegenden aktiven Pachtverträge und Pachtlose.
        """
        with self.db.get_cursor() as cur:
            if ogc_fid is not None:
                cur.execute(
                    """
                    SELECT ogc_fid, gml_id, gemarkungsnummer, gemarkung_name, flurnummer,
                           zaehler, nenner, flurstuecksnummer_kurz, flurstueckskennzeichen,
                           amtlicheflaeche, gis_flaeche_m2, eigentuemer_alkis,
                           COALESCE(nutzungsarten_alkis, '') AS nutzungsarten_alkis
                    FROM public.v_alkis_flurstuecke_aktuell
                    WHERE ogc_fid = %s;
                    """,
                    (int(ogc_fid),),
                )
            else:
                cur.execute(
                    """
                    SELECT ogc_fid, gml_id, gemarkungsnummer, gemarkung_name, flurnummer,
                           zaehler, nenner, flurstuecksnummer_kurz, flurstueckskennzeichen,
                           amtlicheflaeche, gis_flaeche_m2, eigentuemer_alkis,
                           COALESCE(nutzungsarten_alkis, '') AS nutzungsarten_alkis
                    FROM public.v_alkis_flurstuecke_aktuell
                    WHERE gml_id = %s;
                    """,
                    ((gml_id or "").strip(),),
                )
            fs_row = cur.fetchone()
            if not fs_row:
                return {"flurstueck": None, "vertraege": []}

            flurstueck = dict(fs_row)
            cur.execute(
                """
                SELECT DISTINCT
                    v.id AS vertrag_id,
                    v.vertragsnummer,
                    v.status AS vertragsstatus,
                    v.pachtbeginn,
                    v.pachtende,
                    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                    p.kassenzeichen_hkr AS buchungszeichen,
                    pf.id AS pacht_flaeche_id,
                    pf.los_bezeichnung,
                    pf.ist_teilflaeche,
                    COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) AS flaeche_m2,
                    ROUND((COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) / 100.0)::numeric, 2) AS flaeche_ar,
                    pf.pachtzins_berechnet_eur,
                    -- Jahrespacht je nach Stammdaten (#91): berechnet oder Wert am Vertrag
                    CASE WHEN (SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung') = 'PACHTLOSE'
                         THEN COALESCE(v.pachtzins_pauschal_eur, pf.pachtzins_berechnet_eur)
                         ELSE v.pachtzins_pauschal_eur END AS vertrag_pacht_eur
                FROM pacht.pacht_flurstueck_ref r
                JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv = TRUE
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE r.status_zuordnung = 'AKTIV'
                  AND (r.alkis_gml_id = %s OR r.flurstueckskennzeichen = %s)
                ORDER BY v.vertragsnummer ASC, pf.id ASC;
                """,
                (flurstueck["gml_id"], flurstueck["flurstueckskennzeichen"]),
            )
            vertraege = vs.sortieren([dict(r) for r in cur.fetchall()], vs.lese_sortierung(self.db))
            return {"flurstueck": flurstueck, "vertraege": vertraege}

    def find_vertraege_fuer_flurstuecke(
        self, gml_ids: list[str] | None = None, sql_subset: str = "", limit: int = 2000
    ) -> list[dict[str, Any]]:
        """
        Pachtlose und Verträge auf ausgewählten (gml_ids) bzw. per Kartenfilter (sql_subset auf
        public.v_alkis_flurstuecke_aktuell) eingegrenzten Flurstücken – eine Zeile je Pachtlos.
        Ohne Auswahl und ohne Filter wird nichts geliefert (dafür gibt es die Vertragsliste).
        """
        sql_subset = kfr.pruefe_filterausdruck(sql_subset) if not gml_ids else ""
        if not gml_ids and not sql_subset:
            return []
        # Filterausdruck stammt aus den gespeicherten ALKIS-Filterregeln; „%“ (ILIKE) für psycopg2 maskieren
        bedingung = "gml_id = ANY(%(gml)s)" if gml_ids else "(" + sql_subset.replace("%", "%%") + ")"
        query = f"""
            WITH sel AS (
                SELECT gml_id, flurstuecksnummer_kurz
                FROM public.v_alkis_flurstuecke_aktuell
                WHERE {bedingung}
            )
            SELECT
                v.id AS vertrag_id,
                v.vertragsnummer,
                v.status,
                p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                pf.id AS pacht_flaeche_id,
                pf.los_bezeichnung,
                STRING_AGG(DISTINCT sel.flurstuecksnummer_kurz, ', ') AS flurstuecke
            FROM sel
            JOIN pacht.pacht_flurstueck_ref r ON r.alkis_gml_id = sel.gml_id AND r.status_zuordnung = 'AKTIV'
            JOIN pacht.pacht_flaeche pf ON pf.id = r.pacht_flaeche_id AND pf.aktiv = TRUE
            JOIN pacht.vertrag v ON v.id = pf.vertrag_id
            JOIN pacht.partei p ON p.id = v.paechter_id
            GROUP BY v.id, p.id, pf.id
            ORDER BY v.vertragsnummer, pf.id
            LIMIT %(limit)s;
        """
        with self.db.get_cursor() as cur, kfr.nur_lesend(cur):
            cur.execute(query, {"gml": list(gml_ids or []), "limit": limit})
            return [dict(r) for r in cur.fetchall()]

    def find_vertraege_by_pacht_flaeche_id(self, pacht_flaeche_id: int) -> dict[str, Any]:
        """Ermittelt zu einer pacht.pacht_flaeche.id den zugehörigen Vertrag und das erste referenzierte Flurstück."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT
                    v.id AS vertrag_id,
                    v.vertragsnummer,
                    v.status AS vertragsstatus,
                    v.pachtbeginn,
                    v.pachtende,
                    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                    p.kassenzeichen_hkr AS buchungszeichen,
                    pf.id AS pacht_flaeche_id,
                    pf.los_bezeichnung,
                    pf.ist_teilflaeche,
                    COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) AS flaeche_m2,
                    ROUND((COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) / 100.0)::numeric, 2) AS flaeche_ar,
                    pf.pachtzins_berechnet_eur,
                    -- Jahrespacht je nach Stammdaten (#91): berechnet oder Wert am Vertrag
                    CASE WHEN (SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung') = 'PACHTLOSE'
                         THEN COALESCE(v.pachtzins_pauschal_eur, pf.pachtzins_berechnet_eur)
                         ELSE v.pachtzins_pauschal_eur END AS vertrag_pacht_eur
                FROM pacht.pacht_flaeche pf
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE pf.id = %s;
                """,
                (int(pacht_flaeche_id),),
            )
            row = cur.fetchone()
            if not row:
                return {"flurstueck": None, "vertraege": []}
            return {"flurstueck": None, "vertraege": [dict(row)]}

    def find_vertraege_at_point(self, x_25832: float, y_25832: float) -> dict[str, Any]:
        """
        Räumliche Abfrage für einen Kartenklick (Koordinate in EPSG:25832):
        1. Prüft, welches aktive ALKIS-Flurstück am Klickpunkt liegt.
        2. Prüft, welche Pachtflächen (pacht.pacht_flaeche) direkt am Klickpunkt liegen
           oder über pacht.pacht_flurstueck_ref diesem Flurstück zugeordnet sind.
        """
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT ogc_fid, gml_id, gemarkungsnummer, gemarkung_name, flurnummer,
                       zaehler, nenner, flurstuecksnummer_kurz, flurstueckskennzeichen,
                       amtlicheflaeche, gis_flaeche_m2, eigentuemer_alkis,
                       COALESCE(nutzungsarten_alkis, '') AS nutzungsarten_alkis
                FROM public.v_alkis_flurstuecke_aktuell
                WHERE ST_Intersects(wkb_geometry, ST_SetSRID(ST_MakePoint(%s, %s), 25832))
                ORDER BY amtlicheflaeche ASC
                LIMIT 1;
                """,
                (float(x_25832), float(y_25832)),
            )
            fs_row = cur.fetchone()
            flurstueck = dict(fs_row) if fs_row else None

            # Zuerst Pachtflächen suchen, deren Polygon direkt den Klickpunkt schneidet
            cur.execute(
                """
                SELECT DISTINCT
                    v.id AS vertrag_id,
                    v.vertragsnummer,
                    v.status AS vertragsstatus,
                    v.pachtbeginn,
                    v.pachtende,
                    p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS paechter_name,
                    p.kassenzeichen_hkr AS buchungszeichen,
                    pf.id AS pacht_flaeche_id,
                    pf.los_bezeichnung,
                    pf.ist_teilflaeche,
                    COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) AS flaeche_m2,
                    ROUND((COALESCE(pf.flaeche_vertrag_m2, pf.flaeche_gis_m2) / 100.0)::numeric, 2) AS flaeche_ar,
                    pf.pachtzins_berechnet_eur,
                    -- Jahrespacht je nach Stammdaten (#91): berechnet oder Wert am Vertrag
                    CASE WHEN (SELECT wert FROM pacht.einstellung WHERE schluessel = 'pachtzins.berechnung') = 'PACHTLOSE'
                         THEN COALESCE(v.pachtzins_pauschal_eur, pf.pachtzins_berechnet_eur)
                         ELSE v.pachtzins_pauschal_eur END AS vertrag_pacht_eur
                FROM pacht.pacht_flaeche pf
                JOIN pacht.vertrag v ON v.id = pf.vertrag_id
                JOIN pacht.partei p ON p.id = v.paechter_id
                WHERE pf.aktiv = TRUE
                  AND ST_Intersects(pf.geom, ST_SetSRID(ST_MakePoint(%s, %s), 25832))
                ORDER BY v.vertragsnummer ASC, pf.id ASC;
                """,
                (float(x_25832), float(y_25832)),
            )
            vertraege = vs.sortieren([dict(r) for r in cur.fetchall()], vs.lese_sortierung(self.db))

            # Falls keine Pachtfläche direkt am Punkt liegt, aber ein ALKIS-Flurstück getroffen wurde,
            # auch über die Flurstücks-Referenz suchen
            if not vertraege and flurstueck:
                return self.find_vertraege_by_alkis_flurstueck(ogc_fid=flurstueck["ogc_fid"])

            return {"flurstueck": flurstueck, "vertraege": vertraege}


