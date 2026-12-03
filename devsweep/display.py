"""Rich terminal UI formatting, tables, progress indicators, and prompts."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.text import Text

from devsweep.models import FolderType, ScanResult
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

    sorted_items = sorted(results, key=lambda item: (-item.size_bytes, str(item.path)))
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
        title="Scan Summary",
        border_style="cyan",
        box=box.ROUNDED,
        expand=False,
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


def show_error(message: str, console: Console | None = None) -> None:
    """Print a styled error message safely without Rich markup parsing issues."""
    active_console = console or get_console()
    text = Text("Error: ", style="bold red")
    text.append(message)
    active_console.print(text)
