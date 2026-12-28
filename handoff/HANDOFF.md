# Hanwell 1.4: handoff

**Branch names on GitHub:** `rc14-switch` is called `handoff/1.4` (this branch; one snapshot of `c621275`). It holds the circuit and the engine only. The full plug-in project (JUCE, web page, build text, samples, CI) is `handoff/1.4-release-tree`; it is older, and the finished circuit and engine have to be carried into it before the release.
The `extern` and `hw/spice` links point outside the clone: `setup.sh` lays out the folders so that they work. From the root of the clone: `cp -R handoff ~/hanwell-pack && bash ~/hanwell-pack/setup.sh "$PWD"`.

Written 27 December 2026. It is meant to be enough on its own: you don't need the Mac this was made on. "The pack" is the folder this file is in. "The repo" is a clone that holds the branch `rc14-switch`.

## What this is
Hanwell is an open-source solid-state guitar amp: a JFET preamp and a class AB power stage. It exists as a circuit you can build and as a plug-in that simulates the same circuit. The released version is 1.3.2 (github.com/ClayShentrup/hanwell). 1.4 is unreleased.

**Goal of 1.4:** a circuit made of real, checked parts, and an engine that matches it. The owner's favorite setting must keep its sound.

## Where it stands
The circuit is nearly final. What's left is the resistor values around the Clip switch: the present ones make a click that is too loud when you turn the switch at Master 10. A computed set of new values just fits under the limit on paper. Nobody has built or checked it yet. The final engine isn't built either.

## Words used here
- **Netlist:** the circuit as an ngspice file, made by `hw/netlist.py`. It is the judge.
- **Engine:** the C++ simulation in `source/dsp`. It searches fast; the netlist decides.
- **Clip switch:** a rotary switch with positions 0 to 11 and six decks (A to F). Deck A sets the drive into the clipping LEDs. Deck B takes the level back afterwards. C bypasses it all at 0. D makes B's effect follow Gain. E and F set the level after it.
- **Hold:** distortion should stay about the same while Clip changes its character.
- **Pair 5-6:** turning the switch from position 5 to 6, or back.
- **Tick:** the click while turning. Its reading is the tick divided by the tick of a plain 3 dB volume step at the same moment.
- **Early and late deck:** the decks don't switch at the same instant. "A first" or `Afirst` means deck A switches before the others.
- **Contact 1, 2, 3:** the moments within one turn when a contact makes, when both are joined, and when one breaks.
- **Share:** each step of decks A and B happens in two parts, one at make and one at break. The share says how it is divided. An even split gives the smallest tick.
- **M10:** Master 10. **His setting:** the owner's, in 1.4's numbers: Gain 9.6151, Clip 1, Bass 8.3066, Middle 6.4728, Treble 7.6646, Presence 7.1855, Feedback 6.7852, Sag 3.8737, Master 4.3, Bright on. On `c621275`, Middle 6.7678 is the same sound.
- **Phon:** loudness as heard. **Quarters check:** every quarter of a knob's travel must do something you can hear.

## Decided
By the owner:
- No microcontroller and no digital pots.
- No contact with vendors.
- Nothing is pushed, tagged or released without his word.
- His setting keeps its sound. In 1.4 it is Clip position 1.

By the session that coordinated the amps for him (bring him a reason if you want to change one):
- The clipping strings stay red LED + 1N4007. The switch has twelve positions (part 71B30-06-1-12S-F).
- **Tick limit:** the highest reading in the netlist must be .943 or less (.95 less .007 for part spread). Aim for about .92, spread evenly. There are no exceptions for single points: if a pair fails, the resistors change.
- **The settings ticks are judged at are a closed list:**
  - Master 10 with Gain 0 to 10 in whole steps, plus 2.5, 6.53, 6.78, 7.4 (presets) and 9.6151 (his).
  - Master 4.3 with Gain 0, 9.6151 and 10.
  - Master 7 and the extreme tone knobs once, for the worst pair at its worst Gain.
  - All pairs. Decks A and B each alone, early and late. The other decks at the worst Gain only.
