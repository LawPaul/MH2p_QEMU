/* SPDX-License-Identifier: GPL-2.0-or-later */
.syntax unified
.arm
.global _start
_start:
    ldr r4, =marker
    ldr r5, =0x09000000
    ldr r6, =target
    ldr r7, =0xe5842000
    ldr r8, =0xe5843000
    mov r2, #0x41
    mov r3, #0x42
    mov r9, #0
    ldr r10, =20000
loop:
    tst r9, #1
    streq r7, [r6]
    strne r8, [r6]
    dsb sy
    isb
    bl target
    ldr r0, [r4]
    tst r9, #1
    moveq r1, r2
    movne r1, r3
    cmp r0, r1
    bne fail
    add r9, r9, #1
    cmp r9, r10
    blo loop
    mov r0, #0x18
    ldr r1, =0x20026
    svc 0x123456
fail:
    mov r0, #0x18
    ldr r1, =0x20023
    svc 0x123456
target:
    str r2, [r4]
    strb r2, [r5]
    bx lr
.align 2
marker:
    .word 0
.ltorg
