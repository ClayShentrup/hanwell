# hanwell

![Hanwell](docs/screenshot.png)

A guitar amplifier built as a solid-state circuit, JFET gain stages and a class AB power amp, and simulated part by part. It is one amp with one sound, not a box of channels: the gain knob runs continuously from a clean that sings, through crunch, to full saturation, and Clip, Sag, the tone stack, Feedback and Master shape that one voice. An echo and a plate sit in its effects loop.

**[Play it in your browser](https://clayshentrup.github.io/hanwell/#play)** · **[Listen to samples](https://clayshentrup.github.io/hanwell/#samples)** · **[Download for Mac or Windows](https://github.com/ClayShentrup/hanwell/releases/latest)**: `Hanwell.pkg` (Mac) or `Hanwell-Setup.exe` (Windows). VST3, AU, CLAP and a standalone app.

Or with [Homebrew](https://brew.sh) on a Mac:

```
brew tap clayshentrup/tap
brew trust clayshentrup/tap
brew install --cask hanwell
```

The installer package asks for your Mac password, since it puts the plug-ins in the system-wide plug-in folders.

## The circuit

Every part is in [`hardware/`](hardware/), with the reasoning, the SPICE netlist and a parts list. The plug-in simulates that netlist, and the test suite holds it to ngspice's small-signal response within 0.5 dB.

| Stage | What it is |
|---|---|
| Input | 820k into 120k (940k input impedance), then a J201 (39k drain, 1.2k source bypassed by 1.5 µF) |
| Gain | 100k log, after a buffer, 220 nF and 16k ‖ 15 nF, with a 10 nF cap across its upper part (**Bright**) |
| Breakup | a J201 with an unbypassed 4.7k source, biased so it clips early |
| Clip | a character knob: Gain sets how much distortion, Clip sets what kind. Between the Gain pot and the breakup stage, an op-amp drive into five strings of a red LED and 1N4007s (two diodes one way, one the other, so the clipping is asymmetric), then the drive's own feedback network upside down, which undoes it. Two digital pots set both from the **Clip** and Gain knobs, so the LEDs' clipping level runs from above your hardest picking (Clip 0) down to where the JFET stages start to squash (Clip 10), while the drive into those stages comes down to match. Turning it up keeps the amount of distortion and the loudness and moves the clipping from the JFETs' soft squash to the LEDs' hard, asymmetric edge; at clean settings there is little to move, so it is subtle there |
| Driver | a J201 (100k / 2.2k), DC-coupled to a J201 source follower |
| Tone stack | a 2203's, impedance-scaled: 4.7 nF, 25k linear treble, 3.3k slope, 220 nF / 220 nF, 100k bass, 2.5k middle; the 100k log **Master** after it. Bass and Middle have pot laws tuned so every quarter of the knob is heard (Middle's numbers moved in 1.3: 1.2's 5 / 6 / 7 / 8 are 7.4 / 8.1 / 8.6 / 9.1 now) |
| Phase inverter | a J201 differential pair with a self-biased tail; the speaker feedback arrives at its second gate |
| Power stage | two J201s in antiphase whose compression and cutoff follow a push-pull pair worked hard, coupled through 5.6 nF and 750k so their gates block when driven, then an LM3886 per speaker. Mixed voltage/current feedback gives it about nine times the speaker's impedance at its output, so the speaker's own impedance curve shapes the sound |
| Sag | the LM3886s' rails reach them through servoed MOSFETs that drop each rail by its load current times up to 3.5 Ω (**Sag**, 10k linear), as a valve rectifier and transformer do: the amp breaks up earlier when you dig in and steady playing browns out by up to about 6 dB. At 0 a relay shorts them |
| Feedback | from the speaker through 62k into a node with **Presence** (100 nF and a 50k reverse-log pot, a 2203's presence scaled) and a step network, then the 100k **Feedback** pot sets how much returns: up to about 13 dB at 1 kHz, a little more than a 2203's 10. At 0 the speaker's impedance peak blooms; turned up, the amp tightens and barks, and Presence opens the top end (about 6 dB of change at Feedback 10, 3 dB at 5). A 10 Ω + 470 nF Zobel on each output keeps the loop stable far above audio |
| Speaker | a 4x12's voice coil in circuit, then the cabinet and mic, fitted with the tone controls at noon to captures of classic British amps playing the same guitar |
| Echo, Reverb | in the effects loop after the Master: a tape-style echo (60 ms to 1 s, filtered repeats, a little wow) and a plate. With either up, a relay switches the loop in: the Master drives a send buffer (the same load the phase inverter is), and each of the DSP's two returns drives its own phase inverter and power stage through 22k and 220 nF. Each is one knob that raises level and length together |

Each JFET stage was translated from a classic valve stage by matching transfer curves in SPICE, to within 0.3–1.8%. Every pot is 100k or less, so production units could take digital pots for preset recall. The amp runs at 8x oversampling and is one header, [`source/dsp/Hanwell.h`](source/dsp/Hanwell.h), built on [`JFETKit.h`](source/dsp/JFETKit.h) with its part values in [`HanwellCircuit.h`](source/dsp/HanwellCircuit.h), which [`hardware/design.py`](hardware/design.py) generates.

## Play it in your browser

**[clayshentrup.github.io/hanwell/#play](https://clayshentrup.github.io/hanwell/#play)**, right on the main page: the amp itself, not a recording of it. The engine ([`source/dsp`](source/dsp)) is compiled to WebAssembly unchanged and runs in an AudioWorklet, so the knobs (names, ranges, defaults and tapers as in the plug-in, plus its presets) change the sound live. The input is either a dry guitar recording from the picker or your own guitar through an audio interface: pick "Your guitar (audio input)" and the page asks for the input, then offers the device, the channel, an input trim and a meter. Echo cancellation, noise suppression and automatic gain are off; use headphones. The page shows the latency the browser reports. Bypass plays the dry signal, and the knob settings live in the address, so a setting can be shared as a link.

- **Calibration.** Hanwell reads full scale as 1.6 V at the guitar jack, as the plug-in does by default. Set the input trim so your hardest playing peaks near -6 dBFS on the input meter; the recordings peak between -4 and -10.
- **Build.** `tools/build_web.sh` compiles [`web/hanwell_web.cpp`](web/hanwell_web.cpp) (the C API: `amp_create(sampleRate)`, `amp_set_param(amp, id, value)`, `amp_process(amp, in, outL, outR, n)`) with Emscripten at -O3, no fast-math, into `docs/play/hanwell.wasm`, and records a hash of the sources in `docs/play/build.json`.
- **Buffered playback.** A device too slow to run the amp in real time (a phone, say) plays the recordings from a buffer instead. The same engine runs in a Web Worker ([`render.js`](docs/play/player/render.js), [`render-worker.js`](docs/play/player/render-worker.js)) up to 3 s ahead of the playhead, in 0.125 s chunks, and keeps the engine's whole state at each chunk's start. When a knob moves, it goes back to the first chunk start past the playhead (plus the time a chunk takes to render), restores the state kept there and renders on with the new setting. That is exactly what the engine playing live does when the knob moves at that sample, so the sound is identical, with no crossfade or pre-roll; a knob change is heard about 0.2-0.3 s later. Playback starts with 0.75 s buffered, and if the buffer runs dry it waits rather than skipping. The page chooses by itself: real time, unless a full second of playing measures above 85% load (or two above 60%), which is then remembered on that device; Playback in the Monitor panel overrides it. The live input always runs in real time, and the page says plainly when the device can't keep up.
- **The audio thread.** `node tools/worklet_test.mjs` runs the player's AudioWorklet ([`docs/play/player/worklet.js`](docs/play/player/worklet.js)) in Node with the real engine and a simulated clock, at 30%, 70% and 95% load, with a fine clock and a 1 ms one (Firefox's audio thread can be that coarse), and fails if a knob change takes longer than 100 ms to reach the engine. It also holds buffered playback to real time sample for sample (at default settings and with echo, reverb and Master 8, with and without a knob change mid-play), and simulates renderers at 70%, 95% and 130% of real time: no underruns below 100% and a knob change heard within 0.5 s, and at 130% playback waits for the buffer instead of skipping. CI runs it. The page warns when the load stays above 85%.
- **Parity.** `node tools/web_parity.mjs --in guitar.wav` renders seven settings ([`web/parity.json`](web/parity.json)) through the WebAssembly engine and through `hanwell_cli` and fails if any sample differs by more than -100 dB relative to the output's peak. The two agree to float rounding: about -143 dB relative to the peak, or -117 dB with echo, reverb and everything else at 10 (WebAssembly has no fused multiply-add; against the same renderer built without it, -142 dB at every setting, which CI holds to -135 dB). CI runs it, and checks that the committed engine was built from the current sources, on every build.
- **Recordings.** [`docs/play/recordings/recordings.json`](docs/play/recordings/recordings.json) lists them. Each is mono Opus at 192 kbps, encoded from the WAV, with a WebM copy of the same stream for Safari. To add one, add the two files and an entry.
- **Template.** Everything amp-specific is in [`docs/play/amp.js`](docs/play/amp.js) (knobs, layout, presets, wordmark, colours) and `web/hanwell_web.cpp`. The player in [`docs/play/player/`](docs/play/player) is shared and amp-agnostic, and its styles are scoped to its own root, so it embeds in any page: link `play/player/player.css`, add an empty element, and call `mountPlayer(element, amp, { base: 'play/', lazy: true, anchor: 'play' })` from `play/player/player.js` (see the end of [`docs/index.html`](docs/index.html)). With `lazy`, the engine and the recordings download only when the page calls `warm()` (here, once the player scrolls into view) or on the first Play; with `anchor`, the knob settings live in the address as `#play&gain=6&...`. The old `/play/` address redirects there with its settings.

## Samples

**[Listen in your browser](https://clayshentrup.github.io/hanwell/#samples)**. One guitar part, the lead from Broken Ladder's *the puzzle remains* (a Gretsch Duo Jet, recorded straight in), through Hanwell, each file named by its knobs. They sweep Clip from 0 to 10 at four gain settings (Master at 4, where the preamp is the sound) and Sag from 0 to 10 with the power section working. 19-21 cover the tone stack's range (dark, bright, mid-heavy lead). No compression after the amp: each file is level-matched to -18 LUFS with only a peak limiter, so the amp's own dynamics are what you hear; only 18 uses the echo and reverb. The Sag series (14-17) shares one gain, set by its Sag 0 file, so you hear Sag squeeze the level too; the offsets are in [`docs/samples/levels.json`](docs/samples/levels.json).

| | Knobs |
|---|---|
| | **Clean** |
| 01 | [gain 2, clip 0, bass 5, middle 6, treble 6, presence 5, master 4, sag 3, feedback 0, bright](docs/samples/01%20gain%202%2C%20clip%200%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%200%2C%20bright.opus) |
| | **Clip from 0 to 10 at gain 4** |
| 02 | [gain 4, clip 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/02%20gain%204%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 03 | [gain 4, clip 5, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/03%20gain%204%2C%20clip%205%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 04 | [gain 4, clip 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/04%20gain%204%2C%20clip%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Clip at gain 6** |
| 05 | [gain 6, clip 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/05%20gain%206%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 06 | [gain 6, clip 3, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/06%20gain%206%2C%20clip%203%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 07 | [gain 6, clip 6, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/07%20gain%206%2C%20clip%206%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 08 | [gain 6, clip 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/08%20gain%206%2C%20clip%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Clip at gain 8** |
| 09 | [gain 8, clip 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/09%20gain%208%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 10 | [gain 8, clip 5, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/10%20gain%208%2C%20clip%205%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 11 | [gain 8, clip 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/11%20gain%208%2C%20clip%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Clip at gain 10** |
| 12 | [gain 10, clip 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/12%20gain%2010%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 13 | [gain 10, clip 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/13%20gain%2010%2C%20clip%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Sag from 0 to 10, master 7** |
| 14 | [gain 6, clip 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 0, feedback 3](docs/samples/14%20gain%206%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%200%2C%20feedback%203.opus) |
| 15 | [gain 6, clip 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 4, feedback 3](docs/samples/15%20gain%206%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%204%2C%20feedback%203.opus) |
| 16 | [gain 6, clip 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 7, feedback 3](docs/samples/16%20gain%206%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%207%2C%20feedback%203.opus) |
| 17 | [gain 6, clip 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 10, feedback 3](docs/samples/17%20gain%206%2C%20clip%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%2010%2C%20feedback%203.opus) |
| | **With the echo and reverb** |
| 18 | [gain 7, clip 7, bass 5, middle 8, treble 6, presence 5, master 5, sag 5, feedback 5, echo 3 at 380 ms, reverb 3](docs/samples/18%20gain%207%2C%20clip%207%2C%20bass%205%2C%20middle%208%2C%20treble%206%2C%20presence%205%2C%20master%205%2C%20sag%205%2C%20feedback%205%2C%20echo%203%20at%20380%20ms%2C%20reverb%203.opus) |
| 19 | [gain 5, clip 0, bass 7, middle 4, treble 4, presence 3, master 5, sag 3, feedback 4](docs/samples/19%20gain%205%2C%20clip%200%2C%20bass%207%2C%20middle%204%2C%20treble%204%2C%20presence%203%2C%20master%205%2C%20sag%203%2C%20feedback%204.opus) |
| 20 | [gain 3, clip 0, bass 4, middle 5, treble 8, presence 7, master 4, sag 3, feedback 2, bright](docs/samples/20%20gain%203%2C%20clip%200%2C%20bass%204%2C%20middle%205%2C%20treble%208%2C%20presence%207%2C%20master%204%2C%20sag%203%2C%20feedback%202%2C%20bright.opus) |
| 21 | [gain 9, clip 4, bass 3, middle 9, treble 5, presence 6, master 6, sag 6, feedback 4](docs/samples/21%20gain%209%2C%20clip%204%2C%20bass%203%2C%20middle%209%2C%20treble%205%2C%20presence%206%2C%20master%206%2C%20sag%206%2C%20feedback%204.opus) |

## The knobs

- **Gain**: One continuous sweep from a singing clean through crunch to full saturation. A 100k log pot between the first J201 stage and a second one biased to clip early.
- **Clip**: What kind of distortion, while Gain sets how much. At 0 the JFET stages do all the squashing, soft and round; turned up, the same amount of distortion moves to red LEDs, a hard, asymmetric edge (one side clips harder), at the same loudness. An op-amp drive into red LED + 1N4007 strings between the Gain pot and the breakup stage, then the drive's own feedback network upside down, which undoes it; two digital pots, set from Clip and Gain together, move the LEDs' clipping level from above your hardest picking (0) down to where the JFET stages begin to squash (10), and bring the drive into those stages down to match. Subtle at clean settings, where there is little distortion to move. 0 switches the stage out. The diode-clipping idea comes from Marshall's JCM800 2205/2210 split-channel heads (1982) and the Silver Jubilee 2555 (1987), which used LEDs.
- **Bass**: The low end, shaped after the distortion so it never muddies the gain. The tone stack's 100k pot with its 220 nF cap, on a log law tuned so every quarter of the knob counts.
- **Middle**: Pull it back for a scooped rhythm, push it for a voice that cuts. The tone stack's 2.5k pot, on a 10:1 log law (its numbers moved in 1.3: 1.2's 5, 6, 7 and 8 are 7.4, 8.1, 8.6 and 9.1 now).
- **Treble**: The top end of the tone stack: a 25k pot with a 4.7 nF cap. Bass, Middle and Treble lean on each other, as in any passive stack.
- **Presence**: Opens up the top end by taking treble out of the speaker feedback: 100 nF and a 50k reverse-log pot on the feedback node, a 2203's presence scaled. It acts through the feedback: strongest with Feedback high (about 6 dB of change at 10), gentler at the default 5, nothing to act on at 0.
- **Master**: How hard the power section works: push it for power-amp compression and sag. A 100k log pot after the tone stack, driving the JFET phase inverter, the power-character JFETs and the LM3886.
- **Sag**: From a stiff supply at 0 to a soft, valve-rectifier supply at 10: the power section breaks up earlier when you dig in, soft picking gets dirtier, the amp feels spongier, and notes hang on longer, and steady playing browns out by about 3 dB at 5 and 6 dB at 10, with no swell. Strongest with Master up. The LM3886s' rails reach them through servoed MOSFETs that drop each rail by its load current times up to 3.5 ohm (the pot's 10k linear sense gain), with a 2 ms droop and 0.1 s recovery; at 0 a relay shorts them and the supply is the plain reservoir.
- **Feedback**: At 0 the power stage blooms and chimes and the speaker's impedance peak shows; turned up, the amp tightens and barks. A 100k pot sets how much of the speaker signal, through 62k, returns to the phase inverter's second gate: up to about 13 dB of feedback.
- **Bright**: Sparkle at low gain that fades out as the gain comes up. A switch putting a 10 nF cap across the top of the gain pot.
- **Echo**: A tape-style echo with filtered repeats and a little wow; one knob raises level and repeats together. DSP in the effects loop, after the Master.
- **Time**: The echo's delay, from a 60 ms slapback to one second.
- **Reverb**: A plate; one knob raises level and length together. DSP after the echo in the effects loop; with either effect up, each speaker gets its own power stage, for stereo.
- **Output**: The final level in decibels, after the cabinet and mic. It doesn't change the tone.

Hover over any control in the plug-in for the same notes. Presets: Hanwell, Clean blooming, Edge of breakup, Crunch, Singing lead, Full gain.

## Build it yourself

```
git clone --recursive https://github.com/ClayShentrup/hanwell
cd hanwell
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --target Hanwell_All Hanwell_CLAP
```

`tools/hanwell_cli` renders a WAV through the amp offline (`hanwell_cli in.wav out.wav gain=6 clip=3 ...`); `key@seconds=value` moves a knob during the render, at the start of the 64-sample block holding that time, as a host does (`presence@1.5=10`); `--probe` prints distortion and compression at six input levels; `--presets` prints the factory presets as JSON.

**Tests.** `ctest --test-dir build -C Release` (or `build/hanwell_tests`) runs [`tests/hanwell_tests.cpp`](tests/hanwell_tests.cpp) on every CI build: golden input/output pairs (short plucked-string signals whose output must match [`tests/golden`](tests/golden) to -100 dB, so any change to the sound fails), a sensitivity check that every solver converges (a 1 ppm input change must move the output by no more than -95 dB), steady high notes that must stay free of subharmonics and inside an aliasing budget, the plug-in's speaker response against ngspice's for the whole circuit (stored in `tests/golden/spice_ac.txt`, within 0.5 dB), the LED, junction and JFET equations and the Clip drive stage checked against their exact solutions, Sag's supply (the plain reservoir at 0; at 10 the rails droop within 20 ms under a hard chord and are back 1 s after the playing stops), a knob move (and a Clip move) that must not click, Clip and Gain moves that must cost less than 16 samples of processing (no table is rebuilt on the audio thread), extreme settings that must stay finite and fall silent, and the effects loop: at master 10 and at gain, clip and master 10, with reverb 5 or 10, echo 10 or both, neither speaker's channel may drop out against the same setting without effects, and with the DSP passing the signal straight through the loop must match the loop out within 0.25 dB. When the sound is meant to change, `hanwell_tests --update` rewrites the goldens in the same commit.

**Sample files.** [`tools/check_samples.py`](tools/check_samples.py) checks every published sample on each CI build: Opus at 48 kHz in two channels (neither silent or flipped), within 1 LU of -18 LUFS, true peak at or below -1 dBTP, no quiet holes, and lengths that match. Run it on the live page too: `python3 tools/check_samples.py https://clayshentrup.github.io/hanwell/`.

**Sanity suite.** [`tools/amp_sanity.py`](tools/amp_sanity.py) runs the offline renderer through checks for the faults that make an amp sound broken rather than different: blocking (dropouts as a gain knob rises), level collapse, compression running backwards, hiss brought up into the playing, an amp that no longer cleans up when you pick softly, aliasing on the top notes, self-oscillation, DC and ringing tails at extreme settings, level jumps between knob steps, dead knobs, 44.1 / 48 / 96 kHz disagreeing, each output channel on its own with the effects in, against the same setting without them, and character knobs whose range is too small: Clip must add clearly more distortion and compression at Gain 4, 6, 8 and 10 without running backwards midway, and Sag at Gain 4, Master 8 must make soft picking clearly dirtier (already at 5) and cost between 0.5 and 6.5 dB of steady level without speeding up the tail; and no setting of Sag and Master may make a held note swell back (the speaker signal with the cab off may never rise more than 1 dB after the first 150 ms). It also throws 200 random knob moves at a ringing chord (a knob glides to a new setting over 30 ms, so none may click), renders and checks every factory preset, puts 300 random settings through the stability checks, and asks each tone knob to move the spectrum's shape by 3 dB across its travel. Every signal is synthetic, so CI runs it on each build: `python3 tools/amp_sanity.py tests/sanity/hanwell.json --cli build/hanwell_cli` (add `--quick` for the short version). Limits are at the top of the file; WARN lines are reported but don't fail the build.

## Credits

Circuits studied: the published JTM45, 1959 Super Lead, JCM800 2203 and 2555 schematics collected at [drtube.com](https://www.drtube.com/schematics/marshall/) (Clip comes from the diode clipping of the JCM800 2205/2210 and the 2555). Valve models used as translation targets: [Norman Koren](https://www.normankoren.com/Audio/Tubemodspice_article.html). JFET model: onsemi's J201. Wordmark set in [Michroma](https://github.com/googlefonts/Michroma-font) (SIL Open Font License, [resources/OFL-Michroma.txt](resources/OFL-Michroma.txt)). Built with [JUCE](https://juce.com) and [clap-juce-extensions](https://github.com/free-audio/clap-juce-extensions).

The amps and makers named in this README are trademarks of their owners, named only to describe the circuits studied. This project is not affiliated with any of them.

Licensed under the [GNU AGPL v3](LICENSE).