- **Held out: Gain 3.5, 5.5 and 8.5.** Don't look at them while fitting. After the fit, read all pairs there once in the engine. If one is .03 or more above its neighbors, the list missed something: stop and rethink.
- Between two equally good sets of values, take the one with the better hold.
- One weak corner is allowed and named in the release notes: Treble 9 or more, Bass 0, Middle 5 or less, Master 9 to 10, Sag 0. There the hardest pick can sound up to about 1.25 phon quieter than a slightly softer one (1.3.2: about 1.0). The final engine gives the final figures.
- Middle gets a 3.01k resistor across its module and 16.2k instead of 11.5k.

If .943 can't be met, write down what can be reached and where. Then compare two ways out: make-before-break on deck B, or moving part of deck B's step to another deck. Having fewer positions is the last resort.

## Done, and with which commit
The numbers are those of the Mac's local history. If the branch was pushed as one squashed commit, its tip equals `c621275`, and the older states are in `patches/`.

- `7f5e4c7`: the circuit before the last two changes.
- `2d55007` (the tools call it `land21`): twelve-position switch, tail return on its own relay. The parts check passes (659 elements). The hold passes at Gain 5, 9.6 and 10. An open switch contact or wire does no harm at his Gain. At Master 4.3 every pair read in the netlist passes. Some of those readings (pairs 3-4, 4-5, and 6-7 to 9-10) were made on close earlier versions; the tree is named in each line.
- `c621275` (`land16`): the same plus Middle and the build text. The Middle knob passes the quarters check, but on a trial build, not the final engine.
- An earlier engine matched the netlist at small signals: 0 of 8 failed, largest difference .092 dB. That was BEFORE the present switch, so it must be repeated. `patches/land9_from_tip.patch` holds that source.

## Open
1. **Ticks at Master 10 fail.** Netlist, on `2d55007`, limit .943:

   | Pair | Gain | Reading | |
   |---|---|---|---|
   | 5-6 | 7 | 1.004 | fail (deck B) |
   | 5-6 | 5 | .959 | fail (deck B) |
   | 9-10 | 3 | .958 | fail |
   | 5-6 | 9.6151 | .942 | passes, barely |
   | 7-8 | 2 | .941 | passes, barely |

   All readings: `results/ticks/netlist_highest.txt`.
2. **Hold at low Gain.** Distortion falls as Clip goes up. At Gain 3, 7 of 11 positions are over the limit; at Gain 2, 9 of 11. At Gain 4, positions 1 to 5 pass and the rest weren't read. Rule: express the miss as a move of the Gain knob, and take the allowed size from the rows that pass at Gain 5, 9.6 and 10. Judge it on the new values only.
3. **The final engine isn't built.** After the build, in this order: capacitor list, match with the netlist (tone corners included), the ten pairs in the netlist's final form, quiet turns, relay bounces, the port grid. Then freeze. Then the hard picks with the ten worst settings also turned over in polarity, hiss, session map for twelve positions, presets, stored reference renders, samples, browser build, full suite.
4. **The build text has open placeholders** (`@...@` and `@@...@@`).
5. The hardware notice in the README goes away in the release commit, once every op-amp stage has at least 45 degrees of phase margin.

## Where the ladder fit stands
"The ladder" is the set of drive and hold steps for positions 1 to 11. `fitL.py` finds the steps that spread the ticks evenly.

- With all maps up to now it reaches **.9368** (limit .943). That is a prediction from the engine, scaled by the few netlist readings there are. The margin is thin.
- The values are in `work/clipsw/f13_draft.json`, the full printout in `results/ticks/fit_final.txt`.
- **Deck A** isn't the problem once its step is split evenly (today about 64 to 36). Expected then: .70 to .87.
- **Deck B** sets the limit. It is already split evenly, so its steps have to be spread better: the one at 5-6 gets smaller, others grow.
- At 10-11 deck A's share stays about .9. That is fine: the step is small (1.1 dB), and even its larger part stays under the limit.
- The map has gaps at Master 10. Any of them can still raise the figure:
  - Gain 6, 8, 9 and the presets' 2.5, 6.53, 6.78, 7.4: no pair.
  - Gain 7: pairs 1-2 to 4-5 missing. Gain 3 and 4: 1-2 to 4-5 missing. Gain 2: 1-2 and 2-3 missing.
  - Gain 1: only 5-6 and 9-10 are there. Gain 0: no pair.
