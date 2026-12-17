"""Geçiş planı: giriş/çıkış noktaları (cümle hizalı), buluşma tempoları ve
her parça için kaynak-zaman -> çıkış-zaman eşlemesi."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .ordering import clamp_tempo

PHRASE = 32          # vuruş: 8 ölçü (Kim vd. 2020: geçiş uzunlukları 32'nin katlarında yoğunlaşır)
MIN_BODY = 16        # iki geçiş arasında en az bu kadar vuruş tek başına çalsın
PREROLL = 0.05       # gelen parçayı giriş vuruşundan biraz önce başlat (s)

# drop: bas bandının (<150 Hz) iki ölçülük ortalaması bir ölçü başında sıçrar ve parçanın olağan
# düzeyine çıkar. Kırılmadan (break) sonra davul ve basın geri geldiği an budur.
DROP_SICRAMA_DB = 6.0    # 2 ölçü sonrası - 2 ölçü öncesi, en az
DROP_ONCE_DB = 6.0       # öncesi, olağan bas düzeyinin (etkin vuruşlarda 75. yüzdelik) en az bu kadar altında
DROP_SONRA_DB = 3.0      # sonrası, olağan düzeyin en çok bu kadar altında (bas gerçekten tam geri gelmiş)
DROP_MIN_KALAN = 64      # gelen parça drop'undan sonra en az bu kadar vuruş çalabilmeli


@dataclass
class Transition:
    kind: str                 # 'karisim' (bas takaslı karışım) | 'eko' (kesip efekt kuyruğuyla çıkış)
                              # | 'drop' (A, a_out'tan biraz önce kesilir; B drop vuruşundan girer)
    a_out: int                # A'da geçişin başladığı vuruş (karışım), kesim vuruşu (eko) ya da
                              # B'nin drop'unun denk geldiği vuruş (drop)
    b_in: int                 # B'nin A'nın a_out vuruşuna denk gelen vuruşu
    length: int               # ortak vuruş sayısı (eko için 0)
    tempo: float | None       # buluşma temposu (BPM)
    discomfort: float = 0.0   # Ishizaki rahatsızlık değeri
    t0: float = 0.0           # çıkış zamanında başlangıç (s)
    t_swap: float = 0.0       # bas takası anı (s)
    t1: float = 0.0           # bitiş (s)
    lag_ms: float | None = None   # esnetme sonrası ölçülen hiza farkı (düzeltmeden sonra kalan)
    lag_fix_ms: float = 0.0       # hiza düzeltmesi: B ve sonraki parçalar bu kadar kaydırıldı
    note: str = ""                # neden bu tür seçildi (rapor için)
    fx: dict = field(default_factory=dict)   # uygulanan efektler (render doldurur)


@dataclass
class TrackPlan:
    track: dict
    beats: np.ndarray
    i0: int                   # kullanılan ilk vuruş
    i1: int                   # kullanılan son vuruş
    src_start: float
    src_end: float
    out_beats: np.ndarray = field(default=None)   # i0..i1 vuruşlarının çıkış zamanları
    out_start: float = 0.0
    out_end: float = 0.0
    ratio_start: float = 1.0  # çıkış/kaynak süre oranı (uç kısımlar için)
    ratio_end: float = 1.0
    t_start_bpm: float = 0.0
    t_end_bpm: float = 0.0

    def out_time(self, i: int) -> float:
        return float(self.out_beats[i - self.i0])

    def anchors(self, sr: int):
        """Rubber Band zaman haritası için (kaynak, hedef) örnek çiftleri."""
        b = self.beats[self.i0:self.i1 + 1]
        o = self.out_beats
        src = [0.0]
        dst = [0.0]
        for k in range(len(b)):
            src.append(b[k] - self.src_start)
            dst.append(o[k] - self.out_start)
        src.append(self.src_end - self.src_start)
        dst.append(self.out_end - self.out_start)
        s = np.round(np.array(src) * sr).astype(np.int64)
        d = np.round(np.array(dst) * sr).astype(np.int64)
        keep = np.concatenate([[True], (np.diff(s) > 0) & (np.diff(d) > 0)])
        return s[keep], d[keep]


def _phrase_starts(t: dict, lo: int, hi: int, step: int = PHRASE):
    """[lo, hi] aralığındaki cümle (ya da step=4 ise ölçü) başı dizinleri."""
    ph = t["phrase"] if step == PHRASE else t["downbeat"]
    first = lo + ((ph - lo) % step)
    return list(range(first, hi + 1, step))


def cue_in(t: dict) -> int:
    """Müziğin başladığı yere en yakın (en fazla yarım ölçü sonra) cümle başı."""
    s = t["start_beat"]
    ph = t["phrase"]
    cands = [i for i in range(ph % PHRASE, s + 3, PHRASE) if i >= 0]
    return cands[-1] if cands else ph


def _jump(low: np.ndarray, i: int, w: int) -> float:
    return float(low[i:i + w].mean() - low[i - w:i].mean())


def find_drops(t: dict) -> list[int]:
    """Drop vuruşları (ölçü başı dizinleri), zaman sırasıyla. Analizde vuruş başına bas enerjisi
    (beat_low_db, analiz sürüm 9) yoksa boş liste."""
    low = t.get("beat_low_db")
    if not low:
        return []
    low = np.asarray(low, dtype=float)
    rms = np.asarray(t["beat_rms_db"], dtype=float)
    s, e = int(t["start_beat"]), min(int(t["end_beat"]), len(low) - 1)
    if e - s < 32:
        return []
    ref = float(np.percentile(low[s:e + 1], 75))
    rref = float(np.percentile(rms[s:e + 1], 75))
    out = []
    i = s + 8
    i += (t["downbeat"] - i) % 4
    while i + 8 <= e + 1:
        pre, post = low[i - 8:i].mean(), low[i:i + 8].mean()
        if (post - pre >= DROP_SICRAMA_DB and pre <= ref - DROP_ONCE_DB and post >= ref - DROP_SONRA_DB
                and rms[i:i + 8].mean() >= rref - DROP_SONRA_DB):
            # iki ölçülük pencere sıçramayı bir ölçü erken yakalayabilir: bir ölçülük pencereyle en dik olanı seç
            j = i
            if i + 8 <= e + 1 and _jump(low, i + 4, 4) > _jump(low, i, 4):
                j = i + 4
            out.append(j)
            i = j + PHRASE          # aynı yükselişi ikinci kez sayma
            continue
        i += 4
    return out


GECIS_TURLERI = ("otomatik", "drop", "eko")


def plan_mix(tracks: list[dict], overlap: int = 64, max_adj: float = 0.08,
             max_play_s: float | None = None, log=print, gecis_turu: str = "otomatik"):
    """Sıralanmış parçalar için geçişleri ve zaman eşlemelerini kurar.

    gecis_turu: 'otomatik' (uzun karışım; tempo/yer yoksa eko), 'eko' (her geçiş kesip efektle çıkış),
    'drop' (gelen parçanın ilk drop'u, çıkan parçanın son drop'unun yerine gelir: çıkan parça drop'undan
    hemen önce kesilir, gelen parça drop'undan girer; drop bulunamazsa 'otomatik' gibi)."""
    if gecis_turu not in GECIS_TURLERI:
        raise ValueError(f"geçiş türü {gecis_turu!r}; seçenekler: {', '.join(GECIS_TURLERI)}")
    n = len(tracks)
    beats = [np.asarray(t["beats"], dtype=float) for t in tracks]
    cins = [0] + [cue_in(t) for t in tracks[1:]]
    drops = [find_drops(t) if gecis_turu == "drop" else [] for t in tracks]
    trans: list[Transition] = []
    prev_len = 0
    for k in range(n - 1):
        A, B = tracks[k], tracks[k + 1]
        nA = len(beats[k])
        body0 = cins[k] + prev_len + MIN_BODY        # A'nın çıkışa başlayabileceği en erken vuruş
        T, L_dis, ok = clamp_tempo(A["bpm"], B["bpm"], max_adj)
        limit = nA - 1
        if max_play_s is not None:
            t_lim = beats[k][cins[k]] + max_play_s
            limit_play = int(np.searchsorted(beats[k], t_lim)) - 1
        else:
            limit_play = limit
        chosen = None
        note = ""
        if gecis_turu == "drop":
            B_e, B_s = int(B["end_beat"]), int(B["start_beat"])
            d_in = [d for d in drops[k + 1]
                    if d >= cins[k + 1] and B_e - d >= DROP_MIN_KALAN and d <= B_s + (B_e - B_s) // 2]
            if d_in:
                end_ok = min(limit, A["end_beat"] + 1, limit_play)
                # A'nın en az yarısı çalsın; A'nın son drop'u yoksa son cümle başında
                half = cins[k] + (int(A["end_beat"]) - cins[k]) // 2
                d_out = [d for d in drops[k] if max(body0, half) <= d <= end_ok]
                if d_out:
                    chosen, note = ("drop", d_out[-1], 0), "önceki parçanın drop'u yerine"
                else:
                    c = _phrase_starts(A, body0, end_ok) or _phrase_starts(A, body0, end_ok, 4)
                    if c:
                        chosen, note = ("drop", c[-1], 0), "önceki parçanın son cümle başında"
                if chosen:
                    cins[k + 1] = d_in[0]
                    T = None
            if chosen is None:
                note = "gelen parçada uygun drop yok"
                log(f"  · {A['title']} -> {B['title']}: gelen parçada uygun drop yok, olağan geçiş")
        if chosen is None and ok and gecis_turu != "eko":
            nB = len(beats[k + 1])
            room_B = (min(nB - 1, tracks[k + 1]["end_beat"] + 8) - cins[k + 1])
            for L in sorted({l for l in (overlap, 64, 48, 32, 16) if l <= overlap}, reverse=True):
                if room_B < L + MIN_BODY + (16 if k + 1 < n - 1 else 0):
                    continue
                end_ok = min(limit, A["end_beat"] + L // 2 + 4)
                for step in (PHRASE, 4):
                    c = [i for i in _phrase_starts(A, body0, end_ok - L, step)
                         if i + L <= limit and i <= limit_play]
                    if c:
                        chosen = ("karisim", c[-1], L)
                        break
                if chosen:
                    break
        if chosen is None:
            # eko çıkışı: A'nın müziği bitmeden son cümle/ölçü başında kes
            end_ok = min(limit, A["end_beat"] + 1, limit_play)
            c = _phrase_starts(A, body0, end_ok) or _phrase_starts(A, body0, end_ok, 4) or [max(body0, end_ok)]
            chosen = ("eko", min(c[-1], nA - 1), 0)
            if gecis_turu == "eko":
                why = "istenen tür"
            elif ok:
                why = "karışım için yer yok"
                log(f"  · {A['title']} -> {B['title']}: karışım için yer yok, eko ile geçiliyor")
            else:
                why = f"tempolar ±{max_adj * 100:.0f}% içinde buluşamıyor"
            note = f"{note}; {why}" if note else why
            T = None
        kind, a_out, L = chosen
        trans.append(Transition(kind, a_out, cins[k + 1], L, T, L_dis if kind == "karisim" else 0.0,
                                note=note))
        prev_len = L

    # --- çıkış zaman çizelgesi
    plans: list[TrackPlan] = []
    t_cursor = None
    for k, t in enumerate(tracks):
        b = beats[k]
        bpm = t["bpm"]
        tin = trans[k - 1] if k > 0 else None
        tout = trans[k] if k < n - 1 else None
        i0 = 0 if k == 0 else tin.b_in
        if tout is None:
            i1 = len(b) - 1
        else:
            i1 = tout.a_out + tout.length
        i1 = min(i1, len(b) - 1)
        # bölgeler
        in_len = tin.length if (tin and tin.kind == "karisim") else 0
        out_len = tout.length if (tout and tout.kind == "karisim") else 0
        T_in = tin.tempo if in_len else bpm
        T_out = tout.tempo if out_len else bpm
        bs, be = i0 + in_len, i1 - out_len
        out = np.zeros(i1 - i0 + 1)
        out[0] = b[0] if k == 0 else t_cursor
        for i in range(i0, i1):
            j = i - i0
            if i < bs:
                d = 60.0 / T_in
            elif i >= be:
                d = 60.0 / T_out
            else:
                x = (i + 0.5 - bs) / max(1, be - bs)
                Ti = T_in + (T_out - T_in) * x
                d = (b[i + 1] - b[i]) * bpm / Ti
            out[j + 1] = out[j] + d
        period0 = (b[i0 + 1] - b[i0]) if i0 + 1 < len(b) else 60.0 / bpm
        r_start = (out[1] - out[0]) / period0 if len(out) > 1 else 1.0
        if k == 0:
            src_start, r_start = 0.0, 1.0 if in_len == 0 else r_start
        else:
            src_start = max(0.0, b[i0] - PREROLL)
        if tout is None:
            src_end, r_end = t["duration"], 1.0
        else:
            src_end = b[i1]
            r_end = 1.0
        p = TrackPlan(t, b, i0, i1, src_start, src_end, out, ratio_start=r_start, ratio_end=r_end,
                      t_start_bpm=T_in, t_end_bpm=T_out)
        p.out_start = out[0] - (b[i0] - src_start) * r_start
        p.out_end = out[-1] + (src_end - b[i1]) * r_end
        plans.append(p)
        if tout is not None:
            t_cursor = p.out_time(tout.a_out)
            tout.t0 = t_cursor
            if tout.kind == "karisim":
                tout.t_swap = p.out_time(tout.a_out + tout.length // 2)
                tout.t1 = p.out_time(tout.a_out + tout.length)
            else:
                tout.t_swap = tout.t1 = t_cursor
    if plans and plans[0].out_start < 0:
        shift = -plans[0].out_start
        for p in plans:
            p.out_beats = p.out_beats + shift
            p.out_start += shift
            p.out_end += shift
        for tr in trans:
            tr.t0 += shift
            tr.t_swap += shift
            tr.t1 += shift
    return plans, trans
