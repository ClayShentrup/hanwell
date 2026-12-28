"""(2026-12-23) shared by split/: the four published DIs' first 6 s, his other knobs (1.3.1 numbers), renders in memory-mapped npy files, R with its bands."""
import os, sys, json, subprocess, tempfile, numpy as np, soundfile as sf
os.environ["HW_THREADS"] = "1"
LM = os.path.expanduser("~/hanwell-lm"); W = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, LM + "/tools"); import perceptual as PM
PM._calibrate(); SR = 48000
S = json.load(open(LM + "/tests/sanity/hanwell.json"))["clip_character"]["loudness"]["real_dis"]; NM = ("puzzle", "redrocks", "shape-r", "shape-l")
D = [sf.read(f"{LM}/{p}") for p in S]; assert all(s == SR for _, s in D); D = [(d if d.ndim == 1 else d[:, 0])[:6 * SR] for d, _ in D]
OLD = os.path.expanduser("~/hanwell-work/ladder/cli_131"); NEW = os.path.expanduser("~/hanwell-work/clipfit/integ/cli_H_bf273f0")
H = dict(gain=9.5, sag=2.8, master=4.3, bright=1, bass=8.5, middle=6.8, treble=7.5, presence=6.0, feedback=6.6, echo=0, reverb=0, clip=0)
os.makedirs(W + "/r", exist_ok=True)
def ren(tag, cli, k, x=None, env=None, keep=True):
    out = []
    for i, d in enumerate(D if x is None else x):
        f = f"{W}/r/{tag}_{i}.npy"
        if keep:   # (2026-12-24) a kept render counts only if its sidecar names this very engine file and these settings
            import hashlib; ih = hashlib.sha256(open(cli, "rb").read()).hexdigest()[:12]; want = ih + " " + hashlib.sha256((repr(sorted((a, str(b)) for a, b in k.items())) + repr(sorted((env or {}).items()))).encode() + np.asarray(d, np.float32).tobytes()).hexdigest()[:12]
            if os.path.exists(f) and os.path.exists(f + ".id") and open(f + ".id").read() == want:
                import hw_stop_unknown as _h; _h.SEEN.setdefault(cli + " (kept render)", ih); out.append(np.load(f)); continue
        t = tempfile.mkdtemp(dir=W + "/r"); sf.write(t + "/i.wav", d.astype(np.float32), SR, subtype="FLOAT")
        p = subprocess.run([cli, t + "/i.wav", t + "/o.wav"] + [f"{a}={b}" for a, b in k.items()], capture_output=True, env=dict(os.environ, **(env or {})))
        assert p.returncode == 0 and b"unknown" not in p.stderr, p.stderr
        assert b"guard_trips=0" in p.stderr, p.stderr
        y = sf.read(t + "/o.wav")[0]; y = (y if y.ndim == 1 else y.mean(1))[:len(d)]; [os.remove(f"{t}/{q}") for q in os.listdir(t)]; os.rmdir(t)
        if keep: np.save(f, y); open(f + ".id", "w").write(want)
        out.append(y)
    return out
def R(a, b): g = 10 ** ((PM.loudness(a)[0] - PM.loudness(b)[0]) / 20); return PM.rnonlin(a, b * g, SR)
def Rs(A, B): return [R(a, b) for a, b in zip(A, B)]
def lagfit(a, b, lo=80, hi=8000):
    """the delay (samples, fractional) and gain that take a onto b, from the cross spectrum's phase slope weighted by power"""
    n = len(a); A, B = np.fft.rfft(a), np.fft.rfft(b); f = np.fft.rfftfreq(n, 1 / SR); m = (f > lo) & (f < hi); X = np.where(m, B * np.conj(A), 0); c = np.fft.irfft(X, 16 * n); k = int(np.argmax(c)); k -= 16 * n * (k > 8 * n); return k / 16
