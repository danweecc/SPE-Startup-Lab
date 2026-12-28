.set noreorder
.set noat
.macro open_irq
#if WATCH
    mfc0 $k0,$13
    andi $k0,$k0,0xfc00
    ori $k0,$k0,1
    mtc0 $k0,$12
    nop
#endif
.endm
.section .vector,"ax"
    j interrupt
    nop
#if WATCH && ROLE == 1
.section .ext3,"ax"
    li $a0,1
    j ext_irq
    nop
.section .ext4,"ax"
    li $a0,2
    j ext_irq
    nop
.text
ext_irq:
    open_irq
    jal protection_edge
    nop
    eret
    nop
#endif
#if WATCH
.section .uart1,"ax"
    li $a0,0
    j rx_irq
    nop
.section .uart2,"ax"
    li $a0,1
    j rx_irq
    nop
.text
rx_irq:
    open_irq
    jal uart_irq
    nop
    eret
    nop
#if ROLE == 1
.section .pump,"ax"
    jal lcd_pump
    nop
    j idle
    nop
#endif
.section .work,"ax"
    .ascii "WORK"
    jal foreground
    nop
    jal tx_publish
    nop
    jal watchdog_progress
    nop
    j idle
    nop
#endif
.section .start,"ax"
.globl _start
_start:
    lui $sp,0xa000
    ori $sp,$sp,0x7000
    la $t0,__zero
    la $t1,__end
1:  sw $zero,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,1b
    nop
    jal boot
    nop
    lui $t0,0x9d00
    mtc0 $t0,$15,1
    lui $t0,0xbf88
    li $t1,12
    sw $t1,0x1090($t0)
    li $t1,1
    sw $t1,0x1068($t0)
    mtc0 $zero,$9
    li $t2,18000
    mtc0 $t2,$11
    mtc0 $t1,$12
    j idle
    nop
.section .idle,"ax"
idle:
    j idle
    nop
.text
# Startup Lab provides shadow registers on interrupt entry.
interrupt:
    lui $t0,0xbf88
    li $t1,1
    sw $t1,0x1034($t0)
    mfc0 $t0,$9
    addiu $t0,$t0,18000
    mtc0 $t0,$11
#if WATCH && ROLE == 1
    jal protection_tick
    nop
#endif
    open_irq
    jal on_timer
    nop
    eret
    nop
