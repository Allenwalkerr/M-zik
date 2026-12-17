"""Çıktı biçimleri: --bicim ayrıştırma, FLAC/Opus/MP3 kodlama, örnekleme hızı seçimi."""
import argparse

import numpy as np
import pytest

from otodj import audio_io
from otodj.__main__ import _formats, pick_rate

SR = 44100
ffmpeg = pytest.mark.skipif(not audio_io.have("ffmpeg"), reason="ffmpeg yok")


def test_bicim_ayristirma():
    assert _formats("flac,mp3") == ["flac", "mp3"]
    assert _formats(" Opus , FLAC ,opus") == ["opus", "flac"]
    assert _formats("ikisi") == ["wav", "mp3"]
    with pytest.raises(argparse.ArgumentTypeError):
        _formats("ogg")
    with pytest.raises(argparse.ArgumentTypeError):
        _formats(",")


def _tone(sr, sec=2.0):
    t = np.arange(int(sr * sec)) / sr
    return (0.3 * np.vstack([np.sin(2 * np.pi * 440 * t), np.sin(2 * np.pi * 660 * t)])).astype(np.float32)


@ffmpeg
def test_flac_kayipsiz(tmp_path):
    y = _tone(SR)
    wav = tmp_path / "a.wav"
    audio_io.write_wav(wav, y, SR)
    out = tmp_path / "a.flac"
    assert audio_io.encode(wav, out, "flac", SR)
    assert audio_io.probe_rate(out) == SR
    z = audio_io.load(out, SR)
    w = audio_io.load(wav, SR)
    assert z.shape == w.shape and np.array_equal(z, w)      # 24 bit birebir


@ffmpeg
def test_opus_48k_ve_hizalama(tmp_path):
    y = _tone(SR)
    wav = tmp_path / "a.wav"
    audio_io.write_wav(wav, y, SR)
    out = tmp_path / "a.opus"
    assert audio_io.encode(wav, out, "opus", SR, kbps=160)
    assert audio_io.probe_rate(out) == 48000                # Opus akışı 48 kHz
    z = audio_io.load(out, SR)
    n = min(z.shape[1], y.shape[1])
    assert abs(z.shape[1] - y.shape[1]) <= 2               # ön atlama (pre-skip) doğru işlenmiş
    a, b = y[0, SR // 2:n - SR // 2], z[0, SR // 2:n - SR // 2]
    c = np.correlate(b[:4096], a[:4096 + 0], mode="full")
    assert abs(int(np.argmax(c)) - 4095) <= 1               # gecikme yok
    err = 10 * np.log10(np.sum(a ** 2) / np.sum((a - b) ** 2))
    assert err > 20


def test_ornekleme_hizi_secimi(monkeypatch):
    rates = {"a": 48000, "b": 48000, "c": 44100}
    monkeypatch.setattr(audio_io, "probe_rate", lambda f: rates[f])
    assert pick_rate(["a", "b", "c"], None) == 48000
    assert pick_rate(["c"], None) == 44100
    assert pick_rate(["a"], 22050) == 22050
    rates["d"] = 96000
    rates["e"] = 88200
    assert pick_rate(["d", "e", "c"], None) == 44100


def test_eski_cikti_klasoru_girdi_sayilmaz(tmp_path):
    y = _tone(SR, 0.2)
    (tmp_path / "alt").mkdir()
    (tmp_path / "eski").mkdir()
    (tmp_path / "yeni").mkdir()
    for f in ("a.wav", "alt/b.wav", "eski/mix.wav", "yeni/x.wav"):
        audio_io.write_wav(tmp_path / f, y, SR)
    (tmp_path / "eski" / "plan.json").write_text("{}")
    (tmp_path / "eski" / "tracklist.txt").write_text("")
    names = [p.relative_to(tmp_path).as_posix() for p in audio_io.list_audio(tmp_path, exclude=(tmp_path / "yeni",))]
    assert names == ["a.wav", "alt/b.wav"]


@ffmpeg
def test_kayipli_kopya_tepe_denetimi(tmp_path):
    # tavana dayalı, keskin geçişli sinyal: kayıplı kodlama tepeyi yükseltir; denetim kısıp düzeltmeli
    from otodj import peaks, render
    rng = np.random.default_rng(0)
    n = SR * 3
    x = rng.standard_normal((2, n)).astype(np.float32) * 0.3
    x[:, ::SR // 8] = 1.5                                   # sivri darbeler
    render.limiter(x, SR, ceiling_db=-1.0)
    wav = tmp_path / "m.wav"
    audio_io.write_wav(wav, x, SR)
    info = audio_io.encode_checked(wav, tmp_path / "m.opus", "opus", SR, -1.0, kbps=64)
    assert info is not None
    assert info["true_peak_db"] <= -1.0 + 0.05 + 1e-6
    assert abs(peaks.file_true_peak_db(tmp_path / "m.opus") - info["true_peak_db"]) < 0.01
    assert audio_io.encode_checked(wav, tmp_path / "m.flac", "flac", SR, -1.0) == {"true_peak_db": None,
                                                                                  "gain_db": 0.0}
