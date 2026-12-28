/* Simulator only. RX, validation, I2C and responses run in foreground.
 * SIM 137 is the virtual persistent-store handshake. RAM staging is not
 * shared with the settings target or the interrupted foreground stack. */
#include "profile.h"
struct layout {
  const u32 *fields, *slots;
  u32 count, ns, identity;
  const u32 *groups;
  u32 pages;
};
#include "build/transfer.inc"
#if AUTO_GRAPHICS
const u32 *const reply_checks=checks;
#endif
static u8 staged[STAGE_BYTES] __attribute__((section(".staging")));
static u8 rx[78], reply[78];
static u32 first, end, active, used, generation, rolling, last, writing;
enum { OK, CRC, STALE, DENIED, ORDER, BAD_RECORD, IO_ERROR };
static u32 crc(u32 c, u8 v) {
  return ((c << 8) ^ checks[(c >> 8) ^ v]) & 65535;
}
u32 telemetry_crc(u32 c,u8 v) { return crc(c,v); }
static u32 sum(const u8 *p, u32 n) {
  u32 c = 65535;
  while (n--)
    c = crc(c, *p++);
  return c;
}
static u32 get(const u8 *p, u32 n) {
  u32 v = 0;
  while (n)
    v = (v << 8) | p[--n];
  return v;
}
static void put(u8 *p, u32 v, u32 n) {
  while (n--) {
    *p++ = v;
    v >>= 8;
  }
}
static const struct layout *map(void) { return &layouts[sim_read(50)]; }
static u32 total(void) { return map()->count + 36 * map()->ns; }
static u32 field(u32 j) {
  const struct layout *m = map();
  if (j < m->count)
    return m->fields[j];
  j -= m->count;
  u32 record = j / 3, route = record / m->ns, slot = m->slots[record % m->ns];
  u32 ant = 1 + route % 6;
  return (65536 + (route / 6) * 32768 +
          (slot < 256 ? ant * 1024 + slot * 3
                      : 8192 + ant * 2048 + 3 * (slot - 256)) +
          j % 3);
}
static u32 mask(u32 j, u32 f) { return j < map()->count ? f >> 16 : 255; }
static u32 addr(u32 j, u32 f) {
  return f & (j < map()->count ? 65535 : 262143);
}
static void answer(u32 err, u32 n) {
#if WATCH && !AUTONOMOUS
  /* The WATCH host can deliver a full block in one foreground pass.
   * Leave LCD composition for the next pass, as for dashboard replies. */
  extern u32 dashboard_reply;
  dashboard_reply=1;
#endif
  reply[0] = rx[0];
  reply[1] = err;
  reply[2] = sim_read(50);
  reply[3] = ee_read(map()->identity);
  put(reply + 4, sim_read(131), 4);
  put(reply + 8, sim_read(132), 4);
  put(reply + 12, get(rx + 12, 2), 2);
  put(reply + 14, total(), 2);
  u32 c = sum(reply, n + 16);
  remote_tx('S');
  remote_tx('C');
  remote_tx(1);
  remote_tx(n + 18);
  for (u32 i = 0; i < n + 16; i++)
    remote_tx(reply[i]);
  remote_tx(c);
  remote_tx(c >> 8);
}
static int allowed_control(u32 frequency) {
  return (sim_read(133) & 2) &&
         (sim_read(110) == 1 ||
          (frequency && sim_read(110) == 7 && !sim_read(60))) &&
         !status.fault && !sim_read(37) && !adc(2) && !sim_read(42) &&
         !sim_read(109) && !sim_read(138) && !sim_read(111);
}
static int allowed(void) { return allowed_control(0) && sim_read(57); }
static u32 local;
#include "journal.h"
/* Local panel/ATU and lab editor requests share the same masked page map.
 * The bridge proposes a logical span in staging, never raw page addresses. */
