"""iq_consistency.py (Hanwell 1.4, 2026-12-16; fast tier: exit 1 on any FAIL). The LM3886s' quiescent current is one number:
  - the netlist's quiescent rail draw at the idle rails, the simulated chip (the family macro on the real rails: iq x its quiescent
    table) plus the second channel's (BCH2P's twin term), equals design.D["IQ"] (1e-6 relative), in both Sag forms and both corners;
  - the engine's header (source/dsp/HanwellCircuit.h: IQ, LM_IQ) carries the same IQ; LM_IQ is the table's 50 mA and the macro card's
    quiescent table (design.OP_TABLES["LM3886"]) gives one chip's IQ / 2 at the idle span;
  - the curve is the figure's shape (SNAS091C p. 9 Fig. 6 as read: 0 at +-3.8 V, 9.2 mA at +-8.1, 35.6 at +-8.5, 51.8 at +-40) at the
    table's level: 50 mA typ at +-28 V, and the "max" corner 85 mA there.
python verify/iq_consistency.py"""
import os, re, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, H)
import numpy as np, design, netlist as N
D = design.D
fails = 0
def chk(name, ok, detail=""):
    global fails
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}"); fails += (not ok)
def pwl(x, *p):
    xs, ys = p[0::2], p[1::2]
    return float(np.interp(x, xs, ys))
vp = D["VNL"] - D["RSRC"] * D["IQ"] - D["SAG_DSTAND"]   # the idle LM3886 rail (design._iq_idle's rail)
for form in ("reduced", "parts"):
    os.environ["HW_SAG"] = form
    for corner, want in ((None, D["IQ"]), ("max", 2 * design.lm3886_iq(vp, "max"))):
        k = dict(N.DEFAULTS, **({"lm_iq": corner} if corner else {}))
        net = N.cir(k, "DC 0", ".tran 1u 1m", ["v(spk)"])
        # (1.4) the simulated chip: the family macro on the real rails (iq x its quiescent table at the idle span); the second channel's
        # chip: BCH2P's twin term with no output current
        mx = re.search(r"^XPA \S+ \S+ \S+ bpc bnc OPAMP .*?\biq=(\S+) (.*)$", net, re.M)
        if not mx: chk(f"{form}: XPA on the real rails, behind its fuses", False); continue
        tp = dict(re.findall(r"(\w+)=(\S+)", mx.group(2)))
        qt = [float(tp[f"qt{i}"]) for i in range(1, 8)]; qf = [float(tp[f"qf{i}"]) for i in range(1, 8)]
        chip = float(mx.group(1)) * float(np.interp(2 * vp, qt, qf))
        m = re.search(r"^BCH2P \S+ 0 I=(?:I\(VSBPO\) \+ )?(\d+)\*\((\(.*?\)\)) \+ max\(I\(VSENSE\),0\)\)$", net, re.M)
        if not m: chk(f"{form}: BCH2P's second-channel term found", False); continue
        twin = int(m.group(1)) * eval(m.group(2).replace("abs(V(bpo)-V(bno))/2", repr(vp)), {"pwl": pwl})
        got = chip + twin
        chk(f"{form} form, corner {corner or 'typ'}: rail draw at +-{vp:.2f} V (macro chip {chip * 1e3:.3f} + twin {twin * 1e3:.3f} mA)",
            abs(got / want - 1) < 1e-6, f"{got * 1e3:.3f} mA vs {want * 1e3:.3f} mA")
hdr = open(os.path.join(H, "..", "source", "dsp", "HanwellCircuit.h")).read()
g = lambda n: float(re.search(rf"constexpr double {n} = (\S+);", hdr).group(1))
chk("engine header IQ = design IQ", abs(g("IQ") / D["IQ"] - 1) < 1e-9, f"{g('IQ') * 1e3:.3f} mA vs {D['IQ'] * 1e3:.3f} mA")
qt, qf = design.OP_TABLES["LM3886"][2:]
mq = g("LM_IQ") * float(np.interp(2 * vp, qt, qf))
chk("the macro card (LM_IQ x its quiescent table at the idle span) = IQ / 2", abs(mq * 2 / g("IQ") - 1) < 1e-9, f"{mq * 1e3:.3f} mA a chip")
chk("LM_IQ = the table's 50 mA (the macro's level at +-28 V)", abs(g("LM_IQ") - 50e-3) < 1e-12, f"{g('LM_IQ') * 1e3:.3f} mA")
for v, i in ((3.8, 0.0), (8.1, 9.2e-3), (8.5, 35.6e-3), (40.0, 51.8e-3)):
    chk(f"curve's shape at +-{v:g} V = the figure x {design.LM3886_IQ_TYPK:.4f}", abs(design.lm3886_iq(v) - i * design.LM3886_IQ_TYPK) < 1e-9,
        f"{design.lm3886_iq(v) * 1e3:.2f} mA")
chk("typ at +-28 V = the table's 50 mA", abs(design.lm3886_iq(28.0) - 50e-3) < 1e-9, f"{design.lm3886_iq(28.0) * 1e3:.2f} mA")
chk("max corner at +-28 V = 85 mA", abs(design.lm3886_iq(28.0, "max") - 85e-3) < 1e-9, f"{design.lm3886_iq(28.0, 'max') * 1e3:.2f} mA")
print(f"iq_consistency: {'ok' if not fails else f'{fails} FAIL'}")
sys.exit(1 if fails else 0)
