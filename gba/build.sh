#!/bin/sh
# arm-none-eabi-gcc でマルチブート用 ereader_explorer_mb.gba を作る
#   Mac: brew install --cask gcc-arm-embedded など / Linux: apt install gcc-arm-none-eabi
set -e
cd "$(dirname "$0")"
CC=arm-none-eabi-gcc
CFLAGS="-mcpu=arm7tdmi -mthumb -mthumb-interwork -O2 -Wall -ffreestanding -nostdlib -nostartfiles $EXTRA_CFLAGS"
$CC $CFLAGS -T src/explorer.ld src/crt0.s src/main.c -o explorer.elf -lgcc
arm-none-eabi-objcopy -O binary explorer.elf explorer.bin
# マルチブートのヘッダ（任天堂ロゴを含む先頭 0xC0 バイト）は同梱していない。
# 自分のカートリッジから取り出した .gba を HEADER に指定する。
: "${HEADER:?HEADER=自分のカートリッジの.gba を指定してください}"
python3 tools/mkmb.py "$HEADER" explorer.bin ${OUT:-ereader_explorer_mb.gba}
# 安全確認：FLASH の消去・書き込みコマンド(80h/A0h)を出すコードが無いことを逆アセンブルで粗く確認
arm-none-eabi-objdump -d explorer.elf > explorer.dis
rm -f explorer.bin
ls -l ${OUT:-ereader_explorer_mb.gba}
