/* CPU1 owns the field order, visibility, text, selection and transaction.
 * The browser can submit multiple menu selections in one request. */
#include "profile.h"
enum kind {
  FLAG,
  BANK,
  CONTROL,
  RADIO,
  BAUD,
  CIV,
  MODE,
  TUN,
  RX,
  SLOT,
  ACTIVE
};
struct field {
  u8 kind, side, port;
};
static struct field list[144];
static u32 count, bands, two, also, shared, field, choice, depth, limit;
static u8 values[192];
static char title[25], value[25];
static u32 mode[2], ports[2], tunable[2];
static void add(u32 kind, u32 side, u32 port) {
  list[count++] = (struct field){kind, side, port};
}
void init_fields(void) {
  u32 id = sim_read(50);
  count = depth = field = 0;
  bands = (profile->layout >> 8) & 255;
  two = bands != 12;
  shared = two || id == 11;
  also = !!(profile->layout & 255);
  for (u32 k = 0; k < 3; k++)
    add(FLAG, 0, k);
  if (!two)
    add(BANK, 0, 0);
  for (u32 k = 0; k < (id == 11 ? 3 : 4); k++)
    add(CONTROL, 0, k);
  for (u32 g = 0; g < 2; g++) {
    add(RADIO, g, 0);
    u32 n = lookup(g);
    if (n == 255)
      continue;
    if (profile->radio[n].baud)
      add(BAUD, g, 0);
    if (profile->radio[n].cap)
      add(CIV, g, 0);
  }
  for (u32 g = 0; g < (shared ? 1 : 2); g++) {
    mode[g] = 0;
    if (id != 9 && id != 11 && id != 24 && id != 26 && id != 27) {
      add(MODE, g, 0);
      u32 a[3] = {0x42 + 2 * g, 0x3e + 2 * g,
                  two ? (id == 5 ? 0xb1 : 0xae) : 0xb2 + g};
      for (u32 k = 0; k < 3; k++)
        if (ee_read(a[k]) == 1)
          mode[g] = mode[g] ? 255 : k + 1;
    }
    ports[g] = two || mode[g] ? 6 : 4;
    tunable[g] = ~ee_read(g ? 0x46 : 2);
    for (u32 k = 0; k < ports[g]; k++)
      add(TUN, g, k);
    if (two || !mode[g])
      for (u32 k = also ? 0 : 1; k < (two ? 6 : 4); k++)
        add(RX, g, k);
  }
  for (u32 n = 0; n < 2 * bands; n++) {
    for (u32 k = 0; k < (two ? 3 : 2); k++)
      add(SLOT, n, k);
    add(ACTIVE, n, 3);
  }
  sim_out(55, count);
}
static void text(char *buf, const char *s) {
  while (*buf)
    buf++;
  while (*s)
    *buf++ = *s++;
  *buf = 0;
}
static void num(char *buf, u32 n) {
  char b[3] = {'0' + n / 10, '0' + n % 10, 0};
  text(buf, b + (n < 10));
}
static const char *rate[] = {"1200",  "2400",  "4800",  "9600",
                             "19200", "38400", "57600", "115200"};
