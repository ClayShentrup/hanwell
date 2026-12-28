// TubeKit: filters, Koren 12AX7 triode, nodal networks with trapezoidal companions, bypassed triode stages,
// coupled grids with grid conduction, cathode follower and long-tailed pair. Shared with the Kintsugi amp.
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <cmath>
#include <vector>
#include <array>
#include <algorithm>
#include <functional>

namespace tk {

constexpr double kPi = 3.14159265358979323846;
inline double clampd(double x, double lo, double hi) { return x < lo ? lo : (x > hi ? hi : x); }
// (1.3.1) a table cell from a position already clamped to [0, last cell]: a NaN position (which clampd passes through) gives
// cell 0, where the cast was undefined (INT_MIN on x86: an out-of-bounds read). The fraction t - cell stays NaN, so the NaN
// still reaches the output and the engine's guard, which resets the circuit. Every other position gives the same cell as (int)
inline int cellOf(double t) { return t >= 0 ? (int)t : 0; }
// a 10% log pot: 0.1 at the middle, as 1.2's two straight segments, but without their 9:1 kink there (a one-unit cliff
// from 5 to 6 on every audio-taper knob): the upper half leaves the middle at the lower half's slope and bends up to 1

struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    void set(double nb0, double nb1, double nb2, double na1, double na2) { b0 = nb0; b1 = nb1; b2 = nb2; a1 = na1; a2 = na2; }
    void reset() { z1 = z2 = 0; }
    inline double process(double x) { const double y = b0 * x + z1; z1 = b1 * x - a1 * y + z2; z2 = b2 * x - a2 * y; return y; }
    void firstOrder(double n0, double n1, double d0, double d1, double K) {
        const double n = d0 + d1 * K; set((n0 + n1 * K) / n, (n0 - n1 * K) / n, 0, (d0 - d1 * K) / n, 0);
    }
    void secondOrder(double n0, double n1, double n2, double d0, double d1, double d2, double K) {
        const double n = d0 + d1 * K + d2 * K * K;
        set((n0 + n1 * K + n2 * K * K) / n, (2 * n0 - 2 * n2 * K * K) / n, (n0 - n1 * K + n2 * K * K) / n,
            (2 * d0 - 2 * d2 * K * K) / n, (d0 - d1 * K + d2 * K * K) / n);
    }
    // (1.3.1) every design's corner is held under kMaxCorner x its design rate. A fixed-Hz corner at or past that rate's
    // Nyquist (the amp's 80 kHz pole at 8 x a host rate under 20 kHz; the plate's 6.5 kHz damping at a host rate under 13
    // kHz) made the bilinear prewarp's tan negative: an unstable filter, NaN. What it would shape lies above the host's
    // Nyquist there, which nobody hears. 0.46, not 0.45: the 80 kHz pole is 0.4535 of 8 x 22.05 kHz, so every design at
    // every host rate from 22.05 kHz up keeps its corner exactly (bit-identical to 1.3.0)
    static constexpr double kMaxCorner = 0.46;
#ifdef TK_COUNT_CORNERS   // (tests) how many designs were held under kMaxCorner
    static inline int clamped = 0;
    static double corner(double f, double fs) { clamped += f > kMaxCorner * fs; return std::min(f, kMaxCorner * fs); }
#else
    static double corner(double f, double fs) { return std::min(f, kMaxCorner * fs); }
#endif
    static double prewarp(double f, double fs) { const double w = 2 * kPi * f; return w / std::tan(w / (2 * fs)); }
    void hp2(double f, double Q, double fs) { f = corner(f, fs); const double w = 2 * kPi * f; secondOrder(0, 0, 1, w * w, w / Q, 1, prewarp(f, fs)); }
    void lp2(double f, double Q, double fs) { f = corner(f, fs); const double w = 2 * kPi * f; secondOrder(w * w, 0, 0, w * w, w / Q, 1, prewarp(f, fs)); }
    // (1.3) a low-pass matched to the analog magnitude up to Nyquist (Vicanek, "Matched Second Order Digital Filters", 2016: the
    // analog poles by the impulse-invariant map, the numerator set so |H| equals the analog at 0, at Nyquist and at f0's
    // half-power point). At 384 kHz the bilinear lp2 (prewarped at f) reads 0.16 dB under the analog at 20 kHz per section,
    // which put the cab 0.3 dB under the 32x engine there (the suite's convergence band)
    void lp2m(double f, double Q, double fs) {
        f = corner(f, fs);
        const double w0 = 2 * kPi * f / fs, zt = 1 / (2 * Q), e = std::exp(-zt * w0);
        const double na1 = -2 * e * (zt <= 1 ? std::cos(std::sqrt(1 - zt * zt) * w0) : std::cosh(std::sqrt(zt * zt - 1) * w0)), na2 = e * e;
        const double A0 = (1 + na1 + na2) * (1 + na1 + na2), A1 = (1 - na1 + na2) * (1 - na1 + na2), A2 = -4 * na2;
        const double p1 = std::sin(w0 / 2) * std::sin(w0 / 2), p0 = 1 - p1, p2 = 4 * p0 * p1;
        const double R1 = (A0 * p0 + A1 * p1 + A2 * p2) * Q * Q, B1 = (R1 - A0 * p0) / p1;
        const double nb0 = 0.5 * (std::sqrt(A0) + std::sqrt(std::max(B1, 0.0))); set(nb0, std::sqrt(A0) - nb0, 0, na1, na2);
    }
    void lp1(double f, double fs) { f = corner(f, fs); firstOrder(1, 0, 1, 1 / (2 * kPi * f), prewarp(f, fs)); }
    void hp1(double f, double fs) { f = corner(f, fs); firstOrder(0, 1 / (2 * kPi * f), 1, 1 / (2 * kPi * f), prewarp(f, fs)); }
    void peak(double f0, double gdb, double q, double fs) {
        f0 = corner(f0, fs);
        const double A = std::pow(10.0, gdb / 40), w = 2 * kPi * f0 / fs, al = std::sin(w) / (2 * q), a0 = 1 + al / A;
        set((1 + al * A) / a0, -2 * std::cos(w) / a0, (1 - al * A) / a0, -2 * std::cos(w) / a0, (1 - al / A) / a0);
    }
};

