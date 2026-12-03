"""Command-line interface for DevSweep."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.text import Text

from devsweep import __version__
from devsweep.display import get_console, scanning_spinner, show_error, show_scan_results
from devsweep.scanner import scan_directory

app = typer.Typer(
    name="devsweep",
    help="Scan and safely clean developer build caches and temporary artifacts.",
    no_args_is_help=True,
)


def _resolve_console(ctx: typer.Context, no_color: bool = False) -> Console:
    root_no_color = bool(ctx.obj.get("no_color", False)) if ctx.obj else False
    return get_console(no_color=no_color or root_no_color)


@app.callback()
def main(
    ctx: typer.Context,
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output."),
    ] = False,
) -> None:
    """DevSweep CLI entrypoint."""
    ctx.ensure_object(dict)
    ctx.obj["no_color"] = no_color


@app.command()
def version(
    ctx: typer.Context,
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output."),
    ] = False,
) -> None:
    """Display the installed DevSweep version."""
    active_console = _resolve_console(ctx, no_color=no_color)
    text = Text("DevSweep ")
    text.append(f"v{__version__}", style="bold cyan")
    active_console.print(text)


@app.command()
def scan(
    ctx: typer.Context,
    path: Annotated[
        Path,
        typer.Argument(help="Directory path to scan."),
    ] = Path("."),
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output."),
    ] = False,
) -> None:
    """Scan a directory and display cleanable folders in a formatted table."""
    active_console = _resolve_console(ctx, no_color=no_color)
    target = path.expanduser().resolve()
    if not target.exists():
        show_error(f"Path does not exist: {path}", console=active_console)
        raise typer.Exit(code=1)
    if not target.is_dir():
        show_error(f"Path is not a directory: {path}", console=active_console)
        raise typer.Exit(code=1)

    with scanning_spinner(active_console, message=f"Scanning {target.name or target}..."):
        results = scan_directory(target)

    show_scan_results(results, console=active_console, base_path=target)


if __name__ == "__main__":
    app()
