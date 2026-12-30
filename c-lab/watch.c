/* Receive-only virtual CPU1. Settings writes only on the private offline bus.
 * CPU2 clocks the link. Optional PC messages are confined to Unified. */
#include "profile.h"
#include "state.h"
#include "supervisor.h"
#include "stock_monitor.h"
void standby_antenna(void);
void combined(u32 tick);
void live_display(void);
volatile struct report status __attribute__((section(".report")));
void settings_tick(void);
void protection_init(void);
void protection_service(void);
u32 menu(u32 key);
static u32 last_report, page;
static volatile u32 half;
static u32 sample_at, paint_at;
u32 paint_due(void) {
  if ((int)(status.ms - paint_at) < 0)
    return 0;
  paint_at = status.ms + 100;
  return 1;
}
static void inhibit_all(void) {
  status.permit = 0;
  gpio(5, 2, 1);
  gpio(0, 128, 0);
}
static void latch(u32 cause) {
  inhibit_all();
  if (!status.fault) {
    status.state = FAULT;
    lcd(1, "FAULT - RESET REQUIRED");
    led(FAULT);
  }
  status.fault |= cause;
}
void fail(u32 cause) { latch(cause == PROTECT ? HARD_PROTECT : cause); }
void state(u32 next) { status.state = next; }
#include "mx_reset.h"
#if AUTONOMOUS
static void park_init(void);
#endif
#if AUTONOMOUS
static u32 observed_band[2];
#endif
void boot(void) {
#if AUTONOMOUS
  observed_band[0]=observed_band[1]=2;
#endif
  inhibit_all();
#if AUTONOMOUS
  park_init();
  extern void clear_borrowed(void);
  clear_borrowed();
  extern void counter_init(void);
  counter_init();
#endif
  // RF1 must be latched high before enabling its driver.
  *(volatile u32 *)0xbf886144u = 2;
  mx_resume();
  hal_init();
  protection_init();
  sample_at = 1;
  paint_at = 100;
  for (u32 dev = 32; dev <= 34; dev++) {
    expander(dev, 0, 0);
    expander(dev, 1, 0);
  }
  status.state = SYNC;
  lcd(0, "CPU1 LAB / RX ONLY");
  lcd(1, "WAIT FOR CPU2");
  lcd(2, "PA LOCKED OUT");
}
/* RD0 holds the external divider reset when high. The interrupt only
 * closes/opens the gate and publishes a completed count. */
static volatile u32 gate_sample;
u32 counter_sample(void) {
  u32 value = gate_sample;
  gate_sample = 0;
  return value;
}
#if AUTONOMOUS
/* IC1 is an activity hint only. Keep RD0 asserted during rearm.
 * Mask before stopping capture, then discard any pending edge. */
static volatile u32 first_seen;
/* Transfer evidence must survive a fault or a skipped telemetry pass.
 * Only the gate ISR advances this history. Zero at boot is unknown. */