struct Butter8 {   // 8th-order Butterworth low-pass for the oversampling filters
    Biquad s[4];
    void set(double f, double fs) { s[0].lp2(f, 0.5098, fs); s[1].lp2(f, 0.6013, fs); s[2].lp2(f, 0.9000, fs); s[3].lp2(f, 2.5629, fs); }
    void reset() { for (auto& b : s) b.reset(); }
    inline double process(double x) { return s[3].process(s[2].process(s[1].process(s[0].process(x)))); }
};

// ---------------------------------------------------------------- tubes
struct Koren12AX7 {
    static constexpr double MU = 100, EX = 1.4, KG1 = 1060, KP = 600, KVB = 300;
    static double ip(double vgk, double vpk) {   // plate current, amps
        if (vpk <= 0) return 0;
        const double a = KP * (1 / MU + vgk / std::sqrt(KVB + vpk * vpk));
        const double sp = a > 30 ? a : std::log1p(std::exp(a));
        const double e1 = vpk / KP * sp;
        return e1 > 0 ? 2 * std::pow(e1, EX) / KG1 : 0;
    }
    // grid conduction (Koren: diode + 2k): ~v/2k once conducting, quadratic onset
    static constexpr double IGR = 2000, IGC = 0.2;
    static double ig(double v) { return v > 0 ? v * v / (2000 * (v + 0.2)) : 0; }
    static double dig(double v) { return v > 0 ? (v * v + 0.4 * v) / (2000 * (v + 0.2) * (v + 0.2)) : 0; }
};

struct EL84 {   // Duncan Munro 6BQ5/EL84 (duncanamps.com/spice/valves/6bq5.inc, 2004)
    static double egs(double vg2k, double vgk, double vak) { return std::max(vg2k / 19 + vgk + vak / 1400, 0.0); }
    static double ia(double vg2k, double vgk, double vak) {
        if (vak <= 0) return 0;
        const double e = egs(vg2k, vgk, vak);
        return 3.2e-3 * e * std::sqrt(e) * 0.636 * std::atan(vak / 15);
    }
    static double dia(double vg2k, double vgk, double vak) {   // d ia / d vak
        if (vak <= 0) return 0;
        const double e = egs(vg2k, vgk, vak), at = 0.636 * std::atan(vak / 15);
        return 3.2e-3 * (1.5 * std::sqrt(e) / 1400 * at + e * std::sqrt(e) * 0.636 / 15 / (1 + vak * vak / 225));
    }
    // screen current: ~5.5 mA at the datasheet point (Va = Vg2 = 250, 48 mA), rising as the plate bottoms out
    static double is(double vg2k, double vgk, double vak) {
        const double e = egs(vg2k, vgk, vak), at = vak > 0 ? 0.636 * std::atan(vak / 15) : 0;
        return 2.0e-3 * e * std::sqrt(e) * (1.16 - at);
    }
    static double ig(double v) { return v > -1 ? 50e-6 * std::pow(v + 1, 1.5) : 0; }
    static double dig(double v) { return v > -1 ? 75e-6 * std::sqrt(v + 1) : 0; }
};

