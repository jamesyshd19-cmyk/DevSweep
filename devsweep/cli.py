"""Command-line interface for DevSweep."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from devsweep import __version__
from devsweep.scanner import scan_directory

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
    """Scan a directory and report discovered folders."""
    target = path.expanduser().resolve()
    if not target.exists():
        console.print(f"[red]Error:[/red] Path does not exist: {path}")
        raise typer.Exit(code=1)
    if not target.is_dir():
        console.print(f"[red]Error:[/red] Path is not a directory: {path}")
        raise typer.Exit(code=1)

    results = scan_directory(target)
    console.print(
        f"Found [bold cyan]{len(results)}[/bold cyan] folder(s) in [bold]{target}[/bold]."
    )


if __name__ == "__main__":
    app()
