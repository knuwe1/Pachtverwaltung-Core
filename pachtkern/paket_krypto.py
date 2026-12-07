# -*- coding: utf-8 -*-
"""
Verschlüsselung des Pächter-Pakets – so gewählt, dass der Browser mit Bordmitteln (WebCrypto) entschlüsselt:

- Schlüssel: PBKDF2-HMAC-SHA256 aus dem Passwort (Salz 16 Byte, ITERATIONEN Runden) → 64 Byte:
  die ersten 32 für AES-256, die letzten 32 für HMAC-SHA256.
- Verschlüsseln: AES-256-CTR (Zählerblock = IV mit 8 Byte Zufall + 8 Byte Zähler ab 0, „length 64“ in WebCrypto).
- Echtheit und Passwortprüfung: HMAC-SHA256 über Salz ‖ IV ‖ Geheimtext (Encrypt-then-MAC).

AES kommt aus `cryptography`, wenn vorhanden; sonst rechnet eine reine Python-Umsetzung (langsamer, gleiches
Ergebnis) – so funktioniert die Erzeugung auch an QGIS-Arbeitsplätzen ohne `cryptography`. Bevor die Python-Umsetzung
zum ersten Mal verschlüsselt, prüft sie sich am Testvektor aus NIST SP 800-38A (F.5.5, CTR-AES256); weicht das
Ergebnis ab, bricht die Erzeugung ab, statt ein falsch verschlüsseltes Paket zu schreiben (Core #13).
"""

import base64
import hashlib
import hmac
import os

#: PBKDF2-Runden für neue Pakete (Empfehlung OWASP 2023 für PBKDF2-HMAC-SHA256); ältere Pakete tragen ihre Zahl
#: in der Hülle und bleiben lesbar.
ITERATIONEN = 600_000
FORMAT = "PP1-AES256CTR-HMACSHA256-PBKDF2"


def schluessel(passwort: str, salz: bytes, iterationen: int = ITERATIONEN) -> tuple[bytes, bytes]:
    roh = hashlib.pbkdf2_hmac("sha256", passwort.encode("utf-8"), salz, iterationen, dklen=64)
    return roh[:32], roh[32:]


def verschluesseln(daten: bytes, passwort: str, iterationen: int = ITERATIONEN) -> dict:
    """{format, salz, iv, iterationen, mac} (Base64) und `geheim` (Bytes)."""
    salz, iv = os.urandom(16), os.urandom(8) + bytes(8)
    k_aes, k_mac = schluessel(passwort, salz, iterationen)
    geheim = aes_ctr(k_aes, iv, daten)
    mac = hmac.new(k_mac, salz + iv + geheim, hashlib.sha256).digest()
    b64 = lambda b: base64.b64encode(b).decode("ascii")  # noqa: E731
    return {"format": FORMAT, "salz": b64(salz), "iv": b64(iv), "iterationen": iterationen, "mac": b64(mac),
            "geheim": geheim}


def entschluesseln(kopf: dict, geheim: bytes, passwort: str) -> bytes:
    """Gegenstück (für Tests); ValueError bei falschem Passwort bzw. veränderten Daten."""
    salz, iv = base64.b64decode(kopf["salz"]), base64.b64decode(kopf["iv"])
    k_aes, k_mac = schluessel(passwort, salz, int(kopf["iterationen"]))
    soll = hmac.new(k_mac, salz + iv + geheim, hashlib.sha256).digest()
    if not hmac.compare_digest(soll, base64.b64decode(kopf["mac"])):
        raise ValueError("Passwort falsch oder Daten verändert.")
    return aes_ctr(k_aes, iv, geheim)


def aes_ctr(schl: bytes, iv: bytes, daten: bytes) -> bytes:
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError:
        _selbsttest()
        return _aes_ctr_python(schl, iv, daten)
    c = Cipher(algorithms.AES(schl), modes.CTR(iv)).encryptor()
    return c.update(daten) + c.finalize()


# ---------------------------------------------------------------------------------------------------------------
# AES-256 in reinem Python (Rückfall ohne `cryptography`), T-Tabellen
# ---------------------------------------------------------------------------------------------------------------
def _tabellen():
    sbox = [0] * 256
    p = q = 1
    while True:  # S-Box aus dem multiplikativen Inversen in GF(2^8)
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1 | q >> 7) & 0xFF) ^ ((q << 2 | q >> 6) & 0xFF) ^ ((q << 3 | q >> 5) & 0xFF) \
            ^ ((q << 4 | q >> 4) & 0xFF)
        sbox[p] = x ^ 0x63
        if p == 1:
            break
    sbox[0] = 0x63

    def mal2(b):
        return ((b << 1) ^ (0x1B if b & 0x80 else 0)) & 0xFF

    t0 = []
    for s in sbox:
        s2 = mal2(s)
        t0.append((s2 << 24) | (s << 16) | (s << 8) | (s2 ^ s))
    t1 = [((w >> 8) | (w << 24)) & 0xFFFFFFFF for w in t0]
    t2 = [((w >> 16) | (w << 16)) & 0xFFFFFFFF for w in t0]
    t3 = [((w >> 24) | (w << 8)) & 0xFFFFFFFF for w in t0]
    return sbox, t0, t1, t2, t3


