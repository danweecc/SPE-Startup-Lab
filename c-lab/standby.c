/* Logical standby fixture. The expander bit layout and delays are for the
 * simulator only. This module has no path to transmit or change stored ATU. */
#include "profile.h"
#include "relay_lock.h"
void *memcpy(void *dst, const void *src, __SIZE_TYPE__ n) {
  for (u32 i = 0; i < n; i++)
    ((u8 *)dst)[i] = ((const u8 *)src)[i];
  return dst;
}
static const u32 low[] = {1780,  3400,  6900,  10000, 13900, 17900,
                          20900, 24700, 27500, 49500, 5000};
static const u32 high[] = {2100,  4100,  7400,  10200, 14500, 18300,
                           21600, 25100, 30000, 54000, 5500};
static u32 lower_limit(u32 j) {
  /* Only the AUTO 1K Taurus profile has measured selectors down to 26.3 MHz. */
  return AUTONOMOUS && j==8 && sim_read(50)==25 ? 26300 : low[j];
}
#if AUTONOMOUS
u32 monitor_band(u32 khz,u32 previous) {
  for (u32 j=0;j<11;j++)
    if (khz>=lower_limit(j) && khz<=high[j]) return j;
  return previous;
}
int same_counter_band(u32 a, u32 b) {
  for (u32 j=0; j<11; ++j)
    if (a>=lower_limit(j) && a<=high[j])
      return b>=lower_limit(j) && b<=high[j];
  return 0;
}
#endif
static const u8 code[] = {0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 2};
static const struct window *held;
#if AUTONOMOUS
extern u32 resume_word(u32);
static u32 borrowed __attribute__((section(".park")));
int borrowed_match(void) { return borrowed!=0; }
void clear_borrowed(void) { borrowed=0; }
#endif
static u32 held_route, last_cat;
static u32 selected_bypass;
static u32 filter, override, pending, port, valid;
static u32 antenna_bits(void) {
  /* Observed raw mask in verify_relay.py. Zero selects ANT1. */
  return port <= 1 ? 0 : 4u | (2u << port);
}
void standby_antenna(void) {
  if (valid && status.state == READY && !adc(2) && !sim_read(37) &&
      !sim_read(V_TUNE))
    pending = 1;
}

#if AUTONOMOUS
/* Observed settled outputs in filter-direct.csv, indexed by frequency window. */
static const u8 filters[] = {6,5,4,3,2,2,1,1,1,0,4};
#else
static const u8 filters[] = {7, 6, 4, 3, 2, 2, 1, 1, 1, 5, 4};
#endif
u32 tune_ant(void) { return antenna_bits(); }
u32 tune_filter(void) {
  return ((profile->layout >> 8) & 255) == 12 ? 0 : filter << 2;
}
static void set_filter(u32 idx) {
  if (((profile->layout >> 8) & 255) == 12)
#if AUTONOMOUS
  {
    expander(34, 18, idx & 255);
    expander(34, 19, idx >> 8);
  }
#else
    expander(34, 18, idx ? 1u << ((idx + 3) & 7) : 0);
#endif
  else
    expander(33, 19, idx << 2);
}
static u32 key, deadline, band, ind, cap, position, bypass, blocked;
#if AUTONOMOUS
/* Foreground-owned intent. Never a release token. phase is published last.
 * Keep a lost counter target only for diagnosis until cancellation/deadline.
 * The live selection must be recomputed before any further output. */
enum plan_state { PLAN_NONE, PLAN_WAIT, PLAN_LOST, PLAN_MOVING, PLAN_SETTLED, PLAN_SEARCH };
u32 route_scope(void);
static volatile struct route_plan {
  u32 generation, phase, created, frequency, context, route_key;
  u32 selector, band, filter, antenna, l, c, placement, bank, level;
} plan;

/* Read GPIO, independently of the command shadow. This tests expander
 * outputs only. No contact feedback is available. K_OUT is sequenced
 * separately, so only compare the inductor bits on 0x21 port A. */
