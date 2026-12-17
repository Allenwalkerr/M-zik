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


def _davul_ve_arka_bas(bpm=124.0, n_beats=96, lead=0.3):
    """Her vuruşta bas davul (110 Hz'den 50 Hz'e hızla inen keskin atak), her arka vuruşta davul
    kadar güçlü, 30 ms ataklı bas notası. Gerçek parçalardaki (Turn, Mikado, Miga) durum: eski
    oran ölçütü bas notalarını davul sanıp ızgarayı arka vuruşta bırakıyordu.
    Sınır (belgelendi): bas notasının atağı davulunki kadar keskinse (eşit güçte ~10-20 ms, %40
    güçlü bas 30 ms'ye kadar) evre ölçütü de yanılır; en dik yükseliş bas notasınındır."""
    sr, P = analysis.SR_A, 60.0 / bpm
    y = np.zeros(int((lead + n_beats * P + 1.0) * sr))
    t = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * (50 * t + 60 * 0.01 * (1 - np.exp(-t / 0.01)))) * np.exp(-t / 0.15)
    tb = np.arange(int(0.45 * P * sr)) / sr
    bas = np.sin(2 * np.pi * 55 * tb) * np.minimum(1.0, tb / 0.030)
    for k in range(n_beats):
        i = int(round((lead + k * P) * sr))
        y[i:i + len(kick)] += kick
        j = int(round((lead + (k + 0.5) * P) * sr))
        y[j:j + len(bas)] += bas
    return y, lead + np.arange(n_beats) * P, P


def test_katlanmis_bas_evresi_arka_vurustaki_basa_kanmaz():
    y, beats, P = _davul_ve_arka_bas()
    env = analysis.lf_env(y)
    phi = analysis.rise_phase(env, beats)
    assert min(phi, 1 - phi) < 0.05, f"doğru ızgarada evre {phi:.3f}"
    phi2 = analysis.rise_phase(env, beats + P / 2)
    assert abs(phi2 - 0.5) < 0.05, f"yarım vuruş kaymış ızgarada evre {phi2:.3f}"


def test_arka_vurus_duzeltmesi_evre_kurali():
    y, beats, P = _davul_ve_arka_bas()
    lf = analysis.lf_env(y)
    hop = analysis.HOP_KICK / analysis.SR_A
    # eski oran ölçütünü yanıltan kick zarfı: vuruşta ve arka vuruşta eşit başlangıç
    ek = np.zeros(int(len(y) / analysis.HOP_KICK) + 1)
    for b in beats:
        ek[int(round(b / hop))] = 1.0
        ek[int(round((b + P / 2) / hop))] = 1.0
    yanlis = beats[:-1] + P / 2
    out, kaydi, oran, bilgi = analysis.offbeat_fix(yanlis, ek, hop, lf)
    assert oran > 0.8                     # eski kural tek başına kaydırmazdı
    assert kaydi and bilgi["kural"] == "evre"
    hata = ((out - beats[0] + P / 2) % P) - P / 2
    assert np.abs(hata).max() < 0.002
    out2, kaydi2, _, bilgi2 = analysis.offbeat_fix(beats, ek, hop, lf)
    assert not kaydi2 and bilgi2["kural"] == "evre"
    assert np.array_equal(out2, beats)


def _vurmali_zarf(P, n_beats, vurus_gucu, t0=0.5):
    """~1 ms adımlı yapay 2-8 kHz zarfı: vurus_gucu(i) genlikli hızlı ataklı darbeler, ayrıca her
    on altılıkta (P/4, 3P/4) ve sekizlikte (P/2) güçlü hi-hat (arka vuruş ölçütünü bozmamalı)."""
    hop = analysis.LF_HOP / analysis.SR_A
    env = np.zeros(int((t0 + (n_beats + 1) * P) / hop))
    darbe = np.exp(-np.arange(int(0.08 / hop)) * hop / 0.02)

    def koy(t, g):
        i = int(round(t / hop))
        m = min(len(darbe), len(env) - i)
        env[i:i + m] = np.maximum(env[i:i + m], g * darbe[:m])
    for i in range(n_beats):
        t = t0 + i * P
        koy(t, vurus_gucu(i))
        for q in (0.25, 0.5, 0.75):
            koy(t + q * P, 1.5)
    return env.astype(np.float32), t0 + np.arange(n_beats) * P


def test_arka_vurus_olcutu():
    P, n = 60 / 125.0, 128
    act = np.ones(n, dtype=bool)
    # çırpma 2 ve 4'te (tek dizinler), ölçü başı çift dizinlerde
    env, beats = _vurmali_zarf(P, n, lambda i: 2.0 if i % 2 == 1 else 0.3)
    s, oran = analysis.backbeat(env, beats, act)
    assert s > 0.5 and oran > 3
    # bir vuruş kaymış ızgara: işaret döner
    s2, _ = analysis.backbeat(env, beats[1:], act[1:])
    assert s2 < -0.5
    # yarım tempo (trampet yalnız 3'te): iki taraflı koşul sağlanmaz, kural devreye girmemeli
    env3, _ = _vurmali_zarf(P, n, lambda i: 2.0 if i % 4 == 2 else 0.3)
    _, oran3 = analysis.backbeat(env3, beats, act)
    assert oran3 < analysis.BACKBEAT_ORAN


