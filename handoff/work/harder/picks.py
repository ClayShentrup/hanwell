"""HARDER IS NEVER QUIETER on notes as they are played (coordinator, 25 Dec): the same pick scaled from -36 to -6 dBFS peak in 3 dB steps, 0.4 s of silence between; LEVEL (rms at the speaker) read in the first 20 ms, from 20 to 100 ms,
and over the held part (100 ms to the end). Limit (ruled 25 Dec, set after these numbers were seen; the same for every amp and setting): on REAL picks
never more than 0.3 dB under the highest level at any softer input, at the speaker terminals and through every speaker output. The ideal plucks and the phase-locked wave are printed and don't gate; the four captures' worst on them stand beside.
  python picks.py gen                       -> picks.wav, picks.json
  python picks.py amp CLI TAG key=value ... -> renders and judges;   python picks.py wav FILE TAG -> judges a render of picks.wav made elsewhere (a capture)
Waves: single picks cut from the owner's four recordings (the clearest onsets with the longest time to the next one); plucked strings as they start, every partial in phase (pluck at a share of the string, pickup at a share, stiff, upper
partials dying first); the same with the phases spread; and the phase-locked wave (no stiffness, no decay), which is the question, not a note."""
import os, sys, json, glob, subprocess, tempfile, shutil, hashlib, numpy as np, soundfile as sf
H = os.path.dirname(os.path.abspath(__file__)); FS = 48000; LV = list(range(-36, -5, 3)); GAP = .4; REF = os.path.expanduser("~/hanwell-work/recordings/"); TOL = .3; OUT = {0: "terminals", 1: "Cab", 2: "Mic classic", 3: "Mic SM57"}
RECS = {"puzzle lead": "the-puzzle-remains-lead", "red rocks riff": "red-rocks-riff", "shape rhythm": "shape-of-the-almost-rhythm", "shape chorus lead": "shape-of-the-almost-chorus-lead"}
def locked(ph1, f, T=.6):
    rg = np.random.default_rng(1); t = np.arange(int(T * FS)) / FS; return sum(np.sin(2 * np.pi * f * k * t + (2.4 * k * k if ph1 else rg.uniform(0, 6.283))) / k ** 1.2 for k in range(1, 13))
def pluck(f, at, pick, seed=None, B=1.2e-4, T=.8):
    t = np.arange(int(T * FS)) / FS; rg = np.random.default_rng(seed or 0); x = 0
    for k in range(1, 25):
        if f * k > 9000: break
        x = x + np.sin(np.pi * k * at) * np.sin(np.pi * k * pick) / k * np.cos(2 * np.pi * f * k * np.sqrt(1 + B * k * k) * t + (rg.uniform(0, 6.283) if seed else 0)) * np.exp(-t * (.8 + .35 * k))
    return x
def picks(rec, n=3):
    y = sf.read(REF + rec + ".wav")[0]; h = 240; e = np.sqrt(np.array([np.mean(y[i:i + h] ** 2) for i in range(0, len(y) - h, h)])) + 1e-7; pk = e.max(); on = []
    for i in range(8, len(e) - 100):
        a, b = e[i - 8:i - 1].mean(), e[i:i + 3].max()
        if b > .25 * pk and b > 3.0 * a and (not on or i - on[-1][0] > 12): on.append((i, b / a))
    out = []
    for j, (i, r) in enumerate(on):
        nx = on[j + 1][0] if j + 1 < len(on) else len(e); L = min(nx - i, 160) * h / FS; seg = y[i * h - 240:i * h - 240 + int(L * FS)]
        if L > .22: out.append((min(L, .6) * min(r, 20), i * h / FS, seg[:int(.8 * FS)]))
    out.sort(key=lambda q: -q[0]); return [(q[1], q[2]) for q in out[:n]], len(on)
