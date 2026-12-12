"""Terminal interface using the same downloader and config as the WebUI."""

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table

from core.downloader import download as download_media, inspect_media

cli = typer.Typer(help="MediaDock — download media from the terminal", no_args_is_help=True)
console = Console()


@cli.command()
def info(url: str = typer.Argument(..., help="Video or audio URL")):
    """Show title, duration, and available resolutions."""
    try:
        media = inspect_media(url)
        table = Table(show_header=False, border_style="green")
        for label, value in (("Title", media["title"]), ("Uploader", media["uploader"] or "—"),
                             ("Duration", f"{media['duration']} s" if media["duration"] else "—"),
                             ("Resolutions", ", ".join(f"{x}p" for x in media["resolutions"]) or "—")):
            table.add_row(label, str(value))
        console.print(table)
    except Exception as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(1) from exc


@cli.command()
def download(
    urls: list[str] = typer.Argument(..., help="One or more media URLs"),
    mode: str = typer.Option("video_audio", help="video_audio, video_only, or audio_only"),
    resolution: str | None = typer.Option(None, help="Video height, e.g. 1080; use info to see available values"),
    audio_format: str = typer.Option("mp3", help="mp3, m4a, or opus"),
    audio_quality: str = typer.Option("best", help="best, medium, or low"),
):
    """Download media using the shared config.json settings."""
    try:
        if mode != "audio_only" and resolution is None:
            console.print("[red]Choose --resolution. Run info URL to see available values.[/red]")
            raise typer.Exit(2)
        selected_resolution = "best" if resolution is None else int(resolution)
    except ValueError as exc:
        console.print("[red]Resolution must be a number, e.g. 1080.[/red]")
        raise typer.Exit(2) from exc
    failed = False
    with Progress(SpinnerColumn(), TextColumn("[bold]{task.description}"), BarColumn(), TaskProgressColumn(),
                  TextColumn("{task.fields[speed]} · {task.fields[size]} · ETA {task.fields[eta]}"), console=console) as progress:
        for url in urls:
            task = progress.add_task(url, total=100, speed="—", size="—", eta="—")
            def on_progress(data):
                if "percent" in data:
                    progress.update(task, completed=data["percent"], speed=data["speed"], size=data["size"], eta=data["eta"])
            try:
                paths = download_media(url, mode, selected_resolution, audio_format, audio_quality, on_progress=on_progress)
                progress.update(task, completed=100)
                for path in paths:
                    console.print(f"[green]Saved:[/green] {path}")
            except Exception as exc:
                failed = True
                console.print(f"[red]Error for {url}:[/red] {exc}")
    if failed:
        raise typer.Exit(1)


if __name__ == "__main__":
    cli()
