from dataclasses import replace

from pdf2index.entries import Located, Pages
from pdf2index.focus import page_scores
from pdf2index.keybert import PageKeywords
from pdf2index.matchers import PageLookup

MIN_PAGES = 3
OUTLIER_DENSITY = 3.0
MAX_SHARE = 1 / 3


def median(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[(len(ordered) - 1) // 2]


def standout_spots(item: Located, lookups: list[PageLookup]) -> set[tuple[int, int]]:
    density = {
        (book, page): lookups[book].density(item.term.matcher, page)
        for book, pages in item.pages.items()
        for page in pages
    }
    floor = OUTLIER_DENSITY * median(list(density.values()))
    return {
        spot
        for spot, value in density.items()
        if lookups[spot[0]].in_title(item.term.matcher, spot[1]) or value >= floor
    }


def key_pages(item: Located, lookups: list[PageLookup], keywords: list[PageKeywords]) -> Pages:
    if item.page_count < MIN_PAGES:
        return {}
    scores = page_scores(item, lookups, keywords)
    ranked = sorted(standout_spots(item, lookups), key=lambda spot: (-scores[spot], spot))
    marked: Pages = {}
    for book, page in ranked[: int(item.page_count * MAX_SHARE)]:
        marked.setdefault(book, set()).add(page)
    return marked


def with_key_pages(located: list[Located], lookups: list[PageLookup], keywords: list[PageKeywords]) -> list[Located]:
    return [replace(item, key=key_pages(item, lookups, keywords)) for item in located]
