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
# supplies: +/-34.5 V unregulated from a 2 x 25 VAC toroid (0.4 ohm source, 10 mF per rail); +30 V regulated preamp rail
# from its own winding; the "JFET rail" for the phase inverter and power-character stages fed from the + rail through
# 470R into 220 uF, so it follows the power supply (and the Sag circuit) the way a valve amp's later stages do
D.update(VNL=34.5, RSRC=0.4, CRES=10e-3, IQ=0.06, PRE_VDD=30.0, RFEED=470.0, CJ=220e-6, EMU_DIV=1.0, EMU_DIV_R=100.0, EMU_DIV_C=47e-6, EMU_DIV_LOAD=60e3)
# Sag: the supply's source impedance. A valve amp's supply is a reservoir capacitor behind a rectifier and a transformer
# with real resistance: playing draws it down (dV/dt = I / C), it settles R x I below the no-load voltage while the load
# lasts, and it comes back as the playing eases, with the reservoir's time constant R x C, the same way down and up. The
# 10 mF reservoir here is stiff, so the Sag circuit puts that impedance back:
#   each rail reaches the LM3886s through a MOSFET pass device (IRF9540N / IRF540N on the heatsink), servoed by an op-amp
#     so that the rail is the reservoir's voltage less a droop voltage D; at Sag 0 a relay (closed by a switch on the pot)
#     shorts the pass devices, so the supply is exactly the plain reservoir;
#   D: the rail's load current, sensed across SAG_RSENSE and amplified so it reads R ohms (R set by the Sag pot, a 10k
#     digital pot whose law spends the travel over the band where the supply breaks the playing up: a monotone cubic through
#     SAG_Q1 / Q2 / Q3 ohms at the quarters and SAG_REFF at 10), through an RC of SAG_TAU: D follows R x I with the
#     reservoir's time constant, falling and recovering alike (an emulated R x C), limited to SAG_DMAX by the servo's range;
#     the pass devices drop at least their on-resistance SAG_RON times the current;
#   so with Sag up the rails sit lower while the power section is worked (and the JFET rail, fed from the + rail, follows):
#     the amp breaks up earlier when you dig in, feels spongier, the notes hang on longer, and steady playing browns out
#     (at Gain 4, Master 8, Feedback 3: about 4.8 dB at Sag 10). Nothing swells: the rail recovers only as fast as the load
#     falls away.
# Until 1.3 the droop charged through an ideal diode in 2 ms and leaked back over 0.1 s: a peak detector, which held the
# rail down after each pick attack and let it come back while the note decayed, so held notes swelled.
# 1.3's law (the coordinator's ruling, as Rindu's): the travel is spent evenly in brown-out, about 1.2 LU per quarter at Gain 4,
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
D.update(SAG_RSENSE=0.1, SAG_Q1=7.2, SAG_Q2=10.0, SAG_Q3=12.5, SAG_REFF=15.1, SAG_TAU=0.02, SAG_DMAX=16.0, SAG_RON=0.044)
# input: guitar -> 820k into 120k (the J201 takes 1/8 of the valve grid's swing; 940k input impedance)
D.update(RIN1=820e3, RIN2=120e3)
# V1: J201, Rd 39k, Rs 1.2k bypassed by 1.5 uF (the valve stage's 87 Hz partial bypass)
D.update(V1_RD=V1["rd"], V1_RS=V1["rs"], V1_CS=1.5e-6)
# Every potentiometer is 100k or less (so production units can take 100k digital pots for preset recall). Where the
# valve-era network used bigger pots, the whole network is impedance-scaled by k (resistors / k, capacitors * k) and
# driven from a JFET-input op-amp buffer (OPA2134) through a series resistor equal to the original stage's output
# resistance / k, so its transfer function is unchanged; each gate it feeds gets (k - 1) x its input capacitance added,
# so the Miller roll-off is unchanged too. Buffers swing +/-13.5 V around their bias (30 V single supply).
D.update(BUF_SWING=13.5, BUF_KNEE=0.5, R_BUFIN=10e6)   # each buffer's input: 100 uF in, biased through 10M; the output runs into its swing over a 0.5 V soft knee
# gain network, k = 10: V1 -> buffer -> 3.83k -> 220n -> 16k || 15n -> 100k Gain pot (Bright: 3.3n through a vactrol across
# its upper part)
# Bright: the vactrol (an LED-lit LDR, about 1k lit, its LED driven through an RC) fades in and out over about 100 ms, so the
# switch never clicks. (1.3, the coordinator's ruling 2026-11-29: a reference beats a generic threshold) the stock 2203 bright
# cap's lift: 500 pF across a 1M volume pot (Mojotone's 2203/2204 parts figure), 5 nF at this impedance; 3.3n + the lit
# vactrol's 1k matches its treble lift within 0.85 dB at 3 and 8 kHz from Gain 4 up (small signal, ngspice), and, like the
# stock network, it is a big lift at low Gain that fades as Gain rises (on vs off, the puzzle DI at Master 4: +8.2 LU at Gain
# 0, +3.8 at 2, +1.0 at 4, +0.3 at 8). 1.2-1.3's 330p + 22k (+0.3 LU at most) was nearly inaudible above Gain 3
# -> wiper -> cold clipper gate (+100p)
K_G = 10.0
D.update(K_GAIN=K_G, R_GSRC=3.83e3, C_V1=220e-9, R_GSER=16e3, C_GSER=15e-9, R_GAIN=100e3, C_BRIGHT=3.3e-9, C_GADD=100e-12, R_BRSW_ON=1e3, R_BRSW_OFF=10e6)
# cold clipper: J201, Rd 68k, Rs 1.5k (1.3: warmed from 1.2's 4.7k, the coordinator's ruling 2026-11-29: with the bypass mod's
# gain, 4.7k's bias nearly half-wave rectified the signal (its buffer's H2 -8.7 dB at Gain 9, -18 dBFS; the speaker's H2 -10.6 dB,
# more even content than any capture: JCM800 -24.6, Plexi -23.7, BE-100 HG -36.5, Recto -27.8). At 1.5k (drain 18.7 V) the
# speaker's H2 is -21.5 to -24.5 dB at Gain 3-10, inside the captures' range; still a cold stage: it clips first and one-sided)
D.update(COLD_RD=COLD["rd"], COLD_RS=COLD["rs"])
# (1.3, Clay: "at a three it just sounds clean; at a nine still pretty modest") the cold clipper's source partly bypassed, the
# JCM800 cold-clipper bypass mod: its DC resistance stays COLD_RS (the cold bias), but only COLD_RS1 of it is unbypassed for
# audio (the rest behind COLD_CS), so the stage gives about 10 dB more gain above the cap's corner (about 100 Hz, which also
# tightens the low end ahead of the clipping)
D.update(COLD_RS1=330.0, COLD_CS=1e-6)
# The interstage network, k = 4.7: cold clipper -> buffer -> 14.3k -> 100n -> 10k -> node J (1n to ground) -> 100k || 2.2n ->
# node Y (23.7k to ground, 120p); V2a's gate +120p.
K_J = 4.7; NSTR = 5
D.update(K_JUB=K_J, R_JSRC=14.3e3, C_COLD=100e-9, R_J=10e3, C_J=1e-9, R_INT=100e3, C_INT=2.2e-9, R_Y=23.7e3, C_YADD=120e-12)
# Clip, a character knob: Gain sets how much distortion there is, Clip sets what kind. It sits between the Gain pot's wiper and
# the cold clipper's gate, where the signal already carries the Gain setting, so it works the same at every Gain. A switch on
# the Clip pot (closed at 0) joins the wiper to the gate directly; turned up, the switch opens and the wiper drives:
#   drive: a buffer, then an inverting OPA2134 stage, gain -G = -Rf / CLIP_RG, Rf gang A of a two-gang 100k digital pot set by
#     the head's controller from the Clip and Gain knobs (G from CLIP_GMIN, an attenuator, to 10; a 1024-step pot, about 100 ohm a
#     step. 1.3: CLIP_RG 3.3k -> 10k and CLIP_GMIN 0.1 -> 0.033 with the silicon side, whose 0.48 V must clip above the wiper's
#     13.5 V at Clip 0+: G 0.0355 at Gain 10, which 3.3k could not reach)
#   the strings: CLIP_RS into five strings in parallel to ground, each two red LEDs in series one way and one silicon diode
#     (1N4007) the other: 3.04 V against 0.55 V at 1 mA in one string (2.74 / 0.48 V with five sharing 1 mA), so one side clips
#     far earlier than the other: even harmonics, a lopsided edge. (1.3, the coordinator's ruling 2026-11-30) Until then the
#     other side was one red LED (1.4 V, 2:1, the Jubilee's red LEDs on both sides): at the calibrated hold (pdl Clip 10 - 0
#     at Gain 6 / Master 3.45, puzzle DI) the change of texture Clip 0 -> 10 was R 0.927 / 0.918 / 0.923 at crunch / lead /
#     lead Master 9.5, too little to be heard in each quarter of the knob; with the silicon diode R 0.889 / 0.883 / 0.887 and
#     pdl -0.17 dB, the calibration's own delta, with no change to the hold (3 / 4 LEDs to 1: R 0.91 / 0.90; a lower knee
#     instead raised pdl +0.6 to +0.8 dB that no hold could bring back);
#     a unity buffer reads their node;
#   level hold: an inverting stage with gang B (the same value as gang A) in and CLIP_RG as its feedback: exactly -1 / G, so
#     below the strings' knee the stage is unity at every setting; then the hold's output network into the cold clipper's
#     gate: a replica of the Gain network's source impedance at the wiper (two digital pots the controller sets to the Gain
#     pot's lower part, and to its upper part plus 3.83k, the second in series with a 220 nF and 16k || 15 nF, as C_V1 and its
#     network), so the gate sees the same source with the stage in or out, at DC and audio alike. (1.3, the coordinator's
#     ruling 2026-11-29) Until then it was one resistor (CLIP_ROUT, the source resistance alone): the gate's conduction on a
#     hard pick charged C_V1 at Clip 0 (the 2203's blocking) but nothing with Clip up, so Clip 0 -> 0.1 changed the lead
#     sound's shape 0.7 dB (with C_V1 10 uF, no blocking in either state, 0.5); a coupling cap at the gate after the switch
#     (22 nF / 1M, or 100k-220k leaks) instead made the blocking far stronger than the 2203's (Gain 10 onset ducks 5-8 dB).
#   The strings clip at CLIP_VLED / G referred to the gate (CLIP_VLED: the two sides' geometric mean): at Clip 0+ above
#     anything the wiper can carry (CLIP_VPK = the buffers' swing, times the Gain pot's ratio), at Clip 10 at CLIP_VKNEE, a
#     little above where the cold clipper and V2a start to squash, moving evenly in dB along Clip^CLIP_LAW. Turning Clip up
#     moves the clipping from the JFET stages' soft squash to the strings' hard, lopsided edge, while the hold brings the
#     drive into the JFET stages down by the same amount: the amount of distortion stays where Gain put it, the kind changes.
# Until 1.3 Clip sat at node Y (after the cold clipper) as a drive stage with a fixed makeup: a boost into V2a, full crunch at
# Gain 4 and barely anything at Gain 10.
NV = 0.025865   # kT/q at 27 C
LED_N, LED_IS, D_N, D_IS = 3.63, 93.1e-12, 1.80803, 7.02767e-9   # hardware/spice/diodes.lib
up_nvt = 2 * LED_N * NV; up_v = up_nvt * math.log(1e-3 / LED_IS)   # one string at 1 mA: two red LEDs
dn_nvt = D_N * NV; dn_v = dn_nvt * math.log(1e-3 / D_IS)              # one silicon diode (1N4007; 1.3: was one red LED)
D.update(CLIP_RG=10e3, R_CLIP=100e3, CLIP_GMIN=0.033, CLIP_VPK=13.5, CLIP_VKNEE=0.253, CLIP_RS=4.7e3, CLIP_ROUT_MIN=100.0, C_CLIPPAD=10e-12,
         N_STRINGS=NSTR, JUB_UP_V=up_v - up_nvt * math.log(NSTR), JUB_UP_NVT=up_nvt, JUB_DN_V=dn_v - dn_nvt * math.log(NSTR), JUB_DN_NVT=dn_nvt)
