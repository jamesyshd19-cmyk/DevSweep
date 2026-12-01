"""Directory scanning and cleanable folder classification logic."""

from collections.abc import Sequence
from datetime import datetime, timezone
import os
from pathlib import Path

from devsweep.models import FolderType, ScanResult, ScanSummary
from devsweep.utils import is_entry_link


def calculate_dir_size(path: Path) -> int:
    """Recursively calculate total byte size of a directory, skipping unreadable entries."""
    total_size = 0
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                if is_entry_link(entry):
                    continue
                try:
                    if entry.is_file(follow_symlinks=False):
                        total_size += entry.stat(follow_symlinks=False).st_size
                    elif entry.is_dir(follow_symlinks=False):
                        total_size += calculate_dir_size(Path(entry.path))
                except (PermissionError, OSError):
                    continue
    except (PermissionError, OSError):
        return 0
    return total_size


def _walk_subdirectories(
    dir_path: Path,
    results: list[ScanResult],
    skipped_errors: list[tuple[Path, str]] | None = None,
) -> int | None:
    """Walk dir_path in one DFS pass, collecting readable subdirectories and their byte sizes."""
    total_size = 0
    try:
        with os.scandir(dir_path) as entries:
            entry_list = list(entries)
    except (PermissionError, OSError) as exc:
        if skipped_errors is not None:
            skipped_errors.append((dir_path, str(exc)))
        return None

    for entry in entry_list:
        if is_entry_link(entry):
            continue
        try:
            if entry.is_file(follow_symlinks=False):
                total_size += entry.stat(follow_symlinks=False).st_size
            elif entry.is_dir(follow_symlinks=False):
                entry_path = Path(entry.path)
                mtime = entry.stat(follow_symlinks=False).st_mtime
                subdir_size = _walk_subdirectories(entry_path, results, skipped_errors)
                if subdir_size is None:
                    continue
                total_size += subdir_size
                results.append(
                    ScanResult(
                        path=entry_path,
                        size_bytes=subdir_size,
                        folder_type=FolderType.DIRECTORY,
                        modified_time=datetime.fromtimestamp(mtime, tz=timezone.utc),
                    )
                )
        except (PermissionError, OSError) as exc:
            if skipped_errors is not None:
                skipped_errors.append((Path(entry.path), str(exc)))
            continue

    return total_size


def scan_directory(path: Path) -> list[ScanResult]:
    """Scan path recursively and return ScanResult entries for all readable subdirectories."""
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
