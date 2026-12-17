"""Ses dosyası okuma/yazma ve etiketler (ffmpeg varsa onunla)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aiff", ".aif", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".alac"}


def have(tool: str) -> bool:
    return shutil.which(tool) is not None


OUTPUT_MARKERS = ("plan.json", "tracklist.txt")   # otodj çıktı klasörünün imzası


def is_output_dir(folder: Path) -> bool:
    return all((Path(folder) / m).exists() for m in OUTPUT_MARKERS)


def list_audio(folder: Path, exclude: tuple = ()):
    """Klasördeki ses dosyaları (alt klasörler dahil). Önceki otodj çıktı klasörleri
    (plan.json + tracklist.txt içerenler) ve `exclude` altındakiler atlanır; yoksa eski
    mix.wav yeni miksin bir parçası olarak geri girerdi."""
    folder = Path(folder)
    skip = {Path(e).resolve() for e in exclude}
    files = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS or p.name.startswith("."):
            continue
        parents = [d for d in p.parents if d == folder or folder in d.parents]
        if any(is_output_dir(d) or d.resolve() in skip for d in parents):
            continue
        files.append(p)
    return files


def _playlist_text(path: Path) -> str:
    """UTF-8 (BOM'lu ya da BOM'suz); değilse Windows Türkçe kod sayfası (cp1254). Eski .m3u
    dosyalarını Windows programları çoğunlukla sistem kod sayfasıyla yazar."""
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1254", errors="replace")


def read_playlist(path: Path):
    """.m3u/.m3u8/.txt: her satır bir dosya yolu ya da file:// adresi (# ile başlayanlar yorum)."""
    from urllib.parse import unquote, urlparse
    base = Path(path).parent
    out = []
    for line in _playlist_text(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("file:"):
            u = urlparse(line)
            line = unquote(u.path)
            if u.netloc and u.netloc.lower() != "localhost":
                line = f"//{u.netloc}{line}"          # ağ paylaşımı (UNC)
            elif len(line) > 2 and line[0] == "/" and line[2] == ":":
                line = line[1:]                        # file:///C:/... -> C:/...
        p = Path(line)
        if not p.is_absolute():
            p = base / p
        out.append(p)
    return out


def load(path: Path, sr: int = 44100) -> np.ndarray:
    """Stereo (2, n) float32 olarak çözer ve `sr`'ye yeniden örnekler."""
    path = Path(path)
    if have("ffmpeg"):
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0",
               "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(sr), "-"]
        res = subprocess.run(cmd, capture_output=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg dosyayı çözemedi ({_last_line(res.stderr)})")
        y = np.frombuffer(res.stdout, dtype=np.float32).reshape(-1, 2).T.copy()
        return y
    y, file_sr = sf.read(str(path), dtype="float32", always_2d=True)
    y = y.T
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    elif y.shape[0] > 2:
        y = y[:2]
    if file_sr != sr:
        import librosa
        y = librosa.resample(y, orig_sr=file_sr, target_sr=sr, res_type="soxr_hq").astype(np.float32)
    return y


def _last_line(stderr: bytes, limit: int = 160) -> str:
    """ffmpeg hata çıktısının son anlamlı satırı (tek satır, kısa)."""
    lines = [ln.strip() for ln in stderr.decode(errors="replace").splitlines() if ln.strip()]
    if not lines:
        return "bilinmeyen hata"
    ln = lines[-1]
    if ln.startswith("[") and "] " in ln:       # '[mp3float @ 0x...] Header missing' -> 'Header missing'
        ln = ln.split("] ", 1)[1]
    return ln[:limit]


def tags(path: Path) -> dict:
    title, artist, key_tag = None, None, ""
    if have("ffprobe"):
        res = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format",
                              str(path)], capture_output=True, check=False)
        if res.returncode == 0:
            try:
                t = json.loads(res.stdout).get("format", {}).get("tags", {}) or {}
                low = {k.lower(): v for k, v in t.items()}
                title = low.get("title")
                artist = low.get("artist") or low.get("album_artist")
                key_tag = low.get("initialkey") or low.get("tkey") or low.get("key") or ""
            except json.JSONDecodeError:
                pass
    if not title:
        title = Path(path).stem
    return {"title": title, "artist": artist or "", "key_tag": key_tag}


def write_wav(path: Path, y: np.ndarray, sr: int, subtype: str = "PCM_24"):
    """Parça parça yazar (tüm miksin ters çevrilmiş kopyasını bellekte oluşturmaz)."""
    with sf.SoundFile(str(path), "w", samplerate=sr, channels=y.shape[0], subtype=subtype) as f:
        step = 1 << 20
        for a in range(0, y.shape[1], step):
            f.write(np.ascontiguousarray(y[:, a:a + step].T))


