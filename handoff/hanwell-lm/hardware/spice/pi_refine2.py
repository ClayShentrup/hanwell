import numpy as np, json
from scipy.optimize import minimize
import pi_fit2 as P
xt, ta, tb = P.tube_ltp(); P.VDD = 33.0
U = np.linspace(-14, 14, 561)
LO = np.log([10e3, 10e3, 47, 1e3]); HI = np.log([150e3, 150e3, 10e3, 100e3])
def unpack(p): s = 1 / (1 + np.exp(-p[:4])); return np.exp(LO + s * (HI - LO)), np.exp(p[4])
def err(p, ret=False):
    (rda, rdb, rb, rt), a = unpack(p)
    A, B = P.ltp(U, rda, rdb, rb, rt); a0, b0 = P.ltp(np.array([0.0]), rda, rdb, rb, rt); A, B = A - a0, B - b0
    xa = xt * a
    if np.abs(xa).max() > 14 or not np.all(np.isfinite(A)): return 9.0
    pa, pb = np.interp(xa, U, A), np.interp(xa, U, B)
    b = (np.dot(pa, ta) + np.dot(pb, tb)) / (np.dot(pa, pa) + np.dot(pb, pb))
    e = np.sqrt((np.mean((b * pa - ta) ** 2) + np.mean((b * pb - tb) ** 2)) / 2) / max(np.ptp(ta), np.ptp(tb))
    return (e, b) if ret else e
inv = lambda v, lo, hi: -np.log((hi - lo) / (np.log(v) - lo) - 1)
best = None
for start in ([82e3, 82e3, 1000, 4.7e3], [47e3, 56e3, 470, 10e3], [100e3, 120e3, 220, 22e3]):
    p0 = np.r_[[inv(v, l, h) for v, l, h in zip(start, LO, HI)], np.log(0.098)]
    r = minimize(err, p0, method="Nelder-Mead", options=dict(maxiter=600, xatol=1e-3, fatol=1e-5))
    if best is None or r.fun < best.fun: best = r
(rda, rdb, rb, rt), a = unpack(best.x)
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
snap = lambda v: min((m * 10 ** e for e in range(1, 7) for m in E24), key=lambda x: abs(np.log(x / v)))
s = [snap(v) for v in (rda, rdb, rb, rt)]
q = np.r_[[inv(v, l, h) for v, l, h in zip(s, LO, HI)]]
r2 = minimize(lambda z: err(np.r_[q, z[0]]), [np.log(a)], method="Nelder-Mead")
e, b = err(np.r_[q, r2.x[0]], ret=True)
print(f"continuous {100*best.fun:.2f}% at {rda/1e3:.1f}k/{rdb/1e3:.1f}k Rb {rb:.0f} Rt {rt/1e3:.1f}k; E24: drains {s[0]/1e3:g}k / {s[1]/1e3:g}k, Rb {s[2]:g}, Rt {s[3]/1e3:g}k, 33 V | input scale {np.exp(r2.x[0]):.4f}, output 1/{b:.2f} | shape error {100*e:.2f}%")
json.dump(dict(rda=s[0], rdb=s[1], rb=s[2], rt=s[3], vdd=33.0, a=float(np.exp(r2.x[0])), b=float(b), err=float(e)), open("pi_match.json", "w"), indent=1)
