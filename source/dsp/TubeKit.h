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
inline double taperA(double x) { return x <= 0.5 ? 0.2 * x : 0.1 + 1.8 * (x - 0.5); }   // 10% log pot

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
    static double prewarp(double f, double fs) { const double w = 2 * kPi * f; return w / std::tan(w / (2 * fs)); }
    void hp2(double f, double Q, double fs) { const double w = 2 * kPi * f; secondOrder(0, 0, 1, w * w, w / Q, 1, prewarp(f, fs)); }
    void lp2(double f, double Q, double fs) { const double w = 2 * kPi * f; secondOrder(w * w, 0, 0, w * w, w / Q, 1, prewarp(f, fs)); }
    void lp1(double f, double fs) { firstOrder(1, 0, 1, 1 / (2 * kPi * f), prewarp(f, fs)); }
    void hp1(double f, double fs) { firstOrder(0, 1 / (2 * kPi * f), 1, 1 / (2 * kPi * f), prewarp(f, fs)); }
    void peak(double f0, double gdb, double q, double fs) {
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

// ---------------------------------------------------------------- linear networks (tone stacks, speaker)
// nodal analysis, trapezoidal companions for C and L; one voltage source with series resistance into node 0
template <int N>
struct Network {
    struct El { int a, b, type; double val, g = 0, v = 0, i = 0; };   // type 0 R, 1 C, 2 L
    std::vector<El> el;
    double rs = 1, MI[N * N] = {};
    int out = N - 1;
    void clear() { el.clear(); }
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); }
    void C(int a, int b, double c) { el.push_back({a, b, 1, c}); }
    void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    void build(double fs) {   // keeps element states; call again after a pot moves
        double M[N * N] = {};
        auto stamp = [&](int a, int b, double g) {
            if (a >= 0) M[a * N + a] += g;
            if (b >= 0) M[b * N + b] += g;
            if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; }
        };
        stamp(0, -1, 1 / rs);
        for (auto& e : el) {
            e.g = e.type == 0 ? 1 / e.val : (e.type == 1 ? 2 * e.val * fs : 1 / (2 * e.val * fs));
            stamp(e.a, e.b, e.g);
        }
        double A[N * 2 * N];
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) { A[i * 2 * N + j] = M[i * N + j]; A[i * 2 * N + N + j] = (i == j); }
        for (int k = 0; k < N; ++k) {
            int pr = k; for (int i = k + 1; i < N; ++i) if (std::abs(A[i * 2 * N + k]) > std::abs(A[pr * 2 * N + k])) pr = i;
            if (pr != k) for (int j = 0; j < 2 * N; ++j) std::swap(A[k * 2 * N + j], A[pr * 2 * N + j]);
            const double piv = A[k * 2 * N + k];
            for (int j = 0; j < 2 * N; ++j) A[k * 2 * N + j] /= piv;
            for (int i = 0; i < N; ++i) if (i != k) { const double f = A[i * 2 * N + k]; if (f != 0) for (int j = 0; j < 2 * N; ++j) A[i * 2 * N + j] -= f * A[k * 2 * N + j]; }
        }
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) MI[i * N + j] = A[i * 2 * N + N + j];
    }
    void reset() { for (auto& e : el) e.v = e.i = 0; }
    inline double process(double vs) {
        double rhs[N] = {}, V[N];
        rhs[0] = vs / rs;
        for (auto& e : el) {
            if (e.type == 0) continue;
            const double ieq = e.type == 1 ? -(e.g * e.v + e.i) : (e.i + e.g * e.v);   // i = g v + ieq
            if (e.a >= 0) rhs[e.a] -= ieq;
            if (e.b >= 0) rhs[e.b] += ieq;
        }
        for (int i = 0; i < N; ++i) { double s = 0; for (int j = 0; j < N; ++j) s += MI[i * N + j] * rhs[j]; V[i] = s; }
        for (auto& e : el) {
            if (e.type == 0) continue;
            const double v = (e.a >= 0 ? V[e.a] : 0) - (e.b >= 0 ? V[e.b] : 0);
            const double ieq = e.type == 1 ? -(e.g * e.v + e.i) : (e.i + e.g * e.v);
            e.i = e.g * v + ieq; e.v = v;
        }
        return V[out];
    }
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
        const int gi = (int)gx, ki = (int)kx; const double gf = gx - gi, kf = kx - ki;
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
        const double x = clampd((vq + vac) / B * (NV - 1), 0, NV - 1.001); const int i = (int)x; const double f = x - i;
        return tab[i] + f * (tab[i + 1] - tab[i]) - q;
    }
};

// grid fed through a coupling capacitor: source (vs, Rs) -> C -> grid; grid leak Rg to ground; grid current to the cathode
template <class Tube>
struct CoupledGrid {
    double Rs = 50e3, C = 22e-9, Rg = 1e6, h = 0, vc = 0, ic = 0, ig = 0;
    void build(double fs) { h = 1 / (2 * C * fs); }
    void reset() { vc = ic = ig = 0; }
    inline double tick(double vs, double vk, double gridOn) {   // gridOn: vgk where conduction starts (0 for 12AX7, -1 for EL84)
        const double veq = vs - vc - h * ic, req = Rs + h;
        double vg = veq * Rg / (req + Rg);
        ig = 0;
        if (vg - vk > gridOn) {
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
        const double i = (veq - vg) / req;
        vc += h * (i + ic); ic = i;
        return vg;
    }
};

// grid fed from a Thevenin source without a capacitor (after a pot): clamps by grid current
inline double gridClamp(double v, double rth, double vk) {
    if (v - vk <= 0) return v;
    double lo = vk, hi = v, g = 0.5 * (lo + hi);
    for (int it = 0; it < 12; ++it) {
        const double f = (v - g) / rth - Koren12AX7::ig(g - vk), df = -1 / rth - Koren12AX7::dig(g - vk);
        if (f > 0) lo = g; else hi = g;
        double n = g - f / df; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
        if (std::abs(n - g) < 1e-7) return n;
        g = n;
    }
    return g;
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
        const double x = clampd((vin - V0) / (V1 - V0) * (NV - 1), 0, NV - 1.001); const int i = (int)x; const double f = x - i;
        oa = ta[i] + f * (ta[i + 1] - ta[i]) - qa; ob = tb[i] + f * (tb[i + 1] - tb[i]) - qb;
    }
};


} // namespace tk