OUTPUT_FORMATS = ("wav", "flac", "mp3", "opus")
OPUS_SR = 48000  # Opus yalnız 8/12/16/24/48 kHz kabul eder; tam bant 48 kHz


def _ffmpeg_has_soxr() -> bool:
    if not have("ffmpeg"):
        return False
    res = subprocess.run(["ffmpeg", "-hide_banner", "-buildconf"], capture_output=True, check=False)
    return b"libsoxr" in res.stdout


def probe_rate(path: Path) -> int | None:
    """Dosyanın özgün örnekleme hızı (Opus için kodlayıcıya verilen özgün hız değil, akışın hızı)."""
    if not have("ffprobe"):
        return None
    res = subprocess.run(["ffprobe", "-v", "quiet", "-select_streams", "a:0", "-show_entries",
                          "stream=sample_rate", "-of", "csv=p=0", str(path)], capture_output=True, check=False)
    try:
        return int(res.stdout.decode().strip().splitlines()[0])
    except (ValueError, IndexError):
        return None


def encode(wav: Path, out: Path, fmt: str, sr: int, kbps: int | None = None, title: str | None = None,
           gain_db: float = 0.0) -> bool:
    """WAV ana kaydından `fmt` biçiminde bir kopya üretir.
    flac: kayıpsız (24 bit korunur); mp3: 320 kbps CBR; opus: VBR, 48 kHz'e soxr ile örneklenir.
    gain_db < 0: kodlamadan önce kısma (kayıplı kodlamanın tepe aşımını önlemek için)."""
    if not have("ffmpeg"):
        return False
    args = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(wav)]
    filters = []
    if gain_db:
        filters.append(f"volume={gain_db:.3f}dB")
    if fmt == "flac":
        args += ["-c:a", "flac", "-compression_level", "8"]
    elif fmt == "mp3":
        args += ["-c:a", "libmp3lame", "-b:a", f"{kbps or 320}k"]
    elif fmt == "opus":
        if sr != OPUS_SR:
            filters.append("aresample=48000:resampler=soxr:precision=28" if _ffmpeg_has_soxr()
                           else "aresample=48000")
        args += ["-c:a", "libopus", "-b:a", f"{kbps or 160}k", "-vbr", "on", "-compression_level", "10"]
    else:
        raise ValueError(f"bilinmeyen biçim: {fmt}")
    if filters:
        args += ["-af", ",".join(filters)]
    if title:
        args += ["-metadata", f"title={title}"]
    args.append(str(out))
    res = subprocess.run(args, capture_output=True, check=False)
    if res.returncode != 0:
        if out.exists():
            out.unlink()
        print(f"! {fmt.upper()} kodlanamadı: {_last_line(res.stderr)}", file=sys.stderr)
    return res.returncode == 0


def encode_checked(wav: Path, out: Path, fmt: str, sr: int, ceiling_db: float, kbps: int | None = None,
                   title: str | None = None, tries: int = 3) -> dict | None:
    """Kodla, çöz, gerçek tepeyi ölç; kayıplı kodlama tepeyi tavanın üstüne çıkardıysa tepe
    tavan - OLCER_PAYI_DB'ye inecek kadar kısıp yeniden kodla. Kabul sınırı tavanın kendisidir:
    ölçerler arası fark Nyquist yakınındaki içerikten gelir ve kayıplı kodlayıcılar orayı keser
    (denetimde ffmpeg kayıplı kopyaları bu ölçerle aynı ya da daha düşük okudu). Opus'ta tepe
    kazançla doğrusal değişmez; o yüzden ilk düzeltme hedefi tam tutturmayabilir.
    Dönüş: {'true_peak_db', 'gain_db'}."""
    from .peaks import OLCER_PAYI_DB, file_true_peak_db
    if fmt in ("wav", "flac"):     # kayıpsız: örnekler birebir aynı, ölçmeye gerek yok
        return {"true_peak_db": None, "gain_db": 0.0} if encode(wav, out, fmt, sr, title=title) else None
    gain = 0.0
    for i in range(tries):
        if not encode(wav, out, fmt, sr, kbps=kbps, title=title, gain_db=gain):
            return None
        tp = file_true_peak_db(out)
        if tp <= ceiling_db or i == tries - 1:     # son denemede kazanç dosyadakiyle aynı kalmalı
            break
        gain += ceiling_db - OLCER_PAYI_DB - tp
    if tp > ceiling_db:
        print(f"! {fmt.upper()}: {tries} kodlamadan sonra gerçek tepe {tp:.2f} dBTP, tavan {ceiling_db:.2f}",
              file=sys.stderr)
    return {"true_peak_db": round(tp, 2), "gain_db": round(gain, 2)}


def wav_to_mp3(wav: Path, mp3: Path, bitrate: str = "320k") -> bool:
    return encode(wav, mp3, "mp3", sr=0, kbps=int(bitrate.rstrip("k")))
