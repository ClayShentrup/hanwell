// The output stage's solve (Engine::lmSolve) against plain bisection: 200,000 random solves over the loop gains of every sample rate from 8 to
// 384 kHz and down to none (past the integrator's clamp), each again from its own root, and two that playing reached at 11 kHz, where Newton stepped to and fro until it ran out of steps (0.13 V off).
// build: c++ -O2 -std=c++20 -I . -I <rootstock>/include tests_add/output_solve_test.cpp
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
#include <limits>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#define private public
#include "source/dsp/Hanwell.h"
#undef private

int main() {
    double worst = 0; int fail = 0;
    auto check = [&](double ay, double by, double hi, double lo, double start) {
        double d, a = lo - 1, b = hi + 1; const double o = hw::Engine::lmSolve(ay, by, hi, lo, start, d);
        for (int i = 0; i < 80; ++i) { const double m = 0.5 * (a + b); double t; (m > hw::Engine::lmSat(ay + by * m, hi, lo, t) ? b : a) = m; }
        const double root = 0.5 * (a + b), e = std::abs(o - root); worst = std::max(worst, e);
        if (e > 2e-7 && ++fail < 6) std::printf("FAIL %.3g V off: ay %.17g by %.17g hi %.17g lo %.17g from %.17g\n", e, ay, by, hi, lo, start);   // (inside both swings the knees' last 1.2e-7 V are left out)
        return root;
    };
    check(-418.98219626143424, -24.452380719404083, 18.698047229675005, -17.885247948655348, -11.731358694599368);
    check(-478.648375745507, -24.452380719404083, 21.828220163777047, -20.452946893924285, 2.8284314803744572);
    uint32_t s = 1; auto rnd = [&](double a, double b) { s = s * 1664525u + 1013904223u; return a + (b - a) * (s >> 8) / 16777216.0; };
    for (int i = 0; i < 200000; ++i) { const double by = i % 16 ? -std::exp(rnd(std::log(i % 2 ? 0.05 : 1e-9), std::log(80.0))) : 0, hi = rnd(12, 33), lo = -rnd(12, 33), ay = rnd(1.3 * lo, 1.3 * hi) * (1 - by), root = check(ay, by, hi, lo, rnd(lo, hi)); check(ay, by, hi, lo, root); }
    std::printf("%s  the output stage's solve: %d of 400002 off, worst %.1e V (under 2e-7)\n", fail ? "FAIL" : "PASS", fail, worst);
    return fail != 0;
}
