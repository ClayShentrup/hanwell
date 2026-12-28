"""Hanwell, solid state: every part value in one place. Writes source/dsp/HanwellCircuit.h (the plug-in simulates these
values) and builds the ngspice netlist of the same circuit for any knob setting (hanwell_cir()).

The design translates each stage of a classic British valve preamp and a 50 W push-pull power section into J201 JFET stages with
matching transfer curves (spice/candidates.json, spice/pi_match.json, spice/pwr_match.json), joined by networks whose
ratios absorb each stage's level scale, then drives the speaker from a class AB power amp (LM3886) whose output
impedance and feedback reproduce how a valve output stage works into a real speaker."""
import json, os, math
E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
E12C = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
def snap(v, series=E24): return min((m * 10 ** e for e in range(-12, 8) for m in series), key=lambda x: abs(math.log(x / v)))
H = os.path.dirname(os.path.abspath(__file__))
cand = json.load(open(f"{H}/spice/candidates.json"))
PI = json.load(open(f"{H}/spice/pi_match.json"))
PW = json.load(open(f"{H}/spice/pwr_match.json"))
def pick(stage, vdd, rd, rs): return next(c for c in cand[stage] if c["vdd"] == vdd and c["rd"] == rd and c["rs"] == rs)
V1 = pick("V1", 30, 39e3, 1200); COLD = pick("cold", 30, 68e3, 1500); V2A = pick("V2a", 30, 100e3, 3900)

D = {}
# supplies: +/-34.4 V unregulated from a 2 x 25 VAC toroid (as a source: VNL behind RSRC below; 10 mF per rail); +30 V regulated preamp rail
# from its own winding; the "JFET rail" for the phase inverter and power-character stages fed from the + rail through
# 470R into 560 uF, so it follows the power supply (and the Sag circuit) the way a valve amp's later stages do
# (1.4, 2026-12-16, the family rule: no JFET drain load, tail or gate bias straight from a regulator) each J201 on the +30 V rail
# (V1's, the cold clipper's and V2a's drain loads, the follower's drain) has its own drain feed R_DF / C_DF from the LM317's output:
# the LM317's RMS output noise (TI SLVS044X: 0.003 % of VOUT, 10 Hz-10 kHz, typ; 900 uV at 30 V, 9 uV/rtHz, CADJ credited with
# nothing) put V1's drain 26 dB above V1's own noise at Gain 10 (1.3.1 too, built to its parts list); the feed's 1.54 Hz corner takes
# white rail noise down 64 dB A-weighted, 53 dB flat 20 Hz-20 kHz. R_DF's drop
# is 19-84 mV (the stages' 0.09-0.38 mA), under a tenth of the LM317's own +-4 % setting tolerance. The power-character gate bias
# (PW_BIAS) is a divider from the same rail, R_VBT over R_VBB, with C_VB across R_VBB (its own RC, 1.1 Hz).
D.update(R_DF=220.0, C_DF=470e-6, R_VBT=100e3, R_VBB=3.09e3, C_VB=47e-6)   # 100k / 3.09k: 0.897 V on the 29.93 V rail against PW_BIAS 0.9 (3 mV, far inside the J201s' spread)
# (1.4, decisions 2026-12-16) the regulators as parts. Each is an LM317 (LM337 for the negative) with its divider R1
# (output to ADJ) and R2 (ADJ to ground), ADJ current 50 uA (LM337 65 uA) typ, CADJ 10 uF across R2 with its protection diode (ADJ to
# OUT; a 1N4007), 10 uF on the output; dropout REG_VDO as a range (typ to the sheet's worst over current and temperature); R1 120 ohm
# for the sheet's 10 mA minimum load. CADJ is fitted for the ripple rejection the sheet states and credited with no noise (decided).
#   +30 V preamp rail (the J201 drains, drain feeds, gate bias): from its own small 28 V transformer's reservoir (VAUX_DC, its mean at 120 V,
#     verify/aux_supply.py; AUX_TX below), an LM317HV, R2 2.74k: 29.93 V nominal (PRE_VDD is that value).
#   +-15 V (decided 2026-12-16, replacing the mid-rail: the preamp's op-amps on a split supply about true ground) from the main reservoirs
#     (ahead of the Sag pass devices, so Sag never moves them), R2 1.32k: 15.07 V nominal; the servo's op-amps on the regulators'
#     outputs directly, the preamp's (and the sense amps') behind R_OPF / C_OPF per rail. One pair serves both: the hiss stays under 1.3.1's
#     in every audible third octave, and what the servo's current puts on the preamp's rails is @@SERVO@@ dB under the signal at the phase inverter (a held chord at Sag 10).
D.update(REG_VREF=1.25, REG_IADJ=50e-6, REG_IADJ_N=65e-6, REG_R1=120.0, REG_R2_PRE=2.74e3, REG_R2_OP=1.32e3, REG_CADJ=10e-6, REG_COUT=10e-6,
         REG_VDO=(2.0, 3.0), VAUX_DC=44.1, R_OPF=2.2, C_OPF=1000e-6)
# THE TRANSFORMERS (2026-12-24), from their makers' sheets; hw/winding_check.py holds the netlist to them. Until then the +30 V rail was drawn from a 28 V winding of the 300 VA toroid that no such toroid has.
#   main: Antek AN-3225, 25.4 V at no load at 120 V, all windings 6.3 V / 2.63 A = 2.40 ohm seen from the primary (short-circuit test), half of it taken as the primary's: a secondary while both conduct sees
#   its own half and the primary's twice, 0.215 ohm. +30 V: Triad FS28-085-C2, 2.5 VA, 2 x 14 V in series, 25 % regulation, inherently limited (no fuse), into an LM317HV (verify/aux_supply.py)
#   In each secondary, after its fuse: R_SEC, two 0.43 ohm wirewounds (Vishay AC10) in parallel (0.22 ohm decided 2026-12-24): it holds the fuses' and the winding's current down at the true worst case (Treble 0, Feedback 0, everything else up).
R_SEC = 0.43 / 2
MAIN_TX = dict(part="AN-3225", primary=120.0, windings=dict(sec1=(25.4, 0.215), sec2=(25.4, 0.215)))
AUX_TX = dict(part="FS28-085-C2", primary=115.0, v_full=28.0, i_rated=0.085, windings=dict(series=(28.0 * 1.25 * 120 / 115, 28.0 * 0.25 / 0.085)))
WINDINGS = dict(VMNA=("main", "sec1"), VMNB=("main", "sec2"), BMNA=("main", "sec1"), BMNB=("main", "sec2"), VNLP=("main", "sec1"), VNLN=("main", "sec2"), VAUX=("aux", "series"), BAUXW=("aux", "series"))   # the netlist's source: transformer, winding
def reg_vout(r2, iadj=50e-6): return D["REG_VREF"] * (1 + r2 / D["REG_R1"]) + iadj * r2
# (1.4, 2026-12-16) THE LM3886s' QUIESCENT CURRENT, sourced (it was IQ = 0.06 A per rail for both chips since v1.1, no source: 0.6 x the
# sheet). TI SNAS091C (May 1999, rev. March 2013), page 9, Figure 6 "Supply Current vs Supply Voltage", the T_C = 25 C curve, read
# from the page rendered at 300 / 600 dpi (axes 0-40 +-V by 0-80 mA): 0 at +-3.8 V, 9.2 mA at +-8.1 V
# (the knee), the step to 35.6 mA at +-8.5 V, then straight to 51.8 mA at +-40 V (0.514 mA/V; extended at that slope above +-40 V, a
# stated assumption). Per chip, the total supply current (it flows from V+ to V-). SHAPE FROM THE FIGURE, LEVEL FROM THE TABLE (the
# the family's rule, 2026-12-16): the table (p. 5, "Total Quiescent Power Supply Current", at +-28 V: 50 mA typ, 85 mA max) is the
# stated level; the figure, read by eye, reads 45.6 mA there. So the typical curve is the figure's shape scaled through 50 mA at +-28 V
# (x 1.0962: 53.6 mA a chip at the idle +-34.4 V), and the corner lm3886_iq(v, "max") the same shape through 85 mA at +-28 V
# (x 1.8636: 91.1 mA at +-34.4 V), an upper bound for hold-up, decay and mute-timing rows (the netlist's named corner lm_iq="max").
# (re-read 2026-12-16 at 600 dpi, line centers, +-0.1 V / 0.5 mA: the knee 9.2 mA at +-8.1 V and the step's top 35.6 mA at +-8.5 V; the
# 300 dpi reading had 8.0 / 8.4)
LM3886_IQ_FIG6 = ((0.0, 0.0), (3.8, 0.0), (8.1, 9.2e-3), (8.5, 35.6e-3), (40.0, 51.8e-3), (60.0, 62.09e-3))   # the figure, as read
_FIG6_AT28 = 35.6e-3 + (51.8e-3 - 35.6e-3) * (28.0 - 8.5) / (40.0 - 8.5)   # 45.63 mA
LM3886_IQ_TYPK = 50e-3 / _FIG6_AT28
LM3886_IQ_MAXK = 85e-3 / _FIG6_AT28
def lm3886_iq(vpm, corner=None):   # one chip's quiescent supply current (A) at +-vpm volts (half the total supply), table-anchored
    import numpy as _np
    x, y = zip(*LM3886_IQ_FIG6)
    return float(_np.interp(abs(vpm), x, y)) * (LM3886_IQ_MAXK if corner == "max" else LM3886_IQ_TYPK)
# THE RESERVOIRS AS A SOURCE (VNL behind RSRC; refitted 2026-12-24): their mean against the rail current on the AN-3225 with R_SEC and the GBU8D's curve, 0.107 to 2.4 A a rail: 34.41, 33.91, 33.25, 32.60, 31.85, 31.19,
# 30.58, 30.02 V at 0.107, 0.25, 0.5, 0.8, 1.2, 1.6, 2.0, 2.4 A; the line below is within 0.25 V of all of them (0.06 dB of the rail). Until then 34.5 V behind 0.4 ohm: 3 V too high at 2 A.
VNL_, RSRC_ = 34.38, 1.91
SAG_DSTAND_ = 1.15   # the Sag devices' standing drop (its reasons are in the Sag block)
def _iq_idle():   # both chips at the idle rail: the reservoir VNL - RSRC x IQ, less the Sag pass devices' standing drop
    iq = 0.1
    for _ in range(20): iq = 2 * lm3886_iq(VNL_ - RSRC_ * iq - SAG_DSTAND_)
    return iq
D.update(VNL=VNL_, RSRC=RSRC_, R_SEC=R_SEC, CRES=10e-3, IQ=_iq_idle(), PRE_VDD=reg_vout(D["REG_R2_PRE"]), RFEED=470.0, CJ=560e-6, EMU_DIV=1.0, EMU_DIV_R=100.0, EMU_DIV_C=47e-6, EMU_DIV_LOAD=60e3)
# Sag: the supply's source impedance. A valve amp's supply is a reservoir capacitor behind a rectifier and a transformer
# with real resistance: playing draws it down (dV/dt = I / C), it settles R x I below the no-load voltage while the load
# lasts, and it comes back as the playing eases, with the reservoir's time constant R x C, the same way down and up. The
# 10 mF reservoir here is stiff, so the Sag circuit puts that impedance back:
#   each rail reaches the LM3886s through a pass device, servoed by an op-amp so that the rail is the reservoir's voltage less a
#     droop voltage D plus a standing drop SAG_DSTAND, at every Sag setting: (1.4, decisions 2026-12-14/15) the
#     pass devices are Linear FETs (IPB017N10N5LF, a rated DC linear safe-operating area) on both rails, the + rail's a source
#     follower with its gate lifted from an auxiliary supply 12 V above the reservoir; there is no Sag-0 relay: at Sag 0 D is
#     0 and the rail sits SAG_DSTAND under the reservoir, so the knob is continuous through 0 (until 1.4, IRF9540N / IRF540N
#     and a bypass relay at Sag 0);
#   D: the rail's share of the LM3886s' output current (1.4: read from their cold-end shunts, LM_RS), amplified so it reads
#     R ohms (R set by the Sag pot: 1.4 a 22k linear module with SAG_RPAR across it, SAG_REFF at 10; until 1.4
#     a digital pot), through an RC of SAG_TAU: D follows R x I with the
#     reservoir's time constant, falling and recovering alike (an emulated R x C), limited to SAG_DMAX (the clamp, below);
#     the pass devices' on-resistance never sets the drop (the pass-device rule, 2026-12-15): RDS(on) at most 1.7 mOhm at 10 V
#     gate drive, at most 2.0x that at Tj 175 C (the sheet's Diagram 9), times the worst peak a device carries (both channels
#     into the 6.4 ohm minimum load at clipping, 2 x 34.5 / 6.4 + IQ = 10.8 A) is 37 mV, under the 1.15 V standing drop, so
#     the model has no on-resistance term;
#   (1.4, decision 2026-12-16) the clamp: the droop amplifier's output is clamped at a quarter-scale 4.00 V
#     reference, so D never exceeds SAG_DMAX = 16 V. It is a working part of the circuit, not protection only: it is reached on
#     a sustained full-power chord at Gain, Master and Sag 10 (the Linear-FET operating points, 2026-12-14). Its job is to keep
#     deep Sag a squash and never a dropout (the rails at the limit against the LM3886's under-voltage figures: owed with the
#     parts circuit, as are the reference's part and its rail);
#   so with Sag up the rails sit lower while the power section is worked (and the JFET rail, fed from the + rail, follows):
#     the amp breaks up earlier when you dig in, feels spongier, the notes hang on longer, and steady playing browns out
#     (at Gain 4, Master 8, Feedback 3: about 4.8 dB at Sag 10). Nothing swells: the rail recovers only as fast as the load
#     falls away.
# Until 1.3 the droop charged through an ideal diode in 2 ms and leaked back over 0.1 s: a peak detector, which held the
# rail down after each pick attack and let it come back while the note decayed, so held notes swelled.
# 1.3's law (decision, as Rindu's): the travel is spent evenly in brown-out, about 1.2 LU per quarter at Gain 4,
# Master 8, Feedback 3 (4.8 dB at 10): subtle in the lower half, dramatic at the top, where the drooping rail meets the swing
# and the playing breaks up; until then Sag 10 was 9.4 ohm and its first three quarters did little.
# The servo's range (SAG_DMAX) is 12 V (it was 16): at Gain 10 / Master 10 / Sag 10 a hard chord's droop, recovering as the
# chord died while the output was still clipped, swelled the level 1.35 dB (the suite allows 1.0); capped at 12 V it is 0.86, while
# at Gain 4 / Master 8 the brown-out keeps 4.1 dB at Sag 10 and every quarter still moves (the last by 4.8 dB of THD).
# (1.3's power staging, 2026-11-29) re-derived where Sag works now, Gain 6 / Master 10 / Feedback 1.88 (the follower's divider keeps
# the power section linear through Master 8): there the 12 V servo range clamped the droop from about 12 ohm, so the law's last
# quarter (10.7 -> 13.3 ohm) was dead and the first two moved under 1 LU. On an identity sweep (0-40 ohm, the range 24 V) the
# brown-out runs smoothly with R (0.4 / 1.5 / 3.4 / 5.2 LU at 4 / 8 / 12 / 16 ohm); the law (a monotone cubic through the quarters,
# C1) puts 1.2 LU in each quarter: 7.2 / 10.0 / 12.5 / 15.1 ohm, with the servo's range 16 V so it never clamps there. Steady level
# -5.1 dB at Sag 10 (the range check allows 6.5), soft-pick THD -21.0 / -18.5 / -15.5 dB at Sag 0 / 5 / 10, the held-chord tail
# slower; the pump check (Gain 2-10, Master 3-10, Feedback 0 / 10, Clip 0 / 10) adds at most 0.41 dB of rise (limit 1.0)
# (1.4, decision 2026-12-14: depth) SAG_REFF 17.5 (15.1 until then) and the law a custom-taper 10k module (until 2026-12-24; its quarters 4.26 / 6.25 / 8.333,
# tenths of the module's resistance at the quarters; until then a 10k linear rheostat with 15k across it, 3.57 / 6.25 / 8.33): judged by the
# sustained level against Sag 0 at Gain 8, the note train, 1.4 at 17.5 sits nearest 1.3.1 over the whole region (within 0.2 dB at Master 10
# from Sag 5 up); 1.3.1's extra contrast between Master 8 and 10 came partly from its speaker DC, which 1.4 does not copy, and a droop
# dead zone would be a contrivance. The first quarter is lifted to close Sag 2.5 at Master 10.
# (1.4, decision 2026-12-14: the droop in real parts) D is read from the LM3886s' own cold-end shunts (each rail its half
# of both channels' output current: no quiescent current, no JFET-rail feed), and the servo holds a deliberate standing drop SAG_DSTAND
# (set at the bench) so that it never saturates: with 0.1 % difference-amp resistors and every op-amp at its worst offset it would
# otherwise sit hard on at rest in half the corners and take 5 ms to come out at the first hard note, 3 V short of D
# The drop is then D + SAG_DSTAND at every Sag setting (relay-less), D at most SAG_DMAX.
# (decided 2026-12-24) the custom tapers (Bass, Presence, Master) are smooth: monotone cubics, no straight lines between knots.
# (1.4, the family check 2026-12-16, from UH-20's Sag) LEAKAGE AT 70 C: the netlist's named corner leak="70C" (netlist.py)
# puts each part's data-sheet maximum leakage at 70 C on the nodes where it is not negligible (the paper check: the error amp's
# anti-windup diode, the precision rectifiers' and the clamp's diodes in the Sag servo; the Clip DC network's electrolytics). Provenance:
#   1N4148: IR <= 25 nA at VR 20 V, 25 C; <= 50 uA at 20 V, 150 C (Vishay / onsemi 1N4148 sheets). At 70 C 0.57 uA (leak.py's rule: the
#     larger of the log line between the two and doubling per 10 C, at most the hotter maximum; the line alone, 0.39, until 2026-12-25); the sheet gives nothing under 20 V,
#     so the 20 V figure is taken at any reverse bias over 0.1 V.
#   BAV199 (the Sag servo's rectifiers, one series pair each, and its anti-windup diodes, one half each: decision 2026-12-16):
#     IR <= 5 nA at 75 V, 25 C; <= 80 nA at 75 V, 150 C (Nexperia BAV199). At 70 C 80 nA by the same rule, the hotter
#     maximum (13.5 by the line alone until 2026-12-25; the paper figures here are for that, the ceiling's in brackets are now the ones that count). Paper, 70 C: the anti-windup half leaks into the PI summing node (100k inputs; drop error
#     4 x 100k x I) 5.4 mV, inside the 10 mV calibration step (ceiling 32 mV; a 1N4148 there: 154 mV); the rectifiers 0.135 mV each, 4.7 mV
#     of drop at Sag 10 (both channels, taper 4.375, x 4; ceiling 28 mV). The
#     10k-input / 22k + 6.8 nF alternative fails both of the conditions set for it: the D input is the follower through the clamp's 1k
#     (SAG_RCL), not an op-amp output (10k there takes 9 % off D), and the clamp sinks its current through that 1k (up to 9.5 mA; 100 ohm
#     would be 95 mA), and the standing-drop injection SAG_RBIAS would load the trimmer's 100k / 1k divider ten times harder.
#   (History: the stages KM, KE left with the hold's one-module divider, 2026-12-23.) The Clip's hold and ear Gain-shaft module stages (KM, KE: one dual) are OPA2140s (decision 2026-12-16: the far ends of the Clip DC
#     network held near zero by the circuit, not by a leakage requirement). Paper, the Clip
#     0 <-> 1 step at J2's gate on leak="70C" at every op-amp's sheet maximum over temperature (OPA2134 Vos 3.5 mV, Ib 5 nA; OPA2140
#     0.22 mV, 3 nA), worst signs: as built 8.4 mV (the modules' DC gain rises to 1.3 / 2.2 with leaky legs: KE 2.4, KM 2.1, OH 1.7 mV,
#     BU5's Ib x 10M 0.8); KE alone 6.1; KM + KE 4.1; + OH 2.5; all six 2.0. Lowering BU5's 10M (it sets 0.34 Hz with the 47 nF film and
#     loads the Gain wiper by 0.25 %) to 1M needs 470 nF PET for the same corner, loads the wiper 2.5 % (about 0.2 dB on the Gain law) and
#     buys 0.4-0.6 mV: not taken. Without leakage the same model gives 3.5 mV (BEB's 3 nA x the 1M tap), the 125 C-maximum figure above.
#   Bipolar electrolytic (Nichicon UEP): <= 0.03CV or 3 uA, whichever is greater, after 5 minutes at rated voltage, 20 C; x 3.5 at 70 C
#     (Nichicon CAT.8101C 2-5-2: 2-3x at 65 C, 3-5x at 85 C; the upper bounds interpolated); below rated voltage taken linear in the
#     voltage (a bound: CAT.8101C Fig. 2-2's leakage falls faster than the voltage below rating; the sheet guarantees nothing lower).
# (decision 2026-12-16: the 150 C maximum is not a 70 C bound) a diode's 70 C figure is the log-linear interpolation
# between its sheet's two maxima (25 C and 150 C at the same reverse voltage), stated as that; the 150 C maximum is the ceiling beside it.
_ilin = lambda i25, i150, t=70.0: i25 * (i150 / i25) ** ((t - 25) / 125)
#   BC556B (the mute hold's follower): ICES <= 100 nA at VCES -40 V, 25 C; <= 4.0 uA at -20 V, 125 C (onsemi BC556B/D rev. 3, March 2007,
#     p. 2; no obsolete stamp on that revision): 0.53 uA at 70 C, interpolated (the points at different VCES).
#   BC546B (the NPN complement, a mute-hold candidate): ICES <= 15 nA at VCE 70 V, 25 C; <= 4.0 uA at 30 V, 125 C (onsemi BC546/D rev. 8,
#     August 2021, stamped OBSOLETE on its first page: its figures carry the analysis, so labeled): 0.185 uA.
# (2026-12-16) the figures now come from the family's one table, leak.py (UH-20's, copied unedited from
# UH-20's hardware/spice/leak.py, sha256 2df7fd67... (v3); its provenance strings carry the sheet points above, from Hanwell's citations).
import leak as _LK
LEAK70 = dict(I_D1N4148=_LK.leak_amps("D1N4148", "sheet70"), I_BAV199=_LK.leak_amps("BAV199", "sheet70"),
              CEIL_D1N4148=_LK.sheet_max("D1N4148", 150.0), CEIL_BAV199=_LK.sheet_max("BAV199", 150.0),
              I_BC556B=_LK.leak_amps("BC556B", "sheet70"), I_BC546B=_LK.leak_amps("BC546B", "sheet70"),
              UEP_HOT=_LK.CAP["UEP"]["hot"][70.0], UEP_K=_LK.CAP["UEP"]["k"], UEP_MIN=_LK.CAP["UEP"]["floor"])
