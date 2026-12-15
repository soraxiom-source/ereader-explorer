# 純正ケーブル(AGB-005)で GBA にマルチブート送信する（4人通信モード版, MicroPython）
#
# Pico W がケーブルの「親(1P)」の席に座り、GBA は子(2P)としてゲームを受け取ります。
# 純正ケーブルはノーマルモードだと片道しか流れないので、ポケモン通信と同じ4人通信モードを使います。
#
# 配線（e+ から取り出したメス端子 → Pico W）。赤線(1番)は GBA とつなぐときは絶対つながない。
#   2 SO 青  → GP16  Pico が出す（「次は子の番」の合図）
#   3 SI 橙  → GP19  親側の席では GND につながる（親かどうかの確認だけに使う）
#   4 SD 黄  → GP20  データ線（みんなで共有。Pico は自分の番だけ出す）
#   5 SC 緑  → GP18  Pico が出す（LOW のあいだが通信中）
#   6 GND 茶 → GND
#
# 使い方（Thonny や mpremote から）:
#   import mb_multi
#   mb_multi.probe()            # ピンの状態（SI=0 なら親側に挿さっている）
#   mb_multi.ping()             # GBA(カートリッジなしで起動)が返事をするか
#   mb_multi.send("mame.gba")   # マルチブート送信
#
# プロトコルは afska/gba-link-connection LinkCableMultiboot.hpp（マルチプレイ版）、
# 電気的な流れは GBATEK「SIO Multi-Player Mode」に合わせています。

import rp2, time, struct
from machine import Pin

PIN_SO, PIN_SI, PIN_SC, PIN_SD = 16, 19, 18, 20
BAUD = 115200
LSB_FIRST = True

# --- 親の送信: SC を LOW にして、SD に スタート(0)+16ビット+ストップ(1) を出す ---
@rp2.asm_pio(sideset_init=rp2.PIO.OUT_HIGH, set_init=rp2.PIO.IN_HIGH,
             out_init=rp2.PIO.IN_HIGH, out_shiftdir=rp2.PIO.SHIFT_RIGHT)
def mp_tx():
    pull(block)            .side(1)
    set(pins, 1)           .side(1)
    set(pindirs, 1)        .side(1)
    set(pins, 0)           .side(0) [6]   # スタートビット（SC=LOW と同時）
    set(x, 15)             .side(0)
    label("bit")
    out(pins, 1)           .side(0) [6]
    jmp(x_dec, "bit")      .side(0)
    set(pins, 1)           .side(0) [7]   # ストップビット
    set(pindirs, 0)        .side(0)       # SD を手放す
    irq(block, 4)          .side(0)       # 受信係に「子の番」を知らせる
    wait(1, irq, 5)        .side(0)       # 受信係が終わるまで SC は LOW のまま

# --- 子の受信: SO を LOW にして、SD のスタートビットを待って16ビット読む ---
@rp2.asm_pio(set_init=rp2.PIO.OUT_HIGH, in_shiftdir=rp2.PIO.SHIFT_RIGHT)
def mp_rx():
    wait(1, irq, 4)
    set(pins, 0)                           # SO=LOW → 子の SI へ
    set(y, 31)
    label("outer")
    set(x, 31)
    label("inner")
    jmp(pin, "hi")
    jmp("got")
    label("hi")
    jmp(x_dec, "inner")
    jmp(y_dec, "outer")
    mov(isr, invert(null))                 # 時間切れ → FFFF
    push()
    jmp("done")
    label("got")
    set(x, 15) [8]                         # 最初のデータビットの真ん中まで待つ
    label("rbit")
    in_(pins, 1) [6]
    jmp(x_dec, "rbit")
    push()
    label("done")
    set(pins, 1)                           # SO=HIGH
    irq(5)

tx = rx = None

def setup():
    global tx, rx
    for s in (tx, rx):
        if s:
            s.active(0)
    sd = Pin(PIN_SD, Pin.IN, Pin.PULL_UP)
    Pin(PIN_SI, Pin.IN, Pin.PULL_UP)
    f = BAUD * 8
    tx = rp2.StateMachine(0, mp_tx, freq=f, sideset_base=Pin(PIN_SC),
                          set_base=sd, out_base=sd)
    rx = rp2.StateMachine(1, mp_rx, freq=f, set_base=Pin(PIN_SO),
                          in_base=sd, jmp_pin=sd)
    rx.active(1)
    tx.active(1)

def rev16(v):
    r = 0
    for _ in range(16):
        r = (r << 1) | (v & 1)
        v >>= 1
    return r

def t(v):
    """16ビットを1回やりとりして、子(2P)の返事を返す。返事なしは 0xFFFF"""
    v &= 0xFFFF
    tx.put(v if LSB_FIRST else rev16(v))
    r = (rx.get() >> 16) & 0xFFFF
    if r != 0xFFFF and not LSB_FIRST:
        r = rev16(r)
    time.sleep_us(80)
    return r

def probe():
    si = Pin(PIN_SI, Pin.IN, Pin.PULL_UP)
    sc = Pin(PIN_SC, Pin.IN, Pin.PULL_UP)
    sd = Pin(PIN_SD, Pin.IN, Pin.PULL_UP)
    print("SI", si.value(), "SC", sc.value(), "SD", sd.value(),
          "→", "親側(OK)" if si.value() == 0 else "親側ではない/未接続")

