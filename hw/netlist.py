"""The whole amplifier as an ngspice netlist, for any knob setting, from the part values in design.py. Effects loop out,
or in (loop=(gL, gR)): the send buffer, then the DSP as a behavioural block (each return = its gain x the send; the
converters and the effects are not circuit), the two return stages and both power sections in full on the shared supply. The class AB power amp is a behavioural block with the plug-in's own
definition (open-circuit gain GV through an 80 kHz pole, output resistance RO, clipping 2.5 V inside each rail); every
other part is a component: J201s (vendor model), the Clip strings (LED + 1N4007 models), resistors, capacitors,
the speaker's electrical model, the feedback and presence network, the rails and the sag circuit."""
import hashlib, math, os, re, shutil, subprocess, sys, tempfile, numpy as np
import design
import ngrun as _NG   # (2026-12-23) the family's runner and stamp (ngrun.py, treestamp.py: copied by hash, ngrun.ORIGIN.txt)
import treecheck as _TC   # (2026-12-23) what the family stamp does not look at in this tree's layout
D = design.D
H = os.path.dirname(os.path.abspath(__file__))
def _custom(xs, ys):   # as Rootstock CustomTaper: monotone cubic Hermite through fixed points (Fritsch & Carlson), C1
    N = len(xs); d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(N - 1)]; m = [0.0] * N; m[0] = d[0]; m[-1] = d[-1]
    for i in range(1, N - 1): m[i] = 0.0 if d[i - 1] * d[i] <= 0 else 0.5 * (d[i - 1] + d[i])
    for i in range(N - 1):
        if d[i] == 0: m[i] = m[i + 1] = 0.0; continue
        a, b = m[i] / d[i], m[i + 1] / d[i]; s = a * a + b * b
        if s > 9: q = 3 / math.sqrt(s); m[i] = q * a * d[i]; m[i + 1] = q * b * d[i]
    def f(v):
        if v <= xs[0]: return ys[0]
        if v >= xs[-1]: return ys[-1]
        i = 0
        while i < N - 2 and v > xs[i + 1]: i += 1
        h = xs[i + 1] - xs[i]; u = (v - xs[i]) / h; u2 = u * u; u3 = u2 * u
        return (2 * u3 - 3 * u2 + 1) * ys[i] + (u3 - 2 * u2 + u) * h * m[i] + (-2 * u3 + 3 * u2) * ys[i + 1] + (u3 - u2) * h * m[i + 1]
    return f
def clamp(x, lo, hi): return max(lo, min(hi, x))
def soft_ends(x, lo, hi):   # as Hanwell.h softEnds (1.4): a pot's end stops eased to C1 (equal to clamp at the ends and from 2 lo to 1 - 2 (1 - hi))
    x = clamp(x, 0, 1); e = 1 - hi
    if x < 2 * lo: return lo + x * x / (4 * lo)
    if x > 1 - 2 * e: return hi - (1 - x) ** 2 / (4 * e)
    return x
# (1.4, no digital pots) the knobs are plain pots, as Hanwell.h Pots (hardware/design.py, the pots block): P11A modules, linear, L and F
def pot_l(x): x = clamp(x, 0, 1); return (D["POT_LK"] ** x - 1) / (D["POT_LK"] - 1)
def par(a, b): return a * b / (a + b)
def pres_law(x): return _custom([0, 0.25, 0.5, 0.75, 1], [0, *D["PRES_LAW"], 1])(clamp(x, 0, 1))   # as Hanwell.h Pots::presenceR: the travel of the 400:1 law
def sag_share(x): x = clamp(x, 0, 1); return par(D["SAG_RMOD"] * x + 1e-9, D["SAG_RPAR"]) / par(D["SAG_RMOD"], D["SAG_RPAR"])   # as Hanwell.h Pots::sagR: a linear section with SAG_RPAR across it
def bass_law(x):   # as Hanwell.h Pots::bass: a monotone cubic in log(share / BASS_LAW_C + 1)
    c = D["BASS_LAW_C"]; return c * (math.exp(_custom([0, *D["BASS_LAW_X"]], [0, *(math.log(v / c + 1) for v in D["BASS_LAW"])])(clamp(x, 0, 1))) - 1)
def gain_lo(r): return par(par(D["R_GUP"] * r + 1e-9, D["R_GQ"]) + D["R_GLP"] * pot_l(r) + D["R_GLA"], D["R_GLPAR"])
def gain_hi(r): return par(D["R_GUP"] * (1 - r) + D["R_GUS"], D["R_GUPAR"])
def gain_f(k): return soft_ends(clamp(k / 10, 0, 1), 1e-5, 1 - 1e-5)   # the Gain shaft's rotation (two rheostat modules: design.py, the pots block)
def pots(k):
    """every pot's circuit quantity at the knob dict k, as Hanwell.h Pots"""
    sg = k.get("sag", 2)
    xt = clamp(k.get("treble", 6) / 10, 0, 1); xm = soft_ends(clamp(k.get("middle", 5) / 10, 0, 1), 0.0005, 0.999)
    pr = pres_law(k.get("presence", 5) / 10)
    return dict(gA=gain_f(k.get("gain", 4)), mA=soft_ends(_custom([0, *D["L131_MASTER_LAW_X"]], [0, *D["L131_MASTER_LAW"]])(clamp(k.get("master", 5) / 10, 0, 1)), 0.0005, 0.9995), fa=soft_ends(pot_l(k.get("feedback", 5) / 10), 2e-5, 0.9995),
                t=soft_ends((D["R_TA"] * xt + D["R_TL"] * pot_l(xt)) / (D["R_TA"] + D["R_TL"]), 0.002, 0.998),
                b=soft_ends(bass_law(k.get("bass", 5) / 10), 0.001, 0.999),
                rmid=par(par(D["R_MIDA"] * xm, D["R_MIDAP"]) + D["R_MIDL"] * pot_l(xm), D["R_MIDPAR"]) + D["R_MIDMIN"],
                rpres=D["R_PRESPOT"] * (D["L131_PRES_K"] ** (1 - pr) - 1) / (D["L131_PRES_K"] - 1) + D["R_PRESMIN"],
                reff=D["SAG_REFF"] * sag_share(sg / 10) if sg >= 0.05 else 0.0)

def net_law_db(n, x):
    """as Hanwell.h netLawDb: one Gain-shaft module's law (dB) at the shaft's rotation x (design.py CLIP_NET_*)"""
    k = n[1] % 3; T = x if k == 0 else pot_l(x) if k == 1 else 1 - pot_l(1 - x); T = 1 - T if n[1] >= 3 else T
    if n[0] == 0: t = D["CLIP_NET_RM"] * T + 1e-9; g = 1 + (n[2] + t * n[3] / (t + n[3])) / n[5]
    else: r1 = n[2] + D["CLIP_NET_RM"] * T; r2 = n[3] + D["CLIP_NET_RM"] * (1 - T); g = (1 + r2 / n[5]) * (1 + r1 / n[4]) + r1 / n[5]
    return 20 * math.log10(n[6] * g)

OP_PARAMS = ("gbw", "sr", "a0", "p2", "dhi", "dlo", "ro", "renn", "iq")   # design.py OP_<part>, in this order
def op_stage(a, name, inp, inn, out, part, rails=("vop", "von")):
    """(1.4) one op-amp as the part on the BOM (design.py OP_<part>: the OPAMP macromodel, lm3886.lib) on the preamp's +-15 V (rails: or
    another pair, e.g. the regulators' outputs v15p / v15n for the Sag servo)"""
    # (2026-12-23) every op-amp on the macro's OPAMPX core, with the part's input range and output current limit (design.py OP_CM)
    m = D[f"OP_{part}"]; full = _FORM[0] != "plain"; cm = design.OP_CM[part]
    a(f"X{name} {inp} {inn} {out} {rails[0]} {rails[1]} {'OPAMPX' if full else 'OPAMP'} " + " ".join(f"{k}={float(v)!r}" for k, v in zip(OP_PARAMS, m))
      + (f" vcml={cm[0]} vcmh={cm[1]} isrc={cm[2]} isnk={cm[3]}" if full else "") + " " + design.op_table_params(part))   # (1.4) the family macro's supply tables (design.py OP_TABLES)
_FORM = [None]   # cir()'s op_form for the deck being built: "plain" is the comparison fixture (the netlist before 2026-12-23)

def net_stage(a, nm, nin, nout, n, x, sat, part="OPA2134", dc=False):
    """the Gain-shaft law's stage as parts: divider (rdt, rdb), a non-inverting OPA2134 (op_stage), the module (CLIP_NET_RM,
    split at its taper T(x)) in its feedback network. dc: its ground leg DC-coupled (the hold's path, 2026-12-23)"""
    k = n[1] % 3; T = x if k == 0 else pot_l(x) if k == 1 else 1 - pot_l(1 - x); T = 1 - T if n[1] >= 3 else T; RM = D["CLIP_NET_RM"]
    if n[7] > 0: a(f"R{nm}DT {nin} {nm}p {n[7]}"); a(f"R{nm}DB {nm}p 0 {n[8]}")
    else: a(f"R{nm}DT {nin} {nm}p 1e-3")
    op_stage(a, nm, f"{nm}p", f"{nm}f", nout, part)
    if dc: a(f"R{nm}IN {nm}f 0 {n[5]}")
    else: a(f"R{nm}IN {nm}f {nm}c {n[5]}"); a(f"C{nm}G {nm}c 0 {D['C_CLIPMOD']}")   # (1.4) unity DC gain
    if n[0] == 0: a(f"R{nm}S {nm}f {nm}j {n[2]}"); a(f"R{nm}M {nm}j {nout} {RM * T + 1e-3}"); a(f"R{nm}P {nm}j {nout} {n[3]}") if n[3] < 1e9 else None
    else: a(f"R{nm}1 {nout} {nm}j {n[2] + RM * T}"); a(f"R{nm}2 {nm}j {nm}f {n[3] + RM * (1 - T)}"); a(f"R{nm}3 {nm}j 0 {n[4]}")

def clip_switch(jub, gain):
    """(1.4) the Clip switch at the knob's setting (a position, 0 to the last) and the Gain knob (0-10): None at position 0 (the bypass deck),
    else the position's parts and the post's Gain-following stage's gain (hardware/design.py)"""
    s = int(round(clamp(jub, 0, len(D["CLIP_RF"]))))
    if s < 1: return None
    i = s - 1
    return dict(s=s, rf=D["CLIP_RF"][i], rhin=D["CLIP_RHIN"][i], rpost=D["CLIP_RPOST"][i], rb=D["HOLD_RB"][i], hpt=D["CLIP_HPT"][i],
                x=gain_f(gain), kp=10 ** (net_law_db(D["CLIP_NET_P"], gain_f(gain)) / 20))

def clip_post_gain(cs):
    """the post makeup's gain at the follower's divider: CLIP_RPOST / CLIP_RGP, then its Gain crossfade"""
    return 1.0 if cs is None else cs["rpost"] / D["CLIP_RGP"] * (1 + cs["hpt"] * (cs["kp"] - 1))

# the knobs cir() takes when a setting leaves them out (the verify scripts hand the plug-in the same, since its own defaults differ)
DEFAULTS = dict(gain=4, bass=5, middle=5, treble=6, presence=5, feedback=5, sag=2, master=5, jubilee=0, bright=0)

