// hanwell_tests — short synthetic signals, each aimed at one property of the engine, plus golden input/output pairs.
//   hanwell_tests              run everything (exit code 1 on any failure)
//   hanwell_tests --update     rewrite tests/golden/*.f32 from the current engine (only when the sound is meant to change)
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <functional>
#include <algorithm>
#include <array>
#include <tuple>
#include <initializer_list>
#include <chrono>
#define TK_COUNT_CORNERS 1   // (1.3.1) count the filter designs held under 0.46 x their rate
#define private public   // the tests reach into the solvers; headers above are already included
#include "../source/dsp/Hanwell.h"
#include "../source/dsp/HanwellMigrate.h"
#undef private

using namespace hw;
static int failures = 0;
static void check(bool ok, const char* name, const char* fmt, double value, double limit) {
    std::printf("  %s  %-52s ", ok ? "pass" : "FAIL", name);
    std::printf(fmt, value, limit); std::printf("\n");
    if (!ok) ++failures;
}
static double db(double r) { return 10 * std::log10(r + 1e-300); }

// ---------------------------------------------------------------- signals
static const double FS = 48000;
// a guitar-like part: plucked strings (Karplus-Strong) on E2 A3 E4 B4 E5, deterministic
static std::vector<float> plucks(double seconds, double peak = 0.5, double fs = FS) {
    const int n = (int)(seconds * fs); std::vector<double> y(n, 0.0); unsigned r = 12345;
    const double notes[5] = {82.41, 220.0, 329.63, 493.88, 659.26};
    for (int k = 0; k < 5; ++k) {
        const int start = (int)(k * 0.06 * fs), len = (int)std::lround(fs / notes[k]);
        std::vector<double> buf(len); for (auto& b : buf) { r = r * 1664525u + 1013904223u; b = ((r >> 8) / 16777216.0 - 0.5); }
        int p = 0;
        for (int i = start; i < n; ++i) { const int q = (p + 1) % len; const double v = buf[p]; buf[p] = 0.4985 * (buf[p] + buf[q]); p = q; y[i] += v; }
    }
    double m = 0; for (double v : y) m = std::max(m, std::abs(v));
    std::vector<float> out(n); for (int i = 0; i < n; ++i) out[i] = (float)(y[i] / m * peak); return out;
}
static std::vector<float> sine(double f, double dbfs, double seconds) {
    std::vector<float> s((size_t)(seconds * FS)); const double a = std::pow(10.0, dbfs / 20);
    for (size_t i = 0; i < s.size(); ++i) s[i] = (float)(a * std::sin(2 * kPi * f * i / FS)); return s;
}
struct Out { std::vector<double> L, R; };
static Out render(const Params& p, const std::vector<float>& in, double scale = 1.0) {
    Engine e; e.setParams(p); e.prepare(FS); Out o; o.L.resize(in.size()); o.R.resize(in.size());
    for (size_t i = 0; i < in.size(); ++i) e.tick(in[i] * scale, o.L[i], o.R[i]);
    return o;
}
static double rms(const std::vector<double>& v, size_t a = 0, size_t b = 0) { if (!b) b = v.size(); double s = 0; for (size_t i = a; i < b; ++i) s += v[i] * v[i]; return std::sqrt(s / (double)(b - a)); }
static double residualDb(const std::vector<double>& a, const std::vector<double>& b, double bScale = 1) {
    double e = 0, s = 0; for (size_t i = 0; i < a.size(); ++i) { const double d = a[i] - b[i] * bScale; e += d * d; s += a[i] * a[i]; } return db(e / s);
}
// share of the energy (20 Hz - 16 kHz) that is not at a harmonic of f: aliasing, subharmonics, noise
static double inharmonicDb(const std::vector<double>& y, size_t from, double f) {
    const int N = 32768; std::vector<std::complex<double>> X(N);
    for (int i = 0; i < N; ++i) { const double w = 0.42 - 0.5 * std::cos(2 * kPi * i / (N - 1)) + 0.08 * std::cos(4 * kPi * i / (N - 1)); X[i] = y[from + i] * w; }
    for (int i = 1, j = 0; i < N; ++i) { int bit = N >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) std::swap(X[i], X[j]); }
    for (int len = 2; len <= N; len <<= 1) {
        const std::complex<double> wl = std::polar(1.0, -2 * kPi / len);
        for (int i = 0; i < N; i += len) { std::complex<double> w = 1; for (int k = 0; k < len / 2; ++k) { const auto u = X[i + k], v = X[i + k + len / 2] * w; X[i + k] = u + v; X[i + k + len / 2] = u - v; w *= wl; } }
    }
    double all = 0, off = 0;
    for (int k = 1; k < N / 2; ++k) {
        const double fr = k * FS / N; if (fr < 20 || fr > 16000) continue;
        const double p = std::norm(X[k]); all += p;
        const double h = std::round(fr / f); if (std::abs(fr - h * f) > 6 * FS / N) off += p;
    }
    return db(off / all);
}
static Params P(std::initializer_list<std::pair<const char*, double>> kv) {
    Params p; p.sag = 3; p.feedback = 4;
    for (auto& [k, v] : kv) {
        const std::string s = k;
        if (s == "gain") p.gain = v; else if (s == "master") p.master = v; else if (s == "jubilee") p.jubilee = v; else if (s == "sag") p.sag = v;
        else if (s == "feedback") p.feedback = v; else if (s == "presence") p.presence = v; else if (s == "bass") p.bass = v; else if (s == "middle") p.middle = v;
        else if (s == "treble") p.treble = v; else if (s == "bright") p.bright = v > 0.5; else if (s == "echo") p.echo = v; else if (s == "time") p.echoMs = v;
        else if (s == "reverb") p.reverb = v; else if (s == "cab") p.cabMode = v > 0.5 ? 2 : 0;   // the speaker switch: Mic (classic), or Line
    }
    return p;
}
static const Params ALL10 = P({{"gain", 10}, {"master", 10}, {"jubilee", 10}, {"sag", 10}, {"feedback", 10}, {"presence", 10}, {"bass", 10}, {"middle", 10}, {"treble", 10}, {"bright", 1}});

// ---------------------------------------------------------------- reference nodal network (the original per-sample solve)
template <int N> struct RefNetwork {
    struct El { int a, b, type; double val, g = 0, v = 0, i = 0; };
    std::vector<El> el; double rs = 1, MI[N * N] = {}; int out = N - 1;
    void R(int a, int b, double r) { el.push_back({a, b, 0, r}); } void C(int a, int b, double c) { el.push_back({a, b, 1, c}); } void L(int a, int b, double l) { el.push_back({a, b, 2, l}); }
    void build(double fs) {
        double M[N * N] = {}; auto st = [&](int a, int b, double g) { if (a >= 0) M[a * N + a] += g; if (b >= 0) M[b * N + b] += g; if (a >= 0 && b >= 0) { M[a * N + b] -= g; M[b * N + a] -= g; } };
        st(0, -1, 1 / rs); for (auto& e : el) { e.g = e.type == 0 ? 1 / e.val : (e.type == 1 ? 2 * e.val * fs : 1 / (2 * e.val * fs)); st(e.a, e.b, e.g); }
        double A[N * 2 * N]; for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) { A[i * 2 * N + j] = M[i * N + j]; A[i * 2 * N + N + j] = (i == j); }
        for (int k = 0; k < N; ++k) { int pr = k; for (int i = k + 1; i < N; ++i) if (std::abs(A[i * 2 * N + k]) > std::abs(A[pr * 2 * N + k])) pr = i;
            if (pr != k) for (int j = 0; j < 2 * N; ++j) std::swap(A[k * 2 * N + j], A[pr * 2 * N + j]);
            const double pv = A[k * 2 * N + k]; for (int j = 0; j < 2 * N; ++j) A[k * 2 * N + j] /= pv;
            for (int i = 0; i < N; ++i) if (i != k) { const double f = A[i * 2 * N + k]; for (int j = 0; j < 2 * N; ++j) A[i * 2 * N + j] -= f * A[k * 2 * N + j]; } }
        for (int i = 0; i < N; ++i) for (int j = 0; j < N; ++j) MI[i * N + j] = A[i * 2 * N + N + j];
    }
    double process(double vs) {
        double rhs[N] = {}, V[N]; rhs[0] = vs / rs;
        for (auto& e : el) { if (!e.type) continue; const double q = e.type == 1 ? -(e.g * e.v + e.i) : (e.i + e.g * e.v); if (e.a >= 0) rhs[e.a] -= q; if (e.b >= 0) rhs[e.b] += q; }
        for (int i = 0; i < N; ++i) { double s = 0; for (int j = 0; j < N; ++j) s += MI[i * N + j] * rhs[j]; V[i] = s; }
        for (auto& e : el) { if (!e.type) continue; const double v = (e.a >= 0 ? V[e.a] : 0) - (e.b >= 0 ? V[e.b] : 0), q = e.type == 1 ? -(e.g * e.v + e.i) : (e.i + e.g * e.v); e.i = e.g * v + q; e.v = v; }
        return V[out];
    }
};

