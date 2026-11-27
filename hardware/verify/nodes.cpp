#include <cstdio>
#include <vector>
#include <cmath>
#include <string>
#include <algorithm>
#include <functional>
#include <array>
#define private public
#include "../../source/dsp/Hanwell.h"
#undef private
using namespace hw;
// per-node small-signal gain of the plug-in (relative to the guitar input), computed inside the oversampled loop
int main(int argc, char** argv) {
  const double f = std::atof(argv[1]);
  Params p; p.inputVolts = 1; p.cabOn = false; p.gain = 2; p.master = 3; p.feedback = 5; p.presence = 5; p.treble = 6; p.middle = 5; p.bass = 5;
  Engine e; e.prepare(48000); e.setParams(p);
  const auto& S = stages(); const int FSI = 384000, n = FSI; const double a = 2e-3;
  const char* nm[] = {"d1", "w", "d2", "y", "d3", "s4", "g5", "pa", "ga", "ea", "spk"};
  double acc[11][2] = {};
  for (int i = 0; i < n; ++i) {
    const double x = a * std::sin(2 * kPi * f * i / FSI);
    // replicate pre() with taps
    const double p1 = e.v1.tick(x * hwc::RIN2 / (hwc::RIN1 + hwc::RIN2), hwc::RIN1 * hwc::RIN2 / (hwc::RIN1 + hwc::RIN2));
    double I = 0; { const double v0 = e.volN.portOpen(0, p1), r = e.volN.Z[0][0]; const double g = e.cold.gate(v0, r, hwc::PRE_VDD); I = (v0 - g) / r; }
    const double g2 = e.volN.commit(p1, &I); double vd2, vs2; e.cold.at(g2, hwc::PRE_VDD, vd2, vs2);
    double IJ[2] = {0, 0}; const double g4 = e.jy.commit(vd2 - e.cold.vdq, IJ); double vd4, vs4; e.v2a.at(g4, hwc::PRE_VDD, vd4, vs4);
    const double sf = S.sf.tick(vd4); double Ip = 0; const double m = e.stack.commit(sf, &Ip);
    auto& c = e.ch[0]; double oa, ob; S.pi.tick(m, c.vfb, e.Vj, oa, ob); oa = c.piLA.process(oa); ob = c.piLB.process(ob);
    const double ga = c.ga.tick(oa, e.pw, e.Vemu), gb = c.gb.tick(ob, e.pw, e.Vemu);
    double vda, vsa, vdb, vsb; e.pw.at(ga, e.Vemu, vda, vsa); e.pw.at(gb, e.Vemu, vdb, vsb);
    const double vth = hwc::GV * c.ampLP.process(vda - vdb); const double y = c.spk.process(vth); c.vfb = c.fbN.process(y);
    const double v[11] = {p1, g2, vd2, g4, vd4, sf, m, oa, ga, vda, y};
    if (i > n / 2) for (int k = 0; k < 11; ++k) { acc[k][0] += v[k] * std::cos(2 * kPi * f * i / FSI); acc[k][1] += v[k] * std::sin(2 * kPi * f * i / FSI); }
  }
  for (int k = 0; k < 11; ++k) printf("%s %.4f\n", nm[k], 20 * std::log10(2 * std::hypot(acc[k][0], acc[k][1]) / (n / 2) / a));
}
