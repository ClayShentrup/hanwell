// hanwell — a 50-watt EL34 amplifier in the Marshall line, solved from its circuit.
// One gain knob runs from a singing clean through Plexi and Astoria crunch to Friedman-style saturation.
// Signals are in volts. SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "TubeKit.h"

namespace hw {
using namespace tk;

// Koren pentode model, EL34 (MU 11, EX 1.35, KG1 650, KG2 4200, KP 60, KVB 24; normankoren.com)
struct EL34 {
    static constexpr double MU = 11, EX = 1.35, KG1 = 650, KG2 = 4200, KP = 60, KVB = 24;
    static double e1(double vg2k, double vgk) {
        if (vg2k <= 1) return 0;
        const double a = KP * (1 / MU + vgk / vg2k);
        return vg2k / KP * (a > 30 ? a : std::log1p(std::exp(a)));
    }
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
    inline double tick(double vg) const { double vp, vk; at(vg, vp, vk); return vp - vpq; }
    inline double cathode(double vg) const { double vp, vk; at(vg, vp, vk); return vk; }
};

// a diode string to ground behind a Thevenin source: solve the string voltage x from vo = x + rt * I(x), I = Is (exp(x/nvt) - 1)
struct Clamp {
    double isU = 1e-12, nvtU = 0.1, isD = 1e-12, nvtD = 0.1, mem = 0;
    void set(double vUp, double nvtUp, double vDn, double nvtDn) {   // vUp/vDn: string voltage at 1 mA
        nvtU = nvtUp; isU = 1e-3 / std::exp(vUp / nvtUp); nvtD = nvtDn; isD = 1e-3 / std::exp(vDn / nvtDn);
    }
    inline double current(double vo, double rt) {
        const bool up = vo >= 0; const double is = up ? isU : isD, nvt = up ? nvtU : nvtD, av = std::abs(vo);
        double lo = 0, hi = av, x = std::abs(mem); if (x <= lo || x >= hi) x = 0.5 * av;
        for (int it = 0; it < 12; ++it) {
            const double ex = std::exp(std::min(x / nvt, 60.0)), f = av - x - rt * is * (ex - 1), df = -1 - rt * is * ex / nvt;
            if (f > 0) lo = x; else hi = x;
            double n = x - f / df; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - x) < 1e-7) { x = n; break; }
            x = n;
        }
        mem = up ? x : -x;
        const double i = is * (std::exp(std::min(x / nvt, 60.0)) - 1);
        return up ? i : -i;
    }
};

// two EL34s, fixed bias, push-pull into a 3.4k primary; the supply sags through the rectifier and the Sag resistance
struct PowerStage {
    double Raa = 3400, Vnl = 485, Rsup = 20, Cres = 100e-6, Rscreen = 1000, preI = 0.012, bias = -44;
    double B = 460, V = 0, kb = 0, isc = 0;
    void prepare(double fs) {
        kb = 1 / (Cres * fs); B = Vnl - 0.08 * Rsup; V = 0;
        for (int it = 0; it < 3000; ++it) {
            const double vs = B - Rscreen * isc;
            const double a = EL34::ia(vs, bias, B), s = EL34::is(vs, bias);
            isc = s; B += 0.01 * (Vnl - Rsup * (2 * (a + s) + preI) - B);
        }
    }
    inline double tick(double vga, double vgb) {   // grid-cathode voltages of the two tubes
        const double vs = B - Rscreen * isc, h = Raa / 2;
        double v = V, lo = -2 * B, hi = 2 * B;
        for (int it = 0; it < 8; ++it) {
            const double va = B - v / 2, vb = B + v / 2;
            const double f = v - h * (EL34::ia(vs, vga, va) - EL34::ia(vs, vgb, vb));
            const double df = 1 + h * 0.5 * (EL34::dia(vs, vga, va) + EL34::dia(vs, vgb, vb));
            if (f < 0) lo = v; else hi = v;
            double n = v - f / df; if (!(n > lo && n < hi)) n = 0.5 * (lo + hi);
            if (std::abs(n - v) < 1e-6) { v = n; break; }
            v = n;
        }
        V = v;
        const double ia = EL34::ia(vs, vga, B - v / 2), ib = EL34::ia(vs, vgb, B + v / 2);
        isc = 0.5 * (EL34::is(vs, vga) + EL34::is(vs, vgb));
        B += kb * ((Vnl - B) / Rsup - (ia + ib + 2 * isc) - preI);
        return v;
    }
};

