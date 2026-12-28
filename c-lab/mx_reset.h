/* PIC32MX3xx/4xx reset controller. No flash operation or boot marker. */
#pragma once
#define MX_SFR(offset) (*(volatile u32 *)(0xbf800000u + (offset)))
/* No EEPROM or program flash writes. The actual loader's preservation of
 * this NOLOAD section is unknown. An invalid warm record must inhibit. */
#define MX_TAG (0x53575230u + ROLE)
static volatile struct {
  u32 mine, other, inv_mine, inv_other, tag;
} handoff __attribute__((section(".retained"),used));
static u32 software_boot, expected_id, warm_id;
static u32 next_id(u32 id) { return id==0xffffffffu ? 1 : id+1; }
static void mx_resume(void) {
  u32 cause = MX_SFR(0xf600), tag = handoff.tag;
  handoff.tag = 0;
  /* A watchdog restart must not resume OPERATE or a pending restart. */
  if (cause & 16) {
    status.fault |= 128u;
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
