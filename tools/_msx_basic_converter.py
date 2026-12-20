#!/usr/bin/env python3
"""
MSX-BASIC Converter (*.ASC <-> *.BAS)

MSX-BASICのASCIIセーブ形式 (*.ASC) と中間コード形式 (*.BAS) を相互変換します。
  - モード: ANK (デフォルト) / KANJI (-k) / RAW (-r, 無変換バイナリ透過)
  - 行番号: 通常 (0x0E) / アドレス解決済み (--resolve-lines / --ptr, 0x0D)
  - ROM化対応: 先頭アドレス指定 (--start-addr), ヘッダ除去 (--no-header)
"""

from __future__ import annotations

import argparse
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# =============================================================================
# MSX-BASIC トークンテーブル (MSX-BASIC 1.0 / 2.0 / 3.0 / DISK-BASIC)
# =============================================================================

SINGLE_BYTE_TOKENS: Dict[str, bytes] = {
    "END": b"\x81",
    "FOR": b"\x82",
    "NEXT": b"\x83",
    "DATA": b"\x84",
    "INPUT": b"\x85",
    "DIM": b"\x86",
    "READ": b"\x87",
    "LET": b"\x88",
    "GOTO": b"\x89",
    "RUN": b"\x8A",
    "IF": b"\x8B",
    "RESTORE": b"\x8C",
    "GOSUB": b"\x8D",
    "RETURN": b"\x8E",
    "REM": b"\x8F",
    "STOP": b"\x90",
    "PRINT": b"\x91",
    "CLEAR": b"\x92",
    "LIST": b"\x93",
    "NEW": b"\x94",
    "ON": b"\x95",
    "WAIT": b"\x96",
    "DEF": b"\x97",
    "POKE": b"\x98",
    "CONT": b"\x99",
    "CSAVE": b"\x9A",
    "CLOAD": b"\x9B",
    "OUT": b"\x9C",
    "LPRINT": b"\x9D",
    "LLIST": b"\x9E",
    "CLS": b"\x9F",
    "WIDTH": b"\xA0",
    "ELSE": b"\x3A\xA1",  # ELSE は 3A A1 の2バイト
    "TRON": b"\xA2",
    "TROFF": b"\xA3",
    "SWAP": b"\xA4",
    "ERASE": b"\xA5",
    "ERROR": b"\xA6",
    "RESUME": b"\xA7",
    "DELETE": b"\xA8",
    "AUTO": b"\xA9",
    "RENUM": b"\xAA",
    "DEFSTR": b"\xAB",
    "DEFINT": b"\xAC",
    "DEFSNG": b"\xAD",
    "DEFDBL": b"\xAE",
    "LINE": b"\xAF",
    "OPEN": b"\xB0",
    "FIELD": b"\xB1",
    "GET": b"\xB2",
    "PUT": b"\xB3",
    "CLOSE": b"\xB4",
    "LOAD": b"\xB5",
    "MERGE": b"\xB6",
    "FILES": b"\xB7",
    "LSET": b"\xB8",
    "RSET": b"\xB9",
    "SAVE": b"\xBA",
    "LFILES": b"\xBB",
    "CIRCLE": b"\xBC",
    "COLOR": b"\xBD",
    "DRAW": b"\xBE",
    "PAINT": b"\xBF",
    "BEEP": b"\xC0",
    "PLAY": b"\xC1",
    "PSET": b"\xC2",
    "PRESET": b"\xC3",
    "SOUND": b"\xC4",
    "SCREEN": b"\xC5",
    "VPOKE": b"\xC6",
    "SPRITE": b"\xC7",
    "VDP": b"\xC8",
    "BASE": b"\xC9",
    "CALL": b"\xCA",
    "TIME": b"\xCB",
    "KEY": b"\xCC",
    "MAX": b"\xCD",
    "MOTOR": b"\xCE",
    "BLOAD": b"\xCF",
    "BSAVE": b"\xD0",
    "DSKO$": b"\xD1",
    "SET": b"\xD2",
    "NAME": b"\xD3",
    "KILL": b"\xD4",
    "IPL": b"\xD5",
    "COPY": b"\xD6",
    "CMD": b"\xD7",
    "LOCATE": b"\xD8",
    "TO": b"\xD9",
    "THEN": b"\xDA",
    "TAB(": b"\xDB",
    "STEP": b"\xDC",
    "USR": b"\xDD",
    "FN": b"\xDE",
    "SPC(": b"\xDF",
    "NOT": b"\xE0",
    "ERL": b"\xE1",
    "ERR": b"\xE2",
    "STRING$": b"\xE3",
    "USING": b"\xE4",
    "INSTR": b"\xE5",
    "VARPTR": b"\xE7",
    "CSRLIN": b"\xE8",
    "ATTR$": b"\xE9",
    "DSKI$": b"\xEA",
    "OFF": b"\xEB",
    "INKEY$": b"\xEC",
    "POINT": b"\xED",
    "AND": b"\xF6",
    "OR": b"\xF7",
    "XOR": b"\xF8",
    "EQV": b"\xF9",
    "IMP": b"\xFA",
    "MOD": b"\xFB",
}

DOUBLE_BYTE_TOKENS: Dict[str, bytes] = {
    "LEFT$": b"\xFF\x81",
    "RIGHT$": b"\xFF\x82",
    "MID$": b"\xFF\x83",
    "SGN": b"\xFF\x84",
    "INT": b"\xFF\x85",
    "ABS": b"\xFF\x86",
    "SQR": b"\xFF\x87",
    "RND": b"\xFF\x88",
    "SIN": b"\xFF\x89",
    "LOG": b"\xFF\x8A",
    "EXP": b"\xFF\x8B",
    "COS": b"\xFF\x8C",
    "TAN": b"\xFF\x8D",
    "ATN": b"\xFF\x8E",
    "FRE": b"\xFF\x8F",
    "INP": b"\xFF\x90",
    "POS": b"\xFF\x91",
    "LEN": b"\xFF\x92",
    "STR$": b"\xFF\x93",
    "VAL": b"\xFF\x94",
    "ASC": b"\xFF\x95",
    "CHR$": b"\xFF\x96",
    "PEEK": b"\xFF\x97",
    "VPEEK": b"\xFF\x98",
    "SPACE$": b"\xFF\x99",
    "OCT$": b"\xFF\x9A",
    "HEX$": b"\xFF\x9B",
    "LPOS": b"\xFF\x9C",
    "BIN$": b"\xFF\x9D",
    "CINT": b"\xFF\x9E",
    "CSNG": b"\xFF\x9F",
    "CDBL": b"\xFF\xA0",
    "FIX": b"\xFF\xA1",
    "STICK": b"\xFF\xA2",
    "STRIG": b"\xFF\xA3",
    "PDL": b"\xFF\xA4",
    "PAD": b"\xFF\xA5",
    "DSKF": b"\xFF\xA6",
    "FPOS": b"\xFF\xA7",
    "CVI": b"\xFF\xA8",
    "CVS": b"\xFF\xA9",
    "CVD": b"\xFF\xAA",
    "EOF": b"\xFF\xAB",
    "LOC": b"\xFF\xAC",
    "LOF": b"\xFF\xAD",
    "MKI$": b"\xFF\xAE",
    "MKS$": b"\xFF\xAF",
    "MKD$": b"\xFF\xB0",
}

OPERATOR_TOKENS: Dict[str, bytes] = {
    ">": b"\xEE",
    "=": b"\xEF",
    "<": b"\xF0",
    "+": b"\xF1",
    "-": b"\xF2",
    "*": b"\xF3",
    "/": b"\xF4",
    "^": b"\xF5",
    "\\": b"\xFC",
}

