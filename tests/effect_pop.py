"""python effect_pop.py BINARY RECORDING [MINUTES=10]: effect_pop_test on a recording (tests/reference/signals/the-puzzle-remains-lead.flac); 1 minute in the quick tier, 10 before a release."""
import subprocess, sys, numpy as np, soundfile as sf
x, r = sf.read(sys.argv[2]); assert r == 48000 and x.ndim == 1
sys.exit(subprocess.run([sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else "10"], input=x.astype(np.float32).tobytes()).returncode)
