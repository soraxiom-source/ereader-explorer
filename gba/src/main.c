// e-Reader Hardware Explorer (Phase 1: 非破壊・読み取り専用)
//
// カードeリーダー+ を GBA に挿したまま、SELECT+START を押しながら電源オン →
// Pico W からマルチブートで送られて動く。e-Reader の BIOS は一度も動かないので、
// PGA は電源投入直後の状態のまま観察できる。
//
// 安全の約束（コードで強制）:
//  - カートリッジ側へ書き込むのは「FLASH コマンド解除(UNLOCK)後の バンク切替(B0) と ID 読み(90/F0)」だけ。
//    消去(80/10/30)・書き込み(A0)のコマンド列はこのプログラムに一切入っていない。
//  - PGA レジスタ・カメラ制御レジスタへは書き込まない（読み取りのみ）。
//  - 読み取りは GBATEK に載っている範囲だけ（許可リスト）。レジスタ域・オープンバス域は
//    1回あたりの語数を小さく制限し「一括アクセス」をしない。
//  - WAITCNT は e-Reader BIOS と同じ 5803h（GBATEK「WAITCNT」）。
//
// 通信: 純正ケーブル AGB-005 の4人通信モード（GBA=子、Pico=親）。BIOS吸い出しと同じ。
//   返事は「次の転送」で届く（1回遅れ）。プロトコルは docs/プロトコル.md。
#include <stdint.h>
#include "font.h"

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;

#define REG16(a) (*(volatile u16 *)(a))
#define REG32(a) (*(volatile u32 *)(a))
#define DISPCNT     REG16(0x04000000)
#define VCOUNT      REG16(0x04000006)
#define SIOMULTI0   REG16(0x04000120)
#define SIOCNT      REG16(0x04000128)
#define SIOMLT_SEND REG16(0x0400012A)
#define KEYINPUT    REG16(0x04000130)
#define RCNT        REG16(0x04000134)
#define REG_IE      REG16(0x04000200)
#define REG_IF      REG16(0x04000202)
#define WAITCNT     REG16(0x04000204)
#define REG_IME     REG16(0x04000208)
#define IRQ_VECTOR  REG32(0x03007FFC)
#define VRAM        ((volatile u16 *)0x06000000)

#define VERSION     0x0100
#define WAITCNT_ER  0x5803

#define RGB(r, g, b) ((r) | ((g) << 5) | ((b) << 10))
#define C_BG   RGB(2, 3, 8)
#define C_FG   RGB(28, 28, 28)
#define C_HEAD RGB(31, 24, 6)
#define C_OK   RGB(8, 28, 10)
#define C_NG   RGB(31, 8, 8)
#define C_DIM  RGB(14, 15, 20)

// ---------------------------------------------------------------- 許可リスト
// width: 16 = LDRH (ROM/WS 領域), 8 = LDRB (SRAM/FLASH 領域)
// maxn : 1 回の要求で読める最大単位数（16bit なら半語数、8bit ならバイト数）
typedef struct {
    u32 lo, hi;   // カートリッジ内オフセット（16bit 域は 0x0000000-0x1FFFFFF、8bit 域は 0x0E 領域内オフセット）
    u8 width;
    u32 maxn;
    const char *name;
} Region;

static const Region REGIONS[] = {
    // 16bit 域（0x08/0x0A/0x0C のどの窓から見ても同じカートリッジバス。窓の違いはウェイトだけ）
    {0x0000000, 0x07FFFFF, 16, 0x400000, "ROM 8MB"},
    {0x0800000, 0x1F7FFFF, 16, 16,       "open bus (GBATEK)"},
    {0x1F80000, 0x1F9FFFF, 16, 2,        "DF80000 useless reg + mirrors"},
    {0x1FA0000, 0x1FBFFFF, 16, 2,        "DFA0000 reset reg + mirrors"},
    {0x1FC0000, 0x1FC00FF, 16, 0x80,     "DFC0000 scan/brightness (R)"},
    {0x1FC0100, 0x1FDFFFF, 16, 16,       "DFC0100 mirrors"},
    {0x1FE0000, 0x1FFFFFF, 16, 16,       "open bus (GBATEK)"},
    // 8bit 域（0x0E000000 からのオフセット）
    {0x000000,  0x00FF7F,  8,  0x10000,  "FLASH (current bank)"},
    {0x00FF80,  0x00FFFF,  8,  0x80,     "E00FF80 camera ctrl (R)"},
    {0x010000,  0x0FFFFFF, 8,  16,       "SRAM-area mirrors"},
};
#define NREG (sizeof(REGIONS) / sizeof(REGIONS[0]))

