"""Gerçek tepe (true-peak) ölçümü: ITU-R BS.1770-4 Ek 2'deki aşırı örnekleme yöntemi, iki aşamalı.

Okunan değer aradeğer süzgecine bağlıdır ve sınırlayıcı kendi ölçerinin kör noktasına kadar iter.
Kalite denetiminde 61 dakikalık gerçek miks, scipy'nin varsayılan süzgeciyle (4x ve 8x) sınırlanınca
-1.00 dBTP okunuyordu; ffmpeg'in ölçeri (ebur128/loudnorm) aynı dosyayı -0.90, ideal bant sınırlı
(FFT) aradeğer -0.81 okudu. Kaiser beta=10'a geçmek yalnız kör noktayı kaydırdı (ffmpeg -0.79).
Çözüm: her yer hızlı bir 4x taramayla ölçülür; tavana HASSAS_PAY_DB kadar yaklaşan bloklar uzun,
Nyquist'e kadar düz bir süzgeçle 16x yeniden ölçülür. Hassas ölçer, yeni miksin en sıcak 10
bölgesinde ideal FFT aradeğerden en çok 0.005 dB düşük okudu (çoğunda yüksek). ffmpeg'in ölçeri
(swr ile 192 kHz'e yükseltme) aynı bölgelerde idealden 0.03-0.12 dB, bu ölçerden 0.025-0.046 dB
yüksek okudu. Bu yüzden sınırlayıcı tavanın OLCER_PAYI_DB altını hedefler; başka ölçerler de
tavanın altını görür.
"""
from __future__ import annotations

import subprocess

import numpy as np
from scipy.signal import resample_poly

TP_OVERSAMPLE = 4        # hızlı tarama (scipy varsayılan süzgeci)
_TP_CHUNK = 1 << 21
_TP_PAD = 64
PREC_UP = 16             # hassas ölçüm: 16x, ±32 girdi örneği uzunluklu Kaiser(8) süzgeç (~20 kHz'e kadar düz)
_PREC_HALF = 32
_PREC_BLOCK = 256
HASSAS_PAY_DB = 1.0      # hızlı tarama gerçek tepeyi bundan fazla eksik okumaz (gerçek miksin
                         # sıcak bölgelerinde ölçülen eksik okuma 0.07-0.2 dB)
OLCER_PAYI_DB = 0.1      # sınırlayıcı ve kayıplı çıktı denetimi tavanın bu kadar altını hedefler:
                         # ölçerler arası fark için pay (ffmpeg bu ölçerden 0.046 dB'ye kadar yüksek okudu)
_prec_h = None


def _prec_filter() -> np.ndarray:
    global _prec_h
    if _prec_h is None:
        from scipy.signal import firwin
        _prec_h = firwin(2 * _PREC_HALF * PREC_UP + 1, 1.0 / PREC_UP, window=("kaiser", 8.0))
    return _prec_h


