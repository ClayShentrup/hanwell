// hanwell — a 50-watt EL34 amplifier in the Marshall line, solved from its circuit.
// One continuous amp: the gain knob runs from a singing clean to full saturation. Echo and a plate follow the speaker.
// Signals are in volts. SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "TubeKit.h"

namespace hw {
using namespace tk;

// a smooth function on a uniform grid, read back with cubic (Catmull-Rom) interpolation; the exact function outside it
struct Table {
    std::vector<double> y; double x0 = 0, x1 = 1, inv = 1; std::function<double(double)> f;
    void build(std::function<double(double)> fn, double a, double b, int n) {
        f = fn; x0 = a; x1 = b; inv = (n - 1) / (b - a); y.resize((size_t)n + 2);
        for (int i = -1; i <= n; ++i) y[(size_t)(i + 1)] = fn(a + i / inv);
    }
    inline double operator()(double x) const {
#ifdef HW_EXACT_TABLES
        return f(x);
#endif
        if (!(x > x0 && x < x1)) return f(x);
        const double t = (x - x0) * inv; const int i = (int)t; const double u = t - i;
        const double* p = &y[(size_t)i];   // p[0..3] = samples i-1 .. i+2
        return p[1] + 0.5 * u * (p[2] - p[0] + u * (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3] + u * (3 * (p[1] - p[2]) + p[3] - p[0])));
    }
};

// Koren pentode model, EL34 (MU 11, EX 1.35, KG1 650, KG2 4200, KP 60, KVB 24; normankoren.com)
struct EL34 {
    static constexpr double MU = 11, EX = 1.35, KG1 = 650, KG2 = 4200, KP = 60, KVB = 24;
    static double e1(double vg2k, double vgk) {
        if (vg2k <= 1) return 0;
        const double a = KP * (1 / MU + vgk / vg2k);
        return vg2k / KP * (a > 30 ? a : std::log1p(std::exp(a)));
    }
    // the plate current separates: ia = E(vg2k, vgk) * atan(vak / KVB). E holds every transcendental but the atan, and the
    // grid and screen voltages are fixed while the output stage is solved, so E is computed once per tube per sample
    static double E(double vg2k, double vgk) { const double e = e1(vg2k, vgk); return e > 0 ? 2 * std::pow(e, EX) / KG1 : 0; }
    // E is homogeneous in the screen voltage: E = vg2k^EX T(vgk / vg2k), T(u) = 2/KG1 (softplus(KP (1/MU + u)) / KP)^EX
    static double Tu(double u) { const double a = KP * (1 / MU + u), sp = a > 30 ? a : std::log1p(std::exp(a)); return 2 * std::pow(sp / KP, EX) / KG1; }
    static double iaE(double E, double vak) { return vak > 0 && E > 0 ? E * std::atan(vak / KVB) : 0; }
    static double diaE(double E, double vak) { return vak > 0 && E > 0 ? E / KVB / (1 + vak * vak / (KVB * KVB)) : 0; }
    static double ia(double vg2k, double vgk, double vak) {
        if (vak <= 0) return 0;
        const double e = e1(vg2k, vgk);
        return e > 0 ? 2 * std::pow(e, EX) / KG1 * std::atan(vak / KVB) : 0;
    }
    static double dia(double vg2k, double vgk, double vak) {   // d ia / d vak
        if (vak <= 0) return 0;
        const double e = e1(vg2k, vgk);
        return e > 0 ? 2 * std::pow(e, EX) / KG1 / KVB / (1 + vak * vak / (KVB * KVB)) : 0;
    }
    static double is(double vg2k, double vgk) {
        const double x = vgk + vg2k / MU;
        return x > 0 ? std::pow(x, EX) / KG2 : 0;
    }
    // grid conduction, ~1k once conducting
    static constexpr double IGR = 1000, IGC = 0.5;
    static double ig(double v) { return v > 0 ? v * v / (1000 * (v + 0.5)) : 0; }
    static double dig(double v) { return v > 0 ? (v * v + v) / (1000 * (v + 0.5) * (v + 0.5)) : 0; }
};

