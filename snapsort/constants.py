"""ファイル拡張子定義と定数"""

from __future__ import annotations

# 対応拡張子セット（すべて小文字）
PHOTO_EXTENSIONS_JPEG = {'.jpg', '.jpeg'}
PHOTO_EXTENSIONS_RAW = {
    '.arw',   # Sony
    '.cr2',   # Canon
    '.cr3',   # Canon
    '.nef',   # Nikon
    '.orf',   # Olympus
    '.raf',   # Fujifilm
    '.dng',   # Adobe DNG
    '.rw2',   # Panasonic
    '.pef',   # Pentax
}
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.mts'}

ALL_SUPPORTED = PHOTO_EXTENSIONS_JPEG | PHOTO_EXTENSIONS_RAW | VIDEO_EXTENSIONS

# 拡張子 → カテゴリマッピング
FORMAT_CATEGORY: dict[str, str] = {}
for ext in PHOTO_EXTENSIONS_JPEG:
    FORMAT_CATEGORY[ext] = 'JPEG'
for ext in PHOTO_EXTENSIONS_RAW:
    FORMAT_CATEGORY[ext] = 'RAW'
for ext in VIDEO_EXTENSIONS:
    FORMAT_CATEGORY[ext] = 'Video'

# デフォルト値
HASH_CHUNK_SIZE = 8192
DEFAULT_OUTPUT_DIR = 'output'
DUPLICATES_DIR = 'duplicates'
CAMERA_DIR = 'by_camera'
OTHERS_DIR = 'others'
UNKNOWN_DATE = 'unknown_date'
UNKNOWN_CAMERA = 'unknown_camera'
