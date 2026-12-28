"""The whole amp for power events (2026-12-24): switching on, dropouts, switching off, faults. It is netlist.py's own circuit (the mains supply, the Sag in parts) and adds only what the netlist leaves out:
switched mains, the +30 V rail's own transformer, bridge and reservoir, the mute hold with the LM3886's pin 8 and under-voltage lockout, and the speaker switch with its detector and delay.
parts_check.py walks this deck as one of its forms, so every element in it is a declared part; a power event's row counts only from a deck that passes.   python verify/power_deck.py [OUT.cir]
Replaces power/hwpower.py (outside the tree), which was built on the netlist before 2026-12-16 and a 28 V winding no transformer had: its rows are void.
    build(k, events, mains, source): k the knobs; events the times (s) at which the mains goes on, off, on ...; mains the multiplier of 120 V."""
import os, re, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [H, os.path.join(H, "speaker_switch")]
import netlist as N, speaker_switch as SW; from design import AUX_TX, MAIN_TX; D = N.D
C_AUX = 1000e-6; REG_AUX = 0.25; RAIL_NOM, RAIL_HI = 34.4, 38.6
MUTE = dict(C_N=4.7e-6, R_N=10e3, R_D=1e6, C_D=10e-6, R_U=15e3)
SMCJ43CA = ("SMCJ43CA", 43.0, 47.8, 52.8, 21.6, 69.4)   # 1500 W, SMC pads: with a chip failed to its rail and a 4 ohm speaker the output coil's energy takes the 600 W SMBJ43CA to 102 % of its pulse rating at 70 C, this one to 43 %, at 61 V against the MOSFETs' 100 (by calculation, with the 600 W part's curve scaled)
def _one(t, pat, rep):
    t, n = re.subn(pat, lambda m: rep, t, flags=re.M); assert n == 1, (pat, n); return t
def lm3886p():
    """the family macro's OPAMP with the under-voltage lockout: u = 0 takes the output stage's drive away and rests the integrator"""
    t = open(os.path.join(H, "opamp_macro.lib")).read(); t = t[t.index(".subckt OPAMP inp"):]; t = t[:t.index(".ends") + 5]
    t = t.replace(".subckt OPAMP inp inn out vcc vee params:", ".subckt LM3886P inp inn out vcc vee u params:", 1); t = _one(t, r"^Bg g 0 V=", "Bg g 0 V=V(u)*")
    return t.replace(".ends", "Bres x 0 I=(1-V(u))*V(x)*1e-2\n.ends")
def envelope(events):
    p, on = ["0 0"], 0
    for e in events: on ^= 1; p += [f"{e:.6g} {1 - on}", f"{e + 1e-5:.6g} {on}"]
    return "VMENV menv 0 PWL(" + " ".join(p) + ")"