extern int expander_read(u32, u32);
u32 route_readback(void) {
  u32 small=((profile->layout>>8)&255)==12;
  u32 wanted_b=plan.placement | (small ? 0 : plan.filter<<2);
  u32 ant=plan.antenna<=1 ? 0 : 4u|(2u<<plan.antenna);
  if ((plan.phase==PLAN_MOVING || plan.phase==PLAN_SETTLED) &&
      plan.level==sim_read(118) && plan.bank==route_scope() &&
      (u32)expander_read(32,18)==(plan.c&255) &&
      (u32)expander_read(32,19)==(ant|(plan.c>>8)) &&
      (u32)(expander_read(33,18)&127)==plan.l &&
      (u32)expander_read(33,19)==wanted_b &&
      (!small || ((u32)expander_read(34,18)==(plan.filter&255) &&
                  (u32)expander_read(34,19)==(plan.filter>>8))))
    return 1;
  gpio(5,2,1);
  plan.phase=PLAN_NONE;
  status.fault|=BUS;
  status.state=FAULT;
  sim_out(992,0);
  return 0;
}
static void stage_plan(u32 f) {
  plan.phase=PLAN_NONE;
  if (!valid || !held || !key) return;
  ++plan.generation;
  plan.created=status.ms;
  plan.frequency=f;
  plan.context=held_route;
  plan.route_key=key;
  plan.selector=held->selector;
  plan.band=band;
  plan.filter=filter;
  plan.antenna=port;
  plan.l=ind;
  plan.c=cap;
  plan.placement=bypass ? 1 : position ? 1 : 2;
  plan.bank=route_scope();
  plan.level=sim_read(118);
  plan.phase=PLAN_WAIT;
}
static int matches_plan(void) {
  return (plan.phase==PLAN_WAIT || plan.phase==PLAN_MOVING) &&
      held && key && valid && plan.context==held_route &&
      plan.level==sim_read(118) && plan.bank==route_scope() && plan.route_key==key &&
      plan.selector==held->selector && plan.band==band &&
      plan.filter==filter && plan.antenna==port && plan.l==ind &&
      plan.c==cap && plan.placement==(bypass ? 1u : position ? 1u : 2u);
}

/* Power-only transactions keep the settled coils in place. A manual
 * adjustment or an automatic search owns the tuner until it exits. */
static u32 wanted_level;
/* Volatile panel state. A recalled level must pass the same quiet and
 * settled-route checks as a new PWR request. Never recall on PTT. */
static u8 panel_level[2], descending[2];
void panel_levels(u32 initial) {
  panel_level[0]=panel_level[1]=initial;
  descending[0]=descending[1]=0;
}
void request_level(u32 level) {
  if (!sim_read(116) && plan.phase!=PLAN_SEARCH) wanted_level=level+1;
}
void recall_level(u32 input) {
  wanted_level=0;
  if (panel_level[input]!=sim_read(118)) request_level(panel_level[input]);
}
void drop_level(void) { wanted_level=0; }
u32 next_level(void) {
  u32 level=wanted_level ? wanted_level-1 : sim_read(118);
  if (sim_read(50)==25) return !level;
  if (level!=1) return 1;
  return descending[sim_read(41)&1] ? 0 : 2;
}
u32 commit_level(u32 quiet) {
  if (!wanted_level) return 0;
  extern u32 switching_quiet(void);
  if (!switching_quiet()) return 1;
  if (!quiet || pending || plan.phase!=PLAN_SETTLED ||
      status.state!=READY || !valid || sim_read(116) || status.fault ||
      relay_feedback() || sim_read(37) || sim_read(151) ||
      (pins(0)&0xc000)!=0xc000 || !route_readback()) return 1;
  u32 next=wanted_level-1;
  wanted_level=0;
  if (next==sim_read(118)) return 0;
  sim_out(992,0);
  gpio(5,2,1);
  u32 input=sim_read(41)&1;
  if (next!=panel_level[input]) descending[input]=next<sim_read(118);
  panel_level[input]=next;
  sim_out(118,next);
  stage_plan(sim_read(108));
  status.state=SETTLE;
  deadline=status.ms+4;
  return 1;
}
u32 take_search(void) {
  if (wanted_level || pending || plan.phase!=PLAN_SETTLED || !route_readback())
    return 0;
  plan.phase=PLAN_SEARCH;
  return 1;
}
u32 finish_unchanged_search(void) {
  plan.phase=PLAN_SETTLED;
  return route_readback();
}
u32 search_owned(void) {
  return plan.phase==PLAN_SEARCH && plan.level==sim_read(118) &&
         plan.bank==route_scope() && plan.context==held_route && valid &&
         plan.route_key==key && held && plan.selector==held->selector;
}
#endif
void invalidate_route(void) {
#if AUTONOMOUS
  plan.phase=PLAN_NONE;
#endif
  key = valid = 0;
  if (sim_read(63))
    sim_out(116, 0);
  sim_out(60, 0);
}
/* Save only the live, settled manual route. */
int memory_open(u32 f);
int memory_save(const int *data);
int manual_save(u32 f) {
#if AUTONOMOUS
  if (borrowed) return 0;
#endif
  if (!valid || !held || !sim_read(57) || relay_feedback() || selected_bypass ||
      status.state != READY || !sim_read(116) || status.fault || !f ||
      status.antenna != port || !(ind | cap))
    return 0;
  int bytes[3] = {(int)ind, (int)(cap & 255),
                  (int)((cap >> 8) | ((bypass || position) ? 64 : 0))};
  int limit = memory_open(f);
  if (!limit || sim_read(101) != held->selector)
    return 0;
  u32 forward = adc(2), reverse = adc(4);
  if (forward && (reverse >= forward || (forward + reverse) * 100 >=
                                            (limit + 2) * (forward - reverse)))
    return 0;
  return memory_save(bytes);
}
void trim(u32 k) {
  if (!valid || status.state != READY)
    return;
  if (k == 5 && ind)
    ind--;
  if (k == 6 && ind < 127)
    ind++;
  if (k == 7 && cap)
    cap--;
  if (k == 8 && cap < 1023)
    cap++;
  bypass = !(ind || cap);
#if AUTONOMOUS
  stage_plan(sim_read(108));
#endif
  sim_out(116, 1);
  status.state = GUARD;
  deadline = status.ms + 4;
}
static u32 watts, swr1, swr2, volts, amps, temp, khz;
u32 routed_frequency(void) { return khz; }

