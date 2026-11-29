#!/usr/bin/env python3
"""reference_check: the engine against the committed reference set (tests/reference/), rendered once by the reference
engine (the plug-in's engine built with -DHW_REFERENCE=1: 8x oversampling and every original numerical path).

Like comparing an MP3 with its WAV: a faster engine may differ from the reference in the waveform, but not audibly. A
change passes when, for every signal and setting:
  tone       each third-octave band from 50 Hz to 20 kHz is within 0.5 dB of the reference, in each channel (to 20 kHz:
             a cab moved to the base rate passed to 8 kHz but was up to 1 dB bright at 16-20 kHz, and was heard)
  loudness   integrated loudness is within 0.2 LU
  aliasing   on 880 and 1318 Hz tones through the hot corners: within amp_sanity's limit (-50 dB, the 'all gain 10' corner
             exempt there as in amp_sanity) and no more than 3 dB above the reference, by amp_sanity's measure and by an
             exact one (every product of a steady tone lands on a bin of a 1 s FFT: whatever is not a harmonic is aliasing;
             amp_sanity's +/-250 Hz masks hide aliases that happen to fall near a harmonic, which they do at some
             oversampling ratios)
  behaviour  amp_sanity's touch and sweep checks: 0 FAIL
Waveform residuals against the reference engine (--ref-cli) are reported for information; they are not a gate.

Usage:
  reference_check.py --cli build/hanwell_cli [--ref-cli build/hanwell_cli_ref] [--quick] [--json out.json]
  reference_check.py --cli build/hanwell_cli_ref --tight     the reference engine reproduces its own set (CI)
  reference_check.py --write --cli build/hanwell_cli_ref     render the set again (only when the reference is meant to change)
Needs numpy, scipy, soundfile, pyloudnorm. Exit status: the number of failed checks.
SPDX-License-Identifier: AGPL-3.0-or-later
"""
import argparse, json, os, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soundfile as sf, pyloudnorm as pyln

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import amp_sanity  # noqa: E402

REF = os.path.join(ROOT, "tests", "reference")
SR = 48000
TOL = {"band_db": 0.5, "lufs": 0.2, "alias_rise_db": 3.0, "alias_limit_db": amp_sanity.LIMITS["alias_db"]}
TIGHT = {"band_db": 0.01, "lufs": 0.01, "alias_rise_db": 0.1, "alias_limit_db": amp_sanity.LIMITS["alias_db"]}
BANDS = 1000 * 2.0 ** (np.arange(-13, 14) / 3)   # third-octave centres, 50 Hz .. 20 kHz

# the plug-in's defaults (source/PluginProcessor.cpp); every render names every knob
DEFAULTS = {"gain": 4, "clip": 0, "bass": 5, "middle": 8.1, "treble": 6, "presence": 5, "feedback": 5, "sag": 0.8, "master": 5,
            "bright": 0, "echo": 0, "time": 350, "reverb": 0, "trim": 0, "involts": 1.6}
