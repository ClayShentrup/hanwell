"""The LM3886's standing DC at the speaker with its offset and bias at the sheet's maxima, and the build trimmer that takes it out (design.py OFS_*). Operating points only.   python verify/offset_trim.py
  range  the trimmer's ends pass zero by a quarter of the worst offset at least, and still by a tenth with the trimmer 20 % low and the +-15 V 4 % low; it can be set to 0.5 mV
  sum    what may stand there later, all in one sign, at most ALLOW: the setting (0.5 mV), a regulator by 2 %, the wiper by 0.5 % of its travel, the resistors by 100 ppm/K, leakage at 70 C, and the
         chip's own drift. The sheet gives no drift, so the builder reads it: warm less cold at most READ, taken as SPAN_READ of the DIE's temperature, and scaled to SPAN, the most the die goes either
         way from the set point. Both spans are ESTIMATES, to be confirmed on the first build.
  ALLOW  the DC that makes 7.5 mV (band-passed, 20 Hz to 20 kHz, as the click bar of 8.67 mV is read) when the speaker switch opens in 3 ms or more into an EVM12L Classic, whose strong motor kicks most:
         3.15 mV per mV standing. This amp has nothing but the speaker behind the switch (a resistor there would lower it)."""
import os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); import netlist as N; D = N.D; bad = 0; ALLOW, READ, SPAN_READ, SPAN = 2.38, 0.7, 35.0, 50.0   # mV, mV, C, C
def dc(edit=None, **k):
    t = N.seeded(N.cir(dict(N.DEFAULTS, **k), "DC 0", ".op", ["v(spk)"])); t = re.sub(r"(?mi)^\.(tran|save|op).*$", "", t[:t.index(".control")]); t = edit(t) if edit else t
    f = tempfile.mkdtemp() + "/c.cir"; open(f, "w").write(t + ".control\nop\nprint v(po) v(sk) v(vop)\n.endc\n.end\n"); o = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, timeout=300); st = N._NG.op_status(o.stdout + o.stderr)
    v = {a: float(b) for a, b in re.findall(r"(?m)^v\((\w+)\) = (\S+)", o.stdout)}; assert len(v) == 3 and "fallback" not in st, (st, v); return 1e3 * (v["po"] - v["sk"])
def pots(f):   # trimmer element low by f
    return lambda t: re.sub(r"(?m)^(ROT[PN]\S* \S+ \S+) (\S+)$", lambda m: f"{m[1]} {float(m[2]) * f}", t)
def check(ok, s): global bad; bad += not ok; print(("  ok    " if ok else "  FAIL  ") + s, flush=True)
print(f"  no offset, wiper at the middle: {dc():+.3f} mV")
for s in ("+max", "-max"):
    y = dc(lm_ofs=s); sg = 1 if y > 0 else -1; far = 0.0 if sg * (dc(lm_ofs=s, ofs_trim=0.0) - y) < 0 else 1.0
    e = dc(lm_ofs=s, ofs_trim=far); lo = dc(pots(0.8), lm_ofs=s, ofs_trim=far); rng = y - lo; lr = y - 0.96 * rng
    check(-sg * e >= 0.25 * abs(y), f"offset {s}: untrimmed {y:+.2f} mV, trimmer's far end {e:+.2f} mV, past zero by {-sg * e / abs(y):.2f} of it (0.25)"); check(-sg * lr >= 0.1 * abs(y), f"   trimmer 20 % low and +-15 V 4 % low too: {lr:+.2f} mV, still past zero by {-sg * lr / abs(y):.2f} (0.1)")
    m = dc(lm_ofs=s, ofs_trim=abs(far - 0.4)); a, b = (abs(far - 0.4), m), (far, e); w = a[0] + (0 - a[1]) * (b[0] - a[0]) / (b[1] - a[1]); z = dc(lm_ofs=s, ofs_trim=w); check(abs(z) <= 0.5, f"   set at wiper {w:.3f}: {z:+.3f} mV (0.5); one turn of 25 moves {abs(b[1] - a[1]) / abs(b[0] - a[0]) / 25:.2f} mV")
    reg = 0.02 * abs(y); wip = abs(dc(lm_ofs=s, ofs_trim=w + .005) - z); lk = abs(dc(lm_ofs=s, ofs_trim=w, leak="70C") - z)
    q = dict(set=0.5, chip=READ * SPAN / SPAN_READ, regulator=reg, wiper=wip, resistors=abs(y) * 1e-4 * SPAN, leakage=lk); check(sum(q.values()) <= ALLOW, f"   later, all in one sign: {sum(q.values()):.2f} mV ({ALLOW}): " + ", ".join(f"{a} {v:.2f}" for a, v in q.items()))
est = lambda vos, ios: 1e3 * (vos / 313.15 + ios * D["LM_RF"] * 0.005) * SPAN_READ   # a bipolar pair's: offset / absolute temperature; offset current following the bias current, -0.5 %/K
print(f"  what the cold / warm reading should show, an estimate: a typical chip (1 mV, 10 nA) {est(1e-3, 10e-9):.2f} mV, one at the sheet's limits {est(D['LM_VOS_MAX'], D['LM_IOS_MAX']):.2f} mV; accepted up to {READ}")
print("offset_trim:", f"{bad} FAIL" if bad else "PASS", "(the spans of the chip's temperature are estimates)"); sys.exit(bool(bad))
