"""Parça sıralama: tempo rahatsızlığı (Ishizaki 2009), armonik uyum (Camelot +
kroma) ve enerji eğrisi (ısınma yayı) üzerinden ışın araması."""
from __future__ import annotations

import math

import numpy as np

from . import camelot

# Ishizaki vd. (2009): hızlanma için rahatsızlık 0.765(f-1), yavaşlama için 1/f-1.
# Rahatsızlığın başladığı oranlar 1.227 ve 0.852 -> L* = 0.174 (ikisi de).
L_THRESHOLD = 0.174


def discomfort(f: float) -> float:
    return 0.765 * (f - 1.0) if f >= 1.0 else 1.0 / f - 1.0


def meeting_tempo(a: float, b: float):
    """İki parçanın eşit rahatsızlıkla buluştuğu tempo (yavaş hızlanır, hızlı yavaşlar).

    0.765(T/lo - 1) = hi/T - 1  =>  (0.765/lo) T^2 + 0.235 T - hi = 0
    """
    lo, hi = min(a, b), max(a, b)
    if hi - lo < 1e-9:
        return lo, 0.0
    A, B, C = 0.765 / lo, 0.235, -hi
    T = (-B + math.sqrt(B * B - 4 * A * C)) / (2 * A)
    return T, discomfort(T / lo)


def clamp_tempo(a: float, b: float, max_adj: float):
    """Buluşma temposu; her parçanın değişimi ±max_adj ile sınırlı.

    Dönüş (T, L, uyumlu_mu). Uyumsuzsa T=None.
    """
    T, L = meeting_tempo(a, b)
    lo_allowed = max(a, b) * (1 - max_adj)    # hızlı parça en fazla bu kadar yavaşlar
    hi_allowed = min(a, b) * (1 + max_adj)    # yavaş parça en fazla bu kadar hızlanır
    if lo_allowed > hi_allowed + 1e-9:
        return None, L, False
    T = min(max(T, lo_allowed), hi_allowed)
    L = max(discomfort(T / a), discomfort(T / b))
    return T, L, True


def energy_scores(tracks: list[dict]) -> list[float]:
    """Koleksiyona göre 1..10 enerji (Mixed In Key ölçeğine benzer ama kendi formülümüz).

    Bileşenler: tempo, başlangıç (onset) yoğunluğu, spektral merkez (parlaklık),
    vurmalı enerji oranı, yüksek seviyede geçen süre oranı.
    """
    n = len(tracks)
    if n == 1:
        return [5.0]
    F = np.array([[t["bpm"], t["feat"]["onset_rate"], math.log(max(t["feat"]["centroid"], 50.0)),
                   t["feat"]["perc_ratio"], t["feat"]["loud_frac"]] for t in tracks], dtype=float)
    w = np.array([0.30, 0.25, 0.20, 0.15, 0.10])
    Z = (F - F.mean(0)) / (F.std(0) + 1e-9)
    raw = Z @ w
    if raw.max() - raw.min() < 1e-9:
        return [5.0] * n
    return list(1 + 9 * (raw - raw.min()) / (raw.max() - raw.min()))


def energy_target(p: float, curve: str) -> float | None:
    """Setin p (0..1) konumunda hedef enerji."""
    if curve == "sabit":
        return None
    if curve == "yukselen":
        return 2.0 + 8.0 * p
    # 'isinma': düşük başla, ~%72'de tepe, sona doğru hafif in (Mixmag/Sub Club ısınma ilkesi)
    peak = 0.72
    if p <= peak:
        x = p / peak
        return 2.5 + 6.5 * (0.5 - 0.5 * math.cos(math.pi * x))
    x = (p - peak) / (1 - peak)
    return 9.0 - 1.5 * (0.5 - 0.5 * math.cos(math.pi * x))


def _mean_chroma(t: dict, part: str, n: int = 64) -> np.ndarray:
    C = np.asarray(t["beat_chroma"], dtype=float)
    s, e = t["start_beat"], t["end_beat"]
    seg = C[s:s + n] if part == "intro" else C[max(s, e - n):e + 1]
    if len(seg) == 0:
        seg = C
    v = seg.mean(0)
    return v / (np.linalg.norm(v) + 1e-9)


def pair_matrices(tracks, max_adj: float):
    n = len(tracks)
    tempo = np.zeros((n, n))
    harm = np.zeros((n, n))
    outro = [_mean_chroma(t, "outro") for t in tracks]
    intro = [_mean_chroma(t, "intro") for t in tracks]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            a, b = tracks[i], tracks[j]
            _, L, ok = clamp_tempo(a["bpm"], b["bpm"], max_adj)
            tempo[i, j] = L / L_THRESHOLD if ok else 3.0
            hc = camelot.harmonic_cost(a["camelot"], a["key_conf"], b["camelot"], b["key_conf"])
            cc = 1.0 - float(np.dot(outro[i], intro[j]))
            harm[i, j] = 0.6 * hc + 0.4 * cc
    return tempo, harm


def order_tracks(tracks: list[dict], energies: list[float], max_adj: float = 0.08,
                 curve: str = "isinma", beam: int = 64, weights=(1.0, 0.8, 0.8)):
    """Işın araması ile sıra. Dönüş: (sıra, toplam maliyet)."""
    n = len(tracks)
    if n <= 1:
        return list(range(n)), 0.0
    wt, wk, we = weights
    tempo, harm = pair_matrices(tracks, max_adj)
    bpm = np.array([t["bpm"] for t in tracks])
    E = np.array(energies)
    bmin, bmax = bpm.min(), bpm.max()

    def e_cost(j, pos, prev):
        tgt = energy_target(pos / (n - 1), curve)
        c = 0.0 if tgt is None else abs(E[j] - tgt) / 9.0
        if prev is not None:
            c += 0.5 * max(0.0, abs(E[j] - E[prev]) - 2.0) / 9.0
        return c

    states = []
    for j in range(n):
        c = we * e_cost(j, 0, None)
        if curve != "sabit" and bmax > bmin:
            c += 0.3 * (bpm[j] - bmin) / (bmax - bmin)
        states.append((c, (j,), 1 << j))
    states.sort(key=lambda s: s[0])
    states = states[:beam]
    for pos in range(1, n):
        cand = []
        for c, seq, used in states:
            i = seq[-1]
            for j in range(n):
                if used >> j & 1:
                    continue
                step = wt * tempo[i, j] + wk * harm[i, j] + we * e_cost(j, pos, i)
                if curve != "sabit" and pos / (n - 1) < 0.7 and bpm[j] < bpm[i]:
                    step += 0.3 * ((bpm[i] - bpm[j]) / bpm[i]) / 0.05
                cand.append((c + step, seq + (j,), used | (1 << j)))
        cand.sort(key=lambda s: s[0])
        # aynı son parça + aynı küme yinelenmelerini ayıkla
        seen, nxt = set(), []
        for s in cand:
            key = (s[1][-1], s[2])
            if key in seen:
                continue
            seen.add(key)
            nxt.append(s)
            if len(nxt) >= beam:
                break
        states = nxt
    best = states[0]
    return list(best[1]), float(best[0])
