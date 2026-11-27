// plugin_probe in.f32 out.f32 key=value ...  : raw float input (volts at the guitar jack, 48 kHz), writes the plug-in's
// speaker voltage (before the cab) per sample, for comparison with ngspice
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <cmath>
#include <algorithm>
#include <functional>
#include <array>
#define private public
#include "../../source/dsp/Hanwell.h"
#undef private
int main(int argc, char** argv) {
    hw::Params p; p.inputVolts = 1; p.cabOn = false;
    for (int i = 3; i < argc; ++i) { std::string a = argv[i]; auto e = a.find('='); std::string k = a.substr(0, e); double v = std::atof(a.c_str() + e + 1);
        if (k == "gain") p.gain = v; else if (k == "bass") p.bass = v; else if (k == "middle") p.middle = v; else if (k == "treble") p.treble = v;
        else if (k == "presence") p.presence = v; else if (k == "feedback") p.feedback = v; else if (k == "sag") p.sag = v; else if (k == "jubilee") p.jubilee = v;
        else if (k == "master") p.master = v; else if (k == "bright") p.bright = v > 0.5; }
    FILE* f = std::fopen(argv[1], "rb"); std::vector<float> x; float t; while (std::fread(&t, 4, 1, f) == 1) x.push_back(t); std::fclose(f);
    hw::Engine e; e.prepare(48000); e.setParams(p);
    std::vector<float> y(x.size());
    for (size_t i = 0; i < x.size(); ++i) { double l, r; e.tick(x[i], l, r); y[i] = (float)e.ch[0].vspk; }
    FILE* o = std::fopen(argv[2], "wb"); std::fwrite(y.data(), 4, y.size(), o); std::fclose(o);
}
