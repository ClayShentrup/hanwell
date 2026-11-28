"""Render docs/samples from docs/samples/permutations.txt: the puzzle-remains lead DI through hanwell_cli, then -18 LUFS with a
transparent peak limiter (-1.5 dBFS ceiling, no other compression, so the amp's own dynamics are what you hear), and Opus (128 kbps
VBR) encoded straight from the float WAV. Needs numpy, scipy, soundfile, pyloudnorm and ffmpeg; the DI lives in work/src (not in
the repo).

permutations.txt lines are  name|key=value ...  with an optional third field  |group=NAME. Samples in a group share one gain, the
one that puts the group's first sample at -18 LUFS, so a knob that changes level (Sag) is heard doing it. Each grouped sample's
intended offset from -18 is written to docs/samples/levels.json, which tools/check_samples.py reads."""
import numpy as np, soundfile as sf, pyloudnorm as pl, subprocess, os, json
from scipy.ndimage import minimum_filter1d
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = f"{R}/work"
CLI = next(p for p in (f"{R}/tools/hanwell_cli", f"{R}/build/hanwell_cli") if os.path.exists(p))

def limit(y, sr, ceil_db=-1.5, look=0.003, rel=0.05):   # lookahead peak limiter: gain = min over the window of ceiling/|x|, smoothed
    ceil = 10 ** (ceil_db / 20); a = np.abs(y).max(1); need = np.minimum(1, ceil / np.maximum(a, 1e-12))
    g = minimum_filter1d(need, size=2 * int(look * sr) + 1); k = np.exp(-1 / (rel * sr)); s = 1.0; out = np.empty_like(g)
    for i in range(len(g)):
        s = g[i] if g[i] < s else k * s + (1 - k) * g[i]; out[i] = s
    return y * out[:, None]

lines = [l.rstrip("\n").split("|") for l in open(f"{R}/docs/samples/permutations.txt") if l.strip()]
lp = f"{R}/docs/samples/levels.json"; levels = {}; gain = {}
for f in lines:
    name, args = f[0], f[1]; grp = f[2][6:] if len(f) > 2 and f[2].startswith("group=") else None
    subprocess.run([CLI, f"{W}/src/puzzle_lead_cut.wav", f"{W}/s.wav"] + args.split(), check=True)
    y, sr = sf.read(f"{W}/s.wav"); meter = pl.Meter(sr)
    env = np.abs(y).max(1); last = np.where(env > 10 ** (-66 / 20) * env.max())[0][-1]; y = y[:last + int(0.3 * sr)]
    L = meter.integrated_loudness(y); g = -18 - L if grp is None else gain.setdefault(grp, -18 - L)
    y = limit(y * 10 ** (g / 20), sr); Lf = meter.integrated_loudness(y)
    if grp: levels[name.split()[0]] = round(Lf + 18, 1)
    sf.write(f"{W}/u.wav", y.astype(np.float32), sr, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{W}/u.wav", "-c:a", "libopus", "-b:a", "128k", "-vbr", "on", "-compression_level", "10", "-application", "audio", f"{R}/docs/samples/{name}.opus"], check=True)
    print(f"{name}: {Lf:.1f} LUFS" + (f" (group {grp})" if grp else ""))
json.dump(dict(sorted(levels.items())), open(lp, "w"), indent=1)
