from __future__ import annotations

import argparse
import os
import shutil
from datetime import datetime
from pathlib import Path

EXCLUDE_FILES = {
    "convert_sjis_to_utf8.py",
    "convert_utf8_to_sjis.py",
}
TARGET_EXTENSIONS = {".asc", ".asm", ".md", ".py", ".html"}
BACKUP_DIR_NAME = "backup"

BOM_PREFIXES = (
    b"\xef\xbb\xbf",      # UTF-8 BOM
    b"\xff\xfe\x00\x00",  # UTF-32 LE
    b"\x00\x00\xfe\xff",  # UTF-32 BE
    b"\xff\xfe",          # UTF-16 LE
    b"\xfe\xff",          # UTF-16 BE
)


def detect_and_decode(raw: bytes) -> tuple[str, str | None]:
    """バイト列の文字コードを判定し、CP932(SJIS)の場合のみデコード結果を返す。"""
    if raw.startswith(BOM_PREFIXES):
        return "bom", None

    # ASCIIのみならUTF-8でもSJISでも同一バイト列のため変換不要
    try:
        raw.decode("ascii")
        return "ascii", None
    except UnicodeDecodeError:
        pass

    # UTF-8として厳密に解釈できるものはUTF-8とみなしてスキップ
    try:
        raw.decode("utf-8")
        return "utf-8", None
    except UnicodeDecodeError:
        pass

    # CP932（Shift_JISのWindows拡張）として解釈できるか確認
    try:
        text = raw.decode("cp932")
        return "cp932", text
    except UnicodeDecodeError:
        return "unknown", None


def find_unencodable_chars(text: str, encoding: str, limit: int = 10) -> tuple[list[str], int]:
    """指定文字コードにエンコードできないユニーク文字を抽出する。"""
    bad: list[str] = []
    seen: set[str] = set()
    for ch in text:
        if ch in seen:
            continue
        try:
            ch.encode(encoding)
        except UnicodeEncodeError:
            seen.add(ch)
            if len(bad) < limit:
                bad.append(ch)
    return bad, len(seen)


def format_bad_chars(bad: list[str], total: int) -> str:
    joined = ", ".join(repr(ch) for ch in bad)
    if total > len(bad):
        return f"{joined} ほか計 {total} 文字"
    return joined


def describe_decode_error(raw: bytes, encoding: str) -> str:
    try:
        raw.decode(encoding)
        return ""
    except UnicodeDecodeError as e:
        chunk = raw[e.start:e.end]
        return f"位置 {e.start}, バイト列 {chunk!r}"


def make_backup(file_path: Path, rel_path: Path, backup_dir: Path) -> Path:
    """相対パス構造を維持して backup フォルダにコピーする。"""
    backup_path = backup_dir / rel_path
    backup_path.parent.mkdir(parents=True, exist_ok=True)

    # すでに同名バックアップがある場合はタイムスタンプを付けて上書きを防ぐ
    if backup_path.exists():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_path.with_name(
            f"{backup_path.stem}_{ts}{backup_path.suffix}"
        )

    shutil.copy2(file_path, backup_path)
    return backup_path


def display_path(path: Path, base: Path | None) -> str:
    if base is not None:
        try:
            return str(path.relative_to(base))
        except ValueError:
            pass
    return str(path)


def write_output(
    file_path: Path,
    dest_path: Path,
    data: bytes,
    backup_rel_path: Path,
    backup_dir: Path,
    dry_run: bool,
) -> Path | None:
    """出力先へ書き込む。同一パスの場合のみバックアップを作成する。"""
    is_same_path = dest_path.resolve() == file_path.resolve()
    backup_path: Path | None = None

    if dry_run:
        return None

    if is_same_path:
        backup_path = make_backup(file_path, backup_rel_path, backup_dir)
    else:
        dest_path.parent.mkdir(parents=True, exist_ok=True)

    # 元の改行コード(CRLF/LF)を維持するためバイナリとして書き込む
    dest_path.write_bytes(data)
    return backup_path