- If it ends up over the limit, first lower the drive at position 11. Each .15 dB gives about 1 percent.

## Next three steps
Run everything from `~/hanwell-work` with `venv/bin/python` (setup below).

1. **Fill the map and fit again.** `bash clipsw/mMv.sh` (Gain 6 to 9), `bash clipsw/mMu.sh` (presets, 1 and 0). These two leave out pairs 1-2 to 4-5 at Gain 0, 1, 3 and 4, and 1-2 and 2-3 at Gain 2 and 2.5: run those with the same command line and other numbers. (In all scripts pair 5-6 is written `5`.) Then `venv/bin/python clipsw/fitL.py clipsw/f13.json`. Get resistors from it:
   - deck A: `venv/bin/python clipsw/strA.py solve f1,..,f10` (larger share per step), then `tolA.py` for part spread;
   - deck B: `LAD=clipsw/f13.json venv/bin/python clipsw/rcone.py "<eleven contact values>"`;
   - the tree: `venv/bin/python clipsw/lad.py make NAME clipsw/f13.json`, then `venv/bin/python clipsw/setW.py TREE VALS.json` on a copy of `land21`. `clipsw/valsZ8.json` shows the form.
2. **Check the new values.** Map them with every instant (leave out `STR`). Put the new shares and ladder file into a copy of `clipsw/faS.sh` first. Then read the highest peak per pair and deck in the netlist: `bash clipsw/n30b.sh GAIN:PAIR ..` (it says `TREE=land21` inside; change that; it reads maps whose tag starts with `Z`). Then the held-out Gains, once.
3. **Hold,** at Gain 0 to 5, 9.6 and 10: `clipsw/lad.py hold TREE GAIN 4.3 his`, `clipsw/holdpct.py GAIN`, `clipsw/gainmove.py TREE GAIN ..`. If it is fine, put the values into `c621275` and build the final engine with `clipsw/mkcli.py`.

## Rules for the work
- A result counts only with its summary line and the commit it was read on.
- Real choices go to the owner with a recommendation.
- Tolerances: 0.1 percent for the strings and fixed resistors, 1 percent for the contact resistors.
- Harder is never quieter: a harder pick may sound at most .7 phon quieter than a softer one. The weak corner above is the only exception.
- Any amp check that only looks at one knob setting isn't enough. Judge over the whole travel.
- American spelling. No emails, home folder paths, private song names or recordings in the repo. The four guitar recordings that are already public are fine. Never commit manufacturer datasheets.
- Give the engine every knob. Its defaults aren't 5.
- Engine files: 32-bit float WAV only. File value times 1.6 is volts at the input. Add about 3 seconds of silence at the end.

## Setup on a plain Linux machine
**Tried only on a Mac.** The whole script ran there in an empty home folder, with this pack and the public repos. On Linux nothing has run yet. The one Mac-only piece, how `mkcli.py` embeds the tables, has a Linux version whose assembler part compiles for x86-64.

You need:
- **ngspice 47,** built with KLU. All readings here come from it. Distribution packages are usually older, so build it from source and check `ngspice --version`. With another version, repeat a few known readings first.
- **clang++ with C++20.** The Mac used Apple clang 21, `-O3`.
- git, ffmpeg, about 5 GB of disk.
- **Python 3.10 to 3.13.** The script installs the packages: numpy 2.2.6, scipy 1.14.1, soundfile 0.14.0, pyloudnorm 0.2.0, PyYAML. For hard picks, a second environment: mosqito 1.2.1, matplotlib 3.10.9, pandas 2.3.3, openpyxl 3.1.5, pyuff 2.5.3.

Then:

    bash setup.sh PATH_TO_REPO          # add "hard" for the hard-pick checks

Check out `handoff/1.4` in that clone first (the script uses that name). If the branch has another name: `BRANCH=name bash setup.sh ..`.

It links `~/hanwell-work` and `~/hanwell-lm` to this pack, because the tools look there. It fetches the public repo at v1.3.2 and rootstock at `4f500b1` (on its branch `fast-j201-knee-tail`; keep that branch). It lays out `land21`, `land16` and `eng1`, and builds the test engines. In the repo, `extern`, `src` and `hw/spice` are links that point to `~/hanwell-lm` or the same tree; the pack supplies what they need.

