"""The mains side: what the fuses, the bridge and the transformer's windings carry, switched on, running, overloaded and with a part shorted (2026-12-24).   python verify/mains_side.py
Its own small deck: the main transformer (Antek AN-3225, 300 VA, 2 x 115 V in parallel, 2 x 25 V), the bridge, the two reservoirs, a steady current on each rail.
From the transformer's test sheet: 25.4 V at no load at 120 V; both secondaries shorted, 6.3 V drives 2.63 A and loses 17 W, so all its windings together are 2.40 ohm seen from the primary,
nearly all of it resistance. ASSUMED: half of that is the primary's, half the two secondaries'. Fuses, Littelfuse 218 series, 5 x 20 mm, 250 V, time-lag: F1 in the live wire T8A (melting I2t 341.5 A2s; T6.3A until its worst switch-on was held to the pulse table: 54 % of its 198.5, under 100 of them), F2 and F3 in the two secondaries' leads ahead of the bridge T5A (111 A2s). Longest
opening times 120 s at 2.1 x, 10 s at 2.75 x, 3 s at 4 x, 0.3 s at 10 x; at 1.5 x they may hold for an hour or for ever.   mains_side.py 4 4   tries other ratings (F1, F2 = F3).
The LM3886s' share of a rail's current is from the whole-amp netlist at the settings that load it most (2026-12-24: Treble 0, Feedback 0, the other knobs at 10, the four DIs 12 dB up, 132 V; and the worst sine);
0.15 A a rail for the regulators and op-amps is ASSUMED. How many pulses a fuse stands, from the maker's Fuseology Design Guide, as shares of the nominal melting I2t: 22 % 100,000 times, 29 % 10,000, 38 % 1,000,
48 % 100; a straight line in log against log between.
R_SEC, in each secondary after its fuse: two Vishay AC10 0.43 ohm in parallel (doc 28730: 10 W at 40 C, 8.4 W at 70 C, 250 C hot spot; one short pulse, page 6: 130 J per ohm at 0.43 ohm, 56 J).
Limits (decided 2026-12-24). Switch-on, with the core's magnetizing bound (one half-cycle at the mains' peak over the primary's resistance alone): every fuse stands at least 3,000 of the very worst ones. A short: by the
first fuse to open, at the longest time its sheet allows, no winding hotter by more than 60 C, all its heat kept in the copper (F1 alone, behind them, is printed only). An overload no fuse ever opens for: the copper's loss
at most 1.44 x the rated one (the sheet, page 1: "In most of the cases, this transformer can be output 20% more power from its rating at 60Hz power source without any problem").
Normal use = the hardest playing without end, 8 ohm, 132 V, a 40 C room: the winding at most 100 C, the surface 10 C or more under what the cutoff holds. 4 ohm by mistake, playing: the cutoff stays closed. 4 ohm and a sine
without end is a fault: the winding at most 150 C, F2 and F3 at most at their rating, the cutoff may open. Each resistor at least 2 x its worst steady heat at the box's temperature.
F4, the thermal cutoff on the transformer (one shot, ahead of its primary): SCHOTT SEFUSE SF94R0 (sheet of 2026: rated functioning temperature 99 C, holds 84 C at its rated current, 10 A 250 V). The transformer's sheet
naming no insulation class, class A's limits as COSEL's table gives them for IEC 62368-1 (cosel.com, product FAQ a0066: a manufacturer's summary, not the standard): 100 C in normal use, 150 C when the cutoff opens.
The surface: free convection and radiation (0.9) from the top and the side, nothing through the foot. ASSUMED: the winding is 10 C hotter than the surface when core and copper make 7.8 W (the guide allows 13 on the first
build), and that difference grows with their heat. That errs high: the core sits inside the windings, so its heat crosses all of them, the copper's own on average only part.
The box: everything that heats the air in it (core and copper, R_SEC, the bridge, the regulators and what they feed, the small transformer; not the LM3886s, whose heatsink stands outside) leaves through its walls
(ASSUMED 0.33 m2 at 4.5 W/m2 C from inside air to room) and by the air rising between the openings in base and lid, VENT cm2 clear in each, 90 mm apart. Until 2026-12-24 a flat 8 C was assumed.
Known gap: a steady overload above the current where the winding passes 150 C before the surface opens F4, up to the 2.1 x at which the fuses' sheet first promises an opening time. The box and the winding are measured on
the first build."""
import os, subprocess, sys, tempfile, numpy as np
NT, ZT, RATED = 25.4 / 120, 6.3 / 2.63, 11.8 / 2; RP, RS, RX = ZT / 2, ZT / 2 * 2 * NT ** 2, .215; MELT = {3.15: 38.15, 4: 69.1, 5: 111.0, 6.3: 198.5, 8: 341.5}; F1, F2 = [float(x) for x in sys.argv[1:3]] or (8.0, 5.0); W0 = 17.0; I8, I4, S8, S4 = [2 * x + .15 for x in (1.0, 1.06, 1.14, 1.22)]; DT, N0 = 10.0, 7.8; VENT, SMALL = 300.0, 3.0; HOLD, OPEN = 84.0, 99.0; bad = 0
def pulses(s): return float(np.exp(np.interp(np.log(s), np.log([.22, .29, .38, .48]), np.log([1e5, 1e4, 1e3, 1e2]), left=np.log(1e5), right=0.0)))
def many(s): n = pulses(s); return "100,000 or more" if n >= 1e5 else "under 100" if n < 100 else f"{float(f'{n:.1g}'):,.0f}"
def box(Q):   # the air in the box over the room, C
    d = 5.0
    for _ in range(300): d = .5 * d + .5 * Q / (.33 * 4.5 + 1200 * .6 * VENT * 1e-4 * np.sqrt(9.8 * .09 * d / (313 + d)))
    return d