# (2026-12-25) THE HOT CORNER COUNTS EVERY SEMICONDUCTOR. Until now it carried the Sag rectifiers' diodes and the capacitors only, and said nothing of the rest. netlist.py now looks at each diode, transistor and
# JFET it built: a model in LEAK_SEMI gets its element, a part in LEAK_NONE has its reason, anything else stops the build. leak.py's figures first; these from the makers' sheets, read 2026-12-25:
#   BAV99: onsemi BAV99LT1/D rev. 14 (September 2026), p. 2: IR 1.0 uA max at 100 V, 25 C; 30 uA max at 25 V, 150 C (different voltages: taken as printed): 23 uA at 70 C
#   1N4007: onsemi 1N4001/D rev. 18 (June 2024): 10 uA max at 25 C, 50 uA at 100 C, both at 1000 V: 50 uA at 70 C
#   PN4338 (InterFET IF35007.R01): IGSS 0.1 nA max at 25 C, 100 nA at 150 C, both at VGS -30 V. 2.3 nA at 70 C (doubling; the line gives 1.2)
#   IPB017N10N5LF (Infineon rev. 2.3): IDSS 10 uA max at 25 C, 100 uA at 125 C, 100 V: 100 uA at 70 C; IGSS 5 uA max at 25 C, no hot point: doubled per 10 C, our assumption, not the sheet's
#   GBU8D (onsemi GBU8B/D rev. 3, the same part from a second maker): 5 uA max at 25 C, 500 uA at 100 C a diode, at 200 V: 113 uA at 70 C
_P2 = lambda t0, a0, t1, a1, t=70.0: min(max(a0 * (a1 / a0) ** ((t - t0) / (t1 - t0)), a0 * 2 ** ((t - t0) / 10)), a1)   # leak.py's rule
LEAK_SEMI = {m: ("D", _LK.leak_amps(m, "sheet70")) for m in ("D1N4148", "BAV199", "BZX79C12", "BZX79C15")}
LEAK_SEMI.update(DBRG=("D", _P2(25, 5e-6, 100, 500e-6)), BAV99=("D", _P2(25, 1e-6, 150, 30e-6)), D1N4007=("D", _P2(25, 10e-6, 100, 50e-6)), Q2N5551=("NPN", _LK.leak_amps("Q2N5551", "sheet70")), Q2N5401=("PNP", _LK.leak_amps("Q2N5401", "sheet70")),
                 QREF=("NPN", _LK.leak_amps("Q2N3904", "sheet70")), J201MX=("JFET", _P2(25, 0.1e-9, 150, 100e-9)), MLF12N=("MOS", (_P2(25, 10e-6, 125, 100e-6), 5e-6 * 2 ** 4.5)))
# the op-amps' input current over temperature, the sheets' maxima (OPA2134 +/-5 nA to 85 C, OPA2140 +/-3 nA to 125 C, OPA2182 +/-1 nA, 0 to 85 C, OPA1612 350 nA to 85 C): at the + input, or at the - input where the + one is ground; all into
# the inputs, or all out of them (leak_ib "-"): a check runs both and takes the worse
LEAK_IB = {8e6: 5e-9, 11e6: 3e-9, 5e6: 1e-9, 40e6: 350e-9}   # by the macro's gain-bandwidth, which names the part (parts_check.py)
LEAK_NONE = {   # element name (a pattern) -> why the hot corner gives it no element
    r"D[UD]1_\d+": "the strings' LEDs: reverse-biased by the other string's forward drop, 1.6 to 2.7 V, where the sheet gives no figure (10 uA max at 6 V). Bounded by a run instead: at 0.113 uA each, from 0.1 V up, 1N4007s alike, the level moves under 0.1 dB and no third octave within 30 dB of the loudest by 0.5 dB. The parts check in the guide holds them to that (5 nA at 25 C, doubling every 10 C: 0.113 uA at 70 C)",
    r"DU[23]_\d+": "the strings' 1N4007s: the same run and the same parts check (the sheet gives a leakage only at 1000 V)",
}
def leak_r_pp(c):   # polypropylene (C1, 220 nF ahead of the Gain pot): 100 Gohm at 20 C up to 0.33 uF (WIMA MKP 2 and MKP 4 sheets) against the PET film's 15, the same factors for age and heat
    return min(100e9, 30000.0 / c) * 0.5 / 25   # 30000 s above 0.33 uF
def leak_r_film(c):
    """the leak corner's resistance across a PET film: 25 C minimum 15 Gohm up to 0.33 uF, 5000 Mohm uF above (KEMET R82), x 0.5 after endurance, / 25 at
    85 C (the 2026-12-15 leakage audit's basis; taken at 70 C too, the worse side)"""
    return (15e9 if c <= 0.33e-6 else 5000e6 / (c * 1e6)) * 0.5 / 25
import re
# Every electrolytic by maker and type, with that sheet's leakage at 20 C: after 2 minutes (Panasonic), 1 minute (UES) or 5 (LGU) at the rated voltage, C in uF, V in volts, uA. No sheet gives a figure at 70 C. The factor is Nichicon's
# general guide's, for aluminum electrolytics as a kind, not a series' own (Technical Notes CAT.8101C, 2-5-2: "2~3 times at 65 C and 3~5 times at 85 C"): the upper ends, straight between them, 3.5 at 70 C. Panasonic's FR, FC and
# its general guide give none. Below the rated voltage the leakage is taken in proportion to it, a resistance; the guide's Fig. 2-2 has it fall faster.
ELCO_HOT = 3.5
ELCO_FR = lambda c, v: 0.01 * c * v                    # Panasonic FR-A (ABA0000C1259); the same line in FC-A (ABA0000C1209), 3 uA at least; NHG-A: 100 uA at 100 uF, 100 V (the maker's product page)
ELCO_UES = lambda c, v: 0.03 * c * v                   # Nichicon UES, MUSE, bipolar (CAT.8100N): 352.5 uA for the 470 uF, 35.25 for the 47 uF, in its own table
ELCO_LGU = lambda c, v: 3 * (c * v) ** 0.5             # Nichicon LGU (CAT.8100M)
ELCO = [   # (names, uF, rated volts, order code, the sheet's maximum)
    (r"CJ", 560, 50, "EEU-FR1H561", ELCO_FR), (r"CDF\d", 470, 50, "EEU-FR1H471", ELCO_FR), (r"CEMU|CVB|CREF", 47, 50, "EEU-FR1H470", ELCO_FR), (r"COP[PN]", 1000, 25, "EEU-FR1E102", ELCO_FR),
    (r"C[AO]R(P15|N15|PRE)|CSGZR", 10, 50, "EEU-FR1H100", ELCO_FR), (r"CSGAUX", 100, 25, "EEU-FR1E101", ELCO_FR), (r"CSGPU", 10, 100, "EEU-FC2A100", ELCO_FR), (r"CB[PN]", 10000, 63, "LGU1J103MELC", ELCO_LGU),
    (r"CSGD[pn]\d", 47, 50, "EEU-FR1H470", ELCO_FR), (r"CAUX", 1000, 100, "ECA-2AHG102", ELCO_FR), (r"CPB", 47, 25, "UES1E470MPM", ELCO_UES), (r"CKPG", 470, 25, "UES1E471MHM", ELCO_UES)]
def leak_r_elco(name, c):
    """an electrolytic's hot leakage as a resistance, from its own sheet; one without a maker and type, or with another value than the ordered one, stops the build"""
    e = next((e for e in ELCO if re.fullmatch(e[0], name)), None); u = c * 1e6
    if e is None or (e[1] and abs(u / e[1] - 1) > .005): raise ValueError(f"leak corner: electrolytic {name}, {u:g} uF, has no maker and type at that value (design.py ELCO)")
    return e[2] / (ELCO_HOT * max(e[4](u, e[2]), 3.0) * 1e-6)
    return 1 / (3.5 * 0.01 * c)
LEAK_CAP = [   # (names, class): every capacitor of the deck, by the part the list names; the first pattern that matches counts
    (r"C1|CB3|CPI|CBU1|CWT[AB]", "pp"),   # polypropylene: hot leakage would leave DC on a switch's or the loop relay's contact (the sweep of 2026-12-25, DESIGN)
    (r"CX[GFHTB]\S*|CE[TB]\S*|CPB\S*|CK[MEP]G\S*", "uep"),
    (r"CJIN|CJOUT|CGS|CS[12]|CINT|C2|CT|CT[BM]|CBR|CPR|CST|CZB|CF2|CBU[2-9]|CC[ab]|CBI[ab]|CLI|CGB|CSA|CRT[IJ]|CSGRC[pn]|CSGH[pn]\d", "film"),
    (r"CFB(U\d|K)|CF(OA|OH|KP|DA|RT|SND)|CFSG\S+|CGIN|CGA|CWIP|CYA|CJJ|CB2[TB]|CPA|CLF|CDT[ab]|CDB[ab]|CSGEZ[pn]", "c0g"),
    (r"CJ|CEMU|CVB|CREF|CDF\d|COP[PN]|CAR(P15|N15|PRE)|COR(P15|N15|PRE)|CB[PN]|CSGD[pn]\d|CSG(AUX|PU|ZR)", "alu")]
LEAK_CAP_NONE = {   # element name (a pattern) -> why the hot corner gives it no element
    r"CES": "the speaker's own motion, not a part",
    r"CM[AB]|CSNA": "the wiring's stray capacitance and an op-amp's input, not parts",
    r"Cd[pn]": "the Sag circuit reduced to its law; sag_form='parts' builds the real ones, with their leakage"}
def leak_cap(name, value):
    """the hot corner's resistance across capacitor `name`, or None where a written reason stands; a name in neither list stops the build"""
    if any(re.fullmatch(p, name) for p in LEAK_CAP_NONE): return None
    k = next((k for p, k in LEAK_CAP if re.fullmatch(p, name)), None)
    if k is None: raise ValueError(f"leak corner: capacitor {name} has no class and no written reason (design.py LEAK_CAP, LEAK_CAP_NONE)")
    c = float(re.sub("u$", "e-6", value))
    return float(leak_r_elco(name, c) if k in ("uep", "alu") else dict(pp=leak_r_pp, film=leak_r_film, c0g=lambda c: 10e9 / 25)[k](c))   # C0G: 10 Gohm at 25 C, the usual class 1 figure, over the films' 25