ALL_WORD_TOKENS: Dict[str, bytes] = {**SINGLE_BYTE_TOKENS, **DOUBLE_BYTE_TOKENS}
SORTED_WORD_TOKENS: List[Tuple[str, bytes]] = sorted(
    ALL_WORD_TOKENS.items(), key=lambda kv: len(kv[0]), reverse=True
)

REV_SINGLE_TOKENS: Dict[int, str] = {
    v[0]: k for k, v in SINGLE_BYTE_TOKENS.items() if len(v) == 1
}
REV_SINGLE_TOKENS[0xA1] = "ELSE"
REV_SINGLE_TOKENS[0xE6] = "'"
for _op, _code in OPERATOR_TOKENS.items():
    REV_SINGLE_TOKENS[_code[0]] = _op

REV_DOUBLE_TOKENS: Dict[int, str] = {
    v[1]: k for k, v in DOUBLE_BYTE_TOKENS.items()
}

LINENUM_MULTI_TOKENS = {
    "GOTO", "GOSUB", "LIST", "LLIST", "DELETE", "AUTO", "RENUM",
}
LINENUM_SINGLE_TOKENS = {
    "THEN", "ELSE", "RESTORE", "RESUME", "RETURN", "RUN",
}

# 改行分割用（0x85 等の非ASCII制御文字で誤分割しないよう CRLF/LF/CR のみ）
LINE_SPLIT_RE = re.compile(r"\r\n|\n|\r")


# =============================================================================
# 文字コード変換テーブル (ANK / KANJI / RAW)
# =============================================================================

GRAPHIC_CHARS: List[Tuple[int, str]] = [
    (0x41, "月"), (0x42, "火"), (0x43, "水"), (0x44, "木"),
    (0x45, "金"), (0x46, "土"), (0x47, "日"), (0x48, "年"),
    (0x49, "円"), (0x4A, "時"), (0x4B, "分"), (0x4C, "秒"),
    (0x4D, "百"), (0x4E, "千"), (0x4F, "万"), (0x50, "π"),
    (0x51, "┴"), (0x52, "┬"), (0x53, "┤"), (0x54, "├"),
    (0x55, "┼"), (0x56, "│"), (0x57, "─"), (0x58, "┌"),
    (0x59, "┐"), (0x5A, "└"), (0x5B, "┘"), (0x5C, "×"),
    (0x5D, "大"), (0x5E, "中"), (0x5F, "小"),
]
REV_GRAPHIC_CHARS: Dict[int, str] = {code: ch for code, ch in GRAPHIC_CHARS}

HIRA_DAKUTEN: Dict[str, str] = {
    "が": "か", "ぎ": "き", "ぐ": "く", "げ": "け", "ご": "こ",
    "ざ": "さ", "じ": "し", "ず": "す", "ぜ": "せ", "ぞ": "そ",
    "だ": "た", "ぢ": "ち", "づ": "つ", "で": "て", "ど": "と",
    "ば": "は", "び": "ひ", "ぶ": "ふ", "べ": "へ", "ぼ": "ほ",
    "ゔ": "う",
}
HIRA_HANDAKUTEN: Dict[str, str] = {
    "ぱ": "は", "ぴ": "ひ", "ぷ": "ふ", "ぺ": "へ", "ぽ": "ほ",
}
KATA_DAKUTEN: Dict[str, str] = {
    "ガ": "カ", "ギ": "キ", "グ": "ク", "ゲ": "ケ", "ゴ": "コ",
    "ザ": "サ", "ジ": "シ", "ズ": "ス", "ゼ": "セ", "ゾ": "ソ",
    "ダ": "タ", "ヂ": "チ", "ヅ": "ツ", "デ": "テ", "ド": "ト",
    "バ": "ハ", "ビ": "ヒ", "ブ": "フ", "ベ": "ヘ", "ボ": "ホ",
    "ヴ": "ウ", "ヷ": "ワ", "ヺ": "ヲ",
}
KATA_HANDAKUTEN: Dict[str, str] = {
    "パ": "ハ", "ピ": "ヒ", "プ": "フ", "ペ": "ヘ", "ポ": "ホ",
}

REV_DAKUTEN: Dict[str, str] = {
    **{base: voiced for voiced, base in HIRA_DAKUTEN.items()},
    **{base: voiced for voiced, base in KATA_DAKUTEN.items()},
}
REV_HANDAKUTEN: Dict[str, str] = {
    **{base: semi for semi, base in HIRA_HANDAKUTEN.items()},
    **{base: semi for semi, base in KATA_HANDAKUTEN.items()},
}

ZENKAKU_KANA_SEQ = (
    "。「」、・ヲァィゥェォャュョッー"
    "アイウエオカキクケコサシスセソ"
    "タチツテトナニヌネノハヒフヘホ"
    "マミムメモヤユヨラリルレロワン゛゜"
)

HANKAKU_TO_ZENKAKU_KANA: Dict[str, str] = {
    chr(0xFF61 + i): ch for i, ch in enumerate(ZENKAKU_KANA_SEQ)
}

HALFWIDTH_ASCII_SYMBOLS_TO_FULL: Dict[str, str] = {
    "!": "！", '"': "”", "#": "＃", "$": "＄", "%": "％", "&": "＆",
    "'": "’", "(": "（", ")": "）", "*": "＊", "+": "＋", ",": "，",
    "-": "－", ".": "．", "/": "／", ":": "：", ";": "；", "<": "＜",
    "=": "＝", ">": "＞", "?": "？", "@": "＠", "[": "［", "\\": "￥",
    "]": "］", "^": "＾", "_": "＿", "`": "｀", "{": "｛", "|": "｜",
    "}": "｝", "~": "～",
}


def _build_ank_tables() -> Tuple[Dict[str, bytes], Dict[int, str]]:
    enc: Dict[str, bytes] = {}
    dec: Dict[int, str] = {}

    for c in range(0x20, 0x7F):
        ch = chr(c)
        enc[ch] = bytes([c])
        dec[c] = ch

    enc["　"] = b"\x20"
    for c in range(0x21, 0x7F):
        enc[chr(c - 0x20 + 0xFF00)] = bytes([c])

    enc.update({
        "¥": b"\x5C", "￥": b"\x5C", "〜": b"\x7E",
        "−": b"\x2D", "‐": b"\x2D", "–": b"\x2D", "—": b"\x2D", "―": b"\x2D",
        "‘": b"\x27", "’": b"\x27", "“": b"\x22", "”": b"\x22",
    })

    suits = [(0x80, "♠"), (0x81, "♥"), (0x82, "♣"), (0x83, "♦"), (0x84, "○"), (0x85, "●")]
    for code, ch in suits:
        enc[ch] = bytes([code])
        dec[code] = ch
    enc.update({"♤": b"\x80", "♡": b"\x81", "♧": b"\x82", "♢": b"\x83", "〇": b"\x84"})

    hiragana_map = [
        (0x86, "をぁぃぅぇぉゃゅょっ"),
        (0x91, "あいうえおかきくけこさしすせそ"),
        (0xE0, "たちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん"),
    ]
    for start_code, chars in hiragana_map:
        for i, ch in enumerate(chars):
            code = start_code + i
            enc[ch] = bytes([code])
            dec[code] = ch

    for voiced, base in HIRA_DAKUTEN.items():
        enc[voiced] = enc[base] + b"\xDE"
    for semi, base in HIRA_HANDAKUTEN.items():
        enc[semi] = enc[base] + b"\xDF"

    for i, ch in enumerate(ZENKAKU_KANA_SEQ):
        code = 0xA1 + i
        enc[ch] = bytes([code])
        enc[chr(0xFF61 + i)] = bytes([code])
        dec[code] = ch

    for voiced, base in KATA_DAKUTEN.items():
        enc[voiced] = enc[base] + b"\xDE"
    for semi, base in KATA_HANDAKUTEN.items():
        enc[semi] = enc[base] + b"\xDF"

    for code, ch in GRAPHIC_CHARS:
        enc[ch] = bytes([0x01, code])
    enc.update({
        "┻": b"\x01\x51", "┳": b"\x01\x52", "┫": b"\x01\x53", "┣": b"\x01\x54",
        "╋": b"\x01\x55", "┃": b"\x01\x56", "━": b"\x01\x57", "┏": b"\x01\x58",
        "┓": b"\x01\x59", "┗": b"\x01\x5A", "┛": b"\x01\x5B", "╳": b"\x01\x5C",
    })

    return enc, dec