def surface(W, ta=48.0, D=4.8 * .0254, HT=2.9 * .0254):
    af, sd, T = np.pi * D * D / 4, np.pi * D * HT, ta + 20
    for _ in range(200): x = max(T - ta, .1); hr = .9 * 5.67e-8 * ((T + 273) ** 2 + (ta + 273) ** 2) * (T + ta + 546); T = .5 * T + .5 * (ta + W / (af * (1.32 * (x / D) ** .25 + hr) + sd * (1.42 * (x / HT) ** .25 + hr)))
    return T
def heat(i, r, share):   # C per second in a winding's copper with nothing carried off: its loss over its heat capacity; the copper's mass from the rated loss at 4 A/mm2 (the least copper a toroid is wound with)
    m = share * W0 / ((4e6) ** 2 * 1.9e-8 / 8960); return i * i * r / (m * 385)
def tmax(i, IF):   # the longest opening time the sheet allows
    x = i / IF; return np.inf if x < 2.1 else float(np.exp(np.interp(np.log(x), np.log([2.1, 2.75, 4, 10]), np.log([120, 10, 3, .3]))))
def run(mains, phase, amps, T, fault="", c=12e-3, save=10e-6, rxa=RX):
    v = np.sqrt(2) * 120 * mains; f = tempfile.mkdtemp()
    t = f"""* mains side
.model DB D(IS=2e-9 N=1.75 RS=0.012)
VM m 0 SIN(0 {v:.3f} 60 0 0 {phase})
RP m p {RP}
EA a0 0 p 0 {NT}
EB 0 b0 p 0 {NT}
FA p 0 VIA {NT}
FB p 0 VIB {-NT}
VIA a0 a1 0
VIB b0 b1 0
RSA a1 as {RS}
RSB b1 bs {RS}
RXA as a {rxa}
RXB bs b {RX}
D1 a bp DB
D2 b bp DB
D3 bn a DB
D4 bn b DB
CP bp cp {c}
RCP cp 0 10m
CN bn cn {c}
RCN cn 0 10m
BQ bp bn I={amps}*min(1,max(0,v(bp,bn)/20-1))
{fault}
.options method=gear reltol=1e-4 abstol=1e-9
.save i(VM) i(VIA) i(VIB) v(bp) v(bn)
.tran {save:g} {T} 0 10u uic
.control
run
wrdata {f}/o.txt i(VM) i(VIA) i(VIB) v(bp) v(bn)
.endc
.end
"""
    open(f + "/c.cir", "w").write(t); o = subprocess.run(["ngspice", "-b", f + "/c.cir"], capture_output=True, text=True, timeout=600); z = np.loadtxt(f + "/o.txt"); assert z[-1, 0] > .99 * T, o.stderr[-300:]
    return z[:, 0], -z[:, 1], z[:, 3], z[:, 5], z[:, 7], z[:, 9]