// addr: GBA アドレス、n: 単位数、width: 16/8。ok なら 0、だめならエラーコード
#define E_REGION 0xE001
#define E_LENGTH 0xE002
#define E_LOCKED 0xE003
#define E_ARG    0xE004
#define E_BUSY   0xE005
#define E_CMD    0xE006

static int region_of(u32 addr, int width, u32 *off)
{
    u32 base = addr & 0xFE000000;
    if (width == 16) {
        if (addr & 1) return -1;
        if (base != 0x08000000 && base != 0x0A000000 && base != 0x0C000000) return -1;
        *off = addr & 0x01FFFFFF;
    } else {
        if ((addr & 0xFF000000) != 0x0E000000) return -1;
        *off = addr & 0x00FFFFFF;
    }
    for (u32 i = 0; i < NREG; i++)
        if (REGIONS[i].width == width && *off >= REGIONS[i].lo && *off <= REGIONS[i].hi)
            return i;
    return -1;
}

static u16 check_range(u32 addr, u32 n, int width)
{
    u32 off;
    if (n == 0) return E_LENGTH;
    int r = region_of(addr, width, &off);
    if (r < 0) return E_REGION;
    if (n > REGIONS[r].maxn) return E_LENGTH;
    u32 last = off + (width == 16 ? n * 2 - 1 : n - 1);
    if (last > REGIONS[r].hi || last < off) return E_LENGTH;   // 境界をまたがない
    return 0;
}

static inline u16 rd16(u32 a) { return *(volatile u16 *)a; }
static inline u8 rd8(u32 a) { return *(volatile u8 *)a; }

// ---------------------------------------------------------------- CRC32 (zlib と同じ)
static u32 crc_table[256];
static void crc_init(void)
{
    for (u32 i = 0; i < 256; i++) {
        u32 c = i;
        for (int k = 0; k < 8; k++) c = (c & 1) ? 0xEDB88320 ^ (c >> 1) : c >> 1;
        crc_table[i] = c;
    }
}
static inline u32 crc_byte(u32 c, u8 b) { return crc_table[(c ^ b) & 0xFF] ^ (c >> 8); }

// ---------------------------------------------------------------- FLASH コマンド（解除後のみ）
// 使うのは GBATEK「GBA Cart Backup Flash ROM」の バンク切替(B0) と ID モード(90/F0) だけ。
static volatile u8 flash_unlocked;
#define FL(o) (*(volatile u8 *)(0x0E000000 + (o)))
static void flash_cmd(u8 c)
{
    FL(0x5555) = 0xAA;
    FL(0x2AAA) = 0x55;
    FL(0x5555) = c;
}
static void flash_bank(u8 bank)
{
    flash_cmd(0xB0);
    FL(0x0000) = bank & 1;
}
static void wait_lines(int n)   // ざっくり n 走査線ぶん待つ（1 本 ≒ 73µs）
{
    while (n-- > 0) {
        u16 v = VCOUNT;
        while (VCOUNT == v) ;
    }
}
static u16 flash_id(void)
{
    flash_cmd(0x90);
    wait_lines(300);                // 20ms 程度（GBATEK: ID モードに入るのを待つ）
    u8 m = FL(0), d = FL(1);
    flash_cmd(0xF0);
    wait_lines(300);
    return m | (d << 8);
}

// ---------------------------------------------------------------- 通信（割り込みで処理）
// Pico→GBA の 16bit 語:
//   C0DE        あいさつ → E7A0
//   8Cxx        コマンド xx。引数がつづく（各語の返事 = A000|残り引数数）
//   F0F0        次の出力語をちょうだい（出力がなければ E0FF、ジョブ中は B5B5）
#define W_HELLO 0xC0DE
#define W_NEXT  0xF0F0
#define R_HELLO 0xE7A0
#define R_EMPTY 0xE0FF
#define R_BUSY  0xB5B5
#define ST_OK   0x5000

enum { C_INFO = 0x01, C_R16 = 0x10, C_R8 = 0x11, C_CRC = 0x20,
       C_BANK = 0x30, C_FID = 0x31, C_UNLOCK = 0x3F, C_BYE = 0x7F };

