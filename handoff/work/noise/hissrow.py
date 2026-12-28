"""(2026-12-16, hissaudit14: the integrated tree, split supply) as hissaudit.py, for the tree with the regulators as parts: no mid-rail
(every op-amp's + input at ground or its signal); each LM317 / LM337 (the +30 V and the +-15 V pair) its own source, the sheet's 0.003 % of
the output (10 Hz - 10 kHz) referred to its 1.25 V reference (0.375 uV/rtHz) injected at the reference, so CADJ, R1 / R2 and R_OPF /
C_OPF act on it in the deck itself; every op-amp's PSRR against its own two rails' AC (the preamp's vop / von, the servo's v15p /
v15n, the LM3886s' Sag rails). With HW_SAG=parts the servo is its parts (no SAG figure); reduced, the 290 nV on each rail as before.
(2026-12-16) the hiss audit (the family rule): every behavioural or ideal element in the hiss netlist listed, with the real part it
stands for and whether that part's noise is in the figure; then the hiss with every uncounted source put in from its data sheet. Pass
rule: no element left unmapped (the listing is mechanical: an element the table does not know fails the run). Settings: Master 0 and 1
x Clip 0 / 5 / 10 (Gain 5), and Gain 10 / Clip 10, Gain 5 / Clip 5 at Master 5; both trees (1.4 staging, 1.3.1 released).

What the audit puts in (typ = the sheet's typical, the only figure most sheets give for noise):
- op-amps (per part, from its sheet, by the macro's renn or the behavioural stage's part):
    OPA2134 (SBOS058): 1.2 uVrms 20 Hz-20 kHz typ = 8.49 nV/rtHz white-equivalent (1/f in); In 3 fA/rtHz; PSRR 106 dB typ, 90 min
    OPA2140 (SBOS498): 5.1 nV/rtHz at 1 kHz (0.1-10 Hz 250 nVpp: its 1/f adds < 1 % in band); In 0.8 fA; PSRR 0.1 uV/V typ, 0.5 max
    OPA1612 (SBOS450): 1.2 uVpp 20 Hz-20 kHz typ = 1.27 nV/rtHz white-equivalent; In 1.7 pA/rtHz at 1 kHz typ; PSRR 0.1 uV/V typ, 1 max
    LM3886 (SNAS091C): the macro's 17.5k (17 nV/rtHz, above its 2.0 uV IHF-A typ); In = shot noise of its 0.2 uA typ bias (0.25 pA);
      PSRR 120 dB typ, 85 min, against its own rails (the Sag servo's noise below)
  Behavioural OPA2134 stages get their voltage noise as a series resistor at the sensing node (the B draws no current, so the resistor
  adds only noise) with the gain resistors' noise (BU1: 14k / 10k = 5.83k; BU3: the 100k / 5.04k divider, 4.80k, referred through its
  gain; the difference amplifier: 20k / 10k, worked below); macro instances get renn raised to the white-equivalent. Current noise
  as a noiseless current source at each input, into whatever impedance the circuit puts there. PSRR as the rail noise x PSRR at
  the + input (input-referred, as the sheets state it).
- the preamp rail VPRE: LM317 (SLVS044X) RMS output noise 0.003 % of VOUT, 10 Hz-10 kHz, typ = 900 uV at 30 V = 9.0 uV/rtHz white
  (no CADJ: the parts list names none). RAIL=cadj: x 1.25 / 30 (CADJ bypasses the adjust divider: the reference's noise only; an
  inference from the circuit, not a sheet figure). One node, correlated everywhere it reaches: VPRE itself (every J201 drain load,
  J4's drain), the op-amps' rails through their PSRR, VBIAS through its divider ratio (0.9 / 30, unbypassed: the worst; the part is
  not on the parts list).
- the op-amps' mid-rail (the signal ground of every op-amp section): until 1.4 no part on the parts list; 1.4 names it, two 10k across
  the 30 V rail with 100 uF on the bottom leg and an OPA2134 follower: its sheet noise (8.49 nV/rtHz, MID) at the + input of every
  op-amp whose + input is the signal ground; the divider's own noise and the rail's half through it sit under its 0.32 Hz corner
  (the rail's 4.5 uV/rtHz down 73 dB A-weighted: about 1 nV, left out).
- the Sag servo, from its named parts (README, droop circuit; OPA2140 sheet 5.1 nV/rtHz): the error amp's summing node referred to
  the difference amplifier's output (its en x 2.51 noise gain, the 100k / 100k / 196k inputs' own noise, the D / 4 follower, the
  standing-drop trimmer carrying the rail's half / 101, the 40k / 10k difference amplifier's own 21 nV) is 73 nV/rtHz; the loop holds
  the drop at 4x that: 290 nV/rtHz on each pass device's rail (SAG). Reaches the signal through RFEED / CJ and EMU_DIV (the JFET
  rail and the power-character feed) and the LM3886's PSRR.
- the J201s' excess (1/f) noise: Vishay Siliconix J/SST201 (70233 Rev. G), "Equivalent Input Noise Voltage vs. Frequency", ID 100 uA,
  VDS 10 V, read at 10 / 30 / 100 / 300 / 1k / 3k / 10k / 30k / 100k Hz: 17.3 / 14.6 / 12.0 / 9.9 / 8.0 / 6.3 / 5.1 / 4.4 / 4.25 nV/rtHz
  (typ). The excess over its 100 kHz floor (the channel's thermal noise, which the model already has) goes in at each gate, fitted
  as five low-passed white sources (a resistor's own noise across its capacitor). The VGS = 0 curve (higher current) is lower; the
  100 uA curve is taken for every stage.
- 1.3.1's behavioural power amp: the LM3886's 14 nV/rtHz (2.0 uV IHF-A typ) at its input through GV. Its OPA2134 current-sense amp
  (gain 330) is not in 1.3.1's deck as a part, so 1.3.1's audited figure stays an under-estimate: the comparison favours 1.3.1.
Not put in: the unregulated rails' ripple (hum, not hiss; the hum check has it).
python hissaudit.py ROOT LABEL [list]   env RAIL=cadj, PSRR=min, MID=<nV>, SAG=<nV>, GAIN=<g>"""
import sys, os, re, importlib, numpy as np
from scipy.optimize import nnls
ROOT, LABEL = sys.argv[1], sys.argv[2]; LIST = "list" in sys.argv[3:]
sys.path.insert(0, ROOT); n = importlib.import_module("netlist")
K4T = 4 * 1.380649e-23 * 300.15
def rfor(e): return e * e / K4T   # the resistor whose thermal noise is e (V/rtHz)
PMIN = os.environ.get("PSRR") == "min"
def psrr(typ_db, min_db): return 10 ** (-(min_db if PMIN else typ_db) / 20)
# part: (en V/rtHz, In A/rtHz, PSRR as a ratio)
PART = {"OPA2134": (1.2e-6 / np.sqrt(20e3 - 20), 3e-15, psrr(106, 90)),
        "OPA2140": (5.1e-9, 0.8e-15, psrr(140, 126)),
        "OPA2182": (5.7e-9, 165e-15, psrr(146, 146)),   # SBOS936E: 0.005 uV/V typical, 0.05 at most
        "OPA2189": (5.2e-9, 165e-15, psrr(146, 146)),   # SBOS830I: 0.005 uV/V typical, 0.05 at most
        "OPA1612": (1.2e-6 / 6.6 / np.sqrt(20e3 - 20), 1.7e-12, psrr(140, 120)),
        "LM3886": (None, np.sqrt(2 * 1.602e-19 * 0.2e-6), psrr(120, 85))}