First checks:
1. `venv/bin/python clipsw/fitL.py` prints "even spread reaches 0.9368". This needs only Python.
2. `venv/bin/python clipsw/lad.py hold land21 9.6151 4.3 his` agrees with `results/hold/hold_land21.txt` (about 4 minutes; from this pack on the Mac the rows came out the same to the last digit).
3. One netlist reading: `bash clipsw/n30b.sh 7:5`, then look in `clipsw/ps_7M10_5.log`: expect 1.004 (the pack gave exactly that on the Mac; takes up to 15 minutes).

If 2 or 3 is off by more than rounding, stop and find out why before going on.

**Can't be done on Linux:** the Audio Unit and the Mac plug-in (build, signing), sessions in the owner's recording software, listening on his rig, and engines that are bit-identical to the Mac's (expect tiny differences).

**Hard picks:** the stored tables were made from the lossless recordings. The pack uses the same twelve notes at the same places from the public files, which are lossy (difference about 34 to 41 dB down). One row was compared on the Mac: `venv/bin/python harder/phm.py land21 harder/try.json treble=9.5,middle=0` gives -.852 phon for 1.4 and -.686 for 1.3.2, against -.85 and -.67 in the stored table (made on an earlier engine). It needs the engine under the name `evn/cli_H_land21`; a link to `evn/cli_D_land21` will do. When you judge another tree, build `harder/inv131` again from it (the line is in `setup.sh`).

## Runs that were cut
All were stopped on 27 December to close out. Nothing half-finished counts as a result.

| Run | What was missing | How to repeat |
|---|---|---|
| Tick maps at Master 10 | Gain 6 to 9; presets, 1 and 0 | `clipsw/mMv.sh`, `clipsw/mMu.sh` |
| Netlist at his Gain, M10 | pair 3-4 | `bash clipsw/n30b.sh 9.6151:3` |
| Hold at low Gain | Gain 4 from position 6; Gain 1 and 0; the figures in percent and as Gain moves | step 3 above |
| Hiss and joined taps on the final values | all of it | `clipsw/q2.sh` |
| Slow contact 2 (3 ms), pairs 1-2 to 4-5 | all of it | `clipsw/m5.sh` |
| Decks D and E alone at 10-11 | all of it | `clipsw/n25.sh` |
| Tick readings with full op-amp models | all readings of .87 or more | `clipsw/after24.sh` (it lists the readings) |
| Port grid, relay bounces, quiet turns, supply sag, speaker servo load | on older versions, superseded | do them again on the final engine; the scripts stayed on the Mac |

Except for the first two and the hold, wait for the new values.

## What's in the pack
- `setup.sh`, this file.
- `work/clipsw/`: switch tools, tick maps (`eturn_*.npy`), ladder files. `fitL.py` fit, `bydeck.py` readings by deck, `eturn6.py` engine turn, `peak4.py` netlist turn, `lad.py` hold and new ladders, `openac.py`/`openlead.py` open contacts and wires.
- `work/harder/`: hard picks (`phm.py`; `FLIP=1` turns them over, and the output name must then contain "turn"). `work/noise/`: hiss.
- `hanwell-lm/`: transistor and LED models, the loudness code, the test suite (`tools/amp_sanity.py`).
- `patches/`: `eng1` (what `lad.py make` starts from) and `land9` (see above), `land21` (the circuit all present readings were made on). All three apply to the tip of `rc14-switch`.
- `results/`: tables and logs as text.

## Only on the owner's Mac
- About 70 GB of old renders and runs: too big, and they can be made again.
- Built engines: the setup script builds its own.
- The lossless originals of the recordings and other takes: private.
- Reference amp captures: licensed, not ours to pass on.
- Manufacturer datasheets: not ours to pass on.
- About 25 older versions of the circuit: superseded.
- Scripts for the port grid, relay bounces and quiet turns: they depend on those older versions.
- The full diary of rulings and dead ends (`STATE.md`): long, with private paths. What still matters is in this file.
