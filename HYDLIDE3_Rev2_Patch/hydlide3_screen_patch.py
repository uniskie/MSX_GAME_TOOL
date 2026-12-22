#!/usr/bin/env python3
"""MSX2版ハイドライド3の画面切り替え修正パッチ。

画面切り替え時のディザフェードの変更と、エリア移動時の
疑似スクロール表示を行う。

ディザフェードアウトは AA1AH（後期ROMでも同じアドレス）、
ディザフェードインは AF63H（後期ROMでは AF3DH）から始まる処理が行う。
どちらも64段階でプレイエリア全体を書き換えるため、時間がかかる。

使い方:
    python3 hydlide3_screen_patch.py 入力.ROM [出力.ROM] [オプション]

    python3 hydlide3_screen_patch.py HYD3MSX2.ROM                            # 既定: 8ラインごとのフェード版 (出力名自動付与)
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM out.ROM --scroll           # 出力ファイル名を第2引数で指定
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --fade-line-wait 2         # 1ステップあたりのウェイトを 1〜8 で指定
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --dither-cut               # ディザフェードをカットする版
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll                   # ラインフェード＋5段階の疑似スクロール
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll3                  # ラインフェード＋3段階の疑似スクロール
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll4                  # ラインフェード＋4段階の疑似スクロール
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll5                  # ラインフェード＋5段階の疑似スクロール (--scroll と同じ)
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll10                 # ラインフェード＋10段階の疑似スクロール
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll20                 # ラインフェード＋20段階の疑似スクロール
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --fast-scroll              # スクロール中のみスプライト描画OFFで高速化 (単独時は5段階)
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM --scroll --h-strip         # 左右スクロールのみ短冊分割転送にする
    python3 hydlide3_screen_patch.py HYD3MSX2.ROM out.ROM --dither-cut --scroll --force

前期ROMと後期ROMでは変更箇所のアドレスが異なるため、
元のバイト列から対象ROMを自動判別してパッチを適用する。

元のROMは変更しない。変更箇所の元のバイト列が一致しない場合は書き出さずに止まる。
"""

import argparse
import struct
import sys
from pathlib import Path

# バンク15（A000H〜BFFFH）のROMファイル内オフセット
BANK15 = 15 * 0x2000


def offset(address: int) -> int:
    return BANK15 + (address - 0xA000)


# ディザフェードをカットする変更。
# フェードアウト側は、Aが0でないときに64段階の書き換えへ進む条件分岐を、
# 無条件に塗りつぶし（VDPコマンド HMMV）へ進む形に変える。
# フェードイン側は、64段階の書き換えの入口から、ディザを使わない
# 画面転送の処理（AFFDH、後期ロムでは AFD7H）へ跳ぶ。
# 後期ロムではキー入力処理（入口 AC7EH）が38バイト短く、それより後ろの
# アドレスが 26H 分前にずれる。フェードアウト側はキー入力処理より前に
# あるためアドレスは前期ロムと同じであり、フェードイン側だけがずれる。
DITHER_CUT_PATCHES_EARLY = [
    (
        0xAA37,
        bytes.fromhex("2802"),  # JR Z,AA3BH（Aが0のときだけ塗りつぶしへ）
        bytes.fromhex("1802"),  # JR AA3BH（常に塗りつぶしへ）
        "AA37H: ディザフェードアウトを塗りつぶしに置き換える（前期ロム）",
    ),
    (
        0xAF63,
        bytes.fromhex("CD31B0"),  # CALL B031H（パレット設定、続けて64段階の転送）
        bytes.fromhex("C3FDAF"),  # JP AFFDH（ディザを使わない画面転送）
        "AF63H: ディザフェードインを通常の画面転送に置き換える（前期ロム）",
    ),
]

DITHER_CUT_PATCHES_LATE = [
    (
        0xAA37,
        bytes.fromhex("2802"),  # JR Z,AA3BH（フェードアウト側は前期ロムと同じアドレス）
        bytes.fromhex("1802"),  # JR AA3BH
        "AA37H: ディザフェードアウトを塗りつぶしに置き換える（後期ロム）",
    ),
    (
        0xAF3D,
        bytes.fromhex("CD0BB0"),  # CALL B00BH
        bytes.fromhex("C3D7AF"),  # JP AFD7H
        "AF3DH: ディザフェードインを通常の画面転送に置き換える（後期ロム）",
    ),
]


def dither_cut_patches(data: bytes):
    """元のバイト列から前期ロム用か後期ロム用かを選ぶ。合わなければ None。"""
    for patches in (DITHER_CUT_PATCHES_EARLY, DITHER_CUT_PATCHES_LATE):
        if all(
            bytes(data[offset(address):offset(address) + len(original)]) == original
            for address, original, _, _ in patches
        ):
            return patches
    return None


