"""(1.4, 2026-12-23) the tree stamp's checks for this tree's layout. The family stamp (treestamp.py) looks for patched modules, environment
switches and uncommitted files under hardware/ only in a tree without a layout of its own (treestamp.json), so those three are looked for
here and declared to the stamp as overrides (netlist.run / op_ref). A deck counts as this tree's only if netlist.cir built it.
    python treecheck.py   the fast check: each kind is caught, a clean deck reads none, no element of a deck takes a stimulus name,
                          and nothing outside netlist.py registers a deck"""
import contextlib, glob, io, os, re, subprocess, sys, types
HW = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HW)
FORM_ENV = {"HW_SAG", "HW_THREADS"}   # HW_SAG selects the Sag form (the deck's "corner sag=" line); HW_THREADS is a job count
MODULES = ("design", "netlist", "leak")
_dirt = {}

def _dirty():
    if ROOT not in _dirt:
        try:
            r = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--", "hardware", "treestamp.json"], capture_output=True, text=True, timeout=30)
            _dirt[ROOT] = [l[3:] for l in r.stdout.splitlines()] if r.returncode == 0 else []
        except Exception: _dirt[ROOT] = []
    return _dirt[ROOT]

_fresh = {}
def _fresh_values(f):
    """the module's plain values from a fresh execution of its file (treestamp._fresh_globals without its size limit: design.cand is large)"""
    if f not in _fresh:
        g = {"__name__": "_treecheck_fresh", "__file__": f}
        with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(f).read(), f, "exec"), g)
        _fresh[f] = {k: v for k, v in g.items() if not k.startswith("_") and isinstance(v, (int, float, str, bool, tuple, list, dict, type(None)))}
    return _fresh[f]

def module_overrides():
    out = []
    for name in MODULES:
        m = sys.modules.get(name)
        if m is None: continue
        f = os.path.realpath(m.__file__)
        if f != os.path.realpath(os.path.join(HW, name + ".py")): out.append(f"module {name} loaded from elsewhere, not the tree's"); continue
        src = open(f).read()
        for k in re.findall(r"(?m)^def (\w+)\(", src):
            v = vars(m).get(k)
            if not isinstance(v, types.FunctionType) or os.path.realpath(v.__code__.co_filename) != f: out.append(f"{name}.{k} replaced")
        if name == "netlist": continue   # (its module-level state: the design's own dict, checked under design, and the built decks)
        for k, v0 in _fresh_values(f).items():
            v = vars(m).get(k, None)
            if isinstance(v0, dict) and isinstance(v, dict):
                out += [f"{name}.{k}[{q!r}] = {v.get(q)!r} (file: {v0.get(q)!r})"[:160] for q in sorted(set(v0) | set(v), key=str) if repr(v0.get(q)) != repr(v.get(q))]
            elif repr(v) != repr(v0): out.append(f"{name}.{k} = {v!r} (file: {v0!r})"[:160])
    return out

def overrides(deck, built):
    """what the stamp must say about this process and deck beyond the family's own checks"""
    out = [f"env {k}={v[:40]}" for k, v in sorted(os.environ.items()) if k.startswith(("HW_", "HWS_")) and k not in FORM_ENV]
    out += module_overrides() + [f"uncommitted {p}" for p in _dirty()]
    first = next((l for l in deck.splitlines() if l.strip()), "")
    if first not in built: out.append("deck not built by netlist.cir")
    return out

def main():
    import ngrun, design, netlist as N
    bad = 0
    def chk(name, ok, detail=""):
        nonlocal bad; bad += not ok; print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + str(detail)[:200] if detail else ''}")
    K = lambda **k: N.cir(dict(N.DEFAULTS, **k), "DC 0", ".tran 1u 1m", ["v(spk)"]); d = K()
    base = overrides(d, N._BUILT); nd = [o for o in base if not o.startswith("uncommitted")]
    chk("a clean process and deck: none", not nd, nd or "")
    if base != nd: print("  note  uncommitted files under hardware/: every stamp says so until they are committed")
    chk("the runner knows the deck as built", ngrun.deck_overrides(d) == [], ngrun.deck_overrides(d) or "")
    d2 = K(gain=7); chk("an earlier deck still compares with itself after another is built", ngrun.deck_overrides(d) == [] and ngrun.deck_overrides(d2) == [])
    e = re.sub(r"(?m)^RD1 (.*) \S+$", r"RD1 \1 1.0", d); chk("an edited part is caught", e != d and any("RD1" in o for o in ngrun.deck_overrides(e)), ngrun.deck_overrides(e))
    chk("a deck of another builder is caught", any("not built" in o for o in overrides("* other\nR1 a 0 1\n", N._BUILT)))
    os.environ["HW_NODF"] = "1"; chk("an environment switch is caught", any("HW_NODF" in o for o in overrides(d, N._BUILT))); del os.environ["HW_NODF"]
    k0 = "V1_RD"; v0 = design.D[k0]; design.D[k0] = v0 * 2; chk("a patched design value is caught", any(k0 in o for o in module_overrides())); design.D[k0] = v0
    f0 = N.pots; N.pots = lambda k: {}; r = module_overrides(); N.pots = f0; chk("a replaced function is caught", any("pots" in o for o in r), r)
    chk("restored", not module_overrides(), module_overrides() or "")
    for form in ("reduced", "parts"):
        for kw in (dict(), dict(jubilee=5), dict(supply="mains"), dict(leak="70C", jubilee=5)):
            t = K(sag_form=form, **kw); el = [l.split() for l in t.splitlines() if l[:1].isalpha()]
            s = [x for x in el if x[0].lower() in ngrun.STIMULUS]
            chk(f"stimulus names, Sag {form} {kw or ''}: only VIN on the input", len(s) == 1 and s[0][0] == "VIN" and s[0][1] == ngrun.STIM_NODE, [x[:3] for x in s])
            chk(f"no duplicate element, Sag {form} {kw or ''}", len({x[0].lower() for x in el}) == len(el))
    reg = [os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(HW, "**", "*.py"), recursive=True) if re.search(r"\bregister\(", open(p).read())
           and os.path.basename(p) not in ("ngrun.py", "netlist.py", "treecheck.py", "treestamp.py")]
    chk("nothing but netlist.py registers a deck", not reg, reg or "")
    print(f"treecheck: {'ok' if not bad else str(bad) + ' FAIL'}"); return bad

if __name__ == "__main__": sys.exit(1 if main() else 0)