_SBOX = _T0 = _T1 = _T2 = _T3 = None


def _rundenschluessel(schl: bytes) -> list[int]:
    nk, nr = len(schl) // 4, {16: 10, 24: 12, 32: 14}[len(schl)]
    w = [int.from_bytes(schl[4 * i:4 * i + 4], "big") for i in range(nk)]
    rcon = 1
    for i in range(nk, 4 * (nr + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 0xFF] << 16) | (_SBOX[(t >> 8) & 0xFF] << 8) | _SBOX[t & 0xFF]
            t ^= rcon << 24
            rcon = ((rcon << 1) ^ (0x1B if rcon & 0x80 else 0)) & 0xFF
        elif nk > 6 and i % nk == 4:
            t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 0xFF] << 16) | (_SBOX[(t >> 8) & 0xFF] << 8) | _SBOX[t & 0xFF]
        w.append(w[i - nk] ^ t)
    return w


#: NIST SP 800-38A, F.5.5 CTR-AES256.Encrypt (Blöcke 1 und 2)
_NIST_SCHLUESSEL = "603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4"
_NIST_ZAEHLER = "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff"
_NIST_KLAR = "6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51"
_NIST_GEHEIM = "601ec313775789a5b7a7f504bbf3d228f443e3ca4d62b59aca84e990cacaf5c5"
_SELBSTTEST_OK = False


def _selbsttest() -> None:
    """Python-Umsetzung gegen den NIST-Testvektor prüfen (einmal je Prozess); RuntimeError bei Abweichung."""
    global _SELBSTTEST_OK
    if _SELBSTTEST_OK:
        return
    ist = _aes_ctr_python(bytes.fromhex(_NIST_SCHLUESSEL), bytes.fromhex(_NIST_ZAEHLER), bytes.fromhex(_NIST_KLAR))
    if ist != bytes.fromhex(_NIST_GEHEIM):
        raise RuntimeError("Selbsttest der AES-Verschlüsselung fehlgeschlagen – Pächter-Paket wird nicht erzeugt. "
                           "Bitte das Python-Paket „cryptography“ installieren.")
    _SELBSTTEST_OK = True


def _aes_ctr_python(schl: bytes, iv: bytes, daten: bytes) -> bytes:
    global _SBOX, _T0, _T1, _T2, _T3
    if _SBOX is None:
        _SBOX, _T0, _T1, _T2, _T3 = _tabellen()
    s, t0, t1, t2, t3 = _SBOX, _T0, _T1, _T2, _T3
    rk = _rundenschluessel(schl)
    nr = len(rk) // 4 - 1
    vorne = iv[:8]
    zaehler = int.from_bytes(iv[8:], "big")
    strom = bytearray()
    for blk in range((len(daten) + 15) // 16):
        b = vorne + ((zaehler + blk) & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "big")
        a0 = int.from_bytes(b[0:4], "big") ^ rk[0]
        a1 = int.from_bytes(b[4:8], "big") ^ rk[1]
        a2 = int.from_bytes(b[8:12], "big") ^ rk[2]
        a3 = int.from_bytes(b[12:16], "big") ^ rk[3]
        k = 4
        for _r in range(nr - 1):
            a0, a1, a2, a3 = (
                t0[a0 >> 24] ^ t1[(a1 >> 16) & 0xFF] ^ t2[(a2 >> 8) & 0xFF] ^ t3[a3 & 0xFF] ^ rk[k],
                t0[a1 >> 24] ^ t1[(a2 >> 16) & 0xFF] ^ t2[(a3 >> 8) & 0xFF] ^ t3[a0 & 0xFF] ^ rk[k + 1],
                t0[a2 >> 24] ^ t1[(a3 >> 16) & 0xFF] ^ t2[(a0 >> 8) & 0xFF] ^ t3[a1 & 0xFF] ^ rk[k + 2],
                t0[a3 >> 24] ^ t1[(a0 >> 16) & 0xFF] ^ t2[(a1 >> 8) & 0xFF] ^ t3[a2 & 0xFF] ^ rk[k + 3])
            k += 4
        for a, x, y, z, idx in ((a0, a1, a2, a3, 0), (a1, a2, a3, a0, 1), (a2, a3, a0, a1, 2), (a3, a0, a1, a2, 3)):
            wert = ((s[a >> 24] << 24) | (s[(x >> 16) & 0xFF] << 16) | (s[(y >> 8) & 0xFF] << 8) | s[z & 0xFF]) ^ rk[k + idx]
            strom += wert.to_bytes(4, "big")
    return bytes(x ^ y for x, y in zip(daten, strom))
