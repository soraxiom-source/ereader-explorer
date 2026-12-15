@ テスト用カートの起動コード: ROM 0x1000 に置いた Explorer を 0x02000000 へ写して 0x020000E0 から動かす
    .arm
    .global _start
_start:
    ldr r0, =0x08001000
    ldr r1, =0x02000000
    ldr r2, =0x10000
1:  ldr r3, [r0], #4
    str r3, [r1], #4
    subs r2, r2, #1
    bne 1b
    ldr pc, =0x020000E0
    .pool
