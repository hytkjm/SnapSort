"""organizer モジュールの統合テスト"""

from pathlib import Path

from snapsort.organizer import FileOrganizer


def _create_test_files(source: Path) -> None:
    """テスト用ファイルを作成"""
    # JPEG風ファイル
    (source / 'photo1.jpg').write_bytes(b'\xff\xd8\xff\xe0' + b'photo1_data')
    (source / 'photo2.jpg').write_bytes(b'\xff\xd8\xff\xe0' + b'photo2_data')

    # 重複ファイル（photo1と同じ内容）
    (source / 'photo1_copy.jpg').write_bytes(b'\xff\xd8\xff\xe0' + b'photo1_data')

    # 動画風ファイル
    (source / 'video.mp4').write_bytes(b'video_data_here')

    # 対応外ファイル
    (source / 'readme.txt').write_bytes(b'hello world')


def test_dry_run_does_not_create_files(tmp_path: Path):
    """dry-runモードではファイルが作成されない"""
    source = tmp_path / 'source'
    output = tmp_path / 'output'
    source.mkdir()
    _create_test_files(source)

    organizer = FileOrganizer(
        source_dir=source,
        output_dir=output,
        dry_run=True,
    )
    stats = organizer.run()

    assert stats.total_scanned == 5
    assert not output.exists()


def test_files_are_copied_not_moved(tmp_path: Path):
    """元ファイルが残っていること（コピーであること）を確認"""
    source = tmp_path / 'source'
    output = tmp_path / 'output'
    source.mkdir()
    _create_test_files(source)

    organizer = FileOrganizer(
        source_dir=source,
        output_dir=output,
    )
    stats = organizer.run()

    # 元ファイルがすべて残っている
    assert (source / 'photo1.jpg').exists()
    assert (source / 'photo2.jpg').exists()
    assert (source / 'photo1_copy.jpg').exists()
    assert (source / 'video.mp4').exists()
    assert (source / 'readme.txt').exists()

    # 出力先にファイルが作成されている
    assert stats.organized >= 2
    assert stats.duplicates == 1
    assert stats.others == 1


def test_duplicates_go_to_duplicates_folder(tmp_path: Path):
    """重複ファイルがduplicatesフォルダに入る"""
    source = tmp_path / 'source'
    output = tmp_path / 'output'
    source.mkdir()
    _create_test_files(source)

    organizer = FileOrganizer(
        source_dir=source,
        output_dir=output,
    )
    organizer.run()

    dup_dir = output / 'duplicates'
    assert dup_dir.exists()
    dup_files = list(dup_dir.iterdir())
    assert len(dup_files) == 1


def test_others_go_to_others_folder(tmp_path: Path):
    """対応外ファイルがothersフォルダに入る"""
    source = tmp_path / 'source'
    output = tmp_path / 'output'
    source.mkdir()
    _create_test_files(source)

    organizer = FileOrganizer(
        source_dir=source,
        output_dir=output,
    )
    organizer.run()

    others_dir = output / 'others'
    assert others_dir.exists()
    others_files = list(others_dir.iterdir())
    assert len(others_files) == 1
    assert others_files[0].name == 'readme.txt'


def test_no_overwrite_on_name_collision(tmp_path: Path):
    """同名ファイルがある場合にサフィックスが付与される"""
    source = tmp_path / 'source'
    output = tmp_path / 'output'
    source.mkdir()

    # 異なる内容で同じ名前
    sub1 = source / 'a'
    sub2 = source / 'b'
    sub1.mkdir()
    sub2.mkdir()
    (sub1 / 'readme.txt').write_bytes(b'content A')
    (sub2 / 'readme.txt').write_bytes(b'content B')

    organizer = FileOrganizer(
        source_dir=source,
        output_dir=output,
    )
    organizer.run()

    others_dir = output / 'others'
    others_files = sorted(f.name for f in others_dir.iterdir())
    assert len(others_files) == 2
    assert 'readme.txt' in others_files
    assert 'readme_1.txt' in others_files
