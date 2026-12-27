# Hanwell hardware

**Don't build the hardware from these files yet.** Checks for the next version found op-amp stages with too little stability margin: once built, with real wiring, they could oscillate. These files very likely have the same problem. Please wait for version 1.4, which corrects it. The plug-in is not affected.

Hanwell is designed as a circuit you could build: JFET gain stages and a class AB power amplifier, no valves and no class D. The plug-in simulates this circuit, part for part. Every value lives in [`design.py`](design.py), which generates both the plug-in's constants ([`source/dsp/HanwellCircuit.h`](../source/dsp/HanwellCircuit.h)) and the ngspice netlist ([`netlist.py`](netlist.py)), so the two cannot drift apart.

## How it was designed

Each stage of a classic British valve circuit (a high-gain preamp and a 50 W push-pull power section, from the published circuits credited below) was translated into J201 JFET stages whose transfer curves have the same shape, found by SPICE DC sweeps of both (Koren valve models against the vendor J201 model):

| Stage | J201 circuit | Shape error |
|---|---|---|
| V1 (input) | Rd 39k, Rs 1.2k ‖ 1.5 µF, 30 V | 0.97% |
| Cold clipper | Rd 68k, Rs 4.7k unbypassed, 30 V | 0.34% |
| V2a | Rd 100k, Rs 2.2k unbypassed, 30 V | 0.85% |
| Phase inverter | J201 pair, drains 56k / 62k, 430 Ω + 1.1k self-biased tail, 33 V | 1.81% |
| Power character (the push-pull output valves' compression) | two J201s in antiphase, Rd 68k, Rs 4.7k, gates at +0.9 V, 33 V | 1.53% |

Each JFET stage handles a smaller voltage than its valve counterpart. The networks between stages are re-proportioned so every stage sees the scaled equivalent of what the valve stage saw (tools in [`spice/`](spice/): `match_candidates.py`, `pi_fit2.py`, `pi_refine2.py`, `pwr_fit.py`).

## The circuit, signal order

1. **Input**: 820k into 120k (940k input impedance) to V1's gate.
2. **V1**, then a x2.4 buffer and the **Gain** network (a 100k digital Gain pot on its own law, a monotone cubic through GAIN_LAW at GAIN_LAW_X in `design.py`, so the brief's waypoints land on their numbers and the drive per knob unit changes gradually: about 4.8 dB a unit up to 5, 1.5 across 5-8, then 2.2 and 1.5, topping out at -0.8 dB of the wiper; **Bright**: 3.3 nF in series with the vactrol's 1k (lit) across its upper part, fading over 100 ms).
3. **Cold clipper**, then a buffer and the interstage network: 14.3k, 100 nF, 10k into node J (1 nF to ground), then 100k ‖ 2.2 nF into node Y (23.7k to ground).
   - **Clip** (1.3), a character knob: Gain sets how much distortion there is, Clip sets what kind. It sits between the Gain pot's wiper and the cold clipper's gate, where the signal already carries the Gain setting. At 0 a switch on the pot joins the wiper to the gate directly. Turned up, the switch opens:
     - **Drive**: a buffer, then an inverting OPA2134 stage with gain -G = -Rf / 10k, Rf gang A of a two-gang 100k, 1024-step digital pot (G from 0.033, an attenuator, to 10: at Clip 0+ the strings' silicon side, 0.48 V, must clip above anything the wiper carries).
     - **Diode strings**: 4.7k into five strings in parallel to ground. Each string is two red LEDs in series one way and one silicon diode (1N4007) the other (about 2.7 V against 0.5 V at 1 mA, the five sharing it), so the clipping is strongly asymmetric: one side clips far earlier and even harmonics come up. (Until 1.3 the other side was a red LED, 1.4 V: Clip 0 to 10 changed the texture too little to hear in each quarter of the knob.) A unity buffer reads their node.
     - **Level hold**: an inverting stage with gang B (the same value as gang A) as its input resistor and a third gang (10k × M) as its feedback: -M / G. M is the controller's calibrated makeup, CLIP_MK(Gain) dB × u³ (0 / -0.47 / -1.5 / -2.37 / -3.61 dB at the Gain knob's 0 / 2.5 / 5 / 7.5 / 10, u the threshold's travel along the Clip law, so the hold moves with the threshold it compensates; calibrated against Clay's ear at Gain 6), and a post-distortion makeup at the follower's divider restores the loudness, CLIP_POST(Gain) dB × u^CLIP_POST_POW(Gain), so at Clip 0+ and at low Gain the stage is unity below the strings' knee. Without it Clip 10 was 2.3 LU quieter at Gain 9 / Master 4 on the puzzle DI: at Clip 10 the strings' level at the gate is CLIP_VKNEE whatever the Gain, so the stages after them got less than the cold clipper's own squash gave them. With it, Clip 0 → 10 moves the loudness by −0.6 to +0.4 LU at every Gain. Then the hold's output network into the cold clipper's gate: a replica of the Gain network's source impedance at the wiper (a digital pot set to the Gain pot's lower part, in parallel with 220 nF + 16k ‖ 15 nF + 3.83k + a digital pot set to its upper part), so the gate sees the same source with the stage in or out, at DC and audio alike, and its conduction on a hard pick charges a C_V1 either way (the 2203's blocking). Switching it in at Clip 0+ changes nothing (the suite measures 0.0 dB). In 1.3's first build this was one resistor, and Clip 0 -> 0.1 changed the lead sound's shape 0.7 dB.
     - **The law**: the head's controller sets the pots from the Clip and Gain knobs, since the law depends on both. The strings clip at V_LED / G referred to the gate (V_LED the two sides' geometric mean, 1.15 V). At Clip 0+ the lower (silicon) side's level, JUB_DN_V / G, is CLIP_VPK × the Gain pot's ratio, above anything the wiper carries in playing, so the strings do nothing and the JFET stages do all the squashing. At Clip 10 the strings' geometric mean, V_LED / G, is CLIP_VKNEE (0.253 V), a little above where the cold clipper and V2a start to squash; the silicon side then clips at 0.106 V at the gate, where 1.2's lower side did, so a soft touch still cleans up (6 dB from hard to soft picking at the defaults). In between it moves evenly in dB along u, a monotone cubic through CLIP_LAW at the knob's quarters (0.6 / 0.7475 / 0.874), placed so each half of the knob is a heard change (the suite's difference R under 0.967 in every distorted context; values in `design.py`). The hold brings the drive into the JFET stages down by the same amount.
     - **What you hear**: the same amount of distortion moving from the JFET stages' soft squash to the strings' hard, asymmetric edge. Measured by the suite's `clip_character` check (perceived distortion as Rnonlin, BS.1770 loudness), at every Clip step the loudness on four real guitar DIs stays within 0.21 LU on average (each within 0.5 LU) and the perceived distortion within about one Gain step, and each half of the travel (0-5, 5-10) is an audible difference (Rnonlin between its ends 0.88-0.967) at every distorted setting measured, Gain 3-10 and Master 3.45-9.5. Clip acts once the amp is distorting; at clean settings it does little by design.
     - Until 1.3 Clip sat after the cold clipper as a drive stage with a fixed makeup: a boost, a full crunch at Gain 4 and barely anything at Gain 10.
