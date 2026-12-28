// (1.4) Loading a 1.3 setting: 1.3.1's knob laws (its digital pots, hardware/design.py L131_*) and the map from a 1.3.1 knob
// number to the 1.4 knob number that puts the 1.4 pot (Hanwell.h Pots) at the same circuit value: the same divider ratio, share
// or resistance. Every law on both sides is monotone, so the map is too (solved by bisection to double precision); the ends map to
// the ends. Treble is a true 25k divider and Bass, Middle, Presence and Sag are rheostats, so each lands on exactly 1.3's circuit;
// Master keeps 1.3's law (a custom-taper module), so it maps to itself. Gain and Feedback have shaping resistors about
// their modules: the map matches their unloaded ratio, and their impedance differs a little from 1.3's ideal pots (the residuals
// are reported in the 1.4 notes). Used by the plug-in (state without potLaws="2"), the CLI (from131=1: the eight knobs; session131=1: Clip and Output too) and the web player (generated table, amp.js).
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "Hanwell.h"
#include "HanwellClipMap.h"

namespace hw::migrate {

enum Knob { Gain, Bass, Middle, Treble, Presence, Feedback, Sag, Master, NKnobs };
inline const char* knobId(int k) {
    static const char* ids[] = {"gain", "bass", "middle", "treble", "presence", "feedback", "sag", "master"}; return ids[k];
}

// 1.3.1's piecewise-linear tapers: the knob x (0..1) through t (tenths of the law's travel) at the quarters
inline double taper131(double x, const double* t) {
    const double k[5] = {0, t[0] / 10, t[1] / 10, t[2] / 10, 1}; x = clampd(x, 0, 1); const int i = std::min(3, (int)(x * 4));
    return k[i] + (k[i + 1] - k[i]) * (x * 4 - i);
}
template <int N> inline double custom131(const double* xs0, const double* ys0, double x) {
    double xs[N], ys[N]; xs[0] = ys[0] = 0;
    for (int i = 1; i < N; ++i) { xs[i] = xs0[i - 1]; ys[i] = ys0[i - 1]; }
    return rs::CustomTaper<N>(xs, ys)(clampd(x, 0, 1));
}

// 1.3.1's circuit value at knob k (0-10), in the same terms as now()
inline double old131(int w, double k) {
    using namespace hwc; const double x = clampd(k / 10, 0, 1);
    switch (w) {
        case Gain: { const double a = clampd(custom131<12>(L131_GAIN_LAW_X, L131_GAIN_LAW, x), 0.001, 0.999); return (R_GAIN * a + 1) / (R_GAIN + 2); }
        case Master: return clampd(custom131<12>(L131_MASTER_LAW_X, L131_MASTER_LAW, x), 0.0005, 0.9995);
        case Feedback: { const double xs[4] = {0.25, 0.5, 0.75, 1}, ys[4] = {L131_FB_LAW[0], L131_FB_LAW[1], L131_FB_LAW[2], 1}; return custom131<5>(xs, ys, x); }
        case Treble: return clampd(taper131(x, L131_TAPER_TREB), 0.002, 0.998);
        case Bass: {
            const double u = taper131(x, L131_TAPER_BASS), y[5] = {0, L131_BASS_Q[0], L131_BASS_Q[1], L131_BASS_Q[2], 1}; double b;
            if (u <= 0.25) b = y[1] * u / 0.25; else { const int i = std::min(3, (int)(u / 0.25)); b = y[i] * std::pow(y[i + 1] / y[i], (u - 0.25 * i) / 0.25); }
            return clampd(b, 0.001, 0.999);
        }
        case Middle: { const double u = taper131(x, L131_TAPER_MID); return R_MID * clampd((std::pow(L131_MID_K, u) - 1) / (L131_MID_K - 1), 0.002, 0.998) + R_MIDMIN; }
        case Presence: { const double pr = taper131(x, L131_TAPER_PRES); return R_PRESPOT * (std::pow(L131_PRES_K, 1 - pr) - 1) / (L131_PRES_K - 1) + R_PRESMIN; }
        case Sag: { if (k < 0.05) return 0; const double xs[4] = {0.25, 0.5, 0.75, 1}, ys[4] = {L131_SAG_Q[0], L131_SAG_Q[1], L131_SAG_Q[2], L131_SAG_REFF}; return custom131<5>(xs, ys, x); }
    }
    return 0;
}
// 1.4's (the plain pots')
inline double now(int w, double k) {
    switch (w) {
        case Gain: return Pots::gainRatio(k);
        case Master: return Pots::master(k);
        case Feedback: return Pots::feedback(k);
        case Treble: return Pots::treble(k);
        case Bass: return Pots::bass(k);
        case Middle: return Pots::middleR(k);
        case Presence: return Pots::presenceR(k);
        case Sag: return Pots::sagR(k);
    }
    return 0;
}
// the 1.4 knob number for a 1.3.1 knob number
inline double from131(int w, double k) {
    k = clampd(k, 0, 10);
    if (k <= 0 || k >= 10) return k;
    // (1.4) Sag maps by sound, not by resistance: MIG_SAG_Q is the law fitted so that each setting sounds like 1.3.1's at the same number (the sustained
    // level against Sag 0 on a note train, Gain 8, Clip 0: within 0.2 dB at Master 10 at every quarter); the knob goes where the pot gives that law's ohms.
    // 1.3.1 reached that depth with less resistance (15.1 ohm at 10) partly through its speaker DC, so matching 1.3.1's ohms would open Sag 10 a decibel shallow.
    // old131(Sag) stays as the record.
    const double y = w == Sag ? hwc::SAG_REFF * taper131(k / 10, hwc::MIG_SAG_Q) : old131(w, k); double lo = w == Sag ? 0.05 : 0, hi = 10;
    const bool up = now(w, hi) > now(w, lo);
    for (int i = 0; i < 64; ++i) { const double m = 0.5 * (lo + hi); ((now(w, m) < y) == up ? lo : hi) = m; }
    return 0.5 * (lo + hi);
}
inline void from131(Params& p) {   // the eight pot knobs only
    double* v[NKnobs] = {&p.gain, &p.bass, &p.middle, &p.treble, &p.presence, &p.feedback, &p.sag, &p.master};
    for (int w = 0; w < NKnobs; ++w) *v[w] = from131(w, *v[w]);
}

// Clip: 1.3.1's knob was continuous and set a different thing from 1.4's twelve positions, so its number means nothing here. A session opens at the
// position that sounds nearest at its Gain (the nearest measured Gain and Clip in the table), with the loudness difference left over put into Output,
// both read from the table and interpolated. gain and clip are 1.3's numbers.
struct ClipSetting { int pos; double trimDb; };
inline ClipSetting clip131(double gain, double clip) {
    gain = clampd(gain, 0, 10); clip = clampd(clip, 0, 10);
    auto near = [](const double* x, int n, double v) { int b = 0; for (int i = 1; i < n; ++i) if (std::abs(x[i] - v) < std::abs(x[b] - v)) b = i; return b; };
    auto cell = [](const double* x, int n, double v, double& t) { int i = 0; while (i < n - 2 && v > x[i + 1]) ++i; t = clampd((v - x[i]) / (x[i + 1] - x[i]), 0, 1); return i; };
    const int pos = kMapPos[near(kMapGain, kMG, gain)][near(kMapClip, kMC, clip)];
    double tg, tc; const int g = cell(kMapGain, kMG, gain, tg), c = cell(kMapClip, kMC, clip, tc);
    auto old = [&](int i) { return kMapOld[i][c] + tc * (kMapOld[i][c + 1] - kMapOld[i][c]); };
    const double d0 = old(g) - kMapNew[g][pos], d1 = old(g + 1) - kMapNew[g + 1][pos];
    return {pos, d0 + tg * (d1 - d0)};
}
// a whole 1.3 session: the eight knobs, Clip and Output (its range -24 to +12 dB)
inline void session131(Params& p) {
    const ClipSetting c = clip131(p.gain, p.jubilee); from131(p); p.jubilee = c.pos; p.trimDb = clampd(p.trimDb + c.trimDb, -24, 12);
}

}  // namespace hw::migrate
