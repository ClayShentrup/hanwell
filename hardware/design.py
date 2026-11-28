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
V1 = pick("V1", 30, 39e3, 1200); COLD = pick("cold", 30, 68e3, 4700); V2A = pick("V2a", 30, 100e3, 2200)

D = {}
# supplies: +/-41.3 V unregulated from a 2 x 30 VAC toroid (0.4 ohm source, 10 mF per rail), then each rail through a
# MOSFET source follower (IRF540N / IRF9540N on a heatsink) whose gate is fed from the raw rail through REG_R with REG_C to
# ground (a capacitance multiplier): the LM3886s' rails are the gate voltage less REG_VGS, at most the raw rail less
# REG_DROP. The Sag circuit sinks a current from both gates, which is how it moves the power amp's supply. +30 V regulated
# preamp rail from its own winding; the "JFET rail" for the phase inverter and power-character stages fed from the + rail
# through 470R into 33 uF (and on through 100R into 10 uF for the power-character stages), so it follows the power supply.
D.update(VNL=41.3, RSRC=0.4, CRES=10e-3, IQ=0.06, REG_R=1e3, REG_C=47e-6, REG_VGS=4.0, REG_DROP=1.0,
         PRE_VDD=30.0, RFEED=470.0, CJ=33e-6, EMU_DIV=1.0, EMU_DIV_R=100.0, EMU_DIV_C=10e-6, EMU_DIV_LOAD=60e3)
# Sag. A valve amp's supply sits highest at rest and droops as the playing loads it: the pick lands on the full voltage, the
# note gives way, and the supply settles lower while it rings. A stiff supply sits at the loaded voltage all the time. The
# Sag circuit sets which of the two the power amp's rails are, with a transconductor that sinks a current from the rail
# regulators' gates (REG_R * the current comes off the rails):
#   at Sag 0 a fixed reference drives it, so it sinks SAG_I0 always: stiff rails at REG_V0, the voltage a valve supply
#     settles to under steady playing;
#   at Sag 10 the playing drives it instead: at rest it sinks nothing (the rails idle at the full supply, about 37 V), a
#     hard attack makes it sink up to SAG_IMAX (the rails droop by up to REG_R * SAG_IMAX, starting about 15 ms after the
#     pick, the envelope's attack, and falling with REG_R REG_C, about 50 ms),
#     and as the note holds it settles back toward SAG_I0, so the note swells back to where Sag 0 has it.
# The drive: a valve output stage draws more supply current the harder it is driven, the LM3886 no more once it clips, so
# the circuit senses the drive itself:
#   sense: a precision full-wave rectifier on each phase inverter's gate 1 (AC-coupled), the two summed;
#   envelope: an ideal diode (op-amp) into SAG_RA / SAG_CE (attack 15 ms), bled by SAG_RR (release 0.15 s);
#   bloom: a buffer, then SAG_C1 into SAG_R2 to ground: the envelope's rises, decaying with SAG_R2 SAG_C1;
#   an LM13700 (two transconductance amplifiers, each I_bias tanh(v / 2 Vt)): one takes the envelope (divided so its knee
#     is at SAG_E0), the other the bloom node (knee at SAG_E1, a diode in its output so it only sinks);
#   the Sag pot (10k audio) splits a reference current: the part (1 - s) to a fixed sink, the part s to the first
#     amplifier's bias, and s (SAG_IMAX - SAG_I0) / SAG_I0 times it to the second's; the three currents, summed and scaled
#     by a current mirror, are the sink on both regulators' gates:
#       I = (1 - s) SAG_I0 + s (SAG_I0 tanh(env / SAG_E0) + (SAG_IMAX - SAG_I0) tanh(bloom / SAG_E1)).
#   So at Sag 0 the rails are stiff at REG_V0; at 10 they idle at the full supply, settle to REG_V0 under any sustained
#   playing, and dip toward the floor (REG_R SAG_IMAX below the idle) right after a hard attack, recovering as the note holds.
REG_V0 = 30.0
D.update(SAG_RA=15e3, SAG_CE=1e-6, SAG_RR=150e3, SAG_C1=4.7e-6, SAG_R2=100e3, SAG_E0=2.0, SAG_E1=1.0, SAG_IMAX=0.020,
         REG_V0=REG_V0, SAG_I0=(D["VNL"] - D["RSRC"] * D["IQ"] - D["REG_VGS"] - REG_V0) / D["REG_R"])
