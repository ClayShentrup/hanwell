// the 1.3 knob numbers that put 1.3.2's pots where 1.4's stand (the inverse of HanwellMigrate's from131)
#include "HanwellMigrate.h"   // from the tree under test: clang++ -I TREE/source/dsp -I ROOTSTOCK/include
#include <cstdio>
#include <cstdlib>
int main(int c, char** a) { using namespace hw::migrate; for (int i = 1; i + 1 < c; i += 2) { int w = 0; while (w < NKnobs && std::string(knobId(w)) != a[i]) ++w; if (w == NKnobs) return 1; const double v = std::atof(a[i + 1]); double lo = 0, hi = 10; if (v <= 0 || v >= 10) lo = hi = v; else for (int k = 0; k < 60; ++k) { const double m = (lo + hi) / 2; (from131(w, m) < v ? lo : hi) = m; } std::printf("%s=%.4f ", a[i], (lo + hi) / 2); } std::puts(""); }
