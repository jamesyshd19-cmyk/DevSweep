"""Unit tests for DevSweep models, size formatting, and directory scanner."""

from datetime import datetime, timezone
import os
from pathlib import Path

import pytest

from devsweep.models import FolderType, ScanResult, ScanSummary
from devsweep.scanner import (
    calculate_dir_size,
    calculate_total_size,
    classify_folder,
    is_cleanable_folder,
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


@pytest.mark.parametrize(
    ("folder_name", "expected_type"),
    [
        ("node_modules", FolderType.NODE_MODULES),
        (".venv", FolderType.VENV),
        ("venv", FolderType.VENV),
        ("target", FolderType.RUST_TARGET),
        ("dist", FolderType.DIST),
        ("build", FolderType.BUILD),
        ("__pycache__", FolderType.PYCACHE),
        (".next", FolderType.NEXT),
        (".nuxt", FolderType.NUXT),
        ("coverage", FolderType.COVERAGE),
        (".pytest_cache", FolderType.PYTEST_CACHE),
    ],
)
def test_classify_and_is_cleanable_all_folder_types(
    tmp_path: Path, folder_name: str, expected_type: FolderType
) -> None:
    """Verify every supported cleanable folder name maps to its expected FolderType."""
    folder = tmp_path / folder_name
    folder.mkdir()

    assert is_cleanable_folder(folder) is True
    assert classify_folder(folder) == expected_type


@pytest.mark.parametrize(
    "marker_parts",
    [
        ("pyvenv.cfg",),
        ("Scripts", "python.exe"),
        ("bin", "python"),
    ],
)
def test_env_directory_classified_only_with_virtualenv_marker(
    tmp_path: Path, marker_parts: tuple[str, ...]
) -> None:
    """Verify `.env` directory is detected as virtualenv only when markers exist."""
    env_dir = tmp_path / ".env"
    marker = env_dir.joinpath(*marker_parts)
    marker.parent.mkdir(parents=True)
    marker.write_text("home = /usr/bin\n", encoding="utf-8")

    assert is_cleanable_folder(env_dir) is True
    assert classify_folder(env_dir) == FolderType.VENV


def test_non_cleanable_and_plain_env_ignored(tmp_path: Path) -> None:
    """Verify regular folders, `.env` files, and plain `.env` dirs are not cleanable."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    plain_env_dir = tmp_path / "other" / ".env"
    plain_env_dir.mkdir(parents=True)
    env_file = tmp_path / ".env"
    env_file.write_text("SECRET=123\n", encoding="utf-8")
    nm_file = tmp_path / "node_modules"
    nm_file.write_text("not a dir", encoding="utf-8")

    assert is_cleanable_folder(src_dir) is False
    assert is_cleanable_folder(plain_env_dir) is False
    assert is_cleanable_folder(env_file) is False
    assert is_cleanable_folder(nm_file) is False


def test_scan_directory_empty(tmp_path: Path) -> None:
    """Verify scanning an empty directory yields no results."""
    assert scan_directory(tmp_path) == []


def test_scan_directory_filters_and_prunes_cleanable_folders(tmp_path: Path) -> None:
    """Verify scanner returns only cleanable folders and avoids nested double-counting."""
    js_app = tmp_path / "web_app"
    nm = js_app / "node_modules"
    nested_nm = nm / "pkg" / "node_modules"
    next_dir = js_app / ".next"
    nested_nm.mkdir(parents=True)
    next_dir.mkdir(parents=True)
    (js_app / "src").mkdir()
    (js_app / "src" / "index.ts").write_bytes(b"s" * 999)
    (nm / "top.js").write_bytes(b"t" * 100)
    (nested_nm / "inner.js").write_bytes(b"i" * 200)
    (next_dir / "cache.bin").write_bytes(b"c" * 50)

    py_app = tmp_path / "py_app"
    venv = py_app / ".venv"
    venv_cache = venv / "lib" / "__pycache__"
    app_cache = py_app / "pkg" / "__pycache__"
    pytest_cache = py_app / ".pytest_cache"
    venv_cache.mkdir(parents=True)
    app_cache.mkdir(parents=True)
    pytest_cache.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_bytes(b"v" * 40)
    (venv_cache / "mod.pyc").write_bytes(b"p" * 60)
    (app_cache / "app.pyc").write_bytes(b"a" * 30)
    (pytest_cache / "state").write_bytes(b"q" * 20)

    results = scan_directory(tmp_path)
    by_path = {item.path: item for item in results}

    assert set(by_path.keys()) == {nm, next_dir, venv, app_cache, pytest_cache}
    assert by_path[nm].folder_type == FolderType.NODE_MODULES
    assert by_path[nm].size_bytes == 300
    assert by_path[next_dir].folder_type == FolderType.NEXT
    assert by_path[next_dir].size_bytes == 50
    assert by_path[venv].folder_type == FolderType.VENV
    assert by_path[venv].size_bytes == 100
    assert by_path[app_cache].folder_type == FolderType.PYCACHE
    assert by_path[app_cache].size_bytes == 30
    assert by_path[pytest_cache].folder_type == FolderType.PYTEST_CACHE
    assert by_path[pytest_cache].size_bytes == 20

    for item in results:
        assert isinstance(item.modified_time, datetime)
        assert item.modified_time.tzinfo == timezone.utc


def test_scan_directory_skips_unreadable_subdirectory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify PermissionError on one folder does not abort scanning sibling folders."""
    readable_venv = tmp_path / "proj_a" / "venv"
    locked_nm = tmp_path / "proj_b" / "node_modules"
    readable_venv.mkdir(parents=True)
    locked_nm.mkdir(parents=True)
    (readable_venv / "data.bin").write_bytes(b"d" * 64)

    real_scandir = os.scandir

    def fake_scandir(path: Path | str = "."):  # type: ignore[no-untyped-def]
        if Path(path) == locked_nm:
            raise PermissionError("Access denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", fake_scandir)

    results = scan_directory(tmp_path)
    assert [item.path for item in results] == [readable_venv]
    assert results[0].folder_type == FolderType.VENV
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
        ScanResult(tmp_path / "node_modules", 100, FolderType.NODE_MODULES, now),
        ScanResult(tmp_path / ".venv", 250, FolderType.VENV, now),
    ]

    assert calculate_total_size(items) == 350
    summary = summarize_scan(items)
    assert isinstance(summary, ScanSummary)
    assert summary.total_size == 350
    assert summary.count == 2
    assert summary.items == items
