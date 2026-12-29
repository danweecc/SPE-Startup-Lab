/* Simulator AUTO only. Levels are zero based. A request withdraws TX,
 * then the existing quiet/settling state machine owns the level change. */
struct carrier_rule { unsigned short watts, seconds, mid_watts, drain; };
static const struct carrier_rule carrier_rules[] = {
  {1100,15,0,0}, /* 0 09_11_21_B_V3.pk2 */
  {1050,3,0,0}, /* 1 15_04_26_A_V3.pk2 */
  {1050,3,0,0}, /* 2 24_01_24_A_V3.pk3 */
  {1100,480,0,0}, /* 3 13_05_21_A.pk3 */
  {1120,3,1120,1}, /* 4 13_08_20_D.pk1 */
  {1200,3,0,1}, /* 5 08_06_26_A.pk1 */
  {1050,60,0,0}, /* 6 08_06_26_A_T.pk4 */
  {1050,3,0,0}, /* 7 08_06_26_A_V3.pk2 */
  {1050,3,0,0}, /* 8 08_06_26_A_V3.pk3 */
  {1100,15,0,0}, /* 9 31_07_18_C_15s.pk2 */
  {1200,3,0,1}, /* 10 13_08_20_A.pk1 */
  {1200,15,0,0}, /* 11 14_10_15_A_15s.pk2 */
  {1100,15,0,0}, /* 12 30_09_20_D.pk2 */
  {1100,15,0,0}, /* 13 02_12_20_C.pk2 */
  {1100,15,0,0}, /* 14 09_03_21_A.pk2 */
  {1100,15,0,0}, /* 15 09_11_21_C_V3.pk2 */
  {1050,3,0,0}, /* 16 21_09_22_A_V3.pk2 */
  {1050,3,0,0}, /* 17 19_09_23_A_V3.pk2 */
  {1050,3,0,0}, /* 18 26_07_24_A_V3.pk2 */
  {1050,3,0,0}, /* 19 22_10_24_A_V3.pk2 */
  {1100,480,0,0}, /* 20 29_07_19_A.pk3 */
  {1100,480,0,0}, /* 21 01_07_21_A.pk3 */
  {1100,60,0,0}, /* 22 28_09_21_A_V3.pk3 */
  {1100,60,0,0}, /* 23 18_10_21_B_V3.pk3 */
  {1200,3,0,1}, /* 24 17_05_11_A.pk1 */
  {0,0,0,0}, /* 25 08_06_26_A_T.pk5 */
  {1200,3,0,1}, /* 26 16_03_16_A_3s.pk1 */
  {1200,3,0,1}, /* 27 11_10_17_C_3s.pk1 */
  {2050,90,0,0}, /* 28 02_05_24_A_T.pk4 */
  {1100,480,0,0}, /* 29 17_04_20_E.pk3 */
  {1100,480,0,0}, /* 30 09_04_21_B.pk3 */
  {1100,480,0,0}, /* 31 17_04_20_A.pk3 */
  {1100,480,0,0}, /* 32 30_09_20_D.pk3 */
  {1100,480,0,0}, /* 33 02_12_20_C.pk3 */
  {1050,60,0,0}, /* 34 28_03_25_A_T.pk4 */
  {1050,60,0,0}, /* 35 29_04_25_A_T.pk4 */
  {1050,3,0,0}, /* 36 29_07_25_A_V3.pk3 */
};

struct governor {
  u32 since, last, mean16, tracking, previous, ceiling;
};
static struct governor governor;
u32 derate_reason; /* 1 sustained RF, 2 temperature. Never an authorization. */

static u32 reduce_for(u32 id, u32 level, u32 now, u32 forward,
                      u32 heat, u32 transmitting) {
  const struct carrier_rule *rule=&carrier_rules[id];
  struct governor *g=&governor;
  /* Earlier soft limits leave CPU2's independent 225-count trip intact.
   * Falling edges provide hysteresis. Cooling never raises the output. */
  if (heat>=212) g->ceiling=2;
  else if (heat>=187 && g->ceiling!=2) g->ceiling=1;
  else if (heat<=201 && g->ceiling==2) g->ceiling=1;
  if (heat<=177) g->ceiling=0;
  if (level>2-g->ceiling) {
    g->tracking=g->mean16=0;
    return 2;
  }
  u32 limit=level==2 ? rule->watts : level==1 ? rule->mid_watts : 0;
  if (!transmitting || !limit || !forward || level!=g->previous || now-g->last>2) {
    g->tracking=g->mean16=0;
  }
  g->previous=level;
  g->last=now;
  if (!transmitting || !limit || !forward) return 0;
  /* AN2 forward amplitude uses the same scaling as sample_meters().
   * 16 ms exponential mean. A sampled loss of drive resets immediately. */
  u32 watts=(forward*forward+256)/512;
  g->mean16+=watts-((g->mean16+8)>>4);
  if (g->mean16<limit*16) g->tracking=0;
  else if (!g->tracking) { g->since=now; g->tracking=1; }
  else if (now-g->since>1000u*rule->seconds) {
    g->tracking=g->mean16=0;
    return 1;
  }
  return 0;
}