RENN = {3860.0: "OPA2134", 1570.0: "OPA2140", 1630.0: "OPA2189", 1960.0: "OPA2182", 73.0: "OPA1612", 17500.0: "LM3886"}
E_OP = PART["OPA2134"][0]; R_OP = rfor(E_OP)
RAIL = os.environ.get("RAIL", "on"); E_REF = 0.003e-2 * 1.25 / np.sqrt(10e3 - 10) * (1e-9 if RAIL == "off" else 1.0)   # each regulator's reference
NOJ, NOOP = bool(os.environ.get("NOJ")), bool(os.environ.get("NOOP"))   # (breakdown) leave out the J201 excess / the op-amps' en and In
JLEAK = float(os.environ.get("JLEAK", "0"))   # A at every J201 gate: 2e-9 covers the sheet's 100 pA maximum at 70 C (1.64 nA) plus ten times its rise with drain-gate voltage at the highest rest point (22.5 V)
E_MID = float(os.environ.get("MID", "8.49")) * 1e-9; E_SAG = float(os.environ.get("SAG", "290")) * 1e-9
# the J201's excess noise: the sheet's curve less its 100 kHz floor, fitted as low-passed white sources at fixed corners
JF = np.array([10, 30, 100, 300, 1e3, 3e3, 10e3, 30e3]); JE = np.array([17.3, 14.6, 12.0, 9.9, 8.0, 6.3, 5.1, 4.4]) * 1e-9
JX2 = np.maximum(JE ** 2 - 4.25e-9 ** 2, 0); JC = np.array([3.0, 30.0, 300.0, 3000.0, 30000.0])
JA, _ = nnls(1 / (1 + (JF[:, None] / JC[None, :]) ** 2) / JX2[:, None], np.ones(len(JF)))   # fit in relative terms
def jfit(f): return np.sqrt(np.sum(JA / (1 + (f / JC) ** 2)))
# the difference amplifier (20k in, 10k feedback, both sides; gain 0.5): output noise referred to its input
def da_in(r1=20e3, r2=10e3):
    g = r2 / r1; out2 = (E_OP * (1 + g)) ** 2 + K4T * (r2 + r1 * g * g + (r1 * r2 / (r1 + r2)) * (1 + g) ** 2); return np.sqrt(out2) / g
