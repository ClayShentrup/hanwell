"""Every element of the whole-amp netlist that is not a part: behavioral and controlled sources, ideal sources and switches. Each must be on
the list below with the reason it cannot hide what a real part would do; anything else fails. (2026-12-23: an ideal buffer after the cold
clipper had hidden an op-amp driven 4 V past its input range.)   python verify/ideal_sweep.py [-v]"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import netlist as N
LIST = [
    (r"VIN", "stimulus: the guitar"),
    (r"VSENSE(_2)?|VS(RPRE|RP15|RN15|BPO|BNO|GIDp|GIDn)", "current probe, 0 V"),
    (r"BSPK(_2)?", "probe: the speaker's own voltage, drives nothing"),
    (r"B(RPRE|RP15)|BRN15", "LM317 / LM337: reference, divider and dropout as the sheet; loads are tens of mA against 1.5 A, so no current limit"),
    (r"I(RPRE|RP15|RN15)", "the regulators' adjust-pin current"),
    (r"BI(RPRE|RP15|RN15)", "the regulator's load drawn from its reservoir"),
    (r"VAUX", "the auxiliary reservoir's mean; the regulator has 4.5 V over its dropout; its ripple and collapse are the power-event decks' subject"),
    (r"VNL[PN]", "the DC supply form's no-load reservoirs behind RSRC; checked against the mains form"),
    (r"VMN[AB]|BMN[AB]", "stimulus: the transformer's windings (mains form)"),
    (r"BTd[pn]|BFb[pn]o", "the reduced Sag form, a comparison form of the parts form (HW_SAG=parts), which has none of these"),
    (r"BCH2[PN]", "supply load reflected to the reservoirs, and the second channel's chip"),
    (r"BJ2|BE2", "the second channel's quiescent load on the JFET rail"),
    (r"VSGAUX|VSGPC|SSGPU", "the Sag servo's auxiliary winding mean and the power-on sequence's timing"),
    (r"EDSP(_2)?", "the effects loop's DSP at unity: converters are full scale at a level the stages either side set"),
    (r"EWTJ", "loop-out single-channel deck: mirrors ch1's tail junction onto ch2's Master load resistor (identical twin section)"),
]
FORMS = [dict(jubilee=0), dict(jubilee=1), dict(jubilee=10, gain=10), dict(jubilee=4, sag_form="parts", sag=5), dict(jubilee=4, supply="mains", sag_form="parts"),
         dict(jubilee=0, supply="mains", sag_form="parts", mains_off=1.0)]
def elements(txt): return {l.split()[0]: l for l in txt.splitlines() if re.match(r"^[BEFGHVISWT]\w*\s", l) and not l.startswith("wrdata")}
bad, seen = {}, {}
for kn in FORMS:
    for loop in (None, (1.0, 1.0)):
        for n, l in elements(N.cir(dict(N.DEFAULTS, **kn), "DC 0", "", ["v(spk)"], loop=loop)).items():
            why = next((w for p, w in LIST if re.fullmatch(p, n)), None); (seen if why else bad)[n] = why or l
if "-v" in sys.argv:
    for n, w in sorted(seen.items(), key=lambda v: v[1]): print(f"  {n:9s} {w}")
for n, l in bad.items(): print(f"UNLISTED {n}: {l[:200]}")
# op-amps on the core without an input range: named, with the reason
PLAIN = {r"XPA(_2)?": "LM3886: no input range in this core; its inputs' excursion was read with the op-amps' margins"}
pl = set()
for kn in FORMS: pl |= {l.split()[0] for l in N.cir(dict(N.DEFAULTS, **kn), "DC 0", "", ["v(spk)"]).splitlines() if re.search(r"\sOPAMP\s", l)}
un = [n for n in sorted(pl) if not any(re.fullmatch(p, n) for p in PLAIN)]
if "-v" in sys.argv: print("  op-amps without an input range:", ", ".join(f"{n} ({w})" for n in sorted(pl) for p, w in PLAIN.items() if re.fullmatch(p, n)))
print("UNLISTED op-amps without an input range:", ", ".join(un)) if un else None
print(f"ideal_sweep: {'ok' if not bad and not un else 'FAIL'}, {len(seen)} listed, {len(bad) + len(un)} not")
sys.exit(1 if bad or un else 0)
