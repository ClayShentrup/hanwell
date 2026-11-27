"""Clip strings: red LED + 2 x 1N4007 one way, red LED + 1N4007 the other (the 2555's arrangement). In series, the
string's V(I) = sum n_k Vt ln(1 + I/Is_k): one exponential with N = sum n_k and ln Is = sum(n_k ln Is_k) / N, exact
wherever I >> Is (all of conduction). Checked against ngspice."""
import numpy as np, subprocess, tempfile, os
VT = 0.025852
LED = (93.1e-12, 3.63); D4007 = (7.02767e-9, 1.80803)
def combine(parts):
    N = sum(n for _, n in parts); lnIs = sum(n * np.log(i) for i, n in parts) / N; return N, np.exp(lnIs)
for name, parts, nd in (("up (LED + 2 x 1N4007)", [LED, D4007, D4007], 2), ("down (LED + 1N4007)", [LED, D4007], 1)):
    N, Is = combine(parts)
    v1m = N * VT * np.log(1e-3 / Is)
    net = f""".include diodes.lib
I1 0 a 1m
D1 a b LEDRED
""" + "".join(f"D{k+2} {chr(98+k)} {chr(99+k)} D1N4007\n" for k in range(nd)) + f"""R0 {chr(98+nd)} 0 1e-6
.op
.control
op
print v(a)
.endc
.end"""
    d = tempfile.mkdtemp(); f = os.path.join(d, "c.cir"); open(f, "w").write(net)
    out = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True).stdout
    vs = float([l for l in out.splitlines() if l.strip().startswith("v(a)")][0].split("=")[1])
    print(f"{name}: N = {N:.3f} (nVt {N*VT:.4f} V), V at 1 mA {v1m:.4f} V (ngspice {vs:.4f} V, incl. series RS)")
