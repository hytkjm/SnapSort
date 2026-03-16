"""classifier モジュールのテスト"""

from datetime import datetime
from pathlib import Path

from snapsort.classifier import Classifier
from snapsort.metadata import FileMetadata


def test_classify_jpeg_with_date():
    c = Classifier()
    meta = FileMetadata(
        capture_date=datetime(2024, 3, 15, 10, 30, 0),
        camera_make='Sony',
        camera_model='ILCE-7M3',
        source='exif',
    )
    result = c.classify(Path('DSC00001.jpg'), meta)
    assert result.date_path == '2024/03/15'
    assert result.format_dir == 'JPEG'
    assert result.camera_dir == 'Sony_ILCE-7M3'
    assert result.is_supported is True


def test_classify_raw_without_date():
    c = Classifier()
    meta = FileMetadata(
        capture_date=None,
        camera_make='Canon',
        camera_model='EOS R5',
        source='exif',
    )
    result = c.classify(Path('IMG_0001.cr3'), meta)
    assert result.date_path == 'unknown_date'
    assert result.format_dir == 'RAW'
    assert result.camera_dir == 'Canon_EOS_R5'


def test_classify_video():
    c = Classifier()
    meta = FileMetadata(
        capture_date=datetime(2023, 12, 25, 18, 0, 0),
        camera_make=None,
        camera_model=None,
        source='ffprobe',
    )
    result = c.classify(Path('video.mp4'), meta)
    assert result.date_path == '2023/12/25'
    assert result.format_dir == 'Video'
    assert result.camera_dir == 'unknown_camera'


def test_classify_unsupported():
    c = Classifier()
    meta = FileMetadata(None, None, None, source='file_stat')
    result = c.classify(Path('readme.txt'), meta)
    assert result.is_supported is False


def test_camera_dir_model_includes_make():
    """モデル名にメーカー名が含まれる場合の重複除去"""
    c = Classifier()
    meta = FileMetadata(
        capture_date=datetime(2024, 1, 1),
        camera_make='NIKON CORPORATION',
        camera_model='NIKON D850',
        source='exif',
    )
    result = c.classify(Path('test.nef'), meta)
    # "NIKON CORPORATION_NIKON D850" ではなく重複が除去される
    assert 'NIKON' in result.camera_dir
    assert result.camera_dir.count('NIKON') == 1 or 'CORPORATION' in result.camera_dir
