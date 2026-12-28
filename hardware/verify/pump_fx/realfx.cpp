// (build: clang++ -std=c++20 -O2 -I../../../extern/rootstock/include realfx.cpp -o realfx) the shipping DSP (Engine::effects: the tape echo and the plate) on a send waveform: realfx IN.f64 OUT.f64 N LEVEL (48 kHz, mono in, L R out)
#define private public
#include "../../../source/dsp/Hanwell.h"
#undef private
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace hw;
int main(int argc, char** argv) {
    const int n = std::atoi(argv[3]); const double lvl = std::atof(argv[4]);
    std::vector<double> x((size_t)n), y((size_t)(2 * n)); FILE* f = std::fopen(argv[1], "rb"); std::fread(x.data(), 8, (size_t)n, f); std::fclose(f);
    Engine e; Params p; p.echo = lvl; p.reverb = lvl; p.echoMs = 350; e.setParams(p); e.prepare(48000);
    if (e.fsFx != 48000 || !e.echoOn || !e.reverbOn) { std::fprintf(stderr, "unexpected fx state\n"); return 1; }
    for (int i = 0; i < n; ++i) { double l, r; e.effects(x[(size_t)i], l, r); y[(size_t)(2 * i)] = l; y[(size_t)(2 * i + 1)] = r; }
    f = std::fopen(argv[2], "wb"); std::fwrite(y.data(), 8, y.size(), f); std::fclose(f);
}
