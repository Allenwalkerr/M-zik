"""Parça analizi: vuruş ızgarası, BPM, ölçü/cümle başı, ton, enerji, ses yüksekliği."""
from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import audio_io, camelot

ANALYSIS_VERSION = 10
SR_A = 22050          # analiz örnekleme hızı
HOP = 256             # vuruş takibi için (11.6 ms)
HOP_FINE = 32         # faz inceltme için (1.45 ms)
HOP_FEAT = 512        # kroma/enerji için
HOP_KICK = 64         # bas davul zarfı için (2.9 ms)
# Başlangıç zarfı tepesi, gerçek vuruş anından sistematik olarak biraz önce
# çıkıyor (512 örneklik pencere yarısı kadar erken 'görüyor'). Sentetik
# davullarla ölçülen ortalama sapma; iki parça arasındaki göreli hizayı
# etkilemez, yalnızca mutlak zamanı düzeltir.
ONSET_BIAS = 0.0092


# --------------------------------------------------------------------------- ızgara

def _incremental_index(t: np.ndarray, period: float) -> np.ndarray:
    """Takip edilen vuruşlara tam sayı dizin ver; atlanan vuruşlar boşluk bırakır."""
    idx = np.zeros(len(t), dtype=int)
    for k in range(1, len(t)):
        idx[k] = idx[k - 1] + max(1, int(round((t[k] - t[k - 1]) / period)))
    return idx


def fit_grid(beat_times: np.ndarray, dur: float):
    """Sabit tempolu ızgara uydurmayı dener.

    Dönüş: (beats, kind, rms_residual_s). kind = 'sabit' ya da 'degisken'.
    """
    t = np.asarray(beat_times, dtype=float)
    if len(t) < 16:
        return t, "degisken", float("nan")
    period = float(np.median(np.diff(t)))
    idx = _incremental_index(t, period)
    keep = np.ones(len(t), dtype=bool)
    for _ in range(4):
        b, a = np.polyfit(idx[keep], t[keep], 1)
        res = t - (a + b * idx)
        mad = np.median(np.abs(res[keep])) + 1e-4
        keep = np.abs(res) < max(0.025, 4 * mad)
    b, a = np.polyfit(idx[keep], t[keep], 1)
    res = t[keep] - (a + b * idx[keep])
    rms = float(np.sqrt(np.mean(res ** 2)))
    frac = keep.mean()
    if frac >= 0.85 and rms <= 0.015:
        k0 = int(np.ceil(-a / b))
        k1 = int(np.floor((dur - 1e-3 - a) / b))
        k = np.arange(k0, k1 + 1)
        return a + b * k, "sabit", rms
    # değişken: dizinlere göre ara değerle doldur, hafif yumuşat
    full_idx = np.arange(idx[keep][0], idx[keep][-1] + 1)
    tt = np.interp(full_idx, idx[keep], t[keep])
    if len(tt) >= 9:
        from scipy.signal import savgol_filter
        tt = savgol_filter(tt, 9, 1)
    return tt, "degisken", rms


def _env_at(env: np.ndarray, hop_s: float, times: np.ndarray) -> np.ndarray:
    pos = times / hop_s
    return np.interp(pos, np.arange(len(env)), env, left=0.0, right=0.0)


LF_HOP = 22                # bas bandı RMS zarfının adımı (SR_A'da ~1 ms)
_EVRE_N = 200              # katlanmış profilin evre çözünürlüğü


def _band_env(y: np.ndarray, lo: float, hi: float, win_s: float) -> np.ndarray:
    """Bant geçiren (Butterworth 4, sıfır evreli) sinyalin RMS zarfı, ~1 ms adımla."""
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfiltfilt
    sos = butter(4, [lo, hi], btype="band", fs=SR_A, output="sos")
    z = sosfiltfilt(sos, y.astype(np.float64))
    p = uniform_filter1d(z * z, size=int(win_s * SR_A))
    return np.sqrt(np.maximum(p[::LF_HOP], 0.0)).astype(np.float32)


def lf_env(y: np.ndarray) -> np.ndarray:
    """30-90 Hz bandının RMS zarfı (10 ms kayan ortalama, ~1 ms adım): bas davulunun gövdesi."""
    return _band_env(y, 30, 90, 0.010)


def hf_env(y: np.ndarray) -> np.ndarray:
    """2-8 kHz bandının RMS zarfı (5 ms kayan ortalama, ~1 ms adım): el çırpma / trampet gürültüsü.
    Vurmalı (HPSS) bileşene uygulanır; akor ve vokal başlangıçlarını büyük ölçüde dışarıda bırakır."""
    return _band_env(y, 2000, 8000, 0.005)


def backbeat(env: np.ndarray, beats: np.ndarray, active) -> tuple[float, float]:
    """Arka vuruş (2 ve 4'te çırpma/trampet) ölçütü.

    Her vuruşun ±0.12 vuruşluk çevresinde zarfın en dik yükselişi (±4 ms fark) alınır; ölçüdeki
    konuma (dizin mod 4) göre etkin vuruşlar üzerinden ortalanır: v[0..3].
    s = (v1 + v3 - v0 - v2) / Σv : > 0 ise çırpmalar tek dizinlerde, ölçü başı çift dizinlerdedir
    (0 ya da 2); < 0 ise tersi. oran = min(arka vuruşlar) / max(ölçü başı adayları): iki arka
    vuruşun ikisi de belirgin mi? Yarım tempo türlerinde (trampet yalnız 3'te) oran < 1 çıkar.
    On altılık ve sekizlik hi-hat'ler pencerenin (±0.12 vuruş) dışında kalır.
    Dönüş: (s, oran); hesaplanamazsa (nan, nan)."""
    if len(beats) < 16:
        return float("nan"), float("nan")
    hop_s = LF_HOP / SR_A
    P = float(np.median(np.diff(beats)))
    w = max(1, int(round(0.12 * P / hop_s)))
    k = max(1, int(round(0.004 / hop_s)))
    d = np.zeros(len(env))
    d[k:-k] = env[2 * k:] - env[:-2 * k]
    v = np.full(len(beats), np.nan)
    for i, b in enumerate(beats):
        c = int(round(b / hop_s))
        if active[i] and c - w >= 0 and c + w < len(env):
            v[i] = max(float(d[c - w:c + w].max()), 0.0)
    if np.sum(np.isfinite(v)) < 16:
        return float("nan"), float("nan")
    m = np.array([np.nanmean(v[p::4]) if np.isfinite(v[p::4]).any() else 0.0 for p in range(4)])
    tot = m.sum()
    if not np.isfinite(tot) or tot <= 0:
        return float("nan"), float("nan")
    s = float((m[1] + m[3] - m[0] - m[2]) / tot)
    par = 0 if s > 0 else 1
    arka = min(m[(par + 1) % 4], m[(par + 3) % 4])
    aday = max(m[par], m[par + 2])
    return s, float(arka / aday) if aday > 0 else float("inf")


