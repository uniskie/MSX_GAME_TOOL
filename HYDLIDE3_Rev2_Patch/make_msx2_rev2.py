#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ハイドライド3 MSX2版の前期ROMを、後期ROMに変換するパッチプログラム。

入力ROM(512KB)を読み込み、前期から後期への修正を適用して新しいファイルに書き出す。
既に後期ROMが入力された場合は後期ROMへの変換処理をスキップし、
指定されたオプション (--rev3 など) のみを適用する。入力ファイル自体は書き換えない。

適用する修正内容:
  1. スタッフロール修正
     "The Space Memoris" -> "The Space Memories" ('e' を1バイト挿入)
  2. メッセージ修正およびポインタテーブル補正 (2件)
     - 会話269番(日本語): "予想誤差!３以内。" -> "予想誤差+-３以内。" (+1バイト)
     - システム72番(英語): "Can't throw away ..." -> "Can't throw ..." (-5バイト)
     - これらに伴って文字列の配置がずれる分、メッセージテーブルのポインタを補正する。
     - また、会話269番の+1バイト増加で英語会話テーブルの開始位置がずれるため、
       テーブルを参照している命令のアドレス即値を 59F8H -> 59F9H に補正する。
  3. バンク9のアイテム入手・イベント判定処理の修正
     - 銀製の剣と光の剣を分岐させるため、剣入手処理にフラグ D093H の判定を追加する
       (フラグが立っていれば光の剣、立っていなければ銀製の剣を渡す)。
     - 湖の宮殿メモリバンク(コンピュータ)処理の最初の判定を、隣接処理と同様の
       「マップチップ取得サブルーチンを呼び出して BIT 6 を判定する」形式に置換する
       (暴走バグ修正)。呼び出し先は前期の BD91H であり、バンク15の配置を
       26Hバイト前に詰めた後の配置では BD6BH になる。
     - 挿入により後続コードのアドレスがずれるため、バンク9+10の連続領域内の
       該当する参照アドレスを 14 / 13 加算し、増加分13バイトをバンク10の空き領域で吸収する。
  4. バンク15のキー入力ルーチンを後期ロットのロジックに書き換え、短縮された38バイト(26Hバイト)分だけ
     後続領域全体を前に詰める (ACD5H以降を指す参照アドレスはすべて 26H 減算する)。
  5. バンク13の初期化処理にスタック再設定(LD SP,0F000H)を追加し、末尾の JP 4EAFH を
     CALL 4EAFH + JP 4022H の形式に変更する (+6バイト)
     - スタックリセットにより呼び出し元への戻りアドレスが失われるため、元の処理先を
       CALL で実行させた上で確実に 4022H へ遷移させる。
     - 挿入により後続がずれるため、バンク13内の該当する参照アドレスを 6 加算する。
  6. ウェイトループのカウンタ値変更 (6箇所)
     - 3000H->0C00H (2箇所)、0800H->0200H (2箇所)、0200H->0400H (1箇所)、
       ループ回数 4回->8回 (1箇所)

バンク14(イベントテーブル)について:
  バンク14の差分は、バンク14自体のロジック変更ではない。
  バンク13末尾にあるディスパッチテーブル(33エントリ、各4バイト)の終端部は
  バンク14の先頭にかかっている。バンク13へ6バイト挿入すると、バンク14側へ
  はみ出す部分が6バイト増えるため、バンク14の中身全体が6バイト後ろへずれる。
  ディスパッチテーブルの1エントリは2つのアドレス(計4バイト)で構成され、
  最初のアドレスは「件数とキー配列の先頭」を、次のアドレスは「ジャンプテーブルの先頭」を指す。
  ジャンプテーブルには、キー配列と同じ順序でハンドラ(処理)のアドレスが件数分並んでいる。
  このプログラムでは、バンク13とバンク14を1つの連続領域として扱って挿入し、
  入り切らない末尾の6バイトを切り捨てる(バンク14の末尾は 00H の空き領域)。
  あわせて、ディスパッチテーブルのエントリアドレス(バンク14を指すアドレス)と、
  ジャンプテーブルのアドレスのうちバンク13の挿入でずれる範囲を指すものを 6 加算する。
  ディスパッチテーブルの位置とエントリが指す先のアドレスは、ディスパッチテーブルを
  参照する命令のコードからテーブルをたどって求める。
  バンク14のイベントレコードより後ろ(0204H以降)はコード領域となっており、
  その中にある参照アドレスも補正する(バンク14自身を指すアドレスは 6 加算、
  バンク15のACD5H以降を指すアドレスは 26H 減算)。

アドレス補正の方針について:
  配置がずれる範囲に一致する2バイト値を無差別に書き換えることはしない。命令のオペランドや
  ディスパッチテーブルとして参照されている箇所のみを対象とする。
  - バンク9+10・バンク14コード領域・バンク15: 対象箇所のオフセット一覧を使用する。
  - バンク13: 直前のバイトが「16bit値をオペランドに取るZ80命令」のオペコードである
              箇所のみを対象とする。

画面切り替えの変更について:
  後期ロットへの変換とは別に、ディザフェードの変更とエリア移動時の
  疑似スクロール表示を有効にするオプションがある。既定ではどちらも
  変更しない (出力は後期ROMと一致する)。
  --fade-line を指定すると、MSX1版と同じ8ライン単位のラインフェードへ
  置き換える (オフセット0〜7の8ループ、各ループごとに経過フレーム待ち)。
  --fade-line-wait N (1〜8、既定 4) で1ステップあたりの目標フレーム数を
  指定できる (単独指定時は --fade-line を有効にし、--rev3 併用時は上書き)。
  --fade-cut を指定すると、ディザフェードを省略し、フェードアウトは
  一括塗りつぶし、フェードインは通常の一括転送へ置き換える。
  --scroll (および --scroll5) を指定すると、エリア移動時に暗転せず
  5段階 (横64・縦32ピクセル) の疑似スクロール表示になる。
  --scroll3 / --scroll4 / --scroll10 / --scroll20 ではそれぞれ
  3段階 (横112・112・96 / 縦56・56・48)、4段階 (横80・縦40)、
  10段階 (横32・縦16)、20段階 (横16・縦8) となる。
  各段階では段階数ごとの固定フレームウェイト (3/4/5段階=5、
  10段階=4、20段階=3フレーム) で垂直帰線待ちを入れる。
  --fast-scroll を追加指定すると、スクロール中のみ VDP R#8 で
  スプライト描画を一時OFFにして標準VDP速度での転送を高速化する
  (単独指定時は既定の5段階スクロールを有効にする)。
  --bulk-scroll (既定) は左右スクロールも一括HMMM、--h-strip は左右のみ
  短冊分割HMMMにする (いずれも単独指定時は既定の5段階スクロールを有効にし、
  同時指定は不可)。
  --rev3 は --fade-line / --fix-window-bug / --scroll をまとめて有効にする
  (他の --scroll* オプションを併用するとスクロール段階数を上書きする)。
  フェードと疑似スクロールは独立に指定でき、後期ロット変換後の配置に対して適用する。

任意のバグ修正について:
  --fix-window-bug を指定すると、後期ロットへの変換とは別に、前期・後期の
  両ロットにあるバグを1件修正する。既定では適用しない。
  - 足元で品物を見つけたときに所持品がいっぱいだと表示されるウィンドウが
    画面左端にはみ出して表示が乱れるバグ。ウィンドウ描画ルーチンへ渡す
    左位置の指定 (バンク9、4446H の LD BC,055EH) を LD BC,045EH に変えて
    ウィンドウの左位置を 5 から 4 にし (幅は変えない)、あわせて内側の
    メッセージ表示位置 (4452H の LD BC,0C0AH、4461H の LD BC,0C0BH) を
    それぞれ LD BC,0A0AH、LD BC,0A0BH に変えて横位置を 0CH から 0AH にする。
    変更はこの計3バイトのみで、適用すると出力は後期ROMとこの3バイトだけ異なる。

使い方:
  python3 make_msx2_rev2.py 前期.ROM [出力.ROM]
  python3 make_msx2_rev2.py 前期.ROM 出力.ROM --fade-line
  python3 make_msx2_rev2.py 前期.ROM 出力.ROM --fade-cut
  python3 make_msx2_rev2.py 前期.ROM 出力.ROM --verify 後期.ROM
  python3 make_msx2_rev2.py 前期.ROM 出力.ROM --fix-window-bug
  python3 make_msx2_rev2.py 前期.ROM 出力.ROM --rev3
  python3 make_msx2_rev2.py --help
