"""(1.4) check that a hanwell_cli render applied the settings it was asked for: the CLI prints "settings {...}" (JSON) on stderr for
every render; applied(stderr) reads it, check(stderr, args) raises if any asked key=value differs (moves key@t=v and the render
options interleaved / block / snap / from131 / session131 are not settings and are skipped; from131 renders are not compared, their knobs are
remapped on purpose). SPDX-License-Identifier: AGPL-3.0-or-later"""
import json, re

ALIAS = {"jubilee": "clip", "output": "trim"}
OPTIONS = {"interleaved", "block", "snap"}

def applied(stderr):
    txt = stderr.decode("utf-8", "replace") if isinstance(stderr, (bytes, bytearray)) else str(stderr)
    m = re.findall(r"^settings (\{.*\})$", txt, re.M)
    if len(m) != 1: raise RuntimeError(f"hanwell_cli printed {len(m)} settings lines (expected 1): {txt[-300:]!r}")
    return json.loads(m[0])

def check(stderr, args):
    """args: the CLI's key=value arguments (a list of strings, or a dict); raises RuntimeError on any mismatch"""
    pairs = list(dict(args.items() if isinstance(args, dict) else [a.split("=", 1) for a in args]).items())   # the last of a repeated key wins, as in the CLI
    if any(k in ("from131", "session131") and float(v) > 0.5 for k, v in pairs): return applied(stderr)
    got = applied(stderr); bad = []
    for k, v in pairs:
        if "@" in k or k in OPTIONS: continue
        v = float(v); k = ALIAS.get(k, k)
        if k == "cab": k, v = "cabmode", (2.0 if v > 0.5 else 0.0)
        if k == "bright": v = 1.0 if v > 0.5 else 0.0
        if k == "cabmode": v = float(min(3, max(0, round(v))))
        if k not in got or abs(got[k] - v) > 1e-6 * max(1.0, abs(v)): bad.append(f"{k}: asked {v:g}, applied {got.get(k)}")
    if bad: raise RuntimeError("hanwell_cli did not apply what was asked: " + "; ".join(bad))
    return got
