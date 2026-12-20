from __future__ import annotations

import argparse
import datetime
import os
import shutil
from pathlib import Path

TARGET_EXTS = {".asm", ".md", ".asc", ".txt", ".html"}
BACKUP_DIR_NAME = "backup"
SKIP_DIRS = {BACKUP_DIR_NAME}

# 長いBOMから順に判定する（UTF-32 LE の先頭2バイトは UTF-16 LE と同じため）
UTF_BOMS = (
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
)


def make_backup(file_path: Path, rel_path: Path, backup_dir: Path) -> Path:
    """相対パス構造を維持して backup フォルダにコピーする。"""
    backup_path = backup_dir / rel_path
    backup_path.parent.mkdir(parents=True, exist_ok=True)

    # すでに同名バックアップがある場合はタイムスタンプ(必要なら連番)を付けて上書きを防ぐ
    if backup_path.exists():
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_path.with_name(
            f"{backup_path.stem}_{ts}{backup_path.suffix}"
        )
        n = 1
        while backup_path.exists():
            backup_path = backup_path.with_name(
                f"{file_path.stem}_{ts}_{n}{file_path.suffix}"
            )
            n += 1

    shutil.copy2(file_path, backup_path)
    return backup_path


def display_path(path: Path, base: Path | None) -> str:
    if base is not None:
        try:
            return str(path.relative_to(base))
        except ValueError:
            pass
    return str(path)


def normalize_crlf(
    raw: bytes,
    force: bool = False,
) -> tuple[bytes, str | None, bool, str | None]:
    """BOMを判定し、元のエンコードとBOMを保ったまま改行コードをCR+LFへ統一する。

    Returns:
        (変換後バイト列, 検出エンコード名, 強制変換したか, 警告メッセージ)
    """
    for bom, encoding in UTF_BOMS:
        if raw.startswith(bom):
            payload = raw[len(bom):]
            try:
                text = payload.decode(encoding)
                fixed_text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
                return bom + fixed_text.encode(encoding), encoding, False, None
            except UnicodeError as exc:
                if not force:
                    raise
                text = payload.decode(encoding, errors="replace")
                fixed_text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
                fixed_bytes = bom + fixed_text.encode(encoding, errors="replace")
                return fixed_bytes, encoding, True, str(exc)

    # UTF-8(BOMあり含む) / Shift_JIS / CP932 / EUC-JP / ASCII 等はバイト置換でエンコード不変
    fixed = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").replace(b"\n", b"\r\n")
    return fixed, None, False, None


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

        try:
            fixed, detected_encoding, forced, warn_detail = normalize_crlf(raw, force=force)
        except UnicodeError as exc:
            if is_same_path:
                print(f"[警告/変換不可・無変換] {label_path} ({exc})")
            else:
                if not dry_run:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    dest_path.write_bytes(raw)
                print(f"[警告/変換不可・無変換出力] {label_path} ({exc}) -> {dest_path}")
            stats["warn_unmodified"] += 1
            return

        enc_label = f" [{detected_encoding}]" if detected_encoding else ""

        if forced:
            print(f"[警告/強制変換]{enc_label} {label_path} (不正文字を置換: {warn_detail})")

        if fixed == raw and not forced:
            if not is_same_path:
                if not dry_run:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    dest_path.write_bytes(raw)
                print(f"[変更なし/そのまま出力]{enc_label} {label_path} -> {dest_path}")
            elif base_dir is None:
                print(f"[変更なし (元々CR+LF)]{enc_label} {label_path}")
            stats["skipped"] += 1
            return

        if dry_run:
            action = "強制変換予定" if forced else "CR+LF変換予定"
            dest_info = f" -> {dest_path}" if not is_same_path else " (上書き・バックアップ作成)"
            print(f"[{action} (DRY RUN)]{enc_label} {label_path}{dest_info}")
        else:
            backup_path = write_output(
                file_path=file_path,
                dest_path=dest_path,
                data=fixed,
                backup_rel_path=backup_rel_path,
                backup_dir=backup_dir,
                dry_run=dry_run,
            )
            action = "強制変換完了" if forced else "CR+LFへ統一"
            if backup_path is not None:
                print(
                    f"[{action}]{enc_label} {label_path} -> backup: {display_path(backup_path, base_dir)}"
                )
            else:
                print(f"[{action}]{enc_label} {label_path} -> {dest_path}")

        if forced:
            stats["warn_forced"] += 1
        else:
            stats["converted"] += 1

    except OSError as exc:
        print(f"[エラー] {label_path}: {exc}")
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
            # backup フォルダ内のファイルは対象外にする（再変換・多重バックアップ防止）
            dirnames[:] = [d for d in dirnames if d.lower() not in SKIP_DIRS]
            # 出力先が入力フォルダ内のサブフォルダなら走査対象から除外
            if resolved_output_dir is not None and resolved_output_dir != root_dir:
                dirnames[:] = [
                    d for d in dirnames
                    if (current_path / d).resolve() != resolved_output_dir
                ]

        for filename in sorted(filenames):
            file_path = current_path / filename
            if file_path.resolve() == self_path:
                continue
            if file_path.suffix.lower() not in TARGET_EXTS:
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


def process_files(
    targets: list[str],
    output_dir: Path | None,
    force: bool,
    dry_run: bool,
    stats: dict[str, int],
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
        dest_path = (resolved_output_dir / file_path.name) if resolved_output_dir is not None else file_path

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
        f"変更なし・スキップ: {stats['skipped']} 件 / "
        f"エラー: {stats['errors']} 件"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="元のエンコードとBOMを保ったまま改行コードをCR+LFへ統一します。"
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
        help="入力パスをフォルダ指定とみなし、既定拡張子(.asm, .md, .asc, .txt, .html)のファイルを対象にする",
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
        metavar="OUTPUT_DIR",
        help="出力先フォルダ（未指定または入力と同一パスの場合はバックアップ付きで上書き）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="デコード/エンコードできない文字があっても警告を出したうえで強制変換する（置換文字を使用）",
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
    if output_dir is not None and output_dir.exists() and not output_dir.is_dir():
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
        )

    if sum(stats.values()) != 1:
        print_summary(stats, dry_run=args.dry_run)


if __name__ == "__main__":
    main()