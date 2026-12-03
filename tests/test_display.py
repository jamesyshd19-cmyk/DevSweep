"""Unit tests for DevSweep Rich display components."""

from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import re

from rich.console import Console

from devsweep.display import (
    FOLDER_TYPE_STYLES,
    get_console,
    get_folder_style,
    scanning_spinner,
    show_error,
    show_scan_results,
)
from devsweep.models import FolderType, ScanResult

ANSI_COLOR_RE = re.compile(r"\x1b\[[0-9;]*m")


def test_get_folder_style_mapping() -> None:
    """Verify distinct styles exist for cleanable folder types with safe fallback."""
    cleanable_types = [
        FolderType.NODE_MODULES,
        FolderType.VENV,
        FolderType.RUST_TARGET,
        FolderType.DIST,
        FolderType.BUILD,
        FolderType.PYCACHE,
        FolderType.NEXT,
        FolderType.NUXT,
        FolderType.COVERAGE,
        FolderType.PYTEST_CACHE,
    ]
    for folder_type in cleanable_types:
        assert folder_type in FOLDER_TYPE_STYLES
        assert get_folder_style(folder_type) == FOLDER_TYPE_STYLES[folder_type]
        assert get_folder_style(folder_type.value) == FOLDER_TYPE_STYLES[folder_type]

    assert get_folder_style("unknown_custom_type") == "white"


def test_show_scan_results_table_and_summary(tmp_path: Path) -> None:
    """Verify Rich table renders Path, Type, Size columns sorted largest-first."""
    now = datetime.now(tz=timezone.utc)
    small_venv = ScanResult(
        path=tmp_path / "api" / ".venv",
        size_bytes=512 * 1024,
        folder_type=FolderType.VENV,
        modified_time=now,
    )
    large_nm = ScanResult(
        path=tmp_path / "web" / "node_modules",
        size_bytes=2 * 1024 * 1024,
        folder_type=FolderType.NODE_MODULES,
        modified_time=now,
    )

    buffer = StringIO()
    console = Console(file=buffer, no_color=True, width=100, highlight=False)
    show_scan_results([small_venv, large_nm], console=console, base_path=tmp_path)
    output = buffer.getvalue()

    assert "Path" in output
    assert "Type" in output
    assert "Size" in output
    assert "node_modules" in output
    assert "venv" in output
    assert "2 MB" in output
    assert "512 KB" in output
    assert "2.5 MB" in output
    assert "Folders found: 2" in output
    assert output.index("node_modules") < output.index(".venv")


def test_show_scan_results_no_color_disables_ansi_sequences(tmp_path: Path) -> None:
    """Verify get_console(no_color=True) emits no ANSI color codes."""
    now = datetime.now(tz=timezone.utc)
    item = ScanResult(
        path=tmp_path / "node_modules",
        size_bytes=1024,
        folder_type=FolderType.NODE_MODULES,
        modified_time=now,
    )

    colored_buf = StringIO()
    colored_console = Console(
        file=colored_buf, force_terminal=True, color_system="truecolor", width=100
    )
    show_scan_results([item], console=colored_console, base_path=tmp_path)
    assert ANSI_COLOR_RE.search(colored_buf.getvalue()) is not None

    plain_buf = StringIO()
    plain_console = Console(
        file=plain_buf,
        force_terminal=True,
        no_color=True,
        width=100,
        highlight=False,
    )
    show_scan_results([item], console=plain_console, base_path=tmp_path)
    assert ANSI_COLOR_RE.search(plain_buf.getvalue()) is None


def test_show_scan_results_default_signature_and_brackets_in_path(
    tmp_path: Path, capsys
) -> None:  # type: ignore[no-untyped-def]
    """Verify single-argument show_scan_results works and preserves literal brackets."""
    now = datetime.now(tz=timezone.utc)
    item = ScanResult(
        path=tmp_path / "app" / "[slug]" / ".next",
        size_bytes=2048,
        folder_type=FolderType.NEXT,
        modified_time=now,
    )

    show_scan_results([item])
    captured = capsys.readouterr().out
    assert "[slug]" in captured
    assert ".next" in captured
    assert "2 KB" in captured


def test_show_scan_results_empty(tmp_path: Path) -> None:
    """Verify empty state displays a clear message and 0 B reclaimable."""
    buffer = StringIO()
    console = Console(file=buffer, no_color=True, width=100, highlight=False)
    show_scan_results([], console=console, base_path=tmp_path)
    output = buffer.getvalue()

    assert "No cleanable folders found" in output
    assert "0 B" in output


def test_scanning_spinner_and_show_error() -> None:
    """Verify scanning_spinner context manager and show_error execute cleanly."""
    buffer = StringIO()
    console = Console(file=buffer, no_color=True, width=100, highlight=False)
    with scanning_spinner(console, message="Scanning sample..."):
        pass
    show_error("Something went [wrong]", console=console)

    output = buffer.getvalue()
    assert "Error:" in output
    assert "Something went [wrong]" in output
    assert get_console(no_color=True).no_color is True
