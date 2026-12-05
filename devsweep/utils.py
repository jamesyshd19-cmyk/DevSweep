"""Shared formatting and filesystem helper utilities."""

import os
from pathlib import Path

_SIZE_UNITS: tuple[str, ...] = ("B", "KB", "MB", "GB", "TB", "PB")


def format_size(size_bytes: int) -> str:
    """Format a byte count into a human-readable string (e.g. '1.5 GB', '340 MB')."""
    if size_bytes < 0:
        raise ValueError(f"size_bytes must be non-negative, got {size_bytes}")

    if size_bytes < 1024:
        return f"{size_bytes} B"

    value = float(size_bytes)
    unit_index = 0
    while value >= 1024.0 and unit_index < len(_SIZE_UNITS) - 1:
        value /= 1024.0
        unit_index += 1

    formatted = f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{formatted} {_SIZE_UNITS[unit_index]}"


def is_entry_link(entry: os.DirEntry[str]) -> bool:
    """Return True if a directory entry is a symlink or Windows NTFS junction."""
    try:
        if entry.is_symlink():
            return True
        is_junction = getattr(entry, "is_junction", None)
        if callable(is_junction):
            return bool(is_junction())
        return is_path_junction(Path(entry.path))
    except OSError:
        return True


def resolve_user_path(path: Path) -> Path:
    """Expand leading `~` using Path.home() and resolve to an absolute path."""
    raw = str(path)
    if raw == "~":
        return Path.home().resolve()
    if raw.startswith(("~/", "~\\")):
        return (Path.home() / raw[2:]).resolve()
    return path.expanduser().resolve()


def is_path_junction(path: Path) -> bool:
    """Return True if path is a Windows NTFS junction (safe fallback on <3.12)."""
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return False
    return False
