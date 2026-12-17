"""Miksin sese dökülmesi: esnetme, 3 bantlı izolatör otomasyonu (bas takası),
ses yüksekliği eşitleme, kesip çıkışlar (eko, reverb, kesme efekti), drop'a geçiş,
ileri bakışlı tepe sınırlayıcı."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import butter, oaconvolve, sosfilt, sosfiltfilt

from . import analysis, audio_io, stretch
from .peaks import _TP_PAD, HASSAS_PAY_DB, OLCER_PAYI_DB, true_peak_db, true_peak_env  # noqa: F401 (render.true_peak_db dışa açık)
from .planner import TrackPlan, Transition

LOW_HZ = 200.0
HIGH_HZ = 2500.0
MARGIN_S = 0.5


class BandSplitter:
    """Sıfır fazlı izolatör: alçak = LP(200), yüksek = x - LP(2500), orta = kalan.

    alçak + orta + yüksek = x (tam yeniden kurma), bu yüzden kazançlar eşitken
    sinyal hiç değişmez.
    """

    def __init__(self, sr: int):
        self.lp_low = butter(4, LOW_HZ, btype="low", fs=sr, output="sos")
        self.lp_high = butter(4, HIGH_HZ, btype="low", fs=sr, output="sos")

    def split(self, x: np.ndarray):
        low = sosfiltfilt(self.lp_low, x, axis=-1).astype(np.float32)
        high = (x - sosfiltfilt(self.lp_high, x, axis=-1)).astype(np.float32)
        return low, high

    def apply(self, x: np.ndarray, gl: np.ndarray, gm: np.ndarray, gh: np.ndarray) -> np.ndarray:
        low, high = self.split(x)
        return gm * x + (gl - gm) * low + (gh - gm) * high


def _ramp(t: np.ndarray, a: float, b: float, rising: bool) -> np.ndarray:
    """Eşit güçlü rampa: a'dan önce 0 (ya da 1), b'den sonra 1 (ya da 0)."""
    if b <= a:
        x = (t >= a).astype(np.float32)
    else:
        x = np.clip((t - a) / (b - a), 0.0, 1.0)
    g = np.sin(0.5 * np.pi * x) if rising else np.cos(0.5 * np.pi * x)
    return g.astype(np.float32)


def _automate(y: np.ndarray, seg_t0: float, sr: int, ta: float, tb: float, gains_fn, bands: BandSplitter):
    """y'nin [ta, tb] çıkış zaman aralığına bant kazançları uygular (yerinde)."""
    a = int(round((ta - seg_t0) * sr))
    b = int(round((tb - seg_t0) * sr))
    a, b = max(0, a), min(y.shape[1], b)
    if b <= a:
        return
    m = int(MARGIN_S * sr)
    wa, wb = max(0, a - m), min(y.shape[1], b + m)
    x = y[:, wa:wb]
    low, high = bands.split(x)
    t = seg_t0 + (np.arange(a, b) / sr)
    gl, gm, gh = gains_fn(t)
    xa, la, ha = x[:, a - wa:b - wa], low[:, a - wa:b - wa], high[:, a - wa:b - wa]
    y[:, a:b] = gm * xa + (gl - gm) * la + (gh - gm) * ha


def apply_blend(yA, pA: TrackPlan, yB, pB: TrackPlan, tr: Transition, sr: int, bands: BandSplitter):
    P = 60.0 / tr.tempo
    t0, tm, t1 = tr.t0, tr.t_swap, tr.t1
    q = tr.length / 4 * P

    def gains_B(t):
        gh = _ramp(t, t0, t0 + q, True)
        gm = _ramp(t, t0, tm, True)
        gl = _ramp(t, tm - P / 2, tm, True)
        return gl, gm, gh

    def gains_A(t):
        gl = _ramp(t, tm - P / 2, tm, False)
        gm = _ramp(t, tm, t1, False)
        gh = _ramp(t, tm + q, t1, False)
        return gl, gm, gh

    # B: segment başından bas takasına kadar; A: bas takasından segment sonuna kadar
    _automate(yB, pB.out_start, sr, pB.out_start, tm + 1.0 / sr, gains_B, bands)
    _automate(yA, pA.out_start, sr, tm - P / 2, pA.out_end + 1.0 / sr, gains_A, bands)