// ---------------------------------------------------------------- golden input/output pairs
struct Golden { const char* name; Params p; double seconds; };
static std::string goldenDir() {
    std::string f = __FILE__; const size_t s = f.find_last_of("/\\");
    return (s == std::string::npos ? std::string(".") : f.substr(0, s)) + (HW_REFERENCE ? "/golden/reference/" : "/golden/");
}

// (1.3.1) every filter the engine designs, at host rate fs with the effects in: stable (|a2| < 1, |a1| < 1 + a2)
static int unstableFilters(double fs, std::string& which) {
    Engine e; Params p = P({{"gain", 6}, {"echo", 5}, {"reverb", 10}}); e.setParams(p); e.prepare(fs);
    int bad = 0;
    auto chk = [&](const Biquad& b, const char* name) {
        const bool ok = std::isfinite(b.a1) && std::isfinite(b.a2) && std::isfinite(b.b0) && std::abs(b.a2) < 1 && std::abs(b.a1) < 1 + b.a2;
        if (!ok) { ++bad; if (which.size() < 80) which += std::string(which.empty() ? "" : ", ") + name; }
    };
    for (auto& c : e.ch) { chk(c.hpA, "power amp input A"); chk(c.hpB, "power amp input B"); for (auto* q : {c.dc, c.d57}) for (int i = 0; i < 4; ++i) chk(q[i], "speaker switch section"); for (auto* b : {&c.cab0, &c.cab1, &c.cab2, &c.cab3, &c.cab4, &c.cab5, &c.cab6}) chk(*b, "cab section"); }
    chk(e.echoLP, "echo low-pass"); chk(e.echoHP, "echo high-pass");
    for (auto& d : e.plate.damp) chk(d, "plate damping");
    return bad;
}
// (1.3.1) the low host rates (8 / 11.025 / 16 / 22.05 kHz): until 1.3.1 the amp's 80 kHz pole, designed at 8 x a host rate
// under 20 kHz, sat past that rate's Nyquist and went unstable (NaN; on x86 a NaN table index read out of bounds), and the
// plate's damping did the same under 13 kHz. Every render must stay finite and bounded, keep playing (no guard resets) and
// make sound. Run alone with --low-rates (the sanitizer builds in CI, arm64 and x86_64)
static void lowRates() {
    std::printf("low host rates: finite, bounded, playing, no guard resets (8 / 11.025 / 16 / 22.05 kHz)\n");
    const std::vector<std::pair<const char*, Params>> cases = {
        {"defaults", Params{}}, {"clean", P({{"gain", 2}, {"master", 4}, {"bright", 1}})}, {"crunch", P({{"gain", 5}, {"master", 3}})},
        {"all on 10", ALL10}, {"power cranked, sag 10", P({{"gain", 6}, {"master", 10}, {"sag", 10}, {"feedback", 10}})},
        {"echo 10, reverb 10", P({{"gain", 6}, {"echo", 10}, {"time", 120}, {"reverb", 10}})},
        {"all on 10, effects in", [] { Params q = ALL10; q.echo = 10; q.reverb = 10; return q; }()},
        {"cab off, gain 10", P({{"gain", 10}, {"master", 8}, {"cab", 0}})},
        {"reverb 6 (the knob move switches the loop out: the relay's crossfade)", P({{"gain", 5}, {"reverb", 6}})}};
    for (double fs : {8000.0, 11025.0, 16000.0, 22050.0}) {
        const auto x = plucks(1.0, 0.7, fs);
        for (auto& [name, p] : cases) {
            Engine e; e.setParams(p); e.prepare(fs);
            double peak = 0, s = 0; bool finite = true;
            for (size_t i = 0; i < x.size(); ++i) {
                double l, r; e.tick(x[i], l, r);
                finite = finite && std::isfinite(l) && std::isfinite(r); peak = std::max({peak, std::abs(l), std::abs(r)}); s += l * l;
                if (i == x.size() / 2) {   // a knob move on the way (the reverb case also switches the effects loop out)
                    Params q = p; q.gain = std::min(10.0, p.gain + 3); q.master = std::max(0.0, p.master - 2); if (p.reverb == 6) q.reverb = 0; e.setParams(q); }
            }
            const int trips = e.guardTrips();
            const double lev = db(s / (double)x.size());
            char nm[120]; std::snprintf(nm, sizeof nm, "%.3g kHz, %s: finite, peak, guard resets %d", fs / 1000, name, trips);
            check(finite && trips == 0 && peak < 8 && lev > -70, nm, "peak %.2f, level %.1f dBFS (limits 8 FS, -70 dBFS)", peak, lev);
        }
    }
    // (1.3.1) under 22.05 kHz the outermost factor of two is a linear-phase FIR half-band: the converter pair's group delay is
    // flat over the guitar's band (the elliptic cascade's alone climbs 6 samples toward 0.4 fs there, which reshaped what the amp
    // clips), its level flat, its stopband at the cascade's 100 dB; from 22.05 kHz up the cascade alone, as in 1.3.0
    std::printf("converters: linear phase under 22.05 kHz, the 1.3.0 cascade from 22.05 kHz up\n");
    for (double fs : {8000.0, 11025.0, 16000.0, 22050.0, 44100.0, 48000.0, 96000.0, 192000.0}) {
        Engine e; e.prepare(fs); const bool lin = linearConverters(fs);
        OSUp u; OSDown d; u.prepare(e.OS, lin); d.prepare(e.OS, lin);
        char nm[120];
        if (!lin) {
            std::snprintf(nm, sizeof nm, "%.4g kHz: the elliptic cascade alone (no FIR stage)", fs / 1000);
            const int fir = e.aaup.firOn + e.fxDn.firOn + e.ch[0].up.firOn + e.ch[1].up.firOn + e.ch[0].dn.firOn + e.ch[1].dn.firOn;
            check(fir == 0 && e.fxK == 1 && e.fsFx == fs, nm, "%.0f FIR stages (limit %.0f)", (double)fir, 0.0);
            continue;
        }
        const int N = 1 << 14; std::vector<double> h((size_t)N); double b[kMaxOS];
        for (int n = 0; n < N; ++n) { u.process(n == 0 ? 1.0 : 0.0, b); h[(size_t)n] = d.process(b); }
        auto H = [&](double f) { std::complex<double> z = 0; for (int n = 0; n < N; ++n) z += h[(size_t)n] * std::polar(1.0, -2 * kPi * f / fs * n); return z; };
        double g0 = 1e9, g1 = -1e9, m0 = 1e9, m1 = -1e9;
        for (double f = 50; f <= 0.4 * fs; f *= 1.07) {
            double dp = std::arg(H(f + 1)) - std::arg(H(f - 1)); while (dp > kPi) dp -= 2 * kPi; while (dp < -kPi) dp += 2 * kPi;
            const double gd = -dp / (2 * kPi * 2 / fs), m = 20 * std::log10(std::abs(H(f)));
            g0 = std::min(g0, gd); g1 = std::max(g1, gd); m0 = std::min(m0, m); m1 = std::max(m1, m);
        }
        std::snprintf(nm, sizeof nm, "%.4g kHz: group delay flat 50 Hz - 0.4 fs (%.2f..%.2f samples)", fs / 1000, g0, g1);
        check(g1 - g0 < 1.0, nm, "spread %.3f samples (limit %.0f; the cascade alone: 6)", g1 - g0, 1.0);
        std::snprintf(nm, sizeof nm, "%.4g kHz: level flat 50 Hz - 0.4 fs", fs / 1000);
        check(std::max(std::abs(m0), std::abs(m1)) < 0.01, nm, "%.4f dB (limit %.2f)", std::max(std::abs(m0), std::abs(m1)), 0.01);
        std::snprintf(nm, sizeof nm, "%.4g kHz: FIR stopband (0.5465 fs up), %d taps", fs / 1000, 4 * u.fir.M + 1);
        check(u.fir.stopbandDb() <= -rs::halfband::standard.targetDb, nm, "%.1f dB (limit %.0f)", u.fir.stopbandDb(), -rs::halfband::standard.targetDb);
        std::snprintf(nm, sizeof nm, "%.4g kHz: the dry converters (input, both outputs) have the FIR stage", fs / 1000);
        const int without = !e.aaup.firOn + !e.ch[0].dn.firOn + !e.ch[1].dn.firOn;
        check(without == 0, nm, "%.0f converters without it (limit %.0f)", (double)without, 0.0);
        // the effects run at fxK x fs >= 32 kHz, their converters (send, returns) the IIR cascade between the inner rate and there
        std::snprintf(nm, sizeof nm, "%.4g kHz: the effects at %.4g kHz (x%d), their converters %d of %d", fs / 1000, e.fsFx / 1000, e.fxK, e.fxDn.os, e.OS);
        check(e.fsFx >= 32000 && e.fxDn.os * e.fxK == e.OS && e.ch[0].up.os * e.fxK == e.OS && !e.fxDn.firOn && !e.ch[0].up.firOn, nm, "%.0f Hz (limit %.0f)", e.fsFx, 32000.0);
    }
    // (1.3.1) the echo's repeats come at the knob's time at every rate: the first repeat after a click, against 48 kHz's
    std::printf("echo time in ms at the low rates (the effects at fxK x fs)\n");
    for (double ms : {120.0, 350.0, 1000.0}) {
        auto repeat = [&](double fs) {
            Engine e; Params p; p.gain = 2; p.master = 5; p.echo = 5; p.echoMs = ms; p.reverb = 0; p.cabMode = 0; e.setParams(p); e.prepare(fs);
            const int n = (int)(fs * (ms / 1000 + 0.4)); std::vector<double> y((size_t)n);
            for (int i = 0; i < n; ++i) { double l, r; const double t = i / fs; e.tick(t >= 0.05 && t < 0.0503 ? 0.3 : 0.0, l, r); y[(size_t)i] = l; }
            auto cen = [&](int a, int b) { int pk = a; for (int i = a; i < b; ++i) if (std::abs(y[(size_t)i]) > std::abs(y[(size_t)pk])) pk = i;
                double s = 0, w = 0; for (int i = std::max(a, pk - (int)(0.004 * fs)); i < std::min(b, pk + (int)(0.004 * fs)); ++i) { s += i * y[(size_t)i] * y[(size_t)i]; w += y[(size_t)i] * y[(size_t)i]; } return s / w; };
            const int mid = (int)(fs * (0.05 + ms / 2000)); return (cen(mid, n) - cen(0, mid)) / fs * 1000; };
        const double r48 = repeat(48000);
        for (double fs : {8000.0, 11025.0, 16000.0}) {
            const double r = repeat(fs); char nm[120]; std::snprintf(nm, sizeof nm, "echo %.0f ms at %.4g kHz: repeat %.2f ms after the dry (48 kHz: %.2f)", ms, fs / 1000, r, r48);
            check(std::abs(r - r48) < 0.25, nm, "%.2f ms off (limit %.2f)", std::abs(r - r48), 0.25);
        }
    }
    // (1.3.1) from 22.05 kHz up no filter design is held under 0.46 x its rate, at any setting (every knob at its ends and a
    // random walk, the effects loop in and out): the clamp changes nothing there
    std::printf("no filter design clamped from 22.05 kHz up\n");
    for (double fs : {22050.0, 24000.0, 32000.0, 44100.0, 48000.0, 88200.0, 96000.0, 176400.0, 192000.0}) {
        Biquad::clamped = 0; unsigned rr = 7;
        for (int k = 0; k < 24; ++k) {
            auto u = [&] { rr = rr * 1664525u + 1013904223u; return (rr >> 8) / 16777216.0; };
            Params q = k == 0 ? Params{} : k == 1 ? ALL10 : P({{"gain", 10 * u()}, {"jubilee", 10 * u()}, {"bass", 10 * u()}, {"middle", 10 * u()}, {"treble", 10 * u()},
                {"presence", 10 * u()}, {"feedback", 10 * u()}, {"sag", 10 * u()}, {"master", 10 * u()}, {"bright", u() > 0.5}, {"echo", 10 * u() * (k % 2)}, {"reverb", 10 * u() * (k % 3 == 0)}, {"time", 60 + 940 * u()}});
            Engine e; e.setParams(q); e.prepare(fs); double l, r;
            for (int i = 0; i < 256; ++i) e.tick(0.1, l, r);
            Params q2 = q; q2.echo = q.echo > 0 ? 0 : 6; q2.bright = !q.bright; q2.treble = 10 - q.treble; e.setParams(q2);   // a glide and a relay move
            for (int i = 0; i < (int)(0.05 * fs); ++i) e.tick(0.1, l, r);
        }
        char nm[96]; std::snprintf(nm, sizeof nm, "%.4g kHz: designs held under 0.46 x their rate (24 settings, glides, relay)", fs / 1000);
        check(Biquad::clamped == 0, nm, "%.0f (limit %.0f)", (double)Biquad::clamped, 0.0);
    }
    { Biquad::clamped = 0; Biquad b; b.lp1(80000, 128000); check(Biquad::clamped > 0, "the counter sees a clamp (an 80 kHz pole at 128 kHz)", "%.0f clamped (at least %.0f)", (double)Biquad::clamped, 1.0); }
    std::printf("every filter design stable at every host rate (8 - 192 kHz)\n");
    for (double fs : {8000.0, 11025.0, 16000.0, 22050.0, 24000.0, 32000.0, 44100.0, 48000.0, 88200.0, 96000.0, 176400.0, 192000.0}) {
        std::string which; const int bad = unstableFilters(fs, which);
        char nm[120]; std::snprintf(nm, sizeof nm, "filters stable at %.4g kHz%s%s", fs / 1000, bad ? ": " : "", which.c_str());
        check(bad == 0, nm, "%.0f unstable (limit %.0f)", (double)bad, 0);
    }
    // a NaN reaching a table read takes cell 0 (the cast was undefined: INT_MIN on x86) and stays NaN, so it reaches the output
    // and the guard; +-inf and 1e300 clamp to the table's ends (the sanitizer builds watch every cast)
    {
        const auto& S = stages(); int notNan = 0; volatile double sink = 0;
        const double nan = std::nan("");
        double a, b; S.pi.tickMean(nan, 0.1, 0.0, hwc::PI_VDD, a, b);
        for (double v : {S.v2a.drain(nan, hwc::PRE_VDD), S.cold.gateU(nan, 7.0), S.pw.drainMean(0.5, nan, 24), S.pw.drain(nan, 24), wtable()(nan), a, b})
            notNan += !std::isnan(v);
        S.pi.tickMean(0.1, 0.1, nan, hwc::PI_VDD, a, b); notNan += !std::isnan(a) + !std::isnan(b); S.pi.tickMean(0.1, 0.1, 0.0, nan, a, b); notNan += !std::isnan(a) + !std::isnan(b);   // (1.4) the other two axes too: gate 2 and the rail
        for (double bad : {1e300, -1e300, (double)INFINITY, -(double)INFINITY}) {
            S.pi.tickMean(bad, 0.1, 0.0, hwc::PI_VDD, a, b); S.pi.tickMean(0.1, bad, bad, bad, a, b);
            sink = sink + S.v2a.drain(bad, hwc::PRE_VDD) + S.cold.gateU(bad, 7.0) + S.pw.drainMean(0.5, bad, 24) + S.pw.drain(bad, bad) + wtable()(bad) + a + b;
        }
        check(notNan == 0, "table reads: a NaN in stays NaN (to the guard), no undefined cast", "%.0f reads not NaN (limit %.0f)", (double)notNan, 0.0);
    }
    // (1.3.1) a NaN in any solver's state reaches the output guard (counted) and the amp recovers: no fallback (a bisection
    // closing on a finite answer, the loop holding its last gate 2) turns it into a finite but wrong sound for good. Each state
    // poked once mid-note, every path in (Clip, Sag, the effects loop and both power sections); a state the circuit overwrites
    // before reading it (output identical to the unpoked render) is fine too
    {
        const double fsT = 48000; const int n = (int)(0.6 * fsT), at = (int)(0.25 * fsT);
        Params p = P({{"gain", 7}, {"jubilee", 5}, {"sag", 6}, {"master", 7}, {"echo", 4}, {"reverb", 4}});
        auto run = [&](const std::function<void(Engine&)>& poke, int& trips, double& tailDb, double& diffDb) {
            auto pe = std::make_unique<Engine>(), pref = std::make_unique<Engine>();
            Engine& e = *pe; Engine& ref = *pref;
            e.setParams(p); e.prepare(fsT); ref.setParams(p); ref.prepare(fsT); double s = 0, d = 0, r0 = 0;
            for (int i = 0; i < n; ++i) {
                if (i == at && poke) poke(e);
                const double x = 0.2 * std::sin(2 * kPi * 196 * i / fsT) + 0.1 * std::sin(2 * kPi * 330 * i / fsT);
                double l, r, l2, r2; e.tick(x, l, r); ref.tick(x, l2, r2);
                if (i >= n - (int)(0.1 * fsT)) { s += std::isfinite(l) ? l * l : 1e300; r0 += l2 * l2; }
                d += std::isfinite(l) ? (l - l2) * (l - l2) : 1e300;
            }
            trips = e.guardTrips(); tailDb = db(s / r0); diffDb = db(d / (r0 * n / (0.1 * fsT)));
        };
        const double nan = std::nan("");
        const std::vector<std::pair<const char*, std::function<void(Engine&)>>> pokes = {
            {"V1 source", [&](Engine& e) { e.v1.vs = nan; }}, {"V1 bias", [&](Engine& e) { e.v1.vsBias = nan; }},
            {"V1 gate charge", [&](Engine& e) { e.v1q.qa = nan; }}, {"cold clipper cap", [&](Engine& e) { e.coldVx = nan; }},
            {"cold clipper gate current", [&](Engine& e) { e.coldIg = nan; }}, {"Clip strings' charge", [&](Engine& e) { e.strQ = nan; }}, {"Clip strings' current", [&](Engine& e) { e.strI = nan; }},
            {"gain network", [&](Engine& e) { e.volN.st[0] = nan; }}, {"interstage network", [&](Engine& e) { e.jy.st[0] = nan; }}, {"tone stack", [&](Engine& e) { e.stack.st[0] = nan; }},
            {"Clip node K", [&](Engine& e) { e.kn.st[0] = nan; }}, {"V2a gate charge", [&](Engine& e) { e.v2aq.qa = nan; }},
            {"PI gate 1 charge", [&](Engine& e) { e.ch[0].g1q.qa = nan; }}, {"PI gate 1 start", [&](Engine& e) { e.ch[0].drop1 = nan; }}, {"loop gate 2", [&](Engine& e) { e.ch[0].vfb = nan; }},
            {"loop gate 2, last", [&](Engine& e) { e.ch[0].vfbPrev = nan; }}, {"feedback network", [&](Engine& e) { e.ch[0].fbN.st[0] = nan; }}, {"drain A charge", [&](Engine& e) { e.ch[0].dA.qa = nan; }},
            {"power-character gate", [&](Engine& e) { e.ch[0].ga.vc = nan; }}, {"power-character charge", [&](Engine& e) { e.ch[0].gb.qa = nan; }}, {"ADAA gate memory", [&](Engine& e) { e.ch[0].gaPrev = nan; }},
            {"pair ADAA memory", [&](Engine& e) { e.ch[0].mPrev = nan; }}, {"power amp input", [&](Engine& e) { e.ch[0].hpA.z1 = nan; }}, {"power amp and speaker network", [&](Engine& e) { e.ch[0].pa.st[0] = nan; }},
            {"power amp look-ahead", [&](Engine& e) { e.ch[0].paO1 = nan; }}, {"power amp look-ahead, current", [&](Engine& e) { e.ch[0].paIx = nan; }}, {"Clip stage gain", [&](Engine& e) { e.clipGz = nan; }},
            {"cab", [&](Engine& e) { e.ch[0].cab3.z1 = nan; }}, {"return input", [&](Engine& e) { e.ch[1].pin.st[0] = nan; }}, {"second section's loop", [&](Engine& e) { e.ch[1].vfb = nan; }},
            {"reservoir", [&](Engine& e) { e.Bp = nan; }}, {"Sag droop", [&](Engine& e) { e.Dp = nan; }}, {"JFET rail", [&](Engine& e) { e.Vj = nan; }}, {"power-character rail", [&](Engine& e) { e.Vemu = nan; }},
            {"echo time", [&](Engine& e) { e.echoD = nan; }}, {"echo tape", [&](Engine& e) { e.echoL.b[0] = NAN; e.echoL.b[e.echoL.mask / 2] = NAN; }}, {"echo filter", [&](Engine& e) { e.echoLP.z1 = nan; }},
            {"plate line", [&](Engine& e) { for (auto& v : e.plate.line[2].b) v = NAN; }}, {"plate damping", [&](Engine& e) { e.plate.damp[5].z1 = nan; }}};
        int hidden = 0; std::string which;
        for (auto& [name, poke] : pokes) {
            int trips; double tail, diff; run(poke, trips, tail, diff);
            const bool untouched = trips == 0 && diff < -200, ok = untouched || (trips >= 1 && std::abs(tail) < 1.0);
            if (!ok) { ++hidden; if (which.size() < 300) which += std::string(which.empty() ? "" : "; ") + name + " (trips " + std::to_string(trips) + ", tail " + std::to_string((int)std::lround(tail)) + " dB)"; }
        }
        check(hidden == 0, (std::string("a NaN in each of ") + std::to_string(pokes.size()) + " solver states: to the guard, counted, recovered" + (which.empty() ? "" : ": " + which)).c_str(), "%.0f hidden or unrecovered (limit %.0f)", (double)hidden, 0.0);
    }
    // the guard trips the renderer reports (guard_trips=N): the main circuit's and the relay's frozen copy's, each counted once
    {
        Engine e; Params p = P({{"gain", 5}}); e.setParams(p); e.prepare(48000); double l, r;
        for (int i = 0; i < 4800; ++i) e.tick(0.1 * std::sin(0.05 * i), l, r);
        e.ch[0].vfb = std::nan(""); for (int i = 0; i < 480; ++i) e.tick(0.1 * std::sin(0.05 * i), l, r);   // one fault in the main circuit
        const int before = e.guardTrips();
        Params q = p; q.reverb = 5; e.setParams(q);   // the loop relay moves: the circuit as it was is copied into the shadow
        for (int i = 0; i < 4800 && !(e.relayPos > 0 && e.relayPos < e.relayLen); ++i) e.tick(0.1 * std::sin(0.05 * i), l, r);
        const bool fading = e.relayPos < e.relayLen;
        if (fading) { e.relay.e->ch[0].vfb = std::nan(""); e.tick(0.1, l, r); e.tick(0.1, l, r); }   // one fault in the shadow, mid-crossfade
        for (int i = 0; i < 4800; ++i) e.tick(0.1 * std::sin(0.05 * i), l, r);
        check(before == 1 && fading && e.guardTrips() == 2, "guard trips: main 1, then the shadow 1 = 2 (no double count)", "%.0f counted (expect %.0f)", (double)e.guardTrips(), 2.0);
    }
}

