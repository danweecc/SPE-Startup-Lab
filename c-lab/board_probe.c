/* Private guest diagnostic. Never grants PA permission. Only a virtual host
 * can supply this handshake. Do not use these test vectors on a board. */
#include "lab.h"
#define PORT(x) (*(volatile u32 *)(0xbf800000u + (x)))
#define MAGIC 0x53504500u
u32 board_fixture(void) {
  u32 key = STRICT_PEER ? 0 : sim_read(950);
  return (key == MAGIC + 1 || key == MAGIC + 2) ? key - MAGIC : 0;
}
#if !STRICT_PEER
void board_probe(void) {
  u32 model = board_fixture();
  u32 token = sim_read(951);
  if (!model || !token || token == sim_read(952))
    return;
#if ROLE == 1
  /* Separate sensors from the legacy virtual direction/power channels. */
  sim_out(953, adc(0));
  sim_out(954, adc(1));
  sim_out(955, adc(8));
  if (!status.permit && !status.fault) {
    PORT(0x5820) = 0x1100 | (sim_read(956) & 255);
    if (model == 1)
      PORT(0x5820) = 0x1200 | (sim_read(957) & 255);
  }
#else
  /* Preload standby before setting direction. Never select OPERATE. */
  gpio(5, 1, model == 1);
  PORT(0x86144) = 1;
  sim_out(953, adc(0));
  sim_out(954, adc(8));
  /* Loopback on a dedicated virtual expander, no inferred board routing. */
  expander(0x21, 0, 0xff);
  expander(0x21, 1, 0xff);
  expander(0x21, 0x14, sim_read(956) & 255);
  expander(0x21, 0x15, sim_read(957) & 255);
#endif
  sim_out(952, token);
}
#endif
