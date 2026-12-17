"""Test için sentetik house benzeri parçalar üretir.

Gerçek müzik değildir; amacı, doğru cevabı (BPM, ilk vuruş zamanı, ölçü
başı, cümle başı, ton) bildiğimiz sinyallerle analiz ve miks zincirini
ölçmektir.
"""
from __future__ import annotations

import numpy as np

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _midi_hz(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def _kick(sr: int) -> np.ndarray:
    n = int(0.30 * sr)
    t = np.arange(n) / sr
    f = 48 + 110 * np.exp(-t * 35)          # 158 Hz -> 48 Hz perde düşüşü
    phase = 2 * np.pi * np.cumsum(f) / sr
    env = np.exp(-t * 11)
    click = np.exp(-t * 900) * 0.35
    return (np.sin(phase) * env + click).astype(np.float32)


def _noise_burst(sr: int, dur: float, decay: float, rng, hp: bool) -> np.ndarray:
    n = int(dur * sr)
    t = np.arange(n) / sr
    x = rng.standard_normal(n)
    if hp:  # basit birinci dereceden fark = yüksek geçiren
        x = np.diff(x, prepend=0.0)
    return (x * np.exp(-t * decay) * 0.5).astype(np.float32)


def _saw(freq: float, n: int, sr: int, n_harm: int = 12, detune: float = 0.0) -> np.ndarray:
    t = np.arange(n) / sr
    f = freq * (1 + detune)
    y = np.zeros(n)
    for h in range(1, n_harm + 1):
        if f * h > sr / 2.5:
            break
        y += np.sin(2 * np.pi * f * h * t) / h
    return y


def _chords(key_pc: int, mode: str):
    """Tonu belirgin kılan dört akorluk dizi (yarım ses ofsetleri)."""
    if mode == "major":   # I - IV - V - I
        roots = [0, 5, 7, 0]
        quals = [(0, 4, 7), (0, 4, 7), (0, 4, 7), (0, 4, 7)]
    else:                 # i - iv - V - i (armonik minör)
        roots = [0, 5, 7, 0]
        quals = [(0, 3, 7), (0, 3, 7), (0, 4, 7), (0, 3, 7)]
    return [((key_pc + r) % 12, q) for r, q in zip(roots, quals)]


def make_track(
    bpm: float,
    key_pc: int,
    mode: str = "minor",
    sr: int = 44100,
    sections=(("intro", 32), ("main", 64), ("break", 32), ("main", 64), ("outro", 32)),
    lead_in: float = 0.25,
    pickup_beats: int = 0,
    density: int = 1,
    seed: int = 0,
):
    """Stereo (2, n) float32 sinyal ve doğruluk sözlüğü döndürür.

    pickup_beats: ilk ölçü başından önce gelen vuruş sayısı (anakruz);
    bu vuruşlarda yalnız davul çalar. Böylece ölçü başı fazı sınanır.
    """
    rng = np.random.default_rng(seed)
    period = 60.0 / bpm
    n_beats = pickup_beats + sum(b for _, b in sections)
    total = lead_in + n_beats * period + 2.0
    n = int(total * sr)
    out = np.zeros((2, n), dtype=np.float32)

    kick = _kick(sr)
    clap = _noise_burst(sr, 0.18, 25, rng, hp=False) * 0.6
    hat = _noise_burst(sr, 0.05, 90, rng, hp=True) * 0.35
    crash = _noise_burst(sr, 1.6, 2.2, rng, hp=True) * 0.25

    def place(sig, t, gain=1.0, pan=0.0):
        i = int(round(t * sr))
        if i >= n:
            return
        m = min(len(sig), n - i)
        gl = gain * np.sqrt(0.5 * (1 - pan))
        gr = gain * np.sqrt(0.5 * (1 + pan))
        out[0, i:i + m] += sig[:m] * gl
        out[1, i:i + m] += sig[:m] * gr

    beat_times = lead_in + np.arange(n_beats) * period
    progression = _chords(key_pc, mode)

    # bölüm etiketi, her vuruş için
    labels = ["pickup"] * pickup_beats
    for name, nb in sections:
        labels += [name] * nb

    for i, t in enumerate(beat_times):
        lab = labels[i]
        j = i - pickup_beats          # ölçü/cümle dizini (pickup negatif)
        has_kick = lab in ("intro", "main", "outro", "pickup")
        if has_kick:
            place(kick, t, 0.9)
        if lab in ("main", "outro", "intro") and j % 2 == 1:
            place(clap, t, 0.5 if lab != "intro" else 0.3, pan=0.1)
        if lab != "break":
            place(hat, t + period / 2, 0.6, pan=-0.2)
            if density >= 2:
                place(hat, t + period / 4, 0.25, pan=0.3)
                place(hat, t + 3 * period / 4, 0.25, pan=0.3)
        if j >= 0 and j % 32 == 0 and lab in ("main", "break", "outro"):
            place(crash, t, 0.7)

    # armoni: her ölçüde bir akor; bas sekizlik arka vuruşta
    bar_len = 4 * period
    nb_bar = int(round(bar_len * sr))
    env_t = np.arange(nb_bar) / sr
    pad_env = np.minimum(1, env_t / 0.02) * np.exp(-env_t * 0.6)
    for bar in range(0, n_beats - pickup_beats, 4):
        lab = labels[pickup_beats + bar]
        if lab not in ("main", "break"):
            continue
        root, qual = progression[(bar // 4) % 4]
        t0 = lead_in + (pickup_beats + bar) * period
        i0 = int(round(t0 * sr))
        m = min(nb_bar, n - i0)
        if m <= 0:
            break
        padL = np.zeros(nb_bar)
        padR = np.zeros(nb_bar)
        for q in qual:
            f = _midi_hz(60 + ((root + q) % 12))
            padL += _saw(f, nb_bar, sr, detune=-0.003)
            padR += _saw(f, nb_bar, sr, detune=+0.003)
        pad_gain = 0.06 if lab == "main" else 0.09
        out[0, i0:i0 + m] += (padL * pad_env)[:m].astype(np.float32) * pad_gain
        out[1, i0:i0 + m] += (padR * pad_env)[:m].astype(np.float32) * pad_gain
        # bas: kök nota, her vuruşun arka sekizliğinde
        fb = _midi_hz(36 + root)
        nb_note = int(period / 2 * sr * 0.9)
        tn = np.arange(nb_note) / sr
        note = (np.sin(2 * np.pi * fb * tn) + 0.3 * np.sin(4 * np.pi * fb * tn))
        note *= np.minimum(1, tn / 0.005) * np.exp(-tn * 4)
        for b in range(4):
            place(note.astype(np.float32), t0 + b * period + period / 2,
                  0.35 if b == 0 else 0.28)

    peak = float(np.max(np.abs(out)))
    out *= 0.5 / peak
    truth = {
        "bpm": bpm,
        "first_beat": float(beat_times[0]),
        "first_downbeat": float(beat_times[pickup_beats]),
        "phrase_start": float(beat_times[pickup_beats]),
        "key_pc": key_pc,
        "mode": mode,
        "key_name": NOTE_NAMES[key_pc] + ("m" if mode == "minor" else ""),
        "n_beats": n_beats,
        "beat_times": beat_times,
    }
    return out, truth
