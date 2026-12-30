/* Private simulator SPI extension. No access to PA enable pins.
 * 3C: marker, low PTT generation[23:16], sequence[15:8], release[3], input[2], supply[1:0].
 * 07: fault[25], marker[24], echo[23:16], mask[13:12], command[11:10],
 *     qualified[9:8], AUTO analog quiet[7], state[6:4], reason[3:1], alive[0]. Mask 3 inhibits both. */
#pragma once
#define SAFE_TAG (1u << 24)
#define SAFE_MS 10u
/* AUTO 10-bit transaction. 10 reports routes in [19:18,7:2] and
 * transaction in [17:8]. 3C returns its top bits in [7:6]. */
#define ROUTE_CHECKED (1u<<25)
#define OWNER_MASK (AUTONOMOUS ? 1023u : 255u)
#if ROLE == 1
static u32 intent_sends, owner_epoch;
static u32 serial_no, previous, armed, last_ack, echoed;
#if AUTONOMOUS
static u32 echoed_routes;
static u32 fence, awaiting, confirmed, analog_ok, analog_ms;
static u32 intent(void);
u32 switching_quiet(void) {
  return analog_ok && status.ms-analog_ms<=SAFE_MS && sim_read(1008) &&
         sim_read(988)==3 && previous==intent() && !(previous&8);
}
void require_new_mute(void) {
  fence=serial_no;
  awaiting=1;
  confirmed=0;
}
u32 confirmed_mute(void) { return confirmed; }
#endif
static u32 intent(void) {
  return status.fault || ((sim_read(1015)&0x10000) && !pair_good) ? 0 : (sim_read(960) & 3) |
           ((sim_read(41) & 1) << 2) | (sim_read(992) ? 8 : 0);
}
static void observe_ack(u32 w) {
  if (!sim_read(968)) {
    sim_out(1008, 0);
    armed = previous = echoed = serial_no = 0;
    return;
  }
  if (!armed) {
    armed = 1;
    previous = 16;
    last_ack = status.ms;
    sim_out(1000, 0);
    sim_out(1004, 0);
    sim_out(988, 3);
  }
  u32 seq = (w >> 16) & 255;
  if ((w >> 26) == 7 && (w & SAFE_TAG) && seq != echoed &&
      ((serial_no - seq) & 255) < 5 && ((seq - echoed) & 255) < 128) {
    echoed = seq;
    last_ack = status.ms;
    u32 match = ((w >> 10) & 3) == (intent() & 3);
#if AUTONOMOUS
    analog_ok = match && (w & 128) && !(w & (1u<<25)) &&
                previous==intent() && ((serial_no-seq)&255)<intent_sends;
    analog_ms = status.ms;
    if (!analog_ok) confirmed=0;
#endif
    sim_out(1000, (w >> 4) & 7);
    sim_out(1004, match ? (w >> 8) & 3 : 0);
    /* A default mask of 3 is not an acknowledgement. Require a reply
     * from the current inhibit epoch, including after sequence rollover. */
    if (match && !(intent() & 8) && previous == intent() &&
        ((serial_no - seq) & 255) < intent_sends)
    {
      sim_out(1008, ((w >> 12) & 3) == 3);
#if AUTONOMOUS
      /* Reject responses to commands sent before the settling interval. */
      u32 distance=(seq-fence)&255;
      if (analog_ok && awaiting && distance && distance<128 && sim_read(1008) &&
          (intent()&3) && sim_read(1004)==(intent()&3) && !(w&(1u<<25))) {
        awaiting=0;
        confirmed=1;
      }
#endif
    }
    u32 release = (w >> 12) & 3;
    u32 target = 1 + ((intent() >> 2) & 1);
    sim_out(988, match && previous == intent() && (intent() & 8) &&
                     sim_read(37) == target && release == target &&
                     ((serial_no - seq) & 255) < intent_sends
                 ? release : 3);
  }
  if (status.ms - last_ack > SAFE_MS) {
    sim_out(988, 3);
    sim_out(1004, 0);
    sim_out(1008, 0);
    fail(LINK);
  }
}
static u32 safety_word(void) {
  if (previous != intent()) {
#if AUTONOMOUS
    confirmed=analog_ok=0;
#endif
    sim_out(988, 3);
    sim_out(1008, 0);
    intent_sends = 0;
  }
  /* The ack window is five words. Saturate so sequence wrap cannot
   * withdraw a valid release on a long, unchanged request. */
  if (intent_sends < 5) ++intent_sends;
  previous = intent();
  serial_no = (serial_no + 1) & 255;
  u32 flags=0;
#if AUTONOMOUS
  u32 heat=adc(5);
  flags=(heat>=180 ? 3u : heat>=135 ? 2u : heat>=100 ? 1u : 0u)<<4;
  /* U_TX follows expander readback, contact settling and pre-bias.
   * Require CPU2 to have observed the same antenna pair and PTT. */
  flags |= (owner_epoch >> 2) & 0xc0u;
  if ((previous&8) && sim_read(37)==1+((previous>>2)&1) &&
      echoed_routes==(sim_read(1015)&255) && sim_read(60) && pair_good)
    flags |= ROUTE_CHECKED;
#endif
  return (60u << 26) | SAFE_TAG | (serial_no << 8) | ((owner_epoch&255) << 16) | flags | previous;
}
#else
static u32 command_bits, seen_seq, last_command, enabled, inhibit_mask;
/* SIM 1013 is opt-in. Bits 0/1 are independent PTTs, bit 2 enables
 * this fixture. Bits 7:4 and 11:8 are the two virtual antenna ports. */
