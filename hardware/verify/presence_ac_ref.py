"""Presence netlist band shapes for the suite's monotone check (2026-12-09): ngspice .ac of the speaker
volts (hardware/netlist.py with hardware/design.py's TAPER_PRES) at the quarters' knob values 0 / 2.5 / 5 / 7.5 / 10, at each
quarters context with Presence's quarter_overlay (Feedback 7.16), over the suite's third-octave band centres (60 Hz - 10 kHz):
each band the mean of |H|^2 over 1/3 octave (dB), and that less the bands' mean (the plain level-normalised shape).
The cab is not in the netlist; it is linear and the same at every Presence setting, so it cancels in any difference between them.
  python presence_ac_ref.py OUT.json"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); import netlist
sp = json.load(open(os.path.join(HERE, "..", "..", "tests", "sanity", "hanwell.json"))); B = dict(sp["base"]); B["jubilee"] = B.pop("clip")
ov = sp["quarter_overlay"]["presence"]; cs = 1000 * 2 ** (np.arange(-14, 10) / 3); cs = cs[(cs >= 60) & (cs <= 10000)]
out = {"bands_hz": [round(c, 2) for c in cs], "contexts": {}}
for c in sp["contexts"]:
    rows = {}
    for v in (0, 2.5, 5, 7.5, 10):
        k = dict(B, **c["knobs"], **ov, presence=v)
        a = netlist.run(netlist.cir(k, "DC 0 AC 1", ".ac dec 200 20 24000", ["vdb(spk)"]))
        f, L = a[:, 0], a[:, 1]; P = 10 ** (L / 10)
        b = np.array([10 * np.log10(P[(f >= x / 2 ** (1 / 6)) & (f < x * 2 ** (1 / 6))].mean()) for x in cs])
        rows[f"{v:g}"] = {"band_db": [round(float(x), 3) for x in b], "shape_db": [round(float(x), 3) for x in b - b.mean()]}
    out["contexts"][c["name"]] = rows; print(c["name"], "done", flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
