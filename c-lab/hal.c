#include "lab.h"
#if WATCH && ROLE == 1
#include "relay_lock.h"
#endif
#define REG(x) (*(volatile u32 *)(0xbf800000u + (x)))
/* Private virtual test ports. No board pin or physical address is inferred. */
#if WATCH && ROLE == 1
/* Virtual board descriptor provisioned before reset, independent of EEPROM. */
static const volatile u32 board_id[2+14*AUTONOMOUS] __attribute__((section(".identity"), used)) = {
    0,0,
#if AUTONOMOUS
    [4]=512u, /* raw stock bridge by default, before fixture provisioning */
#endif
};
#endif
#if AUTONOMOUS
#include "local_board.h"
#if ROLE == 1
u32 resume_word(u32 i) { return i<11 ? board_id[5+i] : 0; }
#endif
#else
/* No definition in strict CPU2. A live dependency fails at link time. */
#if !STRICT_PEER
u32 sim_read(u32 index) {
#if WATCH && ROLE == 1
  if (index == 50 && board_id[0] == 0x53504331) return board_id[1];
#endif
  return REG(0x70000 + 4 * index);
}
#endif
void sim_out(u32 index, u32 value) { REG(0x70000 + 4 * index) = value; }
#endif
u32 pins(u32 port) { return REG(0x86010 + 64 * port); }
void gpio(u32 port, u32 mask, u32 high) {
  REG((high ? 0x86028 : 0x86024) + 64 * port) = mask;
}
u8 display_bytes[320];
#if WATCH
static volatile struct ring {
  u32 head, tail, drops;
  u8 data[128];
} rings[2];
/* One foreground producer, one UART consumer. Never publish part of a reply. */
#if ROLE == 1
#define TX_SIZE 2048
#else
#define TX_SIZE 128
#endif
static volatile struct transmitter {
  u32 head, tail, rejected, peak;
#if !(AUTONOMOUS && ROLE == 1)
  u8 data[TX_SIZE];
#endif
} outgoing[2];
#if AUTONOMOUS && ROLE == 1
/* UART1 is disabled in AUTO CPU1. Keep an independent diagnostic queue.
 * The LAB and table-export path on U2 retains the full 2048-byte ring. */
static volatile u8 diagnostic_tx[128], dashboard_tx[TX_SIZE];
#define TX_CAP(ch) ((ch) ? TX_SIZE : 128u)
#define TX_DATA(ch,t) ((ch) ? dashboard_tx : diagnostic_tx)
#else
#define TX_CAP(ch) TX_SIZE
#define TX_DATA(ch,t) ((t)->data)
#endif
static u32 staged[2], rejected[2];
#if AUTO_GRAPHICS
/* Reserve one complete reply in the unpublished tail. The ISR may only
 * free space until tx_publish runs after foreground returns. */
