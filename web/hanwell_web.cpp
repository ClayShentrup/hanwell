// The browser build of hanwell: the plug-in's engine (source/dsp/Hanwell.h), unchanged, behind a small C API for
// WebAssembly. The page's AudioWorklet (docs/play/player/worklet.js) drives it; tools/web_parity.mjs holds it to the
// native renderer (tools/hanwell_cli) to float rounding. Build: tools/build_web.sh.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Hanwell.h"
#include <emscripten/emscripten.h>

#ifdef HW_TABLES   // the shared stages' tables, recorded natively (tools/hanwell_tables.cpp) and replayed on the first create
namespace {
const unsigned char kTables[] = {
#embed "hanwell_tables.bin"
};
const bool kTablesSet = jk::tableIO().replayFrom(kTables, sizeof kTables);
}
#endif

namespace {
// parameter ids, in the order of the `params` list in docs/play/amp.js
enum Id { GAIN, CLIP, BASS, MIDDLE, TREBLE, PRESENCE, MASTER, SAG, FEEDBACK, BRIGHT, ECHO, TIME, REVERB, OUTPUT, INVOLTS, NPARAM };
constexpr int kMaxBlock = 4096;

struct Amp {
    hw::Engine e; hw::Params p; double sr = 48000; bool dirty = false; std::vector<hw::Engine*> snaps;
    float in[kMaxBlock], l[kMaxBlock], r[kMaxBlock];
    Amp() {   // the plug-in's defaults (source/PluginProcessor.cpp)
        p.gain = 4; p.bass = 5; p.middle = 6; p.treble = 6; p.presence = 5; p.feedback = 5; p.sag = 2; p.jubilee = 0; p.master = 5;
        p.bright = false; p.echo = 0; p.echoMs = 350; p.reverb = 0; p.trimDb = 0; p.inputVolts = 1.6;
    }
};
}

extern "C" {
// a new amp at this sample rate, prepared with the plug-in's defaults (the first call also builds the shared tables)
EMSCRIPTEN_KEEPALIVE Amp* amp_create(double sampleRate) {
    auto* a = new Amp; a->sr = sampleRate; a->e.setParams(a->p); a->e.prepare(sampleRate);
    jk::tableIO().src = {}; jk::tableIO().rsz = {};   // the replayed copy is no longer needed once the shared stages exist
    return a;
}
EMSCRIPTEN_KEEPALIVE void amp_destroy(Amp* a) { for (auto* s : a->snaps) delete s; delete a; }
// the engine's whole state (every capacitor, delay line and supply node, and the settings) copied into a numbered slot,
// and back: the buffered player renders ahead in chunks, keeps the state at each chunk's start, and when a knob moves
// it goes back to the first chunk not yet played and renders on from there with the new setting, which is exactly what
// the engine playing live does when the knob moves at that sample
EMSCRIPTEN_KEEPALIVE void amp_snapshot(Amp* a, int slot) {
    if (slot < 0 || slot > 255) return;
    if ((int)a->snaps.size() <= slot) a->snaps.resize((size_t)slot + 1, nullptr);
    if (!a->snaps[(size_t)slot]) a->snaps[(size_t)slot] = new hw::Engine(a->e); else *a->snaps[(size_t)slot] = a->e;
}
EMSCRIPTEN_KEEPALIVE int amp_restore(Amp* a, int slot) {
    if (slot < 0 || slot >= (int)a->snaps.size() || !a->snaps[(size_t)slot]) return 0;
    a->e = *a->snaps[(size_t)slot]; a->p = a->e.params(); a->dirty = false; return 1;
}
// set one knob (0..10; time in ms, output in dB, involts in volts at 0 dBFS, bright 0/1); applied at the next process
// call, once per block, as the plug-in applies its parameters
EMSCRIPTEN_KEEPALIVE void amp_set_param(Amp* a, int id, double v) {
    auto& p = a->p;
    switch (id) {
        case GAIN: p.gain = v; break;         case CLIP: p.jubilee = v; break;   case BASS: p.bass = v; break;
        case MIDDLE: p.middle = v; break;     case TREBLE: p.treble = v; break;  case PRESENCE: p.presence = v; break;
        case MASTER: p.master = v; break;     case SAG: p.sag = v; break;        case FEEDBACK: p.feedback = v; break;
        case BRIGHT: p.bright = v > 0.5; break; case ECHO: p.echo = v; break;   case TIME: p.echoMs = v; break;
        case REVERB: p.reverb = v; break;     case OUTPUT: p.trimDb = v; break;  case INVOLTS: p.inputVolts = v; break;
        default: return;
    }
    a->dirty = true;
}
// start over at the current settings: the state a freshly prepared plug-in has (tails, supply, filters at rest)
EMSCRIPTEN_KEEPALIVE void amp_prepare(Amp* a) { a->e.setParams(a->p); a->e.prepare(a->sr); a->dirty = false; }
// mono in, stereo out, n <= amp_max_block() samples
EMSCRIPTEN_KEEPALIVE void amp_process(Amp* a, const float* in, float* outL, float* outR, int n) {
    if (a->dirty) { a->e.setParams(a->p); a->dirty = false; }
    a->e.process(in, outL, outR, n);
}
// scratch buffers inside the module's memory, so the caller needs no allocator: 0 = in, 1 = left, 2 = right
EMSCRIPTEN_KEEPALIVE float* amp_buffer(Amp* a, int which) { return which == 0 ? a->in : which == 1 ? a->l : a->r; }
EMSCRIPTEN_KEEPALIVE int amp_max_block() { return kMaxBlock; }
EMSCRIPTEN_KEEPALIVE int amp_param_count() { return NPARAM; }
}
