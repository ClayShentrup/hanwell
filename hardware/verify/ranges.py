"""The Clip stage and the Sag circuit, ngspice against the plug-in (speaker voltage before the cab).
Clip: 220 Hz sines at three levels through the LED clipper at gains 4, 6 and 8 (at gain 8 and Clip 10 the drive stage's
op-amp runs into its rails): fundamental and THD over the last 0.1 s of 0.3 s.
Sag: a 220 Hz tone held 2.5 s at Master 8 with Sag 0, 5 and 10: the speaker's fundamental in 20 ms windows, so the droop
and the steady level are compared in time, and the power amp's rail itself."""
import numpy as np, subprocess, sys, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netlist
HERE = os.path.dirname(os.path.abspath(__file__)); F0 = 220
def harm(t, y, a, b):
    m = (t >= a) & (t < b); t, y = t[m], y[m]
    return np.array([2 * np.hypot((y * np.cos(2 * np.pi * F0 * k * t)).mean(), (y * np.sin(2 * np.pi * F0 * k * t)).mean()) for k in range(1, 6)])
def spice(args):
    k, a, T, probes = args
    d = netlist.run(netlist.cir(k, f"SIN(0 {a} {F0})", f".tran 2.5u {T} 0 2.5u", probes), timeout=6000)
    tt = np.arange(0, T, 1 / 96000); return tt, [np.interp(tt, d[:, 0], d[:, 2 * i + 1]) for i in range(len(probes))]
def plugin(k, a, T):
    fs = 48000; n = int(T * fs); x = (a * np.sin(2 * np.pi * F0 * np.arange(n) / fs)).astype(np.float32); f = f"/tmp/claude_rg_{os.getpid()}"
    x.tofile(f + "_in.f32"); subprocess.run([f"{HERE}/plugin_probe", f + "_in.f32", f + "_out.f32"] + [f"{p}={q}" for p, q in dict(netlist.DEFAULTS, **k).items()], check=True)
    return np.arange(n) / fs, np.fromfile(f + "_out.f32", np.float32).astype(float)
thd = lambda h: 100 * np.sqrt((h[1:] ** 2).sum()) / h[0]
CLIP = [dict(gain=4, master=4, feedback=4, presence=5, sag=0, jubilee=10), dict(gain=6, master=4, feedback=4, presence=5, sag=0, jubilee=5),
        dict(gain=8, master=4, feedback=4, presence=5, sag=0, jubilee=10), dict(gain=6, master=5, feedback=3, presence=3, sag=3, jubilee=8)]
LEVELS = [0.02, 0.1, 0.4]
SAG = [dict(gain=4, master=8, feedback=3, presence=5, sag=s) for s in (0, 5, 10)]
WIN = [(0, 0.02), (0.02, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.7), (0.7, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 2.5)]
if __name__ == "__main__":
    jobs = [(k, a, 0.3, ["v(spk)"]) for k in CLIP for a in LEVELS] + [(k, 0.4, 2.5, ["v(spk)", "v(bpo)" if k["sag"] >= 0.05 else "v(bp)"]) for k in SAG]
    with Pool(4) as p: S = p.map(spice, jobs)
    wl = wt = 0
    for (k, a, T, _), (tt, ys) in zip(jobs[:len(CLIP) * len(LEVELS)], S):
        s = harm(tt, ys[0], T - 0.1, T); t, y = plugin(k, a, T); q = harm(t, y, T - 0.1, T)
        dl = 20 * np.log10(q[0] / s[0]); wl = max(wl, abs(dl)); wt = max(wt, abs(thd(q) - thd(s)))
        print(f"{', '.join(f'{p} {v}' for p, v in k.items()):60s} {a:4.2f} V: fundamental {dl:+.2f} dB plug-in vs spice | THD {thd(s):5.1f}% spice, {thd(q):5.1f}% plug-in", flush=True)
    print(f"Clip: worst fundamental difference {wl:.2f} dB, worst THD difference {wt:.1f} points")
    ws = wv = 0; env = {}
    for (k, a, T, _), (tt, ys) in zip(jobs[len(CLIP) * len(LEVELS):], S[len(CLIP) * len(LEVELS):]):
        t, y = plugin(k, a, T)
        es = np.array([20 * np.log10(harm(tt, ys[0], u, v)[0]) for u, v in WIN]); ep = np.array([20 * np.log10(harm(t, y, u, v)[0]) for u, v in WIN])
        env[k["sag"]] = (es, ep); ws = max(ws, np.abs(ep - es).max())
        print(f"sag {k['sag']:2d}: window " + " ".join(f"{int(u*1000)}-{int(v*1000)}ms" for u, v in WIN))
        print("   spice   " + " ".join(f"{e:8.2f}" for e in es)); print("   plug-in " + " ".join(f"{e:8.2f}" for e in ep))
        print(f"   power amp rail (spice): at rest {ys[1][0]:.2f} V, lowest {ys[1].min():.2f} V, at 2.5 s {ys[1][-1]:.2f} V")
    (s0, p0), (s1, p1) = env[0], env[10]; s5, p5 = env[5]
    print("sag 5 re sag 0, spice:    " + " ".join(f"{e:+8.2f}" for e in s5 - s0)); print("sag 5 re sag 0, plug-in:  " + " ".join(f"{e:+8.2f}" for e in p5 - p0))
    print("sag 10 re sag 0, spice:   " + " ".join(f"{e:+8.2f}" for e in s1 - s0))
    print("sag 10 re sag 0, plug-in: " + " ".join(f"{e:+8.2f}" for e in p1 - p0))
    print(f"Sag: worst windowed fundamental difference {ws:.2f} dB, worst difference in the Sag 10 / Sag 0 shape {np.abs((p1 - p0) - (s1 - s0)).max():.2f} dB")
