"""Uçtan uca: plan, esnetme, hiza, sınırlayıcı."""
import numpy as np
import pytest
import soundfile as sf

from otodj import analysis, ordering, planner, render, stretch, synth

SR = 44100
SECS = (("intro", 32), ("main", 64), ("break", 32), ("main", 32), ("outro", 32))


def _make_set(tmp_path, specs):
    paths, truths = [], []
    for i, (bpm, pc, mode) in enumerate(specs):
        y, tr = synth.make_track(bpm, pc, mode, lead_in=0.2 + 0.3 * i, pickup_beats=i % 3, seed=20 + i,
                                 sections=SECS)
        p = tmp_path / f"p{i}.wav"
        sf.write(p, y.T, SR, subtype="PCM_16")
        paths.append(p)
        truths.append(tr)
    res, errs = analysis.analyze_many(paths, tmp_path / "analiz.json", workers=1, log=lambda *a: None)
    assert not errs
    return [res[str(p)] for p in paths], truths


def _true_alignment_ms(plans, trans, truths):
    """Gerçek vuruş zamanlarını plandaki zaman haritasından geçirip ortak bölgede karşılaştır."""
    out = []
    for k, tr in enumerate(trans):
        if tr.kind != "karisim":
            continue
        pa, pb = plans[k], plans[k + 1]
        def mapped(p, truth):
            src = p.beats[p.i0:p.i1 + 1]
            return np.interp(truth["beat_times"], src, p.out_beats, left=np.nan, right=np.nan)
        ta, tb = mapped(pa, truths[k]), mapped(pb, truths[k + 1])
        ta = ta[(ta >= tr.t0 - 1e-3) & (ta <= tr.t1 + 1e-3)]
        tb = tb[(tb >= tr.t0 - 1e-3) & (tb <= tr.t1 + 1e-3)]
        # A'nın müziği ortak bölgenin ortasında bitebilir: yalnız ikisinin de çaldığı aralık
        lo, hi = max(ta.min(), tb.min()), min(ta.max(), tb.max())
        tb = tb[(tb >= lo) & (tb <= hi)]
        assert len(tb) >= 16
        d = np.abs(tb[:, None] - ta[None, :]).min(axis=1)
        out.append(float(d.max() * 1000))
    return out


@pytest.mark.parametrize("method", [m for m in ("rubberband", "wsola", "resample")
                                    if m in stretch.available_methods()])
def test_karisim_hizasi(tmp_path, method):
    tracks, truths = _make_set(tmp_path, [(122.0, 9, "minor"), (126.0, 4, "minor"), (124.5, 0, "major")])
    plans, trans = planner.plan_mix(tracks, overlap=64, log=lambda *a: None)
    assert all(t.kind == "karisim" for t in trans)
    assert all(t.length == 64 for t in trans)
    # plan düzeyinde (analiz hatası dahil) hiza
    for ms in _true_alignment_ms(plans, trans, truths):
        assert ms < 3.0
    mix, stats = render.render_mix(plans, trans, SR, method, log=lambda *a: None)
    # ses düzeyinde ölçülen hiza (esnetme dahil)
    for tr in trans:
        assert tr.lag_ms is not None and abs(tr.lag_ms) < 10.0, (method, tr.lag_ms)
    # sınırlayıcı tavanı
    assert np.max(np.abs(mix)) <= 10 ** (-1 / 20) + 1e-6
    # süre plana uygun
    assert abs(mix.shape[1] / SR - plans[-1].out_end) < 0.05


def test_uyumsuz_tempo_eko(tmp_path):
    tracks, _ = _make_set(tmp_path, [(126.0, 9, "minor"), (100.0, 9, "minor")])
    plans, trans = planner.plan_mix(tracks, overlap=64, max_adj=0.08, log=lambda *a: None)
    assert trans[0].kind == "eko"
    mix, _ = render.render_mix(plans, trans, SR, "resample", log=lambda *a: None)
    assert np.isfinite(mix).all()
    # geçiş anında sessizlik olmamalı (eko kuyruğu + gelen parça)
    t = trans[0].t0
    seg = mix[:, int(t * SR): int((t + 2) * SR)]
    assert np.sqrt(np.mean(seg ** 2)) > 0.01


def test_siralama_tempo_ve_enerji(tmp_path):
    tracks, _ = _make_set(tmp_path, [(130.0, 9, "minor"), (120.0, 9, "minor"), (125.0, 9, "minor")])
    en = ordering.energy_scores(tracks)
    order, _ = ordering.order_tracks(tracks, en, curve="yukselen")
    bpms = [tracks[i]["bpm"] for i in order]
    assert bpms == sorted(bpms)


