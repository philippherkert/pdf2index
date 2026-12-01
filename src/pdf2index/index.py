from dataclasses import dataclass

from pdf2index.render import render_text


@dataclass(frozen=True)
class Location:
    book: str
    pages: tuple[str, ...]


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
