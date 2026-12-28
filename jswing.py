"""(2026-12-16) the J201 stages on the +30 V rail with their drain feeds (R_DF / C_DF) against straight from the rail (HW_NODF): opswing.py's
hot rows and stimuli (sines at the jack, 82 / 330 Hz, 1.2 / 2.0 V peak, after a 20 ms quiet lead-in, 0.62 s, the last 0.2 s read). Per stage: the feed node's mean
and its ripple, the drain's range, the least Vds, the least margin to the ohmic region (Vds - (Vgs - Vto), card Vto -0.5961), the
least room to the feed above the drain (the drain's top end: the stage cutting off).
python jswing.py [JOBS] [SETS..]  -> jswing.json"""
import os, re, sys, json, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.expanduser("~/hanwell-work/integA/hw")); import netlist as N
sys.path.insert(0, os.path.expanduser("~/hanwell-work/integA")); from opswing import SETS, STIM
VTO = -0.5961
def stages(txt):
    S = []
    for ln in txt.splitlines():
        m = re.match(r"^X(J[1-4]) (\S+) (\S+) (\S+) J201MX", ln)
        if m: S.append((m.group(1), m.group(2), m.group(3), m.group(4)))
    return S
def one(job):
    nm, (f, a), var = job
    if var == "nodf": os.environ["HW_NODF"] = "1"
    else: os.environ.pop("HW_NODF", None)
    k = dict(N.DEFAULTS, **SETS[nm]); T = 0.62; TD = 0.02   # (2026-12-16) a 20 ms quiet lead-in, and the window (the last 0.2 s) 4 feed time constants after the stimulus starts
    S = stages(N.cir(k, "DC 0", "", ["v(spk)"])); feeds = {"J1": "vdf1", "J2": "vdf2", "J3": "vdf3", "J4": "vdf4"} if var == "df" else {}
    nodes = sorted({n for s in S for n in s[1:] if n != "0"} | set(feeds.values()) | {"vpre"})
    net = N.cir(k, f"SIN(0 {a} {f} {TD})", f".tran 5u {T} 0 5u", [f"v({n})" for n in nodes], save=[f"v({n})" for n in nodes])
    # (2026-12-16, the settled-start guard) the slow nodes against the deck's converged .op at the start of measurement (T - 0.2 s):
    # the drain feeds and the power stage's gate-bias filter (10 mV), the Clip networks' DC legs and the power amp's feedback leg (10 mV),
    # the JFET-stage rails behind RFEED / CJ and the Sag droop and reservoirs (0.3 V: they carry the playing's sag, which is the response)
    slow = [n for n in ("vdf1", "vdf2", "vdf3", "vdf4") if n in feeds.values()] + [n for n in ("vb", "KMc", "KEc", "KPc", "cg") if re.search(r"(?m)\s" + n + r"(\s|$)", net)]   # (the Clip networks are in the deck only where Clip uses them)
    sag = [n for n in ("vj", "vemu", "bp", "bn", "dp", "dn") if re.search(r"(?m)\s" + n + r"(\s|$)", net)]
    ref = N.op_ref(net, slow + sag); tol = {n: 0.01 for n in slow} | {n: 0.3 for n in sag}
    # the settled start is checked at the end of the quiet lead-in (t0 = TD - 1 ms): the feeds' means then move with the playing by
    # design (R_DF x the stage's mean-current shift), so at the window's start they are checked instead against their own window mean
    d = N.run(net, timeout=7200, settle=dict(t0=TD - 0.001, tol=tol, ref=ref)); t = d[:, 0]; m = t > T - 0.2
    guard = dict(N.run.last, op_ref=N.op_ref.last)
    V = {n: d[m, 1 + 2 * i] if d.shape[1] >= 2 * len(nodes) else d[m, 1 + i] for i, n in enumerate(nodes)}
    out = {}
    for j, dn, gn, sn in S:
        vd, vg, vs = V[dn], V.get(gn, 0 * V[dn]) if gn != "0" else 0 * V[dn], V[sn] if sn != "0" else 0 * V[dn]
        fd = V[feeds[j]] if j in feeds else V["vpre"]
        vds = vd - vs; ohm = vds - ((vg - vs) - VTO)
        out[j] = dict(feed=[float(fd.mean()), float(fd.max() - fd.min())], drain=[float(vd.min()), float(vd.max())], vds_min=float(vds.min()),
                      ohm_min=float(ohm.min()), top_min=float((fd - vd).min()))
    out['guard'] = guard
    out['feed_settle'] = {j: float(abs(V[fn][0] - V[fn].mean())) for j, fn in feeds.items()}   # at the window's start against the window mean (V)
    return nm, f, a, var, out
if __name__ == "__main__":
    sets = sys.argv[2:] or list(SETS)
    jobs = [(s, st, v) for s in sets for st in STIM for v in ("df", "nodf")]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 1) as p: R = p.map(one, jobs)
    json.dump(R, open(os.path.expanduser("~/hanwell-work/integA/jswing.json"), "w"), indent=1)
    for st in ("J1", "J2", "J3", "J4"):
        for v in ("df", "nodf"):
            rr = [(nm, f, a, o[st]) for nm, f, a, vv, o in R if vv == v and st in o]
            w = lambda key: min(rr, key=lambda z: z[3][key])
            print(f"{st} {v:5s}: feed mean {min(z[3]['feed'][0] for z in rr):.3f}-{max(z[3]['feed'][0] for z in rr):.3f} V, ripple <= {max(z[3]['feed'][1] for z in rr) * 1e3:.2f} mV; "
                  f"least Vds {w('vds_min')[3]['vds_min']:.2f} V; least ohmic margin {w('ohm_min')[3]['ohm_min']:.2f} V ({w('ohm_min')[0]}, {w('ohm_min')[1]:g} Hz {w('ohm_min')[2]:g} V); "
                  f"least room to the feed {w('top_min')[3]['top_min']:.2f} V ({w('top_min')[0]}, {w('top_min')[1]:g} Hz {w('top_min')[2]:g} V)", flush=True)
