/* Fixture units only. Not physical protection limits. */
#pragma once
#include "lab.h"
#include "atu_detector.h"
/* Only CPU1 owns the two active-low RF comparator inputs. */
#if ROLE == 2
#include "peer_profile.h"
#include "rail_guard.h"
#include "peer_board.h"
static u32 peer_protection(void) {
  u32 a = pins(0);
  /* Bit zero is the independent legacy lab interlock, not a PCB net. */
  if (!(a & 1))
    return PROTECT;
  /* Explicit virtual wiring and rail expected. Never infer the harness
     from a package name. Keep a separate injected supply failure. */
  u32 watch = STRICT_PEER ? 0 : sim_read(959);
  if (watch & ~3u)
    return INVALID;
  if (watch & 2u)
    return POWER;
  if (watch & 1u) {
    if (sim_read(51) != 1)
      return INVALID;
    if (a & 0x4000)
      return POWER;
  }
  return 0;
}
#endif
#if ROLE == 1
#define PEER_ID sim_read(50)
#endif
#if AUTONOMOUS && ROLE == 1
/* Experimental secondary check for a cycling PA whose two averaged
 * forward channels stay below the normal bridge floor. Only count
 * independent milliseconds of agreement during driven TX. */
static u32 weak_bridge_trip(u32 f) {
  static u32 first, last, hits;
  if (sim_read(110)!=3 || !sim_read(37) || sim_read(109) || !adc(4)) {
    hits=0;
    return 0;
  }
  u32 now=status.ms;
  if (hits && now-first>=8) hits=0;
  if (hits && now==last) return 0;
  if (f<12 || f>=26) return 0;
  u32 pa=adc(0);
  if (pa<12 || pa>=26 || 5*adc(1)<2*pa || 5*adc(3)<2*f) return 0;
  if (!hits) first=now;
  last=now;
  return ++hits>=4;
}
#endif

static u32 supervisor(void) {
  static const u8 trip[] = {90,  77,  77,  107, 79,  79, 77, 77, 77, 79,
                            79,  79,  107, 107, 107, 90, 77, 77, 77, 77,
                            107, 107, 90,  90,  77,  79, 79, 79, 77, 107,
                            107, 107, 107, 107, 77,  77, 77};
  u32 id = PEER_ID, f = adc(2), faults = 0;
  if (id >= sizeof trip)
    return INVALID;
#if ROLE == 2
  faults |= peer_protection() | rail_service();
  /* In the board probe AN5 is an auxiliary voltage on 2K. The legacy
     shared fixture below uses synthetic thermal and power channels. */
  if (peer_board()) return faults | board_supervise(id);
  if (board_fixture())
    return faults;
#else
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
#endif
  if (adc(5) >= 3u * trip[id])
    faults |= HOT;
  if (sim_read(61)) {
    if ((!sim_read(968) && adc(6) < 280) || adc(6) > 550 || over_current())
      faults |= POWER;
#if AUTONOMOUS && ROLE == 1
    /* AN4 measures input drive. PA reverse is AN1. */
    /* Only a bounded, inhibited bench pulse may test mismatched networks.
     * Keep the independent comparators, drive and both bridge limits live. */
    extern int probe_draining(void);
    u32 tail=sim_read(109) && probe_draining();
    u32 probe = sim_read(109) && (sim_read(1020) || tail) && sim_read(1008) &&
                sim_read(988)==3 && !sim_read(37) && !adc(4) &&
                adc(0)<=122 && f<=122 && (tail || (adc(0)>=100 && f>=100));
    if (weak_bridge_trip(f)) faults |= BRIDGE_SWR;
    if (probe ? ((f>=26 && antenna_code(id,sim_read(91),0,f,adc(3),adc(0))>=350) ||
                 (adc(0)>=26 && 10*adc(1)>=9*adc(0)))
              : ((f >= 26 && 3 * adc(3) > f) ||
                 (adc(0) >= 26 && 3 * adc(1) > adc(0))))
#else
    if (f >= 26 && (3 * adc(3) > f || 3 * adc(4) > f))
#endif
      faults |= BRIDGE_SWR;
    if (sim_read(62) > 100)
      faults |= HARD_PROTECT;
  }
  return faults;
}
