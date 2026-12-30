/* Private AUTO protocol. Nothing here grants drive or clears a fault.
 * 48/49 receipt, 51 idle challenge, 52/53 return authorization. */
#if AUTONOMOUS && ROLE == 1
static struct {
  u32 ticket[2], config[2], pending, since, last;
  u8 seq, slot, sampled, loaded;
} park __attribute__((section(".park")));
static void park_init(void) {
  volatile u8 *p=(volatile u8 *)&park;
  for (u32 i=0;i<sizeof park;i++) p[i]=0;
}
extern int latch_a(void);
extern int park_output(void);
static void startup_transfer(void) {
  if (!park.sampled) {
    park.sampled=1;
    if (latch_a()&128) fail(LINK);
  }
}
extern u32 resume_word(u32);
static void park_receive(u32 w) {
  if (!park.loaded && sim_read(38)==1 && !sim_read(56)) {
    park.loaded=1;
    for (u32 i=0;i<2;i++) {
      u32 ticket=resume_word(2*i);
      if (!ticket) continue;
      fail(LINK);
      if (sim_read(153) && (ticket>>16)==sim_read(160+i) &&
          sim_read(39+i)==resume_word(2*i+1)) {
        park.ticket[i]=ticket;
        park.config[i]=sim_read(39+i);
      }
    }
  }
  u32 t=w>>26, s=t&1;
  if ((t==48 || t==49) && !status.fault && sim_read(153)) {
    park.ticket[s]=w&0xffffff;
    park.config[s]=sim_read(39+s);
    park.pending=w;
  }
  if (!status.fault) return;
  if (transfer_gate_state() || sim_read(151) || adc(0) || adc(1) || adc(2) || adc(3) || adc(4) ||
      sim_read(37) || sim_read(992) || status.ms-park.last>12)
    park.since=0;
  if (t!=51 || (w&0x3ffff00)!=0x1770000 || park.seq==(w&255)) return;
  park.last=status.ms;
  park.seq=w&255;
  if (!park.since) park.since=status.ms;
}
static u32 park_reply(void) {
  if (!park.since || status.ms-park.since<30 || status.ms-park.last>10 ||
      transfer_gate_state() || sim_read(151) || !park_output()) return 0;
  u32 slot=park.slot++%6, side=slot/3;
  if (slot%3==0 && park.ticket[side])
    return ((33u+side)<<26)|park.config[side];
  if (slot%3==1)
    return (59u<<26)|SAFE_TAG|((sim_read(50)&63)<<14)|
           (sim_read(160)<<8)|(sim_read(161)<<11);
  return ((52u+side)<<26)|park.ticket[side];
}
#endif
