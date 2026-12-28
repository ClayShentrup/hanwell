// The plug-in's own saved state, through the real processor (tests/hanwell_tests.cpp checks the map's arithmetic; this checks what a host does).
//   plugin_state_test --write FILE   built against 1.3.1's source: saves a session at the released amp's best-loved setting (tests/state/session_131.bin)
//   plugin_state_test FILE           built against this tree: opens it, and it must be on Clip position 1 exactly, then saves and opens its own state unchanged
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <tuple>
#include <string>
#include "PluginProcessor.h"
#include <cstdio>
#include <cstring>
static const struct { const char* id; float v; } kSession[] = {{"gain", 9.5f}, {"jubilee", 4.7f}, {"sag", 2.8f}, {"master", 4.3f}, {"bright", 1.f}, {"bass", 8.5f}, {"middle", 6.8f}, {"treble", 7.5f}, {"presence", 6.f}, {"feedback", 6.6f}, {"output", -3.f}};
static juce::RangedAudioParameter* param(HanwellProcessor& p, const char* id) {
    for (auto* a : p.getParameters()) if (auto* r = dynamic_cast<juce::RangedAudioParameter*>(a)) if (r->getParameterID() == id) return r;
    return nullptr;
}
static double get(HanwellProcessor& p, const char* id) { auto* r = param(p, id); return r ? (double)r->convertFrom0to1(r->getValue()) : -999; }
static int bad = 0;
static void check(bool ok, const char* what, double got, double want) { std::printf("%s  %s: %.6g (want %.6g)\n", ok ? "PASS" : "FAIL", what, got, want); if (!ok) ++bad; }
int main(int argc, char** argv) {
    juce::ScopedJuceInitialiser_GUI init;
    if (argc == 3 && !std::strcmp(argv[1], "--write")) {
        HanwellProcessor p; for (auto& k : kSession) if (auto* r = param(p, k.id)) r->setValueNotifyingHost(r->convertTo0to1(k.v));
        juce::MemoryBlock m; p.getStateInformation(m); return juce::File::getCurrentWorkingDirectory().getChildFile(argv[2]).replaceWithData(m.getData(), m.getSize()) ? 0 : 1;
    }
    juce::MemoryBlock m; if (argc != 2 || !juce::File::getCurrentWorkingDirectory().getChildFile(argv[1]).loadFileAsData(m) || m.getSize() == 0) { std::printf("FAIL  no session file\n"); return 1; }
    HanwellProcessor a; if (auto* c = param(a, "jubilee")) c->setValueNotifyingHost(c->convertTo0to1(7.f));   // a wrong value first, so an ignored state shows
    a.setStateInformation(m.getData(), (int)m.getSize());
    const double clip = get(a, "jubilee"), out = get(a, "output"), gain = get(a, "gain");
    check(clip == 1.0, "a 1.3.1 session at Gain 9.5, Clip 4.7 opens on Clip position 1, exactly", clip, 1);
    check(std::abs(out + 3) <= 0.3, "its Output moves by 0.3 dB at most", out, -3);
    check(get(a, "bright") > 0.5, "its Bright is kept", get(a, "bright"), 1);
    // (2026-12-24, decided) each pot keeps its position and its sound and shows the new law's number
    for (auto [id, was, want] : {std::tuple{"bass", 8.5, 8.31}, std::tuple{"middle", 6.8, 6.47}, std::tuple{"treble", 7.5, 7.66}, std::tuple{"presence", 6.0, 7.19}, std::tuple{"feedback", 6.6, 6.79}, std::tuple{"sag", 2.8, 3.87}, std::tuple{"master", 4.3, 4.3}})
        check(std::abs(get(a, id) - want) < 0.011, (std::string("its ") + id + " " + std::to_string(was).substr(0, 3) + " shows the number with the same sound").c_str(), get(a, id), want);
    for (int from = 0; from < 4; ++from) {   // 1.3.1 always plays through its cabinet and microphone and its session names no output: whatever this one is switched to, it opens on Mic (classic)
        HanwellProcessor c; auto* s = param(c, "cabmode"); if (!s) { check(false, "the Speaker out choice exists", 0, 1); break; }
        s->setValueNotifyingHost(s->convertTo0to1((float)from)); c.setStateInformation(m.getData(), (int)m.getSize());
        check(std::lround(get(c, "cabmode")) == 2, (juce::String("opened with Speaker out at ") + juce::String(from) + ": it is on Mic (classic)").toRawUTF8(), get(c, "cabmode"), 2);
    }
    juce::MemoryBlock n; a.getStateInformation(n); HanwellProcessor b; b.setStateInformation(n.getData(), (int)n.getSize());
    check(get(b, "jubilee") == clip, "saved again and opened: Clip is not converted twice", get(b, "jubilee"), clip);
    check(std::abs(get(b, "gain") - gain) < 1e-3 && std::abs(get(b, "output") - out) < 1e-3, "nor Gain and Output", get(b, "gain"), gain);
    std::printf("plugin_state_test: %d FAIL\n", bad); return bad ? 1 : 0;
}
