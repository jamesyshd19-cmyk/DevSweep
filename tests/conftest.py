"""Shared pytest fixtures ensuring deterministic terminal behavior across CI and local runs."""

import pytest


@pytest.fixture(autouse=True)
def _clean_terminal_color_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep CLI/Rich tests deterministic regardless of CI color environment overrides."""
    for var in ("FORCE_COLOR", "CLICOLOR_FORCE", "NO_COLOR"):
        monkeypatch.delenv(var, raising=False)
