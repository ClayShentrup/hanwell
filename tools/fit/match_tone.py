"""Second stage of match.py: with Gain/Master fixed from the first run, find the tone knobs closest to a capture."""
import sys, json, itertools, numpy as np
src = open(__file__.replace("match_tone.py", "match.py")).read().split("tag = sys.argv[1]")[0]
exec(src)
tag = sys.argv[1]; mj = json.load(open(f"{W}/match_{tag}.json")); g, m = mj["gain"], mj["master"]
RS = ref_spec(tag); bt = None
for tr, mi, ba, pr in itertools.product([3, 4, 5, 6, 7], [4, 5, 6, 7], [4, 5, 6], [3, 5, 7]):
    a = [f"gain={g}", f"master={m}", "feedback=5", "sag=3", f"treble={tr}", f"middle={mi}", f"bass={ba}", f"presence={pr}"]
    e = hw_spec(a) - RS; w = (fc > 70) & (fc < 9000); r = np.sqrt(np.mean((e[w] - e[w].mean()) ** 2))
    if bt is None or r < bt[0]: bt = (r, tr, mi, ba, pr)
r, tr, mi, ba, pr = bt
print(f"{tag}: gain {g} master {m} treble {tr} middle {mi} bass {ba} presence {pr} -> spectrum rms {r:.2f} dB")
mj.update({"treble": tr, "middle": mi, "bass": ba, "presence": pr, "spec_rms": r}); json.dump(mj, open(f"{W}/match_{tag}.json", "w"))
