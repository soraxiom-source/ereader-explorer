#!/bin/bash
# e-Reader Explorer：info を実行（e-Reader+ を挿した GBA、電源は切っておく）
# Pico W のシリアルポートを使うほかのアプリは、先に止めておいてください。
cd "$(dirname "$0")"
python3 mac/explorer.py "${@:-info}"
echo; echo "Enterで閉じます"; read x
