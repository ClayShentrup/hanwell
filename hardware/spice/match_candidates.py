"""Hanwell: every valve stage of the 2203 front end -> J201 stages with the same transfer-curve shape (SPICE DC sweeps).
Keeps the best few (Rd, Rs) per stage with their scale factors a (JFET input volts per valve input volt) and b (valve
output volts per JFET output volt), so the chain can be chosen with every interstage ratio a(next)*b(prev) <= 1."""
import numpy as np, itertools, json, sys
from tube_stage import tube_curve, jfet_curve
from multiprocessing import Pool
E12 = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
RDs = [m * 10 ** e for e in (3, 4, 5) for m in E12 if 4.7e3 <= m * 10 ** e <= 220e3]
RSs = [m * 10 ** e for e in (2, 3) for m in E12 if 100 <= m * 10 ** e <= 8.2e3]
STAGES = {"V1": (100e3, 2700, 300, True), "cold": (100e3, 10e3, 300, False), "V2a": (100e3, 820, 300, False)}
def one(args):
    name, rd, rs, vdd = args; rp, rk, bp, byp = STAGES[name]
    xt, yt, _, _ = TUBE[name]
    try: xj, yj, vd, vs = jfet_curve(rd, rs, vdd, byp)
    except Exception: return None
    if not (0.15 * vdd < vd < 0.85 * vdd): return None
    best = None
    for a in np.geomspace(0.01, 0.8, 40):
        yji = np.interp(xt * a, xj, yj); b = np.dot(yji, yt) / np.dot(yji, yji)
        e = np.sqrt(np.mean((b * yji - yt) ** 2)) / np.ptp(yt)
        if best is None or e < best[0]: best = (e, a, b)
    return dict(stage=name, rd=rd, rs=rs, vdd=vdd, vd=float(vd), vs=float(vs), err=float(best[0]), a=float(best[1]), b=float(best[2]))
TUBE = {k: tube_curve(*v) for k, v in STAGES.items()}
if __name__ == "__main__":
    jobs = [(n, rd, rs, v) for n in STAGES for v in (24, 30) for rd, rs in itertools.product(RDs, RSs)]
    with Pool(8) as p: res = [r for r in p.map(one, jobs) if r]
    out = {}
    for n in STAGES:
        c = sorted([r for r in res if r["stage"] == n], key=lambda r: r["err"])
        out[n] = [r for r in c if r["err"] < 0.02]
        print(n, len(out[n]), "candidates under 2%; best:", ", ".join(f"{r['vdd']}V Rd {r['rd']/1e3:g}k Rs {r['rs']:g} e {100*r['err']:.2f}% a {r['a']:.3f} b {r['b']:.1f}" for r in c[:4]))
    json.dump(out, open("candidates.json", "w"), indent=1)
