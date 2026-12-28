"""Every winding the netlist draws from must exist in the transformer the design names (2026-12-24: the +30 V rail had drawn on a 28 V winding the 300 VA toroid does not have).   python winding_check.py [selftest]
In every form of the supply, each source that is on by itself (a DC, sine or time expression, not a copy of another node) and is not the guitar's input or a reference must be in design.py WINDINGS, name a
winding of that transformer's sheet, and no winding may serve two sources; its voltage and resistance must be the sheet's (3 % and 10 %); and the transformer's part number must be in the parts list."""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "verify")]; import netlist as N, design as A; from design import D
NOT_WINDINGS = ("VIN",)   # the guitar
def sources(k):
    if k == "power events": import power_deck as PD; t = "\n".join(PD.parts(PD.build()))
    else: t = N.cir(dict(N.DEFAULTS, **k), "DC 0", ".op", ["v(spk)"]); t = t[:t.index(".control")]
    out = {}
    for l in t.splitlines():
        w = l.split()
        if not w or w[0].upper() in NOT_WINDINGS: continue
        if w[0][0] == "V" and w[0] not in ("VMENV", "VSGPC") and "".join(w[3:]).upper() not in ("0", "DC0"): out[w[0]] = " ".join(w[3:])
        if w[0][0] == "B" and w[0] != "BMF" and "V(menv)" in l: out[w[0]] = l.split("=", 1)[-1]   # a winding with the mains switched
        elif w[0] not in ("VMENV", "BM8V", "VSGPC") and w[0][0] == "B" and not re.search(r"(?i)\b[vi]\s*\(", l.split("=", 1)[-1]): out[w[0]] = l.split("=", 1)[-1]
    return out, t
def check(windings, main, aux):
    bad = []; tx = dict(main=main, aux=aux); parts = open(os.path.join(H, "README.md")).read(); table = " ".join(l for l in parts.splitlines() if l.startswith("| Supply |"))
    for nm, k in (("dc", {}), ("mains", dict(supply="mains")), ("mains off", dict(supply="mains", mains_off=.1)), ("power events", "power events")):
        S, t = sources(k); used = {}
        for s, v in S.items():
            if s not in windings: bad.append(f"{nm}: {s} ({v[:40]}) is on by itself and belongs to no winding"); continue
            q, w = windings[s]
            if w not in tx[q]["windings"]: bad.append(f"{nm}: {s} draws on {tx[q]['part']}'s \"{w}\", which that transformer does not have"); continue
            if (q, w) in used: bad.append(f"{nm}: {s} and {used[q, w]} share {tx[q]['part']}'s {w}")
            used[q, w] = s; vs, rs = tx[q]["windings"][w]; m = re.match(r"SIN\(0 ([\d.]+)", v)
            if m:
                r = float(re.search(rf"(?m)^R{s[1:]} \S+ \S+ (\S+)", t)[1]); vn = float(m[1]) / 2 ** .5
                if abs(vn / vs - 1) > .03 or abs(r / rs - 1) > .10: bad.append(f"{nm}: {s} {vn:.2f} V {r:.3f} ohm against the sheet's {vs:.2f} V {rs:.3f} ohm")
    for q in tx.values():
        if q["part"] not in table: bad.append(f"{q['part']} is not in the parts list's Supply row")
    return bad
if __name__ == "__main__":
    b = check(A.WINDINGS, A.MAIN_TX, A.AUX_TX)
    if "selftest" in sys.argv:
        n = 0; W = A.WINDINGS
        for nm, a in (("the 28 V winding on the main toroid", (dict(W, VAUX=("main", "aux28")), A.MAIN_TX, A.AUX_TX)), ("an undeclared source", ({k: v for k, v in W.items() if k != "VAUX"}, A.MAIN_TX, A.AUX_TX)), ("one winding twice", (dict(W, VMNB=("main", "sec1")), A.MAIN_TX, A.AUX_TX)),
                      ("a 22 V toroid", (W, dict(A.MAIN_TX, windings=dict(sec1=(22., .215), sec2=(22., .215))), A.AUX_TX)), ("a part missing from the list", (W, dict(A.MAIN_TX, part="NOT-A-PART"), A.AUX_TX))): r = check(*a); n += len(r) <= len(b); print(f"  {'caught' if len(r) > len(b) else 'MISSED'}: {nm}: {next((q for q in r if q not in b), '')}"[:200])
        print(f"winding_check selftest: {n} missed"); sys.exit(bool(n))
    print("\n".join("  FAIL  " + x for x in b)); print("winding_check:", f"{len(b)} FAIL" if b else "PASS: every winding the netlist draws from is in its transformer"); sys.exit(bool(b))
