"""Render docs/samples from docs/samples/permutations.txt: the puzzle-remains lead DI through hanwell_cli, light compression,
-18 LUFS, Opus (128 kbps VBR, encoded straight from the float WAV). Needs numpy, soundfile, pyloudnorm and ffmpeg; the DI lives in work/src (not in the repo)."""
import numpy as np, soundfile as sf, pyloudnorm as pl, subprocess, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = f"{R}/work"
def comp(y, sr, thr_db, ratio=2.5, att=0.008, rel=0.18):
    a, r = np.exp(-1 / (att * sr)), np.exp(-1 / (rel * sr)); env = 0; g = np.empty(len(y)); p2 = (y ** 2).mean(1)
    for i in range(len(y)):
        c = a if p2[i] > env else r; env = c * env + (1 - c) * p2[i]
        over = 10 * np.log10(env + 1e-12) - thr_db
        g[i] = -(0 if over < -3 else ((over + 3) ** 2 / 12 * (1 - 1 / ratio) if over < 3 else over * (1 - 1 / ratio)))
    return y * 10 ** (g[:, None] / 20), g.min()
for line in open(f"{R}/docs/samples/permutations.txt"):
    name, args = line.rstrip("\n").split("|")
    subprocess.run([f"{R}/tools/hanwell_cli", f"{W}/src/puzzle_lead_cut.wav", f"{W}/s.wav"] + args.split(), check=True)
    y, sr = sf.read(f"{W}/s.wav")
    env = np.abs(y).max(1); last = np.where(env > 10 ** (-66 / 20) * env.max())[0][-1]; y = y[:last + int(0.3 * sr)]
    rms = 10 * np.log10(np.mean(y ** 2)); y, gr = comp(y, sr, rms + 6)
    y *= 10 ** ((-18 - pl.Meter(sr).integrated_loudness(y)) / 20)
    if np.abs(y).max() > 0.89: y *= 0.89 / np.abs(y).max()
    sf.write(f"{W}/u.wav", y.astype(np.float32), sr, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{W}/u.wav", "-c:a", "libopus", "-b:a", "128k", "-vbr", "on", "-compression_level", "10", "-application", "audio", f"{R}/docs/samples/{name}.opus"], check=True)
    print(name)
