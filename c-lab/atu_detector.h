/* Stock antenna bridge, envelope counts. TUNE uses the standby path.
 * Kept independent of the identity-selected stock admission ceiling. */
#pragma once
static inline unsigned antenna_code(unsigned id, unsigned identity, unsigned op,
                                      unsigned an2, unsigned an3, unsigned an0) {
  unsigned f=100, r=op ? 111 : 108, alternate=0;
  switch (id) {
  case 9: case 11: r=100; break;
  case 24: case 26: f=150; r=100; break;
  case 4: case 5: case 10: case 27: f=op ? 150 : 135; r=100; break;
  case 35:
    if (identity==61) { f=163; r=op ? 130 : 170; alternate=op; }
    else if (identity==62) { f=op ? 163 : 165; r=op ? 85 : 90; }
    else return 9999;
    break;
  case 6: case 25:
    if (id==6 && identity==61) { f=op ? 163 : 165; r=70; alternate=op; }
    else if ((id==6 && identity==62) || (id==25 && identity==100)) r=33;
    else return 9999;
    break;
  default: if (id>=37) return 9999;
  }
  f=(alternate ? an0 : an2)*f/100;
  r=an3*r/100;
  if (f<21) return 0;
  unsigned code=f>r ? 100*(f+r)/(f-r) : 9999;
  return alternate && code>549 ? 549 : code & 65535;
}
