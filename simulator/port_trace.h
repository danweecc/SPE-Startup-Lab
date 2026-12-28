// Passive offline GPIO read inventory. Private storage per emulated processor.
typedef struct { uint32_t address, pc, ra, size, count; } PortHit;
typedef struct {
    int (*reg)(void *, int, void *);
    uint32_t pc_id, ra_id, used, failed, helper;
    PortHit hits[256];
} PortTrace;

EXPORT void trace_ports(void *uc, int op, uint64_t address, int size,
                        int64_t value, PortTrace *t) {
    (void)op;
    (void)value;
    if ((address & 63) < 16 || (address & 63) >= 32) return;
    uint32_t pc = 0, ra = 0;
    if (t->reg(uc, t->pc_id, &pc) || (pc == t->helper && t->reg(uc, t->ra_id, &ra))) {
        t->failed = 1;
        return;
    }
    for (uint32_t j = 0; j < t->used; ++j) {
        PortHit *p = t->hits + j;
        if (p->address == address && p->pc == pc && p->ra == ra && p->size == (uint32_t)size) {
            p->count++;
            return;
        }
    }
    if (t->used == 256) { t->failed = 1; return; }
    t->hits[t->used++] = (PortHit){(uint32_t)address, pc, ra, (uint32_t)size, 1};
}
