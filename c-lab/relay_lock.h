/* Offline watch CPU1. All paths share the same last-change deadlines.
 * Durations are test policy, not measured ratings. */
#pragma once
#include "lab.h"
void relay_command(u32 dev, u32 reg, u8 value);
u32 relay_pending(void);
u32 relay_feedback(void);
u32 transfer_step(u32 tx);
#if AUTONOMOUS
u32 transfer_gate_state(void);
#define RF_NOTICE 928
#define RF_HELD 1u
#define RF_COUNTER_ONLY 2u
#define RF_IN_TRAVEL 4u
#define RF_NO_PERMIT 8u
#define RF_INPUT_LOST 16u
#endif
