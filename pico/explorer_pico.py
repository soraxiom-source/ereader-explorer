# e-Reader Hardware Explorer — Pico W 側の中継（MicroPython）
#
# Mac の explorer.py が USB シリアルで1行ずつ命令を送り、Pico は GBA（Explorer）と
# 4人通信モードで16bitをやりとりして、結果を1行ずつ返すだけの「土管」。
# 判断（許可リスト・CRC 照合・再送）は GBA と Mac 側でやる。
#
# 配線は PKVault Link / BIOS 吸い出しと同じ（mb_multi.py の先頭を参照）。赤線(VCC)はつながない。
#
# Mac → Pico（1行）
#   MB                     Explorer をマルチブート送信（GBA は SELECT+START を押しながら電源オン）
#   HELLO                  あいさつ（C0DE → E7A0 が2回続けば OK）
#   C cc nout busy a1 a2…  コマンド 8Ccc を引数つき（16進）で送り、出力を nout 語受け取る
#                          busy=1 なら、先頭の B5B5（ジョブ中）は読み飛ばす
#   T hhhh                 1語だけ生でやりとり（調べもの用）
#   QUIT                   終わる
# Pico → Mac
#   READY / OK … / ERR … / A <返事> / D <16進> / E
import sys, time

try:
    import mb_multi
    t = mb_multi.t
except ImportError:          # CPython 上の試験では test/ の差し替えを使う
    import sim_link as mb_multi
    t = mb_multi.t

GBA_FILE = "ereader_explorer_mb.gba"
NEXT = 0xF0F0
BUSY = 0xB5B5


def out(s):
    sys.stdout.write(s + "\n")


def hello(tries=1000):
    for _ in range(tries):
        if t(0xC0DE) == 0xE7A0 and t(0xC0DE) == 0xE7A0:
            return True
        time.sleep(0.02)
    return False


def call(cmd, nout, busy, args):
    t(0x8C00 | cmd)                      # この返事は1つ前の語へのもの（捨てる）
    acks = [t(w) for w in args]
    acks.append(t(NEXT))                 # 最後の引数（または命令）への返事
    out("A " + " ".join("%04x" % a for a in acks))
    got = 0
    line = []
    r = t(NEXT)
    if busy:
        end = time.time() + 120
        while r == BUSY and time.time() < end:
            time.sleep(0.005)
            r = t(NEXT)
        if r == BUSY:
            out("ERR busy timeout")
            return
    while True:
        line.append("%04x" % r)
        got += 1
        if len(line) == 64 or got == nout:
            out("D " + "".join(line))
            line = []
        if got >= nout:
            break
        r = t(NEXT)
    out("E")


def main():
    if hasattr(mb_multi, "setup"):
        mb_multi.setup()
    out("READY explorer_pico 1.0")
    while True:
        ln = sys.stdin.readline()
        if not ln:
            break
        p = ln.strip().split()
        if not p:
            continue
        try:
            if p[0] == "MB":
                ok = mb_multi.send(GBA_FILE, wait_sec=120)
                out("OK MB" if ok else "ERR MB")
            elif p[0] == "HELLO":
                out("OK HELLO" if hello() else "ERR HELLO")
            elif p[0] == "C":
                cmd, nout, busy = int(p[1], 16), int(p[2], 16), int(p[3], 16)
                call(cmd, nout, busy, [int(x, 16) for x in p[4:]])
            elif p[0] == "T":
                out("OK %04x" % t(int(p[1], 16)))
            elif p[0] == "QUIT":
                out("OK QUIT")
                break
            else:
                out("ERR unknown")
        except Exception as e:
            out("ERR %s" % e)


main()
