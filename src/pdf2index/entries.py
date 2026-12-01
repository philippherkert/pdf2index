from collections import defaultdict
from dataclasses import dataclass, field

from pdf2index.index import Entry, Location
from pdf2index.settings import Settings
from pdf2index.sources import label_order
from pdf2index.terms import Term

Pages = dict[int, set[int]]


@dataclass
class Located:
    term: Term
    pages: Pages = field(default_factory=dict)

    @property
    def page_count(self) -> int:
        return sum(len(pages) for pages in self.pages.values())


def merge_pages(target: Pages, source: Pages) -> None:
    for book, pages in source.items():
        target.setdefault(book, set()).update(pages)


def singular_forms(key: str) -> list[str]:
    forms = [key[:-1]] if key.endswith("s") and not key.endswith("ss") else []
    if key.endswith("es"):
        forms.append(key[:-2])
    if key.endswith("ies"):
        forms.append(key[:-3] + "y")
    return forms


def merge_plurals(located: list[Located]) -> list[Located]:
    words = {item.term.key: item for item in located if item.term.kind == "word"}
    merged = set()
    for key, item in words.items():
        singular = next((words[form] for form in singular_forms(key) if form in words), None)
        if singular is not None:
            merge_pages(singular.pages, item.pages)
            merged.add(id(item))
    return [item for item in located if id(item) not in merged]


def merge_displays(located: list[Located]) -> dict[str, Pages]:
    by_display: dict[str, Pages] = defaultdict(dict)
    for item in located:
        merge_pages(by_display[item.term.display], item.pages)
    return by_display


def wanted(item: Located, total_pages: int, settings: Settings) -> bool:
    if item.page_count == 0:
        return False
    if item.term.kind == "phrase" and item.page_count < settings.min_phrase_pages:
        return False
    return item.page_count <= settings.max_page_share * total_pages


def location(label: str, pages: set[int], numbers: list[str | None]) -> Location:
    return Location(label, tuple(numbers[page] for page in sorted(pages)))


def to_entry(display: str, pages: Pages, labels: list[str], numbers: list[list[str | None]]) -> Entry:
    books = sorted((book for book in pages if pages[book]), key=lambda book: label_order(labels[book], book))
    return Entry(display, tuple(location(labels[book], pages[book], numbers[book]) for book in books))


def build_entries(
    located: list[Located], labels: list[str], numbers: list[list[str | None]], settings: Settings
) -> tuple[Entry, ...]:
    total_pages = sum(1 for book in numbers for number in book if number is not None)
    kept = [item for item in merge_plurals(located) if wanted(item, total_pages, settings)]
    displays = merge_displays(kept)
    ordered = sorted(displays, key=lambda display: (display.lower(), display))
    return tuple(to_entry(display, displays[display], labels, numbers) for display in ordered)