def rise_phase(env: np.ndarray, beats: np.ndarray) -> float:
    """Zarf vuruşa göre katlanır (her vuruş aralığı 0-1 evresine eşlenip ortalanır); en dik
    yükselişin evresi döner. Dört-dörtlükte bas davulu her vuruştadır: doğru ızgarada ~0,
    yarım vuruş kaymış ızgarada ~0.5. Yüzlerce vuruşun ortalaması arka vuruştaki bas notalarını
    ve tek tek gürültüleri bastırır; davulun keskin atağı en dik yükseliş olarak kalır."""
    if len(beats) < 9:
        return float("nan")
    hop_s = LF_HOP / SR_A
    ph = np.arange(_EVRE_N) / _EVRE_N
    t = beats[:-1, None] + ph[None, :] * np.diff(beats)[:, None]
    ok = t[:, -1] < (len(env) - 1) * hop_s
    if ok.sum() < 8:
        return float("nan")
    prof = np.interp(t[ok] / hop_s, np.arange(len(env)), env).mean(axis=0)
    d = np.roll(prof, -2) - np.roll(prof, 2)
    return float(np.argmax(d)) / _EVRE_N


def _belirsiz(phi: float, pay: float = 0.1) -> bool:
    """Evre, 'vuruşta' (0) ile 'arka vuruşta' (0.5) arasındaki sınırlara (0.25, 0.75) yakın mı?"""
    return not np.isfinite(phi) or min(abs(phi - 0.25), abs(phi - 0.75)) < pay


def offbeat_fix(beats: np.ndarray, env_kick: np.ndarray, hop_s: float,
                lf_raw: np.ndarray | None = None, lf_perc: np.ndarray | None = None):
    """Arka vuruşa (offbeat) kilitlenmeyi düzeltir.

    Birincil ölçüt: ham sinyalin 30-90 Hz zarfı vuruşa göre katlandığında en dik yükselişin
    evresi (rise_phase); 0.25-0.75 arasındaysa ızgara yarım vuruş kaydırılır. Evre sınıra yakınsa
    (±0.1) HPSS vurmalı bileşenin aynı ölçütüne, o da belirsizse eski orana bakılır.
    Eski oran: env_kick (vurmalı bileşenin 120 Hz altı başlangıç zarfı) vuruşta / arka vuruşta,
    < 0.8 ise kaydır. Gerçek müzik denemesinde bu oran 12 parçanın 3'ünde arka vuruştaki bas
    notaları yüzünden 0.89-1.35 arasında kalıp yanılmıştı; katlanmış evre bağımsız bir izleyiciyle
    (beat_this) 21 parçanın 21'inde uyuştu (bkz. arastirma/bagimsiz-vurus-karsilastirmasi.md).
    Dönüş: (beats, kaydırıldı_mı, oran, bilgi)  bilgi: {'phi', 'phi_vurmali', 'kural'}
    """
    info = {"phi": float("nan"), "phi_vurmali": float("nan"), "kural": "oran"}
    if len(beats) < 4:
        return beats, False, float("nan"), info
    from scipy.ndimage import maximum_filter1d
    period = float(np.median(np.diff(beats)))
    # ızgara faz inceltmesinden sonra çağrılır; küçük kalan kaymalar için ±8 ms içindeki tepe
    env_m = maximum_filter1d(env_kick, size=2 * int(round(0.008 / hop_s)) + 1)
    s0 = _env_at(env_m, hop_s, beats).sum()
    s_half = _env_at(env_m, hop_s, beats + period / 2).sum()
    ratio = float(s0 / (s_half + 1e-12))
    shift = ratio < 0.8
    if lf_raw is not None:
        info["phi"] = rise_phase(lf_raw, beats)
        if not _belirsiz(info["phi"]):
            shift, info["kural"] = 0.25 <= info["phi"] < 0.75, "evre"
        elif lf_perc is not None:
            info["phi_vurmali"] = rise_phase(lf_perc, beats)
            if not _belirsiz(info["phi_vurmali"]):
                shift, info["kural"] = 0.25 <= info["phi_vurmali"] < 0.75, "evre_vurmali"
    if shift:
        b = beats + period / 2
        if beats[0] - period / 2 >= 0:
            b = np.concatenate([[beats[0] - period / 2], b])
        return b, True, ratio, info
    return beats, False, ratio, info


def refine_phase(beats: np.ndarray, env_full: np.ndarray, env_low: np.ndarray, hop_s: float):
    """Izgarayı ince başlangıç zarfının tepelerine kaydırır (±30 ms)."""
    if len(beats) < 4:
        return beats
    env = env_full / (env_full.max() + 1e-9) + env_low / (env_low.max() + 1e-9)
    deltas = np.arange(-0.030, 0.0305, 0.0005)
    scores = np.array([_env_at(env, hop_s, beats + d).sum() for d in deltas])
    # yumuşatılmış tepe (gürültüye karşı 3 noktalı ortalama)
    sm = np.convolve(scores, np.ones(5) / 5, mode="same")
    d = float(deltas[int(np.argmax(sm))])
    out = beats + d
    return out[out >= 0]