// triode stage with an UNBYPASSED cathode resistor (the 2203 cold clipper, V2a): the cathode follows the signal at once,
// so plate and cathode voltage are tabulated against the grid voltage
struct UnbypassedStage {
    double B = 300, Ra = 100e3, Rk = 10e3;
    static constexpr int NV = 1601; static constexpr double V0 = -60, V1 = 20;
    std::vector<float> tp, tk_; double vpq = 0, vkq = 0, rout = 60e3;
    void solve(double vg, double& vp, double& vk) const {
        double lo = 0, hi = B / (Ra + Rk);
        for (int it = 0; it < 50; ++it) {
            const double i = 0.5 * (lo + hi), k = i * Rk, p = B - i * Ra;
            if (Koren12AX7::ip(vg - k, p - k) > i) lo = i; else hi = i;
        }
        const double i = 0.5 * (lo + hi); vk = i * Rk; vp = B - i * Ra;
    }
    void build() {
        tp.resize(NV); tk_.resize(NV);
        for (int n = 0; n < NV; ++n) { double p, k; solve(V0 + (V1 - V0) * n / (NV - 1), p, k); tp[(size_t)n] = (float)p; tk_[(size_t)n] = (float)k; }
        solve(0, vpq, vkq);
        // output resistance with an unbypassed cathode: Ra || (rp + (mu+1) Rk); rp from the Koren slope
        const double d = 0.5, i1 = Koren12AX7::ip(-vkq, vpq - vkq + d), i0 = Koren12AX7::ip(-vkq, vpq - vkq - d);
        const double rp = 2 * d / std::max(i1 - i0, 1e-12), ra = rp + 101 * Rk;
        rout = Ra * ra / (Ra + ra);
    }
    inline void at(double vg, double& vp, double& vk) const {
        const double x = clampd((vg - V0) / (V1 - V0) * (NV - 1), 0, NV - 1.001); const int i = (int)x; const double f = x - i;
        vp = tp[(size_t)i] + f * (tp[(size_t)i + 1] - tp[(size_t)i]);
        vk = tk_[(size_t)i] + f * (tk_[(size_t)i + 1] - tk_[(size_t)i]);
    }
    double lam = 1;   // supply / nominal supply
    inline double tick(double vg) const { double vp, vk; at(vg / lam, vp, vk); return lam * (vp - vpq); }
    inline double cathode(double vg) const { double vp, vk; at(vg / lam, vp, vk); return lam * vk; }
};

// a diode string to ground behind a Thevenin source: the string voltage x solves vo = x + rt * Is (exp(x/nvt) - 1).
// Exactly, x = vo + k - nvt W(z) with k = rt Is and ln z = ln(k/nvt) + (vo + k)/nvt (W: Lambert's function), so W is found
// from w + ln w = ln z by Newton steps from the asymptotic guess. No memory between samples, nothing left unconverged.
struct Clamp {
    double isU = 1e-12, nvtU = 0.1, isD = 1e-12, nvtD = 0.1;
    void set(double vUp, double nvtUp, double vDn, double nvtDn) {   // vUp/vDn: string voltage at 1 mA
        nvtU = nvtUp; isU = 1e-3 / std::exp(vUp / nvtUp); nvtD = nvtDn; isD = 1e-3 / std::exp(vDn / nvtDn);
    }
    static double lambertW(double lnz) {   // principal branch, from ln z
        double w;
        if (lnz < -2) { const double z = std::exp(lnz); w = z * (1 - z); }
        else if (lnz < 1.5) w = 0.567 * std::exp(0.6 * (lnz));   // near W(e^0) = 0.567
        else w = lnz - std::log(lnz);
        for (int it = 0; it < 5; ++it) w = std::max(w * (1 + lnz - std::log(w)) / (1 + w), 1e-300);
        return w;
    }
    inline double current(double vo, double rt) const {
        const bool up = vo >= 0; const double is = up ? isU : isD, nvt = up ? nvtU : nvtD, av = std::abs(vo), k = rt * is;
        const double w = lambertW(std::log(k / nvt) + (av + k) / nvt);
        const double x = std::min(av + k - nvt * w, av);
        const double i = x / nvt < 30 ? is * std::expm1(x / nvt) : (av - x) / rt;
        return up ? i : -i;
    }
};

