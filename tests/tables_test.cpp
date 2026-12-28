// The tables the build embeds against the ones this source solves: every table's every value, bit for bit, then the way the plug-in
// loads them, and a recording of any other part value turned down. Fails when the recording is of other sources (or of another compiler's
// arithmetic: they are recorded in the same build).
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Hanwell.h"
#include "HanwellTables.h"
#include <cstdio>
#include <memory>

int main() {
    const auto* blob = reinterpret_cast<const unsigned char*>(HanwellTables::hanwell_tables_bin); const size_t size = (size_t)HanwellTables::hanwell_tables_binSize;
    jk::TableIO have; if (!have.replayFrom(blob, size)) { std::printf("FAIL the embedded tables do not decode (%zu bytes)\n", size); return 1; }
    auto& io = jk::tableIO(); io.mode = jk::TableIO::Record; { const auto own = std::make_unique<hw::Stages>(); } io.mode = jk::TableIO::Off;
    int fails = 0;
    if (have.rsz != io.sizes) { std::printf("FAIL the embedded tables: %zu, or of other sizes, against the source's %zu\n", have.rsz.size(), io.sizes.size()); return 1; }
    for (size_t t = 0, i = 0; t < io.sizes.size(); i += io.sizes[t++]) {
        size_t off = 0; double worst = 0;
        for (size_t j = i; j < i + io.sizes[t]; ++j) if (std::memcmp(&have.src[j], &io.rec[j], 4)) { ++off; worst = std::max(worst, std::abs((double)have.src[j] - io.rec[j])); }
        if (off) { ++fails; std::printf("FAIL table %zu: %zu of %u values differ from the source's, by up to %g\n", t, off, io.sizes[t], worst); }
    }
    if (have.rkeys != io.keys) { ++fails; std::printf("FAIL the embedded tables were built from other values (%zu against %zu)\n", have.rkeys.size(), io.keys.size()); }
    // every value the tables come from, moved by a millionth: the recording must be turned down, whichever it is (sizes and counts are exact)
    for (size_t at = 0; at < have.rkeys.size(); at += 1 + (size_t)have.rkeys[at]) for (size_t j = 1; j <= (size_t)have.rkeys[at]; ++j) {
        jk::TableIO t; t.rkeys = have.rkeys; t.mode = jk::TableIO::Replay; if (have.rkeys[at + j] == 0) continue; t.rkeys[at + j] *= 1 + 1e-6;
        for (size_t p = 0; p < io.keys.size(); p += 1 + (size_t)io.keys[p]) t.keyOf(&io.keys[p + 1], (size_t)io.keys[p]);
        if (t.mode == jk::TableIO::Replay) { ++fails; std::printf("FAIL value %zu of table group %g moved by a millionth, and the recording still served\n", j, have.rkeys[at + 1]); } }
    io.rec = {}; io.sizes = {}; io.keys = {};
    if (!hw::useTables(blob, size)) { ++fails; std::printf("FAIL hw::useTables() turned the embedded tables down\n"); }
    if (!fails) std::printf("PASS %zu tables, %zu values, %.2f MB embedded: the source's own\n", have.rsz.size(), have.src.size(), size / 1048576.0);
    return fails != 0;
}
