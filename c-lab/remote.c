/* UART2: small dashboard subset, independent of the internal SPI protocol. */
#include "profile.h"
#include "state.h"
static void header(u8 type) {
  for (int i = 0; i < 3; i++)
    remote_tx(0xaa);
  remote_tx(type);
}
static void checksum(u32 sum) {
  remote_tx(sum);
  remote_tx(sum >> 8);
}
static void report_status(void) {
  // Fixed-width simulated measurements. Only mode, TX, band, ANT and fault
  // vary.
  static const char text[] =
      ",13K,S,R,A,1,03,1a,0r,L,0000, 0.00, 0.00, 0.0, 0.0, 25,000,000,N,N,";
  u32 sum = 0;
  header(67);
  for (u32 i = 0; i < 67; i++) {
    u8 v = text[i];
#if WATCH
    if (i >= 1 && i <= 3)
      v = (sim_read(51) >> (8 * (i - 1))) & 255;
    v = reading(i, v);
    if (sim_read(63)) {
      u32 mode = sim_read(110);
      if (i == 22)
        v = "LMH"[sim_read(118) % 3];
      if (i == 5 && (mode == 2 || mode == 3))
        v = 'O';
      if (i == 7 && (mode == 3 || mode == 9))
        v = 'T';
    }
    if (i == 9 && sim_read(52) == 1)
      v = 'B';
    if (i == 11 && sim_read(41))
      v = '2';
#else
    if (i == 1 && status.model == TWO_K)
      v = '2';
    if (i == 2 && status.model != SMALL)
      v = '0';
    if (i == 3 && status.model == TAURUS_1K)
      v = 'T';
    if (i == 5 && !status.fault && sim_read(V_ENABLE))
      v = 'O';
#endif
    if (i == 7 && status.permit)
      v = 'T';
#if !WATCH
    if (i == 14 && status.band == 20)
      v = '5';
    if (i == 16 && status.antenna == 2)
      v = '2';
#endif
    if (i == 65 && status.fault) {
      v = 'A';
#if WATCH
      if (sim_read(63) && (sim_read(115) & 1))
        v = 'D';
      else if (sim_read(63) && (sim_read(115) & 2))
        v = 'S';
#endif
    }
    sum += v;
    remote_tx(v);
  }
  checksum(sum);
  remote_tx(',');
  remote_tx(13);
  remote_tx(10);
}
static void screen(void) {
  header(0x6a);
  remote_tx(1);
  remote_tx(149);
  remote_tx(254);
  remote_tx(1);
  u32 lamps = 0xf8;
#if WATCH
  if (sim_read(63))
    lamps = panel_lamps();
#endif
  remote_tx(lamps);
  u32 sum = 1 + lamps;
  for (u32 i = 0; i < 360; i++) {
    u8 v = i < 320 ? display_bytes[i] : 0;
    sum += v;
    remote_tx(v);
  }
  checksum(sum);
}
#if WATCH
/* Lab measurements only. Never expose or modify factory calibration. */
struct point {
  u32 watts, amps, drive;
};
static struct point table[12][3];
static void text_tx(const char *p) {
  while (*p)
    remote_tx(*p++);
}
static void decimal(u32 value, u32 width, u32 precision) {
  u32 p = 1;
  while (--width)
    p *= 10;
  while (p) {
    if ((precision == 1 && p == 1) || (precision == 2 && p == 10))
      remote_tx('.');
    remote_tx('0' + (value / p) % 10);
    p /= 10;
  }
}
static u32 export_row;
static void export_table(void) {
  static const char *labels[] = {"160m", "80m", "60m", "40m", "30m", "20m",
                                 "17m",  "15m", "12m", "10m", "6m",  "4m"};
  if (!export_row)
    text_tx(
        "BAND,PWOUT-L,IPA-L,PWIN-L,MUL-L,PWOUT-M,IPA-M,PWIN-M,MUL-M,PWOUT-H,"
        "IPA-H,PWIN-H,MUL-H\n");
  u32 stop = export_row + 3;
  for (u32 b = export_row; b < stop; b++) {
    text_tx(labels[b]);
    remote_tx(',');
    for (u32 l = 0; l < 3; l++) {
      struct point *p = &table[b][l];
      if (b != 2)
        decimal(p->watts, 4, 0);
      remote_tx(',');
      if (b != 2)
        decimal(p->amps, 3, 1);
      remote_tx(',');
      decimal(p->drive, 3, 0);
      text_tx(",0.00,");
    }
    remote_tx(10);
  }
  export_row = stop % 12;
  tx_defer(export_row);
  if (!export_row)
    remote_tx('S');
}
/* Private isolated service rehearsal. No path to the EEPROM bus. */
static void rehearsal(u32 cmd) {
  if (!sim_read(123))
    return;
  if (cmd >= 0x84 && cmd <= 0x87) {
    sim_out(124, cmd - 0x84);
    sim_out(126, 0);
  } else if (cmd == 0x93) {
    sim_out(125, sim_read(126));
  } else {
    u32 increment = cmd == 0x88   ? 1000
                    : cmd == 0x89 ? 100
                    : cmd == 0x91 ? 10
                                  : 1;
    sim_out(126, (sim_read(126) + increment) & 65535);
  }
}
static void short_report(u32 cmd) {
  header(2);
  if (cmd == 0x81) {
    u32 v = sim_read(121) & 7;
    remote_tx(253);
    remote_tx(2);
    remote_tx(v);
    remote_tx(v + 2);
  } else {
    u32 number =
        sim_read(123) ? sim_read(126) : (ee_read(0xc6) << 8) | ee_read(0xc5);
    if (!sim_read(123) && number > 9999)
      number = 9999;
    u32 hi = number >> 8, lo = number & 255;
    remote_tx(hi);
    remote_tx(lo);
    remote_tx(hi + lo);
    if (hi + lo > 255)
      remote_tx(1);
    remote_tx(13);
    remote_tx(10);
  }
}
#endif
#if WATCH
u32 dashboard_reply;
#endif
u32 remote_key(void) {
#if WATCH
  if (sim_read(63) && sim_read(110) == 3 && status.band && status.band <= 12 &&
      adc(2)) {
    struct point *p = &table[status.band - 1][sim_read(118) % 3];
    u32 f = adc(2);
    p->watts = (f * f + 256) / 512;
    p->amps = current_tenths();
    p->drive = sim_read(122);
  }
#endif
  static u32 n, cmd;
#if WATCH
  static u32 address, sum, since;
  if (export_row) {
    export_table();
    return 0;
  }
  if (rx_lost(1)) {
    n = 0;
    status.fault |= BUS;
    return 0;
  }
  if (n && status.ms - since > 100)
    n = 0;
#endif
  for (int i = 0; i < 24 && remote_ready(); i++) {
    u8 b = remote_rx();
#if WATCH
    since = status.ms;
    static u32 size, pos;
    if (n == 31) {
      n = 0;
      if (b >= 16 && b <= 76) {
        size = b;
        pos = 0;
        n = 32;
      }
      continue;
    }
    if (n == 32) {
      extern void config_byte(u32, u8, u32);
      config_byte(pos++, b, size);
      if (pos == size) {
        n = 0;
        return 0;
      }
      continue;
    }
    if (n == 3 && b == 0xb0 && sim_read(63) && (sim_read(133) & 2)) {
      n = 31;
      continue;
    }
    /* Five data bytes are accepted only for the IP display form of 94.
     * Consume an entire frame before changing any displayed value. */
    if (n == 3 && b == 5 && sim_read(63)) {
      n = 6;
      address = sum = 0;
      continue;
    }
    if (n >= 6) {
      if (n == 6)
        cmd = b;
      else if (n <= 10)
        address |= (u32)b << (8 * (n - 7));
      else {
        n = 0;
        if (cmd == 0x94 && b == (sum & 255)) {
          sim_out(127, address);
          short_report(cmd);
          return 0;
        }
        continue;
      }
      sum += b;
      n++;
      continue;
    }
#endif
    if (n < 3)
      n = b == 0x55 ? n + 1 : 0;
    else if (n == 3)
      n = b == 1 ? 4 : b == 0x55 ? 3 : 0;
    else if (n == 4) {
      cmd = b;
      n++;
    } else {
      n = 0;
      if (b != cmd)
        continue;
#if WATCH
      if (cmd==0x80 || cmd==0x90) dashboard_reply=1;
#endif
#if AUTO_GRAPHICS
      if (cmd==0xa8 || cmd==0xa9 || cmd==0xab || cmd==0xac) {
        extern void display_pwm(u32);
        display_pwm(cmd);
        return 0;
      }
#endif
      if (cmd == 0x90)
        report_status();
      else if (cmd == 0x80)
        screen();
#if WATCH
#if AUTONOMOUS
      else if ((sim_read(1015)&0x10000) && (sim_read(133)&2) && cmd==0xad) {
        extern void sensor_report(void);
        sensor_report();
      }
#endif
      else if ((sim_read(1015)&0x10000) && (sim_read(133)&2) && cmd==0xa5) {
        extern void boot_report(void);
        boot_report();
      } else if ((sim_read(1015)&0x10000) && (sim_read(133)&2) &&
                 (cmd==0xa6 || cmd==0xa7) && sim_read(110)==5)
        return cmd;
      else if (sim_read(63) && (sim_read(133) & 2) && cmd >= 0xa0 &&
               cmd <= 0xa4)
        telemetry(cmd);
      else if (sim_read(63) && (cmd == 0x81 || cmd == 0x94))
        short_report(cmd);
      else if (sim_read(63) &&
               ((cmd >= 0x84 && cmd <= 0x89) || (cmd >= 0x91 && cmd <= 0x93)))
        rehearsal(cmd);
      else if (sim_read(63) && cmd == 0x99)
        export_table();
      else if (sim_read(63) && (cmd == 0x82 || cmd == 0x83))
        return cmd;
      else if ((sim_read(63) && (cmd >= 2 && cmd <= 14)) ||
               (cmd >= 15 && cmd <= 17 && sim_read(55)) || cmd == 12 ||
               cmd == 1 || cmd == 4 || cmd == 0x81) {
#else
      else if (cmd == 4 || cmd == 0x81) {
#endif
        header(1);
        remote_tx(cmd);
        remote_tx(cmd);
        return cmd;
      }
      return 0;
    }
  }
  return 0;
}
