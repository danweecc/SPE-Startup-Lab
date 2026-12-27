/* Fixture units only. Not physical protection limits. */
#pragma once
#include "lab.h"
static u32 supervisor(void) {
  static const u8 trip[] = {90,  77,  77,  107, 79,  79, 77, 77, 77, 79,
                            79,  79,  107, 107, 107, 90, 77, 77, 77, 77,
                            107, 107, 90,  90,  77,  79, 79, 79, 77, 107,
                            107, 107, 107, 107, 77,  77, 77};
  u32 id = sim_read(50), f = adc(2), faults = 0;
  if (id >= sizeof trip)
    return INVALID;
  u32 trips = (~pins(0) >> 14) & 3;
#if WATCH && ROLE == 1
  if (sim_read(63)) {
    // Single idle assertions inhibit routing. During RF, PTT or a search,
    // retain the cause independently of later recovery of the physical pin.
    if (trips && (trips == 3 || f || sim_read(37) || sim_read(109))) {
      sim_out(115, sim_read(115) | trips);
      faults |= PROTECT;
    }
  } else
#endif
      if (trips)
    faults |= PROTECT;
  if (adc(5) >= 3u * trip[id])
    faults |= HOT;
  if (sim_read(61)) {
    if (adc(6) < 280 || adc(6) > 550 || adc(7) >= 600)
      faults |= POWER;
    if (f >= 26 && (3 * adc(3) > f || 3 * adc(4) > f))
      faults |= PROTECT;
    if (sim_read(62) > 100)
      faults |= PROTECT;
  }
  return faults;
}
