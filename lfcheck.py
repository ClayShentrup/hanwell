"""(2026-12-16) the drain feeds' low-frequency side: (1) the response at the speaker 0.05-20 Hz with the LM317 as a source of its load
regulation's worst resistance (TI SLVS044X: 0.5 % of VOUT over 10 mA-1.5 A at 25 C: 0.10 ohm) shared by every stage, with the feeds
and straight from the rail (HW_NODF): peaking there would be the stages talking to each other through the rail; (2) power-on: the
rail ramped 0 -> 30 V in 50 ms (every capacitor from zero), each feed, drain and source against its final value at the un-mute
(3.11 s after power-on) and when each settles inside 10 mV.
python lfcheck.py ac|on SETTING..   (SETTING as gain=10,master=5,jubilee=10)"""
import os, re, sys, numpy as np
sys.path.insert(0, os.path.expanduser("~/hanwell-work/integA/hw")); import netlist as N
mode = sys.argv[1]; sets = sys.argv[2:]
def deck(k, src, an, probes, save=None):
    t = N.cir(k, src, an, probes, save=save)
    return re.sub(r"(?m)^VPRE vpre 0 (\S+)$", lambda m: f"VPRE vpre0 0 {m.group(1)}\nRZO vpre0 vpre 0.1", t)
for spec in sets:
    k = dict(N.DEFAULTS, **{a.split("=")[0]: float(a.split("=")[1]) for a in spec.split(",")})
    if mode == "ac":
        R = {}
        for var in ("df", "nodf"):
            if var == "nodf": os.environ["HW_NODF"] = "1"
            else: os.environ.pop("HW_NODF", None)
            d = N.run(deck(k, "DC 0 AC 1", ".ac dec 40 0.05 1000", ["vm(spk)"]), timeout=900); print(f"{spec} {var}: op {N.run.last['op']}", flush=True); R[var] = (d[:, 0], 20 * np.log10(d[:, 1]))
        f, a = R["df"]; _, b = R["nodf"]; ref = np.interp(20, f, a); refb = np.interp(20, f, b)
        print(f"{spec}: response re 20 Hz, feeds / straight from the rail: " + "; ".join(f"{x:g} Hz {np.interp(x, f, a) - ref:+.2f} / {np.interp(x, f, b) - refb:+.2f}" for x in (0.1, 0.3, 1, 2, 5, 10))
              + f"; peak above the 20 Hz level (0.05-20 Hz): {max(a[f <= 20] - ref):+.3f} / {max(b[f <= 20] - refb):+.3f} dB; feeds against straight at 1 kHz {np.interp(1000, f, a) - np.interp(1000, f, b):+.4f} dB", flush=True)
    else:
        os.environ.pop("HW_NODF", None)
        if mode == "onnodf": os.environ["HW_NODF"] = "1"   # (the same power-on straight from the rail: what the feeds add)
        nodes = ["vpre"] + ([] if mode == "onnodf" else ["vdf1", "vdf2", "vdf3", "vdf4"]) + [ "d1", "s1", "d2", "s2", "d3", "s3", "s4"]
        t = deck(k, "DC 0", ".tran 1m 4 uic", [f"v({n})" for n in nodes], save=[f"v({n})" for n in nodes])
        t = re.sub(r"(?m)^VPRE vpre0 0 (\S+)$", lambda m: f"VPRE vpre0 0 PWL(0 0 50m {m.group(1)})", t)
        # (2026-12-16, the settled-start guard) the converged .op of the powered deck (the rail at 30 V) is the reference; the run starts
        # from zero by design (uic), and the check at the un-mute (3.11 s, 10 mV) on every slow node is the measurement, so it is run with
        # check=False and its verdict printed
        slow = nodes[1:5] + [n for n in ("vb", "KMc", "KEc", "KPc", "cg", "vj", "vemu", "bp", "bn", "dp", "dn") if re.search(r"(?m)\s" + n + r"(\s|$)", t)]
        ref = N.op_ref(deck(k, "DC 0", ".tran 1m 4", ["v(spk)"]), nodes + slow[4:])
        d = N.run(t, timeout=3600, settle=dict(t0=3.11, tol=0.01, ref={n: ref[n] for n in slow}), check=False); T = d[:, 0]
        print(f"{spec} power-on guard: op {N.run.last['op']} (reference .op {N.op_ref.last}); {N.run.last['settle']}" + ("; " + "; ".join(N.run.last["bad"]) if N.run.last["bad"] else "; every slow node inside 10 mV at the un-mute"), flush=True)
        for n in slow[4:]: print(f"{spec} power-on {n:5s}: converged {ref[n]:8.3f} V", flush=True)
        for i, n in enumerate(nodes):
            v = d[:, 1 + 2 * i] if d.shape[1] >= 2 * len(nodes) else d[:, 1 + i]; fin = v[-1]; cv = ref[n]
            out = np.where(np.abs(v - fin) > 0.01)[0]; ts = T[out[-1]] if len(out) else 0.0
            print(f"{spec} power-on {n:5s}: final {fin:7.3f} V (converged .op {cv:7.3f}); at 3.11 s {np.interp(3.11, T, v) - fin:+.4f} V off; inside 10 mV from {ts:.2f} s", flush=True)