# the clip level's travel u along the Clip knob (0 -> 1, the threshold moving evenly in dB from CLIP_VPK x gainA to the knee): a
# monotone cubic (C1) through CLIP_LAW at the quarters. (1.3, 2026-11-29) 1.3's u = c^0.35 put these same quarter values but had an
# infinite slope at 0: Clip 0.1 already moved the threshold a fifth of the way (3.3 V at the gate at Gain 7.5), so switching the stage
# in clipped hard picks (switch-in shape 0.7 dB, limit 0.5); the cubic starts at 2.5 (0.616 / 0.25) and keeps the quarters
# (1.3, the silicon side, 2026-11-30) re-picked from an identity-u sweep at crunch / lead / lead Master 9.5 (h5/knee/s2_id.json): the
# texture changes only over u 0.55-0.85 (below, the strings sit above the playing; above, they clip everything); the knob's quarters
# at u 0.6 / 0.7 / 0.8 split it most evenly (each quarter's difference R 0.974-0.987). Before: c^0.35 at the quarters (0.616 / 0.785 / 0.904)
# (1.3, Clip judged by halves, the coordinator's ruling 2026-11-30) re-picked at knee 0.253 V with the hold and the post makeup along u,
# from an identity-u sweep at 17 contexts (h6/us2.json: the quarters' crunch / lead / lead Master 9.5, clip_character's seven, Gain
# 5.5-10 at Master 5 and 9.5): u(5) = 0.7475 puts every context's worse half at difference R <= 0.967 (2.2x the audibility margin
# under 0.985; h6/lawfit2.py). No single or per-Gain law also moves a texture descriptor past its JND in each half everywhere (Gain 9's
# first half reads R 0.85-0.91 with every descriptor under 1 JND; lead at Master 9.5 needs u(5) >= 0.875 for roughness, where its
# second half's R is 0.987), so halves are judged by R and the descriptors over 0-10 (ruled). u(2.5) 0.6 sits below where the
# strings meet the playing at every Gain; u(7.5) halfway from u(5) to 1.
# Before: (0.6, 0.7, 0.8) on the knob's c for the threshold only (the hold and post along c)
D.update(CLIP_LAW=(0.6, 0.7475, 0.874))
D.update(CLIP_VLED=math.sqrt(D["JUB_UP_V"] * D["JUB_DN_V"]))
# the strings' stored charge (diodes.lib TT = 4.32 us for the LEDs, 0.1 us for the 1N4007: the diffusion charge TT x I, so a conducting string also carries
# TT dI/dt, which rounds its edges and gives a little reverse recovery); their 2.97 pF junctions (about 22 pF across node K
# behind 4.7k, a 1.5 MHz pole) are far above the oversampled band and left out
D.update(LED_TT=4.32e-6, DIO_TT=1e-7)   # (1.3) the silicon side: the 1N4007 model's TT, 0.1 us
# The level hold's makeup (1.3, the coordinator's flag on the Clip files: Clip 10 at Gain 9 / Master 4 was 2.2 LU quieter on the
# puzzle DI): the LEDs' clip level at Clip 10 is CLIP_VKNEE at the gate whatever the Gain, so the stages after them get less than
# the cold clipper's own squash gave them and the amp gets quieter as Gain rises. The hold's gain is M / G instead of 1 / G, with
# M = CLIP_MK(Gain) dB x u^CLIP_MK_POW: the same ganged digital pot, on the controller's measured law (dB at the Gain knob's
# 0, 2.5, 5, 7.5, 10; u^3 follows where the loss sits along the travel), so Clip moves the kind of distortion, not the level.
# (1.3, 2026-11-30) along the threshold's travel u, not the knob's c: with the middle knot per Gain, c^3 left Clip 5 with 1/8 of the
# hold whatever the threshold did, so the first half of the knob moved the texture too little at high Master (h6/m5.json); on u the
# hold moves with the threshold it compensates (identical at Clip 10, u = c = 1, so the calibration stands)
# Calibrated at Master 4 on the puzzle DI and the suite's synthetic DI (their mean at Clip 10 held to 0 LU); with it, Clip 0 -> 10
# moves the loudness by -0.6 to +0.4 LU at Gain 3-9 on either (it was -2.3 LU at Gain 9), and at Master 8 by under 0.4.
# (1.3, Clay's Clip calibration set, 2026-11-29: at Gain 6 Clip 10 matched Clip 0's distortion with 4 dB less hold, loudness-matched;
# at Gain 9 every hold sounded alike) the hold's makeup lowered by the calibrated metric's correction X(Gain): clip_character's pdl
# (Rnonlin) rates Clip 10 equal to Clip 0 when pdl(Clip 10) - pdl(Clip 0) = delta, delta set by that anchor (-0.17 dB on the puzzle
# phrase, -0.14 on the suite's DI); solved at each Gain, X is 0 / -1.1 / -3.1 / -5.7 dB at the Gain quarters 0-7.5, and -9 at 10
# continuing that trend (the metric, like the ear, cannot resolve it in saturation). 1.3's earlier makeup was 0 / 0 / 0.9 / 3.2 / 4.6
# (1.3's Gain law, 2026-11-29) the knots re-placed at equal drive: each new Gain quarter takes the calibrated value at the old knob
# with the same wiper ratio (new 2.5 / 5 / 7.5 / 10 = old 2.18 / 4.52 / 7.98 / 9.61; the anchor, Gain 6, is the same wiper on both),
# so the hold is the same at the same drive. Before: (0, -1.1, -2.2, -2.5, -4.4)
# (1.3, the silicon side's touch, the coordinator's ruling 2026-11-30) CLIP_VKNEE 0.15 -> 0.253 V: with the 1N4007 the strings' lower
# side clipped at 0.063 V at the gate at Clip 10, under the cold clipper's own squash, so a soft touch was clipped as hard as a dig
# (touch clean-up at base Clip 10 under 3 dB); at 0.253 V the silicon side clips at 0.106 V, where 1.2's lower (LED) side did, and the
# touch clean-up is 6.1 dB. The hold moved +0.4 dB at every nonzero knot to keep pdl(Clip 10) - pdl(Clip 0) at the anchor near the
# calibration's delta (-0.17 dB). Before: (0, -0.96, -1.99, -2.86, -4.1) at knee 0.15
# (1.3, the per-Gain knee, the coordinator's ruling 2026-11-30) +0.09 dB more at every nonzero knot to bring the anchor back to the
# calibration's delta with the knee's rise (pdl Clip 10 - 0 at Gain 6 / Master 3.45, puzzle DI: -0.182 -> -0.169 dB). Before: (0, -0.56,
# -1.59, -2.46, -3.7)
D.update(CLIP_MK=(0.0, -0.47, -1.5, -2.37, -3.61), CLIP_MK_POW=3.0)
# the Clip controller's third gang: a post-distortion makeup at the follower's divider (its lower leg a digital-pot section), so the
# lowered hold's loudness is made up after every distorting preamp stage: CLIP_POST dB at the Gain quarters, piecewise linear,
# times c^CLIP_MK_POW (the same law), fitted so Clip 10 is as loud as Clip 0 on Clay's four real DIs (puzzle lead, Red Rocks riff,
# Shape rhythm, Shape chorus lead; 20 s each, Master 4): the mean within 0.01 LU at the Gain quarters, each DI within 0.46 LU
# (1.3's Gain law, 2026-11-29; the coordinator's ruling: the mean held at EVERY Clip step) refitted on the four DIs at Master 3.45
# and 7 with the post makeup off (h5/cpost.py): the loudness Clip loses is about 0.4 LU by Clip 7.5 at every Gain and then falls
# off steeply to 0.4 / 1.4 / 2.3 LU at Gain 1 / 5 / 10 by Clip 10, so c^3 (the hold's own law) over-made it up mid-travel (Gain 9
# +0.46 LU at Clip 7.5). The makeup is CLIP_POST dB x c^CLIP_POST_POW, both piecewise linear over the Gain quarters (the same
# controller law): the mean four-DI change from Clip 0 is then within 0.06 LU of zero at every Clip step 2.5-10 and Gain 1-10.
# Before: (0, 0.92, 1.47, 1.62, 2.3) x c^3
# (1.3, the silicon side and its law, 2026-11-30) refitted the same way (h5/knee/cpost_s.json): Clip 10 now loses 0.95 LU at Gain 1 and
# 1.35-1.7 LU from Gain 2.5 up, so the Gain-0 knot is no longer 0 (it sets Gain 1); the mean four-DI change from Clip 0 is within
# 0.11 LU at every Clip step 2.5-10 and Gain 1-10. Before: (0, 0.85, 1.4, 1.81, 2.31) x c^(2.6, 2.8, 3.95, 4.7, 6.5)
# (1.3, knee 0.253 V and the hold along u, 2026-11-30) the makeup is now CLIP_POST dB x u^CLIP_POST_POW along the law's travel u (as the
# hold), so its fit holds whatever the law's knots: refitted on an identity-law build with the makeup off (h6/cpostu.py, four DIs, Master
# 3.45 and 7, Gain 1-10, u 0.6-1; h6/postfitu.py, minimax): Clip 10 loses 0.42 LU at Gain 1 and 0.8-0.98 LU from Gain 2.5 up; the
# predicted mean four-DI change from Clip 0 is within 0.05 LU at every u and Gain, each DI within 0.53 LU.
# Before (knee 0.15, along c): (0.38, 1.53, 1.35, 1.44, 1.71) x c^(1.6, 2.4, 2.75, 3.35, 4.9)
# (1.3, the per-Gain knee) refitted the same way with CLIP_KNEE_DB (0, 0, 0, 3, 9) (h6/cpu_c.json, Gain 1-10 incl. 6, 7, 8): Clip 10 now
# loses 0.57-0.8 LU from Gain 7.5 up (was 0.83-0.93); predicted mean within 0.05 LU, each DI within 0.45 LU. Before: (0.2, 0.85, 0.95,
# 0.95, 0.78) x u^(1.57, 3.98, 3.74, 4.59, 3.96)
D.update(CLIP_POST=(0.21, 0.85, 0.95, 0.84, 0.53), CLIP_POST_POW=(1.99, 3.67, 3.91, 4.95, 4.38))
# the strings' clip level at Clip 10 per Gain: CLIP_VKNEE x 10^(CLIP_KNEE_DB(Gain) / 20), a monotone cubic (C1) through dB at the
# Gain knob's quarters (the same controller; 0 everywhere = CLIP_VKNEE at every Gain).
# (1.3, the coordinator's ruling 2026-11-30: Clip 10 must not make soft playing dirtier than hard) with the knee fixed at the gate,
# from about Gain 7.5 up soft picks already reached the silicon side, so hard and soft picks were both hard-clipped: touch clean-up
# at Clip 10 (the suite's measure) lead 2.6, lead Master 9.5 2.5, Gain 9 0.1, Gain 10 Master 10 -1.2 dB (Clip 0: 6.0 / 6.8 / - / 4.9).
# The knee now rises with the wiper's level from Gain 5: +3 dB at 7.5, +9 at 10; Clip 10 cleans up by 3.8 dB or more at every
# Gain 5.5-10 and Master 3.45-10 measured (h6/touch4.py), 3.1 or more at Clip 7.5. Before: 0 at every Gain
D.update(CLIP_KNEE_DB=(0.0, 0.0, 0.0, 3.0, 9.0))
# V1's buffer: a non-inverting OPA2134 stage of gain BUF1_GAIN ahead of the Gain pot (14k / 10k: x2.4; 1.1-1.2 had a unity
# buffer): about 7.6 dB more into the Gain pot, which with GAIN_LAW puts Gain 10 just past the Recto waypoint (about 12 % at -36 dBFS
# against its 9.3 %) from the preamp alone
D.update(BUF1_GAIN=2.4)
# the Gain pot's law: a 100k digital pot (as the tone pots: the head's controller reads the knob and sets the wiper), on a monotone
# cubic law (C1, Rootstock CustomTaper) through GAIN_LAW, its wiper's ratio at the knob positions GAIN_LAW_X, so the brief's
# waypoints land on their numbers with the power section out of the picture (Master 4, THD at -36 / -18 dBFS: Gain 0-1 clean,
# 3 edge, 5-6 Plexi / Astoria, 8 BE-100 HG, 9-10 Recto) and the drive per knob unit changes gradually along the travel.
# (1.3, the coordinator's ruling 2026-11-29: re-derived from the plug-in measured along the wiper, on an identity-law build) The
# drive in dB re the full wiper is -28.3 / -23.5 / -18.7 / -13.9 / -9.1 / -7.55 / -6.0 / -4.5 / -2.3 / -0.8 at Gain 1-10: 4.8 dB a
# unit up to the Plexi (Gain 1 clean on hard picks needs -28 dB: 1.45 % at -18 dBFS), 1.5 dB a unit across 5-8 (the cold
# clipper's knee: 1.2 % at -36 dBFS at -9 dB, 6.2 % at -4.5, so the brief's Plexi-to-BE-100 span is only about 5 dB of drive),
# then 2.2 and 1.5. The largest unit is 2.2x the median (the cliffs rule allows 2.5x); 5-7.5 is 3.8 dB of drive (medium-pick
# THD +2.2 dB). The law tops out at -0.8 dB (the pot's top code): the last 1.5 dB of drive into the cold clipper blooms its low
# end (60 Hz up 1.2 dB from -1.5 to 0 dB: its bypass cap charging on hard clipping), which put 2.4 dB of shape into Gain 9 -> 10.
# 1.3's first law (11 / 39 / 48 % at the quarters) did 6.7 dB from 1 to 2 and 0.5 dB from 6 to 7 (5-7.5 dead)
# the Master pot's law (a 100k digital pot, as Gain): a monotone cubic (C1) through MASTER_LAW at the knob positions MASTER_LAW_X.
# (1.3, 2026-11-29) 1.2-1.3's smooth audio taper (81^x - 1) / 80 moved 3.9 dB a unit everywhere, and on 1.3's power staging the power
# section's onset (its shape moves about 0.8 dB per dB of drive in the last 2 dB, 0.5 in the 2 before) all fell in Master 9 -> 10
# (2.5 dB of shape in one unit at Gain 7.5, the cliffs rule's floor 1.5). The law spends the top of the travel on that onset:
# -40.0 / -33.1 / -27.0 / -21.5 / -16.5 / -11.9 / -7.8 / -4.1 / -1.6 / 0 dB at Master 1-10 (7 -> 4 dB a unit up to 7, then 3.7, 2.5,
# 1.6): Master 10 is the same full wiper (the cranked-Plexi waypoint unchanged), the power section starts working about a unit
# earlier, and the old numbers are 0.3-0.9 of a unit higher (old 4 / 5 / 8 / 9 = new 3.4 / 4.2 / 7.1 / 8.4)
D.update(MASTER_LAW_X=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
         MASTER_LAW=tuple(round(10 ** (d / 20), 6) for d in (-47.0, -40.0, -33.1, -27.0, -21.5, -16.5, -11.9, -7.8, -4.1, -1.6, 0.0)))
