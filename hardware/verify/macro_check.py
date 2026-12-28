"""macro_check.py (Hanwell 1.4, 2026-12-16; fast tier, exit 1 on any FAIL): the family checker (macro_supply.py, UH-20's, copied by
hash) on Hanwell's op-amp cards as the netlist instances them (design.py OP_<part> + OP_TABLES; the LM3886 as an op-amp with LM_*),
against the family macro (opamp_macro.lib), with --ref: the old macro (spice/lm3886.lib's OPAMP, read only, written to a temporary
library with the new table parameters declared and unused) for the powered equivalence (2 mV).   python verify/macro_check.py"""
import os, re, sys, json, subprocess, tempfile
V = os.path.dirname(os.path.abspath(__file__)); H = os.path.dirname(V)
sys.path.insert(0, H)
import design, netlist as N
D = design.D
inst = {}
for part in ("OPA2134", "OPA2140", "OPA1612"):
    inst[part] = ["opamp", "X1 {p} {n} {o} {vp} {vn} OPAMP " + " ".join(f"{k}={float(v)!r}" for k, v in zip(N.OP_PARAMS, D[f"OP_{part}"]))
                  + " " + design.op_table_params(part)]
inst["LM3886"] = ["opamp", "X1 {p} {n} {o} {vp} {vn} OPAMP " + " ".join(f"{k}={float(D['LM_' + k.upper()])!r}" for k in N.OP_PARAMS)
                  + " " + design.op_table_params("LM3886")]
d = tempfile.mkdtemp(prefix="hw_macro_check_")
json.dump(inst, open(f"{d}/inst.json", "w"), indent=1)
old = open(os.path.join(H, "spice", "lm3886.lib")).read()
extra = " ".join([f"gt{i}=0" for i in range(1, 7)] + [f"gf{i}=0" for i in range(1, 7)] + [f"qt{i}=0" for i in range(1, 8)] + [f"qf{i}=0" for i in range(1, 8)])
old = re.sub(r"^(\.subckt OPAMP .*)$", lambda m: m.group(1) + " " + extra, old, count=1, flags=re.M)
open(f"{d}/old_ref.lib", "w").write(old)
r = subprocess.run([sys.executable, os.path.join(V, "macro_supply.py"), "--lib", os.path.join(H, "opamp_macro.lib"), "--inst", f"{d}/inst.json",
                    "--parts", ",".join(inst), "--ref", f"{d}/old_ref.lib", "--table", os.path.join(V, "iq_vs_supply.txt")])
sys.exit(r.returncode)
