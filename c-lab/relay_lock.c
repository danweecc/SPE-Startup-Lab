#include "relay_lock.h"
enum { ANT, FILTER_BANK, L_BANK, C_BANK, SIDE, GROUPS };
static u32 pending, until[GROUPS], quiet_since;
static u8 shadow[6], known[6];
static void hold(u32 group) {
  pending |= 1u << group;
  until[group] = status.ms + 12;
}
void relay_command(u32 dev, u32 reg, u8 value) {
  if (dev < 32 || dev > 34 || reg < 18 || reg > 19) return;
  u32 i = (dev - 32) * 2 + reg - 18;
  u32 diff = known[i] ? shadow[i] ^ value : 255;
  known[i] = 1;
  shadow[i] = value;
  if (!diff) return;
  if (!i || (i == 1 && (diff & 3))) hold(C_BANK);
  if (i == 1 && (diff & 252)) hold(ANT);
  if (i == 2) hold(L_BANK);
  if (i == 3 && (diff & 3)) hold(SIDE);
  if (i >= 4 || (i == 3 && (diff & 252))) hold(FILTER_BANK);
  quiet_since = status.ms;
  sim_out(992, 0);
  sim_out(180, pending);
}
u32 relay_pending(void) {
  if (!pending) return 0;
  u32 now = status.ms;
  if (sim_read(96) || sim_read(151) || adc(2) || (sim_read(1016) & 65535))
    quiet_since = now;
  if (now - quiet_since >= 5) {
    for (u32 i = 0; i < GROUPS; ++i)
      if ((pending & (1u << i)) && (int)(now - until[i]) >= 0)
        pending &= ~(1u << i);
  }
  sim_out(180, pending);
  return pending;
}