static const char *toggle[] = {"OFF", "ON"};
static const char *names[] = {"BEEP", "START BIT", "TEMPERATURE"};
static const char *ctl[] = {"PORT_INDEX", "LIGHT", "CONTRAST", "FAN"};
static const char *modes[] = {"OFF", "REMOTE", "SO2R", "COMBINER"};
static const char *rx[] = {"RTX", "ONLY", "ALSO"};
static const char hex[] = "0123456789ABCDEF";
static u32 offset;
static u32 describe(u32 index) {
  struct field f = list[index];
  u32 g = f.side, k = f.port, current = 255;
  title[0] = 0;
  limit = 2;
  offset = 0;
  if (f.kind == FLAG) {
    text(title, names[k]);
    current = (ee_read(1) >> (k + 1)) & 1;
  } else if (f.kind == BANK) {
    text(title, "BANK");
    offset = 2;
    current = ee_read(44);
  } else if (f.kind == CONTROL) {
    u32 a[] = {0x80db, 0x7fff, 0x8000, 0x80dc};
    text(title, ctl[k]);
    offset = 3 + k;
    limit = !k ? 8 : k == 3 ? 2 : 16;
    current = ee_read(a[k]);
  } else if (f.kind <= CIV) {
    text(title, g ? "CAT2 " : "CAT1 ");
    u32 n = lookup(g);
    offset = 130 + 3 * g + f.kind - RADIO;
    if (f.kind == RADIO) {
      text(title, "RADIO");
      limit = profile->count;
      current = n;
    } else if (f.kind == BAUD) {
      text(title, "BAUD");
      limit = 8;
      current = ee_read(0x8029 + 27 * g + profile->radio[n].baud);
    } else {
      text(title, "CI-V");
      limit = 1 + profile->radio[n].cap;
      current = ee_read(0x80e4 + g);
      if (current == 255)
        current = 0;
    }
  } else if (f.kind <= RX) {
    text(title, shared ? "SHARED " : g ? "B " : "A ");
    offset = 8 + 13 * g;
    if (f.kind == MODE) {
      text(title, "MODE");
      limit = 4;
      current = mode[g];
    } else {
      text(title, f.kind == TUN ? "TUN ANT" : "RX ANT");
      num(title, k + 1);
      offset += (f.kind == TUN ? 1 : 7) + k;
      if (f.kind == TUN)
        current = (tunable[g] >> k) & 1;
      else {
        limit = also ? 3 : 2;
        current = !(ee_read(shared ? 0x80da : 0x80e2 + g) & (1 << k)) ? 1
                  : also && !(ee_read(0x80e6 + g) & (1 << k))         ? 2
                                                                      : 0;
      }
    }
  } else {
    u32 side = g >= bands, j = shared ? 0 : side,
        a = (bands == 10 ? 0x8001 : 0x8100) + 2 * g;
    text(title, two ? (side ? "IN2" : "IN1") : (side ? "B" : "A"));
    text(title, " ROW ");
    num(title, g - side * bands);
    offset = 34 + 4 * g + k;
    if (f.kind == ACTIVE) {
      text(title, " ACTIVE");
      limit = two ? 3 : 2;
      current = (ee_read(a + 1) >> 4) & 3;
    } else {
      text(title, " SLOT ");
      num(title, k + 1);
      current = (ee_read(a + k / 2) >> (4 * (k % 2))) & 15;
      values[0] = 0;
      limit = 1;
      for (u32 n = 1; n <= ports[j]; n++) {
        values[limit++] = n;
        if (!(tunable[j] & (1 << (n - 1))))
          values[limit++] = n | 8;
      }
    }
  }
  if (limit > sizeof(values)) return 255;
  for (u32 n = 0; n < limit; n++) {
    if (f.kind != SLOT)
      values[n] = n + (f.kind == CONTROL && k == 3);
    if (values[n] == current)
      choice = n;
  }
  if (current == 255 || choice >= limit || values[choice] != current)
    choice = 255;
  return choice;
}
int save_field(u32 index, u32 selected) {
  if (index >= count)
    return 0;
  describe(index);
  if (selected >= limit)
    return 0;
  struct field f = list[index];
  if (f.kind == FLAG) {
    u32 b = 2 << f.port;
    TARGET[0] |= b;
    if (selected)
      TARGET[1] |= b;
  } else
    TARGET[offset] = values[selected];
  return 1;
}
static void paint(void) {
  struct field f = list[field];
  value[0] = 0;
  u32 x = choice < limit ? values[choice] : 255;
  if (x == 255)
    text(value, "UNSET");
  else if (f.kind == RADIO)
    text(value, profile->radio[x].name);
  else if (f.kind == BAUD || (f.kind == CONTROL && !f.port))
    text(value, rate[x]);
  else if (f.kind == CIV) {
    if (x) {
      value[0] = hex[x >> 4];
      value[1] = hex[x & 15];
      value[2] = 'h';
      value[3] = 0;
    } else
      text(value, "DISABLED");
  } else if (f.kind == SLOT) {
    if (!x)
      text(value, "NONE");
    else {
      text(value, "ANT");
      num(value, x & 7);
      if (x & 8)
        text(value, " BYPASS");
    }
  } else if (f.kind == MODE)
    text(value, modes[x]);
  else if (f.kind == RX)
    text(value, rx[x]);
  else if (f.kind == BANK)
    text(value, x ? "B" : "A");
  else if (f.kind == FLAG || f.kind == TUN)
    text(value, toggle[x]);
  else
    num(value, x + (f.kind == ACTIVE));
  lcd(0, depth == 3   ? "SAVE? SET TO CONFIRM"
         : depth == 2 ? "EDIT  < >  SET NEXT"
                      : "SET / CAT  < > SELECT");
  lcd(1, title);
  lcd(2, value);
  lcd(4, "DISPLAY = CANCEL");
}
#if AUTONOMOUS
/* CAT is a two-input report. SET explicitly enters the selected
 * input radio editor. No EEPROM writes or editing on the report itself. */
