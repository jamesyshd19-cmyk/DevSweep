"""Data models for scan results, deletion summaries, and resource metadata."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path


class FolderType(str, Enum):
    """Classification of discovered directories."""

    DIRECTORY = "directory"
    NODE_MODULES = "node_modules"
    VENV = "venv"
    RUST_TARGET = "target"
    BUILD = "build"
    DIST = "dist"
    PYCACHE = "__pycache__"
    NEXT = ".next"
    NUXT = ".nuxt"
    COVERAGE = "coverage"
    PYTEST_CACHE = ".pytest_cache"
    OTHER = "other"


@dataclass(slots=True)
class ScanResult:
    """Represents a scanned directory entry and its computed metadata."""

    path: Path
    size_bytes: int
    folder_type: FolderType | str
    modified_time: datetime


@dataclass(slots=True)
class ScanSummary:
    """Aggregated summary of a directory scan."""

    total_size: int
    items: list[ScanResult] = field(default_factory=list)
    skipped_errors: list[tuple[Path, str]] = field(default_factory=list)

    @property
    def count(self) -> int:
        """Return the number of discovered items."""
        return len(self.items)
