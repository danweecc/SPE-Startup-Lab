/* Private strict lab SPI 0x3a. Four halfwords per round: my ID, then
 * the peer's ID. A peer must echo both halves before release is possible.
 * Bits 18/19 are OFF and restart-ready. The upper six payload bits
 * are a rolling request number (low two bits select the halfword). */
#pragma once
#define PAIR_TYPE 58u
#define PAIR_OFF (1u<<18)
#define PAIR_WAKE (1u<<19)
#define PAIR_LIMIT 32u
static u32 partner_id, pair_seen, pair_seq, pair_last, pair_good, pair_ready;
static u32 part(u32 id, u32 slot) {
  return (id >> ((slot & 1)*16)) & 65535;
}
static u32 observe_part(u32 w, u32 mine) {
  u32 slot = (w >> 20) & 3, n = w & 65535;
  if (slot < 2) {
    if ((pair_seen & (1u<<slot)) && part(partner_id,slot)!=n) return LINK;
    partner_id |= n << (slot*16);
  } else if (n != part(mine,slot)) {
    if (pair_good) return LINK;
    return 0;  /* The other end may still be collecting the first pair. */
  }
  pair_seen |= 1u<<slot;
  if (pair_seen==15 && partner_id && mine) pair_good=1;
  return 0;
}
static u32 pair_payload(u32 mine, u32 seq) {
  return (PAIR_TYPE<<26) | ((seq&63)<<20) | part(seq&2 ? partner_id : mine,seq);
}
#if ROLE == 1
static u32 pair_expected, pair_waiting, pair_started;
static u32 pair_word(void) {
  u32 phase = sim_read(941);
  pair_expected = pair_seq++ & 63;
  pair_waiting = 1;
  if (!pair_started) pair_started=status.ms;
  return pair_payload(sim_read(131),pair_expected) |
         (phase ? PAIR_OFF : 0) | (phase>=3 ? PAIR_WAKE : 0);
}
static void pair_reply(u32 w) {
  if ((w>>26)==PAIR_TYPE && pair_waiting && ((w>>20)&63)==pair_expected) {
    pair_waiting=0;
    if (observe_part(w,sim_read(131))) fail(LINK);
    pair_last=status.ms;
    pair_ready = pair_good && (w&PAIR_OFF) && (w&PAIR_WAKE);
  }
  if (pair_started && status.ms-(pair_last ? pair_last : pair_started)>PAIR_LIMIT)
    fail(LINK);
  sim_out(942,partner_id);
  sim_out(943,pair_good && !status.fault);
  sim_out(944,pair_ready && !status.fault && status.ms-pair_last<=8);
}
#else
static u32 pair_off, pair_reply_word;
static void peer_handshake(u32 w) {
  pair_reply_word=0;
  if (pair_seen && status.ms-pair_last>PAIR_LIMIT) status.fault |= LINK;
  if ((w>>26)==PAIR_TYPE) {
    u32 seq=(w>>20)&63;
    if (pair_seen && (((seq-pair_seq)&63)==0 || ((seq-pair_seq)&63)>=32)) return;
    pair_seq=seq;
    pair_last=status.ms;
    status.fault |= observe_part(w,identity.session);
    pair_off=!!(w&PAIR_OFF);
    pair_ready=pair_off && (w&PAIR_WAKE);
    pair_reply_word=pair_payload(identity.session,seq);
  }
}
#endif
