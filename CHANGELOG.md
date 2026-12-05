# Changelog

All notable changes to **DevSweep** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-05

### Added
- **CLI Foundation**: Typer-based CLI (`devsweep`, `python -m devsweep`) with `scan`, `clean`, `docker scan`, `docker clean`, `version`, `--version`/`-V`, and `--no-color`.
- **Developer Artifact Scanner**: High-speed streaming `os.scandir()` scanner detecting `node_modules`, `.venv`, `venv`, marker-verified `.env` virtualenvs, `target`, `dist`, `build`, `__pycache__`, `.next`, `.nuxt`, `coverage`, and `.pytest_cache` with nested pruning and `PermissionError` resilience.
- **Multi-Path & Smart Home Scanning**: Support for scanning/cleaning multiple paths simultaneously, `--max-depth`, `--exclude`, default VCS/IDE ignores (`.git`, `.idea`, `.vscode`, `.hg`, `.svn`), and smart `devsweep scan ~` discovery.
- **Ignore System**: `.gitignore`-compatible `.devsweepignore` auto-discovery and `--ignore-file` with strict 3-tier priority (`CLI --exclude` > `.devsweepignore` > default ignore).
- **Safe Deletion Engine**: Protected path enforcement across Windows and POSIX roots/system trees, allowed-scope boundary checks, symlink/NTFS junction protection, dry-run mode, interactive checkbox selection (`all`, `none`, ranges), confirmation prompt (`--yes` override), deletion progress bar, and cleanup summary report.
- **Docker Cleanup**: Safe inspection and removal of dangling images, stopped containers, unused volumes, and reclaimable build cache via `devsweep docker scan` and `devsweep docker clean` with dry-run, interactive selection, and confirmation.
- **Rich Terminal UX**: Color-coded tables, consistent Unicode/ASCII-fallback icons, scanning spinner, overall multi-path progress bar, styled empty states, and error panels with troubleshooting hints.
- **Testing & Packaging**: Comprehensive `pytest` suite covering scanner, cleaner, display, Docker, ignore rules, CLI commands, and edge cases; standardized `pyproject.toml`, `requirements-dev.txt`, `README.md`, and `CONTRIBUTING.md`.