def build(k=None, events=(0.02,), mains=1.0, source="DC 0"):
    kk = dict(N.DEFAULTS, **(k or {}), supply="mains", sag_form="parts", mains=mains); t = N.cir(kk, source, ".op", ["v(spk)"]); t = t[:t.index(".control")]; t = re.sub(r"(?mi)^\.(op|tran|save)\b.*$", "", t)
    # the mains, switched
    pk = float(re.search(r"^VMNA mna 0 SIN\(0 ([\d.]+) ", t, re.M)[1]); w = "V(menv)*cos(6.283185307179586*60*time)"
    t = _one(t, r"^VMNA .*$", f"{envelope(events)}\nBMNA mna 0 V={pk}*{w}"); t = _one(t, r"^VMNB .*$", f"BMNB mnb 0 V={-pk}*{w}")
    # the netlist's start aids serve its operating point; here everything starts from nothing: the pump is joined from the start and its stand-in is gone
    t = _one(t, r"^VSGPC .*$", "VSGPC sgpc 0 1"); t = _one(t, r"^VSGAUX .*\n", ""); t = _one(t, r"^DSGAUXH .*\n", ""); t = _one(t, r"^RSGAUX .*\n", "")
    # a regulator without input gives nothing, not input less dropout
    t, n = re.subn(r"^(BR(?:PRE|P15) .*V=min\(.*), (V\(\w+\)-[\d.]+)\)$", r"\1, max(\2,0))", t, flags=re.M); assert n == 2, n
    t, n = re.subn(r"^(BRN15 .*V=max\(.*), (V\(\w+\)\+[\d.]+)\)$", r"\1, min(\2,0))", t, flags=re.M); assert n == 1, n
    # the +30 V rail's supply
    nl = AUX_TX["v_full"] * (1 + REG_AUX) * 120 * mains / AUX_TX["primary"]; r = AUX_TX["v_full"] * REG_AUX / AUX_TX["i_rated"]
    t = _one(t, r"^VAUX vaux 0 .*$", f"BAUXW axw1 axw0 V={nl * 2 ** .5:.6g}*{w}\nRAUXW axw1 axw {r:.6g}\nRAUXG0 axw0 0 10meg\nRAUXG1 axw 0 10meg\nDAUX1 axw vaux D1N4007\nDAUX2 axw0 vaux D1N4007\nDAUX3 0 axw D1N4007\nDAUX4 0 axw0 D1N4007\nCAUX vaux 0 {C_AUX:g}")
    # the LM3886's pin 8 (muted under 0.35 mA out of it; it stands at -2.6 V) and lockout, and the mute hold; the other channel's LM3886 has a pin and a 15k of its own
    m = re.search(r"^XPA (\S+) (\S+) (\S+) (\S+) (\S+) OPAMP (.*)$", t, re.M); inp, inn, out, vp, vn, par = m.groups(); M = MUTE
    uv = f"0.5*(1+tanh((-V({vn})-9.25)/0.1))*0.5*(1+tanh((V({vp})-V({vn})-12.5)/0.2))"
    t = t[:m.start()] + f"""BUV uvp 0 V={uv}
BM8V m8x 0 V=-2.6
VM8 m8x m8y DC 0
BMF mf 0 V=V(uvp)*0.5*(1+tanh((i(VM8)-0.35m)/0.075m))
BMU pinm 0 V=V({inp})*V(mf)
XPA pinm {inn} {out} {vp} {vn} uvp LM3886P {par}
DM8A mn mna D1N4148
DM8B mn mnb D1N4148
CM8N mn 0 {M['C_N']:g}
RM8N mn 0 {M['R_N']:g}
RM8D mn mc {M['R_D']:g}
CM8D mc 0 {M['C_D']:g}
DM8R mn mc D1N4148
QM8U mn mc me BC556B
RM8U m8y me {M['R_U']:g}
RM8U2 m8x me {M['R_U']:g}""" + t[m.end():]
    # the speaker switch, between the feedback's take-off and the speaker
    t = _one(t, r"^RSE spa n1 (\S+)$", "RSE spkh n1 " + re.search(r"^RSE spa n1 (\S+)$", t, re.M)[1]); t = _one(t, r"^BSPK spk 0 .*$", "BSPK spk 0 V=V(spkh)-V(sk)")
    sw = SW.subckt(RAIL_HI); mdl, rt = SW.tvs_model(SMCJ43CA); old = SW.tvs_for(RAIL_HI)[0]; sw = re.sub(rf"(?m)^\.model D{old} .*\n", mdl, sw).replace(old, SMCJ43CA[0]); sw = _one(sw, r"^RTV .*$", f"RTV t1 t2 {rt}")
    des = SW.design(RAIL_NOM, RAIL_HI); det = re.sub(r"\bvp\b", "bp", SW.detector("rickhouse", rled=des["rled"]))
    have = {x.lower() for x in re.findall(r"(?mi)^\.model\s+(\S+)", t + open(os.path.join(H, "sag.lib")).read() + open(os.path.join(H, "spice", "diodes.lib")).read())}
    sup, keep = [], True
    for l in SW.support_models().splitlines():
        if not l.startswith("+"): keep = not (l.startswith(".model") and l.split()[1].lower() in have)
        if keep: sup.append(l)
    return t + "\n" + lm3886p() + "\n* BC556B: no maker's card at hand; the 2N3906's stands in (its leakage and gain at microamps do not decide the delay: 1M into 10 uF)\n.model BC556B PNP(Is=1.41f Xti=3 Eg=1.11 Vaf=18.7 Bf=180.7 Ne=1.5 Ise=0 Ikf=80m Xtb=1.5 Br=4.977 Nc=2 Isc=0 Ikr=0 Rc=2.5 Cjc=9.728p Mjc=.5776 Vjc=.75 Fc=.5 Cje=8.063p Mje=.3677 Vje=.75 Tr=33.42n Tf=179.3p Itf=.4 Vtf=4 Xtf=6 Rb=10)\n" \
        + SW.models("typ", des["i_nom"]) + "\n".join(sup) + "\n" + sw + det + "XSPK la lk spa spkh SPKSW\n"
def parts(t):
    """the deck's elements for parts_check: everything outside a subcircuit, and the switch's own inside its"""
    out, sub = [], None
    for l in t.splitlines():
        w = l.split()
        if l.lower().startswith(".subckt"): sub = w[1]
        elif l.lower().startswith(".ends"): sub = None
        elif l and l[0].isalpha() and (sub is None or sub == "SPKSW"): out.append(l)
    return out
if __name__ == "__main__":
    t = build(); print(len(parts(t)), "elements")
    if len(sys.argv) > 1: open(sys.argv[1], "w").write(t)