# ライン単位のフェード処理を置く場所の、元のバイト列である。
# 使わなくなるディザフェードアウトの処理と順序表の場所
# （AA4BH〜）を使う。
# ディザフェードアウトの処理はキー入力処理より前にあるため、
# 後期ロムでもアドレスと元のバイト列は前期ロムと同じである。
_LINE_ORIGINAL_EARLY = bytes.fromhex(
    "f33a07004f0cafed793eaded79fb21a2aa0640c57e23e56fe60767ad"
    "0f0f0f6f110808190616c50616f37ce6c00707ed793e8eed79ed697c"
    "e63ff640ed790d3effed79fb0c1108001910de11500719c110d4e1c1"
    "10bdc9000420241216323602062226101430340b0f2b2f191d393d1b1f3b3f090d29"
    "2d1a1e3a3e080c282c18"
    "1c383c0a0e2a2e1115313503072327"
)
_LINE_ORIGINAL_LATE = _LINE_ORIGINAL_EARLY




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


def dither_line_patches(data: bytes, wait_frames: int = FADE_LINE_DEFAULT_WAIT):
    """元のバイト列から前期ロム用か後期ロム用かを選ぶ。合わなければ None。"""
    early_code = _build_fade_line_code(wait_frames, is_late=False)
    late_code = _build_fade_line_code(wait_frames, is_late=True)
    candidates = (
        [
            (0xAA4B, _LINE_ORIGINAL_EARLY, early_code,
             f"AA4BH: 8ラインごとのフェード処理 (1ステップ{wait_frames}フレーム・計{wait_frames * 8}フレーム) を置く（前期ロム）"),
            (0xAE41, bytes.fromhex("78329FDC"), bytes.fromhex("C3CEAA00"),
             "AE41H: お店などから戻るときに黒ラインのフェードアウトを挟む（前期ロム）"),
            (0xAF59, bytes.fromhex("C5CD55AF"), bytes.fromhex("C3C2AA00"),
             "AF59H: メニュー等から戻るときに黒ラインのフェードアウトを挟む（前期ロム）"),
            (0xAF73, bytes.fromhex("D9E5D5"), bytes.fromhex("C34FAA"),
             "AF73H: ディザフェードインを8ラインごとの転送に置き換える（前期ロム）"),
        ],
        [
            (0xAA4B, _LINE_ORIGINAL_LATE, late_code,
             f"AA4BH: 8ラインごとのフェード処理 (1ステップ{wait_frames}フレーム・計{wait_frames * 8}フレーム) を置く（後期ロム）"),
            (0xAE1B, bytes.fromhex("78329FDC"), bytes.fromhex("C3CEAA00"),
             "AE1BH: お店などから戻るときに黒ラインのフェードアウトを挟む（後期ロム）"),
            (0xAF33, bytes.fromhex("C5CD2FAF"), bytes.fromhex("C3C2AA00"),
             "AF33H: メニュー等から戻るときに黒ラインのフェードアウトを挟む（後期ロム）"),
            (0xAF4D, bytes.fromhex("D9E5D5"), bytes.fromhex("C34FAA"),
             "AF4DH: ディザフェードインを8ラインごとの転送に置き換える（後期ロム）"),
        ],
    )
    for patches in candidates:
        if all(
            bytes(data[offset(address):offset(address) + len(original)]) == original
            for address, original, _, _ in patches
        ):
            return patches
    return None


# エリア移動時の疑似スクロール表示処理 (バンク14 7600H〜)。
# 固定エントリ:
#   7600H: 疑似スクロール本体 (移動方向でなければ一括転送へジャンプ)
#   7603H: DISSCR フック (エリア移動時は画面表示を止めない)
#   760AH: 主人公非表示フック (エリア移動時は主人公を隠さない)
# 4bpp(SCREEN7)での逆順転送(DIX=1/DIY=1)の制約・互換環境差・ラスタ逆行を避けるため
# DIX=0/DIY=0 のみを使用し、下移動は1回一括HMMM、上・左・右移動は移動量(帯幅)単位の
# 分割HMMMで実行する。VDP完了待ちはコマンド発行直前のみに整理しCPU処理と並列化する。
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