"""

import struct
import sys

ROM_SIZE = 512 * 1024
BANK = 0x2000


def u16(d, o):
    return d[o] | (d[o + 1] << 8)


def w16(d, o, v):
    d[o] = v & 0xFF
    d[o + 1] = (v >> 8) & 0xFF


def find_all(d, pat, lo=0, hi=None):
    if hi is None:
        hi = len(d)
    hits = []
    i = d.find(pat, lo, hi)
    while i >= 0:
        hits.append(i)
        i = d.find(pat, i + 1, hi)
    return hits


def find_one(d, pat, lo=0, hi=None, what="パターン"):
    hits = find_all(d, pat, lo, hi)
    if len(hits) != 1:
        raise SystemExit(
            f"エラー: {what} が {len(hits)} 件検出されました (1件である必要があります): "
            + ", ".join(hex(h) for h in hits)
        )
    return hits[0]


# ================================================================
# バンク9+10の連続領域で、配置がずれる範囲を指す参照アドレスのオフセット一覧
# (バンク9先頭からのオフセット)
# ================================================================
T3_PLUS14 = [0x198, 0x19a, 0x19c, 0x19e, 0x1a0, 0x1a2, 0x1a4, 0x1a9, 0x1ab,
             0x1b0, 0x1b2, 0x1b9, 0x1bb, 0x1bd, 0x1bf, 0x1c4, 0x1c6, 0x1ca,
             0x1cf]
T3_PLUS13 = [0x40, 0x42, 0x44, 0x46, 0x1d1, 0x1d5, 0x1d9, 0x1dd, 0x99c,
             0xa0f, 0xa38, 0xa4d, 0xa69, 0xb20, 0xb45, 0xb55, 0xb73, 0xba8,
             0xbaa, 0xbac, 0xbae, 0xbb0, 0xbb2, 0xbb4, 0xbb6, 0xbb8, 0xbba,
             0xbbc, 0xbbe, 0xbd5, 0xbf4, 0xc8b, 0xe1b, 0xf2e, 0xf96, 0xf9d,
             0xff5, 0x102d, 0x1047, 0x1100, 0x1114, 0x114e, 0x115c, 0x115e,
             0x1160, 0x1162, 0x1164, 0x1166, 0x1168, 0x116a, 0x116c, 0x116e,
             0x1170, 0x1172, 0x1174, 0x1176, 0x1178, 0x117a, 0x117c, 0x117e,
             0x1180, 0x1182, 0x1184, 0x1186, 0x1188, 0x118a, 0x118c, 0x118e,
             0x1190, 0x1192, 0x1194, 0x1196, 0x1198, 0x119a, 0x119c, 0x119e,
             0x11a0, 0x11a2, 0x11a4, 0x11a6, 0x11a8, 0x11aa, 0x11ac, 0x11ae,
             0x11b0, 0x11b2, 0x11b4, 0x11b6, 0x11b8, 0x11ba, 0x11bc, 0x11be,
             0x11c0, 0x11c2, 0x11c4, 0x11c6, 0x11c8, 0x11ca, 0x11cc, 0x11ce,
             0x11d0, 0x11d2, 0x11d4, 0x11d6, 0x11d8, 0x11da, 0x11dc, 0x11de,
             0x11e0, 0x11e2, 0x11e4, 0x11e8, 0x11ec, 0x11fc, 0x1204, 0x1229,
             0x1231, 0x1238, 0x123b, 0x129f, 0x130a, 0x1386, 0x13bf, 0x13f9,
             0x1404, 0x1407, 0x140a, 0x141e, 0x1463, 0x1468, 0x146d, 0x1472,
             0x1478, 0x14ce, 0x14d2, 0x14e2, 0x14ea, 0x1518, 0x1520, 0x1524,
             0x1528, 0x1538, 0x1540, 0x1547, 0x1575, 0x157d, 0x1581, 0x1585,
             0x1595, 0x159d, 0x15a4, 0x15d2, 0x15da, 0x15de, 0x15e2, 0x15e7,
             0x15f2, 0x1604, 0x162d, 0x1631, 0x1634, 0x1637, 0x1647, 0x164b,
             0x1650, 0x1653, 0x1683, 0x1687, 0x168c, 0x168f, 0x1693, 0x1697,
             0x169c, 0x169f, 0x16a3, 0x16a7, 0x16ba, 0x16cd, 0x16d1, 0x16de,
             0x16e5, 0x16e9, 0x16ed, 0x1700, 0x1704, 0x1708, 0x170b, 0x170e,
             0x173f, 0x1743, 0x1750, 0x1753, 0x175a, 0x175d, 0x1761, 0x1765,
             0x1775, 0x1778, 0x1787, 0x178a, 0x1791, 0x179d, 0x17a1, 0x17a5,
             0x17be, 0x17c3, 0x17da, 0x1804, 0x180d, 0x1866, 0x189a, 0x189e,
             0x18c2, 0x18c6, 0x18ca, 0x18e9, 0x18ed, 0x18f1, 0x18f6, 0x1903,
             0x1924, 0x1945, 0x1964, 0x1968, 0x196c, 0x1974, 0x1977, 0x1994,
             0x1998, 0x199c, 0x199f, 0x19a7, 0x19b4, 0x19ea, 0x1a00, 0x1a05,
             0x1a0c, 0x1a14, 0x1a18, 0x1a1c, 0x1a24, 0x1a2c, 0x1a3b, 0x1a5a,
             0x1a5e, 0x1a62, 0x1aab, 0x1aaf, 0x1ab3, 0x1ab9, 0x1abd, 0x1ac1,
             0x1ac7, 0x1acb, 0x1acf, 0x1ae9, 0x1aed, 0x1af1, 0x1af7, 0x1afb,
             0x1aff,
             0x1b05, 0x1b09, 0x1b0d, 0x1b13, 0x1b17, 0x1b1b, 0x1b3a, 0x1b3e,
             0x1b42, 0x1b71, 0x1b75, 0x1b7c, 0x1b84, 0x1b92, 0x1ba3, 0x1ba7,
             0x1bb7, 0x1bc7, 0x1bcb, 0x1bcf, 0x1bd6, 0x1bde, 0x1be1, 0x1bec,
             0x1bef, 0x1c11, 0x1c15, 0x1c1c, 0x1c24, 0x1c32, 0x1c3a, 0x1c6b,
             0x1c6f, 0x1c73, 0x1c7b, 0x1c83, 0x1c99, 0x1c9d, 0x1ca5, 0x1cf2,
             0x1cf6, 0x1cfa, 0x1d10, 0x1d18, 0x1d3f, 0x1d47, 0x1d4b, 0x1d4f,
             0x1d81, 0x1d88, 0x1da7, 0x1dab, 0x1daf, 0x1dfe, 0x1e01, 0x1e04,
             0x1e23, 0x1e26, 0x1ea6, 0x1f27, 0x1f35, 0x1f61, 0x2169, 0x2173,
             0x217e, 0x2180, 0x2182, 0x2185, 0x21e3, 0x2248, 0x2250, 0x2258,
             0x225d, 0x2277, 0x227f, 0x2284, 0x22a0, 0x22ab, 0x22bc, 0x22db,
             0x2317]

# バンク15のキー入力処理より後ろ(ACD5H以降)を指す参照アドレスを 26H 減算する箇所の一覧
# (各領域先頭からのオフセット: T4B_STREAM=バンク9+10連続領域、T4B_BANK11/13/15=各バンク)
T4B_STREAM = [0x6, 0x14, 0x279, 0x2dd, 0x308, 0x396, 0x39e, 0x4b8, 0x4d1,
              0x4ed, 0x517, 0x578, 0x57d, 0x5a3, 0x5a8, 0x5e3, 0x5f7, 0x5fc,
              0x622, 0x627, 0x64a, 0x666, 0x6e3, 0x714, 0x725, 0x72f, 0x777,
              0x80b, 0x842, 0x847, 0x8dc, 0x932, 0x9c8, 0x9eb, 0xa12, 0xa26,
              0xa6f, 0xa97, 0xa9f, 0xad0, 0xad9, 0xaf7, 0xafa, 0xb69, 0xb6e,
              0x10a0, 0x10f9, 0x1201, 0x122e, 0x1286, 0x1368, 0x1376, 0x13b6,
              0x13b9, 0x13fe, 0x1401, 0x140f, 0x1412, 0x1415, 0x1418, 0x141b,
              0x14e7, 0x151d, 0x153d, 0x157a, 0x159a, 0x15d7, 0x15ef, 0x1601,
              0x160a, 0x1620, 0x1640, 0x1643, 0x165f, 0x1676, 0x16ac, 0x16c2,
              0x16fd, 0x1717, 0x1728, 0x173b, 0x17c6, 0x1815, 0x18a5, 0x18b1,
              0x1942, 0x1a09, 0x1a11, 0x1a34, 0x1ae3, 0x1b54, 0x1b6a, 0x1b8c,
              0x1b9c, 0x1bc4, 0x1bf4, 0x1bfe, 0x1c08, 0x1c2c, 0x1c3f, 0x1c8d,
              0x1cea, 0x1d15, 0x1d44, 0x1d71, 0x1dc4, 0x1de1, 0x1de8, 0x1eba,
              0x1ec3, 0x1ecf, 0x1f7b, 0x1f96, 0x216c, 0x21e6, 0x21ee, 0x2229,
              0x223b, 0x2253, 0x228d, 0x22fe, 0x2344, 0x2347, 0x234a, 0x234d,
              0x2350, 0x2355, 0x238d, 0x2441, 0x244a, 0x2461, 0x24a7, 0x24b0,
              0x24e2, 0x2510, 0x253c, 0x2541, 0x254e, 0x265b, 0x265e, 0x2661,
              0x2664, 0x2667, 0x266c, 0x26a4, 0x28c8, 0x28e3, 0x2b29, 0x2b4a,
              0x2b55, 0x2b5f, 0x2b73, 0x2b7e, 0x2b8f, 0x2b9a, 0x2ba5, 0x2bd2,
              0x2be4, 0x2bef, 0x2c3e, 0x2c46, 0x2d02, 0x2d7c, 0x2e55, 0x2f37,
              0x2f45, 0x2fd5, 0x2fed, 0x300a, 0x3071, 0x307b, 0x3083, 0x30ce,
              0x30df, 0x310b, 0x3126, 0x3141, 0x319d, 0x31a3, 0x31b5, 0x31c0,
              0x31cd, 0x31d0, 0x31d3, 0x31d6, 0x31d9, 0x3205, 0x3227, 0x3241,
              0x324c, 0x3266, 0x327e, 0x3298, 0x32a1, 0x32cf, 0x33b8, 0x33f9,
              0x342d, 0x3435, 0x344b, 0x348c, 0x3492, 0x34b0, 0x34d4, 0x34e0,
              0x34e9, 0x34f5, 0x3535, 0x3538, 0x3778, 0x37ab, 0x38d7, 0x3925,
              0x397c, 0x3a1e, 0x3a24, 0x3a2c, 0x3a33, 0x3a41, 0x3a93, 0x3aa1,
              0x3ad1, 0x3ae5, 0x3ae8, 0x3aeb, 0x3aee, 0x3b57, 0x3b67, 0x3b82,
              0x3b8e, 0x3b94, 0x3bb1, 0x3c21, 0x3c4b, 0x3c4e, 0x3c6f, 0x3c7f,
              0x3c8e, 0x3ca2, 0x3cb2, 0x3ccb, 0x3cf1, 0x3d09, 0x3d1e, 0x3d63,
              0x3d7b, 0x3d85, 0x3d8e, 0x3d97, 0x3da5, 0x3e31, 0x3e49, 0x3e7c,
              0x3e82, 0x3eb5]
T4B_BANK11 = [0x38, 0x5b, 0xb0, 0xba, 0xc1, 0xc8, 0xd3, 0xdb, 0xe9, 0xec,
              0x103, 0x118, 0x11e, 0x121, 0x134, 0x1b7, 0x213, 0x238, 0x243,
              0x248, 0x24e, 0x262, 0x269, 0x26c, 0x273, 0x27a, 0x293, 0x296,
              0x2a6, 0x2bc, 0x309, 0x313, 0x316, 0x329, 0x33c, 0x351, 0x366,
              0x36a, 0x435, 0x456, 0x46e, 0x491, 0x4c7, 0x4f7, 0x54d, 0x587,
              0x5bb, 0x5ca, 0x5fb, 0x625, 0x668, 0x6c1, 0x70d, 0x757, 0x760,
              0x78c, 0x7a5, 0x7be, 0x7d0, 0x7d8, 0x7e0, 0x7e3, 0x80b, 0x810,
              0x81c, 0x8f8, 0x8fd, 0x923, 0x93b, 0x953, 0x97b, 0x986, 0x9e3,
              0x9f8, 0xa0c, 0xa1f, 0xa33, 0xa50, 0xa7e, 0xade, 0xb73, 0xb98,
              0xba6, 0xbc5, 0xbd8, 0xbf5, 0xc1a, 0xc43, 0xc80, 0xc94, 0xc99,
              0xcb5, 0xcca, 0xcde, 0xcf3, 0xd09, 0xd22, 0xd5b, 0xd94, 0xda5,
              0xdc9, 0xddc, 0xdec, 0xdf6, 0xe06, 0xe68, 0xecc, 0xee1, 0xf0f,
              0xf50, 0xf57, 0xf63, 0xf7d, 0xf9b, 0xfb4, 0xfbe, 0xfc3, 0xfcf,
              0xff9, 0x1007, 0x1013, 0x1018, 0x102c, 0x103b, 0x1050, 0x1068,
              0x108f, 0x109c, 0x10bb, 0x10ca, 0x10ef, 0x10fb, 0x112a, 0x1165,
              0x118a, 0x1196, 0x11b0, 0x11c1, 0x11c8, 0x11d8, 0x11f3, 0x120e,
              0x1215, 0x122f, 0x1248, 0x1263, 0x126a, 0x1284, 0x129a, 0x12b4]
T4B_BANK13 = [0x12, 0x17, 0x3c, 0x50, 0x5c, 0x5f, 0x66, 0x6d, 0x106, 0x17f,
              0x1a0, 0x1b8, 0x1db, 0x274, 0x279, 0x281, 0x2b0, 0x2e3, 0x2e9,
              0x308, 0x315, 0x320, 0x32b, 0x341, 0x34c, 0x374, 0x381, 0x394,
              0x400, 0x46e, 0x4a8, 0x4dc, 0x4eb, 0x52b, 0x53f, 0x55b, 0x59e,
              0x604, 0x614, 0x680, 0x6ea, 0x6f3, 0x71f, 0x738, 0x742, 0x75a,
              0x76c, 0x774, 0x77c, 0x77f, 0x7b8, 0x7bd, 0x7c9, 0x8a5, 0x8aa,
              0x8b1, 0x93f, 0x97b, 0x980, 0x983, 0x989, 0x991, 0x99a, 0x9af,
              0x9ca, 0xa05, 0xa34, 0xa4d, 0xa56, 0xa59, 0xa65, 0xaf3, 0xb08,
              0xb1c, 0xc52, 0xc71, 0xc85, 0xd81, 0xd88, 0xe7a, 0xe85, 0xee1,
              0xf00, 0xf0c, 0x100a, 0x1014, 0x107a, 0x1085, 0x10c5, 0x10ca,
              0x10da, 0x1107, 0x112d, 0x113b, 0x1161, 0x117e, 0x1189, 0x119b,
              0x11a9, 0x11b9, 0x11c4, 0x11de, 0x11fe, 0x1209, 0x1223, 0x1226,
              0x12d5, 0x12f2, 0x132b, 0x1342, 0x1363, 0x136b, 0x138f, 0x139a,
              0x13a8, 0x13d5, 0x1415, 0x1421, 0x1449, 0x1461, 0x148f, 0x14c9,
              0x14e2, 0x14ef, 0x1502, 0x150b, 0x1527, 0x152f, 0x1535, 0x153e,
              0x1593, 0x15a2, 0x161a, 0x169f, 0x16c3, 0x16c7, 0x16e5, 0x16fa,
              0x1703, 0x1735, 0x1752, 0x175a, 0x1768, 0x1781, 0x178a, 0x179b,
              0x17af, 0x1870, 0x1898, 0x18ad, 0x18b0, 0x18c0, 0x18c3, 0x18de,
              0x18ea, 0x18ed, 0x18f6, 0x1998, 0x19e8, 0x1ab6, 0x1b94, 0x1bbb,
              0x1bc3, 0x1bd7, 0x1bfb, 0x1c17, 0x1c1f, 0x1c28, 0x1c2e, 0x1d0d,
              0x1d18, 0x1d32, 0x1d4b, 0x1d6b, 0x1d87, 0x1dc9, 0x1dcc, 0x1ddc,
              0x1de2, 0x1e35, 0x1e45, 0x1e58, 0x1e5f, 0x1f68]
T4B_BANK15 = [0x686, 0x74c, 0xb1c, 0xd1d, 0xd2a, 0xd6d, 0xdfa, 0xe08, 0xe0f,
              0xe13, 0xe2a, 0xe2e, 0xe32, 0xe36, 0xe59, 0xe61, 0xe64, 0xe6c,
              0xe6f, 0xe72, 0xec4, 0xecf, 0xed2, 0xf56, 0xf5b, 0xf61, 0xf64,
              0xf71, 0xffe, 0x100b, 0x1032, 0x1077, 0x10d8, 0x1144, 0x1184,
              0x118a, 0x11a4, 0x11ae, 0x11b4, 0x11ce, 0x1211, 0x124f, 0x126f,
              0x137c, 0x1399, 0x1423, 0x1426, 0x142b, 0x1434, 0x143a, 0x1447,
              0x1463, 0x148b, 0x1492, 0x14e1, 0x1503, 0x150a, 0x1512, 0x152e,
              0x156f, 0x1591, 0x15a6, 0x15c0, 0x15c3, 0x15e5, 0x162b, 0x162f,
              0x1633, 0x1636, 0x163b, 0x163e, 0x1673, 0x1676, 0x167a, 0x1681,
              0x1687, 0x168a, 0x16d5, 0x171f, 0x173e, 0x175a, 0x1780, 0x1796,
              0x1799, 0x17a1, 0x17a5, 0x17a8, 0x17b7, 0x17d5, 0x17db, 0x17e3,
              0x17e7, 0x17ea, 0x17fa, 0x17fe, 0x1801, 0x1804, 0x1809, 0x197b,
              0x1983, 0x1986, 0x198f, 0x199a, 0x19a5, 0x19b1, 0x19dd, 0x1a95,
              0x1aa4, 0x1aac, 0x1ac8, 0x1ad1, 0x1ada, 0x1ae3, 0x1aec, 0x1af5,
              0x1afe, 0x1b07, 0x1b49, 0x1b92, 0x1b95, 0x1bd9, 0x1c49, 0x1c4e,
              0x1c54, 0x1c57, 0x1c60, 0x1c63, 0x1c85, 0x1cf2, 0x1d08, 0x1d0f,
              0x1d28, 0x1d5c, 0x1d62, 0x1d6a, 0x1d96, 0x1dad, 0x1dbd, 0x1dc4,
              0x1dd5, 0x1df2, 0x1e01, 0x1e0c, 0x1e24, 0x1e2f, 0x1e3e, 0x1ec1,
              0x1ee7, 0x1eea, 0x1f50, 0x1f6e]


# ================================================================
# アドレス補正 (コード挿入前に、元のアドレス配置のまま実行する)
# ================================================================
def adjust_stream_values(rom):
    """バンク9+10の連続領域で、配置がずれる範囲を指す参照アドレスに 14 / 13 を加算する。"""
    S = 9 * BANK
    st = rom[S:11 * BANK]
    for off in T3_PLUS14:
        v = u16(st, off)
        assert 0x48F0 <= v < 0x49EB, (
            f"バンク9+10 オフセット {hex(off)} の参照アドレス {v:04X}H が想定範囲外です"
        )
        w16(st, off, v + 14)
    for off in T3_PLUS13:
        v = u16(st, off)
        assert 0x49EB <= v < 0x63AD, (
            f"バンク9+10 オフセット {hex(off)} の参照アドレス {v:04X}H が想定範囲外です"
        )
        w16(st, off, v + 13)
    rom[S:11 * BANK] = st
    print(f"\n  [アドレス補正: バンク9+10]\n"
          f"    剣・メモリバンク処理の変更による配置ずれに伴い、参照アドレス {len(T3_PLUS14) + len(T3_PLUS13)} 件を補正:\n"
          f"      - 14 加算: {len(T3_PLUS14)} 件\n"
          f"      - 13 加算: {len(T3_PLUS13)} 件")


def adjust_bank15_refs(rom):
    """バンク15のキー入力処理より後ろ(ACD5H以降)を指す参照アドレスから 26H を減算する。"""
    targets = [(9 * BANK, T4B_STREAM), (11 * BANK, T4B_BANK11),
               (13 * BANK, T4B_BANK13), (15 * BANK, T4B_BANK15)]
    n = 0
    for base, offs in targets:
        for off in offs:
            v = u16(rom, base + off)
            assert 0xACD5 <= v < 0xC000, (
                f"ROM {hex(base + off)} の参照アドレス {v:04X}H が想定範囲外です"
            )
            w16(rom, base + off, v - 0x26)
            n += 1
    print(f"\n  [アドレス補正: バンク15 (ACD5H以降) への参照]\n"
          f"    - キー入力処理の短縮(26Hバイト減)による配置ずれに伴い、各領域からの参照アドレス {n} 件を 26H 減算")


# バンク13のコード内にある、バンク14(6000H〜7FFFHにマップされる)を指す
# 参照アドレスのオフセット一覧。バンク14全体が6バイト後ろへずれるため、
# これらに 6 を加算する。ディスパッチテーブル内のアドレス(オフセット 0x1F81以降)は
# テーブルをたどって動的に補正するため、ここには含めない。
T_B14_IN_BANK13 = [0x1d, 0x2d, 0x36, 0x98, 0x9f, 0x176, 0x2a9, 0x2e6,
                   0x397, 0x3c0, 0x61a, 0x63c, 0x649, 0x67b, 0x6dc, 0x936,
                   0x986, 0x9a3, 0xc66, 0xd54, 0xef4, 0xefb, 0xf86, 0xfc5,
                   0xfcd, 0xfd5, 0xfdf, 0xfe7, 0xfef, 0xff7, 0x1020, 0x10cd,
                   0x10dd, 0x1198, 0x11e1, 0x1201, 0x121e, 0x12d8, 0x1326, 0x1351,
                   0x1396, 0x1467, 0x146a, 0x1495, 0x14ea, 0x152a, 0x1652, 0x167b,
                   0x1706, 0x1760, 0x1784, 0x18b8, 0x18f0, 0x1b65, 0x1bb2, 0x1bda,
                   0x1c0e, 0x1d1b, 0x1d80, 0x1dc1, 0x1de5, 0x1e62, 0x1f70]


def adjust_bank14_refs_in_bank13(rom):
    """バンク13コード内からバンク14を指す参照アドレスに 6 を加算する。"""
    base = 13 * BANK
    for off in T_B14_IN_BANK13:
        v = u16(rom, base + off)
        assert 0x6000 <= v < 0x8000, (
            f"バンク13 オフセット {hex(off)} の参照アドレス {v:04X}H が想定範囲外です"
        )
        w16(rom, base + off, v + 6)
    print(f"\n  [アドレス補正: バンク13 -> バンク14]\n"
          f"    - バンク14全体の+6バイトずれに伴い、バンク13コード内の参照アドレス {len(T_B14_IN_BANK13)} 件を 6 加算")


# 16bit即値/絶対アドレスをオペランドに取るZ80命令のオペコード
NN_OPS = {0xCD, 0xC3, 0x01, 0x11, 0x21, 0x31, 0x22, 0x32, 0x3A, 0x2A,
          0xC2, 0xCA, 0xD2, 0xDA, 0xE2, 0xEA, 0xF2, 0xFA,
          0xC4, 0xCC, 0xD4, 0xDC, 0xE4, 0xEC, 0xF4, 0xFC}
NN_OPS2 = {0x4B, 0x5B, 0x43, 0x53, 0x21, 0x22, 0x2A}  # ED/DD/FD プリフィクス後続バイト


def adjust_bank13_values(rom, threshold):
    """バンク13: Z80命令のオペランドとして使われている参照アドレスにのみ 6 を加算する。
    対象は元のバイト列から先にすべて抽出し、その後でまとめて書き換える
    (書き換えながら走査すると、書き換えたバイトが次の値の一部として誤検出され、
    対象外の箇所まで拾ってしまうため)。"""
    base = 13 * BANK
    b = rom[base:base + BANK]
    targets = []
    for i in range(BANK - 1):
        v = u16(b, i)
        if not (threshold <= v < 0x6000):
            continue
        operand = (i >= 1 and b[i - 1] in NN_OPS) or \
                  (i >= 2 and b[i - 2] in (0xED, 0xDD, 0xFD)
                   and b[i - 1] in NN_OPS2)
        if operand:
            targets.append((i, v + 6))
    b = bytearray(b)
    for i, nv in targets:
        w16(b, i, nv)
    rom[base:base + BANK] = b
    print(f"\n  [アドレス補正: バンク13内]\n"
          f"    - 初期化処理への+6バイト挿入による配置ずれに伴い、16bitオペランドの参照アドレス {len(targets)} 件を 6 加算")
    return len(targets)


# ================================================================
# 1. スタッフロール修正
# ================================================================
def patch_credits(rom, bank_no):
    base = bank_no * BANK
    b = bytearray(rom[base:base + BANK])
    pat = b"The Space Memori"
    i = find_one(b, pat, what="スタッフロール文字列")
    ins = i + len(pat)
    assert b[ins:ins + 1] == b"s", "'s' の位置が想定と一致しません"
    assert b[-1] == 0, "バンク末尾が 00H でないため、1バイト挿入できません"
    nb = (bytes(b[:ins]) + b"e" + bytes(b[ins:]))[:BANK]
    rom[base:base + BANK] = nb
    print(f"\n  [スタッフロール (バンク{bank_no})]\n"
          f"    - ROM {hex(base + ins)} に 'e' を挿入しスペルを修正 (\"Memoris\" -> \"Memories\")")


# ================================================================
# 2. メッセージ修正およびポインタテーブル補正
# ================================================================
def patch_messages_conv(rom):
    S, E = 0x4C000, 0x50000
    st = bytearray(rom[S:E])
    old = bytes.fromhex(
        "05" + "20" * 20 + "ffc3ff0dfe7afe8f" + "21" + "fff3fe06ff5ea1a3")
    new = bytes.fromhex(
        "05" + "20" * 20 + "ffc3ff0dfe7afe8f" + "2b2d" + "fff3fe06ff5ea1a3")
    i = find_one(st, old, what="会話メッセージ269番(日本語)")
    saddr = 0x4000 + i
    st = st[:i] + new + st[i + len(old):]
    assert st[-1] == 0, "会話メッセージ領域の末尾が 00H でないため、1バイト挿入できません"
    st = st[:E - S]
    for k in range(320):
        v = u16(st, 2 * k)
        if v > saddr:
            struct.pack_into("<H", st, 2 * k, v + 1)
    en_off = 0x19F8 + 1
    for k in range(320):
        v = u16(st, en_off + 2 * k)
        if v > saddr:
            struct.pack_into("<H", st, en_off + 2 * k, v + 1)
    rom[S:E] = st
    print("\n  [会話メッセージ269番 (日本語)]\n"
          "    - \"予想誤差!３以内。\" -> \"予想誤差+-３以内。\" (+1バイト)\n"
          "    - 1バイト増加に伴いメッセージテーブルのポインタを補正")


def patch_messages_sys(rom):
    S, E = 0x50000, 0x54000
    st = bytearray(rom[S:E])
    en_off = 0xF1D
    v72 = u16(st, en_off + 2 * 72)
    soff = v72 - 0x4000
    old = b"Can't throw away for be too good"
    new = b"Can't throw for be too good"
    assert bytes(st[soff:soff + len(old)]) == old, "システムメッセージ72番(英語)が想定と一致しません"
    assert st[soff + len(old)] == 0
    END = 0x2215
    st = (st[:soff] + new + st[soff + len(old):END]
          + b"\x00" * 5 + st[END:])
    assert len(st) == E - S
    for k in range(328):
        v = u16(st, en_off + 2 * k)
        if v > v72:
            struct.pack_into("<H", st, en_off + 2 * k, v - 5)
    rom[S:E] = st
    print("\n  [システムメッセージ72番 (英語)]\n"
          "    - \"Can't throw away ...\" -> \"Can't throw ...\" (-5バイト)\n"
          "    - 5バイト削減に伴い英語メッセージテーブルのポインタを補正")


def patch_message_table_ref(rom):
    pat = bytes.fromhex("11f8593a01d0fe02")   # LD DE,59F8H; LD A,(D001H); CP 2
    i = find_one(rom, pat, 15 * BANK, 16 * BANK, "英語会話メッセージテーブル参照命令")
    rom[i + 1] = 0xF9
    print(f"\n  [英語会話メッセージテーブル参照]\n"
          f"    - 会話269番の+1バイト増加による開始位置ずれに伴い、ROM {hex(i)} のアドレス即値を 59F8H -> 59F9H に補正")


# ================================================================
# 6. ウェイトループのカウンタ値変更
# ================================================================
def patch_wait_counters(rom, wait_call):
    pat = bytes.fromhex("2100082b7cb5280f")   # LD HL,0800H; DEC HL; ...; JR Z
    hits = find_all(rom, pat)
    assert len(hits) == 2, f"0800H ウェイトループの検出数が想定外です ({len(hits)} 件)"
    for h in hits:
        rom[h + 2] = 0x02
    pat = wait_call + bytes.fromhex("210030") + wait_call
    hits = find_all(rom, pat)
    assert len(hits) == 2, f"3000H ウェイトループの検出数が想定外です ({len(hits)} 件)"
    for h in hits:
        rom[h + 5] = 0x0C
    pat = bytes.fromhex("042100022b7cb520fb")
    h = find_one(rom, pat, 13 * BANK, 14 * BANK, "0200H ディレイループ")
    rom[h + 3] = 0x04
    pat = bytes.fromhex("06042180002b7cb520")  # LD B,4; LD HL,0080H; ...
    h = find_one(rom, pat, what="0080H ウェイトループ")
    rom[h + 1] = 0x08
    print("\n  [ウェイトループ]\n"
          "    カウンタ値およびループ回数を変更:\n"
          "      - 0800H -> 0200H (2箇所)\n"
          "      - 3000H -> 0C00H (2箇所)\n"
          "      - 0200H -> 0400H (1箇所)\n"
          "      - ループ回数 4回 -> 8回 (1箇所)")


# ================================================================
# 3. バンク9+10のコード挿入と置換
# ================================================================
def patch_bank9_10_splices(rom, bef5_call, bd91_call):
    S, E = 9 * BANK, 11 * BANK
    st = bytearray(rom[S:E])
    pat = bytes.fromhex("c24841") + bytes.fromhex("21dad03e06c31748")
    p = find_one(st, pat, what="剣入手処理")
    sword_off = p + 3
    new_seq = (bytes.fromhex("3a93d0b7" "2808")
               + bytes.fromhex("21dad03e06c31748")
               + bytes.fromhex("21dad03e04c31748"))
    st = st[:sword_off] + new_seq + st[sword_off + 8:]
    pat2 = (bytes.fromhex("01010d") + bef5_call
            + bytes.fromhex("2aa5d02cb7ed42c8"))
    q = find_one(st, pat2, what="メモリバンク判定処理")
    stage1_new = (bytes.fromhex("ed4ba5d00c") + bd91_call
                  + bytes.fromhex("cb76" "ca4841"))
    st = st[:q] + stage1_new + st[q + 14:]
    ABS = 0x2000 + 0x3AD
    assert all(x == 0 for x in st[ABS:ABS + 13]), "バンク10の空き領域(00H×13)が不足しています"
    st = st[:ABS] + st[ABS + 13:]
    assert len(st) == E - S
    rom[S:E] = st
    print("\n  [コード変更: バンク9+10]\n"
          "    - 銀製の剣/光の剣の分岐追加のため、剣入手処理に D093H フラグ判定を挿入 (+14バイト)\n"
          "    - 湖の宮殿コンピュータ暴走バグ修正のため、判定をチップBit6確認へ置換 (-1バイト)\n"
          "    - 増加した13バイト分をバンク10の空き領域で吸収 (-13バイト)")


# ================================================================
# 5b. バンク14: ジャンプテーブルとディスパッチテーブルの補正
# ================================================================
def fix_bank14_stream_msx2(rom, threshold):
    """バンク13とバンク14にまたがるディスパッチテーブルとイベントジャンプテーブルの補正。

    ディスパッチテーブルを参照している命令のコードからテーブル(33エントリ)を
    たどり、エントリが指すバンク14側のアドレスに 6 を加算する。
    あわせて、バンク14内のジャンプテーブルのアドレスのうち、バンク13の挿入で
    後ろへずれる範囲を指すものに 6 を加算する。
    どちらも、挿入前の元のアドレス配置のまま実行する。
    """
    pat = bytes.fromhex("3a9fd087876f260011")
    # LD A,(D09FH); ADD A,A; ADD A,A; LD L,A; LD H,0; LD DE,ディスパッチテーブル
    i = find_one(rom, pat, 13 * BANK, 14 * BANK, "ディスパッチテーブル参照処理")
    table_base = u16(rom, i + 9)

    entries = []
    for k in range(33):
        eo = 13 * BANK + (table_base - 0x4000) + 4 * k
        st = u16(rom, eo)
        ps = u16(rom, eo + 2)
        n = rom[13 * BANK + (st - 0x4000)]
        assert ps == st + 1 + n and 1 <= n <= 40, \
            f"ディスパッチテーブルのエントリ{k} の構造が想定と一致しません"
        entries.append((eo, st, ps, n))

    # ディスパッチテーブル内の参照アドレス(バンク14を指すアドレス)に 6 を加算
    for eo, st, ps, n in entries:
        for j in (0, 2):
            v = u16(rom, eo + j)
            assert 0x6000 <= v < 0x8000, (
                f"ディスパッチテーブルのアドレス {v:04X}H が想定範囲外です"
            )
            w16(rom, eo + j, v + 6)

    # ジャンプテーブル内のアドレスのうち、バンク13の配置ずれ範囲を指すものに 6 を加算
    cnt = 0
    for eo, st, ps, n in entries:
        for j in range(n):
            fo = 13 * BANK + (ps - 0x4000) + 2 * j
            v = u16(rom, fo)
            assert 0x4000 <= v < 0x6000, (
                f"ジャンプテーブルのジャンプ先アドレス {v:04X}H が想定範囲外です"
            )
            if threshold <= v:
                w16(rom, fo, v + 6)
                cnt += 1

    print(f"\n  [アドレス補正: ディスパッチテーブル / ジャンプテーブル (バンク13/14)]\n"
          f"    - バンク14全体の+6バイトずれに伴い、ディスパッチテーブルのエントリアドレス {len(entries) * 2} 件を 6 加算\n"
          f"    - バンク13の+6バイト挿入による配置ずれに伴い、イベントジャンプテーブル内のジャンプ先アドレス {cnt} 件を 6 加算")


# バンク14のイベントレコードより後ろのコード領域(0204H以降)にある参照アドレスのオフセット一覧。
# バンク14自身を指す参照アドレスは 6 加算、バンク15のキー入力処理より後ろ(ACD5H以降)を指す参照アドレスは 26H 減算する。
T_B14_PLUS6 = [0x204, 0x232, 0x24a, 0x259, 0x274, 0x280, 0x2b5, 0x2e7,
                 0x2f6, 0x30f, 0x319, 0x31d, 0x322, 0x325, 0x330, 0x34e,
                 0x357, 0x373, 0x3a9, 0x3b4, 0x3e5, 0x3ef, 0x3ff, 0x417,
                 0x41b, 0x456, 0x47b, 0x4c5, 0x4cf, 0x4d4, 0x4d9, 0x4e1,
                 0x4e6, 0x4ed, 0x510, 0x549, 0x58e, 0x5a3, 0x5b1, 0x63e,
                 0x652, 0x658, 0x65f, 0x66b, 0x70e, 0x725, 0x728, 0x763,
                 0x769, 0x773, 0x7a1, 0x7e1, 0x82a, 0x83a, 0x843, 0x871,
                 0x878, 0x881, 0x886, 0x897, 0x89c, 0x8a0, 0x8a9, 0x8be,
                 0x901, 0x905, 0x909, 0x90d, 0x911, 0x922, 0x928, 0x96b,
                 0x9b9, 0x9d0, 0xa32, 0xa43, 0xa47, 0xa4a, 0xa7d, 0xa81,
                 0xa84, 0xab5, 0xac6, 0xaf5, 0xb16, 0xb6d, 0xb87, 0xb89,
                 0xb8b, 0xb8d, 0xc19, 0xc2e, 0xc5a, 0xc6f, 0xcab, 0xcaf,
                 0xce2, 0xcec, 0xcf4, 0xcf8, 0xd02, 0xd0f, 0xd14, 0xd20,
                 0xd28, 0xd36, 0xd3b, 0xd46, 0xd62, 0xd6a, 0xd80, 0xd84,
                 0xd8c, 0xd9c, 0xdab, 0xdca, 0xde4, 0xdfa, 0xe02, 0xe08,
                 0xe12, 0xe24, 0xe28, 0xe2f, 0xe35, 0xe3d, 0xe50, 0xe53,
                 0xec0, 0xeeb, 0xf15, 0xf25, 0xf35, 0xf3a, 0xf40, 0xf54,
                 0xf6a, 0xf72, 0xf79, 0xf7e, 0xf82, 0xf89, 0xf8e, 0xf92,
                 0xf9b, 0xfa2, 0xfa7, 0xfab, 0xfb2, 0xfb7, 0xfbb, 0xfc5,
                 0xfd1, 0xfd4, 0xff6, 0x1002, 0x1011, 0x1017, 0x1020, 0x1026,
                 0x103a, 0x1051, 0x1057, 0x106e, 0x1074, 0x10b2, 0x10cc, 0x1118,
                 0x112e, 0x1149, 0x115e, 0x117c, 0x1192, 0x11aa, 0x11b0, 0x11f9,
                 0x120c, 0x1256, 0x1268, 0x127a, 0x1298, 0x12a2, 0x12b1, 0x12d5,
                 0x12db, 0x12fb, 0x130c, 0x131f, 0x1323, 0x133a, 0x1386, 0x13ac,
                 0x13b3, 0x13ca, 0x13d0, 0x13ea, 0x1411, 0x146c]
T_B14_MINUS26 = [0x239, 0x25f, 0x28b, 0x2c0, 0x36c, 0x39e, 0x3bc, 0x3d2,
                 0x453, 0x45d, 0x472, 0x4a1, 0x515, 0x519, 0x564, 0x56c,
                 0x594, 0x61d, 0x624, 0x62c, 0x64e, 0x65b, 0x664, 0x699,
                 0x6a6, 0x6eb, 0x707, 0x756, 0x75f, 0x7a4, 0x7ef, 0x93b,
                 0x99f, 0x9c7, 0xa10, 0xa19, 0xacb, 0xb71, 0xb83, 0xcdb,
                 0xd70, 0xd95, 0xda3, 0xdc2, 0xdd5, 0xdf2, 0xe17, 0xe40,
                 0xe86, 0xe9a, 0xe9f, 0xebb, 0xed0, 0xee4, 0xef9, 0xf0f,
                 0xfdb, 0xfe8, 0x1046, 0x10af, 0x10b9, 0x1174, 0x11e6, 0x1229,
                 0x1242, 0x124f, 0x1261, 0x126d, 0x12e5, 0x1342, 0x136a, 0x13e2,
                 0x1431, 0x1446, 0x1458, 0x148a, 0x1491, 0x14e4, 0x14eb]


def adjust_bank14_code_refs(rom):
    """バンク14のイベントレコードより後ろのコード領域(0204H以降)にある参照アドレスを補正する。"""
    base = 14 * BANK
    for off in T_B14_PLUS6:
        v = u16(rom, base + off)
        assert 0x6000 <= v < 0x8000, (
            f"バンク14 オフセット {hex(off)} の参照アドレス {v:04X}H が想定範囲外です"
        )
        w16(rom, base + off, v + 6)
    for off in T_B14_MINUS26:
        v = u16(rom, base + off)
        assert 0xACD5 <= v < 0xC000, (
            f"バンク14 オフセット {hex(off)} の参照アドレス {v:04X}H が想定範囲外です"
        )
        w16(rom, base + off, v - 0x26)
    print(f"\n  [アドレス補正: バンク14 コード領域 (0204H以降)]\n"
          f"    配置ずれに伴い、参照アドレス {len(T_B14_PLUS6) + len(T_B14_MINUS26)} 件を補正:\n"
          f"      - バンク14自身の+6バイトずれ分 ({len(T_B14_PLUS6)} 件): 6 加算\n"
          f"      - バンク15(ACD5H以降)の26Hバイト詰め分 ({len(T_B14_MINUS26)} 件): 26H 減算")


# ================================================================
# 5. バンク13のコード挿入
# ================================================================
def patch_bank13_splice(rom):
    # バンク13とバンク14を1つの連続領域として扱う。+6バイト挿入によりバンク14の
    # 中身が6バイト後ろへずれ、入り切らない末尾の6バイト(00Hの空き領域)は切り捨てる。
    base = 13 * BANK
    b = bytearray(rom[base:base + 2 * BANK])
    pat = bytes.fromhex("3a8cd0b7c032c1da")
    cand = [i for i in find_all(b, pat, 0, BANK)
            if bytes(b[i + 0x10:i + 0x15]) == bytes.fromhex("3e01328cd0")]
    assert len(cand) == 1, f"バンク13の対象処理が一意に特定できません ({len(cand)} 件)"
    tail_off = cand[0] + 0x10
    old_tail = bytes(b[tail_off:tail_off + 11])
    assert old_tail[5] == 0xCD and old_tail[8] == 0xC3, "対象処理末尾の命令列が想定と一致しません"
    jp_target = u16(old_tail, 9)
    new_tail = (bytes.fromhex("3100f0") + old_tail[:8]
                + b"\xcd" + old_tail[9:11] + bytes.fromhex("c32240"))
    assert len(new_tail) == 17
    b = b[:tail_off] + new_tail + b[tail_off + 11:]
    b = b[:2 * BANK]
    rom[base:base + 2 * BANK] = b
    print(f"\n  [コード変更: バンク13+14]\n"
          f"    - 初期化処理にスタック再設定 (LD SP,0F000H) を追加 (+3バイト)\n"
          f"    - 戻り先消失による暴走を防ぐため、末尾を JP {jp_target:04X}H から CALL {jp_target:04X}H + JP 4022H に変更 (+3バイト)\n"
          f"    - 計+6バイト挿入により、バンク14全体を6バイト後ろへずらし末尾6バイトを切り捨て")


# ================================================================
# 4. バンク15のキー入力ルーチン置換
# ================================================================
LATE_KB = bytearray(bytes.fromhex(
    "e5cd0000"      # PUSH HL; CALL kb_reader (アドレスは後で設定)
    "67"            # LD H,A
    "3a8edc" "bc" "201b"          # LD A,(DC8EH); CP H; JR NZ,+1BH
    "7c" "e6f0" "feb0" "2007"     # LD A,H; AND 0F0H; CP 0B0H; JR NZ,+7
    "7c" "218fdc" "35" "2804" "e1" "3ebf" "c9"
    #   LD A,H; LD HL,DC8FH; DEC (HL); JR Z,+4; POP HL; LD A,0BFH; RET
    "67" "3e32" "328fdc" "7c" "e1" "c9"
    #   LD H,A; LD A,32H; LD (DC8FH),A; LD A,H; POP HL; RET
    "3efa" "328fdc" "7c" "328edc" "e1" "c9"))
    #   LD A,0FAH; LD (DC8FH),A; LD A,H; LD (DC8EH),A; POP HL; RET


def patch_bank15(rom, kb_entry, kb_reader, kb_call_target):
    base = 15 * BANK
    b = bytearray(rom[base:base + BANK])
    eoff = kb_entry - 0xA000
    roff = kb_reader - 0xA000
    routine = bytearray(LATE_KB)
    routine[2] = kb_call_target & 0xFF
    routine[3] = kb_call_target >> 8
    assert len(routine) == 49
    nb = bytes(b[:eoff]) + bytes(routine) + bytes(b[roff:])
    nb = nb + b"\x00" * (BANK - len(nb))
    assert len(nb) == BANK
    rom[base:base + BANK] = nb
    print("\n  [コード変更: バンク15]\n"
          "    - キー入力ルーチンを後期版へ置換\n"
          "    - 短縮された38バイト(26Hバイト)分だけ後続領域を前に詰める")


# ================================================================
# 任意のバグ修正: 足元イベントのウィンドウはみ出し (--fix-window-bug)
# ================================================================
def fix_window_bug(rom):
    """所持品がいっぱいのときに足元で品物を見つけたときの表示で使うウィンドウと文字の左位置を補正する。

    バンク9の 4446H にある LD BC,055EH の即値が、ウィンドウ描画ルーチン
    (MSX1版: A7FEH、MSX2版: AB61H) へ渡す「左位置 5、上位置 5EH」を指定している。
    幅はバンク9の 4449H にある LD DE,1326H で 19 が指定されている。左位置 5 と
    幅 19 の組み合わせではウィンドウの右端が 22 列目になり、1 行 22 列 (0〜21 列) で
    アドレスを計算する画面描画の範囲をはみ出すため、右端の列が次の行の先頭列と
    同じアドレスへ描かれ、画面左端が乱れる。
    幅を 18 に変えても右端は 21 列目に収まるが、幅は変えない。表示する文字は、
    アイテム名 (最大8文字) とシステムメッセージ $EF (9文字) を合わせた 1 行目が
    最大で 17 文字あり、ウィンドウの内側は幅 19 で 17 列のため、幅を減らすと
    文字がウィンドウからはみ出す。左位置を 4 に変えると、積み重ねできるアイテムを
    表示する処理 (4491H) のウィンドウと同じ左位置と幅の組み合わせになる。
    あわせて、ウィンドウ内にメッセージを描画する 4452H (LD BC,0C0AH) と
    4461H (LD BC,0C0BH) の横位置 (半角単位) も、左位置 4 に対応する 0AH へ
    2 減らす (左位置 5 のままの 0CH だと文字が右へ 1 列ずれて右枠を上書きする)。
    このバグは前期・後期の両ロットにあるため、後期ロットへの変換とは別に、
    オプション指定時のみ適用する。
    """
    off_win = 9 * BANK + 0x448
    off_msg1 = 9 * BANK + 0x454
    off_msg2 = 9 * BANK + 0x463
    assert rom[off_win] == 0x05, "ウィンドウの左位置の指定 (LD BC,055EH の即値) が想定と一致しません"
    assert rom[off_msg1] == 0x0C, "1行目メッセージの横位置の指定 (LD BC,0C0AH の即値) が想定と一致しません"
    assert rom[off_msg2] == 0x0C, "2行目メッセージの横位置の指定 (LD BC,0C0BH の即値) が想定と一致しません"
    rom[off_win] = 0x04
    rom[off_msg1] = 0x0A
    rom[off_msg2] = 0x0A
    print("\n  [バグ修正: 足元イベントのウィンドウおよび文字の左位置]\n"
          "    - LD BC,055EH -> LD BC,045EH (ウィンドウの左位置 5 -> 4)\n"
          "    - LD BC,0C0AH -> LD BC,0A0AH (1行目メッセージの横位置 0CH -> 0AH)\n"
          "    - LD BC,0C0BH -> LD BC,0A0BH (2行目メッセージの横位置 0CH -> 0AH)")


# ================================================================
# 画面切り替えフェードの変更 (後期ロットへの変換後の配置に対して行う)
# ================================================================
# ディザフェードアウトはバンク15の AA1AH から始まる処理が、
# ディザフェードインは AF3DH から始まる処理が行う。どちらも
# 8x8のドットパターンの順序表 (AAA2H) に従って、プレイエリア全体を
# 64段階で1バイトずつ書き換えるため、時間がかかる。
# フェードアウト側はキー入力ルーチン (AC7EH) より前にあるため、
# アドレスは前期ロットと同じである。フェードイン側はキー入力ルーチンより
# 後ろにあるため、アドレスは前期ロットより 26H 前にある。

# ラインフェードの1ステップあたりのウェイトフレーム数 (既定: 4、範囲: 1〜8)
# MSX1版実測 (フェードイン約0.588秒≒35フレーム) に合わせ、既定は4フレーム (計32フレーム) とする。
FADE_LINE_DEFAULT_WAIT = 4
FADE_LINE_WAIT_MIN = 1
FADE_LINE_WAIT_MAX = 8


def _build_fade_line_code(wait_frames=FADE_LINE_DEFAULT_WAIT, is_late=True):
    """8ラインごとのラインフェード処理 (AA4BH〜AAD9H、143バイト) を生成する。

    各ループ開始時の VSYNC カウンタ (DC96H) を IYH へ保存し、22ライン分の
    HMMV/HMMM 後に経過フレーム数が wait_frames (1〜8) に達するまで A775H を待つ。
    """
    if not (FADE_LINE_WAIT_MIN <= wait_frames <= FADE_LINE_WAIT_MAX):
        raise ValueError(
            f"ラインフェードのウェイトは {FADE_LINE_WAIT_MIN}〜{FADE_LINE_WAIT_MAX} の整数で指定してください: {wait_frames}"
        )

    ORG = 0xAA4B
    buf = bytearray()
    labels = {}
    fixups = []

    def label(name):
        labels[name] = ORG + len(buf)

    def raw(*bs):
        buf.extend(bs)

    def u16_imm(val):
        buf.extend((val & 0xFF, (val >> 8) & 0xFF))

    def abs16(op_bytes, target):
        buf.extend(op_bytes)
        fixups.append((len(buf), "abs16", target))
        buf.extend((0, 0))

    def rel8(op_byte, target):
        buf.append(op_byte)
        fixups.append((len(buf), "rel8", target))
        buf.append(0)

    # AA4BH: フェードアウト入口 (A=7AH -> A17AH: HMMV)
    label("fade_out")
    raw(0x3E, 0x7A)
    rel8(0x18, "fade_common")
    # AA4FH: フェードイン入口 (A=66H -> A166H: HMMM)
    label("fade_in")
    raw(0x3E, 0x66)

    label("fade_common")
    raw(0xC5, 0xDD, 0xE5, 0xFD, 0xE5, 0xFD, 0x6F)  # PUSH BC/IX/IY; LD IYL,A
    abs16((0x21,), "init_params")                  # LD HL,init_params
    raw(0x11, 0xA9, 0xDE, 0x01, 0x0F, 0x00, 0xED, 0xB0)  # LDIR 15B -> DEA9H
    raw(0xDD, 0x26, 0xF8)                          # LD IXH,-8 (F8H..FFH)

    # 外側ループ (IXH = F8H..FFH -> オフセット 0..7, 開始 Y = 8..15)
    label("outer_loop")
    raw(0xDD, 0x7C, 0xC6, 0x10, 0x57)              # LD A,IXH; ADD A,16; LD D,A
    raw(0x3A, 0x96, 0xDC, 0xFD, 0x67)              # LD A,(DC96H); LD IYH,A

    # 内側ループ (22ライン: Y = 8+off, 16+off, ..., 176+off)
    label("inner_loop")
    abs16((0xCD,), "do_line")                      # CALL do_line
    raw(0x7A, 0xC6, 0x08, 0x57, 0xFE, 0xB8)        # D += 8; CP 184
    rel8(0x38, "inner_loop")                       # JR C,inner_loop

    # 経過フレーム数が wait_frames に達するまで A775H を待つ
    label("wait_loop")
    raw(0xCD, 0x75, 0xA7)                          # CALL A775H
    raw(0x3A, 0x96, 0xDC, 0xFD, 0x94)              # LD A,(DC96H); SUB IYH
    abs16((0xF2,), "vsync_pos")                    # JP P,vsync_pos
    raw(0xED, 0x44)                                # NEG
    label("vsync_pos")
    raw(0xFE, wait_frames)                         # CP wait_frames
    rel8(0x38, "wait_loop")                        # JR C,wait_loop

    raw(0xDD, 0x24)                                # INC IXH
    rel8(0x20, "outer_loop")                       # JR NZ,outer_loop

    # 終了処理
    raw(0xCD, 0xB8, 0xA1)                          # CALL A1B8H (VDPコマンド完了待ち)
    raw(0xFD, 0x7D, 0xFE, 0x7A)                    # LD A,IYL; CP 7AH
    raw(0xFD, 0xE1, 0xDD, 0xE1, 0xC1)              # POP IY/IX/BC
    raw(0xC8, 0xC3, 0x6B, 0xA0)                    # RET Z (フェードアウト) / JP A06BH (フェードイン)

    # 1ライン転送サブルーチン (D = Y: 8..183)
    label("do_line")
    raw(0x6A, 0x26, 0x00, 0x22, 0xAF, 0xDE)        # DY = (00H, D)
    raw(0x01, 0xF8, 0x00, 0x09, 0x22, 0xAB, 0xDE)  # SY = DY + 248 (= 256 + D - 8)
    raw(0xFD, 0x7D, 0x6F, 0x26, 0xA1, 0xE9)        # HL = (A1H, IYL); JP (HL)

    # 初期パラメータ 15バイト (SX=0, SY=256, DX=16, DY=8, NX=352, NY=1, CLR=FFH, ARG=0)
    label("init_params")
    raw(0x00, 0x00, 0x00, 0x01, 0x10, 0x00, 0x08, 0x00,
        0x60, 0x01, 0x01, 0x00, 0xFF, 0x00, 0x00)

    # AAC2H: メニュー等からの復帰フック (bit7=1 なら黒ラインフェードアウトを挿入)
    label("hook_menu")
    raw(0xCB, 0x78)                                # BIT 7,B
    abs16((0xC4,), "fade_out")                     # CALL NZ,AA4BH (BCは保存される)
    raw(0xC5, 0xCD)                                # PUSH BC; CALL draw_back
    u16_imm(0xAF2F if is_late else 0xAF55)
    raw(0xC3)                                      # JP resume_menu
    u16_imm(0xAF37 if is_late else 0xAF5D)

    # AACEH: 店・施設からの復帰フック (bit7=1 なら黒ラインフェードアウトを挿入)
    label("hook_shop")
    raw(0xCB, 0x78)                                # BIT 7,B
    abs16((0xC4,), "fade_out")                     # CALL NZ,AA4BH (BCは保存される)
    raw(0x78, 0x32, 0x9F, 0xDC, 0xC3)              # LD A,B; LD (DC9FH),A; JP resume_shop
    u16_imm(0xAE1F if is_late else 0xAE45)

    for pos, kind, target in fixups:
        addr = labels[target]
        if kind == "abs16":
            buf[pos] = addr & 0xFF
            buf[pos + 1] = (addr >> 8) & 0xFF
        elif kind == "rel8":
            rel = addr - (ORG + pos + 1)
            assert -128 <= rel <= 127, f"相対ジャンプ範囲外: {target} ({rel})"
            buf[pos] = rel & 0xFF

    assert labels["fade_out"] == 0xAA4B and labels["fade_in"] == 0xAA4F
    assert labels["hook_menu"] == 0xAAC2 and labels["hook_shop"] == 0xAACE
    assert len(buf) == 143
    return bytes(buf)
# AA4BH〜にある元のディザフェードアウトの処理と順序表の先頭 (143バイト)
FADE_LINE_ORIGINAL = bytes.fromhex(
    "f33a07004f0cafed793eaded79fb21a2aa0640c57e23e56fe60767ad"
    "0f0f0f6f110808190616c50616f37ce6c00707ed793e8eed79ed697c"
    "e63ff640ed790d3effed79fb0c1108001910de11500719c110d4e1c1"
    "10bdc9000420241216323602062226101430340b0f2b2f191d393d1b1f3b3f090d29"
    "2d1a1e3a3e080c282c18"
    "1c383c0a0e2a2e1115313503072327"
)


def patch_fade_line(rom, wait_frames=FADE_LINE_DEFAULT_WAIT):
    """ディザフェードを、MSX1版と同じ8ラインごとのフェードに置き換える。"""
    code = _build_fade_line_code(wait_frames, is_late=True)
    base = 15 * BANK
    off = base + (0xAA4B - 0xA000)
    assert bytes(rom[off:off + len(FADE_LINE_ORIGINAL)]) == FADE_LINE_ORIGINAL, \
        "ディザフェードアウトの処理 (AA4BH) が想定と一致しません"
    rom[off:off + len(code)] = code
    # フェードイン側は、裏画面への描画が終わった直後 (AF4DH) から
    # フェードイン入口 (AA4FH) へ跳ぶ。元の64段階の転送は行わない。
    off = base + (0xAF4D - 0xA000)
    assert bytes(rom[off:off + 3]) == bytes.fromhex("d9e5d5"), \
        "ディザフェードインの転送入口 (AF4DH) が想定と一致しません"
    rom[off:off + 3] = bytes.fromhex("c34faa")   # JP AA4FH
    # メニュー等から戻るときの入口 (AF33H) から、黒ラインで消す
    # フェードアウトを挟む処理 (AAC2H) へ跳ぶ。
    off = base + (0xAF33 - 0xA000)
    assert bytes(rom[off:off + 4]) == bytes.fromhex("c5cd2faf"), \
        "マップ再描画の入口 (AF33H) が想定と一致しません"
    rom[off:off + 4] = bytes.fromhex("c3c2aa00")   # JP AAC2H / NOP
    # お店などから戻るときの入口 (AE1BH) から、黒ラインで消す
    # フェードアウトを挟む処理 (AACEH) へ跳ぶ。
    off = base + (0xAE1B - 0xA000)
    assert bytes(rom[off:off + 4]) == bytes.fromhex("78329fdc"), \
        "お店などから戻る入口 (AE1BH) が想定と一致しません"
    rom[off:off + 4] = bytes.fromhex("c3ceaa00")   # JP AACEH / NOP
    print("\n  [フェード変更: 8ラインごとのフェード]\n"
          "    - ディザフェードを、8ラインごとに1ラインずつ塗りつぶし・転送し、\n"
          "      オフセットを0から7まで増やす8ループのフェードに置き換える\n"
          f"    - 1ループ{wait_frames}フレーム (計{wait_frames * 8}フレーム) になるよう垂直帰線割り込みで調整する")


# エリア移動時の疑似スクロール表示処理 (バンク14 7600H〜)。
# 固定エントリ:
#   7600H: 疑似スクロール本体 (移動方向でなければ一括転送へジャンプ)
#   7603H: DISSCR フック (エリア移動時は画面表示を止めない)
#   760AH: 主人公非表示フック (エリア移動時は主人公を隠さない)
# 既定 (h_strip=False) では全4方向とも一括HMMM (下=DIY=0、上=DIY=1、右=DIX=0、左=DIX=1)
# を使用し、3・4・5・10段階の左右移動のみ主人公の縦中央で上下2分割して位置を同期する。
# h_strip=True 指定時のみ左右移動を DIX=0 の帯幅分割HMMMへ切り替える。
# 転送中の方向反転を防ぐため本体側 R#45=00H リセット (A613H, B80DH/B833H) を省略し、
# 全段階完了後に R#45=00H へ戻す。VDP完了待ちはコマンド発行直前のみに整理し並列化する。
# fast_scroll=True のときはスクロール中のみ VDP R#8 bit1 (SPD) で
# スプライト描画を一時OFFにし、標準VDP速度での転送を高速化する。
# 段階数ごとの1段階あたり固定ウェイト (フレーム数)
SCROLL_STAGE_WAIT = {3: 5, 4: 5, 5: 5, 10: 4, 20: 3}


def _build_scroll_code(bulk_copy, hide_hero, spot_mask, stages, fast_scroll=False, h_strip=False):
    """帯幅分割/一括HMMM＋完了待ち整理版の疑似スクロール処理 (7600H〜) を生成する。"""
    if stages not in SCROLL_STAGE_WAIT:
        raise ValueError(f"未対応のスクロール段階数です: {stages}")
    use_lr_split = (not h_strip) and (stages != 20)

    ORG = 0x7600
    buf = bytearray()
    labels = {}
    fixups = []

    def label(name):
        labels[name] = ORG + len(buf)

    def raw(*bs):
        buf.extend(bs)

    def u16_imm(val):
        buf.extend((val & 0xFF, (val >> 8) & 0xFF))

    def abs16(op_bytes, target):
        buf.extend(op_bytes)
        fixups.append((len(buf), "abs16", target))
        buf.extend((0, 0))

    def rel8(op_byte, target):
        buf.append(op_byte)
        fixups.append((len(buf), "rel8", target))
        buf.append(0)

    # 7600H: 固定エントリ3箇所
    abs16((0xC3,), "scroll_main")
    label("hook_disscr")
    abs16((0xCD,), "check_dir")
    raw(0xC8, 0xC3); u16_imm(0x0041)
    label("hook_hide")
    abs16((0xCD,), "check_dir")
    raw(0xC8, 0xC3); u16_imm(hide_hero)

    # 7611H: 移動方向判定 (DC9FH が 01/02/04/08 なら Z=1)
    label("check_dir")
    raw(0x3A, 0x9F, 0xDC, 0xFE, 0x09); rel8(0x30, "check_dir_no")
    raw(0xFE, 0x01); rel8(0x38, "check_dir_no")
    raw(0x47, 0x3D, 0xA0, 0xC9)
    label("check_dir_no")
    raw(0xF6, 0x01, 0xC9)

    # 本体
    label("scroll_main")
    abs16((0xCD,), "check_dir")
    rel8(0x28, "do_scroll")
    raw(0xC3); u16_imm(bulk_copy)

    label("do_scroll")
    raw(0xDD, 0xE5, 0xFD, 0xE5, 0xCD, 0x44, 0x00)  # PUSH IX/IY, CALL ENASCR
    # 暗闇マップ時の円形スポットマスクを裏画面へ適用し、座標キャッシュを更新
    raw(0x21, 0x00, 0x00, 0x22, 0xBF, 0xDC)        # LD HL,0000H; LD (DCBFH),HL
    raw(0xED, 0x4B, 0xA5, 0xD0, 0xCD); u16_imm(spot_mask)  # LD BC,(D0A5H); CALL spot_mask
    if fast_scroll:
        # R#8 bit1 (SPD=1): スプライト描画を一時OFF (RG8SAV=FFE7H と同期)
        raw(0x3A, 0xE7, 0xFF, 0xF6, 0x02, 0x32, 0xE7, 0xFF)
        raw(0x47, 0x0E, 0x08, 0xCD, 0x47, 0x00)
    # 主人公(2枚)以外の30枚を Y=C8H で隠す
    raw(0xF3, 0x21, 0x08, 0xF3, 0x06, 0x1E)
    label("hide_loop")
    raw(0x36, 0xC8, 0x7D, 0xC6, 0x04, 0x6F); rel8(0x10, "hide_loop")
    raw(0xFB)

    raw(0xFD, 0x26, stages)                        # IYH = 残り段階数
    abs16((0xDD, 0x21), "stage_table")             # IX  = 段階テーブル

    label("stage_loop")
    raw(0x3A, 0x96, 0xDC, 0xFD, 0x6F)              # IYL = この段階の開始時 VSYNC (DC96H)
    if not use_lr_split:
        abs16((0xCD,), "move_hero")                # h_strip時または20段階時は全方向とも転送前に移動
    else:
        raw(0x3A, 0x9F, 0xDC, 0xE6, 0x03)          # A = (DC9FH) & 03H (上下なら NZ)
        abs16((0xC4,), "move_hero")                # 上下は転送前、左右はdo_lr_split内で移動
    abs16((0xCD,), "do_dir_step")
    abs16((0xCD,), "wait_target_vsync")
    abs16((0xCD,), "wait_vdp")
    raw(0xFB, 0xDD, 0x23, 0xDD, 0x23, 0xDD, 0x23, 0xFD, 0x25)
    rel8(0x20, "stage_loop")

    if fast_scroll:
        # R#8 bit1 (SPD=0): スプライト描画を復帰
        raw(0x3A, 0xE7, 0xFF, 0xE6, 0xFD, 0x32, 0xE7, 0xFF)
        raw(0x47, 0x0E, 0x08, 0xCD, 0x47, 0x00)
    # 完了後に R#45 を 00H へ戻す (ゲーム本体への影響防止)
    raw(0xED, 0x4B, 0x06, 0x00, 0x0C)              # LD BC,(0006H); INC C -> C=99H
    raw(0xF3, 0xAF, 0xED, 0x79)                    # DI; XOR A; OUT (C),A
    raw(0x3E, 0xAD, 0xED, 0x79, 0xFB)              # LD A,ADH; OUT (C),A; EI
    raw(0xFD, 0xE1, 0xDD, 0xE1, 0xAF, 0x32, 0x9F, 0xDC, 0xC9)

    # 主人公スプライト(2枚)を1段階分移動
    label("move_hero")
    raw(0xF3, 0x21, 0x00, 0xF3, 0xDD, 0x46, 0x00, 0x3A, 0x9F, 0xDC)
    raw(0xFE, 0x02); rel8(0x28, "hero_add")
    raw(0xFE, 0x01); rel8(0x28, "hero_sub")
    raw(0x2C, 0xFE, 0x08); rel8(0x28, "hero_add")
    label("hero_sub")
    raw(0x7E, 0x90, 0x77, 0x7D, 0xC6, 0x04, 0x6F, 0x7E, 0x90, 0x77, 0xFB, 0xC9)
    label("hero_add")
    raw(0x7E, 0x80, 0x77, 0x7D, 0xC6, 0x04, 0x6F, 0x7E, 0x80, 0x77, 0xFB, 0xC9)

    # 方向別 ずらしHMMM(1回) + 帯HMMM(1回)
    label("do_dir_step")
    raw(0x3A, 0x9F, 0xDC)
    raw(0xFE, 0x02); abs16((0xCA,), "step_up")
    raw(0xFE, 0x01); abs16((0xCA,), "step_down")
    raw(0xFE, 0x08); abs16((0xCA,), "step_left")

    # 右移動 (04H): 左ずらし(DIX=0; 既定は一括HMMM、h_strip時は帯幅dx分割・左→右順) + 右端帯
    label("step_right")
    abs16((0x21,), "tbl_right_shift"); abs16((0xCD,), "copy_params")
    if not h_strip:
        raw(0x21, 0x10, 0x00, 0x22, 0xAD, 0xDE)        # DX = 16
        raw(0xDD, 0x7E, 0x00, 0xC6, 0x08)              # A = 8 + dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xA9, 0xDE)  # SX = 16 + dx
        raw(0x3E, 0xB0, 0xDD, 0x96, 0x00)              # A = 176 - dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xB1, 0xDE)  # NX = 352 - dx
        abs16((0xCD,), "do_lr_split" if use_lr_split else "exec_hmmm")
    else:
        raw(0x16, 0x08, 0x3E, 0xB0, 0xDD, 0x96, 0x00, 0x5F)  # D=8(DX/2), E=176-dy
        label("right_loop")
        raw(0xDD, 0x46, 0x00, 0x7B, 0xB8); rel8(0x30, "right_full")  # B=dy; rem>=dy?
        raw(0x47)                                      # w_half = rem_half
        label("right_full")
        raw(0x90, 0x5F)                                # rem_half -= w_half
        raw(0x6A, 0x26, 0x00, 0x29, 0x22, 0xAD, 0xDE)  # DX = D*2
        raw(0x7A, 0xDD, 0x86, 0x00)                    # A = D + dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xA9, 0xDE)  # SX = (D+dy)*2
        raw(0x78, 0x87, 0x32, 0xB1, 0xDE)              # NX = w_half*2 (上位00H固定)
        raw(0x7A, 0x80, 0x57)                          # D += w_half
        abs16((0xCD,), "exec_hmmm")
        raw(0x7B, 0xB7); rel8(0x20, "right_loop")      # rem_half != 0 なら継続
    abs16((0x21,), "tbl_right_band"); abs16((0xCD,), "copy_params")
    raw(0xDD, 0x7E, 0x00, 0x87, 0x32, 0xB1, 0xDE, 0x5F, 0x16, 0x00)
    raw(0x21, 0x70, 0x01, 0xB7, 0xED, 0x52, 0x22, 0xAD, 0xDE)
    raw(0xDD, 0x6E, 0x01, 0x26, 0x00, 0x29, 0x11, 0x20, 0x00, 0x19, 0x22, 0xA9, 0xDE)
    abs16((0xC3,), "exec_hmmm")

    # 上移動 (02H): 下ずらし(DIY=1一括HMMM) + 上端帯
    label("step_up")
    abs16((0x21,), "tbl_up_shift"); abs16((0xCD,), "copy_params")
    raw(0x3E, 0xB7, 0x32, 0xAF, 0xDE)              # DY = 183
    raw(0xDD, 0x46, 0x00, 0x90, 0x32, 0xAB, 0xDE)  # SY = 183 - dy
    raw(0x3E, 0xB0, 0x90, 0x32, 0xB3, 0xDE)        # NY = 176 - dy
    raw(0x3E, 0x08, 0x32, 0xB6, 0xDE)              # ARG = 08H (DIY=1)
    abs16((0xCD,), "exec_hmmm")
    abs16((0x21,), "tbl_up_band"); abs16((0xCD,), "copy_params")
    raw(0xDD, 0x7E, 0x00, 0x32, 0xB3, 0xDE, 0xDD, 0x86, 0x01, 0x5F, 0x16, 0x00)
    raw(0x21, 0xA0, 0x01, 0xB7, 0xED, 0x52, 0x22, 0xAB, 0xDE)
    abs16((0xC3,), "exec_hmmm")

    # 下移動 (01H): 上ずらし(DIY=0) + 下端帯
    label("step_down")
    abs16((0x21,), "tbl_down_shift"); abs16((0xCD,), "copy_params")
    raw(0xDD, 0x46, 0x00)
    raw(0x3E, 0x08, 0x80, 0x32, 0xAB, 0xDE)
    raw(0x3E, 0xB0, 0x90, 0x32, 0xB3, 0xDE)
    abs16((0xCD,), "exec_hmmm")
    abs16((0x21,), "tbl_down_band"); abs16((0xCD,), "copy_params")
    raw(0xDD, 0x46, 0x00, 0x78, 0x32, 0xB3, 0xDE)
    raw(0x3E, 0xB8, 0x90, 0x32, 0xAF, 0xDE)
    raw(0xDD, 0x5E, 0x01, 0x16, 0x00, 0x21, 0x10, 0x01, 0x19, 0x22, 0xAB, 0xDE)
    abs16((0xC3,), "exec_hmmm")

    # 左移動 (08H): 右ずらし(既定はDIX=1一括HMMM、h_strip時はDIX=0帯幅dx分割・右→左順) + 左端帯
    label("step_left")
    abs16((0x21,), "tbl_left_shift"); abs16((0xCD,), "copy_params")
    if not h_strip:
        raw(0x21, 0x6E, 0x01, 0x22, 0xAD, 0xDE)        # DX = 366 (右端バイト183)
        raw(0xDD, 0x46, 0x00, 0x3E, 0xB7, 0x90)        # A = 183 - dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xA9, 0xDE)  # SX = 366 - dx
        raw(0x3E, 0xB0, 0x90)                          # A = 176 - dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xB1, 0xDE)  # NX = 352 - dx
        raw(0x3E, 0x04, 0x32, 0xB6, 0xDE)              # ARG = 04H (DIX=1)
        abs16((0xCD,), "do_lr_split" if use_lr_split else "exec_hmmm")
    else:
        raw(0x3E, 0xB0, 0xDD, 0x96, 0x00)              # A = rem_half = 176 - dy
        label("left_loop")
        raw(0xDD, 0x46, 0x00, 0xB8); rel8(0x30, "left_full")  # B=dy; rem>=dy?
        raw(0x47)                                      # w_half = rem_half
        label("left_full")
        raw(0x90, 0xF5, 0xC6, 0x08)                    # new_rem_half; A = 8+new_rem_half
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xA9, 0xDE)  # SX = (8+new_rem_half)*2
        raw(0xDD, 0x86, 0x00)                          # A = 8+new_rem_half+dy
        raw(0x6F, 0x26, 0x00, 0x29, 0x22, 0xAD, 0xDE)  # DX = (8+new_rem_half+dy)*2
        raw(0x78, 0x87, 0x32, 0xB1, 0xDE)              # NX = w_half*2 (上位00H固定)
        abs16((0xCD,), "exec_hmmm")
        raw(0xF1, 0xB7); rel8(0x20, "left_loop")       # rem_half != 0 なら継続
    abs16((0x21,), "tbl_left_band"); abs16((0xCD,), "copy_params")
    raw(0xDD, 0x7E, 0x00, 0x87, 0x32, 0xB1, 0xDE)
    raw(0xDD, 0x7E, 0x00, 0xDD, 0x86, 0x01, 0x6F, 0x26, 0x00, 0x29, 0xEB)
    raw(0x21, 0x40, 0x01, 0xB7, 0xED, 0x52, 0x22, 0xA9, 0xDE)
    abs16((0xC3,), "exec_hmmm")

    # 左右一括HMMMを主人公の縦中央(F300H+1, 8..168)で上下2分割し、上半分完了後に主人公を移動
    if use_lr_split:
        label("do_lr_split")
        raw(0x3A, 0x00, 0xF3, 0xFE, 0xA8); rel8(0x38, "split_hi_ok")
        raw(0x3E, 0xA7)
        label("split_hi_ok")
        raw(0x3C, 0xFE, 0x08); rel8(0x30, "split_lo_ok")
        raw(0x3E, 0x08)
        label("split_lo_ok")
        raw(0x5F, 0xC6, 0x08, 0x57)                    # E = h1, D = 8 + h1
        raw(0x7B, 0x32, 0xB3, 0xDE)                    # NY = h1
        abs16((0xCD,), "exec_hmmm")                    # 上半分開始
        abs16((0xCD,), "wait_vdp")                     # 上半分完了待ち (DE保持, DI)
        abs16((0xCD,), "move_hero")                    # 主人公移動 (DE保持, EI)
        raw(0x7A, 0x32, 0xAB, 0xDE, 0x32, 0xAF, 0xDE)  # SY = DY = 8 + h1
        raw(0x3E, 0xB0, 0x93, 0x32, 0xB3, 0xDE)        # NY = 176 - h1
        abs16((0xC3,), "exec_hmmm")                    # 下半分開始して戻る

    # 共通サブルーチン
    label("copy_params")
    raw(0x11, 0xA9, 0xDE, 0x01, 0x0E, 0x00, 0xED, 0xB0, 0xC9)

    label("exec_hmmm")
    abs16((0xCD,), "wait_vdp")
    raw(0x21, 0xA9, 0xDE, 0x3E, 0x20, 0xED, 0x79, 0x3E, 0x91, 0xED, 0x79)
    raw(0x0C, 0x0C, 0x06, 0x0E, 0xED, 0xB3, 0x3E, 0xD0, 0xED, 0x79, 0xFB, 0xC9)

    label("wait_vdp")
    raw(0xED, 0x4B, 0x06, 0x00, 0x0C)
    label("wait_vdp_poll")
    raw(0x3E, 0x02, 0x06, 0x8F, 0xF3, 0xED, 0x79, 0xED, 0x41, 0xED, 0x40)
    raw(0xAF, 0xED, 0x79, 0x3E, 0x8F, 0xED, 0x79, 0xCB, 0x40, 0xC8, 0xFB)
    rel8(0x18, "wait_vdp_poll")

    label("wait_target_vsync")
    raw(0xDD, 0x46, 0x02)
    rel8(0x18, "vsync_check")
    label("vsync_loop")
    raw(0xCD, 0x75, 0xA7)
    label("vsync_check")
    raw(0x3A, 0x96, 0xDC, 0xFD, 0x95)
    abs16((0xF2,), "vsync_pos")
    raw(0xED, 0x44)
    label("vsync_pos")
    raw(0xB8); rel8(0x38, "vsync_loop")
    raw(0xC9)

    # ベースパラメータ表 (8×14 = 112バイト)
    for name, params in (
        ("tbl_up_shift",    (16, 0,   16, 0,   352, 0,   0, 0x00)),
        ("tbl_up_band",     (0,  416, 16, 8,   352, 0,   0, 0x00)),
        ("tbl_down_shift",  (16, 8,   16, 8,   352, 176, 0, 0x00)),
        ("tbl_down_band",   (0,  272, 16, 184, 352, 0,   0, 0x00)),
        ("tbl_left_shift",  (0,  8,   0,  8,   0,   176, 0, 0x00)),
        ("tbl_left_band",   (320, 256, 16, 8,  0,   176, 0, 0x00)),
        ("tbl_right_shift", (0,  8,   0,  8,   0,   176, 0, 0x00)),
        ("tbl_right_band",  (32, 256, 368, 8,  0,   176, 0, 0x00)),
    ):
        label(name)
        buf.extend(struct.pack("<6H2B", *params))

    # 段階テーブル (3バイト×stages: dy, acc_y, delta_frames)
    label("stage_table")
    step_list = [7, 7, 6] if stages == 3 else [20 // stages] * stages
    delta_target = SCROLL_STAGE_WAIT[stages]
    acc = 0
    for cells in step_list:
        buf.extend((cells * 8, acc * 8, delta_target))
        acc += cells

    assert labels["hook_disscr"] == 0x7603 and labels["hook_hide"] == 0x760A
    for pos, kind, target in fixups:
        addr = labels[target]
        if kind == "abs16":
            buf[pos] = addr & 0xFF
            buf[pos + 1] = (addr >> 8) & 0xFF
        elif kind == "rel8":
            rel = addr - (ORG + pos + 1)
            assert -128 <= rel <= 127, f"相対ジャンプ範囲外: {target} ({rel})"
            buf[pos] = rel & 0xFF
    return bytes(buf)


def patch_scroll(rom, stages=5, fast_scroll=False, h_strip=False):
    """エリア移動時を疑似スクロール表示にする。stagesは段階数 (3/4/5/10/20)。"""
    code = _build_scroll_code(0xAFDA, 0xB958, 0xB109, stages, fast_scroll, h_strip)
    off = 14 * BANK + (0x7600 - 0x6000)
    assert bytes(rom[off:off + len(code)]) == bytes(len(code)), \
        "バンク14の空き領域 (7600H) が想定と一致しません"
    rom[off:off + len(code)] = code
    off = 15 * BANK + (0xAE4B - 0xA000)
    assert bytes(rom[off:off + 3]) == bytes.fromhex("cddaaf"), \
        "エリア移動時の画面転送呼び出し (AE4BH) が想定と一致しません"
    rom[off:off + 3] = bytes.fromhex("cd0076")   # CALL 7600H
    off = 15 * BANK + (0xAE40 - 0xA000)
    assert bytes(rom[off:off + 3]) == bytes.fromhex("cd4100"), \
        "画面表示を止める呼び出し (AE40H) が想定と一致しません"
    rom[off:off + 3] = bytes.fromhex("cd0376")   # CALL 7603H (エリア移動時は止めない)
    off = 15 * BANK + (0xAE45 - 0xA000)
    assert bytes(rom[off:off + 3]) == bytes.fromhex("cd58b9"), \
        "主人公を隠す呼び出し (AE45H) が想定と一致しません"
    rom[off:off + 3] = bytes.fromhex("cd0a76")   # CALL 760AH (エリア移動時は隠さない)
    r45_orig = bytes.fromhex("AFED793EADED79")
    r45_skip = bytes.fromhex("18050000000000")
    for addr in (0xA613, 0xB80D):
        poff = 15 * BANK + (addr - 0xA000)
        assert bytes(rom[poff:poff + 7]) == r45_orig, (
            f"R#45 リセット処理 ({addr:04X}H) が想定と一致しません"
        )
        rom[poff:poff + 7] = r45_skip
    amounts = {
        3: "横112・112・96ピクセル、縦56・56・48ピクセル",
        4: "横80ピクセル×4回、縦40ピクセル×4回",
        5: "横64ピクセル×5回、縦32ピクセル×5回",
        10: "横32ピクセル×10回、縦16ピクセル×10回",
        20: "横16ピクセル×20回、縦8ピクセル×20回",
    }[stages]
    extra = "\n    - 左右スクロールのずらし転送のみ短冊分割 HMMM を使用する" if h_strip else ""
    if fast_scroll:
        extra += "\n    - スクロール中のみ VDP R#8 でスプライト描画を一時OFFにして高速化する"
    print("\n  [画面切り替え変更: 疑似スクロール]\n"
          f"    - エリア移動時に画面を消さず、{stages}段階で疑似スクロール表示する ({amounts}、1段階{SCROLL_STAGE_WAIT[stages]}フレーム){extra}")


def patch_fade_cut(rom):
    """ディザフェードをカットする。"""
    base = 15 * BANK
    # フェードアウト側は、Aが0でないときに64段階の書き換えへ進む条件分岐を、
    # 無条件に塗りつぶし (VDPコマンドHMMV) へ進む形に変える。
    off = base + (0xAA37 - 0xA000)
    assert bytes(rom[off:off + 2]) == bytes.fromhex("2802"), \
        "ディザフェードアウトの条件分岐 (AA37H) が想定と一致しません"
    rom[off:off + 2] = bytes.fromhex("1802")     # JR Z,AA3BH -> JR AA3BH
    # フェードイン側は、64段階の書き換えの入口から、ディザを使わない
    # 画面転送の処理 (AFD7H) へ跳ぶ。
    off = base + (0xAF3D - 0xA000)
    assert bytes(rom[off:off + 3]) == bytes.fromhex("cd0bb0"), \
        "ディザフェードインの入口 (AF3DH) が想定と一致しません"
    rom[off:off + 3] = bytes.fromhex("c3d7af")   # CALL B00BH -> JP AFD7H
    print("\n  [フェード変更: カット]\n"
          "    - ディザフェードアウトをプレイエリアの塗りつぶしに置き換える\n"
          "    - ディザフェードインをディザを使わない画面転送に置き換える")


# ================================================================
# 実行
# ================================================================
CREDITS_BANK = 7
WAIT_CALL = bytes.fromhex("cd7eac")   # CALL AC7EH (キー入力ルーチン)
BEF5_CALL = bytes.fromhex("cdf5be")   # CALL BEF5H
BD91_CALL = bytes.fromhex("cd6bbd")   # CALL BD6BH (バンク15を 26Hバイト前に詰めた後の BD91H)
KB_ENTRY = 0xAC7E
KB_READER = 0xACD5
KB_CALL_TARGET = 0xACAF
BANK13_THRESHOLD = 0x5B6C             # バンク13の挿入位置。これ以降のアドレスを指す参照に 6 を加算する


def is_late_rom(rom):
    """入力ROMが既にMSX2版後期ROMであるか判定する。"""
    expected_kb = bytearray(LATE_KB)
    expected_kb[2] = KB_CALL_TARGET & 0xFF
    expected_kb[3] = KB_CALL_TARGET >> 8
    kb_off = 15 * BANK + (KB_ENTRY - 0xA000)
    has_late_kb = bytes(rom[kb_off:kb_off + len(expected_kb)]) == bytes(expected_kb)
    has_credits = len(find_all(rom, b"The Space Memories", CREDITS_BANK * BANK, (CREDITS_BANK + 1) * BANK)) == 1
    has_msg_ref = len(find_all(rom, bytes.fromhex("11f9593a01d0fe02"), 15 * BANK, 16 * BANK)) == 1
    return has_late_kb and has_credits and has_msg_ref


def run(data, fix_window=False, fade="original", scroll=0, fast_scroll=False,
        fade_wait=FADE_LINE_DEFAULT_WAIT, h_strip=False):
    rom = bytearray(data)
    assert len(rom) == ROM_SIZE, "512KBのROMイメージではありません"
    if is_late_rom(rom):
        print("[msx2] 入力は既に後期ROMのため、後期ROMへの変換処理はスキップします")
    else:
        print("[msx2] パッチを適用します")
        patch_credits(rom, CREDITS_BANK)
        patch_wait_counters(rom, WAIT_CALL)
        # アドレス補正 (コード挿入によって配置がずれる前に実行)
        adjust_stream_values(rom)
        fix_bank14_stream_msx2(rom, BANK13_THRESHOLD)
        adjust_bank14_code_refs(rom)
        adjust_bank13_values(rom, BANK13_THRESHOLD)
        adjust_bank14_refs_in_bank13(rom)
        adjust_bank15_refs(rom)
        # メッセージ関連パッチ
        patch_messages_conv(rom)
        patch_messages_sys(rom)
        patch_message_table_ref(rom)
        # コード挿入・置換
        patch_bank9_10_splices(rom, BEF5_CALL, BD91_CALL)
        patch_bank13_splice(rom)
        patch_bank15(rom, KB_ENTRY, KB_READER, KB_CALL_TARGET)
    if fade == "line":
        patch_fade_line(rom, fade_wait)
    elif fade == "cut":
        patch_fade_cut(rom)
    if scroll:
        patch_scroll(rom, scroll, fast_scroll, h_strip)
    if fix_window:
        fix_window_bug(rom)
    return bytes(rom)


SUMMARY = """\
ハイドライド3 MSX2版の前期ROMを、後期ROMに変換するパッチプログラム。
(後期ROMを入力した場合は後期ROM変換をスキップし、指定オプションのみ適用します)