ROLE = [   # (pattern on the element's line, part, noise in the raw deck, what the audit adds)
    (r"^VIN\b", "test input (the jack shorted)", "n/a", "-"),
    (r"^BR(PRE|P15|N15)\b", "LM317 / LM337 regulator (its reference, R1 / R2, CADJ in the deck)", "NO", "the reference's noise (sheet: 0.003 % of VOUT)"),
    (r"^VSR(PRE|P15|N15)\b|^VSGID|^VSGPC|^VSB[PN]O", "current probe (zero volts: no part)", "n/a", "-"),
    (r"^BIR(PRE|P15|N15)\b", "supply model (the regulator's input current on its reservoir)", "n/a (no part)", "-"),
    (r"^VAUX\b", "the +30 V regulator's reservoir (unregulated)", "hum only", "-"),
    (r"^VSGAUX\b", "the Sag pump reduced (no-load voltage over the reservoir)", "hum only", "-"),
    (r"^VNL[PN]\b", "toroid + bridge + 10 mF reservoir (unregulated)", "hum only (hum check)", "-"),
    (r"^VBIAS\b", "power-character gate bias (until 1.4 no part: a divider assumed, unbypassed)", "NO", "rail noise x 0.9 / 30"),
    (r"^VSENSE", "current probe in the LM3886's output lead (zero volts: no part)", "n/a", "-"),
    (r"^BFb[pn]o", "Sag servo: the pass device's rail", "NO", "servo noise on the rail"),
    (r"^BCH2|^BIP|^BIN|^BT|^Bd[pn]\b|^BJ2|^BE2", "supply model (load currents, droop target, the other channel's DC load)", "n/a (no part)", "-"),
    (r"^BBU1\b", "OPA2134 non-inverting x2.4 (14k / 10k)", "NO", "en, In, PSRR + 5.83k"),
    (r"^BBU[25]\b|^BBK\b|^BXB\b|^BEB\b|^BPB\b", "OPA2134 unity buffer", "NO", "en, In, PSRR"),
    (r"^BOA\b|^BBU4\b", "1.3.1: the swing limit of the ideal op-amp before it (EOA / EOH)", "n/a", "- (counted at that op-amp)"),
    (r"^BBU3\b", "100k / 5.04k divider + OPA2134 follower", "NO", "en, In, PSRR + 4.80k, referred through the divider"),
    (r"^BBF", "OPA2134 buffer in the LM3886 loop", "NO", "en, In, PSRR"),
    (r"^BDA", "OPA2134 difference amplifier 20k / 10k", "NO", f"{da_in() * 1e9:.1f} nV/rtHz at its input"),
    (r"^EOA\b|^EOH\b", "OPA2134 (1.3.1's ideal op-amp)", "NO", "en, PSRR, mid-rail at its + input"),
    (r"^BVP|^BVN", "the LM3886's supply pins (the Sag rails)", "LM3886 PSRR infinite", "servo noise x LM3886 PSRR at its + input"),
    (r"^BSPK", "measurement: the speaker's voltage", "n/a", "-"),
    (r"^BDIF|^ESRC|^BHI|^BLO", "1.3.1's behavioural power amp (LM3886 + 0.22 ohm + OPA2134 sense x330)", "NO", "LM3886 14 nV/rtHz at its input (sense amp: none, see the doc)"),
    (r"^X\S+ .* J201MX\s*$", "J201 (J201MX)", "channel thermal only (the card's Kf set to 0 in ng())", "excess noise from the sheet's curve at its gate"),
    (r"^EDSP", "the effects loop at unity (converters: not in either amp's deck)", "n/a", "-"),
    (r"^X\S+ .* OPAMPX? ", "op-amp macro (OPAMP / OPAMPX): part by its renn", "white en (renn) only", "en to the band figure, In at both inputs, PSRR"),
]
def role(line):
    for p, part, raw, add in ROLE:
        if re.search(p, line, re.I): return part, raw, add
    return None
