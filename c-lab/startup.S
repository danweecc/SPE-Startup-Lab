.set noreorder
.set noat
#if AUTONOMOUS
#include "irq_frame.inc"
#else
.macro enter_frame
.endm
.macro leave_frame
.endm
#endif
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
    j entry_ext3
    nop
.text
entry_ext3:
    enter_frame
    li $a0,1
    j ext_irq
    nop
.section .ext4,"ax"
    j entry_ext4
    nop
.text
entry_ext4:
    enter_frame
    li $a0,2
    j ext_irq
    nop
.text
ext_irq:
    open_irq
    jal protection_edge
    nop
    leave_frame
    eret
    nop
#endif
#if WATCH
#if AUTONOMOUS
#if ROLE == 1
.section .ic1,"ax"
    j ic1_entry
    nop
.text
ic1_entry:
    enter_frame
    # Stay under EXL until the one-shot is masked and recorded.
    jal first_edge_irq
    nop
    leave_frame
    eret
    nop
.section .spi2,"ax"
    j spi2_entry
    nop
.text
spi2_entry:
    enter_frame
    open_irq
    jal spi2_irq
    nop
    leave_frame
    eret
    nop
#endif
.section .adc,"ax"
    j adc_entry
    nop
.text
adc_entry:
    enter_frame
    open_irq
    jal adc_irq
    nop
    leave_frame
    eret
    nop
#endif
.section .uart1,"ax"
    j entry_uart1
    nop
.text
entry_uart1:
    enter_frame
    li $a0,0
    j rx_irq
    nop
.section .uart2,"ax"
    j entry_uart2
    nop
.text
entry_uart2:
    enter_frame
    li $a0,1
    j rx_irq
    nop
.text
rx_irq:
    open_irq
    jal uart_irq
    nop
    leave_frame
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
#if AUTONOMOUS
    .ascii "AUTO"
loop:
    lui $t0,0xa000
    lw $t1,0xc0($t0)
#if ROLE == 1
    bne $t1,$s0,1f
    nop
    jal link_idle
    nop
    j idle
    nop
1:
#else
    beq $t1,$s0,idle
    nop
#endif
    move $s0,$t1
    jal scan_tick
    nop
#else
    .ascii "WORK"
#endif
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
#if WATCH && ROLE == 1
    # Preload RF1 before enabling the driver, even before C runtime setup.
    lui $t2,0xbf88
    li $t3,2
    sw $t3,0x6168($t2)
    sw $t3,0x6144($t2)
#if AUTONOMOUS
    # Preload KIN and input select low, both ALC selectors inactive.
    # Leave TRIS alone until hal_init. This cannot retain a floating pad.
    ori $t3,$zero,0xc0
    sw $t3,0x60e4($t2)
    ori $t3,$zero,3
    sw $t3,0x61a8($t2)
#endif
#endif
#if AUTONOMOUS && ROLE == 2
    # Assert both exciter inhibit latches before SRAM initialization.
    lui $t2,0xbf88
    ori $t3,$zero,0xc000
    sw $t3,0x6068($t2)
    sw $t3,0x6044($t2)
#endif
    la $t0,__zero
    la $t1,__end
#if AUTONOMOUS && ROLE == 1
    jal clear_range
    nop
#else
1:  sw $zero,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,1b
    nop
#endif
#if WATCH && ROLE == 1
    # Clear panel, staging and tile storage. Leave the stack and retained
    # records alone. No assumption of a pre-cleared SRAM image.
    lui $t0,0xa000
    ori $t0,$t0,0x3000
    lui $t1,0xa000
    ori $t1,$t1,0x5e00
#if AUTONOMOUS && ROLE == 1
    jal clear_range
    nop
#else
2:  sw $zero,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,2b
    nop
#endif
    ori $t0,$sp,0
    lui $t1,0xa000
    ori $t1,$t1,0x8000
#if AUTONOMOUS && ROLE == 1
    jal clear_range
    nop
#else
3:  sw $zero,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,3b
    nop
#endif
#endif
#if AUTONOMOUS
    lui $t0,0xa000
    sw $zero,0xc0($t0)
    move $s0,$zero
    jal local_init
    nop
#endif
    jal boot
    nop
#if AUTONOMOUS
    jal adc_start
    nop
#endif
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
#if AUTONOMOUS
    nop
    j loop
#else
    j idle
#endif
    nop
.text
interrupt:
    enter_frame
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
#if AUTONOMOUS
    lui $t0,0xa000
    lw $t1,0xc0($t0)
    addiu $t1,$t1,1
    sw $t1,0xc0($t0)
#endif
    leave_frame
    eret
    nop

#if AUTONOMOUS && ROLE == 1
.text
.type clear_range,@function
# Zero [t0,t1) in 64-byte runs. The linker aligns BSS to words only.
# No stack, calls or writes to retained state before C initialization.
clear_range:
    subu $t2,$t1,$t0
    andi $t2,$t2,63
    subu $t2,$t1,$t2
    beq $t0,$t2,2f
    nop
1:
    .irp offset,0,4,8,12,16,20,24,28,32,36,40,44,48,52,56,60
    sw $zero,\offset($t0)
    .endr
    addiu $t0,$t0,64
    bne $t0,$t2,1b
    nop
2:
    beq $t0,$t1,4f
    nop
3:
    sw $zero,0($t0)
    addiu $t0,$t0,4
    bne $t0,$t1,3b
    nop
4:
    jr $ra
    nop
.size clear_range,.-clear_range
#endif
