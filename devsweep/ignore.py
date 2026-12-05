"""Gitignore-compatible ignore file loader and 3-tier precedence matcher."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import os
from pathlib import Path
import re

DEFAULT_IGNORE_FILENAME = ".devsweepignore"

DEFAULT_IGNORE_PATTERNS: tuple[str, ...] = (
    ".git",
    ".idea",
    ".vscode",
    ".hg",
    ".svn",
)


@dataclass(frozen=True, slots=True)
class IgnoreRule:
    """Single compiled gitignore-style pattern rule."""

    raw: str
    negated: bool
    dir_only: bool
    anchored: bool
    regex: re.Pattern[str]

    def matches(self, rel_posix: str, is_dir: bool = True) -> bool:
        """Return True if this rule matches the given POSIX-style relative path."""
        if self.dir_only and not is_dir:
            return False
        return self.regex.match(rel_posix) is not None


def _glob_to_regex(pattern: str) -> str:
    """Translate a gitignore glob expression into a regular expression fragment."""
    out: list[str] = []
    i = 0
    length = len(pattern)

    while i < length:
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if pattern.startswith("/**", i):
            out.append("(?:/.*)?")
            i += 3
            continue
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            continue

        ch = pattern[i]
        if ch == "*":
            out.append("[^/]*")
        elif ch == "?":
            out.append("[^/]")
        elif ch == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                out.append(r"\[")
            else:
                content = pattern[i + 1 : end]
                if content.startswith("!"):
                    content = "^" + content[1:]
                elif content.startswith("^"):
                    content = "\\" + content
                out.append(f"[{content}]")
                i = end
        else:
            out.append(re.escape(ch))
        i += 1

    return "".join(out)


def compile_ignore_rule(raw_line: str, *, allow_negation: bool = True) -> IgnoreRule | None:
    """Parse one gitignore-style line into a compiled IgnoreRule, or None if comment/blank."""
    line = raw_line.rstrip("\r\n").strip()
    if not line:
        return None

    # Handle escaped leading `#` or `!`, otherwise skip `#` comments.
    negated = False
    if line.startswith("#"):
        return None
    if line.startswith(r"\#") or line.startswith(r"\!"):
        line = line[1:]
    elif allow_negation and line.startswith("!"):
        negated = True
        line = line[1:].strip()
        if not line:
            return None

    normalized = line.replace("\\", "/")
    dir_only = normalized.endswith("/")
    if dir_only:
        normalized = normalized.rstrip("/")
    if not normalized:
        return None

    anchored = normalized.startswith("/") or ("/" in normalized)
    if normalized.startswith("/"):
        normalized = normalized.lstrip("/")
    if not normalized:
        return None

    body = _glob_to_regex(normalized)
    if anchored:
        expr = rf"^{body}(?:/.*)?$"
    else:
        expr = rf"^(?:.*/)?{body}(?:/.*)?$"

    flags = re.IGNORECASE if os.name == "nt" else 0
    return IgnoreRule(
        raw=raw_line.strip(),
        negated=negated,
        dir_only=dir_only,
        anchored=anchored,
        regex=re.compile(expr, flags),
    )


def parse_ignore_lines(
    lines: Iterable[str],
    *,
    allow_negation: bool = True,
) -> list[IgnoreRule]:
    """Compile an iterable of gitignore-style lines into IgnoreRule objects."""
    rules: list[IgnoreRule] = []
    for line in lines:
        rule = compile_ignore_rule(line, allow_negation=allow_negation)
        if rule is not None:
            rules.append(rule)
    return rules


def load_ignore_file(path: Path) -> list[IgnoreRule]:
    """Read and parse rules from a `.devsweepignore` or custom ignore file."""
    target = path.expanduser()
    if not target.exists():
        raise FileNotFoundError(f"Ignore file does not exist: {path}")
    if target.is_dir():
        raise IsADirectoryError(f"Ignore file path is a directory: {path}")

    text = target.read_text(encoding="utf-8")
    return parse_ignore_lines(text.splitlines(), allow_negation=True)


def discover_ignore_files(
    scan_root: Path,
    *,
    explicit_ignore_file: Path | None = None,
    cwd: Path | None = None,
) -> list[Path]:
    """Resolve ignore files to apply for scan_root (explicit file overrides auto-discovery)."""
    if explicit_ignore_file is not None:
        resolved = explicit_ignore_file.expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Ignore file does not exist: {explicit_ignore_file}")
        if resolved.is_dir():
            raise IsADirectoryError(
                f"Ignore file path is a directory: {explicit_ignore_file}"
            )
        return [resolved]

    resolved_root = scan_root.expanduser().resolve()
    resolved_cwd = (cwd or Path.cwd()).expanduser().resolve()
    candidates: list[Path] = []

    # Include CWD `.devsweepignore` when scanning a subdirectory of CWD.
    try:
        if resolved_root != resolved_cwd and resolved_root.is_relative_to(resolved_cwd):
            cwd_ignore = resolved_cwd / DEFAULT_IGNORE_FILENAME
            if cwd_ignore.is_file():
                candidates.append(cwd_ignore)
    except ValueError:
        pass

    root_ignore = resolved_root / DEFAULT_IGNORE_FILENAME
    if root_ignore.is_file():
        candidates.append(root_ignore)

    deduped: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = os.path.normcase(str(candidate.resolve()))
        if key not in seen:
            seen.add(key)
            deduped.append(candidate)
    return deduped


class IgnoreMatcher:
    """Evaluate ignore precedence: CLI exclude > .devsweepignore > default ignore."""

    def __init__(
        self,
        *,
        cli_excludes: Sequence[str] = (),
        file_rules: Sequence[IgnoreRule] = (),
        default_patterns: Sequence[str] = DEFAULT_IGNORE_PATTERNS,
        use_defaults: bool = True,
    ) -> None:
        self.default_rules: tuple[IgnoreRule, ...] = (
            tuple(parse_ignore_lines(default_patterns, allow_negation=False))
            if use_defaults
            else ()
        )
        self.file_rules: tuple[IgnoreRule, ...] = tuple(file_rules)
        self.cli_rules: tuple[IgnoreRule, ...] = tuple(
            parse_ignore_lines(cli_excludes, allow_negation=False)
        )

    def is_ignored(self, rel_posix: str, *, is_dir: bool = True) -> bool:
        """Return True if rel_posix is ignored under 3-tier precedence rules."""
        cleaned = rel_posix.replace("\\", "/").strip("/")
        if not cleaned:
            return False

        ignored = False

        # Tier 3 (lowest): default ignore patterns (.git, .idea, .vscode, ...)
        for rule in self.default_rules:
            if rule.matches(cleaned, is_dir=is_dir):
                ignored = True

        # Tier 2 (middle): .devsweepignore or --ignore-file (supports `!` negation)
        for rule in self.file_rules:
            if rule.matches(cleaned, is_dir=is_dir):
                ignored = not rule.negated

        # Tier 1 (highest): CLI --exclude flags always win
        for rule in self.cli_rules:
            if rule.matches(cleaned, is_dir=is_dir):
                return True

        return ignored


def build_ignore_matcher(
    scan_root: Path,
    *,
    cli_excludes: Sequence[str] = (),
    ignore_file: Path | None = None,
    use_default_ignores: bool = True,
    extra_default_patterns: Sequence[str] = (),
    cwd: Path | None = None,
) -> IgnoreMatcher:
    """Build a configured IgnoreMatcher for scan_root."""
    ignore_files = discover_ignore_files(
        scan_root,
        explicit_ignore_file=ignore_file,
        cwd=cwd,
    )
    file_rules: list[IgnoreRule] = []
    for path in ignore_files:
        file_rules.extend(load_ignore_file(path))

    defaults: list[str] = list(DEFAULT_IGNORE_PATTERNS) if use_default_ignores else []
    defaults.extend(extra_default_patterns)

    return IgnoreMatcher(
        cli_excludes=cli_excludes,
        file_rules=file_rules,
        default_patterns=defaults,
        use_defaults=bool(defaults),
    )
