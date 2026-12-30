/* Replacement simulation only. Modes are indications, never a PA grant. */
#include "profile.h"
#include "stock_monitor.h"
#include "relay_lock.h"
void reset_search(void);
void trim(u32 k);
int manual_save(u32 f);
static u32 initialized, dirty_since;
u32 display_page;
#if AUTONOMOUS
#include "derating.h"
static u32 draining_level;
extern void request_level(u32), drop_level(void), panel_levels(u32), recall_level(u32);
extern u32 next_level(void), commit_level(u32), take_search(void), search_owned(void), finish_unchanged_search(void);
#endif
/* Simulator only. Shared active-low RG12 selects the dual SPI1 device. */
static void pot(u32 n, u32 byte) {
  gpio(6, 4096, 0);
  *(volatile u32 *)0xbf805820u = ((17 + n) << 8) | byte;
  gpio(6, 4096, 1);
}
#if AUTONOMOUS
/* Virtual AUTO only. ALC may move down during normal TX. CAT changes
 * use the existing verified, unkeyed CPU2 transaction service. */
static u32 sent;
static struct {
  u32 scope, next, code, reduction, valid;
} fold;

static u32 drive_scope(void) {
  return 1 + status.band + 16 * sim_read(118) + 64 * (sim_read(41)&1);
}

u32 feedback_target(u32 request) {
  if (!fold.valid || fold.scope!=drive_scope() || request<=5) return request;
  return request>5+fold.reduction ? request-fold.reduction : 5;
}

static void drive_feedback(void) {
  if (!fold.valid || fold.scope!=drive_scope() || !sim_read(992) ||
      sim_read(988)!=1+(sim_read(41)&1) || !adc(2) || !adc(4) ||
      (int)(status.ms-fold.next)<0) return;
  u32 current=adc(7);
  if (over_current() || current<(centered_current()?932u:500u)) return;
  fold.next=status.ms+10;
  if (fold.reduction<50) fold.reduction+=2;
  if (fold.code) {
    fold.code=fold.code>4 ? fold.code-4 : 0;
    pot(0,fold.code);
    sent=fold.code+1;
  }
}
#endif
enum drive_path { NORMAL_DRIVE, AUTOMATIC_DRIVE, MANUAL_DRIVE };
static void select_supply(u32 id, u32 level, enum drive_path path) {
  static const u8 codes[][3] = {
#include "build/p1.inc"
  };
  static const u8 drive[][3][11] = {
#include "build/p0.inc"
  };
  /* Column zero marks LOW reduction support, then corrections for 0..34 C. */
  static const u8 correction[][3][36] = {
#include "build/p0_temp.inc"
  };
  static u32 selected, last_drive, base, trim;
#if !AUTONOMOUS
  static u32 sent;
#endif
  // Diagnostic preview only. A service visit must never change the live
  // output or the warranty marker in the replacement pair.
  sim_out(1022, 0);
  if (id >= sizeof codes / 3 || level > 2 || (id == 25 && level == 2) ||
      status.fault || sim_read(37) || adc(2))
    return;
  u32 small = codes[id][0] != 0, width = small ? 11 : 10;
  u32 band = status.band;
  /* Display order inserts 60 m before 40 m. Calibration appends it. */
  if (band >= 4) --band;
  else if (band == 3) band = small ? 11 : 0;
  if (band && band <= width) {
    /* P0 alone changes for tuning. P1 must retain the operator's level. */
    u32 tuning = path != NORMAL_DRIVE;
    u32 literal = tuning && small && id != 11;
    u32 lookup = !tuning || literal ? level : id == 24 ? 1 : 2;
    const u8 *row = correction[id][lookup];
    u32 key = 1 + (id << 6) + lookup * 16 + band;
    if (last_drive != key) {
      base = ee_read(0x805f + width * lookup + band - 1);
      if (base > 250) base = drive[id][lookup][band - 1];
      trim = row[0] ? ee_read(0x80a6 + band - 1) : 0;
      if (trim > base) trim = 0;
      last_drive = key;
      sent = 0;
    }
    u32 temp = (322 * adc(5) + 555) / 1000;
    u32 sub = trim + (temp < 35 ? row[temp + 1] : 0);
    /* Avoid wrapping an invalid cold calibration to a large SPI byte. */
    u32 value = base > sub ? base - sub : 0;
    if (!tuning) {
      u32 bypass = small && id != 9 && id != 11;
      sim_out(1022, 0x10000 | (bypass << 8) | (bypass ? base : value));
    }
    if (literal) value = 140;
    else if (path == AUTOMATIC_DRIVE) value = base;
#if AUTONOMOUS
    if (path==NORMAL_DRIVE) {
      u32 scope=drive_scope();
      if (!fold.valid || fold.scope!=scope) {
        fold.scope=scope;
        fold.code=value;
        fold.reduction=0;
        fold.next=status.ms;
        fold.valid=1;
      } else if (!fold.reduction || value<fold.code) {
        fold.code=value;
      }
      value=fold.code;
    } else {
      fold.valid=0;
    }
#endif
    if (sent != value + 1) {
      pot(0, value);
      sent = value + 1;
    }
  }
  if (path != NORMAL_DRIVE || !small || selected==level+1) return;
  u32 code=ee_read(0x80a3+level);
  if (code==255) code=codes[id][level];
  if (id==6 || id==28 || id==34 || id==35)
    gpio(0,64,level==2);
  pot(1,code);
  selected=level+1;
}
/* Unified virtual tone generator. SIM179 holds Hz, zero for silence.
 * No per-cycle toggles, sleeps, queued clicks or interrupt work. */
