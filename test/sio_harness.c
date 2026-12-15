// libmgba で Explorer を動かし、4人通信モードの「親(Pico)」を標準入出力からまねる試験用ハーネス。
// mGBA は ゲームコード PSAJ のROMに e-Reader ハード(PGA レジスタ・FLASH1M・校正データ)を付ける
// (src/gba/overrides.c)。そこへ Explorer を載せたテスト用カートを読み込ませる。
//   stdin:  T hhhh   … 16bit を1回やりとり → stdout: R hhhh（子が前もって置いていた値）
//           F n      … n フレーム進める     K hhhh … キー(押下=1)   S file … 画面を保存(240x160 RGB565? mColor)
//           Q        … 終了（FLASH を保存）
#include <mgba/flags.h>
#include <mgba/core/core.h>
#include <mgba/core/interface.h>
#include <mgba/internal/gba/gba.h>
#include <mgba/internal/gba/io.h>
#include <mgba-util/vfs.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: sio_harness rom.gba flash.sav\n"); return 2; }
    struct mCore *core = mCoreFind(argv[1]);
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h; core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    mCoreLoadFile(core, argv[1]);
    struct VFile *sav = VFileOpen(argv[2], O_RDWR);
    if (!sav || !core->loadSave(core, sav)) { fprintf(stderr, "save load failed\n"); return 2; }
    core->reset(core);
    struct GBA *gba = core->board;
    char line[256];
    setvbuf(stdout, NULL, _IOLBF, 0);
    while (fgets(line, sizeof line, stdin)) {
        unsigned v; char name[200];
        if (sscanf(line, "T %x", &v) == 1) {
            uint16_t r = gba->memory.io[GBA_REG(SIOMLT_SEND)];
            gba->memory.io[GBA_REG(SIOMULTI0)] = v;
            GBARaiseIRQ(gba, GBA_IRQ_SIO, 0);
            for (int i = 0; i < 3000; i++) core->step(core);
            printf("R %04x\n", r);
        } else if (sscanf(line, "F %u", &v) == 1) {
            for (unsigned i = 0; i < v; i++) core->runFrame(core);
            printf("OK\n");
        } else if (sscanf(line, "K %x", &v) == 1) {
            core->setKeys(core, v);
            printf("OK\n");
        } else if (sscanf(line, "S %199s", name) == 1) {
            FILE *o = fopen(name, "wb"); fwrite(buf, sizeof(mColor), w * h, o); fclose(o);
            printf("OK %u %u %zu\n", w, h, sizeof(mColor));
        } else if (line[0] == 'Q') {
            break;
        }
    }
    core->deinit(core);
    return 0;
}