static u32 owner, epoch, echo_epoch, locked, last_sample;
static u32 dual(void) { return STRICT_PEER || (sim_read(1013) & 4); }
static void sample_owner(void) {
  u32 sample = STRICT_PEER ? (have_routes && status.ms-route_time <= 10 ? routes : 0)
                           : sim_read(1013) & 4095;
  if (peer_board()) sample = (sample & ~3u) | ptt_levels();
  u32 ant1 = (sample >> 4) & 15, ant2 = sample >> 8;
  if (sample != last_sample) {
#if AUTONOMOUS
    /* No change of assignment under a held PTT, even to another valid port. */
    if ((last_sample&3) && (sample&3)) locked=1;
#endif
    epoch = (epoch + 1) & OWNER_MASK;
    last_sample = sample;
  }
  u32 raw = sample & 3;
  if (!dual() || !raw) {
    locked = owner = 0;
    return;
  }
  u32 invalid=!ant1 || !ant2 || ant1 == ant2 || ant1 > 6 || ant2 > 6;
#if AUTONOMOUS
  if ((raw==1 && ant1 && ant1<=6 && ant2==8) ||
      (raw==2 && ant2 && ant2<=6 && ant1==8)) invalid=0;
#endif
  if (invalid ||
      raw == 3 || (owner && owner != raw))
    locked = 1;
  owner = locked ? 3 : raw;
}
#if AUTONOMOUS
/* CPU2 timer ticks at 2 kHz. Allow one missed 1 ms renewal. A late
 * packet cannot revive a release after expiry, even on this same pass. */