// (1.3.2) turning Reverb or Echo up from 0 in silence after playing makes no pop, however long the playing: the capacitors that close
// a loop (C_PIADD and gate 1's charge; C_YADD, V2a's gate charge, C_J and C_INT) used to keep a history each, a current circled in them
// that grew with every note, unheard, and the send's capacitor took it over when the loop came in. 60 full-scale notes, then 3 s of rest
static void effectInPop() {
    std::printf("Reverb or Echo from 0 to 3 in silence after 60 full-scale notes: no pop\n");
    const Params owner = P({{"gain", 9.5}, {"jubilee", 4.7}, {"bass", 8.5}, {"middle", 6.8}, {"treble", 7.5}, {"presence", 6}, {"feedback", 6.6}, {"sag", 2.8}, {"master", 4.3}, {"bright", 1}});
    struct Case { const char* name; Params p; double fs; bool echo; };
    for (const Case& c : {Case{"all on 10", ALL10, 48000, false}, Case{"all on 10", ALL10, 48000, true}, Case{"gain 9.5, master 4.3", owner, 48000, true},
                          Case{"all on 10", ALL10, 8000, false}, Case{"all on 10", ALL10, 44100, false}, Case{"all on 10", ALL10, 96000, true}, Case{"all on 10", ALL10, 192000, false}}) {
        Params p = c.p; p.echo = p.reverb = 0; Engine e; e.setParams(p); e.prepare(c.fs);
        const auto note = plucks(0.15, 1.0, c.fs); double l, r, loud = 0, pop = 0;
        for (int k = 0; k < 60; ++k) for (float v : note) { e.tick(v, l, r); loud = std::max(loud, std::abs(l)); }
        // the circling part is held in one place only: nothing is left in the capacitors across V2a's gate (C_YADD + v2aq; C_PIADD moved to the Master wiper in 1.4)
        const double held = std::abs(*Engine::capState(e.jy, 3, -1)) + std::abs(e.v2aq.ia);
        for (int i = 0; i < (int)(3 * c.fs); ++i) e.tick(0, l, r);
        (c.echo ? p.echo : p.reverb) = 3; e.setParams(p);
        for (int i = 0; i < (int)(0.5 * c.fs); ++i) { e.tick(0, l, r); pop = std::max({pop, std::abs(l), std::abs(r)}); }
        char nm[120]; std::snprintf(nm, sizeof nm, "%s in, %s, %.4g kHz: peak re the loudest note", c.echo ? "Echo" : "Reverb", c.name, c.fs / 1000);
        const double v = 20 * std::log10(pop / loud + 1e-15); check(v < -100, nm, "%.1f dB (limit %.0f)", v, -100);
        if (c.fs == 48000) { std::snprintf(nm, sizeof nm, "  nothing circles in the gates' capacitors (%s)", c.name); check(held == 0, nm, "%.2g A (limit %.0g)", held, 0.0); }
    }
}