def ping(n=40):
    global LSB_FIRST
    setup()
    for order in (True, False):
        LSB_FIRST = order
        seen = []
        for _ in range(n):
            r = t(0x6200)
            if r not in seen:
                seen.append(r)
            if (r & 0xFFF0) == 0x7200:
                print("GBA が返事をしました: %04X（ビット順: %s）" % (r, "下位から" if order else "上位から"))
                return True
            time.sleep_ms(30)
        print("ビット順 %s: 返事 %s" % ("下位から" if order else "上位から",
                                      ", ".join("%04X" % x for x in seen)))
    print("返事なし：GBA をカートリッジなしで起動したか、プラグの向き(親側)を確認")
    return False

def expect(r, want, what):
    if r != want:
        raise RuntimeError("%s: 期待 %04X / 実際 %04X" % (what, want, r))

def crc_step(c, w):
    for _ in range(32):
        b = (c ^ w) & 1
        c >>= 1
        w >>= 1
        if b:
            c ^= 0xA517
    return c

def load(path):
    """ROM を読んで 16 バイト単位にそろえる（何度も送るときは 1 回だけ読んで使い回す）"""
    rom = open(path, "rb").read()
    if len(rom) > 0x40000:
        raise RuntimeError("256KB を超えています")
    size = (max(len(rom), 0x1C0) + 0xF) & ~0xF
    if size != len(rom):
        rom = rom + b"\0" * (size - len(rom))
    return rom


def send(path, wait_sec=60):
    # path は ROM のパスか、load() 済みのバイト列（毎回読むと 28KB を何度も確保してメモリが細切れになった）
    rom = path if isinstance(path, (bytes, bytearray)) else load(path)
    size = len(rom)
    if not ping_wait(wait_sec):
        return False
    print("1) 子の確認")
    expect(t(0x6102), 0x7202, "0x6102")
    print("2) ヘッダ送信")
    hw = struct.unpack("<96H", rom[:0xC0])
    for k in range(96):
        expect(t(hw[k]), ((96 - k) << 8) | 2, "ヘッダ %d" % k)
    expect(t(0x6200), 0x0002, "0x6200")
    expect(t(0x6202), 0x7202, "0x6202")
    print("3) パレット/あいさつ")
    PAL = 0x93
    for _ in range(200):
        r = t(0x6300 | PAL)
        if (r & 0xFF00) == 0x7300:
            break
        time.sleep_ms(16)
    else:
        raise RuntimeError("0x73CC が来ない (%04X)" % r)
    cd = r & 0xFF
    hh = (0x11 + cd + 0xFF + 0xFF) & 0xFF
    seed = PAL | (cd << 8) | (0xFF << 16) | (0xFF << 24)
    r = t(0x6400 | hh)
    if (r & 0xFF00) not in (0x7300, 0x7700):
        raise RuntimeError("0x64HH の返事が変 (%04X)" % r)
    time.sleep_ms(70)
    r = t((size - 0x190) // 4)
    crcb = hh | ((r & 0xFF) << 8) | (0xFF << 16) | (0xFF << 24)
    print("4) 本体送信 %d バイト" % size)
    crc = 0xFFF8
    t0 = time.ticks_ms()
    for i in range(0xC0 // 4, size // 4):
        w = struct.unpack_from("<I", rom, i * 4)[0]
        seed = (seed * 0x6F646573 + 1) & 0xFFFFFFFF
        d = w ^ ((0xFE000000 - (i << 2)) & 0xFFFFFFFF) ^ seed ^ 0x6465646F
        expect(t(d & 0xFFFF), (i << 2) & 0xFFFF, "本体 %X 前半" % (i * 4))
        expect(t(d >> 16), ((i << 2) + 2) & 0xFFFF, "本体 %X 後半" % (i * 4))
        crc = crc_step(crc, w)
        if i % 256 == 0:
            print("  %d%%" % (100 * i * 4 // size))
    print("  送信 %.1f 秒" % (time.ticks_diff(time.ticks_ms(), t0) / 1000))
    crc = crc_step(crc & 0xFFFF, crcb) & 0xFFFF
    print("5) 確認(CRC %04X)" % crc)
    for _ in range(300):
        if t(0x0065) == 0x0075:
            break
        time.sleep_ms(16)
    else:
        raise RuntimeError("0x0075 が来ない")
    t(0x0066)
    r = t(crc)
    if r != crc:
        raise RuntimeError("CRC 不一致 (GBA %04X / Pico %04X)" % (r, crc))
    print("送信完了！GBA の画面を見てください")
    return True

def ping_wait(wait_sec):
    setup()
    print("GBA を待っています（カートリッジなしで電源オン）")
    end = time.time() + wait_sec
    while time.time() < end:
        r = t(0x6200)
        if (r & 0xFFF0) == 0x7200 and (r & 0xF) == 2:
            print("GBA がみつかりました (%04X)" % r)
            return True
        time.sleep_ms(30)
    print("GBA から返事がありません")
    return False
