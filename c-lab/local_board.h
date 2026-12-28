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
  local_write(1015,0x30021); /* timed transfers, fixed two-input test route */
  local_write(131,0x13100001+board_id[1]);
  local_write(255,2);
  /* No journal provisioning or storage authorisation at startup. */
}
static const u8 channels[]={2,3,4,0,1,5,8};
#else
void local_init(void) {}
void local_write(u32 k,u32 v) { (void)k; (void)v; }
static const u8 channels[]={1,2,0,8};
#endif
static u32 sample[9], next, waiting, timeout, voltage_seq;
u32 voltage_generation(void) { return voltage_seq; }
void scan_tick(void) {
  if (waiting) {
    if (!(REG(0x9000)&1)) {
      if (++timeout>=4) {
        status.fault |= BUS;
#if ROLE == 1
        local_write(151,1); /* A stopped scan cannot prove RF quiet. */
#endif
      }
      return;
    }
    u32 ch=channels[next];
    sample[ch]=REG(0x9070)&1023;
    if (ch==1) ++voltage_seq;
#if ROLE == 1
    if (!(status.fault&BUS) && (ch==8 || local_read(151)==0))
      local_write(151,sample[4]|sample[0]|sample[2]);
#endif
    next=(next+1)%sizeof channels;
  }
  waiting=1;
  timeout=0;
  REG(0x9040)=channels[next]<<16;
  REG(0x9008)=2;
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