#if AUTONOMOUS
static u32 read_at, read_count, read_pos;
/* AUTONOMOUS menu writes are sparse. Reserve a flag per logical field
 * in the idle staging area, never a new physical EEPROM allocation. */
int queue_settings(const struct edit *items,u32 n) {
  const struct layout *m=map();
  if (!sim_read(57) || writing || active || read_count || sim_read(145) ||
      sim_read(137) || sim_read(138) || sim_read(37) || status.fault ||
      m->count>sizeof(staged)/2 || n>80) return 2;
  if (!n) return 1;
  u32 lo=m->count, hi=0;
  for (u32 j=0;j<m->count;j++) staged[m->count+j]=0;
  for (u32 k=0;k<n;k++) {
    u32 a=items[k].addr, j=0;
    while (j<m->count && (m->fields[j]&65535)!=a) j++;
    if (j==m->count || a==m->identity) return 2;
    staged[j]=items[k].value;
    staged[m->count+j]=1;
    if (j<lo) lo=j;
    if (j>=hi) hi=j+1;
  }
  sim_out(146,hi);
  sim_out(147,3);
  sim_out(145,lo+1);
  return 4;
}
#endif
#if AUTONOMOUS
int queue_match(u32 address,u32 bank,u32 ant,u32 slot,const int *data) {
  const struct layout *m=map();
  if (writing || active || read_count || sim_read(145) || sim_read(137) ||
      bank>1 || !ant || ant>6 || !sim_read(57) || sim_read(138)) return 0;
  for (u32 i=0;i<m->ns;i++) if (m->slots[i]==slot) {
    u32 start=m->count+3*((bank*6+ant-1)*m->ns+i);
    for (u32 k=0;k<3;k++) {
      u32 j=start+k;
      if (addr(j,field(j))!=address+k) return 0;
      staged[j]=data[k];
    }
    sim_out(146,start+3);
    sim_out(147,1);
    sim_out(145,start+1);
    return 1;
  }
  return 0;
}
#endif
void config_tick(void) {
#if AUTONOMOUS
  if (read_count) {
    for (u32 k=0;k<12 && read_pos<read_count;k++,read_pos++) {
      u32 j=read_at+read_pos, f=field(j);
      if (!ee_ready(addr(j,f),1)) {
        if (status.fault&BUS) { answer(IO_ERROR,0); read_count=0; }
        return;
      }
      reply[16+read_pos]=ee_read(addr(j,f)) & mask(j,f);
    }
    if (read_pos==read_count) {
      answer(status.fault&BUS ? IO_ERROR : OK,read_count);
      read_count=0;
    }
    return;
  }
#endif
  if (!writing && sim_read(145)) {
    first = sim_read(145) - 1;
    end = sim_read(146);
    local = sim_read(147);
    sim_out(145, 0);
    active = 0;
    generation = sim_read(132);
    if (first >= end || end > total() || !local || local > (AUTONOMOUS ? 3 : 2)) {
      status.fault |= BUS;
      sim_out(137, 7);
      return;
    }
    journal_start(0);
    writing = 1;
  }
  if (!writing) {
    if (active && (!(sim_read(133) & 2) || status.ms - last > 2000 ||
                   generation != sim_read(132)))
      active = 0;
    return;
  }
  if (writing == 2) {
    u32 result = sim_read(137);
#if AUTONOMOUS
    if (local==3) {
      sim_out(58,result==2 ? 1 : 2);
      sim_out(117,1); /* re-read even after rollback */
    }
    if (result==2) {
      sim_out(132,generation+1);
      sim_out(117,1);
      result=4;
    }
#else
    if (result == 2)
      return;
#endif
    sim_out(137, 0);
    writing = active = 0;
    if (!local)
      answer(result == 4 ? OK : IO_ERROR, 0);
    local = 0;
    return;
  }

  int safe = local ? sim_read(57) && !status.fault && status.good >= 2 &&
                         !sim_read(138) &&
                         (local == 2 || (!sim_read(37) && !adc(2)))
                   : allowed();
  if (phase != CLEAR && (!safe || generation != sim_read(132)))
    abort_requested = 1;
  journal_step();
  if (phase == BROKEN) {
    status.fault |= BUS;
    sim_out(137, 7);
    return;
  }
  if (phase == DONE) {
    writing = 2;
    sim_out(137, abort_requested ? 3 : 2);
  }
}
int config_busy(void) { return writing != 0 || sim_read(145) != 0; }
void config_byte(u32 index, u8 byte, u32 n) {
#if AUTONOMOUS
  if (read_count || writing) return;
#endif
  rx[index] = byte;
  if (index + 1 < n)
    return;
  if (sim_read(50) >= PROFILE_COUNT)
    return;
  u32 op = rx[0], off = get(rx + 12, 2), len = n - 16;
  if (sum(rx, n - 2) != get(rx + n - 2, 2)) {
    answer(CRC, 0);
    return;
  }
  if (op == 0 && len == 0) {
    put(reply + 16, map()->count, 2);
    answer(OK, 2);
    return;
  }
  if (rx[1] != 1 || rx[2] != sim_read(50) ||
      rx[3] != ee_read(map()->identity) || get(rx + 4, 4) != sim_read(131) ||
      get(rx + 8, 4) != sim_read(132)) {
    answer(STALE, 0);
    return;
  }
  if (op == 1 && len == 0 && off < total()) {
    u32 count = total() - off;
    if (count > 60)
      count = 60;
#if AUTONOMOUS
    read_at=off;
    read_pos=0;
    read_count=count;
    return;
#endif
    for (u32 i = 0; i < count; i++) {
      u32 j = off + i, f = field(j);
      reply[16 + i] = ee_read(addr(j, f)) & mask(j, f);
    }
    answer(OK, count);
    return;
  }
  if (op == 6) {
    extern int direct_control(u32, u32);
    if (active || len != 5 || off || !allowed_control(rx[14] == 1))
      answer(DENIED, 0);
    else
      answer(direct_control(rx[14], get(rx + 15, 4)) ? OK : BAD_RECORD, 0);
    return;
  }
  if (op == 5) {
    active = 0;
    answer(OK, 0);
    return;
  }
  if (!allowed()) {
    active = 0;
    answer(DENIED, 0);
    return;
  }
  if (op == 2) {
    active = 0;
    first = off;
    end = total();
    if (len == 2) {
      end = off + get(rx + 14, 2);
      if (first < map()->count || end > total() || first >= end ||
          (first - map()->count) % 3 || (end - first) % 3) {
        answer(BAD_RECORD, 0);
        return;
      }
    } else if (off || len) {
      answer(BAD_RECORD, 0);
      return;
    }
    active = 1;
    used = off;
    rolling = 65535;
    generation = sim_read(132);
    last = status.ms;
    answer(OK, 0);
    return;
  }
  if (!active || off != used || generation != sim_read(132)) {
    answer(ORDER, 0);
    return;
  }
  last = status.ms;
  if (op == 3 && len && used + len <= end) {
    for (u32 j = 0; j < len; j++) {
      u8 v = rx[14 + j];
      staged[used] = v;
      if (used < map()->count) {
        if (v & ~mask(used, field(used)))
          goto invalid;
      } else if ((used - map()->count) % 3 == 2) {
        u8 l = staged[used - 2], c = staged[used - 1];
        if (!(l == 255 && c == 255 && v == 255) && (l > 127 || (v & 188)))
          goto invalid;
      }
      rolling = crc(rolling, v);
      used++;
    }
    answer(OK, 0);
    return;
  }
  if (op == 4 && len == 2 && used == end && get(rx + 14, 2) == rolling) {
    journal_start(0);
    writing = 1;
    sim_out(137, 1);
    return;
  }
invalid:
  active = 0;
  answer(BAD_RECORD, 0);
}
