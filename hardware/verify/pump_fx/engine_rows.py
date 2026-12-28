"""the suite's pump_fx wet-gain rows on the engine, exactly as t_pump_fx computes them (amp_sanity in tools/), every grid point,
level and channel: writes runs/engine_rows.json {row: [{at, level, ch, db, window, hold}]} for the netlist reference (netlist_rows.py)
  python engine_rows.py CLI [CONTEXT_PREFIX ...]   -> runs/engine_rows.json"""
import sys, os, json, itertools, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools")); import amp_sanity as A
cli = sys.argv[1]; sp_ = json.load(open(os.path.join(ROOT, "tests", "sanity", "hanwell.json"))); amp = A.Amp(sp_, cli)
sp = amp.s.get("pump_fx", {}); ks = amp.s["knobs"]
grid = sp.get("grid") or {k: [0, 2.5, 5, 7.5, 10] for k in ("sag", "master") if k in ks}
ctxs = sp.get("contexts") or [{}] + [{g: 10} for g in amp.s["gain_knobs"] if g not in grid]
fxk = [f for f in amp.s.get("fx_knobs", []) if f not in amp.s.get("fx_dynamic", [])]; fxc = amp.s.get("fx_context", {})
fx = dict({k: v for f in fxk for k, v in fxc.get(f, {}).items()}, **{f: 5 for f in fxk})
names = list(grid); pts = [dict(zip(names, v)) for v in itertools.product(*[grid[k] for k in names])]
k0 = names[0]; v0 = grid[k0][0]; key = lambda p: tuple(sorted(p.items())); p0s = lambda p: key(dict(dict(p), **{k0: v0}))
fx_time = {f: 0 for f in amp.s.get("fx_knobs", []) if f not in amp.s.get("fx_pre", [])}
amps_ = {"hard": 0.15, "medium": 0.05}
def env(x, kn): y = amp.render(x, kn, cab=False, keep_channels=True); return [A.momentary_db(y[:, c]) for c in range(y.shape[1])]
out = {}
only = sys.argv[2:]   # context names to run (default all)
for c in ctxs:
    nm = (", ".join(f"{k} {v}" for k, v in c.items()) or "base") + " + " + ", ".join(f"{k} {v}" for k, v in fx.items()) + ": wet gain"
    if only and not any(nm.startswith(o) for o in only): continue
    rows = []
    for lvl, a in amps_.items():
        tw = {}
        for p0 in sorted({p0s(p) for p in pts}):
            kn = dict(c, **fx, **dict(p0)); xa, xf = A.held_tones(a, None, dur=A.PUMP_WET_MAX_S), A.held_tones_flat(a, dur=A.PUMP_WET_MAX_S); kd = {**kn, **fx_time}
            ya, yf, da, df = (amp.render(x_, k_, cab=False, keep_channels=True) for x_, k_ in ((xa, kn), (xf, kn), (xa, kd), (xf, kd)))
            tt = [A.attack_wet_time(ya[:, ch] - da[:, min(ch, da.shape[1] - 1)], yf[:, ch] - df[:, min(ch, df.shape[1] - 1)]) for ch in range(ya.shape[1])]
            tw[p0] = max(1e9 if v is None else v for v in tt)
        need = max(tw[p0s(p)] for p in pts)
        dur = 2.5 if need + A.PUMP_WET_WIN_S + 0.3 <= 2.5 else min(A.PUMP_WET_MAX_S, need + A.PUMP_WET_WIN_S + 0.4)
        x = A.held_tones(a, None, dur=dur)
        G = {(key(p), w): env(x, {**c, **fx, **p, **(fx_time if w == "dry" else {})}) for p in pts for w in ("full", "dry")}
        for p in pts:
            kp, kz = key(p), p0s(p)
            if kp == kz: continue
            for ch in range(len(G[(kp, "dry")])):
                Ld, Ld0, Lf, Lf0 = (np.asarray(G[(k_, w)][ch]) for k_, w in ((kp, "dry"), (kz, "dry"), (kp, "full"), (kz, "full")))
                n_ = min(len(Ld), len(Ld0)); ts = A.settle_time(Ld[:n_] - Ld0[:n_], dur); t0w = tw[kz]
                if ts is None or t0w >= 1e8 or max(ts, t0w) + A.PUMP_WET_WIN_S > dur - 0.1: rows.append({"at": p, "level": lvl, "ch": ch + 1, "db": None, "hold": dur}); continue
                a_ = max(ts, t0w); ia, ib = int(round(a_ * 100)), int(round((a_ + A.PUMP_WET_WIN_S) * 100))
                g_ = float(np.mean((Lf - Ld)[ia:ib]) - np.mean((Lf0 - Ld0)[ia:ib]))
                rows.append({"at": p, "level": lvl, "ch": ch + 1, "db": g_, "window": [a_, a_ + A.PUMP_WET_WIN_S], "hold": dur, "ts": ts, "t0w": t0w})
        print(nm, lvl, "hold", dur, "worst", max((r["db"] for r in rows if r["level"] == lvl and r["db"] is not None), default=None), flush=True)
    out[nm] = rows
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "runs", "engine_rows.json"), "w"), indent=1, default=float)
