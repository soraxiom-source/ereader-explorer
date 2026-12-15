"""試験用: Pico の mb_multi の代わり。libmgba ハーネス(sio_harness)と標準入出力でつなぐ。
環境変数 SIO_HARNESS="<harness> <rom> <sav>" で起動する。
"""
import os, subprocess, atexit

_p = None


def setup():
    global _p
    if _p:
        return
    cmd = os.environ["SIO_HARNESS"].split()
    _p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, bufsize=1)
    _cmd("F 30")
    atexit.register(lambda: (_p.stdin.write("Q\n"), _p.stdin.flush()))


def _cmd(s):
    _p.stdin.write(s + "\n")
    _p.stdin.flush()
    while True:
        ln = _p.stdout.readline()
        if not ln:
            raise RuntimeError("harness died")
        if ln.startswith("R ") or ln.startswith("OK"):
            return ln.strip()


def t(v):
    return int(_cmd("T %04x" % (v & 0xFFFF))[2:], 16)


def send(path, wait_sec=60):
    return True   # テストカートでは Explorer はもう動いている
