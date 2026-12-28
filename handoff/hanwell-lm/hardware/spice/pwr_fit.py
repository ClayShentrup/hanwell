"""Power-valve character: the EL34 pair's static transfer (differential grid drive -> primary voltage, Koren pentode,
460 V, 3.4k plate-to-plate, -44 V fixed bias, 1k screen stopper) -> two J201 common-source stages driven in antiphase,
their drain-to-drain voltage as the output (it feeds the class AB amp's differential input)."""
import numpy as np, json, itertools
from j201 import ids, bisect
MU, EX, KG1, KG2, KP, KVB = 11, 1.35, 650, 4200, 60, 24
def e1(vg2, vg): a = KP * (1 / MU + vg / vg2); return vg2 / KP * np.where(a > 30, a, np.log1p(np.exp(np.minimum(a, 30))))
def ia(vg2, vg, va): e = e1(vg2, vg); return np.where((va > 0) & (e > 0), 2 * np.maximum(e, 0) ** EX / KG1 * np.arctan(np.maximum(va, 0) / KVB), 0)
def el34_pp(d, B=460.0, bias=-44.0, raa=3400.0):
    h = raa / 2; va, vb = bias + d / 2, bias - d / 2
    f = lambda v: v - h * (ia(B, va, B - v / 2) - ia(B, vb, B + v / 2))
    return bisect(f, -2 * B + 0 * d, 2 * B + 0 * d, 80)
def jfet_pair(u, rd, rs, vbias, vdd):
    """each side: gate at vbias +/- u/2 (volts above ground), source to ground through rs, drain rd to vdd"""
    def side(vg):
        f = lambda vs: vs / rs - ids(vg - vs, np.maximum(vdd - rd * vs / rs - vs, 0))
        vs = bisect(f, 0 * vg, vdd * rs / (rs + rd) + 0 * vg, 60); return vdd - rd * vs / rs
    return side(vbias - u / 2) - side(vbias + u / 2)   # sign: positive drive -> positive output, like v above
def side_q(rd, rs, vg, vdd):
    f = lambda vs: vs / rs - ids(vg - vs, np.maximum(vdd - rd * vs / rs - vs, 0))
    vs = bisect(f, np.array([0.0]), np.array([vdd * rs / (rs + rd)]), 60); return float(vdd - rd * vs[0] / rs)
if __name__ == "__main__":
    D = np.linspace(-120, 120, 481); T = el34_pp(D)
    print("EL34 pair: drive -> primary volts:", " ".join(f"{d:+.0f}:{t:+.0f}" for d, t in zip(D[::40], T[::40])))
    U = np.linspace(-4, 4, 401); best = None
    E = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
    for rd, rs, vdd in itertools.product([m * 10 ** e for e in (3, 4, 5) for m in E if 4.7e3 <= m * 10 ** e <= 120e3], [100, 220, 470, 1000, 2200, 4700], (24, 33)):
        for vbias in np.linspace(-0.6, 1.5, 22):
            J = jfet_pair(U, rd, rs, vbias, vdd)
            if not np.all(np.isfinite(J)) or np.ptp(J) < 1: continue
            # each JFET must idle in its active region (drain between 30% and 70% of the rail)
            vq = jfet_pair.__globals__["side_q"](rd, rs, vbias, vdd)
            if not (0.3 * vdd < vq < 0.7 * vdd): continue
            for a in np.geomspace(0.003, 0.1, 30):
                du = D * a
                if np.abs(du).max() > 4: continue
                p = np.interp(du, U, J); w = 1 + 3 * (np.abs(D) < 40)   # the playing range counts four times
                b = np.dot(w * p, T) / np.dot(w * p, p)
                e = np.sqrt(np.sum(w * (b * p - T) ** 2) / np.sum(w)) / np.ptp(T)
                if best is None or e < best[0]: best = (e, rd, rs, vbias, vdd, a, b)
    e, rd, rs, vbias, vdd, a, b = best
    print(f"power emulation: two J201, Rd {rd/1e3:g}k, Rs {rs:g}, gate bias {vbias:+.2f} V, {vdd} V | input scale {a:.4f}, output 1/{b:.2f} | shape error {100*e:.2f}%")
    json.dump(dict(rd=rd, rs=rs, vbias=float(vbias), vdd=vdd, a=float(a), b=float(b), err=float(e)), open("pwr_match.json", "w"), indent=1)
