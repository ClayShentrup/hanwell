"""Verifier for the family's speaker switch (speaker_switch.py), on testbenches built from the block alone, so any amp runs it with its
own rail, speaker, amp output impedance and detector:
  1 Vds: VDSS against 2 x the rail (and the other amps' rails), the TVS's clamp against VDSS
  2 Rds(on): the data-sheet worst case over ambient at the lowest LED current (-10 % mains), the simulated switch at 5 A both ways
    (typ / worst corners), and what it does to the output impedance and damping (limit: 50 mOhm for the pair, hot)
  3 distortion with the switch closed at full power: the speaker current's harmonics through the switch against a 1 uOhm link
  4 the inductive break: the switch opening a DC fault (the rail into the speaker, both polarities): the clamp, the MOSFETs' Vds, the
    TVS's peak power and pulse width against its Fig. 1 rating, the energy the MOSFETs take
  5 switching: the LED on / off to the gates' VGS 4.5 V / 1.0 V, what the gate charge puts on the speaker (the thump) with the amp's
    output at rest, and the open switch's leakage of a full-level signal
  6 the detector's DC trip threshold, both polarities, at the 2N5551 card's beta (242.6), 100 and 300: the reference protection
    (speaker_switch.detector(topology)) driving the switch; DC stepped onto po once the switch has closed; trip = VGS below 1.0 V
    within obs seconds; bisection to 10 mV. (Slow: about 10 transients of obs seconds per polarity and beta, ngspice at nice 19.)
usage: verify.py rail_nom=29.28 rail_hi=32.53 [rail_lo=] [topology=uh20|rickhouse] [checks=1,2,3,4,5,6] [zamp=0.01] [re=6.4]
                 [le=0.6e-3] [motional=53,19.9e-3,176e-6] [tamb=70] [obs=10] [vac_pk=] [det=k:v,k:v] [out=report.md]
  rail_nom: the + reservoir at nominal mains, at rest (sets RLED); rail_hi: at +10 % mains, no load (the TVS, check 1, check 4);
  rail_lo: at -10 % (default 0.9 x rail_nom: the LED's lowest current, used in the worst corner); zamp: the amp's output impedance at
  the switch; the speaker: Re, Le and a parallel R-L-C motional branch (default: UH-20's 8 ohm model); det: detector() overrides
  (e.g. det=rb:2.2e6); vac_pk: the secondary's peak for "uh20"'s mains sense (default rail_nom + 1.8)
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys, re, subprocess, math, json
import numpy as np
_trapz = getattr(np, 'trapezoid', None) or np.trapz   # numpy 2 removed np.trapz
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import speaker_switch as sw

A = dict(rail_nom=29.28, rail_hi=32.53, rail_lo=None, topology="uh20", checks="1,2,3,4,5,6", zamp=0.01, re=6.4, le=0.6e-3,
         motional="53,19.9e-3,176e-6", out="", tamb=70.0, obs=10.0, vac_pk=None, det="", smooth=0.0)
STR = ("motional", "out", "topology", "checks", "det")
for a in sys.argv[1:]:
    k, v = a.split("=", 1)
    if k not in A: raise SystemExit(f"unknown argument {k}")
    A[k] = v if k in STR else float(v)
DES = sw.design(A["rail_nom"], A["rail_hi"], A["rail_lo"])
A["rail"] = A["rail_hi"]; A["iled"] = DES["i_nom"]; A["iled_min"] = DES["i_lo"]
DET = {k: (v if k == "dz" else float(v)) for k, v in (kv.split(":") for kv in A["det"].split(",") if kv)}
TMP = os.path.normpath(os.path.join(os.environ.get("TMPDIR", "/tmp"), "speaker_switch_verify")); os.makedirs(TMP, exist_ok=True)
LINES = []
def say(s=""): print(s); LINES.append(s)


def speaker(n):
    t = f"RSE {n} sp2 {A['re']}\nLSE sp2 sp3 {A['le']}\n"
    if A["motional"]:
        r, l, c = A["motional"].split(","); t += f"RES sp3 0 {r}\nLES sp3 0 {l}\nCES sp3 0 {c}\n"
    else: t += "VSP3 sp3 0 0\n"
    return t


def run(name, body, cols, tstop, step, corner="typ", opts="", uic=True):
    """one transient; returns (t, columns) from wrdata"""
    f = os.path.join(TMP, name)
    il = A["iled"] if corner == "typ" else A["iled_min"]
    n = (f"* {name}\n{sw.models(corner, il, A['tamb'], smooth=bool(A['smooth']))}{sw.subckt(A['rail'], corner, i_led=il, tamb_worst=A['tamb'])}{body}"
         f".options {opts or 'reltol=1e-4 abstol=1e-10'}\n.tran {step} {tstop} 0 {step}{' uic' if uic else ''}\n.control\nrun\nwrdata {f}.txt {' '.join(cols)}\nquit\n.endc\n.end\n")
    open(f + ".cir", "w").write(n)
    r = subprocess.run(["nice", "-n", "19", "ngspice", "-b", f + ".cir"], capture_output=True, text=True)
    if not os.path.exists(f + ".txt") or "Timestep too small" in r.stdout + r.stderr: raise SystemExit(f"{name}: ngspice failed\n{r.stdout[-2000:]}")
    d = np.loadtxt(f + ".txt"); os.remove(f + ".txt")
    if d[-1, 0] < tstop * (1 - 1e-6): raise SystemExit(f"{name}: ngspice stopped at {d[-1, 0]:.6g} s of {tstop:g}\n{r.stdout[-2000:]}")
    return d[:, 0], [d[:, 2 * i + 1] for i in range(len(cols))]


def led(t_on=1e-3, t_off=None, name="LED"):
    """the LED from a 30 V source through the resistor that gives iled (VF about 1.45 V): a voltage drive, as the protection's
    Darlington is (Vishay's model needs one: a current source into its LED cannot turn off)"""
    r = (30 - 1.45) / A["iled"]
    src = f"PULSE(0 30 {t_on} 10u 10u {t_off - t_on} 10)" if t_off else f"PWL(0 0 {t_on} 0 {t_on + 10e-6} 30)"
    return f"V{name} lv 0 {src}\nR{name} lv la {r:.1f}\n"


def check1():
    say("## 1. Vds: VDSS against twice the rail, and the TVS clamp against VDSS (IRLB4030 VDSS 100 V min; SMBJ..CA VC max at IPPM)")
    say("| rail (+10 % mains, no load), V | 2 x rail, V | VDSS, V | TVS | VC max, V | VDSS - VC, V | pass |")
    say("|---|---|---|---|---|---|---|")
    ok = True
    for r, r2, vd, tv, vc, m in sw.vds_table(sorted({30.0, 32.53, 38.0, A["rail"]})):
        p = vd >= r2 and m > 0; ok &= p
        say(f"| {r:g} | {r2:g} | {vd:g} | {tv} | {vc:g} | {m:.1f} | {'yes' if p else 'NO'} |")
    return ok


def check2():
    say("\n## 2. On-resistance (data sheet worst case; simulated at 5 A)")
    say(f"Gate drive = the VOM1271's VOC at IF {A['iled_min'] * 1e3:.1f} mA (the lowest, -10 % mains) (min = typical - 0.6 V, Fig. 4 slope -36 mV/C); RDS(on) max at VGS 4.5 V "
        "(4.5 mOhm) x Fig. 4 at TJ (Tamb + 5.1 A rms in one FET x 62 C/W). VGS stays above 4.5 V and under 16 V throughout:")
    say("| Tamb, C | VGS min, V | VGS max, V | TJ, C | 2 x RDS(on) max, mOhm |")
    say("|---|---|---|---|---|")
    ok = True; worst = 0
    for ta, vmin, vmax, tj, r in sw.rds_table(A["iled_min"]):
        ok &= vmin >= 4.5 and vmax <= sw.VGS_MAX; worst = max(worst, r)
        say(f"| {ta:g} | {vmin:.2f} | {vmax:.2f} | {tj:.0f} | {r * 1e3:.1f} |")
    res = {}
    for c in ("typ", "worst"):
        for i in (5.0, -5.0):
            body = led() + f"XSW la 0 a b SPKSW\nIT 0 a DC {i}\nRB b 0 1m\n"
            t, (va, vb) = run(f"rds_{c}_{i:+g}", body, ["v(a)", "v(b)"], 30e-3, 20e-6, c)
            k = t > 25e-3; res[(c, i)] = float(np.mean(va[k] - vb[k]) / i)
    say(f"| simulated (25 C card / worst corner: VOM1271 min at {A['tamb']:g} C, RDS(on) max at {A['tamb'] + 10:g} C) | +5 A, mOhm | -5 A, mOhm |")
    say("|---|---|---|")
    for c in ("typ", "worst"): say(f"| {c} | {res[(c, 5.0)] * 1e3:.2f} | {res[(c, -5.0)] * 1e3:.2f} |")
    rw = max(worst, res[("worst", 5.0)], res[("worst", -5.0)])
    zs = A["re"]; dfa, dfb = zs / A["zamp"], zs / (A["zamp"] + rw)
    say(f"Output impedance at the speaker: {A['zamp'] * 1e3:.1f} mOhm (amp) -> {(A['zamp'] + rw) * 1e3:.1f} mOhm with the switch at its worst "
        f"({rw * 1e3:.1f} mOhm); damping factor at Re {zs} ohm {dfa:.0f} -> {dfb:.0f}; level at the speaker -{20 * math.log10(1 + rw / zs):.4f} dB "
        f"(at Re, the speaker's lowest impedance: at most)")
    return ok and worst <= 0.050, rw


def thd(t, x, f0, ncyc):
    """harmonics 2..10 relative to the fundamental over the last ncyc cycles (uniform resample, coherent)"""
    T = ncyc / f0; n = 4096 * ncyc
    tt = np.linspace(t[-1] - T, t[-1], n, endpoint=False); y = np.interp(tt, t, x)
    Y = np.fft.rfft(y) / n * 2
    h = [abs(Y[ncyc * k]) for k in range(1, 11)]
    return h[0], [hk / h[0] for hk in h[1:]], Y[ncyc]


def check3():
    say("\n## 3. Distortion with the switch closed, full power (speaker current; ideal sine source behind the amp's zamp)")
    say("| f, Hz | amplitude, V pk | corner | THD through the switch, dB | THD through 1 uOhm, dB | difference residual (switch - link), dB re the signal | level change, dB |")
    say("|---|---|---|---|---|---|---|")
    ok = True
    amp = A["rail"] - 3.0
    for f0 in (40.0, 1000.0):
        ncyc = 4 if f0 < 100 else 20
        tset = 20e-3
        tstop = tset + (ncyc + 2) / f0
        step = 1 / f0 / 4000
        for c in ("typ", "worst"):
            out = {}
            for kind in ("sw", "link"):
                link = "XSW la 0 a b SPKSW\n" if kind == "sw" else "RLK a b 1u\n"
                # the LED on from the operating point (no uic): the switch closed and settled before the sine starts, no switching
                # event in the run (the driver's turn-off switch W1 stalls ngspice's timestep at this run's tight tolerances)
                body = f"VLED lv 0 30\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\n" + f"VS s0 0 SIN(0 {amp} {f0} {tset})\nRZ s0 a {A['zamp']}\n{link}" + speaker("b")
                t, (ib,) = run(f"thd_{int(f0)}_{c}_{kind}", body, ["i(VS)"], tstop, step, c, "reltol=1e-7 abstol=1e-10 vntol=1e-9 method=gear maxord=2", uic=False)
                k = t > tset + 1 / f0
                out[kind] = thd(t[k], -ib[k], f0, ncyc)
            a1, hs, y1 = out["sw"]; a2, hl, y2 = out["link"]
            ths = 10 * math.log10(sum(h * h for h in hs) + 1e-30); thl = 10 * math.log10(sum(h * h for h in hl) + 1e-30)
            resid = 10 * math.log10(sum((hs[i] * a1 - hl[i] * a2) ** 2 for i in range(len(hs))) / a2 ** 2 + 1e-30)
            lvl = 20 * math.log10(a1 / a2)
            ok &= resid < -100
            say(f"| {f0:g} | {amp:.1f} | {c} | {ths:.1f} | {thl:.1f} | {resid:.1f} | {lvl:+.4f} |")
    return ok


def check4():
    say("\n## 4. The inductive break: the switch opens a DC fault (the rail into the speaker) at t = 20 ms")
    say("| fault, V | corner | current at opening, A | clamp (a - b) peak, V | MOSFET Vds peak, V | TVS peak power, W | TVS energy, mJ | "
        "worst TVS window (mean power / Fig. 1 rating at that width, derated to Tamb) | MOSFETs' energy, mJ | speaker after opening, V | pass |")
    say("|---|---|---|---|---|---|---|---|---|---|---|")
    ok = True
    t_ = sw.tvs_for(A["rail"])
    for vf in (A["rail"], -A["rail"]):
        for c in ("typ", "worst"):
            body = led(t_on=0.1e-3, t_off=20e-3) + f"VS a0 0 {vf}\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
            cols = ["v(a)", "v(b)", "v(xsw.s)", "i(VS)", "v(xsw.t1)", "v(xsw.t2)"]
            t, (va, vb, vs, ivs, vt1, vt2) = run(f"brk_{c}_{vf:+g}", body, cols, 60e-3, 1e-6, c)
            itvs = (vt1 - vt2) / float(sw.tvs_model(t_, c)[1])
            k = t > 19.9e-3; ko = t > 20e-3
            i0 = float(np.interp(19.99e-3, t, -ivs))
            vab = va - vb; vds_a = va - vs; vds_b = vb - vs
            ptvs = np.abs(vab * itvs)
            pk = float(ptvs[k].max())
            # the TVS against Fig. 1 over every pulse width: the largest mean power in any window of width w, against PPPM(w) derated
            tu = np.arange(19.9e-3, t[-1], 0.2e-6); pu = np.interp(tu, t, ptvs); cs = np.concatenate([[0], np.cumsum(pu) * 0.2e-6])
            worst = (0, 0, 0)
            for w in np.logspace(-6, -1.7, 40):
                n = int(round(w / 0.2e-6))
                if n < 1 or n >= len(pu): continue
                pm = float(((cs[n:] - cs[:-n]) / (n * 0.2e-6)).max()); rt = sw.interp(sw.TVS_PPPM, w, log=True) * sw.interp(sw.TVS_DERATE, A["tamb"])
                if pm / rt > worst[0]: worst = (pm / rt, w, pm)
            e_tvs = float(_trapz(ptvs[k], t[k]))
            e_fet = float(_trapz(np.abs(vab[k] * (-ivs[k]) - vab[k] * itvs[k]), t[k]))   # the switch path's share (the current not in the TVS)
            vds = float(max(np.abs(vds_a[k]).max(), np.abs(vds_b[k]).max()))
            p = vds < sw.VDSS and worst[0] < 1; ok &= p
            say(f"| {vf:+.2f} | {c} | {i0:.2f} | {float(np.abs(vab[k]).max()):.1f} | {vds:.1f} | {pk:.0f} | {e_tvs * 1e3:.1f} | "
                f"{worst[2]:.0f} W over {worst[1] * 1e6:.0f} us = {worst[0] * 100:.0f} % | {e_fet * 1e3:.3f} | "
                f"{float(vb[ko].min()):+.1f} / {float(vb[ko].max()):+.1f} | {'yes' if p else 'NO'} |")
    say("(After the electrical kick the speaker's cone, held off-centre by the DC, swings back: its motional EMF drives the clamp for a few "
        "ms more. That is most of the TVS energy.)")
    say(f"(IRLB4030 EAS 305 mJ, single pulse; {t_[0]}: 600 W 10/1000 us, Fig. 1 / Fig. 2)")
    return ok


def check5():
    say("\n## 5. Switching: the LED on at 1 ms (off at 40 ms), the amp's output at rest (0 V behind zamp)")
    say("| corner | LED on -> VGS 4.5 V, ms | -> VGS 90 % of final, ms | final VGS, V | LED off -> VGS 1.0 V, us | speaker peak at turn-on, mV | at turn-off, mV | "
        "open switch: 20 V pk 1 kHz at a, speaker level, dB | slow off (the LED ramped down over 2 ms and left at 0.1 uA, as a Darlington "
        "turning off leaves it): LED < 1 uA -> VGS 1.0 V, us |")
    say("|---|---|---|---|---|---|---|---|---|")
    ok = True
    for c in ("typ", "worst"):
        body = led(t_on=1e-3, t_off=40e-3) + f"VS a0 0 0\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
        t, (vg, vs, vb) = run(f"sw_{c}", body, ["v(xsw.g)", "v(xsw.s)", "v(b)"], 45e-3, 1e-6, c)
        vgs = vg - vs
        t45 = t[np.argmax(vgs > 4.5)] - 1e-3
        fin = vgs[(t > 30e-3) & (t < 39e-3)].mean()
        t10 = t[np.argmax(vgs > 0.9 * fin)] - 1e-3
        k = t > 40e-3; t1 = t[k][np.argmax(vgs[k] < 1.0)] - 40e-3
        pon = float(np.abs(vb[(t > 1e-3) & (t < 39e-3)]).max()); poff = float(np.abs(vb[t > 40e-3]).max())
        body = led(t_on=1.0, t_off=2.0) + f"VS a0 0 SIN(0 20 1k)\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b")
        t, (vb2, va2) = run(f"leak_{c}", body, ["v(b)", "v(a)"], 10e-3, 1e-6, c)
        k = t > 5e-3; lk = 20 * math.log10(float(np.abs(vb2[k]).max()) / 20)
        # the LED from 30 V through its resistor, ramped down to 0.9 V over 2 ms from 10 ms (0.1 uA left: an off driver's leakage, never
        # exactly 0 A): the fast turn-off must still engage (VOM1271 doc. 83469 rev. 1.9 p. 2, Switching Characteristics: toff 65 us typ)
        body = (f"VLED lv 0 PWL(0 0 1m 0 1.01m 30 10m 30 12m 0.9)\nRLED lv la {(30 - 1.45) / A['iled']:.1f}\n"
                f"VS a0 0 0\nRZ a0 a {A['zamp']}\nXSW la 0 a b SPKSW\n" + speaker("b"))
        t, (vg3, vs3, il3) = run(f"slow_{c}", body, ["v(xsw.g)", "v(xsw.s)", "i(VLED)"], 16e-3, 1e-6, c)
        k = t > 10e-3; il3 = -il3
        tl = t[k][np.argmax(il3[k] < 1e-6)] if (il3[k] < 1e-6).any() else None
        tg = t[k][np.argmax((vg3 - vs3)[k] < 1.0)] if ((vg3 - vs3)[k] < 1.0).any() else None
        slow = (tg - tl) * 1e6 if (tl is not None and tg is not None) else float("inf")
        ok &= pon < 1e-3 and lk < -60 and slow < 500
        say(f"| {c} | {t45 * 1e3:.2f} | {t10 * 1e3:.2f} | {fin:.2f} | {t1 * 1e6:.0f} | {pon * 1e3:.3f} | {poff * 1e3:.3f} | {lk:.1f} | "
            f"{slow:.0f} |")
    return ok