ANK_ENCODE_MAP, ANK_DECODE_MAP = _build_ank_tables()

KANJI_NORMALIZE_MAP: Dict[str, str] = {
    "\u301C": "\uFF5E",  # 〜 -> ～
    "\u2212": "\uFF0D",  # − -> －
    "\u2016": "\u2225",  # ‖ -> ∥
    "\u2014": "\u2015",  # — -> ―
    "\u00A2": "\uFFE0",  # ¢ -> ￠
    "\u00A3": "\uFFE1",  # £ -> ￡
    "\u00AC": "\uFFE2",  # ¬ -> ￢
    "╳": "×",
    "〇": "○",
    "♦": "◆",
    "♢": "◇",
    "¥": "￥",
}


def decode_msx_ank_bytes(data: bytes) -> str:
    """MSX-ANKバイト列をUnicode文字列へ変換"""
    out: List[str] = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == 0x01 and i + 1 < n and data[i + 1] in REV_GRAPHIC_CHARS:
            out.append(REV_GRAPHIC_CHARS[data[i + 1]])
            i += 2
            continue
        if b < 0x20:
            out.append(chr(b))
            i += 1
            continue

        ch = ANK_DECODE_MAP.get(b)
        if ch is not None:
            if i + 1 < n:
                nxt = data[i + 1]
                if nxt == 0xDE and ch in REV_DAKUTEN:
                    out.append(REV_DAKUTEN[ch])
                    i += 2
                    continue
                if nxt == 0xDF and ch in REV_HANDAKUTEN:
                    out.append(REV_HANDAKUTEN[ch])
                    i += 2
                    continue
            out.append(ch)
        else:
            out.append(f"\\x{b:02X}")
        i += 1

    return "".join(out)


def decode_msx_kanji_bytes(data: bytes) -> str:
    """MSX漢字モード（Shift_JIS / CP932）バイト列をUnicode文字列へ変換"""
    out: List[str] = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b == 0x01 and i + 1 < n and data[i + 1] in REV_GRAPHIC_CHARS:
            out.append(REV_GRAPHIC_CHARS[data[i + 1]])
            i += 2
            continue

        if ((0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC)) and i + 1 < n:
            b2 = data[i + 1]
            if (0x40 <= b2 <= 0x7E) or (0x80 <= b2 <= 0xFC):
                try:
                    out.append(bytes([b, b2]).decode("cp932"))
                    i += 2
                    continue
                except UnicodeDecodeError:
                    pass

        if b < 0x80:
            out.append(chr(b))
        else:
            try:
                out.append(bytes([b]).decode("cp932"))
            except UnicodeDecodeError:
                out.append(f"\\x{b:02X}")
        i += 1

    return "".join(out)


def normalize_for_kanji_mode(text: str, fullwidth_symbols: bool = False) -> str:
    """KANJIモード用に半角カナ・半角カナ記号・MSXグラフィック文字を全角化"""
    out: List[str] = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]
        cp = ord(ch)

        if cp == 0x01 and i + 1 < n and ord(text[i + 1]) in REV_GRAPHIC_CHARS:
            out.append(REV_GRAPHIC_CHARS[ord(text[i + 1])])
            i += 2
            continue

        if ch in HANKAKU_TO_ZENKAKU_KANA:
            base = HANKAKU_TO_ZENKAKU_KANA[ch]
            if i + 1 < n:
                nxt = text[i + 1]
                if nxt in ("\uFF9E", "゛", "\u3099") and base in REV_DAKUTEN:
                    out.append(REV_DAKUTEN[base])
                    i += 2
                    continue
                if nxt in ("\uFF9F", "゜", "\u309A") and base in REV_HANDAKUTEN:
                    out.append(REV_HANDAKUTEN[base])
                    i += 2
                    continue
            out.append(base)
            i += 1
            continue

        if i + 1 < n:
            nxt = text[i + 1]
            if nxt in ("\uFF9E", "\u3099") and ch in REV_DAKUTEN:
                out.append(REV_DAKUTEN[ch])
                i += 2
                continue
            if nxt in ("\uFF9F", "\u309A") and ch in REV_HANDAKUTEN:
                out.append(REV_HANDAKUTEN[ch])
                i += 2
                continue

        if fullwidth_symbols and ch in HALFWIDTH_ASCII_SYMBOLS_TO_FULL:
            out.append(HALFWIDTH_ASCII_SYMBOLS_TO_FULL[ch])
            i += 1
            continue

        out.append(KANJI_NORMALIZE_MAP.get(ch, ch))
        i += 1

    return "".join(out)


def encode_text_segment(
    text: str,
    mode: str,
    line_num: int,
    strict: bool = False,
    fullwidth_symbols: bool = False,
) -> bytes:
    """文字列リテラル・コメント・DATA部を指定モードのMSXバイト列へ変換"""
    # RAWモード: 1バイトも変換せず latin-1 経由で生バイト列へ戻す
    if mode == "raw":
        raw_bytes = text.encode("latin-1")
        if b"\x00" in raw_bytes:
            msg = f"Line {line_num}: RAWモードの行内に NULバイト(0x00) が含まれています（MSX-BASICの行終端と衝突します）"
            if strict:
                raise ValueError(msg)
            print(f"Warning: {msg}", file=sys.stderr)
        return raw_bytes

    out = bytearray()
    if mode == "kanji":
        text = normalize_for_kanji_mode(text, fullwidth_symbols=fullwidth_symbols)

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        cp = ord(ch)

        if 0x01 <= cp <= 0x1F:
            out.append(cp)
            if cp == 0x01 and i + 1 < n and 0x40 <= ord(text[i + 1]) <= 0x5F:
                out.append(ord(text[i + 1]))
                i += 2
                continue
            i += 1
            continue

        if mode == "ank":
            mapped = ANK_ENCODE_MAP.get(ch)
            if mapped is not None:
                out.extend(mapped)
            else:
                msg = f"Line {line_num}: ANKモードで変換できない文字 {ch!r} (U+{cp:04X})"
                if strict:
                    raise ValueError(msg)
                print(f"Warning: {msg} -> '?' に置換しました", file=sys.stderr)
                out.append(ord("?"))

        elif mode == "kanji":
            try:
                out.extend(ch.encode("cp932"))
            except UnicodeEncodeError:
                msg = f"Line {line_num}: KANJI(Shift_JIS)モードで変換できない文字 {ch!r} (U+{cp:04X})"
                if strict:
                    raise ValueError(msg)
                print(f"Warning: {msg} -> '？' に置換しました", file=sys.stderr)
                out.extend("？".encode("cp932"))
        else:
            raise ValueError(f"Unknown mode: {mode}")

        i += 1

    return bytes(out)


# =============================================================================
# 数値エンコード / デコード (MSX BCD浮動小数点数)
# =============================================================================

