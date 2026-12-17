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
    assert render.true_peak_db(y) <= -1.0 + 1e-3
    assert render.true_peak_db(y) > -1.6                      # gereksiz fazla kısmamalı
    assert abs(stats["true_peak_db"] - render.true_peak_db(y)) < 0.01
    # yalnız örnek tepeye bakan eski kip bu sinyale dokunmaz
    z = render.limiter(x.copy(), SR, ceiling_db=-1.0, true_peak=False)
    assert np.allclose(z, x)