REST_NODES = {"uh20": ["pracn", "prt", "prdc", "prqbb"], "rickhouse": ["pdf", "pdl", "pdb"]}


def det_run(name, vf, bf, tf, tstop, ic=None):
    """the reference protection driving the switch: ideal + reservoir (rail_nom) and secondary, po stepped to vf at tf"""
    top = A["topology"]
    m = sw.support_models()
    if bf: m = m.replace("Bf=242.6", f"Bf={bf:g}"); assert f"Bf={bf:g}" in m
    vac = A["vac_pk"] or A["rail_nom"] + 1.8
    src = f"VP vp 0 {A['rail_nom']}\nBPO po 0 V=(time>{tf})*({vf})\n"
    if top == "uh20": src += f"VSA sta 0 SIN(0 {vac} 60)\nVSB stb 0 SIN(0 {-vac} 60)\n"
    body = m + src + sw.detector(top, rled=DES["rled"], **DET) + "XSW la lk po spk SPKSW\n" + speaker("spk")
    if ic: body += ".ic " + " ".join(f"v({k})={v:.6g}" for k, v in ic.items()) + "\n"
    nodes = REST_NODES.get(top, [])
    cols = ["v(xsw.g)", "v(xsw.s)", "i(VLED)"] + [f"v({n})" for n in nodes]
    # the VOM1271's hard switches (Vishay's W1 / S1) can stall ngspice's timestep where the LED current creeps through W1's thresholds
    # (a slow Darlington turn-on): the same circuit is retried under other integration settings, which change nothing in it
    for k_, opts in enumerate(("method=gear reltol=1e-4 abstol=1e-10", "reltol=1e-4 abstol=1e-10", "method=gear reltol=1e-4 abstol=1e-9")):
        try:
            t, c = run(name, body, cols, tstop, 100e-6, "typ", opts); break
        except SystemExit:
            if k_ == 2: raise
    return t, c[0] - c[1], c[2], dict(zip(["xsw.g", "xsw.s"] + nodes, [float(x[-1]) for x in [c[0], c[1]] + c[3:]]))