// ---------------------------------------------------------------- a linear network with controlled sources (1.4: the LM3886 section)
// Modified nodal analysis (node voltages plus one current per VCVS), trapezoidal companions for C and L, solved once per build
// into state-space form: the state is each C's / L's history current, s' = A s + B u and y = C s + D u, for NU inputs (each enters
// as a current into a node, optionally through a conductance: a Norton source) and NY outputs (node voltages). Fixed storage: no
// allocation, so a copy (a channel cloned) is plain. NN nodes, at most KK reactive parts and EMAX parts.
template <int NN, int KK, int NU, int NY>
struct SSNet {
    static constexpr int EMAX = 40, NVMAX = 2, NT = NN + NVMAX;
    struct El { int type, a, b, c, d; double val; };   // 0 R, 1 C, 2 L, 3 VCCS (val (v(c) - v(d)) into a, out of b), 4 VCVS (v(a) - v(b) = val (v(c) - v(d)))
    struct In { int node, u; double g, k; };           // input u into node: conductance g to ground at the node, current k u into it
    El el[EMAX]; In in[2 * NU]; int ne = 0, ni = 0, nv = 0, K = 0, ri[KK] = {}, outs[NY] = {};
    double A[KK][KK] = {}, B[NU][KK] = {}, C[KK][NY] = {}, D[NY][NU] = {}, st[KK] = {}, Cs[NY] = {};   // (2026-12-24, speed) A, B and C by columns: [state or input][row]
    void R(int a, int b, double r) { el[ne++] = {0, a, b, -1, -1, r}; }
    void Cap(int a, int b, double c) { el[ne++] = {1, a, b, -1, -1, c}; }
    void L(int a, int b, double l) { el[ne++] = {2, a, b, -1, -1, l}; }
    void G(int a, int b, int c, int d, double gm) { el[ne++] = {3, a, b, c, d, gm}; }
    void E(int a, int b, int c, int d, double k) { el[ne++] = {4, a, b, c, d, k}; ++nv; }
    void input(int node, int u, double g, double k) { in[ni++] = {node, u, g, k}; }
    void build(double fs) {
        const int n = NN + nv;
        double M[NT][2 * NT] = {};
        auto add = [&](int i, int j, double v) { if (i >= 0 && j >= 0) M[i][j] += v; };
        auto stamp = [&](int a, int b, double g) { add(a, a, g); add(b, b, g); add(a, b, -g); add(b, a, -g); };
        double g[EMAX] = {}; int v = 0; K = 0;
        for (int e = 0; e < ne; ++e) {
            const El& x = el[e];
            if (x.type <= 2) { g[e] = x.type == 0 ? 1 / x.val : x.type == 1 ? 2 * x.val * fs : 1 / (2 * x.val * fs); stamp(x.a, x.b, g[e]); if (x.type) ri[K++] = e; }
            else if (x.type == 3) { add(x.a, x.c, -x.val); add(x.a, x.d, x.val); add(x.b, x.c, x.val); add(x.b, x.d, -x.val); }
            else { const int r = NN + v++; add(x.a, r, 1); add(x.b, r, -1); add(r, x.a, 1); add(r, x.b, -1); add(r, x.c, -x.val); add(r, x.d, x.val); }
        }
        for (int i = 0; i < ni; ++i) add(in[i].node, in[i].node, in[i].g);
        for (int i = 0; i < n; ++i) for (int j = 0; j < n; ++j) M[i][n + j] = (i == j);
        for (int k = 0; k < n; ++k) {
            int pr = k; for (int i = k + 1; i < n; ++i) if (std::abs(M[i][k]) > std::abs(M[pr][k])) pr = i;
            if (pr != k) for (int j = 0; j < 2 * n; ++j) std::swap(M[k][j], M[pr][j]);
            const double piv = M[k][k]; for (int j = 0; j < 2 * n; ++j) M[k][j] /= piv;
            for (int i = 0; i < n; ++i) if (i != k) { const double f = M[i][k]; if (f != 0) for (int j = 0; j < 2 * n; ++j) M[i][j] -= f * M[k][j]; }
        }
        auto solve = [&](const double* rhs, double* X) { for (int i = 0; i < n; ++i) { double t = 0; for (int j = 0; j < n; ++j) t += M[i][n + j] * rhs[j]; X[i] = t; } };
        auto vn = [&](const double* X, int a) { return a >= 0 ? X[a] : 0.0; };
        auto next = [&](const double* X, int j, double sj) {   // part j's next history current (as Network's)
            const El& x = el[ri[j]]; const double vv = vn(X, x.a) - vn(X, x.b);
            return x.type == 1 ? -(2 * g[ri[j]] * vv + sj) : 2 * g[ri[j]] * vv + sj;
        };
        double rhs[NT], X[NT];
        for (int u = 0; u < NU; ++u) {
            for (auto& r : rhs) r = 0;
            for (int i = 0; i < ni; ++i) if (in[i].u == u && in[i].node >= 0) rhs[in[i].node] += in[i].k;
            solve(rhs, X);
            for (int o = 0; o < NY; ++o) D[o][u] = vn(X, outs[o]);
            for (int j = 0; j < K; ++j) B[u][j] = next(X, j, 0);
        }
        for (int k = 0; k < K; ++k) {
            for (auto& r : rhs) r = 0;
            const El& x = el[ri[k]]; if (x.a >= 0) rhs[x.a] -= 1; if (x.b >= 0) rhs[x.b] += 1;
            solve(rhs, X);
            for (int o = 0; o < NY; ++o) C[k][o] = vn(X, outs[o]);
            for (int j = 0; j < K; ++j) A[k][j] = next(X, j, j == k ? 1 : 0);
        }
        for (int k = K; k < KK; ++k) st[k] = 0;
    }
    void reset() { for (auto& x : st) x = 0; }
    // the outputs' state part (C s): once per sample, before the inputs are known
    // (2026-12-24, speed) down the columns, at sizes the compiler knows, so the sums run in vectors; each is taken in the order it was
    // row by row (the same values, to rounding). States past K are nil
    inline void open() { double t[NY] = {}; for (int k = 0; k < KK; ++k) for (int o = 0; o < NY; ++o) t[o] += C[k][o] * st[k]; for (int o = 0; o < NY; ++o) Cs[o] = t[o]; }
    inline double out(int o, const double* u) const { double t = Cs[o]; for (int j = 0; j < NU; ++j) t += D[o][j] * u[j]; return t; }
    inline void commit(const double* u) {
        double ns[KK] = {};
        for (int k = 0; k < KK; ++k) for (int j = 0; j < KK; ++j) ns[j] += A[k][j] * st[k];
        for (int q = 0; q < NU; ++q) for (int j = 0; j < KK; ++j) ns[j] += B[q][j] * u[q];
        for (int j = 0; j < KK; ++j) st[j] = ns[j];
    }
};

