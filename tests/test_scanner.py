"""Unit tests for DevSweep models, size formatting, and directory scanner."""

from datetime import datetime, timezone
import os
from pathlib import Path

import pytest

from devsweep.models import FolderType, ScanResult, ScanSummary
from devsweep.scanner import (
    calculate_dir_size,
    calculate_total_size,
    scan_directory,
    summarize_scan,
)
from devsweep.utils import format_size


def test_format_size() -> None:
    """Verify human-readable byte formatting across size scales."""
    assert format_size(0) == "0 B"
    assert format_size(512) == "512 B"
    assert format_size(1024) == "1 KB"
    assert format_size(1536) == "1.5 KB"
    assert format_size(340 * 1024 * 1024) == "340 MB"
    assert format_size(int(1.5 * 1024**3)) == "1.5 GB"
    assert format_size(2 * 1024**4) == "2 TB"


def test_format_size_negative_raises() -> None:
    """Verify format_size rejects negative byte counts."""
    with pytest.raises(ValueError, match="non-negative"):
        format_size(-1)


def test_calculate_dir_size(tmp_path: Path) -> None:
    """Verify recursive byte calculation across nested files and empty directories."""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert calculate_dir_size(empty_dir) == 0

    nested_dir = tmp_path / "project" / "sub"
    nested_dir.mkdir(parents=True)
    (tmp_path / "project" / "a.bin").write_bytes(b"a" * 120)
    (nested_dir / "b.bin").write_bytes(b"b" * 380)

    assert calculate_dir_size(tmp_path / "project") == 500


def test_calculate_dir_size_handles_permission_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify calculate_dir_size returns 0 when directory cannot be scanned."""
    locked = tmp_path / "locked"
    locked.mkdir()

    real_scandir = os.scandir

    def fake_scandir(path: Path | str = "."):  # type: ignore[no-untyped-def]
        if Path(path) == locked:
            raise PermissionError("Access denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", fake_scandir)
    assert calculate_dir_size(locked) == 0


def test_scan_directory_empty(tmp_path: Path) -> None:
    """Verify scanning an empty directory yields no results."""
    assert scan_directory(tmp_path) == []


def test_scan_directory_collects_subdirectories(tmp_path: Path) -> None:
    """Verify scan_directory returns ScanResult metadata for each subdirectory."""
    proj_a = tmp_path / "proj_a"
    proj_a_nested = proj_a / "nested"
    proj_b = tmp_path / "proj_b"
    proj_a_nested.mkdir(parents=True)
    proj_b.mkdir()

    (tmp_path / "root_file.txt").write_bytes(b"x" * 10)
    (proj_a / "file1.txt").write_bytes(b"1" * 100)
    (proj_a_nested / "file2.txt").write_bytes(b"2" * 250)
    (proj_b / "file3.txt").write_bytes(b"3" * 50)

    results = scan_directory(tmp_path)
    by_path = {item.path: item for item in results}

    assert set(by_path.keys()) == {proj_a, proj_a_nested, proj_b}
    assert by_path[proj_a].size_bytes == 350
    assert by_path[proj_a_nested].size_bytes == 250
    assert by_path[proj_b].size_bytes == 50

    for item in results:
        assert item.folder_type == FolderType.DIRECTORY
        assert isinstance(item.modified_time, datetime)
        assert item.modified_time.tzinfo == timezone.utc


def test_scan_directory_skips_unreadable_subdirectory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify PermissionError on one folder does not abort scanning sibling folders."""
    readable = tmp_path / "readable"
    locked = tmp_path / "locked"
    readable.mkdir()
    locked.mkdir()
    (readable / "data.bin").write_bytes(b"d" * 64)

    real_scandir = os.scandir

    def fake_scandir(path: Path | str = "."):  # type: ignore[no-untyped-def]
        if Path(path) == locked:
            raise PermissionError("Access denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", fake_scandir)

    results = scan_directory(tmp_path)
    assert [item.path for item in results] == [readable]
    assert results[0].size_bytes == 64


def test_scan_directory_invalid_paths(tmp_path: Path) -> None:
    """Verify scan_directory rejects missing paths and regular files."""
    with pytest.raises(FileNotFoundError):
        scan_directory(tmp_path / "does_not_exist")

    file_path = tmp_path / "file.txt"
    file_path.write_text("hello", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        scan_directory(file_path)


def test_calculate_total_size_and_summary(tmp_path: Path) -> None:
    """Verify total size aggregation and ScanSummary creation."""
    now = datetime.now(tz=timezone.utc)
    items = [
        ScanResult(tmp_path / "a", 100, FolderType.DIRECTORY, now),
        ScanResult(tmp_path / "b", 250, FolderType.DIRECTORY, now),
    ]

    assert calculate_total_size(items) == 350
    summary = summarize_scan(items)
    assert isinstance(summary, ScanSummary)
    assert summary.total_size == 350
    assert summary.count == 2
    assert summary.items == items