def scroll_patches(data: bytes, stages: int = 5, fast_scroll: bool = False, h_strip: bool = False):
    """疑似スクロールの変更箇所を返す。合わなければ None。

    変更箇所は (ファイル内オフセット, 元のバイト列, 書き換えるバイト列, 説明)。
    """
    bank14 = 14 * 0x2000 + (0x7600 - 0x6000)
    fast_note = "・横短冊転送" if h_strip else ""
    if fast_scroll:
        fast_note += "・スプライトOFF高速化"
    r45_orig = bytes.fromhex("AFED793EADED79")
    r45_skip = bytes.fromhex("18050000000000")
    for hook, disscr, hidecall, hideorig, original, bulk_copy, hide_hero, spot_mask, b80d in (
        (0xAE71, 0xAE66, 0xAE6B, bytes.fromhex("CD7EB9"),
         bytes.fromhex("CD00B0"), 0xB000, 0xB97E, 0xB12F, 0xB833),
        (0xAE4B, 0xAE40, 0xAE45, bytes.fromhex("CD58B9"),
         bytes.fromhex("CDDAAF"), 0xAFDA, 0xB958, 0xB109, 0xB80D),
    ):
        code = _build_scroll_code(bulk_copy, hide_hero, spot_mask, stages, fast_scroll, h_strip)
        candidate = [
            (bank14, bytes(len(code)), code,
             f"バンク14 7600H: 疑似スクロールの処理 ({stages}段階・1段階{SCROLL_STAGE_WAIT[stages]}フレーム{fast_note}) を置く"),
            (offset(hook), original, bytes.fromhex("CD0076"),
             f"{hook:04X}H: エリア移動時の画面転送を疑似スクロールへ変更する"),
            (offset(disscr), bytes.fromhex("CD4100"), bytes.fromhex("CD0376"),
             f"{disscr:04X}H: エリア移動時は画面表示を止めない"),
            (offset(hidecall), hideorig, bytes.fromhex("CD0A76"),
             f"{hidecall:04X}H: エリア移動時は主人公を隠さない"),
        ]
        candidate.extend([
            (offset(0xA613), r45_orig, r45_skip,
             "A613H: VRAM処理の R#45=00H リセットを省略する (DIX/DIY 保持)"),
            (offset(b80d), r45_orig, r45_skip,
             f"{b80d:04X}H: VRAM処理の R#45=00H リセットを省略する (DIX/DIY 保持)"),
        ])
        if all(
            bytes(data[pos:pos + len(orig)]) == orig
            for pos, orig, _, _ in candidate
        ):
            return candidate
    return None