def test_bant_bolucu_tam_yeniden_kurma():
    rng = np.random.default_rng(0)
    x = rng.standard_normal((2, SR)).astype(np.float32)
    b = render.BandSplitter(SR)
    one = np.ones(x.shape[1], dtype=np.float32)
    y = b.apply(x, one, one, one)
    assert np.max(np.abs(y - x)) < 1e-5


def test_sinirlayici():
    t = np.arange(SR) / SR
    x = np.vstack([np.sin(2 * np.pi * 100 * t) * 2.0] * 2).astype(np.float32)
    y = render.limiter(x, SR, ceiling_db=-1.0)
    assert np.max(np.abs(y)) <= 10 ** (-1 / 20) + 1e-6
    assert np.max(np.abs(y)) > 0.85


def test_gercek_tepe_sinirlayici():
    # fs/4'te 45° fazlı sinüs: örnekler ±0.707·A'da, gerçek tepe A (örnekler arasında)
    n = SR
    t = np.arange(n)
    x = np.vstack([np.sin(2 * np.pi * t / 4 + np.pi / 4)] * 2).astype(np.float32)
    assert 20 * np.log10(np.abs(x).max()) < -2.9            # örnek tepe ≈ -3 dBFS
    assert render.true_peak_db(x) > -0.1                      # gerçek tepe ≈ 0 dBTP
    stats = {}
    y = render.limiter(x.copy(), SR, ceiling_db=-1.0, stats=stats)
    pay = render.OLCER_PAYI_DB                                # ölçerler arası fark payı (0.1 dB)
    assert render.true_peak_db(y) <= -1.0 - pay + 1e-3
    assert render.true_peak_db(y) > -1.6                      # gereksiz fazla kısmamalı
    assert abs(stats["true_peak_db"] - render.true_peak_db(y)) < 0.01
    # yalnız örnek tepeye bakan eski kip bu sinyale dokunmaz
    z = render.limiter(x.copy(), SR, ceiling_db=-1.0, true_peak=False)
    assert np.allclose(z, x)


def test_gercek_tepe_ornekler_arasi():
    # bant sınırlı darbe, tepesi iki örnek arasında (0.125 örnek kaymış): 4x aşırı örnekleme
    # ızgarası bu noktayı kaçırıp ~0.1 dB eksik okuyordu; iki aşamalı ölçer (16x hassas) yakalar
    n = np.arange(-400, 401)
    w = 0.5 + 0.5 * np.cos(np.pi * n / 401)
    x = (0.5 * np.sinc(0.7 * (n - 0.125)) * w).astype(np.float32)
    assert abs(render.true_peak_db(np.vstack([x, x])) - 20 * np.log10(0.5)) < 0.03


def _yuksek_parca(sec=24.0, peak_db=3.0):
    y, _ = synth.make_track(124.0, 9, "minor", seed=3, sections=(("main", 48),))
    y = y[:, :int(sec * SR)]
    return y * np.float32(10 ** (peak_db / 20) / np.abs(y).max())


