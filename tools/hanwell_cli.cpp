// hanwell_cli in.wav out.wav [key=value ...]   (input 1 of a mono or stereo file -> stereo float32 out; interleaved=1 reads a
// one-channel file as L, R pairs)
// hanwell_cli --probe [key=value ...]           (stepped sines: compression and THD per input level, as measured on the captures)
// hanwell_cli --presets                         (the factory presets as JSON: [{"name", "knobs"}])
// hanwell_cli --defaults                        (the engine's, and so the plug-in's, defaults as JSON)
// a knob move during the render: key@seconds=value (applied at the start of the first block at or after that time, as a
// host does between blocks); block=N renders in N-sample blocks (default 64), calling setParams before every block as the
// plug-in's processBlock does
#include "../source/dsp/Hanwell.h"
#include "../source/Presets.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
#include <map>

static bool readWav(const char* path, std::vector<float>& mono, int& sr) {
    FILE* f = std::fopen(path, "rb"); if (!f) return false;
    char id[4]; uint32_t sz; std::fread(id, 1, 4, f); std::fread(&sz, 4, 1, f); std::fread(id, 1, 4, f);
    int ch = 0, bits = 0, fmt = 0; std::vector<uint8_t> data;
    while (std::fread(id, 1, 4, f) == 4 && std::fread(&sz, 4, 1, f) == 1) {
        if (!std::memcmp(id, "fmt ", 4)) {
            std::vector<uint8_t> b(sz); std::fread(b.data(), 1, sz, f);
            fmt = b[0] | b[1] << 8; ch = b[2] | b[3] << 8; sr = b[4] | b[5] << 8 | b[6] << 16 | b[7] << 24; bits = b[14] | b[15] << 8;
            if (fmt == 0xFFFE && sz >= 26) fmt = b[24] | b[25] << 8;
        } else if (!std::memcmp(id, "data", 4)) { data.resize(sz); std::fread(data.data(), 1, sz, f); break; }
        else std::fseek(f, sz + (sz & 1), SEEK_CUR);
    }
    std::fclose(f);
    const int bps = bits / 8; if (!ch || !bps) return false;
    const size_t n = data.size() / (bps * ch); mono.assign(n, 0.f);
    for (size_t i = 0; i < n; ++i) {
        double s = 0;
        for (int c = 0; c < 1; ++c) {   // input 1 only, as the plug-in takes it
            const uint8_t* p = &data[(i * ch + c) * bps]; double v = 0;
            if (fmt == 3 && bits == 32) { float x; std::memcpy(&x, p, 4); v = x; }
            else if (bits == 16) v = (int16_t)(p[0] | p[1] << 8) / 32768.0;
            else if (bits == 24) { int32_t x = (p[0] << 8 | p[1] << 16 | p[2] << 24) >> 8; v = x / 8388608.0; }
            else if (bits == 32) { int32_t x; std::memcpy(&x, p, 4); v = x / 2147483648.0; }
            s += v;
        }
        mono[i] = (float)s;
    }
    return true;
}

static void writeWav(const char* path, const std::vector<float>& L, const std::vector<float>& R, int sr) {
    FILE* f = std::fopen(path, "wb"); const uint32_t n = (uint32_t)L.size(), data = n * 8;
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); }; auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f); u32(36 + data); std::fwrite("WAVEfmt ", 1, 8, f); u32(16); u16(3); u16(2); u32(sr); u32(sr * 8); u16(8); u16(32);
    std::fwrite("data", 1, 4, f); u32(data);
    for (uint32_t i = 0; i < n; ++i) { std::fwrite(&L[i], 4, 1, f); std::fwrite(&R[i], 4, 1, f); }
    std::fclose(f);
}

struct Move { double t; std::string k; double v; };

static bool setKey(hw::Params& p, const std::string& k, double v) {
    std::map<std::string, double*> m = {{"gain", &p.gain}, {"bass", &p.bass}, {"middle", &p.middle}, {"treble", &p.treble},
        {"presence", &p.presence}, {"feedback", &p.feedback}, {"sag", &p.sag}, {"jubilee", &p.jubilee}, {"clip", &p.jubilee}, {"master", &p.master},
        {"involts", &p.inputVolts}, {"trim", &p.trimDb}, {"output", &p.trimDb}, {"reverb", &p.reverb}, {"echo", &p.echo}, {"time", &p.echoMs}};
    if (k == "bright") p.bright = v > 0.5;
    else if (k == "cab") p.cabOn = v > 0.5; else if (m.count(k)) *m[k] = v; else return false;
    return true;
}

static hw::Params parse(int argc, char** argv, int from, std::vector<Move>* moves = nullptr) {
    hw::Params p;
    for (int i = from; i < argc; ++i) {
        std::string a = argv[i]; const auto eq = a.find('='); if (eq == std::string::npos) continue;
        std::string k = a.substr(0, eq); const double v = std::atof(a.c_str() + eq + 1);
        const auto at = k.find('@');
        if (at != std::string::npos) {
            const std::string key = k.substr(0, at); hw::Params q;
            if (!setKey(q, key, v)) { std::fprintf(stderr, "unknown param %s\n", key.c_str()); continue; }
            if (moves) moves->push_back({std::atof(k.c_str() + at + 1), key, v});
            continue;
        }
        if (k != "interleaved" && k != "block" && !setKey(p, k, v)) std::fprintf(stderr, "unknown param %s\n", k.c_str());
    }
    if (moves) std::stable_sort(moves->begin(), moves->end(), [](const Move& a, const Move& b) { return a.t < b.t; });
    return p;
}

