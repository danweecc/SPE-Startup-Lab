/* Replacement CPU2, virtual bench only. Milliseconds and tenths of a volt.
 * No pin can be enabled by this service. 960=command (0 off, 1..3 level),
 * 961..963=expected voltages, 964=sample sequence, 972=state, 976=cause,
 * 980=feedback, 984=qualified level or zero, 968=fixture enabled. */
#pragma once
#include "lab.h"
enum rail_state { R_OFF, R_START, R_SETTLE, R_STABLE, R_DRAIN, R_TRIP };
enum rail_cause { R_NONE, R_STALE, R_HIGH, R_LOW, R_TIMEOUT, R_STUCK, R_BAD };
struct rail_guard {
  u32 state, cause, command, since, good, seq, last, bad, recovering;
};
static u32 rail_step(struct rail_guard *g, u32 now, u32 command, u32 target,
                     u32 voltage, u32 seq) {
  if (g->cause)
    return g->cause;
  if (command > 3 || (command && (target < 280 || target > 540)))
    return g->cause = R_BAD;
  if (voltage > 550)
    return g->cause = R_HIGH;
  if (command != g->command) {
    if (g->state == R_DRAIN && command)
      return g->cause = R_STUCK;
    g->state = !command ? R_DRAIN : g->command ? R_SETTLE : R_START;
    g->command = command;
    g->since = now;
    g->good = g->bad = g->recovering = 0;
  }
  if (seq == g->seq) {
    if (now - g->last >= 25)
      return g->cause = R_STALE;
    return 0;
  }
  g->last = now;
  g->seq = seq;
  if (!command) {
    if (voltage < 30)
      g->state = R_OFF;
    else if (g->state == R_OFF) {
      g->since = now;
      g->state = R_DRAIN;
    } else if (now - g->since >= 4000)
      return g->cause = R_STUCK;
    return 0;
  }
  u32 error = voltage > target ? voltage - target : target - voltage;
  if (g->state == R_STABLE) {
    if (10 * error <= target) {
      if (g->bad) {
        /* Load removal can lift the rail back inside the run window.
         * Require a full settle interval before qualifying it again. */
        g->state = R_SETTLE;
        g->recovering = 1;
        g->since = now;
        g->good = 0;
      }
      g->bad = 0;
    } else if (!g->bad)
      g->bad = now;
    else if (now - g->bad >= 10)
      return g->cause = voltage < target ? R_LOW : R_HIGH;
  } else {
    if (g->state == R_SETTLE && g->recovering) {
      if (10 * error <= target)
        g->bad = 0;
      else if (!g->bad)
        g->bad = now;
      else if (now - g->bad >= 10)
        return g->cause = voltage < target ? R_LOW : R_HIGH;
    }
    if (now - g->since >= (g->state == R_START ? 2200u : 1200u))
      return g->cause = R_TIMEOUT;
    if (20 * error > target)
      g->good = 0;
    else if (!g->good)
      g->good = now;
    else if (now - g->good >= 20)
      g->state = R_STABLE;
  }
  return 0;
}
/* Keep decisions inside the guest. Mailbox outputs are observations. */
static u32 rail_request, rail_qualified, rail_phase;
#if AUTONOMOUS
static u32 analog_quiet;
#endif
static u32 rail_service(void) {
  static struct rail_guard g;
  if (!STRICT_PEER && !sim_read(968)) {
    rail_request = rail_qualified = rail_phase = 0;
    if (g.seq || g.cause || g.command) {
      g.seq = g.cause = g.command = g.state = 0;
      g.good = g.bad = 0;
      sim_out(972, 0);
      sim_out(976, 0);
      sim_out(984, 0);
    }
    return 0;
  }
  u32 command = rail_request;
#if STRICT_PEER
  static u32 conversions, sample;
  u32 target = target_voltage(command);
  static u32 previous_level;
  if (identity.family == 1 && command && command != previous_level &&
      command <= 3 && !status.fault) {
    previous_level = command;
    u32 selector = command == 1 ? 3 : command == 2 ? 1 : 0;
    /* Clear the high bit first, and assert the low bit before the high. */
    gpio(6, 2, 0);
    gpio(6, 1, selector & 1);
    if (selector & 2)
      gpio(6, 2, 1);
  }
  u32 result = adc(1);
#if AUTONOMOUS
  extern u32 voltage_generation(void);
  if (voltage_generation()!=conversions) {
    conversions=voltage_generation();
    sample=result;
  }
#else
  if (*(volatile u32 *)0xbf809000u & 1u) {
    sample = result;
    ++conversions;
  }
#endif
  u32 volts = (sample * 7820u + 5000u) / 10000u;
  u32 fault = rail_step(&g, status.ms, command, target, volts, conversions);
#else
  u32 target = command && command <= 3 ? sim_read(960 + command) : 0;
  u32 volts = (adc(1) * 7820u + 5000u) / 10000u;
  u32 fault = rail_step(&g, status.ms, command, target, volts, sim_read(964));
#endif
  rail_phase = fault ? R_TRIP : g.state;
  sim_out(972, rail_phase);
  sim_out(976, fault);
  sim_out(980, volts);
  /* Withdraw qualification immediately, even during the fault debounce. */
  rail_qualified = !fault && !g.bad && g.state == R_STABLE ? command : 0;
#if AUTONOMOUS
  if (!conversions || status.ms-g.last>3) rail_qualified=0;
  /* CPU2 AN1 and AN2 share a scan. Experimental no-load window in
   * converter counts, not amperes. Allow a supervised drain with the supply commanded off. */
  static u32 last_scan, quiet_scans;
  u32 zero = identity.family >= 4 ? 512 : 0;
  u32 count = adc(2);
  u32 delta = count > zero ? count-zero : zero-count;
  if (fault || !conversions || status.ms-g.last > 3 || delta > 2 ||
      (command ? !rail_qualified : (g.state!=R_OFF && g.state!=R_DRAIN) || volts>550))
    quiet_scans=0;
  else if (last_scan!=conversions && quiet_scans<3)
    ++quiet_scans;
  last_scan=conversions;
  analog_quiet=quiet_scans==3;
#endif
  sim_out(984, rail_qualified);
  return fault ? POWER : 0;
}
