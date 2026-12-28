/* PIC32MX3xx/4xx reset controller. No flash operation or boot marker. */
#pragma once
#define MX_SFR(offset) (*(volatile u32 *)(0xbf800000u + (offset)))
/* No EEPROM or program flash writes. The actual loader's preservation of
 * this NOLOAD section is unknown. An invalid warm record must inhibit. */
#define MX_TAG (0x53575230u + ROLE)
static volatile struct {
  u32 mine, other, inv_mine, inv_other, tag;
} handoff __attribute__((section(".retained"),used));
/* Separate from the one-shot warm handoff. Neither peer may clear a
 * repeated watchdog lockout with a software reset. */
#define WDT_TAG (0x57445430u + ROLE)
static volatile struct {
  u32 tag, count, inverse;
} wdt_log __attribute__((section(".wdtlog"),used));
static u32 software_boot, expected_id, warm_id;
static u32 next_id(u32 id) { return id==0xffffffffu ? 1 : id+1; }
static void mx_resume(void) {
  u32 cause = MX_SFR(0xf600), tag = handoff.tag;
  handoff.tag = 0;
#if AUTONOMOUS
  /* Virtual entry contract. Capture the reset source before acknowledging it.
   * The oscillator and watchdog postscale are board inputs, not fuse writes. */
  MX_SFR(0xf604)=cause & 0xd3;
  if ((cause & 0xd3)!=1 && (cause & 0xd3)!=16 && (cause & 0xd3)!=64)
    status.fault |= INVALID;
  /* Application entry with interrupts disabled. The simulated board
   * owns the oscillator and fuse settings. Keep the protected window short. */
  MX_SFR(0x83008)=0x1000;
  MX_SFR(0x84000)=3;
  MX_SFR(0x82004)=0x40;
  MX_SFR(0xf230)=0;
  MX_SFR(0xf230)=0xaa996655;
  MX_SFR(0xf230)=0x556699aa;
  MX_SFR(0xf008)=0x180000;
  MX_SFR(0xf004)=0x100000;
  MX_SFR(0xf230)=0;
  MX_SFR(0x83004)=0x1000;
  /* Own all interrupt sources from reset. Configure priorities before IE. */
  MX_SFR(0x81060)=MX_SFR(0x81070)=MX_SFR(0x81080)=0;
  MX_SFR(0x81030)=MX_SFR(0x81040)=MX_SFR(0x81050)=0;
  for (u32 j=0;j<=8;j++) MX_SFR(0x81090+16*j)=0;
  MX_SFR(0x81000)=0x1000;
  if ((MX_SFR(0xf000)&0x180000)!=0x80000) status.fault |= INVALID;
  MX_SFR(8)=0x8000;
  if (!(MX_SFR(0)&0x8000)) status.fault |= INVALID;
#endif
  /* A watchdog restart must not resume OPERATE or a pending restart. */
  if (!(cause & (16|64))) {
    wdt_log.count=0;
    wdt_log.inverse=~0u;
    wdt_log.tag=WDT_TAG;
  }
  if (cause & 16) {
    u32 valid=wdt_log.tag==WDT_TAG && wdt_log.count==~wdt_log.inverse;
    /* Fail closed if reset interrupted the counter update. */
    u32 count=valid && !wdt_log.count ? 1 : 2;
    wdt_log.count=count;
    wdt_log.inverse=~count;
    wdt_log.tag=WDT_TAG;
    status.fault |= count==1 ? 128u : 384u;
    return;
  }
  if (wdt_log.tag==WDT_TAG && wdt_log.count>=2) {
    status.fault |= 384u;
    return;
  }
  software_boot = !!(cause & 64);
  if (!software_boot) {
    if (tag==MX_TAG) status.fault |= LINK;
    return;
  }
  if (tag!=MX_TAG || !handoff.mine || !handoff.other ||
      handoff.mine!=~handoff.inv_mine || handoff.other!=~handoff.inv_other ||
      (cause & 0x93u)) {
    status.fault |= LINK;
    return;
  }
  warm_id = handoff.mine;
  expected_id = handoff.other;
#if ROLE == 1
  sim_out(131,warm_id);
#endif
}
__attribute__((noreturn,noinline)) static void mx_reset(u32 mine, u32 other) {
  handoff.mine=next_id(mine);
  handoff.other=next_id(other);
  handoff.inv_mine=~handoff.mine;
  handoff.inv_other=~handoff.other;
  handoff.tag=MX_TAG;
  __asm__ volatile ("sync" ::: "memory");
  /* Called only after the foreground has parked outputs. The read,
   * not the SET write, fires reset. Do not return if reset is delayed. */
  __asm__ volatile ("di\n\tehb" ::: "memory");
  MX_SFR(0xf604) = 0xd3; /* clear old EXTR/SWR/WDTO/BOR/POR before reset */
  MX_SFR(0xf230) = 0;
  MX_SFR(0xf230) = 0xaa996655u;
  MX_SFR(0xf230) = 0x556699aau;
  MX_SFR(0xf618) = 1;
  (void)MX_SFR(0xf610);
  for (;;) __asm__ volatile ("nop");
}