int main(int argc, char** argv) {
    const bool update = argc > 1 && !std::strcmp(argv[1], "--update");
    if (argc > 1 && !std::strcmp(argv[1], "--low-rates")) { lowRates(); std::printf(failures ? "\n%d FAILED\n" : "\nall passed\n", failures); return failures ? 1 : 0; }
    if (argc > 1 && !std::strcmp(argv[1], "--effect-in")) { effectInPop(); std::printf(failures ? "\n%d FAILED\n" : "\nall passed\n", failures); return failures ? 1 : 0; }
    const std::vector<Golden> golden = {
        {"clean", P({{"gain", 2}, {"master", 4}, {"bright", 1}}), 0.3},
        {"crunch", P({{"gain", 5}, {"master", 3}}), 0.3},
        {"lead_clip", P({{"gain", 9}, {"jubilee", 8}, {"master", 4}}), 0.3},
        {"power_sag", P({{"gain", 6}, {"master", 8}, {"sag", 7}, {"feedback", 3}}), 0.3},
        {"all_ten", ALL10, 0.3},
        {"echo_reverb", P({{"gain", 6}, {"echo", 5}, {"time", 120}, {"reverb", 5}}), 0.5},
    };
    if (update) {
        for (auto& g : golden) {
            const Out o = render(g.p, plucks(g.seconds)); std::vector<float> f; for (size_t i = 0; i < o.L.size(); ++i) { f.push_back((float)o.L[i]); f.push_back((float)o.R[i]); }
            FILE* h = std::fopen((goldenDir() + g.name + ".f32").c_str(), "wb"); if (!h) { std::printf("cannot write %s\n", g.name); return 1; }
            std::fwrite(f.data(), 4, f.size(), h); std::fclose(h); std::printf("wrote golden/%s.f32\n", g.name);
        }
        return 0;
    }

    std::printf("golden input/output pairs (plucked strings; any change to the sound shows up here)\n");
    for (auto& g : golden) {
        FILE* h = std::fopen((goldenDir() + g.name + ".f32").c_str(), "rb");
        if (!h) { check(false, g.name, "missing golden file%.0f%.0f", 0, 0); continue; }
        std::vector<float> f; float t; while (std::fread(&t, 4, 1, h) == 1) f.push_back(t); std::fclose(h);
        const Out o = render(g.p, plucks(g.seconds)); double e = 0, s = 0;
        for (size_t i = 0; i < o.L.size() && 2 * i + 1 < f.size(); ++i) { const double dl = o.L[i] - f[2 * i], dr = o.R[i] - f[2 * i + 1]; e += dl * dl + dr * dr; s += (double)f[2 * i] * f[2 * i] + (double)f[2 * i + 1] * f[2 * i + 1]; }
        if (f.size() != 2 * o.L.size()) e = s;   // length changed
        check(db(e / s) < -100, (std::string("matches golden/") + g.name).c_str(), "%.1f dB (limit %.0f)", db(e / s), -100);
    }

    std::printf("every solver converges: a 1 ppm change at the input moves the output by about -120 dB\n");
    {
        const auto x = plucks(1.0);
        for (auto& [name, p] : std::vector<std::pair<const char*, Params>>{{"clean", P({{"gain", 2}, {"master", 4}})}, {"crunch", P({{"gain", 6}})},
                 {"lead, clip 10", P({{"gain", 10}, {"jubilee", 10}})}, {"power section cranked", P({{"gain", 6}, {"master", 10}, {"sag", 10}})}, {"all on 10", ALL10}}) {
            const Out a = render(p, x), b = render(p, x, 1 + 1e-6);
            check(residualDb(a.L, b.L) < -95, name, "%.1f dB (limit %.0f)", residualDb(a.L, b.L), -95);
        }
    }

    std::printf("no subharmonics or runaway aliasing on hard high notes (a steady sine, share of energy off its harmonics)\n");
    for (auto& [name, p, f, lim] : std::vector<std::tuple<const char*, Params, double, double>>{
             {"2637 Hz, gain 10, clip 10", P({{"gain", 10}, {"jubilee", 10}, {"master", 6}}), 2637.0, -28.0},
             {"4186 Hz, gain 10, clip 10", P({{"gain", 10}, {"jubilee", 10}, {"master", 6}}), 4186.0, -28.0},
             {"4186 Hz, gain 8, clip 5", P({{"gain", 8}, {"jubilee", 5}}), 4186.0, -28.0},
             // -39.4 dB in v1.2.0 with Sag at 0 too: the old -40 held only because its Sag 3 lowered the rail at Master 4
             {"4186 Hz, gain 6, master 4 (aliasing budget)", P({{"gain", 6}, {"master", 4}}), 4186.0, -39.0},
             {"2637 Hz, gain 10, master 10 (aliasing budget)", P({{"gain", 10}, {"master", 10}, {"sag", 0}, {"feedback", 0}}), 2637.0, -33.0}}) {
        const Out o = render(p, sine(f, -6, 2.0)); const double v = inharmonicDb(o.L, (size_t)(1.2 * FS), f);
        check(v < lim, name, "%.1f dB (limit %.0f)", v, lim);
    }

    std::printf("exact solvers\n");
    {
        Clamp c; c.set(hwc::JUB_UP_V, hwc::JUB_UP_NVT, hwc::JUB_DN_V, hwc::JUB_DN_NVT); double worst = 0;
        for (double rt : {2e4 + 47, 4e4, 1.3e5}) for (double vo = -300; vo <= 300; vo += 0.0137) {
            const bool up = vo >= 0; const double is = up ? c.isU : c.isD, nvt = up ? c.nvtU : c.nvtD, av = std::abs(vo), k = rt * is;
            const double w = Clamp::lambertW(std::log(k / nvt) + (av + k) / nvt), x = std::min(av + k - nvt * w, av);
            worst = std::max(worst, std::abs(av - x - k * std::expm1(x / nvt)));
        }
        check(worst < 1e-6, "Clip LED strings: KVL error over -300..300 V", "%.2g V (limit %.0g)", worst, 1e-6);
        double jw = 0;
        for (double v = -5; v < 40; v += 0.0071) for (double r : {1e3, 3.8e4, 1e5, 1e6}) {
            const double x = jk::junction(v, r, J201::IS, J201::VT);
            if (v > 0) jw = std::max(jw, std::abs(v - x - r * J201::IS * std::expm1(x / J201::VT)));
        }
        check(jw < 1e-9, "J201 gate junction behind a source: KVL error", "%.2g V (limit %.0g)", jw, 1e-9);
        // the gate-clamp tables against their exact solve, and the source tables against the device equations
        Engine e; e.prepare(FS); e.setParams(P({{"gain", 7}}));
        const CSStage& cold = stages().cold;
        double ce = 0;   // the cold clipper's clamp is tabulated over its source resistance too: check it between the rows
        for (double r : {97.7, 433.0, 1500.0, 4321.0, 8074.0, 12876.0})
            for (double v = cold.vgOn; v < hwc::BUF_SWING; v += 0.0173) ce = std::max(ce, std::abs(cold.gateU(v, std::log(r)) - cold.gateExact(v, r, cold.vdd)));
        // (1.3) V2a's and the power-character gates' clamps are exact solves behind a one-exp early-out: against the full solve
        { const CSStage& v2 = stages().v2a; for (double r : {8e3, 19e3, 40e3}) for (double v = v2.vgOn; v < 25; v += 0.0173)
            ce = std::max(ce, std::abs(CoupledGate::clampGate(v2, v, r, v2.vdd) - v2.gateExact(v, r, v2.vdd))); }
        check(ce < 1e-3, "gate clamps (tables) against their exact solve", "%.2g V (limit %.0g)", ce, 1e-3);
        int unbracketed = 0;   // the exact solve itself brackets its root to 1e-10 V (it once stalled 60 mV from the root)
        for (double r : {97.7, 1500.0, 12876.0}) for (double v = cold.vgOn + 1e-3; v < hwc::BUF_SWING; v += 0.0037) {
            auto f = [&](double g) { return (v - g) / r - J201::IS * std::expm1((g - cold.ts(g, cold.vdd)) / J201::VT); };
            const double g = cold.gateExact(v, r, cold.vdd); unbracketed += !(f(g - 1e-10) >= 0 && f(g + 1e-10) <= 0); }
        check(unbracketed == 0, "gate clamp exact solve: root bracketed to 1e-10 V", "%.0f points off (limit %.0f)", unbracketed, 0);
        double te = 0;
        for (double g = -2.9; g < 13.4; g += 0.0131) { double d, s_, dt, st; cold.solve(g, cold.vdd, d, s_); cold.at(g, cold.vdd, dt, st); te = std::max(te, std::max(std::abs(d - dt), std::abs(s_ - st))); }
        check(te < 2e-3, "cold clipper table against the J201 equations (gate to 13.4 V)", "%.2g V (limit %.0g)", te, 2e-3);
        double cle = 0;   // the Clip strings in closed form against a bracketed Newton solve of their equation behind node K
        {
            Engine c; c.prepare(FS);   // each side solves behind (1 + 2 TT / dt) x the port, its own TT (their stored charge, 1.3)
            for (double v0 = -15; v0 <= 15; v0 += 0.00137) {
                const double rt = c.kn.Z[0][0] * (1 + (v0 >= 0 ? c.kT : c.kTD)) + (v0 >= 0 ? hwc::JUB_UP_RS : hwc::JUB_DN_RS);   // (1.4) and the diodes' series resistance
                auto f = [&](double i) { const double av = std::abs(v0), x = av - rt * i, is = v0 >= 0 ? c.jub.isU : c.jub.isD, nvt = v0 >= 0 ? c.jub.nvtU : c.jub.nvtD;
                    return i - is * std::expm1(x / nvt); };   // falls... rises in i: the string current for which KVL holds
                double lo = 0, hi = std::abs(v0) / rt;
                for (int it = 0; it < 200; ++it) { const double m = 0.5 * (lo + hi); if (f(m) > 0) hi = m; else lo = m; }
                const double ref = (v0 >= 0 ? 1 : -1) * 0.5 * (lo + hi);
                cle = std::max(cle, std::abs(rt * (c.stringCurrent(v0) - ref)));
            }
        }
        check(cle < 1e-9, "Clip LED strings (closed form) against bisection, as volts", "%.2g V (limit %.0g)", cle, 1e-9);
        // the Clip switch (1.4): position 0 leaves the strings out; from 1 to 10 each position's drive brings their knee to a lower voltage at the wiper,
        // while the hold after them takes back what the drive adds, so the position changes the clipping and not the gain (within 3 dB: the rest is the hold's own law)
        double rise = 1e9, held = 0; bool out0 = true, in = true;
        for (int k = 1; k < hwc::CLIP_N; ++k) rise = std::min(rise, 20 * std::log10(hwc::CLIP_RF[k] / hwc::CLIP_RF[k - 1]));
        for (int k = 0; k < hwc::CLIP_N; ++k) held = std::max(held, std::abs(20 * std::log10(hwc::CLIP_RF[k] / hwc::CLIP_RHIN[k])));
        for (int k = 0; k <= hwc::CLIP_N; ++k) { Engine c; c.setParams(P({{"gain", 7}, {"jubilee", (double)k}})); c.prepare(FS); if (k == 0) out0 = !c.jubOn; else in = in && c.jubOn; }
        check(out0 && in, "Clip switch: the strings are out at 0 and in at 1 to 11", "%.0f wrong (max %.0f)", (out0 && in) ? 0.0 : 1.0, 0.0);
        check(rise > 0.5, "Clip 1 to 11: every position drives the strings harder than the last", "%.2f dB at least (min %.1f)", rise, 0.5);
        check(held < 3, "Clip 1 to 11: the hold takes back the drive's gain", "%.2f dB off at most (max %.0f)", held, 3.0);
        // state-space networks against the original nodal solve: the tone stack, random input
        tk::Network<6> n; RefNetwork<6> r;
        auto mk = [](auto& s) { s.rs = 78; s.C(0, 1, 4.7e-9); s.R(1, 4, 12.5e3); s.R(4, 2, 12.5e3); s.R(0, 3, 3.3e3); s.C(3, 2, 0.22e-6); s.C(3, 5, 0.22e-6); s.R(2, 5, 1e4); s.R(5, -1, 1.25e3); s.R(4, -1, 1e5); s.out = 4; s.build(384000); };
        mk(n); mk(r); double er = 0, sg = 0; unsigned q = 7;
        for (int i = 0; i < 200000; ++i) { q = q * 1664525u + 1013904223u; const double x = (q >> 8) / 16777216.0 - 0.5, a1 = r.process(x), b1 = n.process(x); er += (a1 - b1) * (a1 - b1); sg += a1 * a1; }
        check(db(er / sg) < -200, "tone stack (state-space) against a full nodal solve", "%.1f dB (limit %.0f)", db(er / sg), -200);
    }

    std::printf("sessions and the test-only switches\n");
    {   // (1.4) a 1.3 session's Clip opens by sound (HanwellClipMap.h). On the 12-position switch, the released amp's Gain 9.5 / Clip 4.7
        // opens on position 3 (nearest measured by -ln R, with 0.00 dB Output shift); every table entry is a real position and every trim stays inside Output's range
        Params p; p.gain = 9.5; p.jubilee = 4.7; p.trimDb = -3; const double t0 = p.trimDb; hw::migrate::session131(p);
        check(p.jubilee == 3, "1.3 session at Gain 9.5, Clip 4.7: opens on Clip position 3", "position %.0f (want %.0f)", (double)p.jubilee, 3.0);
        check(std::abs(p.trimDb - t0) < 0.3, "1.3 session at Gain 9.5, Clip 4.7: Output barely moves", "%.2f dB (max %.1f)", std::abs(p.trimDb - t0), 0.3);
        const double ge = std::abs(hw::migrate::now(hw::migrate::Gain, p.gain) - hw::migrate::old131(hw::migrate::Gain, 9.5));
        check(ge < 1e-9, "1.3 session: Gain is converted once, after the map reads 1.3's number", "%.2g off (max %.0g)", ge, 1e-9);
        double most = 0; int bad = 0, zero = 0;
        for (int g = 0; g <= 100; ++g) for (int c = 0; c <= 100; ++c) { const auto s = hw::migrate::clip131(g / 10.0, c / 10.0); if (s.pos < 0 || s.pos > hwc::CLIP_N) ++bad; most = std::max(most, std::abs(s.trimDb)); if (c == 0 && s.pos != 0) ++zero; }
        check(bad == 0 && zero == 0, "1.3 session: every Clip value has a position, and Clip 0 stays Clip 0", "%.0f wrong (max %.0f)", (double)(bad + zero), 0.0);
        check(most < 6, "1.3 session: the Output trim is a trim", "%.1f dB at most (max %.0f)", most, 6.0);
    }
    {   // (2026-12-15) the suite's symmetric-strings counterfactual must act: clip_sym=1 changes the output at Clip 10 (it once did nothing,
        // the solver reading the strings' sides built only in prepare(); clip_wide's ev_sym read the asymmetric amp twice)
        Params a = P({{"gain", 7.7}, {"master", 5}, {"jubilee", 10}}); Params b = a; b.clipSym = 1;
        const auto x = sine(196, -10, 1.0); const Out oa = render(a, x), ob = render(b, x);
        std::vector<double> ta(oa.L.begin() + (long)(FS / 2), oa.L.end()), tb(ob.L.begin() + (long)(FS / 2), ob.L.end());
        const double r = residualDb(ta, tb);
        check(r > -40, "clip_sym=1 (test only) changes the output at Clip 10", "%.1f dB residual (limit > %.0f)", r, -40.0);
    }
    std::printf("the plug-in against the circuit (ngspice small-signal response, stored in tests/golden/spice_ac.txt)\n");
    {
        FILE* h = std::fopen((goldenDir() + (HW_REFERENCE ? "../" : "") + "spice_ac.txt").c_str(), "r");   // one ngspice file for both engines
        if (!h) check(false, "spice_ac.txt", "missing%.0f%.0f", 0, 0);
        else {
            char line[512]; double worstAc = 0; int rows = 0;
            while (std::fgets(line, sizeof line, h)) {
                if (line[0] == '#') continue;
                double kv[10], f, ref; int bright = 0;
                if (std::sscanf(line, "%lf %lf %lf %lf %lf %lf %lf %lf %lf %d %lf %lf", &kv[0], &kv[1], &kv[2], &kv[3], &kv[4], &kv[5], &kv[6], &kv[7], &kv[8], &bright, &f, &ref) != 12) continue;
                Params p = P({{"gain", kv[0]}, {"master", kv[1]}, {"feedback", kv[2]}, {"presence", kv[3]}, {"treble", kv[4]}, {"middle", kv[5]}, {"bass", kv[6]}, {"jubilee", kv[7]}, {"sag", kv[8]}, {"bright", (double)bright}, {"cab", 0}});
                p.inputVolts = 1;
                Engine en; en.prepare(FS); en.setParams(p);
                const int n = (int)(0.6 * FS); const double amp = 2e-3; double cc = 0, ss = 0;
                for (int i = 0; i < n; ++i) { double l, rr; en.tick(amp * std::sin(2 * kPi * f * i / FS), l, rr);
                    if (i >= (int)(0.3 * FS)) { cc += en.ch[0].vspk * std::cos(2 * kPi * f * i / FS); ss += en.ch[0].vspk * std::sin(2 * kPi * f * i / FS); } }
                const double g = 20 * std::log10(2 * std::hypot(cc, ss) / (n - (int)(0.3 * FS)) / amp);
                worstAc = std::max(worstAc, std::abs(g - ref)); ++rows;
            }
            std::fclose(h);
            char nm[96]; std::snprintf(nm, sizeof nm, "speaker response at %d settings x frequencies", rows);
            check(rows > 0 && worstAc < 0.5, nm, "%.2f dB (limit %.1f)", worstAc, 0.5);
        }
    }

    std::printf("behaviour\n");
    {
        // knob moves don't discharge the networks: the jump when the tone and gain knobs nudge, against normal playing
        Engine e; e.prepare(FS); Params p = P({{"gain", 5}, {"master", 4}, {"treble", 6}}); e.setParams(p);
        double prev = 0, normal = 0, atMove = 0;
        for (int i = 0; i < 96000; ++i) {
            if (i == 48123) { p.treble = 6.2; p.bass = 5.2; p.gain = 5.1; e.setParams(p); }
            double l, r; e.tick(0.3 * std::sin(2 * kPi * 110 * i / FS), l, r); const double st = std::abs(l - prev); prev = l;
            if (i > 24000 && i < 48000) normal = std::max(normal, st); if (i >= 48123 && i < 48200) atMove = std::max(atMove, st);
        }
        check(atMove / normal < 2.5, "a knob nudge mid-note does not click", "%.2fx a normal step (limit %.1f)", atMove / normal, 2.5);
        {   // the same for Clip, at a gain where its strings conduct
            Engine c; c.prepare(FS); Params q = P({{"gain", 8}, {"jubilee", 5}}); c.setParams(q);
            double pv = 0, nm = 0, at = 0;
            for (int i = 0; i < 96000; ++i) {
                if (i == 48123) { q.jubilee = 5.3; c.setParams(q); }
                double l, r; c.tick(0.3 * std::sin(2 * kPi * 110 * i / FS), l, r); const double st = std::abs(l - pv); pv = l;
                if (i > 24000 && i < 48000) nm = std::max(nm, st); if (i >= 48123 && i < 48200) at = std::max(at, st);
            }
            check(at / nm < 2.5, "a Clip nudge mid-note does not click", "%.2fx a normal step (limit %.1f)", at / nm, 2.5);
        }
        // a knob thrown end to end mid-note glides there (a host's automation can jump): no step much above the playing's
        {
            for (auto& [name, a, b] : std::vector<std::tuple<const char*, Params, Params>>{
                     {"Presence 0 -> 10 at Feedback 10", P({{"gain", 1}, {"master", 2}, {"feedback", 10}, {"presence", 0}}), P({{"gain", 1}, {"master", 2}, {"feedback", 10}, {"presence", 10}})},
                     {"Master 10 -> 0", P({{"gain", 3}, {"master", 10}}), P({{"gain", 3}, {"master", 0}})},
                     {"Treble 0 -> 10", P({{"gain", 2}, {"treble", 0}}), P({{"gain", 2}, {"treble", 10}})}}) {
                Engine c; c.setParams(a); c.prepare(FS); double pv = 0, nm = 0, at = 0, after = 0;
                for (int i = 0; i < 72000; ++i) {
                    if (i == 48000) c.setParams(b);
                    double l, r; c.tick(0.08 * (std::sin(2 * kPi * 196 * i / FS) + std::sin(2 * kPi * 294 * i / FS)), l, r); const double st = std::abs(l - pv); pv = l;
                    if (i > 24000 && i < 48000) nm = std::max(nm, st); if (i >= 48000 && i < 48960) at = std::max(at, st); if (i >= 50400 && i < 62400) after = std::max(after, st);
                }
                check(at / std::max(nm, after) < 3, (std::string(name) + ": no click").c_str(), "%.2fx the largest step around it (limit %.0f)", at / std::max(nm, after), 3);
            }
        }
        // knob moves do no heavy work on the audio thread: a Clip or Gain change costs less than processing 16 samples
        // (both measured here, so the bound scales with the machine and the sanitizers)
        {
            Engine c; c.prepare(FS); Params q = P({{"gain", 6}, {"jubilee", 5}}); c.setParams(q);
            std::vector<float> in(4096, 0.1f), oL(4096), oR(4096);
            auto now = [] { return std::chrono::steady_clock::now(); };
            auto t0 = now(); for (int k = 0; k < 8; ++k) c.process(in.data(), oL.data(), oR.data(), 4096);
            const double perSample = std::chrono::duration<double>(now() - t0).count() / (8 * 4096);
            for (const char* knob : {"Clip", "Gain"}) {
                std::vector<double> cost;
                for (int k = 0; k < 101; ++k) {
                    if (knob[0] == 'C') q.jubilee = 0.1 * k; else q.gain = 0.1 * k;
                    auto t = now(); c.setParams(q); cost.push_back(std::chrono::duration<double>(now() - t).count());
                }
                std::sort(cost.begin(), cost.end());
                const double worst = cost[cost.size() - 3] / perSample;   // all but the two slowest (a preemption is not the engine's)
                check(worst < 16, (std::string("a ") + knob + " move costs less than 16 samples of processing").c_str(), "%.2f samples (limit %.0f)", worst, 16);
            }
        }
        // Sag: at 0 the supply is the plain reservoir; at 10 the power amp's rails droop fast under a hard chord, stay down while
        // it is played, and recover once the playing stops
        {
            std::vector<float> chord((size_t)(3.0 * FS), 0.f);
            { const auto a = plucks(2.0, 0.6); for (size_t i = 0; i < a.size(); ++i) chord[i] = a[i]; }
            for (double sag : {0.0, 10.0}) {
                Engine e2; e2.setParams(P({{"gain", 4}, {"master", 8}, {"sag", sag}, {"feedback", 3}})); e2.prepare(FS);
                const double rest = e2.Bop; double lowest = rest, at20ms = 0, after = 0, off = 0;
                for (size_t i = 0; i < chord.size(); ++i) { double l, r; e2.tick(chord[i], l, r); lowest = std::min(lowest, e2.Bop); off = std::max(off, std::abs(e2.Bop - (e2.Bp - hwc::SAG_DSTAND)));
                    if (i == (size_t)(0.02 * FS)) at20ms = e2.Bop; if (i == chord.size() - 1) after = e2.Bop; }
                if (sag == 0) check(off < 0.01, "Sag 0: the rail is the plain reservoir less the pass devices' standing drop", "%.3f V off it (limit %.2f)", off, 0.01);
                else {
                    check(rest - lowest > 3 && rest - lowest <= hwc::SAG_DMAX + 1.5, "Sag 10: the rail droops 3 V or more under a hard chord", "%.1f V (limit %.0f)", rest - lowest, 3);
                    check(rest - at20ms > 0.5 * (rest - lowest), "Sag 10: the droop comes within 20 ms (over half of it)", "%.1f V (limit %.1f)", rest - at20ms, 0.5 * (rest - lowest));
                    check(rest - after < 0.5, "Sag 10: the rail is back within 0.5 V of rest 1 s after the playing stops", "%.2f V (limit %.1f)", rest - after, 0.5);
                }
            }
        }
        // the amp never oscillates by itself and never blows up
        std::vector<float> burst = plucks(1.0, 4.0); burst.resize((size_t)(4 * FS), 0.f);
        for (auto& [name, pp] : std::vector<std::pair<const char*, Params>>{{"all on 10", ALL10}, {"all on 0", P({{"gain", 0}, {"master", 0}, {"bass", 0}, {"middle", 0}, {"treble", 0}, {"presence", 0}, {"feedback", 0}, {"sag", 0}})}}) {
            const Out o = render(pp, burst); double peak = 0; bool finite = true;
            for (double v : o.L) { finite = finite && std::isfinite(v); peak = std::max(peak, std::abs(v)); }
            check(finite && peak < 20, (std::string(name) + ": 8x-hot input, output stays finite and bounded").c_str(), "peak %.2f (limit %.0f)", finite ? peak : 1e9, 20);
            const double tail = rms(o.L, (size_t)(3.5 * FS), o.L.size());
            check(tail < 1e-5, (std::string(name) + ": silent 2.5 s after the playing stops").c_str(), "rms %.2g (limit %.0g)", tail, 1e-5);
        }
        // the feedback loop is stable at every Feedback and Presence: v1.2.0 oscillated rail to rail at 128 kHz (unheard, but
        // the power amp clipping all the time) with Feedback 9 or more and Presence low, until the output's Zobel network
        {
            double worst = 0;
            for (double fb : {8.0, 9.0, 10.0}) for (double pr : {0.0, 2.0, 5.0, 8.0, 10.0}) {
                Engine e2; Params q = P({{"gain", 4}, {"master", 5}, {"feedback", fb}, {"presence", pr}}); q.cabMode = 0; e2.setParams(q); e2.prepare(FS);
                double mx = 0;
                for (int i = 0; i < 36000; ++i) { double l, r; e2.tick(i < 12000 ? 0.5 * std::sin(2 * kPi * 110 * i / FS) : 0.0, l, r); if (i > 30000) mx = std::max(mx, std::abs(e2.speakerVolts())); }
                worst = std::max(worst, mx);
            }
            check(worst < 1e-3, "Feedback 8-10 x Presence 0-10: the speaker is quiet 0.4 s after a note", "%.2g V (limit %.0g)", worst, 1e-3);
        }
    }

    std::printf("the effects loop\n");
    {
        // hard playing for 3 s: a pluck burst every 0.5 s
        std::vector<float> x((size_t)(3.2 * FS), 0.f);
        for (int k = 0; k < 6; ++k) { const auto b = plucks(0.5, 0.5); for (size_t i = 0; i < b.size(); ++i) x[(size_t)(k * 0.5 * FS) + i] += b[i]; }
        auto env = [](const std::vector<double>& y) { std::vector<double> e; for (size_t i = 0; i + 480 <= y.size(); i += 480) { double s = 0; for (size_t j = i; j < i + 480; ++j) s += y[j] * y[j]; e.push_back(db(s / 480)); } return e; };
        // each speaker's power section with the effects in, against the same setting with them out: no channel may drop
        // out (a power section once blocked for seconds when the plate's DC gain multiplied the phase inverter's bias shift)
        for (auto& [name, base] : std::vector<std::pair<const char*, Params>>{{"master 10", P({{"master", 10}})},
                 {"gain, clip, master 10", P({{"gain", 10}, {"jubilee", 10}, {"master", 10}})}}) {
            const Out dry = render(base, x); const auto ed = env(dry.L);
            double top = -1e9; for (double v : ed) top = std::max(top, v);
            for (auto& [fxName, fx] : std::vector<std::pair<const char*, std::pair<double, double>>>{{"reverb 5", {0, 5}}, {"reverb 10", {0, 10}}, {"echo 10", {10, 0}}, {"echo 10, reverb 10", {10, 10}}}) {
                Params p = base; p.echo = fx.first; p.reverb = fx.second; const Out wet = render(p, x);
                for (int c = 0; c < 2; ++c) {
                    const auto ew = env(c ? wet.R : wet.L); int loud = 0, drop = 0;
                    for (size_t i = 0; i < ed.size(); ++i) if (ed[i] > top - 30) { ++loud; drop += ew[i] < ed[i] - 12; }
                    const double frac = 100.0 * drop / std::max(loud, 1);
                    check(frac < 0.5, (std::string(name) + ", " + fxName + ": " + (c ? "right" : "left") + " channel never drops out").c_str(), "%.1f%% of the loud frames (limit %.1f)", frac, 0.5);
                }
            }
        }
        // (1.3) a held chord stops: its tail decays continuously, no step over 6 dB in a 10 ms frame (either way) from 60 ms after
        // the stop (the dry path's own decay and the plate's pre-delay) until it is under -90 dBFS. Checked with the plate up
        // (the preset, Master 10 + Reverb 10, everything hot) and the loop out; with the echo up, a repeat returns by design
        {
            std::vector<float> chord((size_t)(9 * FS), 0.f);
            const double fr[6] = {82.41, 123.47, 164.81, 207.65, 246.94, 329.63};
            for (size_t i = 0; i < (size_t)(2 * FS); ++i) {
                const double t = i / FS, a = std::min(1.0, t / 0.002) * std::min(1.0, (2.0 - t) / 0.005) * std::exp(-0.4 * t); double v = 0;
                for (double f : fr) v += std::sin(2 * kPi * f * t); chord[i] = (float)(0.08 * a * v);
            }
            for (auto& [name, pp] : std::vector<std::pair<const char*, Params>>{{"preset Hanwell (reverb 2)", P({{"reverb", 2}})},
                     {"master 10, reverb 10", P({{"master", 10}, {"reverb", 10}})}, {"gain 10, master 10, reverb 10", P({{"gain", 10}, {"master", 10}, {"reverb", 10}})},
                     {"defaults, loop out", P({})}}) {
                const Out o = render(pp, chord); double worst = 0, at = 0, prev = 1e9; bool reached = false;
                for (size_t i = (size_t)(2.06 * FS); i + 480 <= o.L.size(); i += 480) {
                    double s = 0; for (size_t j = i; j < i + 480; ++j) s += 0.5 * (o.L[j] * o.L[j] + o.R[j] * o.R[j]);
                    const double l = db(s / 480);
                    if (prev < 1e8 && std::abs(l - prev) > worst) { worst = std::abs(l - prev); at = (double)i / FS - 2.0; }
                    prev = l; if (l < -90) { reached = true; break; }
                }
                check(worst <= 6 && reached, (std::string("tail after a held chord, ") + name + ": no step over 6 dB per 10 ms to -90 dBFS").c_str(), "%.1f dB (limit %.0f)", worst, 6);
                (void)at;
            }
        }
        // with the effects passing the send straight through, the loop in matches the loop out at normal settings
        for (auto& [name, base] : std::vector<std::pair<const char*, Params>>{{"gain 4, master 4", P({{"gain", 4}, {"master", 4}})},
                 {"gain 7, clip 7, master 5, sag 5", P({{"gain", 7}, {"jubilee", 7}, {"master", 5}, {"sag", 5}, {"feedback", 5}})}, {"gain 6, master 8, sag 7", P({{"gain", 6}, {"master", 8}, {"sag", 7}, {"feedback", 3}})}}) {
            Engine a; a.prepare(FS); a.setParams(base);
            Params q = base; q.reverb = 1; Engine b; b.prepare(FS); b.setParams(q);
            double ea = 0, eb = 0;
            for (size_t i = 0; i < x.size(); ++i) { double l, r, l2, r2, m[8]; a.tick(x[i], l, r); b.preamp(x[i], m); for (int k = 0; k < 8; ++k) m[k] = b.masterIn(m[k]); const double d = b.send(m); b.powerPair(d, d, l2, r2); (void)r; ea += l * l; eb += l2 * l2; }
            check(std::abs(db(eb / ea)) < 0.25, (std::string("loop in matches loop out: ") + name).c_str(), "%+.3f dB (limit %.2f)", db(eb / ea), 0.25);
        }
    }

    lowRates();
    effectInPop();

    // (1.3) the latency the plug-in reports (setLatencySamples) is the dry path's converter delay: within 1 sample of the
    // upsampler + downsampler's group delay measured at 1 kHz (phase slope between 990 and 1010 Hz: unwrapped up to 200 samples at 8 kHz), at every host rate
    std::printf("latency\n");
    for (double fs : {8000.0, 11025.0, 16000.0, 22050.0, 44100.0, 48000.0, 88200.0, 96000.0, 176400.0, 192000.0}) {   // (1.3.1) the low rates too
        Engine e; e.prepare(fs);
        OSUp u; OSDown d; u.prepare(e.OS, linearConverters(fs)); d.prepare(e.OS, linearConverters(fs)); const int N = 1 << 14; std::vector<double> h((size_t)N); double b[kMaxOS];
        for (int n = 0; n < N; ++n) { u.process(n == 0 ? 1.0 : 0.0, b); h[(size_t)n] = d.process(b); }
        auto ph = [&](double f) { std::complex<double> z = 0; for (int n = 0; n < N; ++n) z += h[(size_t)n] * std::polar(1.0, -2 * kPi * f / fs * n); return std::arg(z); };
        double dp = ph(1010) - ph(990); while (dp > kPi) dp -= 2 * kPi; while (dp < -kPi) dp += 2 * kPi;
        const double gd = -dp / (2 * kPi * 20 / fs);
        char nm[96]; std::snprintf(nm, sizeof nm, "reported latency at %.1f kHz (%d) vs group delay %.2f", fs / 1000, e.latencySamples(), gd);
        check(std::abs(e.latencySamples() - gd) <= 1.0, nm, "%.2f samples off (limit %.0f)", std::abs(e.latencySamples() - gd), 1);
    }

    std::printf(failures ? "\n%d FAILED\n" : "\nall passed\n", failures);
    return failures ? 1 : 0;
}