struct Params {
    double gain = 4, bass = 5, middle = 5, treble = 6, presence = 5, feedback = 5, sag = 2, jubilee = 0, master = 5;
    bool bright = false, tight = false, saturation = false;
    double inputVolts = 1.6, trimDb = 0;
    bool cabOn = true;
    bool operator==(const Params&) const = default;
};

class Engine {
public:
    void prepare(double sampleRate) {
        fs = sampleRate; FSI = fs * OS;
        aaup.set(19000, FSI); aadn.set(19000, FSI);
        v1.B = 300; v1.Ra = 100e3; v1.Rk = 2700; v1.Ck = p.tight ? 0.047e-6 : 0.68e-6; v1.build(FSI);
        cold.B = 300; cold.Ra = 100e3; cold.Rk = 10e3; cold.build();
        v3.B = 300; v3.Ra = 100e3; v3.Rk = 1500; v3.Ck = 0.47e-6; v3.build(FSI);
        v2.B = 300; v2.Ra = 100e3; v2.Rk = 820; v2.build();
        cf.B = 300; cf.Rk = 100e3; cf.build(v2.vpq);
        pi.B = 340; pi.RaA = 82e3; pi.RaB = 100e3; pi.Rb = 470; pi.Rt = 10e3; pi.build();
        for (auto* g : {&ga, &gb}) { g->Rs = 40e3; g->C = 0.022e-6; g->Rg = 220e3; g->build(FSI); }
        jub.set(2.75, 0.13, 2.15, 0.12);      // red LED + 2x 1N4007 one way, red LED + 1x 1N4007 the other (2555)
        zen.set(5.75, 0.05, 5.75, 0.05);      // back-to-back 5.1 V Zeners
        reset(); update(p, true);
    }
    void reset() {
        aaup.reset(); aadn.reset(); v1.vk = v1.vkq; v3.vk = v3.vkq; ga.reset(); gb.reset();
        volN.reset(); intN.reset(); satN.reset(); stack.reset(); spk.reset(); fbN.reset();
        for (auto* b : {&cab0, &cab1, &cab2, &cab3, &cab4, &cab5, &cab6, &piHP, &piLA, &piLB, &otLP, &otHP}) b->reset();
        pw.prepare(FSI); vfb = 0; vspkPrev = 0;
    }
    void setParams(const Params& np) {
        if (np.tight != p.tight) { p.tight = np.tight; v1.Ck = p.tight ? 0.047e-6 : 0.68e-6; v1.build(FSI); }
        if (!(np == p)) update(np, false);
    }
    const Params& params() const { return p; }

