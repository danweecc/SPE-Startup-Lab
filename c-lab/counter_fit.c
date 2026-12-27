/* Unified CPU1 foreground only. CAT evidence arrives over replacement SPI.
 * 172 command, 173 progress, 174 counts, 175 result, 176 gate step,
 * 177 applied ppm+2048 (zero selects legacy trim), 178 CAT metadata. */
#include "lab.h"

static u32 policy, side, n, rejected, groups, refs[64], reason;
static u32 keyed, ref, gate, raw, count, sum, first, last, invalid;
static int low, high, total, estimate;
static u32 squares, width;

static int nearest(int a, int b) {
  return a < 0 ? -((-a + b / 2) / b) : (a + b / 2) / b;
}

static void publish(void) {
  u32 ready =
      !keyed && groups >= 3 && policy &&
      (policy == 1 ? n >= 4 && low == high
                   : n >= 12 && width <= 18 &&
                         (estimate > (int)width || estimate < -(int)width) &&
                         estimate >= -1111 && estimate <= 1111);
  sim_out(173, policy | side << 2 | ready << 3 | reason << 8 | count << 16);
  sim_out(174, n | rejected << 8 | groups << 24);
  if (policy == 2)
    sim_out(175, (u32)(estimate + 2048) | width << 16);
  else
    sim_out(175, (u32)(low + 20) | (u32)(high + 20) << 16);
}

/* Per-transmission scatter, never treat adjacent gates as independent TXs.
 * 2.21 >= two-sided 95% Student critical value for >=11 degrees of freedom.
 * Round outward and impose a 2 ppm minimum. All arithmetic fits in 32 bits. */
static void statistics(int ppm) {
  total += ppm;
  squares += (u32)(ppm * ppm);
  estimate = nearest(total, (int)n);
  width = 2047;
  if (n < 12)
    return;
  u32 residual = squares - (u32)(estimate * (2 * total - (int)n * estimate));
  u32 divisor = n * (n - 1);
  u32 variance = (residual + divisor - 1) / divisor;
  u32 l = 0, h = 2047;
  while (l < h) {
    u32 m = (l + h) / 2;
    if (m * m >= variance)
      h = m;
    else
      l = m + 1;
  }
  width = (221 * l + 99) / 100;
  if (width < 2)
    width = 2;
}

static void complete(void) {
  u32 step = sim_read(176);
  int a = -20, b = 20, ppm = 0;
  if (!invalid &&
      (count < (policy == 1 ? 5u : 8u) || !ref || !step || step > 2))
    invalid = 4;
  if (!invalid && policy == 1) {
    while (a <= 20 && ref * 18000 >= (raw + step) * (18000 + a))
      ++a;
    while (b >= -20 && ref * 18000 < raw * (18000 + b))
      --b;
    if (a > b)
      invalid = 5;
  } else if (!invalid) {
    /* Input limited to 60 MHz and 100 kHz mismatch before multiplication. */
    ppm = nearest(((int)(ref * 8) - (int)sum) * 125000, (int)ref);
    if (ppm < -1111 || ppm > 1111)
      invalid = 5;
  }
  if (invalid) {
    if (rejected < 65535)
      ++rejected;
    reason = invalid;
    return;
  }
  u32 j = n++;
  while (j && refs[j - 1] > ref) {
    refs[j] = refs[j - 1];
    --j;
  }
  refs[j] = ref;
  groups = 1;
  u32 prev = refs[0];
  for (j = 1; j < n; ++j)
    if (refs[j] >= prev + 1000) {
      prev = refs[j];
      ++groups;
    }
  if (policy == 2)
    statistics(ppm);
  else {
    if (a > low)
      low = a;
    if (b < high)
      high = b;
  }
  reason = n == 64 ? 9 : 3;
}

void fit_tick(u32 ms, u32 stop) {
  u32 cmd = sim_read(172);
  if (cmd) {
    sim_out(172, 0);
    policy = cmd <= 2 ? cmd : 0;
    side = sim_read(41);
    n = rejected = groups = count = keyed = squares = 0;
    total = estimate = 0;
    width = 2047;
    low = -20;
    high = 20;
    reason = policy ? 1 : 0;
    publish();
  }
  if (!policy || n == 64)
    return;
  if (stop || side != sim_read(41)) {
    reason = 8;
    policy = 0;
    publish();
    return;
  }
  u32 ptt = sim_read(37);
  if (!ptt) {
    if (keyed) {
      keyed = 0;
      complete();
      publish();
    }
    return;
  }
  if (!keyed) {
    keyed = 1;
    count = ref = sum = invalid = 0;
    reason = 2;
    gate = sim_read(171);
    publish();
  }
  if (ptt != side + 1)
    invalid = 8;
  u32 meta = sim_read(178), cat = sim_read(35 + side);
  if (meta & 1) {
    /* A new mode must have been decoded for this transmission. */
    if (meta & 4)
      invalid = 7;
    if (ref && cat && cat != ref)
      invalid = 6;
    if (!ref && cat && cat <= 60000 && (meta & 2)) {
      ref = cat;
      first = ms;
      gate = sim_read(171);
    }
  }
  if (!ref || invalid)
    return;
  u32 next = sim_read(171), value = sim_read(102);
  if (count && (!value || ms - last > 20))
    invalid = 6;
  if (gate == next || invalid)
    return;
  gate = next;
  last = ms;
  u32 diff = raw > value ? raw - value : value - raw;
  if (count && diff > (policy == 1 ? 0u : 2 * sim_read(176)))
    invalid = 6;
  if (count >= (policy == 1 ? 5u : 8u) || invalid)
    return;
  if (ms - first > 500 || cat != ref || !(meta & 2) || !value ||
      sim_read(170) < 1 || sim_read(170) > 2)
    return;
  if (value > ref + 100 || ref > value + 100) {
    invalid = 5;
    return;
  }
  if (!count)
    raw = value;
  sum += value;
  ++count;
  publish();
}
