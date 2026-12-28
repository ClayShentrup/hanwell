"""The +30 V rail's own small transformer (2026-12-24): is its voltage inside the regulator's range from no load to full at 108 to 132 V, and does its ripple reach the speaker.   python verify/aux_supply.py
Triad FS28-085-C2 (its sheet, 30 May 2019): 2.5 VA, two 14 V 0.085 A secondaries, here in series; regulation 25 % typical, full load to no load; "Inherently Limited. No fusing required"; class F (155 C).
The sheet gives no spread for the regulation: 15 to 35 % is ASSUMED and all of it has to pass. Bridge of four 1N4007, 1000 uF 100 V (-20 % judged), LM317HV (TI SNVS773D: 60 V in to out, 3 V dropout asked,
ripple rejection 66 dB least with CADJ). Load: the netlist's own current out of the regulator, both channels' stages, plus 20 %.
Limits, set before the results: at the lowest point of the ripple at least 3 V over the highest output (reference 1.30 V, R2 +1 %); in to out at most 60 V with the output shorted; the reservoir at most 80 % of
its rated voltage; the winding's current at most its rating; the rail's 120 Hz at the speaker under the threshold of hearing by 10 dB (a speaker of 100 dB at 2.83 V, 1 m), every knob at 10 and at the defaults."""
import os, re, subprocess, sys, tempfile, numpy as np
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); import netlist as N; from design import AUX_TX; D = N.D; bad = 0
def check(ok, s): global bad; bad += not ok; print(("  ok    " if ok else "  FAIL  ") + s, flush=True)
def ng(t, name):
    f = tempfile.mkdtemp(); open(f + "/c.cir", "w").write(t.replace("OUT", f + "/o.txt")); o = subprocess.run(["ngspice", "-b", f + "/c.cir"], capture_output=True, text=True, timeout=600); assert os.path.exists(f + "/o.txt"), (name, o.stderr[-400:]); return np.loadtxt(f + "/o.txt")
def deck(k, an): t = N.seeded(N.cir(dict(N.DEFAULTS, **k), "DC 0 AC 0", an, ["v(spk)"])); return t[:t.index(".control")]
def aux(mains, reg, load, c):
    nl = AUX_TX["v_full"] * (1 + reg) * 120 * mains / AUX_TX["primary"]; r = AUX_TX["v_full"] * reg / AUX_TX["i_rated"]
    z = ng(f"""* aux
.model D1N4007 D(IS=7.02767n RS=0.0341512 N=1.80803 BV=1000 CJO=10p)
VW w1 w0 SIN(0 {nl * 2 ** .5} 60)
RW w1 w {r}
D1 w r D1N4007
D2 w0 r D1N4007
D3 0 w D1N4007
D4 0 w0 D1N4007
RG0 w0 0 10meg
RG1 w 0 10meg
C1 r 0 {c} IC={nl * 2 ** .5 * .8}
BL r 0 I={load}*min(1,max(0,v(r)/20))
.options method=gear reltol=1e-4 rshunt=1e10
.save v(r) i(VW)
.tran 20u 1.5 1.2 20u uic
.control
run
wrdata OUT v(r) i(VW)
.endc
.end
""", "aux"); return z[:, 1].min(), float(np.trapezoid(z[:, 1], z[:, 0]) / np.ptp(z[:, 0])), z[:, 1].max(), float(np.sqrt(np.trapezoid(z[:, 3] ** 2, z[:, 0]) / np.ptp(z[:, 0])))
if __name__ == "__main__":
    t = deck({}, ".op"); t = re.sub(r"(?mi)^\.(op|save).*$", "", t); f = ng(t + ".control\nop\nwrdata OUT i(VSRPRE) v(vpre)\n.endc\n.end\n", "op"); i1 = float(np.ravel(f)[1])
    div = 1.25 / D["REG_R1"]; load = 1.2 * (div + 2 * (i1 - div)); print(f"  the regulator gives {1e3 * i1:.2f} mA to one channel's stages and its own divider; both channels and 20 % over: {1e3 * load:.1f} mA")
    top = 1.30 * (1 + 1.01 * D["REG_R2_PRE"] / (.99 * D["REG_R1"])) + 100e-6 * D["REG_R2_PRE"]; rip = 0
    for m in (.9, 1, 1.1):
        for g in (.15, .25, .35):
            lo, av, hi, i = aux(m, g, load, 1000e-6 * .8); nl = aux(m, g, 1e-5, 1000e-6)[2]; rip = max(rip, hi - lo)
            check(lo - top >= 3 and nl <= 60 and nl <= 80 and i <= AUX_TX["i_rated"], f"{120 * m:.0f} V, regulation {100 * g:.0f} %: loaded {lo:.1f} to {hi:.1f} V (mean {av:.1f}), {lo - top:.1f} V over the highest output {top:.1f} (3); no load {nl:.1f} V: in to out shorted (60), reservoir {nl:.0f} % of 100 V (80); winding {1e3 * i:.0f} mA rms of {1e3 * AUX_TX['i_rated']:.0f}")
            if m == 1 and g == .25: print(f"        the netlist's VAUX_DC {D['VAUX_DC']} V, this mean {av:.1f}"); check(abs(D["VAUX_DC"] - av) <= .05 * av, "the netlist's figure within 5 % of it")
    for nm, k in (("defaults", {}), ("every knob at 10", {q: 10 for q in ("gain", "bass", "middle", "treble", "presence", "feedback", "sag", "master")})):
        t = deck(k, ".ac lin 1 120 120"); a = [l for l in t.splitlines() if l.startswith("VSRPRE ")]; assert len(a) == 1, a; t = t.replace(a[0], a[0].rsplit(" ", 1)[0] + " DC 0 AC 1"); t = re.sub(r"(?mi)^\.save.*$", "", t)
        z = np.ravel(ng(t + ".control\nrun\nwrdata OUT v(spk)\n.endc\n.end\n", "ac")); h = float(np.hypot(z[1], z[2])); v = rip / 2 / 2 ** .5 * 10 ** (-66 / 20) * h; spl = 100 + 20 * np.log10(max(v, 1e-12) / 2.83)
        check(spl <= 22.1 - 10, f"{nm}: ripple {rip:.2f} V peak to peak, 66 dB down in the regulator, from the rail to the speaker x{h:.2e} at 120 Hz: {1e6 * v:.3f} uV, {spl:.0f} dB SPL (threshold 22.1, limit 12.1)")
    print("aux_supply:", f"{bad} FAIL" if bad else "PASS"); sys.exit(bool(bad))