SETTINGS = {
    "default": {},
    "clean": {"gain": 2, "master": 4, "bright": 1},
    "edge": {"gain": 3.5, "middle": 7, "presence": 6, "master": 4.5, "sag": 4, "feedback": 3},
    "crunch": {"gain": 5, "master": 5},
    "gain 10": {"gain": 10},
    "clip 5": {"gain": 6, "clip": 5, "master": 4},
    "clip 10": {"gain": 6, "clip": 10, "master": 4},
    "master 10, sag 10": {"master": 10, "sag": 10},
    "clip 10, gain 4": {"gain": 4, "clip": 10, "master": 4},
    "clip 10, gain 10": {"gain": 10, "clip": 10, "master": 4},
    "sag 5, master 8": {"gain": 6, "master": 8, "sag": 5, "feedback": 3},
    "sag 10, master 8": {"gain": 6, "master": 8, "sag": 10, "feedback": 3},
    "echo and reverb": {"gain": 5, "echo": 5, "time": 380, "reverb": 5},
    # the presets (source/PluginProcessor.cpp)
    "preset Hanwell": {"gain": 4, "clip": 0, "bass": 5, "middle": 8.1, "treble": 6, "presence": 5, "master": 5, "sag": 0.8, "feedback": 5, "bright": 0, "echo": 0, "reverb": 2},
    "preset Clean, blooming": {"gain": 1.5, "clip": 0, "bass": 5, "middle": 8.1, "treble": 6, "presence": 5, "master": 4, "sag": 1.2, "feedback": 0, "bright": 1, "echo": 2, "time": 420, "reverb": 3},
    "preset Edge of breakup": {"gain": 3.5, "clip": 0, "bass": 5, "middle": 8.6, "treble": 6, "presence": 6, "master": 4.5, "sag": 1.6, "feedback": 3, "bright": 0, "echo": 0, "reverb": 2},
    "preset Crunch": {"gain": 5, "clip": 0, "bass": 4.2, "middle": 8.1, "treble": 7, "presence": 6, "master": 5, "sag": 1.2, "feedback": 5, "bright": 1, "echo": 0, "reverb": 1},
    "preset Singing lead": {"gain": 5, "clip": 6, "bass": 5, "middle": 9.1, "treble": 6, "presence": 6, "master": 6, "sag": 1.2, "feedback": 5, "bright": 0, "echo": 3, "time": 380, "reverb": 3},
    "preset Full gain": {"gain": 9, "clip": 0, "bass": 6.5, "middle": 6.6, "treble": 6, "presence": 6, "master": 5, "sag": 0.8, "feedback": 6, "bright": 0, "echo": 0, "reverb": 1},
}
DIS = ["the-puzzle-remains-lead", "shape-of-the-almost-rhythm", "shape-of-the-almost-chorus-lead", "red-rocks-riff"]


def plucks(seconds=2.0, peak=0.5):
    """tests/hanwell_tests.cpp's plucks(): Karplus-Strong on E2 A3 E4 B4 E5, the same generator, sample for sample."""
    n = int(seconds * SR); y = np.zeros(n); r = 12345
    for k, f in enumerate([82.41, 220.0, 329.63, 493.88, 659.26]):
        start, ln = int(k * 0.06 * SR), int(round(SR / f)); buf = np.empty(ln)
        for i in range(ln):
            r = (r * 1664525 + 1013904223) & 0xFFFFFFFF; buf[i] = (r >> 8) / 16777216.0 - 0.5
        p = 0
        for i in range(start, n):
            q = (p + 1) % ln; v = buf[p]; buf[p] = 0.4985 * (buf[p] + buf[q]); p = q; y[i] += v
    return (y / np.abs(y).max() * peak).astype(np.float32)


def signals():
    s = {f"DI {d}": sf.read(os.path.join(REF, "signals", d + ".flac"), dtype="float32")[0] for d in DIS}
    s["synthetic plucks"] = plucks()
    s["synthetic guitar (amp_sanity)"] = amp_sanity.guitar_di().astype(np.float32)
    return s


class Renderer:
    def __init__(self, cli):
        self.cli = os.path.abspath(os.path.expanduser(cli)); self.tmp = tempfile.mkdtemp(prefix="refcheck_"); self.n = 0
    def __call__(self, x, knobs):
        k = dict(DEFAULTS); k.update(knobs); self.n += 1
        i = os.path.join(self.tmp, f"{self.n}_{np.random.randint(1 << 30)}"); sf.write(i + ".in.wav", x, SR, subtype="FLOAT")
        subprocess.run([self.cli, i + ".in.wav", i + ".out.wav"] + [f"{a}={b}" for a, b in k.items()], check=True, capture_output=True)
        y, _ = sf.read(i + ".out.wav"); os.remove(i + ".in.wav"); os.remove(i + ".out.wav")
        return y   # stereo, the input plus the renderer's 4 s tail


def bands(y):
    """third-octave band levels (dB, absolute), per channel"""
    w = np.hanning(len(y))[:, None]; Y = np.abs(np.fft.rfft(y * w, axis=0)) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR)
    out = []
    for c in BANDS:
        m = (fr >= c / 2 ** (1 / 6)) & (fr < c * 2 ** (1 / 6)); out.append(10 * np.log10(Y[m].sum(0) / len(y) ** 2 + 1e-30))
    return np.array(out).T   # [channel][band]