// two EL34s, fixed bias, push-pull into a 3.4k primary; the supply sags through the rectifier and the Sag resistance
struct PowerStage {
    double Raa = 3400, Vnl = 485, Rsup = 20, Cres = 100e-6, Rscreen = 1000, preI = 0.012, bias = -44;
    double B = 460, V = 0, Vp = 0, kb = 0, isc = 0;
    // the tube equations' transcendental parts, tabulated (cubic, ~1e-9 relative): T(u) for the plate, x^EX for the screen,
    // atan for the plate's knee
    Table tT, tPow, tAtan, tVs;
    void tables() {
        if (!tT.y.empty()) return;
        tT.build(EL34::Tu, -1.0, 0.25, 40001);
        tPow.build([](double x) { return x > 0 ? std::pow(x, EL34::EX) : 0.0; }, 0.0, 128.0, 65537);
        tAtan.build([](double z) { return std::atan(z); }, 0.0, 64.0, 65537);
        tVs.build([](double v) { return v > 0 ? std::pow(v, EL34::EX) : 0.0; }, 100.0, 600.0, 20001);
    }
    inline double Ef(double vsEX, double vs, double vgk) const { return vs > 1 ? vsEX * tT(vgk / vs) : 0; }
    inline double iaT(double E, double vak) const { return vak > 0 && E > 0 ? E * tAtan(vak / EL34::KVB) : 0; }
    inline double isT(double vs, double vgk) const { return tPow(vgk + vs / EL34::MU) / EL34::KG2; }
    void prepare(double fs) {
        tables();
        kb = 1 / (Cres * fs); B = Vnl - 0.08 * Rsup; V = Vp = 0;
        for (int it = 0; it < 3000; ++it) {
            const double vs = B - Rscreen * isc;
            const double a = EL34::ia(vs, bias, B), s = EL34::is(vs, bias);
            isc = s; B += 0.01 * (Vnl - Rsup * (2 * (a + s) + preI) - B);
        }
    }
    inline double tick(double vga, double vgb) {   // grid-cathode voltages of the two tubes
        const double vs = B - Rscreen * isc, h = Raa / 2;
        const double vsEX = tVs(vs), Ea = Ef(vsEX, vs, vga), Eb = Ef(vsEX, vs, vgb);
        double v = 2 * V - Vp, lo = -2 * B, hi = 2 * B;   // start from the straight-line prediction of the last two samples
        for (int it = 0; it < 60; ++it) {   // f rises with v: Newton inside a shrinking bracket, halving when a step leaves it
            const double va = B - v / 2, vb = B + v / 2;
            const double f = v - h * (iaT(Ea, va) - iaT(Eb, vb));
            const double df = 1 + h * 0.5 * (EL34::diaE(Ea, va) + EL34::diaE(Eb, vb));
            if (f < 0) lo = v; else hi = v;
            double n = v - f / df; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - v) < 1e-6) { v = n; break; }
            v = n;
        }
        Vp = V; V = v;
        const double ia = iaT(Ea, B - v / 2), ib = iaT(Eb, B + v / 2);
        isc = 0.5 * (isT(vs, vga) + isT(vs, vgb));
        B += kb * ((Vnl - B) / Rsup - (ia + ib + 2 * isc) - preI);
        return v;
    }
};

