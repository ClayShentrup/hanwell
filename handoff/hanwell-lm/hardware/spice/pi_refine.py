import numpy as np, json
from scipy.optimize import minimize
import pi_fit2 as P
xt, ta, tb = P.tube_ltp()
U = np.linspace(-14, 14, 561)
def err(p, ret=False):
    rda, rdb, rb, rt, a, vdd = np.exp(p[0]), np.exp(p[1]), np.exp(p[2]), np.exp(p[3]), np.exp(p[4]), p[5]
    P.VDD = vdd
    A, B = P.ltp(U, rda, rdb, rb, rt); a0, b0 = P.ltp(np.array([0.0]), rda, rdb, rb, rt); A, B = A - a0, B - b0
    xa = xt * a
    if np.abs(xa).max() > 14 or not np.all(np.isfinite(A)): return 9.0
    pa, pb = np.interp(xa, U, A), np.interp(xa, U, B)
    b = (np.dot(pa, ta) + np.dot(pb, tb)) / (np.dot(pa, pa) + np.dot(pb, pb))
    e = np.sqrt((np.mean((b * pa - ta) ** 2) + np.mean((b * pb - tb) ** 2)) / 2) / max(np.ptp(ta), np.ptp(tb))
    return (e, b) if ret else e
p0 = np.array([np.log(82e3), np.log(82e3), np.log(1000), np.log(4.7e3), np.log(0.0978), 33.0])
r = minimize(err, p0, method="Nelder-Mead", options=dict(maxiter=1500, xatol=1e-4, fatol=1e-6))
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
snap = lambda v: min((m * 10 ** e for e in range(1, 7) for m in E24), key=lambda x: abs(np.log(x / v)))
rda, rdb, rb, rt = [snap(np.exp(v)) for v in r.x[:4]]; vdd = float(np.clip(round(r.x[5]), 24, 36))
q = np.array([np.log(rda), np.log(rdb), np.log(rb), np.log(rt), r.x[4], vdd])
r2 = minimize(lambda s: err(np.r_[q[:4], s[0], vdd]), [r.x[4]], method="Nelder-Mead")
e, b = err(np.r_[q[:4], r2.x[0], vdd], ret=True)
print(f"continuous optimum {100*r.fun:.2f}%; snapped: drains {rda/1e3:g}k / {rdb/1e3:g}k, Rb {rb:g}, Rt {rt/1e3:g}k, {vdd:g} V | input scale {np.exp(r2.x[0]):.4f}, output 1/{b:.2f} | shape error {100*e:.2f}%")
json.dump(dict(rda=rda, rdb=rdb, rb=rb, rt=rt, vdd=vdd, a=float(np.exp(r2.x[0])), b=float(b), err=float(e)), open("pi_match.json", "w"), indent=1)
