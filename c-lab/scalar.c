/* Standalone virtual instrument. Never grants PA drive. Inputs are the
 * simulated ADC pair and test frequency, not a host-supplied impedance. */
#include "lab.h"
#include "atu_detector.h"
#if WATCH
/* Private tuning mailbox is disjoint from the CAT and settings words. */
#define sim_read(n) sim_read(64+(n))
#define sim_out(n,v) sim_out(64+(n),v)
extern u32 tune_filter(void);
#else
#define tune_filter() 0u
#endif
#include "match.h"
#if WATCH
#include "relay_lock.h"
static int pulse;
#endif
static int mapped, recall, cutoff, route_bits;
static int fast, count, ratios[6];

struct setting {
  int l, c, side, rho;
};
enum { PROBE, SEED, RECHECK, LOCAL, VERIFY, RETURN, DONE, TRIM };
static struct setting current, shortlist[3], best, center, initial, seeds[4];
static int af, ar;
static int phase, idx, age, f, pl, pc, probes, sf, sr, first[3], roundno;
static int bound(int x, int hi) { return x < 0 ? 0 : x > hi ? hi : x; }
static int root(int n) {
  int r = 0;
  for (int i = 512; i; i >>= 1)
    if ((r + i) * (r + i) <= n)
      r += i;
  return r;
}
/* Reactance and susceptance normalized to 50 ohms, scaled by 1000. */
static int cap(int code) {
  static const int pf2[] = {5, 10, 20, 40, 80, 160, 328, 656, 1320, 2640};
  int v = 0;
  for (int i = 0; i < 10; i++)
    if (code & (1 << i))
      v += pf2[i];
  return (v * f + 3183) / 6366;
}
static int code(int b) {
  int v = 0;
  for (int i = 512; i; i >>= 1)
    if (cap(v + i) <= b)
      v += i;
  return v < 1023 && cap(v + 1) - b < b - cap(v) ? v + 1 : v;
}
static struct setting candidate(int l, int c, int side) {
  struct setting p = {bound(l, 127), bound(c, 1023), side, 10001};
  return p;
}
static int same(struct setting a, struct setting b) {
  return a.l == b.l && a.c == b.c && a.side == b.side;
}
#if AUTONOMOUS
/* Repeated commands test repeatability, never absolute contact position.
 * Keep the largest change in |gamma| x 10000 for this search. */
