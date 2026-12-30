/* Offline 50-ohm L match. Six inputs: three |Gamma|, normalized X,B and stray B
 * in 1/10000. Output normalized resistance and reactance in 1/10000. */
#pragma once
/* New searches only. The active profile and memory table must also accept f. */
static inline int search_frequency(int khz) {
  return (khz >= 1800 && khz <= 30000) || (khz >= 50000 && khz <= 54000);
}
struct estimate {
  int r, x;
};
int fit_integer(const int *v, struct estimate *z);
int fit_float(const int *v, struct estimate *z);
struct match {
  int l, c, side;
};
int analytic(int khz, const struct estimate *z, struct match *m);
int cap_units(int khz, int c);
