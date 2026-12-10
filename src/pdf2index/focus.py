from dataclasses import replace

from pdf2index.entries import Located
from pdf2index.keybert import PageKeywords
from pdf2index.matchers import PageLookup
from pdf2index.settings import Settings

TITLE_WEIGHT = 2.0


def keyword_score(key: str, keywords: list[str]) -> float:
    lowered = [keyword.lower() for keyword in keywords]
    return 1 - lowered.index(key) / len(lowered) if key in lowered else 0.0


def page_scores(item: Located, lookups: list[PageLookup], keywords: list[PageKeywords]) -> dict[tuple[int, int], float]:
    density = {
        (book, page): lookups[book].density(item.term.matcher, page)
        for book, pages in item.pages.items()
        for page in pages
    }
    peak = max(density.values()) or 1.0
    key = item.term.key.lower()
    return {
        (book, page): TITLE_WEIGHT * lookups[book].in_title(item.term.matcher, page)
        + keyword_score(key, keywords[book].get(page, []) if keywords else [])
        + value / peak
        for (book, page), value in density.items()
    }


def top_pages(item: Located, lookups: list[PageLookup], keywords: list[PageKeywords], count: int) -> Located:
    scores = page_scores(item, lookups, keywords)
    best = sorted(scores, key=lambda spot: (-scores[spot], spot))[:count]
    pages: dict[int, set[int]] = {}
    for book, page in best:
        pages.setdefault(book, set()).add(page)
    return replace(item, pages=pages, extra={})


def page_limit(item: Located, total_pages: int, settings: Settings) -> float:
    if item.term.share_limited:
        return max(settings.share_floor_pages, settings.max_page_share * total_pages)
    return settings.max_term_share * total_pages


def is_too_frequent(item: Located, total_pages: int, settings: Settings) -> bool:
    return item.page_count > max(settings.top_pages, page_limit(item, total_pages, settings))


def focus_frequent(
    located: list[Located], lookups: list[PageLookup], keywords: list[PageKeywords], settings: Settings
) -> list[Located]:
    total_pages = sum(len(lookup.texts) for lookup in lookups)
    return [
        top_pages(item, lookups, keywords, settings.top_pages) if is_too_frequent(item, total_pages, settings) else item
        for item in located
    ]
