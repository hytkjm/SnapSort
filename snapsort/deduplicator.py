"""SHA-256ベースの重複ファイル検出"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from .constants import HASH_CHUNK_SIZE

logger = logging.getLogger('snapsort')


class Deduplicator:
    """ファイルハッシュによる重複検出

    check_duplicate → register の2ステップで使用する。
    dry-runモードではcheckのみでregisterしないことで、
    実行時と同じ重複検出結果をプレビューできる。
    """

    def __init__(self) -> None:
        self._hash_registry: dict[str, Path] = {}

    def compute_hash(self, filepath: Path) -> str:
        """SHA-256ハッシュをチャンク読みで計算"""
        sha256 = hashlib.sha256()
        with open(filepath, 'rb') as f:
            while True:
                chunk = f.read(HASH_CHUNK_SIZE)
                if not chunk:
                    break
                sha256.update(chunk)
        return sha256.hexdigest()

    def check_duplicate(self, filepath: Path) -> tuple[bool, str, Path | None]:
        """重複かどうか判定する。

        Returns:
            (is_duplicate, hash_hex, original_path)
            originalは重複時のみ、最初に登録されたファイルパスを返す。
        """
        file_hash = self.compute_hash(filepath)
        original = self._hash_registry.get(file_hash)
        if original is not None:
            logger.debug('重複検出: %s == %s', filepath.name, original.name)
            return True, file_hash, original
        return False, file_hash, None

    def register(self, file_hash: str, filepath: Path) -> None:
        """ハッシュをレジストリに登録"""
        self._hash_registry[file_hash] = filepath

    @property
    def total_registered(self) -> int:
        return len(self._hash_registry)