def check6():
    top = A["topology"]
    say(f"\n## 6. The detector's DC trip threshold (detector(\"{top}\"){', ' + A['det'] if A['det'] else ''}; RLED {DES['rled']:g} ohm "
        f"from {A['rail_nom']:g} V): DC on po after the switch has closed, trip = VGS < 1.0 V within {A['obs']:g} s; bisection to 10 mV")
    t, vgs, il, rest = det_run("det_rest", 0.0, None, 1e3, 15.0)
    ok = vgs[-1] > 4.5
    tc = t[np.argmax(vgs > 4.5)] if (vgs > 4.5).any() else None
    say(f"Cold start: the switch closes (VGS 4.5 V) at {tc:.2f} s; at rest VGS {vgs[-1]:.2f} V, LED {il[-1] * 1e3:.2f} mA" if tc is not None
        else f"Cold start: the switch never closed (VGS {vgs[-1]:.2f} V at 15 s)")
    if not ok: return False
    tf = 1.0; tstop = tf + A["obs"]
    say("| beta | + DC: trips from, V | holds at, V | trip time at the threshold, s | - DC: trips from, V | holds at, V | trip time, s |")
    say("|---|---|---|---|---|---|---|")
    res = {}
    for bf in (None, 100.0, 300.0):
        row = []
        for sgn in (+1, -1):
            def trip(v):
                t, vgs, _, _ = det_run("det", sgn * v, bf, tf, tstop, rest)
                if vgs[(t > 0.5) & (t < tf)].min() < 4.5: raise SystemExit(f"switch not closed before the fault (beta {bf}, {sgn * v} V)")
                k = (t > tf) & (vgs < 1.0)
                return float(t[k][0] - tf) if k.any() else None
            lo, hi = 0.2, 2.0
            if trip(lo) is not None: row += [f"below {sgn * lo:+.2f}", "", ""]; ok = False; continue
            th = trip(hi)
            while th is None and hi < 20: lo, hi = hi, hi * 2; th = trip(hi)
            if th is None: row += ["none to 20 V", "", ""]; ok = False; continue
            last = th
            while hi - lo > 0.01:
                mid = (lo + hi) / 2; tm = trip(mid)
                if tm is None: lo = mid
                else: hi, last = mid, tm
            row += [f"{sgn * hi:+.3f}", f"{sgn * lo:+.3f}", f"{last:.2f}"]; res[(bf, sgn)] = hi
        say(f"| {bf or 242.6:g} | " + " | ".join(row) + " |")
    if res:
        say(f"Spread over beta: + {min(v for (b, s), v in res.items() if s > 0):.3f}-{max(v for (b, s), v in res.items() if s > 0):.3f} V, "
            f"- {min(v for (b, s), v in res.items() if s < 0):.3f}-{max(v for (b, s), v in res.items() if s < 0):.3f} V")
    return ok