# (2026-12-24, decided) the Sag knob is a STOCK part: a 22k linear dual module, each section a rheostat with SAG_RPAR across it, in place of a 10k custom taper (4.26 / 6.25 / 8.333 at the quarters):
# 2.89 / 5.50 / 7.85 (3.01 / 5.64 / 7.95 with 75k, below), the same 17.5 ohm at 10. SAG_RPAR by the suite's half rule at Gain 6.775, Master 10 (0-5 of the supply composite, at most 60 %, no quarter dead), on the supply of 2026-12-24
# (AN-3225, R_SEC): 33.2k 66 % and 7.5-10 dead (it had 56 % on the softer supply before), 44.2k 63 %, 68.1k 59 %, 100k 55 %, 150k 53 %, none 48 % and 0-2.5 dead.
# each LM3886's own fuses (2026-12-24, decided): Littelfuse 273 004, 4 A very fast, 125 V AC / DC, breaks 10 kA DC, melts at 1.38 A2s, 20.2 mohm cold (the maker's sheet), in both its rail leads
D.update(R_CHIPF=0.0202)
# (2026-12-25, accepted) with every part leaking its most at 70 C the standing drop is 1.175 V where the same circuit cold stands at 1.135, the same at Sag 0 and 10: 0.03 V more off the LM3886s than was thought, about 0.01 dB of full power.
# SAG_DSTAND 1.15 V (2026-12-24, decided; 0.10 until then): it takes that much off the LM3886s' supply and hands the heat to the Sag devices, so the chips' output devices keep at least 21 % to their pulse
# limit over 1 ms (SNAS091C Fig. 4 and 11, less 20 %) in the hardest playing: Clip 8, 132 V, 12 in of heatsink a chip (length scaling estimated on the cautious side) with this device's own heat on it too, the
# washer joint at 0.20 C/W, the poorest calibration accepts. There 1.1 V leaves 20.9 %, 1.2 V 21.5, 1.4 V 22.7.
# CJ 560 uF and SAG_RPAR 75k (2026-12-25, decided: a held chord's level never comes back by more than 0.3 dB, 0.5 dB with the parts at their tolerance ends, at 108, 120 and 132 V). With 220 uF the JFET
# rail followed the droop (0.10 s against 20 ms) and pulled the drive down after the rail had already fallen: the load let go, the droop with it, and at Sag 10 the output rose again by 1.55 dB at 108 V, 0.55 at
# 120. A rail as fast as the droop is worse (100 / 47 / 22 / 4.7 uF: 3.4 / 4.6 / 4.9 / 4.5 dB at 108 V). 470 uF: 0.08, but 0.52 with everything at its tolerance end; 560 uF: at most 0.32 there (20 % low, the
# feed 5 % low, the 20 ms 6 % long). The slower rail takes a little from the knob's first quarter; 75k across the Sag section gives it back (the quarter's largest component 1.04 dB; 82.5k 1.005, 1.0 asked).
D.update(SAG_REFF=17.5, SAG_TAU=0.02, SAG_DMAX=16.0, SAG_DSTAND=SAG_DSTAND_, SAG_RMOD=22e3, SAG_RPAR=75e3)
# the session map's only: 1.4's Sag law of 2026-12-14 (tenths of SAG_REFF at the quarters, straight between), fitted so that each setting sounds like 1.3.1's at the same number; a 1.3 session goes through it to the knob above
D.update(MIG_SAG_Q=(4.26, 6.25, 8.333))
D.update(L131_SAG_Q=(7.2, 10.0, 12.5), L131_SAG_REFF=15.1)
# (1.4, 2026-12-16) THE SAG SERVO IN PARTS (netlist.py with HW_SAG=parts; the default netlist and the engine run the reduction above,
# checked against this by the reduction check). From the loop's and the gate drive's own benches (12-14). Per channel: an inverting x10 (1k / 10k) on the LM3886's 0.1 ohm cold-end shunt (1 V/A). Per rail: a
# precision half-wave rectifier per channel (10k / 10k, 2 x 1N4148), a unity summer (10k), the taper stage (Rf the Sag module's section,
# Rin = SAG_RTIN fixed + SAG_TRIN trimmer, set to SAG_RIN_NOM = 17.01k / 4.375), SAG_RRC / SAG_CRC (20k / 1 uF: SAG_TAU) and a follower,
# the clamp (1k and an op-amp with a 1N4148 against SAG_VREF), the 40k / 10k difference amp on the pass device, the PI error amp
# (100k inputs, SAG_RZ + SAG_CI, a 1N4148 anti-windup), the standing-drop trimmer (10k across the servo's +-15 V, wiper through
# 100k / 1k and SAG_RBIAS), the level shifter (2N5551 / 2N5401, 1k base, SAG_REQ emitter) into the Linear FETs. Every op-amp an OPA2140
# on the +-15 V regulators' outputs directly (one pair shared with the preamp, which sits behind R_OPF / C_OPF).
# The taper leg (decided 2026-12-16: cover a +-20 % module): with 75k across a 22k section, the section's end is 14.25k .. 19.53k, so the leg must span 3.258k .. 4.463k. SAG_RTIN
# 3.09k 0.1 % (at most 3.093k: 165 ohm, 5 %, under the low end) + SAG_TRIN 2k 25-turn cermet (+-10 %: at least 1.8k, so the leg reaches
# at least 4.887k: 424 ohm, 9.5 %, over the high end); set to 3.888k nominal (the trimmer at 798 ohm, 40 % of its travel). Resolution:
# 1 ohm of the leg moves D by 0.026 %, 1.0 mV at the calibration's 4.04 V reading; a turn is 80 ohm (83 mV), so the 10 mV reading is
# 0.12 turn. (3.24k with 100k across until 12-25; 12-24 until the new supply: 33.2k and 2.21k + 2k.)
# The auxiliary supply in the netlist: a pump (RPUMP 470, CPUMP 10 uF and two 1N4007 from the + winding end, into CAUX
# across the reservoir) reduced as the reservoirs are: its no-load voltage over bp, twice the winding's 35.9 V peak less two diode drops
# (SAG_AUX_NL 70.5 V), behind 470 + 1 / (50 Hz x 10 uF) (SAG_AUX_R 2.47k), clamped at bp + 12 V by a BZX79C12.
# The + rail's level shifter's emitter resistor SAG_REQ_P 1.5k (470 at first): at 470 the error amp's full swing put 30 mA through the
# mirror, twice that from the auxiliary supply, which collapsed it under the reservoir and left the follower's gate unable to rise: a
# stable latched state (the + rail 7.6 V under the reservoir, the error amp saturated), and the operating point ngspice found. At 1.5k the
# most the swing can ask is 9.3 mA, 18.6 from the pump, inside the 23 mA it gives at the clamp, so the state does not exist; the
# working point needs at most 5.8 mA (15 V + the gate's 4.3 V at 10 A, over RPD).
# The clamp's reference SAG_VREF: a 0.1 % divider from the servo's own regulator output, 27.7k / 10k (E192): 4.000 V on 15.066 V
# (- rail: -4.002 V on -15.086 V); it carries the LM317 / LM337's reference tolerance (the clamp row states what that does).
D.update(SAG_RSH_IN=1e3, SAG_RSH_F=10e3, SAG_RRECT=10e3, SAG_RSUM=10e3, SAG_RTIN=3.09e3, SAG_TRIN=2e3, SAG_RIN_NOM=22e3 * 75e3 / 97e3 / 4.375,
         SAG_RRC=20e3, SAG_CRC=1e-6, SAG_RCL=1e3, SAG_RVA=27.7e3, SAG_RVB=10e3, SAG_RDA=40e3, SAG_RDB=10e3, SAG_REIN=100e3,
         SAG_RZ=220e3, SAG_CI=680e-12, SAG_TRB=10e3, SAG_RBD1=100e3, SAG_RBD2=6.2e3, SAG_RBIAS=196e3, SAG_RBQ=1e3, SAG_REQ=470.0, SAG_REQ_P=1.5e3,
         SAG_RPD=3.3e3, SAG_RGS_N=1.5e3, SAG_RSTOP=100.0, SAG_RZF=2.4e3, SAG_CZR=10e-6, SAG_RMIR=220.0,
         SAG_AUX_NL=70.5, SAG_AUX_R=2.47e3, SAG_CAUX=100e-6, SAG_CDEC=47e-6, SAG_CDEC_ESR=0.1, SAG_CDEC_HF=100e-9)
   # (1.4) 1.3.1's Sag law (its digital pot's), for loading 1.3 projects: see the pots block at the end
# input: the J201 takes 1/8 of the valve grid's swing (RIN2 / (RIN1 + RIN2) = 1.2 / 9.4, as 1.3.1's 820k / 120k).
# (1.4, 2026-12-14) an op-amp buffer at the jack (the spare half of the drain buffer BU1's OPA2134: no new package), then the pad at low impedance (8.2k / 1.2k), then a 1k gate stopper (RF and
# stability at the gate): until 1.4 the pad was 820k / 120k at the jack, and its own 105k source resistance at J1's gate was 94 % of
# the idle hiss at every setting (RIN2 82 %, RIN1 11.5 %; J1 6 %): no hold law could fix it. Buffered, the gate sees 1.05k + R_GSTOP.
# The 105k also made 2-5 kHz harmonics with J1's junction charge; a stopper large enough to keep them costs hiss in proportion
# (10k: 12 % of the character for 3.4 dB, 47k: 50 % for 8 dB), and the engine's difference to the old
# pad is under the suite's audible line at every setting tried, so the stopper is sized for the gate alone.
# The buffer: the jack through C_JIN into R_JBIAS (to ground: 1.4's op-amps run on +-15 V about ground, decided 2026-12-16; until then
# a mid-rail), R_JBLEED from the tip to ground (no plug-in step), unity, then C_JOUT into the pad (it keeps the buffer's offset off J1's grounded gate): input impedance
# 1.1M || 10M = 0.99M (1.3.1: 0.94M); high-passes 1.4 Hz and 20.6 Hz (C_JOUT, below); its swing (+-13.5 V) is nearly 4x the 3.5 V at which J1's gate
# starts to conduct, so J1 reaches its limits first. An OPA1642 there (5.1 nV/rtHz against 8) lowers the hiss 0.02 dB: not worth a part
# (1.4) C_GIN, J1's gate to ground: the old pad's 105k against J1's input capacitance rolled the top off (-0.6 dB at 15 kHz);
# from 2.05k (the pad's 1.05k and the stopper) 2.0 nF C0G puts that corner back: jack to speaker within 0.032 dB of 1.3.1's pad from
# 50 Hz to 20 kHz at Gain 2 / 8, Clip 0 / 10, Bright 0 / 1 (ngspice). A capacitor adds no hiss.
# C_JOUT 0.82 uF, 5 % film (2026-12-25; 10 uF until then, 1.7 Hz): a string pushed sideways as it is damped gives a slow swing of up to 50 mV
# at the jack. At Clip 7 to 10 it moved the hard-driven stages off center for some 10 ms, and the note fell into a hole deeper than the playing's
# own. At the worst place of the four published recordings (Gain 9.6, Sag 0, Master 10; level over 80 Hz in 10 ms) the fall at the speaker in
# ngspice: Clip 10 8.1 -> 5.4 dB, Clip 7 3.9 -> 2.9, the input's own 8.1. Cost, whole amp, ngspice .ac: -0.26 dB at 82 Hz (-0.29 at the part's
# low end, limit 0.3: hence 5 %), -0.41 at 65, -0.97 at 41, -1.58 at 31 Hz; hiss and power-on settling unchanged.
D.update(RIN1=8.2e3, RIN2=1.2e3, R_GSTOP=1e3, C_GIN=2.0e-9, C_JIN=100e-9, R_JBIAS=1.1e6, R_JBLEED=10e6, C_JOUT=0.82e-6)
# (1.4, 2026-12-16) Input protection: the amp family's one shared block (UH-20's guarded clamp, Rickhouse's copy), with the series
# resistor chosen per amp. A BAV199 antiparallel pair from the clamp node (C_JIN's far end) to a guard node; the guard driven from the
# jack follower's output through R_JGD 1k and held inside the op-amps' own +-15 V by a BAV99; R_PI from the clamp node into the
# follower's + input. In playing the guard sits at the clamp node's own voltage, so the BAV199 sees only the follower's offset and its
# 2 pF is bootstrapped away; a fault is clamped at the rails plus two diode drops and R_PI holds the op-amp's input current at or under
# half its 10 mA absolute maximum in every steady fault, powered or not (the unpowered case sets R_PI: the rows are in the README).
# R_PI 1.0k (proposal estimate 4.4 mA unpowered on 18 V through 10 ohm; UH-20 330R, Rickhouse 390R, both powered only).
# C_JIN is a 100 nF 100 V PET film: with the clamp node and the jack both at ground there is no standing DC across it.
D.update(R_PI=1.0e3, R_JGD=1.0e3)
# R_JS, in the tip's lead ahead of C_JIN (2026-12-24): a charged cable gives its voltage over its wave impedance, 48 V over 9 ohm for the worst cable measured
# (560 pF/m), past the BAV199's 2 A; 47 ohm holds any cable under 1 A. Its own noise, 0.9 nV/rtHz beside the 9 of R_PI and the op-amp, is 0.04 dB.
D.update(R_JS=47.0)
# V1: J201, Rd 39k, Rs 1.2k bypassed by 1.5 uF (the valve stage's 87 Hz partial bypass)
D.update(V1_RD=V1["rd"], V1_RS=V1["rs"], V1_CS=1.5e-6)
# (1.4) The gain and tone networks are impedance-scaled to 100k-class pots (1.4 first did it for digital pots, which are gone:
# the knobs are plain pots, below; the scaling stays, a valid circuit). Where the
# valve-era network used bigger pots, the whole network is impedance-scaled by k (resistors / k, capacitors * k) and
# driven from a JFET-input op-amp buffer (OPA2134) through a series resistor equal to the original stage's output
# resistance / k, so its transfer function is unchanged; each gate it feeds gets (k - 1) x its input capacitance added,
# so the Miller roll-off is unchanged too. Buffers swing +/-13.5 V about ground (1.4: the +-15 V op-amp supply).
D.update(BUF_SWING=13.5, BUF_KNEE=0.5, R_BUFIN=10e6, C_BUFIN=47e-9)   # each buffer's input: 47 nF film in, biased through 10M; the output runs into its swing over a 0.5 V soft knee
# (1.4) the input cap's time constant is 0.47 s (0.34 Hz), so at power-on the buffer's input has settled to 0.14 % of the drain's step
# by the time the speaker unmutes (3.1 s). Until 1.4 it was 100 uF: 1000 s, and V1's buffer woke pinned at its rail for minutes.
# gain network, k = 10: V1 -> buffer -> 3.83k -> 220n -> 16k || 15n -> 100k Gain pot (Bright: 3.3n through a vactrol across
# its upper part)
# Bright: the vactrol (an LED-lit LDR, a VTL5C3 cell: about 1k lit), its LED on a ramp and an exponential converter (VAC_*, below), so
# the switch never clicks. (1.3, decision 2026-11-29: a reference beats a generic threshold) the stock 2203 bright
# cap's lift: 500 pF across a 1M volume pot (Mojotone's 2203/2204 parts figure), 5 nF at this impedance; 3.3n + the lit
# vactrol's 1k matches its treble lift within 0.85 dB at 3 and 8 kHz from Gain 4 up (small signal, ngspice), and, like the
# stock network, it is a big lift at low Gain that fades as Gain rises (on vs off, the puzzle DI at Master 4: +8.2 LU at Gain
# 0, +3.8 at 2, +1.0 at 4, +0.3 at 8). 1.2-1.3's 330p + 22k (+0.3 LU at most) was nearly inaudible above Gain 3
# -> wiper -> cold clipper gate (+100p)
K_G = 10.0
# (1.4, decision 2026-12-09: the part's own curves, not a symmetric fade) the vactrols (Bright's; Clip's bypass
# pair) are VTL5C3 cells (VTL5C3/2 for the dual), LED at 10 mA: about 1k lit, at least 10M 10 s after dark. Turn-on: the cell's
# conductance rises first-order to its lit value, 63 % in 2.5 ms (the datasheet's typical turn-on). Turn-off is slow and not
# exponential: the datasheet's decay curve (after 40 mA) passes 1.5k at 0, about 15k at 5 ms, 100k at 20 ms (35 ms max), 1M at
# 120 ms; R(t) = VAC_R1 (1 + t / VAC_T0)^VAC_N fits it (20 ms: 100k, 120 ms: 1M, 5 ms: 19k), and a cell that starts darker or
# lighter joins the same curve where its resistance is (the curves after 10 and 40 mA meet by 120 ms), up to R_BRSW_OFF (10M,
# the datasheet's minimum, reached after about 0.7 s). The light history beyond that ("small" for this material) is left out.
# Each LED is driven by a V-to-I stage (an op-amp half and an NPN, 100R sense: 10 mA at 1 V) from its switch contact (a 1 V tap)
# through an RC (47k, 1 uF: VAC_TLED), so its current rises and falls exponentially; the cell's lit resistance goes as 1 / current (the coolaudio
# VTL5C3 datasheet: 10k at 1 mA, 1k at 10 mA: VAC_GAMMA 1). With 10k-scale networks either side, the two paths then cross over
# about 20-100 ms after the switch, and the cell's slow decay only bounds how fast the dark side may fall. Bright's driver is
# different: at Gain 1 its 1n counts from the megohms down (the pot's upper part is about 1M), and an RC-fed LED reaches 1M (0.1 % of
# its current) within 50 us (a click on a low E2 at clean, +20 dB over the masked threshold). So its switch drives an integrator (an
# OPA2134 half, a 0-1 ramp over VAC_RAMP 100 ms, clamped at both ends) into an exponential converter (a matched NPN pair, 60 mV per
# decade: the ramp scaled to 240 mV), so the LED's current climbs VAC_IMIN (1 uA) to 10 mA a decade every 25 ms, and falls the same way
# (the cell's own decay is slower, and sets the turn-off).
D.update(VAC_TON=2.5e-3, VAC_R1=1.5e3, VAC_T0=0.85e-3, VAC_N=1.314, VAC_TLED=0.047, VAC_GAMMA=1.0, VAC_RAMP=0.1, VAC_IMIN=1e-4)
D.update(K_GAIN=K_G, R_GSRC=3.83e3, C_V1=470e-9, R_GSER=16e3, C_GSER=15e-9, R_GAIN=100e3, C_BRIGHT=3.3e-9, C_GADD=100e-12, C_WIPER=47e-12, R_BRSW_ON=1e3, R_BRSW_OFF=10e6)
# cold clipper: J201, Rd 68k, Rs 1.5k (1.3: warmed from 1.2's 4.7k, decision 2026-11-29: with the bypass mod's
# gain, 4.7k's bias nearly half-wave rectified the signal (its buffer's H2 -8.7 dB at Gain 9, -18 dBFS; the speaker's H2 -10.6 dB,
# more even content than any capture: JCM800 -24.6, Plexi -23.7, BE-100 HG -36.5, Recto -27.8). At 1.5k (drain 18.7 V) the
# speaker's H2 is -21.5 to -24.5 dB at Gain 3-10, inside the captures' range; still a cold stage: it clips first and one-sided)
D.update(COLD_RD=COLD["rd"], COLD_RS=COLD["rs"])
# (1.3, the owner: "at a three it just sounds clean; at a nine still pretty modest") the cold clipper's source partly bypassed, the
# JCM800 cold-clipper bypass mod: its DC resistance stays COLD_RS (the cold bias), but only COLD_RS1 of it is unbypassed for
# audio (the rest behind COLD_CS), so the stage gives about 10 dB more gain above the cap's corner (about 100 Hz, which also
# tightens the low end ahead of the clipping)
D.update(COLD_RS1=330.0, COLD_CS=1e-6)
# (2026-12-23) THE J201 TRIMMERS (four in the amp: V1's and the cold clipper's source, each phase inverter's tail): each puts the stage's rest drop back on the
# card's; the netlist and the engine carry the nominal sum. Fixed + trimmer (V1_RS, COLD_RS - COLD_RS1, PI_RB). Accept window, every position: beta +-12 %, VTO +-0.10 V;
# V2a and the cold clipper +-0.05 V, pairs matched to 0.03 V. Trimmed, a part inside it leaves at most 0.6 dB a stage (its beta's gm); untrimmed the VTO window alone would
# move V1 by up to 1.1 dB, the cold clipper 0.8, the phase inverter 1.0
D.update(TR_JV1=(270.0, 2e3), TR_JCOLD=(220.0, 2e3), TR_JPI=(0.0, 1e3))
# The interstage network, k = 4.7: cold clipper -> buffer -> 14.3k -> 100n -> 10k -> node J (1n to ground) -> 100k || 2.2n ->
# node Y (23.7k to ground, 120p); V2a's gate +120p.
K_J = 4.7; NSTR = 5
D.update(K_JUB=K_J, R_JSRC=14.3e3, C_COLD=100e-9, R_J=10e3, C_J=1e-9, R_INT=100e3, C_INT=2.2e-9, R_Y=23.7e3, C_YADD=120e-12)
# Clip, a character knob: Gain sets how much distortion there is, Clip sets what kind. It sits between the Gain pot's wiper and
# the cold clipper's gate, where the signal already carries the Gain setting, so it works the same at every Gain. At position 0
# the switch's bypass deck joins the wiper to the gate directly; at 1-10 the wiper drives the stage (its switch decks below):
#   drive: a buffer, then an inverting OPA2134 stage, gain -G = -CLIP_RF[s] / CLIP_RG;
#   the strings: CLIP_RS into five strings in parallel to ground, each the Jubilee 2555 lead clipper's pair (1.4, the owner 2026-12-10):
#     a red LED and two 1N4007 in series one way, a red LED and one 1N4007 the other: 2.61 V against 2.05 V at 1 mA in one string
#     (2.38 / 1.90 V with five sharing 1 mA), the Jubilee's own 1.25:1, a hard edge with some even harmonics (1.3: two red LEDs
#     against one 1N4007, 2.74 / 0.48 V, which overshot the Jubilee's distortion at Gain 10); a unity buffer reads their node;
#   level hold: an inverting stage, CLIP_RHIN[s] in and CLIP_RG as its feedback (10^(Hb / 20) / G: below the strings' knee the
#     stage is unity, up to the hold's makeup), its Gain crossfade, then B's lit cell and R_GATESER into the cold clipper's gate.
#   (1.4, decision 2026-12-14, option A) The gate's feed: the Gain wiper drives an OPA2140 follower (DC-coupled;
#     the wiper carries no gate current any more), the follower A's lit cell, the hold's output B's, both into one node and R_GATESER
#     (15.0k 0.1 %) into the gate, at every Clip position. Until then the wiper drove the gate directly at Clip 0 and the hold drove
#     it through a replica of the Gain network's source (two more Gain-shaft modules, 220 nF, 16k || 15 nF): on a hard pick the gate
#     conducted, charged C_V1 (tau ~25 ms at Gain 10) and held J2 shut for 100-200 ms (the level ladder at Gain 10 / Master 2:
#     -0.455 dB/dB and 3.50 dB lost, against the captures' -0.267 and 1.69; with the follower -0.065 and 0.41, every cell of Gain
#     4/7/10 x Master 2/5/10 x Clip 0/5 inside, worst -0.096 / 0.62). A fixed 15k reproduces a Gain-tracking resistor (the pot's
#     own source impedance) to R 0.9999 or better over the whole travel, so the replica's modules went too (the Gain shaft: 7 -> 5).
#     Clip 1-10 are unchanged (R 1.0000); at Clip 0 with Gain high the amp no longer chokes on hard picks (R 0.93 against 1.4's
#     tree at Gain 10 / Master 2: the intended change).
#     MODELLING NOTE: the port resistance a network shows at the solver's rate includes its capacitors' trapezoidal companions
#     (2 C fs); read as "the gate's source resistance" it made a fixed resistor look 0.99 R from tracking. Model the circuit as
#     built (follower, resistor, the gate's own capacitance at the gate) before judging such a question.
#   Turning Clip up moves the clipping from the JFET stages' soft squash to the strings' hard, lopsided edge (1.4 tone-neutral:
#     over the whole travel, no bass tilt since B1 was retired), while the hold brings the drive into the JFET stages down by
#     what keeps the amount of distortion where Gain put it: the amount stays, the kind changes.
# Until 1.3 Clip sat at node Y (after the cold clipper) as a drive stage with a fixed makeup: a boost into V2a, full crunch at
# Gain 4 and barely anything at Gain 10. 1.3's Clip pot was a two-gang digital pot set from the Clip and Gain knobs together; 1.4
# replaced it with the switch (rule A).
NV = 0.0258649   # kT/q at 27 C as ngspice-47 computes it (a 1e-14 A diode at 1 mA reads 0.025864917; 1.4: was 0.025865)
LED_N, LED_IS, LED_RS, D_N, D_IS, D_RS = 2.0, 2.5e-16, 12.0, 1.80803, 7.02767e-9, 0.0341512   # hardware/spice/diodes.lib (1.4: the LED is the TLHR5400 fit)
# (1.4, the owner 2026-12-10) the strings are the Jubilee 2555's lead clipper's (LED3 + D1 + D2 one way, D3 + LED2 the other): each string
# one red LED and two 1N4007 up, one red LED and one 1N4007 down (1.3 - 1.4 before: two red LEDs up, one 1N4007 down). A string's
# V(I) = sum n_k Vt ln(1 + I / Is_k): one exponential with N = sum n_k (hardware/spice/string_iv.py)
# (1.4, decision 2026-12-15: JL) the down side is one red LED alone (TLHR5400), the up side unchanged (a red LED and two
# 1N4007): 1.90 / 1.42 V with five sharing 1 mA. JL's H2 and its 1.7:1 asymmetry are recorded in DESIGN. No LED bin: the build trimmer
# TR-CLIP (in the post's lower leg, below) takes out a lot's forward-voltage offset from one meter reading.
STR_UP, STR_DN = (1, 2), (1, 0)   # (red LEDs, 1N4007) per side
def _side(leds, dio):
    nvt = (leds * LED_N + dio * D_N) * NV; v = NV * (leds * LED_N * math.log(1e-3 / LED_IS) + dio * D_N * math.log(1e-3 / D_IS))
    return nvt, v, leds * LED_RS + dio * D_RS
