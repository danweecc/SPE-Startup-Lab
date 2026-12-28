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
#if ROLE == 1
/* Journal requests use a separate buffer below the local state. There is
 * no implicit allocation for a journal. Only a test image can reserve it. */
static int page_request(u32 op,u32 a,volatile u8 *buf) {
  if ((a&63) || a>=0x20000) return 6;
  if (op==1) return receive_bytes(a,buf,64) ? 4 : 6;
  if (op==3) {
    if (!edge(1)) return 6;
    int ready=send_byte(device(a));
    return !edge(4) || (status.fault&BUS) ? 6 : ready ? 4 : 5;
  }
  if (op!=2) return 6;
  int good=address(a);
  for (u32 i=0;good && i<64;i++) good=send_byte(buf[i]);
  return edge(4) && good ? 4 : 6;
}
#if PAGE_TEST
/* Test binary only. Four disposable devices, one aligned page per device.
 * No address comes from a serial packet or from the EEPROM contents. */
static void page_exercise(void) {
  static u32 step,chip,attempts;
  volatile u8 *memory=(volatile u8 *)0xa0006000u;
  volatile u8 *copy=(volatile u8 *)0xa0005e00u;
  if (status.ms<180 || chip>=4 || status.fault) return;
  u32 a=chip*32768+0x7000;
  if (!step) {
    if (page_request(1,a,copy)!=4) { status.fault|=BUS; return; }
    step=1;
  } else if (step==1 || step==4) {
    for (u32 i=0;i<64;i++) memory[i]=copy[i]^(step==1?255:0);
    if (page_request(2,a,memory)!=4) {status.fault|=BUS;return;}
    attempts=0;
    ++step;
  } else if (step==2 || step==5) {
    int result=page_request(3,a,memory);
    if (result==4) ++step;
    else if (result!=5 || ++attempts>20) status.fault|=BUS;
  } else {
    if (page_request(1,a,memory)!=4) {status.fault|=BUS;return;}
    for (u32 i=0;i<64;i++)
      if (memory[i]!=(copy[i]^(step==3?255:0))) {status.fault|=BUS;return;}
    if (step==3) ++step;
    else { step=0; local_write(954,++chip); }
  }
}
#endif
void storage_tick(void) {
#if PAGE_TEST
  page_exercise();
#endif
  u32 op=local_read(141);
  if (!op || op>3) return;
  u32 a=local_read(140);
  if (a>=0x40000 && a<0x42900) a-=0x34000;
  else if (a>=0xc000 && a<0xe900) {local_write(141,6);return;}
  local_write(141,local_read(57) ? page_request(op,a,(volatile u8 *)0xa0006000) : 6);
}
#endif
