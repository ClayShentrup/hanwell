#!/bin/sh
# Builds the browser engine: source/dsp (the plug-in's engine, unchanged) behind web/hanwell_web.cpp's C API, compiled
# to WebAssembly with Emscripten into docs/play/hanwell.wasm, plus docs/play/build.json, which records the compiler and
# a hash of every source file so CI can tell when the committed engine no longer matches the source.
#   tools/build_web.sh            build (needs em++ on the PATH: brew install emscripten, or emsdk)
#   tools/build_web.sh --check    only check that docs/play/build.json matches the current sources
# Flags: -O3 like the native Release build, no -ffast-math (the native build has none), no SIMD (measured: no faster),
# no threads (the table builds run one row after another; see JFETKit.h parallelRows).
# SPDX-License-Identifier: AGPL-3.0-or-later
set -eu
cd "$(dirname "$0")/.."
SOURCES="source/dsp/Hanwell.h source/dsp/HanwellCircuit.h source/dsp/JFETKit.h source/dsp/TubeKit.h web/hanwell_web.cpp tools/hanwell_tables.cpp tools/build_web.sh extern/rootstock/include/rootstock/dsp.h extern/rootstock/include/rootstock/dsp/*.h"
# the tables (1.3): recorded by a native build of tools/hanwell_tables.cpp and embedded (HW_TABLES), so the browser replays them
FLAGS="-std=c++20 -O3 -Iextern/rootstock/include -fno-exceptions -fno-rtti --no-entry -sSTANDALONE_WASM -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=33554432 -sSTACK_SIZE=1048576 -DHW_TABLES=1 -Wno-c++26-extensions"
hash() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
SRCHASH=$(hash $SOURCES | awk '{print $1}' | hash | awk '{print $1}')

if [ "${1:-}" = "--check" ]; then
  WANT=$(sed -n 's/.*"sources_sha256": "\([0-9a-f]*\)".*/\1/p' docs/play/build.json)
  if [ "$WANT" != "$SRCHASH" ]; then
    echo "FAIL docs/play/hanwell.wasm was built from other sources than these: run tools/build_web.sh and commit docs/play"; exit 1
  fi
  WASM=$(hash docs/play/hanwell.wasm | awk '{print $1}')
  if ! grep -q "\"wasm_sha256\": \"$WASM\"" docs/play/build.json; then
    echo "FAIL docs/play/hanwell.wasm is not the file docs/play/build.json describes"; exit 1
  fi
  echo "PASS docs/play/hanwell.wasm matches the sources"; exit 0
fi

OUT=${OUT:-docs/play/hanwell.wasm}
TABLES_TOOL=$(mktemp -t hanwell_tables.XXXXXX)
${CXX:-c++} -std=c++20 -O3 -ffp-contract=off -Iextern/rootstock/include tools/hanwell_tables.cpp -o "$TABLES_TOOL"
"$TABLES_TOOL" web/hanwell_tables.bin; rm -f "$TABLES_TOOL"
# at most 4 compile threads (a busy machine stays responsive)
BINARYEN_CORES=${BINARYEN_CORES:-4} EMCC_CORES=${EMCC_CORES:-4} em++ $FLAGS web/hanwell_web.cpp -o "$OUT"
VERSION=$(em++ --version | head -1 | sed 's/.*) \([0-9][0-9.]*\).*/\1/')
if [ "$OUT" = docs/play/hanwell.wasm ]; then
  cat > docs/play/build.json <<JSON
{
  "about": "Written by tools/build_web.sh. CI checks sources_sha256 against the source and wasm_sha256 against the file.",
  "emscripten": "$VERSION",
  "flags": "$FLAGS",
  "sources": "$SOURCES",
  "sources_sha256": "$SRCHASH",
  "wasm_sha256": "$(hash "$OUT" | awk '{print $1}')"
}
JSON
fi
echo "built $OUT ($(wc -c < "$OUT" | tr -d ' ') bytes, emscripten $VERSION)"
