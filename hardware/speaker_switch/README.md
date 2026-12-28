# Speaker switch (shared amp block)

The family's speaker protection switch, used by UH-20, Hanwell, Rickhouse and Rindu. It is built from plain parts and replaces the
speaker relay:

- two **Infineon IRLB4030PbF** N-MOSFETs (100 V, logic level, TO-220AB), back to back with a common source, in the speaker's
  hot lead;
- one **Vishay VOM1271** photovoltaic MOSFET driver (with integrated fast turn-off) floating their gates. Its + output goes to
  the gates and its - output to the common source, as in Vishay's Fig. 9, "bidirectional MOSFET driver";
- one **Vishay SMBJ..CA** bidirectional TVS, from drain to drain across the switch, chosen by rail;
- the amp's own protection (power-up delay, mains loss, DC detector) sinks the VOM1271's LED, through a 1 W resistor from the +
  reservoir, where a relay coil used to sit.

No controller, MCU or digital part is involved.

## Files

| File | What |
|---|---|
| `speaker_switch.py` | Generator: `models()`, `support_models()`, `subckt()`, `tvs_for()`, `design()`, `detector()`, `bom()`, `wiring_check()`, and the data-sheet tables |
| `verify.py` | Verifier, checks 1-6 (below) |

The block imports nothing from any amp. Copy the folder, or import it from here.

## Wiring rules

1. **Single-throw only.** When the switch is open the speaker floats. No SPDT, and no normally-closed contact to the speaker's
   cold end.
2. **Feedback before the switch.** Take the global feedback, and any current sense, at the amp output (the switch's `a` node,
   after the Zobel and output coil). With the switch open the loop stays closed. `wiring_check()` checks this against the amp's
   netlist.
3. **Total on-resistance ≤ 50 mΩ, hot.** That is twice the IRLB4030's RDS(on) maximum at the delivered VGS, at the worst ambient.
   It costs about 0.011 dB per 10 mΩ into 8 Ω. With the default LED current the pair is 9.3 mΩ max at 25 °C and 13.3 mΩ at
   100 °C.
4. **Drivers ≥ 80 V.** Every transistor in the driver and detector chain is an MMBT5551 (VCEO 160 V), never a 2N3904 (40 V).
   Re-check each one against the reservoir at +10 % mains.
5. **Detector base feed.** In a detector with a common-base negative leg, that leg must sink the whole base feed through the
   filter resistor. Size the feed so the negative trip sits near the positive one. For example, Rickhouse's 47k filter needs a
   2.2M feed, not 220k: with 220k the negative trip was about -4.4 V, with 2.2M about -1.1 V. Measure both polarities with
   check 6.
6. The LED current must stay between about 5 and 50 mA (IF max 50 mA) over ±10 % mains. `design()` picks RLED for 17 mA at the
   nominal rail. The worst-case gate drive (check 2) uses the lowest current.

## Use

```python
import speaker_switch as sw
net  = sw.models("typ") + sw.support_models()          # once per netlist
net += sw.subckt(rail_hi)                              # .SUBCKT SPKSW la lk a b
net += sw.detector("rickhouse", rled=sw.design(rail_nom, rail_hi)["rled"])   # or your own protection sinking la -> lk
net += "XSPK la lk po spk SPKSW\n"                    # po: the amp output (feedback take-off), spk: the speaker's hot end
problems = sw.wiring_check(amp_netlist, a="po", b="spk", feedback=["RNF"], speaker=["RSPK"])
```

- `rail_nom` is the + reservoir at nominal mains, at rest. It sets RLED.
- `rail_hi` is the reservoir at +10 % mains with no load. It sets the TVS and the Vds checks.
- `detector()` provides two reference protections:
  - `"rickhouse"`: Rickhouse's detector and delay (47k / 22 µF filter, two MMBT5551 on a Darlington's base through 2.2M, and a
    100k / 22 µF delay). It needs no mains sense.
  - `"uh20"`: UH-20's protection (mains sense holding a dump transistor off, a 2.2 s timing node, a BZX79C18 Darlington, and a DC
    detector that steals the mains sense's base current). Its nodes `sta` / `stb` connect to the transformer secondary.
- An amp with its own protection uses its own netlist: it sinks the LED from `la` to `lk`, and `la` is fed from the reservoir
  through RLED.

