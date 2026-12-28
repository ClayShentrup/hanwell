"""no_programmable.py: the amp ships no controller (the owner, 2026-12-09: no MCU, no digital pots; every curve from standard parts and
trimmers). FAILs if Hanwell's parts list or netlist contains a digital pot, a microcontroller, a DAC, an ADC, a digitally set gain or
any other programmable part.

ORIGIN: UH-20's hardware/verify/no_programmable.py (and, 2026-12-16, the control scan from UH-20's notes no_programmable_controls.patch) (UH-20's notes, branch lmk15, aaf4e13), copied 2026-12-16 and pointed at Hanwell's
sources. The families and class words are UH-20's; added here: Daisy Seed / STM32H7 (the effects loop's DSP board), the words codec and
DSP board. Hanwell has no BOM tables module; its parts list is the "## Parts list" table in hardware/README.md:
  - README.md, the Parts list table: the Section column is a class field, the Parts column a part field (its parenthesised notes are
    text); every other README line is text;
  - values.json: keys and string values are part fields;
  - design.py and netlist.py: code lines are part fields, comments text;
  - the ngspice netlist (netlist.cir) at the defaults and at Clip 11 / Gain 10, with the libraries it includes: element lines are part
    fields, comment lines text.
A hit in a part field, a class field or a netlist element line FAILs; one in a note, comment or history line is listed for REVIEW
(history notes name parts that are gone). 74HC / CD40 logic is reported too (it exists only to serve a controller).

ALLOWED (an explicit list, one entry per part, each with its scope and reason; printed as ALLOWED, exit status unaffected; anything
not on the list still FAILs): The owner's decision of 2026-12-09 ("for effects we can have a chip": a DSP chip only for time-based effects
that genuinely need one; anything a plain circuit can do is analog). Its condition is asserted on the netlist as far as it can be: the
DSP (the loop block's EDSP*, one per return) reads only the send buffer; each of its outputs feeds only its coupling capacitor (CRTI*, RRTI* to ground) and through it its return op-amp's + input
(XRT*), which the loop's relay puts on the send buffer itself with the loop out; that op-amp's output goes only to its own feedback parts (RRTF*, with RRTG* to ground) and its return resistors (RMUA*, RMUB*, RRET*) into the
power section; nothing else in the amp reads any of these nodes (no knob law, bias, switching or protection hangs on the DSP), and with the loop
out the netlist builds with no DSP element at all (the amp is complete without it).

usage: no_programmable.py [--quiet] [HARDWARE_DIR]   (default: this file's hardware/ directory)   exit 1 on any FAIL
"""
import os, re, sys, json
args = [a for a in sys.argv[1:] if not a.startswith("--")]
HW = os.path.abspath(args[0]) if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FAMILIES = [r"MCP4[0-9]{1,2}[A-Z0-9]*", r"MCP41HV\w*", r"AD5[0-9]{3}\w*", r"AD84[0-9]{2}\w*", r"PGA23[0-9]{2}\w*", r"PGA4311\w*",
            r"TPL0[0-9]{3}\w*", r"DAC[0-9]{3,4}\w*", r"ADS[0-9]{3,4}\w*", r"X9C[0-9]{3}\w*", r"ISL2[23][0-9]{3}\w*", r"DS1[0-9]{3}\w*",
            r"MAX54[0-9]{2}\w*", r"AT ?MEGA\w*", r"ATTINY\w*", r"ATXMEGA\w*", r"PIC1[0-9]F\w*", r"PIC32\w*", r"STM32\w*", r"ESP32\w*",
            r"RP2040\w*", r"MSP430\w*", r"24LC[0-9]+\w*", r"EPM[0-9]+\w*", r"ICE40\w*", r"XC[0-9]S\w*",
            r"Daisy\s+Seed\w*", r"AK4556\w*", r"PCM3060\w*", r"WM8731\w*"]     # Hanwell: the effects loop's DSP board and its codecs
LOGIC = [r"74HC[0-9]+\w*", r"SN74\w+", r"CD40[0-9]{2}\w*"]
CLASSES = [r"\bcontroller\b", r"\bmicrocontroller\b", r"\bfirmware\b", r"\bdigital[- ]pots?\b", r"\bdigitally set\b",
           r"\bcodecs?\b", r"\bDSP board\b"]
