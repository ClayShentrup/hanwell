"""Does any knob at an end, any corner, any load or any form of the netlist leave out a part that is in the amp? Every deck is compared, part by part,
with the fullest one (Sag servo in parts, mains supply, effects loop in, Clip's stage built); a missing part must be on the short list of netlist.py's
LEFT_OUT that the deck itself names, and the stamp prints. Speaker corners must keep the speaker's parts, its Zobel and the current-sense resistor.
Three controls must fail.   python left_out.py"""
import os, re, sys; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); import netlist as N
for q in ("HW_SAG", "HW_NODF"): os.environ.pop(q, None)
def deck(k, loop=None, two=True): return N.cir(dict(N.DEFAULTS, **k), "DC 0", ".op", ["v(spk)"], two, loop)
def els(t): return {l.split()[0] for l in t[:t.index(".control")].splitlines() if re.match("[A-Za-z]", l)}
B = dict(jubilee=5, sag=5, gain=5, clip0="full"); FULL = dict(B, sag_form="parts", supply="mains"); IN = (1., 1.)
F = els(deck(FULL, IN)) | els(deck(dict(FULL, jubilee=0), IN))
MAY = dict(   # what each name on the list covers
    mains=r"(VMN[AB]|RMN[AB]|RSC[AB]|DMN[A-D]|RB[PN]E|.?S?SGPU|SSGPU|DSGP[12]|DSGAUXH|VSGPC)", servo=r"([A-Z]+SG\w*)", loop=r"((EDSP|CRT[IJ]|RRT[CD])(_2)?)", ch2=r"(\w+_2)", one_ch=r"(\w+_2)",
    clip0=r"(CFBK|CFKP|CFOA|CFOH|RBKF|RSERBK|RSEROH|CKPG|CPB|D[UD]\d_\d|RB3P|RBU5[FG]|RCF2?|RCS|RH[JL]|RHM[AB]|RKB|RKP\w+|RNTC[12]|RP[BT]|RT[ABS][12]|RTRC|RV(AD|B|PAD|PB)|XBK|XBU5|XEB|XKP|XO[AH])")
SWAP = {"RB3B": {"RB3P", "RTRC"}, "RVA": {"RVAD"}, "RVPA": {"RVPAD"}, "RVAD": {"RVA"}, "RVPAD": {"RVPA"}, "RB3P": {"RB3B"}, "RTRC": {"RB3B"}, "ROPP": {"VOPW"}, "ROPN": {"VONW"}, "COPP": {"VOPW"}, "COPN": {"VONW"}, "VMNA": {"BMNA"}, "VMNB": {"BMNB"}}   # the switch's other contact, the lit cell for the dark one, a fixture's source for the supply it replaces
def judge(t):
    e = els(t); said = re.search(r"(?m)^\* corner left_out=(\S*)$", t); said = said[1].split("+") if said else []
    return sorted(q for q in F - e if not any(re.fullmatch(MAY[n], q) for n in said if n in MAY) and not SWAP.get(q, set()) & e)
C = {f"{form} {kn} {v}": (dict(b, **{kn: v}), None) for form, b in (("reduced", B), ("parts, mains", FULL)) for kn in ("gain", "bass", "middle", "treble", "presence", "feedback", "sag", "master", "jubilee", "bright") for v in (0, 10)}
C |= {f"loop in, {kn} 0": (dict(FULL, **{kn: 0}), IN) for kn in ("sag", "master", "jubilee")} | {"loop in, effects at 0": (FULL, (0., 0.))} | {"Clip 0 as usually built": ({q: v for q, v in dict(FULL, jubilee=0).items() if q != "clip0"}, None)}
SPK = dict(spk_qms=4.37, spk_qes=.245, spk_fs=55, spk_re=5.4, spk_le=1.27e-3)
C |= {f"corner {c}": (dict(FULL, **c), None) for c in (SPK, dict(spk_qms=20, spk_fs=120), dict(mains=1.1), dict(mains=.9), dict(leak="70C"), dict(reg_tol="low"), dict(reg_vdo="typ"), dict(lm_iq="max"), dict(lm_ofs="+max"), dict(lm_ofs="-max"), dict(cres="low"), dict(lfc="650p"), dict(lf_kp=10),
      dict(temp_c=70), dict(ofs_trim=0), dict(ofs_trim=1), dict(op_rails_wide=20), dict(sag_rails="own"), dict(sag_break="p"), dict(sag_fix_drop=2), dict(sag_fix_iload=1), dict(sag_fix_istep=2), dict(mains_off=.1))}
bad = 0; seen = set()
for nm, (k, loop) in C.items():
    t = deck(k, loop); m = judge(t); seen |= set(re.search(r"left_out=(\S*)", t)[1].split("+")); miss = [q for q in ("RSE", "LSE", "RES", "LES", "CES", "RZB", "CZB", "RSNS", "VSENSE", "XSA") if q not in els(t)]
    if m or miss: bad += 1; print(f"FAIL {nm}: left out without a word: {' '.join(dict.fromkeys(m + miss))}")
t = deck(FULL)
for nm, x in (("the sense resistor dropped", re.sub(r"(?m)^RSNS .*\n", "", t)), ("the Sag servo left out, not said", deck(dict(FULL, sag_form="reduced")).replace("+servo", "")), ("Clip 0's stage left out, not said", deck(dict(FULL, jubilee=0, clip0=None)).replace("+clip0", ""))):
    ok = bool(judge(x)); bad += not ok; print(f"control, {nm}: {'caught' if ok else 'FAIL, not caught'}")
print(f"left_out: {'PASS' if not bad else str(bad) + ' FAIL'}: {len(C)} decks; named on a stamp: " + ", ".join(sorted(seen)))
sys.exit(bool(bad))
