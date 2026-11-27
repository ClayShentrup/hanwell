# Hanwell hardware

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
2. **V1**, then a buffer and the **Gain** network (100k log Gain pot, 10 nF **Bright** cap across its upper part).
3. **Cold clipper**, then a buffer and the interstage network: 14.3k, 100 nF, 10k into node J (1 nF to ground), then 100k ‖ 2.2 nF into node Y (23.7k to ground).
   - **Clip** works on node J. The JFET stage swings node J 5.35 times less than the valve circuit did, but LEDs still need about 2 V, so an op-amp senses J at ×5.35.
   - Five LED strings in parallel conduct from that op-amp through a 100k reverse-log Clip pot (47 Ω minimum). Each string is a red LED + two 1N4007 one way and a red LED + one 1N4007 the other, so the clipping is asymmetric.
   - A Howland current pump returns the strings' current, divided by 4.53, into node J. With that ratio node J obeys exactly the clamp the valve circuit's LEDs put on its node, scaled.
4. **V2a**, a DC-coupled J201 source follower, a buffer, the **tone stack** (25k Treble, 100k log Bass, 2.5k Middle) and the 100k log **Master**.
5. **Effects loop**: a small DSP (Daisy Seed class) runs the echo and plate; with either effect up, its stereo output feeds two identical power sections. With both at 0 the loop is switched out.
6. **Phase inverter**: gate 1 takes the signal through 220 nF (100k leak to the tail junction); gate 2 takes the feedback.
7. **Power character stage**, coupled through 5.6 nF + 750k with a 220k leak to +0.9 V. Blocking when its gates conduct, as valve grids do.
8. **Class AB power amp**: an LM3886 per speaker, wired with mixed voltage/current feedback (a 0.22 Ω current-sense resistor read by a JFET-input op-amp with a gain of about 330). Its output resistance is about 72 Ω, roughly nine times the speaker's, like a valve output stage, so the speaker's impedance curve shapes the sound. It clips 2.5 V inside each rail.
9. **Negative feedback**: speaker → 1.5M → node F (7.32k to ground; **Presence** = 68 nF + 10k lin ‖ 22k + 68 Ω) → 100k audio **Feedback** pot as a divider → 1 µF → the phase inverter's gate 2. The loop's critical gain was measured, and the network keeps it stable at full Feedback.
10. **Supply**:
    - 300 VA toroid, 2 × 25 VAC → ±34.5 V unregulated (10 mF per rail).
    - 24 VAC auxiliary winding → LM317 → +30 V for the preamp.
    - **JFET rail**: the phase inverters and power-character stages run from the + rail through 470 Ω / 220 µF (power stages through a further 100 Ω / 47 µF), so they follow the supply.
11. **Sag**: a transconductor senses the power amps' output current in their supply leads (smoothed 2 ms) and sinks a proportional current from the JFET rail. The Sag pot sets the gain, up to 10 mA per amp of output current; the sink saturates at 35 mA, so the rail never falls below about 17 V. A hard chord pulls the later stages' supply down a moment later, and the note gives way and swells back.

## Pots are 100k or less

Every pot is 100k or below, so production units can take 100k digital pots (e.g. MCP41HV51, 36 V) for preset recall. Where a valve-era network had bigger pots, the whole network is impedance-scaled by k:

- Resistors are divided by k and capacitors multiplied by k.
- A JFET-input op-amp buffer (OPA2134, 30 V single supply, input biased through 10M) drives the network through a series resistor equal to the original stage's output resistance divided by k.
- Each gate it feeds gets (k − 1) × its input capacitance added, so the Miller roll-off is unchanged.

| Network | k | Pots now |
|---|---|---|
| Gain | 10 | Gain 100k log |
| Clip / interstage | 4.7 | Clip 100k rev-log (five LED strings in parallel keep each LED's current, and so its clipping, unchanged) |
| Tone stack + Master | 10 | Treble 25k, Bass 100k log, Middle 2.5k, Master 100k log |
| Feedback / Presence | — | Feedback 100k audio (a divider from node F instead of a 4.7M series pot); Presence 10k lin |

SPICE check of each scaled network against its original, at every setting tried:
- **Gain network:** within 0.004 dB.
- **Tone stack + Master:** within 0.18 dB over 54 settings.
- **Clip network:** within 0.23 dB.
- **Clip strings:** the parallel strings clip within 11.5 mV of the single original (`verify/scaled_networks.py`).

The 2.5k Middle pot is below the 5k minimum of that digital-pot family. A digital version would use a 5k pot with a 5k resistor in parallel, its law corrected in firmware.

## Plug-in against SPICE

[`verify/`](verify/) runs the whole netlist in ngspice and the plug-in on the same input, comparing the speaker voltage before the cab:

- **Small signal** (`ac.py`, four settings, 40 Hz – 12 kHz): within 0.29 dB.
- **Stepped sines at 220 Hz** (`tran.py`, four settings × four levels from 20 mV to 1.2 V, including Clip 8): fundamental within 0.44 dB, THD within 3.4 points. The worst case is the corner with Master 9, Feedback 10 and Sag 8 at the loudest level.
- `make_spice_golden.py` stores SPICE's small-signal response at four settings (seven frequencies each) in `tests/golden/spice_ac.txt`; the test suite checks the plug-in against it (within 0.5 dB) on every build.

The plug-in solves each JFET stage from the device equations into tables (cubic interpolation, so small signals see no table kinks). Every junction that can conduct is solved exactly against its network's port resistance, a companion-model solve.

Behavioural blocks in both the plug-in and SPICE:
- the LM3886 + current-sense amp, as a Thevenin source with rail clipping;
- the op-amps (buffers, Clip sense amp and current pump), ±13.5 V;
- the DSP.

## Parts list (one channel of power; the amp has two)

| Section | Parts |
|---|---|
| Preamp | J201 × 4 (V1, cold clipper, V2a, follower); OPA2134 × 3 (three buffers, the Clip sense amp, the Howland current pump, spare); red LED × 10, 1N4007 × 15 (Clip strings) |
| Pots | Gain 100k log, Clip 100k rev-log, Treble 25k lin, Bass 100k log, Middle 2.5k lin, Master 100k log, Presence 10k lin, Feedback 100k log, Sag 10k lin (sets the transconductor's gain) |
| Phase inverter + power character | J201 × 4 per channel (pair + pair) |
| Power amp | LM3886 per channel, 0.22 Ω 3 W sense resistor, OPA2134 sense amp, Zobel 10 Ω + 100 nF, heatsink |
| Sag | current sense 0.1 Ω in each rail lead, a small BJT transconductor (sink limited to 35 mA) |
| Supply | 300 VA toroid 2 × 25 VAC + 24 VAC aux, bridge rectifiers, 2 × 10 mF, LM317 (+30 V), 470 Ω / 220 µF and 100 Ω / 47 µF JFET-rail filters |
| Effects loop | Daisy Seed (or similar) DSP board, its converters, a relay to switch the loop out |

The circuits studied: the published 2203 and 1959 Super Lead preamp topologies and the 2555's diode-clipping idea; Norman Koren's valve models; the onsemi J201 SPICE model.