## Verifier

```
python verify.py rail_nom=29.44 rail_hi=32.53 topology=uh20 out=report.md            # UH-20
python verify.py rail_nom=27.3  rail_hi=30.0  topology=rickhouse out=report.md       # Rickhouse
python verify.py rail_nom=34.5  rail_hi=38.0  topology=rickhouse out=report.md       # Hanwell (with Rickhouse's detector)
```

Optional arguments: `smooth=1` (the opt-in smooth W1 / S1 variant instead of the reference card), `zamp=` (the amp's output impedance at the switch), `re= le= motional=R,L,C` (the speaker), `tamb=` (the worst
ambient, default 70 °C), `checks=1,2,3,4,5,6`, `det=rb:2.2e6,...` (detector overrides), `obs=` (check 6's window, default 10 s).

| Check | What it measures |
|---|---|
| 1 | VDSS ≥ 2 × the rail (30 / 32.53 / 38 V tabulated); the TVS's VC max at IPPM below VDSS |
| 2 | RDS(on) worst case over -40 to 100 °C ambient (the VOM1271's minimum VOC at the lowest LED current, Fig. 4 slope; RDS(on) max at 4.5 V × Fig. 4 at TJ); simulated ±5 A at typical and worst corners; output impedance and damping |
| 3 | Distortion with the switch closed at full power (40 Hz and 1 kHz, rail - 3 V): the speaker current through the switch against a 1 µΩ link |
| 4 | The inductive break: a ±rail DC fault into the speaker, switch opening. Reports the clamp, the MOSFETs' Vds, the TVS's mean power over every window width against Fig. 1 derated to Tamb, the MOSFETs' energy, and the speaker after opening |
| 5 | Switching: LED on to VGS 4.5 V and to 90 % of final; LED off to VGS 1.0 V (stepped, and "slow off": ramped down over 2 ms and left at 0.1 µA, against the data sheet's toff 65 µs); the gate-charge thump at the speaker; the open switch's leakage |
| 6 | The detector's DC trip threshold, both polarities, at the 2N5551 card's β (242.6), 100 and 300. The test: DC on `po` after the switch has closed; trip means VGS < 1.0 V within `obs`; bisection to 10 mV |

ngspice runs at nice 19, one at a time. Check 6 is the slow one, about 10 transients of `obs` seconds per polarity and β.

## Parts and sources

| Qty | Part | Source (table / figure used) |
|---|---|---|
| 2 | Infineon IRLB4030PBF | Infineon data sheet rev. 2.1 (2026-08-12): V(BR)DSS 100 V min; RDS(on) 4.5 mΩ max at VGS 4.5 V, 4.3 at 10 V; VGS(th) 1.0-2.5 V; VGS ±16 V; EAS 305 mJ; RθJA 62 °C/W; Fig. 4 (RDS(on) vs TJ), Fig. 5 (capacitances), Fig. 7 (body diode) |
| 1 | Vishay VOM1271T | Vishay doc. 83469 rev. 1.9 (08-Aug-2023): VOC 7.8 V min / 8.4 typ at IF 10 mA; ISC 6 µA min / 15 typ; IF 50 mA max; ton 53 / toff 65 µs typ; Fig. 3, Fig. 4, Fig. 9 |
| 1 | Vishay SMBJ..CA-M3/52 (33CA for 30 V, 36CA for 32.5 V, 43CA for 38 V) | Vishay doc. 88392 (09-Jan-2024): Electrical Characteristics (VWM, VBR at 1 mA, IPPM, VC); Fig. 1 (PPPM vs pulse width); Fig. 2 (derating) |
| 1 | Yageo FMP100 1 W resistor (RLED, from `design()`) | Yageo FMP data sheet |
| 4-6 | onsemi MMBT5551 | onsemi MMBT5551/D rev. 3 (Sept 2021): VCEO 160 V, hFE 80 min at 10 mA. SPICE: the Fairchild card printed on its data sheet. onsemi lists its own TO-92 2N5551 as obsolete; the SOT-23 part is in production |

`bom(rail_nom, rail_hi, topology)` prints these lines for a given amp.

### Model notes

- **IRLB4030:** Infineon publishes no SPICE card for this part. The VDMOS card in `models()` is fitted to the data sheet's
  transfer curve (Fig. 3), RDS(on), capacitances (Fig. 5, within about 10 %) and body diode (Fig. 7).
- **VOM1271:** this is Vishay's own `VOM1271.lib` (spicemodelvom1271.zip, 23.10.2024), ported to ngspice with two changes:
  - The 13 series photodiodes (LTspice's `n=13`) become one diode with N and RS multiplied by 13.
  - The LED's RS goes from 1 µΩ to 0.1 Ω. At 1 µΩ ngspice's timestep stalls in a whole-amp netlist. The 0.1 Ω adds 1.7 mV to
    VF at 17 mA, inside the 1.2-1.6 V spec.
  - The fast turn-off's sense switch W1 goes from Ih 10 µA to 9 µA, so it switches on above 19 µA and off below 1 µA. Vishay's
    It = Ih puts the off threshold at exactly 0 A, so the fast turn-off engaged only if the LED current went negative. A real
    driver's off-state leakage (pA from an off Darlington) therefore held it on, and the gates bled down over seconds. In UH-20's
    netlist, VGS was still 2.0 V 17 s after a -28 V fault had dumped the timing node, so the switch never opened and the speaker
    carried the -28 V throughout. At 1 µA
    the LED gives about 1.5 nA of photocurrent: it is off. Check any other port of this model for the same thing.

    The patched model was checked against the data sheet: doc. 83469 rev. 1.9, p. 2, Switching Characteristics, toff 65 µs typ
    (CL 200 pF, IF 20 mA, PW 2 ms); and p. 3, Fig. 5, toff about 60-70 µs over IF 10-50 mA. Verifier check 5's "slow off" ramps the
    LED down over 2 ms and leaves it at 0.1 µA. In that test, the patched model takes VGS to 1.0 V 65 µs after the LED falls below
    1 µA, in both the typical and the worst corner. The original model never turned off: still on 4 ms later. In UH-20's whole
    netlist, a -28 V fault takes 58 µs from LED < 1 µA to VGS < 1 V. The data sheet gives no discharge current, so the turn-off
    switch itself (S1, 1 Ω) is Vishay's, unchanged.
- **LED drive:** the LED must be driven by a voltage through a resistor, as the real circuit is. If a pure current source drives
  it, Vishay's model cannot turn off.
- **Worst corner:** VOM1271 at minimum VOC and ISC (× 6/15 and Fig. 3) at Tamb; IRLB4030 at RDS(on) max × Fig. 4 at Tamb + 10 °C;
  TVS at VBR max.
- **Solver and the smooth variant (2026-12-10 / 11):** whole-amp transients that contain this block may run either
  1. the abrupt card (the default, `models()`) on a gear set that steps through it, for example
     `.options interp reltol=1e-3 abstol=1e-9 vntol=1e-5 chgtol=1e-13 itl4=300 gmin=1e-10 rshunt=1e12 method=gear maxord=2` with a
     2 µs step cap; or
  2. the smooth variant (`models(..., smooth=True)`: W1 and S1 as smooth conductances) on any gear set that converges.

  The abrupt card stays the reference: `verify.py` checks it against the data sheet (`verify.py smooth=1` runs the same checks on the
  variant). The variant is a documented convenience for convergence, not a looser model.

  Why: in Rickhouse's netlist, a full-length run (power-up from cold, a +rail short at Sag 10 at 6.0 s, out to 6.6 s) on the abrupt
  card stalled at the instant W1 turns on (0.148 s) or at the inductive break (6.0985 s) on every other set tried, including one-knob
  changes to the set above (a 1 µs or 4 µs cap, reltol 5e-4). Short runs of the same netlist have passed by luck: judge any solver or
  model change on a full-length run only. (A stall near 2.76 s with trapezoidal integration is a J201 in the amp, not the switch.)

  The evidence that the two routes give the same answer, Rickhouse's full-length +rail Sag 10 fault on the solver's actual time
  points:

  | model, solver | trip (VGS < 1 V) | speaker 100 ms after the trip | across the switch, drain to drain | TVS energy |
  |---|---|---|---|---|
  | abrupt, the gear set above (2 µs) | 98.55 ms | 69.5 mV | 41.2 V | 0.92 mJ |
  | smooth, gear reltol 5e-4 vntol 2e-6 (2 µs) | 98.54 ms | 69.5 mV | 41.0 V | 0.93 mJ |

  Agreement: trip within 0.02 ms, speaker within 0.1 mV, drain to drain within 0.2 V, TVS energy within 0.01 mJ.
  The variant's known deviations, from `verify.py` on Rickhouse's rails (both corners), all else identical:
  - **Turn-off:** about 5 µs early. LED off to VGS 1.0 V takes 81 µs (85 with the abrupt card); slow off takes 59-60 µs (65, the data
    sheet's typical).
  - **MOSFET VDS peak at the break:** 0.3 V higher (44.9 / 46.0 V against 44.6 / 45.7 V); the clamp across the switch is identical.
  - **MOSFETs' break energy as check 4 reports it:** 0.06-0.10 mJ against 0.12-0.39 mJ. That figure integrates |V × I| over the
    clamp window, so it counts the Coss exchange as dissipation, and the abrupt S1's step rings more. Both are under 0.2 % of EAS.
  - **Numerical floor only:** check 3's 40 Hz rows differ below -166 dB (the residual against the link, -166.6 to -205.5 dB either
    way), and one of check 6's trip times is 4.92 s against 4.93 s (β 300). The thresholds are identical.

  Sharper smooth versions (W1 at 1 mΩ or a 0.1 µA tanh; S1 with a 2-5 mV tanh) matched the turn-off to 1 µs but stalled ngspice at
  the break.

### The relay alternative that was considered

The Omron G5PZ-1A-X (G5PZ-X data sheet: SPST-NO, 20 A at 200 VDC resistive) fails rule 3. Its Characteristics table gives a
contact resistance of **100 mΩ max** (5 VDC, 1 A), against the 50 mΩ limit. It also needs a 530 mW coil, a series resistor on rails
above 26.4 V, and a diode + zener flyback. The MOSFET switch is the family default. Fallback: Omron G9EB.

## Results: UH-20 (power05, 2026-12-10)

Rails 29.44 V nominal and 32.53 V at +10 %, detector `"uh20"`, RLED 1.6k, LED 17.0 mA at rest (15.1-19.0 mA). The UH-20 verifier
ran at the lowest LED current, 15.1 mA.

| check | result |
|---|---|
| 1 Vds | VDSS 100 V against 2 × 32.53 = 65.1 V. TVS SMBJ36CA, VC 58.1 V max, leaving 41.9 V margin |
| 2 Ron | Data-sheet max for the pair: 5.6 / 9.3 / 11.2 / 13.3 mΩ at -40 / 25 / 70 / 100 °C ambient. VGS 5.25-11.49 V. Simulated 7.08 typ / 11.12 worst. Damping 640 -> 274; -0.018 dB |
| 3 distortion | Difference residual against a 1 µΩ link: -166 dB at 40 Hz, -133 to -137 dB at 1 kHz. Level -0.005 to -0.013 dB |
| 4 break (±32.53 V, 5.0 A) | Clamp 50.2-51.1 V (MOSFET Vds ≤ 50.8 V). TVS worst window 40-42 % of Fig. 1 at 70 °C; 334-360 mJ, mostly the cone's return. MOSFETs 0.07-0.27 mJ |
| 5 switching | On to VGS 4.5 V: 5.6 ms typ / 17.7 ms worst. Off to 1.0 V: 85 µs (slow off: 65 µs from LED < 1 µA). Thump under 1 µV. Open leakage -83.7 dB |
| 6 detector | + trips from +1.186 V, - from -1.150 V, the same at β 242.6 / 100 / 300. Trip time at the threshold 4.9-5.6 s |

These came from UH-20's own copies of the block (`hardware/spice/spk_switch.py`, `hardware/verify/spk_switch_check.py`) and its
`thresh.py` sweep on the whole protection.

UH-20's whole netlist with the switch in it (`power_thump.py`; full tables in UH-20's hardware/DESIGN.md, power05) passes:

- **Power-on, power-off and dropouts**, 8 knob sets: the switch closes at 2.51 s. The speaker sees at most 0.175 V peak, at the
  instant the switch opens: its own inductance letting go of a few mA. DC after closing is 4.4-7.4 mV. A 100 ms dropout is ridden
  through. After a 1 s dropout the switch opens at 110 ms and closes again 2.43 s after the mains returns.
- **J177 spread** (VGS(off) 0.8 / 2.5 V): 2.5 / 5.2 mV DC after closing; 0.04 / 0.08 V at power-off.
- **DC faults** held at the output, at β 242.6 / 100 / 300:

  | level | +1 / -1 V | ±1.25 V | ±1.5 V | ±2 V | ±5 V | ±28 V |
  |---|---|---|---|---|---|---|
  | + | holds 13 s | 2.58-2.59 s | 1.40-1.41 s | 814-819 ms | 251-255 ms | 44-48 ms |
  | - | holds 13 s | 2.08-2.09 s | 1.29 s | 784-788 ms | 249-252 ms | 43-47 ms |

  Each trip is a single opening with no chatter. On opening the speaker sees the output less the TVS clamp: 38-41 V peak.
- **Playing**, with a 40 Hz note near clipping and hot chords: speaker 17.3-19.7 V peak. VGS stays at 8.64-8.70 V, with no state
  change. The detector's node stays within -0.08..+0.57 V, against trips at +1.186 / -1.150 V.
- **Power-off mid-note:** the speaker's inductive kick, 40.8-45.2 V, goes into the SMBJ36CA.
- **Closed:** distortion against no switch is -166 dB at 40 Hz and -133 to -137 dB at 1 kHz (check 3).

On the original VOM1271 model (It = Ih = 10 µA) every negative fault held, ±28 V included. That is the W1 problem in the model
notes.

## Results: Rickhouse (30 V) and Hanwell (38 V), with detector `"rickhouse"` (2026-12-10)

`verify.py` checks 1-6 on the block alone, at the lowest LED current (-10 % mains). Every check passes for both amps.

| check | Rickhouse: 27.3 V nominal, 30 V at +10 %, RLED 1.5k (14.9-18.5 mA) | Hanwell: 34.5 V nominal, 38 V at +10 %, RLED 1.8k (16.0-19.9 mA) |
|---|---|---|
| 1 Vds | 2 × 30 = 60 V against VDSS 100 V. SMBJ33CA, VC 53.3 V max | 2 × 38 = 76 V. SMBJ43CA, VC 69.4 V max |
| 2 Ron | VGS 5.25-11.49 V. Pair max 5.6 / 9.3 / 11.2 / 13.3 mΩ (-40 / 25 / 70 / 100 °C). Simulated 7.08 / 11.10 mΩ. DF 640 -> 274, -0.018 dB | VGS 5.28-11.52 V. Otherwise the same as Rickhouse |
| 3 distortion | Residual against a 1 µΩ link: -166.6 dB at 40 Hz, -133.0 to -136.8 dB at 1 kHz (27 V pk) | The same at 35 V pk |
| 4 break | 4.6-4.7 A. Clamp 45.0-46.1 V. TVS 290-310 mJ, worst window 35-36 % of rating. MOSFETs 0.12-0.39 mJ | 5.9 A. Clamp 63.6-64.2 V (VDSS 100 V). TVS 440-470 mJ, worst window 54-56 %. MOSFETs 0.09-0.25 mJ |
| 5 switching | On to 4.5 V: 5.1 / 16.0 ms (typ / worst). Off 85 µs; slow off 65 µs. Thump under 1 µV. Leakage -83.7 dB | 4.7 / 14.9 ms. Otherwise the same |
| 6 detector | + trips from +0.980 V, - from -1.121 V, the same at β 242.6 / 100 / 300. 4.9-7.7 s at the threshold | +0.995 to +1.002 V, -1.276 V. 5.5-8.4 s at the threshold |

With the `"rickhouse"` detector the switch closes 0.14-0.17 s after the rail appears. Its delay is 100k / 22 µF (2.2 s), but the
Darlington's base turns on when that node is only about 1.3 V up. An amp that wants a longer power-on delay needs a higher
threshold on the delay node, for example a zener in series with the 2.2M.

The same verifier on UH-20's rails with detector `"uh20"`: checks 1-5 as above; check 6 +1.184 / -1.156 V at every β. UH-20's own
`thresh.py` on the whole protection gives +1.186 / -1.150 V.

SPDX-License-Identifier: AGPL-3.0-or-later
