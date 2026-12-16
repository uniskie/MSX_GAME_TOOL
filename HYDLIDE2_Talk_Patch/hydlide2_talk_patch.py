#!/usr/bin/env python3
"""Apply the Hydlide 2 (MSX) conversation patch to a ROM image.

Usage:
    python3 hydlide2_talk_patch.py HYDLIDE2.ROM            # talk_easy (default)
    python3 hydlide2_talk_patch.py HYDLIDE2.ROM --fix      # bug fixes only
    python3 hydlide2_talk_patch.py HYDLIDE2.ROM -o OUT.ROM # choose the output name

Default (talk_easy):
    Bug fixes plus an easier way to start a conversation. In TALK mode,
    touching a talkable enemy (within 2 cells in both axes) and pressing
    a direction toward that enemy starts the conversation. The direction
    input toward the enemy is required, so the conversation does not
    restart by itself after it ends.

--fix (talk_fix):
    Bug fixes only. The west-facing facing check is corrected, and GHOUL
    can reach the conversation check (and does not attack in TALK mode).
    The original conversation conditions remain: stand 2 cells in front
    of the enemy, face the enemy, and hold a direction input.

The input ROM is never modified. Patch sites are verified against the
original byte sequences before anything is written; if a site does not
match, the program stops without writing an output file.
"""

import argparse
import hashlib
import sys
from pathlib import Path

ROM_SIZE = 131072
ORIGINAL_SHA256 = (
    "4ed1d1273b60d03e7508bab5727dffb59b0b932ab08b114549afc129817ad93c"
)


def seg7(addr):
    """File offset of an address in 16KB segment 7 (8000H-BFFFH)."""
    return 7 * 0x4000 + addr - 0x8000


def fixed(addr):
    """File offset of an address in the fixed segment (4000H-7FFFH)."""
    return addr - 0x4000


# --- Shared bug fixes -------------------------------------------------------

# Facing check replacement, segment 7 8C28H-8C45H (30 bytes).
# The original check converts both directions through 80B4H, which maps
# west (40H) and east (C0H) to the same value, so a west-facing enemy
# could never be talked to while facing it. The replacement computes
# the required player direction directly:
#   enemy south -> player up, west -> right, north -> down, east -> left.
OLD_FACING = bytes.fromhex(
    "DD5601CDB4800707E6034F3A36E0F50FE60147F107E602B0E603B9C20E88"
)
NEW_FACING = bytes.fromhex(
    "DD7E01"  # LD A,(IX+1)
    "E6C0"    # AND C0H
    "07"      # RLCA
    "07"      # RLCA          A = 0:south 1:west 2:north 3:east
    "4F"      # LD C,A
    "E601"    # AND 01H
    "87"      # ADD A,A
    "47"      # LD B,A
    "79"      # LD A,C
    "E602"    # AND 02H
    "2F"      # CPL
    "E601"    # AND 01H
    "B0"      # OR B          desired player direction
    "4F"      # LD C,A
    "3A36E0"  # LD A,(E036H)
    "B9"      # CP C
    "C20E88"  # JP NZ,880EH
    "000000"  # NOP x3
)

# Conversation/attack gate, segment 7 88C9H-88D0H (8 bytes).
# The original gate sends every enemy whose IX+13 high nibble is nonzero
# to the attack code. GHOUL (type 3) is accepted by the conversation
# check at 8C28H, but its template byte is F7H and the chase code at
# 80CCH also sets the high nibble, so GHOUL never reached the check and
# attacked even in TALK mode.
OLD_GATE = bytes.fromhex("DD7E0DE6F0CA288C")  # LD A,(IX+13); AND F0H; JP Z,8C28H

# --- talk_fix gate code -----------------------------------------------------
# Placed in segment 7 padding at BFA2H (28 bytes). Type 3 in TALK mode
# goes to the conversation check; every other case follows the original
# IX+13 gate.
FIX_GATE_HOOK = bytes.fromhex("C3A2BF0000000000")  # JP BFA2H; NOP x5
FIX_GATE_CAVE = bytes.fromhex(
    "DD7E01"  # LD A,(IX+1)
    "E63F"    # AND 3FH
    "FE03"    # CP 03H
    "2008"    # JR NZ,original_gate
    "3A35E0"  # LD A,(E035H)
    "CB7F"    # BIT 7,A
    "C2288C"  # JP NZ,8C28H
    "DD7E0D"  # original_gate: LD A,(IX+13)
    "E6F0"    # AND F0H
    "CA288C"  # JP Z,8C28H
    "C3D188"  # JP 88D1H
)

# --- talk_easy code ---------------------------------------------------------
# Hook at segment 7 8047H, the start of the per-enemy processing
# (originally LD A,(IX+0)), jumping to the check in the fixed segment.
OLD_ENEMY_ENTRY = bytes.fromhex("DD7E00")        # LD A,(IX+0)
EASY_ENTRY_HOOK = bytes.fromhex("C3007F")        # JP 7F00H
EASY_GATE_HOOK = bytes.fromhex("C38C7F0000000000")  # JP 7F8CH; NOP x5

