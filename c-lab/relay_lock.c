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
  sim_out(935, pending);
}
/* In the timing experiment the guest cannot see mechanical position.
 * A pending bit is only a minimum wait since the last coil command. */
u32 relay_feedback(void) {
  if (sim_read(1015) & 0x20000) return pending != 0;
  return sim_read(96);
}
u32 relay_pending(void) {
  if (!pending) return 0;
  u32 now = status.ms;
  if ((!(sim_read(1015) & 0x20000) && sim_read(96)) || sim_read(151) || adc(2) || (sim_read(1016) & 65535))
    quiet_since = now;
  if (now - quiet_since >= 5) {
    for (u32 i = 0; i < GROUPS; ++i)
      if ((pending & (1u << i)) && (int)(now - until[i]) >= 0)
        pending &= ~(1u << i);
  }
  sim_out(935, pending);
  return pending;
}

#if AUTONOMOUS
/* An edge after a coil command cannot be undone. Keep the PA inhibited,
 * hold the next command, and retain a visible indication after the edge. */
static void transfer_monitor(u32 now,u32 gate,u32 analog,u32 moving,u32 waiting,u32 released) {
  static u32 since, watching, notice, last_alert, last_match;
  u32 alerts=0;
  /* Observe only during admitted TX. A pulse at key-up or the output
   * envelope after bias withdrawal must not qualify this diagnostic.
   * No transfer permission is derived from a missing indication. */
  static u32 suspect, began;
  extern u32 counter_is_pickup(void);
  if (released && counter_is_pickup() && adc(2) && !adc(4) && gate<2) {
    if (!suspect) { suspect=1; began=now; }
    if (now-began>=25) alerts|=RF_INPUT_LOST;
  } else suspect=0;
  extern u32 independent_rf_block(void);
  u32 blocked=independent_rf_block();
  if (waiting && (analog || gate>=2 || blocked)) {
    if (!watching) { since=last_match=now; watching=1; }
    /* A completed gate can still describe the preceding RF tail. The
     * veto is immediate. Only the diagnostic waits for disagreement. */
    if (gate!=3 || adc(4)) last_match=now;
    if (now-since>=100) {
      alerts|=RF_HELD;
      if (blocked && gate<2 && !adc(4)) alerts|=RF_NO_PERMIT;
    }
    if (now-last_match>=22) alerts|=RF_COUNTER_ONLY;
    if (moving) alerts|=RF_IN_TRAVEL;
  } else watching=0;
  if (alerts) { notice|=alerts; last_alert=now; }
  else if (now-last_alert>=250) notice=0;
  sim_out(RF_NOTICE,notice);
}
#endif

/* Virtual transfer pair only. Bit 0 is K_OUT, bit 1 is KIN.
 * Never move contacts solely on the strength of a software mute. */
u32 transfer_step(u32 tx) {
  static u32 cmd, changed, last_rf, mismatch, returning, granted;
  u32 now = status.ms, sense = sim_read(938);
#if AUTONOMOUS
  /* No position sensor. This is only an elapsed-time estimate. */
  if (now-changed>=14) { sense=cmd; sim_out(938,sense); }
#endif
  u32 rf = adc(2) || sim_read(151) || (relay_feedback() & 2) ||
           (sim_read(1016) & 65535);
#if AUTONOMOUS
  u32 gate=transfer_gate_state();
  u32 moving=sense!=cmd;
  u32 released=tx && granted && sense==3 && cmd==3 && !status.fault && sim_read(992);
  transfer_monitor(now,gate,rf,moving,!released && (tx || cmd || moving || returning),released);
  rf |= gate!=0;
#else
  u32 released=tx && granted && sense==3 && cmd==3 && !status.fault;
#endif
  if (rf) last_rf = now;
  if (sense != cmd) {
    if (!mismatch) mismatch = now;
    if (now - mismatch > 100) fail(BUS);
  } else mismatch = 0;
  if (released) return 1;
#if AUTONOMOUS
  /* During pre-bias a permission request has not yet been issued. */
  if (tx && granted && !rf && !status.fault) return 1;
#endif
  if (!tx || status.fault || returning || rf || granted) {
    if (cmd) returning = 1;
    if (!cmd && !sense && !sim_read(37)) returning = 0;
    if (rf && tx) returning = 1;
    granted = 0;
    tx = 0;
  }
  sim_out(939, returning);
  if (rf || now - last_rf < 6 || sense != cmd || now - changed < (AUTONOMOUS ? 14 : 13) ||
      !sim_read(1008) || sim_read(988) != 3 || relay_feedback()) return 0;
#if AUTONOMOUS
  extern u32 switching_quiet(void);
  if (!switching_quiet()) return 0;
  /* A reset can remove the peer's route while PTT remains asserted.
   * Never mistake an invalid owner for release of both inputs. */
  if (!tx && cmd==1 && ((status.fault & (LINK|PEER)) || (!status.fault && sim_read(37)==3))) return 0;
  /* K_OUT is settled. Require CPU2 to answer a newly issued inhibit
   * command before closing KIN. A pre-reset echo cannot qualify it. */
  static u32 requested;
  extern void require_new_mute(void);
  extern u32 confirmed_mute(void);
  if (tx && cmd==1) {
    if (!requested) {
      require_new_mute();
      requested=1;
      return 0;
    }
    if (!confirmed_mute()) return 0;
  }
  requested=0;
  if (transfer_gate_state() || sim_read(151)) return 0;
#endif
  if (tx && cmd == 3) {
    granted = 1;
    return 1;
  }
  if (!tx && !cmd) return 0;
  cmd = tx ? (cmd ? 3 : 1) : (cmd == 3 ? 1 : 0);
  changed = now;
#if AUTONOMOUS
  extern void transfer_command(u32);
  transfer_command(cmd);
#endif
  sim_out(937, cmd);
  return 0;
}