def test_arka_vurus_yarim_vurus_karari():
    P, n = 60 / 98.0, 128
    act = np.ones(n, dtype=bool)
    env, beats = _vurmali_zarf(P, n, lambda i: 2.0 if i % 2 == 1 else 0.3)   # trampet 2 ve 4'te
    # doğru ızgara: kaydırma yok
    assert not analysis.backbeat_shift(analysis.backbeat(env, beats, act),
                                       analysis.backbeat(env, beats + P / 2, act))
    # yarım vuruş kaymış ızgara (ör. senkoplu davulda bas davulu kuralının yanılması): kaydır
    yanlis = beats[:-1] + P / 2
    bb = analysis.backbeat(env, yanlis, act[:-1])
    bbh = analysis.backbeat(env, yanlis + P / 2, act[:-1])
    assert bbh[1] >= analysis.YARIM_ORAN and abs(bbh[0]) >= analysis.YARIM_KAT * abs(bb[0])
    assert analysis.backbeat_shift(bb, bbh)
    # yarım tempo (trampet yalnız 3'te) ya da trampetsiz parça: karar verilmez
    for guc in (lambda i: 2.0 if i % 4 == 2 else 0.3, lambda i: 0.3):
        env2, _ = _vurmali_zarf(P, n, guc)
        for g in (beats, yanlis):
            a = act[:len(g)]
            assert not analysis.backbeat_shift(analysis.backbeat(env2, g, a), analysis.backbeat(env2, g + P / 2, a))
    # mevcut ızgaradaki arka vuruş karşıtlığı yeterince güçlüyse kaydırılmaz
    assert not analysis.backbeat_shift((0.4, 2.0), (0.5, 3.0))
    assert not analysis.backbeat_shift((0.05, 2.0), (0.5, 1.5))     # kaydırılmışın oranı daha düşük
    assert not analysis.backbeat_shift((float("nan"), float("nan")), (float("nan"), float("nan")))


def test_senkoplu_davulda_yarim_vurus_duzeltmesi():
    """Rock benzeri ritim: bas davulu yalnız 've'lerde (senkoplu), trampet 2 ve 4'te, hi-hat sekizliklerde.
    Bas davulu kuralı vuruşu davula koyar (yarım vuruş hata); arka vuruş kuralı düzeltmeli."""
    sr, bpm, n_beats, lead = 44100, 100.0, 96, 0.5
    P = 60 / bpm
    rng = np.random.default_rng(3)
    y = np.zeros(int((lead + n_beats * P + 2) * sr), np.float32)
    kick = synth._kick(sr)
    snare = synth._noise_burst(sr, 0.18, 25, rng, hp=False) * 0.8
    hat = synth._noise_burst(sr, 0.05, 90, rng, hp=True) * 0.3

    def koy(sig, t, g=1.0):
        i = int(round(t * sr))
        m = min(len(sig), len(y) - i)
        y[i:i + m] += g * sig[:m]
    for i in range(n_beats):
        t = lead + i * P
        koy(hat, t)
        koy(hat, t + P / 2, 0.7)
        if i % 4 in (1, 3):
            koy(snare, t)
        if i % 4 in (0, 2):
            koy(kick, t + P / 2)
    r = analysis.analyze_signal(np.vstack([y, y]), sr)
    b = np.asarray(r["beats"])
    hata = ((b - lead + P / 2) % P) - P / 2
    assert abs(r["bpm"] - bpm) < 0.01
    assert r["offbeat_rule"] == "arka_vurus"
    assert np.abs(hata).max() < 0.005, f"en büyük hata {np.abs(hata).max() * 1000:.1f} ms"
    k0 = int(np.argmin(np.abs(b - lead)))                   # gerçek ilk ölçü başının dizini
    assert (r["downbeat"] - k0) % 2 == 0                    # trampet 2 ve 4'te: ölçü başı tek/çift doğru


def test_olcu_basi_tek_cift_sinirlamasi():
    # enerji/armoni girişleri 2. vuruşta (faz 1) en güçlü: eski öznitelik ölçü başını faz 1 sanır
    n = 256
    chroma = np.ones((n, 12))                                  # armoni sabit
    rms = np.array([0.0, 3.0, 2.0, 1.0] * (n // 4))            # her ölçüde 2. vuruşta enerji sıçraması
    low = np.zeros(n)
    low[0::16] = 2.0                      # seyrek bas girişi ölçü başında (faz 0)
    act = np.ones(n, dtype=bool)
    assert analysis.downbeat_phase(chroma, low, rms, act) == 1
    assert analysis.downbeat_phase(chroma, low, rms, act, (0.6, 3.0)) == 0
    # arka vuruş belirsizse (oran eşiğin altında) eski davranış korunur
    assert analysis.downbeat_phase(chroma, low, rms, act, (0.6, 1.0)) == 1
