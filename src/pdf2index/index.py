from dataclasses import dataclass
from pathlib import Path

from pdf2index.printout import render_pdf
from pdf2index.printout.tabs import DEFAULT_TABS
from pdf2index.render import render_text


@dataclass(frozen=True)
class Location:
    book: str
    pages: tuple[str, ...]
    bold: tuple[str, ...] = ()


@dataclass(frozen=True)
class Entry:
    term: str
    locations: tuple[Location, ...]


@dataclass(frozen=True)
class Skipped:
    label: str
    reason: str


@dataclass(frozen=True)
class Index:
    books: tuple[str, ...]
    entries: tuple[Entry, ...]
    skipped: tuple[Skipped, ...] = ()

    @property
    def legend(self) -> dict[int, str]:
        return dict(enumerate(self.books, start=1))

    def to_text(self) -> str:
        return render_text(self)

    def to_pdf(self, path: Path, tabs: str = DEFAULT_TABS) -> None:
        path.write_bytes(render_pdf(self, tabs))