// ---------------------------------------------------------------- echo and plate (after the speaker, at the base rate)
struct DelayLine {
    std::vector<float> b; int w = 0, mask = 0;
    void init(int minLen) { int n = 1; while (n < minLen + 4) n <<= 1; b.assign(n, 0.f); mask = n - 1; w = 0; }
    void reset() { std::fill(b.begin(), b.end(), 0.f); }
    inline void push(double x) { b[w] = (float)x; w = (w + 1) & mask; }
    inline double tap(double d) const {   // d samples behind the newest (>= 1), cubic interpolation
        const double p = w - d; int i = (int)std::floor(p); const double f = p - i;
        const double y0 = b[(i - 1) & mask], y1 = b[i & mask], y2 = b[(i + 1) & mask], y3 = b[(i + 2) & mask];
        const double c1 = 0.5 * (y2 - y0), c2 = y0 - 2.5 * y1 + 2 * y2 - 0.5 * y3, c3 = 0.5 * (y3 - y0) + 1.5 * (y1 - y2);
        return ((c3 * f + c2) * f + c1) * f + y1;
    }
};

// 8-line feedback delay network with input diffusion and slow modulation (set small and bright, it is a plate)
struct Hall {
    static constexpr int NL = 8;
    DelayLine line[NL], pre, ap[4]; Biquad damp[NL]; double len[NL] = {}, g[NL] = {}, apd[4] = {}, ph = 0, fs = 48000;
    void prepare(double s) {
        fs = s;
        for (auto& x : line) x.init((int)(0.25 * fs));
        pre.init((int)(0.2 * fs));
        const double a[4] = {5.3, 7.9, 11.3, 17.1};
        for (int i = 0; i < 4; ++i) { apd[i] = a[i] * 1e-3 * fs; ap[i].init((int)apd[i] + 8); }
    }
    void reset() { for (auto& x : line) x.reset(); pre.reset(); for (auto& x : ap) x.reset(); for (auto& b : damp) b.reset(); }
    void set(double decaySec, double size) {
        const double base[NL] = {37.1, 41.9, 47.3, 53.3, 59.9, 67.7, 73.1, 83.9};
        for (int i = 0; i < NL; ++i) {
            len[i] = base[i] * size * 1e-3 * fs;
            g[i] = std::pow(10.0, -3 * (len[i] / fs) / decaySec);
            damp[i].lp1(6500, fs);
        }
    }
    inline void tick(double x, double& oL, double& oR) {
        pre.push(x);
        double v = pre.tap(0.035 * fs);
        for (int i = 0; i < 4; ++i) {   // allpass diffusers
            const double dd = ap[i].tap(apd[i]), u = v + 0.62 * dd;
            ap[i].push(u); v = dd - 0.62 * u;
        }
        ph += 0.13 / fs; if (ph >= 1) ph -= 1;
        double y[NL];
        for (int i = 0; i < NL; ++i) {
            const double mod = (i & 1 ? 1 : -1) * 0.0004 * fs * std::sin(2 * kPi * (ph + i * 0.125));
            y[i] = damp[i].process(line[i].tap(len[i] + (i < 4 ? mod : 0))) * g[i];
        }
        // 8x8 Hadamard (normalised)
        double h[NL]; for (int i = 0; i < NL; ++i) h[i] = y[i];
        for (int s = 1; s < NL; s <<= 1)
            for (int i = 0; i < NL; i += 2 * s)
                for (int j = i; j < i + s; ++j) { const double a = h[j], b = h[j + s]; h[j] = a + b; h[j + s] = a - b; }
        for (int i = 0; i < NL; ++i) line[i].push(h[i] * 0.35355339 + v);
        oL = y[0] + y[2] + y[4] + y[6]; oR = y[1] + y[3] + y[5] + y[7];
        oL *= 0.5; oR *= 0.5;
    }
};

struct Params {
    double gain = 4, bass = 5, middle = 5, treble = 6, presence = 5, feedback = 5, sag = 2, jubilee = 0, master = 5;
    bool bright = false;
    double reverb = 0, echo = 0, echoMs = 350;   // reverb mix 0..10, echo 0..10 (level and repeats), echo time in ms
    double inputVolts = 1.6, trimDb = 0;
    bool cabOn = true;
    bool operator==(const Params&) const = default;
};

