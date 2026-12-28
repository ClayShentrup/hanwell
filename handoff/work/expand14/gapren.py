"""Renders of the four whole recordings for the damped-gap tests, float32, in gapr/ (kept while the study lasts).   python gapren.py CLI14 CLI131"""
import sys, os, numpy as np, soundfile as sf, subprocess, tempfile; C14, C131 = sys.argv[1:3]
E = os.path.expanduser("~/hanwell-work/expand14/"); G = E + "gapr/"; FS = 48000; REC = ["the-puzzle-remains-lead", "shape-of-the-almost-rhythm", "shape-of-the-almost-chorus-lead", "red-rocks-riff"]
from scipy.signal import butter, sosfiltfilt
xs = []
for r in REC:
    o = G + r + ".wav"
    if not os.path.exists(o): subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", os.path.expanduser(f"~/hanwell-work/../hanwell-work/recordings/{r}.wav"), "-ac", "1", "-ar", "48000", "-c:a", "pcm_f32le", o], check=True)
    xs.append(sf.read(o)[0])
x = np.concatenate([np.r_[q, np.zeros(FS)] for q in xs]); np.save(G + "x.npy", x.astype(np.float32)); np.save(G + "starts.npy", np.cumsum([0] + [len(q) + FS for q in xs]))
flat = sosfiltfilt(butter(2, 80, "hp", fs=FS, output="sos"), x); sf.write(G + "x.wav", x.astype(np.float32), FS, subtype="FLOAT"); sf.write(G + "xflat.wav", flat.astype(np.float32), FS, subtype="FLOAT")
sys.argv = ["x", C14, "none"]; exec(open(E + "dipdef.py").read().split("def lev(")[0].split('N_ = M * h')[0].split("sys.argv[1:3]")[0] + "sys.argv[1:3]") if False else None
src = open(E + "chopcmp.py").read().split("C = {n: fr(")[0]; sys.argv = ["x"]; X_, x = x, None; exec(src); x = X_; import json; amps["1.4"] = type(amp)(SPEC, cli=C14); mp = json.load(open(E + "match2.json"))
def put(tag, n, k, sig, cab=False):
    p = G + tag + ".npy"
    if os.path.exists(p): return
    y = np.asarray(amps[n].render(sig, k, cab=cab))[:len(sig)]; y = y[:, 0] if y.ndim > 1 else y; np.save(p, y.astype(np.float32)); print(tag, flush=True)
g = 9.6151; K = dict(HIS, gain=g, sag=0, master=10)
for c in (10, 7, 4, 1, 0): put(f"14_c{c}", "1.4", dict(K, clip=c), x)
for c in (10, 7): put(f"14flat_c{c}", "1.4", dict(K, clip=c), flat)
for c in (10, 7): put(f"14cab_c{c}", "1.4", dict(K, clip=c), x, True)
for c3 in sorted({mp["9.6151"][str(c)] for c in (0, 1, 4)} | {9.0}): put(f"131_c{c3:g}", "1.3.1", dict(K, clip=c3), x)
print("gapren done")
