/* Exhaustive host check against the original six-pixel loop, with guards. */
#include <stdio.h>
#include <string.h>
#include "glyph_row.h"
int main(void) {
  unsigned char dst[32],ref[32];
  unsigned count=0;
  for (unsigned fill=0;fill<4;fill++)
    for (unsigned x=0;x<248;x++)
      for (unsigned row=0;row<64;row++) {
        memset(dst,fill*85,sizeof dst);
        memcpy(ref,dst,sizeof ref);
        for (unsigned i=0;i<6;i++)
          if ((row&(32u>>i)) && x+i<240)
            ref[1+((x+i)>>3)]^=128u>>((x+i)&7);
        glyph_row(dst+1,x,row);
        if (memcmp(dst,ref,sizeof dst)) return 1;
        count++;
      }
  printf("PASS %u glyph rows\n",count);
}
