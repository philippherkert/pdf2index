from collections import defaultdict
from dataclasses import dataclass, field

from pdf2index.index import Entry, Location
from pdf2index.plurals import singular_keys
from pdf2index.settings import Settings
from pdf2index.sources import label_order
from pdf2index.terms import Term

Pages = dict[int, set[int]]


@dataclass
class Located:
    term: Term
    pages: Pages = field(default_factory=dict)
    extra: Pages = field(default_factory=dict)
    key: Pages = field(default_factory=dict)

    @property
    def page_count(self) -> int:
        return sum(len(pages) for pages in self.pages.values())


def merge_pages(target: Pages, source: Pages) -> None:
    for book, pages in source.items():
        target.setdefault(book, set()).update(pages)


def mergeable(item: Located) -> bool:
    return item.term.kind == "word" and not item.term.display.isupper()


def merge_plurals(located: list[Located]) -> list[Located]:
    words = {item.term.key: item for item in located if mergeable(item)}
    merged = set()
    for key, item in words.items():
        singular = next((words[form] for form in singular_keys(key) if form in words), None)
        if singular is not None:
            merge_pages(singular.pages, item.pages)
            merge_pages(singular.extra, item.extra)
            merge_pages(singular.key, item.key)
            merged.add(id(item))
    return [item for item in located if id(item) not in merged]


def without_redundant_long_forms(located: list[Located]) -> list[Located]:
    defined = {item.term.key.split("\t")[1] for item in located if item.term.kind == "definition"}
    return [item for item in located if not (item.term.kind == "long form" and item.term.key in defined)]


def is_inside(fragment: str, long_form: str) -> bool:
    return fragment != long_form and f" {fragment} " in f" {long_form} "


def enclosing_pages(fragment: str, long_forms: list[Located]) -> Pages:
    pages: Pages = {}
    for item in long_forms:
        if is_inside(fragment, item.term.key):
            merge_pages(pages, item.pages)
    return pages


def only_inside(item: Located, long_forms: list[Located]) -> bool:
    enclosing = enclosing_pages(item.term.key, long_forms)
    return bool(enclosing) and all(pages <= enclosing.get(book, set()) for book, pages in item.pages.items())


def without_enclosed_fragments(located: list[Located]) -> list[Located]:
    long_forms = [item for item in located if item.term.kind == "long form"]
    return [item for item in located if not (item.term.kind == "phrase" and only_inside(item, long_forms))]


def merge_displays(located: list[Located]) -> dict[str, tuple[Pages, Pages]]:
    by_display: dict[str, tuple[Pages, Pages]] = defaultdict(lambda: ({}, {}))
    for item in located:
        pages, key = by_display[item.term.display]
        merge_pages(pages, item.pages)
        merge_pages(pages, item.extra)
        merge_pages(key, item.key)
    return by_display


def is_incidental_word(item: Located, settings: Settings) -> bool:
    if settings.keybert or item.term.kind != "word" or not item.term.share_limited or not item.term.key.isalpha():
        return False
    return item.page_count < settings.min_common_word_pages


def wanted(item: Located, settings: Settings) -> bool:
    if item.page_count == 0:
        return False
    if item.term.kind == "phrase" and item.page_count < settings.min_phrase_pages:
        return False
    if is_incidental_word(item, settings):
        return False
    return not (item.term.kind == "short" and item.page_count < settings.min_short_pages)


def location(label: str, pages: set[int], key: set[int], numbers: list[str | None]) -> Location:
    return Location(label, tuple(numbers[page] for page in sorted(pages)), tuple(numbers[page] for page in sorted(key)))


def to_entry(display: str, found: tuple[Pages, Pages], labels: list[str], numbers: list[list[str | None]]) -> Entry:
    pages, key = found
    books = sorted((book for book in pages if pages[book]), key=lambda book: label_order(labels[book], book))
    return Entry(
        display, tuple(location(labels[book], pages[book], key.get(book, set()), numbers[book]) for book in books)
    )


def build_entries(
    located: list[Located], labels: list[str], numbers: list[list[str | None]], settings: Settings
) -> tuple[Entry, ...]:
    kept = [item for item in without_enclosed_fragments(merge_plurals(located)) if wanted(item, settings)]
    displays = merge_displays(without_redundant_long_forms(kept))
    ordered = sorted(displays, key=lambda display: (display.lower(), display))
    return tuple(to_entry(display, displays[display], labels, numbers) for display in ordered)