def sag_parts(a, k, reff, loop):
    """(1.4, 2026-12-16) the Sag servo in parts (design.py, THE SAG SERVO IN PARTS): both rails,
    the Linear FETs (k['lfc'] '12n' (default) or '650p'), every op-amp an OPA2140 on the +-15 V regulators' outputs. Nodes sg*."""
    a(f".include {H}/sag.lib")
    mlf = "MLF650" if k.get("lfc", "12n") == "650p" else "MLF12N"; R = ("v15p", "v15n")
    if k.get("sag_rails") == "own":   # TEST FIXTURE (the split-supply check, condition 2 (ii)): the servo's op-amps on their own ideal +-15 V,
        # so the shared regulators carry none of their current
        a(f"VSGOP sgop 0 {D['OP_RAIL']}"); a(f"VSGON sgon 0 {-D['OP_RAIL']}"); R = ("sgop", "sgon")
    if k.get("lf_kp"):   # (the reduction check's corners) the Linear FET's Kp other than its typical 20 A/V^2
        cg = {"MLF650": ("600p", "120p", "20p"), "MLF12N": ("11.9n", "1.5n", "80p")}[mlf]
        a(f".model MLFK VDMOS(Vto=3.3 Kp={float(k['lf_kp'])} Rd=1m Rs=0.5m Rg=44 Cgs={cg[0]} Cgdmax={cg[1]} Cgdmin={cg[2]} A=0.5 Cjo=8n Vj=0.7 M=0.5 Is=1e-9 N=1.3 Rb=1m BV=100 ksubthres=0.1)"); mlf = "MLFK"
    # TEST FIXTURES (the reduction check only; none is part of the circuit): sag_break 'p' / 'n' breaks that rail's loop at the error amp's
    # output for AC (1 MH closes it at DC, 1 MF injects AC 1 V on the shifter's side, node sgeb{r}); sag_fix_drop sets the drop the loop
    # holds (a DC current into the error amp's summing node); sag_fix_iload draws a DC load (A) from each rail that the droop does not sense
    fx_drop, fx_il = float(k.get("sag_fix_drop", 0) or 0), float(k.get("sag_fix_iload", 0) or 0)
    if fx_il: a(f"ISGFXP bpo 0 {fx_il}"); a(f"ISGFXN 0 bno {fx_il}")
    if k.get("sag_fix_istep"):   # a load step of that many A on each rail, on at 20 ms and off at 30 ms (1 us edges), unsensed
        st = float(k["sag_fix_istep"]); w = f"PWL(0 0 20m 0 20.001m {st} 30m {st} 30.001m 0)"; a(f"ISGSTP bpo 0 {w}"); a(f"ISGSTN 0 bno {w}")
    def op(n, i, m, o):
        op_stage(a, n, i, m, o, "OPA2140", R)
        if n[:3] in ("SGR", "SGS", "SGT", "SGM"): a(f"CF{n} {o} {m} {D['CFB']['SG']}")   # design.py CFB: the stages with kilohms in the feedback
    sh = max(reff / D["SAG_REFF"], 0.0) * par(D["SAG_RMOD"], D["SAG_RPAR"]); share = 1 / (1 / sh - 1 / D["SAG_RPAR"]) if sh > 0 else 0.0   # the Sag module's section as a rheostat (CCW end to wiper), SAG_RPAR across it
    trim = D["SAG_RIN_NOM"] - D["SAG_RTIN"]   # the taper leg's trimmer as calibrated
    # the standing-drop trimmer's wiper (calibration step 1: SAG_DSTAND at rest): the bias current SAG_DSTAND / 4 / SAG_REIN through SAG_RBIAS and the divider's own resistance
    vw = D["SAG_DSTAND"] / 4 * (D["SAG_RBIAS"] + par(D["SAG_RBD1"], D["SAG_RBD2"])) / D["SAG_REIN"] * (D["SAG_RBD1"] + D["SAG_RBD2"]) / D["SAG_RBD2"]
    # per channel: the cold-end shunt (RSNS, 0.1 ohm, in the power section) read by an inverting x10: sg{c} = -i (1 V/A)
    for c, sh in (("a", "sk"), ("b", "sk_2" if loop else "sk")):   # loop out: the second channel is the first one's twin
        a(f"RSGI{c} {sh} sgn{c} {D['SAG_RSH_IN']}"); a(f"RSGF{c} sgn{c} sg{c} {D['SAG_RSH_F']}"); op(f"SGA{c}", "0", f"sgn{c}", f"sg{c}")
    # the auxiliary gate supply for the + rail's follower: a pump (RPUMP 470, CPUMP 10 uF, two 1N4007 from the + winding end)
    # reduced as the reservoirs are, to its no-load voltage over the reservoir behind its source resistance; clamped at bp + 12 V
    if k.get("supply", "dc") == "mains":   # the pump itself: RPUMP 470, CPUMP 10 uF and two 1N4007 from the + winding end
        a("RSGPU mta sgpu 470"); a("CSGPU sgpu sgpx 10u"); a("DSGP1 bp sgpd D1N4007"); a("DSGP2 sgpx sgaux D1N4007")
        # TEST FIXTURE (the operating point only): the pump joins the winding through a switch closed at 1 ms (ngspice found no operating point
        # with the pump's floating middle node joined; the fixture stand-in below carries the auxiliary supply until the pump has charged)
        a("VSGPC sgpc 0 PWL(0 0 1m 0 1.001m 1)"); a("SSGPU sgpd sgpx sgpc 0 SWSGP"); a(".model SWSGP SW(Ron=1m Roff=1e12 Vt=0.5 Vh=0)")
        # TEST FIXTURE (the operating point only): the reduced pump through a diode, faded out from 0.05 to 0.25 s while the pump charges,
        # so the transient starts from a converged point; after 0.25 s the pump alone (the lead-in must run past 0.3 s)
        a(f"VSGAUX sgauxs bp PWL(0 {D['SAG_AUX_NL']} 0.05 {D['SAG_AUX_NL']} 0.25 0)"); a("DSGAUXH sgauxs sgauxh D1N4148"); a(f"RSGAUX sgauxh sgaux {D['SAG_AUX_R']}")
    else: a(f"VSGAUX sgauxs bp {D['SAG_AUX_NL']}"); a(f"RSGAUX sgauxs sgaux {D['SAG_AUX_R']}")
    a(f"CSGAUX sgaux bp {D['SAG_CAUX']}"); a("DSGAUX bp sgaux BZX79C12")
    for r, sgn, hi, lo, vr in (("p", 1, "bpo", "bp", "v15p"), ("n", -1, "bno", "bn", "v15n")):
        Q = lambda nm: f"sg{nm}{r}"
        for c in "ab":   # precision half-wave rectifier: + rail passes i > 0 (sg < 0) as +; - rail passes i < 0 as -
            a(f"RSGR1{r}{c} sg{c} {Q('rn'+c)} {D['SAG_RRECT']}"); a(f"RSGR2{r}{c} {Q('ro'+c)} {Q('rn'+c)} {D['SAG_RRECT']}"); op(f"SGR{r}{c}", "0", Q('rn'+c), Q('ru'+c))
            # (1.4, the leakage decision 2026-12-16) the two diodes are one BAV199 (a series pair, its common pin at the op-amp's
            # output): 5 nA at 25 C, 80 nA at 150 C against the 1N4148's 25 nA / 50 uA
            if r == "p": a(f"DSGR1{r}{c} {Q('ru'+c)} {Q('ro'+c)} BAV199"); a(f"DSGR2{r}{c} {Q('rn'+c)} {Q('ru'+c)} BAV199")
            else: a(f"DSGR1{r}{c} {Q('ro'+c)} {Q('ru'+c)} BAV199"); a(f"DSGR2{r}{c} {Q('ru'+c)} {Q('rn'+c)} BAV199")
        a(f"RSGS1{r} {Q('roa')} {Q('sm')} {D['SAG_RSUM']}"); a(f"RSGS2{r} {Q('rob')} {Q('sm')} {D['SAG_RSUM']}"); a(f"RSGSF{r} {Q('s')} {Q('sm')} {D['SAG_RSUM']}"); op(f"SGS{r}", "0", Q('sm'), Q('s'))
        # the taper stage: Rin the fixed resistor + the trimmer, Rf the Sag module's section
        a(f"RSGTI{r} {Q('s')} {Q('tl')} {D['SAG_RTIN']}"); a(f"RSGTT{r} {Q('tl')} {Q('tm')} {trim}"); a(f"RSGTF{r} {Q('t')} {Q('tm')} {max(share, 1e-3)}"); a(f"RSGTP{r} {Q('t')} {Q('tm')} {D['SAG_RPAR']}"); op(f"SGT{r}", "0", Q('tm'), Q('t'))
        a(f"RSGRC{r} {Q('t')} {Q('dr')} {D['SAG_RRC']}"); a(f"CSGRC{r} {Q('dr')} 0 {D['SAG_CRC']}"); op(f"SGF{r}", Q('dr'), Q('fb'), Q('fb'))
        # the clamp: 1k and an op-amp with a 1N4148 against the 4.00 V reference (a 0.1 % divider from the servo's regulator output)
        a(f"RSGVA{r} {vr} {Q('vr')} {D['SAG_RVA']}"); a(f"RSGVB{r} {Q('vr')} 0 {D['SAG_RVB']}")
        a(f"RSGCL{r} {Q('fb')} {Q('dc')} {D['SAG_RCL']}"); op(f"SGC{r}", Q('vr'), Q('dc'), Q('cu'))
        a(f"DSGC{r} {Q('dc')} {Q('cu')} D1N4148" if r == "p" else f"DSGC{r} {Q('cu')} {Q('dc')} D1N4148")
        # the difference amp on the pass device: + rail (bpo - bp) / 4 = -drop / 4; - rail (bno - bn) / 4 = +drop / 4
        a(f"RSGA1{r} {hi} {Q('dp')} {D['SAG_RDA']}"); a(f"RSGA2{r} {Q('dp')} 0 {D['SAG_RDB']}")
        a(f"RSGB1{r} {lo} {Q('dm')} {D['SAG_RDA']}"); a(f"RSGB2{r} {Q('dm')} {Q('m')} {D['SAG_RDB']}"); op(f"SGM{r}", Q('dp'), Q('dm'), Q('m'))
        # the error amp: inverting PI summer of D / 4 and the difference amp; a 1N4148 against wind-up; the standing-drop injection
        a(f"RSGE1{r} {Q('dc')} {Q('em')} {D['SAG_REIN']}"); a(f"RSGE2{r} {Q('m')} {Q('em')} {D['SAG_REIN']}")
        a(f"RSGEZ{r} {Q('em')} {Q('ez')} {D['SAG_RZ']}"); a(f"CSGEZ{r} {Q('ez')} {Q('e')} {D['SAG_CI']}"); op(f"SGE{r}", "0", Q('em'), Q('e'))
        a(f"DSGAW{r} {Q('em')} {Q('e')} BAV199" if r == "p" else f"DSGAW{r} {Q('e')} {Q('em')} BAV199")   # (1.4, leakage decision) one BAV199 half
        eo = Q('e')
        if k.get("sag_break") == r:
            eo = Q('eb'); a(f"LSGBRK{r} {Q('e')} {eo} 1e6"); a(f"CSGBRK{r} {eo} sginj 1e6"); a("VSGINJ sginj 0 DC 0 AC 1")
        if fx_drop:   # as a droop of (drop - SAG_DSTAND): + rail (drop - SAG_DSTAND) / 4 / SAG_REIN into the summing node; - rail out of it
            a(f"ISGFD{r} {'0 ' + Q('em') if r == 'p' else Q('em') + ' 0'} {(fx_drop - D['SAG_DSTAND']) / 4 / D['SAG_REIN']!r}")
        x = (sgn * vw + D["OP_RAIL"]) / (2 * D["OP_RAIL"])   # the trimmer's setting (its wiper's share of the way from v15n to v15p)
        a(f"RSGTBA{r} v15p {Q('tw')} {D['SAG_TRB'] * (1 - x)}"); a(f"RSGTBB{r} {Q('tw')} v15n {D['SAG_TRB'] * x}")
        a(f"RSGBD1{r} {Q('tw')} {Q('bd')} {D['SAG_RBD1']}"); a(f"RSGBD2{r} {Q('bd')} 0 {D['SAG_RBD2']}"); a(f"RSGBD3{r} {Q('bd')} {Q('em')} {D['SAG_RBIAS']}")
        # the level shifter and the pass device
        if r == "p":   # + rail: a source follower, drain at the reservoir; the gate held toward 15 V under the reservoir (RPD to a BZX79C15
            # reference, so it follows the reservoir's ripple) and lifted by a 2N5401 mirror from the auxiliary supply
            a(f"RSGBQ{r} {eo} {Q('qb')} {D['SAG_RBQ']}"); a(f"QSG{r} {Q('mb')} {Q('qb')} {Q('qe')} Q2N5551"); a(f"RSGEQ{r} {Q('qe')} 0 {D['SAG_REQ_P']}")
            a(f"RSGM1 sgaux {Q('me1')} {D['SAG_RMIR']}"); a(f"QSGM1 {Q('mb')} {Q('mb')} {Q('me1')} Q2N5401")
            a(f"RSGM2 sgaux {Q('me2')} {D['SAG_RMIR']}"); a(f"QSGM2 {Q('cp')} {Q('mb')} {Q('me2')} Q2N5401")
            a(f"DSGZR {Q('bz')} bp BZX79C15"); a(f"RSGZF {Q('bz')} 0 {D['SAG_RZF']}"); a(f"CSGZR {Q('bz')} bp {D['SAG_CZR']}"); a(f"RSGPD {Q('cp')} {Q('bz')} {D['SAG_RPD']}")
            a(f"RSGST{r} {Q('g')} {Q('cp')} {D['SAG_RSTOP']}"); a(f"VSGID{r} bp {Q('dd')} 0"); a(f"MSG{r} {Q('dd')} {Q('g')} bpo {mlf}")   # (VSGIDp: the device's current, a probe)
            a(f"DSGZA {Q('z')} {Q('g')} BZX79C12"); a(f"DSGZB {Q('z')} bpo BZX79C12")
        else:   # - rail: common source, source at the reservoir; a 2N5401 (a 2N3906 until 2026-12-23: 33.5 V of its 40 at 132 V mains) lifts the gate over RGS
            a(f"RSGBQ{r} {eo} {Q('qb')} {D['SAG_RBQ']}"); a(f"QSG{r} {Q('cn')} {Q('qb')} {Q('qe')} Q2N5401"); a(f"RSGEQ{r} {Q('qe')} 0 {D['SAG_REQ']}")
            a(f"VSGID{r} bno {Q('dd')} 0"); a(f"MSG{r} {Q('dd')} {Q('g')} bn {mlf}"); a(f"RSGGS{r} {Q('g')} bn {D['SAG_RGS_N']}"); a(f"DSGZ{r} bn {Q('g')} BZX79C12"); a(f"RSGST{r} {Q('g')} {Q('cn')} {D['SAG_RSTOP']}")
        for j in "12":   # each LM3886's supply-pin decoupling, behind its fuse
            hj = f"b{r}c" if j == "1" else f"b{r}c_2" if loop else hi; a(f"CSGD{r}{j} {hj} {Q('d'+j)} {D['SAG_CDEC']}"); a(f"RSGD{r}{j} {Q('d'+j)} 0 {D['SAG_CDEC_ESR']}"); a(f"CSGH{r}{j} {hj} 0 {D['SAG_CDEC_HF']}")

