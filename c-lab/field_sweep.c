/* Offline host harness. Compile separately from dependencies.c. */
#include <stdio.h>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <stdlib.h>
#include <string.h>
#include "profile.c"
#include "menu.c"
volatile struct report status;
volatile u8 test_target[136];
static u8 memory[65536], base[65536];
static u32 state_words[64];
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"profile %u line %d: %s\n",state_words[50],__LINE__,#x); exit(1); } } while(0)
u32 sim_read(u32 i) { CHECK(i<64); return state_words[i]; }
void sim_out(u32 i,u32 x) { CHECK(i<64); state_words[i]=x; }
void buzzer_config(u32 x) {}
void lcd(u32 i,const char *s) {}
u32 ee_read(u32 a) { CHECK(a<sizeof memory); return memory[a]; }
int queue_settings(const struct edit *changes,u32 n) {
  for (u32 i=0;i<n;i++) {
    _Static_assert(sizeof(changes[i].addr)==2, "SET addresses occupy 16 bits");
    memory[changes[i].addr]=changes[i].value;
  }
  return 1;
}
static int apply(void) {
  u32 rc=dependencies(8);
  for (int j=0;j<16 && rc==3;j++) rc=dependencies(10);
  CHECK(rc==1 || (rc==2 && !memcmp(memory,base,sizeof base)));
  return rc==1;
}
static void reset_case(void) {
  memcpy(memory,base,sizeof base);
  empty_target();
}
/* Independent slot check on the input image. A bypass selector still
 * occupies the same physical antenna. Empty slots cannot be active. */
static int conflict(struct field f,u32 x) {
  if (f.kind!=ACTIVE && f.kind!=SLOT) return 0;
  u32 a=(bands==10 ? 0x8001 : 0x8100)+2*f.side;
  u32 assignment=base[a]+256u*base[a+1];
  if (f.kind==SLOT) {
    for (u32 k=0;k<(two?3:2);k++)
      if (k!=f.port && (x&7) && ((assignment>>(4*k))&7)==(x&7)) return 1;
    return 0;
  }
  u32 group=!shared && f.side>=bands;
  u32 antenna=(assignment>>(4*x))&7;
  if (!antenna || antenna>ports[group]) return 1;
  if (!two && mode[group]) return 0;
  return !(base[shared?0x80da:0x80e2+group] & (1u<<(antenna-1))) &&
         (also ? antenna<=4 : antenna>=2);
}
int main(void) {
#ifdef _WIN32
  _setmode(_fileno(stdin),_O_BINARY);
#endif
  puts("id,radios_per_input,cat_cases,bad_rate_rejected,set_cases,conflicts,mode_contexts");
  for (u32 i=0;i<PROFILE_COUNT;i++) {
    CHECK(fread(base,1,sizeof base,stdin)==sizeof base);
    state_words[50]=i;
    reset_case();
    configure();
    u32 cases=0,rejected=0,settings=0,conflicts=0,contexts=0;
    for (u32 side=0;side<2;side++) {
      u32 a=0x8029+27*side,q=130+3*side;
      for (u32 j=0;j<profile->count;j++) {
        const struct radio *r=profile->radio+j;
        for (u32 b=0;b<(r->baud?8:1);b++)
          for (u32 v=0;v<=r->cap;v++) {
            reset_case();
            TARGET[q]=j;
            if (r->baud) TARGET[q+1]=b;
            if (r->cap) TARGET[q+2]=v;
            CHECK(apply());
            CHECK(lookup(side)==j);
            CHECK(!r->baud || memory[a+r->baud]==b);
            CHECK(!r->cap || memory[0x80e4+side]==(v?v:255));
            CHECK(!memcmp(memory+0x8029+27*(1-side),base+0x8029+27*(1-side),27));
            CHECK(memory[0x80e4+1-side]==base[0x80e4+1-side]);
            cases++;
          }
        reset_case();
        TARGET[q]=j;
        TARGET[q+1]=8;
        CHECK(!apply());
        rejected++;
      }
    }
    reset_case();
    init_fields();
    int variable=0;
    for (u32 j=0;j<count;j++) variable |= list[j].kind==MODE;
    u8 initial[65536];
    memcpy(initial,base,sizeof base);
    u32 combinations=variable?(shared?4:16):1;
    for (u32 m=0;m<combinations;m++) {
      memcpy(base,initial,sizeof base);
      reset_case();
      if (variable) {
        TARGET[8]=m%4;
        if (!shared) TARGET[21]=m/4;
        CHECK(apply());
        memcpy(base,memory,sizeof base);
      }
      init_fields();
      contexts++;
      CHECK(count<=144);
      for (u32 j=0;j<count;j++) {
        u32 kind=list[j].kind;
        if (kind>=RADIO && kind<=CIV) continue;
        reset_case();
        describe(j);
        u32 options=limit;
        CHECK(options && !save_field(j,options));
        for (u32 k=0;k<options;k++) {
          reset_case();
          CHECK(save_field(j,k));
          int reject=conflict(list[j],values[k]);
          int ok=apply();
          CHECK(ok==!reject);
          if (!ok) {
            CHECK(kind==SLOT || kind==ACTIVE);
            conflicts++;
          } else {
            if (kind==MODE) {
              u32 g=list[j].side;
              init_fields();
              CHECK(mode[g]==k);
              reset_case();
              init_fields();
            } else {
              init_fields();
              CHECK(describe(j)==k);
            }
            settings++;
          }
        }
      }
    }
    printf("%u,%u,%u,%u,%u,%u,%u\n",i,profile->count,cases,rejected,settings,conflicts,contexts);
  }
}
