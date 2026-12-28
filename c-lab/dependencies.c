/* Replacement CPU1 SET transaction. Only logical values cross the mailbox.
 * 0xff means omitted. Validate all rows before flushing the write list. */
#include "profile.h"
#define Q TARGET
#define NONE 255
#define REQUIRE(c)                                                             \
  do {                                                                         \
    if (!(c))                                                                  \
      return 0;                                                                \
  } while (0)
int change(u32, u32, u32);
struct route {
  u32 ports, visible, tun, rx, touched, explicit_tun, mode;
};
static struct route rules[2];
static struct edit pending[80];
static u32 count, step, id, bands, two, shared, fixed, also, audit, problems;
u32 antenna_mode(u32 bank) { return rules[shared ? 0 : bank].mode; }
int eligible_antenna(u32 bank, u32 port) {
  if (bank > 1 || !port || port > 6)
    return 0;
  const struct route *r = rules + (shared ? 0 : bank);
  return port <= r->ports && !(r->rx & (1u << (port - 1)));
}
static void stage(u32 a, u32 old, u32 v) {
  if (v == old) return;
  if (count >= 80 || a > 65535 || v > 255) {
    count = 81; /* reject the entire transaction before any write */
    return;
  }
  pending[count++] = (struct edit){a, v};
}
static void set(u32 a, u32 v) { stage(a, ee_read(a), v); }
static int group(u32 g) {
  volatile u8 *p = Q + 8 + 13 * g;
  struct route *r = rules + g;
  u32 addr[3] = {0x42 + 2 * g, 0x3e + 2 * g,
                 two ? (id == 5 ? 0xb1 : 0xae) : 0xb2 + g};
  u32 mode = 0, enabled = 0;
  if (!fixed)
    for (u32 k = 0; k < 3; k++)
      if (ee_read(addr[k]) == 1) {
        mode = k + 1;
        enabled++;
      }
  if (enabled > 1)
    problems |= 1;
  u32 tun = g ? 0x46 : 2, rx = shared ? 0x80da : 0x80e2 + g, ax = 0x80e6 + g;
  u32 t = ee_read(tun), x = ee_read(rx), y = also ? ee_read(ax) : 255;
  if (also && (~x & ~y & 15))
    problems |= 2;
  r->touched = p[0] != NONE;
  r->explicit_tun = 0;
  if (r->touched) {
    mode = p[0];
    REQUIRE(mode <= 3 && (!fixed || !mode));
    if (!fixed) {
      for (u32 k = 0; k < 3; k++)
        if (mode != k + 1)
          set(addr[k], 0);
      if (mode) {
        if (also || id == 3 || id == 21 || id == 30)
          x = y = 255;
        if (two && mode == 3 && ee_read(0) == 1)
          set(0, 0);
        set(addr[mode - 1], 1);
      }
    }
  }
  if (two && mode == 3 && ee_read(0) == 1)
    problems |= 4;
  r->mode = mode;
  r->ports = two || mode ? 6 : 4;
  r->visible = two || !mode;
  for (u32 k = 0; k < 6; k++) {
    u32 b = 1u << k, v = p[1 + k], w = p[7 + k];
    if ((v != NONE || w != NONE) && enabled > 1 && p[0] == NONE)
      return 0;
    if (v != NONE) {
      REQUIRE(k < r->ports && v <= 1);
      t = v ? t & ~b : t | b;
      r->explicit_tun |= b;
    }
    if (w != NONE) {
      REQUIRE(r->visible && (also || k) && k < (two ? 6 : 4) &&
              w <= (also ? 2 : 1));
      x = w == 1 ? x & ~b : x | b;
      y = w == 2 ? y & ~b : y | b;
      r->touched = 1;
    }
  }
  set(tun, t);
  set(rx, x);
  if (also)
    set(ax, y);
  r->tun = ~t;
  r->rx = r->visible ? (~x & (also ? 15u : 62u)) : 0;
  return 1;
}
static int row(u32 n) {
  struct route *r = rules + (!shared && n >= bands);
  volatile u8 *p = Q + 34 + 4 * n;
  u32 a = (bands == 10 ? 0x8001 : 0x8100) + 2 * n, lo = ee_read(a),
      hi = ee_read(a + 1);
  u32 data = lo + (hi << 8), seen = 0, eligible = 0, first = 0, edit = 0,
      dup = 0;
  for (u32 k = 0; k < (two ? 3 : 2); k++) {
    u32 shift = 4 * k, old = (data >> shift) & 15, v = p[k];
    u32 port = (v == NONE ? old : v) & 7, b = (1u << port) >> 1;
    if (port && port <= 6) {
      dup |= seen & b;
      seen |= b;
    }
    if (port && port <= r->ports && !(r->rx & b)) {
      eligible |= 1u << k;
      if (!first)
        first = k + 1;
    }
    u32 tune = port <= r->ports && (r->tun & b);
    if (v != NONE) {
      edit = 1;
      REQUIRE(port <= r->ports && v <= 23);
      if (v & 16)
        v = port == (old & 7) && !tune ? old : port;
      REQUIRE(!(v & 8) || (port && !tune));
    } else {
      v = old;
      if (tune && (r->explicit_tun & b))
        v = port;
    }
    if ((old & 8) && tune)
      problems |= 8;
    if ((old & 7) == 7)
      problems |= 16;
    data = (data & ~(15u << shift)) | (v << shift);
  }
  if (dup)
    problems |= 16;
  REQUIRE(!dup || !edit);
  u32 selected = (hi >> 4) & 3;
  if (!(eligible & (1u << selected)))
    problems |= 32;
  if (p[3] != NONE) {
    selected = p[3];
    REQUIRE(selected < 3 && (eligible & (1u << selected)));
  } else if ((edit || r->touched) && first && !(eligible & (1u << selected)))
    selected = first - 1;
  stage(a, lo, data & 255);
  stage(a + 1, hi, ((data >> 8) & ~48u) | (selected << 4));
  return 1;
}
/* CAT selections are staged alongside SET. No inactive model/rate bytes change.
 */