def cir(k, source, analysis, probes, two_channels=True, loop=None, save=None):
    """k: knob dict (gain, bass, middle, treble, presence, feedback, sag, jubilee (the Clip knob), master, bright). source: an ngspice
    source line body for VIN (e.g. 'SIN(0 0.1 220)' or 'DC 0 AC 1'). analysis: the .tran/.ac line. probes: wrdata list.
    loop: None (loop out: the Master drives the phase inverter; the second power section is the first one's twin) or the
    DSP's gains (gL, gR) from the send to each return. The second power section's nodes carry the suffix _2.
    save: (1.4) None keeps every vector (ngspice's default), or the vectors to keep (a .save line): long transients pass their
    probes, since run keeps every node of the whole amp in memory otherwise (gigabytes over a few seconds)."""
    un = set(k) - KNOWN
    if un: raise ValueError(f"unknown setting {sorted(un)}: a misspelled one used to build the default circuit without a word")
    if not 0.8 <= float(k.get("mains", 1.0)) <= 1.2: raise ValueError(f"mains {k['mains']!r} is a multiplier of the nominal supply (1.1 is 132 V), 0.8 to 1.2")   # (1.4) 132.0 once put the rails at 4500 V and the runs still finished
    _FORM[0] = k.get("op_form"); plain = _FORM[0] == "plain"
    if _FORM[0] not in (None, "plain"): raise ValueError(f"op_form {_FORM[0]!r}: plain, or leave it out")
    P = pots(k); gA, t, b, mA, fa, rpres = P["gA"], P["t"], P["b"], P["mA"], P["fa"], P["rpres"]
    jub = k.get("jubilee", 0); cs = clip_switch(jub, k.get("gain", 4)); at0 = False
    if k.get("clip0") not in (None, "full"): raise ValueError(f"clip0 {k['clip0']!r}: full, or leave it out")
    if cs is None and k.get("clip0") == "full":   # NAMED FORM clip0="full": position 0 with the Clip stage built too (its decks on position 1's contacts, the post tap at the string's top), both B cells dark
        at0 = True; cs = dict(clip_switch(1, k.get("gain", 4)), hpt=0.)
    reff = P["reff"]   # the Sag pot
    nch = 2 if two_channels else 1
    # NAMED CORNER spk_qms, spk_fs (family, 2026-12-24): the click rows' speaker, Qms 20 at 50 and 120 Hz, the rest as this amp's own
    qms, fs_ = float(k.get("spk_qms", D["SPK_QMS"])), float(k.get("spk_fs", D["SPK_FS"]))
    # and spk_qes, spk_re, spk_le: the EVM12L Classic (qms 4.37, qes 0.245, fs 55, re 5.4, le 1.27e-3), whose strong motor makes the largest kick when the speaker switch opens
    qes, spre, sple = float(k.get("spk_qes", D["SPK_QES"])), float(k.get("spk_re", D["SPK_RE"])), float(k.get("spk_le", D["SPK_LE"]))
    if not (1 <= qms <= 25 and 40 <= fs_ <= 150 and 0.15 <= qes <= 2 and 2 <= spre <= 16 and 1e-5 <= sple <= 5e-3): raise ValueError(f"speaker corner Qms {qms}, Qes {qes}, resonance {fs_} Hz, {spre} ohm, {sple} H: 1 to 25, 0.15 to 2, 40 to 150 Hz, 2 to 16 ohm, 10 uH to 5 mH")
    Res = spre * qms / qes; w0 = 2 * math.pi * fs_
    L = []
    a = L.append
    a("* Hanwell, solid state (generated by hardware/netlist.py from hardware/design.py)")
    a(f".include {H}/../extern/rootstock/hardware/spice/j201_ps.lib")   # the J201 with a smooth cutoff and the measured knee (J201MX: Parker-Skellern, ngspice level 2, Z = 8; Rootstock v0.4.0)
    a(f".include {H}/spice/diodes.lib")   # the Clip strings' red LEDs
    a(f".include {H}/opamp_macro.lib")   # (1.4, 2026-12-16) the family op-amp macro (Rickhouse's, by hash; was spice/lm3886.lib's OPAMP)
    a(f"VIN in 0 {source}")
    # supplies: the reservoirs bp, bn ((2026-12-16) bn at its true, negative voltage; until then the negative rail's magnitude)
    # (1.4) the regulators as parts (design.py REG_*): an LM317 / LM337 as a reference between OUT and ADJ, limited by its dropout from
    # its input; R1, R2, CADJ and its diode, the output cap; the input carries the output current (the reservoirs are loaded by it)
    vdo = D["REG_VDO"][1 if k.get("reg_vdo", "max") == "max" else 0]
    # (1.4) NAMED CORNER reg_tol="low" (the op-amp table's minimum supply): the LM317's reference at its sheet minimum 1.20 V, the LM337's
    # 1.213 V (TI LM317 SLVS044, LM337 SLVS047 / onsemi), R1 at +1 %, R2 at -1 %; else nominal
    lo_ = k.get("reg_tol") == "low"; vrp, vrn = (1.20, 1.213) if lo_ else (D["REG_VREF"], D["REG_VREF"]); r1_ = D["REG_R1"] * (1.01 if lo_ else 1.0); r2k_ = 0.99 if lo_ else 1.0
    def reg(nm, src, out, r2, neg=False):
        r2 = r2 * r2k_
        if not neg:
            a(f"B{nm} ro{nm} 0 V=min(V(ad{nm})+{vrp}, V({src})-{vdo})"); a(f"VS{nm} ro{nm} {out} 0")
            a(f"R1{nm} {out} ad{nm} {r1_}"); a(f"R2{nm} ad{nm} 0 {r2}"); a(f"I{nm} 0 ad{nm} {D['REG_IADJ']}")
            a(f"CA{nm} ad{nm} 0 {D['REG_CADJ']}"); a(f"DA{nm} ad{nm} {out} D1N4007"); a(f"CO{nm} {out} 0 {D['REG_COUT']}")
            a(f"BI{nm} {src} 0 I=I(VS{nm})")
        else:   # src is the negative reservoir (bn, negative); out is negative
            a(f"B{nm} ro{nm} 0 V=max(V(ad{nm})-{vrn}, V({src})+{vdo})"); a(f"VS{nm} ro{nm} {out} 0")
            a(f"R1{nm} {out} ad{nm} {r1_}"); a(f"R2{nm} ad{nm} 0 {r2}"); a(f"I{nm} ad{nm} 0 {D['REG_IADJ_N']}")
            a(f"CA{nm} ad{nm} 0 {D['REG_CADJ']}"); a(f"DA{nm} {out} ad{nm} D1N4007"); a(f"CO{nm} {out} 0 {D['REG_COUT']}")
            a(f"BI{nm} 0 {src} I=-I(VS{nm})")
    a(f"VAUX vaux 0 {D['VAUX_DC']}"); reg("RPRE", "vaux", "vpre", D["REG_R2_PRE"])
    def df(k):   # (1.4) a J201's drain feed from the +30 V rail: R_DF into C_DF (HW_NODF: straight from the rail, as until 1.4)
        if os.environ.get("HW_NODF"): return "vpre"
        a(f"RDF{k} vpre vdf{k} {D['R_DF']}"); a(f"CDF{k} vdf{k} 0 {D['C_DF']}"); return f"vdf{k}"
    if k.get("supply", "dc") == "mains":   # (2026-12-16) the mains supply: the named transformer's windings (design.py MAIN_TX; k['mains'] x, at
        # k['mains_hz'], 60 by default; each with its own resistance and R_SEC), the bridge into the reservoirs (10 mF, 10 mohm ESR); each winding starts
        # at its peak so the operating point finds the reservoirs charged
        tw_ = design.MAIN_TX["windings"]["sec1"]; pk = round(tw_[0] * 2 ** 0.5, 4) * float(k.get("mains", 1.0)); hz = float(k.get("mains_hz", 60))
        if k.get("mains_off"):   # TEST FIXTURE (power events): the mains stops at that time (s), a 10 us edge, the windings then at 0 V
            w_ = f"cos(6.283185307179586*{hz}*time)*0.5*(1-tanh((time-{float(k['mains_off'])!r})/5e-6))"
            a(f"BMNA mna 0 V={pk}*{w_}"); a(f"BMNB mnb 0 V={-pk}*{w_}")
        else: a(f"VMNA mna 0 SIN(0 {pk} {hz} 0 0 90)"); a(f"VMNB mnb 0 SIN(0 {pk} {hz} 0 0 270)")
        a(f"RMNA mna mfa {tw_[1]}"); a(f"RMNB mnb mfb {tw_[1]}"); a(f"RSCA mfa mta {D['R_SEC']}"); a(f"RSCB mfb mtb {D['R_SEC']}"); a(".model DBRG D(IS=2e-9 N=1.75 RS=0.012)")   # the winding, its fuse, R_SEC, the bridge (GBU8D's curve)
        a("DMNA mta bp DBRG"); a("DMNB mtb bp DBRG"); a("DMNC bn mta DBRG"); a("DMND bn mtb DBRG")
        cr_ = D["CRES"] * (0.8 if k.get("cres") == "low" else 1.0)   # NAMED CORNER cres="low": the reservoirs at their -20 % tolerance
        a(f"CBP bp bpe {cr_}"); a("RBPE bpe 0 10m"); a(f"CBN bn bne {cr_}"); a("RBNE bne 0 10m")
    else:
        vnl_ = D['VNL'] * float(k.get("mains", 1.0))   # (1.4) the DC supply follows the mains form too (0.9: low mains)
        a(f"VNLP nlp 0 {vnl_}"); a(f"RSP nlp bp {D['RSRC']}"); a(f"CBP bp 0 {D['CRES']}")
        a(f"VNLN nln 0 {-vnl_}"); a(f"RSN nln bn {D['RSRC']}"); a(f"CBN bn 0 {D['CRES']}")
    if loop:   # both power sections in full
        lp, ln = "(max(I(VSENSE),0) + max(I(VSENSE_2),0))", "(max(-I(VSENSE),0) + max(-I(VSENSE_2),0))"
    else:
        lp, ln = f"({nch}*max(I(VSENSE),0))", f"({nch}*max(-I(VSENSE),0))"
    sp, sn = lp, ln   # (1.4) the droop's sense: the LM3886s' output currents (their cold-end shunts), each rail's half
    # (1.4) the JFET rail's feed (RFEED, both channels' stages) is drawn through the + pass device from the + reservoir; not in the sense
    sagparts = os.environ.get("HW_SAG", k.get("sag_form", "reduced")) == "parts"
    # (1.4, 2026-12-16) both LM3886s' quiescent current (design.py lm3886_iq: SNAS091C p. 9 Fig. 6, 25 C), a function of the rails they
    # sit on (bpo / bno, so a power event sees nothing below +-3.8 V, about 10 mA a chip at +-8 V, then the step); the table's level
    # (50 mA typ at +-28 V); named corner lm_iq="max" (the table's 85 mA maximum at +-28 V). At the idle rail it equals D["IQ"] (verify/iq_consistency.py).
    _qk = design.LM3886_IQ_MAXK if k.get("lm_iq") == "max" else design.LM3886_IQ_TYPK   # the figure's shape, the table's level
    if k.get("lm_iq") not in (None, "typ", "max"): raise ValueError(f"lm_iq corner {k.get('lm_iq')!r}: typ or max")
    iq1 = "({!r}*pwl(abs(V(bpo)-V(bno))/2, {}))".format(_qk, ", ".join(f"{v:g}, {i:g}" for v, i in design.LM3886_IQ_FIG6))   # one chip
    # (1.4, 2026-12-16, decision) the simulated LM3886 (XPA) sits on the real rails bpo / bno, so its quiescent current
    # (the family macro's iq x q table: the same curve) and its output current are drawn there, once. BCH2P / BCH2N now carry only what is
    # not simulated: the second channel's chip when one power section stands for two (nch 2, not loop: the same quiescent and output
    # current as the simulated one); in the loop form (both sections built) nothing. Before, the macro sat on behavioral copies of the
    # rails (BVP / BVN) and BCH2P / BCH2N carried every chip's quiescent and output current: the one-section form's x nch scaling put both
    # chips' draw in one place (no solver reason is recorded for it), but its output diodes and any current in a power event would have
    # come from those copies, not the reservoirs.
    twin = 0 if loop else nch - 1
    lp1, ln1 = "max(I(VSENSE),0)", "max(-I(VSENSE),0)"
    if not sagparts:
        # Sag (1.4, relay-less), the reduction (the engine's form): the servoed pass devices give rails bpo, bno = the reservoir less
        # D + SAG_DSTAND at every setting (D = 0 at Sag 0; at most SAG_DMAX, the clamp); the Linear FETs' on-resistance never sets the drop
        ca = 1e-6
        for o_, r_, d_, s_, sg_ in (("bpo", "bp", "dp", sp, -1), ("bno", "bn", "dn", sn, 1)):
            a(f"BT{d_} t{d_} 0 V={reff}*{s_}")   # the droop the rail's sensed load current asks for
            # (2026-12-17) the lag as a resistor (was a behavioral current (V(t) - V(d)) / R, the same equation): a linear DC path, so the
            # node stays regular under source stepping (optab2 on bafaf5d died 'singular matrix: check nodes dn and dp')
            a(f"R{d_} t{d_} {d_} {D['SAG_TAU'] / ca!r}"); a(f"C{d_} {d_} 0 {ca}")
            a(f"BF{o_} {o_}x 0 V=V({r_}) {'-' if sg_ < 0 else '+'} (min(V({d_}), {D['SAG_DMAX']}) + {D['SAG_DSTAND']})")
            a(f"VS{o_.upper()} {o_}x {o_} 0")   # (1.4) every load on the rail (the LM3886, RFEED), reflected onto the reservoir below
        # the reduction's pass devices are ideal sources: what the loads draw from bpo / bno is drawn from the reservoirs bp / bn
        a(f"BCH2P bp 0 I=I(VSBPO)" + (f" + {twin}*({iq1} + {lp1})" if twin else "")); a(f"BCH2N 0 bn I=-I(VSBNO)" + (f" + {twin}*({iq1} + {ln1})" if twin else ""))
    else:
        sag_parts(a, k, reff, loop)
        if twin: a(f"BCH2P bpo 0 I={twin}*({iq1} + {lp1})"); a(f"BCH2N 0 bno I={twin}*({iq1} + {ln1})")   # the second channel's chip
    rp, rn = "bpo", "bno"
    a(f"RFEED {rp} vj {D['RFEED']}"); a(f"CJ vj 0 {D['CJ']}")
    a(f"REMU vj vemu {D['EMU_DIV_R']}"); a(f"CEMU vemu 0 {D['EMU_DIV_C']}")
    if nch == 2 and not loop:   # the second channel's quiescent JFET-rail load (same as this one's at rest)
        a("BJ2 vj 0 I=(V(vj)-V(pa))/" + f"{D['PI_RDA']} + (V(vj)-V(pb))/{D['PI_RDB']}")
        a("BE2 vemu 0 I=(V(vemu)-V(ea))/" + f"{D['PW_RD']} + (V(vemu)-V(eb))/{D['PW_RD']}")
    if os.environ.get("HW_NODF"): a(f"VBIAS vb 0 {D['PW_BIAS']}")
    else:   # (1.4) the gate bias as built: a divider from the +30 V rail with C_VB across its bottom leg
        a(f"RVBT vpre vb {D['R_VBT']}"); a(f"RVBB vb 0 {D['R_VBB']}"); a(f"CVB vb 0 {D['C_VB']}")
    sw = D["BUF_SWING"]
    def sat(x):   # as Hanwell.h buf(): linear to the swing less the knee, then a soft knee (slope 1 / (1 + t)^2) toward the swing; (1.4) the
        # swing is the op-amps' real rails less 1.5 V (BUF_SWING at the nominal 15 V), each side its own
        kn = D["BUF_KNEE"]; dr = D["OP_RAIL"] - sw
        hp, hn = f"(V(vop)-{dr + kn})", f"(-V(von)-{dr + kn})"
        side = lambda u, l: f"(({u}) <= {l} ? ({u}) : {l} + {kn}*(({u})-{l})/{kn}/(1+(({u})-{l})/{kn}))"
        return f"(({x}) >= 0 ? {side(x, hp)} : -{side(f'-({x})', hn)})"
    def tnet(nm, ra_end, rb_end, ra=None):   # (1.4) the Clip's NTC T network (design.py): Ra, Rb in series, the shunt CLIP_TRSER + NTC (at k's temp_c, 25 C)
        a(f"RTA{nm} {ra_end} tm{nm} {ra or D['CLIP_TRA']}"); a(f"RTB{nm} tm{nm} {rb_end} {D['CLIP_TRB']}")
        a(f"RTS{nm} tm{nm} tn{nm} {D['CLIP_TRSER']}"); a(f"RNTC{nm} tn{nm} 0 {design.ntc_r(float(k.get('temp_c', 25.0)))!r}")
    def stage_g(name, inp, out, part, rf, rg):   # a non-inverting stage, gain 1 + rf / rg
        pin = f"{name}q" if name == "BU5" else out; op_stage(a, name, inp, f"{name}f", pin, part); a(f"R{name}F {out} {name}f {rf}"); a(f"R{name}G {name}f 0 {rg}")
        a(f"CF{name} {pin} {name}f {D['CFB'][name.replace('BU', 'B')]}")   # design.py CFB
        if pin != out: a(f"RSER{name} {pin} {out} {D['R_OSER']}")
    def buffer(name, node, out, gain=1.0):   # AC-coupled buffer: C_BUFIN 47 nF into R_BUFIN 10M, then the op-amp (an OPA2134 half) at this gain
        b1 = name == "BU1"   # V1's: C_B1IN 470 nF into R_B1IN 1M
        a(f"C{name} {node} {name}i {D['C_B1IN' if b1 else 'C_BUFIN']}"); a(f"R{name} {name}i 0 {D['R_B1IN' if b1 else 'R_BUFIN']}")
        if plain: a(f"B{name} {out} 0 V={sat(f'{gain!r}*V({name}i)' if gain != 1.0 else f'V({name}i)')}")
        elif gain == 1.0: op_stage(a, name, f"{name}i", out, out, "OPA2134")
        else: stage_g(name, f"{name}i", out, "OPA2134", D["R_B1F"], D["R_B1G"])
    def follow(name, node, out, part):   # a unity follower, DC-coupled
        if plain: a(f"B{name} {out} 0 V={sat(f'V({node})')}")
        else: op_stage(a, name, node, out, out, part)
    def wiper_follower():   # WF, DC-coupled at the Gain wiper, at every Clip position: makes up the drop ahead of the pot (design.py R_GSRCT)
        if plain: op_stage(a, "WF", "w", "wb", "wb", "OPA2140")
        elif cs is None: stage_g("BU5", "w", "wb", "OPA2182", D["R_WFF"], D["R_WFG"])   # (2026-12-25) the Clip buffer itself: one follower on the wiper, not two. Hot, the second one's input current through the wiper's 59k was the larger part of the click when a Clip deck came late
    # input buffer, pad, V1
    # (1.4) the op-amps' rails (the preamp's 30 V supply about its middle, the signal ground), then the input buffer (an OPA2134 half at the
    # jack: C_JIN into R_JBIAS, R_JBLEED from the tip) into the low-impedance pad and J1's gate stopper
    # (1.4, decided 2026-12-16) the op-amps' +-15 V: the regulator pair from the main reservoirs, each rail through R_OPF / C_OPF
    reg("RP15", "bp", "v15p", D["REG_R2_OP"]); reg("RN15", "bn", "v15n", D["REG_R2_OP"], neg=True)
    if k.get("op_rails_wide"):   # TEST FIXTURE (the op-amp table: demand read from wide rails): the preamp's op-amps on ideal +-op_rails_wide V
        w_ = float(k["op_rails_wide"]); a(f"VOPW vop 0 {w_}"); a(f"VONW von 0 {-w_}")
    else: a(f"ROPP v15p vop {D['R_OPF']}"); a(f"COPP vop 0 {D['C_OPF']}"); a(f"ROPN v15n von {D['R_OPF']}"); a(f"COPN von 0 {D['C_OPF']}")
    a(f"RJBL in 0 {D['R_JBLEED']}"); a(f"RJS in jin {D['R_JS']}"); a(f"CJIN jin ji {D['C_JIN']}"); a(f"RJBI ji 0 {D['R_JBIAS']}")
    # (1.4, 2026-12-16) input protection, the family's shared block (design.py): the BAV199 pair from the clamp node ji to the guard jg, the
    # guard fed from the follower's output through R_JGD and held inside the op-amps' own rails by a BAV99; R_PI into the + input
    a(f".include {H}/inprot.lib"); a("DJG1 jg ji BAV199"); a("DJG2 ji jg BAV199"); a(f"RJGD jo jg {D['R_JGD']}"); a("DJGR1 jg vop BAV99"); a("DJGR2 von jg BAV99")
    a(f"RJPI ji jpi {D['R_PI']}"); op_stage(a, "JB", "jpi", "jo", "jo", "OPA2134")
    a(f"CJOUT jo jp {D['C_JOUT']}"); a(f"RIN1 jp g1p {D['RIN1']}"); a(f"RIN2 g1p 0 {D['RIN2']}"); a(f"RGST g1p g1 {D['R_GSTOP']}"); a(f"CGIN g1 0 {D['C_GIN']}")
    a(f"XJ1 d1 g1 s1 J201MX"); a(f"RD1 {df('1')} d1 {D['V1_RD']}"); a(f"RS1 s1 0 {D['V1_RS']}"); a(f"CS1 s1 0 {D['V1_CS']}")
    # gain network, cold clipper
    buffer("BU1", "d1", "b1", D["BUF1_GAIN"]); 
    if plain: a(f"RGSRC b1 b1s {D['R_GSRC']}")
    else: a(f"RGSRT b1 b1s {D['R_GSRCT']}"); a(f"RGSRB b1s 0 {D['R_GSRCB']}"); a(f"RGSRX a1 0 {D['R_GSRCX']}")   # (2026-12-23) design.py R_GSRCT: the drop that keeps the wiper's followers in range
    a(f"C1 b1s a1 {D['C_V1'] if not plain else 220e-9}"); a(f"RGS a1 pt {D['R_GSER']}"); a(f"CGS a1 pt {D['C_GSER']}")
    # (1.4) the pot's two parts on the Gain shaft (design.py, the pots block): upper R_GUS from the top lug, then the 220k linear module
    # (far end to wiper = the Gain wiper), R_GUPAR across; lower: the linear module's other section (wiper to its near end) with R_GQ
    # across it, then the 220k L module (near end to its wiper), R_GLA to ground, R_GLPAR across the whole lower leg
    a(f"RPGUS pt gpu {D['R_GUS']}"); a(f"RPGU gpu w {D['R_GUP'] * (1 - gA) + 1e-3}"); a(f"RPGUP pt w {D['R_GUPAR']}")
    a(f"RPGA w gpa {D['R_GUP'] * gA + 1e-3}"); a(f"RPGQ w gpa {D['R_GQ']}"); a(f"RPGL gpa gpl {D['R_GLP'] * pot_l(gA) + 1e-3}"); a(f"RPGLA gpl 0 {D['R_GLA']}"); a(f"RPGLP w 0 {D['R_GLPAR']}")
    a(f"CBR pt brs {D['C_BRIGHT']}"); a(f"RBRS brs w {D['R_BRSW_ON'] if k.get('bright') else D['R_BRSW_OFF']}")   # Bright: the cap and its switch
    a(f"CGA w 0 {D['C_GADD']}")
    a(f"CWIP w 0 {D['C_WIPER']}")   # (1.4, decided 12-15) the 47 pF C0G at the Gain wiper: restores the load the released amp had
    if cs is not None:   # Clip (1.4, positions 1-11): buffer, inverting drive (rail-limited op-amp), Rs, the strings,
        # buffer, inverting hold, its Gain crossfade (a tapped string, buffered), B's cell and R_GATESER into the gate
        # (2026-12-14) the op-amps are the BOM's parts (op_stage, OPA2134); the ideal 1e5 stages and their 2 pF summing-node aids
        # are gone (design.py OP_*)
        if plain: buffer("BU5", "w", "wb")
        else: stage_g("BU5", "w", "wb", "OPA2182", D["R_WFF"], D["R_WFG"])   # (2026-12-23) DC-coupled at the wiper, as WF
        din = "wb"   # (option A) no CPAD: the gate no longer hangs on the wiper at any position
        # (2026-12-23) no capacitor from the wiper to the cold clipper's gate: one there charges on clipped notes (design.py, DC on the Clip switch)
        # (1.4, decided 2026-12-16) the drive's input leg is the NTC T network (design.py clip_zt), Ra at the input, Rb to the summing node
        n_, sA, sB = len(D["CLIP_RF"]) + 1, D["CLIP_STR_A"], D["CLIP_STR_B"]; s_ = max(cs["s"], 1)   # decks A and B: the string above and below the position's tap, the tap's own resistor (design.py CLIP_STR_*)
        a(f"RCFT {din} cam {sum(sA[:n_ - s_])}"); a(f"RCFL cam 0 {sum(sA[n_ - s_:])}"); a(f"RCFC cam caw {D['CLIP_RCA'][s_ - 1]}"); tnet("1", "caw", "cfi", D["CLIP_TRA1"]); a(f"RCF cfi vd {D['CLIP_RFD']}")
        op_stage(a, "OA", "0", "cfi", "vd", "OPA2182"); a(f"CFOA vd cfi {D['CFB']['OA']}")
        a(f"RCS vd kk {D['CLIP_RS']}")
        for n in range(int(D["N_STRINGS"])):
            # (1.4) the strings from design.py STR_UP / STR_DN (red LEDs first, then 1N4007): up a red LED and two 1N4007; (JL, decided
            # 2026-12-15) down one red LED alone
            for sd, (nl, nd), top, bot in (("U", design.STR_UP, "kk", "0"), ("D", design.STR_DN, "0", "kk")):
                parts = ["TLHR5400"] * nl + ["D1N4007"] * nd; nodes = [top] + [f"{sd.lower()}{j + 1}_{n}" for j in range(len(parts) - 1)] + [bot]
                for j, m in enumerate(parts): a(f"D{sd}{j + 1}_{n} {nodes[j]} {nodes[j + 1]} {m}")
        a(f"RKB kk 0 {D['R_BUFIN']}"); op_stage(a, "BK", "kk", "kbf", "kbq", "OPA2182"); a(f"RSERBK kbq kb {D['R_OSER']}"); a(f"RBKF kb kbf {D['R_BKF']}"); a(f"CFBK kbq kbf {D['CFB']['BK']}")   # design.py CFB
        kin = "kb"
        # the hold's feedback is the second NTC T network, Ra at the output (clh), Rb to the summing node
        a(f"RCF2T {kin} chm {sum(sB[:s_])}"); a(f"RCF2L chm 0 {sum(sB[s_:])}"); a(f"RCF2C chm chw {D['CLIP_RCB'][s_ - 1]}"); a(f"RCF2 chw chn {D['CLIP_RHO']}"); tnet("2", "clh", "chn"); op_stage(a, "OH", "0", "chn", "clq", "OPA2182"); a(f"CFOH clq chn {D['CFB']['OH']}"); a(f"RSEROH clq clh {D['R_OSER']}")
        # the hold's Gain following (design.py HOLD_*): a linear module on the Gain shaft as a divider from the hold's output to node J (deck D's resistor to
        # ground), RL from its wiper to the output, the wiper into a follower
        a(f"RHMA clh clw {D['HOLD_RM'] * cs['x'] + 1e-3}"); a(f"RHMB clw clj {D['HOLD_RM'] * (1 - cs['x']) + 1e-3}"); a(f"RHL clh clw {D['HOLD_RL']}"); a(f"RHJ clj 0 {cs['rb']}"); follow("EB", "clw", "cle", "OPA2140")
        # (1.4, option A, design.py R_GATESER) the hold's output (the ear-tap buffer, DC-coupled) through B's lit cell into the node the
        # wiper follower's A cell also feeds (A dark here: R_BRSW_OFF), then R_GATESER into the gate
        wiper_follower()
        a(f"RVB cle ws {D['R_BRSW_OFF' if at0 else 'R_BRSW_ON']}")
        if at0 or not plain: a(f"RVA{'' if at0 else 'D'} {'wb' if plain else 'wb'} ws {D['R_BRSW_ON' if at0 else 'R_BRSW_OFF']}")   # (2026-12-23) the dark A cell's leak
        a(f"RSER ws wgt {D['R_GATESER']}"); cg = "wgt"
    else:   # Clip 0: the wiper's follower through A's lit cell and R_GATESER into the gate (B dark: the hold behind it is not built at 0; 0.5 V through 10M against 1k is under -100 dB of the wiper's)
        wiper_follower(); a(f"RVA wb ws {D['R_BRSW_ON']}"); a(f"RSER ws wgt {D['R_GATESER']}"); cg = "wgt"
    a(f"XJ2 d2 {cg} s2 J201MX"); a(f"RD2 {df('2')} d2 {D['COLD_RD']}"); a(f"RS2 s2 sx2 {D['COLD_RS1']}"); a(f"RS2B sx2 0 {D['COLD_RS'] - D['COLD_RS1']}"); a(f"CS2 sx2 0 {D['COLD_CS']}")
    # node J, the Clip strings, node Y
    if plain: buffer("BU2", "d2", "b2")
    else:   # (2026-12-23) behind its divider, the gain made up (design.py R_B2T)
        # (2026-12-23) DC-coupled: the divider returns to a filtered negative reference that follows the drain's drift with temperature (a VBE multiplier
        # and the -15 V rail, at a tap of its feed resistor); TR-BU2 sets b2 to 0 V
        T_ = float(k.get("temp_c", 25.0)); a(f".model QREF NPN(Is=2.511f Xti=3 Eg=1.11 Vaf=100 Bf=242.6 Ne=1.249 Ise=2.511f Ikf=.3458 Xtb=1.5)")
        a(f"RREA von rfx {D['R_REFA']}"); a(f"RREB rfx rfe {D['R_REFB']}"); a(f"QREF 0 rfb rfe QREF temp={T_}"); a(f"RREC 0 rfb {D['R_REFC']}"); a(f"RRED rfb rfe {D['R_REFD'] + D['TR_BU2_NOM']}")
        a(f"RREF rfx b2r {D['R_REFF']}"); a(f"CREF 0 b2r {D['C_REFF']}")
        a(f"RB2T d2 BU2d {D['R_B2T']}"); a(f"CB2T d2 BU2d {D['C_B2T']}"); a(f"RB2B BU2d b2r {D['R_B2B']}"); a(f"CB2B BU2d 0 {D['C_B2B'] + D['C_OPIN']}")
        stage_g("BU2", "BU2d", "b2", "OPA2134", D["R_B2F"], D["R_B2G"])
    a(f"RJSRC b2 b2s {D['R_JSRC']}")
    a(f"C2 b2s a2 {D['C_COLD']}"); a(f"RJ a2 j {D['R_J']}"); a(f"CJJ j 0 {D['C_J']}")
    a(f"RINT j y {D['R_INT']}"); a(f"CINT j y {D['C_INT']}"); a(f"RY y 0 {D['R_Y']}"); a(f"CYA y 0 {D['C_YADD']}")
    # V2a, source follower
    a(f"XJ3 d3 y s3 J201MX"); a(f"RD3 {df('3')} d3 {D['V2A_RD']}"); a(f"RS3 s3 0 {D['V2A_RS']}")
    a(f"XJ4 {df('4')} d3 s4 J201MX"); a(f"RS4 s4 0 {D['SF_RS']}")
    # tone stack, Master
    # (1.4, decided 2026-12-16: BBU3) the follower's divider as parts: C_B3IN, R_B3T over the lower leg, a unity OPA2134 follower. The lower
    # leg is the Clip switch's post deck: R_B3B at position 0, CLIP_RPD[s] + the build trimmer TR-CLIP (at its middle) at 1-11
    a(f"CB3 s4 b3c {D['C_B3IN']}"); a(f"RB3T b3c b3d {D['R_B3T']}")
    if cs is None or at0: a(f"RB3B b3d 0 {D['R_B3B']}")
    else: a(f"RB3P b3d b3r {D['CLIP_RPD'][cs['s'] - 1]}"); a(f"RTRC b3r 0 {D['TR_CLIP'] / 2}")
    op_stage(a, "BU3", "b3d", "b3p", "b3p", "OPA2134")
    if cs is None: a(f"RVPA b3p pbi {D['R_BRSW_ON']}")   # (1.4) position 0: the post's unity tap through A's lit cell into the tap's buffer
    else:   # (1.4) the post makeup's Gain crossfade: its Gain-shaft module stage (CLIP_NET_P), and a tap at CLIP_HPT of a 10k string
        # between the two (deck F), buffered
        net_stage(a, "KP", "b3p", "pk", D["CLIP_NET_P"], cs["x"], sat); a(f"CFKP pk KPf {D['CFB']['KP']}")
        a(f"RPT b3p cpt {1e4 * cs['hpt'] + 1e-3}"); a(f"RPB cpt xptq {1e4 * (1 - cs['hpt']) + 1e-3}"); a(f"CPB xptq pk {D['C_CLIPDC']}"); a(f"RVPB cpt pbi {D['R_BRSW_OFF' if at0 else 'R_BRSW_ON']}")
        if at0 or not plain: a(f"RVPA{'' if at0 else 'D'} b3p pbi {D['R_BRSW_ON' if at0 else 'R_BRSW_OFF']}")   # the dark A cell's leak
    op_stage(a, "PB", "pbi", "b3", "b3", "OPA2134")   # the post tap's buffer (A's or B's lit cell into it)
    a(f"RSSRC b3 s4b {D['R_SSRC']}")
    a(f"CT s4b tt {D['C_TT']}"); a(f"RT1 tt tw {D['R_TREB'] * (1 - t) + 1}"); a(f"RT2 tw tb {D['R_TREB'] * t + 1}")
    a(f"RSL s4b x {D['R_SLOPE']}"); a(f"CTB x tb {D['C_TB']}"); a(f"CTM x mt {D['C_TM']}")
    a(f"RB tb mt {D['R_BASS'] * b + 1}"); a(f"RM mt 0 {P['rmid']}")
    a(f"RMA tw mw {D['R_MASTER'] * (1 - mA) + 1}"); a(f"RMB mw 0 {D['R_MASTER'] * mA + 1}")
    def section(x, inp):
        """one power section, node and part names suffixed x, its phase inverter's gate 1 coupled from node inp"""
        # phase inverter: gate 1 through 220n (100k to the tail junction), gate 2 from the feedback node
        a(f"CPI{x} {inp} g5{x} {D['C_PIIN']}"); a(f"RL5{x} g5{x} jj{x} {D['R_PILEAK']}")
        a(f"RFP1{x} f{x} fw{x} {D['R_FBPOT'] * (1 - fa) + 1}"); a(f"RFP2{x} fw{x} 0 {D['R_FBPOT'] * fa + 1}"); a(f"RFT{x} f{x} fw{x} {D['R_FBT']}")   # (1.4) R_FBT: wiper to top
        a(f"CF2{x} fw{x} g6{x} {D['C_FB2']}"); a(f"RL6{x} g6{x} jj{x} {D['R_FB2LEAK']}")
        a(f"XJ5{x} pa{x} g5{x} st{x} J201MX"); a(f"XJ6{x} pb{x} g6{x} st{x} J201MX"); a(f"RDA{x} vj pa{x} {D['PI_RDA']}"); a(f"RDB{x} vj pb{x} {D['PI_RDB']}")
        a(f"RBT{x} st{x} jj{x} {D['PI_RB']}"); a(f"RTT{x} jj{x} 0 {D['PI_RT']}")
        a(f"CMA{x} pa{x} 0 {D['C_MILLER']}"); a(f"CMB{x} pb{x} 0 {D['C_MILLER']}")
        # coupling to the power-character stage (series resistor, 220k leak to +0.9 V)
        for s_, src in (("a", "pa"), ("b", "pb")):
            a(f"CC{s_}{x} {src}{x} c{s_}{x} {D['C_PW']}"); a(f"RSE{s_}{x} c{s_}{x} g{s_}{x} {D['R_PWSER']}"); a(f"RGL{s_}{x} g{s_}{x} vb {D['R_PWLEAK']}")
            a(f"XJ{s_}E{x} e{s_}{x} g{s_}{x} so{s_}{x} J201MX"); a(f"RDE{s_}{x} vemu e{s_}{x} {D['PW_RD']}"); a(f"RSO{s_}{x} so{s_}{x} 0 {D['PW_RS']}")
        # (1.4) the power amp as built (design.py LM_*): each drain through LM_CIN (4.7 nF) into a flat 10M / 10M divider and an OPA2134 buffer,
        # the difference amplifier (A - B) / 2, a 1k / LM_CP low-pass into the LM3886's + input; RF from its output to the - input, RG + CG
        # to ground, and the speaker's cold end through the 0.1 ohm sense resistor, read by an OPA2134 at gain LM_AS into the - input
        # through CC and RC (the current feedback: output impedance 71.9 ohm). (1.4) The LM3886 sits on the real rails bpo / bno.
        L_ = D
        for s_, e_ in (("a", f"ea{x}"), ("b", f"eb{x}")):
            a(f"CBI{s_}{x} {e_} bi{s_}{x} {L_['LM_CIN']}"); a(f"RDT{s_}{x} bi{s_}{x} bm{s_}{x} {L_['LM_RDIV']}"); a(f"CDT{s_}{x} bi{s_}{x} bm{s_}{x} {L_['LM_CDIV']}")
            a(f"RDB{s_}{x} bm{s_}{x} 0 {L_['LM_RDIV']}"); a(f"CDB{s_}{x} bm{s_}{x} 0 {L_['LM_CDIV']}"); follow(f"BF{s_}{x}", f"bm{s_}{x}", f"bo{s_}{x}", "OPA2134")
        kd = repr(L_["LM_KD"])
        if plain: a(f"BDA{x} da{x} 0 V={sat(f'{kd}*(V(boa{x})-V(bob{x}))')}")
        else:   # the difference amplifier (an OPA2134 half, matched 20k / 10k)
            a(f"RDP1{x} boa{x} dap{x} {L_['LM_RDA']}"); a(f"RDP2{x} dap{x} 0 {L_['LM_RDB']}"); a(f"RDN1{x} bob{x} dan{x} {L_['LM_RDA']}"); a(f"RDN2{x} dan{x} da{x} {L_['LM_RDB']}"); a(f"CFDA{x} da{x} dan{x} {D['CFB']['DA']}")
            op_stage(a, f"DA{x}", f"dap{x}", f"dan{x}", f"da{x}", "OPA2134")
        a(f"CLI{x} da{x} dac{x} {D['LM_CBLK']}"); a(f"RLB{x} dac{x} 0 {D['LM_RBLK']}"); a(f"RLF{x} dac{x} inp{x} {L_['LM_RP']}")   # (1.4) LM_CBLK / LM_RBLK
        a(f"CLF{x} inp{x} 0 {L_['LM_CP']}")
        a(f"RFB{x} po{x} pn{x} {L_['LM_RF']}"); a(f"RGB{x} pn{x} cg{x} {L_['LM_RG']}"); a(f"CGB{x} cg{x} 0 {L_['LM_CG']}")
        # (1.4, 2026-12-16) the sense amplifier as the part: an OPA1612 at 1 + LM_RSF / LM_RSG (until then an ideal source)
        a(f"RSNS{x} sk{x} 0 {L_['LM_RS']}"); op_stage(a, f"SA{x}", f"sk{x}", f"sfn{x}", f"sa{x}", "OPA1612")
        a(f"RSF{x} sa{x} sfn{x} {D['LM_RSF']}"); a(f"RSG{x} sfn{x} 0 {D['LM_RSG']}")
        # (1.4, 2026-12-24) the output offset's build trimmer (design.py OFS_*) into the divider's foot; ofs_trim is its wiper, 0 (-15 V's end) to 1
        wo = float(k.get("ofs_trim", 0.5)); a(f"ROEP{x} vop ofp{x} {D['OFS_RE']}"); a(f"ROTP{x} ofp{x} ofw{x} {D['OFS_RT'] * (1 - wo) + 1e-3}"); a(f"ROTN{x} ofw{x} ofn{x} {D['OFS_RT'] * wo + 1e-3}"); a(f"ROEN{x} ofn{x} von {D['OFS_RE']}"); a(f"ROI{x} ofw{x} cg{x} {D['OFS_RI']}")
        inq = f"inp{x}"; ofs = k.get("lm_ofs")   # NAMED CORNER lm_ofs="+max" / "-max": the LM3886's offset, bias and offset current at the sheet's maxima, in the signs that add
        if ofs not in (None, "+max", "-max"): raise ValueError(f"lm_ofs corner {ofs!r}: +max or -max")
        if ofs: sg = 1 if ofs == "+max" else -1; inq = f"inq{x}"; a(f"VOFS{x} inq{x} inp{x} DC {sg * D['LM_VOS_MAX']}"); a(f"IOFP{x} inq{x} 0 DC {D['LM_IB_MAX'] - sg * D['LM_IOS_MAX'] / 2}"); a(f"IOFN{x} pn{x} 0 DC {D['LM_IB_MAX'] + sg * D['LM_IOS_MAX'] / 2}")
        a(f"CSA{x} sa{x} cs{x} {L_['LM_CC']}"); a(f"RSA{x} cs{x} pn{x} {L_['LM_RC']}")
        # (1.4, 2026-12-16) on the real rails (was: behavioral copies BVP / BVN); iq at the corner's level (lm_iq: typ 50 mA, max 85 mA at +-28 V)
        iqc = L_["LM_IQ"] * (design.LM3886_IQ_MAXK if k.get("lm_iq") == "max" else design.LM3886_IQ_TYPK) / design.LM3886_IQ_TYPK
        # (2026-12-24, decided) a fuse in each LM3886's own rail leads (R_CHIPF, its cold resistance), after the Sag device and its sensing: a chip shorted from rail to rail is cut off alone,
        # long before F2 / F3 or the Sag devices feel it. The chip and its supply-pin capacitors stand on bpc / bnc; a mirrored second channel (BCH2) draws from the rail itself.
        a(f"RFUP{x} {rp} bpc{x} {D['R_CHIPF']}"); a(f"RFUN{x} {rn} bnc{x} {D['R_CHIPF']}")
        a(f"XPA{x} {inq} pn{x} pq{x} bpc{x} bnc{x} OPAMP gbw={L_['LM_GBW']} sr={L_['LM_SR']} a0={L_['LM_A0']} p2={L_['LM_P2']} dhi={L_['LM_DHI']} "
          f"dlo={L_['LM_DLO']} ro={L_['LM_RO']} renn={L_['LM_RENN']} iq={iqc!r} " + design.op_table_params("LM3886"))   # the LM3886
        a(f"VSENSE{x} pq{x} po{x} 0")   # the LM3886's output current (what the rails carry: BCH2P / BCH2N)
        # (1.4, 2026-12-16) the output coil: L_OUT (its DCR) with R_LOUT across it, from the feedback take-off po to the speaker's hot end spa
        a(f"LOUT{x} po{x} spl{x} {D['L_OUT']}"); a(f"RLDC{x} spl{x} spa{x} {D['R_LDCR']}"); a(f"RLOUT{x} po{x} spa{x} {D['R_LOUT']}")
        a(f"BSPK{x} spk{x} 0 V=V(spa{x})-V(sk{x})")   # the speaker's own voltage (what the plug-in's Speaker out takes; probes read v(spk))
        # speaker, its cold end at the sense resistor; the Zobel across the speaker, so its current is sensed too (from the output to
        # ground the current feedback would not see it, and the 72 ohm source would no longer feed it: 0.9 dB off at 5 kHz, 2.3 at 10 kHz)
        a(f"RSE{x} spa{x} n1{x} {spre}"); a(f"LSE{x} n1{x} n2{x} {sple}")
        a(f"RES{x} n2{x} sk{x} {Res}"); a(f"LES{x} n2{x} sk{x} {Res / (w0 * qms)}"); a(f"CES{x} n2{x} sk{x} {qms / (w0 * Res)}")
        a(f"RZB{x} spa{x} zb{x} {D['R_ZOB']}"); a(f"CZB{x} zb{x} sk{x} {D['C_ZOB']}")
        # feedback and presence
        a(f"RNF{x} spa{x} f{x} {D['R_NFB']}"); a(f"RFS{x} f{x} 0 {D['R_FBSHUNT']}"); a(f"CPR{x} f{x} pp{x} {D['C_PRES']}"); a(f"RPR{x} pp{x} 0 {rpres}")
        a(f"RST{x} f{x} fs{x} {D['R_STEP']}"); a(f"CST{x} fs{x} 0 {D['C_STEP']}")
    # (2026-12-25) the send buffer and the return stage are always in; the loop's relay picks the return op-amp's input: the send buffer itself, or the DSP's output. Behind the op-amp the 22k is
    # split so that the mute's two shunts (the block) stand on 1k and 2k: on the Master's wiper the gate's charge clicked at 27 mV as they closed
    # (2026-12-26) the Master's load, one branch per power section, back to that section's tail junction through the second loop relay's contact (closed: 50 milliohm); with the loop in the contact
    # takes it to R_WTX and ground, and the capacitor stands idle on its bleed. Loop out: the second section is the first one's twin, so its tail is a copy of the first one's (EWTJ)
    if not loop: a("EWTJ jj_tw 0 jj 0 1")
    for h, tail in (("A", "jj"), ("B", "jj_2" if loop else "jj_tw")):
        a(f"RWT{h} mw wc{h} {D['R_WT']}"); a(f"CWT{h} wn{h} {tail} {D['C_WT']}"); a(f"RWTB{h} wn{h} 0 {D['R_WTB']}"); a(f"RWTX{h} wx{h} 0 {D['R_WTX']}"); a(f"RKW{h} wc{h} {'wx' if loop else 'wn'}{h} 0.05")
    a(f"CSNA mw 0 {D['C_SEND']}"); a(f"CPA mw 0 {D['C_PIADD']}")
    kret = 1 + D["R_RETF"] / D["R_RETG"]
    if plain: a(f"BSND sndb 0 V={sat('V(mw)')}")
    else: op_stage(a, "SND", "mw", "sndf", "sndq", "OPA2182"); a(f"RSERSND sndq sndb {D['R_OSERT']}"); a(f"RSNF sndb sndf {D['R_SNF']}"); a(f"CFSND sndq sndf {D['CFB']['SND']}")   # as the strings' buffer: it drives the relay's wiring and the effects board
    for x, gx in (("", loop[0]), ("_2", loop[1])) if loop else (("", None),):   # the DSP (a gain per return), each return stage, its power section
        if loop: a(f"EDSP{x} dsp{x} 0 sndb 0 {gx!r}"); a(f"CRTI{x} dsp{x} rtc{x} {D['C_RETI']}"); a(f"RRTC{x} rtc{x} 0 {D['R_RETC']}"); a(f"CRTJ{x} rtc{x} rti{x} {D['C_RETI']}"); a(f"RRTD{x} rti{x} 0 {D['R_RETC']}")   # the relay's DSP contact, at 0 V
        ri = f"rti{x}" if loop else "sndb"; a(f"RRTI{x} {ri} 0 {D['R_RETI']}")
        if plain: a(f"BRT{x} rt{x} 0 V={sat(f'{kret}*V({ri})')}")
        else: op_stage(a, f"RT{x}", ri, f"rtf{x}", f"rtq{x}", "OPA2182"); a(f"RSERRT{x} rtq{x} rt{x} {D['R_OSERT']}"); a(f"CFRT{x} rtq{x} rtf{x} {D['CFB']['RT']}"); a(f"RRTF{x} rt{x} rtf{x} {D['R_RETF']}"); a(f"RRTG{x} rtf{x} 0 {D['R_RETG']}")
        a(f"RMUA{x} rt{x} mua{x} {D['R_MUA']}"); a(f"RMUB{x} mua{x} mub{x} {D['R_MUB']}"); a(f"RRET{x} mub{x} ri{x} {D['R_RET']}"); section(x, f"ri{x}")
    if k.get("leak_ib") not in (None, "+", "-") or (k.get("leak_ib") and k.get("leak") != "70C"): raise ValueError(f"leak_ib {k['leak_ib']!r}: + or -, with leak=70C")
    if k.get("leak") == "70C":   # NAMED CORNER (design.py LEAK70, its provenance there): data-sheet maximum leakage at 70 C where the paper check
        # found it not negligible. Diodes: the reverse current, cathode to anode, while reverse-biased (a smooth 0.1 V turn-on); the Clip DC
        # network's bipolar electrolytics: the linear bound's resistance across each.
        add = []
        on = lambda p, q: f"(0.5+0.5*tanh((V({p})-V({q})-0.1)/0.03))"; sub = False; none = set()
        for ln in L:
            # (2026-12-25) every diode, transistor and JFET at the top level: its sheet's leakage, or a written reason (design.py LEAK_NONE); anything else stops the build
            if not sub and " OPAMPX " in ln:
                q = ln.split(); ib = design.LEAK_IB[float(re.search(r"gbw=(\S+)", ln).group(1))] * (-1 if k.get("leak_ib") == "-" else 1); add.append(f"IBI{q[0]} 0 {q[1] if q[1] != '0' else q[2]} {ib!r}")
            w = ln.split(); low = ln.lower(); sub = (sub or low.startswith(".subckt")) and not low.startswith(".ends")
            if w and not sub and (w[0][0] in "DQMJ" or (w[0][0] == "X" and re.search(r"J201|JFET|MOS|DIODE|BJT", ln))):
                nm = w[0]; mod = next((q for q in w[3:6] if q in design.LEAK_SEMI), None)
                if any(re.fullmatch(p, nm) for p in design.LEAK_NONE): none.add(nm)
                elif mod is None: raise ValueError(f"leak corner: {nm} ({' '.join(w[1:6])}) has no leakage figure and no written reason (design.py LEAK_SEMI, LEAK_NONE)")
                else:
                    kind, i = design.LEAK_SEMI[mod]
                    if kind == "D": add.append(f"BLK{nm} {w[2]} {w[1]} I={i!r}*{on(w[2], w[1])}")   # cathode to anode
                    elif kind == "NPN": add.append(f"BLK{nm} {w[1]} {w[2]} I={i!r}*{on(w[1], w[2])}")   # collector to base
                    elif kind == "PNP": add.append(f"BLK{nm} {w[2]} {w[1]} I={i!r}*{on(w[2], w[1])}")   # base to collector
                    elif kind == "JFET": add.append(f"BLK{nm} {w[1]} {w[2]} I={i!r}*{on(w[1], w[2])}")   # drain to gate
                    else: add.append(f"BLK{nm} {w[1]} {w[3]} I={i[0]!r}*{on(w[1], w[3])}"); add.append(f"BLG{nm} {w[2]} {w[3]} I={i[1]!r}*{on(w[2], w[3])}")   # drain to source; gate to source
            # (2026-12-25) EVERY capacitor at the top level: its class's hot leakage (design.py LEAK_CAP), or a written reason (LEAK_CAP_NONE); anything else stops the build
            if w and not sub and w[0][0] == "C" and len(w) >= 4:
                r = design.leak_cap(re.sub(r"_2$", "", w[0]), w[3])
                if r: add.append(f"RLK{w[0]} {w[1]} {w[2]} {r!r}")
        L += add
    a(analysis)
    a(".options reltol=1e-4 abstol=1e-11 vntol=1e-6 gmin=1e-12 itl4=200")   # (1.4) gmin: ngspice's default (1e-11 until then leaked 0.39 nA through the reverse-biased gate junctions into PI gate 2's 1M leak: drain B 19 mV off at rest)
    if save: a(".save " + " ".join(save))
    a(".control"); a("run"); a(f"wrdata OUT {' '.join(probes)}"); a(".endc"); a(".end")
    L[1:1] = deck_notes(k, two_channels, loop)
    # (2026-12-23) each deck's title carries a hash of its own text, so the runner compares a deck with the one it was built as, not with
    # the last one built
    L[0] += " deck " + hashlib.sha256("\n".join(L).encode()).hexdigest()[:12]
    txt = "\n".join(L) + "\n"; _BUILT[L[0]] = txt; _HOW[L[0]] = (dict(k), two_channels, loop)
    return _NG.register("netlist.cir", txt)

