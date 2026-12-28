// hanwell_tables out.bin: records the shared stages' expensive tables (the phase inverter's grid, the power-character and
// preamp stages, the clamp and charge tables) into a blob (jk::TableIO), which the plug-in (cmake/HanwellTables.cmake) and the browser
// build (tools/build_web.sh) embed and replay, so nobody waits while they are solved.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Hanwell.h"
#include <cstdio>
int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: hanwell_tables out.bin\n"); return 2; }
    jk::tableIO().mode = jk::TableIO::Record;
    (void)hw::stages();
    const auto b = jk::tableIO().blob();
    FILE* f = std::fopen(argv[1], "wb"); if (!f) { std::perror(argv[1]); return 1; }
    const bool ok = std::fwrite(b.data(), 1, b.size(), f) == b.size(); if (std::fclose(f) != 0 || !ok) { std::fprintf(stderr, "cannot write %s\n", argv[1]); return 1; }
    std::printf("%s: %zu tables, %.2f MB\n", argv[1], jk::tableIO().sizes.size(), b.size() / 1048576.0);
}
