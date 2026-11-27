"""The J201 as ngspice's level-1 JFET (Shichman-Hodges) with the vendor parameters in j201.lib: Beta 1.304m, Vto -0.5961,
Lambda 2.8m, gate diode Is 114.5f (N 1). Ohmic Rd/Rs of 1 ohm are ignored. Used to fit circuits quickly; every final
circuit is re-checked in ngspice."""
import numpy as np
BETA, VTO, LAM, IS, VT = 1.304e-3, -0.5961, 2.8e-3, 114.5e-15, 0.025852
def ids(vgs, vds):
    """drain current for vds >= 0 (symmetric device: the caller swaps for vds < 0)"""
    vgs = np.asarray(vgs, float); vds = np.asarray(vds, float); vov = vgs - VTO
    sat = BETA * vov ** 2 * (1 + LAM * vds)
    lin = BETA * vds * (2 * vov - vds) * (1 + LAM * vds)
    i = np.where(vds < vov, lin, sat)
    return np.where(vov > 0, i, 0.0)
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
