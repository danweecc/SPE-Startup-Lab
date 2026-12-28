/* Simulator only. No physical enable outputs. The fixture must explicitly
 * supply the signature. PWM levels and tach limits are experimental. */
#pragma once
#include "lab.h"
#define PEER_BOARD 0x50425244u
#define PBREG(k) (*(volatile u32 *)(0xbf800000u + (k)))
enum {
  PB_FAN = 1,
  PB_HEAT = 2,
  PB_MODULE = 3,
  PB_SUPPLY = 4,
  PB_RAIL = 5,
  PB_LINK = 6,
  PB_OTHER = 7
};
static u32 board_reason, fan_period, last_edge[4], fan_duty;
#if AUTONOMOUS
static u32 remote_heat,aux_since;
volatile u32 aux_audit[4]; /* AN3/4/5 and reason bitmap, debugger only */
static u32 aux_fault(void) {
  u32 bad=0;
  for (u32 j=0;j<3;j++) {
    u32 n=adc(3+j);
    aux_audit[j]=n;
    /* Fixture dropout / saturation only. No inferred rail voltage trips. */
    if (!n || n==1023) bad|=1u<<j;
  }
  aux_audit[3]=bad;
  if (!bad) aux_since=0;
  else if (!aux_since) aux_since=status.ms;
  return bad && status.ms-aux_since>=20;
}
#endif
static int peer_board(void) {
  return STRICT_PEER || sim_read(1014) == PEER_BOARD;
}
static int big_board(u32 id) {
  return id == 4 || id == 5 || id == 10 || id == 24 || id == 26 || id == 27;
}
static u32 ptt_levels(void) {
  return ((~pins(5) >> 12) & 1) | ((~pins(3) >> 13) & 2);
}
static void peer_mask(u32 mask) {
  /* Assert both before changing sides, never transiently release both. */
  u32 current = (PBREG(0x86060) >> 14) & 3;
  if (current == mask)
    return;
  gpio(1, 0xc000, 1);
  if (mask == 1 || mask == 2)
    gpio(1, (3 ^ mask) << 14, 0);
}
static void cooling(u32 duty, int big) {
  if (fan_duty == duty)
    return;
  fan_duty = duty;
  u32 compare = (fan_period * duty + 50) / 100;
  if (!AUTONOMOUS || PEER_ID!=11)
    PBREG(0x3020) = compare;
  if (!big)
    PBREG(0x3220) = compare;
}
static u32 board_supervise(u32 id) {
  int big = big_board(id);
  if (!fan_period) {
    gpio(1, 0xc000, 1);
    PBREG(0x86044) = 0xc000;
    PBREG(0x860c8) = 1u << 14;
    PBREG(0x86148) = 1u << 12;
    fan_period = big ? 1439 : (id == 9 || id == 11 || id == 20) ? 899 : 449;
    PBREG(0xa20) = fan_period;
#if AUTONOMOUS
    /* Preload disabled levels before assigning PWM pins. */
    u32 pwm=big ? 1 : id==11 ? 2 : 3;
    gpio(3,pwm,0);
    PBREG(0x860c4)=pwm;
#endif
    if (!AUTONOMOUS || id!=11)
      PBREG(0x3000) = 0x800e;
    if (!big)
      PBREG(0x3200) = 0x800e;
    PBREG(0xa08) = 0x8000;
    for (u32 i = 0; i < 4; i++) {
      last_edge[i] = status.ms;
      if (STRICT_PEER)
        PBREG(0x2000 + 512 * i) = 0x8083;
    }
    if (STRICT_PEER)
      PBREG(0x800) = 0x8070;
  }
  /* The lab delivers capture edge flags. No claim of calibrated RPM. */
  u32 flags = PBREG(0x81030), missing = 0;
  for (u32 i = 0; i < 4; i++) {
    u32 bit = 1u << (5 + 4 * i);
    if (flags & bit) {
      PBREG(0x81034) = bit;
      if (!STRICT_PEER)
        last_edge[i] = status.ms;
      else {
        /* Bounded drain. A flag without an edge cannot feed the watchdog. */
        for (u32 n = 0; n < 4 && (PBREG(0x2000 + 512 * i) & 8); n++) {
          (void)PBREG(0x2010 + 512 * i);
          last_edge[i] = status.ms;
        }
      }
    }
    if (status.ms - last_edge[i] >= 250)
      missing |= 1u << i;
  }
  u32 heat = adc(0);
  /* Virtual AN0 is initially unpopulated on some fixtures. Once
   * populated, reject sustained loss, allowing a brief ADC dropout. */
  static u32 have_heat, last_heat;
  if (heat && heat < 1023) {
    have_heat = 1;
    last_heat = status.ms;
  }
  u32 lost = STRICT_PEER && have_heat && status.ms - last_heat >= 20;
  u32 module = big ? adc(8) : 0;
#if AUTONOMOUS
  u32 rail_loss=big && aux_fault();
  /* Use the hotter demand. Local and remote sensor faults remain separate. */
  u32 demand=heat>remote_heat ? heat : remote_heat;
#else
  u32 rail_loss=0,demand=heat;
#endif
  u32 reason = rail_loss ? PB_SUPPLY : big && (pins(0) & 0x4000)                      ? PB_SUPPLY
               : big && ((id!=24 && id!=26 && module>=160) || (AUTONOMOUS && module==1023)) ? PB_MODULE
               : lost || heat >= 225                          ? PB_HEAT
               : missing                                      ? PB_FAN
                                                              : 0;
  if (!board_reason && reason)
    board_reason = reason;
  cooling(board_reason || status.fault || demand >= 180 ? 100
          : demand >= 135                               ? 70
          : demand >= 100                               ? 45
                                                      : 25,
          big);
  /* board_finish also records link and rail failures for the panel.
   * Only sensor faults may generate a thermal or supply trip here. */
  return board_reason == PB_SUPPLY ? POWER
         : (board_reason == PB_FAN || board_reason == PB_HEAT ||
            board_reason == PB_MODULE)
             ? HOT
             : 0;
}
static void board_finish(u32 mask) {
  if (!peer_board())
    return;
  if (status.fault) {
    mask = 3;
    if (!board_reason)
      board_reason = status.fault & LINK    ? PB_LINK
                     : status.fault & POWER ? PB_RAIL
                                            : PB_OTHER;
    cooling(100, big_board(PEER_ID));
  }
  peer_mask(mask);
}