def residuals(y, r):
    """the waveform residual (dB re the reference), raw and after the best constant delay (to a hundredth of a sample:
    a filter whose phase leads or lags uniformly shows up here as a residual it does not really have)"""
    raw = float(10 * np.log10(((y - r) ** 2).sum() / ((r ** 2).sum() + 1e-30) + 1e-30))
    n = 1 << int(np.ceil(np.log2(len(y)))); Y = np.fft.rfft(y, n, axis=0); R = np.fft.rfft(r, n, axis=0); w = np.fft.rfftfreq(n) * 2 * np.pi
    xc = np.fft.irfft((Y * np.conj(R)).sum(1), n); lags = np.r_[0:17, -16:0]; k = lags[np.argmax(xc[lags])]
    # |Y e^{iwd} - R|^2 summed over bins (Parseval, rfft weights): only the cross spectrum depends on d
    wt = np.full(len(w), 2.0); wt[0] = 1; wt[-1] = 1
    C = (Y * np.conj(R)).sum(1) * wt; P = ((np.abs(Y) ** 2 + np.abs(R) ** 2).sum(1) * wt).sum(); Er = (r ** 2).sum()
    E = lambda d: (P - 2 * np.real((C * np.exp(1j * w * d)).sum())) / n
    best = raw
    for d in k + np.arange(-1, 1.0001, 0.01): best = min(best, float(10 * np.log10(max(E(d), 0) / (Er + 1e-30) + 1e-30)))
    return raw, best


def alias_exact(y, f):
    """share of a steady tone's output that is not at a harmonic of f: a 1 s rectangular window on an integer-Hz tone puts
    every harmonic and every alias exactly on a bin, so nothing leaks and nothing hides"""
    seg = y[SR:2 * SR].sum(1) if y.ndim > 1 else y[SR:2 * SR]
    Y = np.abs(np.fft.rfft(seg)) ** 2; k = np.arange(len(Y)); use = k >= 15
    return float(10 * np.log10(Y[use & (k % f != 0)].sum() / Y[use].sum() + 1e-30))


def alias_cases(spec):
    base = dict(spec["fixed"]); base.update(spec["base"])
    return {n: dict(base, **k) for n, k in amp_sanity.hot_corners(amp_sanity.Amp(spec))}