_HOW = {}     # title -> (knobs, two_channels, loop), for the start seeds
_BUILT = {}   # title -> deck, as cir() returned it (treecheck: a deck built by anything else is flagged)
CORNERS = ("clip0", "supply", "mains", "mains_hz", "lfc", "temp_c", "reg_vdo", "leak", "leak_ib", "reg_tol", "lm_iq", "lf_kp", "cres", "lm_ofs", "ofs_trim", "spk_qms", "spk_fs", "spk_qes", "spk_re", "spk_le")   # the builder's named forms and corners
KNOWN = set(DEFAULTS) | set(re.findall(r'\bkk?(?:\.get\(|\[)"(\w+)"', open(os.path.abspath(__file__)).read()))   # every setting this file reads
# What a deck of cir()'s leaves out of the built amp, by name; each deck lists its own and the runner's stamp prints them (corner=left_out:...).
# verify/left_out.py builds every knob's ends, every corner and every form and fails on any part that goes missing without being named here.
LEFT_OUT = dict(
    block="the speaker switch, its mute and DC detector, the heatsink cutoffs, the mains side (soft start, fuses, inlet), the LED drivers of the light-dependent cells (the cells are resistors): separate netlists (speaker_switch/, verify/)",
    aux="the +30 V rail's own rectifier: a DC source, VAUX (verify/aux_supply.py has the rest)",
    mains="supply='dc': the transformer, the bridge and the Sag gate supply's pump, as DC sources behind their resistances (no ripple), and the reservoirs' 10 mohm of their own; supply='mains' builds them",
    servo="sag_form='reduced': the Sag servo's parts and the LM3886s' supply-pin capacitors, as the droop they are set to make; 'parts' builds them",
    ch2="loop out: the second power section, as the currents it draws (the first one's twin)",
    one_ch="two_channels=False: the second power section, and its currents",
    loop="loop out: the effects loop's send buffer, return stages and DSP (its relay takes them off the Master)",
    clip0="Clip 0: the Clip stage behind the switch's dark cells (drive, strings, hold, post makeup); clip0='full' builds it")