up_nvt, up_v, up_rs = _side(*STR_UP)   # one string at 1 mA
dn_nvt, dn_v, dn_rs = _side(*STR_DN)
# (1.4, decision 2026-12-16) the drive's input leg and the hold's feedback are each an identical T network instead of a
# 10k resistor: Ra, Rb in series, from their middle a shunt Rc = CLIP_TRSER + an NTC (TDK B57330V2103F260, 10k 1 %, B25/85 3435 1 %,
# 0603, beside the strings: the 1 C side-by-side layout rule) to ground (through a 4.7 uF film until 2026-12-23).
# Transfer impedance Zt = Ra + Rb + Ra Rb / Rc: 10.0k at 25 C. The drive is RF / Zt and the hold Zt / RHIN, so their product (the clean
# path) is free of the NTC; as the board warms the NTC falls, Zt rises, the drive falls and the hold rises by the strings' own drift
# (the TFPT X 0.62 correction the engine validated). Orientation: the drive's Ra at its input,
# the hold's Ra at its output. The NTC is sole-sourced (another maker's part needs its own refit); its life drift (2 %) is the sheet's
# typical, the one typical term in the stack. The engine takes Zt at 25 C (CLIP_RG).
D.update(CLIP_TRA=2800.0, CLIP_TRB=6083.0, CLIP_TRSER=5250.0, CLIP_NTC25=10e3, CLIP_NTC_B2585=3435.0, CLIP_NTC_B2550=3380.0)
def ntc_r(T):   # the NTC at T C (B shifting linearly with T through the B25/50 and B25/85 pairs' mid points)
    b = D["CLIP_NTC_B2585"] * (D["CLIP_NTC_B2550"] + (D["CLIP_NTC_B2585"] - D["CLIP_NTC_B2550"]) * (T - 37.5) / (55 - 37.5)) / D["CLIP_NTC_B2585"]
    return D["CLIP_NTC25"] * math.exp(b * (1 / (273.15 + T) - 1 / 298.15))
def clip_zt(T=25.0):
    rc = D["CLIP_TRSER"] + ntc_r(T); return D["CLIP_TRA"] + D["CLIP_TRB"] + D["CLIP_TRA"] * D["CLIP_TRB"] / rc
D.update(CLIP_RG=clip_zt(25.0), CLIP_RGP=10e3, CLIP_VPK=13.5, CLIP_VKNEE=0.253, CLIP_RS=4.7e3, R_GATESER=15.0e3,
         N_STRINGS=NSTR, JUB_UP_V=up_v - up_nvt * math.log(NSTR), JUB_UP_NVT=up_nvt, JUB_DN_V=dn_v - dn_nvt * math.log(NSTR), JUB_DN_NVT=dn_nvt,
         JUB_UP_RS=up_rs / NSTR, JUB_DN_RS=dn_rs / NSTR)   # (1.4) the strings' series resistance, five in parallel
D.update(CLIP_VLED=math.sqrt(D["JUB_UP_V"] * D["JUB_DN_V"]))
# the strings' stored charge (diodes.lib TT = 90 ns for the LEDs, the shared TLHR5400 card's, 0.1 us for the 1N4007: the diffusion
# charge TT x I, so a conducting string also carries TT dI/dt, which rounds its edges and gives a little reverse recovery); their
# junction capacitance (CJO 50 pF) is left out of the engine: in ngspice it moves Clip 10 against Clip 0 by 0.04 dB at 15 kHz
D.update(LED_TT=9e-8, DIO_TT=1e-7)   # (1.3) the silicon side: the 1N4007 model's TT, 0.1 us
# (1.4) each side's TT for the engine's one-exponential string: the junctions in series each have time constant TT_k (R_k C_k), so
# the side's impedance sum R_k / (1 + s TT_k) has the first moment of R / (1 + s TT) at TT = sum n_k TT_k / sum n_k
D.update(JUB_UP_TT=(STR_UP[0] * LED_N * D["LED_TT"] + STR_UP[1] * D_N * D["DIO_TT"]) / (STR_UP[0] * LED_N + STR_UP[1] * D_N),
         JUB_DN_TT=(STR_DN[0] * LED_N * D["LED_TT"] + STR_DN[1] * D_N * D["DIO_TT"]) / (STR_DN[0] * LED_N + STR_DN[1] * D_N))
# (1.4) Clip is a 12-position rotary switch, 0 to 11. Position 0: the switch's bypass deck takes the stage out and the wiper's
# follower feeds the cold clipper's gate through R_GATESER (option A; until then the wiper joined the gate directly, as 1.3's pot switch at 0). Positions 1-11 put the stage in, every part on the switch's own decks (0.1 %
# resistors, E192), so each part follows the Clip knob alone, plus three stages that follow the Gain knob alone, each one module on the Gain shaft (rule A,
# 2026-12-08: no part depends on two knobs, no controller computes a law from two):
#   drive (deck A): the inverting stage's feedback CLIP_RF[s] over CLIP_RG. Positions 1-11 walk the strings' clip level in from
#     above anything the wiper carries at Gain 6 to the knee (CLIP_VLED / G = CLIP_VKNEE at 11), by the drives in _DRIVE_DB.
#   (B1, 2026-12-01 to 12-12, retired) positions 1-5 carried that walk and 6-10 kept the full drive with an emphasis pair
#     around the strings (decks G, H: a divider of Ra[s], 10k and 11 nF before the drive and its op-amp twin after them, an
#     exact inverse, -2.4 to -12 dB above 1.45 kHz), so the strings clipped the bass harder: the "thick, furry chord grind"
#     the owner picked on 2026-11-30. Retired (Hanwell #4, 2026-12-12; the owner asked for a first-principles
#     call): with the LEDs' travel spread over 0-10 every step of the neutral stage is already audible (texture R 0.957-0.982
#     over 5-10 on the four real DIs), so the pair no longer earned its two decks, 12 resistors, two caps and one OPA2134
#     package; Clip does one job (squash to hard edge); Clip 10 sits closer to the Jubilee's own balance (on a 220 Hz sine at
#     lead: crest 2.29 against B1's 5.44, the Jubilee 1.11; asymmetry 0.7 against 4.0) and reads the same with the cab on or
#     off (loudness range across the heard outputs 0.32-0.59 LU against 1.79-2.29). The owner may veto after playing it.
#   level hold (deck B): the inverting hold stage's input resistor CLIP_RHIN[s] with CLIP_RG as its feedback: gain
#     CLIP_RG / CLIP_RHIN = 10^(Hb[s] / 20) / G, then one Gain-following divider (2026-12-23, below: HOLD_*), its wiper buffered.
#   post makeup (decks E, F): at the follower's divider, 1.3's third gang's place: CLIP_RPOST[s] / CLIP_RG, then the same kind of
#     crossfade (tap CLIP_HPT[s]) with the post's Gain-following stage (CLIP_NET_P).
#   bypass crossfade (deck C): two dual-cell vactrols (VTL5C3/2, the same material as Bright's, each LED on its RC-fed V-to-I
#     driver: VAC_*). Position 0 lights A, positions 1-11 light B; the paths cross over 20-100 ms after the switch. A's cells: the wiper follower to the gate node, and the post's unity
#     tap; B's: the hold's output to the gate node (both then through R_GATESER), and the post's makeup tap. The step between the bypass and position 1 (the strings'
#     small-signal load is lopsided, 0.4 % on one half-wave at clean) fades instead of switching, so Clip clicks no more than any
#     other knob; a dark cell's leak (10M against the networks' 0.1-14k) is under -50 dB and left out.
# The hold's Gain following (2026-12-23) is one linear P11A module on the Gain shaft read as a DIVIDER: from the hold stage's output (the Gain 0 end) to a node J that
# deck D returns to ground through HOLD_RB[s] (one value at positions 1-10, one at 11), HOLD_RL from the wiper to the output, an OPA2140 follower on the wiper. A
# divider's law is a ratio, so the module's +-20 % total hardly moves it. It replaces two modules (one linear, one log) as rheostats in two op-amp stages with two
# buffered crossfades, whose laws nearly cancelled: +8.8 to -0.5 dB and -11.2 to -3.8 dB for a sum that moves 2 dB. With the modules at their sheet's ends that sum
# was off by up to 3 dB at middle Gains; the divider by 0.22 dB. A wiper that lifts leaves RL: Gain 0's hold.
# The post's Gain-following stage is one P11A 22k module on the Gain shaft (CLIP_NET_RM; taper A / L / F, wired from either end, so a
# law can rise or fall with Gain) in a divider a into a non-inverting OPA2134 stage with the module's network in its feedback
# (CLIP_NET_*: top 0 a rheostat, Rf = r1 + (module || r2); top 1 a tee; Hanwell.h netLawDb, netlist.py net_stage): plain parts,
# no digital pots (rule A); every stage's own gain at most +13 dB. Fitted on the engine so that each position's pdl change
# on the puzzle DI is the metric's -0.17 dB x u at every Gain, and the four DIs' mean loudness is Clip 0's. (the owner's 2026-12-09 ear
# offsets on 6-10, Gains 3 / 4.5 / 6 / 8, calibrated B1's Clip 10 and were retired with it, 2026-12-12: the spec keeps them in a note.)
# Measured (pass 2, 2026-12-11): puzzle-DI pdl within 0.28 dB of target at every position and Gain 1-10 (rms 0.08; 1.4's digital-pot laws: 0.38 / 0.15), the four DIs' mean loudness within 0.26 LU of Clip 0 (model, from the measured sensitivities; was 0.53).
E192 = [1.00, 1.01, 1.02, 1.04, 1.05, 1.06, 1.07, 1.09, 1.10, 1.11, 1.13, 1.14, 1.15, 1.17, 1.18, 1.20, 1.21, 1.23, 1.24, 1.26, 1.27, 1.29,
        1.30, 1.32, 1.33, 1.35, 1.37, 1.38, 1.40, 1.42, 1.43, 1.45, 1.47, 1.49, 1.50, 1.52, 1.54, 1.56, 1.58, 1.60, 1.62, 1.64, 1.65, 1.67,
        1.69, 1.72, 1.74, 1.76, 1.78, 1.80, 1.82, 1.84, 1.87, 1.89, 1.91, 1.93, 1.96, 1.98, 2.00, 2.03, 2.05, 2.08, 2.10, 2.13, 2.15, 2.18,
        2.21, 2.23, 2.26, 2.29, 2.32, 2.34, 2.37, 2.40, 2.43, 2.46, 2.49, 2.52, 2.55, 2.58, 2.61, 2.64, 2.67, 2.71, 2.74, 2.77, 2.80, 2.84,
        2.87, 2.91, 2.94, 2.98, 3.01, 3.05, 3.09, 3.12, 3.16, 3.20, 3.24, 3.28, 3.32, 3.36, 3.40, 3.44, 3.48, 3.52, 3.57, 3.61, 3.65, 3.70,
        3.74, 3.79, 3.83, 3.88, 3.92, 3.97, 4.02, 4.07, 4.12, 4.17, 4.22, 4.27, 4.32, 4.37, 4.42, 4.48, 4.53, 4.59, 4.64, 4.70, 4.75, 4.81,
        4.87, 4.93, 4.99, 5.05, 5.11, 5.17, 5.23, 5.30, 5.36, 5.42, 5.49, 5.56, 5.62, 5.69, 5.76, 5.83, 5.90, 5.97, 6.04, 6.12, 6.19, 6.26,
        6.34, 6.42, 6.49, 6.57, 6.65, 6.73, 6.81, 6.90, 6.98, 7.06, 7.15, 7.23, 7.32, 7.41, 7.50, 7.59, 7.68, 7.77, 7.87, 7.96, 8.06, 8.16,
        8.25, 8.35, 8.45, 8.56, 8.66, 8.76, 8.87, 8.98, 9.09, 9.20, 9.31, 9.42, 9.53, 9.65, 9.76, 9.88]