def process_file(
    file_path: Path,
    dest_path: Path,
    backup_rel_path: Path,
    backup_dir: Path,
    base_dir: Path | None,
    force: bool,
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    label_path = display_path(file_path, base_dir)
    is_same_path = dest_path.resolve() == file_path.resolve()

    try:
        raw = file_path.read_bytes()
        encoding, text = detect_and_decode(raw)
        forced_note = ""

        if encoding == "unknown":
            err_detail = describe_decode_error(raw, "cp932")
            if not force:
                if is_same_path:
                    print(f"[警告/判定不可・無変換] {label_path} (CP932不正バイト: {err_detail})")
                else:
                    if not dry_run:
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        dest_path.write_bytes(raw)
                    print(f"[警告/判定不可・無変換出力] {label_path} (CP932不正バイト: {err_detail}) -> {dest_path}")
                stats["warn_unmodified"] += 1
                return

            print(f"[警告/強制変換] {label_path} (CP932不正バイトを置換: {err_detail})")
            text = raw.decode("cp932", errors="replace")
            forced_note = " (強制変換)"

        elif encoding != "cp932" or text is None:
            if not is_same_path:
                if not dry_run:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    dest_path.write_bytes(raw)
                print(f"[スキップ/無変換出力 ({encoding})] {label_path} -> {dest_path}")
            elif base_dir is None:
                print(f"[スキップ ({encoding})] {label_path}")
            stats["skipped"] += 1
            return

        try:
            encoded = text.encode("utf-8")
        except UnicodeEncodeError:
            bad_chars, total_bad = find_unencodable_chars(text, "utf-8")
            bad_desc = format_bad_chars(bad_chars, total_bad)

            if not force:
                if is_same_path:
                    print(f"[警告/変換不可・無変換] {label_path} (UTF-8非対応文字: {bad_desc})")
                else:
                    if not dry_run:
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        dest_path.write_bytes(raw)
                    print(f"[警告/変換不可・無変換出力] {label_path} (UTF-8非対応文字: {bad_desc}) -> {dest_path}")
                stats["warn_unmodified"] += 1
                return

            print(f"[警告/強制変換] {label_path} (UTF-8非対応文字を置換: {bad_desc})")
            encoded = text.encode("utf-8", errors="replace")
            forced_note = " (強制変換)"

        if dry_run:
            action = "強制変換予定" if forced_note else "変換予定"
            dest_info = f" -> {dest_path}" if not is_same_path else " (上書き・バックアップ作成)"
            print(f"[{action} (DRY RUN)] {label_path}{dest_info}")
        else:
            backup_path = write_output(
                file_path=file_path,
                dest_path=dest_path,
                data=encoded,
                backup_rel_path=backup_rel_path,
                backup_dir=backup_dir,
                dry_run=dry_run,
            )
            action = "強制変換完了" if forced_note else "変換完了"
            if backup_path is not None:
                print(
                    f"[{action}] {label_path} -> backup: {display_path(backup_path, base_dir)}"
                )
            else:
                print(f"[{action}] {label_path} -> {dest_path}")

        if forced_note:
            stats["warn_forced"] += 1
        else:
            stats["converted"] += 1

    except OSError as e:
        print(f"[エラー] {label_path}: {e}")
        stats["errors"] += 1


def process_directory(
    root_dir: Path,
    output_dir: Path | None,
    recursive: bool,
    force: bool,
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    root_dir = root_dir.resolve()
    backup_dir = root_dir / BACKUP_DIR_NAME
    self_path = Path(__file__).resolve()
    resolved_output_dir = output_dir.resolve() if output_dir is not None else None

    if not root_dir.is_dir():
        print(f"[エラー] フォルダが見つかりません: {root_dir}")
        stats["errors"] += 1
        return

    for current_root, dirnames, filenames in os.walk(root_dir):
        current_path = Path(current_root)
        dirnames.sort()

        if not recursive:
            dirnames[:] = []
        else:
            # ルート直下の backup フォルダは走査対象から除外
            if current_path == root_dir and BACKUP_DIR_NAME in dirnames:
                dirnames.remove(BACKUP_DIR_NAME)
            # 出力先が入力フォルダ内のサブフォルダなら走査対象から除外
            if resolved_output_dir is not None and resolved_output_dir != root_dir:
                dirnames[:] = [
                    d for d in dirnames
                    if (current_path / d).resolve() != resolved_output_dir
                ]

        for filename in sorted(filenames):
            file_path = current_path / filename
            if file_path.name in EXCLUDE_FILES or file_path.resolve() == self_path:
                continue
            if file_path.suffix.lower() not in TARGET_EXTENSIONS:
                continue

            rel_path = file_path.relative_to(root_dir)
            dest_path = (resolved_output_dir / rel_path) if resolved_output_dir is not None else file_path

            process_file(
                file_path=file_path,
                dest_path=dest_path,
                backup_rel_path=rel_path,
                backup_dir=backup_dir,
                base_dir=root_dir,
                force=force,
                dry_run=dry_run,
                stats=stats,
            )


def is_output_dir_spec(raw_output: str, output_path: Path) -> bool:
    """-o の指定文字列がフォルダ指定かどうかを判定する。"""
    if raw_output.endswith(("/", "\\", "/.", "\\.")) or raw_output in (".", ".."):
        return True
    if output_path.exists():
        return output_path.is_dir()
    return output_path.suffix == ""


def process_files(
    targets: list[str],
    output_dir: Path | None,
    force: bool,
    dry_run: bool,
    stats: dict[str, int],
    output_is_file: bool = False,
) -> None:
    self_path = Path(__file__).resolve()
    resolved_output_dir = output_dir.resolve() if output_dir is not None else None

    for target in targets:
        file_path = Path(target).resolve()
        if not file_path.exists():
            print(f"[エラー] ファイルが見つかりません: {target}")
            stats["errors"] += 1
            continue
        if file_path.is_dir():
            print(f"[エラー] フォルダが指定されました（フォルダ指定には -a を使用してください）: {target}")
            stats["errors"] += 1
            continue
        if file_path == self_path:
            print(f"[スキップ] スクリプト自身は対象外です: {target}")
            stats["skipped"] += 1
            continue

        backup_dir = file_path.parent / BACKUP_DIR_NAME
        backup_rel_path = Path(file_path.name)
        if resolved_output_dir is None:
            dest_path = file_path
        elif output_is_file:
            dest_path = resolved_output_dir
        else:
            dest_path = resolved_output_dir / file_path.name

        process_file(
            file_path=file_path,
            dest_path=dest_path,
            backup_rel_path=backup_rel_path,
            backup_dir=backup_dir,
            base_dir=None,
            force=force,
            dry_run=dry_run,
            stats=stats,
        )


def print_summary(stats: dict[str, int], dry_run: bool) -> None:
    print("\n--- 結果 ---")
    conv_label = "変換予定" if dry_run else "変換完了"
    force_label = "強制変換予定(警告)" if dry_run else "強制変換(警告)"
    print(
        f"{conv_label}: {stats['converted']} 件 / "
        f"{force_label}: {stats['warn_forced']} 件 / "
        f"無変換(警告): {stats['warn_unmodified']} 件 / "
        f"スキップ: {stats['skipped']} 件 / "
        f"エラー: {stats['errors']} 件"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SJIS(CP932)ファイルをUTF-8に変換します。"
    )
    parser.add_argument(
        "targets",
        nargs="*",
        metavar="PATH",
        help="入力ファイル（スペース区切りで複数指定可）。-a 指定時は対象フォルダ（省略時はカレントフォルダ）",
    )
    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="入力パスをフォルダ指定とみなし、既定拡張子(.asc, .asm, .md, .py, .html)のファイルを対象にする",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="サブフォルダも対象にする（-a 指定時のみ有効）",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="OUTPUT_PATH",
        help="出力先フォルダ（単一ファイル指定時はリネーム先のファイルパスも指定可。未指定・同一パスの場合はバックアップ付きで上書き）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="変換できない文字や不正バイトがあっても警告を出したうえで強制変換する（置換文字を使用）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="ファイルを変更せず、変換対象の確認だけ行う",
    )

    args = parser.parse_args()

    # デフォルト（入力パスも -a も未指定）はヘルプを表示
    if not args.targets and not args.all:
        parser.print_help()
        return

    output_dir = Path(args.output) if args.output is not None else None
    single_file_mode = not args.all and len(args.targets) == 1
    output_is_file = (
        args.output is not None
        and output_dir is not None
        and single_file_mode
        and not is_output_dir_spec(args.output, output_dir)
    )
    if output_dir is not None and not output_is_file and output_dir.exists() and not output_dir.is_dir():
        print(f"エラー: 出力先にファイルが指定されています: {output_dir}")
        return

    stats = {
        "converted": 0,
        "warn_forced": 0,
        "warn_unmodified": 0,
        "skipped": 0,
        "errors": 0,
    }

    if args.all:
        target_dirs = [Path(t) for t in args.targets] if args.targets else [Path(".")]
        for target_dir in target_dirs:
            process_directory(
                root_dir=target_dir,
                output_dir=output_dir,
                recursive=args.recursive,
                force=args.force,
                dry_run=args.dry_run,
                stats=stats,
            )
    else:
        if args.recursive:
            print("[警告] -r / --recursive は -a / --all 指定時のみ有効です。")
        process_files(
            targets=args.targets,
            output_dir=output_dir,
            force=args.force,
            dry_run=args.dry_run,
            stats=stats,
            output_is_file=output_is_file,
        )

    if sum(stats.values()) != 1:
        print_summary(stats, dry_run=args.dry_run)


if __name__ == "__main__":
    main()