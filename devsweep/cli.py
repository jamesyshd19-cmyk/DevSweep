"""Command-line interface for DevSweep."""

import typer
from rich.console import Console

from devsweep import __version__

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


if __name__ == "__main__":
    app()