使い方:
  python3 make_msx2_rev2.py 入力.ROM [出力.ROM] [オプション]

オプション:
  --rev3             --fade-line と --fix-window-bug と --scroll のすべてを有効にする
  --scroll           エリア移動時に5段階の疑似スクロール表示にする (横64・縦32)
  --scroll3          エリア移動時に3段階の疑似スクロール表示にする (横112・112・96、縦56・56・48)
  --scroll4          エリア移動時に4段階の疑似スクロール表示にする (横80・縦40)
  --scroll5          エリア移動時に5段階の疑似スクロール表示にする (--scroll と同じ)
  --scroll10         エリア移動時に10段階の疑似スクロール表示にする (横32・縦16)
  --scroll20         エリア移動時に20段階の疑似スクロール表示にする (横16・縦8)
  --fast-scroll      スクロール中のみスプライト描画を一時OFFにして転送を高速化する
                     (単独指定時は既定の5段階スクロールを有効にする)
  --bulk-scroll      左右スクロールのずらし転送も一括 HMMM にする（デフォルト、
                     単独指定時は既定の5段階スクロールを有効にする）
  --h-strip          左右スクロールのずらし転送のみ短冊分割 HMMM にする
                     (単独指定時は既定の5段階スクロールを有効にする)
  --fade-line        画面切り替えフェードを、MSX1版と同じ8ラインごとの
                     フェードに置き換える (既定: 1ステップ4フレーム)
  --fade-line-wait N ラインフェードの1ステップあたりのウェイトフレーム数を
                     1〜8 の整数で指定する (単独指定時は --fade-line 有効化)
  --fade-cut         画面切り替えのディザフェードをカットする
  --fix-window-bug   足元イベントのウィンドウが画面左端にはみ出すバグを修正する
  --verify 後期.ROM  出力を後期ROMと比較する
  -h, --help         詳細を表示する
