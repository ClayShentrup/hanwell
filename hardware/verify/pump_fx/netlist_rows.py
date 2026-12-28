"""pump_fx netlist reference (2026-12-09): each wet-gain row the suite judges, computed on the netlist
(hardware/netlist.py) with the shipping DSP (Engine::effects: the tape echo and the plate, run by pumpfx/realfx on the netlist's
own send at 48 kHz) as the two returns, over the engine row's own window and hold (engfx.json: the suite's t_pump_fx method).
Stimulus: amp_sanity held_tones (a = 0.15 hard / 0.05 medium FS per tone, 82.5 / 123.75 / 165 Hz, the pick), 1.6 V at 0 dBFS,
cab off (the speaker volts). Dry = the time effects at 0 (loop out). Per row point P = {sag, master} and its Sag 0 point Z:
wet gain = mean over the window of (full - dry momentary dB at P) less the same at Z.
Build realfx first (see realfx.cpp). The values go into tests/sanity/hanwell.json's pump_fx.netlist_ref.
  python netlist_rows.py runs/engine_rows.json CONTEXT_PREFIX [--min-db 0.75]   -> runs/netlist_<ctx>.json"""
import sys, os, json, time, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..")); import netlist
W = os.path.join(HERE, "runs"); RFX = os.path.join(HERE, "realfx"); STEP = 2.5e-6; FS = 96000
SPEC = json.load(open(os.path.join(HERE, "..", "..", "..", "tests", "sanity", "hanwell.json"))); BASE = dict(SPEC["base"]); BASE["jubilee"] = BASE.pop("clip")
CTX = {"base": {}, "gain 10": {"gain": 10}, "clip 10": {"jubilee": 10}}
def src(a): return f"0 V={a * 1.6}*(1+exp(-time/0.03))*min(1,time/0.002)*(sin(2*pi*82.5*time)+sin(2*pi*123.75*time)+sin(2*pi*165*time))"
def run(tag, k, a, T, loop, wet=None):
    f = f"{W}/{tag}.npy"
    if os.path.exists(f): return np.load(f)
    pr = ("v(spk)", "v(spk_2)", "v(snd)") if loop else ("v(spk)",)
    c = netlist.cir(k, "DC 0", f".tran {STEP} {T} 0 {STEP}", list(pr), loop=loop, save=list(pr)).replace("VIN in 0 DC 0", "BVIN in " + src(a))
    if wet is not None:
        L = c.split("\n")
        for i, l in enumerate(L):
            if l.startswith("BRT rt 0"): L[i] = l.replace("V(snd)", "V(wl)")
            if l.startswith("BRT_2 rt_2 0"): L[i] = l.replace("V(snd)", "V(wr)")
        c = "\n".join(L).replace(".options", f"AWET %vd([wl 0 wr 0]) wsrc\n.model wsrc filesource (file=\"{wet}\" amploffset=[0 0] amplscale=[1 1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n.options", 1)
    t0 = time.time(); d = netlist.run(c, timeout=200000); tt = np.arange(0, T, 1 / FS)
    y = np.stack([np.interp(tt, d[:, 0], d[:, 2 * j + 1]) for j in range(len(pr))])
    if not loop: y = np.stack([y[0], y[0]])
    os.makedirs(W, exist_ok=True); np.save(f, y); print(f"  {tag}: {time.time() - t0:.0f} s ({T:g} s held)", flush=True); return y
def mom(y):   # amp_sanity momentary_db: 100 ms windows, 10 ms hop
    n, h = int(0.1 * FS), int(0.01 * FS); c = np.concatenate([[0], np.cumsum(y ** 2)]); i = np.arange(0, len(y) - n, h)
    return 10 * np.log10((c[i + n] - c[i]) / n + 1e-20)
def full(ctx, k, a, T, lvl, m, s):
    base = f"{ctx.replace(' ', '')}_{lvl}_m{m:g}_T{T:g}"
    snd = run(f"{base}_send", dict(k, sag=0), a, T, (1, 1))[2]   # the send (the preamp's: the supply doesn't reach it)
    wf = f"{W}/{base}_ret.txt"
    if not os.path.exists(wf):
        tt = np.arange(0, T, 1 / FS); t48 = np.arange(0, T, 1 / 48000); s48 = np.interp(t48, tt, snd)
        s48.astype(np.float64).tofile(f"{W}/{base}_snd48.f64")
        subprocess.run([RFX, f"{W}/{base}_snd48.f64", f"{W}/{base}_ret.f64", str(len(s48)), str(k["echo"])], check=True)
        r = np.fromfile(f"{W}/{base}_ret.f64").reshape(-1, 2)
        np.savetxt(wf, np.column_stack([tt, np.interp(tt, t48, r[:, 0]), np.interp(tt, t48, r[:, 1])]), fmt="%.9g")
    return run(f"{base}_s{s:g}_full", dict(k, sag=s), a, T, (1, 1), wf)
if __name__ == "__main__":
    eng = json.load(open(sys.argv[1])); pre = sys.argv[2]; mn = float(sys.argv[sys.argv.index("--min-db") + 1]) if "--min-db" in sys.argv else 0.75
    row = [r for r in eng if r.startswith(pre)][0]; ctx = row.split(" + ")[0]; amps = {"hard": 0.15, "medium": 0.05}
    keyof = lambda e: (e["at"]["sag"], e["at"]["master"], e["level"])
    want = {keyof(e) for e in eng[row] if e["db"] is not None and (e["db"] > mn or (e["at"]["sag"] == 10 and e["at"]["master"] == 10))}   # a point where either channel is over min-db, and Sag 10 / Master 10 always
    pts = {}
    for e in eng[row]:
        if keyof(e) in want and e["db"] is not None: pts.setdefault(keyof(e), []).append(e)
    out = []
    for (s, m, lvl), es in sorted(pts.items(), key=lambda t: (t[0][2], t[0][1], t[0][0])):
        T = es[0]["hold"]; a = amps[lvl]; k = dict(BASE, **CTX[ctx], echo=5, reverb=5, master=m)
        kd = dict(k, echo=0, reverb=0)
        Fp, Fz = full(ctx, k, a, T, lvl, m, s), full(ctx, k, a, T, lvl, m, 0)
        tagd = f"{ctx.replace(' ', '')}_{lvl}_m{m:g}_T{T:g}"
        Dp, Dz = run(f"{tagd}_s{s:g}_dry", dict(kd, sag=s), a, T, None), run(f"{tagd}_s0_dry", dict(kd, sag=0), a, T, None)
        db = []; engv = []
        for e in sorted(es, key=lambda e: e["ch"]):
            ch = e["ch"] - 1; ia, ib = int(round(e["window"][0] * 100)), int(round(e["window"][1] * 100))
            Lf, Ld, Lf0, Ld0 = mom(Fp[ch]), mom(Dp[ch]), mom(Fz[ch]), mom(Dz[ch])
            db.append(float(np.mean((Lf - Ld)[ia:ib]) - np.mean((Lf0 - Ld0)[ia:ib]))); engv.append(e["db"])
        out.append({"at": {"sag": s, "master": m}, "level": lvl, "db": [round(v, 2) for v in db], "engine": [round(v, 2) for v in engv], "window": es[0]["window"], "hold": T})
        print(f"{row} sag {s:g} master {m:g} {lvl}: netlist {db}, engine {engv}, diff {[round(e_ - n_, 2) for e_, n_ in zip(engv, db)]}", flush=True)
        json.dump({"row": row, "points": out}, open(f"{W}/netlist_{ctx.replace(' ', '')}.json", "w"), indent=1)
