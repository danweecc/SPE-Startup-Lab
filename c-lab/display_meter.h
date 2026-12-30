/* Display and telemetry only. A new pulse starts a fresh 8-scan window.
 * Keep raw sums until division. Max scaled sum is 8*1023*111. */
#pragma once
struct display_meter {
  unsigned short history[8][4];
  unsigned sum[4], index, kind, forward, reverse;
};

static inline void meter_scan(struct display_meter *m, const unsigned *scan,
                              unsigned kind, unsigned forward, unsigned reverse) {
  if (!scan[0] && !scan[2]) kind = 0;
  if (kind != m->kind || m->forward != forward || m->reverse != reverse) {
    for (unsigned i=0;i<4;i++) m->sum[i]=0;
    m->index=0;
    m->kind=kind;
    m->forward=forward;
    m->reverse=reverse;
  }
  if (!kind) return;
  unsigned short *slot=m->history[m->index&7];
  for (unsigned i=0;i<4;i++) {
    if (m->index>=8) m->sum[i]-=slot[i];
    slot[i]=scan[i];
    m->sum[i]+=scan[i];
  }
  m->index=(m->index==15 ? 8 : m->index+1);
}

static inline unsigned meter_ratio(const struct display_meter *m, unsigned ant) {
  unsigned f=ant ? m->sum[2]*100 : m->sum[0]*m->reverse;
  unsigned r=ant ? m->sum[3]*(m->kind==2 ? 111 : 100) : m->sum[1]*m->forward;
  if (!f) return 0;
  if (r>=f) return 9999;
  unsigned value=((f+r)*100+(f-r)/2)/(f-r);
  return value>9999 ? 9999 : value;
}
