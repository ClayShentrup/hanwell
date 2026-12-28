"""The Clip switch as wired, in the whole amp (ngspice), a held chord playing.   python cross.py WIRING KIND level gain n [n..]      (sw.py's wirings and kinds)
RESTING BETWEEN: all decks bridged for 6 chord periods: level (last period) at most 1 dB outside the two positions, peak at most 1 dB over the higher.
TURNING: up and down, 4 periods apart: all decks together through the bridged state (5 ms), then each deck 5 and 10 ms behind the others. Judged by the suite's knob-click measure (the largest step from one 48 kHz sample to the next
in the 20 ms after the move over the largest while either position plays): at most 3 dB worse than all decks together (a step no larger than the playing's own, 1x, counts as 1x)."""
import sys, os, re, time, numpy as np; exec(open(os.path.expanduser("~/hanwell-work/clipsw/sw.py")).read().split('if __name__ == "__main__":')[0])
from scipy.signal import resample_poly
TB, NP = 5e-3, 4; EV = [("rest", "", 0), ("all together", "", 0)] + [(f"{d} {l} ms late", d, l * 1e-3) for d in DK for l in (5, 10)]
def turns(n):
    t0 = .20; pts = {d: [(0., 0)] for d in DK}; T = []
    for i, (nm, late, TL) in enumerate(EV):
        for up in (1, 0):
            t = t0 + NP * TP * (2 * i + 1 - up) + .37 * TP + (8 * TP if i or not up else 0); T.append((nm, up, t))
            for d in DK:
                q = t + (TL if late == d else 0); end = 2 if up else 0
                pts[d] += [(q, 1), (q + (6 * TP if nm == "rest" and up else TB), end)]
    return pts, T, t0, t0 + NP * TP * 2 * len(EV) + 8 * TP
def deck2(n):
    pts, T, t0, end = turns(n); k = dict(N.DEFAULTS, **HIS, jubilee=max(n, 1)); c = N.cir(k, "0", f".tran 10u {end:.6f} {t0 - 2 * TP:.6f} 10u", P, save=P)
    c, m = re.subn(r"(?m)^VIN in 0 .*$", "BVIN in 0 V=" + "+".join(f"{LV / 3:g}*sin(2*pi*{f}*time)" for f in (110, 165, 220)), c); assert m == 1
    def rep(rx, name, a, b, f, pt):
        nonlocal c; s = f"0 {1 / f(pt[0][1])!r}"; last = f(pt[0][1])
        for q, st in pt[1:]:
            v = f(st)
            if v != last: s += f" {q:.9f} {1 / last!r} {q + 2e-5:.9f} {1 / v!r}"; last = v
        c, m = re.subn(rx, f"V{name}C {name}c 0 " + (f"PWL({s})" if s.count(" ") > 1 else s.split()[1]) + f"\nB{name} {a} {b} I=V({a},{b})*V({name}c)", c); assert m == 1, (name, m)
    rep(r"(?m)^RCF (\S+) (\S+) .*$", "SWA", "cfi", "vd", lambda s: val("A", s, n), pts["A"]); rep(r"(?m)^RCF2 .*$", "SWB", "kb", "chn", lambda s: val("B", s, n), pts["B"]); rep(r"(?m)^RHJ .*$", "SWD", "clj", "0", lambda s: val("D", s, n), pts["D"])
    c, m = re.subn(r"(?m)^RB3P .*\nRTRC .*$", "RB3P b3d 0 1", c); assert m == 1; rep(r"(?m)^RB3P .*$", "SWE", "b3d", "0", lambda s: val("E", s, n), pts["E"])
    F = lambda i: lambda s: (lambda v: 1e10 if v is None else v[i])(val("F", s, n)); rep(r"(?m)^RPT .*$", "SWFU", "b3p", "cpt", F(0), pts["F"]); rep(r"(?m)^RPB .*$", "SWFL", "cpt", "xptq", F(1), pts["F"]); return c, T, t0
R_ = []; ST = []
for n in PS:
    T0 = time.time(); c, T, t0 = deck2(n); x = N.run(c, settle=False); g = np.arange(t0 - 1.5 * TP, x[-1, 0], 1 / 384e3); y = np.interp(g, x[:, 0], x[:, 5]); z = resample_poly(y, 1, 8); z -= z.mean(); FS = 48e3; per = int(round(TP * FS)); at = lambda t: int(round((t - g[0]) * FS))
    np.savez(os.path.expanduser(f"~/hanwell-work/clipsw/z_{LV:g}_{GAIN:g}_{n}.npz"), z=z, ev=np.array([(e_, u_) for e_, u_, _ in T]), at=np.array([at(q_[2]) for q_ in T])); lv = lambda q: 10 * np.log10(np.var(q)); pk = lambda q: 20 * np.log10(np.abs(q).max()); st = lambda q: np.abs(np.diff(q)).max(); base = {}
    for ev, up, t in T:
        if ev == "rest":
            if up: a, m, b = z[at(t) - per:at(t)], z[at(t + 5 * TP):at(t + 5 * TP) + per], z[at(t + 10 * TP):at(t + 10 * TP) + per]; ST.append((max(lv(m) - max(lv(a), lv(b)), min(lv(a), lv(b)) - lv(m), 0), pk(z[at(t):at(t + 6 * TP)]) - max(pk(a), pk(b)), n))
            continue
        a, m, b = z[at(t) - per - 2:at(t) - 2], z[at(t) - 2:at(t + .02)], z[at(t + 2.8 * TP):at(t + 2.8 * TP) + per]; r = st(m) / max(st(a), st(b))
        if ev == "all together": base[up] = r
        R_.append((ev, r, 20 * np.log10(max(r, 1) / max(base[up], 1)), n, up))
    print(f"n {n}: resting between, level {ST[-1][0]:.2f}, peak {ST[-1][1]:+.2f} dB; clicks up / down together {base[1]:.2f} / {base[0]:.2f}, most with a deck late {max(q[1] for q in R_ if q[3] == n):.2f} ({max((q for q in R_ if q[3] == n), key=lambda q: q[2])[0]} {max(q[2] for q in R_ if q[3] == n):+.1f} dB); {time.time() - T0:.0f} s", flush=True)
bad = [q for q in R_ if q[2] > 3]; bs = [q for q in ST if q[0] > 1 or q[1] > 1]
print(f"SUMMARY cross {W} {KIND} {LV:g} V gain {GAIN:g}: {'PASS' if not bad and not bs else 'FAIL'}, resting between at most {max(q[0] for q in ST):.2f} dB of level and {max(q[1] for q in ST):+.2f} dB of peak ({len(bs)} of {len(ST)} over 1); {len(bad)} of {len(R_)} turns more than 3 dB worse than all together, at most {max(q[1] for q in R_):.2f}x and {max(q[2] for q in R_):+.1f} dB; {N.run.last['stamp'][:80]}")
for q in bad: print("  FAIL", q)