ACRONYMS = [r"\bMCU\b", r"\bDAC\b", r"\bADC\b", r"\bSPI\b", r"\bI2C\b"]   # Hanwell: matched in capitals only (UH-20 ignores case),
# since Hanwell's netlist node names are lower case and one is "dac" (the LM3886's DC-blocking node, d-a-c)
FAM = re.compile(r"\b(" + "|".join(FAMILIES) + r")\b", re.I)
LOG = re.compile(r"\b(" + "|".join(LOGIC) + r")\b", re.I)
CLS = re.compile("|".join(CLASSES), re.I)
ACR = re.compile("|".join(ACRONYMS))
# (part regex, scope: a regex the hit's place or line must match, reason)
ALLOW = [(r"Daisy\s+Seed\w*|DSP board|codecs?|ADC|DAC", r"\[Effects loop\]|\*\*Effects loop\*\*",
          "effects loop DSP: echo and plate, time-based effects that need a chip; wet path only (the owner 2026-12-09)")]
def allowed(what, where, text):
    for pat, scope, why in ALLOW:
        if re.fullmatch(pat, what, re.I) and (re.search(scope, where) or re.search(scope, text)): return why
    return None
hits = []
def scan(where, text, field):
    """field: 'part' (FAIL on a family or a class word), 'class' (a section name: FAIL on a class word), 'text' (REVIEW)"""
    st = "REVIEW" if field == "text" else "FAIL"
    if field in ("part", "text"):
        for m in FAM.finditer(text): hits.append((st, "part family", m.group(0), where, text))
        for m in LOG.finditer(text): hits.append((st, "logic for a controller", m.group(0), where, text))
    for m in CLS.finditer(text): hits.append((st, "class", m.group(0), where, text))
    for m in ACR.finditer(text): hits.append((st, "class", m.group(0), where, text))

def paren_split(s):   # (outside parentheses, inside them): the Parts column's notes are text
    out, ins, d = [], [], 0
    for ch in s:
        if ch == "(": d += 1
        if d: ins.append(ch)
        else: out.append(ch)
        if ch == ")" and d: d -= 1
    return "".join(out), "".join(ins)

