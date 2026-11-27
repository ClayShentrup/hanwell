"""Phase inverter: the 2203's long-tailed pair (12AX7, B+ 340, plates 82k / 100k, 470R + 10k tail, grids self-biased from
the 470R/10k junction) -> a J201 differential pair on the amp's +33 V / -33 V rails, both outputs fitted at once."""
import numpy as np, subprocess, tempfile, os, itertools, json
from j201 import ids, bisect
def tube_ltp():
    net = """.include koren.lib
VB bp 0 340
VIN in 0 0
XA pa ga k 12AX7
XB pb gb k 12AX7
RA bp pa 82k
RB bp pb 100k
RK k j 470
RT j 0 10k
BGA ga 0 V=V(j)+V(in)
BGB gb 0 V=V(j)
.dc VIN -40 40 0.1
.control
run
wrdata OUT v(pa) v(pb)
.endc
.end"""
    d = tempfile.mkdtemp(); f = os.path.join(d, "c.cir"); o = os.path.join(d, "o.txt")
    open(f, "w").write(net.replace("OUT", o)); subprocess.run(["ngspice", "-b", f], capture_output=True)
    a = np.loadtxt(o); x = a[:, 0]; pa = a[:, 1]; pb = a[:, 3]; i0 = np.argmin(abs(x))
    return x, pa - pa[i0], pb - pb[i0]
def jfet_ltp(vin, rda, rdb, rt, rsd, vdd=33.0, vee=-33.0):
    """J201 pair: gates at vin and 0, each source through rsd to the tail node, rt to vee. Returns drain AC voltages."""
    vin = np.asarray(vin, float)
    def solve(vin):
        # unknown: tail node voltage vt; each side's current from its own source equation
        def side(vg, rd, vt):
            # find current i with vs = vt + i*rsd, vd = vdd - i*rd, i = ids(vg - vs, vd - vs)
            g = lambda i: i - ids(vg - (vt + i * rsd), np.maximum(vdd - i * rd - vt - i * rsd, 0))
            return bisect(g, 0 * vt, (vdd - vt) / (rd + rsd + 1) + 0 * vt, 60)
        f = lambda vt: side(vin, rda, vt) + side(0 * vin, rdb, vt) - (vt - vee) / rt
        vt = bisect(f, vee + 0 * vin, 2.0 + 0 * vin, 60)
        return vdd - side(vin, rda, vt) * rda, vdd - side(0 * vin, rdb, vt) * rdb
    a, b = solve(vin); a0, b0 = solve(np.array([0.0])); return a - a0, b - b0
xt, ta, tb = tube_ltp()
E = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
U = np.linspace(-4, 4, 401)   # JFET-side input sweep; each input scale a reads it by interpolation
best = None
for rda in [m * 1e4 for m in E if m <= 6.8]:
    for k in (1.0, 1.2, 1.5):
        rdb = min((m * 10 ** e for e in (4, 5) for m in E), key=lambda r: abs(r - rda * k))
        for rt in (22e3, 33e3, 47e3, 68e3, 100e3):
            for rsd in (0, 470, 1000, 2200):
                ja, jb = jfet_ltp(U, rda, rdb, rt, rsd)
                if not np.all(np.isfinite(ja)): continue
                for a in np.geomspace(0.005, 0.1, 40):
                    xa = xt * a
                    if xa.max() > U.max(): continue
                    pa, pb = np.interp(xa, U, ja), np.interp(xa, U, jb)
                    b = (np.dot(pa, ta) + np.dot(pb, tb)) / (np.dot(pa, pa) + np.dot(pb, pb))
                    e = np.sqrt((np.mean((b * pa - ta) ** 2) + np.mean((b * pb - tb) ** 2)) / 2) / max(np.ptp(ta), np.ptp(tb))
                    if best is None or e < best[0]: best = (e, rda, rdb, rt, rsd, a, b)
e, rda, rdb, rt, rsd, a, b = best
print(f"PI: J201 pair, drains {rda/1e3:g}k / {rdb/1e3:g}k, source resistors {rsd:g}, tail {rt/1e3:g}k to -33 V, +33 V rail | input scale {a:.4f}, output 1/{b:.2f} | shape error {100*e:.2f}%")
json.dump(dict(rda=rda, rdb=rdb, rt=rt, rsd=rsd, a=float(a), b=float(b), err=float(e)), open("pi_match.json", "w"), indent=1)
