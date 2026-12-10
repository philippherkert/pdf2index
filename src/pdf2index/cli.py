from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn, TimeRemainingColumn

from pdf2index.keybert import MissingExtraError
from pdf2index.pdf import PdfPasswordError
from pdf2index.pipeline import build_index
from pdf2index.printout.tabs import DEFAULT_TABS, parse_tabs
from pdf2index.progress import ProgressEvent
from pdf2index.settings import PageNumbers, Settings
from pdf2index.sources import sources_from_paths

app = typer.Typer(add_completion=False)
STAGE_NAMES = {"read": "Reading pages", "keywords": "KeyBERT keywords", "locate": "Locating terms"}


def progress_bars(console: Console) -> Progress:
    return Progress(
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console,
    )


def reporter(bars: Progress):
    tasks: dict[str, int] = {}

    def report(event: ProgressEvent) -> None:
        if event.stage not in tasks:
            tasks[event.stage] = bars.add_task(STAGE_NAMES.get(event.stage, event.stage), total=event.total)
        bars.update(tasks[event.stage], completed=event.done, total=event.total)

    return report


@app.command()
def main(
    filenames: Annotated[list[Path], typer.Argument(exists=True, dir_okay=False, readable=True)],
    out: Annotated[Path, typer.Option(help="Where to write the index")],
    password: Annotated[str, typer.Option("--password", "-p", help="Password for encrypted PDFs")] = "",
    max_zipf: Annotated[float, typer.Option(help="Keep words rarer than this Zipf frequency")] = 4.0,
    max_phrase_zipf: Annotated[float, typer.Option(help="Keep phrases rarer than this Zipf frequency")] = 4.5,
    max_page_share: Annotated[
        float, typer.Option(help="Common words on more than this share of pages list only their top pages")
    ] = 0.1,
    share_floor_pages: Annotated[int, typer.Option(help="Common words on at most this many pages list all")] = 10,
    max_term_share: Annotated[
        float, typer.Option(help="Other terms on more than this share of pages list only their top pages")
    ] = 0.25,
    top_pages: Annotated[int, typer.Option(help="How many top pages a too frequent term lists")] = 20,
    min_phrase_pages: Annotated[int, typer.Option(help="Pages a phrase must occur on")] = 2,
    page_numbers: Annotated[str, typer.Option(help="auto, labels or offset")] = "auto",
    page_offset: Annotated[int, typer.Option(help="Pages before the one numbered 1")] = 2,
    cache_dir: Annotated[Path | None, typer.Option(help="Cache directory")] = None,
    no_cache: Annotated[bool, typer.Option("--no-cache", help="Do not read or write the cache")] = False,
    no_tagging: Annotated[
        bool, typer.Option("--no-tagging", help="Do not use spaCy to check phrase boundaries")
    ] = False,
    keep_thin: Annotated[
        bool, typer.Option("--keep-thin", help="Keep thin entries (one-page tokens with digits, passing phrases, ...)")
    ] = False,
    no_ocr: Annotated[bool, typer.Option("--no-ocr", help="Do not OCR image-only pages")] = False,
    keybert: Annotated[
        bool, typer.Option("--keybert", help="Pick terms per page with KeyBERT (needs the keybert extra)")
    ] = False,
    tabs: Annotated[
        str, typer.Option(help="Divider tabs for the PDF sections: letters, ranges (X-Z or CD), prefixes (Sch)")
    ] = DEFAULT_TABS,
) -> None:
    if out.suffix.lower() == ".pdf":
        raise typer.BadParameter("give the text file name; the PDF is written next to it as .pdf", param_hint="--out")
    settings = Settings(
        max_zipf=max_zipf,
        max_phrase_zipf=max_phrase_zipf,
        max_page_share=max_page_share,
        share_floor_pages=share_floor_pages,
        max_term_share=max_term_share,
        top_pages=top_pages,
        min_phrase_pages=min_phrase_pages,
        page_numbers=validated_page_numbers(page_numbers),
        page_offset=page_offset,
        cache=not no_cache,
        tag_phrases=not no_tagging,
        cache_dir=cache_dir,
        keybert=keybert,
        drop_thin=not keep_thin,
        ocr=not no_ocr,
        tabs=validated_tabs(tabs),
    )
    console = Console(stderr=True)
    try:
        with progress_bars(console) as bars:
            index = build_index(sources_from_paths(filenames, password or None), settings, reporter(bars))
    except (PdfPasswordError, MissingExtraError) as error:
        console.print(f"[red]{escape(str(error))}[/red]")
        raise typer.Exit(1) from error
    for skipped in index.skipped:
        console.print(f"skipped {skipped.label}: {skipped.reason}")
    console.print("books: " + ", ".join(f"{number} = {label}" for number, label in index.legend.items()))
    out.write_text(index.to_text(), encoding="utf-8")
    index.to_pdf(out.with_suffix(".pdf"), settings.tabs)
    console.print(f"{len(index.entries)} terms written to {out} and {out.with_suffix('.pdf')}")


def validated_page_numbers(value: str) -> PageNumbers:
    if value not in ("auto", "labels", "offset"):
        raise typer.BadParameter("must be auto, labels or offset", param_hint="--page-numbers")
    return value


def validated_tabs(value: str) -> str:
    try:
        parse_tabs(value)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--tabs") from error
    return value
