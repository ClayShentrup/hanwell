// the netlist's speaker voltage (float64 at the engine's oversampled rate, from t = 0) through the engine's own output path: Speaker out
// (cabmode) per oversampled sample, the output downsampler, the output gain; delayed by the input upsampler's group delay at DC, so it
// lines up with the engine's render of the same input. Usage: nlpost in.f64 out.f64 cabmode
#include <cstdio>
#include <vector>
#include <cstdlib>
#define private public
#include "../../source/dsp/Hanwell.h"
#undef private
int main(int argc, char** argv) {
    FILE* f = fopen(argv[1], "rb"); std::vector<double> v; double b[4096]; size_t n; while ((n = fread(b, 8, 4096, f)) > 0) v.insert(v.end(), b, b + n); fclose(f);
    hw::Params p; p.cabMode = atoi(argv[3]); p.echo = p.reverb = 0; hw::Engine e; e.setParams(p); e.prepare(48000); const int OS = e.OS;
    double num = 0, den = 0; { hw::OSUp u; u.prepare(OS, false); double o[hw::kMaxOS]; for (int i = 0; i < 4096; ++i) { u.process(i == 0 ? 1.0 : 0.0, o); for (int k = 0; k < OS; ++k) { num += (i * OS + k) * o[k]; den += o[k]; } } }
    const double dUp = num / den / OS;   // host samples
    std::vector<double> y(v.size() / OS);
    for (size_t i = 0; i < y.size(); ++i) { double t[hw::kMaxOS]; for (int k = 0; k < OS; ++k) { e.spkStep(); t[k] = e.cab(e.ch[0], v[i * OS + k]); } y[i] = e.ch[0].dn.process(t) * e.gOut; }
    FILE* o = fopen(argv[2], "wb"); fwrite(&dUp, 8, 1, o); fwrite(y.data(), 8, y.size(), o); fclose(o);
    fprintf(stderr, "OS %d up delay %.4f host samples, latency %.4f\n", OS, dUp, e.latencyExact());
}
