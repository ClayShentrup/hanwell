// What a host's reset and the end of a bypass leave behind, through the real processor: after loud playing with the effects in, and in the
// middle of a knob's glide, the next block must start the amp from rest, sample for sample what a new instance plays.
//   plugin_reset_test
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginProcessor.h"
#include <cmath>
#include <cstdio>
#include <functional>
#include <map>
#include <string>
using Set = std::map<std::string, float>;
static void put(HanwellProcessor& p, const Set& s) {
    for (auto* a : p.getParameters()) if (auto* r = dynamic_cast<juce::RangedAudioParameter*>(a)) if (auto i = s.find(r->getParameterID().toStdString()); i != s.end()) r->setValueNotifyingHost(r->convertTo0to1(i->second));
}
static std::vector<float> run(HanwellProcessor& p, double seconds, bool play, bool bypassed = false) {
    const int fs = 48000, B = 128; juce::AudioBuffer<float> b(2, B); juce::MidiBuffer m; std::vector<float> o;
    for (int n = 0; n < (int)(seconds * fs); n += B) {
        for (int i = 0; i < B; ++i) { const double t = (n + i) / (double)fs, u = std::fmod(t, 0.5), x = play ? 0.7 * std::exp(-4 * u) * (std::sin(2 * juce::MathConstants<double>::pi * 110 * t) + 0.5 * std::sin(2 * juce::MathConstants<double>::pi * 331 * t)) : 0; b.setSample(0, i, (float)x); b.setSample(1, i, (float)x); }
        if (bypassed) p.processBlockBypassed(b, m); else p.processBlock(b, m);
        for (int c = 0; c < 2; ++c) for (int i = 0; i < B; ++i) o.push_back(b.getSample(c, i));
    }
    return o;
}
int main() {
    juce::ScopedJuceInitialiser_GUI init; int bad = 0;
    const Set loud{{"gain", 10}, {"master", 10}, {"sag", 10}, {"jubilee", 5}, {"echo", 5}, {"reverb", 5}}, dry{{"echo", 0}, {"reverb", 0}, {"gain", 9.6f}, {"master", 4.3f}, {"jubilee", 1}, {"sag", 4}};
    struct Case { const char* name; Set last; std::function<void(HanwellProcessor&)> how; };
    const Case cases[] = {
        {"a host's reset, the effects in", loud, [](HanwellProcessor& p) { p.reset(); }},
        {"a host's reset, every knob just moved", dry, [&](HanwellProcessor& p) { put(p, dry); run(p, 0.01, true); p.reset(); }},
        {"the end of a bypass, the effects in", loud, [](HanwellProcessor& p) { run(p, 0.3, true, true); }},
    };
    for (auto& c : cases) {
        HanwellProcessor a; put(a, loud); a.prepareToPlay(48000, 128); run(a, 4, true); c.how(a); const auto y = run(a, 1.5, true);
        HanwellProcessor b; put(b, loud); put(b, c.last); b.prepareToPlay(48000, 128); const auto z = run(b, 1.5, true);
        double d = 0, pk = 0; for (size_t i = 0; i < y.size(); ++i) { d = std::max(d, (double)std::abs(y[i] - z[i])); pk = std::max(pk, (double)std::abs(z[i])); }
        const bool ok = d == 0 && pk > 0.01; bad += !ok; std::printf("%s  after %s: largest difference from a new instance %g (its peak %.3f; want 0)\n", ok ? "PASS" : "FAIL", c.name, d, pk);
    }
    std::printf("plugin_reset_test: %d FAIL\n", bad); return bad ? 1 : 0;
}
