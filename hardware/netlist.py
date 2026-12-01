"""The whole amplifier as an ngspice netlist, for any knob setting, from the part values in design.py. Effects loop out,
or in (loop=(gL, gR)): the send buffer, then the DSP as a behavioural block (each return = its gain x the send; the
converters and the effects are not circuit), the two return stages and both power sections in full on the shared supply. The class AB power amp is a behavioural block with the plug-in's own
definition (open-circuit gain GV through an 80 kHz pole, output resistance RO, clipping 2.5 V inside each rail); every
other part is a component: J201s (vendor model), the Clip strings (LED + 1N4007 models), resistors, capacitors,
the speaker's electrical model, the feedback and presence network, the rails and the sag circuit."""
import math, os, subprocess, tempfile, numpy as np
import design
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
def taperG(x):   # as Hanwell.h potG: the Gain pot's law, monotone cubic through GAIN_LAW at GAIN_LAW_X
    return _custom([0, *D["GAIN_LAW_X"]], [0, *D["GAIN_LAW"]])(clamp(x, 0, 1))
def taperM(x):   # as Hanwell.h potM: the Master pot's law, monotone cubic through MASTER_LAW at MASTER_LAW_X
    return _custom([0, *D["MASTER_LAW_X"]], [0, *D["MASTER_LAW"]])(clamp(x, 0, 1))
def clamp(x, lo, hi): return max(lo, min(hi, x))
def bass_law(x):   # as Hanwell.h: through BASS_Q1/Q2/Q3 at the quarters, linear to the first, geometric after
    y = [0, D["BASS_Q1"], D["BASS_Q2"], D["BASS_Q3"], 1]
    if x <= 0.25: return y[1] * x / 0.25
    i = min(3, int(x / 0.25)); return y[i] * (y[i + 1] / y[i]) ** ((x - 0.25 * i) / 0.25)
def sag_law(x):   # as Hanwell.h: monotone cubic through SAG_Q1..Q3 at the quarters, SAG_REFF at 10
    return _custom([0, 0.25, 0.5, 0.75, 1], [0, D["SAG_Q1"], D["SAG_Q2"], D["SAG_Q3"], D["SAG_REFF"]])(x)
def taper(x, t):   # as Hanwell.h taper(): 1.3's tapers, piecewise linear through t (tenths of the law's travel) at the quarters
    k = [0, t[0] / 10, t[1] / 10, t[2] / 10, 1]; x = clamp(x, 0, 1); i = min(3, int(x * 4)); return k[i] + (k[i + 1] - k[i]) * (x * 4 - i)
def mid_law(x): return (D["MID_K"] ** x - 1) / (D["MID_K"] - 1)
def knots5(t, x):   # piecewise linear through t at x = 0, 0.25, 0.5, 0.75, 1 (as Hanwell.h knots5)
    x = clamp(x, 0, 1) * 4; i = min(3, int(x)); return t[i] + (t[i + 1] - t[i]) * (x - i)

def clip_u(c):
    """as Hanwell.h clipU: the law's travel u from the Clip law's c (the threshold, the hold and the post makeup follow it)"""
    return _custom([0, 0.25, 0.5, 0.75, 1], [0, *D["CLIP_LAW"], 1])(c)

def clip_law(c, gA, gain=None):
    """as Hanwell.h clipGain / clipRout: the drive's gain G (the hold is 1 / G) and the hold's output resistor, from the Clip and
    Gain knobs (the controller's law; gain: the Gain knob 0-1, for the knee's per-Gain law)"""
    knee = D["CLIP_VKNEE"] * 10 ** (_custom([0, 0.25, 0.5, 0.75, 1], list(D["CLIP_KNEE_DB"]))(clamp(gain if gain is not None else 0.4, 0, 1)) / 20)   # (1.3) monotone cubic over Gain, as Hanwell.h
    u = clip_u(c)
    G = clamp(math.exp((1 - u) * math.log(D["JUB_DN_V"] / (D["CLIP_VPK"] * gA)) + u * math.log(D["CLIP_VLED"] / knee)), D["CLIP_GMIN"], D["R_CLIP"] / D["CLIP_RG"])
    ru, rl = D["R_GSRC"] + D["R_GAIN"] * (1 - gA) + 1, D["R_GAIN"] * gA + 1
    return G, max(D["CLIP_ROUT_MIN"], ru * rl / (ru + rl))