# input: guitar -> 820k into 120k (the J201 takes 1/8 of the valve grid's swing; 940k input impedance)
D.update(RIN1=820e3, RIN2=120e3)
# V1: J201, Rd 39k, Rs 1.2k bypassed by 1.5 uF (the valve stage's 87 Hz partial bypass)
D.update(V1_RD=V1["rd"], V1_RS=V1["rs"], V1_CS=1.5e-6)
# Every potentiometer is 100k or less (so production units can take 100k digital pots for preset recall). Where the
# valve-era network used bigger pots, the whole network is impedance-scaled by k (resistors / k, capacitors * k) and
# driven from a JFET-input op-amp buffer (OPA2134) through a series resistor equal to the original stage's output
# resistance / k, so its transfer function is unchanged; each gate it feeds gets (k - 1) x its input capacitance added,
# so the Miller roll-off is unchanged too. Buffers swing +/-13.5 V around their bias (30 V single supply).
D.update(BUF_SWING=13.5, R_BUFIN=10e6)   # each buffer's input: 100 uF in, biased through 10M
# gain network, k = 10: V1 -> buffer -> 3.83k -> 220n -> 16k || 15n -> 100k log Gain pot (10n Bright across its upper part)
# -> wiper -> cold clipper gate (+100p)
K_G = 10.0
D.update(K_GAIN=K_G, R_GSRC=3.83e3, C_V1=220e-9, R_GSER=16e3, C_GSER=15e-9, R_GAIN=100e3, C_BRIGHT=10e-9, C_GADD=100e-12)
# cold clipper: J201, Rd 68k, Rs 4.7k unbypassed
D.update(COLD_RD=COLD["rd"], COLD_RS=COLD["rs"])
# The interstage network, k = 4.7: cold clipper -> buffer -> 14.3k -> 100n -> 10k -> node J (1n to ground) -> 100k || 2.2n ->
# node Y (23.7k to ground, 120p); V2a's gate +120p.
K_J = 4.7; NSTR = 5
D.update(K_JUB=K_J, R_JSRC=14.3e3, C_COLD=100e-9, R_J=10e3, C_J=1e-9, R_INT=100e3, C_INT=2.2e-9, R_Y=23.7e3, C_YADD=120e-12)
# Clip (the asymmetric LED clipper), between node Y and V2a's gate. A switch on the Clip pot (closed at 0) joins Y to the
# gate directly; turned up, the switch opens and the clipper drives the gate instead:
#   drive: an OPA2134 non-inverting stage on Y, gain 1 + (CLIP_RF0 + Clip pot) / CLIP_RG, from 2 at 0 to 23 at 10 (the
#     100k audio-taper Clip pot), CLIP_CF across its feedback resistance so the added drive is in the mids: above about
#     700 Hz at full Clip the gain falls back toward 1 (no fizz from boosted highs);
#   the LEDs: CLIP_RS into five strings in parallel to ground (each a red LED + 2 x 1N4007 one way, a red LED + 1N4007 the
#     other), so the clipping is asymmetric;
#   level makeup: CLIP_RB1 / CLIP_RB2 (CLIP_CL across CLIP_RB2) halve the strings' node, which undoes the drive stage's
#     gain of 2 at the bottom of the pot, so Clip just above 0 is unity and the LEDs only touch the loudest peaks at full
#     Gain; a buffer then drives the gate through CLIP_ROUT, about node Y's own source resistance (100k || 23.7k), so V2a's
#     gate conducts (and blocks) as it does with Clip at 0.
#   Turning Clip up adds drive into the LEDs while the makeup holds their output where the gate already saw it: more
#   squash and sustain at every Gain setting, the LED's asymmetric edge on top.
D.update(CLIP_RG=4.7e3, CLIP_RF0=4.7e3, R_CLIP=100e3, CLIP_CF=2.2e-9, CLIP_RS=4.7e3, CLIP_RB1=10e3, CLIP_RB2=10e3, CLIP_CL=1e-9, CLIP_ROUT=20e3,
         N_STRINGS=NSTR, JUB_UP_V=2.6285 - 0.18733 * math.log(NSTR), JUB_UP_NVT=0.18733, JUB_DN_V=2.0739 - 0.14058 * math.log(NSTR), JUB_DN_NVT=0.14058)
# V2a: J201, Rd 100k, Rs 2.2k unbypassed; then a J201 source follower (56k), DC-coupled like the valve cathode follower
D.update(V2A_RD=V2A["rd"], V2A_RS=V2A["rs"], SF_RS=56e3)
# tone stack and Master, k = 10: follower -> buffer -> 78R -> 4.7n, 25k lin treble, 3.3k slope, 220n, 220n, 100k log bass,
# 2.5k lin middle; 100k log Master; its wiper -> 220n -> the phase inverter's gate 1 (100k leak to the tail junction, +330p)
K_S = 10.0
D.update(K_STACK=K_S, R_SSRC=78.0, C_TT=4.7e-9, R_TREB=25e3, R_SLOPE=3.3e3, C_TB=220e-9, C_TM=220e-9, R_BASS=100e3, R_MID=2.5e3, R_MIDMIN=5.0, R_MASTER=100e3,
         C_PIIN=220e-9, R_PILEAK=100e3, C_PIADD=330e-12)
