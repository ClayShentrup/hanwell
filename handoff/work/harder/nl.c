/* phonfast.py's nl() loop, the same arithmetic stream by stream (no -ffast-math, no contraction). x: n rows of T+1; out: n rows of T */
#include <arm_neon.h>
#define S 64
typedef float64x2_t V; typedef uint64x2_t M;
void nl(const double* x, double* out, long n, long T, long it, const double* B) {
  V b0 = vdupq_n_f64(B[0]), b1 = vdupq_n_f64(B[1]), b2 = vdupq_n_f64(B[2]), b3 = vdupq_n_f64(B[3]), b4 = vdupq_n_f64(B[4]), b5 = vdupq_n_f64(B[5]), e = vdupq_n_f64(1e-5);
  for (long s0 = 0; s0 < n; s0 += S) { long m = n - s0 < S ? n - s0 : S; double uo[S] = {0}, u2[S] = {0}, ui[S] = {0}, d[S] = {0}; long M2 = (m + 1) / 2 * 2;
    for (long i = 0; i < T; i++) {
      for (long s = 0; s < m; s++) { const double* p = x + (s0 + s) * (T + 1) + i; ui[s] = p[0]; d[s] = (p[1] - p[0]) / it; }
      for (long s = 0; s < M2; s += 2) { V a = vld1q_f64(uo + s), b = vld1q_f64(u2 + s), u = vld1q_f64(ui + s), dd = vld1q_f64(d + s), first = a;
        for (long j = 0; j < it; j++) {
          if (j) u = vaddq_f64(u, dd);
          M hi = vcgtq_f64(a, b); V f = vbslq_f64(hi, vsubq_f64(vmulq_f64(a, b2), vmulq_f64(b, b3)), vmulq_f64(a, b4)); V o = vbslq_f64(vcgeq_f64(f, u), f, u);
          V v = vsubq_f64(vmulq_f64(a, b0), vmulq_f64(b, b1)); V r = vbslq_f64(vandq_u64(vandq_u64(vcltq_f64(u, a), hi), vcleq_f64(v, o)), v, o);
          V w = vaddq_f64(vmulq_f64(vsubq_f64(b, u), b5), u); M near = vandq_u64(vcltq_f64(vabsq_f64(vsubq_f64(u, a)), e), vcleq_f64(o, b));
          b = vbslq_f64(vbicq_u64(vcgeq_f64(u, a), near), w, r); a = o; if (!j) first = o; }
        vst1q_f64(uo + s, a); vst1q_f64(u2 + s, b); double q[2]; vst1q_f64(q, first); out[(s0 + s) * T + i] = q[0]; if (s + 1 < m) out[(s0 + s + 1) * T + i] = q[1]; }
    } } }
