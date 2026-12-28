"""(1.4) knob_jumps.netlist_ref: the reference a knob jump's click is judged against (tests/sanity/hanwell.json knob_jumps.netlist_ref).
Feedback 10 -> 0 at clean M9.5 on the knob_jumps low E2 note, judged by the suite's own functions (amp_sanity: walk_hf_clicks,
click_nmr, walk_steady_bound, walk_click_problems) on two renderers: the engine (BIN, the pinned CLI, through amp_sanity.Amp) and the
netlist (hardware/netlist.py in ngspice, the whole circuit, the Feedback pot's two halves moving as the plug-in's 30 ms glide moves the
knob; its speaker voltage through the engine's own Speaker out, downsampler and output gain: nlpost). Input offsets as factors.
OUT: the result file (default knob_jump_ref.json). BIN: the CLI to judge beside it. W workers (<= 3), run at nice 19."""
import sys, os, json, subprocess, tempfile, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(f"{HERE}/../.."); SR = 48000; OS = 8; FSI = SR * OS; T0 = 1.5; GLIDE = 0.03; TSIM = 3.3
sys.path.insert(0, f"{REPO}/tools"); sys.path.insert(0, f"{REPO}/hardware")
import amp_sanity as A, netlist
spec = json.load(open(f"{REPO}/tests/sanity/hanwell.json"))
potF = lambda x: netlist.pot_l(x)   # (1.4) the Feedback pot: a plain 100k L module
NLPOST = os.path.join(tempfile.gettempdir(), f"hanwell_nlpost_{os.getpid()}")
NAME = {"clip": "jubilee"}   # spec knob -> netlist.cir knob

class NetAmp(A.Amp):
    """the netlist as a renderer (feedback moves only; the rest still)"""
    def render(self, x, knobs, cab=True, sr=SR, tail=0.0, keep_channels=False, guard_allow=False):
        assert sr == SR and tail == 0
        kv = dict(a.split("=", 1) for a in self.args(knobs, cab)); mv = {k: float(v) for k, v in kv.items() if "@" in k}
        assert all(k.startswith("feedback@") for k in mv), mv
        k = {NAME.get(n, n): float(v) for n, v in kv.items() if "@" not in n and n not in ("echo", "reverb", "cabmode")}
        cabmode = int(float(kv.get("cabmode", 2))); assert float(kv.get("echo", 0)) == 0 and float(kv.get("reverb", 0)) == 0
        d = tempfile.mkdtemp(prefix="jumpref_"); n = min(len(x), int(TSIM * SR))
        u = resample_poly(np.asarray(x[:n], float) * 1.6, OS, 1)   # (the input volts, 1.6 V full scale as the CLI's default; band-limited to the oversampled rate)
        # (1.4, the dead-run rule) XSPICE filesource wraps to its first row once time passes its last: the table runs two samples
        # past tstop (n / SR), holding the last value (until now it ended at n / SR - 1 / FSI and the source stepped back to x[0]
        # in the last oversampled step, after the last sample this tool reads)
        u = np.r_[u, u[-1], u[-1]]
        np.savetxt(f"{d}/in.txt", np.c_[np.arange(len(u)) / FSI, u], fmt="%.10e")
        net = netlist.cir(k, "DC 0", f".tran {1 / FSI!r} {n / SR!r} 0 {1 / FSI!r}", ["v(spk)"], save=["v(spk)"]); out = []
        for L in net.split("\n"):
            if L.startswith("VIN "):
                out += ["A_IN %v([in]) srcin", f'.model srcin filesource (file="{d}/in.txt" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)']
                if mv:   # the pot's divider fraction against time: the knob glided linearly over GLIDE from each move (one move here)
                    (key, f1), = mv.items(); t1 = float(key.split("@")[1]); f0 = k["feedback"]
                    tt = np.r_[0, t1, t1 + np.linspace(0, GLIDE, 121)[1:], n / SR]; kn = np.r_[f0, f0, f0 + (f1 - f0) * np.linspace(0, 1, 121)[1:], f1]
                    out.append("VFA fa 0 PWL(" + " ".join(f"{a:.10g} {float(potF(b / 10)):.10g}" for a, b in zip(tt, kn)) + ")")
                continue
            if mv and (L.startswith("RFP1") or L.startswith("RFP2")):
                nm, a_, b_ = L.split()[:3]; R = netlist.D["R_FBPOT"]
                ex = f"({R}*(1-V(fa))+1)" if nm.startswith("RFP1") else f"({R}*V(fa)+1)"
                out.append(f"B{nm} {a_} {b_} I=V({a_},{b_})/{ex}" if b_ != "0" else f"B{nm} {a_} 0 I=V({a_})/{ex}"); continue
            out.append(L)
        r = netlist.run("\n".join(out), timeout=36000)
        # (1.4, the dead-run rule) a run counts only if it reached tstop and is not constant
        if r[-1, 0] < (n / SR) * (1 - 1e-9) or np.ptp(r[:, 1]) == 0: raise RuntimeError(f"netlist run dead: reached {r[-1, 0]:.6g} of {n / SR:.6g} s, ptp {np.ptp(r[:, 1]):.3g}")
        v = np.interp(np.arange(n * OS) / FSI, r[:, 0], r[:, 1]); v.tofile(f"{d}/spk.f64")
        subprocess.run([NLPOST, f"{d}/spk.f64", f"{d}/out.f64", str(cabmode)], check=True, capture_output=True)
        o = np.fromfile(f"{d}/out.f64"); dUp, y = o[0], o[1:]
        # the input upsampler's group delay (the engine's speaker lags its input by it): a fractional delay, by FFT on a padded copy
        m = 1 << int(np.ceil(np.log2(len(y) + 4096))); Y = np.fft.rfft(y, m); y = np.fft.irfft(Y * np.exp(-2j * np.pi * np.fft.rfftfreq(m) * dUp), m)[:len(y)]
        for f in os.listdir(d): os.remove(os.path.join(d, f))
        os.rmdir(d)
        y = np.concatenate([y, np.zeros(len(x) - len(y))])
        return np.stack([y, y], 1) if keep_channels else y

