"""Sentetik test parçaları üretir: python tools/make_test_tracks.py <klasör> [adet]"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from otodj import synth  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "ornek_parcalar")
n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(42)
for i in range(n):
    bpm = float(np.round(rng.uniform(118, 132), 1))
    pc = int(rng.integers(12))
    mode = "minor" if i % 2 == 0 else "major"
    y, tr = synth.make_track(bpm, pc, mode, lead_in=float(rng.uniform(0, 1.5)),
                             pickup_beats=int(rng.integers(0, 4)), density=1 + i % 2, seed=i)
    name = out / f"{i + 1:02d}_{tr['key_name']}_{bpm:.1f}bpm.wav"
    sf.write(name, y.T, 44100, subtype="PCM_16")
    print(name, f"ilk vuruş {tr['first_beat']:.3f} s, ilk ölçü başı {tr['first_downbeat']:.3f} s")
