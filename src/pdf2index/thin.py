import re

from wordfreq import zipf_frequency

from pdf2index.entries import Located
from pdf2index.matchers import PageLookup
from pdf2index.settings import Settings

DIGIT = re.compile(r"\d")
MAX_PASSING_PHRASE_PAGES = 2


def spots(item: Located) -> list[tuple[int, int]]:
    return [(book, page) for book, pages in item.pages.items() for page in pages]


def peak_count(item: Located, lookups: list[PageLookup]) -> int:
    return max((lookups[book].occurrences(item.term.matcher, page) for book, page in spots(item)), default=0)


def in_any_title(item: Located, lookups: list[PageLookup]) -> bool:
    return any(lookups[book].in_title(item.term.matcher, page) for book, page in spots(item))


def is_flat(item: Located, lookups: list[PageLookup]) -> bool:
    return peak_count(item, lookups) <= 1 and not in_any_title(item, lookups)


def all_parts_at_least(text: str, floor: float) -> bool:
    parts = [part for part in re.split(r"[-\s]+", text) if part]
    return bool(parts) and all(zipf_frequency(part, "en") >= floor for part in parts)


def is_lone_number_token(item: Located) -> bool:
    return item.term.kind != "definition" and item.page_count == 1 and DIGIT.search(item.term.display) is not None


def is_flat_common_word(item: Located, lookups: list[PageLookup], settings: Settings) -> bool:
    term = item.term
    if term.kind != "word" or not term.share_limited or "-" in term.display:
        return False
    return zipf_frequency(term.key, "en") >= settings.flat_word_zipf and is_flat(item, lookups)


def is_passing_phrase(item: Located, lookups: list[PageLookup], settings: Settings) -> bool:
    if item.term.kind != "phrase" or item.page_count > MAX_PASSING_PHRASE_PAGES:
        return False
    return all_parts_at_least(item.term.key, settings.common_zipf) and is_flat(item, lookups)


def is_one_off_compound(item: Located, settings: Settings) -> bool:
    display = item.term.display
    if item.term.kind != "word" or "-" not in display or not display.islower() or item.page_count != 1:
        return False
    return all_parts_at_least(display, settings.flat_word_zipf)


def is_thin(item: Located, lookups: list[PageLookup], settings: Settings) -> bool:
    return (
        is_lone_number_token(item)
        or is_one_off_compound(item, settings)
        or is_flat_common_word(item, lookups, settings)
        or is_passing_phrase(item, lookups, settings)
    )


def drop_thin(located: list[Located], lookups: list[PageLookup], settings: Settings) -> list[Located]:
    if not settings.drop_thin or settings.keybert:
        return located
    return [item for item in located if not is_thin(item, lookups, settings)]