// ---------------------------------------------------------------- linear networks (tone stacks, speaker)
// nodal analysis, trapezoidal companions for C and L; one voltage source with series resistance into node 0
template <int N>
struct Network {
    // Solved once per rebuild into state-space form: the state is the trapezoidal history current of each C and L,
    // s' = A s + B vs and out = C s + D vs, so a sample costs K^2 + 2K multiplies (K reactive parts) instead of a full nodal solve.
    // The state survives a rebuild (a pot moving), matched part by part, so turning a knob does not discharge the capacitors.
    struct El { int a, b, type; double val, g = 0, s = 0; };   // type 0 R, 1 C, 2 L; s: history current
    static constexpr int KMAX = 6;
    std::vector<El> el, old; std::vector<char> used;
    double rs = 1;
    int out = N - 1, K = 0, ri[KMAX] = {};
    double A[KMAX * KMAX] = {} /* by columns */, Bv[KMAX] = {}, Cv[KMAX] = {}, D = 0, st[KMAX] = {};
    // up to two current ports: nodes where a nonlinear part draws current I to ground. A port's voltage is its open-circuit
    // value (portOpen) minus the drawn currents through the discretized network's port resistance matrix Z; commit()
    // then applies the currents. Exact for the discretized network (a companion-model solve).
    int np = 0, pn[2] = {-1, -1};
    double Pd[2] = {}, Pv[2][KMAX] = {}, Z[2][2] = {}, Bi[2][KMAX] = {}, Oi[2] = {};
    void ports(int a, int b = -1) { np = 0; if (a >= 0) pn[np++] = a; if (b >= 0) pn[np++] = b; }
    void clear() { for (int k = 0; k < K; ++k) el[(size_t)ri[k]].s = st[k]; old = el; el.clear(); }
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); }
    void C(int a, int b, double c) { el.push_back({a, b, 1, c}); }
    void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    void build(double fs) {
        double M[N * N] = {}, MI[N * N];
        auto stamp = [&](int a, int b, double g) {
            if (a >= 0) M[a * N + a] += g;
            if (b >= 0) M[b * N + b] += g;
            if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; }
        };
        stamp(0, -1, 1 / rs);
        K = 0;
        used.assign(old.size(), 0);   // (1.3) a member, reused: a rebuild runs on the audio thread (every 16 samples in a glide) and must not allocate
        for (size_t n = 0; n < el.size(); ++n) {
            auto& e = el[n];
            e.g = e.type == 0 ? 1 / e.val : (e.type == 1 ? 2 * e.val * fs : 1 / (2 * e.val * fs));
            stamp(e.a, e.b, e.g);
            if (e.type == 0) continue;
            ri[K++] = (int)n; e.s = 0;
            for (size_t o = 0; o < old.size(); ++o)
                if (!used[o] && old[o].type == e.type && old[o].a == e.a && old[o].b == e.b && old[o].val == e.val) { e.s = old[o].s; used[o] = true; break; }
        }
        old.clear();
        double Ag[N * 2 * N];
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) { Ag[i * 2 * N + j] = M[i * N + j]; Ag[i * 2 * N + N + j] = (i == j); }
        for (int k = 0; k < N; ++k) {
            int pr = k; for (int i = k + 1; i < N; ++i) if (std::abs(Ag[i * 2 * N + k]) > std::abs(Ag[pr * 2 * N + k])) pr = i;
            if (pr != k) for (int j = 0; j < 2 * N; ++j) std::swap(Ag[k * 2 * N + j], Ag[pr * 2 * N + j]);
            const double piv = Ag[k * 2 * N + k];
            for (int j = 0; j < 2 * N; ++j) Ag[k * 2 * N + j] /= piv;
            for (int i = 0; i < N; ++i) if (i != k) { const double f = Ag[i * 2 * N + k]; if (f != 0) for (int j = 0; j < 2 * N; ++j) Ag[i * 2 * N + j] -= f * Ag[k * 2 * N + j]; }
        }
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) MI[i * N + j] = Ag[i * 2 * N + N + j];
        // node voltages for a unit source or a unit history current, then each part's next history current
        auto nodes = [&](double vs, int kUnit, double* V, int portUnit = -1) {
            double rhs[N] = {}; rhs[0] = vs / rs;
            if (kUnit >= 0) { const auto& e = el[(size_t)ri[kUnit]]; if (e.a >= 0) rhs[e.a] -= 1; if (e.b >= 0) rhs[e.b] += 1; }
            if (portUnit >= 0) rhs[pn[portUnit]] -= 1;
            for (int i = 0; i < N; ++i) { double t = 0; for (int j = 0; j < N; ++j) t += MI[i * N + j] * rhs[j]; V[i] = t; }
        };
        auto next = [&](const double* V, int j, double sj) {
            const auto& e = el[(size_t)ri[j]];
            const double v = (e.a >= 0 ? V[e.a] : 0) - (e.b >= 0 ? V[e.b] : 0);
            return e.type == 1 ? -(2 * e.g * v + sj) : 2 * e.g * v + sj;
        };
        double V[N];
        nodes(1, -1, V); D = V[out];
        for (int p = 0; p < np; ++p) Pd[p] = V[pn[p]];
        for (int j = 0; j < K; ++j) Bv[j] = next(V, j, 0);
        for (int k = 0; k < K; ++k) {
            nodes(0, k, V); Cv[k] = V[out];
            for (int p = 0; p < np; ++p) Pv[p][k] = V[pn[p]];
            for (int j = 0; j < K; ++j) A[k * KMAX + j] = next(V, j, j == k ? 1 : 0);
        }
        for (int q = 0; q < np; ++q) {
            nodes(0, -1, V, q); Oi[q] = V[out];
            for (int p = 0; p < np; ++p) Z[p][q] = -V[pn[p]];   // port p's voltage falls by Z[p][q] per amp drawn at port q
            for (int j = 0; j < K; ++j) Bi[q][j] = next(V, j, 0);
        }
        for (int k = 0; k < K; ++k) st[k] = el[(size_t)ri[k]].s;
    }
    void reset() { for (auto& e : el) e.s = 0; for (auto& x : st) x = 0; }
    // v + c . st, in the states' order
    inline double dot(double v, const double* c) const {
        if (K > 0) v += c[0] * st[0]; if (K > 1) v += c[1] * st[1]; if (K > 2) v += c[2] * st[2];
        if (K > 3) v += c[3] * st[3]; if (K > 4) v += c[4] * st[4]; if (K > 5) v += c[5] * st[5];
        return v;
    }
    inline double portOpen(int p, double vs) const { return dot(Pd[p] * vs, Pv[p]); }
    // one sample. (2026-12-24, speed) the numbers of states and ports are fixed at compile time in each branch and the matrix runs down its
    // columns (the same values as row by row, to rounding)
    template <int KK, int Q> inline double step(double vs, const double* I) {
        double y = dot(D * vs, Cv), ns[KK + 1] = {};
        for (int q = 0; q < Q; ++q) y += Oi[q] * I[q];
        for (int j = 0; j < KK; ++j) ns[j] = Bv[j] * vs;
        for (int k = 0; k < KK; ++k) for (int j = 0; j < KK; ++j) ns[j] += A[k * KMAX + j] * st[k];
        for (int q = 0; q < Q; ++q) for (int j = 0; j < KK; ++j) ns[j] += Bi[q][j] * I[q];
        for (int j = 0; j < KK; ++j) st[j] = ns[j];
        return y;
    }
    template <int Q> inline double stepK(double vs, const double* I) {
        switch (K) { case 0: return step<0, Q>(vs, I); case 1: return step<1, Q>(vs, I); case 2: return step<2, Q>(vs, I); case 3: return step<3, Q>(vs, I);
            case 4: return step<4, Q>(vs, I); case 5: return step<5, Q>(vs, I); default: return step<6, Q>(vs, I); }
    }
    inline double commit(double vs, const double* I) { return np == 0 ? stepK<0>(vs, I) : np == 1 ? stepK<1>(vs, I) : stepK<2>(vs, I); }
    inline double process(double vs) { return stepK<0>(vs, nullptr); }
};

