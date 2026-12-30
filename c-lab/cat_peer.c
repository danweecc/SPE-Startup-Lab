/* Virtual CAT replacement CPU2. One UART per input, with the UARTs reversed.
 * SPI group 33/34 carries rate, interface and option. Never issues a grant. */
#include "supervisor.h"
#include "stock_monitor.h"
volatile struct report status __attribute__((section(".report")));
#define REG(a) (*(volatile u32 *)(0xbf800000u + (a)))
struct parser {
  u8 data[48];
  u32 evidence;
  u32 n, bad, last, khz, config, configured, last_valid;
};
static struct parser port[2];
struct power_session {
  u32 queried, known, original, overridden, last, desired, valid, timestamp,
      sent;
#if AUTONOMOUS
  u32 enabled, verify, expected, changed, observed;
  u32 offer, ack, permission, recovery, recheck, keyed_at;
#endif
};
static struct power_session power[2];
#if AUTONOMOUS
enum { PC_IDLE, PC_SET_PENDING, PC_APPLIED, PC_RETURN_PENDING,
       PC_RETURNED, PC_CONFLICT };
/* Read-only debugger observation. No guest commands or simulator inputs. */
volatile u32 power_audit[2];
#endif
static u32 phase, active;
static int radio_keyed(void) {
  return peer_board() ? ptt_levels() != 0 : (pins(5) & 4096) == 0;
}
#if STRICT_PEER
#include "mx_reset.h"
#define LOCAL_ID (software_boot ? warm_id : identity.session)
#endif
#if AUTONOMOUS
u32 peer_aux(void) { return big_board(PEER_ID); }
#endif
void boot(void) {
#if STRICT_PEER
  /* Reset contract for the simulated board. Preload inactive latches. */
  gpio(5, 1, !big_board(PEER_ID));
  REG(0x86144) = 1;
  if (big_board(PEER_ID)) {
    gpio(6, 3, 1);
    REG(0x86184) = 3;
  }
  gpio(1, 0xc000, 1);
  REG(0x86044) = 0xc000;
  mx_resume();
#if !AUTONOMOUS
  /* The virtual oscillator supplies 72 MHz. Select PBCLK /2. */
  REG(0xf008) = 0x180000;
  REG(0xf004) = 0x100000;
  if ((REG(0xf000) & 0x180000) != 0x80000)
    status.fault |= INVALID;
#endif
#if AUTONOMOUS
  REG(0x86008)=0xc000;
  REG(0x86108)=0xff;
  REG(0x5040)=18;
  REG(0x5000)=0x8000;
#endif
  REG(0x81008) = 0x1000;
  REG(0x9010) = 0;
  REG(0x9020) = 0x0f05;
  REG(0x9060) = AUTONOMOUS && big_board(PEER_ID) ? 0xfec0 : 0xfef8;
  REG(0x9000) = AUTONOMOUS ? 0x80e0 : 0x8000;
  for (u32 i = 0x6000; i <= 0x6200; i += 0x200) {
    REG(i + 0x40) = 233;
    REG(i + 0x10) = 0x1400;
    REG(i) = 0x8000;
  }
  REG(0x5a30) = 8;
  if (identity.magic != 0x53504332 || identity.id >= 37 ||
      identity.family < 1 || identity.family > 5 ||
      (identity.family == 1) != big_board(PEER_ID) || identity.cat_offset > 1)
    status.fault |= INVALID;
#endif
  hal_init();
#if STRICT_PEER
  REG(0x5a00) = 0x80008a20u; /* framed master, retain lab BRG */
#endif
  status.state = status.fault ? FAULT : SYNC;
}
static int number(u8 b) { return b >= '0' && b <= '9'; }
static u32 ascii(struct parser *p, u32 digits) {
  const u8 *s = p->data;
  if (p->bad || p->n < 2 + digits)
    return 0;
  int fa = s[0] == 'F' && s[1] == 'A';
  if (fa && p->n != 2 + digits)
    return 0;
  if (!fa && !(s[0] == 'I' && s[1] == 'F' && digits == 11))
    return 0;
  u32 v = 0;
  for (u32 i = 0; i < digits; i++) {
    if (!number(s[2 + i]))
      return 0;
    if (i + 3 < digits)
      v = v * 10 + s[2 + i] - '0';
  }
  return v;
}
static u32 civ(struct parser *p) {
  u8 *b = p->data;
  if (p->bad || p->n != 10 || b[0] != 254 || b[1] != 254 ||
      (b[4] != 0 && b[4] != 3) || (b[2] != 0 && b[2] != 0xe0))
    return 0;
  /* April A retains explicit-address polling without source filtering.
   * The E decoder only recognized the standard FF form in this replay. */
  u32 id = PEER_ID;
  if ((p->config & 255) != 255 && id != 31 &&
      (id == 29 || b[3] != (p->config & 255)))
    return 0;
  u32 khz = 0;
  for (int j = 9; j >= 5; j--) {
    if ((b[j] & 15) > 9 || (b[j] >> 4) > 9)
      return 0;
    if (j >= 7)
      khz = khz * 100 + 10 * (b[j] >> 4) + (b[j] & 15);
  }
  return khz * 10 + (b[6] >> 4);
}
static u32 bcd(u8 *b, int start, int step) {
  u32 x = 0;
  for (int k = 0; k < 3; k++) {
    u8 v = b[start + k * step];
    if ((v >> 4) > 9 || (v & 15) > 9)
      return 0;
    x = x * 100 + (v >> 4) * 10 + (v & 15);
  }
  return x;
}
static u32 big(u8 *b) {
  return ((u32)b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3];
}
static u32 binary(u8 *b, u32 model) {
  static const u32 divisor[] = {800, 1,    1,     100,   1,
                                100, 1000, 25600, 25600, 1600};
  if (model == 2 || model == 4)
    return bcd(b, 0, 1);
  if (model == 1)
    return bcd(b, 5, 1);
  if (model == 10)
    return bcd(b, 4, -1);
  if (model == 11) {
    u32 x = b[4] >> 4;
    if (x > 9)
      return 0;
    for (int j = 3; j >= 2; j--) {
      if ((b[j] & 15) > 9 || (b[j] >> 4) > 9)
        return 0;
      x = x * 100 + 10 * (b[j] & 15) + (b[j] >> 4);
    }
    return x;
  }
  return model < 10 ? big(b + 1) / divisor[model] : 0;
}
static u32 band_data(u32 side) {
  static const u32 bands[] = {5250,  1845,  3710,  7063,  10125, 14175,
                              18125, 21275, 24950, 28550, 50375};
  u32 n = (pins(4) >> (side ? 0 : 4)) & 15;
  return n < 11 && (n || PEER_ID != 24) ? bands[n] : 1501;
}
static void request(u32 base, const u8 *s, u32 n) {
  for (u32 j = 0; j < n; j++)
    queue_byte(base == 0x6200, s[j]);
}
/* Explicit per-port simulator profiles. Never infer power support from IF. */
static u32 power_mode(u32 side, struct parser *p) {
  u32 arg = p->config & 255, kind = ((p->config >> 8) & 127) - CAT_OFFSET;
  u32 mode = STRICT_PEER ? radio_modes[side] : sim_read(160 + side);
  if (!p->configured || (p->config & 0x8000))
    return 0;
  if (kind == 4 && arg == 255)
    return 1;
  if (mode == 2 && kind == 1 && arg == 255)
    return 2;
  if (mode == 3 && kind == 2 && arg == 13)
    return 3;
  if (mode == 4 && kind == 0 && arg > 0 && arg < 0xe0 && !(arg & 1))
    return 4;
  return 0;
}
static void pc_response(u32 side, struct parser *p, u32 mode) {
  struct power_session *x = &power[side];
  u8 *s = p->data;
  if (!x->queried || (!AUTONOMOUS && x->overridden) || p->bad || status.ms - x->sent > 500)
    return;
  u32 v = 0;
  if (mode == 4) {
    if (p->n != 8 || s[0] != 254 || s[1] != 254 || s[2] != 224 ||
        s[3] != (p->config & 255) || s[4] != 20 || s[5] != 10 || s[6] > 2 ||
        (s[7] & 15) > 9 || (s[7] >> 4) > 9)
      return;
    v = 100 * s[6] + 10 * (s[7] >> 4) + (s[7] & 15);
    if (v > 255)
      return;
  } else {
    if (p->n != 5 || s[0] != 'P' || s[1] != 'C')
      return;
    for (u32 k = 2; k < 5; k++) {
      if (!number(s[k]))
        return;
      v = 10 * v + s[k] - '0';
    }
    if (v > 100 || (mode != 1 && v < 5))
      return;
  }
#if AUTONOMOUS
  if (x->overridden) {
    x->queried=0;
    x->observed=v;
    if (x->verify==PC_RETURN_PENDING && v==x->original) {
      x->verify=PC_RETURNED;
      x->overridden=x->known=0;
    } else if (v==x->expected) {
      if (x->verify==PC_RETURN_PENDING)
        x->changed=1; /* Retry only after a fresh read of our own override. */
      else { x->verify=PC_APPLIED; x->recheck=0; }
    } else if (v==x->original) {
      x->verify=PC_RETURNED;
      x->overridden=x->known=0;
    } else {
      /* An independent edit or a different radio. Never overwrite it. */
      x->verify=PC_CONFLICT;
      x->offer=(48u+side)<<26;
    }
    if (x->verify==PC_RETURNED) x->offer=(48u+side)<<26;
    return;
  }
#endif
  x->original = v;
  x->known = 1;
  x->queried = 0;
}
static void civ_power(u32 side, u32 base, u32 value) {
  u8 b[] = {254,
            254,
            port[side].config & 255,
            224,
            20,
            10,
            value / 100,
            ((value / 10 % 10) << 4) | value % 10,
            253};
  if (value > 255)
    b[6] = 253;
  request(base, b, value > 255 ? 7 : 9);
}
static void set_pc(u32 side, u32 base, u32 mode, u32 v) {
  if (mode == 4) {
    civ_power(side, base, v);
    return;
  }
  u8 cmd[] = {'P', 'C', '0' + v / 100, '0' + v / 10 % 10, '0' + v % 10, ';'};
  request(base, cmd, 6);
}
static void service_pc(u32 side, u32 base, u32 mode) {
  struct power_session *x = &power[side];
  u32 want = x->valid && active == side && !status.fault &&
             status.ms - x->timestamp <= 100;
  if ((mode == 2 || mode == 3) && x->desired < 5)
    want = 0;
  if (x->queried && status.ms - x->sent > 500)
    x->queried = 0;
  if (!x->overridden && status.ms - x->sent > 750)
    x->known = 0;
#if AUTONOMOUS
  if (x->offer && x->ack==x->offer && !(x->offer&0xffffff)) {
    x->offer=x->ack=0;
  }
  power_audit[side]=(x->verify<<24)|(x->original<<16)|(x->observed<<8)|x->expected;
  if ((!x->enabled && !x->overridden) || x->verify==PC_CONFLICT) return;
  if (x->verify==PC_RETURNED && !want) return;
#endif
#if AUTONOMOUS
  if (status.fault && (!x->recovery || status.ms-x->permission>25 || radio_keyed())) {
    x->changed=x->queried=x->recovery=0;
    return;
  }
#endif
  if (radio_keyed()) {
#if AUTONOMOUS
    x->changed=x->queried=0;
    /* A power setting can change during PTT. Confirm ownership again
     * before replacing a previously applied target. */
    if (x->overridden) { x->recheck=1; x->keyed_at=status.ms; }
#endif
    return;
  }
#if AUTONOMOUS
  if (x->overridden) {
    /* Ignore brief HOLD frames while the transfer pair parks. No writes
     * or requests until the operating state is stable again. */
    if (!want && x->recheck && !status.fault && status.ms-x->keyed_at<100) return;
    if (x->verify!=PC_RETURN_PENDING && !want) {
      x->verify=PC_RETURN_PENDING;
      x->queried=x->changed=0;
      x->sent=status.ms-100;
    }
    if (x->verify==PC_RETURN_PENDING && x->changed) {
      if (status.ms-x->sent<=500) set_pc(side,base,mode,x->original);
      x->changed=0;
      x->sent=status.ms;
      return;
    }
    if (x->recheck || x->verify!=PC_APPLIED || x->last==x->desired || status.ms-x->sent>500) {
      u32 delay=x->verify==PC_APPLIED && !x->recheck ? 500 : 50;
      if (!x->queried && status.ms-x->sent>=delay) {
        if (mode==4) civ_power(side,base,256);
        else request(base,(const u8 *)"PC;",3);
        x->queried=1;
        x->sent=status.ms;
      }
      return;
    }
    if (x->queried || status.ms-x->sent>500) return;
  }
#endif
  if (!want && x->overridden) {
    set_pc(side, base, mode, x->original);
    x->overridden = x->known = x->queried = 0;
  } else if (want && x->known && (!x->overridden || x->last != x->desired)) {
#if AUTONOMOUS
    u32 expected=mode==4 ? (255*x->desired+50)/100 : x->desired;
    u32 offer=((48u+side)<<26)|(mode<<16)|(x->original<<8)|expected;
    if (x->ack!=offer) {
      x->offer=offer;
      return;
    }
    x->ack=x->offer=0;
#endif
    set_pc(side, base, mode,
           mode == 4 ? (255 * x->desired + 50) / 100 : x->desired);
    x->overridden = 1;
    x->last = x->desired;
#if AUTONOMOUS
    x->expected=mode==4 ? (255*x->desired+50)/100 : x->desired;
    x->verify=PC_SET_PENDING;
    x->sent=status.ms;
    x->queried=0;
#endif
  } else if (!x->overridden && !x->queried && phase % 500 == 250 &&
             active == side) {
    if (mode == 4)
      civ_power(side, base, 256);
    else
      request(base, (const u8 *)"PC;", 3);
    x->queried = 1;
    x->known = 0;
    x->sent = status.ms;
  }
  sim_out(153 + side, (x->overridden << 16) | (x->known << 17) |
                          (x->original << 8) | x->last);
}
u32 buffered(u32);
u8 pop_byte(u32);
static void receive(u32 side) {
  struct parser *p = port + side;
  if (rx_lost(!side)) {
    p->khz = p->n = p->bad = 0;
    status.fault |= BUS;
    return;
  }
  u32 base = side ? 0x6000 : 0x6200;
  u32 mode = power_mode(side, p);
  u32 arg = p->config & 255;
  u32 kind = ((p->config >> 8) & 127) - CAT_OFFSET;
  u32 size = kind == 2 && arg < 12 ? (arg == 2 || arg == 4 ? 5 : 16)
             : kind == 3           ? 7
                                   : 0;
  /* One-shot CI-V expiry observed in idle-results.csv, 10 ms bins.
   * Apply the same guard to the other serial decoders on those profiles. */
  u32 id = PEER_ID;
  if (((STRICT_PEER || sim_read(148)) || (id < 31 && ((0x12cf81c7u >> id) & 1)) ||
       (id >= 34 && id <= 36)) &&
      status.ms - p->last_valid >= 1245)
    p->khz = 0;
  if (status.ms - p->last > 100)
    p->n = p->bad = 0;
  if (p->configured && kind == 2 && arg == 14)
    p->khz = band_data(side);
  for (u32 j = 0; j < 8 && buffered(!side); j++) {
    u8 c = pop_byte(!side);
    p->last = status.ms;
    if (!p->configured || kind > 5)
      continue;
    u32 v = 0;
    u8 *b = p->data;
    if (size) {
      if (kind == 3 && ((!p->n && c != '@') || (p->n == 1 && c != 'A'))) {
        p->n = 0;
        continue;
      }
      b[p->n++] = c;
      if (p->n < size)
        continue;
      if (kind == 2)
        v = binary(b, arg);
      else if (b[6] == 13)
        v = big(b + 2) / 1000;
    } else if (c == (kind ? ';' : 253)) {
      /* Mode evidence is local to one keyed interval. Unknown modes
       * fail closed. CI-V CW/CW-R, FM, RTTY/RTTY-R and Kenwood MD. */
      if ((STRICT_PEER || sim_read(148)) && radio_keyed() && !p->bad) {
        if (!kind && (p->n == 6 || p->n == 7) && b[0] == 254 &&
            b[1] == 254 && (!b[2] || b[2] == 0xe0) &&
            (b[4] == 4 || b[4] == 1) &&
            (arg == 255 || b[3] == arg)) {
          u8 m = b[5];
          p->evidence |= (m == 3 || m == 4 || m == 5 || m == 7 || m == 8) ? 2 : 4;
        } else if (kind == 1 && p->n == 3 && b[0] == 'M' && b[1] == 'D') {
          u8 m = b[2];
          p->evidence |= (m == '3' || m == '4' || m == '6' || m == '7' || m == '9') ? 2 : 4;
        }
      }
      if (mode)
        pc_response(side, p, mode);
      if (kind == 0)
        v = civ(p);
      else if (kind == 1 || kind == 4 || kind == 5)
        v = ascii(p, 11);
      else if (kind == 2 && (arg == 12 || arg == 13)) {
        u32 n = arg == 13 && PEER_ID != 24 ? 9 : 8;
        if (p->n >= 5 + n && b[0] == 'I' && b[1] == 'F') {
          for (u32 k = 0; k < n; k++)
            b[2 + k] = b[5 + k];
          b[0] = 'F';
          b[1] = 'A';
          p->n = n + 2;
        }
        v = ascii(p, n);
      }
    } else {
      if (p->n < sizeof p->data)
        b[p->n++] = c;
      else
        p->bad = 1;
      continue;
    }
    if (v && v < 100000) {
      p->khz = v;
      p->last_valid = status.ms;
      if ((STRICT_PEER || sim_read(148)) && radio_keyed())
        p->evidence |= 1;
    }
    p->n = p->bad = 0;
  }
  if (mode)
    service_pc(side, base, mode);
  if (!p->configured || active != side || (p->config & 0x8000))
    return;
  if (phase % 500)
    return;
  if (kind == 1 || kind == 4 || kind == 5 ||
      (kind == 2 && (arg == 12 || arg == 13)))
    request(base, (const u8 *)"IF;", 3);
  else if (kind == 3)
    request(base, (const u8 *)"?A\r", 3);
  else if (kind == 2 && arg < 12) {
    const u8 data[] = {0, 0, 0, size == 5 ? 0 : 2, size == 5 ? 3 : 16};
    request(base, data, 5);
  } else if (kind == 0 && arg != 255 && id != 29) {
    const u8 data[] = {254, 254, arg, 0xe0, 3, 253};
    request(base, data, 6);
  }
}
void on_timer(void) {
  status.permit = 0;
#if !STRICT_PEER
  u32 model = board_fixture();
  gpio(5, 1, model ? model == 1 : sim_read(51) == 0);
#endif
  status.ms = ++phase / 2;
}
#if STRICT_PEER
#include "pair_boot.h"
#endif
#include "safety_link.h"
#if AUTONOMOUS
volatile unsigned stock_rx[16];
static u32 duty_ic5(void) {
  static u32 rising, width, stage, seen, duty;
  REG(0x2808)=0x8286;
  if (REG(0x2800)&8) {
    u32 stamp=REG(0x2810)&65535;
    u32 elapsed=(stamp-rising)&65535;
    if (pins(3)&4096) {
      if (stage==2 && elapsed && width<=elapsed) duty=10000*width/elapsed;
      rising=stamp;
      stage=1;
    } else if (stage==1) {
      width=elapsed;
      stage=2;
    }
    seen=status.ms;
    REG(0x81034)=1u<<21;
  }
  if (status.ms-seen>250) {
    stage=0;
    duty=(pins(3)&4096)?10000:0;
  }
  return duty;
}
#endif
void foreground(void) {
  if (!STRICT_PEER && sim_read(950)) board_probe();
  u32 w = spi_read(), type = w >> 26;
#if STRICT_PEER
  if (!stock_monitor()) peer_handshake(w);
#endif
  if (!stock_monitor()) receive_command(w);
#if STRICT_PEER
  if (pair_off || !pair_good || status.fault) {
    command_bits=rail_request=0;
    sim_out(960,0);
  }
#endif
#if AUTONOMOUS
  if (!stock_monitor()) {
    if (w==((54u<<26)|SAFE_TAG|PEER_ID)) status.fault|=LINK;
    if (type==48 || type==49) {
      struct power_session *x=power+(type&1);
      if (w==x->offer) x->ack=w;
    }
    if ((type==52 || type==53) && status.fault && !radio_keyed() &&
        inhibit_mask==3 && !command_bits && !rail_request) {
      u32 side=type&1, mode=power_mode(side,port+side);
      struct power_session *x=power+side;
      if (mode && x->verify!=PC_CONFLICT && x->verify!=PC_RETURNED) {
        if (!x->overridden && ((w>>16)&255)==mode) {
          x->original=(w>>8)&255;
          x->expected=w&255;
          x->overridden=1;
          x->verify=PC_RETURN_PENDING;
          x->sent=status.ms-100;
          x->queried=x->changed=0;
        }
        if (x->overridden) {
          x->recovery=1;
          x->permission=status.ms;
        }
      }
    }
  }
#endif
  if (type == 33 || type == 34) {
    struct parser *p = port + type - 33;
    if (!p->configured || p->config != (w & 0xffffff)) {
      struct power_session *x = power + type - 33;
#if AUTONOMOUS
      if (x->overridden) x->verify=PC_CONFLICT;
      x->offer=x->ack=x->recovery=0;
#endif
      x->queried = x->known = x->overridden = x->valid = 0;
      sim_out(153 + type - 33, 0);
      p->config = w & 0xffffff;
#if AUTONOMOUS
      /* CAT1 on UART2, CAT2 on UART1. BRGH for rates above 19200. */
      static const u32 brg[]={1874,936,467,233,116,233,155,77};
      u32 rate=(p->config>>16)&255;
      if (rate<8) {
        u32 base=type==33 ? 0x6200 : 0x6000;
        REG(base)=0;
        REG(base+0x40)=brg[rate];
        REG(base+0x10)=0x1400;
        REG(base)=rate>4 ? 0x8008 : 0x8000;
      }
#endif
      p->configured = 1;
      p->evidence = 0;
      p->n = p->bad = p->khz = 0;
      sim_out(39 + type - 33, p->config);
    }
  } else if (type == 50 && !stock_monitor()) {
    for (u32 j = 0; j < 2; j++) {
      u32 value = (w >> (8 * j)) & 255;
#if AUTONOMOUS
      power[j].enabled=!!(w & (1u<<18));
#endif
      power[j].timestamp = status.ms;
      power[j].valid = (w & 0x10000) && ((w >> 17) & 1) == j && value <= 100;
      power[j].desired = value;
    }
  } else if (type == 35 && !enabled)
    active = w & 1;
  if (!radio_keyed())
    port[0].evidence = port[1].evidence = 0;
  receive(0);
  receive(1);
#if AUTONOMOUS
  if (stock_monitor()) {
    /* Stock monitoring only. Keep both radios inhibited, never energize
     * the supply and never issue CAT power commands. */
    u32 big=big_board(PEER_ID), early=PEER_ID==9 || PEER_ID==11;
    if (type==35) {
      stock_rx[8]=w&0x3ffffff;
      remote_heat=(((w>>16)&255)*1000+161)/322;
    } else if (type==50) stock_rx[9]=w&65535;
    else if (type==48) { ++stock_rx[10]; ++stock_rx[13]; }
    else if (type==53) ++stock_rx[11]; /* never enter service mode */
    else if (w && type!=33 && type!=34) ++stock_rx[12];
    u32 duty=early ? duty_ic5() : 0;
    status.fault|=peer_protection()|board_supervise(PEER_ID);
    board_finish(3);
    stock_rx[14]=board_reason;
    stock_rx[15]=fan_duty;
    gpio(5,1,!big);
    /* Let the legacy slave finish its peripheral initialization. */
    if (status.ms<750) return;
    static u32 before, last;
    if (type>=33 && type<=35) { last=status.ms; status.received=w; }
    if (last && status.ms-last>400) status.fault|=LINK;
    /* Six 2K and two early 1.3K slaves alias both receive slots. */
    u32 id=PEER_ID;
    int shared=id==4 || id==5 || (id>=9 && id<=11) ||
               id==24 || id==26 || id==27;
    u32 bits=ptt_levels(), now=(bits&1)?1:bits;
    if (before && before!=now) now=0; /* release before changing inputs */
    u32 reply=0, fans=0;
    /* Legacy wire freshness, separate from the 250 ms AUTO fault policy.
     * The newer second pair needs cooling demand in the stock image.
     * Approximate its enable by OPERATE and the remote thermal demand. */
    u32 recent=id==1 || id==2 || (id>=6 && id<=8) || (id>=17 && id<=19) ||
               id==25 || id==28 || (id>=34 && id<=36);
    static u32 captured, qualified[4], edge[4];
    for (u32 j=0;j<4;j++) {
      if (edge[j]!=last_edge[j]) {
        edge[j]=last_edge[j];
        if (!recent || j<2 || ((stock_rx[8]&64) && remote_heat>=135)) {
          captured|=1u<<j;
          qualified[j]=status.ms;
        }
      }
      if ((captured&(1u<<j)) && status.ms-qualified[j]<(recent?100u:1000u))
        fans|=1u<<j;
    }
    if (before!=now) { before=now; reply=(16u<<26)|now; }
    else switch (phase%40) {
      case 0: reply=(7u<<26)|fans|(((~pins(6))>>11)&16); break;
      case 1: if (big) reply=(1u<<26)|(adc(0)&1023)|((adc(8)&1023)<<16);
        break;
      case 2: if (big) reply=(3u<<26)|(adc(3)&1023)|((adc(4)&1023)<<16);
        break;
      case 3:
        if (big || early) reply=(4u<<26)|(big?(adc(5)&1023):duty);
        break;
      case 4: reply=(2u<<26)|(adc(1)&1023)|((adc(2)&1023)<<16); break;
      case 8: reply=(5u<<26)|(port[shared ? active : 0].khz&0xffffff); break;
      case 12:
        if (!shared) reply=(6u<<26)|(port[1].khz&0xffffff);
        break;
    }
    spi_send(reply);
    status.state=status.fault ? FAULT : last ? READY : SYNC;
    return;
  }
#endif
  static u32 last_config;
  if ((type >= 33 && type <= 35) || type == 60)
    last_config = status.ms;
  status.fault |= supervisor();
  if ((STRICT_PEER || sim_read(61)) && status.ms - last_config > 400)
    status.fault |= LINK;
  u32 report = link_report(active);
  u32 slot = phase % 5;
  // Strict lab pair only. Advance even when the measured value is steady.
  u32 generation = STRICT_PEER ? (phase / 5) & 63 : 0;
#if STRICT_PEER
  if (committing) {
    if (status.fault || ptt_levels() || rail_request || rail_qualified ||
        rail_phase || inhibit_mask!=3) {
      status.fault |= LINK;
      committing=0;
    } else if ((int)(status.ms-reset_due)>=0) {
      /* A write to SPI2BUF is not proof the last bit has left SDO2. */
      u32 sr=REG(0x5a10);
      if ((sr & 0x808)==8) {
        mx_reset(LOCAL_ID,partner_id);
      } else if (status.ms-reset_due>=3) {
        status.fault |= LINK;
        committing=0;
      }
    }
    return;
  }
  if (pair_reply_word) {
    u32 ready=pair_good && pair_ready && !status.fault && !ptt_levels() &&
              !rail_request && !rail_qualified && !rail_phase && inhibit_mask==3;
    /* An isolated COMMIT cannot arm reset. Require a preceding READY
     * with the next sequence number, then echo before local reset. */
    u32 accept=ready && (w & PAIR_COMMIT) && prepared &&
               status.ms-prepared_at<=8 && (prepared&63)==pair_seq;
    prepared=ready && !(w & PAIR_COMMIT) ? pair_seq+1 : 0;
    prepared_at=status.ms;
    spi_send(pair_reply_word | (pair_off ? PAIR_OFF : 0) |
             (ready ? PAIR_WAKE : 0) | (accept ? PAIR_COMMIT : 0));
    if (accept) {
      committing=1;
      reset_due=status.ms+1;
    }
  } else
#endif
#if AUTONOMOUS
  {
    /* A fresh owner report can use a normal slot. Never displace a reset
     * reply. Limit extra reports so contact chatter cannot monopolize SPI. */
    static u32 last_owner, last_extra, owner_seq;
    if (owner!=last_owner && phase-last_extra>=6 && slot!=3) {
      last_extra=phase;
      slot=3;
    }
    if (slot==3) {
      generation=(++owner_seq)&63;
      last_owner=owner;
    }
#endif
#if AUTONOMOUS
  static u32 next_notice, serial;
  u32 notice=0;
  if (phase>=next_notice && slot!=2 && slot!=3) {
    if (status.fault && !radio_keyed() && inhibit_mask==3 && !command_bits &&
        !rail_request && status.ms-last_command<=SAFE_MS)
    {
      notice=(51u<<26)|0x1770000|(++serial&255);
      /* Publish a verified retirement once during lockout. */
      for (u32 i=0;i<2;i++)
        if (power[i].offer==((48u+i)<<26)) {
          notice=power[i].offer;
          power[i].offer=0;
          break;
        }
    }
    else if (!status.fault)
      notice=power[0].offer ? power[0].offer : power[1].offer;
  }
  if (notice) {
    next_notice=phase+11;
    spi_send(notice);
  } else
#endif
  if (slot < 2)
    spi_send(((5 + slot) << 26) | (generation << 20) | port[slot].khz | (port[slot].evidence << 17));
  else if (slot == 2)
    spi_send((7u << 26) | ((generation & 3) << 14) | (status.fault ? 0x2000000 : 0) | report | 1);
  else if (slot == 3)
    spi_send((16u << 26) | (generation << 20) | (dual() ? (epoch << 8) | owner
#if AUTONOMOUS
      /* Split the antenna byte around the ten-bit transaction. */
      | ((routes >> 2) & 0xfc) | ((routes & 0xc00) << 8)
#endif
       : ((pins(5) & 4096) ? 0 : 1 + active)));
  else {
    u32 first = board_fixture() ? 1 : 0;
#if AUTONOMOUS
    first=1;
    u32 voltage=(adc(first)*7820u+5000u)/10000u;
#else
    u32 voltage = adc(first) & 1023;
#endif
    spi_send((2u << 26) | (generation << 10) | voltage | ((adc(first + 1) & 1023) << 16));
  }
#if AUTONOMOUS
  }
#endif
  status.state = status.fault ? FAULT : READY;
}
