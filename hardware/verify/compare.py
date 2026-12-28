"""The plug-in's engine against the netlist on real playing: the loudest second of a recorded guitar (tests/reference/signals) through the whole circuit in ngspice and
through the engine, compared stage by stage. The speaker's row decides, in volts against volts: loudness within 0.1 LU and every third octave within 50 dB of the loudest
within 0.25 dB. The rows above it (after one gain each) show where a difference starts.
  python compare.py                                  the eight settings of the release (hours: ngspice steps 2.6 us)
  python compare.py NAME ...                         some of them (SETTINGS below)
  python compare.py gain=9.6 clip=1 ... [di=NAME]    any other setting
Needs numpy, scipy and soundfile, ngspice and a C++ compiler."""
import os, sys, subprocess, tempfile, shutil, numpy as np, soundfile as sf
from scipy.signal import resample
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(REPO, "hardware"), os.path.join(REPO, "tools")]
import netlist as N, spice_null as SN, perceptual as PM
FS, PRE, DT = 48000, 7200, 2.6; LEAD, RHYTHM, CHORUS, RIFF = "the-puzzle-remains-lead", "shape-of-the-almost-rhythm", "shape-of-the-almost-chorus-lead", "red-rocks-riff"
ALL = ("gain", "bass", "middle", "treble", "presence", "feedback", "sag", "master"); LD = dict(gain=9.6151, clip=1, bass=8.3066, middle=6.4728, treble=7.6646, presence=7.1855, feedback=6.7852, sag=3.8737, master=4.3, bright=1)
SETTINGS = {"all10": (dict({k: 10 for k in ALL}, clip=10, bright=0), LEAD), "lead": (LD, LEAD), "lead_g4m10": (dict(LD, gain=4, master=10), LEAD), "lead_g10m4": (dict(LD, gain=10, master=4), LEAD),
            "middle": (dict({k: 5 for k in ALL}, gain=7, clip=5, master=6.5, bright=0), LEAD), "rhythm": (LD, RHYTHM), "chorus": (LD, CHORUS), "riff": (LD, RIFF)}
TAPS = dict(b1=0, b2=1, kk=7, clh=8, b3=2, g5=3, pa=4, ga=5, ea=6, spk=9)   # netlist node -> the engine's tap, in signal order
def passage(name):
    x, r = sf.read(os.path.join(REPO, "tests", "reference", "signals", name + ".flac")); assert r == FS; x = x if x.ndim == 1 else x[:, 0]; n = FS
    c = np.r_[0, np.cumsum(x ** 2)]; st = np.arange(0, len(x) - n, 2400); q = st[np.argmax(c[st + n] - c[st])]; s = x[q:q + n].copy(); w = int(.005 * FS); s[:w] *= np.linspace(0, 1, w); s[-w:] *= np.linspace(1, 0, w)
    return np.r_[np.zeros(PRE), s], q / FS
def bands(y):
    F = np.fft.rfftfreq(len(y), 1 / FS); P = abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; c = 1000 * 2. ** (np.arange(-13, 14) / 3)
    return c, np.array([P[(F >= q * 2 ** (-1 / 6)) & (F < q * 2 ** (1 / 6))].sum() for q in c]) + 1e-30
def compare(name, K, di, probe):
    x, at = passage(di); k = dict(N.DEFAULTS, **{a: b for a, b in K.items() if a != "clip"}, jubilee=int(K["clip"])); xu = SN._upsample(x * SN.INVOLTS, FS)
    z = N.run(N.cir(k, SN._pwl_inline(np.arange(len(xu)) / (8 * FS), xu), f".tran {DT}u {len(x) / FS:.6f} 0 {DT}u", [f"v({n})" for n in TAPS], save=[f"v({n})" for n in TAPS]), timeout=6 * 3600)
    u = np.r_[True, np.diff(z[:, 0]) > 1e-13]; t = np.arange(len(x) * 8) / (8 * FS); d = tempfile.mkdtemp(prefix="hw_cmp_")
    try:
        SN.engine_input(x, FS).astype(np.float32).tofile(d + "/i"); subprocess.run([probe, d + "/i", d + "/o", str(8 * FS)] + [f"{a}={b}" for a, b in dict(K, cabmode=0, echo=0, reverb=0).items()], check=True)
        E = np.fromfile(d + "/o", np.float32).reshape(-1, 10).T.astype(float)
    finally: shutil.rmtree(d)
    print(f"{name}: {di}, 1 s from {at:.2f} s, {K}; {N.run.last['stamp']}"); ok = True
    for j, (nd, tap) in enumerate(TAPS.items()):
        y = np.interp(t, z[u, 0], z[u, 2 * j + 1]); a, b = resample(y - y[100], len(x))[PRE:], resample(E[tap] - E[tap][100], len(x))[PRE:]; a, b = a - a.mean(), b - b.mean(); g = np.dot(a, b) / np.dot(b, b)
        res = 10 * np.log10(((a - g * b) ** 2).sum() / (a ** 2).sum()); g = 1. if nd == "spk" else g; f, A = bands(a); _, B = bands(b * g); dd = 10 * np.log10(B / A); w = np.where(A > A.max() * 1e-5, abs(dd), 0).argmax(); lu = PM.loudness(b * g / 47.1)[0] - PM.loudness(a / 47.1)[0]
        v = ""
        if nd == "spk": ok = abs(lu) <= .1 and abs(dd[w]) <= .25; v = "PASS " if ok else "FAIL "
        print(f"  {v}{nd:4s} residual {res:6.1f} dB; loudness {lu:+.3f} LU; worst third octave {dd[w]:+.2f} dB at {f[w]:.0f} Hz", flush=True)
    return ok
if __name__ == "__main__":
    a = sys.argv[1:]
    if a and "=" in a[0]: kv = dict(q.split("=") for q in a); di = kv.pop("di", LEAD); jobs = {"setting": (dict(LD, **{p: float(v) for p, v in kv.items()}), di)}
    else: jobs = {n: SETTINGS[n] for n in (a or SETTINGS)}
    d = tempfile.mkdtemp(prefix="hw_probe_")
    try:
        subprocess.run([os.environ.get("CXX", "c++"), "-O3", "-DNDEBUG", "-std=c++20", "-I", os.path.join(REPO, "extern", "rootstock", "include"), os.path.join(HERE, "stage_probe.cpp"), "-o", d + "/probe"], check=True)
        r = [compare(n, *j, d + "/probe") for n, j in jobs.items()]
    finally: shutil.rmtree(d)
    print(f"SUMMARY compare: {r.count(False)} FAIL of {len(r)}"); sys.exit(not all(r))