def left_out(k, two_channels, loop, form):
    o = ["block", "aux"] + ["mains"] * (k.get("supply", "dc") != "mains") + ["servo"] * (form != "parts") + ([] if loop else ["loop", "ch2" if two_channels else "one_ch"])
    return o + ["clip0"] * (clip_switch(k.get("jubilee", 0), k.get("gain", 4)) is None and k.get("clip0") != "full")
FIXTURES = ("sag_rails", "sag_break", "sag_fix_drop", "sag_fix_iload", "sag_fix_istep", "op_rails_wide", "mains_off", "op_form")   # its test fixtures, off unless named
def deck_notes(k, two_channels=True, loop=None):
    """the deck's corner and fixture lines, which the runner prints in its stamp (corner= / stim=)"""
    form = os.environ.get("HW_SAG", k.get("sag_form", "reduced"))
    val = lambda v: re.sub(r"\s+", "_", str(v))
    return ([f"* corner sag={val(form)}", "* corner left_out=" + "+".join(left_out(k, two_channels, loop, form))] + [f"* corner {c}={val(k[c])}" for c in CORNERS if k.get(c) is not None]
            + [f"* stimulus fixture_{c}={val(k[c])}" for c in FIXTURES if k.get(c)])

def _out(net, path):
    """the deck with its data file named: the word OUT on wrdata lines only (until 2026-12-23 every OUT in the deck was replaced, which
    renamed CJOUT, LOUT and RLOUT: harmless to the circuit, but the stamp read it as an edit)"""
    o, n = re.subn(r"(?m)^(\s*wrdata\s+)OUT\b", lambda m: m.group(1) + path, net); assert n >= 1, "no wrdata OUT line"; return o