static void printPresets() {
    std::printf("[");
    bool first = true;
    for (const auto& pr : hw::presets()) {
        std::printf("%s\n {\"name\": \"%s\", \"knobs\": {", first ? "" : ",", pr.name); first = false;
        bool f2 = true;
        for (const auto& [id, val] : pr.v) {
            const std::string k = std::strcmp(id, "jubilee") ? id : "clip";
            std::printf("%s\"%s\": %g", f2 ? "" : ", ", k.c_str(), (double)val); f2 = false;
        }
        std::printf("}}");
    }
    std::printf("\n]\n");
}

int main(int argc, char** argv) {
    if (argc >= 2 && !std::strcmp(argv[1], "--presets")) { printPresets(); return 0; }
    if (argc >= 2 && !std::strcmp(argv[1], "--defaults")) {   // the engine's defaults (the plug-in's), as JSON
        const hw::Params d;
        std::printf("{\"gain\": %g, \"clip\": %g, \"bass\": %g, \"middle\": %g, \"treble\": %g, \"presence\": %g, \"feedback\": %g, \"sag\": %g, \"master\": %g, \"bright\": %d, \"echo\": %g, \"time\": %g, \"reverb\": %g, \"trim\": %g, \"involts\": %g}\n",
                    d.gain, d.jubilee, d.bass, d.middle, d.treble, d.presence, d.feedback, d.sag, d.master, d.bright ? 1 : 0, d.echo, d.echoMs, d.reverb, d.trimDb, d.inputVolts);
        return 0;
    }
    if (argc >= 2 && !std::strcmp(argv[1], "--probe")) {
        const hw::Params p = parse(argc, argv, 2); const int sr = 48000;
        double g36 = 0; int trips = 0;
        for (double db = -36; db <= -5.9; db += 6) {
            hw::Engine e; e.setParams(p); e.prepare(sr);
            const double a = std::pow(10.0, db / 20), f0 = 220; const int n = sr; std::vector<double> y(n);
            for (int i = 0; i < n; ++i) y[i] = e.tick(a * std::sin(2 * hw::kPi * f0 * i / sr));
            trips += e.guardTrips();
            // harmonic amplitudes over the last 0.5 s (exact bins: 220 Hz * 0.5 s = 110 cycles)
            double h[6] = {};
            for (int k = 1; k <= 5; ++k) { double c = 0, s = 0; for (int i = n / 2; i < n; ++i) { const double w = 2 * hw::kPi * f0 * k * i / sr; c += y[i] * std::cos(w); s += y[i] * std::sin(w); } h[k] = 2 * std::sqrt(c * c + s * s) / (n / 2); }
            const double thd = std::sqrt(h[2] * h[2] + h[3] * h[3] + h[4] * h[4] + h[5] * h[5]) / h[1];
            const double g = 20 * std::log10(h[1] / a); if (db < -35.9) g36 = g;
            std::printf("%d: c%+5.1f thd%5.1f%% h2%5.0f h3%5.0f | ", (int)std::lround(db), g - g36, 100 * thd, 20 * std::log10(h[2] / h[1] + 1e-12), 20 * std::log10(h[3] / h[1] + 1e-12));
        }
        std::printf("\n");
        std::fprintf(stderr, "guard_trips=%d\n", trips);
        return 0;
    }
    if (argc < 3) { std::fprintf(stderr, "usage: hanwell_cli in.wav out.wav [key=value...]\n"); return 1; }
    std::vector<float> x; int sr = 48000;
    if (!readWav(argv[1], x, sr)) { std::fprintf(stderr, "cannot read %s\n", argv[1]); return 1; }
    std::vector<Move> moves;
    hw::Params p = parse(argc, argv, 3, &moves);
    for (int i = 3; i < argc; ++i) if (!std::strcmp(argv[i], "interleaved=1")) {   // a one-channel file holding L, R pairs: take L
        std::vector<float> l(x.size() / 2); for (size_t k = 0; k < l.size(); ++k) l[k] = x[2 * k]; x.swap(l); }
    hw::Engine e; e.setParams(p); e.prepare(sr);
    size_t block = 64;
    for (int i = 3; i < argc; ++i) if (!std::strncmp(argv[i], "block=", 6)) block = (size_t)std::max(1, std::atoi(argv[i] + 6));
    const size_t tail = (size_t)(sr * 4);
    std::vector<float> L(x.size() + tail), R(x.size() + tail);
    size_t mi = 0;
    for (size_t i = 0; i < L.size(); ++i) {
        if (i % block == 0) {
            while (mi < moves.size() && std::ceil(std::max(0.0, moves[mi].t * sr) - 1e-9) <= (double)i) { setKey(p, moves[mi].k, moves[mi].v); ++mi; }
            e.setParams(p);
        }
        double l, r; e.tick(i < x.size() ? x[i] : 0.0, l, r); L[i] = (float)l; R[i] = (float)r;
    }
    writeWav(argv[2], L, R, sr);
    // (1.3.1) the faults the engine hid during this render, on stderr for the sanity suite's guard rows (spec guard_report): the
    // output guard's resets (the circuit put back to rest) plus the input samples the engine sanitized (non-finite)
    size_t bad = 0; for (float v : x) bad += !std::isfinite(v);
    std::fprintf(stderr, "guard_trips=%d\n", e.guardTrips() + (int)bad);
    return 0;
}