def audit(t):
    out, rows, unm, add = [], [], [], [f"RNZSP nzsp 0 {rfor(E_SAG):.6g}", f"RNZSN nzsn 0 {rfor(E_SAG):.6g}"]
    k = 0; ACR = {}
    def acr(node):   # a rail's AC part (noise), for PSRR: a unity copy high-passed at 0.16 Hz into its own 1 ohm (the rail is not loaded)
        if node not in ACR:
            j = len(ACR); ACR[node] = f"nzac{j}"; add.extend([f"EACR{j} nzar{j} 0 {node} 0 1", f"CACR{j} nzar{j} nzac{j} 1", f"RACR{j} nzac{j} 0 1"])
        return ACR[node]
    def inoise(node, i_n):   # a noiseless current source of i_n A/rtHz into node: a 1k resistor's noise through a G
        nonlocal k; k += 1; add.append(f"RNI{k} nzi{k} 0 1000"); add.append(f"GNI{k} {node} 0 nzi{k} 0 {i_n / np.sqrt(K4T * 1000):.6g}")
    for l in t.splitlines():
        w = l.split()
        if not w or l[0] in "*.+": out.append(l); continue
        nm = w[0]; c = nm[0].upper()
        if c not in "BEGFHVX": out.append(l); continue
        r = role(l)
        if r is None: unm.append(nm); out.append(l); continue
        rows.append((nm, *r))
        if re.match(r"^BR(PRE|P15|N15)$", nm):   # the reference's noise into the regulator's reference arm
            add.append(f"RNZ{nm} nz{nm} 0 {rfor(E_REF):.6g}"); out.append(re.sub(r"V\((ad[^)]+)\)", lambda m_: f"(V({m_.group(1)})+V(nz{nm}))", l, count=1)); continue
        if re.match(r"^BFb[pn]o", nm):
            nz = "nzsp" if "bpo" in nm else "nzsn"; out.append(l.rstrip() + f" + V({nz})"); continue
        if c == "B" and re.match(r"^BBU[1235]$|^BBK$|^BXB$|^BEB$|^BPB$|^BBF", nm):
            nodes = sorted(set(re.findall(r"V\(([^),]+)\)", l)) - {"vop", "von"})
            if len(nodes) == 1:
                p = nodes[0]; g = re.search(r"\(\(abs\(([0-9.eE+-]+)\*V\(", l); g = float(g.group(1)) if g else 1.0
                rr = R_OP; ps = PART["OPA2134"][2]
                if nm == "BBU1": rr = R_OP + 14e3 * 10e3 / 24e3
                if nm == "BBU3": rr = (R_OP + 100e3 * 5.04e3 / 105.04e3) / g ** 2; ps /= g
                k += 1; q, s = f"nza{k}", f"nzb{k}"
                if NOOP: rr = 1e-3
                out.append(f"RNZ{k} {p} {q} {rr:.6g}"); out.append(f"ENZ{k} {s}x {q} {acr('vop')} 0 {ps:.6g}"); out.append(f"ENY{k} {s} {s}x {acr('von')} 0 {ps:.6g}")
                out.append(l.replace(f"V({p})", f"V({s})"))
                if not NOOP: inoise(p, PART["OPA2134"][1])
                continue
        if c == "B" and nm.startswith("BDA"):
            p = re.search(r"V\((boa[^)]*)\)", l).group(1); k += 1
            out.append(f"RNZ{k} {p} nza{k} {(1e-3 if NOOP else rfor(da_in())):.6g}"); out.append(l.replace(f"V({p})", f"V(nza{k})")); continue
        if c == "B" and nm.startswith("BDIF"):   # 1.3.1: GV x (V(ea) - V(eb)): the LM3886's 14 nV at its input, referred back through GV
            gv = float(re.search(r"V=([0-9.eE+-]+)\*", l).group(1)); p = re.search(r"V\((ea[^)]*)\)", l).group(1); k += 1
            out.append(f"RNZ{k} {p} nza{k} {rfor(14e-9 / gv):.6g}"); out.append(l.replace(f"V({p})", f"V(nza{k})")); continue
        if c == "E" and re.match(r"^EO[AH]$", nm) and len(w) == 6:   # 1.3.1's ideal op-amps: E out 0 + - gain, + the signal ground
            k += 1; out.append(f"EMZ{k} nzm{k} 0 nzmid 0 1"); out.append(f"EPZ{k} nzp{k} nzm{k} nzreg 0 {PART['OPA2134'][2]:.6g}")
            out.append(f"RNZ{k} nzp{k} nzc{k} {R_OP:.6g}"); out.append(" ".join([w[0], w[1], w[2], f"nzc{k}", w[4], w[5]]))
            inoise(w[4], PART["OPA2134"][1]); continue
        if c == "X" and ("OPAMP" in w or "OPAMPX" in w):
            i = w.index("OPAMP") if "OPAMP" in w else w.index("OPAMPX"); inp, inn = w[1], w[2]
            renn = float(re.search(r"renn=([0-9.eE+-]+)", l).group(1)); part = RENN.get(renn)
            if part is None: unm.append(nm + f" (renn {renn}: no part)"); out.append(l); continue
            en, i_n, ps = PART[part]; par = " ".join(w[i + 1:])
            if en is not None and not NOOP: par = re.sub(r"renn=[0-9.eE+-]+", f"renn={rfor(en):.6g}", par)
            k += 1; kx = k; vp_, vn_ = w[4], w[5]
            out.append(f"EPZ{kx} nzq{kx} {inp} {acr(vp_)} 0 {ps:.6g}"); out.append(f"EPY{kx} nzp{kx} nzq{kx} {acr(vn_)} 0 {ps:.6g}")
            if inp != "0" and not NOOP: inoise(inp, i_n)
            if not NOOP: inoise(inn, i_n)
            out.append(" ".join([w[0], f"nzp{kx}"] + w[2:i + 1]) + " " + par); continue
        if c == "X" and w[-1] == "J201MX" and not NOJ:   # the excess noise in series with the gate
            if JLEAK: inoise(w[2], np.sqrt(2 * 1.602e-19 * JLEAK))   # (2026-12-23) shot noise of the gate's leakage
            g = w[2]; k += 1; parts = []
            for j, (a, fc) in enumerate(zip(JA, JC)):
                if a <= 0: continue
                R = a / K4T; C = 1 / (2 * np.pi * fc * R); add.append(f"RJX{k}_{j} njx{k}_{j} 0 {R:.6g}"); add.append(f"CJX{k}_{j} njx{k}_{j} 0 {C:.6g}"); parts.append(f"V(njx{k}_{j})")
            out.append(f"BJX{k} njs{k} 0 V={'+'.join(parts)}"); out.append(f"EJX{k} njg{k} {g} njs{k} 0 1")
            out.append(" ".join([w[0], w[1], f"njg{k}"] + w[3:])); continue
        out.append(l)
    i = next(j for j, l in enumerate(out) if l.strip().lower() in (".control", ".end"))   # the deck's own cards end there
    return "\n".join(out[:i] + add + out[i:]), rows, unm