def local_peaks(beats: np.ndarray, env: np.ndarray, hop_s: float, win_s: float = 0.012):
    """Her vuruşun ±win_s çevresindeki zarf tepesi (parabolik ara değerli) ve tepe yüksekliği."""
    w = max(2, int(round(win_s / hop_s)))
    c = np.round(beats / hop_s).astype(int)
    idx = c[:, None] + np.arange(-w, w + 1)[None, :]
    valid = (idx >= 1) & (idx < len(env) - 1)
    idx = np.clip(idx, 1, len(env) - 2)
    vals = np.where(valid, env[idx], -np.inf)
    k = np.argmax(vals, axis=1)
    rows = np.arange(len(beats))
    i = idx[rows, k]
    y0, y1, y2 = env[i - 1], env[i], env[i + 1]
    den = y0 - 2 * y1 + y2
    off = np.where(np.abs(den) > 1e-12, 0.5 * (y0 - y2) / np.where(den == 0, 1, den), 0.0)
    off = np.clip(off, -0.5, 0.5)
    t = (i + off) * hop_s
    h = np.where(np.isfinite(vals[rows, k]), y1, 0.0)
    return t, h


def refine_grid(beats: np.ndarray, env: np.ndarray, hop_s: float, kind: str) -> np.ndarray:
    """Vuruş başına tepe bulup ızgarayı yeniden uydurur (eğim + kayma, ms altı)."""
    if len(beats) < 8:
        return beats
    t, h = local_peaks(beats, env, hop_s)
    good = h > 0.3 * np.median(h[h > 0]) if np.any(h > 0) else np.zeros(len(h), bool)
    if kind == "sabit" and good.sum() >= 8:
        k = np.arange(len(beats))
        keep = good.copy()
        for _ in range(3):
            b, a = np.polyfit(k[keep], t[keep], 1, w=np.sqrt(h[keep]))
            res = t - (a + b * k)
            keep = good & (np.abs(res) < 0.006)
            if keep.sum() < 8:
                return beats
        return a + b * k
    out = beats.copy()
    out[good] = t[good]
    return out


def fold_bpm(beats: np.ndarray, lo: float, hi: float, env: np.ndarray, hop_s: float):
    """BPM'i [lo, hi) aralığına katla (yarım/çift tempo)."""
    for _ in range(4):
        if len(beats) < 4:
            break
        bpm = 60.0 / float(np.median(np.diff(beats)))
        if bpm < lo:
            mids = (beats[:-1] + beats[1:]) / 2
            beats = np.sort(np.concatenate([beats, mids]))
        elif bpm >= hi:
            a, b = beats[0::2], beats[1::2]
            sa, sb = _env_at(env, hop_s, a).mean(), _env_at(env, hop_s, b).mean()
            beats = a if sa >= sb else b
        else:
            break
    return beats


# --------------------------------------------------------------------------- vuruşa eşzamanlı öznitelikler

def beat_sync(F: np.ndarray, frame_times: np.ndarray, beats: np.ndarray) -> np.ndarray:
    """F: (d, n_frames). Her vuruş aralığının ortalaması: (n_beats, d)."""
    if len(beats) == 0:
        return np.zeros((0, F.shape[0]))
    period = float(np.median(np.diff(beats))) if len(beats) > 1 else 0.5
    edges = np.append(beats, beats[-1] + period)
    fi = np.searchsorted(frame_times, edges)
    fi = np.clip(fi, 0, F.shape[1])
    cs = np.concatenate([np.zeros((F.shape[0], 1)), np.cumsum(F, axis=1)], axis=1)
    out = np.zeros((len(beats), F.shape[0]))
    for i in range(len(beats)):
        a, b = fi[i], max(fi[i + 1], fi[i] + 1)
        b = min(b, F.shape[1])
        if b > a:
            out[i] = (cs[:, b] - cs[:, a]) / (b - a)
    return out


def _z(x):
    x = np.asarray(x, dtype=float)
    s = x.std()
    return (x - x.mean()) / s if s > 1e-12 else np.zeros_like(x)


BACKBEAT_ORAN = 1.25   # iki arka vuruş da ölçü başı adaylarından en az bu kadar güçlü olmalı


YARIM_ORAN = 1.1      # yarım vuruş kaydırılmış ızgarada iki arka vuruş da adaylardan bu kadar güçlü
YARIM_S = 0.1         # ve arka vuruş karşıtlığı |s| en az bu kadar
YARIM_KAT = 3.0       # ve mevcut ızgaradaki |s|'nin en az bu katı


def backbeat_shift(bb: tuple[float, float], bbh: tuple[float, float]) -> bool:
    """Arka vuruş ipucuyla yarım vuruş düzeltmesi.

    bb: mevcut ızgarada backbeat(), bbh: yarım vuruş kaydırılmış ızgarada. Trampet/çırpma 2 ve 4'te
    çalar. Kaydırılmış ızgarada iki arka vuruş da belirgin (oran >= YARIM_ORAN ve mevcut orandan
    büyük) ve karşıtlık mevcut ızgaradakinin en az YARIM_KAT katıysa ızgara yarım vuruş kaymıştır.
    Bas davulu kuralı (offbeat_fix) dört-dörtlük varsayar; davulu senkoplu rock'ta ya da arka vuruşta
    güçlü bas çalan eurodance'te yanılabiliyor. 36 gerçek parçada bu ölçüt yalnız beat_this'in yarım
    vuruş kaymış bulduğu 2 parçada devreye girdi (karşıtlık oranı 5,8 ve 10,6; oran 1,27 ve 1,20).
    Öteki 34 parçanın hiçbiri koşulların hepsini sağlamadı: karşıtlık oranı 3'ü geçen 4 parçada
    kaydırılmış ızgaranın oranı < 1,1 ya da |s| < 0,1 idi (bkz. arastirma/bagimsiz-vurus-karsilastirmasi.md)."""
    s0, r0 = bb
    sh, rh = bbh
    if not (np.isfinite(sh) and np.isfinite(rh)):
        return False
    s0 = abs(s0) if np.isfinite(s0) else 0.0
    r0 = r0 if np.isfinite(r0) else 0.0
    return bool(rh >= YARIM_ORAN and rh > r0 and abs(sh) >= YARIM_S and abs(sh) >= YARIM_KAT * s0)