def encode_bcd_float(num_str: str, double: bool, line_num: int) -> bytes:
    """MSX-BASIC Math-Pack 形式のBCD浮動小数点数をエンコードする"""
    dec_str = num_str.upper().replace("D", "E")
    val = Decimal(dec_str)
    if val < 0:
        val = -val

    prefix = b"\x1F" if double else b"\x1D"
    digits = 14 if double else 6
    mantissa_bytes = digits // 2

    if val == 0:
        return prefix + bytes(1 + mantissa_bytes)

    exp = val.adjusted() + 1
    scaled = val.scaleb(digits - exp)
    rounded = int(scaled.to_integral_value(rounding=ROUND_HALF_UP))

    if rounded >= 10 ** digits:
        rounded //= 10
        exp += 1

    if exp < -63:
        return prefix + bytes(1 + mantissa_bytes)
    if exp > 63:
        raise ValueError(f"Line {line_num}: 浮動小数点オーバーフロー: {num_str}")

    exp_byte = 0x40 + exp
    digit_str = f"{rounded:0{digits}d}"

    res = bytearray(prefix)
    res.append(exp_byte)
    for j in range(0, digits, 2):
        res.append((int(digit_str[j]) << 4) | int(digit_str[j + 1]))

    return bytes(res)


def decode_bcd_float(data: bytes, double: bool) -> str:
    """MSX-BASIC Math-Pack 形式のBCD浮動小数点数をテキストに復元する"""
    exp_byte = data[0]
    if exp_byte == 0:
        return "0#" if double else "0!"

    is_neg = bool(exp_byte & 0x80)
    exp = (exp_byte & 0x7F) - 0x40

    digits_list: List[str] = []
    for b in data[1:]:
        digits_list.append(str((b >> 4) & 0x0F))
        digits_list.append(str(b & 0x0F))

    sig = "".join(digits_list).rstrip("0")
    if not sig:
        return "0#" if double else "0!"

    max_digits = 14 if double else 6
    sign = "-" if is_neg else ""

    if exp >= len(sig) and exp <= max_digits:
        body = sig + ("0" * (exp - len(sig)))
        if double:
            suffix = "#" if len(body) <= 6 else ""
        else:
            suffix = "!" if int(body) <= 32767 else ""
        return f"{sign}{body}{suffix}"

    if 0 < exp < len(sig):
        body = f"{sig[:exp]}.{sig[exp:]}"
        suffix = "#" if (double and len(sig) <= 6) else ""
        return f"{sign}{body}{suffix}"

    if exp <= 0 and (len(sig) - exp) <= max_digits:
        body = "0." + ("0" * (-exp)) + sig
        suffix = "#" if (double and len(sig) <= 6) else ""
        return f"{sign}{body}{suffix}"

    letter = "D" if double else "E"
    mant = sig[0] if len(sig) == 1 else f"{sig[0]}.{sig[1:]}"
    sci_exp = exp - 1
    return f"{sign}{mant}{letter}{sci_exp:+03d}"


def encode_decimal_number(
    raw_num: str,
    suffix: str,
    expect_linenum: bool,
    line_num: int,
) -> Tuple[bytes, Optional[int]]:
    """
    10進数リテラルをMSX-BASIC中間コードへ変換する。
    行番号トークン (0x0E) として出力した場合は (bytes, 参照先行番号) を返す。
    """
    upper = raw_num.upper()
    has_dot = "." in upper
    has_e = "E" in upper
    has_d = "D" in upper

    # 行番号参照 (0x0E + uint16 LE)
    if expect_linenum and not has_dot and not has_e and not has_d and suffix == "":
        val = int(upper)
        if 0 <= val <= 65529:
            return b"\x0E" + val.to_bytes(2, "little"), val

    if suffix == "%":
        if has_dot or has_e or has_d:
            val = int(Decimal(upper.replace("D", "E")).to_integral_value(rounding=ROUND_HALF_UP))
        else:
            val = int(upper)
        if not (0 <= val <= 32767):
            raise ValueError(f"Line {line_num}: 整数型(%)の範囲外です: {raw_num}%")
        return b"\x1C" + val.to_bytes(2, "little"), None

    if suffix == "!":
        return encode_bcd_float(upper, double=False, line_num=line_num), None

    if suffix == "#":
        return encode_bcd_float(upper, double=True, line_num=line_num), None

    if has_d:
        return encode_bcd_float(upper, double=True, line_num=line_num), None

    if has_dot or has_e:
        mantissa_part = upper.split("E")[0]
        sig_digits = mantissa_part.replace(".", "").lstrip("0")
        return encode_bcd_float(upper, double=(len(sig_digits) > 6), line_num=line_num), None

    val = int(upper)
    # MSX-BASIC 仕様: 0-10 は 0x11-0x1B (1バイト)、11-255 は 0x0F + 1バイト
    if 0 <= val <= 10:
        return bytes([0x11 + val]), None
    if 11 <= val <= 255:
        return bytes([0x0F, val]), None
    if 256 <= val <= 32767:
        return b"\x1C" + val.to_bytes(2, "little"), None

    sig_digits = upper.lstrip("0")
    return encode_bcd_float(upper, double=(len(sig_digits) > 6), line_num=line_num), None


# =============================================================================
# エンコーダ (.ASC -> .BAS)
# =============================================================================

def _parse_number_literal(text: str, pos: int) -> Tuple[str, str, int]:
    n = len(text)
    i = pos

    while i < n and text[i].isdigit():
        i += 1
    if i < n and text[i] == ".":
        i += 1
        while i < n and text[i].isdigit():
            i += 1
    if i < n and text[i] in ("E", "e", "D", "d"):
        j = i + 1
        if j < n and text[j] in ("+", "-"):
            j += 1
        k = j
        while k < n and text[k].isdigit():
            k += 1
        if k > j:
            i = k

    raw_num = text[pos:i]
    suffix = ""
    if i < n and text[i] in ("%", "!", "#"):
        suffix = text[i]
        i += 1

    return raw_num, suffix, i