class Engine {
public:
    void prepare(double sampleRate) {
        fs = sampleRate; FSI = fs * OS;
        aaup.set(19000, FSI); aadn.set(19000, FSI);
        v1.B = 300; v1.Ra = 100e3; v1.Rk = 2700; v1.Ck = 0.68e-6; v1.build(FSI);
        cold.B = 300; cold.Ra = 100e3; cold.Rk = 10e3; cold.build();
        v2.B = 300; v2.Ra = 100e3; v2.Rk = 820; v2.build();
        cf.B = 300; cf.Rk = 100e3; cf.build(v2.vpq);
        pi.B = 340; pi.RaA = 82e3; pi.RaB = 100e3; pi.Rb = 470; pi.Rt = 10e3; pi.build();
        for (auto* g : {&ga, &gb}) { g->Rs = 40e3; g->C = 0.022e-6; g->Rg = 220e3; g->build(FSI); }
        jub.set(2.75, 0.13, 2.15, 0.12);      // red LED + 2x 1N4007 one way, red LED + 1x 1N4007 the other (2555)
        echoL.init((int)(1.05 * fs)); plate.prepare(fs); echoLP.lp1(3200, fs); echoHP.hp1(150, fs);
        reset(); update(p, true);
    }
    void reset() {
        aaup.reset(); aadn.reset(); v1.vk = v1.vkq; ga.reset(); gb.reset();
        volN.reset(); jN.reset(); intN.reset(); stack.reset(); spk.reset(); fbN.reset(); echoL.reset(); plate.reset(); echoLP.reset(); echoHP.reset();
        for (auto* b : {&cab0, &cab1, &cab2, &cab3, &cab4, &cab5, &cab6, &piHP, &piLA, &piLB, &otLP, &otHP}) b->reset();
        pw.prepare(FSI); vfb = 0; vspkPrev = 0;
        { PowerStage stiff = pw; stiff.Rsup = 20; stiff.prepare(FSI); bRef = stiff.B; }   // the supply at Sag 0 is "nominal"
        lamPi = lamPre = pw.B / bRef; v1.lam = cold.lam = v2.lam = cf.lam = lamPre;
        kPi = 1 / (0.08 * FSI); kPre = 1 / (0.16 * FSI);
    }
    void setParams(const Params& np) { if (!(np == p)) update(np, false); }
    const Params& params() const { return p; }

    inline double tick(double x) {   // the amp alone, mono
        const double xin = x * p.inputVolts;
        double ydec = 0;
        for (int k = 0; k < OS; ++k) {
            const double u = aaup.process(k == 0 ? xin * OS : 0.0);
            double y = amp(u);
            y = aadn.process(y);
            if (k == 0) ydec = y;
        }
        return ydec * gOut;
    }
    // the amp, then the echo and the plate: mono in, stereo out
    inline void tick(double x, double& oL, double& oR) {
        const double dry = tick(x);
        double y = dry;
        if (echoOn) {
            ph += 0.27 / fs; if (ph >= 1) ph -= 1;
            const double d = p.echoMs * 1e-3 * fs + 0.0004 * fs * std::sin(2 * kPi * ph);   // a little tape wow
            const double e = echoL.tap(d);
            echoL.push(dry + echoFb * std::tanh(echoHP.process(echoLP.process(e)) * 0.9) / 0.9);
            y += echoMix * e;
        }
        oL = oR = y;
        if (reverbOn) { double l, r; plate.tick(y, l, r); oL += reverbMix * l; oR += reverbMix * r; }
    }
    void process(const float* in, float* outL, float* outR, int n) { for (int i = 0; i < n; ++i) { double l, r; tick(in[i], l, r); outL[i] = (float)l; outR[i] = (float)r; } }

