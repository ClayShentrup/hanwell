"""Every element of the netlist has a part, or a declared reason (parts.csv).   python parts_check.py [selftest | DECK.cir ...]
Every form that builds the amp is walked: both forms of the Sag, the DC and the mains supply, Clip 0 to 10, Bright on, the effects loop in, the power events' deck. Each element must meet exactly one row of parts.csv; a part's value
must be the netlist's (0.5 %) and its type the netlist's; a row that meets no element is stale. An element nobody declared (a soft start's resistor, say) is a FAIL.
With deck files (the power events' own), those are walked instead, outside their .subckt blocks; a power event's row counts only from a deck that passes."""
import csv, fnmatch, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "verify")]; import netlist as N
SUF = dict(p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, M=1e6); GBW = {8e6: "OPA2134", 11e6: "OPA2140", 5e6: "OPA2182", 40e6: "OPA1612"}
num = lambda s, spice=False: float(s) if re.fullmatch(r"[-+.\de]+", s) else float(s[:-1]) * SUF[s[-1]]
def deck(k, **a): t = N.cir(dict(N.DEFAULTS, **k), "DC 0", ".op", ["v(spk)"], **a); return [l for l in t[:t.index(".control")].splitlines() if l and l[0].isalpha()]
def forms():
    f = {"as shipped": deck({}), "Bright": deck(dict(bright=1)), "Sag in parts": deck(dict(sag_form="parts")), "Sag in parts, mains": deck(dict(sag_form="parts", supply="mains")), "mains": deck(dict(supply="mains")), "loop": deck({}, loop=(1, 1))}
    import power_deck as PD; f["power events"] = PD.parts(PD.build())
    f.update({f"Clip {j}": deck(dict(jubilee=j)) for j in range(1, 11)}); return f
def rows(): return [r for r in csv.reader(open(os.path.join(H, "parts.csv")), delimiter=";") if r and not r[0].startswith("#")]
def typ(l):
    w = l.split(); c = w[0][0].upper()
    if c in "RCL": return num(w[-1])
    if c == "X":
        g = re.search(r"gbw=(\S+)", l)
        return "PN4338" if "J201MX" in w else "VOM1271" if "VOM1271" in w else "LM3886" if " OPAMP " in l or " LM3886P " in l else GBW.get(float(g[1]), "?") if g else "?"
    if c in "DQM": return {"MLF12N": "IPB017N10N5LF", "MLFK": "IPB017N10N5LF"}.get(m := next(x for x in reversed(w) if "=" not in x), m[1:] if re.match(r"[DQ](1N|2N)|DSMC", m) else m)
    return None
def check(F, R):
    bad, used = [], set()
    for nm, D in F.items():
        for l in D:
            n = re.sub(r"_2$", "", l.split()[0]) if nm == "loop" else l.split()[0]; hit = [i for i, r in enumerate(R) if any(fnmatch.fnmatchcase(n, p) for p in r[0].split())]
            if len(hit) != 1: bad.append(f"{n} ({nm}): " + ("no part and no reason" if not hit else "declared twice")); continue
            used.add(hit[0]); kind, v = R[hit[0]][1:3]
            if kind == "why" or v == "var": continue
            t = typ(l)
            if not (abs(t / num(v) - 1) < .005 if isinstance(t, float) else t == v): bad.append(f"{n} ({nm}): the netlist has {t}, the parts list {v}")
    codes = open(os.path.join(H, "order_codes.csv")).read()   # every electrolytic by maker and type: a row in design.py ELCO, at its value, with an order code
    for r in R:
        for n in r[0].split() if r[1] == "part" and r[0][0] == "C" else ():
            k = next((k for q, k in N.design.LEAK_CAP if re.fullmatch(q, n)), None); e = next((e for e in N.design.ELCO if re.fullmatch(e[0], n)), None)
            if k in ("alu", "uep") and not e: bad.append(f"{n}: an electrolytic without a maker and type (design.py ELCO)")
            if e and (e[1] and abs(num(r[2]) * 1e6 / e[1] - 1) > .005 or e[3] not in codes): bad.append(f"{n}: {r[2]} against ELCO's {e[1]} uF {e[3]}, or that code is not in order_codes.csv")
    bad += [f"{r[0]}: meets no element" for i, r in enumerate(R) if i not in used]; return list(dict.fromkeys(re.sub(r" \(Clip \d+\)", " (Clip)", b) for b in bad))
def outside(path):
    out, d = [], 0
    for l in open(path).read().split(".control")[0].splitlines():
        d += l.lower().startswith(".subckt")
        if l and l[0].isalpha() and not d: out.append(l)
        d -= l.lower().startswith(".ends")
    return out
if __name__ == "__main__":
    decks = [a for a in sys.argv[1:] if a != "selftest"]
    if decks:
        b = [x for x in check({os.path.basename(a): outside(a) for a in decks}, rows()) if "meets no element" not in x]; print("\n".join("  FAIL  " + x for x in b)); print("parts_check, decks:", f"{len(b)} FAIL" if b else "PASS"); sys.exit(bool(b))
    F, R = forms(), rows(); b = check(F, R)
    if "selftest" in sys.argv:
        x = F["mains"]; n = 0
        for nm, a in (("a soft start's resistor", (dict(F, mains=x + ["RSOFT mna mnx 47"]), R)), ("a changed value", (dict(F, mains=[l.replace("RFEED bpo vj 470.0", "RFEED bpo vj 220.0") for l in x]), R)), ("a different op-amp", (dict(F, mains=[l.replace("gbw=40000000.0", "gbw=8000000.0") if l.startswith("XSA ") else l for l in x]), R)),
                      ("a row dropped from the list", (F, [r for r in R if r[0] != "RD1"])), ("a stale row", (F, R + [["RNOSUCH", "part", "1k", ""]]))): r = [q for q in check(*a) if q not in b]; n += not r; print(f"  {'caught' if r else 'MISSED'}: {nm}: {(r or [''])[0]}")
        print(f"parts_check selftest: {n} missed"); sys.exit(bool(n))
    print("\n".join("  FAIL  " + x for x in b)); print("parts_check:", f"{len(b)} FAIL" if b else f"PASS: {len({l.split()[0] for D in F.values() for l in D})} elements in {len(F)} forms, each a part or a declared reason"); sys.exit(bool(b))