def aw(f):
    f2 = f * f; ra = 12194 ** 2 * f2 * f2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2)); return ra * 10 ** (2.0 / 20)
PICK = "RSTIMPU stimpk stimpk1 8200\nLSTIMPU stimpk1 in 4.4\nCSTIMPU in 0 470e-12"   # the family's shared source (hiss_noise.py, sha256 ee633c9d): a stated typical, not a measured pickup
def ng(txt, ctl):
    """(output, how the operating point was found) of a deck with its control block replaced"""
    import subprocess, tempfile
    d = tempfile.mkdtemp(); f = d + "/c.cir"; i = txt.index(".control"); body = re.sub(r"(?m)^\.(noise|ac|tran|op)\b.*$", "", txt[:i])
    if os.environ.get("KF") != "card":   # (2026-12-23, Rickhouse's finding) the card carries its own flicker term (Kf=60.54e-18, about 4 x the sheet's voltage noise at 1 kHz); audit() adds the sheet's excess, so the card's goes out: every .include whose text sets Kf is read from a copy with Kf=0
        def nokf(m):
            q = open(m.group(1)).read(); q2, c = re.subn(r"(?i)\bKf\s*=\s*[0-9.eE+-]+\w*", "Kf=0", q)
            if not c: return m.group(0)
            g = d + "/nokf_" + os.path.basename(m.group(1)); open(g, "w").write(q2); return ".include " + g
        body = re.sub(r"(?m)^\.include (\S+)$", nokf, body)
    open(f, "w").write(body + ".control\n" + ctl.replace("OUT", d + "/o.txt") + "\n.endc\n.end\n"); r = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, timeout=1800); o = r.stdout + r.stderr
    how = "FAILED" if re.search("Transient op failed|could not be simulated", o) else "fallback" if "Transient op finished" in o or "Transient op started" in o else "ok"
    return o, how, d + "/o.txt"
