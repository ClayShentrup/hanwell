# hanwell

![Hanwell](docs/screenshot.png)

A 50-watt EL34 guitar amplifier in the Marshall line, built as a circuit and simulated part by part. One gain knob runs from a clean that sings like a no-feedback British combo, through Plexi and Page, an Astoria turned up, and on into Friedman saturation and past it.

Named for Hanwell, in west London, where Jim Marshall opened his shop at 76 Uxbridge Road in 1960.

**[Listen in your browser](https://clayshentrup.github.io/hanwell/#samples)** · **[Download for Mac or Windows](https://github.com/ClayShentrup/hanwell/releases/latest)**: `Hanwell.pkg` (Mac) or `Hanwell-Setup.exe` (Windows). VST3, AU, CLAP and a standalone app.

## The circuit

| Stage | What it is |
|---|---|
| Input | 12AX7, 100k plate, 2.7k cathode bypassed with 0.68 µF (Tight: 47 nF) |
| Gain | 1M log after a .022 µF cap and 470k ‖ 470 pF, with a 1 nF bright cap across its top (Bright) |
| Cold clipper | 12AX7, 100k plate, 10k cathode unbypassed: the JCM800 2203's second stage |
| Interstage | .022 µF, 470k ‖ 470 pF, 470k to ground. The **Jubilee** clipper hangs here: a red LED with two 1N4007s one way and one the other, as in the 1987 Silver Jubilee, behind a 470k control |
| Saturation (switch) | an extra 12AX7 stage (100k, 1.5k ‖ .47 µF) into back-to-back 5.1 V Zeners through 100k, the clipping Friedman put in the Pink Taco V2 |
| Driver | 12AX7, 100k plate, 820 Ω unbypassed, DC-coupled to a cathode follower (100k) |
| Tone stack | Marshall: 470 pF, 250k treble, 33k slope, .022 µF / .022 µF, 1M bass, 25k middle |
| Master | 1M log into a long-tailed-pair phase inverter (82k / 100k, 470 Ω + 10k) |
| Power | two EL34s, −44 V fixed bias, 3.4k primary, about 475 V; **Sag** adds supply resistance (stiff silicon at 0, softer than a valve rectifier at 10) |
| Feedback | from the 8 Ω tap to the phase inverter, 150k at full; **Presence** (5k + 0.1 µF) lets the top end out of it. At **Feedback** 0 the EL34s drive the speaker through their own plate resistance, so its impedance peak blooms like a no-feedback combo |
| Speaker | a 4x12 with Greenback-type speakers: voice-coil impedance in circuit, then the cabinet and mic fitted to captures of a JTM45, a Plexi and a Friedman BE-100 (0.9 dB rms) |

Every 12AX7 is solved from Norman Koren's model and every EL34 from Koren's pentode model, with grid conduction, bias shift and blocking at the coupling capacitors. The engine runs at 8x oversampling and is one header, [`source/dsp/Hanwell.h`](source/dsp/Hanwell.h).

The distortion and compression at each gain setting were measured against captures of real amps playing the same guitar: an AC30 for the clean, a JTM45, a Plexi, an Astoria-style combo, a Friedman BE-100 and a Dual Rectifier. Hanwell covers all of them, from 0.2% distortion at Gain 1 to full saturation.

## Samples

One guitar part, the lead from Broken Ladder's *the puzzle remains* (a Gretsch Duo Jet, recorded straight in), through Hanwell at ten settings. Light compression after the amp (under 1 dB) and level matching, nothing else.

| | Setting | Knobs |
|---|---|---|
| 01 | [Singing clean](docs/samples/01%20Singing%20clean%20-%20gain%201.5%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20feedback%200%2C%20sag%203%2C%20master%206%2C%20bright.mp3) | gain 1.5, bass 5, middle 6, treble 6, presence 5, feedback 0, sag 3, master 6, bright |
| 02 | [Tight clean](docs/samples/02%20Tight%20clean%20-%20gain%201.5%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%205%2C%20feedback%2010%2C%20sag%201%2C%20master%206%2C%20bright.mp3) | gain 1.5, bass 5, middle 6, treble 6, presence 5, feedback 10, sag 1, master 6, bright |
| 03 | [Page](docs/samples/03%20Page%20-%20gain%205%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%206%2C%20feedback%203%2C%20sag%204%2C%20master%207.mp3) | gain 5, bass 5, middle 7, treble 6, presence 6, feedback 3, sag 4, master 7 |
| 04 | [Plexi](docs/samples/04%20Plexi%20-%20gain%206%2C%20bass%204%2C%20middle%206%2C%20treble%207%2C%20presence%206%2C%20feedback%205%2C%20sag%203%2C%20master%206%2C%20bright.mp3) | gain 6, bass 4, middle 6, treble 7, presence 6, feedback 5, sag 3, master 6, bright |
| 05 | [Astoria](docs/samples/05%20Astoria%20-%20gain%206.5%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20feedback%204%2C%20sag%203%2C%20jubilee%203%2C%20master%207.mp3) | gain 6.5, bass 5, middle 7, treble 6, presence 5, feedback 4, sag 3, jubilee 3, master 7 |
| 06 | [Astoria cranked](docs/samples/06%20Astoria%20cranked%20-%20gain%208%2C%20bass%205%2C%20middle%207%2C%20treble%206%2C%20presence%205%2C%20feedback%203%2C%20sag%206%2C%20master%208.mp3) | gain 8, bass 5, middle 7, treble 6, presence 5, feedback 3, sag 6, master 8 |
| 07 | [Jubilee lead](docs/samples/07%20Jubilee%20lead%20-%20gain%207%2C%20bass%205%2C%20middle%208%2C%20treble%206%2C%20presence%206%2C%20feedback%205%2C%20sag%203%2C%20jubilee%208%2C%20master%206.mp3) | gain 7, bass 5, middle 8, treble 6, presence 6, feedback 5, sag 3, jubilee 8, master 6 |
| 08 | [Friedman](docs/samples/08%20Friedman%20-%20gain%207%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%206%2C%20feedback%206%2C%20sag%202%2C%20master%206%2C%20tight.mp3) | gain 7, bass 5, middle 6, treble 6, presence 6, feedback 6, sag 2, master 6, tight |
| 09 | [Friedman, saturation](docs/samples/09%20Friedman%2C%20saturation%20-%20gain%206%2C%20bass%205%2C%20middle%206%2C%20treble%206%2C%20presence%206%2C%20feedback%206%2C%20sag%202%2C%20master%206%2C%20tight%2C%20saturation.mp3) | gain 6, bass 5, middle 6, treble 6, presence 6, feedback 6, sag 2, master 6, tight, saturation |
| 10 | [Soundgarden](docs/samples/10%20Soundgarden%20-%20gain%209%2C%20bass%206%2C%20middle%204%2C%20treble%206%2C%20presence%206%2C%20feedback%206%2C%20sag%202%2C%20master%206%2C%20tight%2C%20saturation.mp3) | gain 9, bass 6, middle 4, treble 6, presence 6, feedback 6, sag 2, master 6, tight, saturation |

## The controls

**Gain, Bass, Middle, Treble, Presence, Feedback, Sag, Jubilee, Master, Output**, and three switches: **Bright, Tight, Saturation**. Hover over any control for what it does. Seven presets: Hanwell, Singing Clean, Page, Plexi, Astoria, Friedman, Soundgarden.

## Build it yourself

```
git clone --recursive https://github.com/ClayShentrup/hanwell
cd hanwell
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --target Hanwell_All Hanwell_CLAP
```

`tools/hanwell_cli` renders a WAV through the amp offline (`hanwell_cli in.wav out.wav gain=6 jubilee=3 ...`); `--probe` prints distortion and compression at six input levels.

## Credits

Circuit references: the Marshall JTM45, 1959 Super Lead, JCM800 2203 and 2555 Silver Jubilee schematics collected at [drtube.com](https://www.drtube.com/schematics/marshall/); Friedman's Zener saturation as described by builders of the Pink Taco V2 ([diy-fever](https://diy-fever.com/amps/hairy-pink-taco-v2/)). Tube models: [Norman Koren](https://www.normankoren.com/Audio/Tubemodspice_article.html). Wordmark set in [Michroma](https://github.com/googlefonts/Michroma-font) (SIL Open Font License, [resources/OFL-Michroma.txt](resources/OFL-Michroma.txt)). Built with [JUCE](https://juce.com) and [clap-juce-extensions](https://github.com/free-audio/clap-juce-extensions).

Marshall, Friedman, Pink Taco, Mesa/Boogie, Dual Rectifier, Vox and AC30 are trademarks of their owners, named only to describe the circuits and amps measured. This project is not affiliated with any of them.

Licensed under the [GNU AGPL v3](LICENSE).