D.update(CLIP_U=(0.0, 0.194, 0.372, 0.528, 0.656, 0.75, 0.824, 0.892, 0.948, 0.986, 1.0))   # u at positions 0-10: the monotone cubic (PCHIP) through 0 / 0.75 / 1 at 0 / 5 / 10 (1.4 tone-neutral, 2026-12-12)
_GA6 = round(10 ** (-7.55 / 20), 5)   # the pre-pot (1.3.1) Gain law's wiper at Gain 6 (L131_GAIN_LAW's 0.6 knot): the drive's design point
# positions 1-10: 20 log10 G along u, G from JUB_DN_V / (CLIP_VPK gA(6)) to CLIP_VLED / CLIP_VKNEE (1.4, TLHR5400: computed
# here from the strings, so the drive follows the LED; until then a table for the old LED: -8.5814, 1.2294, 7.0384, 11.3214, 13.1225)
# (2026-12-23) Position 1 is the released amp's best-loved setting (decided: it comes before even steps): 1.3.1's Clip 4.7 at Gain 9.5, where its strings barely
# touch and its hold drives the cold clipper 1.3 dB less. Drive 8.53 dB, the hold -1.55 dB there, following 1.3.1's own law over Gain within 0.21 dB
# from Gain 1 to his, 0.28 dB at 10 (HOLD_*). Positions 2-11 (drive 22.25 dB at 11; 2026-12-26): every step from 1 to 9 is as large as the tick limit
# lets it be, a late deck included, at Gain 2.5, 5, 9.6 and 10 on the four published DIs (0.95 of a plain 3.0 dB step of level at the speaker; worst @WORST@). The last two take what is left of the
# travel. The hold's fall is set so that the played distortion stays within 0.20 dB of its target and the tone moves away from Clip 0 at every step. Post and its Gain-following stage: see _HPT.
_DRIVE_DB = (8.53, 9.496, 10.514, 11.665, 12.897, 14.139, 15.616, 17.378, 19.111, 20.667, 21.85)   # dB, positions 1-11
_HB = (0.021, -0.1304, -0.2638, -0.3317, -0.4633, -0.6662, -0.8937, -1.07, -1.2325, -1.5559, -1.8433)   # dB, positions 1-11 (at Gain 0; with HOLD_* the hold at his Gain is what the scans placed)
_PB = (0.19, 0.2586, 0.3266, 0.3876, 0.382, 0.4236, 0.396, 0.2366, 0.1875, -0.0073, 0.25)   # dB, positions 1-11
_HPT = (0, 0, 0, 0, 0, 0, 0.033, 0.177, 0.396, 0.793, 1)   # (2026-12-23: with _PB, each position's loudness against Clip 0 over Gain 2-10 and at the owner's knobs within 0.22 LU; positions 1-6 need no Gain following)
_NET_P = (0, 1, 568992.0, 1e12, 0.0, 550992.0, 0.5722)   # (top 0 rheo / 1 tee, taper 0 A / 1 L / 2 F, +3 = wired from the other end, r1, r2, r3, rin, a), unsnapped
E96 = E192[::2]   # E192's every other value
_NET_RM = 22e3   # the Gain-shaft stages' module, P11A 22k (2026-12-23, from 100k: with Gain at 0 the 100k networks' own noise is most of the Clip
# positions' hiss near 6 kHz). The law is a ratio of the network's resistances, so it does not move (0.02 dB at most, from the E96 steps); a module's
# +-20 % track and 2 % contact variation are shares of the track at either value, and its end resistance, 2 ohm typical, is 0.01 % of 22k (Vishay 51031, 19-Jun-2026,
# p. 2). Each stage's lightest feedback load is 4.2k. The dividers ahead of the stages stay near 10k, so the op-amps that feed them see the same load
def _net(n):   # (r2 1e12: no part there) one Gain-shaft law's parts, fitted against a 100k module: E96 there, then scaled to _NET_RM and snapped to E96 again; the divider a from
    # two E96 parts about 10k in all
    k = _NET_RM / 100e3; top, tp, r1, r2, r3, rin, a = n; rdb = snap(10e3 * a, E96); rdt = snap(10e3 * (1 - a), E96) if a < 0.999 else 0.0; e = lambda r: snap(k * snap(r, E96), E96)
    return (float(top), float(tp), e(r1), e(r2) if r2 < 1e9 else 1e12, e(r3) if top else 0.0, e(rin), rdb / (rdt + rdb), rdt, rdb)
def _string(h, rt=10e3):   # a tapped series string of E192 parts (total about rt): the realised taps (a zero step is the same tap)
    out, acc, prev = [], 0.0, 0.0
    for x in h:
        step = rt * (x - prev); acc += snap(step, E192) if step > 1 else 0.0; prev = x; out.append(acc)
    return tuple(v / out[-1] for v in out)
CLIP_N = len(_DRIVE_DB)   # the positions above 0
# THE SWITCH'S CHAINS (how it is wired: below, with the follower's divider). One 0.1 % E192 resistor a step, each step taking up what the ones before it left over; the circuit's values are the sums
# drive and hold (2026-12-26): a string from the stage's own buffer to ground (the drive's 2k, the hold's 1k), a tap a position, a resistor from each tap to its contact (CLIP_RCA, CLIP_RCB), and from the wiper one fixed resistor into the
# stage (the drive: the T network's Ra, CLIP_TRA1, with one fixed feedback resistor CLIP_RFD; the hold: CLIP_RHO). While the switch joins two contacts the wiper stands between the two taps, so
# the gain moves in two smaller steps, up and down alike, at every pair; a contact that is lost leaves the stage silent, never louder.
CLIP_STR_A = (83.5, 149, 261, 187, 152, 106, 75.9, 65.7, 53, 41.2, 35.2, 291)   # from the Clip buffer down: the first tap is the last position's
CLIP_STR_B = (11.4, 127, 111, 98.8, 95.3, 85.6, 83.5, 76.8, 61.2, 48.1, 30.1, 169)  # from the strings' buffer down: the first tap is position 1's
CLIP_RCA = (62, 62, 56, 51, 47, 39, 39, 51, 130, 620, 560)   # positions 1 and up
CLIP_RCB = (820, 430, 240, 180, 130, 120, 110, 120, 120, 130, 270)   # graded, so that the bridged contacts stand near the middle of every step: a deck that is late leaves least there
CLIP_RFD, CLIP_RHO, CLIP_TRA1 = 130e3, 25.5e3, 2100.0
CLIP_CHAIN_HOLD = (5620, 1870, 10)   # node J to the tap of position 11; the last two in series from there to the tap of positions 1 to 10. (2026-12-27) 10 left the second tap: from 9 to 10 the whole 0.4 dB fell at one contact, on top of the hold's own step
CLIP_CHAIN_POST = (44800, 657, 1210, 374, 493, 397, 226)
CLIP_POST_TAP = (2, 3, 4, 5, 5, 6, 5, 3, 2, 1, 3)   # the tap of positions 1 and up (0 would be the one after the first resistor; the first two are one step)
CLIP_POST_0 = (4370, 39.2)   # position 0's own, in series
def _cum(c): return tuple(float(sum(c[:i + 1])) for i in range(len(c)))
def _tap(st, k): a, b = float(sum(st[:k + 1])), float(sum(st[k + 1:])); return b / (a + b), a * b / (a + b)   # tap k (0 the top): its share of the buffer's voltage, its source resistance
def _drive(s):   # the drive's gain at position s, 25 C
    q, r = _tap(CLIP_STR_A, CLIP_N - s); rc, rb = D["CLIP_TRSER"] + ntc_r(25.0), D["CLIP_TRB"]; ra = r + CLIP_RCA[s - 1] + CLIP_TRA1; return q * CLIP_RFD / (ra + rb + ra * rb / rc)
def _holdr(s): q, r = _tap(CLIP_STR_B, s - 1); return (r + CLIP_RCB[s - 1] + CLIP_RHO) / q
# the engine and the laws below take each stage as one resistor: the feedback over CLIP_RG that gives the drive's gain, the hold's input resistor that gives the same current
_RF = tuple(round(_drive(s) * D["CLIP_RG"], 1) for s in range(1, CLIP_N + 1))
D.update(CLIP_STR_A=tuple(map(float, CLIP_STR_A)), CLIP_STR_B=tuple(map(float, CLIP_STR_B)), CLIP_RCA=tuple(map(float, CLIP_RCA)), CLIP_RCB=tuple(map(float, CLIP_RCB)), CLIP_RFD=CLIP_RFD, CLIP_RHO=CLIP_RHO, CLIP_TRA1=CLIP_TRA1)
D.update(CLIP_RF=_RF,
         CLIP_RHIN=tuple(round(_holdr(s), 1) for s in range(1, CLIP_N + 1)),
         CLIP_RPOST=None,   # set with the follower's divider below (the post deck's resistors in its lower leg)
         CLIP_HPT=_string(_HPT), HOLD_RM=47e3, HOLD_RL=1.87e3, HOLD_RB=(float(sum(CLIP_CHAIN_HOLD)),) * 10 + (float(CLIP_CHAIN_HOLD[0]),) * (CLIP_N - 10),
         CLIP_NET_RM=_NET_RM, CLIP_NET_P=_net(_NET_P))
# (1.4) DC on the Clip switch: every contact has the same DC on both sides at every position, so moving it steps nothing; a blocking
# cap after a switch would only turn a step into a pulse. Every op-amp
# at its data-sheet worst (Vos 3.5 mV; Ib 100 pA at 25 C, 5 nA at 85 C; the ear-tap OPA2140 0.22 mV, 0.64 nA at 85 C): the worst Clip
# move puts 4.3 mV on the speaker (Master 10, 85 C, any two positions, the 0 <-> n moves through the vactrols' 20 ms fade; 2.7 mV
# between positions 1-10, 0.9 mV between neighbours; 15.6 mV with the OPA2140's 125 C Ib maximum, 3 nA, taken at 85 C), against
# 17 V as built.
#   (2026-12-23, replaces the table above for positions 1-10) from the Gain wiper to the cold clipper's gate the Clip path has NO capacitor.
#     The strings clip one side harder than the other, so a capacitor behind them charges on hard notes and the next note meets another bias;
#     the released engine had none, and with them the owner's setting read R 0.9875 at least against it, without them 0.9937. The capacitors blocked
#     the op-amps' offsets; now every op-amp in the path (BU5, OA, BK, OH, EB, and WF at position 0) is an OPA2140 (0.22 mV) with
#     the same path gain as the signal: Clip 0 <-> n steps the gate by 2.86 mV at most, 3.00 at 70 C with leakage (limit 3.5).
#     Gone: the drive's input, feedback and T-network capacitors with its 1M DC feedback, BU5's 47 nF and 10M, the hold's 47 uF, both
#     crossfades' four and their 680k returns, and the two Gain modules' 470 uF (later the same day the hold's crossfades and rheostat modules went too: HOLD_*, and with
#     them KM, XB and KE: the step's figures are owed again on that circuit). The post's module (KP) keeps C_CLIPMOD, its string C_CLIPDC.
#   the hold's output to the gate: DC-coupled through B's cell and R_GATESER, as the wiper's follower is through A's at position 0,
#     so the cold clipper's gate current sees the same source at every position. The ear-tap buffer pair (BXB / BEB, one dual) is an OPA2140 (Vos 0.22 mV,
#     Ib 10 pA at 25 C, 3 nA max at 125 C): its output sits at Vos + Ib x R_CLIPTAP (680k since 2026-12-23: with 1M, hot op-amps and capacitors that do not leak, the 0 <-> n step was 3.62 mV; 2.66 now), which position 0 does not have, so the 0 <-> 1
#     move steps J2's gate by that, less the wiper follower's own offset (option A: an OPA2140 too, Vos 0.22 mV, its Ib through the
#     pot's lower leg). Worst Clip 0 <-> 1 step at the gate (each source's sensitivity in both positions): 0.45 mV at
#     25 C; hot 0.8-1.0 mV with the OPA2140's Ib doubling per 10 C (0.64 nA at 85 C), 3.4-3.7 mV with its 125 C maximum (3 nA) taken at
#     85 C (1.4 before option A: 0.23 / 3.2 mV). With an OPA2134 there (3.5 mV + 5 nA x 1M) it was 8.5 mV, 41 mV at the speaker through the
#     vactrols' 20 ms fade; a coupling cap and return at the gate instead (2026-12-14, 220 uF / 2.2k or 470 uF / 1k) made a
#     0.34 Hz high-pass in a chain whose other couplings pass the strings' slow envelope, and changed the waveform on hot plucks
#     at Clip 1 (difference R 0.914 against DC-coupled).
def _e192(ideal): return min((m * 10 ** e for e in range(2, 6) for m in E192), key=lambda x: abs(math.log(x / ideal)))
D.update(C_CLIPDC=47e-6, C_CLIPMOD=470e-6)
def _netdb(n, x):   # the laws' closed form (the engine's netLawDb, netlist.py net_law_db), for the test's check values
    k = n[1] % 3; T = x if k == 0 else (D["POT_LK"] ** x - 1) / (D["POT_LK"] - 1) if k == 1 else 1 - (D["POT_LK"] ** (1 - x) - 1) / (D["POT_LK"] - 1)
    T = 1 - T if n[1] >= 3 else T
    if n[0] == 0: t = D["CLIP_NET_RM"] * T + 1e-9; g = 1 + (n[2] + t * n[3] / (t + n[3])) / n[5]
    else: r1 = n[2] + D["CLIP_NET_RM"] * T; r2 = n[3] + D["CLIP_NET_RM"] * (1 - T); g = (1 + r2 / n[5]) * (1 + r1 / n[4]) + r1 / n[5]
    return 20 * math.log10(n[6] * g)

def _holddb(rb, x):   # the hold's Gain-following divider in closed form (the engine's holdLawDb, netlist.py hold_law_db)
    a = D["HOLD_RM"] * x + 1e-9; a = a * D["HOLD_RL"] / (a + D["HOLD_RL"]); s = a + D["HOLD_RM"] * (1 - x); return 20 * math.log10(1 - a / (s + rb))

# V1's buffer: a non-inverting OPA2134 stage of gain BUF1_GAIN ahead of the Gain pot (14.9k / 10k: x2.49, x2.4 until 2026-12-25; 1.1-1.2 had a unity
# buffer): about 7.6 dB more into the Gain pot, which with GAIN_LAW puts Gain 10 just past the Recto waypoint (about 12 % at -36 dBFS
# against its 9.3 %) from the preamp alone
D.update(BUF1_GAIN=2.49)
# the Gain pot's law (1.3: a 100k digital pot set by the head's controller; 1.4 plain pot modules, below), on a monotone
# cubic law (C1, Rootstock CustomTaper) through GAIN_LAW, its wiper's ratio at the knob positions GAIN_LAW_X, so the brief's
# waypoints land on their numbers with the power section out of the picture (Master 4, THD at -36 / -18 dBFS: Gain 0-1 clean,
# 3 edge, 5-6 Plexi / Astoria, 8 BE-100 HG, 9-10 Recto) and the drive per knob unit changes gradually along the travel.
# (1.3, decision 2026-11-29: re-derived from the plug-in measured along the wiper, on an identity-law build) The
# drive in dB re the full wiper is -28.3 / -23.5 / -18.7 / -13.9 / -9.1 / -7.55 / -6.0 / -4.5 / -2.3 / -0.8 at Gain 1-10: 4.8 dB a
# unit up to the Plexi (Gain 1 clean on hard picks needs -28 dB: 1.45 % at -18 dBFS), 1.5 dB a unit across 5-8 (the cold
# clipper's knee: 1.2 % at -36 dBFS at -9 dB, 6.2 % at -4.5, so the brief's Plexi-to-BE-100 span is only about 5 dB of drive),
# then 2.2 and 1.5. The largest unit is 2.2x the median (the cliffs rule allows 2.5x); 5-7.5 is 3.8 dB of drive (medium-pick
# THD +2.2 dB). The law tops out at -0.8 dB (the pot's top code): the last 1.5 dB of drive into the cold clipper blooms its low
# end (60 Hz up 1.2 dB from -1.5 to 0 dB: its bypass cap charging on hard clipping), which put 2.4 dB of shape into Gain 9 -> 10.
# 1.3's first law (11 / 39 / 48 % at the quarters) did 6.7 dB from 1 to 2 and 0.5 dB from 6 to 7 (5-7.5 dead)
# the Master pot's law (1.3: a 100k digital pot, as Gain; 1.4 a custom-taper module): a monotone cubic (C1) through MASTER_LAW at the knob positions MASTER_LAW_X.
# (1.3, 2026-11-29) 1.2-1.3's smooth audio taper (81^x - 1) / 80 moved 3.9 dB a unit everywhere, and on 1.3's power staging the power
# section's onset (its shape moves about 0.8 dB per dB of drive in the last 2 dB, 0.5 in the 2 before) all fell in Master 9 -> 10
# (2.5 dB of shape in one unit at Gain 7.5, the cliffs rule's floor 1.5). The law spends the top of the travel on that onset:
# -40.0 / -33.1 / -27.0 / -21.5 / -16.5 / -11.9 / -7.8 / -4.1 / -1.6 / 0 dB at Master 1-10 (7 -> 4 dB a unit up to 7, then 3.7, 2.5,
# 1.6): Master 10 is the same full wiper (the cranked-Plexi waypoint unchanged), the power section starts working about a unit
# earlier, and the old numbers are 0.3-0.9 of a unit higher (old 4 / 5 / 8 / 9 = new 3.4 / 4.2 / 7.1 / 8.4)
D.update(L131_MASTER_LAW_X=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
         L131_MASTER_LAW=tuple(round(10 ** (d / 20), 6) for d in (-47.0, -40.0, -33.1, -27.0, -21.5, -16.5, -11.9, -7.8, -4.1, -1.6, 0.0)))
D.update(L131_GAIN_LAW_X=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
         L131_GAIN_LAW=tuple(round(10 ** (d / 20), 5) for d in (-30.7, -28.3, -23.5, -18.7, -13.9, -9.1, -7.55, -6.0, -4.5, -2.3, -0.8)))
