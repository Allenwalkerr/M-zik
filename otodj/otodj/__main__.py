"""Komut satırı: python -m otodj miksle <klasör> -o <çıktı>"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__, analysis, audio_io, ordering, planner, render, report, stretch


def _collect(inputs, out_dir: Path | None = None):
    files = []
    for s in inputs:
        p = Path(s)
        if p.is_dir():
            files += audio_io.list_audio(p, exclude=(out_dir,) if out_dir else ())
        elif p.suffix.lower() in (".m3u", ".m3u8", ".txt") and p.is_file():
            for f in audio_io.read_playlist(p):
                if f.is_file():
                    files.append(f)
                else:
                    print(f"! listede var ama bulunamadı: {f}", file=sys.stderr)
        elif p.is_file():
            files.append(p)
        else:
            print(f"! bulunamadı: {s}", file=sys.stderr)
    seen, out = set(), []
    for f in files:
        r = f.resolve()
        if r not in seen and r.exists():
            seen.add(r)
            out.append(r)
    return out


MIN_TRACK_S = 30.0   # bundan kısa dosyalar (ses efekti, kesit) miksi bozar: 6 s'lik bir kesit 2 s çalıyordu


def drop_short(tracks, errs):
    """Miks için çok kısa parçaları çıkarır, nedenini errs'e yazar."""
    keep = []
    for t in tracks:
        if t["duration"] < MIN_TRACK_S:
            errs[t["path"]] = f"çok kısa ({t['duration']:.0f} s < {MIN_TRACK_S:.0f} s), miksten çıkarıldı"
        else:
            keep.append(t)
    return keep


def _formats(text: str) -> list[str]:
    """--bicim değeri: virgülle ayrılmış wav, flac, mp3, opus (eski 'ikisi' = wav,mp3)."""
    text = text.strip().lower()
    if text == "ikisi":
        return ["wav", "mp3"]
    parts = list(dict.fromkeys(p.strip() for p in text.split(",") if p.strip()))
    bad = [p for p in parts if p not in audio_io.OUTPUT_FORMATS]
    if not parts or bad:
        raise argparse.ArgumentTypeError(
            f"geçersiz biçim: {', '.join(bad) or text!r}; seçenekler: {', '.join(audio_io.OUTPUT_FORMATS)} "
            "(virgülle birden çok, ör. flac,mp3,opus)")
    return parts


def _opus_kbps(text: str) -> int:
    v = int(text)
    if not 6 <= v <= 510:   # libopus: stereo için 6-510 kbps
        raise argparse.ArgumentTypeError(f"Opus bit hızı 6-510 kbps arasında olmalı (verilen {v})")
    return v


def _sr(text: str) -> int:
    v = int(text)
    if not 8000 <= v <= 192000:
        raise argparse.ArgumentTypeError(f"örnekleme hızı 8000-192000 Hz arasında olmalı (verilen {v})")
    return v


def pick_rate(files, requested: int | None) -> int:
    """--sr verilmemişse kaynakların çoğunluğunun ailesini seç (44,1 kHz ailesi ya da 48 kHz ailesi):
    böylece çoğu dosya yüklenirken yeniden örneklenmez."""
    if requested:
        return requested
    fam = {44100: 0, 48000: 0}
    for f in files:
        r = audio_io.probe_rate(f)
        if r and r % 8000 == 0:
            fam[48000] += 1
        elif r:
            fam[44100] += 1
    return 48000 if fam[48000] > fam[44100] else 44100


def _analyze(args, out_dir: Path):
    files = _collect(args.girdi, out_dir)
    if not files:
        sys.exit("Ses dosyası bulunamadı. Desteklenen: " + ", ".join(sorted(audio_io.AUDIO_EXTS)))
    if not audio_io.have("ffmpeg"):
        print("Uyarı: ffmpeg yok; yalnızca WAV/FLAC/OGG gibi soundfile'ın açabildiği biçimler okunur.")
    args.sr = pick_rate(files, args.sr)
    out_dir.mkdir(parents=True, exist_ok=True)
    res, errs = analysis.analyze_many(files, out_dir / "analiz.json", sr=args.sr,
                                      bpm_range=tuple(args.bpm_aralik), workers=args.isci)
    tracks = [res[str(f)] for f in files if str(f) in res]
    return tracks, errs


def cmd_analiz(args):
    out_dir = Path(args.cikti)
    tracks, _ = _analyze(args, out_dir)
    en = ordering.energy_scores(tracks)
    print(f"\n{'BPM':>7} {'Ton':<10} {'Güven':>5} {'Enerji':>6} {'LUFS':>6} {'Izgara':<9} Parça")
    for t, e in zip(tracks, en):
        print(f"{t['bpm']:7.2f} {t['key'] + ' (' + t['camelot'] + ')':<10} {t['key_conf']:5.2f} {e:6.1f} "
              f"{t['lufs']:6.1f} {t['grid']:<9} {t['title']}")
    print(f"\nAyrıntılar: {out_dir / 'analiz.json'}")


