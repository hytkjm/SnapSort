"""EXIF / 動画メタデータの抽出"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import exifread

from .constants import FORMAT_CATEGORY, VIDEO_EXTENSIONS

logger = logging.getLogger('snapsort')


@dataclass
class FileMetadata:
    """ファイルから抽出したメタデータ"""
    capture_date: datetime | None
    camera_make: str | None
    camera_model: str | None
    source: str  # 'exif', 'ffprobe', 'file_stat'


class MetadataExtractor:
    """写真・動画ファイルからメタデータを抽出する"""

    def __init__(self) -> None:
        self._ffprobe_available: bool | None = None

    def extract(self, filepath: Path) -> FileMetadata:
        """ファイルからメタデータを抽出する。

        写真はEXIF、動画はffprobeを使用。
        取得できない場合はファイル日時にフォールバック。
        """
        ext = filepath.suffix.lower()
        category = FORMAT_CATEGORY.get(ext)

        if category in ('JPEG', 'RAW'):
            meta = self._extract_exif(filepath)
            if meta.capture_date is not None:
                return meta

        if ext in VIDEO_EXTENSIONS:
            meta = self._extract_video_meta(filepath)
            if meta.capture_date is not None:
                return meta

        return self._extract_from_stat(filepath)

    def _extract_exif(self, filepath: Path) -> FileMetadata:
        """exifreadを使ってEXIF情報を取得"""
        try:
            with open(filepath, 'rb') as f:
                tags = exifread.process_file(f, details=False)

            capture_date = self._parse_exif_date(tags)
            camera_make = self._clean_string(tags.get('Image Make'))
            camera_model = self._clean_string(tags.get('Image Model'))

            return FileMetadata(
                capture_date=capture_date,
                camera_make=camera_make,
                camera_model=camera_model,
                source='exif',
            )
        except Exception as e:
            logger.warning('EXIF読み取りエラー: %s - %s', filepath.name, e)
            return FileMetadata(None, None, None, source='exif')

    def _parse_exif_date(self, tags: dict) -> datetime | None:
        """EXIFタグから日時を解析"""
        for tag_name in ('EXIF DateTimeOriginal', 'EXIF DateTimeDigitized', 'Image DateTime'):
            tag = tags.get(tag_name)
            if tag is None:
                continue
            date_str = str(tag).strip()
            for fmt in ('%Y:%m:%d %H:%M:%S', '%Y-%m-%d %H:%M:%S'):
                try:
                    return datetime.strptime(date_str, fmt)
                except ValueError:
                    continue
        return None

    def _extract_video_meta(self, filepath: Path) -> FileMetadata:
        """ffprobeを使って動画メタデータを取得"""
        if not self._is_ffprobe_available():
            return FileMetadata(None, None, None, source='ffprobe')

        try:
            result = subprocess.run(
                [
                    'ffprobe', '-v', 'quiet',
                    '-print_format', 'json',
                    '-show_format', '-show_streams',
                    str(filepath),
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode != 0:
                return FileMetadata(None, None, None, source='ffprobe')

            data = json.loads(result.stdout)
            fmt_tags = data.get('format', {}).get('tags', {})

            capture_date = self._parse_video_date(fmt_tags)
            camera_make = fmt_tags.get('make') or fmt_tags.get('com.apple.quicktime.make')
            camera_model = fmt_tags.get('model') or fmt_tags.get('com.apple.quicktime.model')

            return FileMetadata(
                capture_date=capture_date,
                camera_make=camera_make,
                camera_model=camera_model,
                source='ffprobe',
            )
        except Exception as e:
            logger.warning('動画メタデータ読み取りエラー: %s - %s', filepath.name, e)
            return FileMetadata(None, None, None, source='ffprobe')

    def _parse_video_date(self, tags: dict) -> datetime | None:
        """動画メタデータから日時を解析"""
        for key in ('creation_time', 'date', 'com.apple.quicktime.creationdate'):
            val = tags.get(key)
            if val is None:
                continue
            # ISO 8601 形式: "2024-01-15T14:30:00.000000Z"
            val = re.sub(r'\.\d+', '', str(val))  # ミリ秒除去
            val = val.replace('Z', '+00:00')
            for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'):
                try:
                    return datetime.strptime(val, fmt)
                except ValueError:
                    continue
        return None

    def _extract_from_stat(self, filepath: Path) -> FileMetadata:
        """ファイルシステムの更新日時を使用（フォールバック）"""
        try:
            mtime = filepath.stat().st_mtime
            capture_date = datetime.fromtimestamp(mtime)
        except OSError:
            capture_date = None

        return FileMetadata(
            capture_date=capture_date,
            camera_make=None,
            camera_model=None,
            source='file_stat',
        )

    def _is_ffprobe_available(self) -> bool:
        """ffprobeが利用可能か確認（結果をキャッシュ）"""
        if self._ffprobe_available is None:
            self._ffprobe_available = shutil.which('ffprobe') is not None
            if not self._ffprobe_available:
                logger.warning(
                    'ffprobeが見つかりません。動画のメタデータはファイル日時を使用します。'
                    'ffmpegをインストールすると動画の撮影日時を正確に取得できます。'
                )
        return self._ffprobe_available

    @staticmethod
    def _clean_string(tag) -> str | None:
        """EXIFタグ値を文字列に変換してクリーニング"""
        if tag is None:
            return None
        s = str(tag).strip()
        return s if s else None
