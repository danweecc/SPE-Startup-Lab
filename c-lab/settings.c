/* Private simulator commands. No address or arbitrary byte-write command. */
#include "profile.h"
#define REG(x) (*(volatile u32 *)(0xbf800000u + (x)))

u32 dependencies(u32 op);
#if !AUTONOMOUS
int change(u32 addr, u32 mask, u32 bits) {
  u32 old = ee_read(addr);
  u32 value = (old & ~mask) | (bits & mask);
  if (old == value)
    return 1;
  REG(0x5208) = 1;
  REG(0x5250) = 0xa0 | ((addr >> 14) & 14);
  REG(0x5250) = (addr >> 8) & 127;
  REG(0x5250) = addr & 255;
  REG(0x5250) = value;
  REG(0x5208) = 4;
  return ee_read(addr) == value;
}

#endif
static int serial(u32 side) {
  u32 idx = lookup(side);
  if (idx >= profile->count)
    return 0;
  const struct radio *r = profile->radio + idx;
  if (!r->baud && !r->offset && sim_read(61) && (r->tag == 0 || r->tag == 7)) {
    sim_out(39 + side, (r->tag << 8) | 255);
    return 1;
  }
  if (!r->baud && !(r->offset == 1 && r->model == 14))
    return 0;
  u32 base = 0x8029 + 27 * side, rate = r->baud ? ee_read(base + r->baud) : 0;
  if (rate > 7)
    return 0;
  u32 arg = r->offset ? r->model : r->cap ? ee_read(0x80e4 + side) : 255;
  sim_out(39 + side, (rate << 16) | (r->tag << 8) | arg);
  return 1;
}
static u32 operation;
void settings_tick(void) {
  u32 op = sim_read(42);
  if (!profile) {
    configure();
    if (!profile)
      return;
    if (!op) {
      empty_target();
      op = 12;
    }
  }
  if (!op)
    return;
#if AUTONOMOUS
  if (op==15) return; /* Inhibit configuration traffic through journal completion. */
#endif
  // A disconnected preview guest receives a sorted list of field/value pairs.
  if (op == 13 || op == 14) {
    static u32 next;
    volatile u8 *items = (volatile u8 *)0xa0004100;
    if (op == 13) {
      sim_out(38, 0);
      empty_target();
      next = 0;
    }
    u32 k = 1 + 2 * next;
    if (status.fault || !items[0] || items[0] > sim_read(55) ||
        (next && items[k] <= items[k - 2]) ||
        !save_field(items[k], items[k + 1])) {
      sim_out(49, 2);
      sim_out(42, 0);
      return;
    }
    sim_out(42, ++next == items[0] ? 8 : 14);
    return;
  }
  if (op != 10)
    operation = op;
  u32 result = 2;
  if (!status.fault && !status.permit) {
    if (op == 5 && sim_read(43) < 2)
      result = serial(sim_read(43)) ? 1 : 2;
    else if (op == 8 || op == 9 || op == 10 || op == 11 || op == 12) {
      if (op == 11)
        sim_out(38, 0);
      if (!sim_read(38))
        result = dependencies(op == 11 ? 8 : op == 12 ? 9 : op);
    }
  }
  if (result == 1 && (operation == 9 || operation == 12)) {
    init_fields();
    if (operation == 12)
      sim_out(38, !sim_read(56) && serial(0) && serial(1));
  }
#if AUTONOMOUS
  if (operation==11 && result==4) {
    sim_out(58,3);
    sim_out(42,15);
    return;
  }
#endif
  if (operation == 11 && result != 3) {
#if AUTONOMOUS
    if (result==2) sim_out(117,1);
#endif
    sim_out(58, result);
    if (result == 1) {
      configure();
      empty_target();
      sim_out(42, 12);
      return;
    }
  }
  sim_out(49, result);
  sim_out(42, result == 3 ? 10 : 0);
}
