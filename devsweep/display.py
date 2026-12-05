"""Rich terminal UI formatting, tables, progress indicators, and prompts."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from devsweep.models import DeleteResult, FolderType, ScanResult
from devsweep.utils import format_size

FOLDER_TYPE_STYLES: dict[FolderType, str] = {
    FolderType.NODE_MODULES: "bold yellow",
    FolderType.VENV: "bold cyan",
    FolderType.RUST_TARGET: "bold red",
    FolderType.DIST: "bold magenta",
    FolderType.BUILD: "bold blue",
    FolderType.PYCACHE: "green",
    FolderType.NEXT: "bright_cyan",
    FolderType.NUXT: "bright_green",
    FolderType.COVERAGE: "bright_magenta",
    FolderType.PYTEST_CACHE: "bright_blue",
    FolderType.DIRECTORY: "white",
    FolderType.OTHER: "white",
}


def get_console(no_color: bool = False) -> Console:
    """Create a configured Rich Console respecting the no_color preference."""
    return Console(no_color=no_color, highlight=False)


def get_folder_style(folder_type: FolderType | str) -> str:
    """Return the Rich style string associated with a folder type."""
    if isinstance(folder_type, FolderType):
        return FOLDER_TYPE_STYLES.get(folder_type, "white")
    try:
        return FOLDER_TYPE_STYLES.get(FolderType(folder_type), "white")
    except ValueError:
        return "white"


def _format_folder_type(folder_type: FolderType | str) -> str:
    return folder_type.value if isinstance(folder_type, FolderType) else str(folder_type)


def _format_display_path(item_path: Path, base_path: Path | None) -> str:
    if base_path is None:
        return str(item_path)
    try:
        return str(item_path.relative_to(base_path))
    except ValueError:
        return str(item_path)


def sort_scan_results(results: Sequence[ScanResult]) -> list[ScanResult]:
    """Return scan results sorted by descending byte size, then path."""
    return sorted(results, key=lambda item: (-item.size_bytes, str(item.path)))


@contextmanager
def scanning_spinner(
    console: Console,
    message: str = "Scanning directories...",
) -> Iterator[None]:
    """Display a transient Rich spinner while scanning is in progress."""
    encoding = (console.encoding or "").lower()
    spinner_name = "dots" if encoding.startswith("utf") and not console.no_color else "line"

    with Progress(
        SpinnerColumn(spinner_name=spinner_name, style="cyan"),
        TextColumn("[bold cyan]{task.description}[/bold cyan]"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task(description=message, total=None)
        yield


def build_scan_table(
    results: Sequence[ScanResult],
    base_path: Path | None = None,
    show_index: bool = False,
) -> Table:
    """Build a Rich Table presenting scanned folders sorted largest-first."""
    table = Table(
        title="Cleanable Developer Folders",
        box=box.ROUNDED,
        header_style="bold white",
        border_style="bright_black",
        show_lines=False,
        expand=False,
    )
    if show_index:
        table.add_column("#", justify="right", style="dim", no_wrap=True)
    table.add_column("Path", style="white", overflow="fold")
    table.add_column("Type", no_wrap=True)
    table.add_column("Size", justify="right", style="bold green", no_wrap=True)

    sorted_items = sort_scan_results(results)
    for idx, item in enumerate(sorted_items, start=1):
        type_label = _format_folder_type(item.folder_type)
        type_style = get_folder_style(item.folder_type)
        display_path = _format_display_path(item.path, base_path)

        row: list[Text | str] = []
        if show_index:
            row.append(str(idx))
        row.append(Text(display_path))
        row.append(Text(type_label, style=type_style))
        row.append(Text(format_size(item.size_bytes), style="bold green"))
        table.add_row(*row)

    return table


def build_summary_panel(
    results: Sequence[ScanResult],
    base_path: Path | None = None,
    title: str = "Scan Summary",
) -> Panel:
    """Build a summary Rich Panel showing total reclaimable disk space."""
    total_size = sum(item.size_bytes for item in results)
    summary_text = Text()
    if base_path is not None:
        summary_text.append("Target: ", style="bold")
        summary_text.append(f"{base_path}\n", style="dim")

    summary_text.append("Folders found: ", style="bold")
    summary_text.append(f"{len(results)}", style="bold cyan")
    summary_text.append("   |   ", style="dim")
    summary_text.append("Total reclaimable: ", style="bold")
    summary_text.append(format_size(total_size), style="bold green")

    return Panel(
        summary_text,
        title=title,
        border_style="cyan",
        box=box.ROUNDED,
        expand=False,
    )


def show_dry_run_banner(console: Console | None = None) -> None:
    """Display a prominent warning banner for dry-run mode."""
    active_console = console or get_console()
    banner_text = Text("DRY RUN - No files will be deleted", style="bold yellow")
    active_console.print(
        Panel(
            banner_text,
            border_style="yellow",
            box=box.ROUNDED,
            expand=False,
        )
    )


def show_scan_results(
    results: list[ScanResult],
    console: Console | None = None,
    base_path: Path | None = None,
    show_index: bool = False,
) -> None:
    """Render scan results as a styled Rich table and summary panel."""
    active_console = console or get_console()

    if not results:
        empty_text = Text()
        if base_path is not None:
            empty_text.append("Target: ", style="bold")
            empty_text.append(f"{base_path}\n", style="dim")
        empty_text.append(
            "No cleanable folders found (0 folders, 0 B reclaimable).",
            style="green",
        )
        active_console.print(
            Panel(
                empty_text,
                title="Scan Summary",
                border_style="green",
                box=box.ROUNDED,
                expand=False,
            )
        )
        return

    table = build_scan_table(results, base_path=base_path, show_index=show_index)
    panel = build_summary_panel(results, base_path=base_path)
    active_console.print(table)
    active_console.print(panel)


def build_selection_table(
    items: Sequence[ScanResult],
    selected_indices: set[int],
    base_path: Path | None = None,
) -> Table:
    """Build an interactive checkbox table using 1-based item indices."""
    table = Table(
        title="Select Folders to Clean",
        box=box.ROUNDED,
        header_style="bold white",
        border_style="bright_black",
        expand=False,
    )
    table.add_column("#", justify="right", style="dim", no_wrap=True)
    table.add_column("Selected", justify="center", no_wrap=True)
    table.add_column("Path", style="white", overflow="fold")
    table.add_column("Type", no_wrap=True)
    table.add_column("Size", justify="right", style="bold green", no_wrap=True)

    for idx, item in enumerate(items, start=1):
        is_selected = idx in selected_indices
        marker = Text("[x]", style="bold green") if is_selected else Text("[ ]", style="dim")
        type_label = _format_folder_type(item.folder_type)
        type_style = get_folder_style(item.folder_type)
        display_path = _format_display_path(item.path, base_path)

        table.add_row(
            str(idx),
            marker,
            Text(display_path),
            Text(type_label, style=type_style),
            Text(format_size(item.size_bytes), style="bold green"),
        )

    return table


def parse_index_tokens(raw_input: str, total_items: int) -> set[int]:
    """Parse 1-based numbers and ranges (e.g. '1, 3-5') into a set of indices."""
    if total_items < 1:
        raise ValueError("No items available to select.")

    tokens = [tok for tok in raw_input.replace(",", " ").split() if tok]
    if not tokens:
        return set()

    indices: set[int] = set()
    for token in tokens:
        if "-" in token:
            parts = token.split("-", maxsplit=1)
            if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                raise ValueError(f"Invalid range '{token}'.")
            start, end = int(parts[0]), int(parts[1])
            if start < 1 or end > total_items or start > end:
                raise ValueError(f"Range '{token}' is out of bounds (1-{total_items}).")
            indices.update(range(start, end + 1))
        elif token.isdigit():
            idx = int(token)
            if idx < 1 or idx > total_items:
                raise ValueError(f"Index '{idx}' is out of bounds (1-{total_items}).")
            indices.add(idx)
        else:
            raise ValueError(f"Unknown selection '{token}'.")
    return indices


def select_folders_interactive(
    results: Sequence[ScanResult],
    console: Console | None = None,
    base_path: Path | None = None,
) -> list[ScanResult]:
    """Prompt the user to interactively select folders with Select All / Select None."""
    active_console = console or get_console()
    ordered_items = sort_scan_results(results)
    if not ordered_items:
        return []

    total = len(ordered_items)
    selected_indices: set[int] = set()

    while True:
        active_console.print(
            build_selection_table(ordered_items, selected_indices, base_path=base_path)
        )
        selected_bytes = sum(ordered_items[idx - 1].size_bytes for idx in selected_indices)
        active_console.print(
            Text.assemble(
                ("Selected: ", "bold"),
                (f"{len(selected_indices)}/{total}", "bold cyan"),
                ("   |   ", "dim"),
                ("Size: ", "bold"),
                (format_size(selected_bytes), "bold green"),
            )
        )
        active_console.print(
            Text(
                "Commands: numbers/ranges (e.g. 1,3-5) to toggle | "
                "'all' (Select All) | 'none' (Select None) | 'done' (or Enter) | 'q' (Cancel)",
                style="dim",
            )
        )

        try:
            choice = Prompt.ask("Selection", console=active_console, default="done").strip()
        except (EOFError, KeyboardInterrupt):
            return []

        lowered = choice.lower()
        if lowered in {"", "done", "d", "ok"}:
            break
        if lowered in {"q", "quit", "cancel"}:
            return []
        if lowered in {"all", "a"}:
            selected_indices = set(range(1, total + 1))
            continue
        if lowered in {"none", "n"}:
            selected_indices.clear()
            continue

        try:
            toggled = parse_index_tokens(choice, total)
        except ValueError as exc:
            show_error(str(exc), console=active_console)
            continue

        selected_indices.symmetric_difference_update(toggled)

    return [ordered_items[idx - 1] for idx in sorted(selected_indices)]


def confirm_deletion(
    selected: Sequence[ScanResult],
    console: Console | None = None,
) -> bool:
    """Prompt user for explicit confirmation before deleting selected folders."""
    active_console = console or get_console()
    total_size = sum(item.size_bytes for item in selected)
    prompt_text = Text.assemble(
        ("Are you sure you want to delete ", "bold yellow"),
        (f"{len(selected)}", "bold red"),
        (" folder(s) (", "bold yellow"),
        (format_size(total_size), "bold red"),
        (")?", "bold yellow"),
    )
    active_console.print(prompt_text)

    try:
        return Confirm.ask("Confirm deletion", console=active_console, default=False)
    except (EOFError, KeyboardInterrupt):
        return False


@contextmanager
def deletion_progress(
    total: int,
    console: Console,
) -> Iterator[Callable[[Path, int, int], None]]:
    """Display a Rich progress bar during folder deletion and yield a callback."""
    encoding = (console.encoding or "").lower()
    spinner_name = "dots" if encoding.startswith("utf") and not console.no_color else "line"

    with Progress(
        SpinnerColumn(spinner_name=spinner_name, style="yellow"),
        TextColumn("[bold yellow]{task.description}[/bold yellow]"),
        BarColumn(),
        MofNCompleteColumn(),
        transient=True,
        console=console,
    ) as progress:
        task_id = progress.add_task("Deleting folders...", total=max(total, 1))

        def _on_progress(current_path: Path, index: int, total_items: int) -> None:
            safe_name = escape(current_path.name or str(current_path))
            progress.update(
                task_id,
                completed=index - 1,
                description=f"Deleting {safe_name} ({index}/{total_items})...",
            )

        yield _on_progress
        progress.update(task_id, completed=max(total, 1))


def show_delete_summary(
    result: DeleteResult,
    console: Console | None = None,
    base_path: Path | None = None,
) -> None:
    """Display a detailed summary report after folder deletion completes."""
    active_console = console or get_console()
    summary_text = Text()
    summary_text.append("Deleted: ", style="bold")
    summary_text.append(f"{result.deleted_count} folder(s)\n", style="bold cyan")
    summary_text.append("Freed space: ", style="bold")
    summary_text.append(f"{format_size(result.freed_bytes)}\n", style="bold green")
    summary_text.append("Errors: ", style="bold")
    summary_text.append(
        str(result.failed_count),
        style="bold red" if result.failed_count > 0 else "bold green",
    )
    if result.skipped_count > 0:
        summary_text.append("   |   ", style="dim")
        summary_text.append("Skipped: ", style="bold")
        summary_text.append(str(result.skipped_count), style="bold yellow")

    if result.failed_count > 0:
        border_style = "red"
    elif result.skipped_count > 0:
        border_style = "yellow"
    else:
        border_style = "green"

    active_console.print(
        Panel(
            summary_text,
            title="Cleanup Summary",
            border_style=border_style,
            box=box.ROUNDED,
            expand=False,
        )
    )

    for failed_path, reason in result.failed:
        display_path = _format_display_path(failed_path, base_path)
        err_line = Text("  [Failed] ", style="bold red")
        err_line.append(f"{display_path}: {reason}")
        active_console.print(err_line)

    for skipped_path, reason in result.skipped:
        display_path = _format_display_path(skipped_path, base_path)
        skip_line = Text("  [Skipped] ", style="bold yellow")
        skip_line.append(f"{display_path}: {reason}")
        active_console.print(skip_line)


def show_error(message: str, console: Console | None = None) -> None:
    """Print a styled error message safely without Rich markup parsing issues."""
    active_console = console or get_console()
    text = Text("Error: ", style="bold red")
    text.append(message)
    active_console.print(text)
