// stage_probe in.f32 out.f32 rate key=value ...: the engine's voltages stage by stage (HW_TAPS) and the speaker's, ten floats a sample; knobs as the renderer
// takes them. compare.py builds and runs it at 384 kHz with no oversampling, so the filters around the oversampling stay out of the comparison.
#define HW_TAPS 1
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>
#define private public
#include "../../source/dsp/Hanwell.h"
#undef private
#define main cli_main
#include "../../tools/hanwell_cli.cpp"
#undef main
int main(int argc, char** argv) {
    std::FILE* f = std::fopen(argv[1], "rb"); std::vector<float> x(1 << 24); x.resize(std::fread(x.data(), 4, x.size(), f)); std::fclose(f);
    hw::Params p = parse(argc, argv, 4); hw::Engine e; e.setParams(p); e.prepare(std::atof(argv[3])); std::vector<float> o; float L, R;
    for (float v : x) { e.process(&v, &L, &R, 1); for (int i = 0; i < 9; ++i) o.push_back((float)e.tap[i]); o.push_back((float)e.ch[0].vspk); }
    f = std::fopen(argv[2], "wb"); std::fwrite(o.data(), 4, o.size(), f); std::fclose(f); return 0;
}
