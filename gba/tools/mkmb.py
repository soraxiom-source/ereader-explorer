"""マルチブート用ヘッダ(0xE0バイト)を付ける。ロゴは手元の .gba から借りる。"""
import sys
src, code, out = sys.argv[1:4]
h = bytearray(open(src, "rb").read()[:0xC0])
def b(at, to):
    return (0xEA000000 | (((to - at - 8) >> 2) & 0xFFFFFF)).to_bytes(4, "little")
h[0:4] = b(0, 0xE0)
h[0xA0:0xAC] = b"EREADEREXPL".ljust(12, b"\0")
h[0xAC:0xB0] = b"EXPL"
h[0xB0:0xB2] = b"MM"
c = 0
for x in h[0xA0:0xBD]:
    c = (c + x) & 0xFF
h[0xBD] = (-(c + 0x19)) & 0xFF
img = bytes(h) + b(0xC0, 0xE0) + b"\0" * 0x1C + open(code, "rb").read()
img += b"\0" * (-len(img) % 16)
open(out, "wb").write(img)