def _analysis_end(net):
    """the analysis that runs (a .control command before a dot card) and its end: ('tran', tstop) / ('ac' or 'noise', fstop)"""
    lo = net.lower(); ctl = net[lo.index(".control"):] if ".control" in lo else ""
    sc = {"meg": 1e6, "t": 1e12, "g": 1e9, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
    def num(v):
        m = re.match(r"([-+0-9.e]+)([a-z]*)", v.lower()); x = float(m.group(1))
        return x * next((sc[k] for k in sc if m.group(2).startswith(k)), 1.0)
    for l in [l for l in ctl.splitlines() if not l.strip().startswith(".")] + net.splitlines():
        t = l.strip().lower().lstrip(".")
        m = re.match(r"tran\s+(\S+)\s+(\S+)", t)
        if m: return "tran", num(m.group(2))
        m = re.match(r"(ac|noise)\s+.*?(dec|oct|lin)\s+\S+\s+\S+\s+(\S+)", t)
        if m: return m.group(1), num(m.group(3))
    return None, None

def _checked(fn, path, **kw):
    """a runner call with this layout's own overrides declared for its stamp line, and only for it"""
    ov = _TC.overrides(open(path).read(), _BUILT); TS = _NG._ts(); TS._declared += ov
    try: return fn(path, **kw)
    finally:
        for o in ov: TS._declared.remove(o)

_SEEDS = {}
def _op_nodes(txt):
    """({top-level node: V}, how) of a deck's operating point"""
    d = tempfile.mkdtemp(prefix="hw_seed_"); f = os.path.join(d, "s.cir"); i = txt.index(".control")
    open(f, "w").write(txt[:i] + ".control\nop\nprint all\n.endc\n.end\n")
    r = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, timeout=900); shutil.rmtree(d, ignore_errors=True); o = r.stdout + r.stderr
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"(?m)^([^\s#.]+) = ([-+0-9.eE]+)$", o)}, _NG.op_status(o)

