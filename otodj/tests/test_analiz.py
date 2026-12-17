"""Sentetik parçalarda analiz doğruluğu (doğru cevap biliniyor)."""
import numpy as np
import pytest

from otodj import analysis, synth

CASES = [
    # bpm, ton, kip, ön boşluk (s), anakruz vuruşu, yoğunluk
    (124.0, 9, "minor", 0.25, 0, 1),
    (128.0, 0, "major", 0.60, 2, 2),
    (123.4, 7, "minor", 1.37, 0, 2),
    (132.5, 5, "minor", 0.00, 3, 1),
    (118.0, 2, "major", 0.10, 1, 2),
]


@pytest.fixture(scope="module")
def results():
    out = []
    for i, (bpm, pc, mode, lead, pick, dens) in enumerate(CASES):
        y, tr = synth.make_track(bpm, pc, mode, lead_in=lead, pickup_beats=pick, density=dens, seed=i,
                                 sections=(("intro", 32), ("main", 64), ("break", 32), ("main", 32),
                                           ("outro", 32)))
        out.append((tr, analysis.analyze_signal(y, 44100)))
    return out


def test_bpm(results):
    for tr, r in results:
        assert r["bpm"] == pytest.approx(tr["bpm"], abs=0.02)
        assert r["grid"] == "sabit"


def test_vurus_fazi(results):
    for tr, r in results:
        P = 60 / tr["bpm"]
        b = np.array(r["beats"])
        err = ((b - tr["first_beat"] + P / 2) % P) - P / 2
        assert np.abs(err).max() < 0.005, f"{tr['bpm']}: en büyük faz hatası {np.abs(err).max() * 1000:.1f} ms"


def test_olcu_ve_cumle_basi(results):
    for tr, r in results:
        P = 60 / tr["bpm"]
        b = np.array(r["beats"])
        db_err = ((b[r["downbeat"]] - tr["first_downbeat"] + 2 * P) % (4 * P)) - 2 * P
        ph_err = ((b[r["phrase"]] - tr["phrase_start"] + 16 * P) % (32 * P)) - 16 * P
        assert abs(db_err) < 0.01
        assert abs(ph_err) < 0.01


def test_yari_cift_tempo_katlama():
    y, tr = synth.make_track(70.0, 0, "minor", sections=(("main", 64),), seed=9)
    r = analysis.analyze_signal(y, 44100, bpm_range=(80, 160))
    assert r["bpm"] == pytest.approx(140.0, abs=0.05)


def _darbe_zarfi(dur, P, t0, hop, guc):
    """Vuruş anlarında darbe; guc(k) vuruş k'nin genliği. Gerçek parçalardan iki zor durum:
    güçlü bir giriş (katlama keskinliği platoya döner) ve bazı bölümlerde vuruştan güçlü
    bir on altılık (+P/4)."""
    n = int(dur / hop)
    env = np.zeros(n)
    k = 0
    while t0 + k * P < dur - P:
        i = int(round((t0 + k * P) / hop))
        env[i] += guc(k)
        if 64 <= k < 768 and (k // 32) % 4 == 2:           # her 4 bölümden birinde +P/4 baskın
            env[int(round((t0 + (k + 0.25) * P) / hop))] += 2.0 * guc(k)
        k += 1
    return env


def test_katlamali_izgara_kayma_ve_onaltilik():
    hop = analysis.HOP_FINE / analysis.SR_A
    P, t0, dur = 60 / 126.0, 0.0355, 396.0
    env = _darbe_zarfi(dur, P, t0, hop, lambda k: 5.0 if k < 64 else 1.0)
    rng = np.random.default_rng(1)
    env += 0.05 * rng.random(len(env))
    # izleyici kaba tempoya (126,05) kilitlenmiş gibi bir ipucu
    hint = t0 + 0.004 + np.arange(int(dur / P) - 2) * (60 / 126.05)
    out = analysis.comb_grid(env, hop, hint, dur)
    assert out is not None, "sabit tempolu parça 'değişken' sayıldı"
    beats, rms = out
    per = float(np.median(np.diff(beats)))
    assert abs(60 / per - 126.0) < 0.005
    k = np.round((beats - t0) / P)
    assert np.max(np.abs(beats - (t0 + k * P))) < 0.003     # parça boyunca faz hatası < 3 ms


def test_katlamali_izgara_degisken_tempoyu_reddeder():
    hop = analysis.HOP_FINE / analysis.SR_A
    dur = 300.0
    # tempo 120'den 126'ya doğrusal kayıyor (canlı çalım gibi)
    t, times = 0.5, []
    while t < dur - 1:
        times.append(t)
        bpm = 120 + 6 * t / dur
        t += 60 / bpm
    env = np.zeros(int(dur / hop))
    for x in times:
        env[int(round(x / hop))] = 1.0
    assert analysis.comb_grid(env, hop, np.array(times), dur) is None


def test_ayni_dosyanin_kopyasi_bir_kez_sayilir(tmp_path, monkeypatch):
    # şarkı.mp3 ve 'şarkı (1).mp3' gibi birebir aynı dosyalar miksi aynı parçayı iki kez çaldırıyordu
    calls = []

    def fake(job):
        calls.append(job[0])
        return job[0], {"bpm": 124.0, "key": "Am", "camelot": "8A", "lufs": -14.0, "grid": "sabit"}, None

    monkeypatch.setattr(analysis, "_analyze_job", fake)
    for name, data in (("şarkı.wav", b"ayni"), ("şarkı (1).wav", b"ayni"), ("öteki.wav", b"farkli")):
        (tmp_path / name).write_bytes(data)
    paths = [tmp_path / "şarkı.wav", tmp_path / "şarkı (1).wav", tmp_path / "öteki.wav"]
    res, errs = analysis.analyze_many(paths, tmp_path / "a.json", workers=1, log=lambda *a: None)
    assert sorted(res) == sorted([str(paths[0]), str(paths[2])])
    assert "kopyası" in errs[str(paths[1])]
    assert len(calls) == 2