    double primaryVolts() const { return pw.V; }
    int echoCap() const { return (int)(1.0 * fs); }
    double supplyVolts() const { return pw.B; }

private:
#ifndef HW_OS
#define HW_OS 8
#endif
    static constexpr int OS = HW_OS;
    Params p;
    double fs = 48000, FSI = 384000;
    Butter8 aaup, aadn;
    TriodeStage v1; UnbypassedStage cold, v2; CathodeFollower cf; LTP pi; PowerStage pw;
    CoupledGrid<EL34> ga, gb; Clamp jub;
    Network<4> volN; Network<3> jN; Network<2> intN; Network<6> stack; Network<3> spk; Network<2> fbN;
    Biquad cab0, cab1, cab2, cab3, cab4, cab5, cab6, piHP, piLA, piLB, otLP, otHP, echoLP, echoHP;
    DelayLine echoL; Hall plate;
    bool echoOn = false, reverbOn = false; double echoMix = 0, echoFb = 0, reverbMix = 0, ph = 0;
    double gainA = 0.3, masA = 0.5, rWiper = 1e5, rj = 1e9, rInt = 235e3, rJ = 120e3;
    double vfb = 0, vspkPrev = 0, fbSign = 1, gOut = 1, tapScale = 1.0 / 20.6, spkScale = 1;
    bool jubOn = false;
    double lamPi = 1, lamPre = 1, kPi = 0, kPre = 0, bRef = 483;

    inline double amp(double vin) {
        // V1a: 68k stopper, 1M leak
        const double g1 = gridClamp(vin * 1e6 / 1.068e6, 63.7e3, v1.vk);
        const double p1 = v1.tick(g1, g1 > v1.vk ? Koren12AX7::ig(g1 - v1.vk) : 0);
        // .022u -> 470k || 470p -> gain pot (1M log, bright cap across its top) -> cold clipper grid
        const double w = volN.process(p1);
        const double g2 = gridClamp(w, rWiper, cold.cathode(w));
        const double p2 = cold.tick(g2);
        // .022u -> 470k || 470p -> node Y (470k to ground): the Jubilee LEDs and the next grid hang here
        double j = jN.process(p2);                                   // node J, open-circuit
        if (jubOn) j -= jub.current(j, rJ + rj) * rJ;                // the Jubilee LEDs pull node J toward their knee
        double y = intN.process(j);
        // V2a (100k / 820 unbypassed) -> DC-coupled cathode follower -> tone stack
        const double g4 = gridClamp(y, rInt, v2.cathode(y));
        const double p4 = v2.tick(g4);
        const double st = stack.process(cf.tick(p4));
        // master (1M log) -> .022u -> phase inverter, with the speaker feedback at its second input
        const double vm = piHP.process(st * masA);
        double oa, ob; pi.tick((vm + fbSign * vfb) / lamPi, oa, ob); oa *= lamPi; ob *= lamPi;
        oa = piLA.process(oa); ob = piLB.process(ob);          // 47p across the PI plates, EL34 grid stoppers + Miller
        const double va = ga.tick(oa, -pw.bias, 0) + pw.bias, vb = gb.tick(ob, -pw.bias, 0) + pw.bias;
        const double v = pw.tick(va, vb);
        // the rest of the supply hangs off B+ through RC filters (~10k / 16u each): the phase inverter's node follows in
        // ~80 ms, the preamp's in ~160 ms, so a hard chord pulls the whole amp down a moment later and it swells back
        lamPi += kPi * (pw.B / bRef - lamPi);
        lamPre += kPre * (lamPi - lamPre);
        v1.lam = cold.lam = v2.lam = cf.lam = lamPre;
        // speaker load: the EL34s drive the voice coil through their own plate resistance; feedback flattens that
        const double vp = spk.process(otLP.process(otHP.process(v))) * spkScale;   // output transformer: primary inductance, leakage L and winding C          // primary volts across the real speaker
        const double tap = vp * tapScale;                      // 8-ohm tap
        vfb = fbN.process(tap);
        return cab(tap);
    }

    inline double cab(double x) { if (!p.cabOn) return x; return cab6.process(cab5.process(cab4.process(cab3.process(cab2.process(cab1.process(cab0.process(x))))))); }

