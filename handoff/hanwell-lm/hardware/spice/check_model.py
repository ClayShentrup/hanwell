import numpy as np
from tube_stage import jfet_curve
from j201 import cs_stage, bisect, ids
for rd, rs, vdd, byp in [(39e3, 1200, 30, True), (68e3, 4700, 30, False), (100e3, 2200, 30, False)]:
    x, y, vd0, vs0 = jfet_curve(rd, rs, vdd, byp)
    if byp:
        vs = bisect(lambda v: v / rs - ids(0 - v, np.maximum(vdd - v - v, 0) * 0 + np.maximum(bisect(lambda vd: (vdd - vd) / rd - ids(-v, vd - v), v, vdd) - v, 0)), 0.0, 1.0)
        vd, _ = cs_stage(x, rd, rs, vdd, vs_fixed=float(vs))
    else:
        vd, _ = cs_stage(x, rd, rs, vdd)
    q = float(np.interp(0, x, vd))
    m = (x > -2.5) & (x < 0.6)
    print(f"Rd {rd/1e3:g}k Rs {rs:g} {'byp' if byp else 'unbyp'}: bias ngspice {vd0:.3f} V, model {q:.3f} V; curve max diff {np.abs((vd - q) - y)[m].max()*1000:.1f} mV of {np.ptp(y[m]):.1f} V swing")
