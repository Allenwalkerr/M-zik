"""Gerçek tepe (true-peak) ölçümü: ITU-R BS.1770-4 Ek 2'deki gibi 4x aşırı örnekleme."""
from __future__ import annotations

import subprocess

import numpy as np
from scipy.signal import resample_poly

TP_OVERSAMPLE = 4   # ITU-R BS.1770-4 Ek 2: 4x aşırı örnekleme ile gerçek tepe (true-peak)
_TP_CHUNK = 1 << 21
_TP_PAD = 64


def true_peak_env(x: np.ndarray) -> np.ndarray:
    """Örnek başına gerçek tepe zarfı: her örnek aralığındaki 4x aşırı örneklenmiş
    değerlerin (tüm kanallarda) mutlak en büyüğü. Parça parça hesaplanır."""
    n = x.shape[1]
    out = np.empty(n, dtype=np.float32)
    for a in range(0, n, _TP_CHUNK):
        b = min(n, a + _TP_CHUNK)
        lo, hi = max(0, a - _TP_PAD), min(n, b + _TP_PAD)
        z = np.abs(resample_poly(x[:, lo:hi], TP_OVERSAMPLE, 1, axis=1)).max(axis=0)
        z = z[(a - lo) * TP_OVERSAMPLE:(b - lo) * TP_OVERSAMPLE].reshape(-1, TP_OVERSAMPLE).max(axis=1)
        out[a:b] = np.maximum(z, np.abs(x[:, a:b]).max(axis=0))
    return out


def true_peak_db(x: np.ndarray, sr: int | None = None) -> float:
    m = 0.0
    for a in range(0, x.shape[1], _TP_CHUNK):
        m = max(m, float(true_peak_env(x[:, max(0, a - _TP_PAD):a + _TP_CHUNK + _TP_PAD]).max()))
    return 20 * np.log10(max(m, 1e-12))


def file_true_peak_db(path, channels: int = 2) -> float:
    """Dosyayı ffmpeg ile akış hâlinde çözerek gerçek tepesini ölçer (bellekte tümü tutulmaz)."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", str(channels), "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    frame = 4 * channels
    step = _TP_CHUNK * frame
    tail = np.zeros((channels, 0), dtype=np.float32)
    m = 0.0
    try:
        while True:
            buf = proc.stdout.read(step)
            if not buf:
                break
            buf = buf[:len(buf) - len(buf) % frame]
            y = np.frombuffer(buf, dtype=np.float32).reshape(-1, channels).T
            seg = np.concatenate([tail, y], axis=1)
            env = true_peak_env(seg)
            m = max(m, float(env.max()) if env.size else 0.0)
            tail = seg[:, -2 * _TP_PAD:]
    finally:
        proc.stdout.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg çözemedi: {path}")
    return 20 * np.log10(max(m, 1e-12))
