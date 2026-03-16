"""ファイル分類ロジック"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .constants import ALL_SUPPORTED, FORMAT_CATEGORY, UNKNOWN_CAMERA, UNKNOWN_DATE
from .metadata import FileMetadata


@dataclass
class ClassificationResult:
    """分類結果"""
    date_path: str       # "2024/01/15" or "unknown_date"
    format_dir: str      # "JPEG", "RAW", "Video"
    camera_dir: str      # "Sony_ILCE-7M3" or "unknown_camera"
    is_supported: bool   # 対応ファイル形式かどうか


class Classifier:
    """メタデータからファイルの分類先を決定する"""

    def classify(self, filepath: Path, metadata: FileMetadata) -> ClassificationResult:
        ext = filepath.suffix.lower()

        if ext not in ALL_SUPPORTED:
            return ClassificationResult(
                date_path=UNKNOWN_DATE,
                format_dir='',
                camera_dir=UNKNOWN_CAMERA,
                is_supported=False,
            )

        # 日時パス
        if metadata.capture_date is not None:
            dt = metadata.capture_date
            date_path = f'{dt.year:04d}/{dt.month:02d}/{dt.day:02d}'
        else:
            date_path = UNKNOWN_DATE

        # ファイル形式
        format_dir = FORMAT_CATEGORY.get(ext, 'Other')

        # カメラ名
        camera_dir = self._build_camera_dir(metadata.camera_make, metadata.camera_model)

        return ClassificationResult(
            date_path=date_path,
            format_dir=format_dir,
            camera_dir=camera_dir,
            is_supported=True,
        )

    @staticmethod
    def _build_camera_dir(make: str | None, model: str | None) -> str:
        """メーカーとモデルからフォルダ名を生成"""
        if make is None and model is None:
            return UNKNOWN_CAMERA

        parts = []
        if make:
            parts.append(make.strip())
        if model:
            # モデル名にメーカー名が含まれている場合は除去
            model_clean = model.strip()
            if make and model_clean.lower().startswith(make.strip().lower()):
                model_clean = model_clean[len(make.strip()):].strip()
            if model_clean:
                parts.append(model_clean)

        if not parts:
            return UNKNOWN_CAMERA

        name = '_'.join(parts)
        # ファイルシステムで安全な文字のみ残す
        name = re.sub(r'[<>:"/\\|?*]', '_', name)
        name = re.sub(r'\s+', '_', name)
        name = re.sub(r'_+', '_', name)
        return name.strip('_')
