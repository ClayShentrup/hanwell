"""(2026-12-15) the integrated option A (cli_A: netlist-form engine) against the OPTA2 scratch model (cli_opt3_t1 HW_OPTA2=1 HW_RSER=15000)
and the 1.4 tree (itemise b_WT), on the onset stimulus: R and level per setting; one render at a time, one thread"""
import os, sys, subprocess, numpy as np, soundfile as sf
sys.path.insert(0, os.path.expanduser("~/hanwell-lm/tools")); import perceptual as PM
W = os.path.expanduser("~/hanwell-work/integA"); O = f"{W}/chk"
ST = os.path.expanduser("~/hanwell/work/onset/onset_stimulus.wav")
C = {"A": (f"{W}/cli_A", {}), "OPTA2": (os.path.expanduser("~/hanwell-work/block/cli_opt3_t1"), {"HW_OPTA2": "1", "HW_RSER": "15000", "HW_THREADS": "1"}),
     "1.4": (os.path.expanduser("~/hanwell-work/itemise/b_WT/cli"), {})}
SETS = {"clay": "gain=9.5 clip=4.7 sag=2.8 master=4.3 bright=1 bass=8.5 middle=6.8 treble=7.5 presence=6.0 feedback=6.6 from131=1",
        "g10m2c0": "gain=10 master=2 sag=0 clip=0", "g10m2c5": "gain=10 master=2 sag=0 clip=5", "g7c0": "gain=7 clip=0",
        "defaults": "", "g4c5": "gain=4 clip=5", "g10m10c10": "gain=10 master=10 clip=10 sag=10"}
def r(c, s):
    f = f"{O}/{c}_{s}.wav"
    if not os.path.exists(f):
        cli, env = C[c]; subprocess.run(["nice", "-n", "10", cli, ST, f] + SETS[s].split(), check=True, capture_output=True, env=dict(os.environ, **env))
    y, _ = sf.read(f); return y.mean(1)
lv = lambda a, b: 10 * np.log10(np.mean(b ** 2) / np.mean(a ** 2))
for s in SETS:
    y = {c: r(c, s) for c in C}
    print(f"{s:10s} A vs OPTA2: R {PM.difference_R(y['OPTA2'], y['A']):.4f} {lv(y['OPTA2'], y['A']):+.3f} dB | A vs 1.4: R {PM.difference_R(y['1.4'], y['A']):.4f} {lv(y['1.4'], y['A']):+.3f} dB", flush=True)