# --- kesip çıkış efektleri ---------------------------------------------------------------
# Eko gecikmesi vuruş kesri olarak (Pioneer Beat FX'teki gibi tempodan hesaplanır). Geri besleme,
# kuyruk her gecikmede aynı hızla sönsün diye vuruş başına -6 dB'ye sabitlenir: g = 0,5^d.
# Tekrar sayısı kuyruğu ~8 vuruş tutar. Daha kısa gecikmede tekrarlar sıklaştığı için toplam kuyruk
# enerjisi, 1 vuruşluk ekonunkine eşitlenir.
EKO_GECIKMELERI = {"1": 1.0, "3/4": 0.75, "1/2": 0.5}
KESME_KESIRLERI = {"yok": None, "1/2": 0.5, "1/4": 0.25}
KUYRUKLAR = ("otomatik", "eko", "reverb", "eko+reverb")
EKO_KUYRUK_VURUS = 8
KESME_DOLULUK = 0.5      # kesme efektinde her dilimin açık kalan payı
KESME_KENAR_S = 0.003    # açılma/kapanma rampası (tık sesi olmasın)
REVERB_RT60 = 2.0        # s: 60 dB sönüm süresi
REVERB_ONGECIKME = 0.012
REVERB_DB = -6.0         # ıslak sinyal düzeyi (dürtü yanıtı birim enerjili)
REVERB_HP_HZ = 300.0     # reverbe giden sinyalin altı kesilir: kuyruk basla çamurlaşmasın
REVERB_GONDER_VURUS = 2  # kesimden önceki son 2 vuruş artan oranda reverbe gönderilir


def fx_for(tr: Transition, opts: dict | None) -> dict:
    """Bir geçişe uygulanacak efektler. opts: kuyruk, eko_gecikme (vuruş), kesme (vuruş ya da None),
    ara (vuruş). Karışım geçişleri efektsizdir."""
    if tr.kind == "karisim":
        return {}
    o = {"kuyruk": "otomatik", "eko_gecikme": 1.0, "kesme": None, "ara": 1}
    o.update(opts or {})
    kuyruk = o["kuyruk"]
    if kuyruk == "otomatik":
        kuyruk = "reverb" if tr.kind == "drop" else "eko"
    fx = {"kuyruk": kuyruk}
    if "eko" in kuyruk:
        fx["eko_gecikme"] = float(o["eko_gecikme"])
    if o["kesme"]:
        fx["kesme"] = float(o["kesme"])
    if tr.kind == "drop":
        fx["ara"] = int(o["ara"])
    return fx


def echo_tail(src: np.ndarray, P: float, d: float, sr: int):
    """src (son vuruş) için eko kuyruğu. Dönüş: (kuyruk, kaynak başına göre başlangıç, s).
    d=1 için önceki sürümle aynıdır: 8 tekrar, 0,5 geri besleme, kuyruk kesim anında başlar."""
    D = int(round(d * P * sr))
    g = 0.5 ** d
    reps = int(np.ceil(EKO_KUYRUK_VURUS / d))
    e_ref = sum(0.25 ** r for r in range(1, EKO_KUYRUK_VURUS + 1))
    e_d = sum(g ** (2 * r) for r in range(1, reps + 1))
    norm = np.float32(np.sqrt(e_ref / e_d))
    tail = np.zeros((src.shape[0], D * (reps - 1) + src.shape[1]), dtype=np.float32)
    for r in range(1, reps + 1):
        s = (r - 1) * D
        tail[:, s:s + src.shape[1]] += src * np.float32(g ** r) * norm
    return tail, D / sr


def gate_gain(t: np.ndarray, out_beats: np.ndarray, frac: float) -> np.ndarray:
    """Kesme efekti (Pioneer TRANS benzeri) kazancı: her vuruş frac'lık dilimlere bölünür; dilimin ilk
    yarısı açık, ikincisi kapalı. Dilimler vuruş ızgarasına (out_beats) kilitlidir."""
    idx = np.arange(len(out_beats), dtype=float)
    pos = np.interp(t, out_beats, idx)
    P = np.interp(pos, idx[:-1] + 0.5, np.diff(out_beats)) if len(out_beats) > 1 else np.full_like(t, 0.5)
    seg_s = frac * P
    x = np.mod(pos / frac, 1.0) * seg_s                  # dilim başından beri geçen süre (s)
    g = np.clip(np.minimum(x / KESME_KENAR_S, (KESME_DOLULUK * seg_s - x) / KESME_KENAR_S), 0.0, 1.0)
    return (0.5 - 0.5 * np.cos(np.pi * g)).astype(np.float32)