# V2a: J201, Rd 100k, Rs 3.9k unbypassed; then a J201 source follower (56k), DC-coupled like the valve cathode follower.
# (1.3, decision 2026-11-29: V2a's knee) 1.2's Rs 2.2k (gain about 45, the valve stage's) saturated hard on the
# softest pick from Gain 5 (its gate conduction clamping against the interstage's 100k), so at the brief's low-level THD the
# preamp compressed 2.5-5x more than the captures (Gain 5: 1.5 % at -36 dBFS with 0.8 dB out for 15.6 dB in; DR PLEXI 1.4 % with
# 2.07, Astra 3TS 1.5 % with 4.1). A 2203's V2a is the stage with headroom (an 820R warm bias: the cold clipper's clean lobe
# passes it), the cold clipper the one that distorts; at 3.9k (gain about 26, drain 21.2 V) the cold clipper supplies the
# low-level THD and V2a squashes only when driven well past it (Gain 5: 1.5 % with 2.6 dB; Gain 6: 2.0 % with 2.2 dB)
D.update(V2A_RD=V2A["rd"], V2A_RS=V2A["rs"], SF_RS=56e3)
# the tone pots' laws, so every quarter of each knob's travel is heard (a Marshall's stock tapers did most of Bass's and
# Middle's work in their first quarter): Bass 100k on a log law of 3 / 10 / 18 % at the quarters (the stock 10% audio taper
# at the middle; 1.3 took the first quarter down from 5% so it no longer does most of the work at high Gain and Master, and
# spread the top quarter over a 5.6:1 rise); Middle 2.5k on a 10:1 log law, R = 2.5k (10^x - 1)
# / 9; Treble 25k linear. The part values are the stock ones (the 2203's, impedance-scaled).
D.update(L131_BASS_Q=(0.03, 0.1, 0.18), L131_MID_K=10.0)
# tone stack and Master, k = 10: follower -> buffer -> 78R -> 4.7n, 25k lin treble, 3.3k slope, 220n, 220n, 100k log bass,
# 2.5k lin middle; 100k log Master; its wiper -> 220n -> the phase inverter's gate 1 (100k leak to the tail junction, +330p)
K_S = 10.0
D.update(K_STACK=K_S, R_SSRC=78.0, C_TT=4.7e-9, R_TREB=25e3, R_SLOPE=3.3e3, C_TB=220e-9, C_TM=220e-9, R_BASS=100e3, R_MID=2.5e3, R_MIDMIN=5.0, R_MASTER=100e3,
         C_PIIN=220e-9, R_PILEAK=100e3, C_PIADD=345e-12)
# the follower's buffer: a divider (BUF3_GAIN: 100k over 5.04k, -26.4 dB) ahead of a unity OPA2134 follower, so the tone stack, the
# Master and the phase inverter get BUF3_GAIN of the follower's swing (1.0 before 1.3's gain map). (decision,
# 2026-11-29) Its amount is set against the brief's own cranked-Plexi waypoint: Gain 5 at Master 10 gives about 1.4 % at -36 dBFS and 2.3 dB out for 15.6 dB in
# (DR PLEXI through Hanwell's cab: 1.4 %, and 2.07 dB), so Master 10 cleans up on soft picks as that amp does. At 1.0 the preamp's saturated
# output overdrove the power section by 25 dB or more from Master 4-5 up at any crunch Gain (no picking dynamics, and soft notes
# distorted as much as hard ones at Master 10); with it, Master 2-8 is the preamp's sound and Master 8-10 adds the power section's
# (1.4, decision 2026-12-16: BBU3) the divider as parts: the follower's output through C_B3IN (0.47 uF PET film: with the
# divider's 1.05M a 0.32 Hz corner, where the generic buffer's 47 nF / 10M put it) into R_B3T over the lower leg, then a unity OPA2134
# follower. The lower leg is the Clip switch's post deck: R_B3B at position 0; at 1-10 the deck's resistor CLIP_RPD[s] in series with
# the build trimmer TR-CLIP (a 10k cermet multi-turn, at its middle here; one setting from a meter reading takes out the strings' lot:
# decided 2026-12-15). BUF3_GAIN is position 0's division (until 1.4 a round 0.048 for "100k over 5.04k"), CLIP_RPOST the equivalent the
# engine and the switch description use (CLIP_RGP x the position's division over position 0's).
# (2026-12-23) ten times the first form's impedance (100k / 5.05k / 4.7 uF): that load, with its capacitor charged to the source's 21 V, cut the
# follower off below about 7 V at its source on loud playing.
D.update(R_B3T=1e6, R_B3B=50.5e3, TR_CLIP=10e3, C_B3IN=0.47e-6)
D.update(BUF3_GAIN=D["R_B3B"] / (D["R_B3T"] + D["R_B3B"]))
_RPD = tuple(_cum(CLIP_CHAIN_POST)[k] for k in CLIP_POST_TAP)
D.update(CLIP_RPD=_RPD, CLIP_RPOST=tuple(D["CLIP_RGP"] * ((r + D["TR_CLIP"] / 2) / (D["R_B3T"] + r + D["TR_CLIP"] / 2)) / D["BUF3_GAIN"] for r in _RPD))
# THE SWITCH AS WIRED (2026-12-25). The switch is a shorting one (make-before-break): with an opening one the drive loses its feedback and the post divider its lower leg between two positions,
# a full-power burst (21 to 23 dB over the playing). And no two positions' resistors may stand in parallel while neighbors are bridged (as separate resistors they halved the post divider: 5.9 dB
# down for as long as the knob rests between two positions). So the values above are totals of chains:
#   drive (deck A) and hold (deck B): the two strings above, CLIP_STR_A and CLIP_STR_B. A string resistor that opens is a fault to repair: the positions beyond it are silent, the ones before it
#     louder (the hold by 15 dB at the last position), no harm to the amp.
#   the hold's Gain following (deck D): 5.62k from node J to position 11's tap, then 1.88k to the one tap of positions 1-10, the wiper (ground) at the far end too.
#   post (deck E): a chain from the divider, its taps in the order of their totals (positions 10; 1, 8 and 9; 2; 3; 4, 5 and 7; 6 and 11), the wiper at its far end, and from the wiper TR-CLIP to
#     ground. A lost contact gives position 6's value (at most 0.5 dB louder), where separate resistors opened the divider's lower leg: 26 dB. Position 0's contact goes to ground through
#     CLIP_POST_0 beside TR-CLIP, with the whole chain in: R_B3B with the trimmer at its middle; from end to end the trimmer moves position 0 by -0.4 / +0.1 dB.
#   post tap (deck F): the 10k string, as it was. Position 0's contact is tied to position 1's on decks A, B and D, and to the string's top on deck F.
# Each step is one 0.1 % resistor or two in series; the sums are the totals above to the last digit (position 0's post within one in a million), so the netlist and the engine use the totals.
_g0 = (lambda r: r / (D["R_B3T"] + r))(sum(CLIP_CHAIN_POST) + 1 / (1 / sum(CLIP_POST_0) + 2 / D["TR_CLIP"]))
for _what, _is, _law in (("drive", [20 * math.log10(r / D["CLIP_RG"]) for r in D["CLIP_RF"]], _DRIVE_DB), ("hold", [20 * math.log10(a / b) for a, b in zip(D["CLIP_RF"], D["CLIP_RHIN"])], _HB),
                         ("post", [20 * math.log10(r / D["CLIP_RGP"]) for r in D["CLIP_RPOST"]], _PB), ("position 0's post", [20 * math.log10(_g0 / D["BUF3_GAIN"])], [0.0])):
    for _a, _b in zip(_is, _law, strict=True): assert abs(_a - _b) < 0.03, f"the Clip switch, {_what}: the chain gives {_a:.3f} dB, the law {_b:.3f}"
g_pi = PI["a"] * V2A["b"]
D.update(R_PIIN=0.0)
# the power section's input (2026-12-25): the Master's wiper -> the send buffer (an OPA2182 half, with 345p (330p + 15p) and its own 10p: the load the phase inverter's input put on the Master:
# its 100k leak, bootstrapped by the tail junction, looks like 138k, and its gate and capacitor like 368p) -> each channel's return op-amp, gain 1 + R_RETF / R_RETG -> 1k -> 1k -> R_RET -> 220n -> that
# phase inverter's gate 1. The loop's relay picks the return op-amp's input: the send buffer, or the DSP's output through 1u (100k to ground on both sides of the contact; no board's sheet says what DC it
# puts out, and a converter's pins rest at half its supply). R_MUA + R_MUB + R_RET are 3k: against the 10k first tried (the Master's own output resistance)
# the four recordings at Master 4.3 and 10 read within 0.07 dB in every third, 0.01 points of distortion and 0.004 LU, a soft note after a loud one the same, and hiss at Master 0 is lower. The gate's junction conducts, and the stage blocks, as it did against the
# Master itself; the gain makes up what they lose into the 138k. The mute's shunts stand behind the first and the second 1k: straight on the Master's wiper the charge of one PN4393's gate (12 pF at the
# sheet's most) made 27 mV at the speaker as it closed, here 6. OPA2182s, because their offset is what a closing shunt takes away
# The Master's load (2026-12-26): when the wiper fed the phase inverters' gates straight, their 100k leaks ended at the tail junctions, where the speaker's feedback is, so the
# wiper's own resistance (about 9k at Master 4.3, 25k at 7 to 8.5) and the leak were a small second feedback path. A load to ground instead took up to 0.39 dB from the lows at Master 7 to 8.5
# (a linear effect: the same with a signal 80 dB down). So the load ends where it did: per power section R_WT -> a contact of the second loop relay -> C_WT -> its tail junction. R_WTB keeps the
# contact at 0 V. With an effect up the path would close a loop through the effects board (at most -17.4 dB round, the board's own gain up to +28 dB with Echo and Reverb full up): the contact
# then takes R_WT to R_WTX and ground, sized so that an effect switched on at zero mix moves no third from 40 Hz to 10 kHz by more than 0.5 dB.
D.update(R_WT=200e3, C_WT=100e-9, R_WTB=1e6, R_WTX=165e3, C_SEND=10e-12, R_RET=1000, R_RETF=294, R_RETG=17.4e3, R_MUA=1e3, R_MUB=1e3, C_RETI=1e-6, R_RETI=100e3, R_RETC=100e3)
# phase inverter: J201 pair, same topology as the valve original (self-biased tail)
D.update(PI_RDA=PI["rda"], PI_RDB=PI["rdb"], PI_RB=PI["rb"], PI_RT=PI["rt"], PI_VDD=PI.get("vdd", 33.0), C_MILLER=10e-12)
# PI -> power-character stage: coupling cap + series resistor + 220k leak to a +0.75 V bias, ratio a_pwr * b_PI
PW_SENS = 0.316   # the power section's sensitivity against the valve original: 1.2 matched the valve pair's grid scale
# directly, which put the power stage's knee at 0.17 V into the phase inverter (a 2203's is about 1.4 V), so from Master 2-3 at
# any real Gain the power section was the limit; 10 dB less drive into the power-character gates puts it where the preamp, not
# the power section, sets the sound up to about Master 5
g_pw = PW["a"] * PI["b"] * PW_SENS
r_pi = PI["rda"]   # approximate source impedance of each PI output
r_ser = 220e3 * (1 / (g_pw * 220e3 / (220e3 + 40e3)) - 1) - r_pi   # the valve's 40k source / 220k leak, rescaled
r_ser = snap(max(r_ser, 1e3))
D.update(R_PWSER=r_ser, R_PWLEAK=220e3, PW_BIAS=PW["vbias"], C_PW=snap(0.022e-6 * (40e3 + 220e3) / (r_pi + r_ser + 220e3), E12C))
# power-character stage: two J201s in antiphase on the JFET rail (through 100R / 47 uF), idling mid-range
D.update(PW_RD=PW["rd"], PW_RS=PW["rs"])
# class AB power amp: LM3886 with mixed (voltage + current) feedback: open-circuit gain GV, output impedance RO (the
# valve stage's, about nine times the speaker's), closed-loop bandwidth 80 kHz, clipping 2.5 V inside each rail: a clamp at the
# speaker node (a sharp diode, IS 1e-12, N 0.05, RS 0.01, to 2.5 V inside each rail; the plug-in solves the same diode, at the
# thermal voltage of ngspice's 27 C: 1.4, until then its source switched to the rail behind 0.1 ohm)
b_pw = PW["b"]
D.update(GV=0.485 * b_pw * 0.7, RO=72.0, AMP_BW=80e3, AMP_DROP=2.5, CLAMP_IS=1e-12, CLAMP_N=0.05, CLAMP_RS=0.01, CLAMP_VT=NV)
# (1.4, decision 2026-12-09: the circuit is the product) the power amp as built: an LM3886 (TI SNAS091C; Rickhouse's
# macromodel, opamp_macro.lib's OPAMP core) with mixed feedback, its parts chosen for GV, RO and the 80 kHz pole above. Each
# power-character drain goes through LM_CIN (4.7 nF) into a 10M / 10M divider (each half with 33 pF across it, so the divider is flat: a 0.34 %
# load on the 68k drain) and an OPA2134 buffer: the drains swing 2.7 to 26.2 V at Master 8.84 / Gain 10, beyond a buffer's 13 V
# undivided. An OPA2134 difference amplifier (20k in, 10k feedback and to ground: gain 1/2) takes A - B, so the two drains' common
# mode (their shift with drive and Sag) cancels at the matched couplings and never reaches the speaker (a first draft fed each drain
# to its own LM3886 input through unequal couplings: 36 mA of speaker current at rest after a note). Then a 1k / 1.5 nF low-pass
# into the LM3886's + input (106 kHz: with the amp's own closed-loop roll-off, the 80 kHz pole; whole circuit within 0.12 dB of
# the behavioural amp's to 20 kHz at the four AC settings, 1.8 nF 0.18 dB low at 20 kHz). Feedback: RF from the output to the - input,
# RG + CG to ground, and the current feedback: the speaker's cold end returns through a 0.1 ohm sense resistor, an OPA2134 at gain
# 1 + 19.1k/1k reads it and feeds the - input through CC and RC, so the output impedance is RS (1 + AS RF / RC) = 71.9 ohm. Noise
# gain 1 + RF/RC + RF/RG = 38.45; x the divider's and the difference amp's 1/4: 9.6126 (GV 9.6127). CG and CC hold the DC gain at 1;
# through clipping they charge (the Rickhouse finding), which is the real part's recovery.
# (1.4, 2026-12-14) LM_CIN 4.7 nF (it was 0.1 uF): the drains' coupling into the 20M divider is a 94 ms high-pass (1.7 Hz). At 0.1 uF
# (2 s) it passed the drains' differential DC shift under Sag and clipping and let it decay over the next notes, so a train of
# notes at Sag 10 / Master 10 dipped and then swelled back +0.7 dB (+0.9 at Clip 10) and a note after a burst came out louder than
# rested; at 4.7 nF the shift settles inside the note (squash and hold, as 1.3.1): swell 0.00, after-burst -0.02 dB, within-note rise
# under 0.05 dB, 41 Hz +0.11 dB (82 Hz -0.01) against 0.1 uF; 10 nF still swells 0.07, 2.2 nF moves 41 Hz +0.24
# (1.4) the LM3886's + input returned through LM_RBLK behind LM_CBLK, the same DC resistance as its feedback: LM_RBLK + LM_RP = LM_RF, so its
# bias currents cancel (127-175 mV standing on the speaker before). There is no speaker servo: what is left is the LM3886's own offset at a DC
# gain of 1 and its offset current x LM_RF.
# (2026-12-23) THE FEEDBACK NETWORK AT HALF IMPEDANCE, ITS ELECTROLYTICS LOW-LEAKAGE. The bias current stands LM_RF x IB on the - input (100 mV at the
# sheet's 1 uA with 100k), and through LM_CC's leakage it reached the speaker: with bipolar electrolytics at their 0.03CV bound at 70 C, up to 199 mV
# at sheet maxima and 31 at typical parts, against the click bar's 15.9 mV (idle hiss at the defaults + 20 dB; ceiling 50, + 30 dB). Now LM_RF, LM_RG,
# LM_RC and LM_RBLK are halved. (2026-12-24) ITS CAPACITORS SMALL AND ALL FILM, NO DC SERVO: LM_CBLK 4.7 uF, LM_CG 4.7 uF, LM_CC 22 uF, each 63 V (until then
# pairs of electrolytics, 23.5 / 23.5 / 500 uF, and a servo per channel). The current feedback multiplies LM_CC's time constant by about 12: 500 uF made it 8.3 s,
# and the servo rang against it (56, -39, +10 mV over 10 s with an LM3886 at its sheet's maximum offset). With 22 uF the speaker's DC is within 5 mV of its rest
# 1.7 s after the offset comes on, and film leaks next to nothing: at the sheet's maxima (10 mV, IB 1 uA, IOS 0.2 uA) it rests at 19.2 mV, 19.7 with leakage at
# 70 C, about 1.5 with typical parts. Half of the 19.2 is the chip's offset, half its offset current in LM_RF. The response moves by 0.013 dB at 20 Hz (1.7
# degrees); loud 41 Hz puts 28 mV on LM_CC; the difference R against 1.3.1 at the reference setting is the same to four digits.
# (2026-12-24) ITS RESISTANCES HALVED AGAIN (LM_RF 24.9k, LM_RG 14.3k, LM_RC 698, LM_RBLK 23.7k), the films as they are: the offset current's half of the standing DC halves with
# LM_RF, 14.8 mV at the sheet's maxima instead of 19.2, and with it what the chip's temperature can move after TR-OUT is set (OFS_* below).
D.update(LM_CBLK=4.7e-6, LM_RBLK=23.7e3)
# (1.4, 2026-12-16, the family check: TI SNAS091C, "stable when operated at a closed-loop gain of 10 or greater") THE
# OUTPUT COIL. With the sheet's own open-loop phase (Figure 49: 180 degrees at about 2.8 MHz; fitted by two poles at 3.3 MHz and one at
# 21 MHz; TI's PSpice model SNAM041B has one pole at 10 MHz there and does not reproduce it) the
# LM3886's local loop ran below that gain: into the speaker crossover 736 kHz, phase margin 15 degrees, noise gain 9.6 (8 MHz chip);
# into 8 / 4 / 2 ohm resistive -11 / -22 / -39 degrees (unstable): the current feedback (the sense resistor's share) grows as the load's
# impedance falls, and with the Zobel across the speaker it reached the loop at every load. Now: an air-cored coil L_OUT (Jantzen Audio
# 000-L-0010: 0.10 mH +-3 %, 0.09 ohm +-5 %, 15 AWG litz, 400 W) with R_LOUT across it, between the LM3886's output (where RF takes its
# feedback) and the speaker; the Zobel and the global feedback (R_NFB) after the coil, so both the Zobel's and the load's currents fall
# through the sense resistor above the band whatever is plugged in, and the global loop still sees the speaker's own voltage; the sense
# amplifier an OPA1612 (fast enough that its own pole stays clear of the crossover). Every load (speaker, unplugged, 8 / 4 / 2 ohm, 8 ohm
# with 1-100 nF of cable, cable alone) at 2 and 8 MHz: noise gain 13.8 or more at crossover, phase margin 56.6 or more (51 with the
# excess-phase poles a third lower and the coil at either end of its tolerance); the response into the speaker within 0.1 dB of the
# released amp's to 5 kHz, 2 vs 8 MHz chips 0.22 dB apart at 10 kHz (the section's own part tolerances: 0.44 dB worst-case sum there),
# the top octave above 10 kHz within a few tenths of a decibel between chips. Substitution window: 68-150 uH with 47-68 ohm across it,
# DCR up to 0.5 ohm
D.update(L_OUT=100e-6, R_LOUT=47.0, R_LDCR=0.09, LM_RSF=19.1e3, LM_RSG=1e3)
# (2026-12-24) LM_CDIV 33 pF (10 until then): it shunts the 10M dividers' own thermal noise, 0.5 dB of the hiss at Master 0 around 800 Hz
D.update(LM_CIN=4.7e-9, LM_RDIV=10e6, LM_CDIV=33e-12, LM_KD=0.5, LM_RDA=20e3, LM_RDB=10e3, LM_RP=1e3, LM_CP=1.5e-9, LM_RF=24.9e3,
         LM_RG=14.3e3, LM_CG=4.7e-6, LM_RS=0.1, LM_AS=1 + 19.1e3 / 1e3, LM_RC=698.0, LM_CC=22e-6)
