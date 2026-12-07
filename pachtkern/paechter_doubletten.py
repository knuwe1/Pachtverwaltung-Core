# -*- coding: utf-8 -*-
"""
Pächter-Doubletten finden und vereinigen (Issue #254).

**Suchlauf** (`suchen`): Paare von Pächtern mit einer Ähnlichkeit (0–1) und den Gründen –
- Name: verglichen in der Vergleichsform der Namenserkennung (ohne Rechtsform, Anrede, Füllwörter;
  core/namensregeln.py), ohne Umlautschreibweise (ä = ae, ß = ss) und unabhängig von der Reihenfolge
  („Mühlmuster, Hans“ = „Hans Mühlmuster“),
- weitere Merkmale: Betriebsnummer und IBAN (gleich = sicher), E-Mail, Telefon, Anschrift (Straße + PLZ).
Kandidaten entstehen über gemeinsame Merkmale bzw. Namensteile (keine Vollvergleiche aller Paare). Paare, die der
Benutzer als „keine Doublette“ markiert hat (pacht.partei_keine_doublette), werden nicht mehr vorgeschlagen.

**Vereinigen** (`vereinigen`): Der Benutzer legt den Ziel-Pächter fest; in einer Transaktion gehen Verträge,
Bewirtschafter von Pachtflächen und Einträge in Aufgabenlisten auf ihn über, gewählte Angaben werden übernommen,
die Quell-Pächter gelöscht (Vorgang abgeschlossen mit Verweis) oder deaktiviert. Begründung laut Aktionskatalog
(`PAECHTER_VEREINIGT`, Vorgabe Pflicht); jeder Schritt steht in den Vorgängen.

Die DDL steht identisch in schema/init/24_paechter_doubletten.sql (Test).
"""

from dataclasses import dataclass, field
import difflib
import hashlib
import json
import re
from typing import Any

from . import namensregeln
from .db import DatenbankUpdateErforderlich, ist_rechtefehler, versionsmarke_aktuell, versionsmarke_setzen

SCHEMA_DDL = """
-- Paare, die keine Doubletten sind (vom Benutzer bestätigt) – der Suchlauf schlägt sie nicht mehr vor
CREATE TABLE IF NOT EXISTS pacht.partei_keine_doublette (
    partei_a            INTEGER NOT NULL REFERENCES pacht.partei(id) ON DELETE CASCADE,
    partei_b            INTEGER NOT NULL REFERENCES pacht.partei(id) ON DELETE CASCADE,
    erstellt_am         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    erstellt_von        VARCHAR(100),
    PRIMARY KEY (partei_a, partei_b),
    CHECK (partei_a < partei_b)
);

COMMENT ON TABLE pacht.partei_keine_doublette IS
'Pächter-Paare, die laut Benutzer keine Doubletten sind (Issue #254) – vom Suchlauf ausgeblendet.';

-- Aktionskatalog der Vorgänge
DO $$
BEGIN
    IF to_regclass('pacht.vorgang_aktionsart') IS NOT NULL THEN
        INSERT INTO pacht.vorgang_aktionsart (code, bezeichnung, ebene, begruendung, sortierung) VALUES
            ('PAECHTER_VEREINIGT', 'Pächter vereinigt (Doublette)', 'FACHLICH', 'PFLICHT', 27),
            ('PAECHTER_KEINE_DOUBLETTE', 'als „keine Doublette“ markiert', 'FACHLICH', 'KEINE', 28)
        ON CONFLICT (code) DO NOTHING;
    END IF;
END $$;
"""

KEY_SCHEMA = "schema.paechter_doubletten"
SCHEMA_STAND = hashlib.sha256(SCHEMA_DDL.encode("utf-8")).hexdigest()[:16]