def _apply_gate(y: np.ndarray, p: TrackPlan, ta: float, tb: float, frac: float, sr: int):
    a = max(0, int(round((ta - p.out_start) * sr)))
    b = min(y.shape[1], int(round((tb - p.out_start) * sr)))
    if b <= a:
        return
    t = p.out_start + np.arange(a, b) / sr
    y[:, a:b] *= gate_gain(t, p.out_beats, frac)


_IR_CACHE: dict = {}


def reverb_ir(sr: int, rt60: float = REVERB_RT60, pre: float = REVERB_ONGECIKME, seed: int = 11) -> np.ndarray:
    """Stereo, birbirinden bağımsız iki kanallı sentetik dürtü yanıtı: üstel sönen gürültü
    (genlik 10^-3'e rt60'ta iner = 60 dB), 7 kHz üstü yumuşak kısılmış, her kanal birim enerjili."""
    key = (sr, rt60, pre, seed)
    if key not in _IR_CACHE:
        rng = np.random.default_rng(seed)
        n = int(rt60 * 1.1 * sr)
        t = np.arange(n) / sr
        ir = rng.standard_normal((2, n)) * np.exp(-6.907755 * t / rt60)
        ir = sosfilt(butter(2, 7000.0, btype="low", fs=sr, output="sos"), ir, axis=-1)
        k = int(0.004 * sr)
        ir[:, :k] *= np.linspace(0.0, 1.0, k)
        ir = np.concatenate([np.zeros((2, int(pre * sr))), ir], axis=1)
        ir /= np.sqrt((ir ** 2).sum(axis=1, keepdims=True))
        _IR_CACHE[key] = ir.astype(np.float32)
    return _IR_CACHE[key]


def reverb_tail(seg: np.ndarray, sr: int) -> np.ndarray:
    """seg'i artan gönderme oranıyla reverbe verir; ıslak sinyali döndürür (seg başından itibaren)."""
    x = sosfilt(butter(2, REVERB_HP_HZ, btype="high", fs=sr, output="sos"), seg, axis=-1)
    x = x * np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, seg.shape[1]))
    ir = reverb_ir(sr)
    wet = np.vstack([oaconvolve(x[c], ir[c % 2]) for c in range(x.shape[0])])
    return (wet * 10 ** (REVERB_DB / 20)).astype(np.float32)


def _cut_tails(yA, pA: TrackPlan, tc: float, P: float, fx: dict, sr: int, bands: BandSplitter):
    """Kesim anı tc'den önceki sesten efekt kuyrukları: [(kuyruk, çıkış zamanı)]."""
    out = []
    if "eko" in fx["kuyruk"]:
        a = max(0, int(round((tc - P - pA.out_start) * sr)))
        b = int(round((tc - pA.out_start) * sr))
        src = yA[:, a:b].copy()
        if src.shape[1] > 0:
            low, _ = bands.split(src)
            src = src - low                                   # eko bassız
            src *= _ramp(np.arange(src.shape[1]) / sr, 0, 0.01, True)
            tail, dt = echo_tail(src, P, fx["eko_gecikme"], sr)
            out.append((tail, pA.out_start + a / sr + dt))
    if "reverb" in fx["kuyruk"]:
        a = max(0, int(round((tc - REVERB_GONDER_VURUS * P - pA.out_start) * sr)))
        b = int(round((tc - pA.out_start) * sr))
        if b > a:
            out.append((reverb_tail(yA[:, a:b], sr), pA.out_start + a / sr))
    return out


