"""(2026-12-16) the settled-start guard must pass whole runs and refuse every start it is for; cases after UH-20's ngrun selftest (the
slow node: 1 Meg / 10 uF, tau 10 s, behind a 0.6 V diode rest; the options force ngspice past its direct point and both steppings into
its transient-op, which starts the slow node near 0).   python spiceguard_selftest.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import netlist as N
slow = "slow node\nV1 vcc 0 15\nR1 vcc m 100k\nR2 m 0 100k\nD1 m 0 dmod\nRs m s 1Meg\nCs s 0 10u\n.model dmod d(is=1e-14)\n"
force = ".options noopiter gminsteps=0 srcsteps=0\n"
ctl = ".control\nrun\nwrdata OUT v(m) v(s)\n.endc\n.end\n"
bad = 0
def case(name, deck, want, **kw):
    global bad
    try: N.run(deck, **kw); got = True
    except RuntimeError as e: got = False
    r = N.run.last or {'op': '(raised before the guard: dead run)'}
    print(f"guard selftest: {'ok  ' if got == want else 'FAIL'} {name}: {'counts' if got else 'refused'}  [op {r.get('op')}; {r.get('settle')}; {'; '.join(r.get('bad', []))[:120]}]", flush=True)
    bad += got != want
ref = N.op_ref(slow + ".tran 1m 20m\n" + ctl, ["s", "m"])
ok = abs(ref["s"] - 0.6039) < 2e-3; print(f"guard selftest: {'ok  ' if ok else 'FAIL'} op_ref converged: s {ref['s']:.5g} V"); bad += not ok
st = dict(t0=10e-3, tol=0.01, ref=ref)
case("fallback start, no settle check", slow + force + ".tran 1m 20m\n" + ctl, False)
case("fallback start, settle check off", slow + force + ".tran 1m 20m\n" + ctl, False, settle=st)
case("fallback start, settle waived", slow + force + ".tran 1m 20m\n" + ctl, True, settle=False)
case("converged start, settle check", slow + ".tran 1m 20m\n" + ctl, True, settle=st)
case("converged start, restricted .save, settle check", slow + ".save v(m)\n.tran 1m 20m\n" + ctl.replace("v(m) v(s)", "v(m)"), True, settle=st)
case("settle t0 past tstop", slow + ".tran 1m 20m\n" + ctl, False, settle=dict(st, t0=30e-3))
case("uic start, no settle check", slow + ".tran 1m 20m uic\n" + ctl, True)
case("uic start from zero, settle check off", slow + ".tran 1m 20m uic\n" + ctl, False, settle=st)
case("ac run (no transient)", slow.replace("V1 vcc 0 15", "V1 vcc 0 15 AC 1") + ".ac dec 5 1 1k\n" + ctl.replace("v(m) v(s)", "vm(m)"), True)
case("ac run from a fallback point", slow.replace("V1 vcc 0 15", "V1 vcc 0 15 AC 1") + force + ".ac dec 5 1 1k\n" + ctl.replace("v(m) v(s)", "vm(m)"), False)
try:
    x = N.run(slow + force + ".tran 1m 20m\n" + ctl, settle=st, check=False); got = bool(N.run.last["bad"])
except RuntimeError: got = False
print(f"guard selftest: {'ok  ' if got else 'FAIL'} check=False: data returned, the settle failure recorded"); bad += not got
try: N.op_ref(slow + force + ".tran 1m 20m\n" + ctl, ["s"]); got = True
except RuntimeError: got = False
print(f"guard selftest: {'ok  ' if not got else 'FAIL'} op_ref on a fallback point: {'accepted' if got else 'refused'}"); bad += got
for m, want in ((132.0, False), (0.7, False), (1.1, True), (0.9, True)):   # the mains corner is a multiplier (1.1 is 132 V), never volts
    try: N.cir(dict(N.DEFAULTS, mains=m), "DC 0", ".op", ["v(spk)"]); got = True
    except ValueError: got = False
    print(f"guard selftest: {'ok  ' if got == want else 'FAIL'} mains={m}: {'accepted' if got else 'refused'}"); bad += got != want
print(f"guard selftest: {bad} failed"); sys.exit(1 if bad else 0)
