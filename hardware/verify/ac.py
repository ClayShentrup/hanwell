"""Small signal: ngspice .ac of the whole circuit vs the plug-in's speaker voltage for small sines, several settings."""
import numpy as np, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netlist
HERE = os.path.dirname(os.path.abspath(__file__))
FR = [40, 80, 150, 300, 600, 1000, 2000, 4000, 8000, 12000]
def plugin(k, f, amp=2e-3):
    fs = 48000; n = int(0.6 * fs); x = (amp * np.sin(2 * np.pi * f * np.arange(n) / fs)).astype(np.float32); x.tofile("/tmp/claude_pp_in.f32")
    subprocess.run([f"{HERE}/plugin_probe", "/tmp/claude_pp_in.f32", "/tmp/claude_pp_out.f32"] + [f"{a}={b}" for a, b in dict(netlist.DEFAULTS, **k).items()], check=True)
    y = np.fromfile("/tmp/claude_pp_out.f32", np.float32)[int(0.3 * fs):].astype(float); t = np.arange(int(0.3 * fs), n) / fs
    return 20 * np.log10(2 * np.hypot((y * np.cos(2 * np.pi * f * t)).mean(), (y * np.sin(2 * np.pi * f * t)).mean()) / amp)
def spice(k):
    a = netlist.run(netlist.cir(k, "DC 0 AC 1", ".ac dec 40 20 20000", ["vdb(spk)"]))
    return np.interp(FR, a[:, 0], a[:, 1])
SETS = [dict(gain=2, master=3, feedback=5, presence=5, treble=6, middle=5, bass=5),
        dict(gain=5, master=5, feedback=0, presence=5, treble=8, middle=3, bass=7, bright=1),
        dict(gain=8, master=3, feedback=10, presence=10, treble=4, middle=7, bass=4),
        dict(gain=4, master=8, feedback=3, presence=0, treble=6, middle=6, bass=5, jubilee=6)]
worst = 0
for k in SETS:
    s = spice(k); p = np.array([plugin(k, f) for f in FR]); d = p - s; worst = max(worst, np.abs(d).max())
    print(", ".join(f"{a} {b}" for a, b in k.items()))
    print("   Hz:     " + " ".join(f"{f:7d}" for f in FR))
    print("   spice:  " + " ".join(f"{v:7.2f}" for v in s))
    print("   plugin: " + " ".join(f"{v:7.2f}" for v in p) + f"   max diff {np.abs(d).max():.2f} dB")
print(f"worst small-signal difference {worst:.2f} dB")