def cmd_miksle(args):
    t_start = time.time()
    out_dir = Path(args.cikti)
    method = stretch.pick_method(args.esnetme)
    tracks, errs = _analyze(args, out_dir)
    tracks = drop_short(tracks, errs)
    if len(tracks) < 2:
        sys.exit("Miks için en az 2 çözümlenebilir parça gerekir.")
    energies = ordering.energy_scores(tracks)
    if args.sira == "otomatik":
        order, cost = ordering.order_tracks(tracks, energies, max_adj=args.maks_tempo, curve=args.enerji)
        print(f"\nSıra (ışın araması, maliyet {cost:.2f}):")
    else:
        order = list(range(len(tracks)))
        print("\nSıra (verildiği gibi):")
    tracks = [tracks[i] for i in order]
    energies = [energies[i] for i in order]
    for k, t in enumerate(tracks):
        print(f"  {k + 1:>2}. {t['bpm']:6.1f} BPM  {t['camelot']:>3}  E{energies[k]:4.1f}  {t['title']}")
    max_play = args.maks_sure * 60 if args.maks_sure else None
    plans, trans = planner.plan_mix(tracks, overlap=args.gecis, max_adj=args.maks_tempo, max_play_s=max_play,
                                    gecis_turu=args.gecis_turu)
    fx = {"kuyruk": args.kuyruk, "eko_gecikme": render.EKO_GECIKMELERI[args.eko_gecikme],
          "kesme": render.KESME_KESIRLERI[args.kesme], "ara": args.ara}
    print("\nMiks oluşturuluyor…")
    mix, stats = render.render_mix(plans, trans, args.sr, method, target_lufs=args.hedef_lufs,
                                   ceiling_db=args.tavan, fx=fx)
    duration = mix.shape[1] / args.sr
    wav = out_dir / "mix.wav"
    audio_io.write_wav(wav, mix, args.sr)
    del mix
    written = ["mix.wav"] if "wav" in args.bicim else []
    enc_info = {}
    todo = [f for f in args.bicim if f != "wav"]
    if todo:
        from concurrent.futures import ThreadPoolExecutor
        print("Kodlanıyor: " + ", ".join(todo) + " (kayıplılarda çözülmüş gerçek tepe denetlenir)…")

        def job(fmt):
            out = out_dir / f"mix.{fmt}"
            kbps = args.opus_kbps if fmt == "opus" else None
            return fmt, out, audio_io.encode_checked(wav, out, fmt, args.sr, args.tavan, kbps=kbps,
                                                     title="OTODJ miks")

        with ThreadPoolExecutor(max_workers=min(3, len(todo))) as ex:
            for fmt, out, info in ex.map(job, todo):
                if info is None:
                    print(f"Uyarı: {fmt.upper()} yazılamadı" + ("" if audio_io.have("ffmpeg") else " (ffmpeg yok)") + ".")
                    continue
                written.append(out.name)
                enc_info[out.name] = info
    stats["encodes"] = enc_info
    if "wav" not in args.bicim:
        if written:
            wav.unlink()
        else:
            written = ["mix.wav"]
            print("Uyarı: istenen biçimlerin hiçbiri yazılamadı; WAV bırakıldı.")
    # CUE dosyası listedeki ilk başarılı biçimi gösterir
    order = [f"mix.{f}" for f in args.bicim]
    mix_name = sorted(written, key=lambda n: order.index(n) if n in order else 99)[0]
    stats["outputs"] = written
    settings = {"method": method, "target_lufs": args.hedef_lufs, "ceiling_db": args.tavan,
                "overlap_beats": args.gecis, "max_adj": args.maks_tempo, "order": args.sira,
                "energy_curve": args.enerji, "sr": args.sr, "formats": args.bicim,
                "opus_kbps": args.opus_kbps if "opus" in args.bicim else None, "version": __version__,
                "transition_type": args.gecis_turu, "tail": args.kuyruk, "echo_delay": args.eko_gecikme,
                "gate": args.kesme, "gap_beats": args.ara}
    text = report.write_reports(out_dir, mix_name, plans, trans, energies, duration, settings, stats)
    print("\n" + text)
    if errs:
        print("Atlanan dosyalar:")
        for p, e in errs.items():
            print(f"  {Path(p).name}: {e}")
    print(f"Bitti ({time.time() - t_start:.0f} s). Çıktılar: {out_dir}/")


