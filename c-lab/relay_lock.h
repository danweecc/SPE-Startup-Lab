/* Offline watch CPU1. All paths share the same last-change deadlines.
 * Durations are test policy, not measured ratings. */
#pragma once
#include "lab.h"
void relay_command(u32 dev, u32 reg, u8 value);
u32 relay_pending(void);
