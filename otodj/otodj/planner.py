"""Geçiş planı: giriş/çıkış noktaları (cümle hizalı), buluşma tempoları ve
her parça için kaynak-zaman -> çıkış-zaman eşlemesi."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .ordering import clamp_tempo

PHRASE = 32          # vuruş: 8 ölçü (Kim vd. 2020: geçiş uzunlukları 32'nin katlarında yoğunlaşır)
MIN_BODY = 16        # iki geçiş arasında en az bu kadar vuruş tek başına çalsın
PREROLL = 0.05       # gelen parçayı giriş vuruşundan biraz önce başlat (s)


@dataclass
class Transition:
    kind: str                 # 'karisim' (bas takaslı karışım) | 'eko' (eko ile çıkış)
    a_out: int                # A'da geçişin başladığı vuruş (karışım) ya da kesim vuruşu (eko)
    b_in: int                 # B'nin A'nın a_out vuruşuna denk gelen vuruşu
    length: int               # ortak vuruş sayısı (eko için 0)
    tempo: float | None       # buluşma temposu (BPM)
    discomfort: float = 0.0   # Ishizaki rahatsızlık değeri
    t0: float = 0.0           # çıkış zamanında başlangıç (s)
    t_swap: float = 0.0       # bas takası anı (s)
    t1: float = 0.0           # bitiş (s)
    lag_ms: float | None = None   # esnetme sonrası ölçülen hiza farkı (düzeltmeden sonra kalan)
    lag_fix_ms: float = 0.0       # hiza düzeltmesi: B ve sonraki parçalar bu kadar kaydırıldı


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


def plan_mix(tracks: list[dict], overlap: int = 64, max_adj: float = 0.08,
             max_play_s: float | None = None, log=print):
    """Sıralanmış parçalar için geçişleri ve zaman eşlemelerini kurar."""
    n = len(tracks)
    beats = [np.asarray(t["beats"], dtype=float) for t in tracks]
    cins = [0] + [cue_in(t) for t in tracks[1:]]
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
        if ok:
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
            if ok:
                log(f"  · {A['title']} -> {B['title']}: karışım için yer yok, eko ile geçiliyor")
            T = None
        kind, a_out, L = chosen
        trans.append(Transition(kind, a_out, cins[k + 1], L, T, L_dis if kind == "karisim" else 0.0))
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
