// SPDX-License-Identifier: AGPL-3.0-or-later
// the factory presets, shared by the plug-in and the command-line renderer; keys are the
// plug-in's parameter IDs ("jubilee" is the Clip knob). Each one cleans up with softer picking (tools/amp_sanity.py presets:
// at least 3 dB less distortion from hard to soft); in 1.3 Singing lead went from Gain 7 to 5 and Full gain from 9.5 / Master 6
// to 9 / 5 for it; in 1.3 Gain and Master moved to a smooth audio taper, and the presets' numbers moved with them so they keep their
// sound (1.2's 1.5 / 3.5 / 4 / 4.5 / 6 / 9 are 2.8 / 4.3 / 4.5 / 4.8 / 5.9 / 9.2); so did Bass (4.2 / 6.5 -> 4.5 / 6.8), Feedback
// (3 / 5 / 6 -> 3.5 / 5.4 / 6.4) and Presence (5 / 6 -> 4.7 / 5.6) with their new laws; 1.3's tapers and Sag law renumber Bass, Middle,
// Presence, Feedback and Sag again (the same physical settings: Presence 4.7 / 5.6 -> 5.5 / 7.6 on TAPER_PRES 2.5 / 4.5 / 5.5)
// 1.3 (decision): the presets that peak over -1 dBFS on the suite's DI carry their own Output trim (on the new gain map:
// Hanwell -2.9, Clean, blooming -2.1, Edge of breakup -2.6, Crunch -2.8, Singing lead -3.1, Full gain -2.7 dB), so kOut and the
// defaults keep 1.2.0's level
// 1.3, the new gain map (decision, 2026-11-29: presets re-picked to their names, not translated): Clean,
// blooming at Gain 1, Edge of breakup 3, Crunch 5.5, Singing lead 7, Full gain 9.5; Hanwell, the signature, a Page-style British
// crunch at Gain 6 and Master 5
// 1.3 (2026-11-29, the new Presence / Middle / Feedback / Sag / Master laws): every preset renumbered to the same physical setting
// (Presence 5.5 / 7.6 -> 4.7 / 6.0, Feedback 2.2 / 4.8 / 6.5 -> 3.4 / 5.6 / 6.6, Sag 0.7 / 1.1 / 1.4 -> 0.5 / 0.7 / 0.9, Master 4.5 / 4.8 /
// 5 / 5.9 -> 3.9 / 4.1 / 4.3 / 5.1, Middle 6.7 -> 6.8, Treble 6 / 7 -> 7.5 / 8.1); Gain keeps the brief's numbers (the presets were picked by name on the Gain map)
// 1.4 (2026-12-09, TAPER_PRES 3.0 / 4.826 / 6.75): Presence renumbered to the same pot position, 4.6 -> 4.8 (exact) and 6 -> 6.1
// (6.136 exactly; the plug-in's knobs step 0.1, so these four presets' presence moves by at most 0.023 dB in any third octave)
// 1.4 (2026-12-10, the owner: no digital pots): the knobs are plain pots (hardware/design.py, the pots block); every preset renumbered to
// the same pot positions (e.g. Gain 1 / 3 / 6 / 7 / 9.5 -> 0.93 / 3.32 / 6.78 / 7.4 / 9.62, Middle 8.3 -> 8.13,
// Treble 7.5 -> 7.66, Feedback 5.6 -> 5.69, Sag 0.5 -> 0.63; Bass, Presence and Master keep their laws: custom-taper modules); the knobs are continuous now, so
// these are exact to 0.01
// 1.4 (2026-12-24, the final Bass, Presence and Sag laws): 1.3.1's presets through the session map (HanwellMigrate.h) again: Bass 7.5 / 7.7 / 8.5 -> 6.5 / 7.11 / 8.31,
// Presence 4.6 / 6 -> 5.11 / 7.19, Sag 0.5 / 0.7 / 0.9 -> 0.67 / 0.95 / 1.23; Singing lead's Clip 6 is position 5 on the switch
// 1.4 (2026-12-25, a decision): names by how distorted a guitar part comes out as it is played (tools/render_samples.py's measure: under 15 % clean, under 32 %
// the edge of breakup, under 56 % crunch), the mean over the four recordings in docs/play/recordings. By it 1.3's "Clean, blooming" was a crunch and its "Edge of
// breakup" and "Crunch" heavy crunches, so these three have less Gain now, and 1.3's Crunch is "Heavy crunch", knob for knob, at the end of the list (hosts pick a
// preset by its number). Each preset's Master sets its loudness: all seven within 1 LU, the mean over the same four
#pragma once
#include <utility>
#include <vector>

namespace hw {
struct Preset { const char* name; std::vector<std::pair<const char*, float>> v; };
inline const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        {"Hanwell", {{"gain", 6.78f}, {"jubilee", 0}, {"bass", 7.11f}, {"middle", 8.13f}, {"treble", 7.66f}, {"presence", 5.11f}, {"master", 4.46f}, {"sag", 0.67f}, {"feedback", 5.69f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Clean, blooming", {{"gain", 0.07f}, {"jubilee", 0}, {"bass", 7.11f}, {"middle", 8.13f}, {"treble", 7.66f}, {"presence", 5.11f}, {"master", 6.2f}, {"sag", 0.95f}, {"feedback", 0}, {"bright", 1}, {"echo", 2}, {"time", 420}, {"reverb", 3}}},
        {"Edge of breakup", {{"gain", 1.f}, {"jubilee", 0}, {"bass", 7.11f}, {"middle", 8.58f}, {"treble", 7.66f}, {"presence", 7.19f}, {"master", 6.f}, {"sag", 1.23f}, {"feedback", 3.29f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Crunch", {{"gain", 2.5f}, {"jubilee", 0}, {"bass", 6.5f}, {"middle", 8.13f}, {"treble", 8.38f}, {"presence", 7.19f}, {"master", 4.52f}, {"sag", 0.95f}, {"feedback", 5.69f}, {"bright", 1}, {"echo", 0}, {"reverb", 1}}},
        {"Singing lead", {{"gain", 7.4f}, {"jubilee", 5}, {"bass", 7.11f}, {"middle", 9.13f}, {"treble", 7.66f}, {"presence", 7.19f}, {"master", 4.2f}, {"sag", 0.95f}, {"feedback", 5.69f}, {"bright", 0}, {"echo", 3}, {"time", 380}, {"reverb", 3}}},
        {"Full gain", {{"gain", 9.62f}, {"jubilee", 0}, {"bass", 8.31f}, {"middle", 6.47f}, {"treble", 7.66f}, {"presence", 7.19f}, {"master", 4.58f}, {"sag", 0.67f}, {"feedback", 6.79f}, {"bright", 0}, {"echo", 0}, {"reverb", 1}}},
        {"Heavy crunch", {{"gain", 6.53f}, {"jubilee", 0}, {"bass", 6.5f}, {"middle", 8.13f}, {"treble", 8.38f}, {"presence", 7.19f}, {"master", 4.3f}, {"sag", 0.95f}, {"feedback", 5.69f}, {"bright", 1}, {"echo", 0}, {"reverb", 1}}},
    };
    return p;
}
}
