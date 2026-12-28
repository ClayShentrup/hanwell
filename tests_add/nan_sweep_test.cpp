// nan_sweep_test [QUICK]: a NaN put into every value the running engine keeps, one at a time, and into every knob and the input. After each the
// amp must play as if nothing had happened: the guard's reset (or the value's own refresh) leaves the last 50 ms finite, with no further trips,
// within 1 dB of the engine nobody touched, or of one put to rest at that moment (its echoes start again, as after a reset). No list of names: the engine's own memory is read before and after some samples, and every word
// that moved and holds a number is a value it keeps (a pointer or a counter reads as a denormal and is left alone). So a value added later is tried
// without anyone thinking of it. What sits outside the object (the echo's tape, the plate's lines) is poisoned by hand at the end.
// QUICK (any argument): every 7th value.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#define private public   // (the standard headers above, untouched by it)
#include "../source/dsp/Hanwell.h"
#undef private
using namespace hw;
static int failures = 0;
static double in(int i, double fs) { return 0.2 * std::sin(2 * kPi * 196 * i / fs) + 0.1 * std::sin(2 * kPi * 330 * i / fs); }
static bool number(double v) { const double a = std::abs(v); return a > 1e-200 && a < 1e200; }   // (false for a NaN)
struct Case { const char* name; double fs; Params p, q; int wait; };   // q: the setting moved to just before (equal to p: none); wait: samples from there to the NaN

