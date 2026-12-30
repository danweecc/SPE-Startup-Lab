/* Autonomous CPU1. One owner, no spin on a busy bus. Each transition
 * consumes a completed event or launches a single I2C hardware action. */
enum { START_E=1, DEV_E, HI_E, LO_E, RESTART_E, READ_E, RCEN_E,
       DATA_E, WRITE_E, STOP_E, FINISH_E };
enum { LOAD_E=1, CACHE_E, JOURNAL_E, TEST_E };
static struct {
  volatile u8 *buf;
  u32 a, since, owner, op, state, pos, n, result;
} io;
static u8 settings_image[768];
static u32 loaded, missing, replacement;
/* The stock pair narrows the search. CPU1 checks its own EEPROM data
 * independently of the host preflight before declaring storage ready. */
static const struct {
  u8 address, count;
  struct { u8 code, profile; } candidate[8];
} revisions[] = {
#include "build/identity.inc"
};
static void identify_revision(void) {
  u32 id=board_id[1];
  if (id>=sizeof revisions/sizeof revisions[0]) { status.fault|=INVALID; return; }
  u32 value=settings_image[revisions[id].address], selected=255, matches=0;
  for (u32 k=0;k<revisions[id].count;k++) {
    if (revisions[id].candidate[k].code==value) {
      selected=revisions[id].candidate[k].profile;
      matches++;
    }
  }
  if (matches!=1 || selected!=id) status.fault|=INVALID;
}
static struct { u32 tag; u8 data[16]; } lines[8];

static u8 *resident(u32 a) {
  if (a<256) return settings_image+a;
  if (a>=0x7fc0 && a<0x8140) return settings_image+256+(a-0x7fc0);
  if (a>=0x8200 && a<0x8280) return settings_image+640+(a-0x8200);
  return 0;
}
static u8 *cached(u32 a) {
  u8 *p=resident(a);
  if (p) return p;
  for (u32 i=0;i<8;i++)
    if (lines[i].tag==(a|15)) return lines[i].data+(a&15);
  return 0;
}
int ee_ready(u32 a,u32 length) {
  if (a>=0x20000 || length>0x20000-a) { status.fault|=BUS; return 0; }
  while (length) {
    if (!cached(a)) {
      if (!missing) missing=a|15;
      return 0;
    }
    u32 part=16-(a&15);
    if (part>=length) return 1;
    length-=part;
    a+=part;
  }
  return 1;
}
u32 ee_read(u32 a) {
  u8 *p=cached(a);
  if (!p || loaded<sizeof settings_image) { status.fault|=BUS; return 255; }
  return *p;
}
static void begin_io(u32 owner,u32 op,u32 a,volatile u8 *buf,u32 n) {
  io.owner=owner; io.a=a; io.op=op; io.buf=buf; io.n=n;
  io.since=status.ms; io.pos=0; io.state=START_E; io.result=4;
}
static void pump_io(void) {
  /* Bound even the zero-latency lab peripheral. A real pending bit always
   * returns immediately. 16 data octets plus 4 address octets per slice. */
  u32 left=16;
  while (io.state && left) {
    u32 s=REG(0x5210);
    if ((s&0x4c0) || status.ms-io.since>=12) {
      REG(0x5204)=0x8000;
      io.state=0; io.result=6; status.fault|=BUS;
      return;
    }
    if ((s&0x4001) || (REG(0x5200)&31)) return;
    u32 dev=0xa0|((io.a>>14)&6);
    if ((s&0x8000) && (io.state==HI_E || io.state==LO_E ||
        io.state==RESTART_E || io.state==WRITE_E || io.state==RCEN_E)) {
      io.result=io.op==3 ? 5 : 6;
      io.state=STOP_E;
    }
    switch (io.state) {
    case START_E: REG(0x5208)=1; io.state=DEV_E; break;
    case DEV_E: REG(0x5250)=dev; io.state=HI_E; break;
    case HI_E:
      if (io.op==3) { io.state=STOP_E; break; }
      REG(0x5250)=(io.a>>8)&127; io.state=LO_E; break;
    case LO_E: REG(0x5250)=io.a&255; io.state=io.op==1 ? RESTART_E : WRITE_E; break;
    case RESTART_E: REG(0x5208)=2; io.state=READ_E; break;
    case READ_E: REG(0x5250)=dev|1; io.state=RCEN_E; break;
    case RCEN_E: REG(0x5208)=8; io.state=DATA_E; break;
    case DATA_E:
      if (!(s&2)) return;
      io.buf[io.pos++]=REG(0x5260);
      REG(0x5204)=32;
      REG(0x5208)=io.pos==io.n ? 48 : 16;
      io.state=io.pos==io.n ? STOP_E : RCEN_E;
      --left;
      break;
    case WRITE_E:
      if (io.pos==io.n) { io.state=STOP_E; break; }
      REG(0x5250)=io.buf[io.pos++]; --left; break;
    case STOP_E: REG(0x5208)=4; io.state=FINISH_E; break;
    case FINISH_E: io.state=0; break;
    }
  }
}
/* The idle path may advance a pending hardware byte. Completion and
 * ownership changes are confined to storage_tick. */