def downbeat_phase(chroma_b: np.ndarray, low_db: np.ndarray, rms_db: np.ndarray, active,
                   bb: tuple[float, float] | None = None) -> int:
    """Ölçü başı fazı (0..3): armoni değişimi + bas/enerji girişi en güçlü olan faz.

    bb = backbeat() sonucu. Arka vuruş belirginse (oran >= BACKBEAT_ORAN) adaylar ölçü başının
    tek/çift sınıfıyla sınırlanır; öznitelik yalnızca kalan iki aday (p, p+2) arasında seçer.
    26 gerçek parçada eski öznitelik tek başına ölçü başını çoğunlukla bir vuruş kaydırıyordu:
    enerji/armoni girişleri çoğu zaman çırpmanın düştüğü 2. ve 4. vuruşta en güçlü çıkıyor
    (bkz. arastirma/bagimsiz-vurus-karsilastirmasi.md)."""
    n = len(chroma_b)
    if n < 8:
        return 0
    adaylar = range(4)
    if bb is not None and np.isfinite(bb[0]) and np.isfinite(bb[1]) and bb[1] >= BACKBEAT_ORAN:
        par = 0 if bb[0] > 0 else 1
        adaylar = (par, par + 2)
    c = chroma_b / (np.linalg.norm(chroma_b, axis=1, keepdims=True) + 1e-9)
    chg = np.zeros(n)
    chg[1:] = 1 - np.sum(c[1:] * c[:-1], axis=1)
    low_on = np.zeros(n)
    low_on[1:] = np.maximum(0, np.diff(low_db))
    rms_on = np.zeros(n)
    rms_on[1:] = np.maximum(0, np.diff(rms_db))
    feat = _z(chg) + 0.5 * _z(low_on) + 0.5 * _z(rms_on)
    feat = np.where(active, feat, 0.0)
    return int(max(adaylar, key=lambda p: feat[p::4].mean()))


def novelty_curve(F: np.ndarray, w: int = 16) -> np.ndarray:
    """Vuruş öznitelik matrisinde (n, d) önceki/sonraki w vuruşun ortalama farkı."""
    n = len(F)
    Z = (F - F.mean(0)) / (F.std(0) + 1e-9)
    cs = np.vstack([np.zeros((1, Z.shape[1])), np.cumsum(Z, axis=0)])
    nov = np.zeros(n)
    # yalnızca iki pencere de dolu iken (parça kenarlarındaki sessizlik sahte tepe üretmesin)
    for i in range(w, n - w + 1):
        before = (cs[i] - cs[i - w]) / w
        after = (cs[i + w] - cs[i]) / w
        nov[i] = np.linalg.norm(after - before)
    return nov


def phrase_phase(nov: np.ndarray, hf_on: np.ndarray, db: int, phrase: int = 32) -> int:
    """Cümle başı fazı: db ile uyumlu (db + 4k) adaylar arasından yenilik toplamı en yüksek olan."""
    n = len(nov)
    feat = _z(nov) + 0.5 * _z(hf_on)
    edge = np.zeros(n, dtype=bool)
    edge[:4] = True
    edge[max(0, n - 4):] = True
    feat = np.where(edge, 0.0, feat)
    best, best_s = db, -np.inf
    for q in range(db % 4, phrase, 4):
        s = feat[q::phrase].mean() if len(feat[q::phrase]) else -np.inf
        if s > best_s:
            best, best_s = q, s
    return int(best)


# --------------------------------------------------------------------------- bellek dostu spektrum

def stft_power_chunks(y: np.ndarray, n_fft: int, hop: int, chunk: int = 2048):
    """librosa.stft(center=True, sıfır dolgulu) ile aynı karelerin güç spektrumunu
    parça parça üretir: (ilk_kare, |S|^2 [frekans x kare]). Tüm STFT'yi bellekte tutmaz."""
    from scipy.signal import get_window
    pad = n_fft // 2
    yp = np.pad(np.asarray(y, dtype=np.float32), (pad, pad))
    n_frames = 1 + len(y) // hop
    win = get_window("hann", n_fft, fftbins=True).astype(np.float32)
    off = np.arange(n_fft)
    for f0 in range(0, n_frames, chunk):
        f1 = min(n_frames, f0 + chunk)
        idx = (np.arange(f0, f1) * hop)[:, None] + off[None, :]
        F = np.fft.rfft(yp[idx] * win, axis=1)
        yield f0, (F.real ** 2 + F.imag ** 2).T.astype(np.float32)


def mel_chunked(y: np.ndarray, sr: int, n_fft: int, hop: int, n_mels: int, with_stats: bool = False):
    """Mel güç spektrogramı (n_mels x kare); istenirse kare başı toplam güç ve spektral merkez."""
    import librosa
    mb = librosa.filters.mel(sr=sr, n_fft=n_fft, n_mels=n_mels).astype(np.float32)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr).astype(np.float32)
    n_frames = 1 + len(y) // hop
    M = np.zeros((n_mels, n_frames), dtype=np.float32)
    power = np.zeros(n_frames, dtype=np.float32) if with_stats else None
    cent = np.zeros(n_frames, dtype=np.float32) if with_stats else None
    for f0, S in stft_power_chunks(y, n_fft, hop):
        f1 = f0 + S.shape[1]
        M[:, f0:f1] = mb @ S
        if with_stats:
            power[f0:f1] = S.sum(axis=0)
            mag = np.sqrt(S)
            cent[f0:f1] = (freqs @ mag) / (mag.sum(axis=0) + 1e-9)
    return M, power, cent


