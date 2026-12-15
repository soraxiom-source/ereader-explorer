@ e-Reader Explorer: マルチブート用の起動コード（gba_bios_dump と同じ）。0x020000E0 に置かれる（0x00 と 0xC0 の分岐からここへ来る）。
    .global _start
    .text
    .arm
_start:
    mov  r0, #0x04000000
    str  r0, [r0, #0x208]        @ IME = 0
    ldr  sp, =0x03007F00
    ldr  r0, =__bss_start
    ldr  r1, =__bss_end
    mov  r2, #0
1:  cmp  r0, r1
    strlo r2, [r0], #4
    blo  1b
    ldr  r0, =main+1
    mov  lr, pc
    bx   r0
2:  b    2b
    .pool

