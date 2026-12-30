/* Simulator-only CPU1. The ISR acknowledges just its own source.
 * Event records are in volatile guest memory, never in EEPROM. */
#include "lab.h"
#define SFR(x) (*(volatile u32 *)(0xbf880000u + (x)))
#define DEPTH 16
struct record {
  u32 seq, source, tick, end, freq, drive, forward, reflected, temp, mode, irq;
};
static volatile struct {
  u32 count, edges[2], lost;
  struct record entries[DEPTH];
} history __attribute__((section(".protection")));
/* Preserve the 44-byte event ABI. Bit 0 is IRQ origin. Other bits
 * classify drive reports in the foreground, never in the interrupt. */
enum { DRIVE_LONG=2, DRIVE_REPEAT=4, DRIVE_SHORT=8 };
#if AUTONOMOUS
/* Separate lifetime counts from the volatile record ring. The optional
 * virtual rig checkpoint owns persistence, never the amplifier EEPROM. */
static volatile u32 totals[4] __attribute__((section(".tripstats")));
static u32 recent, previous_event, extended;
static volatile u32 tick;
static void counted(u32 index) {
  if (totals[index] != 0xffffffffu) ++totals[index];
}
u32 protection_quiet_ms(void) {
  if (!extended) return 50;
  /* A new edge can arrive and clear between foreground samples. */
  return tick-previous_event < 500 ? 0xffffffffu : 250;
}
void protection_recovered(void) { extended = 0; }
#endif
static u32 open_id[2], last, previous_drive, have_drive;
static void classify(volatile struct record *v, u32 now, u32 closing) {
  if (v->source != 1) return;
  if (now-v->tick >= 200) v->irq |= DRIVE_LONG; /* 100 ms */
  else if (closing) v->irq |= DRIVE_SHORT;
#if AUTONOMOUS
  /* A persistent or repeated report also locks out idle re-arm.
   * TX and TUNE retain immediate shutdown, including isolated edges. */
  if ((v->irq & (DRIVE_LONG|DRIVE_REPEAT)) && !(sim_read(115)&1)) {
    sim_out(115,sim_read(115)|1);
    status.fault |= PROTECT;
    status.state = FAULT;
  }
#endif
}
static volatile u32 seen[2];
#if !AUTONOMOUS
static volatile u32 tick;
#endif
struct sample {
  u32 time, mode;
};
static volatile struct sample queue[2][DEPTH];
static volatile u32 overflow[2], produced[2];
u32 protection_pending(void) {
  return produced[0] != seen[0] || produced[1] != seen[1] || overflow[0] ||
         overflow[1];
}

void protection_init(void) {
#if AUTONOMOUS
  extern u32 resume_word(u32);
  for (u32 i=0; i<3; ++i) totals[i]=resume_word(8+i);
  totals[3]=0x54524950;
#endif
  SFR(0x1004) = 24;        /* INT3EP and INT4EP falling */
  SFR(0x10c8) = 24u << 24; /* IPC3 INT3 priority 6 */
  SFR(0x10d8) = 25u << 24; /* IPC4 INT4 priority 6, subpriority 1 */
  SFR(0x1034) = 0x88000;
  SFR(0x1068) = 0x88000;
}
void protection_edge(u32 cause) {
  SFR(0x1034) = cause == 1 ? 0x8000 : 0x80000;
  __asm__ volatile(".globl irq_ack_done\nirq_ack_done: nop" ::: "memory");
  status.permit = 0;
  gpio(5, 2, 1);
  u32 i = cause - 1, head = produced[i];
  ++history.edges[i];
  volatile struct sample *s = &queue[i][head % DEPTH];
  if (head - seen[i] >= DEPTH)
    ++overflow[i];
  else {
    s->time = tick + !!(SFR(0x1030) & 1);
    s->mode = sim_read(110);
    produced[i] = head + 1;
  }
}
void protection_tick(void) { ++tick; }
void protection_service(void) {
  u32 now = tick, low = (~pins(0) >> 14) & 3;
  u32 limit[2] = {produced[0], produced[1]};
  u32 irq = (limit[0] != seen[0]) | ((limit[1] != seen[1]) << 1);
  history.lost = overflow[0] + overflow[1];
  if (!sim_read(63)) {
    seen[0] = limit[0];
    seen[1] = limit[1];
    return;
  }
  if (history.lost) {
    status.fault |= HARD_PROTECT;
    status.state = FAULT;
  }
  u32 observed = irq | low;
  if (observed && (observed == 3 || sim_read(37) || sim_read(109) ||
                   sim_read(110) == 3 || adc(2))) {
    sim_out(115, sim_read(115) | observed);
    status.fault |= PROTECT;
    status.state = FAULT;
  }
  if (!(last | observed))
    return;
  for (u32 i = 0; i < 2; i++) {
    u32 bit = 1u << i;
    if (!i && open_id[i]) {
      volatile struct record *v = &history.entries[(open_id[i]-1)%DEPTH];
      if (v->seq == open_id[i]) classify(v,now,!(low & bit) || (irq & bit));
    }
    if (open_id[i] && (!(low & bit) || (irq & bit))) {
      volatile struct record *v = &history.entries[(open_id[i] - 1) % DEPTH];
      if (v->seq == open_id[i])
        v->end = now;
      open_id[i] = 0;
    }
    u32 n = limit[i] - seen[i], samples = n;
    if (!n && (low & bit) && !(last & bit))
      n = 1;
    while (n--) {
      volatile struct sample *s = &queue[i][seen[i] % DEPTH];
      u32 seq = ++history.count;
      volatile struct record *v = &history.entries[(seq - 1) % DEPTH];
      v->source = bit;
      v->tick = samples ? s->time : now;
      v->end = !n && (low & bit) ? 0 : now;
      v->freq = sim_read(108);
      v->drive = sim_read(122);
      v->forward = adc(2);
      v->reflected = adc(3);
      v->temp = adc(5);
      v->mode = samples ? s->mode : sim_read(110);
      if (samples && (s->mode == 3 || s->mode == 4)) {
        sim_out(115, sim_read(115) | bit);
        status.fault |= PROTECT;
        status.state = FAULT;
      }
      v->irq = !!samples;
#if AUTONOMOUS
      counted(i);
      if (!status.fault && v->tick-previous_event > 2000) extended=0;
      if (recent && v->tick-previous_event <= 2000) {
        counted(2);
        extended=1;
      }
      recent=1;
      previous_event=v->tick;
#endif
      if (!i) {
        if (have_drive && v->tick-previous_drive <= 2000) v->irq |= DRIVE_REPEAT;
        previous_drive=v->tick;
        have_drive=1;
        classify(v,now,n || !(low & bit));
      }
      if (samples)
        ++seen[i];
      v->seq = seq;
      if (!n && (low & bit))
        open_id[i] = seq;
    }
  }
  last = low;
}
