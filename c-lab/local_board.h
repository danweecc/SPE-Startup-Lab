/* Autonomous bench build. All application state is in guest SRAM.
 * Preserve the WATCH field numbers during migration. No shared page. */
#if ROLE == 1
struct operating_store {
  u32 application[277], supervision[96];
};
static volatile struct operating_store local __attribute__((section(".local")));
static volatile u32 *field(u32 k) {
  if (k < 277) return local.application+k;
  if (k >= 928 && k < 1024) return local.supervision+(k-928);
  status.fault |= INVALID;
  return local.application;
}
u32 local_read(u32 k) { return *field(k); }
void local_write(u32 k,u32 v) { *field(k)=v; }
void local_init(void) {
  for (u32 i=0;i<277;i++) local.application[i]=0;
  for (u32 i=0;i<96;i++) local.supervision[i]=0;
  if (board_id[0]!=0x53504331 || board_id[1]>=37) status.fault|=INVALID;
  local_write(50,board_id[1]);
  local_write(61,1);
  local_write(63,1);
  local_write(151,1); /* Require a complete scan before declaring quiet. */
  local_write(133,2);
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
    local_write(139,1);
  }
}
static const u8 channels[]={0,1,2,3,4,5,8};
#else
void local_init(void) {}
void local_write(u32 k,u32 v) { (void)k; (void)v; }
static const u8 channels[]={0,1,2,8};
#endif
static volatile u32 acquired[9], generation;
static u32 sample[9], seen, timeout;
u32 voltage_generation(void) { return seen; }
void adc_start(void) {
  REG(0x9000)=0;
  REG(0x9050)=ROLE==1 ? 0x13f : 0x107;
  REG(0x9010)=0x402 | ((sizeof channels-1)<<2);
  REG(0x9020)=0x1f0e;
  REG(0x810f8)=8u<<24;
  REG(0x81044)=2;
  REG(0x81078)=2;
  REG(0x9000)=0x80e4;
}
#if ROLE == 1
static volatile u32 drive_generation;
static u32 drive_seen;
#endif
void adc_irq(void) {
  REG(0x81044)=2;
  u32 base=(REG(0x9010)&128) ? 0x9070 : 0x90f0;
  for (u32 i=0;i<sizeof channels;i++)
    acquired[channels[i]]=REG(base+16*i)&1023;
#if ROLE == 1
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
  for (u32 i=0;i<sizeof channels;i++) sample[channels[i]]=next[i];
  seen=n;
  timeout=0;
#if ROLE == 1
  u32 pulses=drive_generation;
  if (!(status.fault&BUS))
    local_write(151,sample[4]|sample[0]|sample[2]|(pulses!=drive_seen));
  drive_seen=pulses;
#endif
}
static u32 sensor(u32 ch) {
#if ROLE == 1
  /* The old virtual rail channels now come from the peer SPI report. */
  if (ch==6) return local_read(33);
  if (ch==7) return local_read(34);
#endif
  if (ch>8 || ch==6 || ch==7) { status.fault|=INVALID; return 0; }
  return sample[ch];
}
