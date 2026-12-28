// The pop when an effect comes in, after long playing. Until 1.3.1 a current circling between two capacitor histories grew with every
// note and was handed to the effects' send when Echo or Reverb came in: 26 dB under the loudest note after 10 minutes of lead at
// this setting (GateCharge::takeCurrent). Any state that grows unheard shows here.
//   effect_pop_test MINUTES < playing.f32     raw mono 48 kHz float at recorded level, looped (tests_add/effect_pop.py feeds the recording)
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Hanwell.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <vector>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(int argc, char** argv) {
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
#endif
    std::vector<float> x; { std::vector<float> b(1 << 16); size_t n; while ((n = std::fread(b.data(), 4, b.size(), stdin)) > 0) x.insert(x.end(), b.begin(), b.begin() + (long)n); }
    const double minutes = argc > 1 ? std::atof(argv[1]) : 10; if (x.size() < 48000 || minutes <= 0) { std::printf("FAIL  no playing on stdin\n"); return 1; }
    constexpr double kLimit = -100;   // dB re the loudest note
    hw::Params p; p.gain = 9.6151; p.jubilee = 1; p.bass = 8.3066; p.middle = 6.4728; p.treble = 7.6646; p.presence = 7.1855; p.feedback = 6.7852; p.sag = 4.0131; p.master = 4.3; p.bright = true; p.echo = p.reverb = 0;
    auto e = std::make_unique<hw::Engine>(); e->setParams(p); e->prepare(48000); size_t at = 0;
    auto run = [&](double seconds, bool play) { double pk = 0; float in[64], l[64], r[64]; for (long b = 0; b < (long)(seconds * 750); ++b) { for (float& v : in) { v = play ? x[at] : 0.f; if (play && ++at == x.size()) at = 0; }
        e->setParams(p); e->process(in, l, r, 64); for (int i = 0; i < 64; ++i) pk = std::max(pk, (double)std::max(std::abs(l[i]), std::abs(r[i]))); } return pk; };
    const double note = run(60 * minutes, true); run(3, false); int bad = 0;
    for (auto [name, knob] : {std::pair{"Echo", &p.echo}, std::pair{"Reverb", &p.reverb}, std::pair{"Echo again", &p.echo}}) {
        *knob = 3; const double on = run(1.5, false); *knob = 0; const double off = run(1.5, false);
        for (auto [what, v] : {std::pair{"in", on}, std::pair{"out", off}}) { const double d = 20 * std::log10(v / note + 1e-20); const bool ok = d <= kLimit && note > 0.01; bad += !ok; std::printf("%s  %g min of playing, %s %s: %.1f dB re the loudest note (at most %g)\n", ok ? "PASS" : "FAIL", minutes, name, what, d, kLimit); }
    }
    std::printf("effect_pop_test: %d FAIL\n", bad); return bad ? 1 : 0;
}
