OUTPUT_ARCH(arm)
ENTRY(_start)
SECTIONS
{
  . = 0x020000E0;
  .text : { *(.text .text.*) . = ALIGN(4); }
  .rodata : { *(.rodata .rodata.*) . = ALIGN(4); }
  .data : { *(.data .data.*) . = ALIGN(4); }
  __end_of_image = .;
  .bss (NOLOAD) : { __bss_start = .; *(.bss .bss.* COMMON) . = ALIGN(4); __bss_end = .; }
  /DISCARD/ : { *(.ARM.attributes) *(.comment) *(.ARM.exidx*) }
}