// ---------------------------------------------------------------- preamp triode stage (plate load, bypassed cathode)
// The plate voltage for a given grid-cathode voltage and cathode voltage comes from a table solved from the Koren model;
// the cathode voltage itself is a slow state (Rk || Ck), so bias shift with signal is modelled.
struct TriodeStage {
    double B = 290, Ra = 100e3, Rk = 1500, Ck = 25e-6, idle = 0;   // idle: a second triode sharing the cathode (AC30 V1)
    static constexpr int NG = 241, NK = 17;
    static constexpr double G0 = -14, G1 = 4, K1 = 8;
    std::vector<float> tab;
    double vk = 0, vkq = 0, vpq = 0, rout = 50e3, kc = 0;
    double solveVp(double vgk, double vk_) const {   // B - Ra ip(vgk, vp - vk) = vp
        double lo = vk_, hi = B;
        for (int it = 0; it < 50; ++it) { const double m = 0.5 * (lo + hi); if (B - Ra * Koren12AX7::ip(vgk, m - vk_) > m) lo = m; else hi = m; }
        return 0.5 * (lo + hi);
    }
    void build(double fs) {
        tab.resize(NG * NK);
        for (int k = 0; k < NK; ++k) for (int g = 0; g < NG; ++g)
            tab[k * NG + g] = (float)solveVp(G0 + (G1 - G0) * g / (NG - 1), K1 * k / (NK - 1));
        // DC operating point: vk = Rk (ip + idle current)
        double lo = 0, hi = 6;
        for (int it = 0; it < 60; ++it) {
            const double m = 0.5 * (lo + hi), vp = solveVp(-m, m);
            const double i = (B - vp) / Ra * (idle > 0 ? 2 : 1);
            if (i * Rk > m) lo = m; else hi = m;
        }
        vkq = 0.5 * (lo + hi); vk = vkq; vpq = solveVp(-vkq, vkq);
        // output resistance Ra || rp at the operating point
        const double d = 0.5, i1 = Koren12AX7::ip(-vkq, vpq - vkq + d), i0 = Koren12AX7::ip(-vkq, vpq - vkq - d);
        const double rp = 2 * d / std::max(i1 - i0, 1e-12);
        rout = Ra * rp / (Ra + rp);
        kc = 1 / (Ck * fs);
    }
    double lam = 1;   // supply / nominal supply: a stage on a sagging supply is, to ~1%, a scaled copy of itself
    inline double plate(double vgk) const { return plateAt(vgk, vk); }
    inline double plateAt(double vgk, double vkx) const {   // bilinear lookup
        const double gx = clampd((vgk - G0) / (G1 - G0) * (NG - 1), 0, NG - 1.001), kx = clampd(vkx / K1 * (NK - 1), 0, NK - 1.001);
        const int gi = cellOf(gx), ki = cellOf(kx); const double gf = gx - gi, kf = kx - ki;
        const float* r0 = &tab[ki * NG]; const float* r1 = r0 + NG;
        const double a = r0[gi] + gf * (r0[gi + 1] - r0[gi]), b = r1[gi] + gf * (r1[gi + 1] - r1[gi]);
        return a + kf * (b - a);
    }
    // vg: total grid voltage (DC 0); returns AC plate voltage
    inline double tick(double vg, double ig) {
        const double l = lam, vks = vk / l, vgk = vg - vk, vp = l * plateAt(vgk / l, vks);
        const double ip = std::max((l * B - vp) / Ra, 0.0);
        const double iid = idle > 0 ? std::max((l * B - l * plateAt(-vks, vks)) / Ra, 0.0) : 0;
        vk += kc * (ip + iid + ig - vk / Rk);
        return vp - l * vpq;
    }
};