    void update(const Params& np, bool force) {
        const bool tone = force || np.gain != p.gain || np.bright != p.bright || np.treble != p.treble || np.middle != p.middle || np.bass != p.bass
                       || np.presence != p.presence || np.feedback != p.feedback || np.jubilee != p.jubilee || np.sag != p.sag || np.master != p.master;
        p = np;
        // echo: one knob raises the level and the repeats together; reverb: one knob raises the level and the length
        echoOn = p.echo >= 0.05; echoMix = 0.075 * p.echo; echoFb = 0.055 * p.echo;
        p.echoMs = clampd(p.echoMs, 60, 1000);
        reverbOn = p.reverb >= 0.05; reverbMix = 0.075 * p.reverb;
        plate.set(1.0 + 0.2 * p.reverb, 0.62);
        if (!tone) { gOut = std::pow(10.0, p.trimDb / 20) * kOut; return; }
        // gain pot network (2203): V1a plate (its output resistance) -> .022u -> 470k || 470p -> pot top -> 1M log -> ground;
        // the wiper feeds the cold clipper; Bright puts 1n across the pot's upper part
        gainA = clampd(taperA(p.gain / 10), 0.001, 0.999);
        volN.clear(); volN.rs = v1.rout;
        volN.C(0, 1, 0.022e-6);                                 // 1: after the coupling cap
        volN.R(1, 2, 470e3); volN.C(1, 2, 470e-12);             // 2: pot top
        volN.R(2, 3, 1e6 * (1 - gainA) + 1);                    // 3: wiper
        if (p.bright) volN.C(2, 3, 1e-9);
        volN.R(3, -1, 1e6 * gainA + 1);
        volN.out = 3; volN.build(FSI);
        { const double top = 470e3 + 1e6 * (1 - gainA), bot = 1e6 * gainA + 1; rWiper = top * bot / (top + bot); }
        // interstage (2203): cold clipper plate -> .022u -> 470k || 470p -> node Y -> 470k to ground
        // cold clipper plate -> .022u -> 47k -> node J (the Jubilee clipper, 220p to ground) -> 470k || 470p -> node Y -> 470k to ground.
        // As in the 2555, the LEDs sit where the plate still swings tens of volts, ahead of the next grid; 220p rather than the
        // 2555's 1n keeps the amp's top end when the clipper is out.
        jN.clear(); jN.rs = cold.rout;
        jN.C(0, 1, 0.022e-6);
        jN.R(1, 2, 47e3);
        jN.C(2, -1, 220e-12);
        jN.R(2, -1, 620e3);                                         // the interstage that follows, as a load
        jN.out = 2; jN.build(FSI);
        rJ = (cold.rout + 47e3) * 620e3 / (cold.rout + 47e3 + 620e3);
        intN.clear(); intN.rs = 1;                                  // driven from node J: 470k || 470p into 150k, as the 2555
        intN.R(0, 1, 470e3); intN.C(0, 1, 470e-12);                 // pads its clipper (lead master + 47k) so the LEDs, not the
        intN.R(1, -1, 150e3);                                       // next grid, do the clipping
        intN.out = 1; intN.build(FSI);
        rInt = 470e3 * 150e3 / 620e3;
        // Jubilee: the LED string behind a 470k (rev log) control; 0 = switched out
        jubOn = p.jubilee >= 0.05;
        rj = 220 + 470e3 * taperA(1 - p.jubilee / 10);
        // Marshall tone stack (Fender topology): 470p treble cap, 250k lin treble, 33k slope, .022u bass, .022u mid, 1M log bass, 25k lin mid; load: 1M master
        const double t = clampd(p.treble / 10, 0.002, 0.998), b = clampd(taperA(p.bass / 10), 0.001, 0.999), m = clampd(p.middle / 10, 0.002, 0.998);
        stack.clear(); stack.rs = 1000;
        stack.C(0, 1, 470e-12);
        stack.R(1, 4, 250e3 * (1 - t) + 1);
        stack.R(4, 2, 250e3 * t + 1);
        stack.R(0, 3, 33e3);
        stack.C(3, 2, 0.022e-6);
        stack.C(3, 5, 0.022e-6);
        stack.R(2, 5, 1e6 * b + 1);
        stack.R(5, -1, 25e3 * m + 50);
        stack.R(4, -1, 1e6);
        stack.out = 4; stack.build(FSI);
        masA = clampd(taperA(p.master / 10), 0.0005, 1);
        piHP.hp1(7, FSI);
        piLA.lp1(45000, FSI); piLB.lp1(45000, FSI);   // ~40k source into 47p/2 + 5.6k stopper into ~50p Miller
        otLP.lp2(28000, 0.7, FSI); otHP.hp2(30, 0.6, FSI);
        // supply: Sag adds series resistance (0 = stiff silicon, 10 = a soft valve rectifier and then some)
        if (pw.Rsup != 20 + 120 * p.sag) { pw.Rsup = 20 + 120 * p.sag; if (!force) { pw.prepare(FSI); lamPi = lamPre = pw.B / bRef; } }
        // speaker: Celestion Greenback-type 4x12 (Re 6.4, Le .35 mH, fs 75 Hz), driven through ~9x its impedance
        spk.clear(); spk.rs = 72;
        { const double Re = 6.4, Qms = 4.0, Qes = 0.6, w = 2 * kPi * 75, Res = Re * Qms / Qes;
          spk.R(0, 1, Re); spk.L(1, 2, 0.35e-3); spk.R(2, -1, Res); spk.L(2, -1, Res / (w * Qms)); spk.C(2, -1, Qms / (w * Res)); }
        spk.out = 0; spk.build(FSI);
        spkScale = (72.0 + 8.0) / 8.0;
        // feedback: 8-ohm tap -> R_nfb (Feedback knob) -> node F -> 4.7k to ground; presence: .1u + 5k pot from F to ground
        const double f = clampd(p.feedback / 10, 0, 1);
        const double rn = f < 0.02 ? 1e9 : 150e3 / (f * f);   // 10 = 150k from the 8-ohm tap (a 2203's 100k from its 4-ohm tap)
        fbN.clear(); fbN.rs = rn;
        fbN.R(0, -1, 4700);
        fbN.C(0, 1, 0.1e-6);
        fbN.R(1, -1, 5000 * (1 - clampd(p.presence / 10, 0, 1)) + 47);
        fbN.out = 0; fbN.build(FSI);
        setCab();
        gOut = std::pow(10.0, p.trimDb / 20) * kOut;
    }

