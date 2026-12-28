# speaker_switch, scratch_softopen: the soft-opening switch and the order by construction

Draft for the family block (not merged into `../speaker_switch.py` / `../verify.py` yet). Source: UH-20 branch `softsw`, commits
b4795fd (rebased: 9197977) and the follow-up 0eff149 / 82d26a9 (DESIGN.md "The soft switch and the order by construction", "The
mirror half", "Dropout recovery", "The SOA basis and the bench check", "Voice-coil heat at a DC fault"). Files here:

- `spk_switch.py`: UH-20's block as of b4795fd (self-contained): the CSD19536KCS card and corners, `subckt(..., rgx, cgx)` with the
  soft gate, `rds_max()`, `soa_i()`, `parts()`.
- `verify_softopen.py`: UH-20's `spk_switch_check.py` (checks 1-6), importing the `spk_switch.py` next to it. Check 6 is new: the
  soft steps, the stuck output against the SOA, closing while playing. Check 7 (follow-up): the mirror half, the hold against the
  switch's slowest closing (>= 2 x) and the order on its falling node, in its corners. `python verify_softopen.py rail=.. iled=..
  zamp=.. re=.. le=.. motional=..`
- `order_veto.cir`: the veto and the latch, and (follow-up) the dump latch, the hold (the mirror half) and B3's shunts (UH-20
  `supply.protection()`, `rhythm.py`), the netlist lines with their notes.
- `power_order.py`: reads a whole-amp run (UH-20 `power_thump.py`'s .npz) for the mute / switch order, the gates' time in the linear
  region and the band-passed speaker peaks. Each amp needs its own harness to produce such a run.

## What changed and why

1. **The soft gate.** RGX 30k from the VOM1271's + output to the gates, CGX 1 uF film from the gates to the common source. The
   abrupt switch broke the speaker's standing DC into a band-passed (20 Hz-20 kHz, 2nd-order Butterworth each side) step about 7.5 x
   that DC when opening; soft, 1.17-1.45 x opening and 0.11-0.40 x closing. CGX must be film (an X7R loses much of its 1 uF at the
   8-11 V of gate bias).
2. **The MOSFET: TI CSD19536KCS** (SLPS485C, rev. May 2024; TO-220, 100 V, 3.2 mOhm max at VGS 6 V, VGS(th) 2.1-3.2 V, +/-20 V) in
   place of the IRLB4030PbF. With the soft gate a stuck output is broken in the linear region: at 32.5 V about 62 W at 29 V / 2.1 A
   for about 2 ms, up to 42 V / 1.7 A as the cone's EMF adds. The IRLB4030's SOA (its Fig. 8, about 3 A at Tc 25 C) fails; the
   CSD19536KCS's Fig. 4-10 (30 A at 26.7 V for 1 ms, Tc 25 C; TI draws these lines from measured thermal-runaway points, TI
   SSZTCR5) holds with a least margin of 3.1, derated to Tc 80 C (TI SLUAAO2 eq. 1), every point of the event held for its whole
   width. Rejected: Infineon ISC035N10NM5LF2 (Linear FET 2) and Littelfuse IXTP64N10L2 (L2) need 7-10 V of gate, the VOM1271 gives
   5.25 V at its worst corner (100 C); IRL2910 / IRL540N (planar logic) are 60-100+ mOhm for the pair, over the family's 50 mOhm;
   Nexperia PSMN7R8-100PSE: end of life, data sheet not obtainable. The pair at the VOM1271's least drive: 4.7 / 6.6 / 8.3 / 9.9 mOhm
   at -40 / 25 / 70 / 100 C ambient (UH-20: -0.013 dB at Re 6.4).
3. **The order by construction** (`order_veto.cir`). Before, the switch opened about 18 ms before the mute at every power-off: on one
   falling timing node the higher threshold always acts first. Now:
   - the **veto** QMV (MMBT5551) shorts the switch driver's base whenever the power amp is muted, read at the mute's own output (the
     LM3886's pin 8: about -2.6 V while it sources its current, near 0 V muted). RMV1 866k from the 18 V supply, RMV2 100k to pin 8;
     DMV (1N4148) / CMV (10 uF) hold its supply up through a power-off at full power, when the reservoirs fall under the 18 V
     regulator before the mute engages;
   - the **latch** QH (MMBT5401) holds the closed switch from the timing node through 330k past the switch's zener, so the falling
     node cannot open it at the zener's threshold; it lets go at prt 6.3 V as a backstop (20 ms behind the mute on UH-20's dump);
     DH (1N4148) and RHB (1M) take its base from the driver's collector.
   The switch still closes at its zener's threshold, after the mute has let go (UH-20: 1.2 s after). Every opening cause (mains loss,
   DC fault, the power-up delay) goes through the mute.

## Follow-up (UH-20 0eff149 / 82d26a9, 2026-12-15)

4. **The mirror half, by construction: the mute never begins to release unless the switch has closed.** A hold (CHH 6.8 uF film,
   WIMA MKS2C046801N00KSSD, 10 %) charges through 100k and a 1N4148 from the VOM1271 LED's anode, which sits at the + reservoir
   while the switch is commanded open and at about 2 V while the LED conducts (nothing passes through the LED: its turn-off circuit
   needs zero). Commanded closed, it runs down (tau 1.68 s) through 2.2M and MMBT5551 base dividers that let go in order on the one
   node: (QFS 1M / 62k, UH-20's fast start: an amp without one leaves it out), QB3 1M / 82k (B3, below), QMG 1M / 150k (a second
   J177 on pin 8, gate 1M with 1 uF: an 8 ms un-mute), QVI 1M / 220k (the veto held off, so the switch can close muted; meanwhile
   the latch's backstop orders any opening). UH-20: the un-mute 1.84 s after VGS 4.5 V at the worst switch corner (2.23 s typical);
   check 7: the hold 3.6-4.9 x the slowest closing (568 ms) over CHH +/-10 %, mains +/-10 %, hFE 80.
5. **Dropout recovery.** (A) a dump latch (QL MMBT5401 on Q_A's current through RQAC 470 ohm, QLS / QLE MMBT5551, 1M x3): once the
   amp has muted the dump completes to prt about 2 V, so every interruption that mutes ends in the power-on sequence once; latched at
   power-on it holds the switch open (safe). (B3) two J113s at fixed-impedance nodes ahead of the power amp's input pair (4.7k fed),
   gates at -15 V through 1M with 220 nF, pulled to ground by a TCET1100 (MMBT5401 driver, 2.2k from 18 V) while the hold is up: -66.6
   dB deep, hiss and THD unchanged (0.000 dB). UH-20: B1 (fast start on an average) and B2 (loop held defined) fail; with A + B3
   every 10 / 25 / 50-cycle dropout, idle and playing at full power, ends in one mute, one opening, one closing, one un-mute.
6. **SOA basis (TI SSZTCR5, May 2015; TI SLUAAO2, March 2023, sections 2 and 7) and a bench check** before each amp's first build:
   both CSD19536KCS unheatsinked, cases at 80 C; the rail at +10 % mains no load (UH-20 32.5 V; Hanwell 38 V) with 10 mF or more;
   the amp's speaker or a dummy; close, wait 2 s, step the LED off; capture VDS and the current (2 MS/s, 50 ms), energy / peak /
   width against the simulation (within 30 %); 5 or more parts x 3 shots, 60 s apart; IDSS at 80 V, RDS(on) at 6 V / 10 A, VGS(th)
   at 250 uA before and after (no move over 10 %); one margin shot per part into 4 ohm. UH-20 at 32.5 V: SLUAAO2 equivalent-square
   margin 5.1-5.4, every point held for the width 3.9-4.2.
7. **Voice-coil heat at a DC fault** (criterion: steady coil temperature at full continuous power into the lightest intended
   speaker plus the fault's rise, 25 K under the coil's limit). The soft opening isolates a 32.5 V fault 88 ms after it (current
   under 10 %; 107 ms with the veto held off) against the abrupt switch's 39: a 1-inch coil rises 14.8-18.2 K from 175 C (abrupt
   7.1). The amp's own power decides the speaker, not the opening: UH-20 makes 43 W (V^2 / 8); a speaker needs about 50 W rating
   with any protection (56-58 W soft, 53 W abrupt or with a fault-only fast opening, Tmax 200 C). Jensen states no coil limit;
   Selenium does (170-275 C). A fault-only fast opening (a TCET1100 across CGX from the DC detector's trip: 37 ms, TVS 42 % of its
   rating) is costed in UH-20's DESIGN; not adopted.
8. **A standing DC that survives the mute** is broken at 1.35-1.41 x on opening (forced +10 / +31 mV at the LM3886's output:
   13.45 / 43.7 mV band-passed, over UH-20's 8.67 mV bar) and 0.39-0.43 x on closing: each amp must keep its muted output DC
   under bar / 1.41 (still open in UH-20: the LM3886's offset while muted).

## UH-20's numbers (b4795fd)

- Block (checks 1-6, LED 15.1 mA, all PASS): Vds 47.2 V peak at the rail's break (100 V); the TVS 33 % of its rating at 70 C; the
  distortion residual -160 / -135 dB at 40 Hz / 1 kHz; stuck +20 V: least margin 10.0; stuck +32.5 V: 3.1 (VGS(th) 2.1 V, worst
  VOM1271) to 4.2; closing while playing 29.5 V peak: 18-59 ms of channel power, margin 4.7 or more; LED off -> VGS 1.0 V 57-66 ms;
  LED on -> VGS 4.5 V 203 ms (typical) to 643 ms (the VOM1271's least ISC).
- Whole amp: in every run (power-off idle and playing at full power, sine and chord; 5 / 7 / 10 / 25-cycle dropouts idle and playing;
  stuck +20 / +32.5 V; mains off 2 / 5 / 10 s then on; J177 VGS(off) 0.8 / 2.5 V; MMBT5551 hFE 80; the veto removed) the switch's
  gates pass 2.0 V with the LM3886's gain at -115 dB, 20 ms after the mute reaches -60 dB (the gates 4.5 -> 1.0 V in 46 ms; no
  hovering), and it never recloses on dying reservoirs. Dropouts of 5 and 7 cycles are ridden through with the switch closed.
- The bar (band-passed speaker peak <= the idle hiss at the speaker + 20 dB; UH-20 8.67 mV): -8.4 dB at worst at the defaults; over
  it (+0.8 / +4.1 dB) at Volume / Master / Sag / Clip 10 within about 7 s of power-up, where the amp's own standing DC (10-19 mV, its
  reference still settling) is taken off the speaker by the mute at 0.97 x. The mute is the event the speaker sees now, so: **the
  standing DC at the speaker must stay under bar / 0.97 at any power-off or dropout, and under bar / 0.40 when the switch closes.**
- Found, not changed (UH-20's fast start, not the switch): a dropout of 10+ cycles while playing at full power ends in the mute
  letting go and the DC detector tripping again, several times, with the switch open throughout; fix05 does the same.

## What each amp must re-verify in its own harness

1. `verify_softopen.py` at its own rail (+10 % mains, no load), LED current at -10 % mains, its own zamp and speaker model: check 1
   (the TVS for its rail), check 2 (its LED current's VOC), check 6 at its rail (the stuck output's SOA margin falls with the rail:
   find it, >= 2). Indicative, UH-20's speaker and zamp: see "Indicative runs" below.
2. **Its mute's own output as the veto's sense.** The veto reads the LM3886's pin 8 (sourcing at -2.6 V / near 0 V muted). An amp
   whose power stage mutes differently (no pin 8, a different mute device) needs its own "muted" signal that is true only once the
   gain is gone, and the divider re-derived: QMV off with margin at the unmuted level, on with margin at the muted one, over its
   supplies' range. The 18 V feed and the hold-up must outlast the mute at a power-off at full power.
3. **The latch's backstop** against its own timing node: the latch must let go below the level at which its mute is fully engaged,
   with time to spare on its dump (UH-20: 6.3 V against 12.4 V, 20 ms).
4. Its whole-amp runs, with `power_order.py` or the equivalent: power-on, power-off idle and at full power (sine and chord), 5 / 7 /
   10 / 25-cycle dropouts idle and playing, stuck outputs at 20 V and its rail, mains off 2 / 5 / 10 s then on, the mute device's and
   the transistors' spreads, the veto removed: the gain under -60 dB whenever the gates pass 2.0 V; the gates 4.5 -> 1.0 V in tens of
   ms with no reversal; the bar against its own idle hiss, and its standing DC at each event against bar / 0.97 and bar / 0.40.
5. Its BOM: CSD19536KCS x2, RGX 30k, CGX 1 uF film (WIMA MKS2C041001A00KSSD), MMBT5551 (+1), MMBT5401, 1N4148 (+2), 866k, 100k,
   330k, 1M, 10 uF / 50 V. Follow-up: the dump latch (MMBT5401, MMBT5551 x2, 1M x3, RQAC 470 ohm), the hold (6.8 uF film, 100k,
   1N4148, 2.2M, MMBT5551 x3-4, 1M x4-5, 82k, 150k, 220k (62k, 4.7M for a fast start), J177, 1 uF film) and B3 (J113 x2, TCET1100,
   MMBT5401, 1M, 220 nF, 100k, 220k, 2.2k).
6. Check 7 at its own parts and drive (`verify_softopen.py`), and its whole-amp order table with both halves: the un-mute after VGS
   4.5 V at the worst switch corner, power-on and every dropout that mutes; one mute / one opening / one closing / one un-mute each.

## Indicative runs (block only, UH-20's speaker and zamp)

`verify_softopen.py rail=R iled=15.1e-3` with UH-20's speaker (Re 6.4, Le 0.6 mH, its motional branch) and zamp 10 mOhm, so only the
rail differs: indicative for Hanwell (38 V) and Rickhouse (30 V), not their verification. All six checks PASS at both.

| rail | TVS | break at the rail: Vds peak, TVS % of rating at 70 C | stuck at the rail: least SOA margin (typ / VGS(th) 2.1 / 3.2 V) | stuck at 20 V | closing while playing (rail - 3 V peak): least margin |
|---|---|---|---|---|---|
| 30 V | SMBJ33CA | 43.1 V, 28 % | 4.8 / 3.8 / 5.1 | 10.1 or more | 5.8 |
| 32.53 V (UH-20) | SMBJ36CA | 47.2 V, 33 % | 3.9 / 3.1 / 4.2 | 10.0 or more | 4.7 |
| 38 V | SMBJ43CA | 57.3 V, 43 % | 2.7 / **2.1** / 2.8 | 10.0 or more | 3.1 |

At 38 V the stuck output's margin is 2.1 at VGS(th) 2.1 V: inside the >= 2 rule, but thin. Hanwell should check it with its own
speaker model and output impedance before taking 30k / 1 uF; a smaller RGX (15k: about twice the margin at 32.5 V, opening step
1.5-1.6 x instead of 1.2-1.45 x) is the lever.