// DC-coupled cathode follower (AC30 Top Boost V2b): cathode voltage for a given grid (= previous plate) voltage, tabulated
struct CathodeFollower {
    double B = 290, Rk = 56e3; static constexpr int NV = 601; std::vector<float> tab; double q = 0, vq = 0;
    double solve(double vg) const {
        double lo = 0, hi = std::max(vg + 5, 1.0);
        for (int it = 0; it < 50; ++it) {
            const double m = 0.5 * (lo + hi), i = Koren12AX7::ip(vg - m, B - m) + Koren12AX7::ig(vg - m);
            if (i * Rk > m) lo = m; else hi = m;
        }
        return 0.5 * (lo + hi);
    }
    void build(double vgq) { tab.resize(NV); for (int i = 0; i < NV; ++i) tab[i] = (float)solve(B * i / (NV - 1)); vq = vgq; q = solve(vgq); }
    double lam = 1;
    inline double tick(double vac) const { return lam * tick1(vac / lam); }
    inline double tick1(double vac) const {   // AC in (around the quiescent plate), AC out, at the nominal supply
        const double x = clampd((vq + vac) / B * (NV - 1), 0, NV - 1.001); const int i = cellOf(x); const double f = x - i;
        return tab[i] + f * (tab[i + 1] - tab[i]) - q;
    }
};