volatile u8 *reply_ring(u32 size,u32 *start) {
  u32 at=outgoing[1].head+staged[1];
  if (size>TX_SIZE || at-outgoing[1].tail>TX_SIZE-size) {
    rejected[1]=1;
    return 0;
  }
  *start=at;
  staged[1]+=size;
  return dashboard_tx;
}
_Static_assert(TX_SIZE==2048,"telemetry ring mask");
#endif
void queue_byte(u32 ch, u8 b) {
  volatile struct transmitter *t = outgoing + ch;
  u32 at = t->head + staged[ch];
  if (at - t->tail >= TX_CAP(ch)) {
    rejected[ch] = 1;
    return;
  }
  TX_DATA(ch,t)[at % TX_CAP(ch)] = b;
  staged[ch]++;
}
/* CPU1 table export spans four passes. Publish it as one unit. */
static u32 defer_tx;
void tx_defer(u32 hold) { defer_tx = hold; }
void tx_publish(void) {
  if (defer_tx)
    return;
  for (u32 ch = 0; ch < 2; ch++) {
    volatile struct transmitter *t = outgoing + ch;
    if (rejected[ch]) {
      ++t->rejected;
      status.fault |= BUS;
    } else if (staged[ch]) {
      u32 h = t->head + staged[ch], depth = h - t->tail;
      if (depth > t->peak)
        t->peak = depth;
      t->head = h;
      u32 bit = ch ? 1024 : 1u << 28;
      REG(ch ? 0x81078 : 0x81068) = bit;
      REG(ch ? 0x81048 : 0x81038) = bit;
    }
    staged[ch] = rejected[ch] = 0;
  }
}
__attribute__((noinline)) void tx_handler(u32 ch) {
  volatile struct transmitter *t = outgoing + ch;
  u32 base = ch ? 0x6200 : 0x6000;
  u32 bit = ch ? 1024 : 1u << 28;
  for (u32 n = 0; n < 16 && t->tail != t->head; n++) {
    if (REG(base + 16) & 512)
      break;
    u32 pos = t->tail;
    REG(base + 32) = TX_DATA(ch,t)[pos % TX_CAP(ch)];
    t->tail = pos + 1;
  }
  if (t->tail == t->head) {
    REG(ch ? 0x81074 : 0x81064) = bit;
    REG(ch ? 0x81044 : 0x81034) = bit;
  }
}
__attribute__((noinline)) void rx_handler(u32 ch) {
  u32 base = ch ? 0x6200 : 0x6000;
  REG(ch ? 0x81044 : 0x81034) = ch ? 512 : 1u << 27;
  volatile struct ring *r = rings + ch;
  if(REG(base+16)&2){
    REG(base+20)=2;
    ++r->drops;
  }
  for (u32 n = 0; n < 16 && (REG(base + 16) & 1); n++) {
    u8 b = REG(base + 48);
    u32 h = r->head;
    if (h - r->tail >= 128) {
      ++r->drops;
      continue;
    }
    r->data[h % 128] = b;
    r->head = h + 1;
  }
}
void uart_irq(u32 ch) {
  u32 flags = REG(ch ? 0x81040 : 0x81030) & REG(ch ? 0x81070 : 0x81060);
  u32 rx = ch ? 512 : 1u << 27;
  if (flags & rx)
    rx_handler(ch);
  if (flags & (rx << 1))
    tx_handler(ch);
}
u32 rx_lost(u32 ch) {
  static u32 checked[2];
  volatile struct ring *r = rings + ch;
  if (checked[ch] == r->drops)
    return 0;
  checked[ch] = r->drops;
  r->tail = r->head;
  return 1;
}
u32 buffered(u32 ch) { return rings[ch].head != rings[ch].tail; }
u8 pop_byte(u32 ch) {
  volatile struct ring *r = rings + ch;
  u32 t = r->tail;
  u8 b = r->data[t % 128];
  r->tail = t + 1;
  return b;
}
u32 remote_ready(void) { return buffered(1); }
u8 remote_rx(void) { return pop_byte(1); }
#else
u32 remote_ready(void) { return REG(0x6210) & 1; }
u8 remote_rx(void) { return REG(0x6230); }
#endif
#if WATCH
void remote_tx(u8 byte) { queue_byte(1, byte); }
void uart(u8 byte) { queue_byte(0, byte); }
#else
void remote_tx(u8 byte) { REG(0x6220) = byte; }
void uart(u8 byte) { REG(0x6020) = byte; }
#endif
void spi_send(u32 value) { REG(0x5a20) = value; }
static u32 spi_take(void) {
  u32 sr=REG(0x5a10);
#if WATCH
  if (sr&64) {
    if (sr&1) (void)REG(0x5a20);
    REG(0x5a14)=64;
    status.fault |= LINK;
    return 0;
  }
#endif
  return (sr&1) ? REG(0x5a20) : 0;
}
#if AUTONOMOUS && ROLE == 1
/* Single ISR producer, single foreground consumer. No overwrite on backlog. */
static volatile u32 spi_queue[4], spi_head, spi_tail;
void spi2_irq(void) {
  REG(0x81044)=128;
  u32 word=spi_take(), next=(spi_head+1)&3;
  if (next==spi_tail) { status.fault |= LINK; return; }
  spi_queue[spi_head]=word;
  spi_head=next;
}
u32 spi_waiting(void) { return spi_tail!=spi_head; }
u32 spi_read(void) {
  if (spi_tail==spi_head) return 0;
  u32 word=spi_queue[spi_tail];
  spi_tail=(spi_tail+1)&3;
  return word;
}
#else
u32 spi_read(void) { return spi_take(); }
#endif
#if !AUTO_GRAPHICS
u32 adc(u32 channel) {
#if AUTONOMOUS
  return sensor(channel);
#else
  REG(0x9040) = channel << 16;
  REG(0x9008) = 2;
  return REG(0x9070);
#endif
}
#endif
#if !STRICT_PEER
u32 keypad(void) {
  static u32 previous;
  u32 k = 0;
#if WATCH && ROLE == 1
  if (board_id[0] == 0x53504331) {
    /* One column per millisecond, with a full interval for settling.
     * Require two matching sweeps. Reject chords until all keys release. */
    static const u8 keys[4][5] = {{1,2,3,4,0},{5,6,7,8,9},
                                  {10,0,11,12,13},{14,15,16,0,17}};
    static u32 column, stamp, found, prior, started;
    if (started && status.ms == stamp) return 0;
    stamp = status.ms;
    if (!started) {
      REG(0x860f8) = 0x3c00; /* release keypad columns through open drain */
      gpio(3, 0x3c00, 1);
      REG(0x860c4) = 0x3c00;
      REG(0x86048) = 0x7c00;
      gpio(3, 1024, 0);
      started = 1;
      return 0;
    }
    u32 rows = (~pins(1) >> 10) & 31;
    for (u32 j=0; j<5; j++)
      if (rows & (1u<<j))
        found = found || !keys[column][j] ? 255 : keys[column][j];
    gpio(3, 1024u << column, 1);
    column = (column + 1) & 3;
    gpio(3, 1024u << column, 0);
    if (column) return 0;
    k = found;
    found = 0;
    if (k == 255) previous = 255;
    if (k != prior) { prior = k; return 0; }
    if (previous && k) return 0;
  } else
#endif
    k = sim_read(V_KEY);
  u32 edge = k != previous ? k : 0;
  previous = k;
  return edge;
}
#endif
#if WATCH && ROLE == 1
/* Shared U9 outputs. Only the foreground and idle pump touch PMADDR. */
static u32 lamp_byte;
u32 panel_lamps(void) { return lamp_byte ? lamp_byte : 0xf8; }
void panel_update(void) {
  if (!sim_read(63))
    return;
  u32 mode = sim_read(110), id = sim_read(50), bits = 0xf8;
  /* These stock profiles omit the digital TX request during bypass PTT. */
  int suppress_bypass = id == 1 || id == 2 || (id >= 6 && id <= 8) ||
                        (id >= 16 && id <= 19) || id == 25 || id == 28 ||
                        (id >= 34 && id <= 36);
  if (status.fault || mode == 6)
    bits &= ~0x80u;
  else {
    if (mode == 2 || mode == 3)
      bits &= ~0x10u;
    if (mode == 3 ||
        (!suppress_bypass && (mode == 9 || (mode == 7 && sim_read(144)))))
      bits &= ~8u;
    if (mode == 8)
      bits &= ~0x20u;
    if (sim_read(109))
      bits &= ~0x40u;
  }
  if (bits == lamp_byte || (REG(0x7010) & 0x8000))
    return;
  lamp_byte = bits;
  /* Clock the latch with /DISPLAY deasserted. Preserve ON_ALIM. */
  REG(0x7020) = bits | 7;
  (void)REG(0x7040);
}
#endif
static void pmp(u32 address, u32 byte) {
#if WATCH && ROLE == 1
  address |= panel_lamps();
#endif
  REG(0x7020) = address;
  REG(0x7040) = byte;
}
#if WATCH && ROLE == 1
static u32 dirty[8], cursor;
void lcd(u32 row, const char *s) {
  if (row >= 8)
    return;
  for (u32 i = 0; i < 24; i++) {
    u8 b = *s ? *s++ - 32 : 0;
    u8 *p = display_bytes + 40 * row + i;
    if (*p != b) {
      *p = b;
      dirty[row] |= 1u << i;
    }
  }
}
void lcd_flush(void) {
  u32 budget = 16;
  for (u32 j = 0; j < 8 && budget; j++) {
    u32 row = cursor;
    cursor = (cursor + 1) % 8;
    if (!dirty[row])
      continue;
    u32 seek = 1;
    for (u32 i = 0; i < 24 && budget; i++) {
      if (!(dirty[row] & (1u << i))) {
        seek = 1;
        continue;
      }
      u32 addr = row * 40 + i;
      if (seek) {
        pmp(4, (3200 + addr) & 255);
        pmp(4, (3200 + addr) >> 8);
        pmp(5, 0x24);
        seek = 0;
      }
      pmp(4, display_bytes[addr]);
      pmp(5, 0xc0);
      dirty[row] &= ~(1u << i);
      budget--;
    }
  }
}
#else
void lcd(u32 row, const char *s) {
  u32 dest = 3200 + 40 * row;
  pmp(4, dest & 255);
  pmp(4, dest >> 8);
  pmp(5, 0x24);
  for (u32 i = 0; i < 24; i++) {
    display_bytes[row * 40 + i] = *s ? *s++ - 32 : 0;
    pmp(4, display_bytes[row * 40 + i]);
    pmp(5, 0xc0);
  }
}
#endif
void led(u32 bits) {
#if WATCH && ROLE == 1
  if (sim_read(63)) return; /* panel_update owns the combined board */
#endif
  REG(0x7020) = (bits & 31) << 3;
}
#if AUTONOMOUS && ROLE == 1
/* The output latch contains both K_OUT and seven inductors. */
static u32 coils, transfer;
static void write_bank(void) {
  REG(0x5008)=1;
  REG(0x5050)=66;
  REG(0x5050)=18;
  REG(0x5050)=coils | ((transfer&1)<<7);
  REG(0x5008)=4;
}
/* Read OLATA through the emulated MCP23017 register pointer. */
int expander_read(u32 dev, u32 reg) {
  REG(0x5008)=1;
  REG(0x5050)=dev<<1;
  REG(0x5050)=reg;
  REG(0x5008)=2;
  REG(0x5050)=(dev<<1)|1;
  REG(0x5008)=8;
  int a=REG(0x5060)&255;
  REG(0x5008)=4;
  return a;
}
int latch_a(void) { return expander_read(33,20); }
int park_output(void) {
  static u32 settling;
  if (!status.fault) return 0;
  if (transfer&2) {
    gpio(3,64,0);
    transfer&=1;
    settling=status.ms+14;
    return 0;
  }
  if (settling && (int)(status.ms-settling)<0) return 0;
  int a=latch_a();
  if (a!=latch_a()) return 0;
  coils=a&127;
  transfer=0;
  if (a&128) {
    write_bank();
    settling=status.ms+14;
    return 0;
  }
  return 1;
}
void transfer_command(u32 cmd) {
  /* Withdraw KIN first on return. Only one transition per call. */
  if ((cmd^transfer)==2) gpio(3,64,cmd&2);
  else if ((cmd^transfer)!=1) { status.fault|=INVALID; return; }
  if (!(cmd&2)) coils=latch_a()&127;
  transfer=cmd;
  if (!(cmd&2)) write_bank();
}
void route_input(void) {
  static u32 previous, changed;
  u32 want=1+local_read(41);
  if (status.fault || (pins(0)&0xc000)!=0xc000) {
    gpio(6,3,1);
    previous=changed=0;
    return;
  }
  if (previous==want && !changed) return;
  extern u32 transfer_gate_state(void);
  if (transfer || local_read(37) || local_read(151) || !local_read(1008) ||
      transfer_gate_state()) return;
  gpio(6,3,1);
  if (!changed || previous!=want) {
    previous=want;
    gpio(3,128,want==2);
    changed=status.ms+1;
    return;
  }
  if ((int)(status.ms-changed)<12) return;
  gpio(6,want,0);
  previous=want;
  changed=0;
}
#endif
void expander(u32 dev, u32 reg, u8 value) {
#if WATCH && ROLE == 1
  extern u32 protection_pending(void);
  if (protection_pending()) {
    status.fault |= HARD_PROTECT;
    status.state = FAULT;
    return;
  }
#endif
#if AUTONOMOUS && ROLE == 1
  if (dev==33 && reg==18) {
    coils=value&127;
    value=coils|((transfer&1)<<7);
  }
#endif
  REG(0x5008) = 1;
  REG(0x5050) = dev << 1;
  REG(0x5050) = reg;
  REG(0x5050) = value;
  REG(0x5008) = 4;
#if WATCH && ROLE == 1
  /* Direction setup cannot be a relay command. Reset must never depend
   * on the private supervisor word. */
  if ((reg == 18 || reg == 19) && sim_read(63))
    relay_command(dev, reg, value);
#endif
}
#if AUTONOMOUS
#include "mx_storage.h"
#else
u32 ee_read(u32 addr) {
  u32 dev = 0xa0 | ((addr >> 14) & 14);
  REG(0x5208) = 1;
  REG(0x5250) = dev;
  REG(0x5250) = (addr >> 8) & 127;
  REG(0x5250) = addr & 255;
  REG(0x5208) = 2;
  REG(0x5250) = dev | 1;
  u32 result = REG(0x5260);
  REG(0x5208) = 4;
  return result;
}
#endif
#if WATCH
/* Clear an already enabled MX watchdog after foreground work AND TX
 * publication. An interrupt-only loop cannot keep this watchdog alive. */
