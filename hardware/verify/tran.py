"""Large signal: 220 Hz sines at several input levels through the whole circuit in ngspice and through the plug-in;
speaker voltage compared by its fundamental and harmonics over the last 0.1 s of each run."""
import numpy as np, subprocess, sys, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netlist
HERE = os.path.dirname(os.path.abspath(__file__)); F0 = 220; T = 0.3
def harm(t, y):
    m = t > T - 0.1; t, y = t[m], y[m]
    return np.array([2 * np.hypot((y * np.cos(2 * np.pi * F0 * k * t)).mean(), (y * np.sin(2 * np.pi * F0 * k * t)).mean()) for k in range(1, 6)])
def spice(args):
    k, a = args
    d = netlist.run(netlist.cir(k, f"SIN(0 {a} {F0})", f".tran 2.5u {T} 0 2.5u", ["v(spk)"]), timeout=3000)
    tt = np.arange(0, T, 1 / 96000); return harm(tt, np.interp(tt, d[:, 0], d[:, 1]))
def plugin(k, a):
    fs = 48000; n = int(T * fs); x = (a * np.sin(2 * np.pi * F0 * np.arange(n) / fs)).astype(np.float32); f = f"/tmp/claude_tr_{os.getpid()}"
    x.tofile(f + "_in.f32"); subprocess.run([f"{HERE}/plugin_probe", f + "_in.f32", f + "_out.f32"] + [f"{p}={q}" for p, q in dict(netlist.DEFAULTS, **k).items()], check=True)
    y = np.fromfile(f + "_out.f32", np.float32).astype(float); return harm(np.arange(n) / fs, y)
SETS = [dict(gain=3, master=4, feedback=5, presence=5, sag=2), dict(gain=8, master=3, feedback=5, presence=5, sag=2),
        dict(gain=5, master=9, feedback=10, presence=10, sag=8), dict(gain=6, master=5, feedback=3, presence=3, sag=3, jubilee=8)]
LEVELS = [0.02, 0.1, 0.4, 1.2]   # volts at the guitar jack
if __name__ == "__main__":
    jobs = [(k, a) for k in SETS for a in LEVELS]
    with Pool(4) as p: S = p.map(spice, jobs)
    worst_l = worst_t = 0
    for (k, a), s in zip(jobs, S):
        q = plugin(k, a)
        thd = lambda h: 100 * np.sqrt((h[1:] ** 2).sum()) / h[0]
        dl = 20 * np.log10(q[0] / s[0]); worst_l = max(worst_l, abs(dl)); worst_t = max(worst_t, abs(thd(q) - thd(s)))
        print(f"{', '.join(f'{p} {v}' for p, v in k.items()):55s} {a:5.2f} V: fundamental {20*np.log10(s[0]):6.2f} dBV spice, {dl:+.2f} dB plug-in | THD {thd(s):5.1f}% vs {thd(q):5.1f}% | H2 {20*np.log10(s[1]/s[0]):6.1f}/{20*np.log10(q[1]/q[0]):6.1f}  H3 {20*np.log10(s[2]/s[0]):6.1f}/{20*np.log10(q[2]/q[0]):6.1f} dB", flush=True)
    print(f"worst fundamental difference {worst_l:.2f} dB, worst THD difference {worst_t:.1f} points")