4. **V2a**, a DC-coupled J201 source follower, a buffer, the **tone stack** and the 100k **Master** (a digital pot on its own law: about 5 dB a unit up to 7, then 3.7, 2.5 and 1.6, so the power section's breakup is spread over the top of the knob). The stack is the 2203's, impedance-scaled: 25k linear Treble, 100k Bass, 2.5k Middle, 3.3k slope, 4.7 nF and two 220 nF. In 1.3 every tone pot's law was retuned so every quarter of its travel is heard, with the part values unchanged (`design.py` TAPER_*: the circuit law read through a taper). Bass is a log law of 3 / 10 / 18% at the quarters. Middle is a 10:1 log law. The release notes list how 1.2's numbers translate.
5. **Effects loop**: a small DSP (Daisy Seed class) runs the echo and plate. With both at 0 a relay switches the loop out and the Master drives the phase inverter directly. With either up:
   - **Send:** the Master's wiper → 220 nF → a JFET-input op-amp buffer biased through 137k (about 10 pF at its input). That is the load the phase inverter's input puts on the Master at low frequencies (its 100k leak, bootstrapped by the tail junction, looks like 138k), so the Master's response doesn't change, and no DC reaches the converters.
   - **Returns:** each of the DSP's two outputs drives its own power section from a non-inverting op-amp stage (gain 1 + 15.8k/100k, ±13.5 V) through 22k → 220 nF → that phase inverter's gate 1. The 22k is about the Master's own output resistance, so the gate's junction conducts, and the stage blocks, against the return as it does against the Master with the loop out; the stage's gain makes up the 22k / 138k divider. With the DSP passing the signal straight through, the loop in matches the loop out within 0.05 dB in level at normal settings and within about 0.1 dB per third octave from 50 Hz to 4 kHz (0.3-0.4 dB down at 8 kHz at Master 4).
   - Version 1.1.0 of the plug-in sent the phase inverter's gate node, with the DC its blocking leaves there, into the DSP and drove the power sections from the DSP directly. The plate passes DC with about ten times gain, so a hard passage at a high Master cut one power section off for seconds. The circuit above cannot do that.
6. **Phase inverter**: gate 1 takes the signal through 220 nF (100k leak to the tail junction); gate 2 takes the feedback.
7. **Power character stage**, coupled through 5.6 nF + 750k with a 220k leak to +0.9 V. Blocking when its gates conduct, as valve grids do.
8. **Class AB power amp**: an LM3886 per speaker, wired with mixed voltage/current feedback (a 0.22 Ω current-sense resistor read by a JFET-input op-amp with a gain of about 330). Its output resistance is about 72 Ω, roughly nine times the speaker's, like a valve output stage, so the speaker's impedance curve shapes the sound. It clips 2.5 V inside each rail. A Zobel network (10 Ω + 100 nF) across each output holds the load near 10 Ω far above audio.
9. **Negative feedback**: speaker → 62k → node F (7.32k to ground; **Presence** = 100 nF + a 50k reverse-log pot + 68 Ω; a step network, 820 Ω + 10 nF) → 100k **Feedback** pot as a divider (a digital pot on a monotone cubic through 3.75 / 15 / 45 % at its quarters) → 1 µF → the phase inverter's gate 2.
   - **Presence** is a 2203's / 1959's network (4k7 shunt, 0.1 µF + 5k) scaled to node F. A presence control can only shunt the feedback there is: 1.2 had about 2 dB of feedback at 1 kHz at full Feedback (1.5M), and Presence moved the sound about 1 dB. 62k gives about 13 dB (loop gain 3.2 at 1 kHz with Presence at 0). Presence now moves the spectrum's shape about 6 dB at Feedback 10 and 3 dB at the default Feedback 5. The 50k pot has a 250:1 law, R = 50k (250^x − 1) / 249 at x = 1 − Presence / 10, so each quarter of its travel shunts about as much more as the last.
   - **Feedback**'s law starts slow and ends near linear: the loop's tone moves most in its first few percent, its loudness evenly in dB of feedback, so every unit of the knob moves the sound about as much as the next (1.2's audio taper did half of it in the top quarter).
   - **Zobel**: 10 Ω + 470 nF across each output (10 Ω + 100 nF in 1.1/1.2's parts list, and left out of the simulation until 1.3, which then rang rail to rail at 128 kHz with Feedback 9 or more and Presence low). 470 nF holds the load near 10 Ω from about 34 kHz up, so the speaker's inductance no longer lifts the loop's gain there. In ngspice the loop crosses unity again near 33 kHz with 72° of phase margin at Feedback 10 / Presence 0 (26° with 100 nF). That also leaves the plug-in's one-sample loop delay a safe margin: its own sensitivity peak at that setting is +4.6 dB, against +11.8 dB with 100 nF.
10. **Supply**:
    - 300 VA toroid, 2 × 25 VAC → ±34.5 V unregulated (10 mF per rail).
    - 24 VAC auxiliary winding → LM317 → +30 V for the preamp.
    - **JFET rail**: the phase inverters and power-character stages run from the + rail through 470 Ω / 220 µF (power stages through a further 100 Ω / 47 µF), so they follow the supply.
11. **Sag**: the supply's source impedance. A valve amp's supply is a reservoir behind a rectifier and a transformer with real resistance: playing draws it down, it settles R × I below the no-load voltage while the load lasts, and it comes back as the playing eases, with the reservoir's time constant R × C, the same way down and up. The 10 mF reservoir here is stiff, so the Sag circuit puts that impedance back:
    - **Pass devices**: each rail reaches the LM3886s through a MOSFET (IRF9540N on the + rail, IRF540N on the −, on the heatsink), servoed by an op-amp so the rail is the reservoir's voltage less a droop voltage D. At Sag 0 a relay, closed by a switch on the pot, shorts them: the supply is then exactly the plain reservoir, and the amp exactly what 1.2 was.
    - **Droop**: each rail's load current, sensed across 0.1 Ω and amplified so it reads R ohms (R from the Sag pot, a 10k digital pot on a monotone cubic through 7.2 / 10.0 / 12.5 Ω at its quarters and 15.1 Ω at 10, so each quarter browns out about 1.2 LU at Gain 6 / Master 10), through a 20 ms RC: D follows R × I down and back up alike, an emulated reservoir. The servo's range limits D to 16 V (on 1.3's power staging the pump check adds at most 0.41 dB of rise anywhere; 1.3's first 12 V range clamped the droop from about 12 Ω, which left Sag's top quarter dead); the MOSFETs drop at least their 44 mΩ on-resistance times the current. Until 1.3 the droop charged through an ideal diode in 2 ms and leaked back over 0.1 s, a peak detector that held the rail down after each pick and let held notes swell.
    - **What you hear**: with Sag up, the rails sit lower while the power section is worked, and the JFET rail, fed from the + rail, follows. The amp breaks up earlier when you dig in, feels spongier and notes hang on longer; steady playing browns out by about 5 dB at Sag 10 (Gain 6, Master 10). Nothing swells back: the rail recovers only as fast as the load falls away.

## Pots are 100k or less

Every pot is 100k or below, so production units can take 100k digital pots (e.g. MCP41HV51, 36 V) for preset recall. Where a valve-era network had bigger pots, the whole network is impedance-scaled by k:

- Resistors are divided by k and capacitors multiplied by k.
- A JFET-input op-amp buffer (OPA2134, 30 V single supply, input biased through 10M) drives the network through a series resistor equal to the original stage's output resistance divided by k.
- Each gate it feeds gets (k − 1) × its input capacitance added, so the Miller roll-off is unchanged.

| Network | k | Pots now |
|---|---|---|
| Gain | 10 | Gain 100k digital pot on its own law |
| Clip / interstage | 4.7 | the interstage network; Clip is a knob read by the controller, which sets two 100k digital pots in its op-amp stages, after the Gain pot |
| Tone stack + Master | 10 | Treble 25k linear, Bass 100k (5/10/20% log law), Middle 2.5k (10:1 log law), Master 100k digital pot on its own law |
| Feedback / Presence | — | Feedback 100k digital pot on its own law (a divider from node F instead of a 4.7M series pot); Presence 50k reverse-log (400:1) |

SPICE check of each scaled network against its original, at every setting tried:
- **Gain network:** within 0.004 dB.
- **Tone stack + Master:** within 0.18 dB over 54 settings.
- **Clip network:** within 0.23 dB.

The 2.5k Middle pot is below the 5k minimum of that digital-pot family. A digital version would use a 5k pot with a 5k resistor in parallel, its law corrected in firmware.

## Plug-in against SPICE

[`verify/`](verify/) runs the whole netlist in ngspice and the plug-in on the same input, comparing the speaker voltage before the cab:

- **Small signal** (`ac.py`, four settings, 40 Hz – 12 kHz): within 0.19 dB.
- **Stepped sines at 220 Hz** (`tran.py`, four settings × four levels from 20 mV to 1.2 V, including Clip 8 and the Master 9, Feedback 10, Sag 8 corner): fundamental within 0.05 dB, THD within 0.3 points. (1.3 closed the corner's 1 dB: the phase inverter's gate 1 now carries its leak's current into its coupling cap once the pair is cut off, every high-impedance gate and the inverter's drains carry their junctions' depletion charge, and the inverter's tables converge.)
- **Clip and Sag** (`ranges.py`): Clip at Gain 4 (Clip 10), 6 (Clip 5) and 8 (Clip 10) and one mixed setting, three levels each: fundamental within 0.05 dB, THD within 0.1 points. Sag at Gain 4, Master 8 with a 220 Hz tone held 2.5 s, Sag 0, 5 and 10, the speaker's fundamental in ten windows from the pick to 2.5 s: within 0.22 dB, and the Sag 10 / Sag 0 shape within 0.15 dB.
- **Effects loop in** (`loop.py`, four settings × three levels, the DSP replaced by a gain per return, (1, 1) and (1, 0.5), with both power sections in full on the shared supply): each speaker's fundamental within 0.09 dB, THD within 0.8 points; the phase inverter's blocking shift at gate 1 within 10 mV.
- **The suite's `spice_null`** (deep tier: the puzzle DI and a multitone, at base, crunch and lead, against the 32x build, every third octave after its own gain and phase): the worst judged band -23.4 dB (16 kHz, lead, multitone), the DI phrase -37.9 dB or better.
- `make_spice_golden.py` stores SPICE's small-signal response at four settings (seven frequencies each) in `tests/golden/spice_ac.txt`; the test suite checks the plug-in against it (within 0.5 dB) on every build.

The plug-in solves each JFET stage from the device equations into tables (cubic interpolation, so small signals see no table kinks). Every junction that can conduct is solved exactly against its network's port resistance, a companion-model solve. With Sag up, the power-character stage's gate clamp also covers its starved state: below its nominal rail its gates start to conduct sooner, so the plug-in tabulates their junction drop per rail row down to the lowest rail's threshold (at Sag 0 the 1.2 tables are used unchanged). For the same reason the LM3886's switch to its saturated state is made continuous with the pass devices in. Since 1.3 the phase inverter and the power-character pair are read with first-order antiderivative antialiasing: each sample takes the mean of the stage's curve over the gate's move since the last sample, exact from the table's antiderivative. Driven hard (Master 10), the pair flips 30 V within one 384 kHz sample, and read point by point that step aliased to -36 dB at hard picking. Gate 1's mean is taken with the feedback gate held, so it adds no delay inside the loop. All of it costs about 20% more CPU than reading the tables directly.

Behavioural blocks in both the plug-in and SPICE:
- the LM3886 + current-sense amp, as a Thevenin source with rail clipping;
- the op-amps (buffers, the Clip drive stage as an ideal op-amp with its real feedback network), ±13.5 V;
- the Sag circuit's current sense, droop capacitor's ideal diode and servoed pass devices (the servo as the rail less D);
- the DSP.

## Parts list (one channel of power; the amp has two)

| Section | Parts |
|---|---|
| Preamp | J201 × 4 (V1, cold clipper, V2a, follower); OPA2134 × 3 (three buffers, the Clip drive stage, the Clip buffer, the Clip hold stage); red LED × 10, 1N4007 × 5 (Clip strings); 10k × 2, 4.7k (Clip stage) |
| Pots | Gain 100k digital pot, Clip: a two-gang 100k digital pot (drive and hold) plus two 100k digital pots (the hold's output network, with 220 nF, 16k ‖ 15 nF and 3.83k), set by the controller from a Clip knob with a switch at 0; Treble 25k lin, Bass 100k log, Middle 2.5k lin, Master 100k digital pot, Presence 50k reverse log, Feedback 100k digital pot, Sag 10k digital pot with a switch at 0 (sets the droop's sense gain); a vactrol (Bright) |
| Phase inverter + power character | J201 × 4 per channel (pair + pair) |
| Power amp | LM3886 per channel, 0.22 Ω 3 W sense resistor, OPA2134 sense amp, Zobel 10 Ω + 470 nF, heatsink |
| Sag | 0.1 Ω 3 W sense resistor per rail, IRF9540N + IRF540N pass devices (heatsink), OPA2134 × 2 (the current-sense amps, the servos), an RC droop network per rail (20 ms), a relay to short the pass devices at Sag 0 |
| Supply | 300 VA toroid 2 × 25 VAC + 24 VAC aux, bridge rectifiers, 2 × 10 mF, LM317 (+30 V), 470 Ω / 220 µF and 100 Ω / 47 µF JFET-rail filters |
| Effects loop | Daisy Seed (or similar) DSP board, its converters, a relay to switch the loop out; OPA2134 × 2 (the send buffer and the two return stages, 220 nF and 137k at the send, 15.8k / 100k gain and 22k out at each return) |

The circuits studied: the published 2203 and 1959 Super Lead preamp topologies and the 2555's diode-clipping idea; Norman Koren's valve models; the onsemi J201 SPICE model.
