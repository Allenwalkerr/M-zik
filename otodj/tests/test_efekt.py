"""Kesip çıkış efektleri ve drop'a geçiş: eko gecikmesi, kesme efekti, reverb, drop tespiti, uçtan uca miks."""
import numpy as np
import pytest
import soundfile as sf

from otodj import analysis, planner, render, report, synth
from otodj.__main__ import build_parser
from otodj.planner import TrackPlan, Transition

SR = 44100


def _plan(n_beats: int, P: float, t0: float = 0.0, length_s: float | None = None) -> TrackPlan:
    """Sabit tempolu, kaynak = çıkış olan sahte parça planı."""
    beats = t0 + np.arange(n_beats) * P
    end = length_s if length_s is not None else beats[-1]
    p = TrackPlan({}, beats, 0, n_beats - 1, 0.0, end, out_beats=beats.copy(), out_start=0.0, out_end=end,
                  t_start_bpm=60.0 / P, t_end_bpm=60.0 / P)
    return p


def _clicks(times, n, width=0.004):
    y = np.zeros((2, n), dtype=np.float32)
    w = int(width * SR)
    for t in times:
        i = int(round(t * SR))
        y[:, i:i + w] = 1.0
    return y


def _rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=float) ** 2)) + 1e-12)


# --- eko --------------------------------------------------------------------------------

def test_eko_kuyrugu_gecikme_sonum_enerji():
    P = 0.5
    src = _clicks([0.0], int(P * SR), width=0.01)
    e_ref = None
    for d in (1.0, 0.75, 0.5):
        tail, dt = render.echo_tail(src, P, d, SR)
        D = int(round(d * P * SR))
        assert abs(dt - d * P) < 1.0 / SR
        # tekrarlar tam D örnekte bir başlar; genlikleri her vuruşta yarıya iner (-6 dB/vuruş)
        starts = np.flatnonzero(np.diff(np.concatenate([[0.0], (tail[0] > 0).astype(float)])) == 1)
        assert np.all(np.diff(starts) == D)
        amps = tail[0, starts]
        assert np.allclose(amps[1:] / amps[:-1], 0.5 ** d, rtol=1e-5)
        e = float((tail ** 2).sum())
        e_ref = e if e_ref is None else e_ref
        assert abs(10 * np.log10(e / e_ref)) < 0.05       # kısa gecikmede de toplam kuyruk enerjisi aynı
    # d=1: önceki sürümle aynı kuyruk (8 tekrar, 0,5 geri besleme)
    tail1, _ = render.echo_tail(src, P, 1.0, SR)
    old = np.zeros_like(tail1)
    for r in range(1, 9):
        s = (r - 1) * int(round(P * SR))
        old[:, s:s + src.shape[1]] += src * 0.5 ** r
    assert np.allclose(tail1, old, atol=1e-6)


def test_eko_cikisi_3_4_vurus_ve_kesme():
    """apply_echo: kuyruk, kesimden önceki son vuruşun 3/4 vuruş gecikmeli tekrarlarıdır (ilk tekrar
    kesimden 1/4 vuruş önce, sonra vuruş aralarına düşer); kesme efekti son ölçüye uygulanır."""
    P = 0.5
    n_beats = 40
    pA = _plan(n_beats, P, length_s=n_beats * P)
    yA = _clicks(pA.beats, int(n_beats * P * SR))
    tt = np.arange(yA.shape[1]) / SR
    yA += (0.05 * np.sin(2 * np.pi * 3000 * tt)).astype(np.float32)   # kesme görülsün diye sürekli tiz ses
    pB = _plan(8, P)
    pB.out_start = pA.beats[32] - 0.05
    yB = np.zeros((2, int(4 * SR)), dtype=np.float32)
    tc = float(pA.beats[32])
    tr = Transition("eko", 32, 0, 0, None, t0=tc, t_swap=tc, t1=tc)
    bands = render.BandSplitter(SR)
    fx = {"kuyruk": "eko", "eko_gecikme": 0.75, "kesme": 0.5}
    tails = render.apply_echo(yA, pA, yB, pB, tr, SR, bands, fx)
    assert len(tails) == 1
    tail, t_tail = tails[0]
    assert abs(t_tail - (tc - P + 0.75 * P)) < 1.0 / SR
    # kuyruğun öz-ilintisi 3/4 vuruşta tepe yapar
    x = tail.mean(axis=0)
    lags = np.arange(int(0.2 * P * SR), int(1.2 * P * SR))
    ac = np.array([np.dot(x[L:], x[:-L]) for L in lags])
    assert abs(lags[np.argmax(ac)] / SR - 0.75 * P) < 0.002
    # kesme: son ölçünün her yarım vuruşunun ikinci yarısı sessiz, ilk yarısı açık
    for k in range(8):
        t_open = tc - 4 * P + k * P / 2 + P / 8
        t_shut = tc - 4 * P + k * P / 2 + 3 * P / 8
        assert np.abs(yA[:, int((t_shut - 0.01) * SR):int((t_shut + 0.01) * SR)]).max() < 1e-6
        assert _rms_db(yA[:, int((t_open - 0.01) * SR):int((t_open + 0.01) * SR)]) > -30
    # kesimden sonra A susar
    assert np.abs(yA[:, int((tc + 0.001) * SR):]).max() < 1e-6