# (2026-12-24, family decision) THE LM3886'S OFFSET IS TRIMMED AT BUILD, one trimmer per channel: OFS_RT (100k, 25 turns) between +15 and -15 V with OFS_RE at each end, its wiper
# through OFS_RI into the foot of the feedback divider (the node of LM_RG and LM_CG). DC standing on the speaker is not heard, but when the speaker switch opens the cone springs
# back and the speaker itself makes 1.7 to 3.2 times that voltage (the higher the lower its electrical Q). At DC the trimmer's current runs through LM_RF: straight from +-15 V 10M
# would give +-37 mV here, over twice what is needed (LM_RF is 24.9k), so OFS_RE narrows it to about +-21 mV, one turn 1.7 mV. LM_CG holds the foot at ground for audio, so rail noise and the 10M's own do not reach the sound.
D.update(OFS_RT=100e3, OFS_RE=39.2e3, OFS_RI=10e6, LM_VOS_MAX=10e-3, LM_IB_MAX=1e-6, LM_IOS_MAX=0.2e-6)   # the last three: SNAS091C, the table's maxima
# the LM3886 macromodel's parameters (hardware/spice/lm3886.lib OPAMP; the plug-in solves the same model): gain-bandwidth, slew,
# open-loop DC gain, second pole, output swing short of each supply pin (the softplus knee LM_KNEE), output resistance, the
# integrator's clamp outside the pins (LM_XCL), its capacitor (LM_C1OP)
# (1.4, 2026-12-14) the Clip stage's op-amps as parts (netlist.py op_stage / OPAMP, the macromodel the LM3886 uses): until now ideal
# 1e5 VCVSs with a 2 pF aid on each summing node; with the drive on its rail the ideal stage wound its internal node up to +-245 kV
# and the loops' time constants (about 0.3 ps) stalled ngspice on a hot burst (burst_recovery, Clip 10). From the data sheets:
# OPA2134 (TI SBOS058B: GBW 8 MHz, slew 20 V/us, AOL 120 dB, swing (V+)-1.2 / (V-)+0.5 at 10k and -1.5 / +1.2 at 2k, 4 mA);
# Rails: (1.4, decided 2026-12-16) +-15 V about ground from the LM317 / LM337 pair (until then the 30 V supply about a mid-rail). The OPA2134's swing is taken as
# 1.5 V from each rail (13.5 V, BUF_SWING: the engine's op-amp swing, inside the data sheet's 2k / 10k range); the second pole
# (30 MHz) and open-loop output resistance (40 ohm) are the macromodel's defaults, not data-sheet figures (inside the loops they
# change nothing audible). renn: the input noise as a resistor (OPA2134 8 nV/rtHz = 3.86k).
# Each OP_<part> is the macromodel's parameters in the order of OP_PARAMS (netlist.py: gbw, sr, a0, p2, dhi, dlo, ro, renn, iq).
D.update(OP_RAIL=reg_vout(D["REG_R2_OP"]),   # (1.4) the +-15 V regulators' nominal output (the engine's op-amp rail)
        
         OP_OPA2134=(8e6, 20e6, 1e6, 30e6, 1.5, 1.5, 40.0, 3.86e3, 4e-3),
         # (option A) the wiper follower: OPA2140 (TI SBOS498: 11 MHz, 20 V/us, rail-to-rail output (0.35 V), 5.1 nV/rtHz (renn = en^2 / 4kT),
         # 1.8 mA a channel)
         OP_OPA2140=(11e6, 20e6, 2e6, 30e6, 0.35, 0.35, 40.0, 1.57e3, 1.8e-3),
         # (2026-12-25) the four op-amps whose offset the Clip switch hears most with nothing playing, the Clip buffer at the Gain wiper, the drive, the strings' buffer and the hold, are choppers. The macro has no clock
         # in it: tones and noise from the chopping are checked on the first bench build, the strings' buffer first, Clip 10 at Gain 9.6. The second pole follows the sheet's own load condition.
         # OPA2182 (TI SBOS936E): 5 MHz at a gain of 1000; the second pole from unity at 3.6 MHz with 100 pF on the output (the sheet's own load), whose pole with the 320 ohm is the other part; 10 V/us; AOL 150 dB; 0.5 V from each rail at 2k; open-loop output 320 ohm; 5.7 nV/rtHz; 0.85 mA; offset 4 uV at most, input current 1 nA, 0 to 85 C
         OP_OPA2182=(5e6, 10e6, 3e7, 7.5e6, 0.5, 0.5, 320.0, 1.96e3, 0.85e-3),
         # (1.4, 2026-12-16) the LM3886's current-sense amplifier: OPA1612 (TI SBOS450C: 40 MHz at G = 1 (80 MHz at G = 100), 27 V/us,
         # AOL 114 dB at 2k, swing 0.6 V from each rail at 2k, 1.1 nV/rtHz (renn 73 ohm), 3.6 mA a channel; its second pole is not on the
         # sheet: 100 MHz assumed, above anything the loop sees). Until 1.4's stability fix an OPA2134 (ideal in the netlist).
         OP_OPA1612=(40e6, 27e6, 5e5, 100e6, 0.6, 0.6, 40.0, 73.0, 3.6e-3))
# (1.4, 2026-12-16) THE OP-AMP MACRO'S SUPPLY TABLES (the family macro, hw/opamp_macro.lib, Rickhouse's, copied by hash): per part a
# powered gate g (gt: total supply span V, gf: 0..1, the output stage's drive) and a quiescent table q (qt V, qf: x iq, anchored to 1
# at the sheet's table condition, run to the top of the range). Below each sheet's minimum supply the sheets say nothing: the gate's
# ramp there (0 up to 1.2 V, a smoothstep to 1 at the minimum) is a LABELED ASSUMPTION (the family macro's default), as is the
# quiescent ramp below the minimum.
#   OPA2134 (TI SBOS058B): minimum 5 V (+-2.5); no IQ-vs-supply figure: q flat at 1 from 5 V, a LABELED ASSUMPTION.
#   OPA2140 (TI SBOS498F): minimum 4.5 V; IQ 1.8 mA typ over 4.5-36 V; shape Fig. 6-14 (UH-20's reading, iq_vs_supply.txt a2734f8c:
#     1.60 mA at 4.5 V, 1.62 at 8, 1.64 at 16, 1.66 at 24, 1.69 at 30, 1.71 at 36), anchored to 1 at the +-15 V rail it runs on.
#   OPA1612 (TI SBOS450C): minimum 4.5 V; Fig. 25 flat at 3.6 mA (the table's typical) over 4.5-36 V.
#   LM3886 (TI SNAS091C): the table's 50 mA typ at +-28 V (LM_IQ) x lm3886_iq's shape (Fig. 6 as read above); its gate follows the
#     figure's undervoltage-release step (+-8.1 to +-8.5 V: 16.2-17.0 V span).
_G45 = ((0, 1.2, 2.0, 3.0, 4.0, 4.5), (0, 0, 0.148, 0.554, 0.939, 1))
_G5 = ((0, 1.2, 2.121, 3.273, 4.424, 5.0), (0, 0, 0.148, 0.554, 0.939, 1))
OP_TABLES = {
    "OPA2134": _G5 + ((0, 1.2, 2.15, 3.1, 4.05, 5.0, 36.0), (0, 0, 0.156, 0.5, 0.844, 1, 1)),
    "OPA2140": _G45 + ((0, 1.2, 4.5, 8.0, 16.0, 30.0, 36.0), (0, 0, 1.60 / 1.69, 1.62 / 1.69, 1.64 / 1.69, 1.0, 1.71 / 1.69)),
    "OPA2182": _G45 + ((0, 1.2, 2.025, 2.85, 3.675, 4.5, 36.0), (0, 0, 0.156, 0.5, 0.844, 1, 1)),   # SBOS936E: 4.5 V minimum
    "OPA1612": _G45 + ((0, 1.2, 2.025, 2.85, 3.675, 4.5, 36.0), (0, 0, 0.156, 0.5, 0.844, 1, 1)),
    "LM3886": ((0, 16.2, 16.4, 16.6, 16.8, 17.0), (0, 0, 0.156, 0.5, 0.844, 1),
               (0, 7.6, 16.2, 17.0, 56.0, 80.0, 120.0), tuple(lm3886_iq(v / 2) / lm3886_iq(28.0) for v in (0, 7.6, 16.2, 17.0, 56.0, 80.0, 120.0))),
}
# (1.4, 2026-12-23) THE INPUT COMMON-MODE RANGE, volts inside each rail (vcml above V-, vcmh below V+), and the output's current limit: the
# family macro's OPAMPX core takes them, so a follower driven past its part's range limits as the part does. OPA2134: (V-) + 2.5 to
# (V+) - 3.5, 36 / 30 mA (TI SBOS058B rev. Nov 2024 p. 7-8); OPA2140: (V-) - 0.1 to (V+) - 3.5 (TI SBOS498F p. 6), source 36, sink 30 mA;
# OPA1612: +-(V - 2) (TI SBOS450C), 55 / 62 mA. Past the range neither part reverses phase: "The OPAx134 series of operational amplifiers
# are free from output phase-reversal problems" (SBOS058B 6.2.4); the OPA2140's output limits into the appropriate rail (SBOS498F 7.3.6).
OP_CM = {"OPA2134": (2.5, 3.5, 36e-3, 30e-3), "OPA2140": (-0.1, 3.5, 36e-3, 30e-3), "OPA1612": (2.0, 2.0, 55e-3, 62e-3),
         "OPA2182": (-0.1, 2.5, 65e-3, 65e-3)}   # OPA2182: (V-) - 0.1 to (V+) - 2.5, 65 mA (SBOS936E)
# (2026-12-25) A SMALL CAPACITOR ACROSS THE FEEDBACK of every op-amp stage with kilohms there. The resistors and the capacitance at the - input (the part's own 6 to 17 pF, 5 pF of board, 20 pF more where the Clip switch's
# wires reach it) turn the loop's phase, and 50 pF at the output turns it further: without these the margins were 4 to 39 degrees at seven stages; with them, and with R_OSER, 50 or more at 100 pF (leftout: every stage at 50 and 100 pF). C0G.
# R_OSER: 220 ohm between the output pin of the Clip buffer, the strings' buffer and the hold (R_OSERT: 430 ohm at the send buffer and the return stages, whose feedback resistors are low, 680 ohm and 470 ohm / 17.4k, for their noise) and everything they drive, the feedback resistor from the far side (so no error in the sound), the capacitor from the pin: 100 pF of wiring then can't upset them.
D.update(CFB=dict(BK=33e-12, B1=10e-12, B5=33e-12, OA=3.3e-12, OH=33e-12, B2=10e-12, KP=4.7e-12, DA=10e-12, SG=10e-12, RT=180e-12, SND=180e-12), R_OSER=220.0, R_OSERT=430.0, R_BKF=10e3, R_SNF=680.0)
D.update(R_B1F=14.9e3, R_B1G=10e3)   # V1's buffer's gain (BUF1_GAIN 2.49 = 1 + R_B1F / R_B1G; 14k, 2.4, until 2026-12-25: the rest makes up what the 1M below takes from V1)
# V1's buffer's own input, 470 nF into 1M (2026-12-25; 47 nF into 10M until then, the same 0.34 Hz). Hot, the film's leakage from V1's 18 V drain into 10M stood the buffer at 1.9 V, the next film passed some on to
# the Gain pot, and the Clip switch turned that into a click with nothing playing whenever one of its decks came late. The guitar doesn't see this resistor (the jack's is R_JBIAS).
D.update(R_B1IN=1e6, C_B1IN=470e-9)
# (1.4, 2026-12-23) THE GAIN WIPER'S AND THE COLD DRAIN'S BUFFERS KEPT INSIDE THEIR INPUT RANGES (measured at mains 0.9, low regulators, 0 dB
# playing: the two wiper followers 1.0 V past the top of the range, the cold drain's buffer 3.1 V past the top and 4.4 V past the bottom,
# 1.9 V beyond its negative rail, where its input diodes pump the 47 nF and move the cold clipper's bias).
#  - Wiper: BU1's output is dropped to 0.751 by R_GSRCT / R_GSRCB, whose parallel value is the 3.83k source the Gain network always had, and
#    each wiper follower (BU5, WF) makes it up (1 + R_WFF / R_WFG = 1.332). BU1 limits before either follower can leave its range, at any level
#    and knob position; every level after the followers is unchanged.
#  - Cold drain (2026-12-23): BU2 is DC-coupled. The stage's average moves by volts on clipped notes, and a capacitor there moved the point where
#    BU2 clips from note to note. 5.11M over 3.24M (15 pF; 18 pF + the op-amp's 6 pF, SBOS058B) from the drain to a reference of -11.8 V, made up by
#    1 + R_B2F / R_B2G = 2.58: 0 V out at the drain's rest, 18.4 V. J2's own trimmer is set first, by its drain resistor's drop as before; then TR-BU2, in
#    the reference, for 0 V at BU2's output: that one reading takes out the resistors' and rails' tolerances and the transistor's VBE, which would
#    otherwise move J2's rest by up to 1.5 V (0.9 rss) if its trimmer had to do both. The reference follows the drain's drift with temperature: a
#    VBE multiplier (R_REFC over R_REFD + TR-BU2), its feed from -15 V tapped at R_REFA / R_REFB, filtered by R_REFF / C_REFF. Over the J201 window BU2 rests
#    within +0.67 / -0.55 V from 0 to 50 C and -0.91 V at 70 C with leakage, which moves the owner's setting by R
#    0.9989 at least (0.9976 at 70 C); the capacitors moved it by 0.9973.
D.update(R_GSRCT=5.11e3, R_GSRCB=18.2e3, R_GSRCX=97.6e3, R_WFF=3.32e3, R_WFG=10e3, R_B2T=5.11e6, R_B2B=3.24e6, C_B2T=15e-12, C_B2B=18e-12, C_OPIN=6e-12, R_B2F=15.8e3, R_B2G=10e3,
         R_REFA=2.67e3, R_REFB=348.0, R_REFC=33.2e3, R_REFD=1.8e3, TR_BU2=1e3, TR_BU2_NOM=410.0, R_REFF=10e3, C_REFF=47e-6)
def op_table_params(part):   # the instance parameters gt1..gt6 gf1..gf6 qt1..qt7 qf1..qf7
    gt, gf, qt, qf = OP_TABLES[part]
    return " ".join([f"gt{i + 1}={v!r}" for i, v in enumerate(map(float, gt))] + [f"gf{i + 1}={v!r}" for i, v in enumerate(map(float, gf))]
                    + [f"qt{i + 1}={v!r}" for i, v in enumerate(map(float, qt))] + [f"qf{i + 1}={v!r}" for i, v in enumerate(map(float, qf))])
D.update(LM_GBW=8e6, LM_SR=19e6, LM_A0=5.6e5, LM_P2=1.0e6, LM_DHI=1.6, LM_DLO=2.5, LM_RO=0.25, LM_RENN=17.5e3, LM_IQ=lm3886_iq(28.0),   # (1.4) one chip at the table condition (50 mA, +-28 V); the macro scales it by OP_TABLES["LM3886"] (was 25e-3)
        
         LM_KNEE=0.15, LM_XCL=1.0, LM_C1OP=1e-9)