def tokenize_line(
    body: str,
    line_num: int,
    mode: str,
    strict: bool = False,
    fullwidth_symbols: bool = False,
) -> Tuple[bytes, List[Tuple[int, int, bool]]]:
    """
    1行分のMSX-BASIC本文を中間コードバイト列へ変換する。
    戻り値:
      - tokenized_bytes: 行本体の中間コード
      - linenum_refs   : [(行内バイトオフセット, 参照先行番号, is_on_error_goto_0), ...]
    """
    out = bytearray()
    linenum_refs: List[Tuple[int, int, bool]] = []
    n = len(body)
    i = 0

    linenum_mode: Optional[str] = None
    after_erl = False
    after_call = False
    # ON ERROR GOTO 0 判定用ステート (0=なし, 1=ERROR直後, 2=ERROR GOTO直後)
    error_goto_state = 0

    while i < n:
        ch = body[i]

        # CALL / _ 直後の拡張ステートメント名
        if after_call:
            if ch in (" ", "\t"):
                out.append(0x20 if ch == " " else 0x09)
                i += 1
                continue
            if ch.isascii() and ch.isalpha():
                while i < n and body[i].isascii() and (body[i].isalnum() or body[i] == "_"):
                    out.append(ord(body[i].upper()))
                    i += 1
                after_call = False
                continue
            after_call = False

        # 文字列リテラル
        if ch == '"':
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            out.append(0x22)
            i += 1
            start = i
            while i < n and body[i] != '"':
                i += 1
            out.extend(
                encode_text_segment(body[start:i], mode, line_num, strict, fullwidth_symbols)
            )
            if i < n and body[i] == '"':
                out.append(0x22)
                i += 1
            continue

        # アポストロフィコメント (' -> 3A 8F E6)
        if ch == "'":
            out.extend(b"\x3A\x8F\xE6")
            out.extend(
                encode_text_segment(body[i + 1 :], mode, line_num, strict, fullwidth_symbols)
            )
            break

        # 空白・タブ (error_goto_state は維持)
        if ch in (" ", "\t"):
            out.append(0x20 if ch == " " else 0x09)
            i += 1
            continue

        # PRINT 省略形 (?)
        if ch == "?":
            out.append(0x91)
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            i += 1
            continue

        # CALL 省略形 (_)
        if ch == "_":
            out.append(0x5F)
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            after_call = True
            i += 1
            continue

        # 基数リテラル (&H / &O / &B / &0-7)
        if ch == "&" and i + 1 < n:
            nxt = body[i + 1].upper()
            if nxt == "H":
                j = i + 2
                while j < n and body[j] in "0123456789ABCDEFabcdef":
                    j += 1
                if j == i + 2:
                    raise ValueError(f"Line {line_num}: 不正な16進定数です: &H")
                val = int(body[i + 2 : j], 16)
                if val > 0xFFFF:
                    raise ValueError(f"Line {line_num}: 16進定数が16bit範囲外です: {body[i:j]}")
                out.append(0x0C)
                out.extend(val.to_bytes(2, "little"))
                linenum_mode = None
                after_erl = False
                error_goto_state = 0
                i = j
                continue

            if nxt == "O":
                j = i + 2
                while j < n and body[j] in "01234567":
                    j += 1
                if j == i + 2:
                    raise ValueError(f"Line {line_num}: 不正な8進定数です: &O")
                val = int(body[i + 2 : j], 8)
                if val > 0xFFFF:
                    raise ValueError(f"Line {line_num}: 8進定数が16bit範囲外です: {body[i:j]}")
                out.append(0x0B)
                out.extend(val.to_bytes(2, "little"))
                linenum_mode = None
                after_erl = False
                error_goto_state = 0
                i = j
                continue

            if nxt == "B":
                j = i + 2
                while j < n and body[j] in "01":
                    j += 1
                out.extend(b"&B")
                out.extend(body[i + 2 : j].encode("ascii"))
                linenum_mode = None
                after_erl = False
                error_goto_state = 0
                i = j
                continue

            if nxt in "01234567":
                j = i + 1
                while j < n and body[j] in "01234567":
                    j += 1
                val = int(body[i + 1 : j], 8)
                if val > 0xFFFF:
                    raise ValueError(f"Line {line_num}: 8進定数が16bit範囲外です: {body[i:j]}")
                out.append(0x0B)
                out.extend(val.to_bytes(2, "little"))
                linenum_mode = None
                after_erl = False
                error_goto_state = 0
                i = j
                continue

        # 10進数値リテラル
        if ch.isdigit() or (ch == "." and i + 1 < n and body[i + 1].isdigit()):
            raw_num, suffix, next_i = _parse_number_literal(body, i)
            tok_offset = len(out)
            num_bytes, ref_ln = encode_decimal_number(
                raw_num, suffix, linenum_mode is not None, line_num
            )
            out.extend(num_bytes)
            if ref_ln is not None:
                is_err_goto_0 = (error_goto_state == 2 and ref_ln == 0)
                linenum_refs.append((tok_offset, ref_ln, is_err_goto_0))
            if linenum_mode == "single":
                linenum_mode = None
            after_erl = False
            error_goto_state = 0
            i = next_i
            continue

        # 予約語 / 変数名
        if ch.isascii() and ch.isalpha():
            upper_slice = body[i : i + 8].upper()
            matched_kw: Optional[str] = None
            matched_tok: Optional[bytes] = None

            for kw, tok in SORTED_WORD_TOKENS:
                if upper_slice.startswith(kw):
                    matched_kw = kw
                    matched_tok = tok
                    break

            if matched_kw is not None and matched_tok is not None:
                out.extend(matched_tok)
                i += len(matched_kw)

                if matched_kw == "REM":
                    out.extend(
                        encode_text_segment(body[i:], mode, line_num, strict, fullwidth_symbols)
                    )
                    break

                if matched_kw == "DATA":
                    data_start = i
                    in_quote = False
                    while i < n:
                        c = body[i]
                        if c == '"':
                            in_quote = not in_quote
                        elif c == ":" and not in_quote:
                            break
                        i += 1
                    out.extend(
                        encode_text_segment(
                            body[data_start:i], mode, line_num, strict, fullwidth_symbols
                        )
                    )
                    linenum_mode = None
                    after_erl = False
                    error_goto_state = 0
                    continue

                if matched_kw == "CALL":
                    after_call = True
                    linenum_mode = None
                    after_erl = False
                    error_goto_state = 0
                    continue

                # ON ERROR GOTO 0 の検出ステート更新
                if matched_kw == "ERROR":
                    error_goto_state = 1
                elif matched_kw == "GOTO" and error_goto_state == 1:
                    error_goto_state = 2
                else:
                    error_goto_state = 0

                if matched_kw in LINENUM_MULTI_TOKENS:
                    linenum_mode = "multi"
                    after_erl = False
                elif matched_kw in LINENUM_SINGLE_TOKENS:
                    linenum_mode = "single"
                    after_erl = False
                elif matched_kw == "ERL":
                    linenum_mode = None
                    after_erl = True
                else:
                    linenum_mode = None
                    after_erl = False
                continue

            # 変数名
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            while i < n and body[i].isascii() and body[i].isalnum():
                out.append(ord(body[i].upper()))
                i += 1
            if i < n and body[i] in ("$", "%", "!", "#"):
                out.append(ord(body[i]))
                i += 1
            continue

        # 演算子トークン
        if ch in OPERATOR_TOKENS:
            out.extend(OPERATOR_TOKENS[ch])
            if after_erl and ch in ("=", "<", ">"):
                linenum_mode = "single"
            elif ch == "-" and linenum_mode == "multi":
                pass
            else:
                linenum_mode = None
                after_erl = False
            error_goto_state = 0
            i += 1
            continue

        # その他記号
        if ch == ",":
            out.append(ord(","))
            if linenum_mode != "multi":
                linenum_mode = None
            after_erl = False
            error_goto_state = 0
            i += 1
            continue

        if ch == ":":
            out.append(0x3A)
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            i += 1
            continue

        if ch.isascii() and 0x20 <= ord(ch) <= 0x7E:
            out.append(ord(ch))
            linenum_mode = None
            after_erl = False
            error_goto_state = 0
            i += 1
            continue

        # 非ASCII文字が命令部に直接現れた場合
        if mode == "raw":
            out.append(ord(ch))
        else:
            msg = f"Line {line_num}: 命令部（文字列・コメント外）に非ASCII文字 {ch!r} (U+{ord(ch):04X}) があります"
            if strict:
                raise ValueError(msg)
            print(f"Warning: {msg}", file=sys.stderr)
            out.extend(encode_text_segment(ch, mode, line_num, strict, fullwidth_symbols))

        linenum_mode = None
        after_erl = False
        error_goto_state = 0
        i += 1

    return bytes(out), linenum_refs


