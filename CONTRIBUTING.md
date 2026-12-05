# Contributing to DevSweep

Thank you for your interest in contributing to **DevSweep**!

## Development Setup

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/vuloc080611/DevSweep.git
   cd DevSweep
   ```
2. Create a virtual environment and install in editable mode with dev dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate

   pip install -e ".[dev]"
   ```

> **Tip:** Never run `devsweep clean .` on this repository without `--dry-run` or excluding `.venv`, or DevSweep will offer to clean your own active development `.venv`!

## Running Tests & Quality Checks

```bash
# Run the full test suite
pytest -v

# Optional: lint and type check (if installed)
ruff check devsweep tests
mypy devsweep
```

## Coding & Safety Guidelines

- Keep full Python 3.10+ type hints across `devsweep/` and `tests/`.
- Never touch real user files in tests — always use `pytest`'s `tmp_path` fixture and mock external tools (e.g. `subprocess.run` for Docker, `shutil.rmtree` for permission errors).
- Preserve all safety checks in `devsweep/cleaner.py` (protected paths, allowed scope containment, symlink/junction guards).

## Pull Requests & Commits

- Use clear Conventional Commit messages (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
- Ensure `pytest` passes completely before opening a pull request.