def _refine(x: np.ndarray, env: np.ndarray, thr: float, valid: tuple[int, int] | None = None) -> None:
    """env'de thr'yi aşan örneklerin bloklarını hassas süzgeçle yeniden ölçer (yerinde, yalnız
    yükseltir). valid: yalnız bu aralıktaki örnekler (varsayılan: hepsi). Bağlam x'ten alınır;
    x'in dışı sıfır sayılır."""
    a0, a1 = valid if valid is not None else (0, x.shape[1])
    hot = np.flatnonzero(env[a0:a1] > thr) + a0
    if not len(hot):
        return
    n, B, P, U = x.shape[1], _PREC_BLOCK, _PREC_HALF, PREC_UP
    h = _prec_filter()
    blocks = np.unique(hot // B)
    runs = np.split(blocks, np.flatnonzero(np.diff(blocks) > 1) + 1)
    for r in runs:
        for k in range(0, len(r), 64):
            b0 = max(a0, int(r[k]) * B)
            b1 = min(a1, (int(r[min(k + 63, len(r) - 1)]) + 1) * B)
            lo, hi = b0 - P, b1 + P
            seg = np.zeros((x.shape[0], hi - lo), dtype=np.float64)
            s0, s1 = max(0, lo), min(n, hi)
            seg[:, s0 - lo:s1 - lo] = x[:, s0:s1]
            z = np.abs(resample_poly(seg, U, 1, axis=1, window=h)).max(axis=0)
            z = z[P * U:(P + b1 - b0) * U].reshape(-1, U).max(axis=1)
            env[b0:b1] = np.maximum(env[b0:b1], z)


def true_peak_env(x: np.ndarray, precise_above: float | None = None) -> np.ndarray:
    """Örnek başına gerçek tepe zarfı: her örnek aralığındaki aşırı örneklenmiş değerlerin (tüm
    kanallarda) mutlak en büyüğü. Parça parça hesaplanır. precise_above verilirse, hızlı taramada bu
    değeri aşan bloklar hassas süzgeçle yeniden ölçülür."""
    n = x.shape[1]
    out = np.empty(n, dtype=np.float32)
    for a in range(0, n, _TP_CHUNK):
        b = min(n, a + _TP_CHUNK)
        lo, hi = max(0, a - _TP_PAD), min(n, b + _TP_PAD)
        z = np.abs(resample_poly(x[:, lo:hi], TP_OVERSAMPLE, 1, axis=1)).max(axis=0)
        z = z[(a - lo) * TP_OVERSAMPLE:(b - lo) * TP_OVERSAMPLE].reshape(-1, TP_OVERSAMPLE).max(axis=1)
        out[a:b] = np.maximum(z, np.abs(x[:, a:b]).max(axis=0))
    if precise_above is not None:
        _refine(x, out, precise_above)
    return out


def _pay(v: float) -> float:
    return v * 10 ** (-HASSAS_PAY_DB / 20)


def true_peak_db(x: np.ndarray, sr: int | None = None) -> float:
    """Sinyalin gerçek tepesi (dBTP). Tek geçiş: o ana kadarki hızlı tepenin HASSAS_PAY_DB altındaki
    bloklar hassas ölçülür (daha düşük bir blok, hızlı taramanın en çok eksik okumasıyla bile
    en büyük tepeyi geçemez)."""
    n = x.shape[1]
    m = fast = 0.0
    for a in range(0, n, _TP_CHUNK):
        b = min(n, a + _TP_CHUNK)
        lo, hi = max(0, a - _TP_PAD), min(n, b + _TP_PAD)
        seg = x[:, lo:hi]
        env = true_peak_env(seg)
        fast = max(fast, float(env[a - lo:b - lo].max()))
        _refine(seg, env, _pay(fast), valid=(a - lo, b - lo))
        m = max(m, float(env[a - lo:b - lo].max()))
    return 20 * np.log10(max(m, 1e-12))


def file_true_peak_db(path, channels: int = 2) -> float:
    """Dosyayı ffmpeg ile akış hâlinde çözerek gerçek tepesini ölçer (bellekte tümü tutulmaz)."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", str(channels), "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    frame = 4 * channels
    step = _TP_CHUNK * frame
    tail = np.zeros((channels, 0), dtype=np.float32)
    pending = 0     # tail'in sonunda henüz sayılmamış örnek sayısı
    m = fast = 0.0
    # Parça sınırında süzgeç sağda sıfır görür ve tepeyi yanlış (çoğunlukla fazla) okuyabilir: her
    # parçanın son _TP_PAD örneği bir sonraki parçada sol bağlamla birlikte ölçülür.
    try:
        while True:
            buf = proc.stdout.read(step)
            if not buf:
                break
            buf = buf[:len(buf) - len(buf) % frame]
            y = np.frombuffer(buf, dtype=np.float32).reshape(-1, channels).T
            seg = np.concatenate([tail, y], axis=1)
            env = true_peak_env(seg)
            lo = tail.shape[1] - pending
            hi = max(lo, seg.shape[1] - _TP_PAD)
            if hi > lo:
                fast = max(fast, float(env[lo:hi].max()))
                _refine(seg, env, _pay(fast), valid=(lo, hi))
                m = max(m, float(env[lo:hi].max()))
            pending = seg.shape[1] - hi
            tail = seg[:, -2 * _TP_PAD:]
        if pending:     # dosyanın sonu: ardından gerçekten sessizlik gelir, sıfır dolgu doğru
            env = true_peak_env(tail)
            k = tail.shape[1] - pending
            fast = max(fast, float(env[k:].max()))
            _refine(tail, env, _pay(fast), valid=(k, tail.shape[1]))
            m = max(m, float(env[k:].max()))
    finally:
        proc.stdout.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg çözemedi: {path}")
    return 20 * np.log10(max(m, 1e-12))
