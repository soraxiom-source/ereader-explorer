#!/usr/bin/env python3
"""e-Reader Hardware Explorer — Mac 側（Mac → USB → Pico W → 純正ケーブル → GBA＋カードeリーダー+）

  python3 explorer.py info                 # ROMヘッダ・PGAレジスタ・校正データ・カメラ種類を読む（数秒）
  python3 explorer.py mirrors              # ROM窓/オープンバス/レジスタのミラーを少しずつ確かめる
  python3 explorer.py read 0x08000000 0x40 # 16bit で 0x40 半語読む（--width 8 で 8bit・バイト数）
  python3 explorer.py crc 0x08000000 0x400000   # GBA の上で CRC32 を計算（転送しない）
  python3 explorer.py dump-flash           # FLASH バンク0（E000000-E00FF7F）を保存（読むだけ）
  python3 explorer.py dump-flash --allow-flash-cmd   # バンク1 も（FLASH にバンク切替コマンドを出す）
  python3 explorer.py flash-id --allow-flash-cmd     # FLASH の ID（C2/09 の予想）を読む
  python3 explorer.py dump-rom             # ROM 8MB（通信で約1時間。--resume で続きから）
共通: --port /dev/cu.usbmodemXXXX、--no-mb（Explorer がもう動いているとき）、--sim（試験用）

結果は results/日時/ に、生ログ log.txt・バイナリ・report.md・result.json として残る。
"""
import argparse, glob, hashlib, json, os, shutil, struct, subprocess, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PICO_DIR = os.path.join(ROOT, "pico")
GBA_FILE = os.path.join(ROOT, "gba", "ereader_explorer_mb.gba")

C_INFO, C_R16, C_R8, C_CRC, C_BANK, C_FID, C_UNLOCK, C_BYE = 0x01, 0x10, 0x11, 0x20, 0x30, 0x31, 0x3F, 0x7F
ARGC = {C_INFO: 0, C_R16: 4, C_R8: 4, C_CRC: 5, C_BANK: 1, C_FID: 0, C_UNLOCK: 1, C_BYE: 0}
ST_OK = 0x5000
ERRS = {0xE001: "許可リスト外のアドレス", 0xE002: "長すぎる/領域をまたぐ", 0xE003: "FLASHコマンド未解除",
        0xE004: "引数がおかしい", 0xE005: "GBAが作業中", 0xE006: "知らない命令", 0xE0FF: "出力なし"}


class ExplorerError(Exception):
    pass


# ------------------------------------------------------------------ つなぎ方
class SerialLink:
    def __init__(self, port, log):
        import termios, tty
        self.log = log
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
        a = termios.tcgetattr(self.fd)
        tty.setraw(self.fd)
        a = termios.tcgetattr(self.fd)
        a[4] = a[5] = termios.B115200
        termios.tcsetattr(self.fd, termios.TCSANOW, a)
        self.buf = b""

    def write(self, s):
        self.log.write("> " + s.rstrip("\r\n") + "\n")
        os.write(self.fd, s.encode())

    def readline(self, timeout=10):
        import select
        end = time.time() + timeout
        while b"\n" not in self.buf:
            left = end - time.time()
            if left <= 0:
                raise ExplorerError("Pico から返事がない（%d 秒）" % timeout)
            r, _, _ = select.select([self.fd], [], [], left)
            if r:
                self.buf += os.read(self.fd, 4096)
        ln, self.buf = self.buf.split(b"\n", 1)
        s = ln.decode("utf-8", "replace").rstrip("\r")
        self.log.write("< " + s + "\n")
        return s

    def start(self):
        os.write(self.fd, b"\r\x03\x03")
        time.sleep(0.3)
        # 2回目以降は import がキャッシュで素通りするので、先に外しておく
        self.write("import sys; sys.modules.pop('explorer_pico', None)\r")
        time.sleep(0.2)
        self.write("import explorer_pico\r")