def seeds(t):
    """.nodeset lines from the deck's own operating point before the noise sources go in"""
    t = n.seeded(t) if hasattr(n, "seeded") else t; o, how, _ = ng(t, "op\nprint all")
    return "".join(f".nodeset v({a})={b}\n" for a, b in re.findall(r"(?m)^([^\s#.=]+) = ([-+0-9.eE]+)$", o)), how
def spec(t, sd):
    o, how, f = ng(t.replace("\n", "\n" + sd, 1), "noise v(spk) VIN dec 40 20 20000\nsetplot noise1\nwrdata OUT onoise_spectrum")
    if how != "ok": raise RuntimeError(f"noise about a {how} operating point"); 
    a = np.loadtxt(f); return a[:, 0], a[:, 1]
if LABEL.startswith("131"):   # 1.3.1 is on a single 30 V rail with ideal op-amps: hissaudit.py's audit is the one written for it (same sources, same part table)
    src_ = open(os.path.expanduser("~/hanwell-work/noise/hissaudit.py")).read(); G_ = {"__name__": "a131"}; exec(compile(src_[:src_.index("\ndef main(")] if "\ndef main(" in src_ else src_.split("if __name__")[0], "hissaudit.py", "exec"), G_)
    audit = G_["audit"]; assert G_["PART"]["OPA2134"][:2] == PART["OPA2134"][:2]
