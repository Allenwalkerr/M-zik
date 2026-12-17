"""Komut satırı: python -m otodj miksle <klasör> -o <çıktı>"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__, analysis, audio_io, ordering, planner, render, report, stretch


def _collect(inputs):
    files = []
    for s in inputs:
        p = Path(s)
        if p.is_dir():
            files += audio_io.list_audio(p)
        elif p.suffix.lower() in (".m3u", ".m3u8", ".txt"):
            files += audio_io.read_playlist(p)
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


def _analyze(args, out_dir: Path):
    files = _collect(args.girdi)
    if not files:
        sys.exit("Ses dosyası bulunamadı. Desteklenen: " + ", ".join(sorted(audio_io.AUDIO_EXTS)))
    if not audio_io.have("ffmpeg"):
        print("Uyarı: ffmpeg yok; yalnızca WAV/FLAC/OGG gibi soundfile'ın açabildiği biçimler okunur.")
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
    plans, trans = planner.plan_mix(tracks, overlap=args.gecis, max_adj=args.maks_tempo, max_play_s=max_play)
    print("\nMiks oluşturuluyor…")
    mix, stats = render.render_mix(plans, trans, args.sr, method, target_lufs=args.hedef_lufs,
                                   ceiling_db=args.tavan)
    duration = mix.shape[1] / args.sr
    wav = out_dir / "mix.wav"
    audio_io.write_wav(wav, mix, args.sr)
    mix_name = wav.name
    if args.bicim in ("mp3", "ikisi"):
        mp3 = out_dir / "mix.mp3"
        if audio_io.wav_to_mp3(wav, mp3):
            if args.bicim == "mp3":
                wav.unlink()
                mix_name = mp3.name
        else:
            print("Uyarı: MP3 yazılamadı (ffmpeg/libmp3lame yok); WAV bırakıldı.")
    settings = {"method": method, "target_lufs": args.hedef_lufs, "ceiling_db": args.tavan,
                "overlap_beats": args.gecis, "max_adj": args.maks_tempo, "order": args.sira,
                "energy_curve": args.enerji, "sr": args.sr, "version": __version__}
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
        p.add_argument("--sr", type=int, default=44100, help="örnekleme hızı (varsayılan 44100)")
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
    pm.add_argument("--maks-tempo", type=float, default=0.08,
                    help="bir parçanın temposu en çok bu oranda değişir (varsayılan 0.08 = %%8)")
    pm.add_argument("--maks-sure", type=float, default=None,
                    help="her parça en fazla kaç dakika çalsın (yaklaşık)")
    pm.add_argument("--enerji", choices=["isinma", "yukselen", "sabit"], default="isinma",
                    help="enerji eğrisi (varsayılan isinma: düşük başla, ~%%72'de tepe)")
    pm.add_argument("--hedef-lufs", type=float, default=-14.0, help="parça başı ses yüksekliği hedefi")
    pm.add_argument("--tavan", type=float, default=-1.0, help="sınırlayıcı tavanı, dBFS")
    pm.add_argument("--bicim", choices=["wav", "mp3", "ikisi"], default="ikisi")
    pm.add_argument("--esnetme", choices=["otomatik", "rubberband", "wsola", "resample"], default="otomatik",
                    help="tempo esnetme yöntemi (otomatik: Rubber Band varsa o, yoksa WSOLA)")
    pm.set_defaults(func=cmd_miksle)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