volatile u32 repeat_delta, repeat_count;
static void compare_reading(void) {
  static u32 history[40];
  u32 code = current.l | (current.c << 7) | (current.side << 17);
  for (int j = 0; j < probes; ++j) {
    if ((history[j] & 0x3ffff) != code) continue;
    int diff = current.rho - (int)(history[j] >> 18);
    u32 delta = diff < 0 ? -diff : diff;
    if (delta > repeat_delta) repeat_delta = delta;
    ++repeat_count;
    break;
  }
  history[probes] = code | ((u32)current.rho << 18);
}
#endif
static void command_setting(struct setting p) {
  expander(33, 18, p.l);
  expander(32, 18, p.c);
  expander(32, 19, (p.c >> 8) | route_bits);
  expander(33, 19, tune_filter() | (p.side ? 1 : 2));
}
static void apply(struct setting p) {
  current = p;
  sf = sr = age = 0;
  status.l = p.l;
  status.c = p.c;
  if (mapped) {
    expander(33, 19, tune_filter()); /* release both capacitor placements */
    sim_out(39, 1);
  } else
    command_setting(p);
}
static void rank_candidate(void) {
  struct setting p = current;
  for (int i = 0; i < 3; i++) {
    if (shortlist[i].rho <= 10000 && same(p, shortlist[i]))
      return;
    if (p.rho < shortlist[i].rho) {
      struct setting old = shortlist[i];
      shortlist[i] = p;
      p = old;
    }
  }
}
static int factor(int rho) {
  int g = (rho + 5) / 10;
  return 1000 + (2000 * g * g) / (1000000 - g * g);
}
static int solve(void) {
  if (fast) {
    struct estimate z;
    struct match m[4];
    ratios[3] = sim_read(24);
    ratios[4] = sim_read(25);
    if (!ratios[3] && !ratios[4]) {
      ratios[3] = (pl * f * 628 + 5000) / 10000;
      ratios[4] = cap_units(f, pc);
    }
    ratios[5] =
        mapped && sim_read(33) ? sim_read(33) : (f * 157 + 5000) / 10000;
    if (!fit_integer(ratios, &z))
      return 0;
    sim_out(12, z.r / 10);
    sim_out(16, z.x / 10);
    count = analytic(f, &z, m);
    for (int i = 0; i < count; i++)
      seeds[i] = candidate(m[i].l, m[i].c, m[i].side);
    return count;
  }
  int a = first[0], d = first[1], e = first[2];
  int x = (pl * f + 79) / 159, b = cap(pc);
  int slope = (d - a) * 1000 / x;
  int u = 2000 * ((d - e) * 1000 / b + b * d / 1000 - slope) / (x + b);
  int v = slope - x * u / 2000;
  int inv = 2 * a - u;
  if (u < 150 || u > 6000 || inv < 150 || inv > 6000 || v > 5000 || v < -5000)
    return 0;
  int r = 1000000 / u, h = 1000 * v / u, g = 1000000 / inv, k = 1000 * v / inv;
  sim_out(12, r);
  sim_out(16, h);
  int t = root(r * (1000 - r)), j = root(g * (1000 - g));
  seeds[0] = candidate(((t - h) * 159 + f / 2) / f, code(t * 1000 / r), 0);
  seeds[1] = candidate((j * 1000 / g * 159 + f / 2) / f, code(j + k), 1);
  seeds[2] = candidate((-h * 159 + f / 2) / f, 0, 0);
  seeds[3] = candidate(0, code(k), 1);
  return 1;
}