class SimLink:
    """試験用: CPython で explorer_pico.py を動かす（test/sim_link.py 経由で mGBA ハーネスへ）"""
    def __init__(self, log):
        self.log = log
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "test"))
        self.p = subprocess.Popen([sys.executable, os.path.join(PICO_DIR, "explorer_pico.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env=env)

    def write(self, s):
        self.log.write("> " + s.rstrip("\r\n") + "\n")
        self.p.stdin.write(s.rstrip("\r\n") + "\n")
        self.p.stdin.flush()

    def readline(self, timeout=10):
        s = self.p.stdout.readline()
        if not s:
            raise ExplorerError("sim が終わった")
        s = s.rstrip("\n")
        self.log.write("< " + s + "\n")
        return s

    def start(self):
        pass


# ------------------------------------------------------------------ Explorer との会話
class Explorer:
    def __init__(self, link):
        self.link = link

    def wait(self, prefixes, timeout=10):
        while True:
            ln = self.link.readline(timeout)
            for p in prefixes:
                if ln.startswith(p):
                    return ln
            if ln.strip():
                print("  pico:", ln)

    def start(self, do_mb):
        self.link.start()
        self.wait(["READY"], 15)
        if do_mb:
            print(">>> GBA の電源を切った状態から、SELECT と START を押したまま電源を入れてね（カードeリーダー+は挿したまま）。")
            print("    ロゴのあとも押し続け、Pico が見つけたら離してOK。2分待ちます。")
            self.link.write("MB\n")
            ln = self.wait(["OK MB", "ERR"], 200)
            if not ln.startswith("OK"):
                raise ExplorerError("マルチブート送信に失敗: " + ln)
        self.link.write("HELLO\n")
        ln = self.wait(["OK HELLO", "ERR"], 30)
        if not ln.startswith("OK"):
            raise ExplorerError("Explorer があいさつを返さない")

    def call(self, cmd, args=(), nout=1, busy=False, timeout=60):
        args = list(args)
        assert len(args) == ARGC[cmd]
        self.link.write("C %02x %x %d %s\n" % (cmd, nout, 1 if busy else 0, " ".join("%x" % a for a in args)))
        ln = self.wait(["A ", "ERR"], timeout)
        if ln.startswith("ERR"):
            raise ExplorerError(ln)
        acks = [int(x, 16) for x in ln.split()[1:]]
        want = [0xA000 | (len(args) - i) for i in range(len(args) + 1)]
        words = []
        while True:
            ln = self.wait(["D ", "E", "ERR"], timeout)
            if ln.startswith("D "):
                hx = ln[2:]
                words += [int(hx[i:i + 4], 16) for i in range(0, len(hx), 4)]
            elif ln.startswith("E"):
                break
            else:
                raise ExplorerError(ln)
        if acks != want:
            raise ExplorerError("返事の順番がずれた: acks=%s 期待=%s" % (" ".join("%04x" % a for a in acks),
                                                                  " ".join("%04x" % a for a in want)))
        return words

    def info(self):
        w = self.call(C_INFO, nout=5)
        if w[0] != ST_OK:
            raise ExplorerError("INFO 失敗 %04x" % w[0])
        return {"version": "%d.%d" % (w[1] >> 8, w[1] & 0xFF), "waitcnt": "%04X" % w[2],
                "flash_cmd_unlocked": bool(w[3]), "regions": w[4]}

    def read(self, addr, n, width=16, retries=3):
        """width=16: n 半語、width=8: n バイト（偶数）。bytes を返す。CRC32 を照合して再送する。"""
        nw = n if width == 16 else n // 2
        for k in range(retries):
            w = self.call(C_R16 if width == 16 else C_R8, [addr & 0xFFFF, addr >> 16, n & 0xFFFF, n >> 16],
                          nout=nw + 3)
            if w[0] != ST_OK:
                raise ExplorerError("読み出し拒否 %08X x%X: %04X %s" % (addr, n, w[0], ERRS.get(w[0], "")))
            data = struct.pack("<%dH" % nw, *w[1:1 + nw])
            crc = w[1 + nw] | (w[2 + nw] << 16)
            if zlib.crc32(data) == crc:
                return data
            print("  CRC 不一致 %08X（%d 回目）→ 読み直し" % (addr, k + 1))
        raise ExplorerError("CRC が何度も合わない %08X" % addr)

    def crc(self, addr, n, width=16):
        w = self.call(C_CRC, [addr & 0xFFFF, addr >> 16, n & 0xFFFF, n >> 16, width], nout=3, busy=True, timeout=180)
        if w[0] != ST_OK:
            raise ExplorerError("CRC 拒否 %04X %s" % (w[0], ERRS.get(w[0], "")))
        return w[1] | (w[2] << 16)

    def unlock(self):
        w = self.call(C_UNLOCK, [0x5AFE], nout=1)
        if w[0] != ST_OK:
            raise ExplorerError("UNLOCK 失敗 %04X" % w[0])

    def bank(self, b):
        w = self.call(C_BANK, [b], nout=2, busy=True)
        if w[0] != ST_OK:
            raise ExplorerError("バンク切替失敗 %04X %s" % (w[0], ERRS.get(w[0], "")))

    def flash_id(self):
        w = self.call(C_FID, nout=2, busy=True)
        if w[0] != ST_OK:
            raise ExplorerError("ID 読み失敗 %04X %s" % (w[0], ERRS.get(w[0], "")))
        return w[1] & 0xFF, w[1] >> 8

    def bye(self):
        self.call(C_BYE, nout=1, busy=True)


# ------------------------------------------------------------------ 解析
def hexs(b):
    return b.hex(" ").upper()


def calib_check(sector):
    """GBATEK: E00D014 = NOT(x + x/10000h)、x = それ以外の半語の合計（セクタ 4KB 全体）"""
    hw = struct.unpack("<%dH" % (len(sector) // 2), sector)
    x = sum(v for i, v in enumerate(hw) if i != 0x14 // 2)
    want = (~(x + (x >> 16))) & 0xFFFF
    return hw[0x14 // 2], want


def parse_calib(sec):
    d = sec[0x16:0x16 + 0x40]
    return {
        "id_string": sec[:0x14].split(b"\0")[0].decode("ascii", "replace"),
        "boundaries_8x6": list(d[0:0x30]),
        "vscroll_30h": d[0x30],
        "brightness_31h": d[0x31],
        "led_duration_32h": "%04X" % (d[0x32] | d[0x33] << 8),
        "unused_34h": "%04X" % (d[0x34] | d[0x35] << 8),
        "signed_36h": struct.unpack("<h", bytes(d[0x36:0x38]))[0],
        "unused_38h": "%08X" % struct.unpack("<I", bytes(d[0x38:0x3C]))[0],
        "camera_type_3Ch": struct.unpack("<I", bytes(d[0x3C:0x40]))[0],
    }


def cmd_info(ex, out, res):
    res["explorer"] = ex.info()
    hdr = ex.read(0x08000000, 0x60)
    open(os.path.join(out, "rom_header.bin"), "wb").write(hdr)
    sumv = (-(sum(hdr[0xA0:0xBD]) + 0x19)) & 0xFF
    res["rom_header"] = {
        "title": hdr[0xA0:0xAC].decode("ascii", "replace").rstrip("\0"),
        "game_code": hdr[0xAC:0xB0].decode("ascii", "replace"),
        "maker": hdr[0xB0:0xB2].decode("ascii", "replace"),
        "unit_code": hdr[0xB3], "version": hdr[0xBC],
        "header_checksum": "%02X (%s)" % (hdr[0xBD], "OK" if sumv == hdr[0xBD] else "NG 計算値 %02X" % sumv),
        "entry": hexs(hdr[0:4]),
    }
    regs = {}
    regs["DF80000"] = "%04X" % struct.unpack("<H", ex.read(0x0DF80000, 1))[0]
    regs["DFA0000"] = "%04X" % struct.unpack("<H", ex.read(0x0DFA0000, 1))[0]
    b = ex.read(0x0E00FFB0, 4, 8)
    regs["E00FFB0"], regs["E00FFB1"] = "%02X" % b[0], "%02X" % b[1]
    regs["E00FFB2-3"] = "%04X" % (b[2] | b[3] << 8)
    regs["E00FF80-AF"] = hexs(ex.read(0x0E00FF80, 0x30, 8))
    regs["DFC0000-27 scanline"] = hexs(ex.read(0x0DFC0000, 0x14))
    regs["DFC0028-87 brightest"] = hexs(ex.read(0x0DFC0028, 0x30))
    regs["DFC0088 darkest"] = "%04X" % struct.unpack("<H", ex.read(0x0DFC0088, 1))[0]
    res["registers_poweron"] = regs
    for name, a in (("calib_D000", 0x0E00D000), ("calib_E000_copy", 0x0E00E000)):
        sec = ex.read(a, 0x1000, 8)
        open(os.path.join(out, name + ".bin"), "wb").write(sec)
        stored, want = calib_check(sec)
        c = parse_calib(sec)
        c["checksum"] = "%04X (%s)" % (stored, "OK" if stored == want else "NG 計算値 %04X" % want)
        res[name] = c
    res["calib_copy_identical"] = open(os.path.join(out, "calib_D000.bin"), "rb").read() == \
        open(os.path.join(out, "calib_E000_copy.bin"), "rb").read()


MIRROR_PLAN = [
    # (名前, アドレス, 数, 幅, 比べる相手)
    ("ROM WS0 0x08000000", 0x08000000, 16, 16, None),
    ("ROM WS1 0x0A000000", 0x0A000000, 16, 16, "ROM WS0 0x08000000"),
    ("ROM WS2 0x0C000000", 0x0C000000, 16, 16, "ROM WS0 0x08000000"),
    ("ROM 末尾 0x0C7FFFE0", 0x0C7FFFE0, 16, 16, None),
    ("open bus 0x0C800000", 0x0C800000, 8, 16, None),
    ("open bus 0x0D000000", 0x0D000000, 8, 16, None),
    ("open bus 0x0DF7FFF0", 0x0DF7FFF0, 8, 16, None),
    ("DF80000", 0x0DF80000, 1, 16, None),
    ("DF80002 (ミラー?)", 0x0DF80002, 1, 16, "DF80000"),
    ("DF9FFFE (ミラー?)", 0x0DF9FFFE, 1, 16, "DF80000"),
    ("9F80000 WS0窓", 0x09F80000, 1, 16, "DF80000"),
    ("DFA0000", 0x0DFA0000, 1, 16, None),
    ("DFA0002 (ミラー?)", 0x0DFA0002, 1, 16, "DFA0000"),
    ("DFC0080-8F", 0x0DFC0080, 8, 16, None),
    ("DFC0180-8F (ミラー?)", 0x0DFC0180, 8, 16, "DFC0080-8F"),
    ("open bus 0x0DFE0000", 0x0DFE0000, 8, 16, None),
    ("E00FF80-BF", 0x0E00FF80, 0x40, 8, None),
    ("E00FFC0-FF (ミラー?)", 0x0E00FFC0, 0x40, 8, "E00FF80-BF"),
    ("FLASH 0x0E000000", 0x0E000000, 16, 8, None),
    ("0x0E010000 (ミラー?)", 0x0E010000, 16, 8, "FLASH 0x0E000000"),
]


def cmd_mirrors(ex, out, res):
    got = {}
    rows = []
    for name, a, n, w, ref in MIRROR_PLAN:
        try:
            d = ex.read(a, n, w)
        except ExplorerError as e:
            rows.append({"name": name, "addr": "%08X" % a, "error": str(e)})
            continue
        got[name] = d
        r = {"name": name, "addr": "%08X" % a, "data": hexs(d)}
        if ref and ref in got:
            r["same_as"] = ref
            r["same"] = got[ref] == d
        rows.append(r)
        print("  %-24s %s%s" % (name, hexs(d)[:48], "  =%s %s" % (ref, "一致" if r.get("same") else "不一致") if ref else ""))
    res["mirrors"] = rows


def cmd_read(ex, out, res, addr, n, width):
    d = ex.read(addr, n, width)
    open(os.path.join(out, "read_%08X.bin" % addr), "wb").write(d)
    for i in range(0, len(d), 16):
        print("%08X  %s" % (addr + i, hexs(d[i:i + 16])))
    res["read"] = {"addr": "%08X" % addr, "n": n, "width": width, "crc32": "%08X" % zlib.crc32(d)}


def save_flash_bank(ex, out, b):
    d = ex.read(0x0E000000, 0xFF80, 8)
    path = os.path.join(out, "flash_bank%d_0000-FF7F.bin" % b)
    open(path, "wb").write(d)
    return d


def cmd_dump_flash(ex, out, res, allow):
    print("FLASH バンク0 を読んでいます（約 25 秒）…")
    b0 = save_flash_bank(ex, out, 0)
    res["flash_bank0"] = {"bytes": len(b0), "crc32": "%08X" % zlib.crc32(b0), "md5": hashlib.md5(b0).hexdigest()}
    if not allow:
        res["flash_bank1"] = "未取得（--allow-flash-cmd が必要）"
        return
    print("FLASH コマンド解除 → バンク1 へ切替")
    ex.unlock()
    ex.bank(1)
    b1 = save_flash_bank(ex, out, 1)
    ex.bank(0)
    again = ex.read(0x0E000000, 0xFF80, 8)
    ex.bye()
    res["flash_bank1"] = {"bytes": len(b1), "crc32": "%08X" % zlib.crc32(b1), "md5": hashlib.md5(b1).hexdigest()}
    res["flash_bank0_reread_same"] = again == b0
    res["flash_bank1_differs_from_bank0"] = b1 != b0
    full = b0 + b"\xFF" * 0x80 + b1 + b"\xFF" * 0x80
    open(os.path.join(out, "flash_128K_FF80-FFFFは読めないのでFF.bin"), "wb").write(full)


def cmd_flash_id(ex, out, res):
    ex.unlock()
    m, d = ex.flash_id()
    ex.bye()
    res["flash_id"] = {"maker": "%02X" % m, "device": "%02X" % d,
                       "note": "Macronix 128K なら C2/09 の予想（GBATEK のFLASH ID 表）"}
    print("FLASH ID: %02X %02X" % (m, d))


def cmd_crc(ex, out, res, addr, n, width):
    t0 = time.time()
    c = ex.crc(addr, n, width)
    res["crc"] = {"addr": "%08X" % addr, "n": n, "width": width, "crc32": "%08X" % c, "sec": round(time.time() - t0, 1)}
    print("CRC32 = %08X（%.1f 秒）" % (c, time.time() - t0))


def cmd_dump_rom(ex, out, res, resume, total=0x800000, chunk=0x800):
    path = resume or os.path.join(out, "ereader_rom_8MB.bin")
    have = os.path.getsize(path) if os.path.exists(path) else 0
    have -= have % (chunk * 2)
    t0 = time.time()
    with open(path, "r+b" if os.path.exists(path) else "wb") as f:
        f.seek(have)
        f.truncate()
        pos = have
        while pos < total:
            d = ex.read(0x08000000 + pos, chunk)
            f.write(d)
            f.flush()
            pos += len(d)
            el = time.time() - t0
            rate = (pos - have) / el if el else 0
            sys.stdout.write("\r  %6.2f%%  %5.1f KB/秒  残り約 %d 分   " % (100 * pos / total, rate / 1024,
                                                                   (total - pos) / rate / 60 if rate else 0))
            sys.stdout.flush()
    print()
    data = open(path, "rb").read()
    print("GBA 上で同じ範囲の CRC32 を計算して照合…")
    gc = ex.crc(0x08000000, total // 2, 16)
    res["rom_dump"] = {"file": path, "bytes": len(data), "crc32": "%08X" % zlib.crc32(data),
                       "crc32_on_gba": "%08X" % gc, "match": zlib.crc32(data) == gc,
                       "md5": hashlib.md5(data).hexdigest(), "sha1": hashlib.sha1(data).hexdigest()}


# ------------------------------------------------------------------ 本体
def mpremote_cmd():
    return ["mpremote"] if shutil.which("mpremote") else [sys.executable, "-m", "mpremote"]


def find_port():
    ports = sorted(glob.glob("/dev/cu.usbmodem*"))
    if not ports:
        sys.exit("Pico が見つからない。USB を挿し直してね。")
    return ports[0]


def write_report(out, res):
    with open(os.path.join(out, "result.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    lines = ["# e-Reader Explorer 結果 %s" % res["time"], "",
             "コマンド: `%s`" % res["command"], "",
             "※ この表はすべて「実機から読んだ値」（sim のときは mGBA の値）。解釈は docs/研究記録.md。", ""]
    for k, v in res.items():
        if k in ("time", "command"):
            continue
        lines.append("## %s" % k)
        lines.append("```")
        lines.append(json.dumps(v, ensure_ascii=False, indent=2))
        lines.append("```")
    open(os.path.join(out, "report.md"), "w").write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="e-Reader Hardware Explorer（読み取り専用）")
    ap.add_argument("what", choices=["info", "mirrors", "read", "crc", "dump-flash", "flash-id", "dump-rom", "all"])
    ap.add_argument("addr", nargs="?")
    ap.add_argument("n", nargs="?")
    ap.add_argument("--width", type=int, default=16, choices=[8, 16])
    ap.add_argument("--port")
    ap.add_argument("--no-mb", action="store_true", help="Explorer はもう GBA で動いている")
    ap.add_argument("--no-copy", action="store_true", help="Pico へのファイルコピーをしない")
    ap.add_argument("--allow-flash-cmd", action="store_true",
                    help="FLASH にバンク切替/ID コマンドを出すのを許す（消去・書き込みは元から出せない）")
    ap.add_argument("--resume", help="dump-rom の続き（途中のファイル）")
    ap.add_argument("--rom-end", default="0x800000", help="dump-rom の終わり（試験用。ふだんは 8MB 全部）")
    ap.add_argument("--sim", action="store_true", help="試験用：mGBA ハーネスにつなぐ")
    ap.add_argument("--out")
    a = ap.parse_args()

    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = a.out or os.path.join(ROOT, "results", stamp + "_" + a.what)
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, "log.txt"), "w", buffering=1)
    res = {"time": stamp, "command": " ".join(sys.argv[1:])}

    if a.what == "flash-id" and not a.allow_flash_cmd:
        sys.exit("flash-id は FLASH にコマンドを出すので --allow-flash-cmd が必要です。")
    if a.sim:
        link = SimLink(log)
        do_mb = False
    else:
        port = a.port or find_port()
        if not a.no_copy:
            print("Pico にファイルを送っています…")
            mp = mpremote_cmd() + ["connect", port]
            r = subprocess.run(mp + ["cp", os.path.join(PICO_DIR, "mb_multi.py"), ":mb_multi.py", "+",
                                     "cp", os.path.join(PICO_DIR, "explorer_pico.py"), ":explorer_pico.py", "+",
                                     "cp", GBA_FILE, ":ereader_explorer_mb.gba"])
            if r.returncode:
                sys.exit("Pico に送れなかった。Pico の USB を抜き差ししてからやり直してね。")
            time.sleep(1)
        link = SerialLink(port, log)
        do_mb = not a.no_mb
    ex = Explorer(link)
    try:
        ex.start(do_mb)
        print("Explorer とつながりました。")
        num = lambda s: int(s, 0)
        if a.what in ("info", "all"):
            cmd_info(ex, out, res)
        if a.what in ("mirrors", "all"):
            cmd_mirrors(ex, out, res)
        if a.what == "read":
            cmd_read(ex, out, res, num(a.addr), num(a.n), a.width)
        if a.what == "crc":
            cmd_crc(ex, out, res, num(a.addr), num(a.n), a.width)
        if a.what in ("dump-flash", "all"):
            cmd_dump_flash(ex, out, res, a.allow_flash_cmd)
        if a.what == "flash-id":
            cmd_flash_id(ex, out, res)
        if a.what == "dump-rom":
            cmd_dump_rom(ex, out, res, a.resume, int(a.rom_end, 0))
    except ExplorerError as e:
        res["error"] = str(e)
        print("エラー:", e)
    finally:
        write_report(out, res)
        try:
            link.write("QUIT\n")
        except Exception:
            pass
    print("結果:", out)
    for k in ("rom_header", "registers_poweron", "calib_D000", "flash_bank0", "flash_bank1", "flash_id", "rom_dump", "crc"):
        if k in res:
            print("%s: %s" % (k, json.dumps(res[k], ensure_ascii=False)))
    if "error" in res:
        sys.exit(1)


if __name__ == "__main__":
    main()
