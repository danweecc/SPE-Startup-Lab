/* Compile the identical CPU1 state machine with a deterministic page port.
 * Test only. No file or device access. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "profile.h"
static u8 dma[64];
#define DMA dma
#include "transfer.c"
volatile struct report status;
static u32 regfile[160];
u32 sim_read(u32 k) { return regfile[k]; }
void sim_out(u32 k, u32 v) { regfile[k] = v; }
void remote_tx(u8 v) { (void)v; }
u32 adc(u32 k) {
  (void)k;
  return 0;
}
u32 ee_read(u32 a) {
  (void)a;
  return 255;
}
static u8 original[SCRATCH], target[SCRATCH], media[SCRATCH + 32768],
    before[sizeof media];
static struct change_log {
  u32 a;
  u8 bytes[64];
} logbook[512];
static int length;
static void execute(int logging, int interrupt) {
  unsigned limit = 5000;
  while (phase != DONE && phase != BROKEN) {
    assert(limit--);
    u32 a = sim_read(140);
    assert(a + 64 <= sizeof media && a % 64 == 0);
    switch (sim_read(141)) {
    case 1:
      memcpy(dma, media + a, 64);
      break;
    case 2:
      if (logging) {
        assert(length < 512);
        logbook[length].a = a;
        memcpy(logbook[length++].bytes, dma, 64);
      }
      if (interrupt && a < SCRATCH) {
        memcpy(media + a, dma, 23);
        return;
      }
      memcpy(media + a, dma, 64);
      break;
    }
    sim_out(141, 4);
    journal_step();
  }
}
static void restart(void) {
  memset(staged, 0, sizeof staged);
  memset(head, 0, sizeof head);
  memset(page, 0, sizeof page);
  memset(dma, 0, sizeof dma);
  first = end = used = active = writing = 0;
  sim_out(141, 0);
  journal_start(1);
}
int main(void) {
  for (u32 id = 0; id < 37; id++) {
    sim_out(50, id);
    length = 0;
    for (u32 j = 0; j < SCRATCH; j++)
      original[j] = (u8)(j * 7 + id);
    memcpy(media, original, SCRATCH);
    memset(media + SCRATCH, 255, 32768);
    memcpy(target, original, SCRATCH);
    first = 0;
    end = total();
    for (u32 j = 0; j < end; j++) {
      u32 f = field(j), a = addr(j, f), bits = mask(j, f);
      u8 v = j < map()->count ? (~original[a]) & bits
                              : ((j - map()->count) % 3 == 0   ? 32
                                 : (j - map()->count) % 3 == 1 ? 121
                                                               : 65);
      staged[j] = v;
      target[a] = (original[a] & ~bits) | v;
    }
    sim_out(141, 0);
    journal_start(0);
    execute(1, 0);
    assert(phase == DONE && !memcmp(target, media, SCRATCH));
    memcpy(before, original, SCRATCH);
    memset(before + SCRATCH, 255, 32768);
    int cuts = 0, repeats = 0;
    for (int n = 0; n < length; n++) {
      u32 a = logbook[n].a;
      const int prefixes[] = {0, 1, 31, 63, 64};
      for (int t = 0; t < 5; t++) {
        memcpy(media, before, sizeof media);
        memcpy(media + a, logbook[n].bytes, prefixes[t]);
        int committed = n == length - 1 && prefixes[t] == 64;
        restart();
        if (a < SCRATCH && t == 2) {
          execute(0, 1);
          restart();
          repeats++;
        }
        execute(0, 0);
        assert(phase == DONE &&
               !memcmp(media, committed ? target : original, SCRATCH));
        cuts++;
      }
      if (n == length - 1) {
        memcpy(media, before, sizeof media);
        media[SCRATCH + 1] ^= 1;
        restart();
        execute(0, 0);
        assert(phase == BROKEN && !memcmp(media, before, SCRATCH));
        memcpy(media, before, sizeof media);
        media[BACKUP(0)] ^= 1;
        restart();
        execute(0, 0);
        assert(phase == BROKEN && !memcmp(media, before, SCRATCH));
      }
      memcpy(before + a, logbook[n].bytes, 64);
    }
    printf("%u,%d,%d,%d\n", id, length, cuts, repeats);
  }
}
int direct_control(u32 kind, u32 v) {
  (void)kind;
  (void)v;
  return 0;
}