static volatile u16 q[16];
static volatile u8 qn, qi;
static volatile u32 s_addr, s_left, s_crc;
static volatile u8 s_width, s_phase;   // phase 0=なし 1=データ 2=CRC下位 3=CRC上位
static volatile u8 cmd, argn, argi;
static volatile u16 args[6];
static volatile u8 job;                 // 0=なし、それ以外=メインループで実行するコマンド
static volatile u32 n_words, n_cmds, n_errs;
static volatile u16 last_cmd, last_status;

static void q_reset(void) { qn = qi = 0; s_phase = 0; }
static void q_put(u16 v) { if (qn < 16) q[qn++] = v; }

static u32 arg32(int i) { return args[i] | ((u32)args[i + 1] << 16); }

static int argc_of(u8 c)
{
    switch (c) {
    case C_INFO: case C_FID: case C_BYE: return 0;
    case C_BANK: case C_UNLOCK: return 1;
    case C_R16: case C_R8: return 4;
    case C_CRC: return 5;
    }
    return -1;
}

static void status(u16 s)
{
    last_status = s;
    if (s != ST_OK) n_errs++;
    q_put(s);
}

static void exec(void)
{
    q_reset();
    n_cmds++;
    last_cmd = cmd;
    switch (cmd) {
    case C_INFO:
        status(ST_OK);
        q_put(VERSION);
        q_put(WAITCNT);
        q_put(flash_unlocked);
        q_put(NREG);
        break;
    case C_R16:
    case C_R8: {
        int w = cmd == C_R16 ? 16 : 8;
        u32 a = arg32(0), n = arg32(2);
        u16 e = check_range(a, n, w);
        if (e) { status(e); break; }
        if (w == 8 && (n & 1)) { status(E_ARG); break; }   // 8bit は 2 バイトずつ詰めて送る
        status(ST_OK);
        s_addr = a; s_left = w == 16 ? n : n / 2; s_width = w; s_crc = 0xFFFFFFFF; s_phase = 1;
        break;
    }
    case C_CRC: {
        int w = args[4] == 8 ? 8 : 16;
        if (args[4] != 8 && args[4] != 16) { status(E_ARG); break; }
        u16 e = check_range(arg32(0), arg32(2), w);
        if (e) { status(e); break; }
        job = C_CRC;
        break;
    }
    case C_UNLOCK:
        if (args[0] != 0x5AFE) { status(E_ARG); break; }
        flash_unlocked = 1;
        status(ST_OK);
        break;
    case C_BANK:
        if (!flash_unlocked) { status(E_LOCKED); break; }
        if (args[0] > 1) { status(E_ARG); break; }
        job = C_BANK;
        break;
    case C_FID:
        if (!flash_unlocked) { status(E_LOCKED); break; }
        job = C_FID;
        break;
    case C_BYE:
        flash_unlocked = 0;
        status(ST_OK);
        job = C_BYE;
        break;
    default:
        status(E_CMD);
    }
}

static u16 next_out(void)
{
    if (job) return R_BUSY;
    if (qi < qn) return q[qi++];
    switch (s_phase) {
    case 1: {
        u16 v;
        if (s_width == 16) {
            v = rd16(s_addr);
            s_addr += 2;
        } else {
            u8 lo = rd8(s_addr), hi = rd8(s_addr + 1);
            v = lo | (hi << 8);
            s_addr += 2;
        }
        u32 c = s_crc;
        c = crc_byte(c, v & 0xFF);
        c = crc_byte(c, v >> 8);
        s_crc = c;
        if (--s_left == 0) s_phase = 2;
        return v;
    }
    case 2: s_phase = 3; return (u16)~s_crc;
    case 3: s_phase = 0; return (u16)(~s_crc >> 16);
    }
    return R_EMPTY;
}

static u16 handle(u16 w)
{
    if (argi < argn) {
        args[argi++] = w;
        if (argi == argn) exec();
        return 0xA000 | (argn - argi);
    }
    if (w == W_HELLO) {
        argn = argi = 0;
        return R_HELLO;
    }
    if (w == W_NEXT) return next_out();
    if ((w & 0xFF00) == 0x8C00) {
        int n = argc_of(w & 0xFF);
        cmd = w & 0xFF;
        if (n < 0) {
            argn = argi = 0;
            q_reset();
            status(E_CMD);
            return 0xEC00;
        }
        if (job) {          // ジョブ中の新コマンドは受けない
            argn = argi = 0;
            return 0xEC00 | 5;
        }
        argn = n;
        argi = 0;
        if (n == 0) exec();
        return 0xA000 | n;
    }
    return 0xEEEE;
}