def start_seeds(title):
    """(2026-12-23) .nodeset lines for a deck of cir()'s: with every op-amp's input range in the circuit ngspice's search often ends in its
    transient-op, so the search is started from the same circuit's solution with the ranges left out, itself started from the earlier
    form's (op_form=plain). Seeds are first guesses only: the full deck's own equations still decide the point (it converges directly,
    within 1 uV of the seed), and the runner still refuses a fallback."""
    if title not in _HOW: return []
    k, two, loop = _HOW[title]
    if k.get("op_form") == "plain": return []
    key = repr((sorted(k.items(), key=str), two, loop, os.environ.get("HW_SAG"), os.environ.get("HW_NODF")))
    if key not in _SEEDS:
        ns = lambda V: "".join(f".nodeset v({n})={v!r}\n" for n, v in V.items()); put = lambda t, V: t.replace("\n", "\n" + ns(V), 1)
        kd = {q: v for q, v in k.items() if q != "op_form"}
        V, s0 = _op_nodes(cir(dict(kd, op_form="plain"), "DC 0", ".op", ["v(spk)"], two, loop))
        full = cir(kd, "DC 0", ".op", ["v(spk)"], two, loop); core, nx = re.subn(r"(?m)^(X\w+ .*) OPAMPX (.*?) vcml=\S+ vcmh=\S+ isrc=\S+ isnk=\S+", r"\1 OPAMP \2", full); assert nx == full.count(" OPAMPX ") > 0, nx
        V, s1 = _op_nodes(put(core, V)); _SEEDS[key] = ns(V).splitlines() if V else []
        print(f"start seeds: {len(_SEEDS[key])} nodes (earlier form {s0}, then the plain core {s1})", file=sys.stderr, flush=True)
    return _SEEDS[key]

