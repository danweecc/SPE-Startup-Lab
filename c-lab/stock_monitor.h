#pragma once
/* Provisioned only in disposable mixed-pair simulations. */
static inline unsigned stock_monitor(void) {
#if AUTONOMOUS
  return *(volatile unsigned *)0x9d001f18u==0x53504d31u;
#else
  return 0;
#endif
}

#if AUTONOMOUS
/* Debugger-readable observations. No field is a transmit grant or an ACK.
 * Index order: sensors 1..7, PTT, mode, levels, release, service, unknown,
 * rejected grants, local fault reason, fan duty. */
extern volatile unsigned stock_rx[16];
#endif