void watchdog_progress(void) {
  if (REG(0) & 0x8000u) REG(8) = 1;
}
#endif
#if AUTO_GRAPHICS
/* Stock CPU1 timer period and OC defaults. The display preview models
 * electrical duty only. Do not infer a driver polarity for real boards. */
void display_pwm(u32 cmd) {
  if (!cmd) {
    REG(0xa00)=0;
    REG(0xa10)=0;
    REG(0xa20)=3199;
    REG(0x3200)=REG(0x3400)=0;
    REG(0x3210)=REG(0x3410)=0;
    REG(0x3220)=2640;
    REG(0x3420)=3200;
    REG(0x860c4)=6;
    REG(0x3200)=REG(0x3400)=0x800e;
    REG(0xa00)=0x8000;
    return;
  }
  u32 reg=cmd<0xab ? 0x3220 : 0x3420;
  u32 v=REG(reg);
  u32 step=cmd<0xab ? 80 : 160;
  if (cmd==0xa8 || cmd==0xab) v=v>step ? v-step : 0;
  else v=v>=3200-step ? 3200 : v+step;
  REG(reg)=v;
}
#endif
void hal_init(void) {
#if AUTO_GRAPHICS
  display_pwm(0);
#endif
#if WATCH && ROLE == 1
  /* CPU1 register bring-up for the virtual board. No relay, pot or
   * transmitter command here. Bus completion is still modelled. */
#if AUTONOMOUS
  REG(0x86008)=0xc000; /* comparator inputs */
  REG(0x6200)=0;
  REG(0x6240)=77;  /* LAB UART2, high speed at nominal 36 MHz */
  REG(0x6210)=0x1400;
  REG(0x6200)=0x8008;
  gpio(3,192,0);
  gpio(6,3,1);
  REG(0x860c4)=192;
  REG(0x86184)=3;
#endif
  REG(0x5040) = 0x12;
  REG(0x5240) = 0x2e;
  REG(0x5000) = REG(0x5200) = 0x8000;
  gpio(6, 4096, 1); /* deselect before enabling SPI1 */
  REG(0x86184) = 4096;
  REG(0x5830) = 4;
  REG(0x5800) = 0x8520;
  REG(0x9060) = 0xfec0;
  REG(0x9010) = 0;
  REG(0x9020) = 0x1f02;
  REG(0x9000) = 0x80e0;
  REG(0x7010) = 0x2d3;
  REG(0x7050) = 1;
  REG(0x7000) = 0x8f20;
  REG(0x5a00) = 0xc0008a00u; /* framed 32-bit SPI2 slave */
#else
  REG(0x5a00) = 0x8000;
#endif
#if WATCH
#if AUTONOMOUS && ROLE == 1
  REG(0x5a20)=0; /* explicit idle until first master transfer */
  REG(0x81108)=12u<<24;
  REG(0x81044)=128;
  REG(0x81078)=128;
#endif
  REG(0x81118) = 16;
  REG(0x81078) = 512;
#if ROLE == 2
  REG(0x810f8) = 16;
  REG(0x81068) = 1u << 27;
#endif
#endif
}

#if !STRICT_PEER && !AUTONOMOUS
/* Only the synthetic CPU1 experiment uses this three-byte scratch area. */
void bench_write(u32 addr, u8 value) {
  if (addr < 0x300 || addr > 0x302)
    return;
  REG(0x5208) = 1;
  REG(0x5250) = 0xa0;
  REG(0x5250) = addr >> 8;
  REG(0x5250) = addr & 255;
  REG(0x5250) = value;
  REG(0x5208) = 4;
}

/* A separate, range-limited path for mode 4 virtual tuning records. */
void atu_write(u32 addr, u8 value) {
  if (addr < 0x10400 || addr >= 0x1d03c || sim_read(WATCH ? 71 : V_TUNE) != 4)
    return;
  REG(0x5208) = 1;
  REG(0x5250) = 0xa0 | ((addr >> 14) & 14);
  REG(0x5250) = (addr >> 8) & 127;
  REG(0x5250) = addr & 255;
  REG(0x5250) = value;
  REG(0x5208) = 4;
}
#endif
