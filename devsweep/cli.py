"""Command-line interface for DevSweep."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.text import Text

from devsweep import __version__
from devsweep.cleaner import delete_folders
from devsweep.display import (
    build_summary_panel,
    confirm_deletion,
    deletion_progress,
    get_console,
    scanning_spinner,
    select_folders_interactive,
    show_delete_summary,
    show_dry_run_banner,
    show_error,
    show_scan_results,
    sort_scan_results,
)
from devsweep.scanner import scan_directory

app = typer.Typer(
    name="devsweep",
    help="Scan and safely clean developer build caches and temporary artifacts.",
    epilog=(
        "Examples:\n\n"
        "  devsweep scan .\n\n"
        "  devsweep scan ./projects --dry-run\n\n"
        "  devsweep clean ./projects --interactive\n\n"
        "  devsweep clean ./projects --yes"
    ),
    no_args_is_help=True,
)


def _resolve_console(ctx: typer.Context, no_color: bool = False) -> Console:
    root_no_color = bool(ctx.obj.get("no_color", False)) if ctx.obj else False
    return get_console(no_color=no_color or root_no_color)


def _resolve_target_dir(path: Path, console: Console) -> Path:
    target = path.expanduser().resolve()
    if not target.exists():
        show_error(f"Path does not exist: {path}", console=console)
        raise typer.Exit(code=1)
    if not target.is_dir():
        show_error(f"Path is not a directory: {path}", console=console)
        raise typer.Exit(code=1)
    return target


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


@app.command(
    epilog=(
        "Examples:\n\n"
        "  devsweep scan .\n\n"
        "  devsweep scan ./workspace --dry-run\n\n"
        "  devsweep scan ./workspace --no-color"
    )
)
def scan(
    ctx: typer.Context,
    path: Annotated[
        Path,
        typer.Argument(help="Directory path to scan."),
    ] = Path("."),
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            "-n",
            help="Preview cleanable folders without deleting anything.",
        ),
    ] = False,
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output."),
    ] = False,
) -> None:
    """Scan a directory and display cleanable folders in a formatted table."""
    active_console = _resolve_console(ctx, no_color=no_color)
    target = _resolve_target_dir(path, active_console)

    if dry_run:
        show_dry_run_banner(active_console)

    with scanning_spinner(active_console, message=f"Scanning {target.name or target}..."):
        results = scan_directory(target)

    show_scan_results(results, console=active_console, base_path=target)


@app.command(
    epilog=(
        "Examples:\n\n"
        "  devsweep clean . --dry-run\n\n"
        "  devsweep clean ./projects --interactive\n\n"
        "  devsweep clean ./projects --yes"
    )
)
def clean(
    ctx: typer.Context,
    path: Annotated[
        Path,
        typer.Argument(help="Directory path to scan and clean."),
    ] = Path("."),
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            "-n",
            help="Show what would be deleted without removing any files.",
        ),
    ] = False,
    interactive: Annotated[
        bool,
        typer.Option(
            "--interactive",
            "-i",
            help="Interactively choose which discovered folders to clean.",
        ),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Skip confirmation prompt before deletion.",
        ),
    ] = False,
    no_color: Annotated[
        bool,
        typer.Option("--no-color", help="Disable colored terminal output."),
    ] = False,
) -> None:
    """Scan and clean developer artifacts with interactive selection and confirmation."""
    active_console = _resolve_console(ctx, no_color=no_color)
    target = _resolve_target_dir(path, active_console)

    if dry_run:
        show_dry_run_banner(active_console)

    with scanning_spinner(active_console, message=f"Scanning {target.name or target}..."):
        results = scan_directory(target)

    if not results:
        show_scan_results([], console=active_console, base_path=target)
        return

    if interactive:
        selected = select_folders_interactive(results, console=active_console, base_path=target)
        if not selected:
            active_console.print(Text("No folders selected. Nothing to clean.", style="yellow"))
            return
    else:
        selected = sort_scan_results(results)
        show_scan_results(selected, console=active_console, base_path=target)

    if dry_run:
        if interactive:
            active_console.print(
                build_summary_panel(
                    selected,
                    base_path=target,
                    title="Dry-Run Selection Summary",
                )
            )
        return

    if not yes and not confirm_deletion(selected, console=active_console):
        active_console.print(Text("Cleanup cancelled.", style="yellow"))
        return

    target_paths = [item.path for item in selected]
    size_map = {item.path: item.size_bytes for item in selected}

    with deletion_progress(len(target_paths), active_console) as on_progress:
        delete_result = delete_folders(
            target_paths,
            allowed_roots=[target],
            sizes=size_map,
            require_cleanable=True,
            on_progress=on_progress,
        )

    show_delete_summary(delete_result, console=active_console, base_path=target)
    if delete_result.has_errors:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