/* Private scratch record for a single test. No amplifier EEPROM layout. */
static void finish(void) {
  int data[3] = {current.l, current.c & 255,
                 (current.c >> 8) | (current.side << 6)};
  if (mapped) {
    if (!memory_save(data)) {
      fail(BUS);
      return;
    }
  } else
#if AUTONOMOUS
  {
    /* Scratch writes are only available in the disconnected test target. */
    fail(BUS);
    return;
  }
#else
    for (int i = 0; i < 3; i++) {
      if (ee_read(0x300 + i) != (u32)data[i])
        bench_write(0x300 + i, data[i]);
      if (ee_read(0x300 + i) != (u32)data[i]) {
        fail(BUS);
        return;
      }
    }
#endif
  phase = DONE;
  sim_out(8, 2);
  lcd(1, "ATU TEST COMPLETE");
}
/* AUTO only. Reserve verification and return slots within the 40 readings. */
#if AUTONOMOUS
static int trim40(void) { return f >= 7000 && f <= 7300; }
static void trim_match(void) {
  /* On 40 m the inductive step is often the dominant residual error.
   * Sample both directions, then center the C sweep on the best measured L.
   * Stop before consuming the verification and fallback slots. */
  if (f >= 50000 && f <= 54000 && center.rho >= 1950) {
    /* Discrete 6 m capacitance can straddle the 1.50 acceptance limit.
     * Keep two slots for the independent verification and return. */
    static const int dc6[] = {1,-1,2,-2,3,-3};
    while (best.rho > 1950 && idx < 6 && probes < 38) {
      int c = center.c + dc6[idx++];
      if (c >= 0 && c <= 1023) {
        apply(candidate(center.l,c,center.side));
        return;
      }
    }
    phase = VERIFY;
    apply(best);
    return;
  }
  if (trim40()) {
    static const int offset[] = {1, -1, 2, -2, 3, -3};
    while (best.rho > 90 && idx < 12 && probes < 38) {
      if (idx == 6) center = best;
      int l = center.l, c = center.c;
      if (idx < 6) l += offset[idx];
      else c += offset[idx-6];
      ++idx;
      if (l >= 0 && l <= 127 && c >= 0 && c <= 1023) {
        apply(candidate(l,c,center.side));
        return;
      }
    }
    phase = VERIFY;
    apply(best);
    return;
  }
  static const int delta[] = {1, 2, -1};
  while (best.rho > 90 && idx < 3 && probes < 38) {
    int c = center.c + delta[idx++];
    if (c >= 0 && c <= 1023) {
      apply(candidate(center.l, c, center.side));
      return;
    }
  }
  phase = VERIFY;
  apply(best);
}
#endif
static void verify_match(struct setting chosen) {
#if AUTONOMOUS
  if (pulse && probes < 36 &&
      ((f >= 50000 && f <= 54000 && chosen.rho >= 1950 && chosen.rho <= 2300) ||
       (chosen.rho > (trim40() ? 135 : 230) && chosen.rho <= 476))) {
    best = center = chosen;
    idx = 0;
    phase = TRIM;
    trim_match();
    return;
  }
#endif
  phase = VERIFY;
  apply(chosen);
}
static void advance_search(void) {
  static const int dl[] = {1, -1, 0, 0, 1, -1, 1, -1};
  static const int dc[] = {0, 0, 1, -1, 1, -1, -1, 1};
  while (phase == LOCAL) {
    if (best.rho <= (fast ? 476 : 90) || roundno == 3) {
      verify_match(best);
      return;
    }
    /* If the winning branch uses almost no shunt capacitance, also
     * test the other placement locally before accepting that boundary. */
    if (idx == 8 && roundno == 2 && center.c <= 4 && best.rho > 200) {
      ++idx;
      apply(candidate(center.l, center.c, 1 - center.side));
      return;
    }
    if (idx == 9) {
      ++idx;
      apply(candidate(center.l, center.c + 1, 1 - center.side));
      return;
    }
    if (idx == 10) {
      ++idx;
      apply(candidate(center.l, center.c + 2, 1 - center.side));
      return;
    }
    if (idx >= 8) {
      ++roundno;
      idx = 0;
      center = best;
      continue;
    }
    int order = idx;
#if WATCH
    if (pulse && roundno == 1 && center.rho <= 700 && idx < 4) {
      static const int near_order[] = {3, 1, 2, 0};
      order = near_order[idx];
    }
#endif
    int l = center.l + dl[order] * (roundno == 0 ? 2 : 1);
    int c = center.c + dc[order] * (roundno == 0 ? 8 : roundno == 1 ? 4 : 1);
    ++idx;
    if (l < 0 || l > 127 || c < 0 || c > 1023)
      continue;
    apply(candidate(l, c, center.side));
    return;
  }
}

#if WATCH
/* Private supervised pulse source. Addresses below include the 64-word
 * tuning mailbox offset. No transmit grant, serial or physical pin writes. */
