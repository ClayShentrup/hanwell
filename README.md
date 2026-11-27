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
| Power | two EL34s, −44 V fixed bias, 3.4k primary, about 475 V; **Sag** adds supply resistance (stiff silicon at 0, softer than a valve rectifier at 10) |
| Feedback | from the 8 Ω tap to the phase inverter, 150k at full; **Presence** (5k + 0.1 µF) lets the top end out of it. At **Feedback** 0 the EL34s drive the speaker through their own plate resistance, so its impedance peak blooms like a no-feedback British combo |
| Speaker | a 4x12 with Greenback-type speakers: voice-coil impedance in circuit, then the cabinet and mic fitted to captures of real Marshall-family amps (0.9 dB rms) |
| Echo, Reverb | after the speaker: a tape-style echo (60 ms to 1 s, filtered repeats, a little wow) and a plate. Each is one knob that raises level and length together |

Every 12AX7 is solved from Norman Koren's model and every EL34 from Koren's pentode model, with grid conduction, bias shift and blocking at the coupling capacitors. The amp runs at 8x oversampling and is one header, [`source/dsp/Hanwell.h`](source/dsp/Hanwell.h).

How much the gain knob distorts and compresses was measured against captures of real amps playing the same guitar, from a clean British combo through Plexi- and Astoria-style crunch to a cranked Friedman BE-100. Hanwell spans it with the one knob: under 0.5% distortion at Gain 1 and a cranked BE-100 at 10, with the Jubilee clipper adding more.

## Samples

One guitar part, the lead from Broken Ladder's *the puzzle remains* (a Gretsch Duo Jet, recorded straight in), through Hanwell at ten settings, each named by its knobs. Light compression after the amp (under 1 dB) and level matching, nothing else; only the last one uses the echo and reverb.

| | Knobs |
|---|---|
| 01 | [gain 1.5, jubilee 0, bass 5, middle 6, treble 6, presence 5, master 6, sag 3, feedback 0, bright](docs/samples/01%20gain%201.5%2C%20jubilee%200%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20master%206%2C%20sag%203%2C%20feedback%200%2C%20bright.mp3) |
| 02 | [gain 1.5, jubilee 0, bass 5, middle 6, treble 6, presence 5, master 6, sag 1, feedback 10, bright](docs/samples/02%20gain%201.5%2C%20jubilee%200%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20master%206%2C%20sag%201%2C%20feedback%2010%2C%20bright.mp3) |
| 03 | [gain 3, jubilee 0, bass 5, middle 7, treble 6, presence 6, master 7, sag 4, feedback 3](docs/samples/03%20gain%203%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20master%207%2C%20sag%204%2C%20feedback%203.mp3) |
| 04 | [gain 4.5, jubilee 0, bass 5, middle 6, treble 6, presence 5, master 6, sag 3, feedback 4](docs/samples/04%20gain%204.5%2C%20jubilee%200%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20master%206%2C%20sag%203%2C%20feedback%204.mp3) |
| 05 | [gain 6, jubilee 0, bass 4, middle 6, treble 7, presence 6, master 6, sag 3, feedback 5](docs/samples/05%20gain%206%2C%20jubilee%200%2C%20bass%204%2C%20middle%206%2C%20treble%207%2C%20presence%206%2C%20master%206%2C%20sag%203%2C%20feedback%205.mp3) |
| 06 | [gain 6, jubilee 6, bass 5, middle 8, treble 6, presence 6, master 6, sag 3, feedback 5](docs/samples/06%20gain%206%2C%20jubilee%206%2C%20bass%205%2C%20middle%208%2C%20treble%206%2C%20presence%206%2C%20master%206%2C%20sag%203%2C%20feedback%205.mp3) |
| 07 | [gain 7.5, jubilee 0, bass 5, middle 7, treble 6, presence 5, master 8, sag 6, feedback 3](docs/samples/07%20gain%207.5%2C%20jubilee%200%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%208%2C%20sag%206%2C%20feedback%203.mp3) |
| 08 | [gain 8.5, jubilee 0, bass 6, middle 5, treble 6, presence 6, master 6, sag 2, feedback 6](docs/samples/08%20gain%208.5%2C%20jubilee%200%2C%20bass%206%2C%20middle%205%2C%20treble%206%2C%20presence%206%2C%20master%206%2C%20sag%202%2C%20feedback%206.mp3) |
| 09 | [gain 10, jubilee 0, bass 6, middle 4, treble 6, presence 6, master 6, sag 2, feedback 6](docs/samples/09%20gain%2010%2C%20jubilee%200%2C%20bass%206%2C%20middle%204%2C%20treble%206%2C%20presence%206%2C%20master%206%2C%20sag%202%2C%20feedback%206.mp3) |
| 10 | [gain 6.5, jubilee 4, bass 5, middle 7, treble 6, presence 5, master 6, sag 3, feedback 5, echo 3 at 380 ms, reverb 3](docs/samples/10%20gain%206.5%2C%20jubilee%204%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20master%206%2C%20sag%203%2C%20feedback%205%2C%20echo%203%20at%20380%20ms%2C%20reverb%203.mp3) |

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

## Credits

Circuit references: the Marshall JTM45, 1959 Super Lead, JCM800 2203 and 2555 Silver Jubilee schematics collected at [drtube.com](https://www.drtube.com/schematics/marshall/). Tube models: [Norman Koren](https://www.normankoren.com/Audio/Tubemodspice_article.html). Wordmark set in [Michroma](https://github.com/googlefonts/Michroma-font) (SIL Open Font License, [resources/OFL-Michroma.txt](resources/OFL-Michroma.txt)). Built with [JUCE](https://juce.com) and [clap-juce-extensions](https://github.com/free-audio/clap-juce-extensions).

Marshall, JCM800, Silver Jubilee and Friedman are trademarks of their owners, named only to describe the circuits studied and the amps measured. This project is not affiliated with any of them.

Licensed under the [GNU AGPL v3](LICENSE).
