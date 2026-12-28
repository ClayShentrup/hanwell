"""hisscmp.py NEW REF [bump=HZ_LO,HZ_HI,DB]: per setting and source, third octaves 50 Hz - 16 kHz of the speaker's hiss, NEW less REF (dB); the rule: at most +0.5 in any AUDIBLE band.
Audible (2026-12-24, the coordinator's rule, the same for every band and row): the band's hiss as sound pressure (a flat speaker of 100 dB at 2.83 V, 1 m) is above the ISO 389-7 free-field
threshold of hearing less 10 dB in EITHER version. bump raises NEW in a range: the check that the rule still fails what can be heard."""
import sys, os, numpy as np
sys.path.insert(0, os.path.expanduser("~/hanwell-lm/tools")); import perceptual as PM
SENS, MARG, LIM = 100.0 - 20 * np.log10(2.83), 10.0, 0.5
a, b = [np.load(os.path.expanduser(f"~/hanwell-work/noise/hissrow_{x}.npz")) for x in sys.argv[1:3]]; f = a["f"]; fc = 1000 * 2.0 ** (np.arange(-13, 13) / 3); bad = over = 0; tq = PM.tq_iso389_7(fc)
bump = next((list(map(float, x[5:].split(","))) for x in sys.argv[3:] if x.startswith("bump=")), None)
def bands(y): return np.array([10 * np.log10(np.trapezoid(np.interp(g := np.geomspace(c / 2 ** (1/6), c * 2 ** (1/6), 40), f, y) ** 2, g)) for c in fc])
fa = lambda y, lo, hi: 20 * np.log10(np.interp(np.geomspace(lo, hi, 60), f, y))
W = [(-99, "")] * len(fc); ever = np.zeros(len(fc), bool); top = np.full(len(fc), -999.)
KS=[k for k in a.files if "|" in k and k in b.files]; NO=sorted({k.split("|")[0] for k in a.files if "|" in k}-{k.split("|")[0] for k in KS}); print("rows only in the new file, not compared here:", NO or "none")
for k in KS:
    A, B = bands(a[k]), bands(b[k])
    if bump: A = A + np.where((fc >= bump[0]) & (fc <= bump[1]), bump[2], 0)
    d = A - B; s = np.maximum(A, B) + SENS - tq; aud = s > -MARG; ever |= aud; top = np.maximum(top, s); h = k.split("|")[0]; ha, hb = a["H " + h], b["H " + h]; r = fa(ha, 1e3, 16e3) - fa(hb, 1e3, 16e3); lev = (fa(ha, 125, 8e3) - fa(hb, 125, 8e3)).mean()
    for i in range(len(fc)): W[i] = max(W[i], (d[i], k))
    i = np.where(aud, d, -99).argmax() if aud.any() else None; v = "FAIL" if aud.any() and d[aud].max() > LIM else "pass"; bad += v == "FAIL"; q = d.argmax(); over += d[q] > LIM
    print(f"{k:16s} hiss total {10*np.log10(np.trapezoid(a[k]**2, f) / np.trapezoid(b[k]**2, f)):+6.2f} dB; " + (f"worst audible band {d[i]:+6.2f} at {fc[i]:.0f} Hz ({A[i] + SENS:+.0f} dB SPL, {s[i]:+.0f} re threshold)" if i is not None else "no audible band") + f"; {v}; worst of all {d[q]:+.2f} at {fc[q]:.0f} Hz ({s[q]:+.0f} re threshold); {aud.sum()} of {len(fc)} bands audible; response 125-8k {lev:+.2f} dB, 1-16 kHz about it {(r - lev).min():+.2f}..{(r - lev).max():+.2f}")
print("band Hz / loudest re threshold in any row / worst difference: " + "; ".join(f"{c:.0f} {t:+.0f}{'' if e else ' (not audible)'} {w[0]:+.2f}" for c, t, e, w in zip(fc, top, ever, W)))
print(f"hisscmp {sys.argv[1]} against {sys.argv[2]}{' BUMP ' + str(bump) if bump else ''}: {bad} of {len(KS)} rows over +{LIM} dB in an audible band (threshold - {MARG:.0f} dB); {over} over it in any band")