def apply_echo(yA, pA: TrackPlan, yB, pB: TrackPlan, tr: Transition, sr: int, bands: BandSplitter,
               fx: dict | None = None):
    """Kesip çıkış. A: son 4 vuruşta bası azalt, (istenirse son ölçüde kesme efekti), kesim anında kısa
    sönüm; kesimden önceki sesten eko ve/veya reverb kuyruğu. B: kısa (10 ms) açılışla tam seviyede
    girer. Dönüş: [(kuyruk, başlangıç_zamanı)]."""
    fx = fx or {"kuyruk": "eko", "eko_gecikme": 1.0}
    P = 60.0 / pA.t_end_bpm
    tc = tr.t0

    def gains_A(t):
        gl = _ramp(t, tc - 4 * P, tc - P, False)
        fade = _ramp(t, tc - 0.005, tc, False)
        return gl * fade, fade, fade

    _automate(yA, pA.out_start, sr, tc - 4 * P, pA.out_end + 1.0 / sr, gains_A, bands)
    if fx.get("kesme"):
        _apply_gate(yA, pA, tc - 4 * P, tc, fx["kesme"], sr)
    tails = _cut_tails(yA, pA, tc, P, fx, sr, bands)

    def gains_B(t):
        f = _ramp(t, pB.out_start, pB.out_start + 0.01, True)
        return f, f, f
    _automate(yB, pB.out_start, sr, pB.out_start, pB.out_start + 0.011, gains_B, bands)
    return tails


def apply_drop(yA, pA: TrackPlan, yB, pB: TrackPlan, tr: Transition, sr: int, bands: BandSplitter,
               fx: dict):
    """Ara bırakıp drop'a geçiş. A, drop anından (tr.t0) fx['ara'] vuruş önce kesilir (istenirse son
    ölçüsünde kesme efekti); aradaki boşluğu yalnızca efekt kuyruğu doldurur ve kuyruk drop'tan sonra
    bir vuruşta söner. B'nin drop öncesi (ön sarma) sesi susturulur; B drop vuruşunda tam seviyede girer.
    Dönüş: [(kuyruk, başlangıç_zamanı)]."""
    P = 60.0 / pA.t_end_bpm
    tb = tr.t0
    tc = tb - fx.get("ara", 1) * P

    def gains_A(t):
        f = _ramp(t, tc - 0.005, tc, False)
        return f, f, f

    _automate(yA, pA.out_start, sr, tc - 0.006, pA.out_end + 1.0 / sr, gains_A, bands)
    if fx.get("kesme"):
        _apply_gate(yA, pA, tc - 4 * P, tc, fx["kesme"], sr)
    tails = []
    for tail, t0 in _cut_tails(yA, pA, tc, P, fx, sr, bands):
        t = t0 + np.arange(tail.shape[1]) / sr
        tail *= _ramp(t, tb, tb + P, False)
        end = int(np.searchsorted(t, tb + P)) + 1
        tails.append((tail[:, :end], t0))
    tB = pB.out_time(pB.i0)

    def gains_B(t):
        f = _ramp(t, tB - 0.008, tB - 0.003, True)
        return f, f, f
    _automate(yB, pB.out_start, sr, pB.out_start, tB, gains_B, bands)
    return tails


