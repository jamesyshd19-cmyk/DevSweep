"""Command-line interface for DevSweep."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape

from devsweep import __version__
from devsweep.models import FolderType
from devsweep.scanner import scan_directory, summarize_scan
from devsweep.utils import format_size

app = typer.Typer(
    name="devsweep",
    help="Scan and safely clean developer build caches and temporary artifacts.",
    no_args_is_help=True,
)
console = Console()


@app.callback()
def main() -> None:
    """DevSweep CLI entrypoint."""


@app.command()
def version() -> None:
    """Display the installed DevSweep version."""
    console.print(f"DevSweep [bold cyan]v{__version__}[/bold cyan]")


@app.command()
def scan(
    path: Annotated[
        Path,
        typer.Argument(help="Directory path to scan."),
    ] = Path("."),
) -> None:
    """Scan a directory and report discovered cleanable folders."""
    target = path.expanduser().resolve()
    if not target.exists():
        console.print(f"[red]Error:[/red] Path does not exist: {escape(str(path))}")
        raise typer.Exit(code=1)
    if not target.is_dir():
        console.print(f"[red]Error:[/red] Path is not a directory: {escape(str(path))}")
        raise typer.Exit(code=1)

    results = scan_directory(target)
    summary = summarize_scan(results)
    console.print(
        f"Found [bold cyan]{summary.count}[/bold cyan] cleanable folder(s) "
        f"in [bold]{escape(str(target))}[/bold] "
        f"(total: [bold]{format_size(summary.total_size)}[/bold])."
    )
    for item in summary.items:
        folder_label = (
            item.folder_type.value
            if isinstance(item.folder_type, FolderType)
            else str(item.folder_type)
        )
        try:
            display_path = item.path.relative_to(target)
        except ValueError:
            display_path = item.path
        console.print(
            f"  - [cyan]\\[{escape(folder_label)}][/cyan] "
            f"{escape(str(display_path))} ({format_size(item.size_bytes)})"
        )


if __name__ == "__main__":
    app()