# --- kesme efekti ---------------------------------------------------------------------------

@pytest.mark.parametrize("frac", [0.5, 0.25])
def test_kesme_zarfi(frac):
    P = 0.5
    out_beats = np.arange(20) * P
    t = 2.0 + np.arange(int(4 * P * SR)) / SR
    g = render.gate_gain(t, out_beats, frac)
    seg = frac * P
    for k in range(int(4 / frac)):
        i_open = int(round((k * seg + 0.25 * seg) * SR))
        i_shut = int(round((k * seg + 0.75 * seg) * SR))
        i_edge = int(round((k * seg + render.KESME_KENAR_S) * SR)) + 1
        assert g[i_open] > 0.999 and g[i_edge] > 0.999      # dilim başında (vuruşta) açılır
        assert g[i_shut] == 0.0
    # doluluk: açık pencere seg/2, iki kenar rampası ortalama yarım kazançla e/2'şer kaybettirir
    want = (render.KESME_DOLULUK * seg - render.KESME_KENAR_S) / seg
    assert abs(g.mean() - want) < 0.005


# --- reverb ------------------------------------------------------------------------------

def test_reverb_durtu_yaniti():
    ir = render.reverb_ir(SR)
    assert np.allclose((ir.astype(float) ** 2).sum(axis=1), 1.0, atol=1e-4)
    assert abs(np.corrcoef(ir[0], ir[1])[0, 1]) < 0.05      # iki kanal ilintisiz (stereo genişlik)
    t = np.arange(ir.shape[1]) / SR
    for c in range(2):
        e = np.cumsum(ir[c, ::-1].astype(float) ** 2)[::-1]
        edc = 10 * np.log10(e / e[0])
        i5, i35 = np.argmax(edc <= -5), np.argmax(edc <= -35)
        rt = -60.0 / ((edc[i35] - edc[i5]) / (t[i35] - t[i5]))      # Schroeder T30
        assert abs(rt - render.REVERB_RT60) / render.REVERB_RT60 < 0.1
    pre = np.argmax(np.abs(ir[0]) > 0)
    assert abs(pre / SR - render.REVERB_ONGECIKME) < 0.001


def test_reverb_kuyrugu_bassiz():
    rng = np.random.default_rng(3)
    seg = rng.standard_normal((2, SR)).astype(np.float32) * 0.1
    wet = render.reverb_tail(seg, SR)
    assert wet.shape[1] == seg.shape[1] + render.reverb_ir(SR).shape[1] - 1
    f = np.fft.rfftfreq(wet.shape[1], 1 / SR)
    S = np.abs(np.fft.rfft(wet[0])) ** 2
    low = S[(f > 20) & (f < 100)].mean()
    mid = S[(f > 1000) & (f < 4000)].mean()
    assert 10 * np.log10(low / mid) < -20                 # gönderme 300 Hz yüksek geçirenden geçer
    # kuyruk sönüyor: gönderme bittikten 1 RT60 sonra ~60 dB düşmüş
    a = _rms_db(wet[:, int(1.0 * SR):int(1.1 * SR)])
    b = _rms_db(wet[:, int((1.0 + render.REVERB_RT60) * SR) - int(0.1 * SR):int((1.0 + render.REVERB_RT60) * SR)])
    assert a - b > 45


