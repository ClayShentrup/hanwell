# hanwell

![Hanwell](docs/screenshot.png)

A 50-watt EL34 guitar amplifier in the Marshall line, built as a circuit and simulated part by part. It is one amp with one sound, not a box of channels: the gain knob runs continuously from a clean that sings, through crunch, to full saturation, and Sag, the Jubilee clipper, the tone stack, Feedback and Master shape that one voice. An echo and a plate follow the speaker.

Named for Hanwell, in west London, where Jim Marshall opened his shop at 76 Uxbridge Road in 1960.

**[Listen in your browser](https://clayshentrup.github.io/hanwell/#samples)** · **[Download for Mac or Windows](https://github.com/ClayShentrup/hanwell/releases/latest)**: `Hanwell.pkg` (Mac) or `Hanwell-Setup.exe` (Windows). VST3, AU, CLAP and a standalone app.

Or with [Homebrew](https://brew.sh) on a Mac: `brew trust clayshentrup/tap`, then `brew install --cask clayshentrup/tap/hanwell`

## The circuit

| Stage | What it is |
|---|---|
| Input | 12AX7, 100k plate, 2.7k cathode bypassed with 0.68 µF |
| Gain | 1M log after a .022 µF cap and 470k ‖ 470 pF, with a 1 nF bright cap across its top (**Bright**) |
| Cold clipper | 12AX7, 100k plate, 10k cathode unbypassed, as in a JCM800 2203 |
| Jubilee clipper | right after the cold clipper: .022 µF and 47k into a red LED with two 1N4007s one way and one the other (as in the 1987 Silver Jubilee), behind the 470k **Jubilee** control, with 220 pF to ground |
| Interstage | 470k ‖ 470 pF into 150k to ground, as the 2555 pads its clipper, so the LEDs and not the next grid do the clipping |
| Driver | 12AX7, 100k plate, 820 Ω unbypassed, DC-coupled to a cathode follower (100k) |
| Tone stack | Marshall: 470 pF, 250k treble, 33k slope, .022 µF / .022 µF, 1M bass, 25k middle |
| Master | 1M log into a long-tailed-pair phase inverter (82k / 100k, 470 Ω + 10k) |
| Power | two EL34s, −44 V fixed bias, 3.4k primary, about 485 V. **Sag** puts 20 Ω to 1.2 kΩ in the supply; the phase inverter's and preamp's supplies hang off B+ through RC filters (about 80 ms and 160 ms), so a hard chord pulls the whole amp down a moment later and it swells back |
| Feedback | from the 8 Ω tap to the phase inverter, 150k at full; **Presence** (5k + 0.1 µF) lets the top end out of it. At **Feedback** 0 the EL34s drive the speaker through their own plate resistance, so its impedance peak blooms like a no-feedback British combo |
| Speaker | a 4x12: voice-coil impedance in circuit, then the cabinet and mic fitted, with the tone controls at noon, to captures of a 100 W Super Bass (Page's studio amp from *Led Zeppelin II* on) and a JCM800 2203 (Gossard's around *Ten*), 1.0 dB rms against their average |
| Echo, Reverb | after the speaker: a tape-style echo (60 ms to 1 s, filtered repeats, a little wow) and a plate. Each is one knob that raises level and length together |

Every 12AX7 is solved from Norman Koren's model and every EL34 from Koren's pentode model, with grid conduction, bias shift and blocking at the coupling capacitors. The amp runs at 8x oversampling and is one header, [`source/dsp/Hanwell.h`](source/dsp/Hanwell.h).

How much the gain knob distorts and compresses was measured against captures of real amps playing the same guitar, from a clean British combo through Plexi- and Astoria-style crunch to a cranked Friedman BE-100. Hanwell spans it with the one knob: under 0.5% distortion at Gain 1 and a cranked BE-100 at 10, with the Jubilee clipper adding more.

## Samples

**[Listen in your browser](https://clayshentrup.github.io/hanwell/#samples)**. One guitar part, the lead from Broken Ladder's *the puzzle remains* (a Gretsch Duo Jet, recorded straight in), through Hanwell, each file named by its knobs. They sweep the Jubilee clipper from 0 to 10 at four gain settings (Master at 4, where the preamp is the sound) and Sag from 0 to 10 with the power section working. Light compression after the amp and level matching, nothing else; only the last uses the echo and reverb. Level matching hides one thing Sag does: turned up, the amp also gets quieter.

| | Knobs |
|---|---|
| | **Clean** |
| 01 | [gain 2, jubilee 0, bass 5, middle 6, treble 6, presence 5, master 4, sag 3, feedback 0, bright](docs/samples/01%20gain%202%2C%20jubilee%200%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%200%2C%20bright.opus) |
| | **Jubilee from 0 to 10 at gain 4** |
| 02 | [gain 4, jubilee 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/02%20gain%204%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 03 | [gain 4, jubilee 5, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/03%20gain%204%2C%20jubilee%205%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 04 | [gain 4, jubilee 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/04%20gain%204%2C%20jubilee%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Jubilee at gain 6** |
| 05 | [gain 6, jubilee 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/05%20gain%206%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 06 | [gain 6, jubilee 3, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/06%20gain%206%2C%20jubilee%203%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 07 | [gain 6, jubilee 6, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/07%20gain%206%2C%20jubilee%206%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 08 | [gain 6, jubilee 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/08%20gain%206%2C%20jubilee%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Jubilee at gain 8** |
| 09 | [gain 8, jubilee 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/09%20gain%208%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 10 | [gain 8, jubilee 5, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/10%20gain%208%2C%20jubilee%205%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 11 | [gain 8, jubilee 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/11%20gain%208%2C%20jubilee%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Jubilee at gain 10** |
| 12 | [gain 10, jubilee 0, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/12%20gain%2010%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| 13 | [gain 10, jubilee 10, bass 5, middle 7, treble 6, presence 5, master 4, sag 3, feedback 4](docs/samples/13%20gain%2010%2C%20jubilee%2010%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%204%2C%20sag%203%2C%20feedback%204.opus) |
| | **Sag from 0 to 10, master 7** |
| 14 | [gain 6, jubilee 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 0, feedback 3](docs/samples/14%20gain%206%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%200%2C%20feedback%203.opus) |
| 15 | [gain 6, jubilee 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 4, feedback 3](docs/samples/15%20gain%206%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%204%2C%20feedback%203.opus) |
| 16 | [gain 6, jubilee 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 7, feedback 3](docs/samples/16%20gain%206%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%207%2C%20feedback%203.opus) |
| 17 | [gain 6, jubilee 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 10, feedback 3](docs/samples/17%20gain%206%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%2010%2C%20feedback%203.opus) |
| | **With the echo and reverb** |
| 18 | [gain 7, jubilee 7, bass 5, middle 8, treble 6, presence 5, master 5, sag 5, feedback 5, echo 3 at 380 ms, reverb 3](docs/samples/18%20gain%207%2C%20jubilee%207%2C%20bass%205%2C%20middle%208%2C%20treble%206%2C%20presence%205%2C%20master%205%2C%20sag%205%2C%20feedback%205%2C%20echo%203%20at%20380%20ms%2C%20reverb%203.opus) |

## The controls

**Gain, Jubilee** · **Bass, Middle, Treble, Presence** · **Master, Sag, Feedback** · **Echo, Time, Reverb** · **Output**, and one switch, **Bright**. Hover over any control for what it does. Presets: Hanwell, Clean blooming, Edge of breakup, Crunch, Singing lead, Full gain.

## Build it yourself

```
git clone --recursive https://github.com/ClayShentrup/hanwell
cd hanwell
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --target Hanwell_All Hanwell_CLAP
```

`tools/hanwell_cli` renders a WAV through the amp offline (`hanwell_cli in.wav out.wav gain=6 jubilee=3 ...`); `--probe` prints distortion and compression at six input levels.

**Tests.** `ctest --test-dir build -C Release` (or `build/hanwell_tests`) runs [`tests/hanwell_tests.cpp`](tests/hanwell_tests.cpp) on every CI build: golden input/output pairs (short plucked-string signals whose output must match [`tests/golden`](tests/golden) to -100 dB, so any change to the sound fails), a sensitivity check that every solver converges (a 1 ppm input change must move the output by no more than -95 dB), steady high notes that must stay free of subharmonics and inside an aliasing budget, the diode, grid and tube equations checked against their exact solutions, a knob move that must not click, and extreme settings that must stay finite and fall silent. When the sound is meant to change, `hanwell_tests --update` rewrites the goldens in the same commit.

## Credits

Circuit references: the Marshall JTM45, 1959 Super Lead, JCM800 2203 and 2555 Silver Jubilee schematics collected at [drtube.com](https://www.drtube.com/schematics/marshall/). Tube models: [Norman Koren](https://www.normankoren.com/Audio/Tubemodspice_article.html). Wordmark set in [Michroma](https://github.com/googlefonts/Michroma-font) (SIL Open Font License, [resources/OFL-Michroma.txt](resources/OFL-Michroma.txt)). Built with [JUCE](https://juce.com) and [clap-juce-extensions](https://github.com/free-audio/clap-juce-extensions).

Marshall, JCM800, Silver Jubilee and Friedman are trademarks of their owners, named only to describe the circuits studied and the amps measured. This project is not affiliated with any of them.

Licensed under the [GNU AGPL v3](LICENSE).
