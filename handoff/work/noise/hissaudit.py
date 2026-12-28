"""(2026-12-16) the hiss audit (the family rule): every behavioural or ideal element in the hiss netlist listed, with the real part it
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
        "OPA1612": (1.2e-6 / 6.6 / np.sqrt(20e3 - 20), 1.7e-12, psrr(140, 120)),
        "LM3886": (None, np.sqrt(2 * 1.602e-19 * 0.2e-6), psrr(120, 85))}
RENN = {3860.0: "OPA2134", 1570.0: "OPA2140", 73.0: "OPA1612", 17500.0: "LM3886"}
E_OP = PART["OPA2134"][0]; R_OP = rfor(E_OP)
RAIL = os.environ.get("RAIL", "nocadj"); E_REG = 0.003e-2 * 30.0 / np.sqrt(10e3 - 10) * {"cadj": 1.25 / 30, "off": 1e-9}.get(RAIL, 1.0)
NOJ, NOOP = bool(os.environ.get("NOJ")), bool(os.environ.get("NOOP"))   # (breakdown) leave out the J201 excess / the op-amps' en and In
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
    (r"^VPRE\b", "LM317 +30 V preamp rail", "NO", "rail noise (LM317 sheet)"),
    (r"^VNL[PN]\b", "toroid + bridge + 10 mF reservoir (unregulated)", "hum only (hum check)", "-"),
    (r"^VBIAS\b", "power-character gate bias (until 1.4 no part: a divider assumed, unbypassed)", "NO", "rail noise x 0.9 / 30"),
    (r"^VOP[PN]\b", "op-amp rails (the 30 V rail about the mid-rail)", "NO (PSRR infinite)", "rail noise x each part's PSRR"),
    (r"^VSENSE", "current probe in the LM3886's output lead (zero volts: no part)", "n/a", "-"),
    (r"^BFb[pn]o", "Sag servo: the pass device's rail", "NO", "servo noise on the rail"),
    (r"^BIP|^BIN|^BT|^Bd[pn]\b|^BJ2|^BE2", "supply model (load currents, droop target, the other channel's DC load)", "n/a (no part)", "-"),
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
    (r"^X\S+ .* J201MX\s*$", "J201 (J201MX)", "channel thermal only (no KF)", "excess noise from the sheet's curve at its gate"),
    (r"^X\S+ .* OPAMP ", "op-amp macro (OPAMP): part by its renn", "white en (renn) only", "en to the band figure, In at both inputs, PSRR"),
]
def role(line):
    for p, part, raw, add in ROLE:
        if re.search(p, line, re.I): return part, raw, add
    return None
def audit(t):
    out, rows, unm, add = [], [], [], [f"RNZREG nzreg 0 {rfor(E_REG):.6g}", f"RNZMID nzmid 0 {rfor(E_MID):.6g}",
                                       f"RNZSP nzsp 0 {rfor(E_SAG):.6g}", f"RNZSN nzsn 0 {rfor(E_SAG):.6g}"]
    k = 0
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
        if nm == "VPRE": out.append(f"VPRE vpre0 0 {w[3]}"); out.append("EPRE vpre vpre0 nzreg 0 1"); continue
        if nm == "VBIAS": out.append(f"VBIAS vb0 0 {w[3]}"); out.append(f"EVB vb vb0 nzreg 0 {float(w[3]) / 30.0:.6g}"); continue
        if re.match(r"^BFb[pn]o", nm):
            nz = "nzsp" if "bpo" in nm else "nzsn"; out.append(l.rstrip() + f" + V({nz})"); continue
        if c == "B" and re.match(r"^BBU[1235]$|^BBK$|^BXB$|^BEB$|^BPB$|^BBF", nm):
            nodes = sorted(set(re.findall(r"V\(([^),]+)\)", l)))
            if len(nodes) == 1:
                p = nodes[0]; g = re.search(r"\(\(abs\(([0-9.eE+-]+)\*V\(", l); g = float(g.group(1)) if g else 1.0
                rr = R_OP; ps = PART["OPA2134"][2]
                if nm == "BBU1": rr = R_OP + 14e3 * 10e3 / 24e3
                if nm == "BBU3": rr = (R_OP + 100e3 * 5.04e3 / 105.04e3) / g ** 2; ps /= g
                k += 1; q, s = f"nza{k}", f"nzb{k}"
                if NOOP: rr = 1e-3
                out.append(f"RNZ{k} {p} {q} {rr:.6g}"); out.append(f"ENZ{k} {s} {q} nzreg 0 {ps:.6g}"); out.append(l.replace(f"V({p})", f"V({s})"))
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
        if c == "X" and "OPAMP" in w:
            i = w.index("OPAMP"); inp, inn = w[1], w[2]
            renn = float(re.search(r"renn=([0-9.eE+-]+)", l).group(1)); part = RENN.get(renn)
            if part is None: unm.append(nm + f" (renn {renn}: no part)"); out.append(l); continue
            en, i_n, ps = PART[part]; par = " ".join(w[i + 1:])
            if en is not None and not NOOP: par = re.sub(r"renn=[0-9.eE+-]+", f"renn={rfor(en):.6g}", par)
            k += 1; kx = k; rail = "nzsp" if part == "LM3886" else "nzreg"
            if inp == "0": out.append(f"EMZ{kx} nzm{kx} 0 nzmid 0 1"); out.append(f"EPZ{kx} nzp{kx} nzm{kx} {rail} 0 {ps:.6g}")
            else:
                out.append(f"EPZ{kx} nzp{kx} {inp} {rail} 0 {ps:.6g}")
                if not NOOP: inoise(inp, i_n)
            if not NOOP: inoise(inn, i_n)
            out.append(" ".join([w[0], f"nzp{kx}"] + w[2:i + 1]) + " " + par); continue
        if c == "X" and w[-1] == "J201MX" and not NOJ:   # the excess noise in series with the gate
            if float(os.environ.get("JLEAK", "0")): inoise(w[2], np.sqrt(2 * 1.602e-19 * float(os.environ["JLEAK"])))   # (2026-12-23) as hissrow.py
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
def hiss(t):
    a = n.run(t, timeout=900); f, s = a[:, 0], a[:, 1]
    return 20 * np.log10(np.sqrt(np.trapezoid(s ** 2, f))), 20 * np.log10(np.sqrt(np.trapezoid((s * aw(f)) ** 2, f)))
def main():
    G = float(os.environ.get("GAIN", 5))
    SETS = [(f"Master {m} / Gain {G:g} / Clip {c}", dict(master=m, gain=G, jubilee=c)) for m in (0, 1) for c in (0, 5, 10)] + \
           [("Master 5 / Gain 10 / Clip 10", dict(master=5, gain=10, jubilee=10)), ("Master 5 / Gain 5 / Clip 5", dict(master=5, gain=5, jubilee=5))]
    if os.environ.get("SETS"): SETS = [SETS[int(i)] for i in os.environ["SETS"].split(",")]
    print(f"{LABEL}: J201 excess fit (nV/rtHz at 10 / 100 / 1k / 10k Hz: sheet excess / fit): " + "; ".join(
        f"{np.sqrt(np.interp(f, JF, JX2)) * 1e9:.2f} / {jfit(f) * 1e9:.2f}" for f in (10, 100, 1e3, 10e3)), flush=True)
    seen, allunm = {}, set()
    res = []
    for name, kk in SETS:
        t = n.cir(dict(n.DEFAULTS, **kk), "DC 0 AC 1", ".noise v(spk) VIN dec 40 20 20000", ["noise1.onoise_spectrum"])
        t2, rows, unm = audit(t)
        for r in rows: seen.setdefault(r[0], r)
        allunm |= set(unm)
        if os.environ.get("LISTONLY"): open(os.path.expanduser(f"~/hanwell-work/noise/hissaudit_{LABEL}.cir"), "w").write(t2); continue
        if unm: print(f"{LABEL} {name}: UNMAPPED {unm}: no verdict", flush=True); continue
        a, b = hiss(t), hiss(t2)
        print(f"{LABEL} {name}: raw deck {a[0]:.2f} dBV / {a[1]:.2f} dBV(A); audited (rail {RAIL}, PSRR {'min' if PMIN else 'typ'}, mid {E_MID*1e9:.2f} nV, "
              f"Sag servo {E_SAG*1e9:.0f} nV) {b[0]:.2f} / {b[1]:.2f} ({b[1]-a[1]:+.2f} dB(A))", flush=True)
    if LIST:
        print(f"{LABEL}: behavioural / ideal elements in the hiss netlists (union over the settings)")
        for nm, part, raw, addw in seen.values(): print(f"  {nm:10s} {part:72s} raw: {raw:34s} audit: {addw}")
        print(f"  UNMAPPED: {sorted(allunm) if allunm else 'none'}  -> {'FAIL' if allunm else 'pass (every element mapped)'}", flush=True)

if __name__ == "__main__": main()
