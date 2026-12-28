#if ROLE == 1
#include "async_storage.h"
#else
/* I2C2 byte reads and bounded 64-byte transactions on disposable EEPROM.
 * No bulk address command is exposed on either UART. */
static int wait_bus(void) {
  for (u32 i=0;i<64;i++) {
    u32 st=REG(0x5210);
    if (st&0x4c0) break;
    if (!(st&0x4001) && !(REG(0x5200)&31)) return 1;
  }
  status.fault|=BUS;
  return 0;
}
static int edge(u32 bits) {
  REG(0x5208)=bits;
  return wait_bus();
}
static int send_byte(u8 b) {
  REG(0x5250)=b;
  return wait_bus() && !(REG(0x5210)&0x8000);
}
static int device(u32 addr) {
  return 0xa0 | ((addr>>14)&6);
}
static int address(u32 addr) {
  return edge(1) && send_byte(device(addr)) && send_byte((addr>>8)&127)
                 && send_byte(addr);
}
static int receive_bytes(u32 addr,volatile u8 *buf,u32 length) {
  int good=address(addr) && edge(2) && send_byte(device(addr)|1);
  for (u32 i=0;good && i<length;i++) {
    good=edge(8) && (REG(0x5210)&2);
    if (!good) break;
    buf[i]=REG(0x5260);
    REG(0x5204)=32;
    good=edge(i+1==length ? 48 : 16);
  }
  return edge(4) && good;
}
u32 ee_read(u32 addr) {
  u8 v=255;
  if (addr>=0x20000 || !receive_bytes(addr,&v,1)) status.fault|=BUS;
  return v;
}
#endif