def read_asc_source(path: Path, mode: str, encoding: str = "auto") -> Tuple[str, str]:
    """
    ASCファイルを読み込み、(テキスト, 検出エンコーディング) を返す。
    mode="raw" の場合はエンコード変換を行わず、バイナリを latin-1 で1対1無損失保持する。
    """
    raw = path.read_bytes()

    if mode == "raw":
        # RAWモードではファイル末尾のEOFパディング(0x1A)のみ除去し、途中の生バイトは保護
        raw = raw.rstrip(b"\x1A")
        return raw.decode("latin-1"), "raw-binary"

    eof_idx = raw.find(b"\x1A")
    if eof_idx != -1:
        raw = raw[:eof_idx]

    enc = encoding.lower()
    if enc == "msx":
        return decode_msx_ank_bytes(raw), "msx-ank"

    if enc == "auto":
        if raw.startswith(b"\xEF\xBB\xBF"):
            return raw.decode("utf-8-sig"), "utf-8-sig"
        try:
            return raw.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            pass
        try:
            return raw.decode("cp932"), "cp932"
        except UnicodeDecodeError as e:
            raise ValueError(
                f"文字コードを自動判定できませんでした (生バイナリは -r、実機ANKは -e msx を指定してください): {e}"
            ) from e

    if enc in ("utf-8", "utf8", "utf-8-sig"):
        if raw.startswith(b"\xEF\xBB\xBF"):
            return raw.decode("utf-8-sig"), "utf-8-sig"
        return raw.decode("utf-8"), "utf-8"

    if enc in ("sjis", "shift_jis", "shift-jis", "cp932"):
        return raw.decode("cp932"), "cp932"

    return raw.decode(encoding), encoding


def parse_asc_lines(text: str, sort_lines: bool = True) -> List[Tuple[int, str]]:
    parsed: List[Tuple[int, str]] = []
    seen_order: Dict[int, int] = {}

    for src_line_no, raw_line in enumerate(LINE_SPLIT_RE.split(text), start=1):
        stripped = raw_line.lstrip(" \t")
        if not stripped:
            continue

        j = 0
        while j < len(stripped) and stripped[j].isascii() and stripped[j].isdigit():
            j += 1
        if j == 0:
            raise ValueError(f"ソース {src_line_no} 行目: 行番号が見つかりません: {raw_line!r}")

        line_num = int(stripped[:j])
        if not (0 <= line_num <= 65529):
            raise ValueError(f"ソース {src_line_no} 行目: 行番号が範囲外(0-65529)です: {line_num}")

        body = stripped[j:]
        if body.startswith(" "):
            body = body[1:]

        if line_num in seen_order:
            print(
                f"Warning: 行番号 {line_num} が重複しています（後の定義で上書きします）",
                file=sys.stderr,
            )
            parsed[seen_order[line_num]] = (line_num, body)
        else:
            seen_order[line_num] = len(parsed)
            parsed.append((line_num, body))

    if sort_lines:
        parsed.sort(key=lambda item: item[0])

    return parsed


def build_bas_binary(
    lines: List[Tuple[int, str]],
    mode: str = "ank",
    start_addr: int = 0x8001,
    strict: bool = False,
    fullwidth_symbols: bool = False,
    resolve_lines: bool = False,
    include_header: bool = True,
) -> Tuple[bytes, int]:
    """
    行リストからMSX-BASIC中間コードバイナリ (.BAS) を生成する。
    resolve_lines=True の場合、0x0E (行番号) を MSX-BASIC RUN後形式の
    0x0D + (対象行先頭アドレス - 1) へ変換する（ON ERROR GOTO 0 は除外）。
    戻り値: (出力バイナリ, 0x0Dへ解決した参照数)
    """
    # パス1: 各行をトークン化し、配置アドレスと行番号->アドレスマップを構築
    entries: List[Tuple[int, int, int, bytearray, List[Tuple[int, int, bool]]]] = []
    linenum_to_addr: Dict[int, int] = {}

    addr = start_addr & 0xFFFF
    for line_num, body in lines:
        tokenized, refs = tokenize_line(
            body,
            line_num,
            mode=mode,
            strict=strict,
            fullwidth_symbols=fullwidth_symbols,
        )
        if len(tokenized) > 255:
            print(
                f"Warning: Line {line_num}: トークン化後の行長が {len(tokenized)} バイトあり、"
                "MSX-BASICの上限(255バイト)を超えています",
                file=sys.stderr,
            )
        next_addr = (addr + 2 + 2 + len(tokenized) + 1) & 0xFFFF
        linenum_to_addr[line_num] = addr
        entries.append((line_num, addr, next_addr, bytearray(tokenized), refs))
        addr = next_addr

    # パス2: --resolve-lines 指定時、0x0E -> 0x0D + (target_addr - 1) へ解決
    resolved_count = 0
    if resolve_lines:
        for line_num, _cur_addr, _next_addr, tok_buf, refs in entries:
            for offset, target_ln, is_err_goto_0 in refs:
                if is_err_goto_0:
                    # ON ERROR GOTO 0 は MSX-BASIC 仕様通り 0x0E 00 00 のまま残す
                    continue
                target_addr = linenum_to_addr.get(target_ln)
                if target_addr is None:
                    msg = f"Line {line_num}: 参照先の行番号 {target_ln} が見つからないため 0x0E のまま残しました"
                    if strict:
                        raise ValueError(msg)
                    print(f"Warning: {msg}", file=sys.stderr)
                    continue

                # MSX-BASIC実機仕様: 0x0D のポインタは対象行の先頭アドレス - 1 (直前の 0x00)
                ptr = (target_addr - 1) & 0xFFFF
                tok_buf[offset] = 0x0D
                tok_buf[offset + 1 : offset + 3] = ptr.to_bytes(2, "little")
                resolved_count += 1

    # バイナリ組み立て
    buf = bytearray()
    if include_header:
        buf.append(0xFF)  # MSX-BASIC 中間コードファイルヘッダ

    for line_num, _cur_addr, next_addr, tok_buf, _refs in entries:
        buf.extend(next_addr.to_bytes(2, "little"))
        buf.extend(line_num.to_bytes(2, "little"))
        buf.extend(tok_buf)
        buf.append(0x00)

    buf.extend(b"\x00\x00")
    return bytes(buf), resolved_count


# =============================================================================
# デコーダ (.BAS -> .ASC 逆変換)
# =============================================================================

def decode_text_segment(data: bytes, mode: str) -> str:
    if mode == "raw":
        return data.decode("latin-1")
    if mode == "ank":
        return decode_msx_ank_bytes(data)
    if mode == "kanji":
        return decode_msx_kanji_bytes(data)
    raise ValueError(f"Unknown mode: {mode}")