# --- drop'a geçiş (sahte dizilerle) ----------------------------------------------------------

@pytest.mark.parametrize("ara", [1, 4])
def test_drop_gecisi_kesim_bosluk_giris(ara):
    P = 0.5
    pA = _plan(40, P, length_s=32 * P)
    pA.i1 = 32
    pA.out_beats = pA.beats[:33].copy()
    rng = np.random.default_rng(5)
    yA = (rng.standard_normal((2, int(32 * P * SR))) * 0.1).astype(np.float32)
    tb = 32 * P
    pB = _plan(16, P, t0=tb)
    pB.out_start = tb - 0.05
    yB = (rng.standard_normal((2, int(8 * SR))) * 0.1).astype(np.float32)
    tr = Transition("drop", 32, 0, 0, None, t0=tb, t_swap=tb, t1=tb)
    fx = render.fx_for(tr, {"ara": ara, "kesme": 0.25})
    assert fx == {"kuyruk": "reverb", "kesme": 0.25, "ara": ara}
    tails = render.apply_drop(yA, pA, yB, pB, tr, SR, render.BandSplitter(SR), fx)
    tc = tb - ara * P
    # A kesimden sonra sessiz, kesimden 10 ms öncesine kadar tam
    assert np.abs(yA[:, int((tc + 0.0005) * SR):]).max() < 1e-6
    # kesme 1/4: son dilimin (125 ms) ilk yarısı açık, ikinci yarısı kapalı
    assert _rms_db(yA[:, int((tc - 0.115) * SR):int((tc - 0.07) * SR)]) > -25
    assert np.abs(yA[:, int((tc - 0.055) * SR):int((tc - 0.005) * SR)]).max() < 1e-6
    # B drop'tan 8 ms öncesine kadar sessiz, drop'ta tam seviyede
    iB = lambda t: int(round((t - pB.out_start) * SR))                           # noqa: E731
    assert np.abs(yB[:, :iB(tb - 0.0085)]).max() < 1e-6
    assert np.allclose(yB[:, iB(tb - 0.0025):iB(tb + 0.5)].std(), 0.1, rtol=0.05)
    # reverb kuyruğu: kesimden önceki 2 vuruştan başlar, boşluğu doldurur, drop'tan 1 vuruş sonra biter
    assert len(tails) == 1
    tail, t0 = tails[0]
    assert abs(t0 - (tc - render.REVERB_GONDER_VURUS * P)) < 1.0 / SR
    gap = tail[:, int((tc + 0.02 - t0) * SR):int((tb - 0.02 - t0) * SR)]
    assert _rms_db(gap) > -45                                # boşluk sessiz değil: kuyruk var
    t_end = t0 + tail.shape[1] / SR
    assert t_end <= tb + P + 0.001                           # (ara uzunsa kuyruk daha önce kendiliğinden biter)
    assert np.abs(tail[:, -10:]).max() < 1e-3


# --- drop tespiti -------------------------------------------------------------------------------

DROP_SEC = (("intro", 16), ("main", 32), ("break", 16), ("main", 64), ("outro", 16))


def test_drop_bulma_sentetik():
    for bpm, pick in ((124.0, 0), (128.0, 1)):
        y, truth = synth.make_track(bpm, 9, "minor", lead_in=0.3, pickup_beats=pick, seed=50, sections=DROP_SEC)
        r = analysis.analyze_signal(y, SR)
        beats = np.asarray(r["beats"])
        drops = planner.find_drops(r)
        assert len(drops) == 1
        t_true = truth["beat_times"][pick + 64]          # kırılmadan sonra ikinci ana bölüm
        assert abs(beats[drops[0]] - t_true) < 0.03
    # kırılmasız parçada drop yok; bas bilgisi olmayan (eski analiz) sözlükte de yok
    y, _ = synth.make_track(126.0, 4, "minor", seed=51, sections=(("intro", 16), ("main", 96), ("outro", 16)))
    r = analysis.analyze_signal(y, SR)
    assert planner.find_drops(r) == []
    r.pop("beat_low_db")
    assert planner.find_drops(r) == []


