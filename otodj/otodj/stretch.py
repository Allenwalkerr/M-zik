"""Zamana bağlı esnetme: kaynak->çıkış zaman haritasına göre.

- rubberband: Rubber Band CLI (R3 motoru, --timemap). Perde korunur (key lock).
- wsola: yerleşik WSOLA (dalga biçimi benzerliğiyle üst üste ekle). Perde korunur.
- resample: değişken hızlı yeniden örnekleme ('plak' kipi). Perde tempoyla birlikte değişir.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import correlate, resample_poly


def available_methods():
    m = ["wsola", "resample"]
    if shutil.which("rubberband"):
        m.insert(0, "rubberband")
    return m


def pick_method(name: str) -> str:
    if name == "otomatik":
        return "rubberband" if shutil.which("rubberband") else "wsola"
    if name == "rubberband" and not shutil.which("rubberband"):
        raise RuntimeError("rubberband bulunamadı; 'wsola' ya da 'resample' seçin veya Rubber Band kurun")
    return name


def _fix_len(y: np.ndarray, n: int) -> np.ndarray:
    if y.shape[1] >= n:
        return y[:, :n]
    return np.pad(y, ((0, 0), (0, n - y.shape[1])))


# Rubber Band komut satırı aracı çıktıda 1.0'ı aşan bir örnek görünce işi baştan başlatır ve her
# seferinde kazancı düşürür ('Clipping detected ... restarting with reduced gain'; -q bunu gizler).
# Sonuç: parçaya göre değişen 0.3-2.7 dB seviye kaybı ve boşa giden işlem. --ignore-clipping ise
# çıkışı 1.0'da sert kırpar. Bu yüzden girdinin tepesi esnetmeden önce bu seviyeye indirilir
# (R3, faz değişimiyle tepeleri ~2 dB artırabiliyor) ve çıktıya aynı oranda geri verilir.
RB_HEADROOM_DB = -6.0


def stretch_rubberband(y: np.ndarray, sr: int, src: np.ndarray, dst: np.ndarray, out_len: int) -> np.ndarray:
    peak = float(np.abs(y).max()) if y.size else 0.0
    lim = 10 ** (RB_HEADROOM_DB / 20)
    scale = lim / peak if peak > lim else 1.0
    with tempfile.TemporaryDirectory(prefix="otodj_rb_") as td:
        td = Path(td)
        fin, fout, fmap = td / "in.wav", td / "out.wav", td / "map.txt"
        sf.write(fin, np.ascontiguousarray((y * np.float32(scale)).T), sr, subtype="FLOAT")
        # uçlar hariç (Rubber Band ilk/son noktayı kendisi sabitler)
        lines = [f"{int(s)} {int(d)}" for s, d in zip(src[1:-1], dst[1:-1])]
        fmap.write_text("\n".join(lines) + "\n")
        dur = out_len / sr
        cmd = ["rubberband", "-3", "-q"]
        if y.shape[0] == 2:
            # stereo ortasını birlikte işler: R3 varsayılanı kanalları ayrı işleyip L/R ilintisini
            # düşürüyordu (gerçek parçalarda 0.98 -> 0.92, 0.84 -> 0.75; mono uyumu bozulur)
            cmd.append("--centre-focus")
        cmd += ["-M", str(fmap), "-D", f"{dur:.6f}", str(fin), str(fout)]
        res = subprocess.run(cmd, capture_output=True, check=False)
        if res.returncode != 0:
            raise RuntimeError("rubberband hata verdi: " + res.stderr.decode(errors="replace")[:400])
        out, _ = sf.read(fout, dtype="float32", always_2d=True)
    out = out.T
    if scale != 1.0:
        out = out / np.float32(scale)
    return _fix_len(out, out_len)


def _src_positions(src: np.ndarray, dst: np.ndarray, out_idx: np.ndarray) -> np.ndarray:
    """Çıkış örnek dizinleri için kaynak konumları (parçalı doğrusal harita)."""
    return np.interp(out_idx, dst.astype(float), src.astype(float))


def stretch_resample(y: np.ndarray, sr: int, src: np.ndarray, dst: np.ndarray, out_len: int) -> np.ndarray:
    up = 2
    yu = resample_poly(y, up, 1, axis=1).astype(np.float32)
    out = np.empty((y.shape[0], out_len), dtype=np.float32)
    block = 1 << 20
    for a in range(0, out_len, block):
        idx = np.arange(a, min(out_len, a + block))
        pos = _src_positions(src, dst, idx) * up
        i = np.clip(np.floor(pos).astype(np.int64), 0, yu.shape[1] - 2)
        f = (pos - i).astype(np.float32)
        out[:, idx] = yu[:, i] * (1 - f) + yu[:, i + 1] * f
    # 2x seviyesinde doğrusal ara değer, ardından tekrar 1x'e: yukarıdaki doğrudan
    # 1x örneklere düştüğü için ek süzgece gerek yok.
    return out


def stretch_wsola(y: np.ndarray, sr: int, src: np.ndarray, dst: np.ndarray, out_len: int,
                  frame: int = 2048, tol: int = 220) -> np.ndarray:
    hop = frame // 2
    win = np.hanning(frame + 1)[:-1].astype(np.float32)   # periyodik Hann: %50 örtüşmede toplam 1
    mono = y.mean(axis=0)
    pad = frame + 2 * tol
    yp = np.pad(y, ((0, 0), (pad, pad)))
    mp = np.pad(mono, (pad, pad))
    # çerçeveler -hop'tan başlar ki ilk örnekler de iki pencereyle örtülsün
    out = np.zeros((y.shape[0], out_len + 3 * frame), dtype=np.float32)
    n_frames = int(np.ceil(out_len / hop)) + 2
    centers = np.arange(n_frames) * hop - hop
    pos = np.round(_src_positions(src, dst, np.maximum(centers, 0)) + np.minimum(centers, 0)).astype(np.int64)
    prev = None
    for m in range(n_frames):
        p = pos[m] + pad
        if prev is None:
            delta = 0
        else:
            # önceki çerçevenin doğal devamı ile en benzer adayı ara
            nat = mp[prev + hop: prev + hop + hop]
            region = mp[p - tol: p + tol + hop]
            if len(nat) == hop and len(region) == 2 * tol + hop and np.any(nat):
                c = correlate(region, nat, mode="valid", method="fft")
                delta = int(np.argmax(c)) - tol
            else:
                delta = 0
        s = p + delta
        o = centers[m] + frame
        seg = yp[:, s: s + frame]
        if seg.shape[1] < frame:
            seg = np.pad(seg, ((0, 0), (0, frame - seg.shape[1])))
        out[:, o:o + frame] += seg * win
        prev = s
    return out[:, frame:frame + out_len]


def stretch(y: np.ndarray, sr: int, src: np.ndarray, dst: np.ndarray, out_len: int, method: str) -> np.ndarray:
    if method == "rubberband":
        return stretch_rubberband(y, sr, src, dst, out_len)
    if method == "resample":
        return stretch_resample(y, sr, src, dst, out_len)
    if method == "wsola":
        return stretch_wsola(y, sr, src, dst, out_len)
    raise ValueError(method)
