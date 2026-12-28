/* Private test application. The linker reserves a description in program
 * flash. The loader selects the profile before executing either entry point.
 * This is not a recovered manufacturer's identity record. */
#pragma once
#include "lab.h"
#if STRICT_PEER
struct identity_record {
  u32 magic, id, cat_offset, family, session;
};
static const volatile struct identity_record identity
    __attribute__((section(".identity"), used)) = {0, 0, 0, 0};
#define PEER_ID identity.id
#define CAT_OFFSET identity.cat_offset
#else
#define PEER_ID sim_read(50)
#define CAT_OFFSET sim_read(48)
#endif
static u32 radio_modes[2], routes, route_time, have_routes;
#if STRICT_PEER
static u32 target_voltage(u32 level) {
  static const u32 targets[][3] = {{300, 350, 480},
                                   {360, 441, 503},
                                   {320, 380, 480},
                                   {320, 380, 480},
                                   {320, 380, 480}};
  return (identity.family >= 1 && identity.family <= 5 && level && level <= 3)
             ? targets[identity.family - 1][level - 1]
             : 0;
}
#endif
