"""otodj'nin vuruş ızgarasını ve ölçü başlarını bağımsız bir izleyiciyle (beat_this) karşılaştırır.

beat_this: Foscarin, Schlüter, Widmer, "Beat this! Accurate beat tracking without DBN
postprocessing", ISMIR 2024; https://github.com/CPJKU/beat_this (MIT). otodj'nin bağımlılığı
DEĞİLDİR; ayrı bir sanal ortama kurulur (PyTorch ile birlikte ~5 GB):

    python -m venv bt_venv && bt_venv/bin/pip install torch torchaudio beat-this
    otodj analiz MUZIK_KLASORU -o CIKTI     # CIKTI/analiz.json üretir
    bt_venv/bin/python -I vurus_karsilastir.py CIKTI/analiz.json sonuc.json

İlk çalıştırmada "final0" ağırlıkları indirilir (TORCH_HOME altına).

Ölçütler (her parça için):
  F         vuruş F ölçüsü, ±70 ms tolerans (MIREX / mir_eval), ilk 5 s sayılmaz
  F_arka    otodj ızgarası yarım vuruş kaydırılınca F (yüksekse otodj arka vuruşta)
  evre      otodj - beat_this farkının dairesel ortalaması (vuruş) ve tutarlılığı (0-1)
  k, güven  beat_this ölçü başının otodj ölçü başına göre kayması (0-3 vuruş) ve o kaymanın payı
beat_this kesin doğru değildir: bölümler arasında yarım vuruş atlayabilir, sabit tempo varsaymaz.
Anlaşmazlıklar ayrıca fiziksel kanıtla incelenmelidir (bkz. bagimsiz-vurus-karsilastirmasi.md).
"""
import json
import subprocess
import sys

import numpy as np

FPS = 50             # beat_this çıktı kare hızı
TOL = 0.070
SKIP = 5.0


def decode(path, sr=44100):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-f", "f32le", "-acodec", "pcm_f32le",
           "-ac", "2", "-ar", str(sr), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


def refine(times, logits):
    """20 ms'lik kare tepesini komşu karelerle parabolik aradeğerle incelt."""
    lg = logits.astype(np.float64)
    out = []
    for t in times:
        f = int(round(t * FPS))
        if 1 <= f < len(lg) - 1:
            a, b, c = lg[f - 1], lg[f], lg[f + 1]
            den = a - 2 * b + c
            d = 0.5 * (a - c) / den if den < 0 else 0.0
            out.append((f + float(np.clip(d, -0.5, 0.5))) / FPS)
        else:
            out.append(t)
    return np.array(out)


def fmeasure(ref, est, tol=TOL):
    """Bire bir en yakın eşleme ile F ölçüsü."""
    if not len(ref) or not len(est):
        return 0.0
    used, m = set(), 0
    for r in ref:
        j = int(np.argmin(np.abs(est - r)))
        if abs(est[j] - r) <= tol and j not in used:
            used.add(j)
            m += 1
    return 0.0 if m == 0 else 2 * (m / len(est)) * (m / len(ref)) / (m / len(est) + m / len(ref))


def window(x, lo, hi):
    x = np.asarray(x, dtype=np.float64)
    return x[(x >= lo) & (x <= hi)]


def main():
    import torch
    from beat_this.inference import Audio2Frames
    from beat_this.model.postprocessor import Postprocessor

    tracks = json.load(open(sys.argv[1], encoding="utf-8"))["tracks"]
    a2f = Audio2Frames(checkpoint_path="final0", device="cuda" if torch.cuda.is_available() else "cpu")
    post = Postprocessor(type="minimal", fps=FPS)
    rows = []
    print(f"{'parça':28s} {'BPM otodj/bt':>15s} {'F':>6s} {'F_arka':>7s} {'evre':>7s} {'tutarl':>6s}  k güven")
    for t in tracks.values():
        y = decode(t["path"])
        with torch.no_grad():
            bl, dl = a2f(y, 44100)
        bt, db = post(bl, dl)
        bt = refine(np.asarray(bt), bl.float().cpu().numpy())
        db = refine(np.asarray(db), dl.float().cpu().numpy())
        ob = np.asarray(t["beats"], dtype=np.float64)
        P = 60.0 / t["bpm"]
        lo, hi = SKIP, min(ob[-1], bt[-1] if len(bt) else 0.0) + 0.035
        R, E = window(bt, lo, hi), window(ob, lo, hi)
        d = np.array([(x - bt[np.argmin(np.abs(bt - x))]) / P for x in E]) if len(bt) else np.zeros(0)
        z = np.mean(np.exp(2j * np.pi * d)) if len(d) else 0j
        ks = [(int(np.argmin(np.abs(ob - x))) - t["downbeat"]) % 4 for x in db if ob[0] <= x <= ob[-1]]
        bc = np.bincount(ks, minlength=4)
        row = {
            "title": t["title"], "bpm_otodj": round(t["bpm"], 3),
            "bpm_bt": round(60.0 / float(np.median(np.diff(bt))), 3) if len(bt) > 2 else None,
            "F": round(fmeasure(R, E), 3), "F_arka": round(fmeasure(R, E + P / 2), 3),
            "evre": round(float(np.angle(z) / (2 * np.pi)), 3), "tutarlilik": round(float(abs(z)), 3),
            "olcu_k": int(bc.argmax()), "olcu_guven": round(float(bc.max() / max(1, bc.sum())), 2),
            "offbeat_rule": t.get("offbeat_rule"), "downbeat_rule": t.get("downbeat_rule"),
        }
        rows.append(row)
        print(f"{t['title'][:28]:28s} {row['bpm_otodj']:7.2f}/{row['bpm_bt'] or 0:7.2f} {row['F']:6.3f} "
              f"{row['F_arka']:7.3f} {row['evre']:+7.3f} {row['tutarlilik']:6.2f}  {row['olcu_k']} "
              f"{row['olcu_guven']:.2f}", flush=True)
    json.dump(rows, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
