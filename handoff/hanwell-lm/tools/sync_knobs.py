"""sync_knobs.py [--cli build/hanwell_cli]: writes the engine's defaults, factory presets and (1.4) 1.3 knob map (hanwell_cli --defaults /
--presets / --map131, from source/dsp/Hanwell.h and source/Presets.h) into docs/play/amp.js (each param's def, the presets list) and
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
mp = json.loads(subprocess.run([cli, "--map131"], capture_output=True, text=True, check=True).stdout)   # (1.4) the 1.3 -> 1.4 knob map
s = re.sub(r"const MIGRATE131 = \{.*?\};\n", lambda m: "const MIGRATE131 = {\n" + ",\n".join(f"  {k}: [{', '.join(f'{x:.6g}' for x in v)}]" for k, v in mp.items()) + ",\n};\n", s, count=1, flags=re.S)
lines = ",\n".join("    { name: '%s', values: { %s } }" % (q["name"].replace("'", "\\'"), ", ".join(f"{k}: {g(v)}" for k, v in q["knobs"].items())) for q in pr)
s = re.sub(r"(  presets: \[\n)(.*?)(\n  \],)", lambda m: m.group(1) + lines + m.group(3), s, flags=re.S)
if s != s0: changed.append("docs/play/amp.js")
if "--check" not in sys.argv: open(p, "w").write(s)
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