u32 live_counter_activity(void);
static volatile u32 gate_at, empty_gates, busy_gates;
u32 transfer_gate_state(void) {
  extern u32 counter_is_pickup(void);
  extern u32 independent_rf_block(void);
  u32 block=independent_rf_block();
  if (!counter_is_pickup()) return block;
  if ((MX_SFR(0xc00)&0x800a)!=0x800a || status.ms-gate_at>10) return 1;
  if (busy_gates>=2) return 3;
  if (busy_gates || live_counter_activity()) return 2;
  return block || empty_gates<2;
}
u32 live_counter_activity(void) {
  return first_seen || MX_SFR(0xc10) || (MX_SFR(0x81030)&32);
}
static inline void capture_stop(void) {
  MX_SFR(0x81064) = 32;
  MX_SFR(0x2000) = 0;
  MX_SFR(0x81034) = 32;
}
void first_edge_irq(void) {
  capture_stop();
  first_seen = 1;
}
#endif
static void gate_tick(void) {
  static u32 remaining, mult, open;
  if (!mult) {
    if (!sim_read(1015)) return;
    u32 id = sim_read(50);
    mult = id < 32 && ((0x80e08009u >> id) & 1) ? 1 : 2;
    gpio(3, 1, 1);
    *(volatile u32 *)0xbf8860c4u = 1;
    *(volatile u32 *)0xbf800c00u = 0x800a;
    *(volatile u32 *)0xbf800c20u = 0xffffffff;
#if AUTONOMOUS
    capture_stop();
    MX_SFR(0x810a4) = 31u << 8;
    MX_SFR(0x810a8) = 4u << 8; /* vector 5, IPL 1 */
#endif
    remaining = 2 / mult;
    return;
  }
  if (--remaining) return;
  if (open) {
#if AUTONOMOUS
    /* A late edge can be pending when the higher-priority timer runs. */
    u32 activity = first_seen || (MX_SFR(0x81030) & 32);
    capture_stop();
#endif
    gpio(3, 1, 1);
    u32 n = *(volatile u32 *)0xbf800c10u;
    u32 sample = (mult << 24) | (n > 65535 ? 65536 : n);
#if AUTONOMOUS
    sample |= activity << 23;
    if (status.ms-gate_at>10) empty_gates=busy_gates=0;
    gate_at=status.ms;
    if (activity || n) {
      empty_gates=0;
      if (busy_gates<2) ++busy_gates;
    } else {
      busy_gates=0;
      if (empty_gates<2) ++empty_gates;
    }
#endif
    gate_sample = sample;
    remaining = 2 / mult;
  } else {
    *(volatile u32 *)0xbf800c10u = 0;
#if AUTONOMOUS
    first_seen = 0;
    MX_SFR(0x2000) = 0x80e1;
    MX_SFR(0x81034) = 32;
    MX_SFR(0x81068) = 32;
#endif
    gpio(3, 1, 0);
    remaining = 16 / mult;
  }
  open ^= 1;
}
void on_timer(void) {
  gate_tick();
  if (!(sim_read(1015) & 0x10000) || status.fault || protection_pending() ||
      (pins(0) & 0xc000) != 0xc000)
    inhibit_all();
  if (++half == 2) {
    ++status.ms;
    half = 0;
  }
}
#include "pair_boot.h"
#include "safety_link.h"
#include "park.h"
static u32 pc_frame(void);
/* Replacement pair only. Traffic in one slot cannot refresh another.
 * LINK is latched until restart, even if all reports resume. */
static u32 reports_complete;
static u32 check_reports(u32 word) {
  u32 type = word >> 26;
  static u32 generation[5];
  static u32 seen, when[5], began;
  u32 now = status.ms;
  if (!seen) began = now;
  u32 i = type == 2 ? 0 : type == 5 ? 1 : type == 6 ? 2 :
          type == 7 ? 3 : type == 16 ? 4 : 5;
  if (i < 5 && (sim_read(1015) & 0x10000)) {
    u32 seq = i == 3 ? (word >> 14) & 3 : (word >> (i == 0 ? 10 : 20)) & 63;
    u32 delta = (seq - generation[i]) & 63;
    // Do not deliver duplicate/backward reports to the application.
    if ((seen & (1u << i)) && (!delta || (i != 3 && delta >= 32))) {
      word = 0;
      i = 5;
    } else generation[i] = seq;
  }
  if (i < 5) {
    seen |= 1u << i;
    when[i] = now;
  }
  reports_complete = seen == 31;
  if (!seen) return word;
  for (i = 0; i < 5; ++i)
    if (now - ((seen & (1u << i)) ? when[i] : began) > SAFE_MS) {
      latch(LINK);
      break;
    }
  if (status.fault & LINK) {
    sim_out(992, 0);
    sim_out(988, 3);
    sim_out(1004, 0);
    sim_out(1008, 0);
  }
  return word;
}

#if AUTONOMOUS
extern u32 spi_waiting(void);
volatile unsigned stock_rx[16];
extern u32 monitor_band(u32,u32);