def hpss_chunked(y: np.ndarray, chunk_s: float = 30.0, margin_s: float = 2.0):
    """Parçalı HPSS (ortanca süzgeç ~0.7 s olduğundan 2 s kenar payı yeterli)."""
    import librosa
    n = len(y)
    L, m = int(chunk_s * SR_A), int(margin_s * SR_A)
    yh = np.zeros(n, dtype=np.float32)
    yp = np.zeros(n, dtype=np.float32)
    eH = eP = 0.0
    for a in range(0, n, L):
        b = min(n, a + L)
        wa, wb = max(0, a - m), min(n, b + m)
        # hop 1024 ve 17 karelik zaman çekirdeği (~0.8 s): varsayılan (512, 31) ile aynı
        # zaman ölçeği, ortanca süzgeç maliyetinin ~1/3'ü
        D = librosa.stft(y[wa:wb], n_fft=2048, hop_length=1024)
        H, P = librosa.decompose.hpss(D, kernel_size=(17, 31), margin=2.0)
        h = librosa.istft(H, hop_length=1024, length=wb - wa)
        pp = librosa.istft(P, hop_length=1024, length=wb - wa)
        yh[a:b] = h[a - wa:b - wa]
        yp[a:b] = pp[a - wa:b - wa]
        eH += float(np.sum(yh[a:b] ** 2))
        eP += float(np.sum(yp[a:b] ** 2))
    return yh, yp, eH, eP


def integrated_loudness(y: np.ndarray, sr: int) -> float:
    """ITU-R BS.1770 tümleşik ses yüksekliği (LUFS), parça parça.

    K-ağırlıklı süzgeç katsayıları pyloudnorm'dan; 400 ms bloklar, %75 örtüşme,
    -70 LUFS mutlak ve -10 LU göreli kapı.
    """
    import pyloudnorm
    from scipy.signal import lfilter, lfilter_zi
    meter = pyloudnorm.Meter(sr)
    filters = list(getattr(meter, "_filters", {}).values())
    if not filters or not all(hasattr(f, "b") and hasattr(f, "a") for f in filters):
        # pyloudnorm'un iç yapısı değişmişse doğrudan (daha çok bellek kullanan) yola dön
        try:
            v = float(meter.integrated_loudness(y.T.astype(np.float64)))
        except ValueError:
            return -70.0
        return v if np.isfinite(v) else -70.0
    step = int(0.1 * sr)                       # 100 ms adım; 4 adım = 400 ms blok
    n_steps = y.shape[1] // step
    if n_steps < 4:
        return -70.0
    ms = np.zeros((y.shape[0], n_steps))
    for ch in range(y.shape[0]):
        zis = [lfilter_zi(f.b, f.a) * 0.0 for f in filters]
        CH = 1 << 21
        acc = np.zeros(0)
        idx = 0
        for a in range(0, n_steps * step, CH):
            x = y[ch, a:min(n_steps * step, a + CH)].astype(np.float64)
            for i, f in enumerate(filters):
                x, zis[i] = lfilter(f.b, f.a, x, zi=zis[i])
            x = np.concatenate([acc, x])
            k = len(x) // step
            ms[ch, idx:idx + k] = (x[:k * step] ** 2).reshape(k, step).mean(axis=1)
            idx += k
            acc = x[k * step:]
    blocks = np.stack([ms[:, i:n_steps - 3 + i] for i in range(4)]).mean(axis=0)   # (ch, nb)
    z = blocks.sum(axis=0)                   # stereo: G=1 her kanal için
    lk = -0.691 + 10 * np.log10(z + 1e-12)
    g1 = lk > -70.0
    if not g1.any():
        return -70.0
    rel = -0.691 + 10 * np.log10(z[g1].mean()) - 10.0
    g2 = g1 & (lk > rel)
    return float(-0.691 + 10 * np.log10(z[g2].mean()))


# --------------------------------------------------------------------------- ana analiz

def _fold(env: np.ndarray, hop_s: float, period: float, nb: int, t0: float = 0.0):
    """Zarfı `period` ile katla: faz kutusu başına ortalama (nb kutu)."""
    ph = ((np.arange(len(env)) * hop_s + t0) % period) * (nb / period)
    k = np.minimum(ph.astype(np.int64), nb - 1)
    s = np.bincount(k, weights=env, minlength=nb)
    c = np.bincount(k, minlength=nb)
    prof = s / np.maximum(c, 1)
    # dairesel 3 kutuluk yumuşatma
    return (np.roll(prof, 1) + prof + np.roll(prof, -1)) / 3