# --- uçtan uca -----------------------------------------------------------------------------------

def test_drop_gecisi_uctan_uca(tmp_path):
    secA = (("intro", 16), ("main", 32), ("break", 16), ("main", 32), ("break", 16), ("main", 32), ("outro", 16))
    specs = [(126.0, 9, "minor", 0, secA), (128.0, 4, "minor", 1, DROP_SEC)]
    paths, truths = [], []
    for i, (bpm, pc, mode, pick, sec) in enumerate(specs):
        y, tru = synth.make_track(bpm, pc, mode, lead_in=0.3, pickup_beats=pick, seed=60 + i, sections=sec)
        p = tmp_path / f"d{i}.wav"
        sf.write(p, y.T, SR, subtype="PCM_16")
        paths.append(p)
        truths.append(tru)
    res, errs = analysis.analyze_many(paths, tmp_path / "analiz.json", workers=1, log=lambda *a: None)
    assert not errs
    tracks = [res[str(p)] for p in paths]
    plans, trans = planner.plan_mix(tracks, gecis_turu="drop", log=lambda *a: None)
    tr = trans[0]
    assert tr.kind == "drop" and tr.note == "önceki parçanın drop'u yerine"
    pA, pB = plans
    # A, kendi ikinci drop'unda (vuruş 112) çıkar; B ilk drop'undan (pickup + 64) girer
    assert abs(pA.beats[tr.a_out] - truths[0]["beat_times"][112]) < 0.03
    assert abs(pB.beats[tr.b_in] - truths[1]["beat_times"][1 + 64]) < 0.03
    # plan düzeyinde: B'nin gerçek drop vuruşu, A'nın gerçek 112. vuruşunun çıkış zamanına denk gelir
    mapA = np.interp(truths[0]["beat_times"][112], pA.beats[pA.i0:pA.i1 + 1], pA.out_beats)
    mapB = np.interp(truths[1]["beat_times"][65], pB.beats[pB.i0:pB.i1 + 1], pB.out_beats)
    assert abs(mapA - tr.t0) < 0.004 and abs(mapB - tr.t0) < 0.004
    fx = {"kuyruk": "otomatik", "kesme": 0.5, "ara": 1}
    mix, _ = render.render_mix(plans, trans, SR, "resample", log=lambda *a: None, fx=fx)
    assert tr.fx == {"kuyruk": "reverb", "kesme": 0.5, "ara": 1}
    P = 60.0 / pA.t_end_bpm
    tb, tc = tr.t0, tr.t0 - P
    lp = render.BandSplitter(SR).lp_low

    def low_db(a, b):
        from scipy.signal import sosfiltfilt
        x = mix[:, int(a * SR):int(b * SR)]
        return _rms_db(sosfiltfilt(lp, x, axis=-1))
    # boşlukta bas yok (A kesik, reverb bassız, B susturulmuş); kesimden önce ve drop'ta bas tam
    assert low_db(tc + 0.03, tb - 0.012) < low_db(tb, tb + 2 * P) - 30
    assert low_db(tc - 8 * P, tc - 4 * P) > low_db(tb, tb + 2 * P) - 10
    # boşluk tamamen sessiz değil (reverb kuyruğu) ama drop'tan belirgin düşük
    full_gap = _rms_db(mix[:, int((tc + 0.03) * SR):int((tb - 0.012) * SR)])
    assert -60 < full_gap < _rms_db(mix[:, int(tb * SR):int((tb + 2 * P) * SR)]) - 6
    # drop'ta B'nin kick'i: bas zarfının en dik yükselişi drop anına 6 ms içinde
    from scipy.signal import sosfiltfilt
    seg = sosfiltfilt(lp, mix[:, int((tb - 0.06) * SR):int((tb + 0.06) * SR)].mean(axis=0))
    env = np.sqrt(np.convolve(seg ** 2, np.ones(64) / 64, mode="same"))
    t_rise = tb - 0.06 + np.argmax(np.diff(env)) / SR
    assert abs(t_rise - tb) < 0.006
    # kesme efekti: A'nın son ölçüsünün ilk iki vuruşunda (reverb gönderisi başlamadan) kapalı yarılar sessiz
    for k in range(4):
        t_shut = tc - 4 * P + k * P / 2 + 3 * P / 8
        assert _rms_db(mix[:, int((t_shut - 0.01) * SR):int((t_shut + 0.01) * SR)]) < -70
    text = report.write_reports(tmp_path, "mix.wav", plans, trans, [1.0, 2.0], mix.shape[1] / SR,
                                {"target_lufs": -14.0, "method": "resample", "max_adj": 0.08, "ceiling_db": -1.0},
                                {})
    assert "drop'a geçiş" in text and "reverb, son ölçüde 1/2 kesme" in text


