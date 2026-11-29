"""The J201 for the design scripts. Since 1.3 the channel is Rootstock's smooth-cutoff J201 (Parker-Skellern, ngspice NJF
level 2; since Rootstock v0.4.0 j201::kMeasured, the knee fitted to the datasheet's output curves: extern/rootstock/hardware/spice/j201_ps.py,
checked against ngspice in Rootstock's CI), which the engine (JFETKit.h J201::id) and the netlist (J201MX in j201_ps.lib) use too: no kink at cutoff. The gate diode stays
diffusion-only (Is 114.5f, N 1). Used to fit circuits quickly; every final circuit is re-checked in ngspice."""
import numpy as np, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "extern", "rootstock", "hardware", "spice"))
import j201_ps
BETA, VTO, LAM, IS, VT = 1.304e-3, -0.5961, 2.8e-3, 114.5e-15, 0.025852
def ids(vgs, vds): return j201_ps.ids_measured(vgs, vds)   # the measured knee (j201::kMeasured), as the engine and netlist
def igs(vgs): return IS * (np.exp(np.minimum(vgs / VT, 60.0)) - 1)
def bisect(f, lo, hi, n=80):
    lo = np.asarray(lo, float) + 0 * f(lo); hi = np.asarray(hi, float) + 0 * f(hi)
    flo = f(lo)
    for _ in range(n):
        m = 0.5 * (lo + hi); fm = f(m); s = np.sign(fm) == np.sign(flo)
        lo = np.where(s, m, lo); flo = np.where(s, fm, flo); hi = np.where(s, hi, m)
    return 0.5 * (lo + hi)
def cs_stage(vg, rd, rs, vdd, vs_fixed=None):
    """common-source stage: drain voltage for gate voltage(s) vg. Bypassed source: vs_fixed given; else Rs carries Id."""
    vg = np.asarray(vg, float)
    if vs_fixed is not None:
        vs = vs_fixed
        f = lambda vd: (vdd - vd) / rd - ids(vg - vs, np.maximum(vd - vs, 0))
        return bisect(f, vs + 0 * vg, vdd + 0 * vg), vs + 0 * vg
    # unbypassed: solve the source voltage from Id(vg - vs, vd - vs) = vs / rs with vd = vdd - rd * vs / rs
    f = lambda vs: vs / rs - ids(vg - vs, np.maximum(vdd - rd * vs / rs - vs, 0))
    vs = bisect(f, 0 * vg, vdd * rs / (rs + rd) + 0 * vg)
    return vdd - rd * vs / rs, vs