    double kOut = 0.008116;   // about -18 LUFS for a guitar DI at gain 4, master 5
    // 4x12 and a close mic, fitted (least squares, 1/6 octave, 70 Hz - 9 kHz, tone controls at noon) to captures of the two amps
    // Clay aimed Hanwell at: a 100 W Super Bass (two settings; Page's studio amp from Led Zeppelin II on) and a JCM800 2203
    // (two settings; Gossard's around Ten), all playing the same guitar: 1.0 dB rms against their average.
    // HP2 (f, Q), four peaks (f, dB, Q), two LP2 (f, Q)
    static constexpr double kCab[18] = {113.5481, 2.0000, 537.1525, -6.9746, 4.0000, 1543.3169, -7.7504, 1.2470, 4992.3845, -9.2158, 5.0000, 987.2822, -9.0737, 3.5291, 1941.5132, 0.9429, 5147.1839, 2.5000};
    void setCab() {
        const double* c = kCab;
        cab0.hp2(c[0], c[1], FSI); cab1.peak(c[2], c[3], c[4], FSI); cab2.peak(c[5], c[6], c[7], FSI);
        cab3.peak(c[8], c[9], c[10], FSI); cab4.peak(c[11], c[12], c[13], FSI); cab5.lp2(c[14], c[15], FSI); cab6.lp2(c[16], c[17], FSI);
    }
};

} // namespace hw