def test_eko_turu_her_geciste(tmp_path):
    specs = [(122.0, 9, "minor"), (124.0, 4, "minor")]
    paths = []
    for i, (bpm, pc, mode) in enumerate(specs):
        y, _ = synth.make_track(bpm, pc, mode, lead_in=0.3, seed=70 + i)
        p = tmp_path / f"e{i}.wav"
        sf.write(p, y.T, SR, subtype="PCM_16")
        paths.append(p)
    res, _ = analysis.analyze_many(paths, tmp_path / "analiz.json", workers=1, log=lambda *a: None)
    tracks = [res[str(p)] for p in paths]
    _, trans = planner.plan_mix(tracks, log=lambda *a: None)
    assert trans[0].kind == "karisim"                       # varsayılan değişmedi
    _, trans = planner.plan_mix(tracks, gecis_turu="eko", log=lambda *a: None)
    assert trans[0].kind == "eko" and trans[0].note == "istenen tür"
    # gelen parçada drop bulunamazsa (burada alçak bant verisi yok) drop kipi olağan karışıma düşer
    # ve nedenini yazar
    b = {k: v for k, v in tracks[1].items() if k != "beat_low_db"}
    assert planner.find_drops(b) == []
    _, trans = planner.plan_mix([tracks[0], b], gecis_turu="drop", log=lambda *a: None)
    assert trans[0].kind == "karisim" and trans[0].note == "gelen parçada uygun drop yok"
    with pytest.raises(ValueError):
        planner.plan_mix(tracks, gecis_turu="yok", log=lambda *a: None)


# --- komut satırı ve rapor -------------------------------------------------------------------------

def test_komut_satiri_secenekleri():
    a = build_parser().parse_args(["miksle", "x"])
    assert (a.gecis_turu, a.kuyruk, a.eko_gecikme, a.kesme, a.ara) == ("otomatik", "otomatik", "1", "yok", 1)
    a = build_parser().parse_args(["miksle", "x", "--gecis-turu", "drop", "--kuyruk", "eko+reverb",
                                   "--eko-gecikme", "3/4", "--kesme", "1/4", "--ara", "4"])
    assert render.EKO_GECIKMELERI[a.eko_gecikme] == 0.75 and render.KESME_KESIRLERI[a.kesme] == 0.25
    assert (a.gecis_turu, a.kuyruk, a.ara) == ("drop", "eko+reverb", 4)
    with pytest.raises(SystemExit):
        build_parser().parse_args(["miksle", "x", "--eko-gecikme", "2/3"])


def test_efekt_ozeti():
    assert report.fx_text({"kuyruk": "eko", "eko_gecikme": 0.75}) == "eko 3/4 vuruş"
    assert report.fx_text({"kuyruk": "eko+reverb", "eko_gecikme": 0.5, "kesme": 0.25}) == \
        "eko 1/2 vuruş + reverb, son ölçüde 1/4 kesme"
    tr = Transition("eko", 0, 0, 0, None)
    assert render.fx_for(tr, None) == {"kuyruk": "eko", "eko_gecikme": 1.0}
    assert render.fx_for(Transition("karisim", 0, 0, 64, 120.0), {"kesme": 0.5}) == {}