# speaker: 8 ohm, Re 6.4, Le 0.35 mH, fs 75 Hz, Qms 4, Qes 0.6
D.update(SPK_RE=6.4, SPK_LE=0.35e-3, SPK_FS=75.0, SPK_QMS=4.0, SPK_QES=0.6)
# the Zobel network on each amp's output, 10R + 470n: far above audio it holds the load near 10R where the speaker's
# inductance would let the feedback loop's gain keep rising. It was in the parts list (10R + 100n) since v1.1 but left out of
# the simulation until 1.3; without it the simulation rang rail to rail at 128 kHz with Feedback 9 or more and Presence low.
# 100n left the loop crossing unity again near 60-70 kHz with 26-36 deg of margin; 470n brings the crossing down to about
# 30 kHz with 72 deg (ngspice, Feedback 10, Presence 0), which also leaves the plug-in's one-sample loop delay a safe margin.
D.update(R_ZOB=10.0, C_ZOB=470e-9)
# negative feedback: speaker -> 62k -> node F (7.32k to ground, so with the Feedback pot across it F sees 6.8k; Presence =
# 100n + the 50k reverse-log pot + 68R to ground; a step network, 820R + 10n to ground, holds the loop's gain down far above
# audio) -> 100k Feedback pot as a divider (its law: FB_LAW below) -> its wiper -> 1u -> the phase inverter's gate 2
# (1M leak). The valve network's 4.7M Feedback pot is replaced by the divider: F is the speaker times the presence shape, the
# pot sets how much of it returns.
# The presence network is a 2203's / 1959's (a 4k7 shunt with 0.1u + 5k to ground) scaled to node F. What a presence control
# can do is set by the feedback it shunts: a 2203 runs about 10 dB of it. 1.2 had about 2 dB at 1 kHz at full Feedback (1.5M)
# and Presence moved the sound about 1 dB; 62k gives about 13 dB (loop gain 3.2 at 1 kHz with Presence at 0), and Presence
# moves the spectrum's shape about 6 dB at Feedback 10 and 3 dB at Feedback 5. The presence pot is a reverse-log 50k
# (Presence 10 its short end) with a 400:1 law, R = 50k (400^x - 1) / 399 at x = 1 - presence/10, so each quarter of its
# travel shunts the feedback about as much more as the last (a 10% audio taper did half of its work in the last quarter).
D.update(R_NFB=62e3, R_FBSHUNT=7.32e3, R_FBPOT=100e3, C_PRES=100e-9, R_PRESPOT=50e3, R_PRESMIN=68.0, L131_PRES_K=400.0, R_STEP=820.0, C_STEP=10e-9, C_FB2=0.22e-6, R_FB2LEAK=1e6)   # (2026-12-23) C_FB2 0.22 uF (1 uF until then): the phase inverter's second gate charges through R_FB2LEAK, and at the earliest
# un-mute after power-on its drain was still 2.0 V off its rest point; now inside its tolerance. Response within 0.07 dB at 20 Hz, 0.03 at 41
# 1.3's tapers: each knob's pot law is its circuit law (above) read through a taper, piecewise linear in the knob's travel
# through these three points at its quarters (0-10 units of the law's own travel): set from fine sweeps of the plug-in
# at every context, so that every quarter of every knob is heard (1.3's digital pots took any law). Identity: 2.5, 5, 7.5.
# Treble 1.5 / 3.5 / 6.0 (2026-11-29; was the identity): at lead, Master 9.5 its top quarter moved the shape 0.75 of the 1 dB floor;
# these knots put every quarters context at least 1.37x its floor (the base tone check 1.90 / 1.85 / 1.75 / 2.30 dB, 29 % at most).
# Middle 2.75 / 5.0 / 7.25 (2026-11-29; was 3.0 / 5.25 / 7.25), interpolated from an identity sweep at the re-derived contexts:
# Middle's shape (4.6 dB) splits 1.21 / 1.15 / 1.12 / 1.15 dB at base (5-7.5 was 1.0, under the 1.0 dB floor), each quarters context alike
# Presence 2.5 / 5.0 / 6.75 (2026-11-29, re-picked on the new Master law, where lead at Master 9.5 is hotter: 3 / 5 / 7 left its top
# quarter 0.6 dB against the stock network's 0.61 floor; now 0.64, base tone 1.3 / 2.8 / 2.2 / 3.9 dB = 57 %, small signal 2.9 down /
# 6.8 up from 5). The first 1.3 re-pick, 3.0 / 5.0 / 7.0 (decision; was 2.5 / 4.5 / 5.5): on 1.3's gain map the old knots put 83 % of
# the tone check's shape in the top quarter (base, Feedback 10); these spread it 1.8 / 2.3 / 2.5 / 3.5 dB (52 %), keep the six
# quarters contexts at least 1.9x their floors and the small-signal range 3.0 dB down / 6.7 up from Presence 5. (The stock 2203
# network, a 22k linear pot across the 4k7 tail with 0.1u from its wiper, impedance-scaled to node F, bunches 94-112 %.)
# Presence 3.0 / 5.0 / 6.75 (2026-12-01, decision (b)): on the suite's masking-aware shape_of the first quarter of 2.5 / 5 / 6.75
# read 0.7 dB against the stock 2203 network's re-derived floors (0.92 / 0.89 / 0.63 / 0.92 / 0.91 / 0.56); picked from an
# identity sweep on the masked shape: every quarters context passes its floor (first quarter 1.0 dB), base tone
# 1.8 / 2.3 / 2.2 / 3.9 dB (57 %), lead Master 9.5's top quarter 0.6 (floor 0.56), small signal 12.4 / 14.3 / 22.2 dB at 0 / 5 / 10.
# Before: 2.5 / 5.0 / 6.75
# Bass 1.0 / 2.8 / 4.5 (1.4): on the re-vendored suite (in-band shape, 2026-12-09) Bass's 5-10 carried 60-62 % of its move at every
# context (quarters 1.6 / 2.0 / 2.7 / 3.0 dB of 9.4 at clean M3); the shape moves about 1.34 dB per tenth of the law between the
# first and third knots, so the middle knot 2.5 -> 2.8 moves about 0.4 dB from the top half to the bottom (about 43 / 57 %).
# Only Bass settings strictly between 2.5 and 7.5 move: the base (7.73), the default (7.7), every preset and every reference
# setting are outside. Before: 1.0 / 2.5 / 4.5
# Presence 3.0 / 4.826 / 6.75 (1.4, decision 2026-12-09): the re-vendored suite's quarters read lead Master 9.5 (hot)
# 62 % in 0-5. The middle knot by minimax over the six quarters contexts' half shares (in-band shape, Feedback 7.16; identity-taper
# sweep): 4.81 gives the minimum worst half, 58.6 %; 4.826 (= 3 + 1.68 / 0.92) costs 0.2 points (58.8 %) and puts the
# default (old 4.6, pot 0.468) exactly on the plug-in's 0.1 grid at 4.8. Every setting renumbered to the same pot position: default
# 4.6 -> 4.8, the presets' 6 -> 6.1 (6.136 exactly: the plug-in's knobs step 0.1), base 5 -> 5.226. Before: 3.0 / 5.0 / 6.75
# (1.4, the pots block below) these knots now live on only as the migration's: 1.3.1's (Bass 1 / 2.5 / 4.5, Presence 3 / 5 / 6.75; 1.4's
# re-picks above, 2.8 and 4.826, never shipped)
D.update(L131_TAPER_BASS=(1.0, 2.5, 4.5), L131_TAPER_MID=(2.75, 5.0, 7.25), L131_TAPER_TREB=(1.5, 3.5, 6.0), L131_TAPER_PRES=(3.0, 5.0, 6.75))
# the Feedback pot's law (1.3: a 100k digital pot; 1.4 a plain module, below): its wiper's ratio a monotone cubic (C1, Rootstock CustomTaper) through
# FB_LAW at the knob's quarters. (1.3, 2026-11-29) Re-derived on an identity-law build from the cliffs and quarters measures at the
# six contexts (clean, crunch, lead at Master 3-9.5, on the new Master law), whole and half steps: the loop's tone moves most in its
# first few percent (the speaker's damping and the presence corner), its loudness evenly in dB of feedback, and with the power
# section working (clean, Master 9.5) its THD falls fastest at 15-30 %, so the law starts slow and ends near linear; and the tone
# check (base) wants every quarter at least 15 % of the shape's 13 dB move, which the first pick (7.5 / 22.5 / 52.5 %) missed in its
# top quarter (1.6 dB of 13.1). These knots hold all three: worst 1.06x (the tone share), the cliffs 1.4x. It replaces 1.3's
# piecewise taper (4 / 5.5 / 7) into x^2.6, whose 1 -> 2 moved the shape 2.9 dB (2.8x its median) and whose 9 -> 10 moved 1.6 LU
D.update(L131_FB_LAW=(0.0375, 0.15, 0.45))
# (1.4, the owner 2026-12-09: "no controller ships", no digital pots, not even for one knob's curve) THE KNOBS ARE PLAIN POTS. Each is a
# Vishay Sfernice P11A module (conductive plastic, 12.5 mm modular: up to seven modules on one shaft; tapers A linear, L log, F
# reverse log; +/-5 % independent linearity; a custom law is specified as the README's table with total resistance within +/-20 % and the ohmmeter test there), with 0.1 % E96 resistors where a law needs shaping. The
# datasheet draws L and F as smooth curves, about 10 % and 90 % at mid-travel, given by no formula: here L(x) = (81^x - 1) / 80
# and F(x) = 1 - L(1 - x) (POT_LK). The laws are what these parts do, chosen as the digital ones were (each knob unit's effect in
# proportion), and the plug-in maps a 1.3 project's knob numbers onto them exactly (L131_*:
# 1.3.1's laws), so an old project loads at its old pot positions.
#   Gain: the network is driven through 3.83k + 16k || 15n, so a shaped divider (a shunt at the wiper) would drop the whole law and
#     move the shelf: the pot's two parts are rheostats on the Gain shaft that keep about 1.3's 100k pot impedance (sum within 5 %):
#     upper = (R_GUS + a 220k linear module from its far end to the wiper) || R_GUPAR (R_GUS at the top lug, so the linear module's
#     wiper is the Gain wiper); lower = ((the same module's other section, 220k x r, || R_GQ) + a 220k L module + R_GLA) || R_GLPAR.
#     The linear section saturated by R_GQ is the law's foot: it lifts 0.5 - 1.5 onto 1.3's law (-30.7 / -28.0 / -25.8 dB at 5 / 10 /
#     15 %, 1.3 -30.7 / -28.3 / -25.9; 0.5 -> 1.5 moves 5.0 dB, 1.3 4.8, the plain log module 11.5) and is zero at Gain 0. (1.4, 2026-12-12)
#     R_GLA is the law's floor: Gain 0 sits at -53 dB, where 27 ohm gave 1.3's -71 dB, because from a floor that low the foot rose 18.4
#     dB in the first 0.001 of travel (a step at an infinitesimal move: the suite's end_steps); with 221 ohm the first 0.001 moves at
#     most 0.42 of what the first 0.01 does, and R_GQ 2.74k (3.01k before) holds the law from 5 % up within 0.07 dB. Gain 10 -0.80 dB as 1.3. Law -21.8 / -12.8 / -5.8 / -2.6 dB at 25 / 50 / 75 / 90 % (1.3 -21.1 / -9.1 / -5.3 / -2.3). The
#     network's response against 1.3's at the same ratio: within 0.34 dB (both Bright states), source resistance within 5 %
#     Bright's cap sits across the upper part, as on a 2203. (1.4, option A: the hold's replica,
#     two more modules, is gone; the gate is fed through a fixed R_GATESER, so no tracking tolerance applies to the Gain shaft.)
#   Master: (2026-12-10, the owner: a custom-taper module, with Bass and Presence; the part spec is hardware/README.md's table) 1.3's law (L131_MASTER_LAW) on a 100k divider, as before
#     the pots. No stock-part network meets 1.3's law, its 9 -> 10 step (1.6 dB, which the suite's cliff check needs) and the 1.3
#     null together: a constant-100k linear + log mix at a = 0.45 fails the 9 -> 10 cliff (top step 2.4 dB: shape 2.6x its
#     neighbour, limit 1.8x; a = 0.25: 3.0 dB, 4.1x); loaded two-module networks either hold the impedance and lose 3.6 - 4.7 dB at
#     Master 10, or reach full level and move the impedance 36 - 53 % (a wiper-to-top 47.5k: -16 dB null, -1.1 LU)
#   Feedback: 100k L, a divider from node F, with R_FBT from its wiper to its top lug (a dual module, both power sections); its input
#     impedance (lower + upper || R_FBT) loads node F, so the engine's feedback network carries it.
#   Treble: 25k, each part a linear-plus-log pair of rheostats (R_TA linear: a 10k and a 5k module; R_TL a 10k L), so the total stays
#     25k at every setting (a true 25k divider at a shaped law, 0.6 x + 0.4 L(x): 16 / 34 / 58 % at the quarters, 1.3's 15 / 35 / 60):
#     six modules on its shaft.
#   Bass, Presence: (2026-12-10, the owner: custom-taper P11A modules, specified by hw/README.md's tables: a maker's catalogue option; no stock module, alone or two in a network, does it: hw/README.md)
#     (2026-12-24, decided) new laws, each smooth: straight lines between the quarters put a corner in the slope (Bass 0.82 dB per unit at 7.5). Presence: the travel of the 400:1 law through
#     3.375 / 4.625 / 6 at the quarters (was 3 / 4.826 / 6.75: its top quarter was all but dead at lead, Master 9.5; 6.125 until the final supply, on which that quarter fell under its floor again: at 6 it has 9 % over it and the third quarter 8).
#     (2026-12-25, measured on the final circuit; the in-band shape each half of the travel moves) No one taper balances Presence's halves everywhere: the second half moves more at clean
#     Master 3 and 6.5, crunch and lead (39-40 % / 60-61 %), the first half at lead, Master 9.5 (61.4 % / 38.6 %) and clean, Master 9.5 (53 % / 47 %). Moving the middle knot would even one group
#     and tilt the other further, so the 61.4 % stands; no quarter is dead at any of the six
#     Bass: its share of 100k through BASS_LAW at BASS_LAW_X, a monotone
#     cubic in log(share / BASS_LAW_C + 1); the quarters are 1.75 / 3.5 / 5.5 of 1.3.1's track (was 1 / 2.8 / 4.5), the point at 0.875 keeps the last quarter even.
#   Middle: a 1k linear module with R_MIDAP across it and a 2.2k L module in series as a rheostat, R_MIDPAR across both, plus R_MIDMIN (2.5k at 10).
#     (2026-12-27) R_MIDAP is new and R_MIDPAR was 11.5k: with the modules at their 20 % ends, the capacitor at 5 % and the law 3 % off the last quarter moved 0.86 dB
#     (0.96 as drawn); now no quarter moves less than 1.07 dB as drawn, 1.04 with the law 3 % off, 0.98 with everything at its ends.
#   Sag: (1.4) a stock 22k linear module with SAG_RPAR across it as the rheostat in the droop amplifier's gain leg, so the emulated source
#     resistance is SAG_REFF x its share at the knob (until 2026-12-14 a 10k linear module with R_SAGPAR 15k across it).
D.update(POT_LK=81.0, R_GUP=220e3, R_GQ=2.74e3, R_GLP=220e3, R_GLA=221.0, R_GLPAR=162e3, R_GUS=9.53e3, R_GUPAR=187e3, R_FBT=150e3,
         R_TA=15e3, R_TL=10e3, R_MIDA=1e3, R_MIDAP=3.01e3, R_MIDL=2.2e3, R_MIDPAR=16.2e3,
         BASS_LAW_X=(0.25, 0.5, 0.75, 0.875, 1.0), BASS_LAW=(0.021, 0.0486, 0.1125, 0.2, 1.0), BASS_LAW_C=0.02, PRES_LAW=(0.3375, 0.4625, 0.600))
D.update(CLIP_NET_CHK_P=tuple(_netdb(D["CLIP_NET_P"], i / 10) for i in range(11)), HOLD_CHK_1=tuple(_holddb(D["HOLD_RB"][0], i / 10) for i in range(11)), HOLD_CHK_N=tuple(_holddb(D["HOLD_RB"][-1], i / 10) for i in range(11)))   # (after POT_LK)
SCALES = dict(a_v1=V1["a"], b_v1=V1["b"], a_cold=COLD["a"], b_cold=COLD["b"], a_v2a=V2A["a"], b_v2a=V2A["b"], a_pi=PI["a"], b_pi=PI["b"], a_pw=PW["a"], b_pw=PW["b"],
              err=dict(V1=V1["err"], cold=COLD["err"], V2a=V2A["err"], PI=PI["err"], power=PW["err"]))

# only for the checks at other mains voltages and at the parts' tolerance ends (the suite's swell rows): HW_MAINS 0.9 is 108 V; HW_LOW_END 1 puts the parts that decide a swell at their worst ends
TEST_ONLY = {"VNL": " * HW_MAINS", "CJ": " * (HW_LOW_END ? 0.8 : 1.0)", "RFEED": " * (HW_LOW_END ? 0.95 : 1.0)", "SAG_TAU": " * (HW_LOW_END ? 1.06 : 1.0)"}

def header():
    out = ["// generated by hardware/design.py: every part value of the circuit the plug-in simulates. Do not edit by hand.",
           "#pragma once", "#ifndef HW_MAINS", "#define HW_MAINS 1.0   // the mains voltage over 120 V (test builds only)", "#endif", "#ifndef HW_LOW_END",
           "#define HW_LOW_END 0   // 1: the parts behind a swell at the ends of their tolerances (test builds only)", "#endif", "namespace hwc {"]
    for k, v in D.items():
        if isinstance(v, dict): continue   # the capacitors across the feedbacks: out of the audio band, not in the engine
        out.append(f"constexpr double {k}[{len(v)}] = {{{', '.join(repr(float(x)) for x in v)}}};" if isinstance(v, tuple) else f"constexpr double {k} = {v!r}{TEST_ONLY.get(k, '')};")
    out.append(f"constexpr int CLIP_N = {len(D['CLIP_RF'])};   // the Clip switch's positions above 0"); out.append("}"); return "\n".join(out) + "\n"

if __name__ == "__main__":
    open(os.path.join(H, "..", "source", "dsp", "HanwellCircuit.h"), "w").write(header())
    json.dump(dict(values=D, scales=SCALES), open(f"{H}/values.json", "w"), indent=1)
    print("stage shape errors:", {k: f"{100*v:.2f}%" for k, v in SCALES["err"].items()})
    print(f"gain-network ratio a_cold*b_V1 = {COLD['a']*V1['b']:.3f}; Y ratio a_V2a*b_cold = {V2A['a']*COLD['b']:.3f}; PI input divider {g_pi:.3f} (R {D['R_PIIN']/1e3:.0f}k); PI->power ratio {g_pw:.3f} (series {D['R_PWSER']/1e3:.0f}k, C {D['C_PW']*1e9:.2f} nF)")
