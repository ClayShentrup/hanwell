"""Each network whose pots were brought to 100k or less, against its original valve-era version (1M pots), in ngspice:
the same source (the original stage's output resistance vs the buffer + series resistor) and the same load (the gate's
input capacitance vs (k-1) x it added). Response compared 20 Hz - 20 kHz at several pot positions."""
import numpy as np, subprocess, tempfile, os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import design
D = design.D
def ac(net, node):
    d = tempfile.mkdtemp(); f = os.path.join(d, "c.cir"); o = os.path.join(d, "o.txt")
    open(f, "w").write("* network\n" + net + f"\n.ac dec 20 20 20000\n.control\nrun\nwrdata {o} vdb({node})\n.endc\n.end\n"); subprocess.run(["ngspice", "-b", f], capture_output=True)
    a = np.loadtxt(o); return a[:, 0], a[:, 1]
def tA(x): return 0.2 * x if x <= 0.5 else 0.1 + 1.8 * (x - 0.5)
worst = 0
def cmp(name, orig, scaled, node):
    global worst
    f, a = ac(orig, node); _, b = ac(scaled, node); d = np.abs(a - b).max(); worst = max(worst, d); return d
cin_cold, cin_v2a, cin_pi = 11.1e-12, 31.8e-12, 38.3e-12
out = []
for g in (1, 3, 5, 7, 10):
    gA = max(min(tA(g / 10), 0.999), 0.001)
    for br in (0, 1):
        o = f"V1 s 0 AC 1\nRS s a 38.3k\nC1 a b 22n\nR1 b t 160k\nC2 b t 1.5n\nRP1 t w {1e6 * (1 - gA) + 1}\nRP2 w 0 {1e6 * gA + 1}\n" + ("CB t w 1n\n" if br else "") + f"CL w 0 {cin_cold}"
        s = f"V1 s 0 AC 1\nRS s a {D['R_GSRC']}\nC1 a b {D['C_V1']}\nR1 b t {D['R_GSER']}\nC2 b t {D['C_GSER']}\nRP1 t w {D['R_GAIN'] * (1 - gA) + 1}\nRP2 w 0 {D['R_GAIN'] * gA + 1}\n" + (f"CB t w {D['C_BRIGHT']}\n" if br else "") + f"CL w 0 {cin_cold + D['C_GADD']}"
        out.append(f"gain network, gain {g}{', bright' if br else ''}: {cmp('gain', o, s, 'w'):.3f} dB")
o = f"V1 s 0 AC 1\nRS s a 67.8k\nC1 a b 22n\nR1 b j 47k\nCJ j 0 220p\nR2 j y 470k\nC2 j y 470p\nR3 y 0 110k\nCL y 0 {cin_v2a}"
s = f"V1 s 0 AC 1\nRS s a {D['R_JSRC']}\nC1 a b {D['C_COLD']}\nR1 b j {D['R_J']}\nCJ j 0 {D['C_J']}\nR2 j y {D['R_INT']}\nC2 j y {D['C_INT']}\nR3 y 0 {D['R_Y']}\nCL y 0 {cin_v2a + D['C_YADD']}"
out.append(f"Clip node J / interstage (node Y): {cmp('jy', o, s, 'y'):.3f} dB")
for tr, ba, mi, ma in itertools.product((1, 5, 9), (1, 5, 9), (1, 5, 9), (3, 7)):
    t, b, m, mA = tr / 10, max(tA(ba / 10), 0.001), mi / 10, max(tA(ma / 10), 0.0005)
    def stack(sc, rs, cl):
        R = lambda v: v / sc; C = lambda v: v * sc
        return (f"V1 s 0 AC 1\nRS s a {rs}\nCT a tt {C(470e-12)}\nRT1 tt tw {R(250e3) * (1 - t) + 1}\nRT2 tw tb {R(250e3) * t + 1}\nRSL a x {R(33e3)}\nCTB x tb {C(22e-9)}\nCTM x mt {C(22e-9)}\n"
                f"RB tb mt {R(1e6) * b + 1}\nRM mt 0 {R(25e3) * m + R(50)}\nRMA tw mw {R(1e6) * (1 - mA) + 1}\nRMB mw 0 {R(1e6) * mA + 1}\nCPI mw g {C(22e-9)}\nRL g 0 {R(1e6) / (1 - 0.276)}\nCL g 0 {cl}")
    out.append(f"tone stack + Master, treble {tr} bass {ba} middle {mi} master {ma}: {cmp('stack', stack(1, 780, cin_pi), stack(10, D['R_SSRC'], cin_pi + D['C_PIADD']), 'g'):.3f} dB")
print("\n".join(o for o in out if not o.startswith("tone stack")))
st = [float(o.rsplit(":", 1)[1].split()[0]) for o in out if o.startswith("tone stack")]
print(f"tone stack + Master, 54 settings: worst {max(st):.3f} dB")
print(f"worst difference over every network and setting: {worst:.3f} dB")
