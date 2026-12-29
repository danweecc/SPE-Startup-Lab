/* Host-side deterministic tests of the same policy included by AUTO CPU1. */
#include <assert.h>
#include <stdio.h>
typedef unsigned int u32;
#include "derating.h"
static u32 run(u32 id,u32 level,u32 target,u32 gap) {
  governor=(struct governor){0};
  const u32 first=0xffffffe0u; /* Force timer wrap. */
  for(u32 t=0;t<=target+300;t++) {
    const u32 f=(gap && t==target/2)?0:1023;
    if(reduce_for(id,level,first+t,f,72,1)) return t;
  }
  return 0;
}
int main(void) {
  assert(sizeof(carrier_rules)/sizeof(*carrier_rules)==37);
  for(u32 i=0;i<37;i++) {
    const struct carrier_rule r=carrier_rules[i];
    for(u32 level=0;level<=(i==25?1:2);level++) {
      u32 limit=level==2?r.watts:level?r.mid_watts:0;
      u32 duration=1000*r.seconds;
      u32 when=run(i,level,duration,0);
      /* 2050 W on May 2024 Taurus exceeds this AN2 scale. */
      if(limit && limit<=2044) {
        assert(when>duration && when<=duration+300);
        assert(!run(i,level,duration,1));
      } else assert(!when);
    }
    governor=(struct governor){0};
    assert(reduce_for(i,2,0,0,186,0)==0);
    assert(reduce_for(i,2,1,0,187,0)==2);
    assert(reduce_for(i,1,2,0,211,0)==0);
    assert(reduce_for(i,1,3,0,212,0)==2);
    assert(reduce_for(i,1,4,0,202,0)==2);
    assert(reduce_for(i,1,5,0,201,0)==0);
    assert(reduce_for(i,2,6,0,178,0)==2);
    assert(reduce_for(i,2,7,0,177,0)==0);
  }
  puts("PASS carrier deadlines, interruptions, wrap and thermal hysteresis");
  return 0;
}
