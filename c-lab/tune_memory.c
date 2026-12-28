/* Virtual EEPROM only. Configuration is latched at entry, never a host address.
 */
#include "lab.h"
#if WATCH
/* Private tuning mailbox is disjoint from the CAT and settings words. */
#define sim_read(n) sim_read(64 + (n))
#define sim_out(n, v) sim_out(64 + (n), v)
extern u32 tune_filter(void);
#else
#define tune_filter() 0u
#endif
struct span {
  unsigned short low, high, left, right, slot;
};
struct table {
  const struct span *rows;
  u32 n;
};
struct guard {
  u8 id, identity;
  unsigned short limit;
};
#include "build/tune.inc"
static u32 cfg[6], address, limit;

int recognized_identity(u32 id, u32 value) {
  for (u32 i = 0; i < sizeof limits / sizeof *limits; i++)
    if (limits[i].id == id && limits[i].identity == value)
      return 1;
  return 0;
}

int memory_open(u32 f) {
  for (int i = 0; i < 6; i++)
    cfg[i] = sim_read(26 + i);
  u32 id = cfg[0], ant = cfg[3], bank = cfg[2], prior = cfg[4];
  if (id >= sizeof sets / sizeof *sets || bank > 1 || ant < 1 || ant > 6 ||
      cfg[5] > 1)
    return 0;
  limit = 0;
  for (u32 i = 0; i < sizeof limits / sizeof *limits; i++)
    if (limits[i].id == id && limits[i].identity == cfg[1])
      limit = limits[i].limit;
  if (!limit)
    return 0;
  int slot = -1, held = -1;
  struct table t = sets[id];
  for (u32 i = 0; i < t.n; i++) {
    const struct span *p = &t.rows[i];
    /* Shared endpoints in the 2011 table belong to the first match. */
    if (slot < 0 && f >= p->low && f <= p->high)
      slot = p->slot;
    /* Previous selector plus one, from the same route. Never hold across a gap.
     */
    if (prior == 1u + p->slot && p->left <= p->low && p->high <= p->right &&
        f >= p->left && f <= p->right)
      held = p->slot;
  }
  if (slot < 0)
    return 0;
  if (held >= 0)
    slot = held;
  address = 0x10000 + bank * 0x8000 +
            (slot < 256 ? ant * 1024 + slot * 3
                        : 0x2000 + ant * 2048 + (slot - 256) * 3);
  sim_out(36, address);
  sim_out(37, slot);
  sim_out(38, limit);
  return limit;
}
int memory_valid(void) {
  for (int i = 0; i < 6; i++)
    if (cfg[i] != sim_read(26 + i))
      return 0;
  return sim_read(V_TUNE) == 4;
}
int memory_recall(int *l, int *c, int *side) {
#if AUTONOMOUS
  if (!ee_ready(address,3)) return -1;
#endif
  u32 a = ee_read(address), b = ee_read(address + 1), d = ee_read(address + 2);
  if (a > 127 || b > 255 || (d & ~0x43u))
    return 0;
  *l = a;
  *c = b + 256 * (d & 3);
  *side = d >> 6;
  return 1;
}
int memory_save(const int *bytes) {
  if (!address || !memory_valid() || cfg[5])
    return 0;
#if AUTONOMOUS
  extern int queue_match(u32,u32,u32,u32,const int *);
  return queue_match(address,cfg[2],cfg[3],sim_read(37),bytes);
#else
  for (int i = 0; i < 3; i++) {
    if (ee_read(address + i) != (u32)bytes[i])
      atu_write(address + i, bytes[i]);
    if (ee_read(address + i) != (u32)bytes[i])
      return 0;
  }
  return 1;
#endif
}
