# エミュレーターでの試験（実機なしで再現する手順）

mGBA はゲームコード `PSAJ` の ROM に e-Reader ハード（PGA レジスタ・FLASH1M・校正データの見本）を付ける
（mgba src/gba/overrides.c）。そこで Explorer を載せた**偽の e-Reader カート**を作り、
libmgba で「Pico 役」を標準入出力からまねて、Mac ツールから通しで動かす。

```sh
# 1) mGBA を静的ライブラリでビルド（Linux 例）
git clone --depth 1 https://github.com/mgba-emu/mgba && cd mgba && mkdir build && cd build
cmake .. -DBUILD_QT=OFF -DBUILD_SDL=OFF -DUSE_FFMPEG=OFF -DUSE_PNG=OFF -DUSE_LIBZIP=OFF -DUSE_SQLITE3=OFF \
  -DUSE_ELF=OFF -DUSE_LUA=OFF -DUSE_EDITLINE=OFF -DUSE_DISCORD_RPC=OFF -DBUILD_GL=OFF -DBUILD_GLES2=OFF \
  -DBUILD_GLES3=OFF -DM_CORE_GB=OFF -DUSE_DEBUGGERS=OFF -DENABLE_SCRIPTING=OFF -DBUILD_STATIC=ON \
  -DBUILD_SHARED=OFF -DSKIP_FRONTEND=ON && make -j8 mgba
# 2) ハーネス（定義は build/CMakeFiles/mgba.dir/flags.make の C_DEFINES をそのまま渡す）
gcc -O1 -o sio_harness sio_harness.c $C_DEFINES -I$M/include -I$M/build/include $M/build/libmgba.a -lm -lpthread -lz -llzma -lfreetype
# 3) 偽カート
arm-none-eabi-as stub.s -o stub.o && arm-none-eabi-objcopy -O binary stub.o stub.bin
HEADER=自分のカートリッジの.gba python3 make_test_cart.py ../gba/ereader_explorer_mb.gba stub.bin cart
# 4) 通し試験
export SIO_HARNESS="./sio_harness cart/fake_ereader.gba cart/fake_ereader.sav"
python3 ../mac/explorer.py all --sim --allow-flash-cmd
```
mGBA の値は実機ではない（FLASH ID 62/13、E00FFC0 ミラー未実装、オープンバスの値など）。