def build_parser():
    ap = argparse.ArgumentParser(prog="otodj", description="Otomatik DJ: müzik klasöründen kesintisiz, "
                                 "vuruşu eşlenmiş bir miks üretir.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="komut", required=True)

    def common(p):
        p.add_argument("girdi", nargs="+", help="klasör(ler), ses dosyaları ya da .m3u/.txt çalma listesi")
        p.add_argument("-o", "--cikti", default="otodj_cikti", help="çıktı klasörü (varsayılan: otodj_cikti)")
        p.add_argument("--bpm-aralik", nargs=2, type=float, default=[80.0, 160.0], metavar=("ALT", "UST"),
                       help="BPM bu aralığa katlanır (yarım/çift tempo); varsayılan 80 160")
        p.add_argument("--sr", type=_sr, default=None,
                       help="işleme/çıktı örnekleme hızı; verilmezse kaynakların çoğunluğuna göre 44100 ya da 48000")
        p.add_argument("--isci", type=int, default=None, help="paralel analiz işlemi sayısı")

    pa = sub.add_parser("analiz", help="yalnızca analiz: BPM, ton, enerji, ses yüksekliği")
    common(pa)
    pa.set_defaults(func=cmd_analiz)

    pm = sub.add_parser("miksle", help="analiz + sıralama + miks")
    common(pm)
    pm.add_argument("--sira", choices=["otomatik", "verilen"], default="otomatik",
                    help="otomatik: uyuma göre sırala; verilen: dosya/liste sırası")
    pm.add_argument("--gecis", type=int, default=64, choices=[16, 32, 48, 64, 96, 128],
                    help="geçiş uzunluğu, vuruş (varsayılan 64 = 16 ölçü)")
    pm.add_argument("--gecis-turu", choices=list(planner.GECIS_TURLERI), default="otomatik",
                    help="otomatik: uzun bas takaslı karışım, tempo/yer yoksa eko çıkışı; "
                         "drop: gelen parça drop'undan girer, çıkan parça drop'undan (yoksa son cümlesinden) "
                         "hemen önce kesilir (drop bulunamazsa otomatik); eko: her geçiş kesip efektle çıkış")
    pm.add_argument("--kuyruk", choices=list(render.KUYRUKLAR), default="otomatik",
                    help="kesip çıkışta boşluğu dolduran efekt (otomatik: eko çıkışında eko, drop geçişinde reverb)")
    pm.add_argument("--eko-gecikme", choices=list(render.EKO_GECIKMELERI), default="1",
                    help="eko gecikmesi, vuruş: 1, 3/4 (tekrarlar vuruş aralarına düşer) ya da 1/2 (varsayılan 1)")
    pm.add_argument("--kesme", choices=list(render.KESME_KESIRLERI), default="yok",
                    help="kesmeden önceki son ölçüde ritmik kesme efekti: her 1/2 ya da 1/4 vuruşta ses "
                         "kapanıp açılır (varsayılan yok)")
    pm.add_argument("--ara", type=int, choices=[1, 2, 4], default=1,
                    help="drop geçişinde boşluk, vuruş (1 = bir vuruş, 4 = bir ölçü; varsayılan 1)")
    pm.add_argument("--maks-tempo", type=float, default=0.08,
                    help="bir parçanın temposu en çok bu oranda değişir (varsayılan 0.08 = %%8)")
    pm.add_argument("--maks-sure", type=float, default=None,
                    help="her parça en fazla kaç dakika çalsın (yaklaşık)")
    pm.add_argument("--enerji", choices=["isinma", "yukselen", "sabit"], default="isinma",
                    help="enerji eğrisi (varsayılan isinma: düşük başla, ~%%72'de tepe)")
    pm.add_argument("--hedef-lufs", type=float, default=-14.0, help="parça başı ses yüksekliği hedefi")
    pm.add_argument("--tavan", type=float, default=-1.0, help="sınırlayıcı tavanı, dBFS")
    pm.add_argument("--bicim", type=_formats, default="flac,mp3",
                    help="çıktı biçim(ler)i, virgülle: wav, flac, mp3, opus (varsayılan flac,mp3: "
                         "kayıpsız ana kopya + her yerde çalan MP3 320). 'ikisi' = wav,mp3")
    pm.add_argument("--opus-kbps", type=_opus_kbps, default=160,
                    help="Opus bit hızı, kbps (varsayılan 160; VBR)")
    pm.add_argument("--esnetme", choices=["otomatik", "rubberband", "wsola", "resample"], default="otomatik",
                    help="tempo esnetme yöntemi (otomatik: Rubber Band varsa o, yoksa WSOLA)")
    pm.set_defaults(func=cmd_miksle)
    return ap


def _guvenli_cikis():
    """Windows'ta çıktı dosyaya ya da boruya yönlendirilince Python sistem kod sayfasını (ör. cp1254)
    kullanır; ✓, →, ↳ gibi imler orada yoktur ve print UnicodeEncodeError ile programı durdurur.
    Kodlanamayan im '?' olarak yazılsın."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):     # yeniden yapılandırılamayan akış (ör. test yakalayıcısı)
            pass


def main(argv=None):
    _guvenli_cikis()
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