D.update(GAIN_LAW_X=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
         GAIN_LAW=tuple(round(10 ** (d / 20), 5) for d in (-30.7, -28.3, -23.5, -18.7, -13.9, -9.1, -7.55, -6.0, -4.5, -2.3, -0.8)))
# V2a: J201, Rd 100k, Rs 3.9k unbypassed; then a J201 source follower (56k), DC-coupled like the valve cathode follower.
# (1.3, the coordinator's ruling 2026-11-29: V2a's knee) 1.2's Rs 2.2k (gain about 45, the valve stage's) saturated hard on the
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
D.update(BASS_Q1=0.03, BASS_Q2=0.1, BASS_Q3=0.18, MID_K=10.0)
# tone stack and Master, k = 10: follower -> buffer -> 78R -> 4.7n, 25k lin treble, 3.3k slope, 220n, 220n, 100k log bass,
# 2.5k lin middle; 100k log Master; its wiper -> 220n -> the phase inverter's gate 1 (100k leak to the tail junction, +330p)
K_S = 10.0
D.update(K_STACK=K_S, R_SSRC=78.0, C_TT=4.7e-9, R_TREB=25e3, R_SLOPE=3.3e3, C_TB=220e-9, C_TM=220e-9, R_BASS=100e3, R_MID=2.5e3, R_MIDMIN=5.0, R_MASTER=100e3,
         C_PIIN=220e-9, R_PILEAK=100e3, C_PIADD=330e-12)
