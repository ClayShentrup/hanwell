#!/usr/bin/env python3
"""bit_identity.py OLD_CLI NEW_CLI [--null-db DB] [--rates 22050,44100,...] [--arch arm64|x86_64]

(1.3.1) The hotfix's promise: from 22.05 kHz up the engine's output is bit-identical to v1.3.0's. Both renderers play the same
guitar-like phrase (deterministic) at every rate listed, through settings that reach every path (clean, hot, Clip, Sag, the
effects loop) and knob moves during the render (a glide, Bright's fade, Time's motor, the loop relay switching in and out, which
copies the engine into its shadow), at the default block size and at blocks of 17. Every output file must be byte-identical.
Exits with the number of renders that differ.
(1.3.2) --null-db -100: for a fix that moves the arithmetic but not the sound (its rounding differs), the difference between the two
renders has to stay under that level re the old render, in total (rms) and at its peak, both channels. SPDX-License-Identifier: AGPL-3.0-or-later
"""
import argparse, array, os, subprocess, sys, tempfile, wave, struct, math, random

CASES = [
    ("defaults", []),
    ("clean bright", ["gain=1", "master=3", "bright=1"]),
    ("all on 10", ["gain=10", "clip=10", "bass=10", "middle=10", "treble=10", "presence=10", "feedback=10", "sag=10", "master=10", "bright=1"]),
    ("clip 7, sag 6", ["gain=7", "clip=7", "sag=6", "master=7"]),
    ("echo and plate", ["gain=6", "echo=6", "time=180", "reverb=6"]),
    ("moves: glide, Bright, Time", ["gain=4", "echo=4", "gain@0.7=9", "bright@1.1=1", "time@1.3=90", "master@1.6=8"]),
    ("moves: the loop relay in and out", ["gain=6", "echo@0.6=5", "reverb@0.9=3", "echo@1.5=0", "reverb@1.55=0"]),
    ("blocks of 17, moves", ["gain=8", "clip=4", "block=17", "gain@0.5=2", "reverb@0.8=7", "reverb@1.7=0"]),
]

def phrase(sr, seconds=2.2):
    """plucked strings (Karplus-Strong, a fixed seed), an E power chord then single notes, -6 dBFS peaks"""
    rnd = random.Random(12345); n = int(seconds * sr); y = [0.0] * n
    for start, f in ((0.0, 82.41), (0.0, 123.47), (0.0, 164.81), (0.8, 329.63), (1.1, 493.88), (1.4, 659.26), (1.7, 196.0)):
        L = max(2, int(round(sr / f))); buf = [rnd.random() - 0.5 for _ in range(L)]; p = 0
        for i in range(int(start * sr), n):
            q = (p + 1) % L; v = buf[p]; buf[p] = 0.4985 * (buf[p] + buf[q]); p = q; y[i] += v
    m = max(abs(v) for v in y) or 1.0
    return [0.5 * v / m for v in y]

def write_wav(path, x, sr):
    with open(path, "wb") as f:
        data = b"".join(struct.pack("<f", v) for v in x)
        f.write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 3, 1, sr, sr * 4, 4, 32) + b"data" + struct.pack("<I", len(data)) + data)

def samples(wav):
    """the float32 samples of a renderer's output file"""
    k = wav.index(b"data", 12); n = struct.unpack("<I", wav[k + 4:k + 8])[0]; a = array.array("f"); a.frombytes(wav[k + 8:k + 8 + n]); return a

def null_db(old, new):
    """the difference re the old render: (rms, peak) in dB; a length change or a non-finite sample is a FAIL (+inf)"""
    a, b = samples(old), samples(new); e = s = pe = ps = 0.0
    if len(a) != len(b) or not a: return math.inf, math.inf
    for u, v in zip(a, b):
        d = v - u
        if not math.isfinite(d): return math.inf, math.inf
        e += d * d; s += u * u; pe = max(pe, abs(d)); ps = max(ps, abs(u))
    if s == 0: return (math.inf, math.inf) if e else (-math.inf, -math.inf)
    return 10 * math.log10(e / s) if e else -math.inf, 20 * math.log10(pe / ps) if pe else -math.inf

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("old"); ap.add_argument("new")
    ap.add_argument("--rates", default="22050,24000,32000,44100,48000,88200,96000,176400,192000"); ap.add_argument("--arch")
    ap.add_argument("--null-db", type=float, help="pass a render whose difference stays under this level (dB re the old one) instead of asking for identical bytes")
    ap.add_argument("--against", default="v1.3.0", help="the old renderer's version, for the report")
    a = ap.parse_args(); d = tempfile.mkdtemp(prefix="bitid_"); bad = 0; n = 0; worst = -math.inf
    pre = ["arch", "-" + a.arch] if a.arch else []
    for sr in (int(r) for r in a.rates.split(",")):
        src = os.path.join(d, f"in_{sr}.wav"); write_wav(src, phrase(sr), sr)
        for name, args in CASES:
            outs = []
            for tag, cli in (("old", a.old), ("new", a.new)):
                o = os.path.join(d, f"{tag}.wav"); r = subprocess.run(pre + [cli, src, o] + args, capture_output=True)
                if r.returncode: print(f"FAIL {sr} Hz {name}: {tag} exited {r.returncode}"); bad += 1; break
                outs.append(open(o, "rb").read())
            else:
                n += 1; same = outs[0] == outs[1]
                if a.null_db is not None:
                    rms, pk = null_db(*outs); ok = max(rms, pk) < a.null_db; bad += not ok; worst = max(worst, rms, pk)
                    print(f"  {'PASS' if ok else 'FAIL'}  {sr / 1000:g} kHz, {name}: difference {rms:.1f} dB rms, {pk:.1f} dB peak (limit {a.null_db:g})", flush=True); continue
                bad += not same
                print(f"  {'PASS' if same else 'FAIL'}  {sr / 1000:g} kHz, {name}: {'byte-identical' if same else 'DIFFERS'} ({len(outs[1])} bytes)")
    if a.null_db is not None: print(f"\nnull against {a.against}: {n} renders, worst difference {worst:.1f} dB (limit {a.null_db:g}), {bad} FAIL"); sys.exit(min(bad, 100))
    print(f"\nbit identity against {a.against}: {n - bad} of {n} renders byte-identical" + ("" if not bad else f", {bad} FAIL"))
    sys.exit(min(bad, 100))

if __name__ == "__main__":
    main()