int main(int argc, char** argv) {
    const int skip = argc > 1 ? 7 : 1; const double nan = std::nan("");
    auto P = [](double g, double c, bool br, double echo, double rev, int cab, double master, double sag) { Params p; p.gain = g; p.jubilee = c; p.bright = br; p.echo = echo; p.reverb = rev; p.cabMode = cab; p.master = master; p.sag = sag; return p; };
    const Params a = P(9.6, 1, true, 0, 0, 2, 4.3, 3.9), b = P(10, 7, false, 5, 5, 3, 10, 10), c = P(4, 0, false, 0, 0, 1, 7, 0), d = P(4, 5, true, 4, 0, 0, 8, 5);
    const std::vector<Case> cases = {{"dry", 48000, a, a, 0}, {"echo and reverb", 48000, b, b, 0}, {"Clip 0", 48000, c, c, 0}, {"echo and reverb, 16 kHz", 16000, b, b, 0},
        {"knobs and switches moving", 48000, a, P(6, 0, false, 0, 0, 1, 8, 9), 300}, {"an effect coming in", 48000, c, d, 400}, {"effects going out, settled", 48000, d, a, 9000}};
    for (const auto& k : cases) {
        auto W = std::make_unique<Engine>(); W->setParams(k.p); W->prepare(k.fs); double l, r; int n0 = (int)(0.2 * k.fs);
        for (int i = 0; i < n0; ++i) W->tick(in(i, k.fs), l, r);
        const int tail = (int)(0.05 * k.fs), n1 = (int)(0.35 * k.fs);
        // play on from W, through the move, the poke at its place; the last 50 ms' level and trips
        auto play = [&](Engine& e, const std::function<void(Engine&)>& poke, double& db, int& late, int& trips) {
            int i = n0, t0 = 0; double s = 0; if (!(k.q == k.p)) e.setParams(k.q);
            for (int j = 0; j < k.wait; ++j, ++i) e.tick(in(i, k.fs), l, r);
            poke(e); const int g = e.guardTrips();
            for (int j = 0; j < n1; ++j, ++i) { if (j == n1 - 2 * tail) t0 = e.guardTrips(); e.tick(in(i, k.fs), l, r); if (j >= n1 - tail) s += std::isfinite(l + r) ? l * l + r * r : 1e300; }
            db = 10 * std::log10(s / tail + 1e-30); late = e.guardTrips() - t0; trips = e.guardTrips() - g;
        };
        std::set<size_t> words;   // the values that move
        {
            auto e = std::make_unique<Engine>(*W); int i = n0; if (!(k.q == k.p)) e->setParams(k.q);
            for (int j = 0; j < k.wait; ++j, ++i) e->tick(in(i, k.fs), l, r);
            const size_t N = sizeof(Engine) / 8; std::vector<double> m0(N), m1(N); std::memcpy(m0.data(), (void*)e.get(), N * 8);
            for (int s : {1, 6, 57, 400}) { for (int j = 0; j < s; ++j, ++i) e->tick(in(i, k.fs), l, r); std::memcpy(m1.data(), (void*)e.get(), N * 8);
                for (size_t w = 0; w < N; ++w) if (std::memcmp(&m0[w], &m1[w], 8) && (number(m0[w]) || number(m1[w])) && (number(m0[w]) || m0[w] == 0) && (number(m1[w]) || m1[w] == 0)) words.insert(w); }
        }
        double ref, ref2, x; int late, trips, tried = 0, bad = 0, silent = 0; { auto e = std::make_unique<Engine>(*W); play(*e, [](Engine&) {}, ref, late, trips); if (late || trips || ref < -80) { ++failures; std::printf("  FAIL  %s: the untouched engine %.1f dB, %d trips\n", k.name, ref, trips); } }
        { auto e = std::make_unique<Engine>(*W); play(*e, [](Engine& q) { q.resetCircuit(); }, ref2, late, trips); }   // the same with the circuit put to rest there, as the guard does: its echoes start again
        auto one = [&](const std::string& what, const std::function<void(Engine&)>& poke) {
            auto e = std::make_unique<Engine>(*W); play(*e, poke, x, late, trips); ++tried; silent += trips == 0;
            if (late || !(std::abs(x - ref) < 1 || std::abs(x - ref2) < 1)) { ++bad; if (bad <= 40) std::printf("        %s: %s, %d trips, %d of them late, %.1f dB against %.1f (put to rest: %.1f)\n", k.name, what.c_str(), trips, late, x, ref, ref2); }
        };
        int at = 0;
        for (size_t w : words) if (at++ % skip == 0) one("value at byte " + std::to_string(w * 8), [&](Engine& e) { std::memcpy((char*)&e + w * 8, &nan, 8); });
        const int values = tried;
        const std::pair<const char*, double Params::*> knobs[] = {{"gain", &Params::gain}, {"bass", &Params::bass}, {"middle", &Params::middle}, {"treble", &Params::treble}, {"presence", &Params::presence}, {"feedback", &Params::feedback},
            {"sag", &Params::sag}, {"clip", &Params::jubilee}, {"master", &Params::master}, {"reverb", &Params::reverb}, {"echo", &Params::echo}, {"echo time", &Params::echoMs}, {"input volts", &Params::inputVolts}, {"trim", &Params::trimDb}};
        for (double v : {nan, (double)INFINITY}) for (auto& [name, f] : knobs)   // for 5 ms, then the setting again
            one(std::string("knob ") + name + (std::isnan(v) ? " NaN" : " infinite"), [&, f = f, v](Engine& e) { Params q = k.q; q.*f = v; e.setParams(q); for (int j = 0; j < (int)(0.005 * k.fs); ++j) e.tick(in(j, k.fs), l, r); e.setParams(k.q); });
        for (double v : {nan, (double)INFINITY, -(double)INFINITY, 1e300}) one("input " + std::to_string(v), [&, v](Engine& e) { e.tick(v, l, r); });
        if (k.q.echo > 0) one("echo tape", [&](Engine& e) { for (auto& v : e.echoL.b) v = NAN; });
        if (k.q.reverb > 0) for (auto& Lm : W->plate.line) { const size_t ix = (size_t)(&Lm - &W->plate.line[0]); one("plate line " + std::to_string(ix), [&, ix](Engine& e) { for (auto& v : e.plate.line[ix].b) v = NAN; }); }
        std::printf("  %s  %s: %d values the engine keeps, %d knobs, inputs and tapes: %d not recovered (%d healed without the guard)\n", bad ? "FAIL" : "pass", k.name, values, tried - values, bad, silent); std::fflush(stdout); failures += bad > 0;
    }
    std::printf(failures ? "nan_sweep: %d FAILED\n" : "nan_sweep: all passed\n", failures); return failures ? 1 : 0;
}
