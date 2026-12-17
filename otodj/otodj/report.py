"""Çalma listesi (tracklist), CUE dosyası ve plan JSON'u."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path


def fmt_time(s: float) -> str:
    s = max(0.0, s)
    h, rem = divmod(int(round(s)), 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def _cue_time(s: float) -> str:
    frames = int(round(max(0.0, s) * 75))
    m, rem = divmod(frames, 75 * 60)
    sec, fr = divmod(rem, 75)
    return f"{m:02d}:{sec:02d}:{fr:02d}"


def _label(t: dict) -> str:
    return f"{t['artist']} - {t['title']}" if t.get("artist") else t["title"]


def _beat_frac(x: float) -> str:
    return {1.0: "1", 0.75: "3/4", 0.5: "1/2", 0.25: "1/4"}.get(round(x, 4), f"{x:g}")


def fx_text(fx: dict) -> str:
    """Kesip çıkış efektlerinin okunur özeti, ör. 'eko 3/4 vuruş + reverb, son ölçüde 1/2 kesme'."""
    kuyruk = fx.get("kuyruk", "eko")
    parts = []
    if "eko" in kuyruk:
        parts.append(f"eko {_beat_frac(fx.get('eko_gecikme', 1.0))} vuruş")
    if "reverb" in kuyruk:
        parts.append("reverb")
    txt = " + ".join(parts) or "efektsiz"
    if fx.get("kesme"):
        txt += f", son ölçüde {_beat_frac(fx['kesme'])} kesme"
    return txt


def next_plan_src(plans, k: int) -> float:
    """k. geçişte gelen parçanın kaynakta girdiği an (ilk kullanılan vuruş)."""
    p = plans[k + 1]
    return float(p.beats[p.i0])


def track_starts(plans, trans):
    """Her parçanın setteki başlangıcı: gelen parçanın girmeye başladığı an
    (Kim vd. 2020'de insanların %52'si sınırı bu 'cue-in' noktasına koymuş)."""
    return [0.0] + [tr.t0 for tr in trans]


def write_reports(out_dir: Path, mix_name: str, plans, trans, energies, duration: float, settings: dict,
                  stats: dict):
    out_dir = Path(out_dir)
    starts = track_starts(plans, trans)
    lines = [
        f"OTODJ miks — {date.today().isoformat()}",
        f"Toplam süre: {fmt_time(duration)} | {len(plans)} parça | hedef {settings['target_lufs']} LUFS | "
        f"esnetme: {settings['method']}",
        "",
        f"{'#':>2}  {'Başlangıç':>9}  {'BPM (özgün → geçişte)':<22} {'Ton':<10} {'Enerji':>6}  Parça",
    ]
    for k, p in enumerate(plans):
        t = p.track
        bpm_txt = f"{t['bpm']:.1f}"
        if k < len(trans) and trans[k].kind == "karisim":
            bpm_txt += f" → {trans[k].tempo:.1f}"
        key = f"{t['key']} ({t['camelot']})"
        lines.append(f"{k + 1:>2}  {fmt_time(starts[k]):>9}  {bpm_txt:<22} {key:<10} {energies[k]:>6.1f}  {_label(t)}")
        if k < len(trans):
            tr = trans[k]
            if tr.kind == "karisim":
                lag = f", ölçülen hiza farkı {tr.lag_ms:+.1f} ms" if tr.lag_ms is not None else ""
                if tr.lag_fix_ms:
                    lag = (f", ölçülen hiza farkı {-tr.lag_fix_ms:+.1f} ms düzeltildi"
                           + (f" (kalan {tr.lag_ms:+.1f} ms)" if tr.lag_ms is not None else ""))
                lines.append(f"{'':>15}↳ geçiş: karışım {tr.length} vuruş ({tr.length // 4} ölçü), "
                             f"{fmt_time(tr.t0)}–{fmt_time(tr.t1)}, bas takası {fmt_time(tr.t_swap)}, "
                             f"rahatsızlık L={tr.discomfort:.3f}{lag}"
                             + (f"; {tr.note}" if tr.note else ""))
            elif tr.kind == "drop":
                b = next_plan_src(plans, k)
                lines.append(f"{'':>15}↳ geçiş: drop'a geçiş {fmt_time(tr.t0)}: önceki parça {tr.fx.get('ara', 1)} "
                             f"vuruş önce kesildi ({fx_text(tr.fx)}; {tr.note}), gelen parça drop'undan girdi "
                             f"(kaynakta {fmt_time(b)})")
            else:
                why = f"; {tr.note}" if tr.note else ""
                lines.append(f"{'':>15}↳ geçiş: kesip çıkış {fmt_time(tr.t0)} ({fx_text(tr.fx)}{why})")
    tp = stats.get("true_peak_db")
    tp_txt = f", çıkış gerçek tepesi {tp:.2f} dBTP" if tp is not None else ""
    lines += ["", f"Sınırlayıcı öncesi tepe: {stats.get('pre_limiter_peak_db', 0):.1f} dBFS, "
                  f"tavan {settings['ceiling_db']} dBTP{tp_txt}"]
    if stats.get("outputs"):
        parts = []
        for name in stats["outputs"]:
            info = (stats.get("encodes") or {}).get(name)
            if info and not name.endswith((".flac", ".wav")):
                g = f", kodlamadan önce {info['gain_db']:.2f} dB kısıldı" if info["gain_db"] else ""
                parts.append(f"{name} (çözülünce {info['true_peak_db']:.2f} dBTP{g})")
            else:
                parts.append(name)
        lines.append("Dosyalar: " + ", ".join(parts))
    (out_dir / "tracklist.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    ftype = "MP3" if mix_name.lower().endswith(".mp3") else "WAVE"
    cue = [f'TITLE "OTODJ miks {date.today().isoformat()}"', f'FILE "{mix_name}" {ftype}']
    for k, p in enumerate(plans):
        t = p.track
        cue += [f"  TRACK {k + 1:02d} AUDIO",
                f'    TITLE "{t["title"].replace(chr(34), chr(39))}"',
                f'    PERFORMER "{(t.get("artist") or "").replace(chr(34), chr(39))}"',
                f"    INDEX 01 {_cue_time(starts[k])}"]
    (out_dir / "mix.cue").write_text("\n".join(cue) + "\n", encoding="utf-8")

    plan = {
        "settings": settings,
        "duration_s": duration,
        "stats": {k: v for k, v in stats.items()},
        "tracks": [{
            "path": p.track["path"], "title": p.track["title"], "artist": p.track.get("artist", ""),
            "bpm": p.track["bpm"], "key": p.track["key"], "camelot": p.track["camelot"],
            "key_conf": p.track["key_conf"], "energy": energies[k], "lufs": p.track["lufs"],
            "start_s": starts[k], "src_start": p.src_start, "src_end": p.src_end,
            "out_start": p.out_start, "out_end": p.out_end,
            "first_beat": p.i0, "last_beat": p.i1,
        } for k, p in enumerate(plans)],
        "transitions": [{
            "kind": tr.kind, "a_out_beat": tr.a_out, "b_in_beat": tr.b_in, "length_beats": tr.length,
            "tempo": tr.tempo, "discomfort": tr.discomfort, "t0": tr.t0, "t_swap": tr.t_swap, "t1": tr.t1,
            "lag_ms": tr.lag_ms, "lag_fix_ms": tr.lag_fix_ms, "note": tr.note, "fx": tr.fx,
        } for tr in trans],
    }
    (out_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return "\n".join(lines)
