/* Autonomous bench build. All application state is in guest SRAM.
 * Preserve the WATCH field numbers during migration. No shared page. */
#if ROLE == 1
#include "probe_cal.h"
#include "display_meter.h"
static struct display_meter display_samples;
u32 display_swr(u32 ant) { return meter_ratio(&display_samples,ant); }
volatile struct operating_store operating __attribute__((section(".local")));
static volatile u32 *field(u32 k) {
  if (k < 277) return operating.application+k;
  if (k >= 928 && k < 1024) return operating.supervision+(k-928);
  status.fault |= INVALID;
  return operating.application;
}
u32 local_read(u32 k) { return *field(k); }
void local_write(u32 k,u32 v) {
  *field(k)=v;
  /* Bench-only latch tap. No output driver or physical pin assignment. */
  if (k==1020) gpio(0,0x2000,v);
}
/* A clock fixture may continuously inject pulses in receive. A pickup
 * fixture must treat them as a veto, including with a dead AN4 channel. */
u32 counter_is_pickup(void) { return board_id[4]&256; }
/* Hypothetical dual-rail detector on the virtual fixture only.
 * RC2:RC1 = 10 quiet, 01 busy, otherwise no valid permission. */
u32 independent_rf_block(void) {
  return (board_id[4]&2048u) && (pins(2)&6u)!=4u;
}
void local_init(void) {
  for (u32 i=0;i<277;i++) operating.application[i]=0;
  for (u32 i=0;i<96;i++) operating.supervision[i]=0;
  if (board_id[0]!=0x53504331 || board_id[1]>=37) status.fault|=INVALID;
  local_write(50,board_id[1]);
  local_write(61,1);
  local_write(153,board_id[4]&1);
  local_write(160,(board_id[4]>>1)&7);
  local_write(161,(board_id[4]>>4)&7);
  local_write(63,1);
  local_write(151,1); /* Require a complete scan before declaring quiet. */
#if AUTO_GRAPHICS
  local_write(133,3);
  local_write(152,(board_id[4]>>7)&1);
#else
  local_write(133,2);
#endif
  local_write(968,1);
  local_write(988,3);
  local_write(936,1);
  local_write(1015,0x30000); /* No advertised routes until the table validates. */
  if (!board_id[3]) status.fault|=INVALID;
  local_write(131,board_id[3]);
  local_write(255,2);
  /* Only specially provisioned disposable test images may recover/write. */
  if (board_id[2]==0x4a4e4c31 && !status.fault) {
    local_write(57,1);
    local_write(106,1);
    local_write(1016,65536);
    local_write(139,1);
  }
}
static const u8 channels[]={0,1,2,3,4,5,8};
#else
void local_init(void) {}
void local_write(u32 k,u32 v) { (void)k; (void)v; }
extern u32 peer_aux(void);
static const u8 channels[]={0,1,2,3,4,5,8};
#endif
static volatile u32 acquired[9], generation;
#if AUTO_GRAPHICS
u32 scan_values[9];
#define sample scan_values
static u32 seen, timeout;
#else
static u32 sample[9], seen, timeout;
#endif
u32 voltage_generation(void) { return seen; }
void adc_start(void) {
  REG(0x9000)=0;
#if ROLE==1
  REG(0x9050)=0x13f;
  REG(0x9010)=0x402 | (6<<2);
#else
  REG(0x9050)=peer_aux() ? 0x13f : 0x107;
  REG(0x9010)=0x402 | ((peer_aux()?6:3)<<2);
#endif
  REG(0x9020)=0x1f0e;
  REG(0x810f8)=8u<<24;
  REG(0x81044)=2;
  REG(0x81078)=2;
  REG(0x9000)=0x80e4;
}
#if ROLE == 1
static volatile u32 drive_generation, input_generation;
static u32 input_seen;
static u32 drive_seen;
#endif
void adc_irq(void) {
  REG(0x81044)=2;
  u32 base=(REG(0x9010)&128) ? 0x9070 : 0x90f0;
#if ROLE==2
  if (!peer_aux()) {
    for (u32 i=0;i<3;i++) acquired[i]=REG(base+16*i)&1023;
    acquired[8]=REG(base+48)&1023;
  } else
#endif
  for (u32 i=0;i<sizeof channels;i++)
    acquired[channels[i]]=REG(base+16*i)&1023;
#if ROLE == 1
  if (acquired[4]) ++input_generation;
  if (acquired[0]|acquired[2]|acquired[4]) ++drive_generation;
#endif
  ++generation;
}
void scan_tick(void) {
  u32 n=generation;
  if (seen==n) {
    if (++timeout>=4) {
      status.fault|=BUS;
#if ROLE == 1
      local_write(151,1);
#endif
    }
    return;
  }
  /* Publish only a coherent scan, even if the ADC interrupts this copy. */
  u32 next[sizeof channels];
  for (u32 i=0;i<sizeof channels;i++) next[i]=acquired[channels[i]];
  if (generation!=n) {
    if (++timeout>=4) status.fault|=BUS;
    return;
  }
#if ROLE == 1
  u32 raw[4]={next[0],next[1],next[2],next[3]};
  u32 fref=1,rref=1;
  /* Only the two inhibited ATU bridges use this transfer function.
   * Leave external RF, thermal channels and ISR acquisition untouched. */
  if ((board_id[4]&512u) && local_read(109) && !next[4] &&
      local_read(1008) && local_read(988)==3 && !local_read(37)) {
    extern int probe_draining(void);
    if (local_read(1020) || probe_draining()) {
      if (!probe_reference(board_id[1],local_read(91),&fref,&rref) ||
          !calibrate_probe(board_id[1],local_read(91),next))
        status.fault |= INVALID;
    }
  }
  meter_scan(&display_samples,raw,local_read(109) ? 2 : 1,fref,rref);
#endif
  for (u32 i=0;i<sizeof channels;i++) sample[channels[i]]=next[i];
  seen=n;
  timeout=0;
#if ROLE == 1
  u32 pulses=drive_generation;
  if (!(status.fault&BUS))
    local_write(151,sample[4]|sample[0]|sample[2]|(pulses!=drive_seen));
  drive_seen=pulses;
  if (local_read(106)) {
    u32 inputs=input_generation;
    local_write(106,1+!!(inputs!=input_seen));
    input_seen=inputs;
    local_write(104,sample[2]);
    local_write(105,sample[3]);
    /* Detector fixture scales forward amplitude as 50 counts/sqrt(W). */
    u32 dw=(sample[0]*sample[0]+125)/250;
    local_write(1016,65536 | (dw ? dw : !!(sample[0]|sample[1]|sample[2]|sample[3])));
  }
#endif
}
#if AUTO_GRAPHICS
#undef sample
#else
static u32 sensor(u32 ch) {
#if ROLE == 1
  /* The old virtual rail channels now come from the peer SPI report. */
  if (ch==6) return local_read(33);
  if (ch==7) return local_read(34);
#endif
  if (ch>8 || ch==6 || ch==7) { status.fault|=INVALID; return 0; }
  return sample[ch];
}
#endif