def clip_post(c, gain):
    """as Hanwell.h clipPost: the Clip controller's third gang, the post-distortion makeup at the follower's divider"""
    return 10 ** (knots5(D["CLIP_POST"], gain) * clip_u(c) ** knots5(D["CLIP_POST_POW"], gain) / 20)   # (1.3) along u, as Hanwell.h

def clip_makeup(c, gain):
    """as Hanwell.h clipMakeup: the level hold's makeup M (its gain is M / G), from the Clip law's travel c and the Gain knob (0-1)"""
    return 10 ** (knots5(D["CLIP_MK"], gain) * clip_u(c) ** D["CLIP_MK_POW"] / 20)   # (1.3) along u, as Hanwell.h

# the knobs cir() takes when a setting leaves them out (the verify scripts hand the plug-in the same, since its own defaults differ)
DEFAULTS = dict(gain=4, bass=5, middle=5, treble=6, presence=5, feedback=5, sag=2, master=5, jubilee=0, bright=0)

def cir(k, source, analysis, probes, two_channels=True, loop=None):
    """k: knob dict (gain, bass, middle, treble, presence, feedback, sag, jubilee (the Clip knob), master, bright). source: an ngspice
    source line body for VIN (e.g. 'SIN(0 0.1 220)' or 'DC 0 AC 1'). analysis: the .tran/.ac line. probes: wrdata list.
    loop: None (loop out: the Master drives the phase inverter; the second power section is the first one's twin) or the
    DSP's gains (gL, gR) from the send to each return. The second power section's nodes carry the suffix _2."""
    gA = clamp(taperG(k.get("gain", 4) / 10), 0.001, 0.999)
    t = clamp(taper(k.get("treble", 6) / 10, D["TAPER_TREB"]), 0.002, 0.998); b = clamp(bass_law(taper(k.get("bass", 5) / 10, D["TAPER_BASS"])), 0.001, 0.999); m = clamp(mid_law(taper(k.get("middle", 5) / 10, D["TAPER_MID"])), 0.002, 0.998)
    mA = clamp(taperM(k.get("master", 5) / 10), 0.0005, 0.9995)
    fa = _custom([0, 0.25, 0.5, 0.75, 1], [0, *D["FB_LAW"], 1])(clamp(k.get("feedback", 5) / 10, 0, 1))   # the Feedback pot: monotone cubic through FB_LAW
    pr = taper(k.get("presence", 5) / 10, D["TAPER_PRES"]); rpres = D["R_PRESPOT"] * (D["PRES_K"] ** (1 - pr) - 1) / (D["PRES_K"] - 1) + D["R_PRESMIN"]   # 50k reverse-log
    jub = k.get("jubilee", 0); cG, rout = clip_law(taper(jub / 10, D["TAPER_CLIP"]), gA, k.get("gain", 4) / 10)
    rclip = D["CLIP_RG"] * cG   # the two-gang digital pot (100k): the drive's feedback and the hold's input
    rhold = D["CLIP_RG"] * clip_makeup(taper(jub / 10, D["TAPER_CLIP"]), k.get("gain", 4) / 10)   # the hold's feedback: its makeup
    reff = sag_law(clamp(k.get("sag", 2) / 10, 0, 1)) if k.get("sag", 2) >= 0.05 else 0.0   # the Sag pot on its law
    nch = 2 if two_channels else 1
    Res = D["SPK_RE"] * D["SPK_QMS"] / D["SPK_QES"]; w0 = 2 * math.pi * D["SPK_FS"]
    L = []
    a = L.append
    a("* Hanwell, solid state (generated by hardware/netlist.py from hardware/design.py)")
    a(f".include {H}/../extern/rootstock/hardware/spice/j201_ps.lib")   # the J201 with a smooth cutoff and the measured knee (J201MX: Parker-Skellern, ngspice level 2, Z = 8; Rootstock v0.4.0)
    a(f".include {H}/spice/diodes.lib")   # the Clip strings' red LEDs
    a(".model DCLAMP D(IS=1e-12 N=0.05 RS=0.01)")
    a(f"VIN in 0 {source}")
    # supplies: the reservoirs bp, bn (bn the negative rail's magnitude)
    a(f"VPRE vpre 0 {D['PRE_VDD']}")
    a(f"VNLP nlp 0 {D['VNL']}"); a(f"RSP nlp bp {D['RSRC']}"); a(f"CBP bp 0 {D['CRES']}")
    a(f"VNLN nln 0 {D['VNL']}"); a(f"RSN nln bn {D['RSRC']}"); a(f"CBN bn 0 {D['CRES']}")
    if loop:   # both power sections in full
        lp, ln = "(max(I(VSENSE),0) + max(I(VSENSE_2),0))", "(max(-I(VSENSE),0) + max(-I(VSENSE_2),0))"
    else:
        lp, ln = f"({nch}*max(I(VSENSE),0))", f"({nch}*max(-I(VSENSE),0))"
    a(f"BIP bp 0 I={D['IQ']} + {lp}"); a(f"BIN bn 0 I={D['IQ']} + {ln}")
    if reff > 0:   # Sag: the servoed pass devices give rails bpo, bno = the reservoir less D (relay shorting them at Sag 0)
        ca = 1e-6
        for o_, r_, d_, l_ in (("bpo", "bp", "dp", lp), ("bno", "bn", "dn", ln)):
            a(f"BT{d_} t{d_} 0 V={reff}*{l_}")   # the droop the rail's load current asks for
            a(f"B{d_} 0 {d_} I=(V(t{d_})-V({d_}))/{D['SAG_TAU'] / ca}"); a(f"C{d_} {d_} 0 {ca}")
            a(f"BF{o_} {o_} 0 V=V({r_}) - min(max(V({d_}), {D['SAG_RON']}*{l_}), {D['SAG_DMAX']})")
        rp, rn = "bpo", "bno"
    else: rp, rn = "bp", "bn"
    a(f"RFEED {rp} vj {D['RFEED']}"); a(f"CJ vj 0 {D['CJ']}")
    a(f"REMU vj vemu {D['EMU_DIV_R']}"); a(f"CEMU vemu 0 {D['EMU_DIV_C']}")
    if nch == 2 and not loop:   # the second channel's quiescent JFET-rail load (same as this one's at rest)
        a("BJ2 vj 0 I=(V(vj)-V(pa))/" + f"{D['PI_RDA']} + (V(vj)-V(pb))/{D['PI_RDB']}")
        a("BE2 vemu 0 I=(V(vemu)-V(ea))/" + f"{D['PW_RD']} + (V(vemu)-V(eb))/{D['PW_RD']}")
    a(f"VBIAS vb 0 {D['PW_BIAS']}")
    sw = D["BUF_SWING"]
    def sat(x):   # as Hanwell.h buf(): linear to the swing less the knee, then a soft knee (slope 1 / (1 + t)^2) toward the swing
        lin, kn = sw - D["BUF_KNEE"], D["BUF_KNEE"]
        return f"((abs({x}) <= {lin}) ? ({x}) : sgn({x})*({lin} + {kn}*((abs({x})-{lin})/{kn})/(1+(abs({x})-{lin})/{kn})))"
    def buffer(name, node, out, gain=1.0):   # AC-coupled buffer (100 uF into 1M, then the op-amp at this gain), clipping at its rails
        a(f"C{name} {node} {name}i 100u"); a(f"R{name} {name}i 0 {D['R_BUFIN']}"); a(f"B{name} {out} 0 V={sat(f'{gain!r}*V({name}i)' if gain != 1.0 else f'V({name}i)')}")
    # input pad, V1
    a(f"RIN1 in g1 {D['RIN1']}"); a(f"RIN2 g1 0 {D['RIN2']}")
    a(f"XJ1 d1 g1 s1 J201MX"); a(f"RD1 vpre d1 {D['V1_RD']}"); a(f"RS1 s1 0 {D['V1_RS']}"); a(f"CS1 s1 0 {D['V1_CS']}")
    # gain network, cold clipper
    buffer("BU1", "d1", "b1", D["BUF1_GAIN"]); a(f"RGSRC b1 b1s {D['R_GSRC']}")
    a(f"C1 b1s a1 {D['C_V1']}"); a(f"RGS a1 pt {D['R_GSER']}"); a(f"CGS a1 pt {D['C_GSER']}")
    a(f"RG1 pt w {D['R_GAIN'] * (1 - gA) + 1}"); a(f"RG2 w 0 {D['R_GAIN'] * gA + 1}")
    a(f"CBR pt brs {D['C_BRIGHT']}"); a(f"RBRS brs w {D['R_BRSW_ON'] if k.get('bright') else D['R_BRSW_OFF']}")   # Bright: the cap and its switch
    a(f"CGA w 0 {D['C_GADD']}")
    if jub >= 0.05:   # Clip: the pot's switch opens; buffer, inverting drive (rail-limited op-amp), Rs, the strings, buffer, inverting hold, Rout
        # (each op-amp's inverting input carries its 2 pF: with the output on its rail the summing node is otherwise a pure-resistor node
        # behind a 1e5 gain, which ngspice could not step through at Gain 6, Clip 8, 1.2 V: no audible effect, a pole above 20 MHz)
        a(f"CPAD w 0 {D['C_CLIPPAD']}"); buffer("BU5", "w", "wb")
        a(f"RCG wb cfi {D['CLIP_RG']}"); a(f"RCF cfi vd {rclip}"); a(f"EOA oar 0 0 cfi 1e5"); a("CCFI cfi 0 2p"); a(f"BOA vd 0 V={sat('V(oar)')}")
        a(f"RCS vd kk {D['CLIP_RS']}")
        for n in range(int(D["N_STRINGS"])):
            a(f"DU1_{n} kk u1_{n} LEDRED"); a(f"DU2_{n} u1_{n} 0 LEDRED")
            a(f"DD1_{n} 0 kk D1N4007")   # (1.3) the silicon side (was a red LED)
        a(f"RKB kk 0 {D['R_BUFIN']}"); a(f"BBK kb 0 V={sat('V(kk)')}")
        a(f"RCF2 kb chn {rclip}"); a(f"RCG2 chn clc {rhold}"); a(f"EOH cloar 0 0 chn 1e5"); a("CCHN chn 0 2p"); a(f"BBU4 clc 0 V={sat('V(cloar)')}")
        # the hold's output network: a replica of the Gain network's source impedance (the pot's lower part, in parallel with C_V1,
        # 16k || 15n, 3.83k and the pot's upper part), so the gate's conduction charges a C_V1 as it does at Clip 0
        a(f"RCOL clc wg {D['R_GAIN'] * gA + 1}"); a(f"CCOU clc co1 {D['C_V1']}"); a(f"RCOS co1 co2 {D['R_GSER']}"); a(f"CCOS co1 co2 {D['C_GSER']}"); a(f"RCOU co2 wg {D['R_GSRC'] + D['R_GAIN'] * (1 - gA) + 1}")
        cg = "wg"
    else: cg = "w"
    a(f"XJ2 d2 {cg} s2 J201MX"); a(f"RD2 vpre d2 {D['COLD_RD']}"); a(f"RS2 s2 sx2 {D['COLD_RS1']}"); a(f"RS2B sx2 0 {D['COLD_RS'] - D['COLD_RS1']}"); a(f"CS2 sx2 0 {D['COLD_CS']}")
    # node J, the Clip strings, node Y
    buffer("BU2", "d2", "b2"); a(f"RJSRC b2 b2s {D['R_JSRC']}")
    a(f"C2 b2s a2 {D['C_COLD']}"); a(f"RJ a2 j {D['R_J']}"); a(f"CJJ j 0 {D['C_J']}")
    a(f"RINT j y {D['R_INT']}"); a(f"CINT j y {D['C_INT']}"); a(f"RY y 0 {D['R_Y']}"); a(f"CYA y 0 {D['C_YADD']}")
    # V2a, source follower
    a(f"XJ3 d3 y s3 J201MX"); a(f"RD3 vpre d3 {D['V2A_RD']}"); a(f"RS3 s3 0 {D['V2A_RS']}")
    a(f"XJ4 vpre d3 s4 J201MX"); a(f"RS4 s4 0 {D['SF_RS']}")
    # tone stack, Master
    buffer("BU3", "s4", "b3", D["BUF3_GAIN"] * (clip_post(taper(jub / 10, D["TAPER_CLIP"]), k.get("gain", 4) / 10) if jub >= 0.05 else 1.0)); a(f"RSSRC b3 s4b {D['R_SSRC']}")
    a(f"CT s4b tt {D['C_TT']}"); a(f"RT1 tt tw {D['R_TREB'] * (1 - t) + 1}"); a(f"RT2 tw tb {D['R_TREB'] * t + 1}")
    a(f"RSL s4b x {D['R_SLOPE']}"); a(f"CTB x tb {D['C_TB']}"); a(f"CTM x mt {D['C_TM']}")
    a(f"RB tb mt {D['R_BASS'] * b + 1}"); a(f"RM mt 0 {D['R_MID'] * m + D['R_MIDMIN']}")
    a(f"RMA tw mw {D['R_MASTER'] * (1 - mA) + 1}"); a(f"RMB mw 0 {D['R_MASTER'] * mA + 1}")
    def section(x, inp):
        """one power section, node and part names suffixed x, its phase inverter's gate 1 coupled from node inp"""
        # phase inverter: gate 1 through 220n (100k to the tail junction), gate 2 from the feedback node
        a(f"CPI{x} {inp} g5{x} {D['C_PIIN']}"); a(f"RL5{x} g5{x} jj{x} {D['R_PILEAK']}"); a(f"CPA{x} g5{x} 0 {D['C_PIADD']}")
        a(f"RFP1{x} f{x} fw{x} {D['R_FBPOT'] * (1 - fa) + 1}"); a(f"RFP2{x} fw{x} 0 {D['R_FBPOT'] * fa + 1}")
        a(f"CF2{x} fw{x} g6{x} {D['C_FB2']}"); a(f"RL6{x} g6{x} jj{x} {D['R_FB2LEAK']}")
        a(f"XJ5{x} pa{x} g5{x} st{x} J201MX"); a(f"XJ6{x} pb{x} g6{x} st{x} J201MX"); a(f"RDA{x} vj pa{x} {D['PI_RDA']}"); a(f"RDB{x} vj pb{x} {D['PI_RDB']}")
        a(f"RBT{x} st{x} jj{x} {D['PI_RB']}"); a(f"RTT{x} jj{x} 0 {D['PI_RT']}")
        a(f"CMA{x} pa{x} 0 {D['C_MILLER']}"); a(f"CMB{x} pb{x} 0 {D['C_MILLER']}")
        # coupling to the power-character stage (series resistor, 220k leak to +0.9 V)
        for s_, src in (("a", "pa"), ("b", "pb")):
            a(f"CC{s_}{x} {src}{x} c{s_}{x} {D['C_PW']}"); a(f"RSE{s_}{x} c{s_}{x} g{s_}{x} {D['R_PWSER']}"); a(f"RGL{s_}{x} g{s_}{x} vb {D['R_PWLEAK']}")
            a(f"XJ{s_}E{x} e{s_}{x} g{s_}{x} so{s_}{x} J201MX"); a(f"RDE{s_}{x} vemu e{s_}{x} {D['PW_RD']}"); a(f"RSO{s_}{x} so{s_}{x} 0 {D['PW_RS']}")
        # class AB power amp (behavioural): GV x (V(ea) - V(eb)) through 80 kHz, RO out, clamped 2.5 V inside each rail
        a(f"BDIF{x} dif{x} 0 V={D['GV']}*(V(ea{x})-V(eb{x}))"); a(f"RLP{x} dif{x} lp{x} 1k"); a(f"CLP{x} lp{x} 0 {1 / (2 * math.pi * D['AMP_BW'] * 1e3)}")
        a(f"ESRC{x} src{x} 0 lp{x} 0 1"); a(f"RO{x} src{x} spk{x} {D['RO']}")
        a(f"BHI{x} hi{x} 0 V=V({rp})-{D['AMP_DROP']}"); a(f"BLO{x} lo{x} 0 V=-(V({rn})-{D['AMP_DROP']})")
        a(f"DHI{x} spk{x} hi{x} DCLAMP"); a(f"DLO{x} lo{x} spk{x} DCLAMP")
        # speaker (current sensed)
        a(f"VSENSE{x} spk{x} sp{x} 0"); a(f"RSE{x} sp{x} n1{x} {D['SPK_RE']}"); a(f"LSE{x} n1{x} n2{x} {D['SPK_LE']}")
        a(f"RES{x} n2{x} 0 {Res}"); a(f"LES{x} n2{x} 0 {Res / (w0 * D['SPK_QMS'])}"); a(f"CES{x} n2{x} 0 {D['SPK_QMS'] / (w0 * Res)}")
        a(f"RZB{x} sp{x} zb{x} {D['R_ZOB']}"); a(f"CZB{x} zb{x} 0 {D['C_ZOB']}")
        # feedback and presence
        a(f"RNF{x} spk{x} f{x} {D['R_NFB']}"); a(f"RFS{x} f{x} 0 {D['R_FBSHUNT']}"); a(f"CPR{x} f{x} pp{x} {D['C_PRES']}"); a(f"RPR{x} pp{x} 0 {rpres}")
        a(f"RST{x} f{x} fs{x} {D['R_STEP']}"); a(f"CST{x} fs{x} 0 {D['C_STEP']}")
    if not loop: section("", "mw")
    else:
        # the send: 220n into the buffer's 137k (the phase inverter's input, as the Master sees it at low frequencies) and its 10p
        a(f"CSND mw snd {D['C_PIIN']}"); a(f"RSND snd 0 {D['R_SEND']}"); a(f"CSNA snd 0 {D['C_SEND']}")
        kret = 1 + D["R_RETF"] / D["R_RETG"]
        for x, gx in (("", loop[0]), ("_2", loop[1])):   # the DSP (a gain per return), each return stage, 22k, its power section
            a(f"BRT{x} rt{x} 0 V={sat(f'{kret * gx}*V(snd)')}"); a(f"RRET{x} rt{x} ri{x} {D['R_RET']}")
            section(x, f"ri{x}")
    a(analysis)
    a(".options reltol=1e-4 abstol=1e-11 vntol=1e-6 gmin=1e-11 itl4=200")
    a(".control"); a("run"); a(f"wrdata OUT {' '.join(probes)}"); a(".endc"); a(".end")
    return "\n".join(L) + "\n"

def run(net, timeout=3600):
    d = tempfile.mkdtemp(); f = os.path.join(d, "c.cir"); o = os.path.join(d, "o.txt")
    open(f, "w").write(net.replace("OUT", o))
    r = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, timeout=timeout)
    if not os.path.exists(o): raise RuntimeError(r.stdout[-3000:] + r.stderr[-3000:])
    return np.loadtxt(o)

if __name__ == "__main__":
    k = dict(gain=4, master=5, feedback=5, presence=5, sag=2, treble=6, middle=5, bass=5)
    print(cir(k, "SIN(0 0.1 220)", ".tran 2.6u 0.1 0 2.6u", ["v(spk)"])[:4000])
