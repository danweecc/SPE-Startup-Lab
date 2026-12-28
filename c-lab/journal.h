/* Private simulated page controller, one operation outstanding.
 * Record pages are never addressed from journal contents. */
#define SCRATCH 0x40000u
#define MARK (SCRATCH + 64)
#define BACKUP(j) (SCRATCH + 128 + 64 * (j))
#ifndef DMA
#define DMA ((volatile u8 *)0xa0006000u)
#endif
enum {
  SCAN = 1,
  SAVED,
  META,
  ARMED,
  APPLY,
  APPLIED,
  CLEAR,
  BOOT_CHECK,
  HEADER,
  CHECK,
  UNDO,
  RESTORED,
  SHORT_CHECK,
  SHORT_HEADER,
  SHORT_RESTORE,
  SHORT_APPLY,
  DONE,
  BROKEN
};
static u8 head[64], page[64], expected[64];
static u32 phase, idx, digest, op, where, polls, abort_requested, undoing,
    booting;
/* A separate rotating pair per generation for small single-page edits.
 * The original marker remains authoritative for pending v1 transactions. */
static u32 compact, slot_base;
static u32 meta_address(void) { return compact ? slot_base : SCRATCH; }
static u32 page_base(void) { return map()->groups[idx * 2]; }
static u32 begin_idx(void) { return map()->groups[idx * 2 + 1]; }
static u32 end_idx(void) {
  return idx + 1 < map()->pages ? map()->groups[idx * 2 + 3] : total();
}
static void issue(u32 command, u32 a) {
  sim_out(140, a);
  sim_out(141, command);
}
static void fetch(u32 a, u32 next) {
  phase = next;
  where = a;
  op = 1;
  issue(1, a);
}
static void store(u32 a, u32 next) {
  phase = next;
  where = a;
  op = 2;
  polls = 0;
  for (u32 j = 0; j < 64; j++)
    DMA[j] = expected[j] = page[j];
  issue(2, a);
}
static void add_page(void) {
  digest = crc(digest, idx);
  for (u32 j = 0; j < 64; j++)
    digest = crc(digest, page[j]);
}
static void marker(u8 v, u32 next) {
  for (u32 j = 0; j < 64; j++)
    page[j] = v;
  store(meta_address() + 64, next);
}
static void journal_start(u32 boot) {
  booting = boot;
  compact = 0;
  slot_base =
      sim_read(150) ? SCRATCH : SCRATCH + 0x2100 + 128 * (sim_read(132) & 15);
  abort_requested = undoing = idx = op = 0;
  digest = 65535;
  if (boot) {
    fetch(MARK, sim_read(150) ? SHORT_CHECK : BOOT_CHECK);
    return;
  }
  for (u32 j = 0; j < 64; j++)
    head[j] = 0;
  head[0] = 'S';
  head[1] = 'J';
  head[2] = 1;
  head[3] = sim_read(50);
  head[4] = map()->pages;
  phase = SCAN;
}
static void next_page(u32 action) {
  while (idx < map()->pages && !(head[8 + idx / 8] & (1u << (idx % 8))))
    idx++;
  if (idx < map()->pages) {
    fetch(BACKUP(idx), action);
    return;
  }
  if (action == CHECK) {
    if (get(head + 6, 2) != digest) {
      phase = BROKEN;
      return;
    }
    idx = 0;
    next_page(UNDO);
    return;
  }
  marker(255, CLEAR);
}
static u32 overlay(void) {
  u32 changed = 0;
  for (u32 j = begin_idx(); j < end_idx(); j++) {
    if (j < first || j >= end)
      continue;
#if AUTONOMOUS
    if (local==3 && !staged[map()->count+j]) continue;
#endif
    u32 f = field(j), v = addr(j, f) & 63;
    u8 value = (page[v] & ~mask(j, f)) | (staged[j] & mask(j, f));
    changed |= page[v] ^ value;
    page[v] = value;
  }
  return changed;
}
/* Pack the old bytes and their positions. A complete original-page CRC
 * detects damage outside the intended edits before any rollback write. */