def measure(render, pool, ref_render=None):
    sig = signals(); spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "hanwell.json")))
    jobs = [(s, n) for s in sig for n in SETTINGS]
    meter = pyln.Meter(SR)
    def one(j):
        y = render(sig[j[0]], SETTINGS[j[1]])
        m = {"bands": np.round(bands(y), 4).tolist(), "lufs": round(float(meter.integrated_loudness(y)), 4)}
        if ref_render:   # the waveform against the reference engine's, for information
            r = ref_render(sig[j[0]], SETTINGS[j[1]]); m["residual"], m["aligned"] = residuals(y, r)
        return j, m
    tone = {}
    for j, m in pool.map(one, jobs):
        tone.setdefault(j[0], {})[j[1]] = m
    al = {}
    ac = alias_cases(spec)
    def two(j):
        n, f = j; y = render(amp_sanity.sine(f, 0.2).astype(np.float32), ac[n])
        return j, amp_sanity.harmonic_shares(y.mean(1), f)[1], alias_exact(y, f)
    for (n, f), s, e in pool.map(two, [(n, f) for n in ac for f in (880, 1318)]):
        al.setdefault(n, {})[str(f)] = {"sanity": round(float(s), 3), "exact": round(float(e), 3)}
    return tone, al


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cli", required=True); ap.add_argument("--ref-cli")
    ap.add_argument("--write", action="store_true"); ap.add_argument("--tight", action="store_true")
    ap.add_argument("--quick", action="store_true", help="amp_sanity's quick sweep"); ap.add_argument("--no-sanity", action="store_true")
    ap.add_argument("--json"); ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    a = ap.parse_args(); t0 = time.time()
    with ThreadPoolExecutor(a.jobs) as pool:
        tone, al = measure(Renderer(a.cli), pool, Renderer(a.ref_cli) if a.ref_cli else None)
        if a.write:
            json.dump({"about": "Measured from the reference engine (-DHW_REFERENCE=1, 8x) by tools/reference_check.py --write. "
                       "bands: third-octave levels in dB, 50 Hz - 20 kHz (centres listed), per channel; lufs: integrated loudness; "
                       "alias: off-harmonic share in dB of 880/1318 Hz tones at amp_sanity's hot corners, its measure and the exact one.",
                       "band_centres": np.round(BANDS, 2).tolist(), "settings": SETTINGS, "defaults": DEFAULTS,
                       "tone": tone, "alias": al}, open(os.path.join(REF, "reference.json"), "w"), indent=0)
            print(f"wrote tests/reference/reference.json ({sum(len(v) for v in tone.values())} renders, {time.time() - t0:.0f} s)"); return 0
        ref = json.load(open(os.path.join(REF, "reference.json"))); tol = TIGHT if a.tight else TOL
        if ref["settings"] != SETTINGS or ref["defaults"] != DEFAULTS: print("FAIL the settings differ from the ones the reference was rendered at"); return 1
        res = {(s, n): (tone[s][n]["residual"], tone[s][n]["aligned"]) for s in tone for n in tone[s] if "residual" in tone[s][n]}
        sanity = None
        if not a.no_sanity:
            spec = json.load(open(os.path.join(ROOT, "tests", "sanity", "hanwell.json"))); amp = amp_sanity.Amp(spec, a.cli); R = amp_sanity.Report()
            di = amp_sanity.guitar_di()
            amp_sanity.t_touch(amp, R, pool, a.quick); amp_sanity.t_sweep(amp, R, pool, a.quick, di); sanity = R
    fails = 0; rows = []
    print(f"\ntone and loudness (limits: bands {tol['band_db']} dB, loudness {tol['lufs']} LU)" + ("; waveform residual vs the reference engine, for information" if res else ""))
    worst_b = worst_l = 0
    for s in ref["tone"]:
        for n in ref["tone"][s]:
            r = ref["tone"][s][n]; m = tone[s][n]
            db = np.abs(np.array(m["bands"]) - np.array(r["bands"])); i = np.unravel_index(np.argmax(db), db.shape)
            dl = abs(m["lufs"] - r["lufs"]); ok = db.max() <= tol["band_db"] and dl <= tol["lufs"]; fails += not ok
            worst_b = max(worst_b, db.max()); worst_l = max(worst_l, dl)
            extra = f", residual {res[(s, n)][0]:.1f} dB ({res[(s, n)][1]:.1f} dB time-aligned)" if (s, n) in res else ""
            line = f"  {'PASS' if ok else 'FAIL'}  {s} / {n}: bands within {db.max():.3f} dB (worst {BANDS[i[1]]:.0f} Hz ch{i[0] + 1}), loudness {m['lufs'] - r['lufs']:+.3f} LU{extra}"
            print(line); rows.append({"signal": s, "setting": n, "ok": bool(ok), "band_db": float(db.max()), "lufs": m["lufs"] - r["lufs"], "residual_db": res.get((s, n), (None, None))[0], "aligned_residual_db": res.get((s, n), (None, None))[1]})
    print(f"\naliasing (limit {tol['alias_limit_db']} dB, at most {tol['alias_rise_db']} dB above the reference; exact measure and amp_sanity's)")
    for n in ref["alias"]:
        for f in ref["alias"][n]:
            r = ref["alias"][n][f]; m = al[n][f]
            rise = max(m["sanity"] - r["sanity"], m["exact"] - r["exact"])
            lim_ok = n == "all gain 10" or m["sanity"] < tol["alias_limit_db"]
            ok = rise <= tol["alias_rise_db"] and lim_ok; fails += not ok
            print(f"  {'PASS' if ok else 'FAIL'}  {n}, {f} Hz: exact {m['exact']:.1f} dB (ref {r['exact']:.1f}), amp_sanity {m['sanity']:.1f} dB (ref {r['sanity']:.1f})")
            rows.append({"alias": n, "f": f, "ok": bool(ok), "exact": m["exact"], "sanity": m["sanity"], "ref_exact": r["exact"], "ref_sanity": r["sanity"]})
    if sanity is not None: fails += sanity.fails; print(f"\namp_sanity touch and sweep: {sanity.fails} FAIL")
    if res:
        v = np.array(list(res.values()))
        print(f"waveform residual vs the reference engine (information): median {np.median(v[:, 0]):.1f} dB, worst {v[:, 0].max():.1f} dB; "
              f"time-aligned median {np.median(v[:, 1]):.1f} dB, worst {v[:, 1].max():.1f} dB")
    print(f"\nworst band {worst_b:.3f} dB, worst loudness {worst_l:.3f} LU; {fails} failed; {time.time() - t0:.0f} s")
    if a.json: json.dump({"tolerances": tol, "fails": fails, "rows": rows}, open(a.json, "w"), indent=1)
    return min(fails, 100)


if __name__ == "__main__":
    sys.exit(main())