def limiter(x: np.ndarray, sr: int, ceiling_db: float = -1.0, lookahead_ms: float = 5.0,
            release_ms: float = 120.0, block: int = 32, true_peak: bool = True,
            stats: dict | None = None, margin_db: float | None = None) -> np.ndarray:
    """İleri bakışlı tepe sınırlayıcı (yerinde çalışır).

    Kazanç 32 örneklik bloklarda hesaplanır: g = min(1, c / komşu blokların tepesi),
    tek kutuplu serbest bırakma, ardından aynı pencereyle min-süzgeç + kayan ortalama
    (ortalama, merkezdeki ham kazancı aşamaz). Örnek düzeyinde doğrusal ara değer,
    üç komşunun en küçüğüyle sınırlanmış blok kazançları arasında yapılır; böylece
    her örnekte g <= c/|x| korunur. Bellek: blok sayısı kadar (sinyal boyunun 1/32'si).

    true_peak=True: algılama aşırı örneklenmiş (örnekler arası) tepeye göre yapılır, tavan dBTP
    olur (tavana 1 dB yaklaşan yerlerde 16x hassas ölçüm, bkz. peaks.py). Kayıplı kodlayıcılar
    (MP3/AAC/Opus) tepeleri yükseltebildiği için AES TD1004 ve yayın servisleri -1 dBTP önerir.
    Kazanç yavaş değiştiğinden sonuç tavanı ancak çok az aşabilir; sonda ölçülür ve gerekirse
    tüm miks o kadar kısılır. Gerçek tepe kipinde iç hedef tavanın margin_db (varsayılan
    OLCER_PAYI_DB = 0,1 dB) altıdır: başka ölçerler (ör. ffmpeg) örnekler arası tepeyi birkaç
    yüzdebir dB yüksek okuyabilir.
    """
    if margin_db is None:
        margin_db = OLCER_PAYI_DB if true_peak else 0.0
    c = np.float32(10 ** ((ceiling_db - margin_db) / 20))
    n = x.shape[1]
    nb = (n + block - 1) // block
    peak = np.zeros(nb, dtype=np.float32)
    CH = block * 65536
    for a in range(0, n, CH):
        if true_peak:
            lo, hi = max(0, a - _TP_PAD), min(n, a + CH + _TP_PAD)
            seg = true_peak_env(x[:, lo:hi], precise_above=float(c) * 10 ** (-HASSAS_PAY_DB / 20))
            seg = seg[a - lo:a - lo + min(CH, n - a)]
        else:
            seg = np.abs(x[:, a:a + CH]).max(axis=0)
        m = len(seg)
        pad = (-m) % block
        if pad:
            seg = np.pad(seg, (0, pad))
        peak[a // block:a // block + len(seg) // block] = seg.reshape(-1, block).max(axis=1)
    if peak.max() <= c:
        if stats is not None:
            stats["true_peak_db"] = 20 * float(np.log10(max(float(peak.max()), 1e-12)))
        return x
    h = max(1, int(round(lookahead_ms * 1e-3 * sr / block)))
    pk = maximum_filter1d(peak, size=2 * h + 1)
    g = np.minimum(1.0, c / np.maximum(pk, 1e-12)).astype(np.float32)
    g = _release(g, float(np.exp(-block / (release_ms * 1e-3 * sr))))
    g = minimum_filter1d(g, size=2 * h + 1)
    g = uniform_filter1d(g, size=2 * h + 1)
    g = minimum_filter1d(g, size=3)               # ara değer güvenliği
    centers = (np.arange(nb) + 0.5) * block
    for a in range(0, n, CH):
        idx = np.arange(a, min(n, a + CH), dtype=np.float64)
        ga = np.interp(idx, centers, g).astype(np.float32)
        x[:, a:a + len(idx)] *= ga
        np.clip(x[:, a:a + len(idx)], -c, c, out=x[:, a:a + len(idx)])   # sayısal güvenlik
    if true_peak:
        tp = 10 ** (true_peak_db(x) / 20)
        trim = 1.0
        if tp > c:
            trim = float(c / tp * 0.9999)
            for a in range(0, n, CH):
                x[:, a:a + CH] *= np.float32(trim)
            tp *= trim
        if stats is not None:
            stats["true_peak_db"] = 20 * float(np.log10(max(tp, 1e-12)))
            stats["true_peak_trim_db"] = 20 * float(np.log10(trim))
    return x


def _release(g: np.ndarray, a: float) -> np.ndarray:
    """Tek kutuplu serbest bırakma: düşüş anında, yükseliş üstel."""
    try:
        return _release_nb(g, a)
    except ImportError:  # pragma: no cover - numba yoksa (librosa ile birlikte gelir)
        out = g.copy()
        for i in range(1, len(g)):
            prev = out[i - 1]
            out[i] = g[i] if g[i] < prev else prev + (1 - a) * (g[i] - prev)
        return out


_release_nb_impl = None


def _release_nb(g, a):
    global _release_nb_impl
    if _release_nb_impl is None:
        from numba import njit

        @njit(cache=False)
        def f(g, a):
            out = g.copy()
            for i in range(1, len(g)):
                prev = out[i - 1]
                if g[i] < prev:
                    out[i] = g[i]
                else:
                    out[i] = prev + (1 - a) * (g[i] - prev)
            return out
        _release_nb_impl = f
    return _release_nb_impl(g, np.float32(a))


def measure_alignment(yA, pA: TrackPlan, yB, pB: TrackPlan, tr: Transition, sr: int):
    """Ortak bölgede iki parçanın başlangıç zarflarının çapraz ilintisiyle gecikme (ms).

    Pozitif değer: B, A'ya göre geç."""
    import librosa
    P = 60.0 / tr.tempo
    a, b = tr.t0, tr.t1
    def seg(y, p):
        i, j = int(round((a - p.out_start) * sr)), int(round((b - p.out_start) * sr))
        i, j = max(0, i), min(y.shape[1], j)
        return y[:, i:j].mean(axis=0)
    xa, xb = seg(yA, pA), seg(yB, pB)
    n = min(len(xa), len(xb))
    if n < sr:
        return None
    sr2, hop = 22050, 32
    ea = librosa.onset.onset_strength(y=librosa.resample(xa[:n], orig_sr=sr, target_sr=sr2), sr=sr2,
                                      hop_length=hop, n_fft=512, n_mels=48)
    eb = librosa.onset.onset_strength(y=librosa.resample(xb[:n], orig_sr=sr, target_sr=sr2), sr=sr2,
                                      hop_length=hop, n_fft=512, n_mels=48)
    ea, eb = ea - ea.mean(), eb - eb.mean()
    maxlag = int(P / 4 * sr2 / hop)
    lags = np.arange(-maxlag, maxlag + 1)
    cc = np.array([np.dot(ea[max(0, -l):len(ea) - max(0, l)], eb[max(0, l):len(eb) - max(0, -l)])
                   for l in lags])
    k = int(np.argmax(cc))
    off = 0.0
    if 0 < k < len(cc) - 1:
        y0, y1, y2 = cc[k - 1], cc[k], cc[k + 1]
        den = y0 - 2 * y1 + y2
        if den != 0:
            off = 0.5 * (y0 - y2) / den
    return float((lags[k] + off) * hop / sr2 * 1000.0)


HIZA_MIN_MS = 8.0   # altı ölçüm gürültüsü: kusursuz sentetik parçalarda ölçüm 5,8 ms'ye kadar okudu


def alignment_fix_ms(lag_ms: float | None, tempo: float) -> float:
    """measure_alignment sonucundan B'ye uygulanacak kaydırma (ms; negatif = öne al).

    Izgara sabit tempoyla oturtulur; ama bazı kayıtlarda (kurgulanmış video sürümleri, canlı
    çalım) vuruşlar bölümden bölüme birkaç on ms kayar ve bir geçiş bölgesinde iki parçanın
    atakları ayrı düşer. Ölçülen fark HIZA_MIN_MS ile 1/8 vuruş arasındaysa düzeltilir. Üstü
    güvenilmez sayılır: ölçüm ±1/4 vuruş içinde arar ve belirsiz ritimli bir parçada (Let's Fly)
    +101,8 ms gibi bağımsız ölçümle (+0,6 ms) çelişen sonuçlar verdi. Bağımsız atak ölçümüyle
    uyuştuğu görülen durumlar: +37,7 / +38,6 ms ve -19,6 / -11,6 ms."""
    if lag_ms is None or not np.isfinite(lag_ms) or not tempo:
        return 0.0
    if HIZA_MIN_MS <= abs(lag_ms) <= 60000.0 / tempo / 8:
        return -float(lag_ms)
    return 0.0


def _shift_from(plans: list[TrackPlan], trans: list[Transition], k: int, dt: float):
    """k. parçayı ve sonrasını (geçişleriyle birlikte) dt saniye kaydır."""
    for p in plans[k:]:
        p.out_start += dt
        p.out_end += dt
        p.out_beats = p.out_beats + dt
    for tr in trans[k:]:
        tr.t0 += dt
        tr.t_swap += dt
        tr.t1 += dt


def _stretch_one(p: TrackPlan, sr: int, method: str, target_lufs: float) -> np.ndarray:
    t = p.track
    y = audio_io.load(t["path"], sr)
    gain_db = float(np.clip(target_lufs - t["lufs"], -24.0, 12.0))
    a, b = int(round(p.src_start * sr)), int(round(p.src_end * sr))
    seg = y[:, a:b] * np.float32(10 ** (gain_db / 20))
    del y
    src, dst = p.anchors(sr)
    out_len = int(round((p.out_end - p.out_start) * sr))
    src[-1] = seg.shape[1]
    dst[-1] = out_len
    out = stretch.stretch(seg, sr, src, dst, out_len, method)
    # Esnetici seviyeyi biraz değiştirebilir (Rubber Band R3 gerçek parçalarda ~0.3 dB düşürüyor);
    # aynı müziğin süresi değiştiği için ses yüksekliği aynı kalmalı: kaynak bölüme geri eşitle.
    l_in, l_out = analysis.integrated_loudness(seg, sr), analysis.integrated_loudness(out, sr)
    if l_in > -69.0 and l_out > -69.0 and abs(l_in - l_out) > 0.05:
        out *= np.float32(10 ** (float(np.clip(l_in - l_out, -6.0, 6.0)) / 20))
    return out


def render_mix(plans: list[TrackPlan], trans: list[Transition], sr: int, method: str,
               target_lufs: float = -14.0, ceiling_db: float = -1.0, log=print, workers: int | None = None,
               fx: dict | None = None):
    """Parçaları sırayla miksler. Esnetme, en fazla `workers` parça ileride olacak
    biçimde paralel yürür (bellekte aynı anda ~workers+1 parça bulunur).
    fx: kesip çıkış ve drop geçişlerinin efekt ayarları (bkz. fx_for)."""
    import os
    from concurrent.futures import ThreadPoolExecutor

    total = int(np.ceil(max(p.out_end for p in plans) * sr)) + sr * 10
    mix = np.zeros((2, total), dtype=np.float32)
    bands = BandSplitter(sr)
    workers = workers or max(1, min(4, os.cpu_count() or 1))
    prev_y = None
    end_used = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {}

        def submit(k):
            if k < len(plans) and k not in futs:
                futs[k] = ex.submit(_stretch_one, plans[k], sr, method, target_lufs)

        for k in range(min(workers, len(plans))):
            submit(k)
        for k, p in enumerate(plans):
            submit(k + workers)
            log(f"  [{k + 1}/{len(plans)}] {p.track['title']}")
            yk = futs.pop(k).result()
            if k > 0:
                tr = trans[k - 1]
                pA = plans[k - 1]
                tails = []
                tr.fx = fx_for(tr, fx)
                if tr.kind == "karisim":
                    lag = measure_alignment(prev_y, pA, yk, p, tr, sr)
                    fix = alignment_fix_ms(lag, tr.tempo)
                    if fix:
                        _shift_from(plans, trans, k, fix / 1000.0)
                        tr.lag_fix_ms = fix
                        lag = measure_alignment(prev_y, pA, yk, p, tr, sr)
                    tr.lag_ms = lag
                    apply_blend(prev_y, pA, yk, p, tr, sr, bands)
                elif tr.kind == "drop":
                    tails = apply_drop(prev_y, pA, yk, p, tr, sr, bands, tr.fx)
                else:
                    tails = apply_echo(prev_y, pA, yk, p, tr, sr, bands, tr.fx)
                end_used = _add(mix, prev_y, pA.out_start, sr, end_used)
                for tail, t_tail in tails:
                    end_used = _add(mix, tail, t_tail, sr, end_used)
            prev_y = yk
    if prev_y is not None:
        pl = plans[-1]
        n_f = min(prev_y.shape[1], int(0.01 * sr))
        prev_y[:, -n_f:] *= np.linspace(1, 0, n_f, dtype=np.float32)
        end_used = _add(mix, prev_y, pl.out_start, sr, end_used)
        del prev_y
    mix = mix[:, :end_used]
    pre_peak = max((float(np.abs(mix[:, a:a + (1 << 22)]).max()) for a in range(0, mix.shape[1], 1 << 22)),
                   default=0.0)
    stats = {"pre_limiter_peak_db": 20 * np.log10(max(pre_peak, 1e-9))}
    limiter(mix, sr, ceiling_db, stats=stats)
    return mix, stats


def _add(mix, y, t0, sr, end_used):
    i = int(round(t0 * sr))
    j = min(mix.shape[1], i + y.shape[1])
    if i < 0:
        y = y[:, -i:]
        i = 0
    mix[:, i:j] += y[:, :j - i]
    return max(end_used, j)