def rms(t, x, t0): k = t >= t0; return float(np.sqrt(np.trapezoid(x[k] ** 2, t[k]) / (t[k][-1] - t[k][0])))
def check(ok, s): global bad; bad += not ok; print(("  ok    " if ok else "  FAIL  ") + s, flush=True)
if __name__ == "__main__":
    t, p, a, b, bp, bn = run(1, 90, 0.0, .5); e = np.abs(p - NT * (a - b)).max(); check(e < 1e-3 * np.abs(p).max() and 34 < bp[-1] < 36, f"the deck itself: no load at 120 V, the reservoirs at {bp[-1]:.1f} / {bn[-1]:.1f} V; the primary's current is the secondaries' by the turns ratio within {e:.1e} A of {np.abs(p).max():.0f}")
    for m in (.9, 1.1):
        for ph in (90, 0):
            t, p, a, b, *_ = run(m, ph, .2, .3); q = float(np.trapezoid(p * p, t)); s = max(float(np.trapezoid(x * x, t)) for x in (a, b)); mg = (np.sqrt(2) * 120 * m / RP) ** 2 * .5 / 60 / 2
            s1, s2 = (q + mg) / MELT[F1], s / MELT[F2]; check(min(pulses(s1), pulses(s2)) >= 3000, f"on at {120 * m:.0f} V, {ph} deg: primary {np.abs(p).max():.0f} A at most, {q:.1f} A2s, with the core's bound {mg:.1f} together {s1:.0%} of F1's melting: {many(s1)} such switch-ons; F2, F3 {s2:.0%}: {many(s2)}; the bridge's peak {max(np.abs(a).max(), np.abs(b).max()):.0f} A of its 200")
    for nm, f in (("a reservoir shorted", "RF bp 0 5m"), ("a bridge diode shorted", "RF a bp 5m"), ("the secondaries' leads shorted together after F2 and F3, ahead of R_SEC", "RF as bs 5m")):
        for m in (.9, 1.1):
            t, p, a, b, *_ = run(m, 90, .2, .4, f, save=20e-6); r = [rms(t, x, .3) for x in (p, a, b)]; w = max(r[1:]); t1, t2 = tmax(r[0], F1), tmax(w, F2); h = lambda T: max(heat(r[0], RP, .5), heat(w, RS, .25)) * T
            T = min(t1, t2); check(h(T) <= 60, f"{nm}, {120 * m:.0f} V: primary {r[0]:.0f} A rms, worse secondary {w:.0f} A: F2 or F3 opens in {1e3 * MELT[F2] / w ** 2:.0f} ms (melting I2t), {T:.2f} s at the longest, the hottest winding {h(T):.0f} C up (60)")
            if "leads" in nm: print(f"        the same short ahead of F2 and F3, so by F1 alone, not judged: {1e3 * MELT[F1] / r[0] ** 2:.0f} ms, {h(MELT[F1] / r[0] ** 2):.0f} C up; {t1:.2f} s at the very longest, {h(t1):.0f} C up")
    lone = (1.5 * F1) ** 2 * ZT
    print(f"  F1 alone against a slow overload: it may hold {1.5 * F1:.1f} A for ever, copper loss {lone:.0f} W, {lone / W0:.1f} x the rated: the winding burns before the fuse opens")
    # one side's R_SEC open (both of its pair): the other half winding feeds both rails. An end is asked for (decided 2026-12-24): F2 or F3 opens, or the cutoff does, or the winding stays at or under 150 C
    core = 3 * (132 / 120) ** (np.log(8 / 3) / np.log(140 / 120))
    for nm, i in (("8 ohm, the hardest playing", I8), ("8 ohm, the hardest sine", S8), ("4 ohm, the hardest sine", S4)):
        t, p, a, b, bp, bn = run(1.1, 90, i, 1.0, rxa=1e7); q, s = rms(t, p, .7), rms(t, b, .7); cu = q * q * RP + s * s * RS; d = 40 + box(core + cu + s * s * RX + 2 * i + 10 + SMALL); hot = surface(core + cu, d); w = [hot + 2 * x * (core + cu) / N0 for x in (DT, 13)]   # twice the usual rise over the surface: all of it in half of the winding
        check(w[1] <= 150 and s * s * RX <= 2 * np.interp(d, [40, 70, 250], [10, 8.4, 0]), f"one side's resistors open, {nm}, 132 V, {i:.2f} A a rail: the other secondary carries {s:.2f} A ({s / F2:.0%} of F3, which may hold it for ever), its resistors {s * s * RX:.1f} W; copper {cu:.1f} W, the surface at {hot:.0f} C (F4 {'opens or may' if hot > HOLD else 'holds'}), the winding at {w[0]:.0f} to {w[1]:.0f} C (150)")
    s = s_ = 1.5 * F2; pr = 2 * NT * s; pw = pr ** 2 * RP + 2 * s ** 2 * RS; check(pw <= 1.44 * W0, f"with F2, F3: the most the secondaries can pass for ever is {s:.1f} A each ({s / RATED:.2f} x rated), copper loss {pw:.0f} W, {pw / W0:.2f} x the rated (1.44)")
    core = 3 * (132 / 120) ** (np.log(8 / 3) / np.log(140 / 120))   # 3 W at 120 V, 8 W at 140 V
    def state(i):   # a rail's current, 132 V, a 40 C room -> primary and secondary A, one R_SEC's W, the heat in the box, the box, the surface, the winding's rise over it per C of DT
        t, p, a, b, bp, bn = run(1.1, 90, i, 1.0); q, s = rms(t, p, .7), max(rms(t, a, .7), rms(t, b, .7)); cu = q * q * RP + 2 * s * s * RS; rr = s * s * RX; k = t >= .7; v = np.trapezoid(bp[k] - bn[k], t[k]) / np.ptp(t[k])
        Q = core + cu + 2 * rr + 2 * i * 1.0 + .15 * v + SMALL; d = box(Q); return q, s, rr, Q, 40 + d, surface(core + cu, 40 + d), (core + cu) / N0, cu
    for nm, i, kind in (("8 ohm, the hardest playing", I8, "normal"), ("4 ohm by mistake, the hardest playing", I4, "mistake"), ("8 ohm, the hardest sine", S8, "sine"), ("4 ohm, the hardest sine", S4, "fault")):
        q, s, rr, Q, tb, hot, g, cu = state(i); print(f"        {nm}, 132 V, 40 C, {i:.2f} A a rail: primary {q:.2f} A, each secondary {s:.2f} A; core {core:.1f} W, copper {cu:.1f}, each R_SEC {rr:.1f}, in the box {Q:.0f} W in all: its air at {tb:.0f} C")
        check(q <= F1 and s <= F2, f"  the fuses: {q / F1:.0%} of F1, {s / F2:.0%} of F2 and F3 (100 %)"); w = hot + DT * g, hot + 13 * g; lim = 100 if kind == "normal" else 150
        check(w[0] <= lim and w[1] <= 150, f"  the winding at {w[0]:.0f} C, {w[1]:.0f} at the most the first-board check allows ({lim})")
        if kind != "fault": m_ = 10 if kind == "normal" else 0; check(HOLD - hot >= m_, f"  F4: the surface at {hot:.0f} C, {HOLD - hot:.1f} C under what it holds ({m_})")
        r2 = 2 * np.interp(tb, [40, 70, 250], [10, 8.4, 0]); check(r2 >= 2 * rr, f"  R_SEC: {rr:.1f} W in two AC10 good for {r2:.1f} W together at {tb:.0f} C, {r2 / rr:.1f} x (2)")
    for m in (.9, 1.1):
        t, p, a, b, *_ = run(m, 90, .2, .3); e = max(float(np.trapezoid(x * x, t)) for x in (a, b)) * RX; check(e / 2 <= .5 * 56, f"R_SEC at switch-on, {120 * m:.0f} V: {e:.1f} J in the pair, {e / 2:.1f} each of the 56 its sheet allows in one pulse")
    tb = 40 + box(core + pw + 2 * s_ ** 2 * RX + 30)
    for dt, wh in ((DT, "assumed"), (13., "the most the guide allows")):
        g = (core + pw) / N0; w = OPEN + dt * g; check(w <= 150, f"F4 opens at the latest with the surface at {OPEN:.0f} C; in the overload F2 and F3 let pass for ever, core and copper {core + pw:.1f} W: with {dt:g} C between surface and winding at {N0} W ({wh}), {dt * g:.0f} C here and the winding at {w:.0f} C (150)")
        x = 1.5 * np.sqrt(((150 - OPEN) * N0 / dt - core) / pw); print(f"        the known gap, at {dt:g} C: a steady overload from {x:.2f} x F2's rating ({x * F2:.1f} A in each secondary), where the winding passes 150 C before F4 opens, to 2.1 x ({2.1 * F2:.1f} A), where the fuse's sheet promises 120 s")
    print(f"        the slow overload F2 and F3 let pass for ever: the surface would reach {surface(core + pw, tb):.0f} C, so F4 ends it")
    print(f"mains_side, F1 T{F1:g}A, F2 and F3 T{F2:g}A:", f"{bad} FAIL" if bad else "PASS"); sys.exit(bool(bad))