static u32 stock_report(u32 slot) {
  if (slot<2) return ((33u+slot)<<26)|(sim_read(39+slot)&0xffffff);
  u32 power=sim_read(118)%3;
  /* Report the CAT band, independently of the inhibited physical route. */
  if (slot==2) {
    u32 temp=(322*adc(5)+555)/1000;
    u32 route=status.antenna && status.antenna<=6 ? status.antenna : 1;
    return (35u<<26)|(sim_read(41)&1)|(route<<1)|(power<<4)|
           (observed_band[0]<<8)|(observed_band[1]<<12)|((temp>150?150:temp)<<16);
  }
  /* Legacy level bytes only. No AUTO ownership/enable bits. */
  u32 word=50u<<26;
  for (u32 input=0;input<2;input++) {
    u32 row=observed_band[input], early=sim_read(50)==9;
    u32 stride=((profile->layout>>8)&255)==12 ? 36 : 33;
    u32 val=sim_read(50)==24 ? 255 : ee_read(0x8200+stride*input+3*row+power);
    u32 over=sim_read(180+36*input+3*row+power), limit=early?50:100;
    val=over && over<=limit+1 ? over-1 : val<=limit ? val : (early?1:20)*(power+1);
    word|=val<<(8*input);
  }
  return word;
}
#endif
static void link_step(void) {
#if AUTONOMOUS
  u32 tx_credit=spi_waiting();
  u32 word=tx_credit ? spi_read() : 0;
#else
  u32 word=spi_read();
#endif
  u32 type=word >> 26;
#if AUTONOMOUS
  if (stock_monitor()) {
    /* Stock has no authenticated session or rail/mute reply. Never certify
     * a route or release the PA. Only consume legacy measurements. */
    inhibit_all();
    sim_out(992,0);
    sim_out(988,3);
    if (!tx_credit) return;
    if (word) status.received=word;
    if (type>=1 && type<=7) {
      u32 data=word&0x3ffffff;
      if (type<=3) data&=0x03ff03ff;
      if (type==4) data&=sim_read(51)==1 ? 1023 : 65535;
      stock_rx[type-1]=data;
      if (type==1 && (data>>16)>=160 && sim_read(50)!=24 && sim_read(50)!=26)
        latch(HOT);
    } else if (type==16) stock_rx[7]=word&3;
    else if (word) ++stock_rx[12];
    if (type==7) {
      last_report=status.ms;
      sim_out(32,word&31);
      if (++status.good>=2 && status.state==SYNC && !status.fault) {
        status.state=READY;
        lcd(1,"STOCK SPI / RX ONLY");
        led(READY);
      }
    } else if (type==2) {
      sim_out(33,((word&1023)*7820+5000)/10000);
      sim_out(34,(word>>16)&1023);
    } else if (type==5 || type==6) {
      u32 id=sim_read(50);
      u32 shared=sim_read(51)==1 || id==9 || id==11;
      u32 input=shared ? sim_read(41)&1 : type-5;
      observed_band[input]=monitor_band(word&0xffffff,observed_band[input]);
      sim_out(30+type,word&0xffffff);
    } else if (type==16 && (word&3)!=3) {
      sim_out(37,word&3);
      if (word&3) sim_out(41,(word&3)-1);
    }
    static u32 next, index;
    u32 out=0;
    if (sim_read(38)==1 && (int)(status.ms-next)>=0) {
      next=status.ms+10;
      out=stock_report(index++%4);
      ++status.sent;
    }
    spi_send(out);
    return;
  }
#endif
  if (sim_read(63)) {
    word = check_reports(word);
    type = word >> 26;
  }
  if (sim_read(1015) & 0x10000 && sim_read(131)) pair_reply(word);
  observe_ack(word);
#if AUTONOMOUS
  park_receive(word);
#endif
  /* Configuration refresh can outlast the peer timeout. During that
   * interval continue only the inhibited safety report. */
#if AUTONOMOUS
  /* Consume exactly one TX opportunity for each completed exchange.
   * Check timeouts on timer-only passes without displacing pending data. */
  if (tx_credit) {
  /* Continue exchanging IDs during lockout. Send the zero intent first.
   * A diagnostic echo cannot clear a fault or commit a restart. */
  static u32 fault_slot;
  /* While releasing a transmitter, interleave sequenced intent with
   * normal slots. Preserve the slot index and prioritize any withdrawal. */
  static u32 refresh_due;
  u32 refresh=armed && (previous&8) && previous==intent() && !status.fault;
  refresh_due=refresh && !refresh_due;
  u32 recovery=0;
  if (refresh_due || (!storage_ready() && !status.fault && armed)) {
    spi_send(safety_word());
  } else if (armed && !status.fault && word && previous==intent() && !(previous & 11) &&
      sim_read(42)==15 && !(++fault_slot & 3)) {
    spi_send(pair_word());
  } else if (armed && status.fault && word && !previous && (++fault_slot & 3)==2 &&
      !park.since && (status.fault & (LINK|PEER))) {
    spi_send((54u<<26)|SAFE_TAG|sim_read(50));
  } else if (armed && status.fault && word && !previous && (fault_slot & 3)==2 &&
             (recovery=park_reply())) {
    spi_send(recovery);
  } else if (armed && status.fault && word && !previous && !(fault_slot & 3)) {
    spi_send(pair_word());
  } else
#endif
  if (armed && (previous != intent() || (word && status.fault) ||
                (word && sim_read(42) && !sim_read(38) && !(intent() & 8)))) {
    spi_send(safety_word());
  } else if (word && !status.fault && !sim_read(56) && sim_read(38) == 1) {
    u32 slot = status.sent % ((sim_read(1015)&0x10000) && sim_read(131) ? 6 : sim_read(1015) ? 5 : sim_read(63) ? 4 : 3);
#if AUTONOMOUS
    if (slot==3 && park.pending) {
      spi_send(park.pending);
      park.pending=0;
      ++status.sent;
    } else
#endif
    {
      u32 config = sim_read(39 + (slot == 1));
      if (config <= 0x7ffff && ((config >> 8) & 127) <= (sim_read(61) ? 7 : 6)) {
        /* The legacy 0x23 slot stays standby-only. Supervised pairs use 0x3C. */
        spi_send(armed && slot == 2 ? safety_word()
                 : slot == 5 ? pair_word()
                 : slot == 4 ? (59u<<26) | (1u<<24) | ((sim_read(50) & 63u)<<14) | (AUTONOMOUS ?
                       (sim_read(1015)&255) | (sim_read(160)<<8) | (sim_read(161)<<11)
                       : sim_read(1015)&0x3fff)
                 : slot == 3   ? pc_frame()
                 : slot == 2 ? 0x8c002202u | (sim_read(41) & 1)
                             : ((33u + slot) << 26) | config);
        ++status.sent;
      } else
        latch(INVALID);
    }
  }
#if AUTONOMOUS
  else spi_send(0);
  }
#endif
  if (word)
    status.received = word;
  if (type == 7) {
    last_report = status.ms;
    if (sim_read(61) && (word & 0x2000000))
      latch(PEER);
    sim_out(32, word & 0x3ffffff);
    if (++status.good >= 2 && status.state == SYNC && !status.fault &&
        (!sim_read(63) || reports_complete)) {
      status.state = READY;
      lcd(1, sim_read(56) ? "CHECK SETTINGS" : "CPU2 REPORTS PRESENT");
      led(READY);
    }
  } else if (type == 2) {
    sim_out(33, word & 1023);
    sim_out(34, (word >> 16) & 1023);
  } else if (type == 5 || type == 6) {
    sim_out(30 + type, word & 0x1ffff);
    if (sim_read(63) && type == 5 + sim_read(41))
      sim_out(178, (word >> 17) & 7);
  } else if (type == 16) {
    u32 ptt = word & 3;
    owner_epoch = (word >> 8) & OWNER_MASK;
#if AUTONOMOUS
    echoed_routes = ((word >> 2) & 63) | ((word >> 12) & 192);
#endif
    if (ptt == 3 || (ptt && ptt != 1 + sim_read(41))) {
      sim_out(992, 0);
      sim_out(988, 3);
    }
    sim_out(37, ptt);
    if (!sim_read(63))
      lcd(3, ptt == 1   ? "PTT IN1 / INHIBIT"
             : ptt == 2 ? "PTT IN2 / INHIBIT"
                        : "PTT IDLE");
  }
}