void storage_idle(void) { if (io.state) pump_io(); }
static void page_start(u32 owner,u32 op,u32 a,volatile u8 *buf) {
  begin_io(owner,op,a,buf,64);
  if ((a&63) || a>=0x20000 || op<1 || op>3) {
    io.state=0; io.result=6;
  }
}
#if PAGE_TEST
static u32 step,chip,attempts;
static void exercise(void) {
  volatile u8 *memory=(volatile u8 *)0xa0006000u;
  volatile u8 *copy=(volatile u8 *)0xa0005e00u;
  if (status.ms<180 || chip>=4 || status.fault) return;
  u32 op=1;
  if (step==1 || step==4) {
    for (u32 i=0;i<64;i++) memory[i]=copy[i]^(step==1?255:0);
    op=2; attempts=0;
  } else if (step==2 || step==5) op=3;
  page_start(TEST_E,op,chip*32768+0x7000,step ? memory : copy);
}
static void exercise_done(void) {
  volatile u8 *copy=(volatile u8 *)0xa0005e00u;
  if (io.result==5 && ++attempts<=20) return;
  if (io.result!=4) {status.fault|=BUS;return;}
  if (step==3 || step==6)
    for (u32 i=0;i<64;i++)
      if (io.buf[i]!=(copy[i]^(step==3?255:0))) {status.fault|=BUS;return;}
  if (++step==7) { step=0; local_write(954,++chip); }
}
#endif
int storage_ready(void) { return loaded==sizeof settings_image; }
void storage_tick(void) {
  if (!io.owner) {
    u32 op=local_read(141);
    if (op && op<=3) {
      u32 a=local_read(140);
      if (a>=0x40000 && a<0x42900) a-=0x34000;
      else if (a>=0xc000 && a<0xe900) a=0x20000;
      page_start(JOURNAL_E,op,local_read(57)?a:0x20000,(volatile u8 *)0xa0006000);
    } else if (!storage_ready()) {
      u32 a=loaded<256 ? loaded : loaded<640 ? loaded-256+0x7fc0 : loaded-640+0x8200;
      begin_io(LOAD_E,1,a,settings_image+loaded,64);
    } else if (missing) {
      lines[replacement].tag=0;
      begin_io(CACHE_E,1,missing&~15u,lines[replacement].data,16);
    }
#if PAGE_TEST
    else exercise();
#endif
  }
  if (!io.owner) return;
  pump_io();
  if (io.state) return;
  if (io.result==6) status.fault|=BUS;
  if (io.owner==JOURNAL_E) {
    /* Publish only completed page reads. The journal reads back every
     * written page before it can acknowledge a commit or rollback. */
    if (io.op==1 && io.result==4 && storage_ready()) {
      u8 *p=resident(io.a);
      if (p) for (u32 j=0;j<64;j++) p[j]=io.buf[j];
      for (u32 j=0;j<8;j++)
        if ((lines[j].tag&~63u)==io.a) lines[j].tag=0;
    }
    local_write(141,io.result);
  } else if (io.owner==LOAD_E && io.result==4) {
    loaded+=64;
    if (loaded==sizeof settings_image && (board_id[4]&1024u)) identify_revision();
  }
  else if (io.owner==CACHE_E && io.result==4) {
    lines[replacement].tag=missing; missing=0; replacement=(replacement+1)&7;
  }
#if PAGE_TEST
  else if (io.owner==TEST_E) exercise_done();
#endif
  io.owner=0;
}
