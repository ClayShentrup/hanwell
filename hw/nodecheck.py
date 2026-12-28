"""The loop-in deck (the effects loop with its DSP) adds parts to the loop-out one. A node both decks hold, to which the loop-in deck ties a further
part, joins two circuits: right for a supply, a bias line or the loop's own send, wrong for anything else (2026-12-23: the DC servo's sense node had
the effects DSP's name, and only the loop-in deck showed it). Fails on a shared node that is not listed, and on a listed one that is no longer shared.
    python nodecheck.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import netlist as N
ALLOWED = {"bpo": "the + output rail", "bno": "the - output rail", "vop": "the + 15 V rail", "von": "the - 15 V rail", "vb": "the power stage's gate bias",
           "vemu": "the emulated supply line", "vj": "the phase inverter's supply",
           "sndb": "the send buffer's output into the effects DSP", "wxa": "the second relay's tail-return contact (ch1)", "wxb": "the second relay's tail-return contact (ch2)"}
PINS = {"R": 2, "C": 2, "L": 2, "D": 2, "V": 2, "I": 2, "B": 2, "Q": 3, "M": 3, "E": 4, "G": 4}
def parts(t):
    out = {}
    for l in t[:t.index(".control")].splitlines():
        w = l.split()
        if len(w) < 3 or not re.match(r"^[RCLDQXVIEGBM]\w*$", w[0]): continue
        if w[0][0] == "X":   # a subcircuit call: the nodes end at its model's name, the last word that holds no "="
            q = [a for a in w[1:] if "=" not in a]; ns = q[:-1]
        else: ns = w[1:1 + PINS[w[0][0]]]
        for n in ns: out.setdefault(n.lower(), set()).add(w[0])
    return out
def shared(edit=lambda t: t):
    bad = {}
    for jub in (0, 1, 8):
        k = dict(N.DEFAULTS, jubilee=jub); a, b = (parts(edit(N.cir(k, "DC 0", ".tran 1u 1m", ["v(spk)"], loop=lp))) for lp in (None, (1.0, 1.0)))
        for n in a:
            if n != "0" and b.get(n, set()) - a[n]: bad.setdefault(n, set()).update(b[n] - a[n])
    return bad
if __name__ == "__main__":
    s = shared(); new = sorted(set(s) - set(ALLOWED)); gone = sorted(set(ALLOWED) - set(s))
    # the check's own proof: a node of the LM3886's feedback given the effects DSP's name, as the servo's was
    proof = "dsp" in shared(lambda t: re.sub(r"\bcg\b", "dsp", t))
    for n in new: print(f"FAIL {n}: the loop-in deck adds {sorted(s[n])[:6]} to a node of the loop-out deck; not in the list")
    for n in gone: print(f"FAIL {n}: listed ({ALLOWED[n]}) but no longer shared")
    if not proof: print("FAIL: a shared name put in on purpose is not found")
    print(f"nodecheck: {'FAIL' if new or gone or not proof else 'PASS'}: {len(s)} shared nodes, {len(new)} unlisted, {len(gone)} stale"); sys.exit(bool(new or gone or not proof))
