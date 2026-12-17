"""Ses dosyası okuma/yazma ve etiketler (ffmpeg varsa onunla)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aiff", ".aif", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".alac"}


def have(tool: str) -> bool:
    return shutil.which(tool) is not None


def list_audio(folder: Path):
    files = [p for p in sorted(Path(folder).rglob("*"))
             if p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith(".")]
    return files


def read_playlist(path: Path):
    """.m3u/.m3u8/.txt: her satır bir dosya yolu (# ile başlayanlar yorum)."""
    base = path.parent
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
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
            raise RuntimeError(f"ffmpeg dosyayı çözemedi: {path.name}: "
                               f"{res.stderr.decode(errors='replace')[:300]}")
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


def wav_to_mp3(wav: Path, mp3: Path, bitrate: str = "320k") -> bool:
    if not have("ffmpeg"):
        return False
    res = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(wav),
                          "-codec:a", "libmp3lame", "-b:a", bitrate, str(mp3)],
                         capture_output=True, check=False)
    return res.returncode == 0