static int drain, warm, waiting, preflight;
#endif
#if AUTONOMOUS
int probe_draining(void) { return pulse && drain; }
#endif
void reset_search(void) {
#if WATCH
  pulse = !!(sim_read(952) & 65536);
  preflight = drain = warm = waiting = 0;
  sim_out(956,0);
#endif
#if AUTONOMOUS
  repeat_count = repeat_delta = 0;
#endif
  phase=PROBE;
  idx=age=f=probes=sf=sr=af=ar=roundno=0;
  sim_out(8,0);sim_out(20,0);sim_out(39,0);
}
void tune_tick(u32 flags) {
  if (phase == DONE)
    return;
  if (!f) {
#if WATCH
    if (pulse && (sim_read(952) != 65536 || !sim_read(904) || sim_read(32))) {
      fail(PROTECT);
      return;
    }
#endif
    mapped = sim_read(V_TUNE) == 4;
    recall = mapped && sim_read(31);
    cutoff = 350;
  }
  if (!(flags & OFF) || (flags & GRANT) || (!!(flags & KEYED) == recall) ||
      sim_read(V_ENABLE)) {
    fail(PROTECT);
    return;
  }
  if (!f) {
    fast = mapped || sim_read(V_TUNE) == 3;
    f = sim_read(V_KHZ);
    if (recall ? (f < 1 || f > 65000) : !search_frequency(f)) {
      fail(INVALID);
      return;
    }
    if (mapped) {
      cutoff = memory_open(f);
      if (!cutoff) {
        fail(INVALID);
        return;
      }
      int ant = sim_read(29);
      route_bits = ant == 1 ? 0 : 4 * (1 + (1 << (ant - 1)));
      if (recall) {
        int l, c, h;
        int fetched=memory_recall(&l, &c, &h);
        if (fetched<0) { f=0; return; }
        if (!fetched) {
          fail(BUS);
          return;
        }
        apply(candidate(l, c, h));
        sim_out(8, 1);
        return;
      }
    }
    pl = (111408 + f / 2) / f;
    pc = (891268 + f / 2) / f;
    for (int i = 0; i < 3; i++)
      shortlist[i] = candidate(0, 0, 0);
    sim_out(8, 1);
    state(READY);
#if WATCH
    if (mapped && pulse) {
      /* Measure the settled route without opening the capacitor contacts. */
      preflight = 1;
      current = candidate(status.l, status.c, 0);
      age = 24;
      return;
    }
#endif
    apply(candidate(0, 0, 0));
    return;
  }
  if ((int)sim_read(V_KHZ) != f) {
    fail(INVALID);
    return;
  }
  if (mapped) {
    if (!memory_valid()) {
      fail(INVALID);
      return;
    }
#if WATCH
    if (pulse) {
      u32 sample = sim_read(952), dw = sample & 65535;
      if (!(sample & 65536) || !sim_read(904) || dw > 60 ||
          (!sim_read(956) && !drain && dw)) {
        fail(PROTECT);
        return;
      }
      if (drain) {
        if (dw || sim_read(32)) {
          if (++drain > 100) fail(PROTECT);
          warm = 0;
          return;
        }
        if (++warm < 5) return;
        drain = warm = 0;
        goto evaluate;
      }
      if (age >= 24) {
        if (sim_read(32)) { fail(PROTECT); return; }
        if (!sim_read(956)) {
          if (relay_pending()) { fail(PROTECT); return; }
          waiting = 1;
          sim_out(956,1);
          return;
        }
        /* Allow a bounded start latency only before the first valid sample.
         * A lost carrier during acquisition must still abort immediately. */
        if (waiting && !dw && waiting++ < 50) return;
        waiting = 0;
#if AUTONOMOUS
        if (adc(2)<100 || adc(2)>122 || antenna_code(sim_read(26),sim_read(27),0,adc(2),adc(3),adc(0))>=350) { fail(PROTECT); return; }
#endif
        if (dw < 40) { fail(PROTECT); return; }
        if (warm < 8) { ++warm; return; }
      }
    }
#endif
    ++age;
    if (age == 9) {
      if (sim_read(32)) {
        fail(BUS);
        return;
      }
      command_setting(current);
      sim_out(39, 2);
    }
    if (age <= 24)
      return;
    if (sim_read(32)) {
      fail(BUS);
      return;
    }
    sim_out(39, 3);
    if (recall) {
      phase = DONE;
      sim_out(8, 2);
      return;
    }
  } else if (++age <= 15)
    return;
  int forward = adc(0), reverse = adc(1);
  if (forward < 26 || forward > 1023 || reverse >= forward) {
    fail(PROTECT);
    return;
  }
  if (phase == PROBE && !idx) {
#if WATCH
    af += sim_read(40);
    ar += sim_read(41);
#else
    af += adc(2);
    ar += adc(3);
#endif
  }
  sf += forward;
  sr += reverse;
  if (age < (mapped ? 84 : 75))
    return;
#if WATCH
  if (mapped && pulse) {
    sim_out(956,0);
    drain = 1;
    warm = 0;
    return;
  }
evaluate:
#endif
  current.rho = (10000 * sr + sf / 2) / sf;
#if AUTONOMOUS
  if (pulse && probes < 40) {
    compare_reading();
    if (repeat_delta > 500) {
      fail(INVALID);
      return;
    }
  }
#endif
  sim_out(20, ++probes);
  if (probes > 40 || current.rho > 9000) {
    fail(INVALID);
    return;
  }
  if (phase == PROBE) {
    if (!idx) {
#if AUTONOMOUS
      /* At admission also test one extra normalized reverse count.
       * Rounding can put 3.50+ in the 3.48 bin. Keep instantaneous
       * supervision and the original ceiling independent of this guard. */
      if (af < 26*60 || antenna_code(sim_read(26),sim_read(27),0,
                                     (af+30)/60,(ar+30)/60+1,0)>=350) {
#else
      /* Legacy virtual standby antenna path uses a 1.11 reverse correction.
       * Reject SWR >=3.5 (rho >=5/9) independently of the input bridge. */
      if (af < 26 * 60 || (cutoff == 500 ? ar * 111 * 3 >= af * 200
                                         : ar * 111 * 9 >= af * 500)) {
#endif
        fail(PROTECT);
        return;
      }
#if WATCH
      if (preflight) {
        preflight = 0;
        if (current.rho <= 476) {
          phase = DONE;
          sim_out(8, 3); /* already matched, preserve the existing memory */
          return;
        }
        if (current.l || current.c) {
          af = ar = 0;
          apply(candidate(0, 0, 0));
          return;
        }
      }
#endif
      initial = current;
    }
    rank_candidate();
    ratios[idx] = current.rho;
    first[idx++] = factor(current.rho);
    if (idx < 3) {
      apply(candidate(pl, idx == 2 ? pc : 0, 0));
      return;
    }
    if (!solve()) {
      fail(INVALID);
      return;
    }
    phase = SEED;
    idx = 0;
    apply(seeds[0]);
  } else if (phase == SEED) {
    rank_candidate();
    if (fast && current.rho <= 476 && current.rho <= initial.rho) {
      verify_match(current);
      return;
    }
    if (++idx < (fast ? count : 4)) {
      apply(seeds[idx]);
      return;
    }
    phase = RECHECK;
    idx = 0;
    best = initial;
    apply(shortlist[0]);
  } else if (phase == RECHECK) {
    int old = shortlist[idx].rho;
    current.rho = (old + current.rho + 1) / 2;
    if (current.rho < best.rho)
      best = current;
    if (++idx < (fast ? 1 : 3)) {
      apply(shortlist[idx]);
      return;
    }
    phase = LOCAL;
#if WATCH
    /* Near 1.1 SWR start with smaller moves. Retain full search for
     * larger errors and leave the non-pulsed reference unchanged. */
    if (pulse && best.rho <= 700)
      roundno = 1;
#endif
    center = best;
    idx = 0;
    advance_search();
#if AUTONOMOUS
  } else if (phase == TRIM) {
    if (current.rho + (f >= 50000 && center.rho >= 1950 ? 6 : 40) < best.rho)
      best = current;
    trim_match();
#endif
  } else if (phase == LOCAL) {
    if (current.rho + 6 < best.rho)
      best = current;
    advance_search();
  } else if (fast && (current.rho >
#if AUTONOMOUS
      /* Leave one normalized ADC count of headroom on 6 m. */
      (pulse && f >= 50000 && f <= 54000 ? 1900 : 2000)
#else
      2000
#endif
      || current.rho > initial.rho + 12)) {
    if (phase == RETURN) {
#if AUTONOMOUS
      /* A repeatable return to a poor baseline is a completed search
       * without a match. Never save it or mask an inconsistent return. */
      if (pulse && f >= 50000 && f <= 54000 && same(current,initial) &&
          current.rho <= initial.rho + 12) {
        phase = DONE;
        sim_out(8, 4);
        return;
      }
#endif
      fail(INVALID);
      return;
    }
    phase = RETURN;
    apply(initial);
  } else if (phase == VERIFY && current.rho > initial.rho + 12) {
    phase = RETURN;
    apply(initial);
  } else {
    finish();
  }
}
