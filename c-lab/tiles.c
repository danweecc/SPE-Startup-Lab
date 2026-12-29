/* Replacement CPU1 only. 8 KiB T6963 layout in six-dot mode.
 * Two graphics pages at 0 and 2560, two text pages at 5120 and 5440,
 * emergency ROM text at 6144, 128 custom characters at 7168.
 * Only the idle scheduler calls lcd_pump. No waits in interrupts. */
#include "lab.h"
#define REG(x) (*(volatile u32 *)(0xbf800000u + (x)))
#define MODE REG(0x7010)
#define ADDR REG(0x7020)
#define DATA REG(0x7040)
enum {
  OFFLINE,
  INIT,
  RESERVE,
  IDLE_LCD,
  PLAN,
  UPLOAD,
  MAP,
  BITMAP,
  FLIP,
  ALERT,
  LOST
};
enum { TEXT = 1, GRAPH = 2, WARNING = 3 };
static struct {
  u8 glyph[128][8];
  struct { u8 valid:1, dirty:1, live:1, used:1; } flags[128];
  u8 target[320], shadow[2][320], index[256], next[128], hash[128];
} cache __attribute__((section(".tiles")));
static u32 phase, pos, visible, page, dest, valid_pages, victim, urgent, alarm;
static u32 until, submitted, rxphase, head, tail, auto_mode, full;
static const u8 *source;
static u32 op[40];
// Each graphics page can be several frames behind, including across text mode.
static u32 stale[2][2], mirror, meters;
static unsigned short columns[2][64], composing[64];
void tile_columns(u32 row, u32 groups) {
  composing[row] |= groups;
}

// Defer this work out of the final scan-line composition pass.
static u32 merge_due;
static void merge_columns(void) {
  merge_due = 0;
  for (u32 j = 0; j < 64; ++j) {
    columns[0][j] |= composing[j];
    columns[1][j] |= composing[j];
    composing[j] = 0;
  }
}

static void command(u32 v) { op[tail++] = 256 | v; }
static void arg(u32 n, u32 code) {
  op[tail++] = n & 255;
  op[tail++] = n >> 8;
  command(code);
}
static void block(u32 addr, const u8 *bytes, u32 len) {
  arg(addr, 0x24);
  if (len > 2)
    command(0xb0);
  for (u32 j = 0; j < len; j++) {
    op[tail++] = bytes[j];
    if (len <= 2)
      command(0xc0);
  }
  if (len > 2)
    command(0xb2);
}

static u8 dots(u32 i) {
  u32 x = i * 6;
  u32 j = x >> 3;
  u32 word = (u32)source[j] << 8;
  if ((x & 7) > 2)
    word |= source[j + 1];
  return (word >> (10 - (x & 7))) & 63;
}

static int tile(u32 i) {
  u8 g[8];
  u32 h = 0, ink = 0, base = i % 40 + i / 40 * 320;
  for (u32 j = 0; j < 8; j++) {
    g[j] = dots(base + 40 * j);
    h = (h * 33 + g[j]) & 255;
    ink |= g[j];
  }
  if (!ink)
    return 0;
  for (u32 k = cache.index[h]; k; k = cache.next[k - 1]) {
    u32 j = 0;
    while (j < 8 && cache.glyph[k - 1][j] == g[j])
      ++j;
    if (j == 8) {
      cache.flags[k - 1].used = 1;
      return 127 + k;
    }
  }
  for (u32 n = 0; n < 128; n++) {
    u32 k = victim;
    victim = (victim + 1) & 127;
    if (cache.flags[k].live || cache.flags[k].used)
      continue;
    if (cache.flags[k].valid) {
      u8 *link = &cache.index[cache.hash[k]];
      while (*link && *link != k + 1)
        link = &cache.next[*link - 1];
      *link = cache.next[k];
    }
    for (u32 j = 0; j < 8; j++)
      cache.glyph[k][j] = g[j];
    cache.hash[k] = h;
    cache.next[k] = cache.index[h];
    cache.index[h] = k + 1;
    cache.flags[k].valid = cache.flags[k].dirty = cache.flags[k].used = 1;
    return 128 + k;
  }
  return -1;
}

static void wake(void) {
  until = status.ms + 10;
  sim_out(252, phase == PLAN && !urgent ? 0 : phase);
}
static void finish(u32 kind) {
  visible = kind;
  page = dest;
  if (kind == GRAPH) {
    stale[page][0] = stale[page][1] = 0;
    for (u32 j = 0; j < 64; ++j) columns[page][j] = 0;
  }
  for (u32 i = 0; i < 128; i++)
    cache.flags[i].live = kind == TEXT ? cache.flags[i].used : 0;
  if (kind == TEXT)
    valid_pages |= 1u << page;
  phase = IDLE_LCD;
  sim_out(254, kind);
  if (kind != WARNING)
    sim_out(253, submitted);
  sim_out(252, urgent ? IDLE_LCD : 0);
}