if sys.argv[1] == "gen":
    W = {"LOCKED 330 a": locked(True, 330.), "LOCKED 330 b": locked(False, 330.), "LOCKED 196 b": locked(False, 196.)}
    for f in (330., 196., 110.):
        for at, p in ((.12, .08), (.25, .2)): W[f"pluck {f:.0f} at {at:g} pickup {p:g}"] = pluck(f, at, p)
        W[f"spread {f:.0f}"] = pluck(f, .12, .08, seed=int(f))
    for nm, r in RECS.items():
        q, n = picks(r)
        if os.path.exists(H + "/picks_mac.json"):   # (handoff copy) the same notes and lengths as the bank behind the result tables: the public recordings are lossy, so the search alone lands on another note once
            y = sf.read(REF + r + ".wav")[0]; q = []
            for k, (st, L) in json.load(open(H + "/picks_mac.json")).items():
                if k.rsplit(" ", 2)[0] == nm: q.append((float(k.split()[-2]), y[st:st + L]))
        print(nm, "onsets", n, "used at", [round(a, 2) for a, _ in q], "lengths", [round(len(b) / FS, 2) for _, b in q])
        for a, s in q: W[f"{nm} {a:.2f} s"] = s
    x = [np.zeros(FS // 2)]; pos = {}; n = FS // 2
    for k, w in W.items():
        w = np.asarray(w, float).copy(); w = w / np.max(np.abs(w)); r = int(.003 * FS); w[-r:] *= np.linspace(1, 0, r); r2 = r if k.startswith("LOCKED") else int(.0005 * FS); w[:r2] *= np.linspace(0, 1, r2)
        lead = 240 if k.split()[0] in ("puzzle", "red", "shape") else 0; pos[k] = []
        for db in LV: pos[k].append((n + lead, len(w) - lead)); x += [w * 10 ** (db / 20), np.zeros(int(GAP * FS))]; n += len(w) + int(GAP * FS)
    x = np.concatenate(x).astype(np.float32); sf.write(H + "/picks.wav", x, FS, subtype="FLOAT"); json.dump(pos, open(H + "/picks.json", "w")); print(f"{len(W)} waves, {len(x) / FS:.0f} s"); sys.exit()
pos = json.load(open(H + "/picks.json")); db_ = lambda v: 20 * np.log10(max(v, 1e-12))
def judge(y, tag):
    R = {}; nf = 0; print(f"{tag}: worst drop, dB (first 20 ms / 20-100 ms / held)")
    for k, P in pos.items():
        d = []; lev = []
        for a, b in ((0, .02), (.02, .1), (.1, 9)):
            v = [db_(np.sqrt(np.mean(y[n + int(a * FS):n + min(L, int(b * FS))] ** 2))) for n, L in P]; lev.append(v); d.append(min(v[i] - max(v[:i]) for i in range(1, len(v))))
        real = k.rsplit(" ", 2)[0] in RECS; bad = [q < -TOL for q in d]; nf += sum(bad) if real else 0; R[k] = dict(d=d, lev=lev); print(f"  {('FAIL' if any(bad) else 'PASS') if real else 'print'}  {k:28s} " + " ".join(f"{q:+6.2f}" for q in d), flush=True)
    real = [k for k in pos if k.rsplit(" ", 2)[0] in RECS]; mn = lambda ks: min(min(R[k]["d"]) for k in ks); C = [json.load(open(f)) for f in sorted(glob.glob(H + "/picks_ref_*.json"))]; lock = [k for k in pos if k.startswith("LOCKED")]; pl = [k for k in pos if k not in real and k not in lock]; ref = lambda ks: min(min(c[k]["d"]) for c in C for k in ks)
    print(f"SUMMARY {tag}: {nf} FAIL of {3 * len(real)} rows on {len(real)} real picks (limit -{TOL} dB), worst {mn(real):+.2f} (captures {ref(real):+.2f}); not gating: ideal plucks {mn(pl):+.2f} (captures {ref(pl):+.2f}), phase-locked wave {mn(lock):+.2f} (captures {ref(lock):+.2f})"); json.dump(R, open(f"{H}/picks_{tag}.json", "w")); return nf
if sys.argv[1] == "amp":
    CLI, tag = os.path.expanduser(sys.argv[2]), sys.argv[3]; t = tempfile.mkdtemp(prefix="hw_picks_")
    try:
        tot = 0; print(f"engine {hashlib.sha256(open(CLI, 'rb').read()).hexdigest()[:12]} {' '.join(sys.argv[4:])}")
        for m, nm in OUT.items():
            p = subprocess.run([CLI, H + "/picks.wav", t + "/o.wav"] + sys.argv[4:] + [f"cabmode={m}", "echo=0", "reverb=0"], capture_output=True, text=True, env=dict(os.environ, HW_THREADS="1")); assert p.returncode == 0, p.stderr[-300:]
            tot += judge(sf.read(t + "/o.wav")[0][:, 0], f"{tag} {nm}".replace(" ", "_"))
        print(f"TOTAL {tag}: {tot} FAIL over {len(OUT)} outputs", flush=True)
    finally: shutil.rmtree(t, ignore_errors=True)
elif sys.argv[1] == "wav": y = sf.read(sys.argv[2])[0]; judge(y[:, 0] if y.ndim > 1 else y, sys.argv[3])