# 170 bytes placed at fixed-segment 7F00H, in the FFH padding at the end
# of the fixed segment (6FB3H-7FFFH in the original ROM).
#
# 7F00H: contact talk check. Requires TALK mode, an existing enemy in a
#        normal state, a talkable type (3, 6, 7, 8, 9, 10), a non-hostile
#        state for types other than GHOUL, a position difference of at
#        most 2 cells in both axes, and a direction input toward the
#        enemy. On success it pushes BC three times (standing in for the
#        three return addresses the original front-detection path leaves
#        on the stack) and jumps to 8C5DH, the type check inside the
#        original conversation check. On failure it reloads A from
#        (IX+0) and returns to 804AH, exactly as the original code
#        proceeded.
# 7F6AH: direction input reader. Calls 4016H (GTSTCK) and converts the
#        result to direction components (bit0 up, bit1 right, bit2 down,
#        bit3 left) through the table at 7F84H.
# 7F8CH: conversation/attack gate, entered from 88C9H. Same logic as
#        the talk_fix gate code.
EASY_CAVE = bytes.fromhex(
    "3a35e0cb7f285ddd7e00cb6f2856cb5f2052cb57204edd7e01e63ffe03280d"
    "d606fe05303fdd7e0de6f0203806002a08e07ddd9602280e3804cbc01804cbd0"
    "ed44fe03301f7cdd9603280e3804cbd81804cbc8ed44fe03300bcd6a7f2806c5"
    "c5c5c35d8cdd7e00c34a80c5dde5fde5cd1640fde1dde1c1a7c83d21847f5f"
    "1600197ea0c901030206040c0809dd7e01e63ffe03200a3a35e0cb7f2803c3"
    "288cdd7e0de6f0ca288cc3d188"
)
assert len(EASY_CAVE) == 170


class PatchError(Exception):
    pass


def expect(rom, offset, expected, what):
    actual = bytes(rom[offset:offset + len(expected)])
    if actual != expected:
        raise PatchError(
            f"{what}: expected {expected.hex(' ')} at file offset "
            f"{offset:05X}H, found {actual.hex(' ')}. "
            "This does not look like the original HYDLIDE2.ROM."
        )


def apply_fix(rom):
    """Bug fixes only (talk_fix)."""
    expect(rom, seg7(0x8C28), OLD_FACING, "facing check")
    expect(rom, seg7(0x88C9), OLD_GATE, "conversation/attack gate")
    expect(rom, seg7(0xBFA2), b"\xff" * len(FIX_GATE_CAVE),
           "segment 7 padding at BFA2H")
    rom[seg7(0x8C28):seg7(0x8C46)] = NEW_FACING
    rom[seg7(0x88C9):seg7(0x88D1)] = FIX_GATE_HOOK
    rom[seg7(0xBFA2):seg7(0xBFA2) + len(FIX_GATE_CAVE)] = FIX_GATE_CAVE
    return rom


def apply_easy(rom):
    """Bug fixes plus contact talk (talk_easy, the default)."""
    expect(rom, seg7(0x8047), OLD_ENEMY_ENTRY, "enemy processing entry")
    expect(rom, seg7(0x88C9), OLD_GATE, "conversation/attack gate")
    expect(rom, seg7(0x8C28), OLD_FACING, "facing check")
    expect(rom, fixed(0x7F00), b"\xff" * len(EASY_CAVE),
           "fixed segment padding at 7F00H")
    rom[seg7(0x8047):seg7(0x804A)] = EASY_ENTRY_HOOK
    rom[seg7(0x88C9):seg7(0x88D1)] = EASY_GATE_HOOK
    rom[seg7(0x8C28):seg7(0x8C46)] = NEW_FACING
    rom[fixed(0x7F00):fixed(0x7F00) + len(EASY_CAVE)] = EASY_CAVE
    return rom


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Apply the Hydlide 2 conversation patch to a ROM image."
    )
    parser.add_argument("rom", help="path to the original HYDLIDE2.ROM")
    parser.add_argument(
        "--fix", action="store_true",
        help="apply the bug fixes only (talk_fix). "
             "Without this option, talk_easy is applied.",
    )
    parser.add_argument(
        "-o", "--output",
        help="output file name (default: HYDLIDE2_talk_easy.ROM, "
             "or HYDLIDE2_talk_fix.ROM with --fix)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="overwrite the output file if it already exists",
    )
    args = parser.parse_args(argv)

    src = Path(args.rom)
    try:
        data = src.read_bytes()
    except OSError as e:
        print(f"error: cannot read {src}: {e}", file=sys.stderr)
        return 1

    if len(data) != ROM_SIZE:
        print(f"error: {src} is {len(data)} bytes, expected {ROM_SIZE}.",
              file=sys.stderr)
        return 1
    digest = hashlib.sha256(data).hexdigest()
    if digest != ORIGINAL_SHA256:
        print(f"warning: SHA256 of {src} is {digest}, which differs from "
              "the original ROM. Patch sites will still be verified.",
              file=sys.stderr)

    mode = "talk_fix" if args.fix else "talk_easy"
    out = Path(args.output) if args.output else Path(f"HYDLIDE2_{mode}.ROM")
    if out.resolve() == src.resolve():
        print("error: output file must differ from the input ROM.",
              file=sys.stderr)
        return 1
    if out.exists() and not args.force:
        print(f"error: {out} already exists (use --force to overwrite).",
              file=sys.stderr)
        return 1

    rom = bytearray(data)
    try:
        rom = apply_fix(rom) if args.fix else apply_easy(rom)
    except PatchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    diff = sum(1 for a, b in zip(data, rom) if a != b)
    out.write_bytes(rom)
    print(f"{mode}: wrote {out} ({len(rom)} bytes, {diff} bytes changed)")
    print(f"SHA256: {hashlib.sha256(rom).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
