"""Writes tests/golden/spice_ac.txt: the whole circuit's small-signal response (guitar jack to speaker, dB) from ngspice
at a few settings, which the test suite holds the plug-in to (0.5 dB). Rerun when the circuit changes on purpose."""
import numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netlist
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tests", "golden", "spice_ac.txt")
SETS = [dict(gain=2, master=3, feedback=5, presence=5, treble=6, middle=5, bass=5, jubilee=0, sag=2, bright=0),
        dict(gain=5, master=5, feedback=0, presence=5, treble=8, middle=3, bass=7, jubilee=0, sag=2, bright=1),
        dict(gain=8, master=3, feedback=10, presence=10, treble=4, middle=7, bass=4, jubilee=0, sag=2, bright=0),
        dict(gain=4, master=8, feedback=3, presence=0, treble=6, middle=6, bass=5, jubilee=6, sag=2, bright=0)]
FR = [60, 150, 400, 1000, 2500, 6000, 10000]
lines = ["# gain master feedback presence treble middle bass clip sag bright  freq_Hz  speaker_dB_re_input (ngspice .ac)"]
for k in SETS:
    a = netlist.run(netlist.cir(k, "DC 0 AC 1", ".ac dec 40 20 20000", ["vdb(spk)"]))
    for f in FR:
        lines.append(" ".join(str(k[x]) for x in ("gain", "master", "feedback", "presence", "treble", "middle", "bass", "jubilee", "sag")) + f" {k['bright']} {f} {np.interp(f, a[:, 0], a[:, 1]):.4f}")
open(OUT, "w").write("\n".join(lines) + "\n"); print("wrote", OUT, len(lines) - 1, "rows")
