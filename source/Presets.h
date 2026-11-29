// SPDX-License-Identifier: AGPL-3.0-or-later
// the factory presets (the stations on the gain knob), shared by the plug-in and the command-line renderer; keys are the
// plug-in's parameter IDs ("jubilee" is the Clip knob). Each one cleans up with softer picking (tools/amp_sanity.py presets:
// at least 3 dB less distortion from hard to soft); in 1.3 Singing lead went from Gain 7 to 5 and Full gain from 9.5 / Master 6
// to 9 / 5 for it; in 1.3 Gain and Master moved to a smooth audio taper, and the presets' numbers moved with them so they keep their
// sound (1.2's 1.5 / 3.5 / 4 / 4.5 / 6 / 9 are 2.8 / 4.3 / 4.5 / 4.8 / 5.9 / 9.2); so did Bass (4.2 / 6.5 -> 4.5 / 6.8), Feedback
// (3 / 5 / 6 -> 3.5 / 5.4 / 6.4) and Presence (5 / 6 -> 4.7 / 5.6) with their new laws; 1.3's tapers and Sag law renumber Bass, Middle,
// Presence, Feedback and Sag again (the same physical settings: Presence 4.7 / 5.6 -> 5.5 / 7.6 on TAPER_PRES 2.5 / 4.5 / 5.5)
// 1.3 (the lead's ruling): the presets that peaked over -1 dBFS on the suite's DI carry their own Output trim (Hanwell -1.0,
// Edge of breakup -1.3, Crunch -0.9, Singing lead -1.5, Full gain -2.3 dB), so kOut and the defaults keep 1.2.0's level
#pragma once
#include <utility>
#include <vector>

namespace hw {
struct Preset { const char* name; std::vector<std::pair<const char*, float>> v; };
inline const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        {"Hanwell", {{"gain", 4.5f}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.3f}, {"treble", 6}, {"presence", 5.5f}, {"master", 5}, {"sag", 0.7f}, {"feedback", 4.8f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}, {"output", -1.0f}}},
        {"Clean, blooming", {{"gain", 2.8f}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.3f}, {"treble", 6}, {"presence", 5.5f}, {"master", 4.5f}, {"sag", 1.1f}, {"feedback", 0}, {"bright", 1}, {"echo", 2}, {"time", 420}, {"reverb", 3}}},
        {"Edge of breakup", {{"gain", 4.3f}, {"jubilee", 0}, {"bass", 7.7f}, {"middle", 8.7f}, {"treble", 6}, {"presence", 7.6f}, {"master", 4.8f}, {"sag", 1.4f}, {"feedback", 2.2f}, {"bright", 0}, {"echo", 0}, {"reverb", 2}, {"output", -1.3f}}},
        {"Crunch", {{"gain", 5}, {"jubilee", 0}, {"bass", 7.5f}, {"middle", 8.3f}, {"treble", 7}, {"presence", 7.6f}, {"master", 5}, {"sag", 1.1f}, {"feedback", 4.8f}, {"bright", 1}, {"echo", 0}, {"reverb", 1}, {"output", -0.9f}}},
        {"Singing lead", {{"gain", 5}, {"jubilee", 6}, {"bass", 7.7f}, {"middle", 9.2f}, {"treble", 6}, {"presence", 7.6f}, {"master", 5.9f}, {"sag", 1.1f}, {"feedback", 4.8f}, {"bright", 0}, {"echo", 3}, {"time", 380}, {"reverb", 3}, {"output", -1.5f}}},
        {"Full gain", {{"gain", 9.2f}, {"jubilee", 0}, {"bass", 8.5f}, {"middle", 6.7f}, {"treble", 6}, {"presence", 7.6f}, {"master", 5}, {"sag", 0.7f}, {"feedback", 6.5f}, {"bright", 0}, {"echo", 0}, {"reverb", 1}, {"output", -2.3f}}},
    };
    return p;
}
}
