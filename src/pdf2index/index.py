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
class Index:
    books: tuple[str, ...]
    entries: tuple[Entry, ...]

    def to_text(self) -> str:
        return render_text(self)
