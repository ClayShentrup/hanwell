"""Phase inverter, same topology as the valve original: two J201s, drains Rda/Rdb to +33 V, sources joined, Rb from the
sources to the junction J, Rt from J to ground; both gates referenced to J (gate 2 AC-grounded), gate current included."""
import numpy as np, json
from j201 import ids, igs, bisect
exec(open("pi_fit.py").read().split("def jfet_ltp")[0])   # tube_ltp()
VDD = 33.0
def ltp(vin, rda, rdb, rb, rt):
    vin = np.asarray(vin, float)
    def currents(vs, vj):
        def side(vg, rd):
            g = lambda i: i - ids(vg - vs, np.maximum(VDD - i * rd - vs, 0))
            return bisect(g, 0 * vs, np.maximum(VDD - vs, 0) / rd + 0 * vs, 50)
        ia, ib = side(vj + vin, rda), side(vj + 0 * vin, rdb)
        return ia, ib, igs(vj + vin - vs) + igs(vj - vs)
    # unknown: source node vs; J = vs - (ia+ib+ig) rb ... solve J from vs: vj = (ia+ib+ig) * rt, vs = vj + (ia+ib+ig) * rb
    def f(vs):
        # iterate vj consistent with vs: vj = vs * rt / (rt + rb) (both carry the same total current)
        vj = vs * rt / (rt + rb); ia, ib, ig = currents(vs, vj)
        return (ia + ib + ig) * (rt + rb) - vs
    vs = bisect(f, 0 * vin, VDD + 0 * vin, 60); vj = vs * rt / (rt + rb); ia, ib, _ = currents(vs, vj)
    return VDD - ia * rda, VDD - ib * rdb
if __name__ == "__main__":
    xt, ta, tb = tube_ltp()
    E = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
    U = np.linspace(-12, 12, 481); best = None
    for rda in [m * 10 ** e for e in (4, 5) for m in E if 10e3 <= m * 10 ** e <= 150e3]:
        for k in (1.0, 1.22, 1.5):
            rdb = min((m * 10 ** e for e in (4, 5) for m in E), key=lambda r: abs(r - rda * k))
            for rb in (100, 220, 470, 1000, 2200):
                for rt in (4.7e3, 10e3, 22e3, 47e3, 100e3):
                    A, B = ltp(U, rda, rdb, rb, rt); a0, b0 = ltp(np.array([0.0]), rda, rdb, rb, rt)
                    A, B = A - a0, B - b0
                    if not np.all(np.isfinite(A)) or np.ptp(A) < 1: continue
                    for a in np.geomspace(0.02, 0.3, 30):
                        xa = xt * a
                        if np.abs(xa).max() > 12: continue
                        pa, pb = np.interp(xa, U, A), np.interp(xa, U, B)
                        b = (np.dot(pa, ta) + np.dot(pb, tb)) / (np.dot(pa, pa) + np.dot(pb, pb))
                        e = np.sqrt((np.mean((b * pa - ta) ** 2) + np.mean((b * pb - tb) ** 2)) / 2) / max(np.ptp(ta), np.ptp(tb))
                        if best is None or e < best[0]: best = (e, rda, rdb, rb, rt, a, b)
    e, rda, rdb, rb, rt, a, b = best
    print(f"PI: J201 pair, drains {rda/1e3:g}k / {rdb/1e3:g}k, Rb {rb:g}, Rt {rt/1e3:g}k, +33 V | input scale {a:.4f}, output 1/{b:.2f} | shape error {100*e:.2f}%")
    json.dump(dict(rda=rda, rdb=rdb, rb=rb, rt=rt, a=float(a), b=float(b), err=float(e)), open("pi_match.json", "w"), indent=1)