// grid conduction, i = x^2 / (R (x + c)) (Koren's diode + series R), against a linear source i = alpha - beta x is a quadratic:
// (1 + R beta) x^2 + R (beta c - alpha) x - R alpha c = 0. Its positive root, in the cancellation-free form.
inline double gridRoot(double alpha, double beta, double R, double c) {
    const double qa = 1 + R * beta, qb = R * (beta * c - alpha), qc = -R * alpha * c;
    const double sq = std::sqrt(qb * qb - 4 * qa * qc);
    return qb >= 0 ? 2 * qc / (-qb - sq) : (-qb + sq) / (2 * qa);
}

// grid fed through a coupling capacitor: source (vs, Rs) -> C -> grid; grid leak Rg to ground; grid current to the cathode
template <class Tube>
struct CoupledGrid {
    double Rs = 50e3, C = 22e-9, Rg = 1e6, h = 0, vc = 0, ic = 0, ig = 0;
    void build(double fs) { h = 1 / (2 * C * fs); }
    void reset() { vc = ic = ig = 0; }
    inline double tick(double vs, double vk, double gridOn) {   // gridOn: vgk where conduction starts (0 for 12AX7 and EL34)
        const double veq = vs - vc - h * ic, req = Rs + h;
        double vg = veq * Rg / (req + Rg);
        ig = 0;
        if (vg - vk > gridOn) {
            if constexpr (requires { Tube::IGR; }) {
                const double beta = 1 / req + 1 / Rg, alpha = (veq - vk) / req - vk / Rg;
                const double x = gridRoot(alpha, beta, Tube::IGR, Tube::IGC);
                vg = vk + x; ig = Tube::ig(x);
            } else {
                double lo = vk + gridOn, hi = vg; vg = 0.5 * (lo + hi);
                for (int it = 0; it < 12; ++it) {
                    const double f = (veq - vg) / req - vg / Rg - Tube::ig(vg - vk), df = -1 / req - 1 / Rg - Tube::dig(vg - vk);
                    if (f > 0) lo = vg; else hi = vg;
                    double n = vg - f / df; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
                    if (std::abs(n - vg) < 1e-7) { vg = n; break; }
                    vg = n;
                }
                ig = Tube::ig(vg - vk);
            }
        }
        const double i = (veq - vg) / req;
        vc += h * (i + ic); ic = i;
        return vg;
    }
};

