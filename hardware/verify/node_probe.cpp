// node_probe in.f32 out.f32 key=value ... : as plugin_probe (fs=... the host rate), but writes eight floats per sample, the
// engine's nodes as the netlist names them: b1 (V1's buffer), b2 (the cold clipper's buffer), b3 (the follower's buffer),
// g5 (the phase inverter's gate 1), pa (its drain A, AC), ga (the power-character gate A), the power-character drain A (ea), and spk.
// At a host rate of 384 kHz the engine runs without oversampling, so every sample is the solver's own.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <cstdio>
#include <string>
#include <vector>
#include <cmath>
#define HW_TAPS 1
#define private public
#include "../../source/dsp/Hanwell.h"
#undef private
int main(int argc, char** argv) {
    hw::Params p; p.inputVolts = 1; p.cabOn = false; double fs = 384000;
    for (int i = 3; i < argc; ++i) { std::string a = argv[i]; auto e = a.find('='); std::string k = a.substr(0, e); double v = std::atof(a.c_str() + e + 1);
        if (k == "gain") p.gain = v; else if (k == "bass") p.bass = v; else if (k == "middle") p.middle = v; else if (k == "treble") p.treble = v;
        else if (k == "presence") p.presence = v; else if (k == "feedback") p.feedback = v; else if (k == "sag") p.sag = v; else if (k == "jubilee") p.jubilee = v;
        else if (k == "master") p.master = v; else if (k == "bright") p.bright = v > 0.5; else if (k == "fs") fs = v; }
    FILE* f = std::fopen(argv[1], "rb"); std::vector<float> x; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f);
    hw::Engine e; e.setParams(p); e.prepare(fs);
    std::vector<float> y;
    for (size_t i = 0; i < x.size(); ++i) { double l, r; e.tick(x[i], l, r); for (int k = 0; k < 7; ++k) y.push_back((float)e.tap[k]); y.push_back((float)e.ch[0].vspk); }
    FILE* o = std::fopen(argv[2], "wb"); std::fwrite(y.data(), 4, y.size(), o); std::fclose(o);
}
