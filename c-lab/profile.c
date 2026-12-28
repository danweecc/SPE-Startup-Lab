#include "profile.h"
#include "build/profiles.inc"
const struct profile *profile;
u32 lookup(u32 s) {
  u32 a = 0x8029 + 27 * s, t = ee_read(a);
  u32 offset=0, model=0;
  for (u32 k = 0; k < profile->count; k++) {
    const struct radio *r = profile->radio + k;
    if (r->tag != t) continue;
    /* Models of the same make normally share a single EEPROM selector. */
    if (r->offset && offset != r->offset) {
      offset=r->offset;
      model=ee_read(a+offset);
    }
    if (!r->offset || model==r->model)
      return k;
  }
  return 255;
}
void empty_target(void) {
  for (u32 i = 2; i < 136; i++)
    TARGET[i] = 255;
  TARGET[0] = TARGET[1] = 0;
}
void configure(void) {
  u32 id = sim_read(50);
  if (id >= PROFILE_COUNT) {
    status.fault |= INVALID;
    return;
  }
  profile = profiles + id;
  extern void buzzer_config(u32 enabled);
  buzzer_config(ee_read(1) & 2);
  sim_out(48, profile->layout);
  sim_out(51, profile->model);
  u32 two = ((profile->layout >> 8) & 255) != 12;
  sim_out(52, !two && ee_read(44) == 1);
  sim_out(53, (id == 4 || id == 5 || id == 10) &&
                  ee_read(id == 5 ? 0xb1 : 0xae) == 1);
  if (sim_read(53))
    sim_out(41, 0);
}