// grid fed from a Thevenin source without a capacitor (after a pot): clamps by grid current
inline double gridClamp(double v, double rth, double vk) {
    if (v - vk <= 0) return v;
    return vk + gridRoot((v - vk) / rth, 1 / rth, Koren12AX7::IGR, Koren12AX7::IGC);
}

// ---------------------------------------------------------------- 12AX7 long-tailed-pair phase inverter (static, tabulated)
struct LTP {
    double B = 300, RaA = 100e3, RaB = 100e3, Rb = 1200, Rt = 47e3;
    static constexpr int NV = 801; static constexpr double V0 = -80, V1 = 80;
    std::vector<float> ta, tb; double qa = 0, qb = 0;
    static double vpFor(double vgk, double vk, double B, double Ra) {
        double lo = vk, hi = B;
        for (int it = 0; it < 45; ++it) { const double m = 0.5 * (lo + hi); if (B - Ra * Koren12AX7::ip(vgk, m - vk) > m) lo = m; else hi = m; }
        return 0.5 * (lo + hi);
    }
    double vb0 = 0;   // quiescent bias-node voltage (both grids sit here through 1M; grid 2 is AC-grounded by a cap)
    void tail(double ga, double gb, double& va, double& vb) const {   // grid voltages given; solve the tail current
        double lo = 0, hi = B / Rt;
        for (int it = 0; it < 45; ++it) {
            const double it_ = 0.5 * (lo + hi), vk = it_ * (Rt + Rb);
            const double pa = vpFor(ga - vk, vk, B, RaA), pb = vpFor(gb - vk, vk, B, RaB);
            const double sum = (B - pa) / RaA + (B - pb) / RaB;
            if (sum > it_) lo = it_; else hi = it_;
        }
        const double it_ = 0.5 * (lo + hi), vk = it_ * (Rt + Rb);
        va = vpFor(ga - vk, vk, B, RaA); vb = vpFor(gb - vk, vk, B, RaB);
    }
    void solve(double vin, double& va, double& vb) const { tail(vb0 + vin, vb0, va, vb); }
    void findBias() {   // grids return to the junction of Rb and Rt: vb0 = I * Rt with I solved self-consistently
        double lo = 0, hi = B;
        for (int it = 0; it < 50; ++it) {
            const double g = 0.5 * (lo + hi); double a, b; tail(g, g, a, b);
            const double i = (B - a) / RaA + (B - b) / RaB;
            if (i * Rt > g) lo = g; else hi = g;
        }
        vb0 = 0.5 * (lo + hi);
    }
    void build() {
        findBias();
        ta.resize(NV); tb.resize(NV);
        for (int i = 0; i < NV; ++i) { double a, b; solve(V0 + (V1 - V0) * i / (NV - 1), a, b); ta[i] = (float)a; tb[i] = (float)b; }
        solve(0, qa, qb);
    }
    inline void tick(double vin, double& oa, double& ob) const {   // AC outputs; oa inverts, ob follows
        const double x = clampd((vin - V0) / (V1 - V0) * (NV - 1), 0, NV - 1.001); const int i = cellOf(x); const double f = x - i;
        oa = ta[i] + f * (ta[i + 1] - ta[i]) - qa; ob = tb[i] + f * (tb[i + 1] - tb[i]) - qb;
    }
};


} // namespace tk
