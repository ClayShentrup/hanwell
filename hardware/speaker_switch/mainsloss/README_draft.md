# DRAFT: the speaker switch opens on loss of mains (not committed; for the block's pending commit)

Draft from Hanwell 1.4's power-off work, 2026-12-15. Code: `mainsloss.py` beside this file. Verify case: `verify_mainsloss.py`.

## The rule

Every amp's speaker switch opens on loss of mains. Two realisations, one rule:

- `detector("uh20")` senses the secondary itself. Its mains sense holds a dump transistor off; losing the mains dumps the 2.2 s
  timing node.
- `detector("rickhouse")`, the simple topology, gains a mains-loss input `mns`. The amp supplies it from whatever it already has.
  Until now this topology had no mains sense. The switch stayed closed at power-off until the + reservoir could no longer light the
  VOM1271's LED, seconds later, and it reclosed during long off periods once the reservoir was down to 2-4 V.

## What changes in the simple topology

1. **A BZX79C12 in series with the 2.2M** (cathode on the delay node). The Darlington now needs the delay node above about 13 V,
   not 1.3 V. That is what keeps the switch from reclosing as the reservoirs die: below 13 V the switch cannot close,
   whatever the dump does as vp dies. The turn-on delay grows from 0.14-0.17 s to about 0.9-1.15 s at 34 V; at Rickhouse's 27 V it
   is about 1.4 s (estimate, to be measured). The README's earlier note already suggested this zener for a longer delay. UH-20 closes
   through a BZX79C18.

2. **The dump.** A BSS138 has its drain on the delay node through 47 Ω, and a 1N4148 runs from the Darlington's base to that drain.
   Its gate is pulled up from vp through 3.9M. While the mains is present, the sense holds the gate below its threshold
   (0.8-1.5 V at 1 mA, onsemi BSS138/D). A MOSFET draws no base current, so the dump loads the sense with tens of microamps.
   The first draft had an NPN on 16k and drew 2.1 mA from Hanwell's mute-hold supply. That brought the mute forward from 69-78 ms
   to 45-52 ms, so a four- or five-cycle dip that the reservoirs ride through would have silenced the amp.
   - `sense="neg"`: mns is a negative supply that collapses with the mains, for example an LM3886 mute-hold supply (Hanwell: two
     1N4148 from the main secondary into 4.7 µF ‖ 10k, about −34 V). 1M runs from the gate to mns, and a 1N4148 from ground to the
     gate keeps it at −0.6 V while the sense is present. The dump turns on when mns rises past about −7 V (vp 34 V). That is one
     MOSFET, two resistors and two diodes. It loads mns with 33 µA, most of it through the clamp.
   - `sense="pos"`: mns is a positive sense (UH-20's form). QPMB (MMBT5551) holds the gate down while mns is above about 6.6 V
     (1M / 100k), and 1M runs from the gate to ground. That is one MOSFET, one transistor, four resistors and one diode.
     *Not yet simulated: Hanwell's harness exercises `neg`.*

## Verified in Hanwell's whole-amp harness

Harness: `work-notes/power`, `bypver.py` with `ML=neg`. It has the LF Sag servo, the + rail's power-fail bypass, LM3886s with
UVP and the mute hold, the block's switch, and +10 % / nominal mains.

| event | result |
|---|---|
| mains lost | mute at +68-77 ms (+69-78 ms without the dump: unchanged); switch open at +101-112 ms, 33-35 ms after the mute |
| mains back | switch closed +0.92-1.13 s; un-mute +3.0-3.1 s (switch first, by about 2 s) |
| shortest dropout that mutes (no signal) | 6 cycles (100 ms) with and without the dump; 5 cycles (83 ms) mutes neither; mute at +95 / +91-92 ms in both |
| 10 s off | switch stays open; the reservoir down to 2.55 V |
| speaker, Sag 10 | power-on 3.6, off 3.1 / 0.7 / 0.1, on after 1 / 3 / 10 s 0.7 / 0.3 / 2.9, power-off 2.5 mV peak |
| speaker, bypass VGS(th) at its −4.13 V corner | 0.7-3.6 mV; power-off 2.2 mV (the 7.0 mV point of the earlier draft was the solver: the same edge alone shows 3.5 mV standing and nothing above it at the normal step and at an 8× tighter one) |
| without it (same harness) | power-off 222 mV; the switch closed through power-off |

Mains returning inside the window (music playing, `bypver.py playing`):

| dropout | result |
|---|---|
| 5 cycles (83 ms) | neither mutes nor opens |
| 7 cycles (117 ms) | mutes at +94 ms, mains back before the switch opens; un-mute +0.65 s |
| 10 cycles (167 ms) | mute +86 ms, open +127 ms, mains back; reclose +1.29 s, un-mute +1.63 s (switch first) |
| 25 cycles (417 ms) | mute +79 ms, open +116 ms; reclose +1.54 s, un-mute +2.75 s; 12 mV at the reclose (mute flag 0.001) |

The bypass's 2 Ω fault case was verified for six mains cycles (the solver stops 98 ms into the fault), not to thermal steady
state. It never leaves the off state in that time, and the servo's fault margins come from the engine run.

## Still to do before it is the block's

- `verify.py` check 6 (the DC trip) for Hanwell and Rickhouse with the zener in the 2.2M. rb's current falls from about 15 to about
  9 µA, which moves the − trip.
- Rickhouse's own power-off with real supplies (asked for).
- `sense="pos"` simulated (after Hanwell's Clip table).
- Rickhouse: its turn-on delay moves from about 0.17 s to about 1.4 s with the zener, and its trip check needs a rerun.

SPDX-License-Identifier: AGPL-3.0-or-later
