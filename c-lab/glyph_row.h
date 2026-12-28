/* XOR a clipped six-dot glyph into a 240-pixel MSB-first scan line.
 * Two byte stores at most. No unaligned access or endian dependency. */
static inline void glyph_row(unsigned char *dst, unsigned x, unsigned bits) {
  if (x >= 240) return;
  unsigned index=x>>3;
  unsigned packed=((bits&63u)<<10)>>(x&7);
  dst[index]^=(unsigned char)(packed>>8);
  if ((x&7)>2 && index<29) dst[index+1]^=(unsigned char)packed;
}
