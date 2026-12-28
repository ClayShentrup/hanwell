"""DRAFT verify case (not committed): the block's verify.py, unchanged, with detector("rickhouse") replaced by the draft (the zener in
the 2.2M and the mains-loss dump), its sense mns held at the amp's in-service level (default -34 V, sense "neg"), so checks 5 and 6
(switching, the DC trip, both polarities, beta 242.6 / 100 / 300) answer whether the draft moves them.
python verify_mainsloss.py [mns=-34] [sense=neg] <verify.py's own arguments, topology=rickhouse>
SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); BLOCK = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, BLOCK)
import speaker_switch as sw, mainsloss as ML
kv = [a for a in sys.argv[1:] if a.split("=")[0] in ("mns", "sense")]
opt = dict(a.split("=", 1) for a in kv); MNS = float(opt.get("mns", -34.0)); SENSE = opt.get("sense", "neg")
_orig = sw.detector
def detector(topology="rickhouse", **kw):
    if topology != "rickhouse": return _orig(topology, **kw)
    dk = {k: v for k, v in kw.items() if k in sw.RICKHOUSE}; mk = {k: v for k, v in kw.items() if k in ML.MAINS}
    return ML.zener_in_rb(_orig("rickhouse", **dk), mk.get("dz", ML.MAINS["dz"])) + ML.mains_dump(SENSE, **mk) + f"VMNS mns 0 {MNS:g}\n"
sw.detector = detector
sys.argv = [os.path.join(BLOCK, "verify.py")] + [a for a in sys.argv[1:] if a not in kv]
src = open(sys.argv[0]).read()
_rn = '"rickhouse": ["pdf", "pdl", "pdb"]'; assert src.count(_rn) == 1   # the draft's own nodes start from the rest state too
src = src.replace(_rn, '"rickhouse": ["pdf", "pdl", "pdb", "pdz", "pmab", "pmac"]')
exec(compile(src, sys.argv[0], "exec"), {"__name__": "__main__", "__file__": sys.argv[0]})