enum { QUIET, CLICK, ALERT, GAP, SECOND };
static u32 sound, until_ms, clicks, alarm_seen;

static void tone(u32 state, u32 hz, u32 duration) {
  sound = state;
  until_ms = status.ms + duration;
  sim_out(179, hz);
}

void buzzer_config(u32 enabled) {
  clicks = enabled;
  if (!enabled && sound == CLICK)
    tone(QUIET, 0, 0);
}

static void buzzer_tick(void) {
#if AUTONOMOUS
  static u32 next_beep;
  if (rf_ack_allowed(status.fault,sim_read(115))) {
    if (!alarm_seen || (int)(status.ms-next_beep)>=0) {
      if (adc(2) || sim_read(37) || (pins(0)&0xc000)!=0xc000) {
        tone(CLICK,1600,90);
        next_beep=status.ms+500;
      }
      alarm_seen=1;
    }
  }
#endif
  if (status.fault && !alarm_seen) {
    alarm_seen = 1;
    tone(ALERT, 1600, 80);
    return;
  }
  if (!sound || (int)(status.ms - until_ms) < 0)
    return;
  if (sound == ALERT)
    tone(GAP, 0, 60);
  else if (sound == GAP)
    tone(SECOND, 1600, 80);
  else
    tone(QUIET, 0, 0);
}

