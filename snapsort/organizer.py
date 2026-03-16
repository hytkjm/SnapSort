"""ファイル整理の統括モジュール

重要: 元ファイルは絶対に削除・上書きしない。
すべての操作はコピーのみで行う。
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .classifier import Classifier
from .constants import (
    ALL_SUPPORTED,
    CAMERA_DIR,
    DUPLICATES_DIR,
    OTHERS_DIR,
)
from .deduplicator import Deduplicator
from .metadata import MetadataExtractor

logger = logging.getLogger('snapsort')


@dataclass
class OperationStats:
    """処理統計"""
    total_scanned: int = 0
    organized: int = 0
    duplicates: int = 0
    others: int = 0
    errors: int = 0
    skipped: int = 0
    duplicate_details: list[tuple[str, str]] = field(default_factory=list)


class FileOrganizer:
    """ファイル分類・整理エンジン

    元ファイルには一切触れず、コピーのみで出力先に整理する。
    """

    def __init__(
        self,
        source_dir: Path,
        output_dir: Path,
        dry_run: bool = False,
        skip_camera: bool = False,
        progress_callback: Callable[[int, int, str], None] | None = None,
    ) -> None:
        self.source_dir = source_dir
        self.output_dir = output_dir
        self.dry_run = dry_run
        self.skip_camera = skip_camera
        self.progress_callback = progress_callback
        self.extractor = MetadataExtractor()
        self.deduplicator = Deduplicator()
        self.classifier = Classifier()
        self.stats = OperationStats()

    def run(self) -> OperationStats:
        """分類処理を実行"""
        files = self._scan_files()
        self.stats.total_scanned = len(files)

        if not files:
            logger.info('対象ファイルが見つかりませんでした: %s', self.source_dir)
            return self.stats

        logger.info(
            '%d ファイルをスキャンしました%s',
            len(files),
            ' (dry-run: ファイル操作は行いません)' if self.dry_run else '',
        )

        for i, filepath in enumerate(files):
            try:
                self._process_file(filepath)
            except Exception as e:
                logger.error('処理エラー: %s - %s', filepath.name, e)
                self.stats.errors += 1
            if self.progress_callback is not None:
                self.progress_callback(i + 1, len(files), filepath.name)

        self._log_summary()
        return self.stats

    def _scan_files(self) -> list[Path]:
        """ソースディレクトリを再帰スキャンして対象ファイルを収集"""
        files = []
        for path in sorted(self.source_dir.rglob('*')):
            if path.is_file():
                files.append(path)
        return files

    def _process_file(self, filepath: Path) -> None:
        """1ファイルを処理する"""
        ext = filepath.suffix.lower()

        # 対応外ファイルはothersへ
        if ext not in ALL_SUPPORTED:
            dest = self.output_dir / OTHERS_DIR / filepath.name
            dest = self._safe_dest(dest)
            self._copy_file(filepath, dest)
            self.stats.others += 1
            logger.debug('対応外ファイル → others: %s', filepath.name)
            return

        # 重複チェック
        is_dup, file_hash, original = self.deduplicator.check_duplicate(filepath)

        if is_dup:
            dest = self.output_dir / DUPLICATES_DIR / filepath.name
            dest = self._safe_dest(dest)
            self._copy_file(filepath, dest)
            self.stats.duplicates += 1
            self.stats.duplicate_details.append(
                (str(filepath), str(original))
            )
            logger.info('重複: %s (元: %s)', filepath.name, original.name if original else '?')
            return

        # メタデータ抽出・分類
        metadata = self.extractor.extract(filepath)
        classification = self.classifier.classify(filepath, metadata)

        # 日時+形式の階層にコピー
        date_format_dest = (
            self.output_dir
            / classification.date_path
            / classification.format_dir
            / filepath.name
        )
        date_format_dest = self._safe_dest(date_format_dest)
        self._copy_file(filepath, date_format_dest)

        # カメラ別フォルダにリンクまたはコピー
        if not self.skip_camera:
            camera_dest = (
                self.output_dir
                / CAMERA_DIR
                / classification.camera_dir
                / filepath.name
            )
            camera_dest = self._safe_dest(camera_dest)
            self._link_or_copy(date_format_dest, camera_dest)

        # ハッシュ登録
        self.deduplicator.register(file_hash, filepath)
        self.stats.organized += 1
        logger.debug(
            '分類: %s → %s (カメラ: %s, ソース: %s)',
            filepath.name,
            date_format_dest.relative_to(self.output_dir),
            classification.camera_dir,
            metadata.source,
        )

    def _copy_file(self, src: Path, dest: Path) -> None:
        """ファイルをコピーする（dry-run時はログのみ）"""
        if self.dry_run:
            logger.info('[DRY-RUN] コピー: %s → %s', src, dest)
            return

        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dest))

    def _link_or_copy(self, src: Path, dest: Path) -> None:
        """ハードリンクを試み、失敗したらコピー"""
        if self.dry_run:
            logger.info('[DRY-RUN] リンク/コピー: %s → %s', src, dest)
            return

        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(str(src), str(dest))
        except OSError:
            shutil.copy2(str(src), str(dest))

    def _safe_dest(self, dest: Path) -> Path:
        """同名ファイルが存在する場合はサフィックスを付与して上書きを回避"""
        if self.dry_run:
            return dest

        if not dest.exists():
            return dest

        stem = dest.stem
        suffix = dest.suffix
        parent = dest.parent
        counter = 1
        while True:
            new_dest = parent / f'{stem}_{counter}{suffix}'
            if not new_dest.exists():
                return new_dest
            counter += 1

    def _log_summary(self) -> None:
        """処理結果のサマリーをログ出力"""
        s = self.stats
        logger.info('--- 処理結果 ---')
        logger.info('スキャン: %d ファイル', s.total_scanned)
        logger.info('分類済み: %d', s.organized)
        logger.info('重複:     %d', s.duplicates)
        logger.info('対応外:   %d', s.others)
        logger.info('エラー:   %d', s.errors)
        if s.duplicate_details:
            logger.info('--- 重複ファイル一覧 ---')
            for dup, orig in s.duplicate_details:
                logger.info('  %s == %s', Path(dup).name, Path(orig).name)
