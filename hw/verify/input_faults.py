"""What the input jack's protection carries when something is plugged into it that should not be: another amp's speaker or line output, phantom power, a charged cable, a person's spark.   python verify/input_faults.py
The input stage of netlist.py, line for line (R_JS, C_JIN, R_JBIAS, R_JBLEED, the BAV199 pair to the guard, the BAV99, R_JGD, R_PI), with the op-amp as its sheet's own input clamps (two diodes to its supply pins, OPA2134: at most
10 mA) and an output that follows inside +-13.5 V. The +-15 V rails: R_OPF / C_OPF each, on their regulators and the op-amps' load (60 mA) when on; off, the load alone (330 ohm) on a dead regulator; collapsing, the regulators stopping at the
moment the fault is at its worst.   Limits: the op-amp's input 5 mA (half its 10); the BAV199 and BAV99 160 mA mean of one half cycle's flow and 0.45 A at any peak (the lower of the onsemi and Diodes Inc. sheets), one short pulse
2 A at 1 us, 1 A at 1 ms; C_JIN 100 V; R_PI and R_JGD 0.15 W of their 0.25, R_JS (Vishay PR01, 1 W) 0.6 W steady, and in a pulse 200 W at its peak (sheet 28729 p. 9, regular pulses of 1 us); neither rail lifted past 18 V, the op-amps' maximum of 36 V across.
A charged cable is a charged transmission line, open at its far end: it gives its voltage over its wave impedance, 1 / (2e8 m/s x its capacitance a metre), for twice its delay (10 m: 0.1 us). A catalog list of 19 guitar cables runs from 52 to
190 pF/m (Belden 8412; the Shootout Guitar Cables UK chart, quoted at coda-effects.com, 2015): 200 pF/m, 25 ohm, is their high end. An unbranded molded one was measured at 171 pF/ft, 562 pF/m (steelguitarforum.com, 2001, by hand meter): 8.9 ohm, judged too.
What the limits allow in time: the BAV199 2 A for 1 us (onsemi; 4 A on the Diodes Inc. sheet of its sister BAV170), which is 100 m of cable; the op-amp's 10 mA has no time given, so its half is held at any length. Without R_JS the 8.9 ohm cable fails.
Not covered: a direct 8 kV spark to the tip (150 pF through 330 ohm, 24 A), twelve times the diodes' pulse rating."""
import os, sys, numpy as np
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); import netlist as N; from design import D
bad = 0
def deck(src, rs, state, T, step):
    on = state != "off"; off = f"{T / 2}" if state == "collapsing" else "1e9"
    a = [f"* input fault, {state}", f".include {H}/inprot.lib", ".model DES D(IS=1e-14 N=1 RS=20)", src, f"RSRC src in {rs}",
         f"RJBL in 0 {D['R_JBLEED']}", f"RJS in jin {max(D['R_JS'], 1e-3)}", f"CJIN jin ji {D['C_JIN']}", f"RJBI ji 0 {D['R_JBIAS']}", "DJG1 jg ji BAV199", "DJG2 ji jg BAV199", f"RJGD jo jg {D['R_JGD']}", "DJGR1 jg vop BAV99", "DJGR2 von jg BAV99", f"RJPI ji jpi {D['R_PI']}",
         "DE1 jpi vop DES", "DE2 von jpi DES", "BJO jx 0 V=max(min(v(jpi),max(v(vop)-1.5,0)),min(v(von)+1.5,0))", "ROUT jx jo 50"]
    for r, s in (("vop", 1), ("von", -1)):   # the regulator only sources (a diode in its lead)
        v = 15.07 * on; a += [f"BRG{r} g{r} 0 V=time<{off} ? {s * (v + .6)} : 0", f"DRG{r} {'g' + r + ' h' + r if s > 0 else 'h' + r + ' g' + r} DES2", f"ROPF{r} h{r} {r} {D['R_OPF']}", f"COPF{r} {r} 0 {D['C_OPF']} IC={s * v}", f"RLD{r} {r} 0 {250 if on else 330}"]
    P = ["v(jin)", "v(ji)", "v(jg)", "v(jpi)", "v(jo)", "v(vop)", "v(von)", "@djg1[id]", "@djg2[id]", "@djgr1[id]", "@djgr2[id]", "v(in)"]
    return "\n".join(a + [".model DES2 D(IS=1e-9 N=1 RS=0.05)", ".save " + " ".join(P), f".tran {step} {T} 0 {step} uic", ".options reltol=1e-4 method=gear", ".control", "run", "wrdata @@ " + " ".join(P), ".endc", ".end"]) + "\n"
