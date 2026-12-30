/* Portable monochrome renderer. One scan line per guest foreground pass. */
#if AUTONOMOUS
extern unsigned int derate_reason;
#endif
#include "state.h"
#include "relay_lock.h"
#if AUTONOMOUS
static u32 transfer_notice;
#endif
#include "glyph_row.h"

#include "build/panel.inc"
static Operating view;
extern u32 display_page;
static u32 page;
static char menu_lines[6][25];
static u8 panel[2][1920] __attribute__((section(".panel")));
static u32 y, back, frame, drive, committing, manual, inverted;
static u32 explorer, fields[8], editing, peer_reason;
static char edit_line[85];
static u8 *line;
static void pixel(u32 x) {
  if (x < 240)
    line[x / 8] ^= 128 >> (x & 7);
}
static void text(u32 x, u32 top, const char *s) {
  if (y - top >= 7)
    return;
  for (; *s; s++, x += 6) {
    u8 row = font6[8 * (*s - 32) + y - top];
    glyph_row(line,x,row);
  }
}
static void number(u32 x, u32 top, u32 v, u32 width, u32 places, u32 n) {
  /* Keep the original field centres. Rasterize smaller outlines in the
   * build step so the foreground still draws just one scan line. */
  u32 h = n == 4 ? D4_H : D3_H, w = n == 4 ? D4_W : D3_W;
  top += (7*n - h) / 2;
  if (y - top >= h)
    return;
  u32 pitch = w + n;
  x += width * (6*n - pitch) / 2;
  u32 div = 1;
  for (u32 i = 1; i < width; i++)
    div *= 10;
  u32 started = 0;
  for (u32 i = width; i; i--, x += pitch, div /= 10) {
    if (i == places) {
      if (y - top >= h - n)
        for (u32 k = 0; k < n; k++)
          pixel(x + k);
      x += 2 * n;
    }
    u32 digit = v / div % 10;
    started = started || digit || i <= places + 1;
    if (!started)
      continue;
    u32 row = (n == 4 ? digits4 : digits3)[digit * h + y - top];
    for (u32 j = 0; j < w; j++)
      if (row & (1u << j))
        pixel(x + j);
  }
}
static void small(u32 x, u32 top, u32 value, u32 len, u32 places) {
  if (y - top >= 7)
    return;
  char b[12];
  b[len + !!places] = 0;
  for (u32 i = 0; i < len; i++) {
    b[len - 1 - i + (i < places)] = '0' + value % 10;
    value /= 10;
  }
  if (places)
    b[len - places] = '.';
  text(x, top, b);
}
/* Two segmented, linear scales. Keep labels outside the bars. */
static void bar(u32 top,u32 value,u32 limit) {
  u32 row=y-top;
  if (row>=9) return;
  /* Fourteen identical 7x9 cells on a nine-dot pitch. Restart the
   * dot grid in each cell so both edges stay in the same place. */
  u32 filled=value>=limit ? 14 : (14*value+limit/2)/limit;
  for (u32 i=0;i<14;i++) {
    if (i>=filled && (row&1)) break;
    for (u32 x=0;x<7;x+=i<filled?1:2)
      pixel(39+9*i+x);
  }
}
static void meters(const u32 *v,u32 warning) {
  u32 bypass=v[MODE]==9 || v[MODE]==1;
  u32 max=bypass?100:v[PROFILE_ID]==25?1000:
    (v[MODEL]&255)=='2'?2000:v[MODEL]==0x4b3331?1300:1500;
  u32 ratio=v[SWR_ANT];
  text(3,16,"WATTS");
  bar(14,v[WATTS],max);
  /* Use the existing six-dot font in the gap between meter tracks.
   * Labels follow the bypass range as well as all four PA ratings. */
  if (y-24 < 7) {
    text(39,24,"0");
    text(93,24,max==100?"50":max==1000?"500":max==1300?"650":
         max==1500?"750":"1000");
    text(141,24,max==100?"100":max==1000?"1000":max==1300?"1300":
         max==1500?"1500":"2000");
  }
  number(166,10,v[WATTS],4,0,3);
  text(3,38,"SWR");
  bar(36,ratio>100?ratio-100:0,200);
  if (y-46 < 7) {
    text(39,46,"1.0");
    text(93,46,"2.0");
    text(147,46,"3.0");
  }
  if (!v[WATTS] || !ratio) text(195,38,"--.--");
  else if (ratio>999) text(192,38,">9.99");
  else number(176,32,ratio,3,2,3);
  if (warning) {
    text(3,56,v[TRIP_BITS]==1 ? "OVERDRIVE" : "HIGH SWR");
    text(74,56,"PA OFF / RELEASE RF");
  } else {
    text(3,56,v[MODE]==3?"TX":v[MODE]==9?"BYPASS":v[MODE]==2?"OPERATE":
              v[MODE]==7?"HOLD":"STANDBY");
    small(56,56,v[FREQ]/1000,5,3);
    text(94,56,"MHz");
    text(124,56,"ATU");
    if (v[WATTS] && v[SWR_ATU]) small(147,56,v[SWR_ATU],4,2);
    else text(147,56,"--.--");
    small(202,56,v[TEMP],3,0);
    text(224,56,"C");
  }
}
static void render(const u32 *v) {
  u32 tx = v[MODE] == 3 || v[MODE] == 9, rf = tx || v[MODE] == 4;
#if AUTONOMOUS
  if (transfer_notice && !v[FAULTS]) {
    text(6, 2, "RF WARNING");
    text(6, 17, transfer_notice & RF_IN_TRAVEL ? "RF DURING RELAY TRAVEL" :
                transfer_notice & RF_NO_PERMIT ? "NO RF QUIET PERMIT" :
                transfer_notice & RF_COUNTER_ONLY ? "COUNTER RF / NO INPUT ADC" :
                transfer_notice & RF_INPUT_LOST ? "OUTPUT / NO INPUT SENSE" :
                "RF STILL PRESENT");
    text(6, 33, "CHECK EXCITER AND RF INPUT");
    text(6, 49, "RELEASE PTT AND STOP RF");
    return;
  }
#endif
  if (explorer >= 1 && explorer <= 4 && v[MODE] == 1 && !v[FAULTS] &&
      !committing) {
    if (editing) {
      text(5, 1, "EDIT / UNSAVED");
      char a[33], b[36];
      a[32] = b[35] = 0;
      for (u32 j = 0; j < 32; j++)
        a[j] = edit_line[j];
      for (u32 j = 0; j < 35; j++)
        b[j] = edit_line[32 + j];
      text(5, 14, a);
      text(5, 27, b);
      text(5, 36, edit_line + 67);
      text(5, 54, "< > VALUE  SET NEXT  DISPLAY DISCARD");
      return;
    }
    const char *labels[] = {"ANTENNA ASSIGNMENTS", "ATU MEMORY", "CAT POWER",
                            "DIAGNOSTICS"};
    if (y < 10 || y == 49)
      for (u32 i = 0; i < 30; i++)
        line[i] = 255;
    text(5, 1, labels[explorer - 1]);
    small(205, 1, explorer, 1, 0);
    text(212, 1, "/4");
    if (explorer != 4) {
      text(5, 14, explorer == 3 ? "INPUT" : fields[7] ? "BANK" : "INPUT");
      small(42, 14, fields[0], 1, 0);
      if (explorer == 2) {
        text(60, 14, "ANT");
        small(85, 14, fields[1], 1, 0);
        small(110, 14, fields[2], 5, 0);
        text(142, 14, "-");
        small(151, 14, fields[3], 5, 0);
        text(190, 14, "kHz");
        if (fields[4] == 255)
          text(6, 32, "EMPTY");
        else {
          text(6, 32, "L");
          small(20, 32, fields[4], 3, 0);
          text(66, 32, "C");
          small(80, 32, fields[5], 4, 0);
          text(130, 32, "SIDE BIT");
          small(187, 32, fields[6], 1, 0);
        }
      } else {
        text(75, 14, "BAND");
        const char *names[] = {"160m", "80m", "40m", "30m", "20m", "17m",
                               "15m",  "12m", "10m", "6m",  "60m", "4m"};
        text(110, 14, fields[1] < 12 ? names[fields[1]] : "---");
        if (explorer == 3) {
          text(5, 30, "LOW");
          text(82, 30, sim_read(50) == 25 ? "FULL" : "MID");
          if (sim_read(50) != 25)
            text(159, 30, "MAX");
          for (u32 j = 0; j < (sim_read(50) == 25 ? 2 : 3); j++)
            small(31 + j * 77, 30, fields[j + 2], 3, 0);
          text(5, 40, "EFFECTIVE CAT VALUES");
        } else {
          text(5, 30, "PORTS");
          for (u32 j = 0; j < 3; j++)
            if (fields[2 + j] != 255)
              small(50 + 24 * j, 30, fields[2 + j], 1, 0);
          text(134, 30, "SLOT");
          small(172, 30, fields[5], 1, 0);
        }
      }
    } else {
      text(5, 15, "PA LOCK");
      text(72, 15, "TRIPS");
      small(114, 15, v[TRIP_BITS], 1, 0);
      text(145, 15, "TEMP");
      small(183, 15, v[TEMP], 3, 0);
      text(205, 15, "C");
      text(5, 32, "SUPPLY");
      small(55, 32, v[VOLTS], 3, 1);
      text(85, 32, "V");
      text(120, 32, "CURRENT");
      small(170, 32, v[AMPS], 3, 1);
      text(202, 32, "A");
    }
    text(5, 54, "< > PAGE");
    if (explorer != 4)
      text(72, 54, "SET NEXT");
    text(154, 54, "DISPLAY EXIT");
    return;
  }
  if (v[MODE] == 8 && !v[FAULTS] && !committing) {
    if (y < 10 || (y >= 28 && y <= 43))
      for (u32 i = 0; i < 30; i++)
        line[i] = 255;
    text(6, 1, menu_lines[0]);
    text(6, 16, menu_lines[1]);
    text(24, 32, menu_lines[2]);
    if (menu_lines[0][0] == 'E' ||
        (menu_lines[0][1] == 'E' && menu_lines[0][2] == 'T')) {
      text(6, 32, "<");
      text(228, 32, ">");
    }
    text(6, 52, menu_lines[4]);
    if (menu_lines[0][0]!='C') text(151, 52,
         menu_lines[0][0] == 'S' && menu_lines[0][1] == 'A' ? "SET = SAVE"
                                                            : "SET = NEXT");
    return;
  }
  if (y < 9) {
    for (u32 i = 0; i < 30; i++)
      line[i] = 255;
    text(6, 0, tx ? "TX" : v[MODE] == 4 ? "TU" : "RX");
    static const char *const bands[] = {"---", "160", "80m", "60m", "40m",
                                        "30m", "20m", "17m", "15m", "12m",
                                        "10m", "6m",  "4m"};
    text(30, 0, bands[v[BAND] <= 12 ? v[BAND] : 0]);
    text(60, 0, "IN");
    small(78, 0, v[INPUT], 1, 0);
    text(96, 0, "ANT");
    small(120, 0, v[ANT], 1, 0);
    text(144, 0, v[ATU] ? "ATU ON" : "BYPASS");
    if (v[MODE] == 9) {
      text(202, 0, "STBY");
      return;
    }
    text(204, 0,
         v[POWER_IDX] == 2 ? "MAX"
         : v[POWER_IDX]    ? (sim_read(50) == 25 ? "FULL" : "MID")
                           : "LOW");
    return;
  }
  if (rf_ack_allowed(v[FAULTS],v[TRIP_BITS])) {
    meters(v,1);
    return;
  }
  if (v[FAULTS] || v[MODE] == 6) {
    text(6, 16, "PROTECTION / PA INHIBITED");
    text(6, 30,
         v[TRIP_BITS] == 3   ? "DRIVE AND SWR"
         : v[TRIP_BITS] == 2 ? "HIGH SWR"
         : v[TRIP_BITS] == 1 ? "OVERDRIVE"
         : AUTONOMOUS && v[FAULTS]==BRIDGE_SWR ? "HIGH SWR"
         : (v[FAULTS] & PEER) && peer_reason == 1 ? "CPU2 FAN FEEDBACK LOST"
         : (v[FAULTS] & PEER) && peer_reason == 2 ? "CPU2 TEMPERATURE HIGH"
         : (v[FAULTS] & PEER) && peer_reason == 3 ? "CPU2 MODULE SENSOR"
         : (v[FAULTS] & PEER) && peer_reason == 4 ? "CPU2 SUPPLY ALARM"
         : (v[FAULTS] & PEER) && peer_reason == 5 ? "CPU2 RAIL FAULT"
         : (v[FAULTS] & LINK) || peer_reason == 6 ? "SPI LINK LOST"
         : v[FAULTS] & HOT ? "TEMPERATURE HIGH"
         : v[FAULTS] & POWER ? "SUPPLY FAULT"
         : v[FAULTS] & PEER ? "CPU2 FAULT"
                             : "CHECK SYSTEM");
    text(6, 44, "RELEASE PTT / CHECK FAULT");
#if AUTONOMOUS
  } else if (derate_reason && v[MODE]==7) {
    text(6,16,derate_reason==1?"STEADY POWER LIMIT":"TEMPERATURE LIMIT");
    text(6,30,"RELEASE PTT AND RF");
    text(6,44,"LOWER POWER PENDING");
#endif
  } else if (committing) {
    text(14, 18, "SAVING / VERIFYING EEPROM");
    text(14, 34, "PA INHIBITED");
  } else if (manual && (v[MODE] == 1 || v[MODE] == 9 || v[MODE] == 7)) {
    text(5, 12, "MANUAL ATU");
    text(91, 12, "L");
    number(101, 12, v[IND], 3, 0, 3);
    text(160, 12, "C");
    number(169, 12, v[CAP], 4, 0, 3);
    text(5, 26, "UNSAVED");
    for (u32 k = 0; k < 2; k++) {
      u32 f = SWR_ATU + k, x = 5 + 120 * k;
      text(x, 39, k ? "ANT SWR" : "ATU SWR");
      if (!(view.valid & (1u << f)) || !v[f])
        text(x + 49, 39, "--.--");
      else if (v[f] > 9999)
        text(x + 49, 39, ">99.99");
      else
        small(x + 49, 39, v[f], 4, 2);
    }
    text(5, 54, v[PROFILE_ID] == 24 ? "RX TUNE: SAVE" : "PTT + TUNE: SAVE");
    text(132, 54, "RX DISPLAY: UNDO");
    return; /* Manual controls own the footer, including during TX. */
  } else if (v[MODE] == 4) {
    text(6, 14, "TUNING");
    text(6, 28, "L");
    small(18, 28, v[IND], 3, 0);
    text(6, 40, "C");
    small(18, 40, v[CAP], 4, 0);
    text(84, 14, "SWR ATU");
    if (view.valid & (1 << SWR_ATU))
      number(78, 26, v[SWR_ATU], 4, 2, 3);
    else
      text(84, 30, "WAIT RF");
    text(180, 14, "CARRIER");
    small(180, 28, v[WATTS], 4, 0);
    text(210, 28, "W");
  } else if (AUTONOMOUS && !page && v[MODE]!=5 && v[MODE]!=8) {
    meters(v,0);
    return;
  } else if (rf) {
    /* Three independent meters. The left column follows the active path. */
    u32 bypass = v[MODE] == 9;
    text(6, 11, bypass ? "RADIO W" : "PA OUT W");
    text(92, 11, "SWR ATU");
    text(170, 11, "SWR ANT");
    number(4, 21, v[WATTS], 4, 0, 3);
    for (u32 k = 0; k < 2; k++) {
      u32 f = SWR_ATU + k, x = 86 + 78 * k;
      if (!(view.valid & (1u << f)) || !v[f])
        text(x + 12, 28, "--.--");
      else if (v[f] > 9999)
        text(x + 6, 28, ">99.99");
      else
        number(x + (v[f] < 1000 ? 6 : 0), 21, v[f], v[f] > 999 ? 4 : 3, 2, 3);
    }
    if (y >= 11 && y <= 41) {
      pixel(80);
      pixel(159);
    }
    if (y >= 44 && y <= 48) {
      u32 max = bypass                    ? 100
                : v[PROFILE_ID] == 25     ? 1000
                : (v[MODEL] & 255) == '2' ? 2000
                : v[MODEL] == 0x4b3331    ? 1300
                                          : 1500;
      u32 length = v[WATTS] >= max ? 234 : v[WATTS] * 234 / max;
      for (u32 i = 0; i < 234; i++)
        if (y == 48 || (i < length && i % 12 != 11))
          pixel(3 + i);
    }
    small(3, 55, v[FREQ] / 1000, 5, 3);
    text(42, 55, "MHz");
    if (bypass)
      text(66, 55, "PA BYPASS");
    else {
      text(66, 55, "IN");
      small(82, 55, drive, 3, 0);
      text(102, 55, "W");
    }
    text(125, 55, "L");
    small(132, 55, v[IND], 3, 0);
    text(155, 55, "C");
    small(162, 55, v[CAP], 4, 0);
    small(204, 55, v[TEMP], 3, 0);
    text(224, 55, "C");
    return;
  } else {
    if (v[FREQ])
      number(6, 16, v[FREQ] / 1000, 5, 3, 4);
    else
      text(6, 24, "NO FREQUENCY");
    text(144, 32, "MHz");
    text(186, 16,
         v[MODE] == 7   ? "HOLD"
         : v[MODE] == 5 ? "OFF"
         : v[MODE] == 8 ? "MENU"
         : v[MODE] == 2 ? "OPERATE"
                        : "STANDBY");
    text(186, 32, v[MUTE] ? "GUARD" : "INHIBIT");
    if (y == 48)
      for (u32 i = 0; i < 30; i++)
        line[i] = 255;
  }
  if (rf)
    small(6, 56, v[FREQ] / 1000, 5, 3);
  else
    text(6, 56, "PA LOCK");

  small(84, 56, v[VOLTS], 3, 1);
  text(111, 56, "V");
  small(144, 56, v[AMPS], 3, 1);
  text(171, 56, "A");
  small(204, 56, v[TEMP], 3, 0);
  text(228, 56, "C");
}
void draw_step(void) {
  extern int tile_pending(void);
  extern void tile_submit(const u8 *, u32, u32, u32, u32);
  static u32 rows[2];
  static u32 changed, alarm, restarted;
  static u32 saved[FIELD_COUNT], simple, reusable, polarity, dirty;
  static u32 saved_valid, saved_drive, split1, split2, split3;
  // Discard at most one stale partial frame per composition. Continuous
  // tuning must still let a complete snapshot reach the PMP queue.
  if (y && !restarted && (view.value[FREQ] != state_now.value[FREQ] ||
                          inverted != sim_read(152))) {
    y = changed = 0;
    restarted = 1;
  }
  if (!status.fault) alarm = 0;
  if (status.fault && !alarm) {
    y = 0;
    alarm = 1;
  }
  // Compose into the other buffer while PMP drains the pinned frame.
  // A superseded frame is never queued behind a newer on-screen update.
  int pending=tile_pending();
#if AUTO_GRAPHICS
  /* The pinned page cannot accept another submission. Planning and
   * urgent warning arbitration above still run every display pass. */
  if (pending) return;
#endif
  static u32 idle_skip;
  if (idle_skip && !status.fault && state_now.value[FREQ] == view.value[FREQ] &&
      state_now.value[MODE] == view.value[MODE] && sim_read(152) == inverted) {
    --idle_skip;
    return;
  }
  idle_skip = 0;
  if (!y) {
    for (u32 j = 0; j < FIELD_COUNT; j++)
      view.value[j] = state_now.value[j];
    if (page!=display_page) reusable=0;
    page=display_page;
    view.valid = state_now.valid;
    peer_reason = (sim_read(32) >> 1) & 7;
    inverted = sim_read(152);
    explorer = sim_read(156);
    editing = sim_read(169);
    if (editing)
      for (u32 j = 0; j < 21; j++) {
        u32 word = sim_read(256 + j);
        for (u32 k = 0; k < 4; k++) {
          u32 c = (word >> (8 * k)) & 255;
          edit_line[4 * j + k] = c >= 32 && c <= 126 ? c : 32;
        }
      }
    if (explorer)
      for (u32 j = 0; j < 8; j++)
        fields[j] = sim_read(160 + j);
    manual = sim_read(116);
    u32 an4 = AUTONOMOUS ? adc(4) : sim_read(151);
    drive = (an4 * an4 * 242u + 523264u) / 1046529u;
    committing = sim_read(137) == 1;
    // Never reuse across screen layouts, polarity changes or protection.
    u32 *v = view.value, mode = v[MODE];
    simple = 0;
    if (!v[FAULTS] && !explorer && !editing && !committing) {
      if (manual && (mode == 1 || mode == 9 || mode == 7)) simple = 3;
      else if (mode == 3 || mode == 9) simple = 2;
      else if (!manual && (mode == 1 || mode == 2 || mode == 7)) simple = 1;
    }
    if (AUTONOMOUS && !page && (simple==1 || simple==2)) simple=4;
#if AUTONOMOUS
    transfer_notice=sim_read(RF_NOTICE);
    if (transfer_notice) simple=0;
#endif
    split1 = simple == 1 ? 16 : 9;
    split2 = simple == 1 ? 44 : simple == 2 ? 42 : 34;
    split3 = simple == 1 ? 64 : 50;
    dirty = 15;
    if (simple && simple == reusable && polarity == inverted) {
      dirty = 0;
      if (v[BAND] != saved[BAND] || v[INPUT] != saved[INPUT] ||
          v[ANT] != saved[ANT] || v[ATU] != saved[ATU] ||
          v[POWER_IDX] != saved[POWER_IDX] || mode != saved[MODE]) dirty |= 1;
      if (simple == 4) {
        if (mode!=saved[MODE] || v[WATTS]!=saved[WATTS] ||
            v[SWR_ANT]!=saved[SWR_ANT] || v[SWR_ATU]!=saved[SWR_ATU] ||
            v[FREQ]!=saved[FREQ] || v[TEMP]!=saved[TEMP]) dirty |= 14;
      } else if (simple == 1) {
        if (v[FREQ] != saved[FREQ] || mode != saved[MODE] ||
            v[MUTE] != saved[MUTE]) dirty |= 2;
        if (v[VOLTS] != saved[VOLTS] || v[AMPS] != saved[AMPS] ||
            v[TEMP] != saved[TEMP]) dirty |= 4;
      } else {
        if (saved_valid != view.valid || v[SWR_ATU] != saved[SWR_ATU] ||
            v[SWR_ANT] != saved[SWR_ANT]) dirty |= simple == 2 ? 2 : 4;
        if (v[IND] != saved[IND] || v[CAP] != saved[CAP])
          dirty |= simple == 2 ? 8 : 2;
        if (simple == 2) {
          if (v[WATTS] != saved[WATTS] || mode != saved[MODE]) dirty |= 6;
          if (v[FREQ] != saved[FREQ] || drive != saved_drive ||
              v[TEMP] != saved[TEMP] || mode != saved[MODE]) dirty |= 8;
        }
      }
      if (!dirty) {
        idle_skip = 5;
        restarted = 0;
        return;
      }
    }
    if (view.value[MODE] == 8)
      for (u32 row = 0; row < 6; row++)
        for (u32 col = 0; col < 24; col++) {
          u8 ch = display_bytes[row * 40 + col];
          menu_lines[row][col] = ch <= 94 ? ch + 32 : ' ';
        }
  }
  if (dirty != 15 && !(dirty & (y < split1 ? 1 : y < split2 ? 2 : y < split3 ? 4 : 8))) {
    // Copy up to two clean rows per pass. Never touch the pinned front.
    u32 end = y < split1 ? split1 : y < split2 ? split2 : y < split3 ? split3 : 64;
    if (end > y + 2) end = y + 2;
    for (u32 j = 30*y; j < 30*end; ++j)
      panel[back][j] = panel[back^1][j];
    y = end;
    if (y != 64) return;
    goto complete;
  }
  line = panel[back] + 30 * y;
  for (u32 i = 0; i < 30; i++)
    line[i] = 0;
  render(view.value);
  if (inverted)
    for (u32 i = 0; i < 30; i++)
      line[i] ^= 255;
  u32 diff = 0;
  const u8 *old = panel[back^1] + 30*y;
  for (u32 i = 0, bit = 1; i < 30; i += 3, bit <<= 1)
    if ((line[i] ^ old[i]) | (line[i+1] ^ old[i+1]) | (line[i+2] ^ old[i+2]))
      diff |= bit;
  // Three packed bytes map exactly to four 6-dot controller columns.
  extern void tile_columns(u32, u32);
  if (diff) tile_columns(y, diff);
  if (diff) rows[y >> 5] |= 1u << (y & 31);
  changed |= diff;
  if (++y == 64) {
  complete:
    restarted = 0;
    y = 0;
    if (!pending && (changed || !frame)) {
      reusable = simple;
      saved_valid = view.valid;
      saved_drive = drive;
      polarity = inverted;
      for (u32 j = 0; j < FIELD_COUNT; ++j) saved[j] = view.value[j];
      sim_out(134, (++frame << 1) | back);
      tile_submit(panel[back], (frame << 1) | back, rows[0], rows[1], simple >= 2 ? simple : 0);
      back ^= 1;
    }
    rows[0] = rows[1] = changed = 0;
  }
}