/* Diagnostic only. Never widen the accepted band or change relay selection.
 * 0 incomplete, 1 within tolerance, 2 frequency mismatch, 3 different
 * bands, 4 outside the model's supported bands. */
static u32 compare_sources(u32 cat, u32 measured, u32 bands) {
  if (!cat || !measured)
    return 0;
  u32 a = 11, b = 11;
  for (u32 j = 0; j < 11 && j < bands; j++) {
    if (cat >= lower_limit(j) && cat <= high[j])
      a = j;
    if (measured >= lower_limit(j) && measured <= high[j])
      b = j;
  }
  if (a == 11 || b == 11)
    return 4;
  if (a != b)
    return 3;
  u32 tolerance = sim_read(255);
  if (tolerance > 10)
    tolerance = 0;
  return (cat > measured ? cat - measured : measured - cat) <= tolerance ? 1
                                                                         : 2;
}
u32 route_scope(void) {
  return ((profile->layout >> 8) & 255) == 12 ? sim_read(52) : sim_read(41) & 1;
}
u32 active_slot(void) { return held ? held->selector + 1 : 0; }
#if AUTONOMOUS
int probe_window(u32 slot, u32 start, u32 measured) {
  return held && slot && slot==active_slot() && same_counter_band(start, measured)
      && start>=held->hold_lo && start<=held->hold_hi
      && measured>=held->hold_lo && measured<=held->hold_hi;
}
#endif
#if AUTONOMOUS
extern u32 display_swr(u32 ant);
#define PROBE_ATU() display_swr(0)
#define PROBE_ANT(f) display_swr(1)
#else
#define PROBE_ATU() swr(adc(0), adc(1))
#define PROBE_ANT(f) swr(f, (sim_read(105) * 111 + 50) / 100)
static u32 swr(u32 f, u32 r) {
  if (!f)
    return 0;
  if (r >= f)
    return 9999;
  u32 x = (f + r) * 100 / (f - r);
  return x > 9999 ? 9999 : x;
}
#endif
static u8 digit(u32 x, u32 k) {
  while (k--)
    x /= 10;
  return '0' + x % 10;
}
#include "state.h"
void capture_state(void) {
  u32 *v = state_now.value;
  v[FREQ] = khz * 1000;
  v[MODEL] = sim_read(51);
  v[FAULTS] = status.fault;
  v[REVISION] = sim_read(132);
  v[WATTS] = watts;
  v[SWR_ATU] = swr1;
  v[SWR_ANT] = swr2;
  if (sim_read(109) && sim_read(106)) {
    u32 f = sim_read(104);
    v[WATTS] = (f * f + 1250) / 2500;
    v[SWR_ATU] = PROBE_ATU();
    v[SWR_ANT] = PROBE_ANT(f);
  }
  v[VOLTS] = volts;
  v[AMPS] = amps;
  v[TEMP] = temp;
  v[CAP] = status.c;
  v[MODE] = sim_read(110);
  v[BAND] = status.band;
  v[ANT] = status.antenna;
  v[INPUT] = 1 + (sim_read(41) & 1);
  v[BANK] = sim_read(52);
  v[POWER_IDX] = sim_read(118) % 3;
  v[ATU] = valid && !selected_bypass;
  v[TRIP_BITS] = sim_read(115);
  v[IND] = status.l;
  v[MUTE] = sim_read(130);
  v[PROFILE_ID] = sim_read(50);
  state_now.ms = status.ms;
  state_now.valid =
      ((1u << FIELD_COUNT) - 1) & ~(v[FREQ] ? 0u : 1u) & ~(v[WATTS] ? 0u : 96u);
}
u8 reading(u32 i, u8 fallback) {
  /* Sample once per STATUS frame. Tuning has a separate virtual bridge. */
  static u32 tuning, tuned_swr, load_swr, carrier_w;
  if (i == 0) {
    tuning = sim_read(63) && sim_read(109) && sim_read(106);
    if (tuning) {
      u32 f = sim_read(104);
      carrier_w = (f * f + 1250) / 2500;
      tuned_swr = PROBE_ATU();
      load_swr = PROBE_ANT(f);
    }
  }
  if (tuning && carrier_w && i == 7)
    return 'T';
  if (i == 13 || i == 14)
    return status.band ? digit(status.band - 1, 14 - i) : '-';
  if (i == 16)
    return digit(status.antenna, 0);
  if (i == 17)
    return valid && !(sim_read(63) ? selected_bypass : bypass) ? 'a' : 'b';
  if (i >= 24 && i <= 27)
    return digit(tuning ? carrier_w : watts, 27 - i);
  if (i >= 29 && i <= 39 && i != 34) {
    u32 j = i >= 35 ? i - 35 : i - 29;
    u32 value =
        tuning ? (i >= 35 ? load_swr : tuned_swr) : (i >= 35 ? swr2 : swr1);
    return j == 2 ? '.' : digit(value, j < 2 ? 3 - j : 4 - j);
  }
  if (i >= 41 && i <= 49 && i != 45) {
    u32 j = i >= 46 ? i - 46 : i - 41;
    return j == 2 ? '.' : digit(i >= 46 ? amps : volts, j < 2 ? 2 - j : 0);
  }
  if (i >= 51 && i <= 53)
    return digit(temp, 53 - i);
  return fallback;
}
static void put(char *p, u32 n, u32 width) {
  while (width) {
    *p++ = digit(n, --width);
  }
}
void live_display(void) {
  char a[] = "IN1 000000 kHz  ANT0";
  char b[] = "0000 W  00.00 SWR  00 C";
  char c[] = "L000 C0000  00.0V 00.0A";
  capture_state();
  const u32 *v = state_now.value;
  a[2] += v[INPUT] - 1;
  put(a + 4, v[FREQ] / 1000, 6);
  a[19] += v[ANT];
  put(b, v[WATTS], 4);
  put(b + 8, v[SWR_ATU] / 100, 2);
  put(b + 11, v[SWR_ATU], 2);
  put(b + 19, v[TEMP], 2);
  put(c + 1, v[IND], 3);
  put(c + 6, v[CAP], 4);
  put(c + 12, v[VOLTS] / 10, 2);
  put(c + 15, v[VOLTS], 1);
  put(c + 18, v[AMPS] / 10, 2);
  put(c + 21, v[AMPS], 1);
  lcd(0, a);
  lcd(1, sim_read(56)            ? "CHECK SETTINGS"
         : blocked               ? "RF/PTT - HOLD"
         : !valid                ? "NO VALID ROUTE"
         : status.state == READY ? "STANDBY / PA INHIBITED"
                                 : "SWITCHING / PA OFF");
  lcd(2, b);
  lcd(4, c);
}
static void route(u32 idx, u32 side) {
#if AUTONOMOUS
  borrowed=0;
#endif
  u32 bands = profile->layout >> 8 & 255;
  u32 bank = bands == 12 ? sim_read(52) : side;
  u32 a = (bands == 10 ? 0x8001 : 0x8100) + 2 * (bank * bands + idx);
  u32 word = ee_read(a) + 256 * ee_read(a + 1);
  u32 slot = (word >> 12) & 3, ant = (word >> (slot * 4)) & 15;
  u32 count = bands == 12 ? 2 : 3;
  if (override)
    slot = override - 1;
  if (pending == 1 && slot < count) {
    for (u32 n = 1; n < count; n++) {
      u32 test = (slot + n) % count, candidate = (word >> (test * 4)) & 7;
      if (eligible_antenna(bank, candidate)) {
        slot = test;
        override = slot + 1;
        if (sim_read(63) && sim_read(57) && !sim_read(42) && !blocked &&
            !status.fault) {
          empty_target();
          TARGET[37 + 4 * (bank * bands + idx)] = slot;
          sim_out(42, 11);
          override = 0;
          return;
        }
        break;
      }
    }
  }
  pending = 0;
  ant = (word >> (slot * 4)) & 15;
  filter = filters[idx];
#if AUTONOMOUS
  if (bands==12) filter=idx==10 ? 0x8080u : 512u>>idx;
#endif
  port = ant & 7;
  band = code[idx] + 1;
  selected_bypass = bypass = !!(ant & 8);
  ind = cap = position = 0;
  if (!eligible_antenna(bank, port) || slot >= count) {
    valid = 0;
    return;
  }
#if AUTONOMOUS
  extern u32 antenna_mode(u32);
  u32 mode=antenna_mode(bank), other=0;
  if (mode==2) {
    /* SO2R must use the other radio's actual band and selected slot. */
    u32 other_bank=bands==12 ? bank : 1-side;
    u32 f=sim_read(36-side);
    for (u32 j=0;j<11 && j<bands;j++) {
      if (f<lower_limit(j) || f>high[j]) continue;
      u32 b=(bands==10 ? 0x8001 : 0x8100)+2*(other_bank*bands+j);
      u32 alt=ee_read(b)+256*ee_read(b+1), first=(alt>>12)&3;
      u32 candidate=(alt>>(4*first))&7;
      if (first<count && candidate!=port && eligible_antenna(other_bank,candidate))
        other=candidate;
      break;
    }
  } else if (mode!=3 || !side) {
    /* 8 is an explicitly parked input, never an antenna number. */
    other=8;
  }
  sim_out(1015,0x30000 | (side ? (port<<4)|other : (other<<4)|port));
#endif
  u32 s = held->selector;
  u32 addr =
      65536 + bank * 32768 +
      (s < 256 ? port * 1024 + 3 * s : 8192 + port * 2048 + 3 * (s - 256));
  if (addr + 2 >= 262144) {
    valid = 0;
    return;
  }
#if AUTONOMOUS
  if (!ee_ready(addr,3)) { key=valid=0; return; }
#endif
  u32 l = ee_read(addr), c = ee_read(addr + 1), h = ee_read(addr + 2);
#if AUTONOMOUS
  /* A prior match is a read-only hint. Do not redirect a future save. */
  u32 old=resume_word(4), f=resume_word(5), prev=resume_word(6);
  if (!bypass && old && !sim_read(143) && sim_read(V_KHZ) &&
      l==255 && c==255 && h==255 && resume_word(7)==side &&
      (prev+1==s || s+1==prev) && old+3*s==addr+3*prev &&
      same_counter_band(khz,f) && khz+2>=f && f+2>=khz) {
    for (u32 j=0;j<profile->windows;j++) {
      const struct window *w=profile->window+j;
      if (w->selector==prev && khz>=w->hold_lo && khz<=w->hold_hi) {
        if (!ee_ready(old,3)) { key=valid=0; return; }
        l=ee_read(old); c=ee_read(old+1); h=ee_read(old+2);
        borrowed=1;
        break;
      }
    }
  }
#endif
  if (l > 127 || (h & 188) || !(l | c | h))
    bypass = 1;
  if (!bypass) {
    ind = l;
    cap = c + 256 * (h & 3);
    position = h >> 6;
  }
  valid = 1;
}
/* Simulator-only handshake. ALC level is never an acknowledgement. */
enum mute_phase {
  IDLE_RF,
  REQUEST_RF,
  VERIFY_RF,
  ROUTE_RF,
  RELEASE_RF,
  FAILED_RF
};
static u32 phase_rf, requested_at, quiet_at;
#if AUTONOMOUS
/* Abandon a vanished counter-only target before any route command. Nothing
 * here can grant ROUTE_RF. Any subsequent target starts over in GUARD. */
