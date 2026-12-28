"""The effects loop in: 220 Hz sines through the whole circuit in ngspice with the loop switched in and both power
sections in full on the shared supply, the DSP replaced by a gain per return (netlist.cir(loop=(gL, gR))), and through
the plug-in with the same gains (plugin_probe gl= gr=). Compared per speaker by fundamental and THD over the last 0.1 s,
plus the DC on the send (none may reach the converters) and the shift of the first phase inverter's gate 1 from its
operating point (its blocking: the plug-in's gate leak is the linearised, bootstrapped 100k, as with the loop out)."""
import numpy as np, subprocess, sys, os, tempfile, shutil
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netlist
HERE = os.path.dirname(os.path.abspath(__file__)); F0 = 220; T = 0.3
def tail(t, y): m = t > T - 0.1; return t[m], y[m]
def harm(t, y):
    t, y = tail(t, y)
    return np.array([2 * np.hypot((y * np.cos(2 * np.pi * F0 * k * t)).mean(), (y * np.sin(2 * np.pi * F0 * k * t)).mean()) for k in range(1, 6)])
def spice(args):
    k, a, g = args
    d = netlist.run(netlist.cir(k, f"SIN(0 {a} {F0})", f".tran 2.5u {T} 0 2.5u", ["v(spk)", "v(spk_2)", "v(snd)", "v(g5)"], loop=g), timeout=3000)
    tt = np.arange(0, T, 1 / 96000)
    return [np.interp(tt, d[:, 0], d[:, 2 * c + 1]) for c in range(4)]
TMP = tempfile.mkdtemp(prefix="hw_loop_") if __name__ == "__main__" else ""; PROBE = os.path.join(TMP, "plugin_probe")
def plugin(k, a, g):
    fs = 48000; n = int(T * fs); x = (a * np.sin(2 * np.pi * F0 * np.arange(n) / fs)).astype(np.float32); f = os.path.join(TMP, "x")
    x.tofile(f + "_in.f32")
    subprocess.run([PROBE, f + "_in.f32", f + "_out.f32", f"gl={g[0]}", f"gr={g[1]}"] + [f"{p}={q}" for p, q in dict(netlist.DEFAULTS, **k).items()], check=True)
    y = np.fromfile(f + "_out.f32", np.float32).astype(float).reshape(-1, 4); return [y[:, c] for c in range(4)]
SETS = [dict(gain=3, master=4, feedback=5, presence=5, sag=2), dict(gain=7, master=5, feedback=5, presence=5, sag=5, jubilee=7),
        dict(gain=5, master=9, feedback=10, presence=10, sag=8), dict(gain=10, master=10, feedback=4, presence=5, sag=3)]
LEVELS = [0.1, 0.4, 1.2]       # volts at the guitar jack
GAINS = [(1, 1), (1, 0.5)]     # the DSP: send -> each return
if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(HERE)); subprocess.run([os.environ.get("CXX", "c++"), "-O3", "-DNDEBUG", "-std=c++20", "-I", os.path.join(root, "extern", "rootstock", "include"), os.path.join(HERE, "plugin_probe.cpp"), "-o", PROBE], check=True)
    jobs = [(k, a, g) for k in SETS for a in LEVELS for g in GAINS]
    with Pool(int(os.environ.get("JOBS", 4))) as p: S = p.map(spice, jobs, chunksize=1)
    worst_l = worst_t = worst_dc = 0
    thd = lambda h: 100 * np.sqrt((h[1:] ** 2).sum()) / h[0]
    for (k, a, g), s in zip(jobs, S):
        q = plugin(k, a, g); ts = np.arange(0, T, 1 / 96000); tq = np.arange(len(q[0])) / 48000; out = []
        for c in range(2):
            hs, hq = harm(ts, s[c]), harm(tq, q[c]); dl = 20 * np.log10(hq[0] / hs[0])
            worst_l = max(worst_l, abs(dl)); worst_t = max(worst_t, abs(thd(hq) - thd(hs)))
            out.append(f"{'LR'[c]} {20*np.log10(hs[0]):6.2f} dBV {dl:+.2f} dB, THD {thd(hs):5.1f}/{thd(hq):5.1f}%")
        dcs = [tail(ts, s[2])[1].mean(), tail(ts, s[3])[1].mean() - s[3][0]]; dcq = [tail(tq, q[c])[1].mean() for c in (2, 3)]
        worst_dc = max(worst_dc, abs(dcs[1] - dcq[1]))
        print(f"{', '.join(f'{p} {v}' for p, v in k.items()):48s} {a:4.2f} V, DSP {g}: {' | '.join(out)} | DC send {dcs[0]*1e3:+.1f}/{dcq[0]*1e3:+.1f} mV, gate 1 shift {dcs[1]:+.3f}/{dcq[1]:+.3f} V", flush=True)
    print(f"worst fundamental difference {worst_l:.2f} dB, worst THD difference {worst_t:.1f} points, worst gate-1 shift difference {worst_dc*1e3:.0f} mV")
    shutil.rmtree(TMP); bad = (worst_l > 0.25) + (worst_t > 1); print(f"SUMMARY loop: {bad} FAIL of 2 (fundamentals within 0.25 dB, THD within 1 point; {len(jobs)} runs)"); sys.exit(bool(bad))
