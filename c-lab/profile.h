#pragma once
#include "lab.h"
struct radio {
  u8 tag, offset, model, baud, cap;
  const char *name;
};
struct window {
  u32 lo, hi, hold_lo, hold_hi, selector;
};
/* SET fields only. ATU physical addresses remain 32-bit. */
struct edit { unsigned short addr; u8 value; };
struct profile {
  u32 layout, model, count;
  const struct radio *radio;
  u32 windows;
  const struct window *window;
};
#define PROFILE_COUNT 37
extern const struct profile profiles[PROFILE_COUNT];
extern const struct profile *profile;
#ifdef HOST_SETTINGS_TEST
extern volatile u8 test_target[136];
#define TARGET test_target
#else
#define TARGET ((volatile u8 *)0xa0004000u)
#endif
u32 lookup(u32 side);
u32 dependencies(u32 op);
int change(u32 addr, u32 mask, u32 bits);
void empty_target(void);
void configure(void);
void init_fields(void);
int save_field(u32 index, u32 choice);
int eligible_antenna(u32 bank, u32 port);
void instruments(void);
u8 reading(u32 i, u8 fallback);