def detokenize_line(
    data: bytes,
    line_num: int,
    mode: str,
    addr_to_linenum: Dict[int, int],
) -> str:
    """1行分のMSX-BASIC中間コードバイト列をテキストに復元する"""
    out: List[str] = []
    i = 0
    n = len(data)

    while i < n:
        b = data[i]

        # 文字列リテラル ("...")
        if b == 0x22:
            out.append('"')
            i += 1
            start = i
            while i < n and data[i] != 0x22:
                i += 1
            out.append(decode_text_segment(data[start:i], mode))
            if i < n and data[i] == 0x22:
                out.append('"')
                i += 1
            continue

        # 3A 8F E6 -> ' コメント / 3A A1 -> ELSE
        if b == 0x3A:
            if i + 2 < n and data[i + 1] == 0x8F and data[i + 2] == 0xE6:
                out.append("'")
                out.append(decode_text_segment(data[i + 3 :], mode))
                break
            if i + 1 < n and data[i + 1] == 0xA1:
                out.append("ELSE")
                i += 2
                continue
            out.append(":")
            i += 1
            continue

        # REM (0x8F)
        if b == 0x8F:
            out.append("REM")
            out.append(decode_text_segment(data[i + 1 :], mode))
            break

        # DATA (0x84)
        if b == 0x84:
            out.append("DATA")
            i += 1
            start = i
            in_quote = False
            while i < n:
                if data[i] == 0x22:
                    in_quote = not in_quote
                elif data[i] == 0x3A and not in_quote:
                    break
                i += 1
            out.append(decode_text_segment(data[start:i], mode))
            continue

        # 数値トークン
        if b == 0x0B and i + 2 < n:
            val = int.from_bytes(data[i + 1 : i + 3], "little")
            out.append(f"&O{val:O}")
            i += 3
            continue

        if b == 0x0C and i + 2 < n:
            val = int.from_bytes(data[i + 1 : i + 3], "little")
            out.append(f"&H{val:X}")
            i += 3
            continue

        if b == 0x0D and i + 2 < n:
            # MSX-BASIC実機仕様: 0x0D のポインタは対象行の先頭アドレス - 1 を指す
            ptr = int.from_bytes(data[i + 1 : i + 3], "little")
            resolved_ln = addr_to_linenum.get((ptr + 1) & 0xFFFF)
            if resolved_ln is None:
                resolved_ln = addr_to_linenum.get(ptr)
            if resolved_ln is not None:
                out.append(str(resolved_ln))
            else:
                print(
                    f"Warning: Line {line_num}: アドレスポインタ 0x{ptr:04X} に対応する行が見つかりませんでした",
                    file=sys.stderr,
                )
                out.append(str(ptr))
            i += 3
            continue

        if b == 0x0E and i + 2 < n:
            val = int.from_bytes(data[i + 1 : i + 3], "little")
            out.append(str(val))
            i += 3
            continue

        if b == 0x0F and i + 1 < n:
            out.append(str(data[i + 1]))
            i += 2
            continue

        if 0x11 <= b <= 0x1B:  # 整数 0-10
            out.append(str(b - 0x11))
            i += 1
            continue

        if b == 0x1C and i + 2 < n:
            val = int.from_bytes(data[i + 1 : i + 3], "little", signed=True)
            out.append(str(val))
            i += 3
            continue

        if b == 0x1D and i + 4 < n:
            out.append(decode_bcd_float(data[i + 1 : i + 5], double=False))
            i += 5
            continue

        if b == 0x1F and i + 8 < n:
            out.append(decode_bcd_float(data[i + 1 : i + 9], double=True))
            i += 9
            continue

        # 2バイトトークン (0xFF + 0x81-0xB0)
        if b == 0xFF and i + 1 < n:
            tok = REV_DOUBLE_TOKENS.get(data[i + 1])
            if tok is not None:
                out.append(tok)
                i += 2
                continue

        # 1バイトトークン / 演算子
        if b >= 0x80:
            tok = REV_SINGLE_TOKENS.get(b)
            if tok is not None:
                out.append(tok)
                i += 1
                continue

        if 0x20 <= b <= 0x7E or b == 0x09:
            out.append(chr(b))
        else:
            out.append(decode_text_segment(bytes([b]), mode))
        i += 1

    return "".join(out)


def parse_bas_binary(
    raw: bytes,
    mode: str = "ank",
    no_header: bool = False,
) -> Tuple[List[Tuple[int, str]], Optional[int]]:
    """
    MSX-BASIC中間コードバイナリ (.BAS) を (行番号, 本文) のリストと先頭推定アドレスに復元する。
    """
    if not raw:
        raise ValueError("入力ファイルが空です")

    if no_header:
        pos = 0
    else:
        if raw[0] == 0xFE:
            raise ValueError("先頭バイトが 0xFE です（BSAVE形式のバイナリファイルであり、BASICプログラムではありません）")
        if raw[0] != 0xFF:
            raise ValueError(
                f"MSX-BASIC中間コードのヘッダ(0xFF)がありません: 0x{raw[0]:02X} "
                "（ヘッダなしのROMイメージ等の場合は --no-header を指定してください）"
            )
        pos = 1

    records: List[Tuple[int, int, bytes]] = []
    addr_to_linenum: Dict[int, int] = {}

    n = len(raw)
    first_addr: Optional[int] = None
    cur_addr: Optional[int] = None

    while pos + 2 <= n:
        next_addr = int.from_bytes(raw[pos : pos + 2], "little")
        pos += 2
        if next_addr == 0x0000:
            break
        if pos + 2 > n:
            raise ValueError("ファイル末尾が途中で切れています（行番号の読み取り失敗）")

        line_num = int.from_bytes(raw[pos : pos + 2], "little")
        pos += 2

        end = raw.find(b"\x00", pos)
        if end == -1:
            raise ValueError(f"Line {line_num}: 行終端バイト(0x00)が見つかりません")

        body_bytes = raw[pos:end]
        rec_len = 2 + 2 + len(body_bytes) + 1
        if cur_addr is None:
            cur_addr = (next_addr - rec_len) & 0xFFFF
            first_addr = cur_addr
        addr_to_linenum[cur_addr] = line_num
        records.append((line_num, cur_addr, body_bytes))

        cur_addr = next_addr
        pos = end + 1

    lines = [
        (line_num, detokenize_line(body_bytes, line_num, mode=mode, addr_to_linenum=addr_to_linenum))
        for line_num, _addr, body_bytes in records
    ]
    return lines, first_addr


# =============================================================================
# パス生成・判定・CLI
# =============================================================================

def detect_target_format(input_path: Path, to_opt: str) -> str:
    if to_opt in ("bas", "asc"):
        return to_opt

    with input_path.open("rb") as f:
        head = f.read(1)
    if head == b"\xFF":
        return "asc"
    return "bas"


def derive_output_path(input_path: Path, target_format: str) -> Path:
    """入力ファイル拡張子の大文字・小文字に合わせて出力パスを決定する"""
    orig_ext = input_path.suffix
    if any(c.isalpha() for c in orig_ext):
        is_upper = orig_ext == orig_ext.upper()
    else:
        stem = input_path.stem
        is_upper = any(c.isalpha() for c in stem) and stem == stem.upper()

    new_ext = f".{target_format.upper()}" if is_upper else f".{target_format.lower()}"
    return input_path.with_suffix(new_ext)


def encode_asc_output(
    lines: List[Tuple[int, str]],
    mode: str,
    out_encoding: str,
    eol: str,
) -> Tuple[bytes, str]:
    newline = "\r\n" if eol == "crlf" else "\n"
    text = newline.join(f"{ln} {body}" if body else f"{ln}" for ln, body in lines) + newline

    if mode == "raw":
        return text.encode("latin-1"), "raw-binary"

    enc = out_encoding.lower()
    if enc in ("sjis", "shift_jis", "shift-jis", "cp932"):
        return text.encode("cp932"), "cp932"
    if enc in ("utf-8", "utf8"):
        return text.encode("utf-8"), "utf-8"
    if enc in ("utf-8-sig", "utf8-bom"):
        return text.encode("utf-8-sig"), "utf-8-sig"
    return text.encode(out_encoding), out_encoding