static int cat_target(u32 side) {
  const volatile u8 *q = TARGET + 130 + 3 * side;
  u32 a = 0x8029 + 27 * side, previous = lookup(side);
  if (audit) {
    if (previous == 255) {
      problems |= 128;
      return 1;
    }
    const struct radio *r = profile->radio + previous;
    if (r->baud && ee_read(a + r->baud) > 7)
      problems |= 128;
    if (r->cap) {
      u32 v = ee_read(0x80e4 + side);
      if (v != 255 && (!v || v > r->cap))
        problems |= 128;
    }
    return 1;
  }
  if (q[0] == 255 && q[1] == 255 && q[2] == 255)
    return 1;
  u32 idx = q[0] == 255 ? previous : q[0];
  REQUIRE(idx < profile->count);
  const struct radio *r = profile->radio + idx;
  REQUIRE((q[1] == 255 || r->baud) && (q[2] == 255 || r->cap));
  if (r->baud) {
    u32 rate = q[1];
    if (rate == 255) {
      rate = previous != 255 && profile->radio[previous].baud
                 ? ee_read(a + profile->radio[previous].baud)
                 : 3;
      if (rate > 7)
        rate = 3;
    }
    REQUIRE(rate <= 7);
    set(a + r->baud, rate);
  }
  if (r->cap) {
    u32 v =
        q[2] == 255 ? (previous == idx ? ee_read(0x80e4 + side) : 255) : q[2];
    REQUIRE(v == 255 || v <= r->cap);
    set(0x80e4 + side, v ? v : 255);
  }
  if (r->offset)
    set(a + r->offset, r->model);
  set(a, r->tag);
  return 1;
}
static int start(u32 check) {
  count = step = problems = 0;
  audit = check;
  id = sim_read(50);
  bands = (sim_read(48) >> 8) & 255;
  two = bands != 12;
  shared = two || id == 11;
  fixed = id == 9 || id == 11 || id == 24 || id == 26 || id == 27;
  also = !!(sim_read(48) & 255);
  REQUIRE(id < PROFILE_COUNT && bands >= 10 && bands <= 12);
  if (check) {

    u32 f = ee_read(0x80dc);
    if (id != 11 && f != 255 && f != 1 && f != 2)
      problems |= 64;
  }
  REQUIRE(cat_target(0) && cat_target(1));
  u32 mask = Q[0], bits = Q[1], fan = Q[6];
  REQUIRE(!(mask & ~(two || id == 11 ? 14u : 46u)) && !(bits & ~mask));
  if (fan != NONE) {
    REQUIRE(id != 11 && (fan == 1 || fan == 2));
    if (!two) {
      REQUIRE(!(mask & 32) || !!(bits & 32) == (fan == 2));
      mask |= 32;
      if (fan == 2)
        bits |= 32;
    }
    set(0x80dc, fan);
  }
  if (mask)
    set(1, (ee_read(1) & ~mask) | bits);
  if (Q[2] != NONE) {
    REQUIRE(!two && Q[2] < 2);
    set(44, Q[2]);
  }
  if (!two && ee_read(44) > 1)
    problems |= 64;
  u32 addr[3] = {0x80db, 0x7fff, 0x8000};
  for (u32 k = 0; k < 3; k++) {
    u32 v = Q[3 + k], limit = k ? 15 : 7;
    if (v != NONE) {
      REQUIRE(v <= limit);
      set(addr[k], v);
    }
    u32 old = ee_read(addr[k]);
    if (old != 255 && old > limit)
      problems |= 64;
  }
  return 1;
}
/* Return 3 while busy. No EEPROM writes during validation or audit. */
u32 dependencies(u32 op) {
  if (op != 10)
    return start(op == 9) ? 3 : 2;
  if (step < 2) {
    u32 g = step++;
    if (!shared || !g)
      if (!group(g))
        return 2;
    return 3;
  }
  if (step < 2 + 2 * bands) {
    for (u32 j = 0; j < 4 && step < 2 + 2 * bands; j++, step++)
      if (!row(step - 2))
        return 2;
    return 3;
  }
  if (count > 80) return 2;
  sim_out(54, problems);
  if (audit) {
    sim_out(56, problems);
    return 1;
  }
#if AUTONOMOUS
  extern int queue_settings(const struct edit *,u32);
  return queue_settings(pending,count);
#else
  for (u32 j = 0; j < 6 && step - 2 - 2 * bands < count; j++, step++) {
    struct edit e = pending[step - 2 - 2 * bands];
    if (!change(e.addr, 255, e.value))
      return 2;
  }
  return step - 2 - 2 * bands < count ? 3 : 1;
#endif
}