def seeded(net):
    first, rest = net.split("\n", 1); sd = start_seeds(first)
    return "\n".join([first] + sd + [rest])

def run(net, timeout=3600, settle=None, check=True):
    """(1.4, the dead-run rule; 2026-12-23 through the family's ngrun.run) the wrdata columns of a run that counts: ngspice exited clean with
    no abort marker and no singular node, every analysis reached its end, the operating point and the settled start are as ngrun asks
    (settle=dict(t0=, tol=, ref=op_ref(...)), or False to waive), data was written, and not every measured column is constant.
    Otherwise RuntimeError (ngrun.NgRunError is one), never a result. run.last holds how the operating point was reached, ngrun's report
    and its STAMP line. check=False returns the data with a failed settle check in run.last['bad'] (for a run whose settling is itself
    the measurement); every other failure still raises."""
    run.last = {}; kind, end = _analysis_end(net)
    d = tempfile.mkdtemp(prefix="hw_"); f = os.path.join(d, "c.cir"); o = os.path.join(d, "o.txt")
    open(f, "w").write(_out(seeded(net), o))
    r = _checked(_NG.run, f, timeout=timeout, settle=settle, check=False, quiet=True)
    rep = re.sub(r" \[STUDY RESULT[^\]]*\]", "", r.ngrun_report)
    bad = [] if r.ngrun_ok else (rep.split("FAIL: ", 1)[1].split("; ") if "FAIL: " in rep else [rep])
    run.last = dict(op=r.ngrun_op, settle=next((g for g in rep.split("; ") if g.startswith("settle")), ""), bad=bad, report=rep,
                    stamp=r.ngrun_stamp, study=r.ngrun_study)
    print(f"spice: {rep}", file=sys.stderr, flush=True)
    tx = lambda v: v.decode(errors="replace") if isinstance(v, bytes) else (v or "")   # (a run that timed out hands back bytes)
    err = [l for l in (tx(r.stdout) + tx(r.stderr)).splitlines() if re.search(r"^\s*error", l, re.I)]
    if err: raise RuntimeError(f"dead run: {' | '.join(err[:4])} ({d})")
    if bad and (check or not settle or not all(b.startswith("settle:") for b in bad)): raise RuntimeError(f"dead run: {rep} ({d})")
    if not os.path.exists(o) or os.path.getsize(o) == 0: raise RuntimeError(f"dead run: no data written ({d})")
    x = np.loadtxt(o, ndmin=2)
    if kind and end and x[-1, 0] < end * (1 - 1e-6): raise RuntimeError(f"dead run: {kind} reached {x[-1, 0]:.6g} of {end:.6g} ({d})")
    ys = x[:, [j for j in range(1, x.shape[1]) if not np.array_equal(x[:, j], x[:, 0])]]
    if ys.size and all(np.ptp(ys[:, j]) == 0 for j in range(ys.shape[1])): raise RuntimeError(f"dead run: every measured column constant ({d})")
    shutil.rmtree(d, ignore_errors=True)
    return x
run.last = {}

def op_ref(net, nodes, nodeset=None):
    """(2026-12-16) the converged operating-point values {node: V} of a deck's nodes, for a settle check (ngrun.op_ref: the same deck with
    one .op, refused if ngspice reaches the point only through its transient-op fallback; seed it with nodeset=)"""
    d = tempfile.mkdtemp(prefix="hw_op_"); f = os.path.join(d, "op.cir")
    open(f, "w").write(_out(seeded(net), os.path.join(d, "o.txt")))
    v = _checked(_NG.op_ref, f, nodes=nodes, nodeset=nodeset); shutil.rmtree(d, ignore_errors=True)
    return v

if __name__ == "__main__":
    k = dict(gain=4, master=5, feedback=5, presence=5, sag=2, treble=6, middle=5, bass=5)
    print(cir(k, "SIN(0 0.1 220)", ".tran 2.6u 0.1 0 2.6u", ["v(spk)"])[:4000])
