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
    assert info["true_peak_db"] <= -1.0 + 0.005                              # 2 ondalığa yuvarlı
    assert abs(peaks.file_true_peak_db(tmp_path / "m.opus") - info["true_peak_db"]) < 0.01
    assert audio_io.encode_checked(wav, tmp_path / "m.flac", "flac", SR, -1.0) == {"true_peak_db": None,
                                                                                  "gain_db": 0.0}


def test_kayipli_denetim_denemeler_tukenince(tmp_path, monkeypatch, capsys):
    # kodlayıcı tepeyi hep tavanın üstünde bırakırsa: üç deneme, dönen kazanç son dosyanınki, uyarı
    from otodj import peaks
    used = []

    def fake_encode(wav, out, fmt, sr, kbps=None, title=None, gain_db=0.0):
        used.append(gain_db)
        return True

    monkeypatch.setattr(audio_io, "encode", fake_encode)
    monkeypatch.setattr(peaks, "file_true_peak_db", lambda p: -0.5)
    info = audio_io.encode_checked(tmp_path / "m.wav", tmp_path / "m.mp3", "mp3", SR, -1.0)
    assert len(used) == 3
    assert info == {"true_peak_db": -0.5, "gain_db": round(used[-1], 2)}
    assert "tavan" in capsys.readouterr().err


def test_calma_listesi_bom_uri_kod_sayfasi(tmp_path):
    from urllib.parse import quote
    y = _tone(SR, 0.2)
    (tmp_path / "m").mkdir()
    for f in ("Parça 1 ç.wav", "Parça 2 ç.wav"):
        audio_io.write_wav(tmp_path / "m" / f, y, SR)
    # BOM'lu UTF-8 ve ilk satırda yol (eski sürüm ilk satırı BOM yüzünden kaybediyordu)
    (tmp_path / "a.m3u8").write_bytes("\ufeffm/Parça 1 ç.wav\nm/Parça 2 ç.wav\n".encode("utf-8"))
    # file:// adresleri (VLC, Rhythmbox vb.)
    uri = "".join("file://" + quote(str(tmp_path / "m" / f)) + "\n" for f in ("Parça 1 ç.wav", "Parça 2 ç.wav"))
    (tmp_path / "b.m3u").write_text("#EXTM3U\n" + uri, encoding="ascii")
    # Windows Türkçe kod sayfası
    (tmp_path / "c.m3u").write_bytes("m/Parça 1 ç.wav\r\n".encode("cp1254"))
    for pl, n in (("a.m3u8", 2), ("b.m3u", 2), ("c.m3u", 1)):
        got = audio_io.read_playlist(tmp_path / pl)
        assert len(got) == n and all(p.is_file() for p in got), (pl, got)


def test_eksik_liste_ogesi_uyarir(tmp_path, capsys):
    from otodj.__main__ import _collect
    audio_io.write_wav(tmp_path / "var.wav", _tone(SR, 0.2), SR)
    (tmp_path / "l.m3u").write_text("var.wav\nyok.wav\n", encoding="utf-8")
    assert [p.name for p in _collect([str(tmp_path / "l.m3u")])] == ["var.wav"]
    assert "yok.wav" in capsys.readouterr().err


def test_opus_ve_sr_denetimi():
    from otodj.__main__ import _opus_kbps, _sr
    assert _opus_kbps("160") == 160
    for bad in ("0", "600"):
        with pytest.raises(argparse.ArgumentTypeError):
            _opus_kbps(bad)
    assert _sr("48000") == 48000
    with pytest.raises(argparse.ArgumentTypeError):
        _sr("100")


@ffmpeg
def test_ffmpeg_hata_iletisi_tek_satir(tmp_path):
    f = tmp_path / "bozuk.mp3"
    f.write_bytes(np.random.default_rng(0).bytes(50000))
    with pytest.raises(RuntimeError) as e:
        audio_io.load(f, SR)
    msg = str(e.value)
    assert "\n" not in msg and len(msg) < 220


@ffmpeg
def test_akis_gercek_tepe_parca_sinirlari(tmp_path, monkeypatch):
    # dosyadan akışla ölçülen gerçek tepe, bellekteki ölçümle aynı olmalı (parça sınırları dahil)
    import soundfile as sf
    from otodj import peaks
    monkeypatch.setattr(peaks, "_TP_CHUNK", 1000)
    rng = np.random.default_rng(1)
    for n in (10, 100, 999, 1000, 1001, 2500):
        x = (rng.standard_normal((2, n)) * 0.3).astype(np.float32)
        x[:, n // 2] = 0.9
        f = tmp_path / f"t{n}.wav"
        sf.write(f, x.T, SR, subtype="FLOAT")
        assert abs(peaks.file_true_peak_db(f) - peaks.true_peak_db(x)) < 1e-3, n


def test_kisa_parca_miksten_cikarilir():
    from otodj.__main__ import MIN_TRACK_S, drop_short
    errs = {}
    kept = drop_short([{"path": "a", "duration": 6.0}, {"path": "b", "duration": MIN_TRACK_S + 1}], errs)
    assert [t["path"] for t in kept] == ["b"] and "çok kısa" in errs["a"]


def test_yonlendirilen_cikti_kod_sayfasi():
    # Windows'ta çıktı dosyaya yönlendirilince kodlama cp1254 olur; '✓' gibi imler çökertmemeli
    import os
    import subprocess
    import sys
    env = dict(os.environ, PYTHONIOENCODING="cp1254")
    code = "from otodj.__main__ import _guvenli_cikis; _guvenli_cikis(); print('✓ şarkı → ↳')"
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, env=env)
    assert res.returncode == 0, res.stderr.decode(errors="replace")
    assert res.stdout.decode("cp1254").strip() == "? şarkı ? ?"

