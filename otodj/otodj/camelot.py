"""Ton tahmini (Krumhansl-Schmuckler) ve Camelot çarkı.

Camelot kuralları (Mixed In Key): aynı kod; aynı harfle ±1 sayı;
aynı sayıda A<->B (göreli majör/minör). Sayı farkı, dizideki diyez/bemol
sayısı farkına (beşli çemberindeki uzaklığa) karşılık gelir.
"""
from __future__ import annotations

import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl & Kessler (1982) ton profilleri, C majör / C minör
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def harmonic_template(profile: np.ndarray, s: float = 0.6, n_harm: int = 6) -> np.ndarray:
    """Profili notaların üst harmonikleriyle genişletir (h. harmonik ağırlığı s^(h-1)).

    Kroma, her notanın 3. harmoniğinden beşliye, 5. harmoniğinden majör
    üçlüye enerji sızdırır. Şablonu aynı biçimde 'bulanıklaştırmak' bu
    sızıntıyı modele katar (HPCP tabanlı ton şablonlarındaki yaklaşım).
    Sentetik testte tam isabet 12/24 -> 14/24, Camelot uzaklığı <=1 olanlar
    %71 -> %83 oldu.
    """
    out = np.zeros(12)
    for h in range(1, n_harm + 1):
        out += s ** (h - 1) * np.roll(profile, int(round(12 * np.log2(h))) % 12)
    return out


TEMPLATE_MAJOR = harmonic_template(KK_MAJOR)
TEMPLATE_MINOR = harmonic_template(KK_MINOR)


def camelot_number(pc: int, mode: str) -> int:
    """Tonik perde sınıfı (0=C) ve kipten Camelot sayısı (1..12)."""
    if mode == "minor":
        pc = (pc + 3) % 12          # göreli majörün sayısını kullan
    return ((7 * pc) % 12 + 7) % 12 + 1


def camelot_code(pc: int, mode: str) -> str:
    return f"{camelot_number(pc, mode)}{'A' if mode == 'minor' else 'B'}"


def key_name(pc: int, mode: str) -> str:
    return NOTE_NAMES[pc] + ("m" if mode == "minor" else "")


def parse_camelot(code: str):
    return int(code[:-1]), code[-1].upper()


def camelot_distance(a: str, b: str) -> int:
    """0 = aynı, 1 = uyumlu (±1 ya da A<->B), 2 = 'çapraz' ya da ±2, 3+ = çatışma."""
    na, la = parse_camelot(a)
    nb, lb = parse_camelot(b)
    d = abs(na - nb) % 12
    d = min(d, 12 - d)
    return d + (0 if la == lb else 1)


def estimate_key(chroma_mean: np.ndarray):
    """24 profile karşı Pearson korelasyonu.

    Dönüş: (pc, mode, confidence, scores). Güven, en iyi skor ile göreli
    majör/minör dışındaki en iyi ikinci skor arasındaki farka dayanır.
    """
    c = np.asarray(chroma_mean, dtype=float)
    c = (c - c.mean()) / (c.std() + 1e-12)
    scores = {}
    for mode, prof in (("major", TEMPLATE_MAJOR), ("minor", TEMPLATE_MINOR)):
        p = (prof - prof.mean()) / prof.std()
        for pc in range(12):
            scores[(pc, mode)] = float(np.dot(c, np.roll(p, pc)) / 12.0)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (pc, mode), best = ranked[0]
    rel = ((pc + 9) % 12, "minor") if mode == "major" else ((pc + 3) % 12, "major")
    second = next(s for k, s in ranked[1:] if k != rel)
    # fark 0.15 ve üstü 'emin' kabul edilir (deneysel ölçek)
    conf = float(np.clip((best - second) / 0.15, 0.0, 1.0)) * float(np.clip(best / 0.6, 0, 1))
    return pc, mode, conf, scores


def harmonic_cost(code_a: str, conf_a: float, code_b: str, conf_b: float) -> float:
    """0 (uyumlu) .. 1 (çatışma); ton güveni düşükse 0.5'e (nötr) çekilir."""
    d = camelot_distance(code_a, code_b)
    base = {0: 0.0, 1: 0.25, 2: 0.65}.get(d, 1.0)
    w = conf_a * conf_b
    return w * base + (1 - w) * 0.5


_FLATS = {"DB": "C#", "EB": "D#", "GB": "F#", "AB": "G#", "BB": "A#", "CB": "B", "FB": "E",
          "E#": "F", "B#": "C"}


def parse_key_tag(text: str):
    """Etiketteki tonu çözer: '8A', '08B', Open Key '1m'/'6d', 'Am', 'A minor', 'Amin',
    'F#m', 'Bbm', 'C', 'Db major'. Dönüş (pc, mode) ya da None."""
    if not text:
        return None
    t = text.strip().upper().replace("♯", "#").replace("♭", "B").replace(" ", "")
    import re
    m = re.fullmatch(r"0?(1[0-2]|[1-9])([AB])", t)
    if m:                                         # Camelot
        n, letter = int(m.group(1)), m.group(2)
        mode = "minor" if letter == "A" else "major"
        for pc in range(12):
            if camelot_number(pc, mode) == n:
                return pc, mode
    m = re.fullmatch(r"0?(1[0-2]|[1-9])([MD])", t)
    if m:                                         # Open Key: 1d = C = 8B
        n, letter = int(m.group(1)), m.group(2)
        cam = (n + 6) % 12 + 1
        mode = "minor" if letter == "M" else "major"
        for pc in range(12):
            if camelot_number(pc, mode) == cam:
                return pc, mode
    m = re.fullmatch(r"([A-G])([#B]?)(M|MIN|MINOR|MOLL|MAJ|MAJOR|DUR)?", t)
    if m:
        name = m.group(1) + m.group(2)
        name = _FLATS.get(name, name)
        if name not in NOTE_NAMES:
            return None
        q = m.group(3) or ""
        mode = "minor" if q in ("M", "MIN", "MINOR", "MOLL") else "major"
        return NOTE_NAMES.index(name), mode
    return None
