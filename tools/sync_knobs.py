"""sync_knobs.py [--cli build/hanwell_cli]: writes the engine's defaults, factory presets and 1.3 knob map (hanwell_cli --defaults /
--presets, from source/dsp/Hanwell.h and source/Presets.h) into docs/play/amp.js (each param's def, the presets list) and
tools/reference_check.py (DEFAULTS and the "preset ..." settings), so the browser player and the reference set never drift
from the plug-in. --check only reports whether they match. SPDX-License-Identifier: AGPL-3.0-or-later"""
import json, re, subprocess, sys, os
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cli = sys.argv[sys.argv.index("--cli") + 1] if "--cli" in sys.argv else f"{H}/build/hanwell_cli"
d = json.loads(subprocess.run([cli, "--defaults"], capture_output=True, text=True, check=True).stdout)
pr = json.loads(subprocess.run([cli, "--presets"], capture_output=True, text=True, check=True).stdout)
def g(v): return f"{v:g}"
changed = []
# amp.js
p = f"{H}/docs/play/amp.js"; s0 = s = open(p).read()
for k, v in d.items():
    key = {"trim": "output"}.get(k, k)
    s = re.sub(r"(\{ key: '%s',[^\n]*?def: )[-0-9.]+" % key, lambda m: m.group(1) + g(v), s)
lines = ",\n".join("    { name: '%s', values: { %s } }" % (q["name"].replace("'", "\\'"), ", ".join(f"{k}: {g(v)}" for k, v in q["knobs"].items())) for q in pr)
s = re.sub(r"(  presets: \[\n)(.*?)(\n  \],)", lambda m: m.group(1) + lines + m.group(3), s, flags=re.S)
if s != s0: changed.append("docs/play/amp.js")
if "--check" not in sys.argv: open(p, "w").write(s)
# from131.js: a link shared from the 1.3 page, in today's knob numbers (source/dsp/HanwellMigrate.h session131, the same tables)
m = json.loads(subprocess.run([cli, "--map131"], capture_output=True, text=True, check=True).stdout)
src = open(f"{H}/source/dsp/HanwellClipMap.h").read()
def table(name):
    body = re.search(rf"\b{name}\[[^=]*\] = \{{(.*?)\}};", src, re.S).group(1)
    rows = re.findall(r"\{([^{}]*)\}", body) or [body]; f = lambda r: [float(x) for x in re.sub(r"//[^\n]*", "", r).replace("\n", " ").split(",") if x.strip()]
    return [f(r) for r in rows] if len(rows) > 1 else f(rows[0])
T = {k: table(k) for k in ("kMapGain", "kMapClip", "kMapPos", "kMapOld", "kMapNew")}
num = lambda v: "[" + ",".join(num(x) if isinstance(x, list) else f"{x:g}" for x in v) + "]"
js = """// written by tools/sync_knobs.py from source/dsp/HanwellMigrate.h's tables; do not edit by hand.
// upgrade(q): the settings of a link made on the page before 1.4 (key: number; a knob it doesn't name was at 1.3's default),
// as the plug-in opens a 1.3 session: the pot knobs at their old positions, Clip at the position that sounds nearest, and the
// loudness that is left over in Output. SPDX-License-Identifier: AGPL-3.0-or-later
const OLD = { gain: 6, clip: 0, bass: 7.7, middle: 8.3, treble: 7.5, presence: 4.6, master: 4.3, sag: 0.5, feedback: 5.6, output: 0 };
const KNOBS = {
""" + ",\n".join(f"  {k}: {num([round(x, 4) for x in v])}" for k, v in m.items()) + """
};
const GAIN = %s, CLIP = %s;
const POS = %s;
const LOUD_OLD = %s;
const LOUD_NEW = %s;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const near = (x, v) => x.reduce((b, a, i) => (Math.abs(a - v) < Math.abs(x[b] - v) ? i : b), 0);
const cell = (x, v) => { let i = 0; while (i < x.length - 2 && v > x[i + 1]) i++; return [i, clamp((v - x[i]) / (x[i + 1] - x[i]), 0, 1)]; };
export function upgrade(q) {
  const old = { ...OLD, ...q }, r = { ...q };
  for (const k of Object.keys(KNOBS)) { const t = clamp(old[k], 0, 10) * 10, i = Math.min(99, Math.floor(t)); r[k] = KNOBS[k][i] + (t - i) * (KNOBS[k][i + 1] - KNOBS[k][i]); }
  const g = clamp(old.gain, 0, 10), c = clamp(old.clip, 0, 10), pos = POS[near(GAIN, g)][near(CLIP, c)], [i, u] = cell(GAIN, g), [j, w] = cell(CLIP, c);
  const d = n => LOUD_OLD[n][j] + w * (LOUD_OLD[n][j + 1] - LOUD_OLD[n][j]) - LOUD_NEW[n][pos];
  r.clip = pos; r.output = clamp(old.output + d(i) + u * (d(i + 1) - d(i)), -24, 12);
  return r;
}
""" % tuple(num(T[k]) for k in ("kMapGain", "kMapClip", "kMapPos", "kMapOld", "kMapNew"))
p = f"{H}/docs/play/from131.js"; s0 = open(p).read() if os.path.exists(p) else ""
if js != s0:
    changed.append("docs/play/from131.js")
    if "--check" not in sys.argv: open(p, "w").write(js)
# reference_check.py
p = f"{H}/tools/reference_check.py"; s0 = s = open(p).read()
dd = {k: (int(v) if k == "bright" else v) for k, v in d.items()}
s = re.sub(r"DEFAULTS = \{.*?\}\n", "DEFAULTS = {" + ", ".join(f'"{k}": {g(v)}' for k, v in dd.items()) + "}\n", s, count=1, flags=re.S)
s = re.sub(r'    "preset [^\n]*\n', "", s)
s = re.sub(r"    # the presets \(source/[^\n]*\n", lambda m: "    # the presets (source/Presets.h, written by tools/sync_knobs.py)\n" + "".join(
    f'    "preset {q["name"]}": {{' + ", ".join(f'"{"clip" if k == "jubilee" else k}": {g(v)}' for k, v in q["knobs"].items()) + "},\n" for q in pr), s, count=1)
if s != s0: changed.append("tools/reference_check.py")
if "--check" not in sys.argv: open(p, "w").write(s)
print(("differ from the engine: " + ", ".join(changed)) if changed else "amp.js and reference_check.py match the engine")
sys.exit(1 if changed and "--check" in sys.argv else 0)
