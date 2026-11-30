"""Smoke tests for the DevSweep CLI."""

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


def test_cli_version() -> None:
    """Verify that `devsweep version` prints the current package version."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