def comb_grid(env: np.ndarray, hop_s: float, beats_hint: np.ndarray, dur: float, span: float = 0.02):
    """Sabit tempo varsayımıyla periyot ve fazı, başlangıç zarfını katlayarak bulur.

    Vuruş izleyicinin (librosa DP) tempo önceliği kaba bir ızgaraya kilitlenip parça boyunca
    kayabildiği için doğrusal uydurma bazen yanlış dizinlenir; katlama ise tüm parçadaki
    darbelerin aynı fazda toplanmasını ölçer. Dönüş: (beats, rms_s) ya da sabit değilse None.
    """
    if len(beats_hint) < 16 or len(env) < 100:
        return None
    p0 = float(np.median(np.diff(beats_hint)))
    e = np.maximum(env - np.median(env), 0)
    if e.sum() <= 0:
        return None

    def sharp(per):
        nb = max(16, int(round(per / hop_s)))
        prof = _fold(e, hop_s, per, nb)
        return prof.max() / (prof.mean() + 1e-12), prof, nb

    # kaba-ince arama: parça boyunca birikecek kaymayı ~3 ms'nin altında tutacak adım
    n_beats = dur / p0
    grid = np.linspace(p0 * (1 - span), p0 * (1 + span), 161)
    best = max(grid, key=lambda per: sharp(per)[0])
    step = grid[1] - grid[0]
    fine_step = max(1e-6, 0.003 / max(n_beats, 1))
    fine = np.arange(best - 2 * step, best + 2 * step + fine_step, fine_step)
    if len(fine) > 2000:
        fine = np.linspace(best - 2 * step, best + 2 * step, 2000)
    per = float(max(fine, key=lambda q: sharp(q)[0]))
    _, prof, nb = sharp(per)
    # faz: izleyicinin metrik fazına (dairesel ortalama) ±P/4 içinde katlanmış zarfın tepesi
    ang = np.angle(np.mean(np.exp(2j * np.pi * (beats_hint % per) / per)))
    hint_bin = int(round((ang % (2 * np.pi)) / (2 * np.pi) * nb)) % nb
    w = np.arange(-nb // 4, nb // 4 + 1)
    cand = (hint_bin + w) % nb
    b0 = int(cand[np.argmax(prof[cand])])
    # parabolik tepe inceltme
    y0, y1, y2 = prof[(b0 - 1) % nb], prof[b0], prof[(b0 + 1) % nb]
    den = y0 - 2 * y1 + y2
    frac = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
    phase = ((b0 + 0.5 + frac) / nb) * per

    def seg_devs(per, phase):
        """32 vuruşluk bölümlerin yerel fazının küresel fazdan sapması (s) ve bölüm ortası zamanı.
        Yalnız küresel fazın ±P/8 yakınına bakılır: ±P/4 penceresinde güçlü bir on altılık
        (ör. +P/4'teki perküsyon) vuruşun kendisinden baskın çıkıp sahte sapma üretebiliyordu.
        Vuruş konumunda belirgin darbe olmayan bölümler (davulsuz ara) atlanır ve sayılır."""
        nb = max(16, int(round(per / hop_s)))
        w = np.arange(-nb // 8, nb // 8 + 1)
        seg_len = 32 * per
        ts, devs = [], []
        weak = 0
        for i in range(int(dur // seg_len)):
            a = int(round(i * seg_len / hop_s))
            b = int(round((i + 1) * seg_len / hop_s))
            seg = e[a:b]
            if len(seg) < per / hop_s * 8 or seg.sum() <= 0:
                continue
            sp = _fold(seg, hop_s, per, nb, t0=a * hop_s)
            if sp.max() / (sp.mean() + 1e-12) < 1.5:   # bu bölümde belirgin vuruş yok (ara/ambiyans)
                continue
            cand = (int(round(phase / per * nb - 0.5)) + w) % nb
            bb = int(cand[np.argmax(sp[cand])])
            if sp[bb] < 0.5 * sp.max():
                weak += 1
                continue
            ts.append((i + 0.5) * seg_len)
            devs.append(((bb + 0.5) / nb * per - phase + per / 2) % per - per / 2)
        return np.asarray(ts), np.asarray(devs), weak

    # Periyot/faz düzeltmesi: katlamanın keskinliği güçlü bir girişte düz bir platoya dönüşebilir;
    # o zaman bölüm fazları zamanla doğrusal kayar. dev(t) = c + (P - per)/per * t olduğundan
    # doğruya oturtulan eğim periyodu, kesişim fazı düzeltir (aykırı bölümler dışarıda).
    for _ in range(2):
        ts, devs, _ = seg_devs(per, phase)
        if len(devs) < 4:
            break
        keep = np.ones(len(devs), dtype=bool)
        for _ in range(3):
            slope, icpt = np.polyfit(ts[keep], devs[keep], 1)
            res = devs - (icpt + slope * ts)
            keep = np.abs(res) < max(0.008, 3 * float(np.median(np.abs(res[keep]))))
            if keep.sum() < 4:
                break
        if keep.sum() < max(4, 0.6 * len(devs)):
            break
        per, phase = per * (1 + slope), (phase + icpt) % per

    # sabitlik denetimi: bölümlerin yerel fazı küresel fazdan ±15 ms içinde mi?
    _, devs, weak = seg_devs(per, phase)
    if len(devs) < 2 or weak > len(devs):
        return None
    ok = np.abs(devs) <= 0.015
    rms = float(np.sqrt(np.mean(devs[ok] ** 2))) if ok.any() else float("inf")
    if ok.mean() < 0.85:
        return None
    k0 = int(np.ceil((0 - phase) / per))
    k1 = int(np.floor((dur - 1e-3 - phase) / per))
    return phase + per * np.arange(k0, k1 + 1), rms


def analyze_signal(y: np.ndarray, sr: int, bpm_range=(80.0, 160.0)) -> dict:
    import librosa

    lufs = integrated_loudness(y, sr)

    mono = y.mean(axis=0)
    ya = librosa.resample(mono, orig_sr=sr, target_sr=SR_A, res_type="soxr_hq").astype(np.float32)
    del mono
    dur = len(ya) / SR_A

    # 1) vuruş takibi (librosa.onset.onset_strength ile aynı: 128 mel, log güç, 1 karelik fark)
    M, _, _ = mel_chunked(ya, SR_A, 2048, HOP, 128)
    oenv = librosa.onset.onset_strength(S=librosa.power_to_db(M), sr=SR_A, hop_length=HOP, n_fft=2048)
    del M
    _, bt = librosa.beat.beat_track(onset_envelope=oenv, sr=SR_A, hop_length=HOP,
                                    units="time", start_bpm=120.0)
    bt = np.asarray(bt, dtype=float)

    # 2) ince zarflar (tam bant ve bas bandı); STFT merkezli: kare k = k*hop anı
    M, _, _ = mel_chunked(ya, SR_A, 512, HOP_FINE, 48)
    lmel = librosa.power_to_db(M)
    del M
    flux = np.maximum(0, np.diff(lmel, axis=1, prepend=lmel[:, :1]))
    del lmel
    mel_f = librosa.mel_frequencies(n_mels=48, fmax=SR_A / 2)
    env_full = flux.mean(axis=0)
    env_low = flux[mel_f < 200].mean(axis=0)
    del flux
    hop_s = HOP_FINE / SR_A

    # HPSS: armonik (ton için) ve vurmalı (bas davul için) bileşenler
    yh, yp, eH, eP = hpss_chunked(ya)
    lf_raw, lf_perc = lf_env(ya), lf_env(yp)
    hf_perc = hf_env(yp)
    M, _, _ = mel_chunked(yp, SR_A, 1024, HOP_KICK, 64)
    lk = librosa.power_to_db(M)
    del M, yp
    mk = librosa.mel_frequencies(n_mels=64, fmax=SR_A / 2)
    env_kick = np.maximum(0, np.diff(lk, axis=1, prepend=lk[:, :1]))[mk < 120].mean(axis=0)
    del lk

    env_comb0 = env_full / (env_full.max() + 1e-9) + env_low / (env_low.max() + 1e-9)
    cg = comb_grid(env_comb0, hop_s, bt, dur)
    if cg is not None:
        beats, resid = cg
        kind = "sabit"
    else:
        beats, kind, resid = fit_grid(bt, dur)
    lo, hi = bpm_range
    beats = fold_bpm(beats, lo, hi, env_kick, HOP_KICK / SR_A)
    beats = refine_phase(beats, env_full, env_low, hop_s)
    beats, shifted, kick_ratio, evre = offbeat_fix(beats, env_kick, HOP_KICK / SR_A, lf_raw, lf_perc)
    del lf_raw, lf_perc
    if shifted:
        beats = refine_phase(beats, env_full, env_low, hop_s)
    env_comb = env_full / (env_full.max() + 1e-9) + env_low / (env_low.max() + 1e-9)

    def _bitir(b):
        b = refine_grid(b, env_comb, hop_s, kind)
        b = b + ONSET_BIAS
        if kind == "sabit" and len(b) > 2:
            # katlama sonrası yeniden doğrusal ızgara (sayısal düzgünlük)
            k = np.arange(len(b))
            e, a = np.polyfit(k, b, 1)
            b = a + e * k
        b = b[(b >= 0) & (b < dur)]
        if len(b) < 8:
            raise RuntimeError("yeterli vuruş bulunamadı (ritimsiz ya da çok kısa parça)")
        return b

    beats_ham = beats
    beats = _bitir(beats)

    # 3) öznitelikler
    chroma = librosa.feature.chroma_cqt(y=yh, sr=SR_A, hop_length=HOP_FEAT, norm=None)
    del yh
    Sm, pw, cent = mel_chunked(ya, SR_A, 2048, HOP_FEAT, 64, with_stats=True)
    n_fr = min(chroma.shape[1], Sm.shape[1])
    chroma, Sm, pw, cent = chroma[:, :n_fr], Sm[:, :n_fr], pw[:n_fr], cent[:n_fr]
    ft = librosa.frames_to_time(np.arange(n_fr), sr=SR_A, hop_length=HOP_FEAT)
    rms = np.sqrt(pw)[None, :]          # göreli ölçek yeterli (yalnız dB farkları kullanılıyor)
    cent = cent[None, :]
    mf = librosa.mel_frequencies(n_mels=64, fmax=SR_A / 2)
    low = Sm[mf < 150].sum(axis=0, keepdims=True)
    high = Sm[mf > 5000].sum(axis=0, keepdims=True)
    bands = np.log1p(np.vstack([Sm[(mf >= f0) & (mf < f1)].sum(axis=0)
                                for f0, f1 in ((0, 150), (150, 400), (400, 1000), (1000, 2500),
                                               (2500, 5000), (5000, 12000))]))

    def _vurus_oznitelikleri(beats):
        chroma_b = beat_sync(chroma, ft, beats)
        rms_db = 20 * np.log10(beat_sync(rms, ft, beats)[:, 0] + 1e-6)
        low_db = 10 * np.log10(beat_sync(low, ft, beats)[:, 0] + 1e-9)
        hf_db = 10 * np.log10(beat_sync(high, ft, beats)[:, 0] + 1e-9)
        bands_b = beat_sync(bands, ft, beats)
        hf_on = np.zeros(len(beats))
        hf_on[1:] = np.maximum(0, np.diff(hf_db))
        thr = np.percentile(rms_db, 95) - 24.0   # etkin (müzik çalan) vuruşlar
        active = rms_db > thr
        return chroma_b, rms_db, low_db, bands_b, hf_on, active

    chroma_b, rms_db, low_db, bands_b, hf_on, active = _vurus_oznitelikleri(beats)
    bb = backbeat(hf_perc, beats, active)
    # arka vuruş (2 ve 4) yarım vuruş kaydırılmış ızgaradaysa düzelt (bas davulu kuralının yanıldığı türler)
    bbh = backbeat(hf_perc, beats + float(np.median(np.diff(beats))) / 2, active)
    if backbeat_shift(bb, bbh):
        p_ham = float(np.median(np.diff(beats_ham)))
        b = beats_ham + p_ham / 2
        if beats_ham[0] - p_ham / 2 >= 0:
            b = np.concatenate([[beats_ham[0] - p_ham / 2], b])
        beats = _bitir(refine_phase(b, env_full, env_low, hop_s))
        shifted = not shifted
        evre["kural"] = "arka_vurus"
        chroma_b, rms_db, low_db, bands_b, hf_on, active = _vurus_oznitelikleri(beats)
        bb = backbeat(hf_perc, beats, active)
    del hf_perc
    period = float(np.median(np.diff(beats)))
    bpm = 60.0 / period
    act_idx = np.flatnonzero(active)
    start_beat = int(act_idx[0]) if len(act_idx) else 0
    end_beat = int(act_idx[-1]) if len(act_idx) else len(beats) - 1
    db = downbeat_phase(chroma_b, low_db, rms_db, active, bb)
    cn = chroma_b / (chroma_b.sum(axis=1, keepdims=True) + 1e-9)
    nov = novelty_curve(np.hstack([bands_b, cn * 3]))
    ph = phrase_phase(nov, hf_on, db)

    # ton: etkin bölgenin enerji ağırlıklı kroma ortalaması
    w = (ft >= beats[start_beat]) & (ft <= beats[end_beat] + period)
    cm = chroma[:, w].sum(axis=1) if w.any() else chroma.sum(axis=1)
    pc, mode, conf, _ = camelot.estimate_key(cm / (cm.sum() + 1e-9))

    # enerji öznitelikleri
    on = librosa.onset.onset_detect(onset_envelope=oenv, sr=SR_A, hop_length=HOP, units="time")
    t0, t1 = beats[start_beat], beats[end_beat] + period
    onset_rate = float(np.sum((on >= t0) & (on <= t1)) / max(1.0, t1 - t0))
    rr = rms[0]
    cw = (ft >= t0) & (ft <= t1)
    centroid = float(np.sum(cent[0][cw] * rr[cw]) / (np.sum(rr[cw]) + 1e-9)) if cw.any() else 0.0
    loud_frac = float(np.mean(rms_db[start_beat:end_beat + 1] > np.percentile(rms_db, 95) - 6))

    return {
        "duration": float(y.shape[1] / sr),
        "lufs": lufs,
        "bpm": float(bpm),
        "grid": kind,
        "grid_resid_ms": float(resid * 1000) if np.isfinite(resid) else None,
        "offbeat_fixed": bool(shifted),
        "kick_ratio": round(kick_ratio, 3) if np.isfinite(kick_ratio) else None,
        "kick_phase": round(evre["phi"], 3) if np.isfinite(evre["phi"]) else None,
        "offbeat_rule": evre["kural"],
        "beats": [round(float(x), 5) for x in beats],
        "downbeat": db,
        "backbeat": round(bb[0], 3) if np.isfinite(bb[0]) else None,
        "backbeat_ratio": round(bb[1], 2) if np.isfinite(bb[1]) else None,
        "downbeat_rule": "arka_vurus" if (np.isfinite(bb[1]) and bb[1] >= BACKBEAT_ORAN) else "oznitelik",
        "phrase": ph,
        "start_beat": start_beat,
        "end_beat": end_beat,
        "key_pc": int(pc),
        "key_mode": mode,
        "key": camelot.key_name(pc, mode),
        "camelot": camelot.camelot_code(pc, mode),
        "key_conf": round(float(conf), 3),
        "beat_rms_db": [round(float(x), 2) for x in rms_db],
        "beat_low_db": [round(float(x), 2) for x in low_db],
        "beat_chroma": [[round(float(v), 4) for v in row] for row in cn],
        "feat": {
            "onset_rate": onset_rate,
            "centroid": centroid,
            "perc_ratio": eP / (eH + eP + 1e-12),
            "loud_frac": loud_frac,
        },
    }


def file_id(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _analyze_job(args):
    path, sr, bpm_range = args
    try:
        y = audio_io.load(Path(path), sr)
        res = analyze_signal(y, sr, bpm_range)
        res.update(audio_io.tags(Path(path)))
        res["key_source"] = "analiz"
        parsed = camelot.parse_key_tag(res.get("key_tag", ""))
        if parsed:   # Mixed In Key / Rekordbox / Traktor vb. etiketi varsa onu kullan
            pc, mode = parsed
            res.update(key_pc=pc, key_mode=mode, key=camelot.key_name(pc, mode),
                       camelot=camelot.camelot_code(pc, mode), key_conf=1.0, key_source="etiket")
        res["path"] = str(path)
        return path, res, None
    except Exception as e:  # noqa: BLE001 - kullanıcıya dosya adıyla raporlanır
        return path, None, f"{type(e).__name__}: {e}"


def analyze_many(paths, cache_file: Path | None, sr: int = 44100, bpm_range=(80.0, 160.0),
                 workers: int | None = None, log=print):
    """Dosyaları (gerekirse paralel) analiz eder; sonuçları önbellekte tutar."""
    cache = {}
    if cache_file and Path(cache_file).exists():
        try:
            data = json.loads(Path(cache_file).read_text(encoding="utf-8"))
            if data.get("version") == ANALYSIS_VERSION:
                cache = data.get("tracks", {})
        except (json.JSONDecodeError, OSError):
            cache = {}
    tag = f"{sr}|{bpm_range[0]}|{bpm_range[1]}"
    ids = {}
    todo = []
    first = {}          # içerik kimliği -> ilk yol: aynı dosyanın kopyaları miksi iki kez çalmasın
    results, errors = {}, {}
    for p in paths:
        fid = file_id(p) + "|" + tag
        if fid in first:
            errors[str(p)] = f"aynı dosyanın kopyası ({Path(first[fid]).name}), atlandı"
            continue
        first[fid] = str(p)
        ids[str(p)] = fid
        if fid not in cache:
            todo.append(str(p))
    if todo:
        workers = workers or max(1, min(len(todo), (os.cpu_count() or 2)))
        log(f"Analiz: {len(todo)} dosya ({workers} işlemci)…")
        jobs = [(p, sr, tuple(bpm_range)) for p in todo]
        if workers == 1:
            it = map(_analyze_job, jobs)
        else:
            ex = ProcessPoolExecutor(max_workers=workers)
            it = ex.map(_analyze_job, jobs)
        for path, res, err in it:
            if err:
                errors[path] = err
                log(f"  ! {Path(path).name}: {err}")
            else:
                cache[ids[path]] = res
                log(f"  ✓ {Path(path).name}: {res['bpm']:.2f} BPM, {res['key']} ({res['camelot']}), "
                    f"{res['lufs']:.1f} LUFS, ızgara={res['grid']}")
        if workers != 1:
            ex.shutdown()
    for p in paths:
        fid = ids.get(str(p))
        if fid in cache:
            r = dict(cache[fid])
            r["path"] = str(p)
            results[str(p)] = r
    if cache_file:
        Path(cache_file).write_text(json.dumps({"version": ANALYSIS_VERSION, "tracks": cache},
                                               ensure_ascii=False), encoding="utf-8")
    return results, errors