__attribute__((target("arm"), noinline)) void isr(void)
{
    u16 f = REG_IF;
    if (f & 0x80) {
        u16 r = SIOMULTI0;
        SIOMLT_SEND = handle(r);
        n_words++;
    }
    REG_IF = f;
}

static void link_init(void)
{
    RCNT = 0;
    SIOCNT = 0x2003;                 // マルチプレイ 115200bps
    SIOMLT_SEND = R_HELLO;
    SIOCNT = 0x2003 | 0x4000;        // 転送終わりで割り込み
    IRQ_VECTOR = (u32)isr;
    REG_IF = 0xFFFF;
    REG_IE = 0x80;
    REG_IME = 1;
}

// ---------------------------------------------------------------- 画面（モード3・8x8 文字 30x20）
static void fill_rect(int x0, int y0, int w, int h, u16 c)
{
    for (int y = y0; y < y0 + h; y++)
        for (int x = x0; x < x0 + w; x++)
            VRAM[y * 240 + x] = c;
}
static void putc_at(int cx, int cy, char ch, u16 fg, u16 bg)
{
    if (ch < 0x20 || ch > 0x7E) ch = '.';
    const u8 *g = FONT[ch - 0x20];
    for (int y = 0; y < 8; y++) {
        u8 b = g[y];
        volatile u16 *p = &VRAM[(cy * 8 + y) * 240 + cx * 8];
        for (int x = 0; x < 8; x++) p[x] = (b >> x) & 1 ? fg : bg;
    }
}
static int cur_x, cur_y;
static u16 cur_fg = C_FG;
static void at(int x, int y) { cur_x = x; cur_y = y; }
static void puts_(const char *s)
{
    while (*s && cur_x < 30) putc_at(cur_x++, cur_y, *s++, cur_fg, C_BG);
}
static void hex(u32 v, int digits)
{
    while (digits--) {
        int d = (v >> (digits * 4)) & 0xF;
        putc_at(cur_x++, cur_y, d < 10 ? '0' + d : 'A' + d - 10, cur_fg, C_BG);
    }
}
static void line_clear(int y) { fill_rect(0, y * 8, 240, 8, C_BG); }

// ---------------------------------------------------------------- ページ
enum { P_INFO, P_REGS, P_HEX, P_LINK, NPAGES };
static int page = P_INFO, hex_mode = 0;   // hex_mode 0=ROM(0x08000000) 1=FLASH(0x0E000000)
static u32 hex_off[2] = {0, 0xD000};
static u32 rom_crc;
static u8 rom_crc_done;

static void header(const char *title)
{
    fill_rect(0, 0, 240, 160, C_BG);
    at(0, 0); cur_fg = C_HEAD; puts_("e-Reader HW Explorer v1.0");
    at(0, 1); cur_fg = C_DIM; puts_("L/R:page  "); puts_(title);
    cur_fg = C_FG;
}