def run(src, rs, state, T, step):
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as f:
        open(f + "/c.cir", "w").write(deck(src, rs, state, T, step).replace("@@", f + "/o.txt", 1)); o = subprocess.run(["ngspice", "-b", f + "/c.cir"], capture_output=True, text=True, timeout=600); z = np.loadtxt(f + "/o.txt")
    assert z[-1, 0] > .99 * T, o.stderr[-300:]; return z[:, 0], z[:, 1::2]
def cable(z, td=50e-9, n=20):   # a line of n sections charged to 48 V, open at its far end, closed onto the jack (10 pF, 0.1 ohm) at 1 us; a ladder overshoots a little
    a = ["VS src 0 PWL(0 0 1u 0 1.005u 1)"]
    for i in range(n): a += [f"CC{i} c{i} 0 {td / z / n:.5g} IC=48"] + ([f"LC{i} c{i} c{i + 1} {td * z / n:.5g} IC=0"] if i < n - 1 else [])
    return "\n".join(a + [f"LCJ c{n - 1} cj {td * z / n / 2:.5g} IC=0", "SC cj in src 0 SWM", "CJK in 0 10p", ".model SWM SW(VT=.5 RON=0.1 ROFF=1e9)"])
def row(nm, src, rs, state, T, step, pulse=None):
    global bad; t, v = run(src, rs, state, T, step); i_, ji, jg, jpi, jo, vp, vn = v[:, :7].T; d = np.abs(v[:, 7:11]).max(axis=1)
    mean = lambda x, w: float(np.max([np.trapezoid(x[(t >= a) & (t <= a + w)], t[(t >= a) & (t <= a + w)]) / w for a in np.linspace(0, t[-1] - w, 25)]))
    ioa = np.abs(ji - jpi).max() / D["R_PI"]; cj = np.abs(i_ - ji).max(); p1 = mean((ji - jpi) ** 2 / D["R_PI"], T / 5); p2 = mean((jo - jg) ** 2 / D["R_JGD"], T / 5); q3 = (v[:, 11] - i_) ** 2 / max(D["R_JS"], 1e-3); p3 = q3.max() if pulse else mean(q3, T / 5); hi = d.max(); av = mean(d, T / 5); lim = pulse or .45
    ok = ioa <= 5e-3 and hi <= lim and (pulse or av <= .16) and cj <= 100 and max(p1, p2) <= .15 and p3 <= (200 if pulse else .6) and vp.max() <= 18 and vn.min() >= -18; bad += not ok
    print(f"  {'ok  ' if ok else 'FAIL'}  {nm}, amp {state}: op-amp input {1e3 * ioa:.1f} mA (5); diodes {1e3 * hi:.0f} mA at most ({1e3 * lim:.0f}), {1e3 * av:.1f} mean; C_JIN {cj:.0f} V; R_PI {1e3 * p1:.0f} mW, R_JGD {1e3 * p2:.0f}, R_JS {p3:.2f} W{' peak' if pulse else ''}; rails to {vp.max():.1f} / {vn.min():.1f} V", flush=True)
if __name__ == "__main__":
    for state in ("on", "off", "collapsing"):
        for hz in (50, 400, 2000, 5000): row(f"another amp's speaker output, 40 V peak (100 W into 8 ohm), {hz} Hz", f"VS src 0 SIN(0 40 {hz})", .5, state, max(.05, 10 / hz), min(1e-5, .005 / hz))
        row("a line output at +24 dBu, 1 kHz", "VS src 0 SIN(0 17.4 1000)", 100, state, .05, 5e-6)
        row("48 V phantom switched onto it", "VS src 0 PWL(0 0 1m 0 1.01m 48)", 3400, state, .05, 2e-6)
        for z, nm in ((25, "200 pF/m"), (8.9, "562 pF/m")): row(f"a 10 m cable of {nm} charged to 48 V plugged in", cable(z), 1e9, state, 5e-6, 1e-9, pulse=2.0)
        row("a person's discharge, 2 kV (100 pF, 1.5k)", "VS src 0 PWL(0 0 1u 0 1.001u 1)\nCC cc 0 100p IC=2000\nSC cc in src 0 SWM\n.model SWM SW(VT=.5 RON=1500 ROFF=1e12)", 1e9, state, 2e-5, 2e-9, pulse=2.0)
    print("input_faults:", f"{bad} FAIL" if bad else "PASS"); sys.exit(bool(bad))