if __name__ == "__main__":
    ch = {int(c) for c in A["checks"].split(",") if c}
    say(f"# Speaker switch check: rail {A['rail_nom']:g} V nominal / {A['rail_hi']:g} V at +10 % (no load); RLED {DES['rled']:g} ohm: LED "
        f"{A['iled_min'] * 1e3:.1f} / {A['iled'] * 1e3:.1f} / {DES['i_hi'] * 1e3:.1f} mA (-10 % / nominal / +10 %); amp output "
        f"{A['zamp'] * 1e3:.1f} mOhm; speaker Re {A['re']:g} / Le {A['le'] * 1e3:.2f} mH, motional {A['motional'] or 'none'}; worst corner "
        f"at {A['tamb']:g} C; TVS {sw.tvs_for(A['rail'])[0]}; detector {A['topology']}")
    r = {}
    if 1 in ch: r["vds"] = check1()
    if 2 in ch: r["rds"], rw = check2()
    if 3 in ch: r["thd"] = check3()
    if 4 in ch: r["break"] = check4()
    if 5 in ch: r["switching"] = check5()
    if 6 in ch: r["detector"] = check6()
    say("\n" + " ".join(f"{k}: {'PASS' if v else 'FAIL'}" for k, v in r.items()))
    if A["out"]: open(A["out"], "w").write("\n".join(LINES) + "\n")
    sys.exit(0 if all(r.values()) else 1)