#if AUTONOMOUS
void link_idle(void) {
  storage_idle();
  if (!spi_waiting()) return;
  if (sim_read(139)==1 || sim_read(139)==3) {
    (void)spi_read();
    spi_send(0);
    return;
  }
  link_step();
}
#endif

static void service(void) {
#if AUTONOMOUS
  startup_transfer();
#endif
  protection_service();
  u32 sample = (int)(status.ms - sample_at) >= 0;
  if (sample)
    sample_at = status.ms + 1;
  u32 faults = supervisor();
  if (faults)
    latch(faults);
  if (sim_read(63) && sim_read(128) == 2)
    latch(HARD_PROTECT);
  if (sim_read(V_ENABLE))
    latch(INVALID);
  if (sim_read(63) && sim_read(117)) {
    sim_out(117, 0);
    configure();
    empty_target();
    sim_out(42, 12);
    extern void invalidate_route(void);
    invalidate_route();
  }
  settings_tick();
  link_step();
  /* The replacement peer reports every 2.5 ms. Do not complete a short
   * search on stale PTT/health while waiting for the legacy timeout. */
  u32 timeout = stock_monitor() ? 400 : sim_read(63) ? 10 : 400;
  if (last_report ? status.ms - last_report > timeout : status.ms > 2300)
    latch(LINK);
  if (sim_read(63)) {
    combined(sample);
    if (sample) {
      extern void fit_tick(u32, u32);
      u32 mode = sim_read(110);
      fit_tick(status.ms, status.fault || mode == 4 || mode == 5 || mode == 6 ||
               ((pins(0) & 0xc000) != 0xc000));
    }
    return;
  }
  if (sim_read(V_TUNE) || sim_read(8)) {
    if (status.state != READY || sim_read(37) || adc(2) || !sim_read(60) ||
        sim_read(57) || sim_read(42) || sim_read(V_TUNE) != 2)
      latch(HARD_PROTECT);
    if (!status.fault)
      plateau_tick(OFF | KEYED);
    return;
  }
  if (sample && !sim_read(42))
    instruments();
  if (sim_read(59)) {
    lcd(4, sim_read(59) == 1 ? "SAVED" : "REJECTED / CHECK SET");
    sim_out(59, 0);
  }
  u32 remote = remote_key();
  u32 key = keypad();
  if (!status.fault && menu(key ? key : remote))
    return;
  if (!status.fault && !page && sample && paint_due())
    live_display();
  if ((remote == 4 || key == 4) && !status.fault)
    standby_antenna();
  if (remote == 1 && !status.fault && !sim_read(53))
    sim_out(41, sim_read(41) ^ 1);
  if (key == 12 || remote == 12) {
    page ^= 1;
    lcd(2, page ? "DISPLAY / PEER MONITOR" : "PA LOCKED OUT");
  }
}
void lcd_flush(void);
/* Replacement pair only. The two low bytes use the original C8 layout.
 * Bit 16 requests temporary control. Bit 17 identifies the selected input.
 * The inactive byte is FF since it has no qualified route. */