def _reorder_argv(argv: list[str]) -> list[str]:
    """オプションと位置引数が混在しても argparse が解釈できるよう整理する。"""
    value_opts = {"-o", "--output", "--fade-line-wait"}
    opts: list[str] = []
    pos: list[str] = []
    tail: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            tail = argv[i:]
            break
        if a in value_opts:
            opts.append(a)
            if i + 1 < len(argv):
                opts.append(argv[i + 1])
                i += 2
            else:
                i += 1
        elif a.startswith("-"):
            opts.append(a)
            i += 1
        else:
            pos.append(a)
            i += 1
    return opts + pos + tail


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("rom", help="元のROMファイル")
    parser.add_argument(
        "output_file",
        nargs="?",
        default=None,
        metavar="output",
        help="出力ファイル名（省略時は元ファイル名に自動でサフィックスを付与）",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dither-cut", action="store_true",
                      help="ディザフェードをカットする版を作る")
    mode.add_argument("--dither-line", action="store_true",
                      help="MSX1版と同じ8ラインごとのフェード版を作る（既定）")
    parser.add_argument("--fade-line-wait", type=int, default=None, metavar="N",
                        help=f"ラインフェードの1ステップあたりのウェイトフレーム数 ({FADE_LINE_WAIT_MIN}〜{FADE_LINE_WAIT_MAX}、既定: {FADE_LINE_DEFAULT_WAIT})")
    scroll_mode = parser.add_mutually_exclusive_group()
    scroll_mode.add_argument("--scroll", action="store_true",
                             help="エリア移動時に5段階の疑似スクロール表示にする (横64ピクセル×5回、縦32ピクセル×5回)")
    scroll_mode.add_argument("--scroll3", action="store_true",
                             help="エリア移動時に3段階の疑似スクロール表示にする (横112・112・96ピクセル、縦56・56・48ピクセル)")
    scroll_mode.add_argument("--scroll4", action="store_true",
                             help="エリア移動時に4段階の疑似スクロール表示にする (横80ピクセル×4回、縦40ピクセル×4回)")
    scroll_mode.add_argument("--scroll5", action="store_true",
                             help="エリア移動時に5段階の疑似スクロール表示にする (--scroll と同じ)")
    scroll_mode.add_argument("--scroll10", action="store_true",
                             help="エリア移動時に10段階の疑似スクロール表示にする (横32ピクセル×10回、縦16ピクセル×10回)")
    scroll_mode.add_argument("--scroll20", action="store_true",
                             help="エリア移動時に20段階の疑似スクロール表示にする (横16ピクセル×20回、縦8ピクセル×20回)")
    parser.add_argument("--fast-scroll", action="store_true",
                        help="スクロール中のみスプライト描画を一時OFFにして転送を高速化する (単独指定時は5段階スクロールを有効化)")
    transfer_mode = parser.add_mutually_exclusive_group()
    transfer_mode.add_argument("--bulk-scroll", action="store_true",
                               help="左右スクロールのずらし転送も一括 HMMM にする（デフォルト、単独指定時は5段階スクロールを有効化）")
    transfer_mode.add_argument("--h-strip", action="store_true",
                               help="左右スクロールのずらし転送のみ短冊分割 HMMM にする (単独指定時は5段階スクロールを有効化)")
    parser.add_argument("-o", "--output", help="出力ファイル名（第2位置引数の互換オプション）")
    parser.add_argument("--force", action="store_true",
                        help="出力先が既にあっても上書きする")
    args = parser.parse_args(_reorder_argv(sys.argv[1:]))

    if args.output_file and args.output:
        print("エラー: 出力ファイル名は第2位置引数と -o/--output の両方には指定できません",
              file=sys.stderr)
        return 1

    src = Path(args.rom)
    data = bytearray(src.read_bytes())
    if len(data) != 512 * 1024:
        print(f"エラー: ROMの大きさが512KBではありません（{len(data)}バイト）", file=sys.stderr)
        return 1

    if args.dither_cut and args.fade_line_wait is not None:
        print("エラー: --fade-line-wait は --dither-cut と同時に指定できません", file=sys.stderr)
        return 1
    fade_wait = FADE_LINE_DEFAULT_WAIT if args.fade_line_wait is None else args.fade_line_wait
    if not (FADE_LINE_WAIT_MIN <= fade_wait <= FADE_LINE_WAIT_MAX):
        print(f"エラー: --fade-line-wait は {FADE_LINE_WAIT_MIN}〜{FADE_LINE_WAIT_MAX} の範囲で指定してください: {fade_wait}", file=sys.stderr)
        return 1
    if args.dither_cut:
        dither = dither_cut_patches(data)
    else:
        dither = dither_line_patches(data, fade_wait)
    if dither is None:
        print(
            "エラー: ディザフェードの変更箇所の元のバイト列が、"
            "前期ロム用にも後期ロム用にも一致しません。書き出しません。",
            file=sys.stderr,
        )
        return 1
    patches = [(offset(address), original, replacement, desc)
               for address, original, replacement, desc in dither]
    explicit_stages = (args.scroll3 or args.scroll4 or args.scroll5 or
                       args.scroll10 or args.scroll20)
    stages = (5 if args.scroll or args.scroll5 else 3 if args.scroll3 else
              4 if args.scroll4 else 10 if args.scroll10 else
              20 if args.scroll20 else 5 if (args.fast_scroll or args.bulk_scroll or args.h_strip) else 0)
    if stages:
        scroll = scroll_patches(data, stages, args.fast_scroll, args.h_strip)
        if scroll is None:
            print(
                "エラー: 疑似スクロールの変更箇所の元のバイト列が一致しません。"
                "書き出しません。",
                file=sys.stderr,
            )
            return 1
        patches = patches + scroll
    for pos, original, replacement, _ in patches:
        actual = bytes(data[pos:pos + len(original)])
        if actual != original:
            print(
                f"エラー: ファイル内オフセット {pos:05X}H の元のバイト列が一致しません"
                f"（期待 {original.hex(' ')} / 実際 {actual.hex(' ')}）。書き出しません。",
                file=sys.stderr,
            )
            return 1

    for pos, _, replacement, description in patches:
        data[pos:pos + len(replacement)] = replacement
        print(description)

    out_arg = args.output_file or args.output
    if out_arg:
        dst = Path(out_arg)
    else:
        suffix = "_dither_cut" if args.dither_cut else "_dither_line"
        if not args.dither_cut and args.fade_line_wait is not None and args.fade_line_wait != FADE_LINE_DEFAULT_WAIT:
            suffix += f"_w{args.fade_line_wait}"
        if args.scroll or ((args.fast_scroll or args.bulk_scroll or args.h_strip) and not explicit_stages):
            suffix += "_scroll"
        elif stages:
            suffix += f"_scroll{stages}"
        if args.h_strip:
            suffix += "_hstrip"
        if args.fast_scroll:
            suffix += "_fast"
        dst = src.with_name(src.stem + suffix + src.suffix)
    if dst.resolve() == src.resolve():
        print("エラー: 出力先に元のROMと同じファイルは指定できません。", file=sys.stderr)
        return 1
    if dst.exists() and not args.force:
        print(f"エラー: {dst} は既にあります。上書きする場合は --force を付けてください。",
              file=sys.stderr)
        return 1
    dst.write_bytes(data)
    print(f"書き出しました: {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
