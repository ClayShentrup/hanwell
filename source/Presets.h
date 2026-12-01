// SPDX-License-Identifier: AGPL-3.0-or-later
// the factory presets (the stations on the gain knob), shared by the plug-in and the command-line renderer; keys are the
// plug-in's parameter IDs ("jubilee" is the Clip knob). Each one cleans up with softer picking (tools/amp_sanity.py presets:
// at least 3 dB less distortion from hard to soft); in 1.3 Singing lead went from Gain 7 to 5 and Full gain from 9.5 / Master 6
// to 9 / 5 for it; in 1.3 Gain and Master moved to a smooth audio taper, and the presets' numbers moved with them so they keep their
// sound (1.2's 1.5 / 3.5 / 4 / 4.5 / 6 / 9 are 2.8 / 4.3 / 4.5 / 4.8 / 5.9 / 9.2); so did Bass (4.2 / 6.5 -> 4.5 / 6.8), Feedback
// (3 / 5 / 6 -> 3.5 / 5.4 / 6.4) and Presence (5 / 6 -> 4.7 / 5.6) with their new laws; 1.3's tapers and Sag law renumber Bass, Middle,
// Presence, Feedback and Sag again (the same physical settings: Presence 4.7 / 5.6 -> 5.5 / 7.6 on TAPER_PRES 2.5 / 4.5 / 5.5)
// 1.3 (the lead's ruling): the presets that peak over -1 dBFS on the suite's DI carry their own Output trim (on the new gain map:
// Hanwell -2.9, Clean, blooming -2.1, Edge of breakup -2.6, Crunch -2.8, Singing lead -3.1, Full gain -2.7 dB), so kOut and the
// defaults keep 1.2.0's level
// 1.3, the new gain map (the coordinator's ruling, 2026-11-29: presets re-picked to their names, not translated): Clean,
// blooming at Gain 1, Edge of breakup 3, Crunch 5.5, Singing lead 7, Full gain 9.5; Hanwell, the signature, a Page-style British
// crunch at Gain 6 and Master 5
// 1.3 (2026-11-29, the new Presence / Middle / Feedback / Sag / Master laws): every preset renumbered to the same physical setting
// (Presence 5.5 / 7.6 -> 4.7 / 6.0, Feedback 2.2 / 4.8 / 6.5 -> 3.4 / 5.6 / 6.6, Sag 0.7 / 1.1 / 1.4 -> 0.5 / 0.7 / 0.9, Master 4.5 / 4.8 /
// 5 / 5.9 -> 3.9 / 4.1 / 4.3 / 5.1, Middle 6.7 -> 6.8, Treble 6 / 7 -> 7.5 / 8.1); Gain keeps the brief's numbers (the presets were picked by name on the Gain map)
#pragma once
#include <utility>
#include <vector>

namespace hw {
struct Preset { const char* name; std::vector<std::pair<const char*, float>> v; };
inline const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        {"Hanwell", {{"gain", 6}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.3f}, {"treble", 7.5f}, {"presence", 4.7f}, {"master", 4.3f}, {"sag", 0.5f}, {"feedback", 5.6f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Clean, blooming", {{"gain", 1}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.3f}, {"treble", 7.5f}, {"presence", 4.7f}, {"master", 3.9f}, {"sag", 0.7f}, {"feedback", 0}, {"bright", 1}, {"echo", 2}, {"time", 420}, {"reverb", 3}}},
        {"Edge of breakup", {{"gain", 3}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.7f}, {"treble", 7.5f}, {"presence", 6.0f}, {"master", 4.1f}, {"sag", 0.9f}, {"feedback", 3.4f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}}},
        {"Crunch", {{"gain", 5.5f}, {"jubilee", 0}, {"bass", 7.5f}, {"middle", 8.3f}, {"treble", 8.1f}, {"presence", 6.0f}, {"master", 4.3f}, {"sag", 0.7f}, {"feedback", 5.6f}, {"bright", 1}, {"echo", 0}, {"reverb", 1}}},
        {"Singing lead", {{"gain", 7}, {"jubilee", 6}, {"bass", 7.7f}, {"middle", 9.2f}, {"treble", 7.5f}, {"presence", 6.0f}, {"master", 5.1f}, {"sag", 0.7f}, {"feedback", 5.6f}, {"bright", 0}, {"echo", 3}, {"time", 380}, {"reverb", 3}}},
        {"Full gain", {{"gain", 9.5f}, {"jubilee", 0}, {"bass", 8.5f}, {"middle", 6.8f}, {"treble", 7.5f}, {"presence", 6.0f}, {"master", 4.3f}, {"sag", 0.5f}, {"feedback", 6.6f}, {"bright", 0}, {"echo", 0}, {"reverb", 1}}},
    };
    return p;
}
}