static void cat_report(u32 detail) {
  lcd(0,detail ? "CAT BAUD / CI-V" : "CAT SETTING REPORT");
  for (u32 side=0;side<2;side++) {
    char row[25]="IN1  ";
    row[2]+=side;
    u32 n=lookup(side);
    if (n>=profile->count) text(row,"UNSET");
    else {
      const struct radio *r=profile->radio+n;
      if (!detail) {
        for (u32 j=0;j<19 && r->name[j];j++) row[5+j]=r->name[j];
      } else {
        u32 b=r->baud ? ee_read(0x8029+27*side+r->baud) : 255;
        text(row,b<8 ? rate[b] : "-");
        if (r->cap) {
          u32 c=ee_read(0x80e4+side);
          char addr[]={' ',hex[c>>4],hex[c&15],'h',0};
          text(row,!c || c==255 ? " DISABLED" : addr);
        }
      }
    }
    lcd(1+side,row);
  }
  lcd(4,"DISP EXIT CAT+ SET EDIT");
}
#endif
u32 menu(u32 key) {
#if AUTONOMOUS
  if (depth>=4) {
    if (key==12) depth=1;
    else if (key==17) {
      depth=1;
      describe(field);
    }
    else {
      if (key==14 || key==15 || key==16) {
        depth^=1;
        cat_report(depth==5);
      }
      return 1;
    }
  }
#endif
  if (key == 14 && !depth && sim_read(63)) {
    for (u32 i = 0; i < count; i++)
      if (list[i].kind == RADIO && list[i].side == (sim_read(41) & 1)) {
        field = i;
#if AUTONOMOUS
        depth=4;
        cat_report(0);
        return 1;
#else
        key = 17;
        break;
#endif
      }
  }
  if (!count || (!depth && key != 17))
    return 0;
  if (!key)
    return depth;
  if (key == 12) {
    if (depth > 1)
      depth = 1;
    else {
      depth = 0;
      lcd(0, "CPU1 LAB / RX ONLY");
      lcd(1, sim_read(56) ? "CHECK SETTINGS" : "CPU2 REPORTS PRESENT");
      lcd(2, "PA LOCKED OUT");
      lcd(4, "");
      return 1;
    }
  } else if (key == 17) {
    if (depth == 3) {
      if (!sim_read(57)) {
        lcd(0, "READ ONLY");
        return 1;
      }
      empty_target();
      if (save_field(field, choice))
        sim_out(42, 11);
      depth = 0;
      return 1;
    }
    if (depth != 2 || choice < limit)
      depth++;
  } else if ((key == 15 || key == 16) && depth < 3) {
    u32 *v = depth == 1 ? &field : &choice, n = depth == 1 ? count : limit;
    *v = *v >= n     ? (key == 16 ? 0 : n - 1)
         : key == 16 ? (*v + 1 == n ? 0 : *v + 1)
         : *v        ? *v - 1
                     : n - 1;
  } else
    return depth;
  if (depth == 1)
    describe(field);
  paint();
  return 1;
}