/* Each transaction is indivisible only for display ordering. It is still
 * interruptible between any two MIPS instructions. */
static void schedule(void) {
  if (urgent) mirror = 0;
  if (urgent && phase >= PLAN && phase <= BITMAP) {
    // An abandoned map may have a partially updated shadow.
    valid_pages &= ~(1u << dest);
    phase = IDLE_LCD;
  }
  if (urgent && phase == IDLE_LCD) {
    urgent = 0;
    arg(6144, 0x40);
    command(0x94);
    phase = ALERT;
    return;
  }
  switch (phase) {
  case INIT:
    command(0x90);
    command(0x80);
    arg(40, 0x41);
    arg(40, 0x43);
    arg(3, 0x22);
    phase = RESERVE;
    pos = 0;
    return;
  case RESERVE: {
    static const char warning[] = "PROTECTION / PA INHIBITED";
    if (pos < 320) {
      u8 buf[32];
      for (u32 j = 0; j < 32; j++) {
        u32 t = pos + j - 127;
        buf[j] = t < sizeof(warning) - 1 ? warning[t] - 32 : 0;
      }
      block(6144 + pos, buf, 32);
      pos += 32;
      return;
    }
    phase = IDLE_LCD;
    if (!urgent)
      sim_out(252, urgent ? IDLE_LCD : 0);
    return;
  }
  case ALERT:
    finish(WARNING);
    return;
  case UPLOAD:
    while (pos < 128 && !(cache.flags[pos].used && cache.flags[pos].dirty))
      pos++;
    if (pos < 128) {
      block(7168 + pos * 8, cache.glyph[pos], 8);
      cache.flags[pos].dirty = 0;
      ++pos;
      return;
    }
    pos = 0;
    phase = MAP;
    return;
  case MAP: {
    u8 *shadow = cache.shadow[dest];
    u32 end = pos + 32;
    if (end > 320)
      end = 320;
    while (pos < end && (valid_pages & (1u << dest)) &&
           shadow[pos] == cache.target[pos])
      pos++;
    if (pos == 320) {
      arg(5120 + dest * 320, 0x40);
      if (visible != TEXT)
        command(0x94);
      phase = FLIP;
      return;
    }
    if (pos == end)
      return;
    u32 start = pos;
    while (pos < end && (!(valid_pages & (1u << dest)) ||
                         shadow[pos] != cache.target[pos])) {
      shadow[pos] = cache.target[pos];
      pos++;
    }
    block(5120 + dest * 320 + start, shadow + start, pos - start);
    return;
  }
  case BITMAP: {
    // 32-byte blocks overlap at most two 40-byte rows.
    for (u32 n = 0; n < 8 && pos < 2560; ++n) {
      u32 a = pos / 40, b = (pos + 31) / 40;
      if ((stale[dest][a >> 5] & (1u << (a & 31))) ||
          (stale[dest][b >> 5] & (1u << (b & 31)))) break;
      pos += 32;
      if (n == 7) return;
    }
    if (pos == 2560) {
      if (mirror) {
        stale[dest][0] = stale[dest][1] = 0;
        for (u32 j = 0; j < 64; ++j) columns[dest][j] = 0;
        mirror = 0;
        phase = IDLE_LCD;
        sim_out(252, 0);
        return;
      }
      arg(dest * 2560, 0x42);
      if (visible != GRAPH)
        command(0x98);
      phase = FLIP;
      return;
    }
    u32 row = pos / 40, offset = (pos % 40) / 4;
    u32 bits = columns[dest][row] >> offset;
    if (offset > 2) bits |= (u32)columns[dest][row+1] << (10-offset);
    bits &= 255;
    if (bits) {
      u32 begin = 4 * __builtin_ctz(bits);
      u32 len = 4 * (32 - __builtin_clz(bits)) - begin;
      u8 buf[32];
      for (u32 j = 0; j < len; j++) buf[j] = dots(pos + begin + j);
      block(dest * 2560 + pos + begin, buf, len);
    }
    pos += 32;
    return;
  }
  case FLIP:
    finish(full ? GRAPH : TEXT);
    // Warm the hidden page between meter samples. New work takes
    // priority after any queued bytes finish, with stale masks intact.
    if (full && meters && !urgent) {
      mirror = 1;
      dest ^= 1;
      pos = 0;
      phase = BITMAP;
      wake();
    }
    return;
  }
}