static u32 abandonable, silent_since;
static void suspend_plan(void) {
  /* A partial final count can land outside all ranges before reaching zero.
   * Retain identity only. Never dispatch from PLAN_LOST. */
  if (!status.fault && !sim_read(56) && status.good>=2 &&
      (plan.phase==PLAN_WAIT || plan.phase==PLAN_LOST) &&
      phase_rf==REQUEST_RF && status.ms-plan.created<100)
    plan.phase=PLAN_LOST;
  else plan.phase=PLAN_NONE;
}
extern u32 live_counter_activity(void);
extern u32 counter_is_pickup(void);
static void cancel_vanished_target(void) {
  extern u32 empty_counter_windows(void);
  if (!abandonable || phase_rf!=REQUEST_RF) return;
  if (status.fault || sim_read(129) || sim_read(37) || sim_read(35) ||
      sim_read(36) || sim_read(143) || !sim_read(1008) || sim_read(988)!=3 ||
      sim_read(992) || status.permit || sim_read(115) || relay_feedback()) {
    abandonable=0;
    return;
  }
  if (live_counter_activity() || sim_read(151) || adc(0) || adc(1) || adc(2) || adc(3) || adc(4) ||
      (sim_read(1016)&65535) || (pins(0)&0xc000)!=0xc000) {
    silent_since=status.ms;
    return;
  }
  if (status.ms-silent_since<5 || sim_read(V_KHZ) || sim_read(60) ||
      sim_read(102) || !empty_counter_windows()) return;
  abandonable=0;
  invalidate_route();
  phase_rf=IDLE_RF;
  sim_out(130,IDLE_RF);
}
#endif
/* Foreground only. Run even if no valid band or tuning window exists. */
void route_deadline(void) {
#if AUTONOMOUS
  if (status.fault || (plan.phase==PLAN_LOST && status.ms-plan.created>=100))
    plan.phase=PLAN_NONE;
#endif
  if ((phase_rf == REQUEST_RF || phase_rf == VERIFY_RF) &&
      status.ms - requested_at >= 100u) {
    phase_rf = FAILED_RF;
#if AUTONOMOUS
    plan.phase=PLAN_NONE;
#endif
    sim_out(130, phase_rf);
    fail(HARD_PROTECT);
  }
#if AUTONOMOUS
  else if (phase_rf==REQUEST_RF) cancel_vanished_target();
#endif
}
static u32 guard_route(u32 input, u32 changing, u32 rf, u32 dirty) {
  u32 keyed = (input & 8) || sim_read(37);
  u32 quiet = (input & 4) && !rf;
  u32 ack = input & 2;
  if (sim_read(968)) {
    ack = ack && sim_read(1008) && sim_read(988) == 3;
    quiet = quiet && !sim_read(151);
  }
  if (phase_rf == IDLE_RF && keyed && changing) {
    phase_rf = REQUEST_RF;
    requested_at = status.ms;
#if AUTONOMOUS
    silent_since=status.ms;
    abandonable=sim_read(968) && !sim_read(129) && !sim_read(37) &&
        sim_read(V_KHZ) && sim_read(151) && sim_read(1008) && sim_read(988)==3;
#endif
  }
  if (phase_rf == REQUEST_RF || phase_rf == VERIFY_RF) {
    if (status.ms - requested_at >= 100)
      phase_rf = FAILED_RF;
    else if (!ack || !quiet)
      phase_rf = REQUEST_RF;
    else if (phase_rf == REQUEST_RF) {
      phase_rf = VERIFY_RF;
      quiet_at = status.ms;
    } else if (status.ms - quiet_at >= 5)
      phase_rf = ROUTE_RF;
  }
  if (phase_rf == ROUTE_RF || phase_rf == RELEASE_RF) {
    if (!ack || !quiet)
      phase_rf = FAILED_RF;
    else if (changing || dirty)
      phase_rf = ROUTE_RF;
    else
      phase_rf = keyed ? RELEASE_RF : IDLE_RF;
  }
  if (phase_rf == FAILED_RF) {
    status.fault |= HARD_PROTECT;
    status.state = FAULT;
  }
  sim_out(130, phase_rf);
  return phase_rf == ROUTE_RF;
}
void sample_meters(void) {
  if (!profile)
    return;
  u32 f = adc(2);
  watts = (f * f + 256) / 512;
#if AUTONOMOUS
  swr1 = display_swr(0);
  swr2 = display_swr(1);
#else
  swr1 = swr(f, adc(3));
  swr2 = swr(f, adc(4));
#endif
  volts = adc(6);
  amps = current_tenths();
  temp = adc(5) / 3;
}
void instruments(void) {
  if (!profile) return;
  sample_meters();
  u32 f=adc(2);
  /* Feedback bit 1 represents residual RF after inhibition. */
  u32 feedback = sim_read(63) ? relay_feedback() : 0;
  /* Private quiet-window experiment. Never treat PA inhibition alone as
   * silence. */
  u32 qualified = sim_read(63) && sim_read(128) == 1;
  blocked = f || (sim_read(37) && !qualified) || (feedback & 2);
  u32 side = sim_read(41) & 1;
  if (sim_read(63)) {
    u32 context = (route_scope() << 1) | side;
    if (context != held_route) {
      held = 0;
      key = valid = pending = override = 0;
      held_route = context;
#if AUTONOMOUS
      plan.phase=PLAN_NONE;
#endif
    }
  }
  khz = sim_read(63) && sim_read(143) ? sim_read(143) : sim_read(V_KHZ);
  if (!khz)
    khz = sim_read(35 + side);
#if AUTONOMOUS
  /* Only preselect the receive path. frequency() still requires a real
   * source before qualifying Operate, trim, TUNE or a memory write. */
  if (sim_read(120)) {
    if (khz || status.fault || sim_read(56) || !sim_read(38)) sim_out(120,0);
    else khz=sim_read(120);
  }
#endif
  if (sim_read(63))
    sim_out(108, khz);
  u32 bands = profile->layout >> 8 & 255, ix = 0;
  if (sim_read(63))
    sim_out(142, compare_sources(sim_read(35 + side), sim_read(V_KHZ), bands));
  if (sim_read(63))
    sim_out(170, compare_sources(sim_read(35 + side), sim_read(102), bands));
  while (ix < 11 && (khz < lower_limit(ix) || khz > high[ix]))
    ix++;
#if AUTONOMOUS
  /* The last partial count can look like a valid lower band. Never let
   * a single new counter window replace an inhibited transaction. */
  extern u32 counter_confirmed(void);
  if (phase_rf==REQUEST_RF && counter_is_pickup() && !sim_read(143) &&
      sim_read(V_KHZ) && khz!=plan.frequency && !counter_confirmed()) ix=11;
#endif
  if (status.fault || sim_read(56) || status.good < 2 || ix >= 11 ||
      ix >= bands) {
#if AUTONOMOUS
    suspend_plan();
#endif
    key = valid = 0;
    if (sim_read(63))
      sim_out(116, 0);
    held = 0;
#if AUTONOMOUS
    sim_out(1015,0x30000);
#endif
    sim_out(60, 0);
    return;
  }
  /* CAT replay selects the nominal row even one kHz across the
   * 20 m boundary. Only a counter gate keeps the extended window. */
  if (sim_read(63)) {
    u32 cat = sim_read(143) ? khz : sim_read(V_KHZ) ? 0 : khz;
    if (cat && last_cat != cat)
      held = 0;
    last_cat = cat;
  }
  if (!held || khz < held->hold_lo || khz > held->hold_hi ||
      (sim_read(63) &&
       (held->hold_lo > held->lo || held->hold_hi < held->hi))) {
    held = 0;
    for (u32 j = 0; j < profile->windows; j++) {
      const struct window *w = profile->window + j;
      if (khz >= w->lo && khz <= w->hi) {
        /* On 2011 CAT replay 7100 selects 59 from either direction,
         * while 14050 selects 73. Keep counter and legacy rules separate. */
        u32 upper = !sim_read(63) ||
                    (sim_read(50) == 24 && !sim_read(V_KHZ) && khz == 7100);
        if (upper && khz == w->hi && j + 1 < profile->windows && w[1].lo == khz)
          continue;
        held = w;
        break;
      }
    }
  }
  if (!held) {
#if AUTONOMOUS
    suspend_plan();
    sim_out(1015,0x30000);
#endif
    key = valid = 0;
    sim_out(60, 0);
    return;
  }
  u32 next = 1 + held->selector + (side << 16) + (ix << 20);
  if ((next >> 16) != (key >> 16))
    override = pending = 0;
#if AUTONOMOUS
  static u32 other_khz;
  extern u32 antenna_mode(u32);
  u32 other_now=antenna_mode(route_scope())==2 ? sim_read(36-side) : 0;
  if (other_now!=other_khz) {
    other_khz=other_now;
    sim_out(1015,0x30000);
    key=0;
  }
#endif
  if (next != key || pending) {
    if (sim_read(63))
      sim_out(116, 0);
    key = next;
#if AUTONOMOUS
    sim_out(1015,0x30000);
#endif
    route(ix, side);
#if AUTONOMOUS
    stage_plan(khz);
#endif
    sim_out(60, valid ? key : 0);
    status.state = GUARD;
    deadline = status.ms + 4;
  }
  if (!valid)
    return;
  if (sim_read(63)) {
    u32 input = sim_read(129);
    if (sim_read(936)) {
      /* A silent premature PTT without a cooperating exciter is a hold.
       * Never extend it to RF present, a failed handshake or peer loss. */
      if (status.state != READY && sim_read(37) && !phase_rf &&
          !input && !f && !(feedback & 2) && !sim_read(151) &&
          sim_read(1008) && sim_read(988) == 3) return;
      if (status.state != READY && (sim_read(937) || sim_read(938))) return;
    }
    if (sim_read(968)) {
      /* No cooperating source means no keyed route changes. */
      input |= 1;
      if (sim_read(151)) input |= 8;
#if AUTONOMOUS
      if (counter_is_pickup() && (live_counter_activity() || sim_read(102)))
        input |= 8;
#endif
    }
    if ((input & 1) || phase_rf) {
      u32 allow = guard_route(input, status.state != READY, f || (feedback & 2),
                              feedback & 1);
      if (status.fault)
        return;
      blocked = f || (feedback & 2) ||
                (!allow && (phase_rf || sim_read(37) || (input & 8)));
    }
  }
  if (blocked) {
    if (status.state == READY)
      return;
    status.state = GUARD;
    deadline = status.ms + 4;
    return;
  }
  /* Wait for the preceding bank. combined() times out a frozen bank. */
  if (feedback & 1)
    return;
  if ((int)(status.ms - deadline) < 0)
    return;
#if AUTONOMOUS
  if (status.state==READY) return;
  if (status.fault || !matches_plan()) {
    invalidate_route();
    return;
  }
  extern u32 switching_quiet(void);
  if (!switching_quiet()) return;
  plan.phase=PLAN_MOVING;
#endif
  deadline = status.ms + 1;
  switch (status.state) {
  case GUARD:
    expander(32, 19, 0);
    status.antenna = 0;
    if (status.band != band) {
      set_filter(0);
      status.band = 0;
      status.state = FILTER;
      deadline = status.ms + 21;
    } else
      status.state = ANTENNA;
    break;
  case FILTER:
    set_filter(filter);
    status.band = band;
    status.state = ANTENNA;
    break;
  case ANTENNA:
    expander(32, 19, antenna_bits());
    status.antenna = port;
    status.state = INDUCTOR;
    break;
  case INDUCTOR:
    expander(33, 18, ind);
    status.l = ind;
    status.state = CAPACITOR;
    if (bands != 12)
      deadline = status.ms + 11;
    break;
  case CAPACITOR:
    expander(32, 18, cap & 255);
    expander(32, 19, antenna_bits() | (cap >> 8));
    expander(33, 19,
             (bands == 12 ? 0 : filter << 2) | (bypass     ? 1
                                                : position ? 1
                                                           : 2));
    status.c = cap;
    status.state = SETTLE;
    deadline = status.ms + 20;
    break;
  case SETTLE:
#if AUTONOMOUS
    if (!route_readback()) return;
    plan.phase=PLAN_SETTLED;
#endif
    status.state = READY;
    break;
  }
}