@pytest.mark.skipif("rubberband" not in stretch.available_methods(), reason="rubberband yok")
def test_rubberband_seviyeyi_korur():
    # tepesi 0 dBFS'i aşan girdi: Rubber Band CLI kırpılma görünce kazancı düşürüp baştan başlıyordu
    # (gerçek parçalarda 0.3-2.7 dB kayıp); şimdi girdi önce kısılıp sonra geri yükseltiliyor
    y = _yuksek_parca()
    n = y.shape[1]
    out_len = int(n * 1.04)
    src = np.array([0, n // 2, n])
    dst = np.array([0, out_len // 2, out_len])
    z = stretch.stretch(y, SR, src, dst, out_len, "rubberband")
    d = analysis.integrated_loudness(z, SR) - analysis.integrated_loudness(y, SR)
    assert abs(d) < 0.6, d
    assert np.abs(z).max() > 1.0          # 1.0'da kırpılmamış (kayan noktalı yol)


@pytest.mark.skipif("rubberband" not in stretch.available_methods(), reason="rubberband yok")
def test_rubberband_stereo_ilintisini_korur():
    # R3 varsayılanı kanalları ayrı işleyip L/R ilintisini düşürüyordu (bu sinyalde 0.978 -> 0.943;
    # gerçek parçalarda 0.982 -> 0.924); --centre-focus ile korunuyor (0.980)
    from scipy.signal import butter, sosfilt
    y, _ = synth.make_track(124.0, 9, "minor", seed=3, sections=(("main", 48),))
    m = y[:, :int(20 * SR)].mean(axis=0)
    rng = np.random.default_rng(1)
    sos = butter(2, [300, 6000], btype="band", fs=SR, output="sos")
    n1, n2 = (sosfilt(sos, rng.standard_normal(m.size)) for _ in range(2))
    k = 0.15 * np.std(m) / np.std(n1)
    x = np.vstack([m + k * n1, m + k * n2]).astype(np.float32)
    x *= np.float32(0.5 / np.abs(x).max())
    beats = (np.arange(0.2, x.shape[1] / SR - 0.2, 60 / 124.0) * SR).astype(int)
    src = np.r_[0, beats, x.shape[1]]
    dst = np.r_[0, (beats * 1.04).astype(int), int(x.shape[1] * 1.04)]
    z = stretch.stretch(x, SR, src, dst, int(dst[-1]), "rubberband")
    c_in, c_out = np.corrcoef(x)[0, 1], np.corrcoef(z)[0, 1]
    assert c_out > c_in - 0.015, (c_in, c_out)


@pytest.mark.parametrize("method", stretch.available_methods())
def test_esnetme_ses_yuksekligini_korur(tmp_path, method):
    # _stretch_one: parça hedef LUFS'a eşitlenir, esnetici seviyeyi değiştirse de çıkış hedefte kalır
    y = _yuksek_parca()
    p = tmp_path / "x.wav"
    sf.write(p, y.T, SR, subtype="FLOAT")
    dur = y.shape[1] / SR
    beats = np.arange(0.2, dur - 0.2, 60 / 124.0)
    track = {"path": str(p), "lufs": analysis.integrated_loudness(y, SR), "title": "x"}
    plan = planner.TrackPlan(track, beats, 0, len(beats) - 1, 0.0, dur, out_beats=beats * 1.04,
                             out_start=0.0, out_end=dur * 1.04)
    z = render._stretch_one(plan, SR, method, -14.0)
    assert abs(analysis.integrated_loudness(z, SR) + 14.0) < 0.1, method


def test_hiza_duzeltmesi_esikleri():
    assert render.alignment_fix_ms(5.0, 124.0) == 0.0             # ölçüm gürültüsü
    assert render.alignment_fix_ms(37.7, 160.6) == -37.7           # 1/8 vuruş = 46,7 ms
    assert render.alignment_fix_ms(-19.6, 123.0) == 19.6
    assert render.alignment_fix_ms(101.8, 118.4) == 0.0            # güvenilmez (1/8 vuruş = 63 ms)
    assert render.alignment_fix_ms(None, 124.0) == 0.0


def test_hiza_duzeltmesi(tmp_path):
    # B'nin ızgarası sesinden 25 ms geç (gerçek kayıtlarda bölümden bölüme kayan zamanlama gibi):
    # plan B'yi 25 ms erken koyar; render bunu ölçüp B'yi ve sonrasını kaydırmalı
    tracks, truths = _make_set(tmp_path, [(124.0, 9, "minor"), (125.0, 4, "minor"), (124.5, 0, "major")])
    tracks[1] = dict(tracks[1])
    tracks[1]["beats"] = [b + 0.025 for b in tracks[1]["beats"]]
    plans, trans = planner.plan_mix(tracks, overlap=64, log=lambda *a: None)
    assert [t.kind for t in trans] == ["karisim", "karisim"]
    t0_before = trans[1].t0
    mix, _ = render.render_mix(plans, trans, SR, "resample", log=lambda *a: None)
    assert trans[0].lag_fix_ms == pytest.approx(25.0, abs=4.0)
    assert abs(trans[0].lag_ms) < 4.0
    # B ve sonrası birlikte kaydı; B'nin ızgarası parça boyunca kayık olduğundan B -> C geçişinde
    # bu kez C ters yönde düzeltilir (C, A'ya göre planlandığı yere döner)
    assert trans[1].t0 - t0_before == pytest.approx(trans[0].lag_fix_ms / 1000, abs=1e-9)
    assert trans[1].lag_fix_ms == pytest.approx(-25.0, abs=4.0)
    assert abs(trans[1].lag_ms) < 4.0
    assert abs(mix.shape[1] / SR - plans[-1].out_end) < 0.05
