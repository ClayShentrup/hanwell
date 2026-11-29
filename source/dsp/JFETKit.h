// JFETKit: the J201 as ngspice models it (level-1 JFET, vendor parameters), and the stages Hanwell is built from:
// common-source stages (source resistor bypassed or not), the source follower, the self-biased differential pair
// (phase inverter) and the coupled gate. Every stage is solved from the device equations once, into tables, and every
// gate that can conduct is clamped by an exact solve of its junction.
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "TubeKit.h"
#include <rootstock/dsp/jfet.h>
#include <rootstock/dsp/junction.h>
#include <cstring>
#include <cstdint>
#if !defined(__EMSCRIPTEN__) || defined(__EMSCRIPTEN_PTHREADS__)
#include <thread>
#define JK_THREADS 1
#endif

namespace jk {
using tk::clampd;

// Fairchild/onsemi J201 (j201.lib): Beta 1.304m, Vto -0.5961, Lambda 2.8m, gate diode Is 114.5f, N 1
struct J201 {
    static constexpr double BETA = 1.304e-3, VTO = -0.5961, LAM = 2.8e-3, IS = 114.5e-15, VT = 0.025852;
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
    // fast path (Rootstock FastParkerSkellern<j201::Measured>, within 4.5e-7 of the exact model; one static instance,
    // about 60 kB of tables) makes the build quicker, which the browser feels most (no threads there).
    static inline double id(double vgs, double vds) { static const rootstock::dsp::FastParkerSkellern<rootstock::dsp::j201::Measured> m; return m.id(vgs, vds); }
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
// solving the phase inverter's grid (the plug-in builds them on its threads, as before). Replay checks each table's size
// against the recorded one and, at the first mismatch (a blob from other sources), stops replaying and computes the rest.
struct TableIO {
    enum Mode { Off, Record, Replay } mode = Off;
    std::vector<float> rec; std::vector<uint32_t> sizes;            // recording
    std::vector<float> src; std::vector<uint32_t> rsz; size_t pos = 0, k = 0;   // replaying
    bool take(std::vector<float>& y) {
        if (mode != Replay) return false;
        if (k >= rsz.size() || rsz[k] != y.size() || pos + y.size() > src.size()) { mode = Off; return false; }
        std::copy(src.begin() + (long)pos, src.begin() + (long)(pos + y.size()), y.begin()); pos += y.size(); ++k; return true;
    }
    void put(const std::vector<float>& y) { if (mode == Record) { rec.insert(rec.end(), y.begin(), y.end()); sizes.push_back((uint32_t)y.size()); } }
    // the blob: "HWT2", the table count, each table's size, then the values: each table's float32 bit patterns XOR'd with their
    // predecessor's (smooth tables share their high bits), split into four byte planes (exact, and it compresses to about a
    // third: the transport's gzip carries it)
    std::vector<unsigned char> blob() const {
        const size_t N = rec.size(); std::vector<uint32_t> u(N); std::memcpy(u.data(), rec.data(), 4 * N);
        for (size_t i = N, t = sizes.size(); t-- > 0;) { const size_t s = sizes[t]; for (size_t j = i - 1; j > i - s; --j) u[j] ^= u[j - 1]; i -= s; }
        std::vector<unsigned char> b(8 + 4 * sizes.size() + 4 * N); std::memcpy(b.data(), "HWT2", 4); const uint32_t n = (uint32_t)sizes.size(); std::memcpy(b.data() + 4, &n, 4);
        std::memcpy(b.data() + 8, sizes.data(), 4 * sizes.size()); unsigned char* d = b.data() + 8 + 4 * sizes.size();
        for (size_t i = 0; i < N; ++i) for (int p = 0; p < 4; ++p) d[(size_t)p * N + i] = (unsigned char)(u[i] >> (8 * p));
        return b;
    }
    bool replayFrom(const unsigned char* b, size_t len) {
        if (len < 8 || std::memcmp(b, "HWT2", 4)) return false; uint32_t n; std::memcpy(&n, b + 4, 4);
        if (len < 8 + 4 * (size_t)n) return false; rsz.resize(n); std::memcpy(rsz.data(), b + 8, 4 * (size_t)n);
        size_t N = 0; for (auto s : rsz) N += s; if (len != 8 + 4 * (size_t)n + 4 * N) return false;
        const unsigned char* d = b + 8 + 4 * (size_t)n; src.resize(N);   // decoded straight into the values (no second copy)
        for (size_t i = 0, t = 0; t < rsz.size(); i += rsz[t++]) { uint32_t prev = 0;
            for (size_t j = i; j < i + rsz[t]; ++j) {
                uint32_t u = (uint32_t)d[j] | (uint32_t)d[N + j] << 8 | (uint32_t)d[2 * N + j] << 16 | (uint32_t)d[3 * N + j] << 24;
                if (j > i) u ^= prev; prev = u; std::memcpy(&src[j], &u, 4); } }
        pos = k = 0; mode = Replay; return true;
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

// The same Catmull-Rom cubic, its coefficients worked out once per cell of a table (after the table is filled:
// finalize()) and kept as floats beside it: y = c0 + f (c1 + f (c2 + f c3)), c0 the point itself. Reading it is one
// 16-byte load and three multiply-adds instead of four loads, the edge tests and the combination of the four points.
// The coefficients are rounded to float as the points are (about 1e-7 of each), so the cubic is the same to that.
inline void cubicCell(const float* p, int i, int n, float* c) {
    const double y0 = i > 0 ? p[-1] : 2.0 * p[0] - p[1], y1 = p[0], y2 = p[1], y3 = i + 2 < n ? p[2] : 2.0 * p[1] - p[0];
    c[0] = p[0]; c[1] = (float)(0.5 * (y2 - y0)); c[2] = (float)(0.5 * (2 * y0 - 5 * y1 + 4 * y2 - y3)); c[3] = (float)(0.5 * (3 * (y1 - y2) + y3 - y0));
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
    const double lo = 0.0, hi = nx - 1.001, tc = t < lo ? lo : (t > hi ? hi : t); const int i = (int)tc; const double f = tc - i;
    const float* q = &c[(r * nx + (size_t)i) * 4];
    return P[r * nx + (size_t)i] + cubicInt(q, f) + (t - tc) * cubicAt(q, f);
}
// the mean over [ta, tb] of row r: (F(tb) - F(ta)) / (tb - ta), or the value at the middle when the two are within 1e-6 of a cell
inline double rowMean(const std::vector<float>& c, const std::vector<double>& P, size_t r, int nx, double ta, double tb) {
    const double d = tb - ta;
    if (std::abs(d) < 1e-6) { const double tm = 0.5 * (ta + tb), tc = tm < 0 ? 0 : (tm > nx - 1.001 ? nx - 1.001 : tm); const int i = (int)tc; return cubicAt(&c[(r * nx + (size_t)i) * 4], tc - i); }
    return (rowF(c, P, r, nx, tb) - rowF(c, P, r, nx, ta)) / d;
}

// linear interpolation in a uniform table
struct Tab1 {
    std::vector<float> y, c; double x0 = 0, x1 = 1, inv = 1;
    void init(double a, double b, int n) { x0 = a; x1 = b; inv = (n - 1) / (b - a); y.assign((size_t)n, 0.f); }
    void finalize() { cubicRows(y, (int)y.size(), c); }
    double xAt(int i) const { return x0 + i / inv; }
    inline double operator()(double x) const {
        const double t = clampd((x - x0) * inv, 0.0, y.size() - 1.001); const int i = (int)t;
        return cubicAt(&c[(size_t)i * 4], t - i);
    }
    inline double slope(double x) const {
        const double t = clampd((x - x0) * inv, 0.0, y.size() - 1.001); const int i = (int)t;
        return (y[(size_t)i + 1] - y[(size_t)i]) * inv;
    }
};
// bilinear table over (x, r): r is a supply rail
struct Tab2 {
    std::vector<float> y, c; double x0 = 0, x1 = 1, r0 = 0, r1 = 1, ix = 1, ir = 1; int nx = 2, nr = 2;
    void init(double a, double b, int n, double ra, double rb, int m) { x0 = a; x1 = b; nx = n; r0 = ra; r1 = rb; nr = m; ix = (n - 1) / (b - a); ir = (m - 1) / (rb - ra); y.assign((size_t)n * m, 0.f); }
    std::vector<double> P;   // the rows' antiderivatives (mean())
    void finalize() { cubicRows(y, nx, c); cubicPrefix(c, nx, P); }
    float& at(int i, int k) { return y[(size_t)k * nx + i]; }
    // the mean of the interpolant over x in [xa, xb] at rail r (first-order ADAA)
    inline double mean(double xa, double xb, double r) const {   // (a move under half a cell: the middle, as Tab3::pairMean)
        if (std::abs(xb - xa) * ix < 0.5) return (*this)(0.5 * (xa + xb), r);
        const double u = clampd((r - r0) * ir, 0.0, nr - 1.001); const int k = (int)u; const double g = u - k;
        const double ta = (xa - x0) * ix, tb = (xb - x0) * ix;
        const double lo = rowMean(c, P, (size_t)k, nx, ta, tb), hi = rowMean(c, P, (size_t)k + 1, nx, ta, tb); return lo + g * (hi - lo);
    }
    inline double row0(double x) const {   // a table with one real row (the fixed-rail stages): no rail interpolation
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001); const int i = (int)t; return cubicAt(&c[(size_t)i * 4], t - i);
    }
    inline double operator()(double x, double r) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = (int)t, k = (int)u; const double f = t - i, g = u - k;
        const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx;
        const double lo = cubicAt(a, f), hi = cubicAt(b, f);
        return lo + g * (hi - lo);
    }
    // the value and its slope along x (the interpolant's own derivative)
    inline double withSlope(double x, double r, double& s) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = (int)t, k = (int)u; const double f = t - i, g = u - k;
        const float* a = &c[((size_t)k * nx + i) * 4]; const float* b = a + 4 * nx;
        const double sa = cubicSlope(a, f), sb = cubicSlope(b, f); s = (sa + g * (sb - sa)) * ix;
        const double lo = cubicAt(a, f), hi = cubicAt(b, f); return lo + g * (hi - lo);
    }
    // cubic along both axes (Catmull-Rom along x in four rows, then across them)
    inline double bicubic(double x, double r) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = (int)t, k = (int)u; const double f = t - i, g = u - k;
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
    const int nt = std::max(1, std::min(n, (int)std::thread::hardware_concurrency()));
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
    // Below vgOn the plain gate() takes the gate as not conducting, which holds at the nominal rail. With lowOn (the Sag pass
    // devices in, so the rail can sit well below nominal) the table lowT (the junction's drop between vgMin, the lowest
    // per-rail-row onset in onRow, and vgOn, for the clamp's source resistance) covers the starved stage; at Sag 0 it stays off.
    std::vector<double> onRow; double vgMin = 0; Tab2 lowT; bool lowOn = false;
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
        if (tableIO().take(td.y) && tableIO().take(ts.y)) {}   // replayed (TableIO)
        else if (m > 1) parallelRows(m, [&](int k) {
            const double v = rlo + (rhi - rlo) * k / (m - 1);
            for (int i = 0; i < n; ++i) { double d, s; solve(gLo + (gHi - gLo) * i / (n - 1), v, d, s); td.at(i, k) = (float)d; ts.at(i, k) = (float)s; }
        });
        else {   // one rail: solve the row once, in interleaved slices across the threads, and repeat it as the second row
            parallelRows(16, [&](int t) { for (int i = t; i < n; i += 16) { double d, s; solve(gLo + (gHi - gLo) * i / (n - 1), vdd, d, s); td.at(i, 0) = (float)d; ts.at(i, 0) = (float)s; } });
            for (int i = 0; i < n; ++i) { td.at(i, 1) = td.at(i, 0); ts.at(i, 1) = ts.at(i, 0); }
        }
        tableIO().put(td.y); tableIO().put(ts.y);
        td.finalize(); ts.finalize();
        solve(0, vdd, vdq, vsq);
        // where the junction starts to conduct (vg - vs = 0.3 V)
        vgOn = bisect([&](double g) { double d, s; solve(g, vdd, d, s); return (g - s) - 0.3; }, gLo, gHi, 60);
        // on a stage tabulated over its rail, the same per rail row: a starved stage draws less current, so its source sits
        // lower and its gate conducts sooner (below vgOn); see lowOn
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
        return g;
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
            // a starved row's gate already conducts at vgOn: its first entry is the junction solve too (the gate stays
            // continuous with lowT below vgOn; the plain vgOn there was a 0.67 V step at a 19 V rail)
            if (vgMin < vgOn) clampT.at(0, k) = (float)gateSolve(vgOn, r, v, vgMin - 1); }
        clampT.finalize();
        clampSlope = (clampT(vmax, rlo) - clampT(vmax - 1, rlo));
        if (!onRow.empty() && vgMin < vgOn) {   // the starved-stage extension: the junction's drop between vgMin and vgOn
            const int nl = 241; lowT.init(vgMin, vgOn, nl, rlo, rhi, m);
            for (int k = 0; k < m; ++k) { const double v = rlo + (rhi - rlo) * k / (m - 1);
                for (int i = 0; i < nl; ++i) { const double s0 = vgMin + (vgOn - vgMin) * i / (nl - 1); lowT.at(i, k) = (float)(s0 - gateSolve(s0, r, v, vgMin - 1)); } }
            lowT.finalize();
        }
    }
    inline double gate(double v, double, double rail) const {
        if (v <= vgOn) {
            // the table itself is the junction's drop, about nothing until the starved gate conducts: no threshold to
            // cross, so the gate stays continuous as the rail moves (a per-row threshold jumped between rows)
            if (!lowOn || onRow.empty() || v <= vgMin) return v;
            return v - lowT(v, rail);
        }
        if (v < clampV1) return clampT(v, rail);
        return clampT(clampV1, rail) + clampSlope * (v - clampV1);
    }
    // for a gate whose source resistance moves with a pot: the clamp tabulated over the source voltage and u = ln r
    // (rows from rLo to rHi, fixed rail), built once; read with cubic interpolation along both, so the pot rebuilds nothing
    void buildClampR(double rLo, double rHi, int rows, double vmax, int n = 1201) {
        clampR = 0; clampV1 = vmax;
        clampT.init(vgOn, vmax, n, std::log(rLo), std::log(rHi), rows);
        if (!tableIO().take(clampT.y)) parallelRows(rows, [&](int k) {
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
    inline double tick(double v, double r) {
        const double x = junction(v - vs, r, J201::IS, J201::VT), ig = x < v - vs ? (v - vs - x) / r : 0.0;
        vg = x + vs;
        const double vd = td(x, vs), idd = (vdd - vd) * grd;
        vs += kc * (idd + ig - vs * grs); vsBias += kBias * (vs - vsBias);
        return vd - vdq;
    }
};

// source follower: source voltage tabulated over the gate voltage (gate below the source: no conduction)
struct Follower {
    double rs = 56e3, vdd = 30; Tab1 t; double q = 0;
    void build(double vgq) {
        t.init(0, vdd, 3001);
        for (int i = 0; i < 3001; ++i) { const double g = vdd * i / 3000;
            t.y[(size_t)i] = (float)bisect([&](double s) { return s / rs - J201::id(g - s, std::max(vdd - s, 0.0)); }, 0.0, std::max(g + 1.0, 0.5), 70); }
        t.finalize();
        q = t(vgq);
    }
    inline double tick(double vg) const { return t(vg) - q; }
};

// trilinear table over (x, c, r)
struct Tab3 {
    std::vector<float> y, cf; double x0, ix, c0, ic, r0, ir; int nx, nc, nr;
    std::vector<double> P;   // the rows' antiderivatives along x, for pairMean (built by withPrefix)
    void finalize() { cubicRows(y, nx, cf); }
    // (1.3) across c the rows are blended by Catmull-Rom (four rows), not linearly: the pair's drains curve with the feedback
    // gate's swing, and a linear blend's kinks every 0.5 V put the phase inverter's 10-16 kHz products 0.8 dB off ngspice
    static inline void crw(double g, double* w) { const double g2 = g * g, g3 = g2 * g; w[0] = 0.5 * (-g3 + 2 * g2 - g); w[1] = 0.5 * (3 * g3 - 5 * g2 + 2); w[2] = 0.5 * (-3 * g3 + 4 * g2 + g); w[3] = 0.5 * (g3 - g2); }
    inline void rows4(int j, int* jj) const { for (int q = 0; q < 4; ++q) jj[q] = std::min(std::max(j - 1 + q, 0), nc - 1); }
    void withPrefix() { cubicPrefix(cf, nx, P); }
    void init(double xa, double xb, int n, double ca, double cb, int m, double ra, double rb, int l) {
        x0 = xa; nx = n; ix = (n - 1) / (xb - xa); c0 = ca; nc = m; ic = (m - 1) / (cb - ca); r0 = ra; nr = l; ir = (l - 1) / (rb - ra);
        y.assign((size_t)n * m * l, 0.f);
    }
    float& at(int i, int j, int k) { return y[((size_t)k * nc + j) * nx + i]; }
    inline double operator()(double x, double c, double r) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((c - c0) * ic, 0.0, nc - 1.001), v = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = (int)t, j = (int)u, k = (int)v; const double f = t - i, g = u - j, h = v - k;
        double w[4]; int jj[4]; crw(g, w); rows4(j, jj);
        auto plane = [&](int kk) { double s = 0; for (int q = 0; q < 4; ++q) s += w[q] * cubicAt(&cf[(((size_t)kk * nc + jj[q]) * nx + i) * 4], f); return s; };
        const double p0 = plane(k), p1 = plane(k + 1); return p0 + h * (p1 - p0);
    }
    // two tables on the same grid read at the same point (the indices found once)
    static inline void pair(const Tab3& A, const Tab3& B, double x, double c, double r, double& a, double& b) {
        const double t = clampd((x - A.x0) * A.ix, 0.0, A.nx - 1.001), u = clampd((c - A.c0) * A.ic, 0.0, A.nc - 1.001), v = clampd((r - A.r0) * A.ir, 0.0, A.nr - 1.001);
        const int i = (int)t, j = (int)u, k = (int)v; const double f = t - i, g = u - j, h = v - k;
        double w[4]; int jj[4]; crw(g, w); A.rows4(j, jj);
        auto plane = [&](const Tab3& T, int kk) { double s = 0; for (int q = 0; q < 4; ++q) s += w[q] * cubicAt(&T.cf[(((size_t)kk * T.nc + jj[q]) * T.nx + i) * 4], f); return s; };
        const double a0 = plane(A, k), a1 = plane(A, k + 1), b0 = plane(B, k), b1 = plane(B, k + 1);
        a = a0 + h * (a1 - a0); b = b0 + h * (b1 - b0);
    }
    // two tables' means over x in [xa, xb] at (c, r) (first-order ADAA; both need withPrefix)
    // A move under half a cell reads the interpolant at its middle instead: the mean and the middle differ by f'' dx^2 / 24,
    // far under the tables' own accuracy there, and only the fast moves that alias (a stage flipping within a sample) take
    // the antiderivatives, so the cost stays near a plain read
    static inline void pairMean(const Tab3& A, const Tab3& B, double xa, double xb, double c, double r, double& a, double& b) {
        if (std::abs(xb - xa) * A.ix < 0.5) { pair(A, B, 0.5 * (xa + xb), c, r, a, b); return; }
        const double u = clampd((c - A.c0) * A.ic, 0.0, A.nc - 1.001), v = clampd((r - A.r0) * A.ir, 0.0, A.nr - 1.001);
        const int j = (int)u, k = (int)v; const double g = u - j, h = v - k, ta = (xa - A.x0) * A.ix, tb = (xb - A.x0) * A.ix;
        double w[4]; int jj[4]; crw(g, w); A.rows4(j, jj); const int nx = A.nx;
        auto m4 = [&](const Tab3& T) {
            double p0 = 0, p1 = 0;
            for (int q = 0; q < 4; ++q) { p0 += w[q] * rowMean(T.cf, T.P, (size_t)k * T.nc + jj[q], nx, ta, tb); p1 += w[q] * rowMean(T.cf, T.P, (size_t)(k + 1) * T.nc + jj[q], nx, ta, tb); }
            return p0 + h * (p1 - p0); };
        a = m4(A); b = m4(B);
    }
    // the same interpolant and its slope along x (the derivative of the Catmull-Rom cubic, blended as the values are)
    inline double withSlope(double x, double c, double r, double& dydx) const {
        const double t = clampd((x - x0) * ix, 0.0, nx - 1.001), u = clampd((c - c0) * ic, 0.0, nc - 1.001), v = clampd((r - r0) * ir, 0.0, nr - 1.001);
        const int i = (int)t, j = (int)u, k = (int)v; const double f = t - i, g = u - j, h = v - k;
        double w[4]; int jj[4]; crw(g, w); rows4(j, jj);
        auto plane = [&](int kk, double& d) { double s = 0; d = 0;
            for (int q = 0; q < 4; ++q) { const float* p = &cf[(((size_t)kk * nc + jj[q]) * nx + i) * 4]; s += w[q] * cubicAt(p, f); d += w[q] * cubicSlope(p, f) * ix; }
            return s; };
        double d0, d1; const double p0 = plane(k, d0), p1 = plane(k + 1, d1);
        dydx = d0 + h * (d1 - d0); return p0 + h * (p1 - p0);
    }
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
    static constexpr double U_LO = -30, U_HI = 14;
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
        // gate 1's swing from U_LO to U_HI: a hot Master drives it to -21 V (harder playing further) (its coupling cap's charge on top of the
        // swing), where the pair is cut off and gate 1's leak current is all the netlist's (see rl1); the table must reach it
        const int NU = 757, NC = 33;   // (1.3) converged: doubling either axis moves the 10-16 kHz products under 1 dB of residual
        ta.init(U_LO, U_HI, NU, -4, 4, NC, railLo, railHi, m); tb = ta; tg = ta; tq = ta;
        qa.init(railLo, railHi, m); qb.init(railLo, railHi, m); qj.init(railLo, railHi, m);
        auto& io = tableIO();
        const bool replayed = io.take(ta.y) && io.take(tb.y) && io.take(tg.y) && io.take(tq.y) && io.take(qa.y) && io.take(qb.y) && io.take(qj.y);
        if (!replayed) parallelRows(m * NC, [&](int row) {
            const int k = row / NC, jc = row % NC;
            const double v = railLo + (railHi - railLo) * k / (m - 1), j0 = junction0(v);
            double a0, b0, g0; solve(j0, j0, v, a0, b0, g0);
            if (jc == 0) { qa.y[(size_t)k] = (float)a0; qb.y[(size_t)k] = (float)b0; qj.y[(size_t)k] = (float)j0; }
            double hint = 1e300;
            for (int i = 0; i < NU; ++i) {
                const double u = U_LO + (U_HI - U_LO) * i / (NU - 1), c = -4 + 8.0 * jc / (NC - 1);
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
            if (tg.at(i, jc, k) > 1e-12) { uOn = std::min(uOn, -4 + 8.0 * jc / (NC - 1) + (U_LO + (U_HI - U_LO) * i / (NU - 1))); break; }
        uOn -= 0.25;
        // per (feedback swing, rail) row, the running maximum of |gate current| along the swing: for the cut-off bounds below
        pmax.assign(tg.y.size(), 0.f);
        for (size_t row = 0; row < tg.y.size() / NU; ++row) { float m = 0; for (int i = 0; i < NU; ++i) { m = std::max(m, std::abs(tg.y[row * NU + i])); pmax[row * NU + i] = m; } }
    }
    // Where gate 1 surely does not conduct, behind a source resistance r: for each cell of (feedback swing, rail), the swing
    // below which every table point the interpolation reads is under half the current that would drop 1 uV across r (the
    // interpolation's weights add to at most 1.25, so the current read there is under the gate() test's 1 uV / r). Below it
    // gate() returns v0 without reading the table, as its test would have.
    std::vector<float> pmax;
    struct Bound { double r = -1; std::vector<double> u; };
    void buildBound(double r, Bound& b) const {
        if (r == b.r) return;
        b.r = r; const int nx = tg.nx, nc = tg.nc, nr = tg.nr; const float T = (float)(0.5e-6 / r);
        std::vector<double> rowU((size_t)nc * nr);
        for (int row = 0; row < nc * nr; ++row) {   // first index above T (pmax rises), then the last cell whose stencil is all below
            const float* p = &pmax[(size_t)row * nx]; const int iT = (int)(std::upper_bound(p, p + nx, T) - p);
            rowU[(size_t)row] = iT >= nx ? 1e300 : tg.x0 + (iT - 2) / tg.ix;
        }
        b.u.assign((size_t)nc * nr, -1e300);
        for (int k = 0; k + 1 < nr; ++k) for (int j = 0; j + 1 < nc; ++j)
            b.u[(size_t)k * nc + j] = std::min({rowU[(size_t)k * nc + j], rowU[(size_t)k * nc + j + 1], rowU[(size_t)(k + 1) * nc + j], rowU[(size_t)(k + 1) * nc + j + 1]});
    }
    inline bool surelyOff(double u, double c, double rail, const Bound& b) const {
        const int j = (int)clampd((c - tg.c0) * tg.ic, 0.0, tg.nc - 1.001), k = (int)clampd((rail - tg.r0) * tg.ir, 0.0, tg.nr - 1.001);
        return u < b.u[(size_t)k * tg.nc + j];
    }
    // g1, g2: the gates' AC swings (signal, feedback); AC outputs
    inline void tick(double g1, double g2, double rail, double& oa, double& ob) const { Tab3::pair(ta, tb, g1 - g2, g2, rail, oa, ob); }
    // the same, as the mean over gate 1 moving from g1a to g1b in the sample (gate 2 and the rail held): first-order ADAA, so
    // a drive that flips the pair within a sample does not alias as a step would
    inline void tickMean(double g1a, double g1b, double g2, double rail, double& oa, double& ob) const { Tab3::pairMean(ta, tb, g1a - g2, g1b - g2, g2, rail, oa, ob); }
    // gate 1 behind a Thevenin source (v0, r), with gate 2 at g2: the voltage that balances gate 1's junction current
    // drop: the previous solve's v0 - gate (the caller keeps it, one per gate): the next solve starts there, since at the
    // oversampled rate the drop barely moves from one sample to the next
    inline double gate(double v0, double r, double g2, double rail, double& drop, const Bound& bound) const {
        // (below uOn gate 1's junction is off, but with a leak (rl1) the leak's own part of tg is not: once the pair is cut off the
        // junction stops following and the leak carries the netlist's current, which recharges the coupling cap; only without a
        // leak is the swing under uOn a sure no-current)
        if (surelyOff(v0 - g2, g2, rail, bound)) { drop = 0; return v0; }
        if (v0 < uOn) {   // the junction is off: only the leak's own part, smooth and far weaker than 1 / r, so one Newton step from v0
            if (rl1 <= 0) { drop = 0; return v0; }
            double s; const double i0 = tg.withSlope(v0 - g2, g2, rail, s);
            drop = r * i0 / (1 + r * s); return v0 - drop;
        }
        auto ig = [&](double g) { return tg(g - g2, g2, rail); };
        // not conducting (under 1 uV across the source): the gate is v0. Tested first when the last solve found no drop;
        // otherwise only if this solve's drop comes out that small (it is then under 1 uV only if that test passes)
        auto off = [&] { return std::abs(ig(v0)) * r < 1e-6; };
        if (std::abs(drop) < 1e-5 && off()) { drop = 0; return v0; }
        // Newton on f(g) = (v0 - g)/r - ig(g), falling in g, inside a bracket [lo, hi]: hi = v0 (f < 0 there); lo is found
        // only if a step leaves the bracket. The slope is the table's own (exact for its interpolant), so the steps converge
        // quadratically: after a step under 1e-7 V the root is closer than 1e-12 V
        // f(v0) = -ig(v0): with gate 1 conducting it is negative and the root is under v0; with the leak's current flowing in
        // (the pair cut off) it is positive and the root is above v0
        const bool above = ig(v0) < 0;
        double lo = above ? v0 : -1e300, hi = above ? 1e300 : v0, g = v0 - drop;
        if (!(g > lo && g < hi)) g = v0;
        double s, ii = tg.withSlope(g - g2, g2, rail, s);
        for (int it = 0; it < 50; ++it) {
            const double f = (v0 - g) / r - ii; if (f > 0) lo = g; else hi = g;
            const double df = -1 / r - s;
            double n = g - f / df;
            if (!(n > lo && n < hi)) {
                if (lo < -1e299) { lo = v0 - 2; while (ig(lo) * r > v0 - lo) lo -= 2; }
                if (hi > 1e299) { hi = v0 + 2; while (ig(hi) * r < v0 - hi) hi += 2; }
                if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            }
            if (std::abs(n - g) < 1e-7) { g = n; break; }
            g = n; ii = tg.withSlope(g - g2, g2, rail, s);
        }
        if (std::abs(v0 - g) < 2e-6 && off()) { drop = 0; return v0; }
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
};
// the phase inverter's gate 1: its charge over its swing with gate 2 and the rail where they are this sample
struct PairQ { const Tab3* t = nullptr; double g2 = 0, rail = 0; inline double withSlope(double v, double& s) const { return t->withSlope(v - g2, g2, rail, s); } };
// V1's charge read at the stage's source voltage, smoothed (its bias, not its ripple: against ngspice the ripple read through the
// table put V1's gain 0.02 dB off at every frequency; at the smoothed bias V1 matches to 0.00 dB)
struct BypassedQ { const Tab2* t = nullptr; double vs = 0; inline double withSlope(double v, double& s) const { return t->withSlope(v - vs, vs, s); } };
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
        for (int it = 0; it < 12 && std::abs(vd + rest - vdp) > TOL_V; ++it) { linearize(vd + rest); vd = b0 * vstatic + z1; }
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
    double kv = 0, kb = 0, rt = 0, vgp = 0, qp = 0, ce = 0; bool low = false;   // low: Sag in (see clampGate)   // this sample's Thevenin (vth = kv veq + kb, through rt) and the charge's linearization
    void build(double fsi) { fs = fsi; h = 1 / (2 * c * fs); greq = 1 / (rsrc + h); }
    double rth() const { return rt; }
    // the gate's charge (in pC) over the gate voltage and the rail, the drain and source following as the stage's exact solve has
    // them: built once (buildCharge), read with its slope, the capacitance (Miller included) the interpolant's own derivative
    static void buildCharge(const CSStage& st, double gLo, double gHi, int n, Tab2& q) {
        const int m = std::max(st.nr, 2); const bool fixed = st.nr <= 1;   // a fixed-rail stage: two equal rows about its rail
        q.init(gLo, gHi, n, fixed ? st.vdd - 1 : st.rlo, fixed ? st.vdd + 1 : st.rhi, m);
        if (!tableIO().take(q.y)) parallelRows(m, [&](int k) { const double v = st.nr > 1 ? st.rlo + (st.rhi - st.rlo) * k / (m - 1) : st.vdd;
            for (int i = 0; i < n; ++i) { const double vg = gLo + (gHi - gLo) * i / (n - 1); double d, s, c1, c2; st.solve(vg, v, d, s);
                q.at(i, k) = (float)(1e12 * (CGS0 * DQ::exact(vg - s, c1) + CGD0 * DQ::exact(vg - d, c2))); } });
        tableIO().put(q.y);
        q.finalize();
    }
    const Tab2* qT = nullptr;
    double charge(double vg, double rail, double& cap) const { const double q = 1e-12 * qT->withSlope(vg, rail, cap); cap *= 1e-12; return q; }
    void reset(double rail) { vc = ic = 0; g1 = g2 = g3 = vb; double cp; q0 = qa = qb = charge(vb, rail, cp); }
    // this sample's companion and Thevenin, from the state only (call once per sample, before peekVth / tick)
    inline void prepare(const CSStage& st, double rail) { linearize(st, 3 * g1 - 3 * g2 + g3, rail); }   // about the quadratic prediction
    inline void linearize(const CSStage& st, double v, double rail) {
        vgp = v; qp = charge(vgp, rail, ce); (void)st;
        const double gq = 1.5 * ce * fs, hq = (1.5 * (qp - ce * vgp) - 2 * qa + 0.5 * qb) * fs, G = greq + 1 / rg + gq;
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
    inline double tick(double vsrc, const CSStage& st, double rail) {   // after prepare()
        const double veq = vsrc - vc - h * ic; double g = clampGate(st, kv * veq + kb, rt, rail, low);
        for (int it = 0; it < 8 && std::abs(g - vgp) > TOL_V; ++it) { linearize(st, g, rail); g = clampGate(st, kv * veq + kb, rt, rail, low); }
        const double i = (veq - g) * greq;
        vc += h * (i + ic); ic = i;
        const double q = qp + ce * (g - vgp); qb = qa; qa = q; g3 = g2; g2 = g1; g1 = g;
        return g;
    }
};

} // namespace jk
