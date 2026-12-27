#pragma once
#include "lab.h"
enum Field {
  FREQ,
  MODEL,
  FAULTS,
  REVISION,
  WATTS,
  SWR_ATU,
  SWR_ANT,
  VOLTS,
  AMPS,
  TEMP,
  CAP,
  MODE,
  BAND,
  ANT,
  INPUT,
  BANK,
  POWER_IDX,
  ATU,
  TRIP_BITS,
  IND,
  MUTE,
  PROFILE_ID,
  FIELD_COUNT
};
typedef struct {
  u32 value[FIELD_COUNT], valid, ms;
} Operating;
extern Operating state_now;
void capture_state(void);
void telemetry(u32 op);
void draw_step(void);
