# e-Reader Explorer 結果 20261202-151622

コマンド: `all --sim --allow-flash-cmd --out /tmp/claude-0/-home-user/98307eb6-d155-513f-988b-3330d647b270/scratchpad/res_all`

※ この表はすべて「実機から読んだ値」（sim のときは mGBA の値）。解釈は docs/研究記録.md。

## explorer
```
{
  "version": "1.0",
  "waitcnt": "5803",
  "flash_cmd_unlocked": false,
  "regions": 10
}
```
## rom_header
```
{
  "title": "CARDE READER",
  "game_code": "PSAJ",
  "maker": "01",
  "unit_code": 0,
  "version": 0,
  "header_checksum": "90 (OK)",
  "entry": "2E 00 00 EA"
}
```
## registers_poweron
```
{
  "DF80000": "0000",
  "DFA0000": "0004",
  "E00FFB0": "00",
  "E00FFB1": "80",
  "E00FFB2-3": "0000",
  "E00FF80-AF": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00",
  "DFC0000-27 scanline": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00",
  "DFC0028-87 brightest": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00",
  "DFC0088 darkest": "0000"
}
```
## calib_D000
```
{
  "id_string": "Card-E Reader 2001",
  "boundaries_8x6": [
    47,
    55,
    58,
    58,
    58,
    56,
    51,
    48,
    48,
    55,
    58,
    57,
    55,
    53,
    51,
    47,
    47,
    52,
    54,
    54,
    55,
    54,
    52,
    49,
    45,
    48,
    50,
    52,
    53,
    53,
    52,
    48,
    42,
    45,
    45,
    47,
    49,
    50,
    49,
    47,
    41,
    42,
    44,
    43,
    44,
    46,
    46,
    45
  ],
  "vscroll_30h": 24,
  "brightness_31h": 45,
  "led_duration_32h": "038F",
  "unused_34h": "0000",
  "signed_36h": -576,
  "unused_38h": "00000077",
  "camera_type_3Ch": 1,
  "checksum": "72CF (OK)"
}
```
## calib_E000_copy
```
{
  "id_string": "Card-E Reader 2001",
  "boundaries_8x6": [
    47,
    55,
    58,
    58,
    58,
    56,
    51,
    48,
    48,
    55,
    58,
    57,
    55,
    53,
    51,
    47,
    47,
    52,
    54,
    54,
    55,
    54,
    52,
    49,
    45,
    48,
    50,
    52,
    53,
    53,
    52,
    48,
    42,
    45,
    45,
    47,
    49,
    50,
    49,
    47,
    41,
    42,
    44,
    43,
    44,
    46,
    46,
    45
  ],
  "vscroll_30h": 24,
  "brightness_31h": 45,
  "led_duration_32h": "038F",
  "unused_34h": "0000",
  "signed_36h": -576,
  "unused_38h": "00000077",
  "camera_type_3Ch": 1,
  "checksum": "72CF (OK)"
}
```
## calib_copy_identical
```
true
```
## mirrors
```
[
  {
    "name": "ROM WS0 0x08000000",
    "addr": "08000000",
    "data": "2E 00 00 EA 24 FF AE 51 69 9A A2 21 3D 84 82 0A 84 E4 09 AD 11 24 8B 98 C0 81 7F 21 A3 52 BE 19"
  },
  {
    "name": "ROM WS1 0x0A000000",
    "addr": "0A000000",
    "data": "2E 00 00 EA 24 FF AE 51 69 9A A2 21 3D 84 82 0A 84 E4 09 AD 11 24 8B 98 C0 81 7F 21 A3 52 BE 19",
    "same_as": "ROM WS0 0x08000000",
    "same": true
  },
  {
    "name": "ROM WS2 0x0C000000",
    "addr": "0C000000",
    "data": "2E 00 00 EA 24 FF AE 51 69 9A A2 21 3D 84 82 0A 84 E4 09 AD 11 24 8B 98 C0 81 7F 21 A3 52 BE 19",
    "same_as": "ROM WS0 0x08000000",
    "same": true
  },
  {
    "name": "ROM 末尾 0x0C7FFFE0",
    "addr": "0C7FFFE0",
    "data": "6E E3 39 45 00 A7 CB 08 92 6A 5D CC 24 2E EF 8F B7 F1 80 53 49 B5 12 17 DB 78 A4 DA 6D 3C 36 9E"
  },
  {
    "name": "open bus 0x0C800000",
    "addr": "0C800000",
    "data": "00 00 01 00 02 00 03 00 04 00 05 00 06 00 07 00"
  },
  {
    "name": "open bus 0x0D000000",
    "addr": "0D000000",
    "data": "00 00 01 00 02 00 03 00 04 00 05 00 06 00 07 00"
  },
  {
    "name": "open bus 0x0DF7FFF0",
    "addr": "0DF7FFF0",
    "data": "F8 FF F9 FF FA FF FB FF FC FF FD FF FE FF FF FF"
  },
  {
    "name": "DF80000",
    "addr": "0DF80000",
    "data": "00 00"
  },
  {
    "name": "DF80002 (ミラー?)",
    "addr": "0DF80002",
    "data": "00 00",
    "same_as": "DF80000",
    "same": true
  },
  {
    "name": "DF9FFFE (ミラー?)",
    "addr": "0DF9FFFE",
    "data": "00 00",
    "same_as": "DF80000",
    "same": true
  },
  {
    "name": "9F80000 WS0窓",
    "addr": "09F80000",
    "data": "00 00",
    "same_as": "DF80000",
    "same": true
  },
  {
    "name": "DFA0000",
    "addr": "0DFA0000",
    "data": "04 00"
  },
  {
    "name": "DFA0002 (ミラー?)",
    "addr": "0DFA0002",
    "data": "04 00",
    "same_as": "DFA0000",
    "same": true
  },
  {
    "name": "DFC0080-8F",
    "addr": "0DFC0080",
    "data": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00"
  },
  {
    "name": "DFC0180-8F (ミラー?)",
    "addr": "0DFC0180",
    "data": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00",
    "same_as": "DFC0080-8F",
    "same": true
  },
  {
    "name": "open bus 0x0DFE0000",
    "addr": "0DFE0000",
    "data": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00"
  },
  {
    "name": "E00FF80-BF",
    "addr": "0E00FF80",
    "data": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 80 00 00 00 00 00 00 00 00 00 00 00 00 00 00"
  },
  {
    "name": "E00FFC0-FF (ミラー?)",
    "addr": "0E00FFC0",
    "data": "00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00",
    "same_as": "E00FF80-BF",
    "same": false
  },
  {
    "name": "FLASH 0x0E000000",
    "addr": "0E000000",
    "data": "00 07 0E 15 1C 23 2A 31 38 3F 46 4D 54 5B 62 69"
  },
  {
    "name": "0x0E010000 (ミラー?)",
    "addr": "0E010000",
    "data": "00 07 0E 15 1C 23 2A 31 38 3F 46 4D 54 5B 62 69",
    "same_as": "FLASH 0x0E000000",
    "same": true
  }
]
```
## flash_bank0
```
{
  "bytes": 65408,
  "crc32": "C285176F",
  "md5": "1a2a2407e674083c33f760798baa1c53"
}
```
## flash_bank1
```
{
  "bytes": 65408,
  "crc32": "0F66AD26",
  "md5": "7ce65f281ba1629b02af7dddf22c04dc"
}
```
## flash_bank0_reread_same
```
true
```
## flash_bank1_differs_from_bank0
```
true
```