    inline double tick(double x) {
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
    void process(float* buf, int n) { for (int i = 0; i < n; ++i) buf[i] = (float)tick(buf[i]); }

    double primaryVolts() const { return pw.V; }
    double supplyVolts() const { return pw.B; }

private:
    static constexpr int OS = 8;
    Params p;
    double fs = 48000, FSI = 384000;
    Butter8 aaup, aadn;
    TriodeStage v1, v3; UnbypassedStage cold, v2; CathodeFollower cf; LTP pi; PowerStage pw;
    CoupledGrid<EL34> ga, gb; Clamp jub, zen;
    Network<4> volN; Network<3> intN; Network<2> satN; Network<6> stack; Network<3> spk; Network<2> fbN;
    Biquad cab0, cab1, cab2, cab3, cab4, cab5, cab6, piHP, piLA, piLB, otLP, otHP;
    double gainA = 0.3, masA = 0.5, rWiper = 1e5, rj = 1e9, rInt = 235e3, rSat = 100e3, satDiv = 0.3;
    double vfb = 0, vspkPrev = 0, fbSign = 1, gOut = 1, tapScale = 1.0 / 20.6, spkScale = 1;
    bool jubOn = false;

    inline double amp(double vin) {
        // V1a: 68k stopper, 1M leak
        const double g1 = gridClamp(vin * 1e6 / 1.068e6, 63.7e3, v1.vk);
        const double p1 = v1.tick(g1, g1 > v1.vk ? Koren12AX7::ig(g1 - v1.vk) : 0);
        // .022u -> 470k || 470p -> gain pot (1M log, bright cap across its top) -> cold clipper grid
        const double w = volN.process(p1);
        const double g2 = gridClamp(w, rWiper, cold.cathode(w));
        const double p2 = cold.tick(g2);
        // .022u -> 470k || 470p -> node Y (470k to ground): the Jubilee LEDs and the next grid hang here
        double y = intN.process(p2);
        if (jubOn) y -= jub.current(y, rInt + rj) * rInt;
        double drive = y, rdrive = rInt;
        if (p.saturation) {
            // the extra stage: 1:3 divider, 12AX7 100k / 1.5k || .47u, then .022u -> 100k into back-to-back Zeners
            const double g3 = y * satDiv;
            const double p3 = v3.tick(g3, g3 > v3.vk ? Koren12AX7::ig(g3 - v3.vk) : 0);
            double z = satN.process(p3);
            z -= zen.current(z, rSat) * rSat;
            drive = z; rdrive = rSat;
        }
        // V2a (100k / 820 unbypassed) -> DC-coupled cathode follower -> tone stack
        const double g4 = gridClamp(drive, rdrive, v2.cathode(drive));
        const double p4 = v2.tick(g4);
        const double st = stack.process(cf.tick(p4));
        // master (1M log) -> .022u -> phase inverter, with the speaker feedback at its second input
        const double vm = piHP.process(st * masA);
        double oa, ob; pi.tick(vm + fbSign * vfb, oa, ob);
        oa = piLA.process(oa); ob = piLB.process(ob);          // 47p across the PI plates, EL34 grid stoppers + Miller
        const double va = ga.tick(oa, -pw.bias, 0) + pw.bias, vb = gb.tick(ob, -pw.bias, 0) + pw.bias;
        const double v = pw.tick(va, vb);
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
        intN.clear(); intN.rs = cold.rout;
        intN.C(0, 1, 0.022e-6);
        intN.R(1, 2, 470e3); intN.C(1, 2, 470e-12);
        intN.R(2, -1, 470e3);
        intN.out = 2; intN.build(FSI);
        rInt = 235e3;
        // Saturation: extra stage out through .022u and 100k into the Zeners (node Z), 1M to ground
        satN.clear(); satN.rs = v3.rout + 100e3;
        satN.C(0, 1, 0.022e-6); satN.R(1, -1, 1e6);
        satN.out = 1; satN.build(FSI);
        rSat = 100e3 + v3.rout;
        // Jubilee: LED string behind a 470k (rev log) pot; 0 = switched out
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
        pw.Rsup = 20 + 30 * p.sag;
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

    double kOut = 0.0027;   // about -18 LUFS for a guitar DI at gain 4, master 5
    // 4x12 with Greenback-type speakers and a close mic, fitted (least squares, 1/6 octave, 90 Hz - 9 kHz) to captures of a
    // JTM45, a Plexi and a Friedman BE-100 (two settings) playing the same guitar: 0.9 dB rms against their average.
    // HP2 (f, Q), four peaks (f, dB, Q), two LP2 (f, Q)
    static constexpr double kCab[18] = {181.2779, 0.8125, 122.1849, 15.7850, 0.9120, 700.2648, 3.7494, 4.0000, 5533.9110, 5.7856, 4.8434, 1023.0421, -5.2487, 6.0000, 2564.5720, 1.0098, 4331.2219, 2.5000};
    void setCab() {
        const double* c = kCab;
        cab0.hp2(c[0], c[1], FSI); cab1.peak(c[2], c[3], c[4], FSI); cab2.peak(c[5], c[6], c[7], FSI);
        cab3.peak(c[8], c[9], c[10], FSI); cab4.peak(c[11], c[12], c[13], FSI); cab5.lp2(c[14], c[15], FSI); cab6.lp2(c[16], c[17], FSI);
    }
};

} // namespace hw