g_pi = PI["a"] * V2A["b"]
D.update(R_PIIN=0.0)
# effects loop, switched in by a relay when Echo or Reverb is up. Send: the Master's wiper -> 220n -> a JFET-input op-amp
# buffer biased through 137k (about 10p at its input), the load the phase inverter's input puts on the Master at low
# frequencies (its 100k leak, bootstrapped by the tail junction, looks like 138k), and no DC reaches the converters. The
# gate's own 368p (330p plus the junction's 38p) is left to the return side, so the loop adds no second treble pole. Returns: each of the DSP's two outputs drives its own
# power section from a non-inverting op-amp stage (gain 1 + 15.8k/100k, +/-13.5 V) through 22k -> 220n -> that phase
# inverter's gate 1. The 22k is about the Master's own output resistance, so the gate's junction conducts (and blocks)
# against the return as it does against the Master with the loop out; the stage's gain makes up the 22k / 138k divider.
D.update(R_SEND=137e3, C_SEND=10e-12, R_RET=22e3, R_RETF=15.8e3, R_RETG=100e3)
# phase inverter: J201 pair, same topology as the valve original (self-biased tail)
D.update(PI_RDA=PI["rda"], PI_RDB=PI["rdb"], PI_RB=PI["rb"], PI_RT=PI["rt"], PI_VDD=PI.get("vdd", 33.0), C_MILLER=10e-12)
# PI -> power-character stage: coupling cap + series resistor + 220k leak to a +0.75 V bias, ratio a_pwr * b_PI
g_pw = PW["a"] * PI["b"]
r_pi = PI["rda"]   # approximate source impedance of each PI output
r_ser = 220e3 * (1 / (g_pw * 220e3 / (220e3 + 40e3)) - 1) - r_pi   # the valve's 40k source / 220k leak, rescaled
r_ser = snap(max(r_ser, 1e3))
D.update(R_PWSER=r_ser, R_PWLEAK=220e3, PW_BIAS=PW["vbias"], C_PW=snap(0.022e-6 * (40e3 + 220e3) / (r_pi + r_ser + 220e3), E12C))
# power-character stage: two J201s in antiphase on the JFET rail (through 100R / 47 uF), idling mid-range
D.update(PW_RD=PW["rd"], PW_RS=PW["rs"])
# class AB power amp: LM3886 with mixed (voltage + current) feedback: open-circuit gain GV, output impedance RO (the
# valve stage's, about nine times the speaker's), closed-loop bandwidth 80 kHz, clipping 2.5 V inside each rail
b_pw = PW["b"]
D.update(GV=0.485 * b_pw * 0.7, RO=72.0, AMP_BW=80e3, AMP_DROP=2.5, R_SAT=0.1)
# speaker: 8 ohm, Re 6.4, Le 0.35 mH, fs 75 Hz, Qms 4, Qes 0.6
D.update(SPK_RE=6.4, SPK_LE=0.35e-3, SPK_FS=75.0, SPK_QMS=4.0, SPK_QES=0.6)
# negative feedback: speaker -> 1.5M -> node F (7.32k to ground, so with the Feedback pot across it F sees 6.8k;
# Presence = 68n + (10k lin || 22k) + 68R to ground) -> 100k audio-taper Feedback pot as a divider -> its wiper -> 1u ->
# the phase inverter's gate 2 (1M leak). The valve network's 4.7M Feedback pot is replaced by the divider: F is the
# speaker times the presence shape, the pot sets how much of it returns.
D.update(R_NFB=1.5e6, R_FBSHUNT=7.32e3, R_FBPOT=100e3, C_PRES=68e-9, R_PRESPOT=10e3, R_PRESPAR=22e3, R_PRESMIN=68.0, C_FB2=1e-6, R_FB2LEAK=1e6)
SCALES = dict(a_v1=V1["a"], b_v1=V1["b"], a_cold=COLD["a"], b_cold=COLD["b"], a_v2a=V2A["a"], b_v2a=V2A["b"], a_pi=PI["a"], b_pi=PI["b"], a_pw=PW["a"], b_pw=PW["b"],
              err=dict(V1=V1["err"], cold=COLD["err"], V2a=V2A["err"], PI=PI["err"], power=PW["err"]))

def header():
    out = ["// generated by hardware/design.py: every part value of the circuit the plug-in simulates. Do not edit by hand.",
           "#pragma once", "namespace hwc {"]
    for k, v in D.items(): out.append(f"constexpr double {k} = {v!r};")
    out.append("}"); return "\n".join(out) + "\n"

if __name__ == "__main__":
    open(os.path.join(H, "..", "source", "dsp", "HanwellCircuit.h"), "w").write(header())
    json.dump(dict(values=D, scales=SCALES), open(f"{H}/values.json", "w"), indent=1)
    print("stage shape errors:", {k: f"{100*v:.2f}%" for k, v in SCALES["err"].items()})
    print(f"gain-network ratio a_cold*b_V1 = {COLD['a']*V1['b']:.3f}; Y ratio a_V2a*b_cold = {V2A['a']*COLD['b']:.3f}; PI input divider {g_pi:.3f} (R {D['R_PIIN']/1e3:.0f}k); PI->power ratio {g_pw:.3f} (series {D['R_PWSER']/1e3:.0f}k, C {D['C_PW']*1e9:.2f} nF)")
