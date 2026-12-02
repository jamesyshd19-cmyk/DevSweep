"""Smoke and command tests for the DevSweep CLI."""

from pathlib import Path

from typer.testing import CliRunner

from devsweep import __version__
from devsweep.cli import app

runner = CliRunner()


def test_cli_help() -> None:
    """Verify that `devsweep --help` displays help text and available commands."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "DevSweep" in result.stdout or "devsweep" in result.stdout
    assert "version" in result.stdout
    assert "scan" in result.stdout


def test_cli_version() -> None:
    """Verify that `devsweep version` prints the current package version."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_cli_scan_directory(tmp_path: Path) -> None:
    """Verify `devsweep scan <path>` prints cleanable folder count and folder types."""
    (tmp_path / "src").mkdir()
    (tmp_path / "app" / "node_modules").mkdir(parents=True)
    (tmp_path / "api" / ".venv").mkdir(parents=True)

    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "2" in result.stdout
    assert "[node_modules]" in result.stdout
    assert "[venv]" in result.stdout
    assert "src" not in result.stdout


def test_cli_scan_empty_directory(tmp_path: Path) -> None:
    """Verify `devsweep scan <path>` handles an empty directory cleanly."""
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "0" in result.stdout


def test_cli_scan_missing_path(tmp_path: Path) -> None:
    """Verify `devsweep scan` fails cleanly when the path does not exist."""
    result = runner.invoke(app, ["scan", str(tmp_path / "missing")])
    assert result.exit_code == 1
    assert "Error" in result.stdout


def test_cli_scan_file_path(tmp_path: Path) -> None:
    """Verify `devsweep scan` fails cleanly when given a file instead of a directory."""
    target_file = tmp_path / "sample.txt"
    target_file.write_text("hi", encoding="utf-8")

    result = runner.invoke(app, ["scan", str(target_file)])
    assert result.exit_code == 1
    assert "Error" in result.stdout
