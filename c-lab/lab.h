/* Startup Lab only. All registers below describe the emulator contract. */
#pragma once
#ifndef AUTONOMOUS
#define AUTONOMOUS 0
#endif
#ifndef STRICT_PEER
#define STRICT_PEER 0
#endif
typedef unsigned int u32;
typedef unsigned char u8;
_Static_assert(sizeof(u32) == 4, "MIPS32 required");

enum {
  BOOT,
  WAIT_POWER,
  SYNC,
  IDLE,
  GUARD,
  FILTER,
  ANTENNA,
  INDUCTOR,
  CAPACITOR,
  SETTLE,
  READY,
  TX,
  FAULT
};
enum {
  LINK = 1,
  POWER = 2,
  HOT = 4,
  PROTECT = 8,
  INVALID = 16,
  BUS = 32,
  PEER = 64
};
/* Keep the legacy PROTECT bit. Independent interlocks must never
 * become acknowledgeable just because a drive edge also occurred. */
#if AUTONOMOUS && ROLE == 1
#define HARD_PROTECT (PROTECT | 512u)
#define BRIDGE_SWR (PROTECT | 1024u)
#else
#define HARD_PROTECT PROTECT
#define BRIDGE_SWR PROTECT
#endif
/* An analog ratio trip has no INT3/INT4 cause. Only isolated RF trips
 * can be acknowledged. A second interlock must remain latched. */
static inline u32 rf_ack_allowed(u32 faults, u32 trips) {
  return AUTONOMOUS && ((faults==PROTECT && trips==1) ||
                        (faults==BRIDGE_SWR && !trips));
}
enum { GOOD = 1, OFF = 2, TRIP = 4, REQUEST = 8, GRANT = 16, KEYED = 32 };
enum { V_POWER, V_KHZ, V_KEY, V_MODEL, V_ENABLE, V_LOGIC, V_PA, V_TUNE };
enum { SMALL, TWO_K, TAURUS_1K };
struct report {
  u32 ms, state, fault, good, sent, received, permit, band, antenna, l, c,
      model;
};
extern volatile struct report status;
void tx_defer(u32 hold);
void queue_byte(u32 ch,u8 b);
u32 rx_lost(u32 ch);
void boot(void);
void on_timer(void);
void app_init(void);
void tune_tick(u32 flags);
void plateau_tick(u32 flags);
void bench_write(u32 addr, u8 value);
u32 app_flags(void);
void app_step(u32 flags);
void inhibit(void);
void fail(u32 cause);
void state(u32 next);
void hal_init(void);
void board_probe(void);
u32 board_fixture(void);
u32 protection_pending(void);
#if AUTONOMOUS && ROLE == 1
/* Constant indices reduce to a volatile SRAM access. Keep validation for
 * computed fields and route the bench latch through the existing driver. */
struct operating_store {
  u32 application[277], supervision[96];
};
extern volatile struct operating_store operating;
u32 local_read(u32);
void local_write(u32,u32);
/* Out-of-line copies generated for dynamic indices are guest-only. */
static inline u32 sim_read(u32) __asm__("operating_read");
static inline void sim_out(u32,u32) __asm__("operating_write");
static inline u32 sim_read(u32 k) {
  if (k < 277) return operating.application[k];
  if (k >= 928 && k < 1024) return operating.supervision[k-928];
  return local_read(k);
}
static inline void sim_out(u32 k,u32 v) {
  if (k < 277) operating.application[k]=v;
  else if (k >= 928 && k < 1024 && k != 1020) operating.supervision[k-928]=v;
  else local_write(k,v);
}
#elif AUTONOMOUS
u32 sim_read(u32 index) __asm__("local_read");
void sim_out(u32 index, u32 value) __asm__("local_write");
#else
u32 sim_read(u32 index);
void sim_out(u32 index, u32 value);
#endif
void uart(u8 byte);
void spi_send(u32 value);
u32 spi_read(void);
void lcd(u32 row, const char *s);
#if AUTO_GRAPHICS
/* Only the foreground publishes a new coherent scan. The ISR owns the
 * separate acquisition bank. Channels 6 and 7 come from the peer. */
extern u32 scan_values[9];
static inline u32 adc(u32 channel) {
  if (channel==6 || channel==7) return sim_read(33+channel-6);
  if (channel<=8) return scan_values[channel];
  status.fault|=INVALID;
  return 0;
}
#else
u32 adc(u32 channel);
#endif
/* CPU2 sends raw AN2. Taurus uses a centered sensor. CPU1 profile
 * numbers match the 37-entry board catalogue. Keep the raw SPI word. */
static inline u32 centered_current(void) {
#if AUTONOMOUS && ROLE == 1
  u32 id=sim_read(50);
  return id==6 || id==25 || id==28 || id==34 || id==35;
#else
  return 0;
#endif
}
static inline u32 current_tenths(void) {
  u32 n=adc(7);
#if AUTONOMOUS && ROLE == 1
  if (centered_current()) return n>512 ? (n-512)*8695/10000 : 0;
  return (n*8064+5000)/10000;
#else
  return n;
#endif
}
static inline u32 over_current(void) {
  u32 n=adc(7);
  if (!centered_current()) return n>=600;
  /* Compare against the conventional 600-count current, fail closed
   * at either rail even when that current is beyond the ADC span. */
  u32 delta=n>512 ? n-512 : 512-n;
  return !n || n>=1023 || delta*8695>=600*8064;
}
u32 pins(u32 port);
void gpio(u32 port, u32 mask, u32 high);
u32 keypad(void);
u32 ee_read(u32 addr);
#if AUTONOMOUS && ROLE == 1
int ee_ready(u32 address,u32 length);
int storage_ready(void);
void storage_idle(void);
#endif
void expander(u32 dev, u32 reg, u8 value);
void led(u32 bits);
u32 panel_lamps(void);
void panel_update(void);

extern u8 display_bytes[320];
u32 remote_key(void);
u32 remote_ready(void);
u8 remote_rx(void);
void remote_tx(u8 byte);

void atu_write(u32 addr,u8 value);
int memory_open(u32 f);
int memory_valid(void);
int memory_recall(int *l,int *c,int *side);
int memory_save(const int *bytes);
