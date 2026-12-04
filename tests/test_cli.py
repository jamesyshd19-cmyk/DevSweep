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
    assert "clean" in result.stdout
    assert "--no-color" in result.stdout
    assert "Examples:" in result.stdout


def test_cli_clean_help() -> None:
    """Verify `devsweep clean --help` documents dry-run, interactive, and yes flags."""
    result = runner.invoke(app, ["clean", "--help"])
    assert result.exit_code == 0
    assert "--dry-run" in result.stdout
    assert "--interactive" in result.stdout
    assert "--yes" in result.stdout
    assert "Examples:" in result.stdout


def test_cli_version() -> None:
    """Verify that `devsweep version` prints the current package version."""
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_cli_scan_directory(tmp_path: Path) -> None:
    """Verify `devsweep scan <path>` renders a Rich table with cleanable folder types."""
    (tmp_path / "src").mkdir()
    nm = tmp_path / "app" / "node_modules"
    nm.mkdir(parents=True)
    (nm / "bundle.js").write_bytes(b"x" * 2048)
    (tmp_path / "api" / ".venv").mkdir(parents=True)

    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "Path" in result.stdout
    assert "Type" in result.stdout
    assert "Size" in result.stdout
    assert "node_modules" in result.stdout
    assert "venv" in result.stdout
    assert "Folders found: 2" in result.stdout
    assert "2 KB" in result.stdout
    assert "src" not in result.stdout


def test_cli_scan_dry_run(tmp_path: Path) -> None:
    """Verify `devsweep scan --dry-run` displays the dry-run notice."""
    nm = tmp_path / "app" / "node_modules"
    nm.mkdir(parents=True)

    result = runner.invoke(app, ["scan", str(tmp_path), "--dry-run"])
    assert result.exit_code == 0
    assert "DRY RUN - No files will be deleted" in result.stdout
    assert nm.exists()


def test_cli_scan_no_color_options(tmp_path: Path) -> None:
    """Verify `--no-color` works on both root CLI and `scan` subcommand."""
    (tmp_path / "app" / "dist").mkdir(parents=True)

    subcommand_result = runner.invoke(app, ["scan", str(tmp_path), "--no-color"])
    assert subcommand_result.exit_code == 0
    assert "dist" in subcommand_result.stdout
    assert "\x1b[" not in subcommand_result.stdout

    root_result = runner.invoke(app, ["--no-color", "scan", str(tmp_path)])
    assert root_result.exit_code == 0
    assert "dist" in root_result.stdout
    assert "\x1b[" not in root_result.stdout


def test_cli_scan_empty_directory(tmp_path: Path) -> None:
    """Verify `devsweep scan <path>` handles an empty directory cleanly."""
    result = runner.invoke(app, ["scan", str(tmp_path)])
    assert result.exit_code == 0
    assert "0" in result.stdout
    assert "No cleanable folders found" in result.stdout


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


def test_cli_clean_dry_run_and_interactive(tmp_path: Path) -> None:
    """Verify `devsweep clean --dry-run` previews without prompting or deleting."""
    nm = tmp_path / "app" / "node_modules"
    nm.mkdir(parents=True)
    (nm / "pkg.json").write_text("{}", encoding="utf-8")

    result = runner.invoke(app, ["clean", str(tmp_path), "--dry-run"])
    assert result.exit_code == 0
    assert "DRY RUN - No files will be deleted" in result.stdout
    assert "node_modules" in result.stdout
    assert nm.exists()

    interactive_result = runner.invoke(
        app,
        ["clean", str(tmp_path), "--dry-run", "--interactive"],
        input="all\ndone\n",
    )
    assert interactive_result.exit_code == 0
    assert "DRY RUN - No files will be deleted" in interactive_result.stdout
    assert "Dry-Run Selection Summary" in interactive_result.stdout
    assert nm.exists()


def test_cli_clean_confirmation_and_yes_flag(tmp_path: Path) -> None:
    """Verify `devsweep clean` requires confirmation unless `--yes` is given."""
    nm = tmp_path / "app" / "node_modules"
    venv = tmp_path / "api" / ".venv"
    nm.mkdir(parents=True)
    venv.mkdir(parents=True)
    (nm / "big.bin").write_bytes(b"a" * 2048)

    declined = runner.invoke(app, ["clean", str(tmp_path)], input="n\n")
    assert declined.exit_code == 0
    assert "Cleanup cancelled." in declined.stdout

    confirmed = runner.invoke(app, ["clean", str(tmp_path)], input="y\n")
    assert confirmed.exit_code == 0
    assert "Confirmed 2 folder(s)" in confirmed.stdout

    yes_result = runner.invoke(app, ["clean", str(tmp_path), "--yes"])
    assert yes_result.exit_code == 0
    assert "Confirmed 2 folder(s)" in yes_result.stdout
    assert "Confirm deletion" not in yes_result.stdout


def test_cli_clean_interactive_subset_and_cancel(tmp_path: Path) -> None:
    """Verify interactive clean lets user pick specific items or cancel."""
    nm = tmp_path / "app" / "node_modules"
    venv = tmp_path / "api" / ".venv"
    nm.mkdir(parents=True)
    venv.mkdir(parents=True)
    (nm / "big.bin").write_bytes(b"a" * 4096)

    subset_result = runner.invoke(
        app,
        ["clean", str(tmp_path), "-i"],
        input="1\ndone\ny\n",
    )
    assert subset_result.exit_code == 0
    assert "Confirmed 1 folder(s)" in subset_result.stdout

    cancel_result = runner.invoke(
        app,
        ["clean", str(tmp_path), "-i"],
        input="q\n",
    )
    assert cancel_result.exit_code == 0
    assert "No folders selected." in cancel_result.stdout


def test_cli_clean_empty_directory(tmp_path: Path) -> None:
    """Verify `devsweep clean` exits cleanly when no cleanable folders exist."""
    result = runner.invoke(app, ["clean", str(tmp_path)])
    assert result.exit_code == 0
    assert "No cleanable folders found" in result.stdout
