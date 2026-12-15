# e-Reader Hardware Explorer（Phase 1：非破壊・読み取り専用）

カードeリーダー+（AGB-014 / PES-JPN）を挿した GBA に、Pico W からマルチブートで解析プログラムを送り込み、
ROM・FLASH・PGA レジスタ・校正データを**読むだけ**で調べる道具。研究の記録は `docs/研究記録.md`。

```
Mac (mac/explorer.py) ─USB─ Pico W (pico/explorer_pico.py) ─純正ケーブル AGB-005（4人通信）─ GBA + eリーダー+
```

## 状態（2026-12-02）
| 項目 | 状態 |
|---|---|
| GBA プログラム（9KB、許可リスト・CRC 付き） | ✅ ビルド済み、mGBA の e-Reader エミュで動作確認 |
| Pico 中継・Mac ツール | ✅ mGBA ハーネスとの通し試験で確認 |
| 実機（e-Reader+ を挿したまま SELECT+START でマルチブート） | ✅ 2026-12-03 成功（GBA SP）。`info`・`mirrors` も実機で成功 |
| FLASH バンク1・FLASH ID（FLASH にコマンドを出す） | ⚠️ 実装済み・既定で無効（`--allow-flash-cmd`） |

## 使い方
0. `gba/build.sh` で GBA 側のプログラムを作る（arm-none-eabi-gcc が必要）。マルチブートのヘッダ（任天堂ロゴを含む）は同梱していないので、自分のカートリッジから取り出した `.gba` を `HEADER=... gba/build.sh` のように指定する。
1. 配線（青プラグ＝Pico 側。SO=GP16, SC=GP18, SI=GP19, SD=GP20, GND。**赤線 VCC はつながない**）。
   GBA SP は本体の通信端子へ、初代 GBA は e-Reader+ 側面の通信ソケットへ挿す。
2. GBA の電源を切り、e-Reader+ を挿しておく。Pico の USB を抜き差し。
3. `解析する.command` をダブルクリック（中身は `python3 mac/explorer.py info`）。
   ほかのコマンドはターミナルで：
   ```
   python3 mac/explorer.py info         # ROMヘッダ・レジスタ・校正データ（数十秒）
   python3 mac/explorer.py mirrors      # ミラー・オープンバスを少しだけ読む
   python3 mac/explorer.py dump-flash   # FLASH バンク0 を保存（約25秒）
   python3 mac/explorer.py dump-rom     # ROM 8MB（約1時間の見込み。--resume で続き）
   python3 mac/explorer.py read 0x0E00D000 0x100 --width 8
   ```
4. 「SELECT と START を押したまま電源を入れてね」と出たら、押したまま電源オン。Pico が見つけたら離してOK。
5. GBA 画面：L/R でページ（INFO / REGS / HEX / LINK）。INFO で A = ROM 全体の CRC32。
6. 結果は `results/日時_コマンド/`（report.md・result.json・log.txt・バイナリ）。

## 安全の約束
- PGA・カメラ制御レジスタには書かない。FLASH の消去・書き込み命令はプログラムに入っていない。
- 読めるのは GBATEK に載っている範囲だけ。レジスタ・ミラー・オープンバスは 1 回 16 語まで。
- 詳しくは `docs/研究記録.md` 3 章。

## 中身
- `gba/` … Explorer 本体（`src/main.c`）、`build.sh`
- `pico/` … `explorer_pico.py`（中継）、`mb_multi.py`（BIOS 吸い出しと同じもの）
- `mac/explorer.py` … Mac 側（標準ライブラリ＋mpremote）
- `test/` … mGBA で試すためのハーネスと偽カート作成（実機データは含まない）
- `docs/` … 研究記録・プロトコル・実機写真

## このリポジトリに含めていないもの
- 実機から読んだ ROM・FLASH・校正データ（`results/`）と、そのハッシュ値
- 任天堂ロゴを含むヘッダ、ビルド済みの `.gba`

`dump-rom`・`dump-flash` は、**自分が持っている機器を調べるための機能**です。読み出したデータは配布しないでください。

## ライセンス
MIT License。カードeリーダー+・ゲームボーイアドバンスは任天堂の商標です。このリポジトリは任天堂とは関係ありません。
