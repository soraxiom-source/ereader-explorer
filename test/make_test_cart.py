"""mGBA 試験用の偽 e-Reader カートと FLASH を作る（実機の ROM/FLASH は使わない）。
  python3 make_test_cart.py ../gba/ereader_explorer_mb.gba stub.bin out_dir
ROM: ゲームコード PSAJ（mGBA が e-Reader ハードを付ける条件）、8MB、0x1000 に Explorer、残りは決まった模様。
FLASH: 128KB。bank0 は模様 A（D000/E000 は 0xFF にして mGBA に校正データの見本を入れさせる）、bank1 は模様 B。
"""
import sys, os, zlib
mb, stub, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
SIZE = 8 * 1024 * 1024
rom = bytearray(SIZE)
for i in range(0, SIZE, 2):
    v = ((i >> 1) * 0x9E37 ^ (i >> 4)) & 0xFFFF
    rom[i] = v & 0xFF; rom[i + 1] = v >> 8
# 任天堂ロゴを含むヘッダは同梱していない。自分のカートリッジの .gba を環境変数 HEADER で渡す
hdr = bytearray(open(os.environ["HEADER"], "rb").read()[:0xC0])
hdr[0:4] = (0xEA000000 | ((0xC0 - 8) >> 2)).to_bytes(4, "little")
hdr[0xA0:0xAC] = b"CARDE READER"
hdr[0xAC:0xB0] = b"PSAJ"
hdr[0xB0:0xB2] = b"01"
hdr[0xB2] = 0x96
for i in range(0xB3, 0xBD): hdr[i] = 0
c = 0
for x in hdr[0xA0:0xBD]: c = (c + x) & 0xFF
hdr[0xBD] = (-(c + 0x19)) & 0xFF
rom[0:0xC0] = hdr
s = open(stub, "rb").read()
rom[0xC0:0xC0 + len(s)] = s
p = open(mb, "rb").read()
assert len(p) <= 0x40000
rom[0x1000:0x1000 + len(p)] = p
open(os.path.join(out, "fake_ereader.gba"), "wb").write(rom)
fl = bytearray(0x20000)
for i in range(0x10000):
    fl[i] = (i * 7 + (i >> 8)) & 0xFF          # bank0 模様 A
    fl[0x10000 + i] = (i * 13 + 0x5A) & 0xFF   # bank1 模様 B
for i in range(0xD000, 0xF000): fl[i] = 0xFF
open(os.path.join(out, "fake_ereader.sav"), "wb").write(fl)
print("ROM CRC32 %08X" % zlib.crc32(rom))
