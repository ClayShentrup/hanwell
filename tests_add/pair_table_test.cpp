// The phase inverter's tables against the pair's own exact solve, on the nominal rail and on sagged ones, and the swings they must hold.
// (Until 1.4 the tables were checked at the nominal rail only. Their cells were too coarse on a sagged one: the drains sat up to 0.9 V off,
// and with every knob at 10 the amp was 0.46 dB hot at 12.7 kHz against the netlist.)
// build: c++ -O2 -std=c++20 -I . -I <rootstock>/include tests_add/pair_table_test.cpp
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <limits>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#define private public
#include "source/dsp/Hanwell.h"
#undef private

int main() {
    int fail = 0; const auto& P = hw::stages().pi; uint32_t s = 1; auto rnd = [&](double a, double b) { s = s * 1664525u + 1013904223u; return a + (b - a) * (s >> 8) / 16777216.0; };
    for (double rail : {0.0, 33.0, 28.0, 23.4, 20.0}) {   // 0: any rail from 19 to 33 V
        double ea = 0, eb = 0, w = 0; const int N = 20000;
        for (int i = 0; i < N; ++i) {
            const double v = rail > 0 ? rail : rnd(19, 33), j0 = P.qj(v), g1 = rnd(-1.4, 1.1), g2 = rnd(-0.87, 0.87); double a, b, g, ta, tb;
            P.solve(j0 + g1, j0 + g2, v, a, b, g); P.tick(g1, g2, v, ta, tb); const double da = ta + P.qa(v) - a, db = tb + P.qb(v) - b;
            ea += da * da; eb += db * db; w = std::max(w, std::max(std::abs(da), std::abs(db)));
        }
        const double ra = 1e3 * std::sqrt(ea / N), rb = 1e3 * std::sqrt(eb / N); const bool ok = ra < 12 && rb < 12 && w < 0.18; fail += !ok;
        std::printf("%s  drains, table - exact solve, rail %s: rms %.1f / %.1f mV (under 12), worst %.0f mV (under 180)\n", ok ? "PASS" : "FAIL", rail > 0 ? std::to_string(rail).substr(0, 4).c_str() : "19 to 33 V", ra, rb, 1e3 * w);
    }
    // along the rail every table's slope is continuous: just under and just over each row, at 400 places each (until 1.4 it jumped, by up to 0.38 V/V in the pair)
    { const auto& S = hw::stages(); double jp = 0, jw = 0, jc = 0;
      for (int k = 1; k + 1 < P.ta.nr; ++k) for (int i = 0; i < 400; ++i) for (double at : {0.0, 0.5}) { const double v = P.ta.r0 + (k + at) / P.ta.ir, u = rnd(-1.8, 1.8), c = rnd(-0.87, 0.87); double sl, d0, d1;
          for (const auto* T : {&P.ta, &P.tb}) { T->meanShift(T->place(c, v - 1e-7), u, u, sl, d0); T->meanShift(T->place(c, v + 1e-7), u, u, sl, d1); jp = std::max(jp, std::abs(d1 - d0)); } }
      auto two = [&](const jk::Tab2& T, double lo, double hi, double& j) { for (int k = 1; k + 1 < T.nr; ++k) for (int i = 0; i < 400; ++i) for (double at : {0.0, 0.5}) { const double v = T.r0 + (k + at) / T.ir, x = rnd(lo, hi); double sx, d0, d1; T.withSlopes(x, v - 1e-7, sx, d0); T.withSlopes(x, v + 1e-7, sx, d1); j = std::max(j, std::abs(d1 - d0)); } };
      two(S.pw.td, -2, 3, jw); two(S.cold.td, -2, 3, jc); const bool ok = jp < 1e-4 && jw < 1e-4 && jc < 1e-4; fail += !ok;
      std::printf("%s  slope along the rail, largest jump at a row or between two: the pair %.1e, the power stage %.1e, the cold clipper %.1e V/V (under 1e-4)\n", ok ? "PASS" : "FAIL", jp, jw, jc); }
    // hard playing: a full-scale chord, the knobs at their ends
    for (double fb : {10.0, 0.0}) for (double pr : {0.0, 10.0}) for (double sag : {0.0, 10.0}) {
        static hw::Engine e; hw::Params p; p.gain = p.bass = p.middle = p.treble = p.master = 10; p.jubilee = 11; p.feedback = fb; p.presence = pr; p.sag = sag; e.setParams(p); e.prepare(48000);
        double g1 = 0, lo = 0, hi = 0, g2 = 0;
        for (int i = 0; i < 48000; ++i) { const double t = i / 48000.0, x = std::exp(-1.5 * t) * (std::sin(6.2832 * 82.4 * t) + std::sin(6.2832 * 123.5 * t) + std::sin(6.2832 * 164.8 * t)) / 1.5; double l, r; e.tick((float)x, l, r);
            g1 = e.ch[0].mPrev; lo = std::min(lo, g1); hi = std::max(hi, g1); g2 = std::max(g2, std::abs(e.ch[0].vfb)); }
        const bool ok = lo - g2 > jk::DiffPair::U_LO && hi + g2 < jk::DiffPair::U_HI && g2 < 0.95 * jk::DiffPair::C_SPAN; fail += !ok;
        std::printf("%s  Feedback %g, Presence %g, Sag %g: gate 1 %.2f to %.2f V, gate 2 to %.2f V, inside the tables (%g to %g V, +-%g V)\n", ok ? "PASS" : "FAIL", fb, pr, sag, lo, hi, g2, jk::DiffPair::U_LO, jk::DiffPair::U_HI, jk::DiffPair::C_SPAN);
    }
    std::printf("pair_table_test: %d FAIL\n", fail); return fail != 0;
}
