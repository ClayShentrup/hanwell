"""Find the Hanwell settings closest to a reference capture: first Gain/Master by the distortion and compression
(1.3: Sag 1.2 on the 1.3 law is 1.2's Sag 3, 1.05 ohms; Middle and Bass on their 1.3 laws)
curve (stepped sines), then the tone knobs by the long-term spectrum of the same guitar DI."""
import numpy as np, soundfile as sf, subprocess, sys, itertools, json, os, re
from scipy.signal import welch
H = os.path.expanduser("~/hanwell"); CLI = os.environ.get("HANWELL_CLI", f"{H}/build/hanwell_cli"); W = f"{H}/work"
levels = [-36, -30, -24, -18, -12, -6]
def ref_curve(tag):
    y, fs = sf.read(f"{W}/refs/ref_{tag}.wav"); st = y.mean(1)[50 * fs:]; out = []
    for i, db in enumerate(levels):
        t0 = 0.5 + i * 2.0; s = st[int((t0 + 0.4) * fs):int((t0 + 1.4) * fs)]
        S = np.abs(np.fft.rfft(s * np.hanning(len(s)))); f = np.fft.rfftfreq(len(s), 1 / fs)
        h = [S[np.argmin(abs(f - 220 * k)) - 3:np.argmin(abs(f - 220 * k)) + 4].max() for k in range(1, 16)]
        out.append((20 * np.log10(h[0]) - db, 100 * np.sqrt(sum(x ** 2 for x in h[1:])) / h[0]))
    g0 = out[0][0]; return [(g - g0, t) for g, t in out]
def hw_curve(args):
    o = subprocess.run([CLI, "--probe"] + args, capture_output=True, text=True).stdout
    return [(float(c), float(t)) for c, t in re.findall(r"c\s*([+-]?[\d.]+) thd\s*([\d.]+)%", o)]
def dist(a, b):   # log-THD and compression differences
    return sum((np.log10(x[1] + 0.05) - np.log10(y[1] + 0.05)) ** 2 * 4 + ((x[0] - y[0]) / 6) ** 2 for x, y in zip(a, b))
fc = 80 * 2 ** (np.arange(0, 7.2, 1 / 3))
def spec(x, sr):
    f, p = welch(x, sr, nperseg=8192)
    v = np.array([10 * np.log10(p[(f >= c * 2 ** -(1/6)) & (f < c * 2 ** (1/6))].mean()) for c in fc]); return v - v[(fc > 400) & (fc < 2500)].mean()
def ref_spec(tag):
    y, sr = sf.read(f"{W}/refs/ref_{tag}.wav"); return spec(y.mean(1)[:int(42 * sr)], sr)
def hw_spec(args):
    o = f"{W}/m_{os.getpid()}.wav"; subprocess.run([CLI, f"{W}/src/puzzle_lead_cut.wav", o] + args, check=True)
    y, sr = sf.read(o); os.remove(o); return spec(y.mean(1)[:int(42 * sr)], sr)
tag = sys.argv[1]
R = ref_curve(tag); best = None
for g, m in itertools.product(np.arange(1, 10.01, 0.5), [3, 4, 5, 6, 7, 8, 9]):
    a = [f"gain={g}", f"master={m}", "feedback=5", "sag=1.2"]
    d = dist(hw_curve(a), R)
    if best is None or d < best[0]: best = (d, g, m)
d, g, m = best
print(tag, "ref curve:", " ".join(f"{c:+.0f}/{t:.1f}%" for c, t in R))
print(tag, f"best gain {g} master {m} (distance {d:.2f}):", " ".join(f"{c:+.0f}/{t:.1f}%" for c, t in hw_curve([f"gain={g}", f"master={m}", "feedback=5", "sag=1.2"])), flush=True)
if "--curve-only" in sys.argv:   # Gain/Master only; match_tone.py finds the tone knobs afterwards
    json.dump({"tag": tag, "gain": float(g), "master": int(m), "curve_dist": float(d)}, open(f"{W}/match_{tag}.json", "w")); sys.exit()
RS = ref_spec(tag); bt = None
for tr, mi, ba, pr in itertools.product([3, 5, 7, 9], [3, 5, 7, 9], [3, 5, 7], [2, 5, 8]):
    a = [f"gain={g}", f"master={m}", "feedback=5", "sag=1.2", f"treble={tr}", f"middle={mi}", f"bass={ba}", f"presence={pr}"]
    s = hw_spec(a); e = s - RS; w = (fc > 90) & (fc < 9000)
    r = np.sqrt(np.mean((e[w] - e[w].mean()) ** 2))
    if bt is None or r < bt[0]: bt = (r, tr, mi, ba, pr, e)
r, tr, mi, ba, pr, e = bt
print(tag, f"best tone treble {tr} middle {mi} bass {ba} presence {pr}: spectrum rms error {r:.2f} dB")
print("  residual (hanwell - ref) by 1/3 oct:", " ".join(f"{c:.0f}:{v - e[(fc>90)&(fc<9000)].mean():+.1f}" for c, v in zip(fc[::2], e[::2])))
json.dump({"tag": tag, "gain": g, "master": m, "treble": tr, "middle": mi, "bass": ba, "presence": pr, "curve_dist": d, "spec_rms": r, "resid": list(map(float, e))}, open(f"{W}/match_{tag}.json", "w"))
