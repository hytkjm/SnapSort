"""metadata モジュールのテスト"""

from pathlib import Path
from unittest.mock import patch

from snapsort.metadata import MetadataExtractor


def test_fallback_to_stat(tmp_path: Path):
    """EXIF情報がないファイルはファイル日時にフォールバック"""
    f = tmp_path / 'no_exif.jpg'
    f.write_bytes(b'\xff\xd8\xff\xe0' + b'\x00' * 100)  # 最小限のJPEGヘッダ風

    extractor = MetadataExtractor()
    meta = extractor.extract(f)

    assert meta.capture_date is not None
    assert meta.source == 'file_stat'


def test_video_without_ffprobe(tmp_path: Path):
    """ffprobeがない場合でもファイル日時で動作する"""
    f = tmp_path / 'video.mp4'
    f.write_bytes(b'\x00' * 100)

    extractor = MetadataExtractor()
    with patch('shutil.which', return_value=None):
        extractor._ffprobe_available = None  # キャッシュリセット
        meta = extractor.extract(f)

    assert meta.capture_date is not None
    assert meta.source == 'file_stat'
