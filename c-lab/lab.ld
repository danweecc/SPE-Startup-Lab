ENTRY(_start)
SECTIONS {
  .vector 0x9d000200 : { KEEP(*(.vector)) }
  .ic1 0x9d0002a0 : { KEEP(*(.ic1)) }
  .ext3 0x9d0003e0 : { KEEP(*(.ext3)) }
  .ext4 0x9d000460 : { KEEP(*(.ext4)) }
  .uart1 0x9d000500 : { KEEP(*(.uart1)) }
  .adc 0x9d000560 : { KEEP(*(.adc)) }
  .spi2 0x9d0005e0 : { KEEP(*(.spi2)) }
  .uart2 0x9d000600 : { KEEP(*(.uart2)) }
  .work 0x9d001120 : { KEEP(*(.work)) }
  .pump 0x9d001180 : { KEEP(*(.pump)) }
  .start 0x9d001000 : { KEEP(*(.start)) }
  .idle 0x9d001100 : { KEEP(*(.idle)) }
  .identity 0x9d001f00 : { KEEP(*(.identity)) }
  .text 0x9d002000 : { *(.text .text.*) }
  .rodata : { *(.rodata .rodata.* .srodata*) }
  .data : { *(.data .data.* .sdata .sdata.*) }
  ASSERT(SIZEOF(.data) == 0, "Use explicit initialization")
  .retained 0xa0000080 (NOLOAD) : { KEEP(*(.retained)) }
  ASSERT(SIZEOF(.retained)<=20, "Reset record overflow")
  .wdtlog 0xa00000a0 (NOLOAD) : { KEEP(*(.wdtlog)) }
  ASSERT(SIZEOF(.wdtlog)<=16, "Watchdog record overflow")
  .tripstats 0xa00000b0 (NOLOAD) : { KEEP(*(.tripstats)) }
  ASSERT(SIZEOF(.tripstats)<=16, "Trip counters overflow")
  .park 0xa0003f00 (NOLOAD) : { KEEP(*(.park)) }
  ASSERT(SIZEOF(.park)<=80, "Park overflow")
  .bss 0xa0000100 (NOLOAD) : {
    __zero = .;
    KEEP(*(.report))
    __protection = .;
    KEEP(*(.protection))
    ASSERT(. == __protection || (__protection == 0xa0000130 && . == 0xa0000400), "Unexpected fault log layout")
    *(.bss .bss.* .sbss .sbss.* COMMON)
    . = ALIGN(4);
    __end = .;
  }
  __bss_limit = SIZEOF(.panel) ? 0xa0003000 : (SIZEOF(.park) ? 0xa0003f00 : 0xa0004000);
  ASSERT(__end <= __bss_limit, "BSS overlaps panel or park record")
  __bss_free = __bss_limit - __end;
  .panel 0xa0003000 (NOLOAD) : { KEEP(*(.panel)) }
  ASSERT(SIZEOF(.panel)<=4096 && (SIZEOF(.panel)<=3840 || !SIZEOF(.park)) && __end<=0xa0004000, "RAM overlap")
  .staging 0xa0004400 (NOLOAD) : { KEEP(*(.staging)) }
  ASSERT(SIZEOF(.staging)<=6656, "Staging overlap")
  .local 0xa0006040 (NOLOAD) : { KEEP(*(.local)) }
  ASSERT(SIZEOF(.local)<=0x600, "Guest state overlaps stack")
  .tiles 0xa0007000 (NOLOAD) : { KEEP(*(.tiles)) }
  ASSERT(SIZEOF(.tiles)<=4096, "Tile cache exceeds upper 4 KiB")
  __stage_free = 0xa0005e00 - (ADDR(.staging) + SIZEOF(.staging));
  __tiles_free = 0xa0008000 - (ADDR(.tiles) + SIZEOF(.tiles));
  __stack_floor = 0xa0006640;
  __stack_top = 0xa0007000;
  ASSERT(ADDR(.local) + SIZEOF(.local) <= __stack_floor, "Local state overlaps stack")
  /DISCARD/ : { *(.MIPS.abiflags .reginfo .pdr .comment .note* .eh_frame* .got) }
}