static void keys(u32 k) {
  if (k == 0x82 || k == 0x83)
    sim_out(119, k == 0x82);
  if (k == 11 && (!sim_read(968) || !sim_read(37)))
#if AUTONOMOUS
    request_level(next_level());
#else
    sim_out(118, (sim_read(118) + 1) % (sim_read(50) == 25 ? 2 : 3));
#endif
  if (k == 2 || k == 3) {
#if AUTONOMOUS
    /* Never override a measured frequency, direct control or manual trim. */
    if (sim_read(143) || sim_read(V_KHZ) || sim_read(35+(sim_read(41)&1)) ||
        sim_read(116) || sim_read(960)) return;
#endif
    static const u32 centers[] = {1900,  3600,  5350,  7100,  10120, 14150,
                                  18100, 21150, 24950, 28500, 50500};
    u32 b = status.band ? status.band - 1 : 0;
    do {
      b = (b + (k == 3 ? 1 : 10)) % 11;
    } while (b == 2 && ((profile->layout >> 8) & 255) == 10);
    sim_out(120, centers[b]);
  }
}
void standby_antenna(void);
void invalidate_route(void);
void live_display(void);
u32 menu(u32 key);
u32 route_scope(void);
u32 active_slot(void);
u32 routed_frequency(void);
enum {
  U_START,
  U_STANDBY,
  U_OPERATE,
  U_TX,
  U_TUNE,
  U_OFF,
  U_FAULT,
  U_HOLD,
  U_MENU,
  U_THROUGH
};
static u32 search_started, mode, operate, active, side, blocked, redraw;
static void show(u32 next) {
#if AUTONOMOUS
  static u32 preparing, bias_at;
  u32 biased=0;
  extern u32 route_readback(void);
  if (next==U_TX && !preparing && !route_readback()) next=U_FAULT;
#endif
  if (next == U_TX && relay_pending()) next = U_HOLD;
  if (sim_read(968)) {
    /* Diagnostic policy: normal, standby bypass, offline ATU or shutdown. */
    sim_out(1012, next == U_FAULT || next == U_OFF ? 4 :
                  active ? 3 : operate ? 1 : 2);
    if (sim_read(936) && !transfer_step(next == U_TX) && next == U_TX)
      next = U_HOLD;
#if AUTONOMOUS
    /* Only pre-bias after settling and an acknowledged mute. Never
     * release an exciter while the supply or protection inputs are bad. */
    if (next==U_TX && !status.fault && !protection_pending() &&
        (pins(0)&0xc000)==0xc000 && sim_read(1004)==sim_read(118)+1 &&
        (preparing==2 || (sim_read(1008) && sim_read(988)==3 && !sim_read(151)))) {
      if (!preparing) { bias_at=status.ms; preparing=1; }
      biased=1;
      if (status.ms-bias_at<4) next=U_HOLD;
      else preparing=2; /* drive is expected only after a release request */
    } else {
      preparing=0;
      if (next==U_TX) next=U_HOLD;
    }
#endif
    sim_out(992, next == U_TX);
    if (next == U_TX && sim_read(988) != 1 + sim_read(41))
      next = U_HOLD;
  }
  if (next != U_TUNE) sim_out(1020, 0);
  if (mode != next)
    redraw = 1;
  /* Offline strict plant only. Keep the PA grant permanently zero. */
  if (sim_read(1015) & 0x10000)
    gpio(5, 2,
#if AUTONOMOUS
         !biased ||
#else
         next != U_TX ||
#endif
         status.fault || protection_pending() ||
         (pins(0) & 0xc000) != 0xc000);
  mode = next;
  sim_out(110, next);
  sim_out(960, operate && next != U_FAULT && next != U_OFF ? sim_read(118) + 1 : 0);
}
#if AUTONOMOUS
/* Qualify only completed gates. Never let a run of adjacent values walk
 * the reference across the band. Preserve raw readings for calibration. */
extern int same_counter_band(u32,u32);
static struct {
  u32 candidate, consecutive, gates;
} counter __attribute__((section(".park")));
extern int borrowed_match(void);
void counter_init(void) {
  counter.candidate=counter.consecutive=counter.gates=0;
}
u32 counter_confirmed(void) { return counter.gates>=2; }
static u32 qualify_gate(u32 value,u32 step) {
  u32 anchor=sim_read(V_KHZ);
  u32 distance=value>anchor ? value-anchor : anchor-value;
  if (!value || !anchor || distance>step || !same_counter_band(anchor,value)) {
    counter_init();
    counter.gates=!!value;
    return value;
  }
  if (counter.gates<2) ++counter.gates;
  if (value==anchor) {
    counter.consecutive=0;
    return anchor;
  }
  if (counter.candidate!=value) counter.consecutive=0;
  counter.candidate=value;
  if (++counter.consecutive<3) return anchor;
  counter.consecutive=0;
  return value;
}
#endif
static u32 frequency(void) {
  if (sim_read(143))
    return sim_read(143);
  return sim_read(V_KHZ) ? sim_read(V_KHZ) : sim_read(35 + (sim_read(41) & 1));
}
static void cancel(void) {
  sim_out(1020, 0);
  active = operate = 0;
  sim_out(71, 0);
  sim_out(109, 0);
  invalidate_route();
  if (!status.fault)
    status.state = GUARD;
}
static void address_match(void) {
  side = sim_read(41);
  sim_out(65, frequency());
  sim_out(71, 4);
  sim_out(90, sim_read(50));
  sim_out(91, ee_read(((profile->layout >> 8) & 255) == 12 ? 156 : 179));
  sim_out(92, route_scope());
  sim_out(93, status.antenna);
  sim_out(94, active_slot());
  sim_out(95, 0);
}
static void start(void) {
#if AUTONOMOUS
  if (!take_search()) return;
#endif
  if (sim_read(1015)) select_supply(sim_read(50),sim_read(118),AUTOMATIC_DRIVE);
  reset_search();
  search_started = status.ms;
  sim_out(1021, 0);
  active = 1;
  address_match();
  sim_out(109, 1);
  show(U_TUNE);
  lcd(1, "ATU SEARCH / PA OFF");
}
/* Strict replacement board. Publish phase for observation, but keep the
 * decision in guest RAM. The software-reset backend requires a final echo. */