# the follower's buffer: a divider (BUF3_GAIN: 100k over 5.04k, -26.4 dB) ahead of a unity OPA2134 follower, so the tone stack, the
# Master and the phase inverter get BUF3_GAIN of the follower's swing (1.0 before 1.3's gain map). (the coordinator's ruling,
# 2026-11-29) Its amount is set against the brief's own cranked-Plexi waypoint: Gain 5 at Master 10 gives about 1.4 % at -36 dBFS and 2.3 dB out for 15.6 dB in
# (DR PLEXI through Hanwell's cab: 1.4 %, and 2.07 dB), so Master 10 cleans up on soft picks as that amp does. At 1.0 the preamp's saturated
# output overdrove the power section by 25 dB or more from Master 4-5 up at any crunch Gain (no picking dynamics, and soft notes
# distorted as much as hard ones at Master 10); with it, Master 2-8 is the preamp's sound and Master 8-10 adds the power section's
D.update(BUF3_GAIN=0.048)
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
# valve stage's, about nine times the speaker's), closed-loop bandwidth 80 kHz, clipping 2.5 V inside each rail
b_pw = PW["b"]
D.update(GV=0.485 * b_pw * 0.7, RO=72.0, AMP_BW=80e3, AMP_DROP=2.5, R_SAT=0.1)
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
D.update(R_NFB=62e3, R_FBSHUNT=7.32e3, R_FBPOT=100e3, C_PRES=100e-9, R_PRESPOT=50e3, R_PRESMIN=68.0, PRES_K=400.0, R_STEP=820.0, C_STEP=10e-9, C_FB2=1e-6, R_FB2LEAK=1e6)
# 1.3's tapers: each knob's pot law is its circuit law (above) read through a taper, piecewise linear in the knob's travel
# through these three points at its quarters (0-10 units of the law's own travel): set from fine sweeps of the plug-in
# at every context, so that every quarter of every knob is heard (the digital pots take any law). Identity: 2.5, 5, 7.5.
# Treble 1.5 / 3.5 / 6.0 (2026-11-29; was the identity): at lead, Master 9.5 its top quarter moved the shape 0.75 of the 1 dB floor;
# these knots put every quarters context at least 1.37x its floor (the base tone check 1.90 / 1.85 / 1.75 / 2.30 dB, 29 % at most).
# Middle 2.75 / 5.0 / 7.25 (2026-11-29; was 3.0 / 5.25 / 7.25), interpolated from an identity sweep at the re-derived contexts:
# Middle's shape (4.6 dB) splits 1.21 / 1.15 / 1.12 / 1.15 dB at base (5-7.5 was 1.0, under the 1.0 dB floor), each quarters context alike
# Presence 2.5 / 5.0 / 6.75 (2026-11-29, re-picked on the new Master law, where lead at Master 9.5 is hotter: 3 / 5 / 7 left its top
# quarter 0.6 dB against the stock network's 0.61 floor; now 0.64, base tone 1.3 / 2.8 / 2.2 / 3.9 dB = 57 %, small signal 2.9 down /
# 6.8 up from 5). The first 1.3 re-pick, 3.0 / 5.0 / 7.0 (the coordinator's ruling; was 2.5 / 4.5 / 5.5): on 1.3's gain map the old knots put 83 % of
# the tone check's shape in the top quarter (base, Feedback 10); these spread it 1.8 / 2.3 / 2.5 / 3.5 dB (52 %), keep the six
# quarters contexts at least 1.9x their floors and the small-signal range 3.0 dB down / 6.7 up from Presence 5. (The stock 2203
# network, a 22k linear pot across the 4k7 tail with 0.1u from its wiper, impedance-scaled to node F, bunches 94-112 %.)
# Presence 3.0 / 5.0 / 6.75 (2026-12-01, the coordinator's ruling (b)): on the suite's masking-aware shape_of the first quarter of 2.5 / 5 / 6.75
# read 0.7 dB against the stock 2203 network's re-derived floors (0.92 / 0.89 / 0.63 / 0.92 / 0.91 / 0.56, h6/pstock_q.json); picked from an
# identity sweep on the masked shape (h6/ps_m.npz): every quarters context passes its floor (first quarter 1.0 dB), base tone
# 1.8 / 2.3 / 2.2 / 3.9 dB (57 %), lead Master 9.5's top quarter 0.6 (floor 0.56), small signal 12.4 / 14.3 / 22.2 dB at 0 / 5 / 10.
# Before: 2.5 / 5.0 / 6.75
D.update(TAPER_BASS=(1.0, 2.5, 4.5), TAPER_MID=(2.75, 5.0, 7.25), TAPER_TREB=(1.5, 3.5, 6.0), TAPER_PRES=(3.0, 5.0, 6.75), TAPER_CLIP=(2.5, 5.0, 7.5))
# the Feedback pot's law (a 100k digital pot, as the tone pots): its wiper's ratio a monotone cubic (C1, Rootstock CustomTaper) through
# FB_LAW at the knob's quarters. (1.3, 2026-11-29) Re-derived on an identity-law build from the cliffs and quarters measures at the
# six contexts (clean, crunch, lead at Master 3-9.5, on the new Master law), whole and half steps: the loop's tone moves most in its
# first few percent (the speaker's damping and the presence corner), its loudness evenly in dB of feedback, and with the power
# section working (clean, Master 9.5) its THD falls fastest at 15-30 %, so the law starts slow and ends near linear; and the tone
# check (base) wants every quarter at least 15 % of the shape's 13 dB move, which the first pick (7.5 / 22.5 / 52.5 %) missed in its
# top quarter (1.6 dB of 13.1). These knots hold all three: worst 1.06x (the tone share), the cliffs 1.4x. It replaces 1.3's
# piecewise taper (4 / 5.5 / 7) into x^2.6, whose 1 -> 2 moved the shape 2.9 dB (2.8x its median) and whose 9 -> 10 moved 1.6 LU
D.update(FB_LAW=(0.0375, 0.15, 0.45))
SCALES = dict(a_v1=V1["a"], b_v1=V1["b"], a_cold=COLD["a"], b_cold=COLD["b"], a_v2a=V2A["a"], b_v2a=V2A["b"], a_pi=PI["a"], b_pi=PI["b"], a_pw=PW["a"], b_pw=PW["b"],
              err=dict(V1=V1["err"], cold=COLD["err"], V2a=V2A["err"], PI=PI["err"], power=PW["err"]))

def header():
    out = ["// generated by hardware/design.py: every part value of the circuit the plug-in simulates. Do not edit by hand.",
           "#pragma once", "namespace hwc {"]
    for k, v in D.items():
        out.append(f"constexpr double {k}[{len(v)}] = {{{', '.join(repr(float(x)) for x in v)}}};" if isinstance(v, tuple) else f"constexpr double {k} = {v!r};")
    out.append("}"); return "\n".join(out) + "\n"

if __name__ == "__main__":
    open(os.path.join(H, "..", "source", "dsp", "HanwellCircuit.h"), "w").write(header())
    json.dump(dict(values=D, scales=SCALES), open(f"{H}/values.json", "w"), indent=1)
    print("stage shape errors:", {k: f"{100*v:.2f}%" for k, v in SCALES["err"].items()})
    print(f"gain-network ratio a_cold*b_V1 = {COLD['a']*V1['b']:.3f}; Y ratio a_V2a*b_cold = {V2A['a']*COLD['b']:.3f}; PI input divider {g_pi:.3f} (R {D['R_PIIN']/1e3:.0f}k); PI->power ratio {g_pw:.3f} (series {D['R_PWSER']/1e3:.0f}k, C {D['C_PW']*1e9:.2f} nF)")