static void draw_info(void)
{
    header("INFO  A:ROM CRC32");
    // ROM ヘッダ（0x080000A0-0x080000BF）
    at(0, 3); puts_("Title: ");
    for (int i = 0; i < 12; i++) { char c = rd8(0x080000A0 + i); putc_at(cur_x++, cur_y, c ? c : ' ', C_FG, C_BG); }
    at(0, 4); puts_("Code : ");
    for (int i = 0; i < 4; i++) putc_at(cur_x++, cur_y, rd8(0x080000AC + i), C_FG, C_BG);
    puts_("  Maker: ");
    for (int i = 0; i < 2; i++) putc_at(cur_x++, cur_y, rd8(0x080000B0 + i), C_FG, C_BG);
    at(0, 5); puts_("Ver  : "); hex(rd8(0x080000BC), 2);
    u8 sum = 0;
    for (int i = 0xA0; i <= 0xBC; i++) sum += rd8(0x08000000 + i);
    u8 chk = (u8)(-(sum + 0x19));
    puts_("  HdrSum: "); hex(rd8(0x080000BD), 2);
    cur_fg = chk == rd8(0x080000BD) ? C_OK : C_NG; puts_(chk == rd8(0x080000BD) ? " OK" : " NG"); cur_fg = C_FG;
    at(0, 6); puts_("WAITCNT: "); hex(WAITCNT, 4);
    // FLASH 校正データ（GBATEK: Bank0 E00D000h）
    at(0, 8); cur_fg = C_HEAD; puts_("FLASH calib (bank0 D000)"); cur_fg = C_FG;
    at(0, 9);
    for (int i = 0; i < 20; i++) { char c = rd8(0x0E00D000 + i); putc_at(cur_x++, cur_y, c ? c : ' ', C_FG, C_BG); }
    at(0, 10); puts_("Camera type [D052]: ");
    u32 ct = rd8(0x0E00D052) | (rd8(0x0E00D053) << 8) | (rd8(0x0E00D054) << 16) | (rd8(0x0E00D055) << 24);
    hex(ct, 8);
    at(0, 11); puts_("Vscr[D046]:"); hex(rd8(0x0E00D046), 2);
    puts_(" LED[D048]:"); hex(rd8(0x0E00D048) | (rd8(0x0E00D049) << 8), 4);
    at(0, 13); cur_fg = C_HEAD; puts_("ROM CRC32 (0x08000000, 8MB)"); cur_fg = C_FG;
    at(0, 14);
    if (rom_crc_done) hex(rom_crc, 8); else puts_("(press A)");
}

static void reg_line(int y, const char *name, u32 v, int digits)
{
    at(0, y); puts_(name); hex(v, digits);
}
static void draw_regs(void)
{
    header("REGS  A:re-read");
    cur_fg = C_DIM; at(0, 2); puts_("read-only. no writes to PGA."); cur_fg = C_FG;
    reg_line(4, "DF80000 useless : ", rd16(0x0DF80000), 4);
    reg_line(5, "DFA0000 reset   : ", rd16(0x0DFA0000), 4);
    reg_line(6, "E00FFB0 ctrl0   : ", rd8(0x0E00FFB0), 2);
    reg_line(7, "E00FFB1 ctrl1   : ", rd8(0x0E00FFB1), 2);
    reg_line(8, "E00FFB2-3 LED   : ", rd8(0x0E00FFB2) | (rd8(0x0E00FFB3) << 8), 4);
    reg_line(9, "DFC0088 darkest : ", rd16(0x0DFC0088), 4);
    at(0, 11); puts_("E00FF80 boundaries:");
    for (int i = 0; i < 48; i++) {
        if ((i & 7) == 0) at(0, 12 + i / 8);
        hex(rd8(0x0E00FF80 + i), 2);
        cur_x++;
    }
}

static void draw_hex(void)
{
    header(hex_mode ? "HEX FLASH bank0  A:ROM" : "HEX ROM  A:FLASH");
    u32 base = hex_mode ? 0x0E000000 : 0x08000000;
    u32 lim = hex_mode ? 0xFF80 : 0x800000;
    u32 off = hex_off[hex_mode];
    for (int row = 0; row < 16; row++) {
        u32 o = off + row * 8;
        at(0, 3 + row);
        if (o >= lim) break;
        cur_fg = C_DIM; hex(base + o, 7); cur_fg = C_FG; cur_x++;
        char asc[8];
        for (int i = 0; i < 8; i++) {
            u8 b;
            if (hex_mode) b = rd8(base + o + i);
            else { u16 h = rd16(base + ((o + i) & ~1)); b = (i & 1) ? h >> 8 : h & 0xFF; }
            hex(b, 2);
            asc[i] = b;
        }
        cur_x++;
        for (int i = 0; i < 8; i++) putc_at(cur_x++, cur_y, asc[i], C_DIM, C_BG);
    }
}

static void draw_link(void)
{
    header("LINK");
    at(0, 3); puts_("words : "); hex(n_words, 8);
    at(0, 4); puts_("cmds  : "); hex(n_cmds, 8);
    at(0, 5); puts_("errors: "); hex(n_errs, 8);
    at(0, 6); puts_("last  : cmd "); hex(last_cmd, 2); puts_(" st "); hex(last_status, 4);
    at(0, 7); puts_("flash cmd: "); cur_fg = flash_unlocked ? C_NG : C_OK;
    puts_(flash_unlocked ? "UNLOCKED" : "locked"); cur_fg = C_FG;
    at(0, 9); cur_fg = C_DIM; puts_("Pico: GP16 SO GP18 SC GP19 SI"); at(0, 10); puts_("      GP20 SD  (AGB-005 multi)");
}