#define RELEASE_TICKS 5u
static u32 renewed_at, tx_arm, tx_arm_epoch;
static void revoke(void) {
  tx_arm=0;
  command_bits &= ~8u;
  peer_mask(3);
  if (owner) { locked=1; owner=3; }
}
static u32 local_ready(u32 request, u32 tx) {
  u32 level=request&3;
  return pair_good && !pair_off && !status.fault && !locked &&
         owner==1+((request>>2)&1) && ptt_levels()==owner &&
         tx==epoch && have_routes && status.ms-route_time<=SAFE_MS &&
         level && rail_request==level && rail_qualified==level;
}
#endif
static void receive_command(u32 w) {
#if AUTONOMOUS
  if ((enabled && status.ms-last_command>SAFE_MS) ||
      ((command_bits & 8) && phase-renewed_at >= RELEASE_TICKS)) {
    status.fault |= LINK;
    command_bits=rail_request=0;
    peer_mask(3);
  }
#endif
  if (STRICT_PEER && (w >> 26) == 59 && (w & 0x3f00000u) == SAFE_TAG) {
    /* Private paired lab protocol only. Never accept routing or power
     * commands for a different profile, even if the previous route matched. */
    if (((w >> 14) & 63u) != PEER_ID) {
      have_routes = 0;
      status.fault |= LINK;
      rail_request = command_bits = 0;
      sim_out(960, 0);
      board_finish(3);
      return;
    }
    radio_modes[0] = (w >> 8) & 7;
    radio_modes[1] = (w >> 11) & 7;
    routes = (w & 255) << 4;
    route_time = status.ms;
    have_routes = 1;
  }
  sample_owner();
#if AUTONOMOUS
  if (!owner || locked || tx_arm_epoch!=epoch) tx_arm=0;
#endif
  if (STRICT_PEER && !enabled && (w >> 26) != 60) return;
  if (!STRICT_PEER && !sim_read(968)) {
    if (enabled) sim_out(960, 0);
    enabled = command_bits = seen_seq = 0;
    return;
  }
  if (!enabled) {
    enabled = 1;
    last_command = status.ms;
  }
  /* WATCH reserves fields used for the AUTO route and transaction. */
  if ((w >> 26) == 60 && (w & SAFE_TAG) &&
      !(w & (dual() ? 0x20000f0u : 0x2ff00f0u) &
        ~(AUTONOMOUS ? (ROUTE_CHECKED | 0xf0u) : 0u))) {
    u32 seq = (w >> 8) & 255;
    if (seq != seen_seq && (((seq - seen_seq) & 255) < 128)) {
      u32 tx=(w>>16)&255;
#if AUTONOMOUS
      tx |= (w & 0xc0u) << 2;
      if (w&8) {
        /* A grant cannot select a supply or arm itself. Check before
         * consuming the sequence or extending either watchdog. */
        if (!(w&ROUTE_CHECKED) || !tx_arm || tx_arm!=(w&7) ||
            !local_ready(w,tx) || ((seq-seen_seq)&255)>2 ||
            (!(command_bits&8) && !analog_quiet)) {
          revoke();
          return;
        }
        renewed_at=phase;
      } else {
        if (command_bits&8) revoke();
        tx_arm=local_ready(w,tx) ? w&7 : 0;
        tx_arm_epoch=tx;
      }
#endif
      last_command = status.ms;
      seen_seq = seq;
      echo_epoch = tx;
#if AUTONOMOUS
      static const u8 demand[]={0,100,135,180};
      remote_heat=demand[(w>>4)&3];
#endif
      command_bits = w & 15;
      active = (command_bits >> 2) & 1;
      rail_request = status.fault || (STRICT_PEER && !have_routes) ? 0 : command_bits & 3;
      sim_out(960, rail_request);
    }
  }
  if (status.ms - last_command > SAFE_MS)
    status.fault |= LINK;
}
static u32 link_report(u32 active) {
  if (!enabled) { board_finish(3); return 0; }
  u32 cmd = command_bits & 3;
  u32 ok = rail_qualified;
#if AUTONOMOUS
  /* Recheck after this pass's ADC and protection service, including
   * frames that carried no command or a duplicate sequence. */
  if ((command_bits&8) && (!tx_arm || !local_ready(command_bits,echo_epoch)))
    revoke();
#endif
  if (dual() && inhibit_mask && inhibit_mask!=3 && !ok && owner) {
    /* Loss of a qualified rail while keyed requires both radios to unkey. */
    locked=1;
    owner=3;
  }
  inhibit_mask = 3;
  if (status.fault) {
    rail_request = 0;
    sim_out(960, 0);
    ok = 0;
  } else if (cmd && cmd == ok && (command_bits & 8) &&
             ((command_bits >> 2) & 1) == active &&
             (dual() ? owner == active + 1 && echo_epoch == epoch
                     : !(pins(5) & 4096)))
    inhibit_mask = active + 1;
  board_finish(inhibit_mask);
#if STRICT_PEER
  /* Selector and inhibit decisions precede the virtual supply request. */
  gpio(5,1, (!!rail_request && !status.fault) == big_board(PEER_ID));
#endif
  sim_out(988, inhibit_mask);
  return SAFE_TAG |
#if AUTONOMOUS
         (analog_quiet << 7) |
#endif
         (board_reason << 1) | (seen_seq << 16) | (inhibit_mask << 12) |
         (cmd << 10) | (ok << 8) | (rail_phase << 4);
}
#endif