static u32 pc_frame(void) {
  static u32 cached, level;
  u32 side = sim_read(41) & 1, band = status.band, power = sim_read(118) % 3;
  u32 valid = band && band <= 11 && status.state == READY && sim_read(60);
  u32 mode = sim_read(110);
  u32 allow =
      valid && sim_read(153) && (mode == 2 || mode == 3) && !sim_read(137);
  if (valid) {
    u32 row = band == 3 ? 10 : band > 3 ? band - 2 : band - 1;
    u32 tag = 1 + power + 3 * row + 64 * side;
    if (tag != cached || sim_read(155) != 0) {
      sim_out(155, 0);
      u32 stride = ((profile->layout >> 8) & 255) == 12 ? 36 : 33;
      u32 x = sim_read(50) == 24
                  ? 255
                  : ee_read(0x8200 + stride * side + 3 * row + power);
      u32 override = sim_read(180 + 36 * side + 3 * row + power);
      u32 early = sim_read(50) == 9, limit = early ? 50 : 100;
      level = override && override <= limit + 1 ? override - 1
              : x <= limit ? x
                           : (early ? 1 : 20) * (power + 1);
      cached = tag;
    }
  } else
    cached = 0;
#if AUTONOMOUS
  extern u32 feedback_target(u32);
  u32 output=feedback_target(level);
#else
  u32 output=level;
#endif
  sim_out(154, valid ? output : 255);
  return 0xc8000000u | (AUTONOMOUS && sim_read(153) ? 1u<<18 : 0) | (side << 17) | (allow << 16) |
         (side ? (output << 8) | 255 : 0xff00 | output);
}
void foreground(void) {
  extern void route_deadline(void);
  route_deadline();
  if (sim_read(950)) board_probe();
  extern void journal_recover(void);
#if AUTONOMOUS
  extern void storage_tick(void);
  if (sim_read(139)==1) {
    inhibit_all();
    link_idle();
    if (sim_read(141)>=1 && sim_read(141)<=3) { storage_tick(); return; }
    if (status.fault || adc(0) || adc(2) || (pins(0)&0xc000)!=0xc000)
      sim_out(139,3);
    else journal_recover();
    if (sim_read(139)==3) fail(BUS);
    return;
  }
  if (sim_read(139)==3) { inhibit_all(); return; }
  if (!storage_ready()) {
    inhibit_all();
    protection_service();
    link_step();
    if (!(status.fault&BUS)) storage_tick();
    if (status.fault) { fail(status.fault); status.state=FAULT; }
    return;
  }
  sim_out(138,!!(sim_read(151)||sim_read(37)));
#else
  if (sim_read(139)) {
    if (sim_read(139) == 1) {
      inhibit_all();
      if (adc(2) || adc(0) || sim_read(37) || supervisor() || status.fault) {
        sim_out(139, 3);
        return;
      }
      journal_recover();
    }
    return;
  }
#endif
  extern u32 dashboard_reply;
  dashboard_reply=0;
#if AUTO_GRAPHICS
  /* The settings audit can finish on the first instruments pass. Give
   * that pass the slot. The next one can start the LCD and route fetch. */
  u32 starting=!sim_read(252) && sim_read(42);
#endif
  service();
  if (stock_monitor()) inhibit_all();
  extern u32 protection_pending(void);
  if (protection_pending())
    protection_service();
#if AUTONOMOUS
  extern void route_input(void);
  if (status.fault) { inhibit_all(); status.state=FAULT; }
  route_input();
  u32 serviced=sim_read(141)>=1 && sim_read(141)<=3;
#if AUTO_GRAPHICS
  u32 split=starting && !sim_read(42) && !status.fault && !serviced;
  if (!split)
#endif
    storage_tick();
#endif
  panel_update();
  if (!sim_read(63) || !(sim_read(133)&1))
    lcd_flush();
  if (sim_read(63)) {
    extern void config_tick(void);
#if AUTONOMOUS
    if (!serviced)
#endif
      config_tick();
    capture_state();
    extern void telemetry_tick(void);
#if AUTO_GRAPHICS
    u32 before_telemetry=sim_read(135);
#endif
    telemetry_tick();
    // Avoid combining a DMA page submission and scan-line composition.
    // The idle PMP pump continues to drain the pinned frame.
    // Keep large dashboard replies and LCD composition in separate slices.
    if (!dashboard_reply && (sim_read(133) & 1) &&
#if AUTO_GRAPHICS
        /* A settings commit can still be active while the journal status
         * is changing. Defer composition, never protection or PMP timeout. */
        (status.fault || (!split && !serviced && !sim_read(42) && sim_read(141)!=2 &&
                         sim_read(135)==before_telemetry)) &&
#endif
        (status.fault || sim_read(137) != 1 || sim_read(141) != 2))
      draw_step();
#if AUTO_GRAPHICS
    /* A bounded foreground slice. No host jump into the idle pump. */
    extern void lcd_slice(void);
    lcd_slice();
#endif
  }
}