def judge(amp, x, base, mv):
    y = amp.render(x, dict(base, **mv), sr=SR, keep_channels=True)[:, 0]
    st = A.walk_steady_bound(amp, x, SR, base, {"feedback": mv["feedback"], "feedback@0.0": mv["feedback"], f"feedback@{T0}": mv[f"feedback@{T0}"]}, 0)
    notes = []; probs = A.walk_click_problems(y, y, SR, None, {f"feedback@{T0}": mv[f"feedback@{T0}"]}, steady=st, notes=notes)
    mg = A.LIMITS["walk_hf_steady_margin_db"]; cands = []
    for c in A.walk_hf_clicks(y, SR, floor=-300.0):
        if c[0] < T0 - 0.005: continue
        nmr, fc = A.click_nmr(y, SR, c[0]); bd, desc = st(c[0], "default"); cands.append(dict(t_s=round(c[0], 4), up_db=round(c[1], 2), level_db=round(c[2], 2), hf_db=round(c[3], 2), nmr_db=round(nmr, 2), band_hz=round(fc), over_steady_db=round(c[3] - bd, 2), steady=desc))
    over = [c for c in cands if c["over_steady_db"] > mg]
    best = max(over, key=lambda c: c["nmr_db"]) if over else None
    return dict(nmr_db=best["nmr_db"] if best else None, t_s=best["t_s"] if best else None, level_db=best["level_db"] if best else None,
                over_steady_db=best["over_steady_db"] if best else None, verdict="FAIL" if probs else "PASS", problems=probs, candidates=sorted(cands, key=lambda c: -c["nmr_db"])[:6])

if __name__ == "__main__":
    subprocess.run(["c++", "-std=c++20", "-O2", f"-I{REPO}/extern/rootstock/include", f"-I{REPO}/source", f"{HERE}/nlpost.cpp", "-o", NLPOST], check=True)
    stim = dict(A.jump_stimuli(SR, ("low E2 note",)))["low E2 note"]
    ctx = dict(next(c["knobs"] for c in spec["contexts"] if c["name"] == "clean M9.5")); base = dict(ctx, **{f: 0 for f in spec.get("fx_knobs", [])})
    mv = {"feedback": 10, f"feedback@{T0}": 0}
    offs = [float(s) for s in os.environ.get("OFFS", "0.98,0.99,0.994,0.997,1,1.003,1.006,1.01,1.02").split(",")]
    which = os.environ.get("WHICH", "engine,netlist").split(",")
    amps = {"engine": A.Amp(spec, cli=os.environ["BIN"]), "netlist": NetAmp(spec)}
    jobs = [(w, o) for o in offs for w in which]
    def run(j):
        w, o = j; r = judge(amps[w], stim * o, base, mv); print(w, o, r["verdict"], r["nmr_db"], r["t_s"], flush=True); return j, r
    with ThreadPoolExecutor(int(os.environ.get("W", 3))) as ex: res = list(ex.map(run, jobs))
    out = {"stimulus": "knob_jumps 'low E2 note' (amp_sanity.jump_stimuli), x the offset", "context": "clean M9.5", "move": "feedback 10 -> 0 at 1.5 s",
           "bin": os.environ["BIN"], "results": {f"{w} {o:g}": r for (w, o), r in res}}
    json.dump(out, open(os.environ.get("OUT", "knob_jump_ref.json"), "w"), indent=1); print("done")