/* Called once per foreground pass. Keep the source buffer pinned during
 * the transfer. A trip can supersede an in-flight frame at a block boundary. */
int tile_pending(void) {
  if (merge_due) { merge_columns(); return 1; }
  if (!phase) {
    REG(0x7000) = 0x8f20;
    MODE = 0x02e3;
    REG(0x7050) = 1;
    for (u32 j = 0; j < 256; j++)
      cache.index[j] = 0;
    for (u32 j = 0; j < 128; j++)
      cache.flags[j].valid = cache.flags[j].live = 0;
    for (u32 j = 0; j < 64; ++j)
      columns[0][j] = columns[1][j] = 1023;
    stale[0][0] = stale[0][1] = stale[1][0] = stale[1][1] = ~0u;
    phase = INIT;
    wake();
  }
  if (phase == LOST)
    return 0;
  if (!status.fault) alarm=0;
  if (status.fault && !alarm) {
    alarm = urgent = 1;
    wake();
  }
  if (phase == PLAN && !urgent) {
    for (u32 j = 0; j < 10; j++) {
      int code = tile(pos);
      if (code < 0) {
        full = 1;
        pos = 0;
        phase = BITMAP;
        break;
      }
      cache.target[pos++] = code;
      if (pos == 320) {
        phase = UPLOAD;
        pos = 0;
        break;
      }
    }
    wake();
  }
  return (phase != IDLE_LCD && !mirror) || urgent;
}

void tile_submit(const u8 *buf, u32 frame, u32 lo, u32 hi, u32 layout) {
  if ((phase != IDLE_LCD && !mirror) || urgent)
    return;
  mirror = 0;
  source = buf;
  submitted = frame;
  dest = page ^ 1;
  for (u32 i = 0; i < 128; i++)
    cache.flags[i].used = 0;
  pos = full = 0;
  merge_due = 1;
  for (u32 i = 0; i < 2; ++i) {
    stale[i][0] |= lo;
    stale[i][1] |= hi;
  }
  full = visible == GRAPH && meters && layout == meters;
  meters = layout;
  phase = full ? BITMAP : PLAN;
  wake();
}

/* A posted PMDIN read returns the preceding result. Check BUSY at every
 * boundary, return on the first not-ready sample and time out off-line. */
void lcd_pump(void) {
  if (merge_due) { merge_columns(); return; }
  if (!phase || phase == LOST || (phase == PLAN && !urgent))
    return;
  if ((int)(status.ms - until) >= 0) {
    phase = LOST;
    sim_out(252, LOST);
    return;
  }
  if (head == tail) {
    head = tail = 0;
    schedule();
    if (!tail)
      return;
  }
  if (MODE & 0x8000)
    return;
  if (!rxphase) {
    ADDR = panel_lamps() | 5;
    (void)DATA;
    rxphase = 1;
  }
  if (MODE & 0x8000)
    return;
  if (rxphase == 1) {
    u32 mask = auto_mode ? 8 : 3;
    u32 s = DATA;
    if ((s & mask) != mask) {
      rxphase = 0;
      return;
    }
    rxphase = 2;
  }
  if (MODE & 0x8000)
    return;
  u32 v = op[head++];
  ADDR = panel_lamps() | (4 + (v >> 8));
  DATA = v & 255;
  if (v == 0x1b0)
    auto_mode = 1;
  if (v == 0x1b2)
    auto_mode = 0;
  rxphase = 0;
  until = status.ms + 10;
}

#if AUTO_GRAPHICS
/* Schedule once. Only drain queued transfers while the bus is ready.
 * Yield on a busy PMP, a deferred merge or the end of a run. */
void lcd_slice(void) {
  if (!sim_read(252) || phase==LOST) return;
  extern u32 dashboard_reply;
  /* A full reply may coincide with nested protection interrupts. Leave
   * one pass for the UART, never skip two pumps or an expired deadline. */
  static u32 yielded;
  if (dashboard_reply && !yielded && (int)(status.ms-until)<0) {
    yielded=1;
    return;
  }
  yielded=0;
  /* Two foreground passes can coincide when protection preempts the
   * timer. Keep the bus alive during fault logging and EEPROM unwind. */
  static u32 fault_passes;
  if (!status.fault) fault_passes=0;
  u32 quota=status.ms<32 ? 3 : 8;
  if (status.fault && fault_passes<2) {
    ++fault_passes;
    quota=1;
  }
  for (u32 i=0;i<quota;i++) {
    /* Always service the timeout even if BUSY never clears. */
    if (i && (MODE & 0x8000)) return;
    u32 planning=head==tail || merge_due;
    lcd_pump();
    if (planning || head==tail || phase==LOST) break;
  }
}
#endif
