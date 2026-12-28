"""The Clip switch between two positions, in the whole amp's deck (ngspice), a held chord playing.   python sw.py WIRING KIND level gain n [n..]
WIRING: old (each position its own resistor to the wiper) | string (drive and hold resistors as tapped strings, the hold-following and post decks a fixed resistor plus the position's rest). KIND: mbb (neighbors bridged) | bbm (neither made).
States one after the other, 2 periods each (chord period 1/55 s): position n, all decks between, each deck alone behind the others (still at n while the rest is between; between while the rest is at n+1; still at n while the rest is at n+1), position n+1."""
import sys, os, re, numpy as np; sys.path.insert(0, os.path.expanduser("~/hanwell-work/integA/hw")); import netlist as N; D = N.D
W, KIND, LV, GAIN = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]); PS = list(map(int, sys.argv[5:])); TP = 1 / 55; DK = "ABDEF"
RA = [D["CLIP_RF"][0]] + list(D["CLIP_RF"]); RB = [D["CLIP_RHIN"][0]] + list(D["CLIP_RHIN"]); RDD = [D["HOLD_RB"][0]] + list(D["HOLD_RB"]); RE = [D["R_B3B"]] + [r + D["TR_CLIP"] / 2 for r in D["CLIP_RPD"]]; HP = [0.] + list(D["CLIP_HPT"])
par = lambda a, b: a * b / (a + b); OPEN = 1e10; EB = min(D["CLIP_RPD"]); DB = min(D["HOLD_RB"])
def val(dk, st, n):
    """the deck's resistance (F: upper, lower part of its string) at state 0 (n), 1 (between), 2 (n+1)"""
    if dk == "F":
        a, b = HP[n], HP[n + 1]
        if st == 1: return (1e4 * a + 1e-3, 1e4 * (1 - b) + 1e-3) if KIND == "mbb" else None
        h = (a, b)[st // 2]; return 1e4 * h + 1e-3, 1e4 * (1 - h) + 1e-3
    R = dict(A=RA, B=RB, D=RDD, E=RE)[dk]; a, b = R[n], R[n + 1]
    if st != 1: return (a, b)[st // 2]
    if a == b and dk != "E": return a   # tied contacts
    if KIND == "bbm": return OPEN if W == "old" else max(R)   # (string: its far end tied to the wiper: the whole chain)
    if W == "old": return par(a, b)
    if dk in "AB": return min(a, b)   # the bridged step is shorted
    if dk == "D": return DB if min(a, b) == DB else a
    if n == 0: return D["CLIP_RPD"][0] + par(D["TR_CLIP"] / 2, 4615.5)   # the post deck: position 1's tap joined to the chain's end, position 0's own resistor beside the trimmer
    return min(a, b)   # the chain between the two taps shorted
def seq(n):
    s = [("n", {d: 0 for d in DK}), ("all between", {d: 1 for d in DK})]
    for d in DK:
        for nm, o, m in (("at n, rest between", 1, 0), ("between, rest at n+1", 2, 1), ("at n, rest at n+1", 2, 0)): s.append((f"{d} {nm}", {q: (m if q == d else o) for q in DK}))
    return s + [("n+1", {d: 2 for d in DK})]
def deck(n):
    S = seq(n); k = dict(N.DEFAULTS, **HIS, jubilee=max(n, 1)); t0 = .15
    amp = LV / 3; src = f"0"; end = t0 + len(S) * 2 * TP
    c = N.cir(k, "0", f".tran 10u {end:.6f} {t0 - 2 * TP:.6f} 10u", P, save=P)
    c, m = re.subn(r"(?m)^VIN in 0 .*$", "BVIN in 0 V=" + "+".join(f"{amp:g}*sin(2*pi*{f}*time)" for f in (110, 165, 220)), c); assert m == 1
    def g(i): return [v if not isinstance(v, tuple) else v for v in (i,)]
    def rep(rx, name, a, b, vals):
        nonlocal c; pts = []; last = vals[0]
        for j, v in enumerate(vals):
            t = t0 + 2 * TP * j
            if j and v != last: pts += [f"{t:.9f} {1 / last!r}", f"{t + 2e-5:.9f} {1 / v!r}"]
            last = v
        c, m = re.subn(rx, f"V{name}C {name}c 0 PWL(0 {1 / vals[0]!r} {' '.join(pts)})\nB{name} {a} {b} I=V({a},{b})*V({name}c)", c); assert m == 1, (name, m)
    V = lambda d: [val(d, s[1][d], n) for s in S]
    rep(r"(?m)^RCF (\S+) (\S+) .*$", "SWA", "cfi", "vd", V("A")); rep(r"(?m)^RCF2 .*$", "SWB", "kb", "chn", V("B")); rep(r"(?m)^RHJ .*$", "SWD", "clj", "0", V("D"))
    c, m = re.subn(r"(?m)^RB3P .*\nRTRC .*$", "RB3P b3d 0 1", c); assert m == 1; rep(r"(?m)^RB3P .*$", "SWE", "b3d", "0", V("E"))
    F = V("F"); fo = [v is None for v in F]; up = [1e10 if v is None else v[0] for v in F]; lo = [1e10 if v is None else v[1] for v in F]
    rep(r"(?m)^RPT .*$", "SWFU", "b3p", "cpt", up); rep(r"(?m)^RPB .*$", "SWFL", "cpt", "xptq", lo)
    return c, S, t0
HIS = dict(gain=GAIN, bass=8.3066, middle=6.4728, treble=7.6646, presence=7.1855, feedback=6.7852, sag=3.8737, master=4.3, bright=1)
P = ["v(cle)", "v(b3)", "v(spk)"]
if __name__ == "__main__":
    import time; worst = {}
    for n in PS:
        T0 = time.time(); c, S, t0 = deck(n); x = N.run(c, settle=False); t = x[:, 0]; g = np.arange(int((t[-1] - .001 - t0 + TP) / 1e-5)) * 1e-5 + t0 - TP
        for i, nm in enumerate(P):
            y = np.interp(g, t, x[:, 1 + 2 * i]); r = []
            for j in range(len(S)): a = t0 + 2 * TP * j; m = (g >= a + TP) & (g < a + 2 * TP); f = (g >= a) & (g < a + 2 * TP); q = y[m]; r.append((10 * np.log10(np.var(q)), 20 * np.log10(np.abs(q - q.mean()).max()), 20 * np.log10(np.abs(y[f] - q.mean()).max())))
            r = np.array(r); hi, lo_ = max(r[0, 0], r[-1, 0]), min(r[0, 0], r[-1, 0]); ph = max(r[0, 1], r[-1, 1])
            for j in range(1, len(S) - 1):
                e = max(r[j, 0] - hi, lo_ - r[j, 0], 0) * (1 if r[j, 0] > hi else -1); pk = r[j, 2] - ph; key = (nm, S[j][0]); o = worst.get(key, (0, -99, 0)); worst[key] = (e if abs(e) > abs(o[0]) else o[0], max(pk, o[1]), n if abs(e) > abs(o[0]) else o[2])
                if "-v" in os.environ.get("SWV", ""): print(nm, n, S[j][0], f"{e:+.2f} {pk:+.2f}")
        print(f"n {n}: steps n to n+1 " + ", ".join(f"" for _ in ()) + f"{time.time() - T0:.0f} s", flush=True)
    for (nm, s), (e, pk, n) in worst.items(): print(f"{W} {KIND} in {LV:g} V gain {GAIN:g} {nm:7s} {s:26s} level outside the two positions {e:+6.2f} dB (from {n}), peak over the higher {pk:+6.2f} dB")