LOESCHEN, DEAKTIVIEREN = "LOESCHEN", "DEAKTIVIEREN"
#: Angaben, die bei der Vereinigung aus einem Quell-Pächter übernommen werden können (Pächter-Nr. bleibt die des Ziels)
FELDER = [
    ("anrede", "Anrede"), ("nachname_oder_firma", "Name / Firma"), ("vorname", "Vorname"),
    ("strasse_hausnr", "Straße, Nr."), ("plz", "PLZ"), ("ort", "Ort"), ("telefon", "Telefon"), ("email", "E-Mail"),
    ("betriebsnummer_lw", "Betriebsnummer"), ("iban", "IBAN"), ("sepa_mandat_ref", "SEPA-Mandat"),
    ("kassenzeichen_hkr", "Kassenzeichen"), ("bemerkung", "Bemerkung"),
]
#: Standard-Schwelle der Ähnlichkeit im Suchlauf
SCHWELLE = 0.75

_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "è": "e", "á": "a", "à": "a"})


def normal(text: str | None) -> str:
    """Kleinbuchstaben, Umlaute ausgeschrieben, nur Buchstaben/Ziffern und einfache Leerzeichen."""
    t = (text or "").lower().translate(_UMLAUTE)
    return " ".join(re.sub(r"[^0-9a-z]+", " ", t).split())


def ziffern(text: str | None) -> str:
    return re.sub(r"\D", "", text or "")


@dataclass
class Kandidat:
    a: dict
    b: dict
    aehnlichkeit: float
    gruende: list[str] = field(default_factory=list)

    @property
    def sicher(self) -> bool:
        return self.aehnlichkeit >= 0.95