extern u32 power_phase, peer_ready(void);
extern void committed_reset(void);
enum shutdown_phase { RUNNING, DRAIN, PARKED, PREPARE, COMMIT };
static u32 wake_pending, wake_since, quiet_since, farewell_at, note_index;
static void shutdown_tick(u32 key) {
  static const u8 marks[] = {3,3,1,1,1,1,1,1,3,3}; /* 7 3 */
  u32 now = status.ms;
  if (note_index < 10 && (int)(now-farewell_at)>=0) {
    u32 duration = 55 * marks[note_index++];
    tone(CLICK,1200,duration);
    farewell_at = now + duration + (note_index==5 ? 165 : 55);
  }
  u32 event=sim_read(940);
  sim_out(940,0);
  if (key==0xa7 || key==10 || event==2) wake_pending=0;
  else if ((event==1 || key==0xa6) && !wake_pending) {
    wake_pending=1;
    wake_since=now;
  }
  u32 unsafe = sim_read(37) || adc(2) || adc(3) || adc(4) ||
      protection_pending() || (pins(0)&0xc000)!=0xc000 || status.fault;
  if (unsafe || now-wake_since>6000) wake_pending=0;
  u32 idle = !unsafe && sim_read(968) && sim_read(943) && sim_read(1008) &&
      sim_read(988)==3 && !sim_read(960) && !sim_read(992) &&
      !sim_read(1000) && !sim_read(1004) && sim_read(137)!=1 &&
      !sim_read(936) && !relay_feedback() && note_index==10 &&
      (int)(now-farewell_at)>=0;
  if (!idle) quiet_since=0;
  else if (!quiet_since) quiet_since=now;
  u32 safe = idle && now-quiet_since>=20;
  u32 phase = !safe ? DRAIN : !wake_pending ? PARKED :
              power_phase>=PREPARE && peer_ready() ? COMMIT : PREPARE;
  if (phase==COMMIT && sim_read(947)) committed_reset();
  sim_out(941,power_phase=phase);
  sim_out(945,wake_pending);
}
u32 paint_due(void);
void combined(u32 tick) {
  if (tick)
    buzzer_tick();
  sim_out(144, 0);
  extern int recognized_identity(u32, u32);
  if (!initialized) {
    u32 profile_id = sim_read(50);
    if (profile_id >= PROFILE_COUNT ||
        !recognized_identity(
            profile_id,
            ee_read(((profile->layout >> 8) & 255) == 12 ? 156 : 179))) {
      fail(INVALID);
      sim_out(149, 1);
      show(U_FAULT);
      return;
    }
    u32 id = sim_read(50);
    sim_out(118, !(id == 1 || id == 2 || (id >= 6 && id <= 8) ||
                   (id >= 16 && id <= 19) || id == 28 || id >= 34));
#if AUTONOMOUS
    panel_levels(sim_read(118));
#endif
    initialized = 1;
  }
  if (sim_read(1015) && !active && mode!=U_OFF)
    select_supply(sim_read(50),sim_read(118),
                  sim_read(116) ? MANUAL_DRIVE : NORMAL_DRIVE);
  u32 checks = (sim_read(56) || !sim_read(38) ? 2 : 0) |
               (status.good < 2 ? 4 : 0) |
               (status.fault || ((pins(0) & 0xc000) != 0xc000) ? 8 : 0);
  sim_out(149, checks);
  if (tick) relay_pending();
  /* Virtual contact feedback. Never let an unsettled bank wait forever. */
  if (!relay_feedback())
    dirty_since = 0;
  else if (!dirty_since)
    dirty_since = status.ms;
  else if (status.ms - dirty_since > 100)
    fail(HARD_PROTECT);
  extern int config_busy(void);
  if (config_busy()) {
    if (sim_read(111)==10 || keypad()==10) sim_out(946,1);
    if (sim_read(37) || adc(2))
      blocked = 1;
    sim_out(111, 0);
    if (status.fault || mode != U_STANDBY)
      show(status.fault ? U_FAULT : U_HOLD);
    return;
  }
  u32 remote = remote_key(), local = keypad();
  if (config_busy())
    return;
  u32 key = local ? local : remote;
  if (!key)
    key = sim_read(111);
  sim_out(111, 0);
  if (sim_read(946)) { key=10; sim_out(946,0); }
  static u32 displayed_trip, displayed_hold;
#if AUTONOMOUS
  if (status.fault || key==10 || power_phase!=RUNNING || sim_read(37) ||
      (pins(0)&0xc000)!=0xc000) drop_level();
#endif
  if (status.fault) {
    if (active)
      cancel();
#if AUTONOMOUS
    derate_reason=draining_level=0;
    operate=0;
    extern void sample_meters(void);
    if (tick) sample_meters();
    // A keyed RF trip clears only after all quiet checks pass. Keep the
    // history, require fresh peer reports and never restore the OP request.
    static u32 idle_start, keyed_warning;
    if (sim_read(37) || adc(2) || adc(4)) keyed_warning=1;
    u32 idle=rf_ack_allowed(status.fault,sim_read(115)) &&
      !sim_read(37) && !sim_read(109) && !sim_read(992) &&
      !transfer_gate_state() && !sim_read(151) && !adc(0) && !adc(1) && !adc(2) && !adc(3) && !adc(4) &&
      (pins(0)&0xc000)==0xc000 && !protection_pending() &&
      !relay_pending() && !relay_feedback() && status.good>=2;
    if (!idle) idle_start=0;
    else if (!idle_start) idle_start=status.ms;
    extern u32 protection_quiet_ms(void);
    extern void protection_recovered(void);
    u32 ready=idle && status.ms-idle_start>=protection_quiet_ms();
    if (ready && (keyed_warning || key==12)) {
      protection_recovered();
      keyed_warning=idle_start=displayed_trip=alarm_seen=0;
      tone(QUIET,0,0);
      cancel();
      sim_out(115,0);
      status.good=0;
      status.state=SYNC;
      status.fault=0;
      blocked=1;
      lcd(0,"STANDBY");
      lcd(1,"");
      lcd(2,"");
      show(U_STANDBY);
      return;
    }
#endif
    wake_pending=0;
    sim_out(940,0);
    sim_out(941,power_phase=0);
    sim_out(945,0);
    show(U_FAULT);
    u32 cause=sim_read(115);
    u32 warning=(status.fault<<2)|cause;
    if ((cause || (AUTONOMOUS && status.fault==BRIDGE_SWR)) && warning!=displayed_trip) {
      displayed_trip=warning;
      lcd(0, "SYSTEM WARNING");
#if AUTONOMOUS
      lcd(2, rf_ack_allowed(status.fault,cause) ?
             (keyed_warning ? "RELEASE PTT + RF" : "CHECK INPUT / DISP") : "CHECK FAULT");
#endif
      lcd(1, cause == 3   ? "BOTH PROTECTION INPUTS"
             : cause == 1 ? "INPUT OVERDRIVING"
                                  : "SWR EXCEEDING LIMITS");
    }
    return;
  }
  if (mode == U_OFF) {
    if (sim_read(936)) transfer_step(0);
    if (sim_read(1015)&0x10000) shutdown_tick(key);
    return;
  }
  if (key == 10) {
#if AUTONOMOUS
    derate_reason=draining_level=0;
#endif
    tone(QUIET, 0, 0);
    cancel();
    show(U_OFF);
    if (sim_read(1015)&0x10000) {
      note_index=quiet_since=wake_pending=0;
      farewell_at=status.ms;
      sim_out(941,power_phase=DRAIN);
    }
    lcd(1, "SHUTDOWN / PA OFF");
    return;
  }
  if ((pins(0) & 0xc000) != 0xc000) {
    operate = 0;
    show(U_HOLD);
    if (displayed_hold == (pins(0) & 0xc000) + 1)
      return;
    displayed_hold = (pins(0) & 0xc000) + 1;
    lcd(1,
        (pins(0) & 0x4000) ? "SWR INPUT LOW / HOLD" : "DRIVE INPUT LOW / HOLD");
    return;
  }
  displayed_hold = 0;
  if (key && clicks && sound == QUIET)
    tone(CLICK, 2400, 25);
  extern u32 counter_sample(void);
  u32 gated = sim_read(1015);
  u32 capture = tick && gated ? counter_sample() : 0;
  if (tick && (gated ? capture : sim_read(113))) {
    /* Completed TMR4 gate. A multiplier of one or two selects 8 or 4 ms. */
    u32 mult = gated ? capture >> 24 : sim_read(113);
    u32 edges = gated ? capture & 0xffffffu : sim_read(112);
#if AUTONOMOUS
    extern void sensor_gate(u32, u32);
    edges &= 0x7fffffu;
    sensor_gate(edges, !!(capture & 0x800000u));
#endif
    if (mult > 2 || edges > 65535) {
      fail(INVALID);
      return;
    }
    /* Replacement-only counter correction. Match the stock trim scale
     * without changing the interrupt period or UART timing. Round once.
     * 65535 * 2 * 18020 + 9000 fits in an unsigned 32-bit word. */
    u32 raw = edges * mult;
    u32 interval = 18000u + sim_read(107); /* signed trim, modulo 2^32 */
    if (interval < 17980u || interval > 18020u) {
      fail(INVALID);
      return;
    }
    sim_out(102, raw);
    sim_out(171, sim_read(171) + 1); /* Completed gates, independent of UI polling. */
    u32 fine = sim_read(177);
    if (fine && (fine < 937 || fine > 3159)) {
      fail(INVALID);
      return;
    }
    sim_out(176, mult);
    u32 corrected;
    if (fine) {
      int delta = (int)raw * ((int)fine - 2048);
      corrected = raw + (delta + (delta < 0 ? -500000 : 500000)) / 1000000;
    } else
      corrected = (raw * interval + 9000u) / 18000u;
#if AUTONOMOUS
    corrected=qualify_gate(corrected,mult);
    /* Compare to the start of this inhibited virtual probe, never the last
     * sample. Keep the raw observation available. Do not move the slot. */
    extern int probe_window(u32,u32,u32);
    if (active && !sim_read(143) && sim_read(109) && sim_read(106)==1 &&
        sim_read(1008) && sim_read(988)==3 && !sim_read(37) && !adc(4)) {
      u32 start=sim_read(65);
      if (corrected && start && corrected+1>=start && corrected<=start+1 &&
          probe_window(sim_read(94),start,corrected))
        corrected=start;
    }
#endif
    sim_out(V_KHZ,corrected);
    if (!gated) sim_out(113, 0);
  }
#if AUTONOMOUS
  /* A stock peer has no qualified mute. Do not start a route transaction
   * on PTT. Keep the received PTT visible and permit inspection at rest. */
  if (stock_monitor()) {
    operate=0;
    sim_out(960,0);
    sim_out(992,0);
    if (sim_read(37) || adc(2) || adc(4)) show(U_HOLD);
    else if (key==1 && !sim_read(42)) sim_out(41,sim_read(41)^1);
    else if (menu(key)) show(U_MENU);
    else show(U_STANDBY);
    return;
  }
#endif
  u32 input = sim_read(37), rf = adc(2);
  u32 busy = input || rf || (relay_feedback() & 2) ||
             (sim_read(968) && sim_read(151));
  /* Synthetic ATU probes run only with both radios inhibited. */
  u32 muted = !sim_read(968) || (sim_read(1008) && sim_read(988) == 3);
#if AUTONOMOUS
  extern int probe_draining(void);
  if (active && (sim_read(1020) || probe_draining()) && sim_read(106)==1) {
    /* Only the two probe bridges may be active. Unexpected drive aborts. */
    busy = input || adc(4) || (relay_feedback() & 2);
  }
#endif
  u32 viewer = sim_read(156);
  if (viewer) {
    if (busy || active || operate || mode != U_STANDBY || key == 12 ||
        key == 13 || key == 9)
      sim_out(156, 0);
    else {
      if (key == 15 || key == 16) {
        sim_out(156, 1 + (viewer - 1 + (key == 15 ? 3 : 1)) % 4);
        sim_out(159, 0);
      } else if (key == 17)
        sim_out(159, sim_read(159) + 1);
      return;
    }
  }
  if (active) {
    // Bound every search, even with the optional shorter deadline disabled.
    u32 limit = sim_read(168);
    if (!limit || limit > 20000) limit = 20000;
    u32 elapsed = status.ms - search_started;
    if (elapsed >= limit) sim_out(1021, elapsed);
    if (elapsed >= limit ||
#if AUTONOMOUS
        !search_owned() ||
#endif
        busy || !muted || key == 9 || side != sim_read(41) ||
        frequency() != sim_read(65) || !sim_read(57) || sim_read(42) ||
        !sim_read(106)) {
      cancel();
      show(U_HOLD);
      return;
    }
    if (tick) {
      tune_tick(OFF | KEYED);
      if (status.fault) {
        cancel();
        show(U_FAULT);
        return;
      }
#if AUTONOMOUS
      if (sim_read(72) == 4) {
        cancel(); /* invalidate the temporary route and recall saved settings */
        show(U_HOLD);
        return;
      }
#endif
      if (sim_read(72) == 3) {
#if AUTONOMOUS
        if (!finish_unchanged_search()) { cancel(); show(U_FAULT); return; }
#endif
        active = 0;
        sim_out(109, 0);
        sim_out(71, 0);
        show(U_STANDBY);
        return;
      }
      if (sim_read(72) == 2) {
        extern void telemetry_match(void);
        telemetry_match();
        cancel();
        sim_out(114, 1);
        show(U_STANDBY);
      }
    }
    return;
  }
  if (sim_read(42))
    return;
  if (tick)
    instruments();
  if (status.fault) { show(U_FAULT); return; }
  u32 ready = !relay_pending() && !relay_feedback() && status.state == READY && status.good >= 2 &&
              sim_read(60) && frequency() == routed_frequency() &&
              !sim_read(56) && !checks;
  if (!input)
    blocked = 0;
  if (sim_read(936) && (sim_read(937) || sim_read(938)) && !input)
    ready = 0;
  /* A premature PTT must be released, including during a level change.
   * CPU2 echoes the qualified command, so an old STABLE cannot qualify a new level. */
  u32 qualified = !sim_read(968) ||
                  (sim_read(1000) == 3 && sim_read(1004) == sim_read(118) + 1);
  if (input == 3) blocked = 1;
  if (input && sim_read(936) && sim_read(939)) blocked = 1;
  if (input && (!ready || (operate && !qualified)))
    blocked = 1;
  if (sim_read(116)) {
    if (key == 12 && !busy) {
      invalidate_route();
      show(U_HOLD);
      return;
    }
    if (key == 9) {
      u32 ok = (sim_read(50) == 24 ? !busy : input == 1 + sim_read(41));
      if (ok && ready && !blocked && !operate && sim_read(57) &&
          !relay_feedback()) {
        address_match();
        if (manual_save(frequency())) {
          sim_out(114, 2);
          sim_out(116, 0);
          lcd(1, "MANUAL SAVE PENDING");
        } else
          lcd(1, "SAVE REJECTED");
        sim_out(71, 0);
      } else
        lcd(1, "SAVE CONDITIONS NOT MET");
      return;
    }
    if (key == 17 || key == 14 || key == 13)
      key = 0;
  }
  if (!busy && !operate && menu(key)) {
    show(U_MENU);
    return;
  }
  if (mode == U_MENU && busy) {
    blocked = 1;
    return;
  }
  if (!busy && mode != U_MENU) {
    keys(key);
    if (key >= 5 && key <= 8 && muted && ready && !operate) {
      trim(key);
      ready = 0;
    }
  }
#if AUTONOMOUS
  /* A pending reduction takes precedence over PWR and remote increases.
   * Faults and shutdown have already taken priority above. */
  if (operate && !active && tick) {
    if (mode==U_TX && input && !blocked && !checks && !derate_reason &&
        !sim_read(116) && !protection_pending()) drive_feedback();
    u32 cause=reduce_for(sim_read(50),sim_read(118),status.ms,adc(2),adc(5),
                         mode==U_TX && input && !blocked);
    if (cause && !derate_reason) {
      derate_reason=cause;
      blocked=1;
      tone(ALERT,1600,80);
    }
  }
  if (derate_reason) {
    u32 current=sim_read(118);
    if (current) {
      u32 next=current-1;
      if (governor.ceiling==2) next=0;
      if (!busy) request_level(next);
      show(U_HOLD);
      /* The modeled 2K rail cannot fall from 48 to 35 V within the
       * normal settle deadline. Park the transfer pair, request OFF
       * and require the peer's measured R_OFF before changing selectors. */
      if (carrier_rules[sim_read(50)].drain && current==2) {
        if (!draining_level && ready && muted && !busy && !checks &&
            !sim_read(937) && !sim_read(938) && !adc(4) && !adc(0)) {
          draining_level=1;
        }
        if (!draining_level) return;
        sim_out(960,0);
        if (sim_read(1000)!=0 || sim_read(1004) || !sim_read(1008) || adc(6)>=30)
          return;
      }
      if (!busy && commit_level(ready && muted && !checks) &&
          sim_read(118)<current) derate_reason=draining_level=0;
      return;
    }
    derate_reason=0;
  }
  if (commit_level(ready && muted && !busy && !checks)) {
    ready=0;
    if (status.fault) { show(U_FAULT); return; }
  }
#endif
  if (key == 12 && mode != U_MENU)
    display_page ^= 1;
  if (key == 1 && !busy && !sim_read(53)) {
    sim_out(41, sim_read(41) ^ 1);
#if AUTONOMOUS
    sim_out(120,0);
    if (!operate && !derate_reason) recall_level(sim_read(41)&1);
#endif
    invalidate_route();
    ready = 0;
  }
  if (key == 4 && !busy) {
    standby_antenna();
    ready = 0;
  }
  if (key == 13 && !busy && ready &&
      (operate || !sim_read(968) || sim_read(1000) != 4))
    operate ^= 1;
#if AUTONOMOUS
  if (key==9 && borrowed_match()) return;
  if (key==9 && !sim_read(143) && sim_read(V_KHZ) && counter.gates<2) return;
#endif
  if (key == 9 && muted && !operate && !busy && ready && sim_read(57) && sim_read(106)) {
    start();
    return;
  }
  if (ready && !blocked && !operate && input == 1 + sim_read(41)) {
    sim_out(144, 1);
    show(rf ? U_THROUGH : U_HOLD);
  } else if (!ready || blocked || (busy && !operate))
    show(U_HOLD);
  else if (input && operate && input == 1 + sim_read(41))
    show(qualified ? U_TX : U_HOLD);
  else
    show(operate ? U_OPERATE : U_STANDBY);
  if (redraw || key || (tick && paint_due())) {
    live_display();
    lcd(3, input == 3   ? "PTT CONFLICT / HOLD"
           : input == 1   ? "PTT IN1 / SIM ONLY"
           : input == 2 ? "PTT IN2 / SIM ONLY"
                        : "PTT IDLE");
    if (mode == U_THROUGH)
      lcd(1, "STANDBY TX / PA BYPASS");
    else if (mode == U_TX)
      lcd(1, "TX SIM / PA INHIBITED");
    else if (mode == U_OPERATE)
      lcd(1, "OPERATE / SIM ONLY");
    else if (mode == U_HOLD)
      lcd(1, "HOLD / PA INHIBITED");
    if (sim_read(116))
      lcd(1, "MANUAL / TUNE SAVE");
    if (display_page)
      lcd(3, sim_read(V_KHZ) ? "COUNTER / SPI ACTIVE" : "CAT / SPI ACTIVE");
#if AUTONOMOUS
    u32 notice=sim_read(RF_NOTICE);
    if (notice)
      lcd(3, notice&RF_IN_TRAVEL ? "RF DURING TRANSFER" :
             notice & RF_NO_PERMIT ? "NO RF QUIET PERMIT" :
             notice&(RF_COUNTER_ONLY|RF_INPUT_LOST) ? "RF DETECTOR MISMATCH" : "RF STILL PRESENT");
#endif
    redraw = 0;
  }
}