"""


def main(argv):
    if any(a in ("-h", "--help") for a in argv[1:]):
        print(__doc__)
        return 0
    verify_path = None
    fix_window = False
    fade = "original"
    fade_wait = FADE_LINE_DEFAULT_WAIT
    scroll = 0
    fast_scroll = False
    h_strip = False
    transfer_opts = set()
    fade_opts = set()
    scroll_opts = set()
    rest = argv[1:]
    pos = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--verify":
            if i + 1 >= len(rest):
                print("エラー: --verify にファイル名が指定されていません")
                print(SUMMARY)
                return 1
            verify_path = rest[i + 1]
            i += 2
        elif a == "--rev3":
            fade = "line"
            fix_window = True
            if not scroll_opts:
                scroll = 5
            fade_opts.add("--rev3")
            i += 1
        elif a == "--fix-window-bug":
            fix_window = True
            i += 1
        elif a == "--fade-line":
            fade = "line"
            fade_opts.add(a)
            i += 1
        elif a == "--fade-line-wait" or a.startswith("--fade-line-wait="):
            if a == "--fade-line-wait":
                if i + 1 >= len(rest):
                    print("エラー: --fade-line-wait にフレーム数が指定されていません")
                    print(SUMMARY)
                    return 1
                val_str = rest[i + 1]
                i += 2
            else:
                val_str = a.split("=", 1)[1]
                i += 1
            try:
                fade_wait = int(val_str)
            except ValueError:
                print(f"エラー: --fade-line-wait には整数を指定してください: {val_str}")
                return 1
            if not (FADE_LINE_WAIT_MIN <= fade_wait <= FADE_LINE_WAIT_MAX):
                print(f"エラー: --fade-line-wait は {FADE_LINE_WAIT_MIN}〜{FADE_LINE_WAIT_MAX} の範囲で指定してください: {fade_wait}")
                return 1
            fade = "line"
            fade_opts.add("--fade-line-wait")
        elif a == "--scroll":
            scroll = 5
            scroll_opts.add(a)
            i += 1
        elif a in ("--scroll3", "--scroll4", "--scroll5", "--scroll10", "--scroll20"):
            scroll = int(a[8:])
            scroll_opts.add(a)
            i += 1
        elif a == "--fast-scroll":
            fast_scroll = True
            if not scroll_opts and not scroll:
                scroll = 5
            i += 1
        elif a == "--bulk-scroll":
            h_strip = False
            transfer_opts.add(a)
            if not scroll_opts and not scroll:
                scroll = 5
            i += 1
        elif a == "--h-strip":
            h_strip = True
            transfer_opts.add(a)
            if not scroll_opts and not scroll:
                scroll = 5
            i += 1
        elif a == "--fade-cut":
            fade = "cut"
            fade_opts.add(a)
            i += 1
        elif a.startswith("-"):
            print(f"不明なオプションです: {a}")
            print(SUMMARY)
            return 1
        else:
            pos.append(a)
            i += 1
    if ("--fade-line" in fade_opts or "--fade-line-wait" in fade_opts or "--rev3" in fade_opts) and "--fade-cut" in fade_opts:
        print("エラー: --fade-cut は --fade-line / --fade-line-wait / --rev3 と同時に指定できません")
        return 1
    if len(scroll_opts) > 1:
        print("エラー: スクロール段階数オプションは複数同時に指定できません")
        return 1
    if len(transfer_opts) > 1:
        print("エラー: --bulk-scroll と --h-strip は同時に指定できません")
        return 1
    if not pos:
        print(SUMMARY)
        return 1
    src = open(pos[0], "rb").read()
    out = run(src, fix_window, fade, scroll, fast_scroll, fade_wait, h_strip)
    if len(pos) >= 2:
        open(pos[1], "wb").write(out)
        print(f"\n出力完了: {pos[1]}")
    if verify_path:
        late = open(verify_path, "rb").read()
        print(f"\n[検証] 後期ROM ({verify_path}) と比較します")
        total = 0
        for bank_no in range(64):
            d = sum(1 for x, y in zip(out[bank_no * BANK:(bank_no + 1) * BANK],
                                      late[bank_no * BANK:(bank_no + 1) * BANK])
                    if x != y)
            if d:
                print(f"  - バンク{bank_no}: {d} バイト不一致")
            total += d
        print(f"  合計差分: {total} バイト")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