readme = os.path.join(HW, "README.md")
if not os.path.exists(readme): readme = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "README.md")
readme = os.environ.get("NP_README", readme)   # (staging) a tree whose README lives elsewhere
inparts = False
for i, line in enumerate(open(readme), 1):
    if line.startswith("#"): inparts = line.lower().startswith("## parts list"); scan(f"README.md:{i} heading", line.strip(), "class" if inparts else "text"); continue
    if inparts and line.startswith("| ") and not line.startswith("| Section") and not line.startswith("|---"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        sec = f"README.md:{i} parts list [{c[0]}]"; scan(f"{sec}, section", c[0], "class")
        o, n = paren_split(" | ".join(c[1:])); scan(f"{sec}, parts", o, "part"); scan(f"{sec}, note", n, "text")
    else: scan(f"README.md:{i}", line.strip(), "text")

def walk(obj, path):
    if isinstance(obj, str): scan(path, obj, "part")
    elif isinstance(obj, dict):
        for k, v in obj.items(): scan(f"{path} key", str(k), "part"); walk(v, f"{path}[{k!r}]")
    elif isinstance(obj, (list, tuple)):
        for j, v in enumerate(obj): walk(v, f"{path}[{j}]")
walk(json.load(open(os.path.join(HW, "values.json"))), "values.json")

for fn in ("design.py", "netlist.py"):
    for i, line in enumerate(open(os.path.join(HW, fn)), 1):
        code, _, com = line.partition("#")
        if code.strip(): scan(f"{fn}:{i}", code.strip(), "part")
        if com.strip(): scan(f"{fn}:{i} (comment)", com.strip(), "text")

sys.path.insert(0, HW); os.chdir(HW)
import netlist as NL
SETS = (("defaults", {}), ("Clip 11 / Gain 10", {"jubilee": 11, "gain": 10}))
libs = set()
for lab, extra in SETS:
    try: net = NL.cir({**NL.DEFAULTS, **extra}, "SIN(0 0.1 220)", ".tran 2.6u 0.01 0 2.6u", ["v(spk)"])
    except Exception as e: print(f"  note: netlist {lab} not built ({e})"); continue
    for i, line in enumerate(net.splitlines(), 1):
        s = line.strip(); com = s.startswith("*")
        scan(f"netlist[{lab}]:{i}{' (comment)' if com else ''}", s, "text" if com else "part")
        if s.lower().startswith(".include") or s.lower().startswith(".lib"): libs.add(s.split(None, 1)[1].strip().strip('"\''))
for lib in sorted(libs):
    p = lib if os.path.isabs(lib) else os.path.join(HW, lib)
    if not os.path.exists(p): print(f"  note: library {lib} not found"); continue
    for i, line in enumerate(open(p, errors="replace"), 1):
        s = line.strip(); com = s.startswith("*")
        scan(f"{os.path.basename(p)}:{i}{' (comment)' if com else ''}", s, "text" if com else "part")

# (2026-12-16, ported from UH-20's no_programmable_controls.patch, UH-20's notes, read not copied: Hanwell has no PARTS module, so
# its declarations are the table below, each naming the parts-list row and the part words that row must carry) the check must not
# rest on the parts list's wording alone: the netlist is built across every front-panel control, every element whose value moves is
# found, and each must be declared here as a pot module, a trimmer, a switch deck or a relay / vactrol on a switch, and the parts-list
# row it names must carry that part with no programmable family in it. A moving element with no declaration FAILs; a behavioural
# element (B / E / G source) that moves is a model stand-in and must say which declared analog part it stands for (MODEL_ONLY).
ANALOG = re.compile(r"\bP11[AS]?\b|\bmodules?\b|\btrimmer\b|\brotary switch\b|\bdecks?\b|\bswitch(?:ed)?\b|\brelay\b|\bvactrol\b", re.I)
# element regex -> (parts-list section, words that row must contain, what it is, model-only stand-in?)
DECL = [
    (r"RPG[ALU]", "Pots", r"Gain: two modules", "Gain pot modules", False),
    (r"RK[EMP]M|RKP[12]", "Pots", r"two more P11A modules on the Gain shaft", "Clip's Gain-following stages' P11A modules", False),
    (r"RB", "Pots", r"Bass 100k \(a custom-taper P11A module", "Bass module", False),
    (r"RM", "Pots", r"Middle 1k linear \+ 2\.2k log", "Middle modules", False),
    (r"RT[12]", "Pots", r"Treble 25k .*six modules", "Treble rheostat modules", False),
    (r"RPR", "Pots", r"Presence 50k dual \(a custom-taper P11A module", "Presence module", False),
    (r"RFP[12]", "Pots", r"Feedback 100k log \(dual\)", "Feedback module", False),
    (r"RM[AB]", "Pots", r"Master 100k \(a custom-taper P11A module", "Master module", False),
    (r"RCF2?[TLC]|RHJ|RPT|RPB|RV[AB]|RVP[AB]", "Pots", r"Clip: a 12-position rotary switch, 6 decks", "Clip switch decks (drive, hold, the hold's Gain following, post tap; the bypass deck lights the crossfade cells)", False),
    (r"RHM[AB]", "Pots", r"the hold's 47k linear", "the hold's Gain-following module, on the Gain shaft", False),
    # (2026-12-16, BBU3) the post deck is its resistor in the follower's divider's lower leg (RB3B at 0, RB3P at 1-11), no longer a gain
    (r"RB3[BP]", "Pots", r"6 decks \(bypass, drive, hold, the hold's Gain following, post, post tap\)", "Clip's post deck (the follower's divider's lower leg)", False),
    # the one stand-in left: in the supply path, not the signal path (the default deck runs the Sag droop as its reduced form; with HW_SAG=parts the whole circuit is there in parts, with none of these, and the two agree within 0.09 dB in level)
    (r"BTD[PN]", "Pots", r"Sag 22k linear dual \(stock", "Sag module (the droop's sense gain), modeled as the droop target's gain", True),
    (r"RBRS", "Pots", r"a vactrol \(Bright\)", "Bright switch's vactrol (VTL5C3, Preamp row)", False),
]
_rows = {}
for line in open(readme):
    if line.startswith("| ") and not line.startswith("| Section"):
        c = [x.strip() for x in line.strip().strip("|").split("|")]; _rows.setdefault(re.sub(r"\s*\(.*\)$", "", c[0]), " | ".join(c[1:]))
def _els(kn):
    d = {}
    for line in NL.cir(kn, "SIN(0 0.1 220)", ".tran 2.6u 0.01 0 2.6u", ["v(spk)"]).splitlines():
        t = line.strip()
        if t and t[0] not in "*.+": d[t.split()[0].upper()] = t
    return d
moved = {}; atzero = set()   # atzero: the Clip stage's parts, absent only at Clip 0 (the bypass deck takes the whole stage out)
for base in (dict(NL.DEFAULTS), dict(NL.DEFAULTS, jubilee=5)):
    b = _els(base)
    for kname in base:
        vals = (0.0, 1.0) if kname == "bright" else ((1, 2, 3, 4, 6, 7, 8, 9, 10, 11) if kname == "jubilee" and base["jubilee"] else (0.0, 2.5, 5.0, 7.5, 10.0))
        for v in vals:
            if v == base[kname] or (kname == "jubilee" and base["jubilee"] and v == 0): continue
            o = _els({**base, kname: v})
            for el, t in b.items():
                if el in o and o[el] != t: moved.setdefault(el, set()).add(kname)
            for el in set(b) ^ set(o):   # (2026-12-16) an element a control adds or removes is switched too
                if kname == "jubilee" and (v == 0 or base["jubilee"] == 0) and (el in b) == (base["jubilee"] != 0): atzero.add(el)
                else: moved.setdefault(el, set()).add(kname)
ctl_rows = []
_pos = [_els(dict(NL.DEFAULTS, jubilee=j)) for j in range(1, 12)]
for el in sorted(atzero):   # declared as one block: in circuit at every position 1-11 (a value moving between them is caught above)
    if not all(el in e for e in _pos): moved.setdefault(el, set()).add("jubilee")
_rz = _rows.get("Pots", "")
if atzero and not re.search(r"Clip: a 12-position rotary switch", _rz): hits.append(("FAIL", "declared part not on the parts list", "Clip stage", "netlist", "Pots: no Clip switch"))
for el, ks in sorted(moved.items()):
    where = f"netlist[setting-dependent {el}, moves with {','.join(sorted(ks))}]"
    d = next((x for x in DECL if re.fullmatch(x[0], el, re.I)), None)
    if not d: hits.append(("FAIL", "undeclared control element", el, where, "no declaration")); continue
    sec, words, what, model = d[1:]; row = _rows.get(sec, "")
    # (2026-12-16, decision) a behavioural element whose value follows a control FAILs, with no stand-in exemption in the
    # signal path; the only declared stand-in (BTD*) is in the supply path
    if el[0] in "BEG" and not (model and re.fullmatch(r"BTD[PN]", el, re.I)):
        hits.append(("FAIL", "behavioural element follows a control", el, where, what)); continue
    if not re.search(words, row): hits.append(("FAIL", "declared part not on the parts list", el, where, f"{sec}: no '{words}'")); continue
    m = re.search(words, row); span = row[max(0, m.start() - 20): m.end() + 120]
    if FAM.search(span): hits.append(("FAIL", "programmable control", el, where, span))
    elif not ANALOG.search(span): hits.append(("FAIL", "control without a pot module", el, where, span))
    ctl_rows.append((el, ",".join(sorted(ks)), what, "MODEL_ONLY" if model else ""))

cond = []
try:
    lin = NL.cir(dict(NL.DEFAULTS), "SIN(0 0.1 220)", ".tran 2.6u 0.01 0 2.6u", ["v(spk)"], loop=(1.0, 1.0)).splitlines()
    lout = NL.cir(dict(NL.DEFAULTS), "SIN(0 0.1 220)", ".tran 2.6u 0.01 0 2.6u", ["v(spk)"]).splitlines()
    el = lambda L: [l.strip() for l in L if l.strip() and not l.strip().startswith(("*", "."))]
    dsp = [l for l in el(lin) if re.match(r"EDSP", l, re.I)]   # (2026-12-24) the DSP sits between the send buffer and the return stages, both op-amps as parts now
    if len(dsp) != 2: cond.append(f"{len(dsp)} DSP elements (EDSP*) with the loop in, not one per return: the check no longer sees the loop block")
    toks = lambda l: set(re.split(r"[\s(),=*+/-]+", l))
    for l in dsp:
        w = l.split(); x = w[0][4:]; refs = set(re.findall(r"[VI]\(([^)]+)\)", l, re.I)) | set(w[2:5])
        if refs - {"sndb", "0"}: cond.append(f"the DSP reads more than the send: {l[:120]}")
        ret = [m.split() for m in el(lin) if m.split()[0].upper() == f"XRT{x}".upper()]
        cap = [m.split() for m in el(lin) if m.split()[0].upper() == f"CRTI{x}".upper()]
        cp2 = next((m.split() for m in el(lin) if m.split()[0].upper() == f"CRTJ{x}".upper()), None)
        if len(ret) != 1 or len(cap) != 1 or cap[0][1] != w[1] or cp2 is None or cp2[1] != cap[0][2] or ret[0][1] != cp2[2]: cond.append(f"no return op-amp XRT{x} with the DSP's output {w[1]} at its + input through CRTI{x}"); continue
        fb, rt = ret[0][2], ret[0][3]; far = next((m.split()[2] for m in el(lin) if m.split()[0].upper() == f"RSERRT{x}".upper()), "?")
        for node, ok, what in ((w[1], ("EDSP", "CRTI"), "the DSP's output"), (cap[0][2], ("CRTI", "RRTC", "CRTJ"), "the node between the board's two capacitors"), (cp2[2], ("CRTJ", "RRTD", "RRTI", "XRT"), "the return op-amp's + input"), (rt, ("RSERRT", "XRT", "CFRT"), "the return op-amp's output pin"), (far, ("RSERRT", "RRTF", "RMUA"), "the return stage's output"), (fb, ("XRT", "RRTF", "RRTG", "CFRT"), "the return op-amp's - input")):   # who may touch each node, by exact name: its own channel's parts alone
            seen_ = {m.split()[0].upper(): m for m in el(lin) if node in toks(m)}; allow = {f"{q}{x}".upper() for q in ok}
            for n_, m in seen_.items():
                if n_ not in allow: cond.append(f"an amp element touches {what} ({node}): {m[:120]}")
            for q in allow - set(seen_): cond.append(f"{q} is not on {what} ({node}): the check no longer sees the return stage")
    if any(re.match(r"EDSP|CRT[IJ]|RRT[CD]", l, re.I) for l in el(lout)): cond.append("a DSP element is present with the loop out")
    if [m.split()[1] for m in el(lout) if m.split()[0].upper() == "XRT"] != ["sndb"]: cond.append("with the loop out the return op-amp is not on the send buffer itself")
except Exception as e: cond.append(f"the loop netlist did not build ({e})")
for c in cond: hits.append(("FAIL", "DSP condition", "loop block", "netlist[loop in/out]", c))

seen, rows = set(), []
for h in hits:
    k = (h[1], h[2].upper(), h[3])
    if k not in seen: seen.add(k); rows.append(h)
quiet = "--quiet" in sys.argv
by = {}
al = {}
for st, kind, what, where, text in rows:
    why = allowed(what, where, text)
    if why: al.setdefault((kind, what.upper(), why), []).append((where, text)); continue
    by.setdefault((st, kind, what.upper()), []).append((where, text))
nf = len({k for k in by if k[0] == "FAIL"}); nr = len(by) - nf
print(f"no_programmable ({HW}): {len(rows)} hits; {nf} distinct FAIL, {nr} distinct REVIEW (named in notes / comments only)")
for (st, kind, what), places in sorted(by.items()):
    print(f"  {st:6s} {kind:24s} {what:22s} {len(places):3d} place(s); first: {places[0][0]}")
    if not quiet:
        for where, text in places[:6]: print(f"          {where}: {text[:150]}")
for (kind, what, why), places in sorted(al.items()):
    print(f"  ALLOWED {kind:23s} {what:22s} {len(places):3d} place(s): {why}")
    if not quiet:
        for where, text in places[:6]: print(f"          {where}: {text[:150]}")
print(f"  control elements (the netlist across every front-panel control): {len(moved)} move; declared: {len(ctl_rows)}")
if not quiet:
    print(f"          {len(atzero)} elements: the Clip stage, out only at Clip 0 (the bypass deck), in at every position 1-11")
    for el, ks, what, mo in ctl_rows: print(f"          {el:8s} {ks:22s} {what}{'  [' + mo + ': a behavioural stand-in for that part]' if mo else ''}")
print(f"  DSP condition (wet path only, amp complete without it): {'held' if not cond else 'BROKEN'}")
print(f"no_programmable: {nf} FAIL, {nr} REVIEW, {len(al)} ALLOWED")
sys.exit(1 if nf else 0)
