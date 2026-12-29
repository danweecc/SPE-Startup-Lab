/* Explicitly enabled replacement UART only. All encoding in foreground. */
#include "state.h"
Operating state_now;
static u32 previous[FIELD_COUNT], seq, last_mask, last_full;
static const u8 width[FIELD_COUNT] = {4, 4, 4, 4, 2, 2, 2, 2, 2, 2, 2,
                                      1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static u32 crc, subscribed, sent_at;
void telemetry_match(void) {
  if (subscribed && (sim_read(133) & 6) == 2) {
    capture_state();
    telemetry(0xa1);
  }
}
void telemetry_tick(void) {
  if (!(sim_read(133) & 2)) {
    subscribed = 0;
    return;
  }
  if (!subscribed || (sim_read(133) & 4))
    return;
  u32 d = status.ms - sent_at;
  const u32 *v = state_now.value;
  if (v[FAULTS] != previous[FAULTS] || v[TRIP_BITS] != previous[TRIP_BITS] ||
      (d >= 10 && (v[MODE] != previous[MODE] || v[BAND] != previous[BAND] ||
                   v[REVISION] != previous[REVISION] ||
                   v[ANT] != previous[ANT] || v[FREQ] != previous[FREQ])) ||
      d >= ((v[MODE] == 3 || v[MODE] == 4) ? 50 : 100))
    telemetry(0xa1);
}
#if AUTO_GRAPHICS
extern const u32 *const reply_checks;
extern volatile u8 *reply_ring(u32,u32 *);
static volatile u8 *ring;
static u32 cursor;
static void emit(u32 v,u32 n) {
  u32 pos=cursor,c=crc;
  while (n--) {
    u8 b=v;
    v>>=8;
    ring[pos++ & 2047]=b;
    c=((c<<8)^reply_checks[(c>>8)^b]) & 65535;
  }
  cursor=pos;
  crc=c;
}
static void finish_crc(void) {
  ring[cursor & 2047]=crc;
  ring[(cursor+1) & 2047]=crc>>8;
}
#else
static void emit(u32 v, u32 n) {
  while (n--) {
    u8 b = v;
    v >>= 8;
    remote_tx(b);
    extern u32 telemetry_crc(u32,u8);
    crc = telemetry_crc(crc,b);
  }
}
static void finish_crc(void) { remote_tx(crc); remote_tx(crc>>8); }
#endif
void telemetry(u32 op) {
  if (op == 0xa3 || op == 0xa4) {
    subscribed = op == 0xa3;
    op = 0xa0;
  }
  sent_at = status.ms;
  const u32 all = (1u << FIELD_COUNT) - 1;
  u32 interest = op == 0xa2 ? 0x38c874 : all;
  u32 full = op == 0xa0 || !seq || interest != last_mask ||
             status.ms - last_full >= 1000;
  if (full)
    last_full = status.ms;
  u32 mask = 0, n = 8;
  for (u32 i = 0; i < FIELD_COUNT; i++) {
    if ((interest & (1u << i)) && (full || previous[i] != state_now.value[i])) {
      mask |= 1u << i;
      n += width[i];
    }
  }
#if AUTO_GRAPHICS
  extern u32 dashboard_reply;
  dashboard_reply=1;
  ring=reply_ring(20+n,&cursor);
  if (!ring) { last_mask=0; return; }
#endif
  last_mask = interest;
  crc = 65535;
  emit(0x5053, 2);
  emit(1, 1);
  emit(full ? 1 : 2, 1);
  emit(n, 2);
  emit(sim_read(131), 4);
  emit(++seq, 4);
  emit(state_now.ms, 4);
  emit(mask, 4);
  emit(interest & state_now.valid, 4);
  for (u32 i = 0; i < FIELD_COUNT; i++) {
    if (mask & (1u << i)) {
      previous[i] = state_now.value[i];
      emit(previous[i], width[i]);
    }
  }
  finish_crc();
  sim_out(135, seq);
  if (full)
    sim_out(136, sim_read(136) + 1);
}

/* Separate query keeps the v1 state and backup encodings unchanged. */
void boot_report(void) {
#if AUTO_GRAPHICS
  ring=reply_ring(24,&cursor);
  if (!ring) return;
#endif
  crc=65535;
  emit(0x5053,2);
  emit(1,1);
  emit(3,1);
  emit(4,2);
  emit(sim_read(131),4);
  emit(sim_read(942),4);
  emit(status.ms,4);
  emit(sim_read(941),1);
  emit(sim_read(943) | (sim_read(945)<<1) | (sim_read(944)<<2),1);
  emit(sim_read(110),1);
  emit(sim_read(988),1);
  finish_crc();
}

#if AUTONOMOUS
/* Read-only history in CPU1 RAM. A zero vector is ambiguous, never a grant.
 * Count each mismatch at most once until two empty gates separate episodes. */
static struct {
  u32 gates, last;
  unsigned short episodes, counter_only, envelope_only, paired;
  u8 state, run, empty, seen, flags;
} health;

/* Consume only for cancellation of an expired target. Never grant a route. */
u32 empty_counter_windows(void) {
  return health.empty==2 && !health.flags && status.ms-health.last<=10;
}
void sensor_gate(u32 edges, u32 activity) {
  u32 now = status.ms;
  if (status.fault || edges > 65535 || (now - health.last > 12)) {
    health.run = health.state = 0;
    health.empty = 0;
    health.last = now;
    return;
  }
  health.last = now;
  ++health.gates;
  /* Sticky disagreement, diagnostic only. Preserve the two existing bits. */
  if (activity != !!edges) health.flags |= 4;
  u32 s = !!edges | (!!adc(4) << 1);
  if (!s) {
    health.run = health.state = 0;
    if (health.empty < 2 && ++health.empty == 2) health.seen = 0;
    return;
  }
  health.empty = 0;
  if (!health.seen && health.episodes < 65535) ++health.episodes;
  health.seen |= 1;
  if (s != health.state) health.run = 0;
  health.state = s;
  if (health.run < 255) ++health.run;
  if (s == 3) {
    if (!(health.seen & 8) && health.paired < 65535) ++health.paired;
    health.seen |= 8;
  } else if (health.run >= 3 && !(health.seen & (1u << s))) {
    /* A peak after counts have stopped can be normal detector decay. */
    if (s == 2 && (health.seen & 8)) return;
    health.seen |= 1u << s;
    unsigned short *count = s == 1 ? &health.counter_only : &health.envelope_only;
    if (*count < 65535) ++*count;
    if (*count >= 3) health.flags |= s;
  }
}

void sensor_report(void) {
#if AUTO_GRAPHICS
  ring=reply_ring(36,&cursor);
  if (!ring) return;
#endif
  crc=65535;
  emit(0x5053,2); emit(1,1); emit(0x21,1); emit(16,2);
  emit(sim_read(131),4); emit(health.gates,4); emit(status.ms,4);
  emit(health.episodes,2); emit(health.counter_only,2);
  emit(health.envelope_only,2); emit(health.paired,2);
  emit(health.state,1); emit(health.run,1); emit(health.flags,1);
  emit(!status.fault && health.gates && status.ms-health.last<=12,1);
  emit(health.last,4);
  finish_crc();
}
#endif
