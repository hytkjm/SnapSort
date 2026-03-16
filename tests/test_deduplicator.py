"""deduplicator モジュールのテスト"""

from pathlib import Path

from snapsort.deduplicator import Deduplicator


def test_identical_files_detected(tmp_path: Path):
    """同一内容のファイルが重複として検出される"""
    f1 = tmp_path / 'a.jpg'
    f2 = tmp_path / 'b.jpg'
    content = b'identical content for testing'
    f1.write_bytes(content)
    f2.write_bytes(content)

    dedup = Deduplicator()

    is_dup1, hash1, orig1 = dedup.check_duplicate(f1)
    assert is_dup1 is False
    assert orig1 is None
    dedup.register(hash1, f1)

    is_dup2, hash2, orig2 = dedup.check_duplicate(f2)
    assert is_dup2 is True
    assert hash2 == hash1
    assert orig2 == f1


def test_different_files_not_duplicate(tmp_path: Path):
    """異なる内容のファイルは重複にならない"""
    f1 = tmp_path / 'a.jpg'
    f2 = tmp_path / 'b.jpg'
    f1.write_bytes(b'content A')
    f2.write_bytes(b'content B')

    dedup = Deduplicator()

    is_dup1, hash1, _ = dedup.check_duplicate(f1)
    assert is_dup1 is False
    dedup.register(hash1, f1)

    is_dup2, hash2, _ = dedup.check_duplicate(f2)
    assert is_dup2 is False
    assert hash2 != hash1


def test_total_registered(tmp_path: Path):
    f1 = tmp_path / 'a.jpg'
    f1.write_bytes(b'data')

    dedup = Deduplicator()
    assert dedup.total_registered == 0

    _, h, _ = dedup.check_duplicate(f1)
    dedup.register(h, f1)
    assert dedup.total_registered == 1