HIS = dict(gain=9.6151, bass=8.5, middle=6.4728, treble=7.6646, presence=6.1356, feedback=6.7852, sag=2.8, master=4.3, bright=1, jubilee=4.7 if LABEL.startswith("131") else 1)   # (2026-12-23) his setting: 1.3.1's Clip 4.7 is position 1
MIG = {l.split()[0]: np.array(l.split()[1:], float) for l in open(os.path.expanduser("~/hanwell-work/noise/mig131.txt"))}   # HanwellMigrate.h from131 at 0, 0.01 .. 10
G131 = np.arange(1001) * 0.01
MIGN = {l.split()[0]: np.array(l.split()[1:], float) for l in open(os.path.expanduser("~/hanwell-work/noise/mig131_final.txt"))} if "BASS_LAW" in open(os.path.join(ROOT, "design.py")).read() else MIG   # (2026-12-24) the final Bass, Presence and Sag laws; HIS above stays in the old numbers
def main():
    """hissrow.py ROOT LABEL -> hissrow_LABEL.npz: the audited hiss and the small-signal response at the speaker, jack shorted and with the pickup. Settings are 1.3.1
    knob numbers; a 1.4 tree gets them through the session migration (the same sound by its definition); Clip keeps its number."""
    old = LABEL.startswith("131"); his131 = {a: (float(np.interp(v, MIG[a], G131)) if a in MIG and a != "sag" else v) for a, v in HIS.items()}
    base = dict(bass=5, middle=5, treble=5, presence=5, feedback=5, sag=0, bright=0)
    SETS = [("his", his131)] + [(f"g{g}c{c}m{m}", dict(base, gain=g, jubilee=c, master=m)) for m, gs in ((5, (0, 2, 5, 10)), (1, (5,)), (0, (5,))) for g in gs for c in (0, 1, 5, 10)]
    # Gain 0: the map sends end to end, but 1.4's pot stops at a higher divider ratio than 1.3.1's (5-7 dB louder), so the matched pair is 1.4's Gain 0 with the highest
    # 1.3.1 Gain whose divider is still at or under it
    g0 = float(G131[np.flatnonzero(MIG["gain"] < 1e-3).max()]); print(f"1.4 Gain 0 matches 1.3.1 Gain {g0:.2f}")
    SETS += [("mast10", dict(his131, master=10))]   # (2026-12-25) the send and return stages behind an open Master
    SETS += [(f"g0={g0:.2f}c{c}m5", dict(base, gain=g0, jubilee=c, master=5)) for c in (0, 1, 5, 10)]
    RAW = bool(os.environ.get("QUIET"))   # (2026-12-25) QUIET="gain,master ..": the Clip switch's quiet-turn settings, knobs as they are in this tree, for the click limit (0.1 % level of the band-limited hiss)
    if RAW: SETS = [(f"q g{g} m{m} c{c}", dict(bass=8.3066, middle=6.4728, treble=7.6646, presence=7.1855, feedback=6.7852, sag=0, bright=1, gain=float(g), master=float(m), jubilee=c) | {q.split('=')[0]: float(q.split('=')[1]) for q in os.environ.get('KN', '').split(',') if q}) for g, m in (q.split(",") for q in os.environ["QUIET"].split()) for c in range(int(os.environ.get("NC","11")))]
    if os.environ.get("ONLY"): SETS = [v for v in SETS if os.environ["ONLY"] in v[0]]
    out = {}; allunm = set()
    for name, kk in SETS:
        if not old and not RAW: kk = {a: (float(np.interp(v, G131, MIGN[a])) if a in MIGN else v) for a, v in kk.items()}
        if os.environ.get("PLANT"): kk = dict(kk, **{os.environ["PLANT"]: 5})   # the stop's own test
        un = set(kk) - set(n.DEFAULTS); assert not un, f"{LABEL} {name}: {ROOT}/netlist.py does not know {sorted(un)}"   # (2026-12-24) an unknown setting stops the run
        t = n.cir(dict(n.DEFAULTS, **kk), "DC 0 AC 1", ".noise v(spk) VIN dec 40 20 20000", ["noise1.onoise_spectrum"], **(dict(loop=(1., 1.)) if os.environ.get("LOOP") else {})); t2, rows, unm = audit(t); allunm |= set(unm)
        assert re.search(r"(?m)^VIN in 0 ", t2) and "stimpk" not in t2.lower(); p2 = re.sub(r"(?m)^VIN in 0 (.*)$", lambda m: f"VIN stimpk 0 {m.group(1)}\n{PICK}", t2); sd, how = seeds(t)
        for src, q in (("short", t2), ("pickup", p2)): f, y = spec(q, sd); out[f"{name}|{src}"] = y; out["f"] = f
        o, h2, fn = ng(t.replace("\n", "\n" + sd, 1), "ac dec 40 20 20000\nwrdata OUT vm(spk)"); assert h2 == "ok"; out[f"H {name}"] = np.loadtxt(fn)[:, 1]
        print(f"{LABEL} {name}: {len(rows)} elements mapped; knobs {' '.join(f'{a} {v:.3g}' for a, v in kk.items())}; shorted {10*np.log10(np.trapezoid((out[name+'|short']*aw(f))**2, f)):.2f}, pickup {10*np.log10(np.trapezoid((out[name+'|pickup']*aw(f))**2, f)):.2f} dBV(A)", flush=True)
    print(f"{LABEL} UNMAPPED: {sorted(allunm) if allunm else 'none'}", flush=True); np.savez(os.path.expanduser(f"~/hanwell-work/noise/hissrow_{LABEL}.npz"), **out)
if __name__ == "__main__": main()
