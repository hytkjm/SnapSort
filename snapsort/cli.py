"""CLIエントリポイント"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .logger import setup_logging
from .organizer import FileOrganizer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='snapsort',
        description='写真・動画ファイルを撮影日時・形式・カメラ機種で分類するツール',
    )
    parser.add_argument(
        'source',
        type=Path,
        help='スキャン対象のディレクトリ',
    )
    parser.add_argument(
        '-o', '--output',
        type=Path,
        default=Path('output'),
        help='出力先ディレクトリ (デフォルト: ./output)',
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='プレビューのみ（ファイル操作を行わない）',
    )
    parser.add_argument(
        '--skip-camera',
        action='store_true',
        help='カメラ別フォルダの作成をスキップ',
    )
    parser.add_argument(
        '--log-file',
        type=Path,
        default=None,
        help='ログファイルパス',
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='詳細ログを表示',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # ソースディレクトリの検証
    if not args.source.exists():
        print(f'エラー: ソースディレクトリが見つかりません: {args.source}', file=sys.stderr)
        return 1
    if not args.source.is_dir():
        print(f'エラー: パスがディレクトリではありません: {args.source}', file=sys.stderr)
        return 1

    # ログ設定
    log_file = args.log_file
    if log_file is None and not args.dry_run:
        log_file = args.output / 'snapsort.log'
    setup_logging(log_file=log_file, verbose=args.verbose)

    # 実行
    organizer = FileOrganizer(
        source_dir=args.source,
        output_dir=args.output,
        dry_run=args.dry_run,
        skip_camera=args.skip_camera,
    )
    stats = organizer.run()

    # 結果表示
    if args.dry_run:
        print('\n[DRY-RUN] 実際のファイル操作は行われていません。')
        print('上記の結果を確認して、問題なければ --dry-run を外して再実行してください。')

    return 1 if stats.errors > 0 else 0