static void draw(void)
{
    switch (page) {
    case P_INFO: draw_info(); break;
    case P_REGS: draw_regs(); break;
    case P_HEX:  draw_hex(); break;
    case P_LINK: draw_link(); break;
    }
}

static void status_bar(const char *s, u16 c)
{
    line_clear(19);
    at(0, 19); cur_fg = c; puts_(s); cur_fg = C_FG;
}

// ---------------------------------------------------------------- ジョブ（メインループで実行）
static u32 crc_region(u32 a, u32 n, int w)
{
    u32 c = 0xFFFFFFFF;
    if (w == 16) {
        for (u32 i = 0; i < n; i++) {
            u16 v = rd16(a + i * 2);
            c = crc_byte(c, v & 0xFF);
            c = crc_byte(c, v >> 8);
        }
    } else {
        for (u32 i = 0; i < n; i++) c = crc_byte(c, rd8(a + i));
    }
    return ~c;
}

static void run_job(void)
{
    u8 j = job;
    if (!j) return;
    // ジョブの結果は q に入れてから job=0 にする（ISR は job!=0 のあいだ BUSY を返す）
    switch (j) {
    case C_CRC: {
        status_bar("CRC32 calc (link)...", C_HEAD);
        int w = args[4];
        u32 c = crc_region(arg32(0), arg32(2), w);
        REG_IME = 0;
        q_reset(); q_put(ST_OK); q_put(c & 0xFFFF); q_put(c >> 16);
        REG_IME = 1;
        status_bar("CRC32 done", C_OK);
        break;
    }
    case C_BANK:
        REG_IME = 0;
        flash_bank(args[0]);
        q_reset(); q_put(ST_OK); q_put(args[0]);
        REG_IME = 1;
        status_bar(args[0] ? "FLASH bank 1 selected" : "FLASH bank 0 selected", C_NG);
        break;
    case C_FID: {
        REG_IME = 0;
        u16 id = flash_id();
        q_reset(); q_put(ST_OK); q_put(id);
        REG_IME = 1;
        status_bar("FLASH ID read", C_NG);
        break;
    }
    case C_BYE:
        status_bar("Link: BYE (done)", C_OK);
        break;
    }
    job = 0;
}

static void wait_vblank(void)
{
    while (VCOUNT >= 160) ;
    while (VCOUNT < 160) ;
}

int main(void)
{
    WAITCNT = WAITCNT_ER;
    crc_init();
    DISPCNT = 3 | 0x400;     // モード3、BG2
    draw();
    status_bar("Link ready (waiting Pico)", C_DIM);
    link_init();

    u16 prev = 0x3FF;
    u32 last_words = 0;
    for (;;) {
        wait_vblank();
        run_job();
        u16 k = ~KEYINPUT & 0x3FF, dn = k & ~prev;
        prev = k;
        int redraw = 0;
        if (dn & 0x200) { page = (page + 1) % NPAGES; redraw = 1; }                // R
        if (dn & 0x100) { page = (page + NPAGES - 1) % NPAGES; redraw = 1; }       // L
        if (page == P_INFO && (dn & 1)) {
            status_bar("ROM CRC32 calc...", C_HEAD);
            rom_crc = crc_region(0x08000000, 0x400000, 16);
            rom_crc_done = 1;
            redraw = 1;
        }
        if (page == P_REGS && (dn & 1)) redraw = 1;
        if (page == P_HEX) {
            u32 lim = hex_mode ? 0xFF80 : 0x800000;
            u32 *o = &hex_off[hex_mode];
            if (dn & 1) { hex_mode ^= 1; redraw = 1; }
            if (dn & 0x40 && *o >= 8) { *o -= 8; redraw = 1; }                     // 上
            if (dn & 0x80 && *o + 128 < lim) { *o += 8; redraw = 1; }              // 下
            if (dn & 0x20) { *o = *o >= 0x80 ? *o - 0x80 : 0; redraw = 1; }        // 左
            if (dn & 0x10 && *o + 0x100 < lim) { *o += 0x80; redraw = 1; }          // 右
        }
        if (page == P_LINK && n_words != last_words && (n_words & 0x1FF) < 8) redraw = 1;
        if (redraw) {
            draw();
            last_words = n_words;
        }
    }
}