/* LAB only, volatile. Keep all routing inside the normal guard sequence. */
int direct_control(u32 kind, u32 value) {
  if (!profile || relay_feedback() || sim_read(116) || status.state != READY)
    return 0;
  u32 bands = profile->layout >> 8 & 255;
  if (kind == 1) {
    if (value) {
      u32 ix = 0;
      while (ix < 11 && (value < low[ix] || value > high[ix]))
        ix++;
      if (ix >= 11 || ix >= bands)
        return 0;
      u32 j = 0;
      while (j < profile->windows &&
             (value < profile->window[j].lo || value > profile->window[j].hi))
        j++;
      if (j == profile->windows)
        return 0;
    }
    sim_out(143, value);
    held = 0;
    invalidate_route();
    return 1;
  }
  if (kind == 2 && value >= 1 && value <= 2 && !sim_read(53)) {
    sim_out(120,0);
    sim_out(41, value - 1);
    invalidate_route();
    return 1;
  }
  if (kind == 3 && valid && value >= 1 && value <= 6) {
    u32 ix = key >> 20, bank = route_scope();
    if (ix >= bands || !eligible_antenna(bank, value))
      return 0;
    u32 a = (bands == 10 ? 0x8001 : 0x8100) + 2 * (bank * bands + ix);
    u32 word = ee_read(a) + 256 * ee_read(a + 1);
    for (u32 j = 0; j < (bands == 12 ? 2 : 3); j++) {
      if (((word >> (4 * j)) & 7) == value) {
        override = j + 1;
        pending = 2;
        return 1;
      }
    }
  }
  if (kind == 4 && value < (sim_read(50) == 25 ? 2 : 3)) {
#if AUTONOMOUS
    if (sim_read(109) || sim_read(116) || plan.phase!=PLAN_SETTLED) return 0;
    request_level(value);
#else
    sim_out(118, value);
#endif
    return 1;
  }
  return 0;
}
