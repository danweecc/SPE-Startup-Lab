#include "match.h"
static int valid(const int *v) {
  if (!v)
    return 0;
  for (int i = 0; i < 3; i++)
    if ((unsigned)v[i] > 9000)
      return 0;
  /* The nominal stray term reaches round(54000 * 157 / 10000). */
  return (unsigned)v[5] <= 848 && v[3] >= 4000 && v[3] <= 10000 &&
         v[4] >= 4000 && v[4] <= 10000;
}
#ifndef FLOAT_ONLY
/* Q12 normalized. The remainder step supplies fractional precision without
   a 64-bit division runtime on the MIPS target. */
static int factor12(int v) {
  int g = (v * 4096 + 5000) / 10000;
  int num = 2 * g * g, den = 4096 * 4096 - g * g;
  int rem = num % den;
  int hi = rem * 64 / den;
  return 4096 + (num / den) * 4096 + hi * 64 +
         ((rem * 64 % den) * 64 + den / 2) / den;
}
int fit_integer(const int *v, struct estimate *z) {
  if (!z || !valid(v))
    return 0;
  int a = factor12(v[0]), d = factor12(v[1]), e = factor12(v[2]);
  int x = (v[3] * 4096 + 5000) / 10000, b = (v[4] * 4096 + 5000) / 10000;
  int slope = (d - a) * 4096 / x;
  /* Bypass has residual normalized susceptance h. Subtracting the
     three reflection-circle equations eliminates the quadratic term. */
  int h = (v[5] * 4096 + 5000) / 10000, A = 4096 + h * h / 4096;
  int w1 = (4096 - h * (b + h) / 4096) * 4096 / A, w2 = (b + 2 * h) * 4096 / A;
  int t = (d - e) * 4096 / b + w2 * d / 4096 - w1 * slope / A;
  if (t > 200000 || t < 0)
    return 0;
  int u = t * 8192 / (w1 * (x + 2 * h * 4096 / A) / 4096 + w2);
  if (u < 512 || u > 32768)
    return 0;
  int w = (slope * 4096 + h * u) / A - x * u / 8192;
  if (w > 32768 || w < -32768)
    return 0;
  z->r = (40960000 + u / 2) / u;
  z->x = w * 10000 / u;
  return 1;
}
#endif
#ifndef INTEGER_ONLY
static float factorf(int g) {
  float q = g * 0.0001f;
  return (1.0f + q * q) / (1.0f - q * q);
}
int fit_float(const int *v, struct estimate *z) {
  if (!z || !valid(v))
    return 0;
  float a = factorf(v[0]), d = factorf(v[1]), e = factorf(v[2]);
  float x = v[3] * 0.0001f, b = v[4] * 0.0001f;
  float slope = (d - a) / x;
  float h = v[5] * 0.0001f, A = 1.0f + h * h;
  float w1 = (1.0f - h * (b + h)) / A, w2 = (b + 2.0f * h) / A;
  float u = 2.0f * ((d - e) / b + w2 * d - w1 * slope / A) /
            (w1 * (x + 2.0f * h / A) + w2);
  float w = (slope + h * u) / A - x * u * 0.5f;
  if (!(u >= 0.125f && u <= 8.0f && w >= -8.0f && w <= 8.0f))
    return 0;
  z->r = (int)(10000.0f / u + 0.5f);
  z->x = (int)(10000.0f * w / u);
  return 1;
}
#endif
#ifndef FLOAT_ONLY
static int root(int n) {
  int r = 0;
  for (int bit = 4096; bit; bit >>= 1)
    if ((r + bit) * (r + bit) <= n)
      r += bit;
  return r;
}
int cap_units(int f, int c) {
  static const int half_pf[] = {5, 10, 20, 40, 80, 160, 328, 656, 1320, 2640};
  int sum = 0;
  for (int i = 0; i < 10; i++)
    if (c & (1 << i))
      sum += half_pf[i];
  /* 5,259 half-pF units at 54 MHz exceed signed 32-bit after scaling. */
  return ((unsigned)sum * f * 10u + 3183u) / 6366u;
}
static int code(int f, int b) {
  int c = 0;
  for (int bit = 512; bit; bit >>= 1)
    if (cap_units(f, c + bit) <= b)
      c += bit;
  return c < 1023 && cap_units(f, c + 1) - b < b - cap_units(f, c) ? c + 1 : c;
}
/* Series then shunt and shunt then series. Include the two axis
   projections if the corresponding ideal roots are nonphysical. */
int analytic(int f, const struct estimate *z, struct match *m) {
  if (!m || !z || !search_frequency(f) || z->r < 1000 || z->r > 80000 ||
      z->x < -100000 || z->x > 100000)
    return 0;
  int r = (z->r + 5) / 10, h = z->x / 10, den = r * r + h * h;
  int g =
      r > 1000 ? 1000000 / ((den + r / 2) / r) : (1000000 * r + den / 2) / den;
  int k = (h * 100000 / den) * 10 + (h * 100000 % den) * 10 / den;
  int n = 0;
  if (r <= 1000) {
    int t = root(r * (1000 - r));
    if (t >= h)
      m[n++] = (struct match){((t - h) * 159 + f / 2) / f,
                              code(f, 10000 * t / r), 0};
  }
  if (g > 0 && g <= 1000) {
    int j = root(g * (1000 - g));
    if (j + k >= 0)
      m[n++] = (struct match){(j * 159000 / g + f / 2) / f,
                              code(f, 10 * (j + k)), 1};
  }
  if (h < 0)
    m[n++] = (struct match){(-h * 159 + f / 2) / f, 0, 0};
  if (k > 0)
    m[n++] = (struct match){0, code(f, 10 * k), 1};
  for (int i = 0; i < n; i++)
    if (m[i].l > 127)
      m[i].l = 127;
  return n;
}
#endif
