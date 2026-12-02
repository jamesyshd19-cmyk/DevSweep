"""Directory scanning and cleanable folder classification logic."""

from collections.abc import Sequence
from datetime import datetime, timezone
import os
from pathlib import Path

from devsweep.models import FolderType, ScanResult, ScanSummary
from devsweep.utils import is_entry_link, is_path_junction

_CLEANABLE_FOLDER_MAP: dict[str, FolderType] = {
    "node_modules": FolderType.NODE_MODULES,
    ".venv": FolderType.VENV,
    "venv": FolderType.VENV,
    "target": FolderType.RUST_TARGET,
    "dist": FolderType.DIST,
    "build": FolderType.BUILD,
    "__pycache__": FolderType.PYCACHE,
    ".next": FolderType.NEXT,
    ".nuxt": FolderType.NUXT,
    "coverage": FolderType.COVERAGE,
    ".pytest_cache": FolderType.PYTEST_CACHE,
}

_VENV_MARKERS: tuple[tuple[str, ...], ...] = (
    ("pyvenv.cfg",),
    ("Scripts", "python.exe"),
    ("Scripts", "activate"),
    ("Scripts", "Activate.ps1"),
    ("bin", "python"),
    ("bin", "python3"),
    ("bin", "activate"),
)


def _has_virtualenv_marker(path: Path) -> bool:
    """Return True if path contains standard Python virtualenv marker files."""
    for parts in _VENV_MARKERS:
        try:
            if path.joinpath(*parts).is_file():
                return True
        except OSError:
            continue
    return False


def classify_folder(path: Path) -> FolderType | None:
    """Return the FolderType for a cleanable directory, or None if not cleanable."""
    try:
        if not path.is_dir() or path.is_symlink() or is_path_junction(path):
            return None
    except OSError:
        return None

    name = path.name
    if name in _CLEANABLE_FOLDER_MAP:
        return _CLEANABLE_FOLDER_MAP[name]

    # Guard against matching plain config folders named `.env` unless it is a virtualenv.
    if name == ".env" and _has_virtualenv_marker(path):
        return FolderType.VENV

    return None


def is_cleanable_folder(path: Path) -> bool:
    """Return True if path is a recognized cleanable developer directory."""
    return classify_folder(path) is not None


def _calculate_dir_size_checked(path: Path) -> int | None:
    """Calculate directory byte size, returning None if path itself is unreadable."""
    total_size = 0
    try:
        with os.scandir(path) as entries:
            entry_list = list(entries)
    except (PermissionError, OSError):
        return None

    for entry in entry_list:
        if is_entry_link(entry):
            continue
        try:
            if entry.is_file(follow_symlinks=False):
                total_size += entry.stat(follow_symlinks=False).st_size
            elif entry.is_dir(follow_symlinks=False):
                total_size += calculate_dir_size(Path(entry.path))
        except (PermissionError, OSError):
            continue
    return total_size


def calculate_dir_size(path: Path) -> int:
    """Recursively calculate total byte size of a directory, skipping unreadable entries."""
    size = _calculate_dir_size_checked(path)
    return 0 if size is None else size


def _walk_subdirectories(
    dir_path: Path,
    results: list[ScanResult],
    skipped_errors: list[tuple[Path, str]] | None = None,
) -> None:
    """Walk dir_path recursively, recording and pruning recognized cleanable folders."""
    try:
        with os.scandir(dir_path) as entries:
            entry_list = list(entries)
    except (PermissionError, OSError) as exc:
        if skipped_errors is not None:
            skipped_errors.append((dir_path, str(exc)))
        return

    for entry in entry_list:
        if is_entry_link(entry):
            continue
        try:
            if not entry.is_dir(follow_symlinks=False):
                continue

            entry_path = Path(entry.path)
            folder_type = classify_folder(entry_path)
            if folder_type is not None:
                mtime = entry.stat(follow_symlinks=False).st_mtime
                dir_size = _calculate_dir_size_checked(entry_path)
                if dir_size is None:
                    if skipped_errors is not None:
                        skipped_errors.append((entry_path, "Permission denied"))
                    continue
                results.append(
                    ScanResult(
                        path=entry_path,
                        size_bytes=dir_size,
                        folder_type=folder_type,
                        modified_time=datetime.fromtimestamp(mtime, tz=timezone.utc),
                    )
                )
                # Prune traversal: do not recurse inside a cleanable folder
                # to avoid double-counting nested dependencies or caches.
                continue

            _walk_subdirectories(entry_path, results, skipped_errors)
        except (PermissionError, OSError) as exc:
            if skipped_errors is not None:
                skipped_errors.append((Path(entry.path), str(exc)))
            continue


def scan_directory(path: Path) -> list[ScanResult]:
    """Scan path recursively and return ScanResult entries for cleanable folders."""
    target = path.expanduser()
    if not target.exists():
        raise FileNotFoundError(f"Directory does not exist: {path}")
    if not target.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {path}")

    results: list[ScanResult] = []
    _walk_subdirectories(target, results)
    results.sort(key=lambda item: item.path)
    return results


def calculate_total_size(results: Sequence[ScanResult]) -> int:
    """Return the sum of size_bytes across the given ScanResult items."""
    return sum(item.size_bytes for item in results)


def summarize_scan(
    results: list[ScanResult],
    skipped_errors: list[tuple[Path, str]] | None = None,
) -> ScanSummary:
    """Build a ScanSummary from scanned results."""
    return ScanSummary(
        total_size=calculate_total_size(results),
        items=results,
        skipped_errors=skipped_errors if skipped_errors is not None else [],
    )