class PaechterDoublettenService:
    def __init__(self, db):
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
                raise DatenbankUpdateErforderlich("Pächter-Doubletten") from exc
            raise
        self._schema_ok = True

    # ------------------------------------------------------------------
    # Daten
    # ------------------------------------------------------------------
    def parteien(self, ids: list[int] | None = None) -> list[dict[str, Any]]:
        """Pächter mit Angaben und Anzahl der Verträge (ohne Ids: alle)."""
        with self.db.get_cursor() as cur:
            cur.execute(
                """
                SELECT p.*, p.nachname_oder_firma || COALESCE(', ' || p.vorname, '') AS name,
                       (SELECT COUNT(*) FROM pacht.vertrag v WHERE v.paechter_id = p.id)::int AS vertraege,
                       (SELECT COUNT(*) FROM pacht.vertrag v WHERE v.paechter_id = p.id AND v.status = 'AKTIV')::int
                           AS vertraege_aktiv
                FROM pacht.partei p
                WHERE %s::int[] IS NULL OR p.id = ANY(%s)
                ORDER BY p.nachname_oder_firma, p.vorname, p.id;
                """, (ids, ids))
            return [dict(r) for r in cur.fetchall()]

    def _regeln(self) -> namensregeln.Regeln:
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT wert FROM pacht.einstellung WHERE schluessel = %s;", (namensregeln.KEY_REGELN,))
                r = cur.fetchone()
            return namensregeln.Regeln.aus_einstellung(r["wert"] if r else None)
        except Exception:  # noqa: BLE001
            return namensregeln.STANDARD

    def keine_doubletten(self) -> set[tuple[int, int]]:
        self.ensure_schema()
        with self.db.get_cursor() as cur:
            cur.execute("SELECT partei_a, partei_b FROM pacht.partei_keine_doublette;")
            return {(r["partei_a"], r["partei_b"]) for r in cur.fetchall()}

    # ------------------------------------------------------------------
    # Suchlauf
    # ------------------------------------------------------------------
    def merkmale(self, p: dict, regeln: namensregeln.Regeln) -> dict[str, Any]:
        nach = normal(regeln.vergleichsform(p.get("nachname_oder_firma") or "")) or normal(p.get("nachname_oder_firma"))
        vor = normal(p.get("vorname"))
        tokens = sorted(set((nach + " " + vor).split()))
        return {
            "nach": nach, "vor": vor, "tokens": tokens, "sortiert": " ".join(tokens),
            "betrieb": ziffern(p.get("betriebsnummer_lw")),
            "iban": re.sub(r"\s", "", (p.get("iban") or "").upper()),
            "email": (p.get("email") or "").strip().lower(),
            "telefon": ziffern(p.get("telefon"))[-8:] if len(ziffern(p.get("telefon"))) >= 6 else "",
            "anschrift": (normal(p.get("strasse_hausnr")) + "|" + (p.get("plz") or "").strip())
            if p.get("strasse_hausnr") and p.get("plz") else "",
        }

    @staticmethod
    def bewerten(m1: dict, m2: dict) -> tuple[float, list[str]]:
        """Ähnlichkeit (0–1) zweier Pächter und die Gründe."""
        gruende, sicher = [], 0.0
        if m1["betrieb"] and m1["betrieb"] == m2["betrieb"]:
            sicher, _ = 1.0, gruende.append("gleiche Betriebsnummer")
        if m1["iban"] and m1["iban"] == m2["iban"]:
            sicher, _ = max(sicher, 0.95), gruende.append("gleiche IBAN")
        name = 0.0
        if m1["sortiert"] and m2["sortiert"]:
            name = difflib.SequenceMatcher(None, m1["sortiert"], m2["sortiert"]).ratio()
            if m1["nach"] == m2["nach"] and m1["nach"]:
                if m1["vor"] == m2["vor"]:
                    name, text = max(name, 0.92), "gleicher Name"
                elif not m1["vor"] or not m2["vor"]:
                    name, text = max(name, 0.8), "gleicher Name, Vorname nur einmal angegeben"
                elif m1["vor"][:1] == m2["vor"][:1]:
                    name, text = max(name, 0.82), "gleicher Name, Vorname ähnlich"
                else:
                    name, text = min(name, 0.6), "gleicher Name, anderer Vorname"
                gruende.append(text)
            elif m1["sortiert"] == m2["sortiert"]:
                name = max(name, 0.9)
                gruende.append("gleicher Name (andere Reihenfolge)")
            elif name >= 0.75:
                gruende.append(f"ähnlicher Name ({name:.0%})")
        name = min(name, 0.92)  # nur der Name: höchstens 92 % – Namensvettern sind möglich
        zusatz = 0.0
        for k, text, wert in (("email", "gleiche E-Mail", 0.15), ("telefon", "gleiche Telefonnummer", 0.12),
                              ("anschrift", "gleiche Anschrift", 0.12)):
            if m1[k] and m1[k] == m2[k]:
                zusatz += wert
                gruende.append(text)
        return round(min(1.0, max(sicher, name + zusatz if name >= 0.5 else name)), 3), gruende

    def suchen(self, schwelle: float = SCHWELLE, nur_aktive: bool = False) -> list[Kandidat]:
        """Kandidaten-Paare ab `schwelle`, beste zuerst (ohne „keine Doublette“)."""
        regeln = self._regeln()
        parteien = [p for p in self.parteien() if p.get("aktiv", True) or not nur_aktive]
        m = {p["id"]: self.merkmale(p, regeln) for p in parteien}
        nach_id = {p["id"]: p for p in parteien}
        bloecke: dict[str, list[int]] = {}
        for pid, x in m.items():
            schluessel = [f"t:{t}" for t in x["tokens"] if len(t) >= 3] + [
                f"{k}:{x[k]}" for k in ("betrieb", "iban", "email", "telefon", "anschrift") if x[k]]
            if x["nach"]:
                schluessel.append(f"n4:{x['nach'][:4]}")
            for s in schluessel:
                bloecke.setdefault(s, []).append(pid)
        paare = set()
        for ids in bloecke.values():
            if 1 < len(ids) <= 200:  # sehr häufige Namensteile (z. B. „hof“) bilden keine Kandidaten
                for i, a in enumerate(ids):
                    for b in ids[i + 1:]:
                        paare.add((min(a, b), max(a, b)))
        ausgeschlossen = self.keine_doubletten()
        ergebnis = []
        for a, b in paare - ausgeschlossen:
            wert, gruende = self.bewerten(m[a], m[b])
            if wert >= schwelle:
                ergebnis.append(Kandidat(nach_id[a], nach_id[b], wert, gruende))
        ergebnis.sort(key=lambda k: (-k.aehnlichkeit, k.a["name"], k.b["name"]))
        return ergebnis

    def keine_doublette(self, a: int, b: int, bearbeiter: str = "") -> None:
        """Paar dauerhaft aus dem Suchlauf nehmen und in beiden Vorgängen vermerken."""
        self.ensure_schema()
        a, b = sorted((int(a), int(b)))
        if a == b:
            raise ValueError("Bitte zwei verschiedene Pächter angeben.")
        namen = {p["id"]: p["name"] for p in self.parteien([a, b])}
        with self.db.get_cursor(commit=True) as cur:
            cur.execute("INSERT INTO pacht.partei_keine_doublette (partei_a, partei_b, erstellt_von) VALUES (%s, %s, "
                        "COALESCE(NULLIF(%s, ''), session_user)) ON CONFLICT DO NOTHING;", (a, b, bearbeiter))
            for x, y in ((a, b), (b, a)):
                self._vermerk(cur, x, namen.get(x), "PAECHTER_KEINE_DOUBLETTE",
                              f"keine Doublette von {namen.get(y, y)}", {"partei_id": y}, bearbeiter)

    # ------------------------------------------------------------------
    # Vereinigen
    # ------------------------------------------------------------------
    @staticmethod
    def vorschlag_ziel(parteien: list[dict]) -> int:
        """Vorschlag für den Ziel-Pächter: aktiv, die meisten Verträge, die vollständigsten Angaben, ältester."""
        def gewicht(p):
            gefuellt = sum(1 for k, _t in FELDER if (p.get(k) or "") != "")
            return (bool(p.get("aktiv", True)), p.get("vertraege") or 0, gefuellt, -p["id"])
        return max(parteien, key=gewicht)["id"]

    @staticmethod
    def werte_vorschlag(ziel: dict, quellen: list[dict]) -> dict[str, str]:
        """Angaben nach der Vereinigung: die des Ziels; leere Felder aus den Quellen; Bemerkungen zusammengeführt."""
        werte = {}
        for k, _t in FELDER:
            if k == "bemerkung":
                teile = [x for x in [ziel.get(k)] + [q.get(k) for q in quellen] if x and str(x).strip()]
                werte[k] = "\n".join(dict.fromkeys(str(x).strip() for x in teile))
            else:
                werte[k] = ziel.get(k) or next((q.get(k) for q in quellen if q.get(k)), "") or ""
        return werte

    def vorschau(self, ziel_id: int, quell_ids: list[int]) -> dict[str, Any]:
        """Was übertragen wird: Verträge (Nummern), Bewirtschafter-Lose, Einträge in Aufgabenlisten; Hinweise."""
        quell_ids = [int(q) for q in quell_ids if int(q) != int(ziel_id)]
        with self.db.get_cursor() as cur:
            cur.execute("SELECT v.vertragsnummer, v.status, v.paechter_id FROM pacht.vertrag v "
                        "WHERE v.paechter_id = ANY(%s) ORDER BY v.vertragsnummer;", (quell_ids,))
            vertraege = [dict(r) for r in cur.fetchall()]
            cur.execute("SELECT COUNT(*)::int AS n FROM pacht.pacht_flaeche WHERE bewirtschafter_partei_id = ANY(%s);",
                        (quell_ids,))
            bewirtschafter = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*)::int AS n FROM pacht.aufgabe_objekt WHERE partei_id = ANY(%s);", (quell_ids,))
            aufgaben = cur.fetchone()["n"]
        hinweise = []
        beteiligt = self.parteien([int(ziel_id)] + quell_ids)
        for k, text in (("iban", "IBAN"), ("strasse_hausnr", "Anschrift"), ("betriebsnummer_lw", "Betriebsnummer")):
            werte = {normal(p.get(k)) for p in beteiligt if p.get(k)}
            if len(werte) > 1:
                hinweise.append(f"unterschiedliche {text} – bitte die richtige übernehmen")
        if any(not p.get("aktiv", True) for p in beteiligt if p["id"] == int(ziel_id)):
            hinweise.append("der Ziel-Pächter ist deaktiviert")
        return {"vertraege": vertraege, "bewirtschafter": bewirtschafter, "aufgaben": aufgaben, "hinweise": hinweise}

    def vereinigen(self, ziel_id: int, quell_ids: list[int], werte: dict[str, Any] | None = None,
                   quellen: str = LOESCHEN, grund: str = "", bearbeiter: str = "") -> dict[str, Any]:
        """Quell-Pächter in den Ziel-Pächter vereinigen (eine Transaktion). Liefert ziel, quellen (Namen), vertraege,
        bewirtschafter, aufgaben."""
        self.ensure_schema()
        ziel_id = int(ziel_id)
        quell_ids = sorted({int(q) for q in quell_ids} - {ziel_id})
        if not quell_ids:
            raise ValueError("Bitte mindestens einen weiteren Pächter zum Vereinigen wählen.")
        if quellen not in (LOESCHEN, DEAKTIVIEREN):
            raise ValueError(f"Unbekannte Behandlung der Quell-Pächter: {quellen}")
        if not (grund or "").strip() and self._grund_pflicht():
            raise ValueError("Bitte eine Begründung angeben.")
        werte = {k: v for k, v in (werte or {}).items() if k in dict(FELDER)}
        if "nachname_oder_firma" in werte and not str(werte["nachname_oder_firma"] or "").strip():
            raise ValueError("Der Name des Pächters darf nicht leer sein.")
        with self.db.sitzung(grund=grund, quelle="Pächter vereinigen"):
            with self.db.get_cursor(commit=True) as cur:
                cur.execute("SELECT id, partei_nr, nachname_oder_firma || COALESCE(', ' || vorname, '') AS name "
                            "FROM pacht.partei WHERE id = ANY(%s) ORDER BY id FOR UPDATE;", ([ziel_id] + quell_ids,))
                beteiligt = {r["id"]: dict(r) for r in cur.fetchall()}
                fehlend = [i for i in [ziel_id] + quell_ids if i not in beteiligt]
                if fehlend:
                    raise ValueError("Mindestens ein Pächter existiert nicht mehr.")
                ziel = beteiligt[ziel_id]
                cur.execute("UPDATE pacht.vertrag SET paechter_id = %s, aktualisiert_am = NOW() "
                            "WHERE paechter_id = ANY(%s) RETURNING vertragsnummer;", (ziel_id, quell_ids))
                vertraege = [r["vertragsnummer"] for r in cur.fetchall()]
                cur.execute("UPDATE pacht.pacht_flaeche SET bewirtschafter_partei_id = %s "
                            "WHERE bewirtschafter_partei_id = ANY(%s);", (ziel_id, quell_ids))
                bewirtschafter = cur.rowcount
                # Aufgabenlisten: steht der Ziel-Pächter schon in derselben Aufgabe, fällt der Eintrag weg
                cur.execute("DELETE FROM pacht.aufgabe_objekt o WHERE o.partei_id = ANY(%s) AND EXISTS ("
                            "SELECT 1 FROM pacht.aufgabe_objekt z WHERE z.aufgabe_id = o.aufgabe_id AND z.partei_id = %s);",
                            (quell_ids, ziel_id))
                doppelt = cur.rowcount
                cur.execute("UPDATE pacht.aufgabe_objekt o SET partei_id = %s WHERE o.partei_id = ANY(%s) AND o.id = ("
                            "SELECT MIN(x.id) FROM pacht.aufgabe_objekt x WHERE x.aufgabe_id = o.aufgabe_id "
                            "AND x.partei_id = ANY(%s));", (ziel_id, quell_ids, quell_ids))
                aufgaben = cur.rowcount
                cur.execute("DELETE FROM pacht.aufgabe_objekt WHERE partei_id = ANY(%s);", (quell_ids,))
                doppelt += cur.rowcount
                namen = ", ".join(f"{beteiligt[q]['name']} ({beteiligt[q]['partei_nr'] or q})" for q in quell_ids)
                details = {"ziel_id": ziel_id, "quell_ids": quell_ids, "vertraege": vertraege,
                           "bewirtschafter": bewirtschafter, "aufgaben": aufgaben, "werte": list(werte)}
                for q in quell_ids:
                    self._vermerk(cur, q, beteiligt[q]["name"], "PAECHTER_VEREINIGT",
                                  f"vereinigt mit {ziel['name']} ({ziel['partei_nr'] or ziel_id}) – "
                                  f"{sum(1 for _ in vertraege)} Vertrag/Verträge übertragen", details, bearbeiter)
                self._vermerk(cur, ziel_id, ziel["name"], "PAECHTER_VEREINIGT",
                              f"übernommen: {namen}" + (f" – Verträge {', '.join(vertraege)}" if vertraege else ""),
                              details, bearbeiter)
                if quellen == LOESCHEN:
                    cur.execute("DELETE FROM pacht.partei WHERE id = ANY(%s);", (quell_ids,))
                    cur.execute("SELECT to_regclass('pacht.vorgang') IS NOT NULL AS da;")
                    if cur.fetchone()["da"]:
                        cur.execute("UPDATE pacht.vorgang SET abschlussgrund = %s, abgeschlossen_am = COALESCE("
                                    "abgeschlossen_am, clock_timestamp()) WHERE objekt_art = 'PAECHTER' "
                                    "AND objekt_schluessel = ANY(%s);",
                                    (f"vereinigt mit {ziel['name']} (Pächter-ID {ziel_id})", [str(q) for q in quell_ids]))
                else:
                    cur.execute("UPDATE pacht.partei SET aktiv = FALSE, aktualisiert_am = NOW() WHERE id = ANY(%s);",
                                (quell_ids,))
                if werte:
                    gesetzt = ", ".join(f"{k} = %({k})s" for k in werte)
                    cur.execute(f"UPDATE pacht.partei SET {gesetzt}, aktualisiert_am = NOW() WHERE id = %(id)s;",
                                dict({k: (str(v).strip() or None) if v is not None else None for k, v in werte.items()},
                                     id=ziel_id))
        return {"ziel": ziel["name"], "quellen": [beteiligt[q]["name"] for q in quell_ids], "vertraege": vertraege,
                "bewirtschafter": bewirtschafter, "aufgaben": aufgaben, "doppelt": doppelt,
                "behandlung": quellen}

    def _grund_pflicht(self) -> bool:
        try:
            with self.db.get_cursor() as cur:
                cur.execute("SELECT begruendung FROM pacht.vorgang_aktionsart WHERE code = 'PAECHTER_VEREINIGT';")
                r = cur.fetchone()
            return bool(r) and r["begruendung"] == "PFLICHT"
        except Exception:  # noqa: BLE001 – ohne Vorgänge keine Pflicht
            return False

    @staticmethod
    def _vermerk(cur, partei_id: int, name: str | None, aktion: str, text: str, details: dict, bearbeiter: str) -> None:
        """Eintrag im Vorgang des Pächters (falls die Vorgänge eingerichtet und nicht abgeschaltet sind)."""
        cur.execute("SELECT to_regclass('pacht.vorgang_aktion') IS NOT NULL AS da;")
        if not cur.fetchone()["da"]:
            return
        cur.execute(
            "SELECT pacht.fn_vorgang_aktion('PAECHTER', %s, %s, %s, 'FACHLICH', %s, %s::jsonb, NULL, NULL, "
            "NULLIF(%s, '')) WHERE NOT pacht.fn_protokoll_aus('pacht.vorgang');",
            (str(partei_id), name, aktion, text, json.dumps(details, ensure_ascii=False, default=str), bearbeiter))