static int short_record(void) {
  if (AUTONOMOUS) return 0; /* No persistent rotating-slot index yet. */
  if (first < begin_idx() || end > end_idx())
    return 0;
  u32 n = 0;
  for (u32 k = 0; k < 64; k++)
    n += page[k] != DMA[k];
  if (n > 40)
    return 0;
  head[2] = 2;
  head[5] = idx;
  head[6] = n;
  put(head + 8, sim_read(132), 4);
  u32 c = 65535, pos = 22;
  for (u32 k = 0; k < 64; k++) {
    c = crc(c, DMA[k]);
    if (page[k] == DMA[k])
      continue;
    head[14 + k / 8] |= 1u << (k % 8);
    head[pos++] = DMA[k];
  }
  put(head + 12, c, 2);
  put(head + 62, sum(head, 62), 2);
  compact = 1;
  for (u32 k = 0; k < 64; k++)
    page[k] = head[k];
  store(slot_base, META);
  return 1;
}
static void backup_next(void) {
  /* Page groups partition the logical field indices in ascending order.
   * Seek once, then stop as soon as the next page starts beyond the edit.
   * Never walk the untouched suffix in a foreground pass. */
  const struct layout *m = map();
  if (!idx && first && m->pages) {
    u32 hi = m->pages;
    while (idx + 1 < hi) {
      u32 mid = (idx + hi) / 2;
      if (m->groups[2 * mid + 1] <= first)
        idx = mid;
      else
        hi = mid;
    }
  }
  if (idx < m->pages && first < end && m->groups[2 * idx + 1] < end) {
    fetch(page_base(), SCAN);
    return;
  }
  if (!head[5]) {
    phase = DONE;
    return;
  }
  put(head + 6, digest, 2);
  put(head + 62, sum(head, 62), 2);
  for (u32 j = 0; j < 64; j++)
    page[j] = head[j];
  store(SCRATCH, META);
}
static void journal_step(void) {
  if (phase == DONE || phase == BROKEN)
    return;
  if (!op) {
    backup_next();
    return;
  }
  u32 s = sim_read(141);
  if (s < 4)
    return;
  if (s == 6) {
    phase = BROKEN;
    return;
  }
  if (op == 2 || s == 5) {
    if (++polls > 50) {
      phase = BROKEN;
      return;
    }
    op = 3;
    issue(3, where);
    return;
  }
  if (op == 3) {
    op = 4;
    issue(1, where);
    return;
  }
  for (u32 j = 0; j < 64; j++) {
    page[j] = DMA[j];
    if (op == 4 && page[j] != expected[j]) {
      phase = BROKEN;
      return;
    }
  }
  if (abort_requested && !undoing && phase != CLEAR) {
    if (phase < ARMED) {
      phase = DONE;
      return;
    }
    undoing = 1;
    fetch(meta_address(), compact ? SHORT_HEADER : HEADER);
    return;
  }
  switch (phase) {
  case SCAN:
    if (overlay()) {
      if (short_record())
        break;
      if (sim_read(150)) {
        abort_requested = 1;
        phase = DONE;
        break;
      }
      for (u32 j = 0; j < 64; j++)
        page[j] = DMA[j];
      head[5]++;
      head[8 + idx / 8] |= 1u << (idx % 8);
      add_page();
      store(BACKUP(idx), SAVED);
    } else {
      idx++;
      backup_next();
    }
    break;
  case SAVED:
    idx++;
    backup_next();
    break;
  case META:
    marker(0, ARMED);
    break;
  case ARMED:
    if (compact) {
      fetch(page_base(), SHORT_APPLY);
      break;
    }
    idx = 0;
    next_page(APPLY);
    break;
  case APPLY:
    overlay();
    store(page_base(), APPLIED);
    break;
  case APPLIED:
    if (compact) {
      marker(255, CLEAR);
      break;
    }
    idx++;
    next_page(APPLY);
    break;
  case CLEAR:
    phase = DONE;
    break;
  case SHORT_APPLY:
    if (sum(page, 64) != get(head + 12, 2)) {
      phase = BROKEN;
      break;
    }
    overlay();
    store(page_base(), APPLIED);
    break;
  case SHORT_CHECK:
    for (u32 k = 0; k < 64; k++)
      if (page[k] != 255) {
        compact = undoing = 1;
        fetch(slot_base, SHORT_HEADER);
        return;
      }
    phase = DONE;
    break;
  case SHORT_HEADER:
    if (page[0] != 'S' || page[1] != 'J' || page[2] != 2 ||
        page[3] != sim_read(50) || page[4] != map()->pages ||
        page[5] >= map()->pages || !page[6] || page[6] > 40 ||
        get(page + 8, 4) != sim_read(132) ||
        sum(page, 62) != get(page + 62, 2)) {
      phase = BROKEN;
      break;
    }
    idx = page[5];
    for (u32 k = 0; k < 64; k++)
      head[k] = page[k];
    fetch(page_base(), SHORT_RESTORE);
    break;
  case SHORT_RESTORE: {
    u32 n = 0;
    for (u32 k = 0; k < 64; k++)
      if (head[14 + k / 8] & (1u << (k % 8))) {
        if (n >= head[6]) {
          phase = BROKEN;
          return;
        }
        page[k] = head[22 + n++];
      }
    if (n != head[6] || sum(page, 64) != get(head + 12, 2)) {
      phase = BROKEN;
      break;
    }
    store(page_base(), RESTORED);
    break;
  }
  case BOOT_CHECK:
    for (u32 j = 0; j < 64; j++)
      if (page[j] != 255) {
        undoing = 1;
        fetch(SCRATCH, HEADER);
        return;
      }
    if (AUTONOMOUS) phase=DONE;
    else fetch(slot_base + 64, SHORT_CHECK);
    break;
  case HEADER:
    if (page[0] != 'S' || page[1] != 'J' || page[2] != 1 ||
        page[3] != sim_read(50) || page[4] != map()->pages || !page[5] ||
        sum(page, 62) != get(page + 62, 2)) {
      phase = BROKEN;
      return;
    }
    for (u32 j = 0; j < 64; j++)
      head[j] = page[j];
    idx = 0;
    digest = 65535;
    next_page(CHECK);
    break;
  case CHECK:
    add_page();
    idx++;
    next_page(CHECK);
    break;
  case UNDO:
    store(page_base(), RESTORED);
    break;
  case RESTORED:
    if (compact) {
      marker(255, CLEAR);
      break;
    }
    idx++;
    next_page(UNDO);
    break;
  default:
    phase = BROKEN;
  }
}
void journal_recover(void) {
  if (!booting)
    journal_start(1);
  else
    journal_step();
  if (phase == BROKEN)
    sim_out(139, 3);
  if (phase == DONE)
    sim_out(139, 2);
}
