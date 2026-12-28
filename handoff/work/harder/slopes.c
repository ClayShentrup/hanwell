/* MoSQITo 1.2.1's _calc_slopes, the total loudness only, one instant (column) at a time; the same arithmetic and the same order, its quirks kept.
   nm: 21 rows of T; us: 18 x 21; ze: 21 segment ends (0.1 Bark); N: T */
#include <math.h>
static double r8(double x) { return rint(x * 1e8) / 1e8; }
void slopes(const double* nm, long T, const double* zup, const int* ze, const double* rns, const double* rr, const double* us, double* N) {
  for (long t = 0; t < T; t++) {
#define NM(i) nm[(i) * T + t]
    double R[21]; for (int i = 0; i < 21; i++) R[i] = r8(NM(i));
#define IDX(v, op, k) int k = 0; { double q_ = r8(v); for (int s = 0; s < 18; s++) k += q_ op rr[s]; if (k == 18) k = 17; }
    double n1 = 0, z1 = 0, sum = 0, nl = NM(20), rl; { IDX(nl, <, k) rl = rns[k]; }   /* the last entry of the segment before (at the start: of the array) */
    for (int i = 0; i < 21; i++) {
      double m = NM(i), Z = zup[i]; int c = i ? i - 1 : 20, j0 = i ? ze[i - 1] : 0, last = ze[i] - 1; double pre; { IDX(m, <, k) pre = rns[k]; }
      IDX(nl, <, k0) double r = rns[k0], u = us[k0 * 21 + c];
      if (!(r8(nl) > R[i])) { sum += m * (Z - z1); n1 = m; z1 = Z; nl = m; rl = pre; continue; }
      double M = rl > m ? rl : m, z2 = (n1 - M) / u + z1; if (Z < z2) z2 = Z; double dz = z2 - z1, n2 = n1 - dz * u; sum += dz * (n1 + n2) / 2;
      double z = 1.0 * (i ? zup[i - 1] : zup[20]) + 0.1; int done = 0, big = 0, j;
      for (j = j0; j <= last; j++) {
        big = r8(z2) <= r8(z);
        if (big) { IDX(n2, <=, k) r = rns[k]; u = us[k * 21 + c]; n1 = n2; z1 = z2;
          if (r8(n1) <= R[i]) { n2 = m; z2 = Z; sum += n2 * (z2 - z1); done = 1; }
          else { M = r > m ? r : m; z2 = (n1 - M) / u + z1; if (Z < z2) z2 = Z; dz = z2 - z1; n2 = n1 - dz * u; sum += dz * (n1 + n2) / 2; } }
        z += 0.1; z1 = z2; n1 = n2; if (done) break; }
      if (done && j < last) r = pre; else if (big) { IDX(n2, <=, k) r = rns[k]; }
      nl = n2; rl = r; }
    if (sum < 0) sum = 0; N[t] = sum <= 16 ? floor(sum * 1000 + 0.5) / 1000 : floor(sum * 100 + 0.5) / 100; } }