def main(argv: Optional[List[str]] = None) -> int:
    examples = """\
用例 (Examples):
  # ASC -> BAS (ANKモード / デフォルト。GAME.ASC -> GAME.BAS)
  %(prog)s GAME.ASC

  # ASC -> BAS (KANJIモード。半角カナ・半角記号を全角化し、半角ASCII記号変換時は警告表示)
  %(prog)s KANJI.ASC -k

  # ASC -> BAS (KANJIモードで半角ASCII記号の全角化を抑止)
  %(prog)s KANJI.ASC -k --no-fullwidth-symbols

  # ASC -> BAS (RAWモード: 文字コード無変換・バイナリ透過)
  %(prog)s RAW.ASC -r

  # ASC -> BAS (通常アドレス 0x8001 のまま行番号参照を 0x0D アドレス解決済みで出力)
  %(prog)s GAME.ASC --ptr

  # ASC -> ROM (Page 2 16KB ROM生成: 自動で base=0x8011, 0x0D解決, GAME.ASC -> GAME.ROM)
  %(prog)s GAME.ASC --rom

  # ASC -> ROM (BASIC先頭アドレスを 0x8021 にずらしてROM化 + 詳細表示)
  %(prog)s GAME.ASC --rom --start-addr 0x8021 -v

  # BAS / ROM -> ASC 逆変換 (先頭ヘッダ 0xFF / "AB" から自動判定)
  %(prog)s GAME.BAS
  %(prog)s GAME.ROM
  %(prog)s KANJI.BAS -k --out-encoding sjis

  # 実機MSXのANKセーブ形式 (.ASC) を読み込んでKANJIモード (.BAS) へ変換
  %(prog)s REALMSX.ASC -e msx -k
"""
    parser = argparse.ArgumentParser(
        description="MSX-BASIC ASCII形式 (*.ASC)、中間コード形式 (*.BAS)、および Page 2 ROM (*.ROM) を相互変換します。",
        epilog=examples,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="入力ファイル (*.ASC または *.BAS)")
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        help="出力ファイル（省略時は入力拡張子の大文字/小文字に合わせて自動決定）",
    )
    parser.add_argument(
        "--to",
        choices=["auto", "bas", "asc"],
        default="auto",
        help="変換先形式 (デフォルト: auto = 入力先頭バイト 0xFF で自動判定)",
    )
    parser.add_argument(
        "-m", "--mode",
        choices=["ank", "kanji", "raw"],
        default="ank",
        help="MSX文字モード: ank (デフォルト) / kanji / raw (無変換バイナリ透過)",
    )
    parser.add_argument(
        "-k", "--kanji",
        action="store_true",
        help="KANJIモード (Shift_JIS) で変換する (--mode kanji と同じ)",
    )
    parser.add_argument(
        "-r", "--raw",
        action="store_true",
        help="RAWモード (文字コード変換なし・バイナリ透過) で変換する (--mode raw と同じ)",
    )
    parser.add_argument(
        "--fullwidth-symbols",
        action="store_true",
        help="KANJIモードでASC->BAS変換する際、半角ASCII記号(!?:等)も全角記号へ変換する",
    )
    parser.add_argument(
        "--resolve-lines", "--ptr",
        dest="resolve_lines",
        action="store_true",
        help="BAS出力時、行番号参照(0x0E)をRUN後形式のアドレスポインタ(0x0D)へ事前解決する",
    )
    parser.add_argument(
        "--start-addr", "--base-addr",
        dest="start_addr",
        default="0x8001",
        help="BAS出力時のBASIC先頭アドレス (デフォルト: 0x8001、ROM化例: 0x4011 / 0x8021)",
    )
    parser.add_argument(
        "--no-header",
        action="store_true",
        help="BAS入出力時に先頭ヘッダバイト(0xFF)を付与/要求しない（ROMイメージ埋め込み等向け）",
    )
    parser.add_argument(
        "-e", "--encoding",
        default="auto",
        help="ASC入力時の文字コード (auto / utf-8 / sjis / msx、デフォルト: auto。※RAWモード時は無視)",
    )
    parser.add_argument(
        "--out-encoding",
        default="utf-8",
        help="ASC出力時の文字コード (utf-8 / utf-8-sig / sjis、デフォルト: utf-8。※RAWモード時は生バイト出力)",
    )
    parser.add_argument(
        "--eol",
        choices=["lf", "crlf"],
        default="crlf",
        help="ASC出力時の改行コード (デフォルト: crlf)",
    )
    parser.add_argument(
        "--no-sort",
        action="store_true",
        help="BAS出力時に行番号の昇順ソートを行わない",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="変換不能文字や未定義行番号参照がある場合にエラーで終了する",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="変換詳細情報を表示する",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="変換完了メッセージを表示しない",
    )

    args = parser.parse_args(argv)
    if args.kanji and args.raw:
        print("Error: --kanji (-k) と --raw (-r) は同時に指定できません", file=sys.stderr)
        return 1
    mode = "kanji" if args.kanji else ("raw" if args.raw else args.mode)

    try:
        if not args.input.exists():
            raise FileNotFoundError(f"入力ファイルが見つかりません: {args.input}")

        target_fmt = detect_target_format(args.input, args.to)
        output_path = (
            args.output if args.output is not None else derive_output_path(args.input, target_fmt)
        )

        if args.input.resolve() == output_path.resolve():
            raise ValueError(
                f"入力と出力が同じファイルになっています: {output_path}\n"
                "出力ファイル名を明示的に指定してください。"
            )

        if target_fmt == "bas":
            # .ASC -> .BAS
            start_addr = int(args.start_addr, 0)
            if not (0x0001 <= start_addr <= 0xFFFF):
                raise ValueError(f"--start-addr は 0x0001〜0xFFFF の範囲で指定してください: {args.start_addr}")

            text, detected_enc = read_asc_source(args.input, mode=mode, encoding=args.encoding)
            lines = parse_asc_lines(text, sort_lines=not args.no_sort)
            out_bytes, resolved_count = build_bas_binary(
                lines,
                mode=mode,
                start_addr=start_addr,
                strict=args.strict,
                fullwidth_symbols=args.fullwidth_symbols,
                resolve_lines=args.resolve_lines,
                include_header=not args.no_header,
            )
            output_path.write_bytes(out_bytes)

            if not args.quiet:
                line_mode_str = f"0x0D resolved ({resolved_count} refs)" if args.resolve_lines else "0x0E normal"
                if args.verbose:
                    print(
                        f"Converted (ASC -> BAS): {args.input} -> {output_path}\n"
                        f"  Input Encoding : {detected_enc}\n"
                        f"  MSX Mode       : {mode.upper()}\n"
                        f"  Start Address  : 0x{start_addr:04X}\n"
                        f"  Line Refs      : {line_mode_str}\n"
                        f"  Header (0xFF)  : {'No' if args.no_header else 'Yes'}\n"
                        f"  Lines          : {len(lines)}\n"
                        f"  Output Size    : {len(out_bytes)} bytes"
                    )
                else:
                    extras = [f"ASC->BAS", mode.upper(), detected_enc]
                    if start_addr != 0x8001:
                        extras.append(f"base=0x{start_addr:04X}")
                    if args.resolve_lines:
                        extras.append(f"0x0D:{resolved_count}")
                    if args.no_header:
                        extras.append("no-hdr")
                    extras.append(f"{len(lines)} lines")
                    extras.append(f"{len(out_bytes)} bytes")
                    print(f"Converted: {args.input} -> {output_path} ({', '.join(extras)})")
        else:
            # .BAS -> .ASC
            raw_bas = args.input.read_bytes()
            lines, first_addr = parse_bas_binary(raw_bas, mode=mode, no_header=args.no_header)
            out_bytes, actual_out_enc = encode_asc_output(
                lines, mode=mode, out_encoding=args.out_encoding, eol=args.eol
            )
            output_path.write_bytes(out_bytes)

            if not args.quiet:
                addr_str = f"0x{first_addr:04X}" if first_addr is not None else "N/A"
                if args.verbose:
                    print(
                        f"Converted (BAS -> ASC): {args.input} -> {output_path}\n"
                        f"  MSX Mode        : {mode.upper()}\n"
                        f"  Detected Base   : {addr_str}\n"
                        f"  Output Encoding : {actual_out_enc} ({args.eol.upper()})\n"
                        f"  Lines           : {len(lines)}\n"
                        f"  Output Size     : {len(out_bytes)} bytes"
                    )
                else:
                    print(
                        f"Converted: {args.input} -> {output_path} "
                        f"(BAS->ASC, {mode.upper()}, {actual_out_enc}/{args.eol.upper()}, "
                        f"{len(lines)} lines, {len(out_bytes)} bytes)"
                    )

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
