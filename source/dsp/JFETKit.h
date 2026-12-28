// JFETKit: the J201 as ngspice models it (level-1 JFET, vendor parameters), and the stages Hanwell is built from:
// common-source stages (source resistor bypassed or not), the source follower, the self-biased differential pair
// (phase inverter) and the coupled gate. Every stage is solved from the device equations once, into tables, and every
// gate that can conduct is clamped by an exact solve of its junction.
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "TubeKit.h"
#include <atomic>
#include <rootstock/dsp/jfet.h>
#include <rootstock/dsp/junction.h>
#include <cstring>
#include <cstdint>
#if !defined(__EMSCRIPTEN__) || defined(__EMSCRIPTEN_PTHREADS__)
#include <thread>
#define JK_THREADS 1
#endif

namespace jk {
// (1.4) Solves that ran out of steps before they settled, counted since the program started. Zero in every render: the renderer ends with an
// error otherwise. The plug-in plays on from the last iterate, which every solve keeps inside its own bounds (the clamps, the rails).
inline std::atomic<long>& unsolved() { static std::atomic<long> n{0}; return n; }
inline void countUnsolved(bool failed) { if (failed) [[unlikely]] unsolved().fetch_add(1, std::memory_order_relaxed); }
using tk::clampd; using tk::cellOf;

// Fairchild/onsemi J201 (j201.lib): Beta 1.304m, Vto -0.5961, Lambda 2.8m, gate diode Is 114.5f, N 1
struct J201 {
    static constexpr double BETA = 1.304e-3, VTO = -0.5961, LAM = 2.8e-3, IS = 114.5e-15, VT = 0.0258649;   // VT: kT/q at 27 C as ngspice-47 computes it, as the netlist's gate diodes (design.py NV; 1.4; 300 K's 0.025852 until then)
    static constexpr double CGD0 = 4.06e-12, CGS0 = 3.002e-12, PB = 0.5, MJ = 0.3876, FC = 0.5;
    // junction capacitance at bias v (SPICE's depletion law, linearised above Fc*Pb)
    static double cj(double c0, double v) {
        if (v < FC * PB) return c0 / std::pow(1 - v / PB, MJ);
        const double f2 = std::pow(1 - FC, 1 + MJ); return c0 / f2 * (1 - FC * (1 + MJ) + MJ * v / PB);
    }
    // the input capacitance a gate presents: Cgs bootstrapped by the source's follow (as), Cgd multiplied by the drain's gain (av)
    static double cin(double vgs, double vgd, double av, double as) { return cj(CGS0, vgs) * (1 - as) + cj(CGD0, vgd) * (1 + av); }
    // the channel: Rootstock's smooth-cutoff J201 with the measured knee (Parker-Skellern, ngspice NJF level 2,
    // j201::kMeasured, Z = 8: the triode-to-saturation corner fitted to the Vishay datasheet's output curves), as the
    // netlist's J201MX: no kink at cutoff (level 1's square law, until 1.3, stopped dead at Vto and aliased there) and no
    // curvature jump at the knee (level 1's and Z = 0.01's sharp corner aliased where a stage is driven into triode), the
    // same Beta, Vto and Lambda in conduction. Only the tables call it (built once), so its cost is the build's, not the audio's: the
    // fast path (Rootstock FastParkerSkellern<j201::Measured>, within 6.2e-8 of the exact model; one static instance,
    // about 92 kB of tables) makes the build quicker, which the browser feels most (no threads there). (1.4, Rootstock fid05:
    // until then its knee was cut to 1 at a = 46 and its u cells were 1/8: on a clean low E2 at Master 9.5 the speaker's
    // difference from the exact model was -101 dBV under 1 kHz and -110 at 4-8 kHz, as loud as the true products there; now
    // -188 dBV and under in every band)
    // (1.4) id takes the terminals' voltages: the card's 1-ohm Rd and Rs (j201_ps.lib J201MX) sit inside: two fixed-point steps
    // (each contracts by about gm Rs + gds (Rd + Rs): 1e-3 in saturation, a few 1e-2 deep in triode) and Aitken's extrapolation,
    // within 1.6e-13 of the converged current over vgs -1.5..0.6, vds 0..40 (three channel evaluations). Until 1.4 the channel
    // took the terminals' voltages itself: every stage's gain was 0.1-0.2 % over ngspice's (the speaker +0.024 dB at clean Master
    // 9.5, on a low E2; with the rails' own clamp that is where a Feedback 10 -> 0 jump grazes the rail or not)
    static constexpr double RD_INT = 1.0, RS_INT = 1.0;
    static inline double id(double vgs, double vds) {
        static const rootstock::dsp::FastParkerSkellern<rootstock::dsp::j201::Measured> m;
        const double i0 = m.id(vgs, vds), i1 = m.id(vgs - RS_INT * i0, vds - (RD_INT + RS_INT) * i0), i2 = m.id(vgs - RS_INT * i1, vds - (RD_INT + RS_INT) * i1);
        const double d = i2 - 2 * i1 + i0; return d != 0 ? i2 - (i2 - i1) * (i2 - i1) / d : i2; }
    static inline double ig(double vgs) { return IS * std::expm1(std::min(vgs / VT, 80.0)); }
};

template <class F> inline double bisect(F f, double lo, double hi, int n = 100) {   // f(lo), f(hi) of opposite sign
    double flo = f(lo);
    for (int i = 0; i < n; ++i) { const double m = 0.5 * (lo + hi), fm = f(m); if ((fm > 0) == (flo > 0)) { lo = m; flo = fm; } else hi = m; }
    return 0.5 * (lo + hi);
}
// (1.3, for the table builds) the same root by Illinois false position: a bracket [lo, hi] with f(lo), f(hi) of opposite sign,
// shrunk until it is under tol wide (or f is nil): 6-12 evaluations where bisect takes 60-70; a bisection step whenever false
// position stalls. Falls back to bisect if the ends do not bracket a root.
template <class F> inline double rootFP(F f, double lo, double hi, double tol = 1e-13) {
    double flo = f(lo), fhi = f(hi);
    if (flo == 0) return lo;
    if (fhi == 0) return hi;
    if ((flo > 0) == (fhi > 0)) return bisect(f, lo, hi, 70);
    int side = 0; double x = 0.5 * (lo + hi);
    for (int it = 0; it < 200 && hi - lo > tol; ++it) {
        x = (lo * fhi - hi * flo) / (fhi - flo);
        if (!(x > lo && x < hi) || it % 8 == 7) x = 0.5 * (lo + hi);
        const double fx = f(x); if (fx == 0) return x;
        if ((fx > 0) == (flo > 0)) { lo = x; flo = fx; if (side == 1) fhi *= 0.5; side = 1; } else { hi = x; fhi = fx; if (side == -1) flo *= 0.5; side = -1; }
    }
    return x;
}

// (1.3) The expensive tables' values recorded once and replayed: tools/hanwell_tables.cpp records every table the shared stages
// fill (in build order) into a blob; the browser build embeds that blob and replays it, so a phone does not spend tens of seconds
// solving the phase inverter's grid. (2026-12-24) The plug-in replays it too (hw::useTables): building them took 11 s of CPU on every
// core while the host waited for its first Hanwell. Replay checks each table's size against the recorded one, and solves a few of
// its points afresh (fits()): at the first mismatch (a blob from other sources) it stops replaying and computes the rest.
struct TableIO {
    enum Mode { Off, Record, Replay } mode = Off;
    std::vector<float> rec; std::vector<uint32_t> sizes;            // recording
    std::vector<float> src; std::vector<uint32_t> rsz; size_t pos = 0, k = 0;   // replaying
    bool take(std::vector<float>& y) {
        if (mode != Replay) return false;
        if (k >= rsz.size() || rsz[k] != y.size() || pos + y.size() > src.size()) { mode = Off; return false; }
        std::copy(src.begin() + (long)pos, src.begin() + (long)(pos + y.size()), y.begin()); pos += y.size(); ++k; return true;
    }
    // a replayed point against the device equations' own answer: within abs + 1e-5 of it, or the blob is another circuit's
    bool fits(double have, double want, double abs) { if (std::abs(have - want) <= abs + 1e-5 * std::abs(want)) return true; mode = Off; return false; }
    // what the next tables are built from (part values, device constants, spans, sizes), by value: recorded beside them, and a replay whose
    // recording holds anything else ends there, so a recording can't serve another version of the values. 1e-9: two processors' or two math
    // libraries' last places, where a value is worked out (a stage's supply); no part or constant changes by so little
    std::vector<double> keys, rkeys; size_t kpos = 0;
    void key(std::initializer_list<double> v) { keyOf(v.begin(), v.size()); }
    void keyOf(const double* v, size_t n) {
        if (mode == Record) { keys.push_back((double)n); keys.insert(keys.end(), v, v + n); }
        if (mode != Replay) return;
        bool same = kpos < rkeys.size() && rkeys[kpos] == (double)n && rkeys.size() - kpos > n; ++kpos;
        if (same) for (size_t i = 0; i < n; ++i) same &= std::abs(rkeys[kpos++] - v[i]) <= 1e-9 * std::abs(v[i]);
        if (!same) mode = Off;
    }
    bool whole() const { return mode == Replay && k == rsz.size() && pos == src.size() && kpos == rkeys.size(); }   // all of the recording used, nothing turned down
    void put(const std::vector<float>& y) { if (mode == Record) { rec.insert(rec.end(), y.begin(), y.end()); sizes.push_back((uint32_t)y.size()); } }
    // the blob: "HWT4", the count of tables and of keys, each table's size, the keys, then the values, exactly. Each table's float32 bit patterns are taken as
    // integers in the floats' own order, differenced three times along the table (the tables are smooth, so what is left is a few units
    // in the last place) and written with the sign folded in, 7 bits to a byte, low first, the top bit set while more follow. (2026-12-24)
    // Until then ("HWT2") XOR'd neighbors in byte planes: 4.4 MB, 1.24 gzipped; now 1.4 and 1.0, which an installer carries once for
    // each format and processor in it
    static uint32_t ordered(uint32_t u) { return u & 0x80000000u ? ~(u & 0x7fffffffu) : u; }
    static uint32_t bitsOf(uint32_t m) { return m & 0x80000000u ? ~m | 0x80000000u : m; }
    std::vector<unsigned char> blob() const {
        std::vector<unsigned char> b(12 + 4 * sizes.size() + 8 * keys.size()); std::memcpy(b.data(), "HWT4", 4); const uint32_t n[2] = {(uint32_t)sizes.size(), (uint32_t)keys.size()}; std::memcpy(b.data() + 4, n, 8);
        std::memcpy(b.data() + 12, sizes.data(), 4 * sizes.size()); std::memcpy(b.data() + 12 + 4 * sizes.size(), keys.data(), 8 * keys.size()); size_t i = 0;
        for (const uint32_t len : sizes) { uint32_t m = 0, d1 = 0, d2 = 0;
            for (const size_t end = i + len; i < end; ++i) {
                uint32_t u; std::memcpy(&u, &rec[i], 4); u = ordered(u);
                const uint32_t e1 = u - m, e2 = e1 - d1, e3 = e2 - d2; m = u; d1 = e1; d2 = e2;
                uint32_t z = (e3 << 1) ^ (e3 & 0x80000000u ? 0xffffffffu : 0u);
                while (z > 127) { b.push_back((unsigned char)(z | 128)); z >>= 7; } b.push_back((unsigned char)z); } }
        return b;
    }
    bool replayFrom(const unsigned char* b, size_t len) {
        if (len < 12 || std::memcmp(b, "HWT4", 4)) return false; uint32_t n[2]; std::memcpy(n, b + 4, 8);
        const size_t kAt = 12 + 4 * (size_t)n[0]; if (len < kAt + 8 * (size_t)n[1]) return false; rsz.resize(n[0]); std::memcpy(rsz.data(), b + 12, 4 * (size_t)n[0]); rkeys.resize(n[1]); std::memcpy(rkeys.data(), b + kAt, 8 * (size_t)n[1]);
        size_t N = 0, at = kAt + 8 * (size_t)n[1], i = 0; for (auto s : rsz) N += s; if (N > len - at) return false;   // (a value is a byte or more)
        src.resize(N);   // decoded straight into the values (no second copy)
        for (const uint32_t size : rsz) { uint32_t m = 0, d1 = 0, d2 = 0;
            for (const size_t end = i + size; i < end; ++i) {
                uint32_t z = 0; for (int sh = 0;; sh += 7) { if (at >= len || sh > 28) return false; const uint32_t c = b[at++]; z |= (c & 127) << sh; if (c < 128) break; }
                d2 += (z >> 1) ^ (z & 1 ? 0xffffffffu : 0u); d1 += d2; m += d1; const uint32_t u = bitsOf(m); std::memcpy(&src[i], &u, 4); } }
        if (at != len) return false;
        pos = k = kpos = 0; mode = Replay; return true;
    }
};
inline TableIO& tableIO() { static TableIO t; return t; }

// W(z) from ln z, principal branch (Newton on w + ln w = ln z from an asymptotic start; exact to rounding)
inline double lambertWln(double lnz) {
    double w;
    if (lnz < -2) { const double z = std::exp(lnz); w = z * (1 - z); }
    else if (lnz < 1.5) w = 0.567 * std::exp(0.6 * lnz);
    else w = lnz - std::log(lnz);
    for (int it = 0; it < 6; ++it) w = std::max(w * (1 + lnz - std::log(w)) / (1 + w), 1e-300);
    return w;
}
// a junction (Is, n*Vt) behind a Thevenin source: the junction voltage x solving v = x + R Is (exp(x/nvt) - 1), exactly
inline double junction(double v, double R, double Is, double nvt) {
    if (v <= 0) return v + R * Is * 0;   // reverse: the current is -Is, negligible against any R here
    const double k = R * Is, w = lambertWln(std::log(k / nvt) + (v + k) / nvt);
    return std::min(v + k - nvt * w, v);
}

// Catmull-Rom through p[-1..2] at fraction f (smooth first derivative: no kinks at the table's knots, so a small signal
// inside the table gets no spurious harmonics)
inline double catmull(const float* p, double f, int i, int n) {
    const double y0 = i > 0 ? p[-1] : 2.0 * p[0] - p[1], y1 = p[0], y2 = p[1], y3 = i + 2 < n ? p[2] : 2.0 * p[1] - p[0];
    return y1 + 0.5 * f * (y2 - y0 + f * (2 * y0 - 5 * y1 + 4 * y2 - y3 + f * (3 * (y1 - y2) + y3 - y0)));
}

// A cubic through the points, its coefficients worked out once per cell of a table (after the table is filled:
// finalize()) and kept as floats beside it: y = c0 + f (c1 + f (c2 + f c3)), c0 the point itself. Reading it is one
// 16-byte load and three multiply-adds instead of four loads, the edge tests and the combination of the four points.
// The coefficients are rounded to float as the points are (about 1e-7 of each), so the cubic is the same to that.
// (1.4) The cells' slopes at the knots are the five-point (fourth-order) central difference, (y[-2] - 8 y[-1] + 8 y[1] - y[2]) / 12,
// so the cubic is a Hermite one exact to h^4 (Catmull-Rom's three-point slopes, until 1.4, are exact to h^3: tied to the knots,
// their error is periodic in the cell, and a note sweeping the cells read it as harmonics. On the phase inverter's 757-point
// table, at clean Master 9.5 on a low E2, the speaker's 2-8 kHz products sat 54 dB over ngspice's (-65 against -120 dBV);
// with these slopes -100, as a 3025-point table's Catmull-Rom gives -92). Within two points of a table's ends: the three-point
// slope, the ends extended linearly, as before. (Re-checked with Rootstock's knee run on to infinity: Catmull-Rom is still
// -66 / -74 / -84 dBV at 2-4 / 4-8 / 8-12 kHz against these slopes' -100 / -110 / -113 and ngspice's -120 / -140 / -139: these
// tables' slopes are finite differences, not the device's exact ones, so the order of the slope still matters here.)
inline void cubicCell(const float* p, int i, int n, float* c) {
    auto at = [&](int k) -> double { const int j = i + k; return j < 0 ? 2.0 * p[-i] - p[1 - i] : j >= n ? 2.0 * p[n - 1 - i] - p[n - 2 - i] : p[k]; };
    auto slope = [&](int k) -> double { const int j = i + k;
        return j >= 2 && j + 2 < n ? (at(k - 2) - 8 * at(k - 1) + 8 * at(k + 1) - at(k + 2)) / 12.0 : 0.5 * (at(k + 1) - at(k - 1)); };
    const double y1 = p[0], y2 = p[1], m1 = slope(0), m2 = slope(1);
    c[0] = p[0]; c[1] = (float)m1; c[2] = (float)(3 * (y2 - y1) - 2 * m1 - m2); c[3] = (float)(2 * (y1 - y2) + m1 + m2);
}
inline void cubicRows(const std::vector<float>& y, int nx, std::vector<float>& c) {   // rows of nx points, one cell per point (the last one unused)
    c.assign(y.size() * 4, 0.f);
    for (size_t r = 0; r < y.size() / (size_t)nx; ++r) for (int i = 0; i + 1 < nx; ++i) cubicCell(&y[r * nx + (size_t)i], i, nx, &c[(r * nx + (size_t)i) * 4]);
}
inline double cubicAt(const float* c, double f) { return c[0] + f * (c[1] + f * (c[2] + f * (double)c[3])); }
inline double cubicSlope(const float* c, double f) { return c[1] + f * (2.0 * c[2] + 3.0 * f * c[3]); }   // per unit of f

// first-order antiderivative antialiasing (ADAA) on a row of cubic cells: the exact mean of the interpolant over [ta, tb]
// (index units), from its antiderivative (each cell's quartic plus the running sum of the cells before it, in double).
// Beyond the table's ends the interpolant is held at its end value, and so its antiderivative grows linearly there.
inline void cubicPrefix(const std::vector<float>& c, int nx, std::vector<double>& P) {
    const size_t rows = c.size() / 4 / (size_t)nx; P.assign(rows * (size_t)nx, 0.0);
    for (size_t r = 0; r < rows; ++r) { double s = 0; for (int i = 0; i < nx; ++i) { P[r * nx + (size_t)i] = s;
        if (i + 1 < nx) { const float* q = &c[(r * nx + (size_t)i) * 4]; s += q[0] + q[1] / 2.0 + q[2] / 3.0 + q[3] / 4.0; } } }
}
inline double cubicInt(const float* q, double f) { return f * (q[0] + f * (q[1] / 2.0 + f * (q[2] / 3.0 + f * (q[3] / 4.0)))); }
// the antiderivative of row r at index position t (unclamped)
inline double rowF(const std::vector<float>& c, const std::vector<double>& P, size_t r, int nx, double t) {
    const double tc = clampd(t, 0.0, nx - 1.001); const int i = cellOf(tc); const double f = tc - i;   // (1.3.1) NaN-safe cell (cellOf)
    const float* q = &c[(r * nx + (size_t)i) * 4];
    return P[r * nx + (size_t)i] + cubicInt(q, f) + (t - tc) * cubicAt(q, f);
}
// the mean over [ta, tb] of row r: (F(tb) - F(ta)) / (tb - ta), or the value at the middle when the two are within 1e-6 of a cell
inline double rowMean(const std::vector<float>& c, const std::vector<double>& P, size_t r, int nx, double ta, double tb) {
    const double d = tb - ta;
    if (std::abs(d) < 1e-6) { const double tc = clampd(0.5 * (ta + tb), 0.0, nx - 1.001); const int i = cellOf(tc); return cubicAt(&c[(r * nx + (size_t)i) * 4], tc - i); }
    return (rowF(c, P, r, nx, tb) - rowF(c, P, r, nx, ta)) / d;
}

// (2026-12-25) across the supply's rows a table is read as a quadratic B-spline whose curve goes through every row: three rows a point, value and
// slope both continuous. Until then a straight line between two rows: its slope along the rail jumped at each one (the phase inverter's drain:
// 0.56 to 0.94 where the circuit's rises smoothly), and between them a drain near its triode corner sat up to 118 mV (rms 13) off the exact
// solve; now 36 (4). rowSpline: the rows' weights from the rows' values (y[row][n], solved column by column), kept beside the values themselves;
// the ends go on straight. Row3: where a rail value falls, the three weights and their slopes (per row step)
inline std::vector<float> rowSpline(const std::vector<float>& y, int nr, size_t n = 0) {   // n: values from one row to the next (0: all the rest; else blocks of nr rows, one after another)
    if (!n) n = y.size() / (size_t)nr; const size_t N = n * (size_t)nr; std::vector<float> o(y.size()); std::vector<double> cp((size_t)nr), d((size_t)nr);
    for (size_t b0 = 0; b0 < y.size(); b0 += N) for (size_t e = b0; e < b0 + n; ++e) {   // c[k-1]/8 + 3 c[k]/4 + c[k+1]/8 = y[k]
        cp[0] = 0; d[0] = y[e];
        for (int k = 1; k < nr; ++k) { const bool end = k == nr - 1; const double a = end ? 0 : 0.125, b = end ? 1 : 0.75, w = 1 / (b - a * cp[(size_t)k - 1]); cp[(size_t)k] = a * w; d[(size_t)k] = (y[(size_t)k * n + e] - a * d[(size_t)k - 1]) * w; }
        for (int k = nr - 1; k-- > 0;) d[(size_t)k] -= cp[(size_t)k] * d[(size_t)k + 1];
        for (int k = 0; k < nr; ++k) o[(size_t)k * n + e] = (float)d[(size_t)k]; }
    return o;
}
struct Row3 {
    int k; double w[3], d[3];   // the first of the three rows
    // (m is 1 or more for every number; a NaN's cell 0 would put k at -1, a read outside the table: it takes the first rows, and its weights carry the NaN on)
    Row3(double t, int nr) { const double u = clampd(t, 0.5, nr - 1.501); const int m = std::max(cellOf(u + 0.5), 1); const double g = u - m, a = 0.5 - g, b = 0.5 + g; k = m - 1; w[0] = 0.5 * a * a; w[1] = 0.75 - g * g; w[2] = 0.5 * b * b; d[0] = -a; d[1] = -2 * g; d[2] = b; }
};

// linear interpolation in a uniform table
struct Tab1 {
    std::vector<float> y, c; double x0 = 0, x1 = 1, inv = 1;
    void init(double a, double b, int n) { x0 = a; x1 = b; inv = (n - 1) / (b - a); y.assign((size_t)n, 0.f); }
    void finalize() { cubicRows(y, (int)y.size(), c); }
    double xAt(int i) const { return x0 + i / inv; }
    inline double operator()(double x) const {
        const double t = clampd((x - x0) * inv, 0.0, y.size() - 1.001); const int i = cellOf(t);
        return cubicAt(&c[(size_t)i * 4], t - i);
    }
    inline double slope(double x) const {
        const double t = clampd((x - x0) * inv, 0.0, y.size() - 1.001); const int i = cellOf(t);
        return cubicSlope(&c[(size_t)i * 4], t - i) * inv;   // the curve's own (until 2026-12-25 the cell's mean slope, which steps from cell to cell)
    }
};
// table over (x, r), cubic along x; r is a supply rail: straight between its rows, or smooth (Row3) after finalize(true)
struct Tab2 {
    bool smooth = false;
    // the three rows at (cell i, rail r) as one cubic, and as the cubic of the slope along r (per row)
    inline void sum3(const Row3& R, const double* w, int i, double* q) const {   // (row by row into a local: the compiler makes vectors of it)
        double t[4] = {}; const float* p = &c[((size_t)R.k * nx + i) * 4]; for (int n = 0; n < 3; ++n, p += 4 * (size_t)nx) for (int m = 0; m < 4; ++m) t[m] += w[n] * p[m];
        for (int m = 0; m < 4; ++m) q[m] = t[m];
    }
    inline void blend3(const Row3& R, int i, double* q) const { sum3(R, R.w, i, q); }
    inline void blend3d(const Row3& R, int i, double* q) const { sum3(R, R.d, i, q); }
    static inline double poly(const double* q, double f) { return q[0] + f * (q[1] + f * (q[2] + f * q[3])); }
    static inline double polySlope(const double* q, double f) { return q[1] + f * (2 * q[2] + 3 * f * q[3]); }
    std::vector<float> y, c; double x0 = 0, x1 = 1, r0 = 0, r1 = 1, ix = 1, ir = 1; int nx = 2, nr = 2;
    void init(double a, double b, int n, double ra, double rb, int m) { x0 = a; x1 = b; nx = n; r0 = ra; r1 = rb; nr = m; ix = (n - 1) / (b - a); ir = (m - 1) / (rb - ra); y.assign((size_t)n * m, 0.f); }
    std::vector<double> P;   // the rows' antiderivatives (mean())
    void finalize(bool sm = false) { smooth = sm; cubicRows(sm ? rowSpline(y, nr) : y, nx, c); cubicPrefix(c, nx, P); }
    float& at(int i, int k) { return y[(size_t)k * nx + i]; }
    // the mean of the interpolant over x in [xa, xb] at rail r (first-order ADAA)
    inline double mean(double xa, double xb, double r) const {   // (a move under half a cell: the middle, as Tab3::pairMean)
        if (std::abs(xb - xa) * ix < 0.5) return (*this)(0.5 * (xa + xb), r);
        if (smooth) { double s; return meanEnd(xa, xb, r, s); }
        const double u = clampd((r - r0) * ir, 0.0, nr - 1.001); const int k = cellOf(u); const double g = u - k;
        const double ta = (xa - x0) * ix, tb = (xb - x0) * ix;
        const double lo = rowMean(c, P, (size_t)k, nx, ta, tb), hi = rowMean(c, P, (size_t)k + 1, nx, ta, tb); return lo + g * (hi - lo);
    }
    inline double row0(double x) const {   // a table with one real row (the fixed-rail stages): no rail interpolation
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(t); return cubicAt(&c[(size_t)i * 4], t - i);
    }
    inline double operator()(double x, double r) const {
        if (smooth) { const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(t); double q[4]; blend3(Row3((r - r0) * ir, nr), i, q); return poly(q, t - i); }
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = cellOf(t), k = cellOf(u); const double f = t - i, g = u - k;
        const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx;
        const double lo = cubicAt(a, f), hi = cubicAt(b, f);
        return lo + g * (hi - lo);
    }
    // the value and its slope along x (the interpolant's own derivative)
    inline double withSlope(double x, double r, double& s) const {
        if (smooth) { const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(t); double q[4]; blend3(Row3((r - r0) * ir, nr), i, q); s = polySlope(q, t - i) * ix; return poly(q, t - i); }
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = cellOf(t), k = cellOf(u); const double f = t - i, g = u - k;
        const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx;
        const double sa = cubicSlope(a, f), sb = cubicSlope(b, f); s = (sa + g * (sb - sa)) * ix;
        const double lo = cubicAt(a, f), hi = cubicAt(b, f); return lo + g * (hi - lo);
    }
    // (2026-12-24, speed) the value and both its slopes, along x and along r, from one read
    inline double withSlopes(double x, double r, double& sx, double& sr) const {
        if (smooth) { const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(t); const Row3 R((r - r0) * ir, nr); double q[4], e[4]; blend3(R, i, q); blend3d(R, i, e); sx = polySlope(q, t - i) * ix; sr = poly(e, t - i) * ir; return poly(q, t - i); }
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = cellOf(t), k = cellOf(u); const double f = t - i, g = u - k;
        const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx;
        const double sa = cubicSlope(a, f), sb = cubicSlope(b, f), lo = cubicAt(a, f), hi = cubicAt(b, f);
        sx = (sa + g * (sb - sa)) * ix; sr = (hi - lo) * ir; return lo + g * (hi - lo);
    }
    // (2026-12-24, speed) mean(xa, xb, r) and its slope against the end xb: (f(xb) - mean) / (xb - xa); at a short move f'(mid) / 2. The rail's
    // rows are blended into one cubic a cell first (blend), so it costs the cells once
    inline double meanEnd(double xa, double xb, double r, double& slope) const {
        const Row3 R((r - r0) * ir, smooth ? nr : 3); const double u = clampd((r - r0) * ir, 0.0, nr - 1.001); const int k = smooth ? R.k : cellOf(u); const double g = u - k;
        auto blend = [&](int i, double* q) { if (smooth) { blend3(R, i, q); return; } const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx; for (int m = 0; m < 4; ++m) q[m] = a[m] + g * ((double)b[m] - a[m]); };
        auto at = [](const double* q, double e) { return q[0] + e * (q[1] + e * (q[2] + e * q[3])); };
        const double ta = (xa - x0) * ix, tb = (xb - x0) * ix, cb = clampd(tb, 0.0, nx - 1.001); const int j = cellOf(cb); double B[4]; blend(j, B);
        const double fb = at(B, cb - j); double mean;
        if (std::abs(xb - xa) * ix < 0.5) {   // (as mean(): the middle)
            const double tm = clampd((0.5 * (xa + xb) - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(tm); double M[4]; const double* q = B; if (i != j) { blend(i, M); q = M; }
            mean = at(q, tm - i); if (std::abs(xb - xa) <= 1e-6) { const double e = tm - i; slope = 0.5 * (q[1] + e * (2 * q[2] + 3 * e * q[3])) * ix; return mean; }
        } else {
            const double ca = clampd(ta, 0.0, nx - 1.001); const int i = cellOf(ca); double A[4]; blend(i, A);
            auto in = [](const double* q, double e) { return e * (q[0] + e * (q[1] / 2 + e * (q[2] / 3 + e * (q[3] / 4)))); };
            auto pre = [&](int n) { const double* p = &P[(size_t)k * nx + n]; return smooth ? R.w[0] * p[0] + R.w[1] * p[nx] + R.w[2] * p[2 * nx] : p[0] + g * (p[nx] - p[0]); };
            mean = (pre(j) + in(B, cb - j) + (tb - cb) * fb - (pre(i) + in(A, ca - i) + (ta - ca) * at(A, ca - i))) / (tb - ta);
        }
        slope = (fb - mean) / (xb - xa); return mean;
    }
    // cubic along both axes (Catmull-Rom along x in four rows, then across them)
    inline double bicubic(double x, double r) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = cellOf(t), k = cellOf(u); const double f = t - i, g = u - k;
        auto row = [&](int kk) { return cubicAt(&c[((size_t)kk * nx + i) * 4], f); };
        const double y1 = row(k), y2 = row(k + 1);
        const double y0 = k > 0 ? row(k - 1) : 2 * y1 - y2, y3 = k + 2 < nr ? row(k + 2) : 2 * y2 - y1;
        return y1 + 0.5 * g * (y2 - y0 + g * (2 * y0 - 5 * y1 + 4 * y2 - y3 + g * (3 * (y1 - y2) + y3 - y0)));
    }
};

// run f(k) for k in [0, n) on several threads (table builds: each rail row is independent)
template <class F> inline void parallelRows(int n, F f) {
#ifndef JK_THREADS   // the browser build (WebAssembly without threads): the same rows, one after another
    for (int k = 0; k < n; ++k) f(k);
    return;
#else
#ifdef JK_MAX_THREADS   // a build option (not a design value): cap the table-build threads, e.g. -DJK_MAX_THREADS=1 on a shared machine
    const int nt = std::max(1, std::min({n, (int)std::thread::hardware_concurrency(), JK_MAX_THREADS}));
#else
    const int nt = std::max(1, std::min(n, (int)std::thread::hardware_concurrency()));
#endif
    std::vector<std::thread> th; th.reserve((size_t)nt);
    for (int t = 0; t < nt; ++t) th.emplace_back([&, t] { for (int k = t; k < n; k += nt) f(k); });
    for (auto& x : th) x.join();
#endif
}

// drain current of a J201 with drain load rd to vdd and the source at vs, for gate voltage vg
inline double drainCurrent(double vg, double vs, double vdd, double rd) {
    return rootFP([&](double i) { return i - J201::id(vg - vs, std::max(vdd - rd * i - vs, 0.0)); }, 0.0, std::max(vdd - vs, 0.0) / rd + 1e-12, 1e-18);
}

// the drain node of a J201 with drain load rd to vdd, its source at vs and gate at vg, with its gate-drain junction (the
// netlist's J201 carries it: it conducts when the drain is pulled below the gate, as a phase inverter hammered from a hot
// Master does, and holds the drain there): f(d) = (vdd - d)/rd + igd(vg - d) - id(vg - vs, d - vs) falls with d. Returns the
// drain voltage; ich the channel's current (drain to source), igd the junction's (gate into drain)
inline double drainNode(double vg, double vs, double vdd, double rd, double& ich, double& igd, double* hint = nullptr) {
    auto f = [&](double x) { return (vdd - x) / rd + J201::ig(vg - x) - J201::id(vg - vs, std::max(x - vs, 0.0)); };   // falls with x
    const double lo0 = std::min(vs, vg) - 1.0; double d;
    if (hint && *hint > lo0 && *hint < vdd) {   // (table builds) a bracket grown about the last root
        double w = 1e-3, lo = std::max(lo0, *hint - w), hi = std::min(vdd, *hint + w);
        while (f(lo) < 0 && lo > lo0) { w *= 4; lo = std::max(lo0, *hint - w); }
        while (f(hi) > 0 && hi < vdd) { w *= 4; hi = std::min(vdd, *hint + w); }
        d = rootFP(f, lo, hi, 1e-12);
    } else d = rootFP(f, lo0, vdd, 1e-12);
    if (hint) *hint = d;
    igd = J201::ig(vg - d); ich = (vdd - d) / rd + igd; return d;
}

// common-source stage with an unbypassed source resistor; tabulated over the gate voltage (and, if asked, the rail),
// gate current included in the source node
struct CSStage {
    double rd = 68e3, rs = 4.7e3, vdd = 30, vgOn = 0;   // vgOn: gate voltage above which the junction starts to matter (at vdd)
    // Below vgOn gate() takes the gate as not conducting, which holds at the nominal rail. (1.3) A stage whose rail can be starved
    // (the power-character stage, with Sag in) solves its gate exactly instead (CoupledGate's low flag), so the starved-stage
    // table this held (lowT, behind a lowOn flag nothing set since 662f679) is gone. onRow / vgMin: each rail row's onset.
    std::vector<double> onRow; double vgMin = 0;
    Tab2 td, ts; double vdq = 0, vsq = 0, rout = 50e3; int nr = 1; double rlo = 0, rhi = 0;
    void solve(double vg, double v, double& vd, double& vs) const {
        double idd = 0;
        // below cutoff the source sits a hair under 0 V (the gate's reverse current), so the bracket starts just below 0
        vs = bisect([&](double s) { idd = drainCurrent(vg, s, v, rd); return s / rs - idd - J201::ig(vg - s); }, -1e-3, std::max(v, vg + 1.0), 70);
        idd = drainCurrent(vg, vs, v, rd); vd = v - rd * idd;
    }
    void build(double gLo, double gHi, int n, double railLo = -1, double railHi = -1, int m = 1) {
        rlo = railLo > 0 ? railLo : vdd; rhi = railHi > 0 ? railHi : vdd + 1; nr = m;
        td.init(gLo, gHi, n, rlo, rhi, std::max(m, 2)); ts.init(gLo, gHi, n, rlo, rhi, std::max(m, 2));
        auto fits = [&] {
            for (int q = 0; q < 6; ++q) { const int i = (n - 1) * q / 5, k = m > 1 ? (m - 1) * (q % 3) / 2 : 0; double d, s;
                solve(gLo + (gHi - gLo) * i / (n - 1), m > 1 ? rlo + (rhi - rlo) * k / (m - 1) : vdd, d, s);
                if (!tableIO().fits(td.at(i, k), d, 2e-6) || !tableIO().fits(ts.at(i, k), s, 2e-6)) return false; }
            return true; };
        tableIO().key({1, rd, rs, vdd, gLo, gHi, (double)n, rlo, rhi, (double)m});
        if (tableIO().take(td.y) && tableIO().take(ts.y) && fits()) {}   // replayed (TableIO)
        else if (m > 1) parallelRows(m, [&](int k) {
            const double v = rlo + (rhi - rlo) * k / (m - 1);
            for (int i = 0; i < n; ++i) { double d, s; solve(gLo + (gHi - gLo) * i / (n - 1), v, d, s); td.at(i, k) = (float)d; ts.at(i, k) = (float)s; }
        });
        else {   // one rail: solve the row once, in interleaved slices across the threads, and repeat it as the second row
            parallelRows(16, [&](int t) { for (int i = t; i < n; i += 16) { double d, s; solve(gLo + (gHi - gLo) * i / (n - 1), vdd, d, s); td.at(i, 0) = (float)d; ts.at(i, 0) = (float)s; } });
            for (int i = 0; i < n; ++i) { td.at(i, 1) = td.at(i, 0); ts.at(i, 1) = ts.at(i, 0); }
        }
        tableIO().put(td.y); tableIO().put(ts.y);
        td.finalize(m > 2); ts.finalize(m > 2);
        solve(0, vdd, vdq, vsq);
        // where the junction starts to conduct (vg - vs = 0.3 V)
        vgOn = bisect([&](double g) { double d, s; solve(g, vdd, d, s); return (g - s) - 0.3; }, gLo, gHi, 60);
        // on a stage tabulated over its rail, the same per rail row: a starved stage draws less current, so its source sits
        // lower and its gate conducts sooner (below vgOn)
        onRow.clear(); vgMin = vgOn;
        if (m > 1) {
            std::vector<double> row((size_t)m);
            for (int k = 0; k < m; ++k) { const double v = rlo + (rhi - rlo) * k / (m - 1); row[(size_t)k] = bisect([&](double g) { double d, s; solve(g, v, d, s); return (g - s) - 0.3; }, gLo, gHi, 60); }
            for (int k = 0; k + 1 < m; ++k) onRow.push_back(std::min(row[(size_t)k], row[(size_t)k + 1]));
            onRow.push_back(onRow.back()); for (double v : row) vgMin = std::min(vgMin, v);
        }
        // rout = rd || (drain small-signal resistance with degeneration); computed from a load perturbation
        auto vdLoaded = [&](double rload) { const double rdl = rd * rload / (rd + rload), vth = vdd * rload / (rd + rload);
            double vs = bisect([&](double s) { const double i = bisect([&](double ii) { return ii - J201::id(-s, std::max(vth - rdl * ii - s, 0.0)); }, 0.0, std::max(vth - s, 0.0) / rdl + 1e-12, 60);
                return s / rs - i; }, 0.0, vth, 70);
            const double i = bisect([&](double ii) { return ii - J201::id(-vs, std::max(vth - rdl * ii - vs, 0.0)); }, 0.0, std::max(vth - vs, 0.0) / rdl + 1e-12, 60);
            return vth - rdl * i; };
        const double vOpen = vdLoaded(1e15), vL = vdLoaded(1e6);
        rout = 1e6 * (vOpen / vL - 1);
    }
    inline void at(double vg, double rail, double& vd, double& vs) const { vd = td(vg, rail); vs = ts(vg, rail); }
    inline double drain(double vg, double rail) const { return nr > 1 ? td(vg, rail) : td.row0(vg); }
    inline double drainSlopes(double vg, double rail, double& sg, double& sr) const { return td.withSlopes(vg, rail, sg, sr); }   // and the drain's slopes against the gate and the rail
    inline double drainMean(double va, double vb, double rail) const { return td.mean(va, vb, nr > 1 ? rail : rlo); }   // the mean over the gate moving va -> vb (ADAA)
    // the input capacitance at the bias (gate at 0 V for the preamp stages)
    double inputCap(double vg0) const {
        double d0, s0, d1, s1; solve(vg0, vdd, d0, s0); solve(vg0 + 1e-3, vdd, d1, s1);
        return J201::cin(vg0 - s0, vg0 - d0, std::abs(d1 - d0) / 1e-3, (s1 - s0) / 1e-3);
    }
    // a gate fed from a Thevenin source (v, r), its junction to the source clamping it exactly (bisection on the junction
    // equation, with the source voltage from its exact solve), for building the clamp table below
    double gateExact(double v, double r, double rail) const { return v <= vgOn ? v : gateSolve(v, r, rail, vgOn - 1); }
    double gateSolve(double v, double r, double rail, double lo0) const {
        // (1.3.1) a NaN source, resistance or rail stays NaN (the bracket's bisection would otherwise close on a finite gate and
        // hide the fault from the output guard for good); every finite input solves exactly as before
        if (!(v == v && r == r && rail == rail)) return v + r + rail;
        // f(g) = (v - g)/r - Ig(g - vs(g)) falls with g; Newton inside a shrinking bracket (vs: the exact source solve, tabulated)
        double lo = lo0, hi = v, g = std::min(v, ts(v, rail) + 0.6);
        if (!(g > lo && g < hi)) g = 0.5 * (lo + hi);
        // converged only when the KVL residual (in volts) is nil or the bracket has closed: a Newton step can be tiny far
        // from the root where the junction's slope is huge, so a step that does not halve the residual is a bisection
        double fPrev = 1e300;
        for (int it = 0; it < 200; ++it) {
            const double vgs = g - ts(g, rail), ex = std::exp(std::min(vgs / J201::VT, 80.0));
            const double f = (v - g) / r - J201::IS * (ex - 1);
            if (std::abs(f) * r < 1e-12 || hi - lo < 1e-13) return g;
            if (f > 0) lo = g; else hi = g;
            const double dts = (ts(g + 1e-5, rail) - ts(g - 1e-5, rail)) / 2e-5;   // the source follows the gate a little
            const double df = -1 / r - J201::IS / J201::VT * ex * (1 - dts);
            double n = g - f / df;
            if (!(n > lo && n < hi) || std::abs(f) > 0.5 * fPrev) n = 0.5 * (lo + hi);
            fPrev = std::abs(f); g = n;
        }
        countUnsolved(true); return g;
    }
    // (2026-12-24, speed) the same root from a nearby start (the gate's own prediction), with its slope against v: Newton, the source's
    // value and slope from one read, and a step final once what it leaves, the junction's curvature times its square
    // (s^2 / 2 VT, less where the source resistance shares the slope), is under 1e-12 V. Six steps at most, then gateSolve
    double gateFrom(double v, double r, double rail, double lo0, double start, double& slope) const {
        const double ir = 1 / r; double g = start;
        if (g > lo0 && g <= v) for (int it = 0; it < 6; ++it) {
            double dts; const double vgs = g - ts.withSlope(g, rail, dts), ex = std::exp(std::min(vgs / J201::VT, 80.0)), gj = J201::IS / J201::VT * ex * (1 - dts);
            const double df = ir + gj, st = ((v - g) * ir - J201::IS * (ex - 1)) / df;
            if (!(std::abs(st) < 0.3 && gj >= 0)) break;
            g = std::min(g + (gj > 1e-3 * ir && st > 2 * J201::VT ? 2 * J201::VT : st), v); if (!(g > lo0)) break;   // (from below, the exponential runs ahead of its tangent; the root is never over v)
            if (st * st * gj < 2e-12 * J201::VT * df) { slope = ir / df; return g; }
        }
        g = gateSolve(v, r, rail, lo0);
        double dts; const double vgs = g - ts.withSlope(g, rail, dts), gj = J201::IS / J201::VT * std::exp(std::min(vgs / J201::VT, 80.0)) * (1 - dts);
        slope = ir / (ir + gj); return g;
    }
    // the clamped gate voltage tabulated over the source voltage (and the rail) for one source resistance: rebuilt when
    // that resistance changes (a pot moves), read by linear interpolation every sample
    Tab2 clampT; double clampR = -1, clampV1 = 0, clampSlope = 0;
    void buildClamp(double r, double vmax, int n = 1201) {
        if (r == clampR) return;
        clampR = r; clampV1 = vmax; const int m = std::max(nr, 2);
        clampT.init(vgOn, vmax, n, rlo, rhi, m);
        for (int k = 0; k < m; ++k) { const double v = m > 1 && nr > 1 ? rlo + (rhi - rlo) * k / (m - 1) : vdd;
            for (int i = 0; i < n; ++i) clampT.at(i, k) = (float)gateExact(vgOn + (vmax - vgOn) * i / (n - 1), r, v);
            // a starved row's gate already conducts at vgOn: its first entry is the junction solve too (the plain vgOn
            // there was a 0.67 V step at a 19 V rail)
            if (vgMin < vgOn) clampT.at(0, k) = (float)gateSolve(vgOn, r, v, vgMin - 1); }
        clampT.finalize();
        clampSlope = (clampT(vmax, rlo) - clampT(vmax - 1, rlo));
    }
    inline double gate(double v, double, double rail) const {
        if (v <= vgOn) return v;   // not conducting (the rail is nominal here: a starvable stage solves its gate exactly)
        if (v < clampV1) return clampT(v, rail);
        return clampT(clampV1, rail) + clampSlope * (v - clampV1);
    }
    // for a gate whose source resistance moves with a pot: the clamp tabulated over the source voltage and u = ln r
    // (rows from rLo to rHi, fixed rail), built once; read with cubic interpolation along both, so the pot rebuilds nothing
    void buildClampR(double rLo, double rHi, int rows, double vmax, int n = 1201) {
        clampR = 0; clampV1 = vmax;
        clampT.init(vgOn, vmax, n, std::log(rLo), std::log(rHi), rows);
        auto fits = [&] { for (int q = 0; q < 6; ++q) { const int i = (n - 1) * q / 5, k = (rows - 1) * (q % 3) / 2;
            if (!tableIO().fits(clampT.at(i, k), gateExact(vgOn + (vmax - vgOn) * i / (n - 1), std::exp(clampT.r0 + k / clampT.ir), vdd), 2e-6)) return false; } return true; };
        tableIO().key({2, rd, rs, vdd, vgOn, vmax, (double)n, rLo, rHi, (double)rows});
        if (!(tableIO().take(clampT.y) && fits())) parallelRows(rows, [&](int k) {
            const double r = std::exp(clampT.r0 + k / clampT.ir);
            for (int i = 0; i < n; ++i) clampT.at(i, k) = (float)gateExact(vgOn + (vmax - vgOn) * i / (n - 1), r, vdd);
        });
        tableIO().put(clampT.y);
        clampT.finalize();
    }
    inline double gateU(double v, double u) const {
        if (v <= vgOn) return v;
        if (v < clampV1) return clampT.bicubic(v, u);
        const double a = clampT.bicubic(clampV1, u); return a + (a - clampT.bicubic(clampV1 - 1, u)) * (v - clampV1);
    }
};

// common-source stage with its source resistor bypassed by a capacitor: drain voltage tabulated over (vgs, vs); the
// source voltage is the slow state
struct CSBypassed {
    double rd = 39e3, rs = 1.2e3, cs = 1.5e-6, vdd = 30;
    Tab2 td; double vs = 0, vsq = 0, vdq = 0, kc = 0, rout = 39e3, grd = 0, grs = 0;
    void build(double fs) {
        td.init(-1.6, 0.9, 251, 0.0, 1.6, 33);
        for (int k = 0; k < 33; ++k) for (int i = 0; i < 251; ++i) {
            const double vgs = -1.6 + 2.5 * i / 250, s = 1.6 * k / 32;
            td.at(i, k) = (float)(vdd - rd * drainCurrent(vgs + s, s, vdd, rd));
        }
        td.finalize();
        vsq = bisect([&](double s) { return s / rs - drainCurrent(0, s, vdd, rd); }, 0.0, 1.6, 80);
        vdq = vdd - rd * drainCurrent(0, vsq, vdd, rd); vs = vsBias = vsq; kc = 1 / (cs * fs); grd = 1 / rd; grs = 1 / rs; kBias = 1 - std::exp(-1 / (0.05 * fs));
        const double vgs = -vsq, vds = vdq - vsq, g_ds = (J201::id(vgs, vds + 0.01) - J201::id(vgs, vds - 0.01)) / 0.02;
        rout = rd / (1 + rd * g_ds);
        // the gate's input capacitance at the bias: the source is bypassed (an AC ground above the bypass corner), so Cgs
        // is not bootstrapped; Cgd is multiplied by the drain's gain into rload
        const double gm = (J201::id(vgs + 1e-4, vds) - J201::id(vgs - 1e-4, vds)) / 2e-4, av = gm * (rout * rload / (rout + rload));
        cin = J201::cin(vgs, -vdq, av, 0.0);
    }
    double rload = 10e6, cin = 0, vg = 0;   // rload: what the drain drives (set before build); cin: the gate's capacitance; vg: the last gate voltage
    // (1.3) the gate's junction charge over (vgs, vs), in pC: Cgs0 Q(vgs) + Cgd0 Q(vg - vd), the drain from the table (GateCharge)
    Tab2 tq;
    void buildCharge() {
        using DQ = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>;
        tq.init(-1.6, 0.9, 251, 0.0, 1.6, 33);
        for (int k = 0; k < 33; ++k) for (int i = 0; i < 251; ++i) {
            const double vgs = -1.6 + 2.5 * i / 250, s = 1.6 * k / 32, vd = vdd - rd * drainCurrent(vgs + s, s, vdd, rd); double c1, c2;
            tq.at(i, k) = (float)(1e12 * (rootstock::dsp::j201::Junctions::cgs0 * DQ::exact(vgs, c1) + rootstock::dsp::j201::Junctions::cgd0 * DQ::exact(vgs + s - vd, c2)));
        }
        tq.finalize();
    }
    inline double gateOf(double v, double r) const { return junction(v - vs, r, J201::IS, J201::VT) + vs; }   // the gate from (v, r), nothing committed
    double vsBias = 0, kBias = 0;   // the source's bias for the charge (BypassedQ): vs through a 50 ms one-pole
    // gate fed from (v, r); returns the AC drain voltage
    // (1.3) the bypass cap integrated by the trapezoidal rule, the source node solved within the sample (secant steps) (the drain then
    // read at the new source): until 1.3 forward Euler, whose first-order error (a flat -60 dB re the signal at 8x, four times
    // smaller at 32x) was most of the preamp's difference from the 32x reference; now under -85 dB
    double fPrev = 0;   // the source node's net current at the last sample (the rule's other end)
    inline double tick(double v, double r) {
        // (2026-12-24, speed) Newton from the forward step with the node's own slope d (the table's two slopes, the gate following the source, less
        // where it conducts), the drain carried along its slope with the last step: what a step leaves is the curvature times its square
        // (under 1e-10 V at 1e-5 V), so one evaluation nearly always does
        double vd, dvd, x, gx, d, s = vs + kc * fPrev, fs_;
        auto f = [&](double sn) {
            x = junction(v - sn, r, J201::IS, J201::VT); double ig = 0; gx = 1;   // gx: d x / d (v - s)
            if (x < v - sn) { ig = (v - sn - x) / r; const double gj = (ig + J201::IS) / J201::VT; gx = 1 / (1 + r * gj); }
            double sx, ss; vd = td.withSlopes(x, sn, sx, ss); dvd = ss - gx * sx; d = -dvd * grd - (1 - gx) / r - grs;
            return (vdd - vd) * grd + ig - sn * grs; };
        fs_ = f(s);
        bool ok = false;
        for (int it = 0; it < 8; ++it) {
            const double st = (s - vs - 0.5 * kc * (fPrev + fs_)) / (1 - 0.5 * kc * d);
            s -= st; if (std::abs(st) < 1e-5) { fs_ -= d * st; vd -= dvd * st; x += gx * st; ok = true; break; }
            fs_ = f(s);
        }
        countUnsolved(!ok);
        vs = s; fPrev = fs_; vg = x + vs; vsBias += kBias * (vs - vsBias);
        return vd - vdq;
    }
};

// source follower: source voltage tabulated over the gate voltage (gate below the source: no conduction)
struct Follower {
    double rs = 56e3, vdd = 30, vtop = 0; Tab1 t; double q = 0;   // vtop: the gate table's top (0: vdd)
    void build(double vgq) {
        const double top = vtop > 0 ? vtop : vdd; t.init(0, top, 3001);
        for (int i = 0; i < 3001; ++i) { const double g = top * i / 3000;
            t.y[(size_t)i] = (float)bisect([&](double s) { return s / rs - J201::id(g - s, std::max(vdd - s, 0.0)); }, 0.0, std::max(g + 1.0, 0.5), 70); }
        t.finalize();
        q = t(vgq);
    }
    inline double tick(double vg) const { return t(vg) - q; }
};

// table over (x, c, r): cubic along x, a quadratic spline across c and across the rail's rows r (Row3)
struct Tab3 {
    std::vector<float> y, cf; double x0, ix, c0, ic, r0, ir; int nx, nc, nr;
    std::vector<double> P;   // the rows' antiderivatives along x, for pairMean (built by withPrefix)
    void finalize() { cubicRows(rowSpline(rowSpline(y, nr), nc, (size_t)nx), nx, cf); }
    // (1.3) across c the rows are blended smoothly, not linearly: the pair's drains curve with the feedback gate's swing, and a linear blend's
    // kinks every 0.5 V put the phase inverter's 10-16 kHz products 0.8 dB off ngspice (until 2026-12-25 Catmull-Rom, four rows)
    void withPrefix() { cubicPrefix(cf, nx, P); }
    void init(double xa, double xb, int n, double ca, double cb, int m, double ra, double rb, int l) {
        x0 = xa; nx = n; ix = (n - 1) / (xb - xa); c0 = ca; nc = m; ic = (m - 1) / (cb - ca); r0 = ra; nr = l; ir = (l - 1) / (rb - ra);
        y.assign((size_t)n * m * l, 0.f);
    }
    float& at(int i, int j, int k) { return y[((size_t)k * nc + j) * nx + i]; }
    inline double operator()(double x, double c, double r) const { double s; return withSlope(place(c, r), x, s); }
    // two tables' values, and their means over x in [xa, xb] at (c, r) (first-order ADAA; needs withPrefix); dr (when asked): the slopes along r
    static inline void pair(const Tab3& A, const Tab3& B, double x, double c, double r, double& a, double& b, double* dr = nullptr) { pairMean(A, B, x, x, c, r, a, b, dr); }
    // A move under half a cell reads the interpolant at its middle instead: the mean and the middle differ by f'' dx^2 / 24,
    // far under the tables' own accuracy there, and only the fast moves that alias (a stage flipping within a sample) take
    // the antiderivatives, so the cost stays near a plain read
    static inline void pairMean(const Tab3& A, const Tab3& B, double xa, double xb, double c, double r, double& a, double& b, double* dr = nullptr) {
        const At p = A.place(c, r); double s, d[2]; a = A.meanShift(p, xa, xb, s, d[0]); b = B.meanShift(p, xa, xb, s, d[1]); if (dr) { dr[0] = d[0]; dr[1] = d[1]; }
    }
    // (2026-12-24, speed) one place (c, r) on the other two axes, for any table on this grid: the nine rows it reads, their weights and those of the slope along r.
    // The interpolant along x there is one cubic a cell, the rows' blended by those weights (blend), so its values, slopes, secants and
    // means at several x cost one blend a cell instead of nine cubics a point
    struct At { size_t row[9]; double w[9], d[9]; };
    inline At place(double c, double r) const {
        const Row3 R((r - r0) * ir, nr), S((c - c0) * ic, nc); At a;
        for (int k = 0; k < 3; ++k) for (int q = 0; q < 3; ++q) { const int n = 3 * k + q; a.row[n] = ((size_t)(R.k + k) * nc + (size_t)(S.k + q)) * nx; a.w[n] = S.w[q] * R.w[k]; a.d[n] = S.w[q] * R.d[k]; }
        return a;
    }
    inline void sum(const At& a, const double* w, int i, double* q) const {
        double t[4] = {}; for (int n = 0; n < 9; ++n) { const float* p = &cf[(a.row[n] + (size_t)i) * 4]; for (int m = 0; m < 4; ++m) t[m] += w[n] * p[m]; }
        for (int m = 0; m < 4; ++m) q[m] = t[m];
    }
    inline void blend(const At& a, int i, double* q) const { sum(a, a.w, i, q); }
    // the value, its slope and half its second derivative along x; C keeps the cell's blend for the next x (an iteration rarely leaves the cell)
    struct Cell { int i = -1; double q[4]; };
    inline double withSlope(const At& a, Cell& C, double x, double& dydx, double& half2) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = cellOf(t); const double f = t - i; if (i != C.i) { blend(a, i, C.q); C.i = i; } const double* q = C.q;
        dydx = (q[1] + f * (2 * q[2] + 3 * f * q[3])) * ix; half2 = (q[2] + 3 * f * q[3]) * ix * ix; return q[0] + f * (q[1] + f * (q[2] + f * q[3]));
    }
    inline double withSlope(const At& a, double x, double& dydx) const { Cell C; double h; return withSlope(a, C, x, dydx, h); }
    inline void blendR(const At& a, int i, double* q) const { sum(a, a.d, i, q); }   // the same for the slope along r (per row)
    inline void blend2(const At& a, int i, double* q, double* e) const {   // both, from one read
        double t[4] = {}, u[4] = {}; for (int n = 0; n < 9; ++n) { const float* p = &cf[(a.row[n] + (size_t)i) * 4]; const double w = a.w[n], d = a.d[n]; for (int m = 0; m < 4; ++m) { const double v = p[m]; t[m] += w * v; u[m] += d * v; } }
        for (int m = 0; m < 4; ++m) { q[m] = t[m]; e[m] = u[m]; }
    }
    // the mean over x in [xa, xb] (first-order ADAA, as pairMean), its slope against a shift of both ends (the secant), and its slope along r
    inline double meanShift(const At& p, double xa, double xb, double& slope, double& dr) const {
        const double ta = (xa - x0) * ix, tb = (xb - x0) * ix, d = tb - ta, ca = clampd(ta, 0.0, nx - 1.001), cb = clampd(tb, 0.0, nx - 1.001);
        const int i = cellOf(ca), j = cellOf(cb); const double f = ca - i, g = cb - j; double a[4], b[4], q[4]; const double tm = clampd((0.5 * (xa + xb) - x0) * ix, 0.0, nx - 1.001); const int m = cellOf(tm);
        if (m == i) blend2(p, i, a, q); else { blend(p, i, a); blendR(p, m, q); }
        auto at = [](const double* q, double e) { return q[0] + e * (q[1] + e * (q[2] + e * q[3])); };
        const bool one = i == j && ca == ta && cb == tb; if (i != j) blend(p, j, b); const double* e = i == j ? a : b;
        if (one) slope = (a[1] + a[2] * (f + g) + a[3] * (f * f + f * g + g * g)) * ix;   // the cubic's own secant
        else if (std::abs(d) > 1e-9) slope = (at(e, g) - at(a, f)) / d * ix;
        else slope = (a[1] + f * (2 * a[2] + 3 * f * a[3])) * ix;
        dr = at(q, tm - m) * ir;   // along r: the middle's
        if (std::abs(d) < 0.5) return m == i ? at(a, tm - m) : at(e, tm - m);   // (a move under half a cell: the middle, as pairMean)
        double Pa = 0, Pb = 0; for (int n = 0; n < 9; ++n) { Pa += p.w[n] * P[p.row[n] + (size_t)i]; Pb += p.w[n] * P[p.row[n] + (size_t)j]; }
        auto in = [](const double* q, double e) { return e * (q[0] + e * (q[1] / 2 + e * (q[2] / 3 + e * (q[3] / 4)))); };
        return (Pb + in(e, g) + (tb - cb) * at(e, g) - (Pa + in(a, f) + (ta - ca) * at(a, f))) / d;
    }
    inline double withSlope(double x, double c, double r, double& dydx) const { return withSlope(place(c, r), x, dydx); }
};

// self-biased differential pair (the phase inverter): drains rda / rdb to the rail, sources joined through rb to the
// junction J, rt from J to ground; both gates leak to J through 1M (so at rest they sit at J) and are driven, AC, from
// ground-referenced sources: gate 1 by the signal, gate 2 by the feedback. Tabulated over the gates' difference u, the
// feedback gate's own swing c, and the rail; outputs are the drains' swings around their bias at that rail.
struct DiffPair {
    double rda = 82e3, rdb = 82e3, rb = 1000, rt = 4.7e3;
    // the gates' leaks to the junction J (gate 1: rl1, gate 2: rl2; 0 = none). Their currents join J's node, and gate 1's is
    // part of its current in tg, less the part the drive's network already carries as a linear element (R_PILEAK / (1 - kj),
    // the leak as the junction's small-signal follow bootstraps it): what is left is nil for small signals and becomes the
    // real leak once the pair is driven into cutoff, where the junction stops following (a hot Master: the coupling cap's
    // charge, and so the pair's bias shift, are then the netlist's)
    double rl1 = 0, rl2 = 0;
    // (1.4) the table's spans, fitted to this circuit's swings: over 48 hard settings (every knob to its end, the input to 4x a hot DI) gate 1
    // stays in -1.41..1.10 V and gate 2 in -0.76..0.87 V about rest. (Until 1.4 -30..14 V and +-4 V, an older circuit's: the cells were so
    // coarse that on a sagged rail the drains sat 0.1 V rms, 0.9 V at worst, off the pair's own exact solve, +0.46 dB at 12.7 kHz.)
    static constexpr double U_LO = -3.5, U_HI = 3.5, C_SPAN = 1.125;
    // tq: gate 1's junction charge (pC; Cgs to the tail's source, Cgd to drain A), for GateCharge
    Tab3 ta, tb, tg, tq; Tab1 qa, qb, qj; double rail0 = 33, uOn = 0;   // uOn: below this gate-1 swing its junction current is nil
    // gates at absolute voltages g1, g2: drain voltages and gate 1's junction current
    void solve(double g1, double g2, double v, double& oa, double& ob, double& ig1) const {
        double jj; solveJ(g1, g2, v, oa, ob, ig1, jj);
    }
    // the same, with the junction's voltage jj; ig1 here is gate 1's junction currents (source and drain) and its whole leak
    void solveJ(double g1, double g2, double v, double& oa, double& ob, double& ig1, double& jj) const { double vs; solveJS(g1, g2, v, oa, ob, ig1, jj, vs); }
    void solveJS(double g1, double g2, double v, double& oa, double& ob, double& ig1, double& jj, double& vsOut, double hint = 1e300) const {
        // each drain with its gate-drain junction (drainNode): a gate driven above its drain feeds that drain directly
        double ia = 0, ib = 0, ja = 0, jb = 0, I = 0;
        const double c1 = rl1 > 0 ? 1 / rl1 : 0.0, c2 = rl2 > 0 ? 1 / rl2 : 0.0, den = 1 + rt * (c1 + c2);
        auto jOf = [&](double cur) { return rt * (cur + g1 * c1 + g2 * c2) / den; };
        double ha = 1e300, hb = 1e300; double* pa = hint < 1e299 ? &ha : nullptr; double* pb = hint < 1e299 ? &hb : nullptr;   // the drains' roots, warm
        auto f = [&](double s) {
            drainNode(g1, s, v, rda, ia, ja, pa); drainNode(g2, s, v, rdb, ib, jb, pb);
            I = ia + ib + J201::ig(g1 - s) + J201::ig(g2 - s); return jOf(I) + rb * I - s; };
        double vs;
        if (hint > 1e299) vs = bisect(f, -v, v, 60);
        else {   // (table builds) from the neighbouring cell's root: a bracket grown about it, then Illinois false position (f falls in s)
            double lo = hint - 0.02, hi = hint + 0.02, flo = f(lo), fhi = f(hi), w = 0.02;
            while (flo < 0 && lo > -v) { w *= 2; lo = std::max(-v, hint - w); flo = f(lo); }
            while (fhi > 0 && hi < v) { w *= 2; hi = std::min(v, hint + w); fhi = f(hi); }
            if (!(flo >= 0 && fhi <= 0)) vs = bisect(f, -v, v, 60);
            else { int side = 0; vs = lo;
                for (int it = 0; it < 100 && hi - lo > 1e-13; ++it) {
                    vs = (lo * fhi - hi * flo) / (fhi - flo); if (!(vs > lo && vs < hi)) vs = 0.5 * (lo + hi);
                    const double fv = f(vs); if (fv == 0) break;
                    if (fv > 0) { lo = vs; flo = fv; if (side == 1) fhi *= 0.5; side = 1; } else { hi = vs; fhi = fv; if (side == -1) flo *= 0.5; side = -1; }
                    if (std::abs(fv) < 1e-15) break;
                } }
        }
        oa = drainNode(g1, vs, v, rda, ia, ja); ob = drainNode(g2, vs, v, rdb, ib, jb);
        I = ia + ib + J201::ig(g1 - vs) + J201::ig(g2 - vs); jj = jOf(I); vsOut = vs;
        ig1 = J201::ig(g1 - vs) + ja + (g1 - jj) * c1;
    }
    // the drains and the junction at rest on this rail (one place, three tables on one grid)
    inline void rest(double rail, double& a, double& b, double& j) const {
        const double t = clampd((rail - qa.x0) * qa.inv, 0.0, qa.y.size() - 1.001); const int i = cellOf(t); const double f = t - i; const size_t n = (size_t)i * 4;
        a = cubicAt(&qa.c[n], f); b = cubicAt(&qb.c[n], f); j = cubicAt(&qj.c[n], f);
    }
    // small-signal at the nominal rail: how far the junction follows gate 1 (kj), drain A's gain from gate 1 (av),
    // the source node's follow (as), and the bias voltages that set gate 1's junction capacitances
    double kj = 0, av = 0, as = 0, vgs0 = 0, vgd0 = 0;
    void smallSignal(double v) {
        const double j0 = junction0(v); double a0, b0, g, a1, b1;
        auto vsOf = [&](double g1) { double ia, ib; return bisect([&](double s) { ia = drainCurrent(g1, s, v, rda); ib = drainCurrent(j0, s, v, rdb);
            return (ia + ib + J201::ig(g1 - s) + J201::ig(j0 - s)) * (rt + rb) - s; }, 0.0, v, 70); };
        const double d = 1e-3, s0 = vsOf(j0), s1 = vsOf(j0 + d);
        double jA, jB; solveJ(j0, j0, v, a0, b0, g, jA); solveJ(j0 + d, j0, v, a1, b1, g, jB);
        kj = (jB - jA) / d; as = (s1 - s0) / d; av = std::abs(a1 - a0) / d;
        vgs0 = j0 - s0; vgd0 = j0 - a0;
    }
    double junction0(double v) const {   // the junction at rest, with both gates at it
        return bisect([&](double j) { double a, b, g; const double s = j * (rt + rb) / rt;
            const double ia = drainCurrent(j, s, v, rda), ib = drainCurrent(j, s, v, rdb); (void)a; (void)b; (void)g;
            return (ia + ib) * rt - j; }, 0.0, v * rt / (rt + rb), 70);
    }
    void build(double railLo, double railHi, int m, double nominal) {
        rail0 = nominal; smallSignal(nominal);
        const int NU = 244, NC = 37;   // with 25 rail rows (1 V); tests_add/pair_table_test.cpp holds them to the exact solve
        ta.init(U_LO, U_HI, NU, -C_SPAN, C_SPAN, NC, railLo, railHi, m); tb = ta; tg = ta; tq = ta;
        qa.init(railLo, railHi, m); qb.init(railLo, railHi, m); qj.init(railLo, railHi, m);
        auto& io = tableIO();
        auto fits = [&] { for (int q = 0; q < 8; ++q) {
            const int i = (NU - 1) * (q + 1) / 9, jc = (NC - 1) * (q % 4) / 3, k = (m - 1) * (q % 3) / 2; const double v = railLo + (railHi - railLo) * k / (m - 1), j0 = junction0(v),
                u = U_LO + (U_HI - U_LO) * i / (NU - 1), c = -C_SPAN + 2 * C_SPAN * jc / (NC - 1);
            double a0, b0, g0, a, b, g, jj, vs, c1, c2; solve(j0, j0, v, a0, b0, g0); solveJS(j0 + c + u, j0 + c, v, a, b, g, jj, vs); if (rl1 > 0) g -= (c + u) * (1 - kj) / rl1;
            using DQ = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>; const double g1 = j0 + c + u, cq = 1e12 * (rootstock::dsp::j201::Junctions::cgs0 * DQ::exact(g1 - vs, c1) + rootstock::dsp::j201::Junctions::cgd0 * DQ::exact(g1 - a, c2));
            if (!io.fits(qa.y[(size_t)k], a0, 2e-6) || !io.fits(qb.y[(size_t)k], b0, 2e-6) || !io.fits(qj.y[(size_t)k], j0, 2e-6)
                || !io.fits(ta.at(i, jc, k), a - a0, 2e-6) || !io.fits(tb.at(i, jc, k), b - b0, 2e-6) || !io.fits(tg.at(i, jc, k), g, 1e-12) || !io.fits(tq.at(i, jc, k), cq, 1e-5)) return false; }
            return true; };
        io.key({3, rda, rdb, rb, rt, rl1, rl2, U_LO, U_HI, C_SPAN, (double)NU, (double)NC, railLo, railHi, (double)m, nominal});
        const bool replayed = io.take(ta.y) && io.take(tb.y) && io.take(tg.y) && io.take(tq.y) && io.take(qa.y) && io.take(qb.y) && io.take(qj.y) && fits();
        if (!replayed) parallelRows(m * NC, [&](int row) {
            const int k = row / NC, jc = row % NC;
            const double v = railLo + (railHi - railLo) * k / (m - 1), j0 = junction0(v);
            double a0, b0, g0; solve(j0, j0, v, a0, b0, g0);
            if (jc == 0) { qa.y[(size_t)k] = (float)a0; qb.y[(size_t)k] = (float)b0; qj.y[(size_t)k] = (float)j0; }
            double hint = 1e300;
            for (int i = 0; i < NU; ++i) {
                const double u = U_LO + (U_HI - U_LO) * i / (NU - 1), c = -C_SPAN + 2 * C_SPAN * jc / (NC - 1);
                double a, b, g, jj, vs; solveJS(j0 + c + u, j0 + c, v, a, b, g, jj, vs, hint); hint = vs;
                if (rl1 > 0) g -= (c + u) * (1 - kj) / rl1;   // the linear part of gate 1's leak is the drive network's (see rl1)
                ta.at(i, jc, k) = (float)(a - a0); tb.at(i, jc, k) = (float)(b - b0); tg.at(i, jc, k) = (float)g;
                { using DQ = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>; double c1, c2; const double g1 = j0 + c + u;   // gate 1's junction charge (pC)
                  tq.at(i, jc, k) = (float)(1e12 * (rootstock::dsp::j201::Junctions::cgs0 * DQ::exact(g1 - vs, c1) + rootstock::dsp::j201::Junctions::cgd0 * DQ::exact(g1 - a, c2))); }
            }
        });
        for (auto* y : {&ta.y, &tb.y, &tg.y, &tq.y, &qa.y, &qb.y, &qj.y}) io.put(*y);
        ta.finalize(); tb.finalize(); tg.finalize(); tq.finalize(); qa.finalize(); qb.finalize(); qj.finalize(); ta.withPrefix(); tb.withPrefix();
        // the smallest gate-1 swing (any feedback swing, any rail) at which its junction passes 1 pA
        uOn = 14;
        for (int k = 0; k < m; ++k) for (int jc = 0; jc < NC; ++jc) for (int i = 0; i < NU; ++i)
            if (tg.at(i, jc, k) > 1e-12) { uOn = std::min(uOn, -C_SPAN + 2 * C_SPAN * jc / (NC - 1) + (U_LO + (U_HI - U_LO) * i / (NU - 1))); break; }
        uOn -= 0.25;
    }
    // g1, g2: the gates' AC swings (signal, feedback); AC outputs
    inline void tick(double g1, double g2, double rail, double& oa, double& ob) const { Tab3::pair(ta, tb, g1 - g2, g2, rail, oa, ob); }
    // the same, as the mean over gate 1 moving from g1a to g1b in the sample (gate 2 and the rail held): first-order ADAA, so
    // a drive that flips the pair within a sample does not alias as a step would
    inline void tickMean(double g1a, double g1b, double g2, double rail, double& oa, double& ob, double* dr = nullptr) const { Tab3::pairMean(ta, tb, g1a - g2, g1b - g2, g2, rail, oa, ob, dr); }
    // gate 1 behind a Thevenin source (v0, r), with gate 2 at g2: the voltage that balances gate 1's junction current
    // drop: the previous solve's v0 - gate (the caller keeps it, one per gate): the next solve starts there, since at the
    // oversampled rate the drop barely moves from one sample to the next
    inline double gate(double v0, double r, double g2, double rail, double& drop) const {
        // (1.3.1) a NaN input or start stays NaN, the start poisoned (with a NaN slope the bracket's bisection closed on a finite
        // gate: a fault the output guard never saw); the guard's reset clears it. Every finite input solves exactly as before
        if (!(v0 == v0 && r == r && g2 == g2 && rail == rail && drop == drop)) { drop = v0 + r + g2 + rail + drop; return drop; }
        // (below uOn gate 1's junction is off, but with a leak (rl1) the leak's own part of tg is not: once the pair is cut off the
        // junction stops following and the leak carries the netlist's current, which recharges the coupling cap; only without a
        // leak is the swing under uOn a sure no-current)
        if (v0 < uOn) {   // the junction is off: only the leak's own part, smooth and far weaker than 1 / r, so one Newton step from v0
            if (rl1 <= 0) { drop = 0; return v0; }
            double s; const double i0 = tg.withSlope(tg.place(g2, rail), v0 - g2, s);
            drop = r * i0 / (1 + r * s); return v0 - drop;
        }
        auto ig = [&](double g) { return tg(g - g2, g2, rail); };
        // (1.3) solved exactly at every sample, however small the current. Until 1.3 a gate that would drop under 1 uV across its
        // source returned v0 (and a precomputed bound skipped the table there): that switch, at the microvolt level, put a
        // discontinuous error into gate 1 that the power section amplified, differently at 8x and at 32x (the reference set's
        // music-NMR rows: Red Rocks with the plate +2.8 dB, Gain 0 +11.6 dB, the hot G10 C10 FB10 row -0.7 dB; exact: -25, -35,
        // -27 dB). Its saving was within the timer's noise.
        // Newton on f(g) = (v0 - g)/r - ig(g), falling in g, inside a bracket [lo, hi]: hi = v0 (f < 0 there); lo is found
        // only if a step leaves the bracket. The slope is the table's own (exact for its interpolant), so the steps converge
        // quadratically: after a step under 1e-7 V the root is closer than 1e-12 V
        // f(v0) = -ig(v0): with gate 1 conducting it is negative and the root is under v0; with the leak's current flowing in
        // (the pair cut off) it is positive and the root is above v0
        // (2026-12-24, speed) from the last drop, plain Newton, a step final once what it leaves (the interpolant's own curvature times its
        // square) is under 1e-12 V; the bracketed solve below if it does not settle
        { const Tab3::At at = tg.place(g2, rail); Tab3::Cell C; const double ir = 1 / r; double g = v0 - drop, s, h;
          for (int it = 0; it < 6; ++it) {
              const double ii = tg.withSlope(at, C, g - g2, s, h), G = ir + s, st = ((v0 - g) * ir - ii) / G; if (!(std::abs(st) < 0.1 && s > -0.5 * ir)) break;
              g += st; if (std::abs(h) * st * st < 1e-12 * G && std::abs(st) < 1e-3) { drop = v0 - g; return g; } } }
        const bool above = ig(v0) < 0;
        double lo = above ? v0 : -1e300, hi = above ? 1e300 : v0, g = v0 - drop;
        if (!(g > lo && g < hi)) g = v0;
        double s, ii = tg.withSlope(g - g2, g2, rail, s);
        bool ok = false;
        for (int it = 0; it < 50; ++it) {
            const double f = (v0 - g) / r - ii; if (f > 0) lo = g; else hi = g;
            const double df = -1 / r - s;
            double n = g - f / df;
            if (!(n > lo && n < hi)) {
                if (lo < -1e299) { lo = v0 - 2; while (ig(lo) * r > v0 - lo) lo -= 2; }
                if (hi > 1e299) { hi = v0 + 2; while (ig(hi) * r < v0 - hi) hi += 2; }
                if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            }
            if (std::abs(n - g) < 1e-7) { g = n; ok = true; break; }
            g = n; ii = tg.withSlope(g - g2, g2, rail, s);
        }
        countUnsolved(!ok);
        drop = v0 - g; return g;
    }
};

// a gate fed through a coupling capacitor and a series resistor, with a leak to a bias voltage; the stage's
// junction clamps it exactly (blocking, as in a valve power stage)
// A gate's junction charge in a port solve (1.3; V1, V2a and the phase inverter's gate 1): the stage's tabulated gate charge
// q(vg) (Cgs0 Q(vgs) + Cgd0 Q(vgd), the drain and source following the stage's own solve, so the Miller capacitance is the
// instant's), linearized about a predicted gate voltage into i = gq vg + hq. A gate seen from its network as a Thevenin
// (v0, r) then sees (v0 - r hq, r) / (1 + r gq): solve the junction against that, re-linearize where the gate landed if it is
// more than TOL_V off, and commit. Q is any table reader with a withSlope(v, &dq) (pC, per volt), held by value.
// Integrated by the trapezoidal rule, as these gates' linear capacitances were (their poles, 39-60 kHz at a 384 kHz rate, are not
// stiff, and BDF2's larger in-band error showed at V1's: -0.07 dB and -0.6 deg at 20 kHz against ngspice, where trapezoidal is exact).
template <class Q> struct GateCharge {
    static constexpr double TOL_V = 1e-3;
    Q q;   // the charge table's reader, held by value (an engine's copy, a snapshot or the relay's shadow, needs no rebinding)
    double fs = 0, qa = 0, ia = 0, g1 = 0, g2 = 0, g3 = 0, vgp = 0, qp = 0, ce = 0, gq = 0, hq = 0;
    void reset(double v) { g1 = g2 = g3 = v; double c; qa = 1e-12 * q.withSlope(v, c); ia = 0; }
    inline void linearize(double v) {
        vgp = v; double c; qp = 1e-12 * q.withSlope(v, c); ce = 1e-12 * c;
        gq = 2 * ce * fs; hq = 2 * (qp - ce * vgp - qa) * fs - ia;
    }
    inline void prepare() { linearize(3 * g1 - 3 * g2 + g3); }
    // the Thevenin the junction sees
    inline void thevenin(double v0, double r, double& v, double& rr) const { const double d = 1 / (1 + r * gq); v = (v0 - r * hq) * d; rr = r * d; }
    inline bool near(double g) const { return std::abs(g - vgp) <= TOL_V; }
    inline void commit(double g) { ia = gq * g + hq; qa = qp + ce * (g - vgp); g3 = g2; g2 = g1; g1 = g; }
    // (1.4) the charge's history current, handed to a network's capacitor across the same two nodes (its history: hist -= takeCurrent()).
    // With a history each, the trapezoidal rule leaves a current circling between the two that no node voltage shows and that grew by
    // the same step with every note (35 mA after 60): unheard until the network changed, when an effect came in (-36 dB re the note after 150)
    inline double takeCurrent() { const double i = ia; ia = 0; return i; }
};
// the phase inverter's gate 1: its charge over its swing with gate 2 and the rail where they are this sample
// (2026-12-24, speed) at: those two's place in the table, found once a sample (at2)
struct PairQ {
    const Tab3* t = nullptr; double g2 = 0, rail = 0; Tab3::At at = {};
    inline void at2(double g2_, double rail_) { g2 = g2_; rail = rail_; at = t->place(g2, rail); }
    inline double withSlope(double v, double& s) const { return t->withSlope(at, v - g2, s); }
};
// V1's charge read at the stage's source voltage, smoothed (its bias, not its ripple: against ngspice the ripple read through the
// table put V1's gain 0.02 dB off at every frequency; at the smoothed bias V1 matches to 0.00 dB)
// cpf (1.4): a linear capacitor from the gate to ground (pF), C_GIN, integrated with the junction's charge
struct BypassedQ { const Tab2* t = nullptr; double vs = 0, cpf = 0; inline double withSlope(double v, double& s) const { const double q = t->withSlope(v - vs, vs, s); s += cpf; return q + cpf * v; } };
// a Tab2 read at a fixed second coordinate (a fixed-rail stage's charge over its gate voltage)
struct Tab2At { const Tab2* t = nullptr; double r = 0; inline double withSlope(double x, double& s) const { return t->withSlope(x, r, s); } };

// A phase-inverter drain's capacitance (1.3): the stray/Miller capacitor to ground (C_MILLER) and the JFET's gate-drain junction
// (Cgd, SPICE's depletion charge, its other end at the gate's voltage this sample), behind the drain's resistor R from the pair's
// static drain voltage (the tables'). The node's charge q(vd) = Cm vd - Cgd0 Q(vg - vd) is linearized about a predicted drain voltage
// and integrated by BDF2 (the pole, 180-280 kHz, lies past a 384 kHz rate's Nyquist: L-stable, where the trapezoidal rule would ring),
// so per sample the drain is linear in the static drain: vd = b0 vstatic + z1 (AC, about rest), what the loop's solve needs.
// Until 1.3 the drains had a fixed 1/(2 pi R Cm) pole, and only where the oversampled rate reached it (not at 384 kHz).
struct DrainCharge {
    using DQ = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>;
    static constexpr double CGD0 = rootstock::dsp::j201::Junctions::cgd0;
    double R = 56e3, cm = 10e-12, fs = 0, rest = 0;
    double qa = 0, qb = 0, d1 = 0, d2 = 0, d3 = 0;   // the node's charge at n-1, n-2; the drain (absolute) at n-1..n-3
    double b0 = 1, z1 = 0, vdp = 0, qp = 0, ce = 0, vgNow = 0;
    double charge(double vd, double vg, double& c) const { double cj; const double q = cm * vd - CGD0 * DQ::q(vg - vd, cj); c = cm + CGD0 * cj; return q; }
    void reset(double vdRest, double vgRest) { rest = vdRest; d1 = d2 = d3 = vdRest; double c; qa = qb = charge(vdRest, vgRest, c); b0 = 1; z1 = 0; }
    // this sample's map from the static drain (AC) to the drain (AC), with the gate at vg (absolute)
    inline void prepare(double vg, double vdRest) { rest = vdRest; vgNow = vg; linearize(3 * d1 - 3 * d2 + d3); }
    inline void linearize(double v) {
        vdp = v; qp = charge(vdp, vgNow, ce);
        const double g = 1.5 * ce * fs, h = (1.5 * (qp - ce * vdp) - 2 * qa + 0.5 * qb) * fs, G = 1 / R + g;
        b0 = (1 / R) / G; z1 = b0 * rest - rest - h / G;
    }
    static constexpr double TOL_V = 1e-3;
    // after prepare(): the drain (AC) for this static drain, committed; re-linearized where the drain landed (Newton on the
    // charge) while it lands more than TOL_V from the linearization (a hot Master flips the drain tens of volts in a sample,
    // where the junction's capacitance changes several-fold and a charge kept off its law would drift)
    inline double commit(double vstatic) {
        double vd = b0 * vstatic + z1;
        int it = 0; for (; it < 12 && std::abs(vd + rest - vdp) > TOL_V; ++it) { linearize(vd + rest); vd = b0 * vstatic + z1; }
        countUnsolved(it == 12 && std::abs(vd + rest - vdp) > TOL_V);
        const double va = vd + rest, q = qp + ce * (va - vdp); qb = qa; qa = q; d3 = d2; d2 = d1; d1 = va; return vd;
    }
};

// The gate's junctions (1.3): Cgs to the stage's source and Cgd to its drain, each with SPICE's depletion charge (the J201's card,
// as the netlist's J201MX carries them), integrated by BDF2 (Rootstock junction.h) inside the gate node's solve. The drain and the
// source follow the gate through the stage's own tables, so the gate's charge is q(vg) = Cgs0 Q(vg - vs(vg)) + Cgd0 Q(vg - vd(vg)):
// linearized about a predicted gate voltage it is a conductance and a current, i = 1.5 C' vg / T + h, with C' = Cgs (1 - dvs/dvg)
// + Cgd (1 - dvd/dvg) (the Miller capacitance at the instant's own gain), and the gate's Thevenin carries it. Until 1.3 the gate
// had one linear capacitance at the bias (cg): the netlist's Miller capacitance moves with the drain's swing and the stage's gain,
// which put the power section's 10-16 kHz distortion products 2-3 dB off ngspice. The junction's conduction is solved exactly
// against that Thevenin (the clamp's resistance now moves with the charge's conductance, so no fixed-resistance table).
struct CoupledGate {
    using DQ = rootstock::dsp::DepletionCharge<rootstock::dsp::j201::Junctions>;
    static constexpr double CGS0 = rootstock::dsp::j201::Junctions::cgs0, CGD0 = rootstock::dsp::j201::Junctions::cgd0;
    double rsrc = 80e3, c = 6.8e-9, rg = 220e3, vb = 0.75, cg = 0, h = 0, vc = 0, ic = 0, greq = 0, fs = 0;
    double qa = 0, qb = 0, g1 = 0, g2 = 0, g3 = 0, q0 = 0;   // the charge at n-1, n-2; the gate at n-1..n-3; the charge at rest
    // (1.4) rlag: the drain follows the gate late (tau, its own resistor and capacitance), so the Miller charge has a part in phase with the gate's
    // voltage, rising as the frequency's square: a resistance in series with the charge, A Cgd tau / C^2 (setLag, from the parts: 75k for the
    // power-character stage; the netlist's gate reads 75k from 3 to 20 kHz). vi: the voltage the charge itself sees
    double rlag = 0, gq = 0, hq = 0;
    // Less 15k at 384 kHz for the time step's own loss in the top octave (the one fitted number, from the small-signal null; it falls as the step's square)
    void setLag(const CSStage& st, double cd, double fsi) {   // cd: what the drain drives, besides its own Cgd. Call once the bias (vb) and the charge table are set
        double d, s, d1, s1, k, cap; st.solve(vb, st.vdd, d, s); st.solve(vb + 0.01, st.vdd, d1, s1); DQ::exact(vb - d, k); charge(vb, st.vdd, cap);
        rlag = (d - d1) / 0.01 * CGD0 * k * st.rd * (cd + CGD0 * k) / (cap * cap);
        rlag = std::max(0.0, rlag - 15e3 * (384e3 / fsi) * (384e3 / fsi));
    }
    double vi(double g) const { return g - rlag * (gq * g + hq); }
    double kv = 0, kb = 0, rt = 0, vgp = 0, qp = 0, ce = 0; bool low = false;   // low: Sag in (see clampGate)   // this sample's Thevenin (vth = kv veq + kb, through rt) and the charge's linearization
    void build(double fsi, double fsq) { fs = fsq; h = 1 / (2 * c * fsi); greq = 1 / (rsrc + h); }
    double rth() const { return rt; }
    // the gate's charge (in pC) over the gate voltage and the rail, the drain and source following as the stage's exact solve has
    // them: built once (buildCharge), read with its slope, the capacitance (Miller included) the interpolant's own derivative
    static void buildCharge(const CSStage& st, double gLo, double gHi, int n, Tab2& q) {
        const int m = std::max(st.nr, 2); const bool fixed = st.nr <= 1;   // a fixed-rail stage: two equal rows about its rail
        q.init(gLo, gHi, n, fixed ? st.vdd - 1 : st.rlo, fixed ? st.vdd + 1 : st.rhi, m);
        auto point = [&](int i, int k) { const double v = st.nr > 1 ? st.rlo + (st.rhi - st.rlo) * k / (m - 1) : st.vdd, vg = gLo + (gHi - gLo) * i / (n - 1); double d, s, c1, c2;
            st.solve(vg, v, d, s); return 1e12 * (CGS0 * DQ::exact(vg - s, c1) + CGD0 * DQ::exact(vg - d, c2)); };
        auto fits = [&] { for (int t = 0; t < 6; ++t) { const int i = (n - 1) * t / 5, k = (m - 1) * (t % 2); if (!tableIO().fits(q.at(i, k), point(i, k), 1e-5)) return false; } return true; };
        tableIO().key({4, st.rd, st.rs, st.vdd, gLo, gHi, (double)n, st.rlo, st.rhi, (double)m});
        if (!(tableIO().take(q.y) && fits())) parallelRows(m, [&](int k) { for (int i = 0; i < n; ++i) q.at(i, k) = (float)point(i, k); });
        tableIO().put(q.y);
        q.finalize(m > 2);
    }
    const Tab2* qT = nullptr;
    double charge(double vg, double rail, double& cap) const { const double q = 1e-12 * qT->withSlope(vg, rail, cap); cap *= 1e-12; return q; }
    void reset(double rail) { vc = ic = 0; g1 = g2 = g3 = vb; double cp; q0 = qa = qb = charge(vb, rail, cp); }
    // this sample's companion and Thevenin, from the state only (call once per sample, before peekVth / tick)
    inline void prepare(const CSStage& st, double rail) { linearize(st, 3 * g1 - 3 * g2 + g3, rail); }   // about the quadratic prediction
    inline void linearize(const CSStage& st, double v, double rail) {
        vgp = v; qp = charge(vgp, rail, ce); (void)st;
        gq = 1.5 * ce * fs; hq = (1.5 * (qp - ce * vgp) - 2 * qa + 0.5 * qb) * fs; { const double d = 1 / (1 + rlag * gq); gq *= d; hq *= d; }
        const double G = greq + 1 / rg + gq;
        kv = greq / G; kb = (vb / rg - hq) / G; rt = 1 / G;
    }
    static constexpr double TOL_V = 1e-3;   // re-linearize the charge where the gate landed when it is further than this (Newton on q)
    inline double peekVth(double vsrc) const { return kv * (vsrc - vc - h * ic) + kb; }   // the open-circuit gate for this input, nothing committed
    // the junction's conduction, exact against (v, r); low: the stage may be starved below its nominal rail (Sag in), so its
    // onset reaches down to vgMin
    static inline double clampGate(const CSStage& st, double v, double r, double rail, bool low = false) {
        const double on = low ? std::min(st.vgOn, st.vgMin) : st.vgOn; if (v <= on) return v;
        // under 1 uV across r at v itself: the gate is v (a starved rail's onset region, mostly; one exp, not a Newton)
        if (J201::IS * std::exp(std::min((v - st.ts(v, rail)) / J201::VT, 80.0)) * r < 1e-6) return v;
        return st.gateSolve(v, r, rail, on - 1);
    }
    // the same, warm: from a start near the root; slope: d gate / d v (1 while it does not conduct). The 1 uV test is made on the root's own
    // drop, which is the junction's at v to a few parts in 1e5 there
    static inline double clampFrom(const CSStage& st, double v, double r, double rail, bool low, double start, double& slope) {
        slope = 1; const double on = low ? std::min(st.vgOn, st.vgMin) : st.vgOn; if (v <= on) return v;
        const double g = st.gateFrom(v, r, rail, on - 1, std::min(start, v), slope); if (v - g >= 1e-6) return g;
        slope = 1; return v;
    }
    // gL, vL, sL: the look-ahead's solve against this same linearization (the gate, its Thevenin source, its slope): within 0.2 uV of
    // vL the gate follows along the slope (what that leaves is under 1e-12 V)
    inline double tick(double vsrc, const CSStage& st, double rail, double gL, double vL, double sL) {   // after prepare()
        const double veq = vsrc - vc - h * ic, vth = kv * veq + kb; double sl;
        double g = std::abs(vth - vL) < 2e-7 ? gL + sL * (vth - vL) : clampFrom(st, vth, rt, rail, low, gL, sl);
        int it = 0; for (; it < 8 && std::abs(vi(g) - vgp) > TOL_V; ++it) { linearize(st, vi(g), rail); g = clampFrom(st, kv * veq + kb, rt, rail, low, g, sl); }
        countUnsolved(it == 8 && std::abs(vi(g) - vgp) > TOL_V);
        const double i = (veq - g) * greq;
        vc += h * (i + ic); ic = i;
        const double u = vi(g), q = qp + ce * (u - vgp); qb = qa; qa = q; g3 = g2; g2 = g1; g1 = u;
        return g;
    }
};

} // namespace jk
