"""Clip strings (1.4: the Jubilee 2555's, a red TLHR5400 and two 1N4007 one way, a red LED and one 1N4007 the other; RS not in the
closed form; 1.3: two red LEDs one way, one 1N4007 the other (until 1.3: red LED + 2 x 1N4007 / red LED + 1N4007, then two red
LEDs / one red LED). In series, the
string's V(I) = sum n_k Vt ln(1 + I/Is_k): one exponential with N = sum n_k and ln Is = sum(n_k ln Is_k) / N, exact
wherever I >> Is (all of conduction). Checked against ngspice."""
import numpy as np, subprocess, tempfile, os
VT = 0.025852
LED = (2.5e-16, 2.0); D4007 = (7.02767e-9, 1.80803)
def combine(parts):
    N = sum(n for _, n in parts); lnIs = sum(n * np.log(i) for i, n in parts) / N; return N, np.exp(lnIs)
for name, parts in (("up (red LED + 2 x 1N4007, 1.4)", [("TLHR5400", LED), ("D1N4007", D4007), ("D1N4007", D4007)]), ("down (red LED + 1N4007, 1.4)", [("TLHR5400", LED), ("D1N4007", D4007)])):
    N, Is = combine([p for _, p in parts]); nd = len(parts)
    v1m = N * VT * np.log(1e-3 / Is)
    net = f""".include diodes.lib
I1 0 a 1m
""" + "".join(f"D{k+1} {chr(97+k)} {chr(98+k)} {m}\n" for k, (m, _) in enumerate(parts)) + f"""R0 {chr(97+nd)} 0 1e-6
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
