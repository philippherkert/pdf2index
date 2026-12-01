import hashlib
from collections import Counter, defaultdict

from pdf2index.analysis import BookAnalysis

COMBINED_COVERAGE = 0.9
MAX_SINGLE_SOURCE_SHARE = 0.5
MIN_BOILERPLATE_BOOKS = 3
NEAR_DUPLICATE = 0.4

Keys = list[list[str]]
LineSets = list[list[frozenset[str]]]


def noise_lines(analyses: list[BookAnalysis]) -> set[str]:
    return {line for analysis in analyses for line in analysis.repeated_lines}


def page_key(lines: list[str], noise: set[str]) -> str:
    kept = [line for line in lines if line not in noise]
    return hashlib.blake2b("\n".join(kept).encode(), digest_size=12).hexdigest() if kept else ""


def page_keys(analyses: list[BookAnalysis], first_page: int) -> Keys:
    noise = noise_lines(analyses)
    return [
        ["" if page < first_page else page_key(lines, noise) for page, lines in enumerate(analysis.page_lines)]
        for analysis in analyses
    ]


def holders_of(keys: Keys, books: list[int]) -> dict[str, set[int]]:
    holders: dict[str, set[int]] = defaultdict(set)
    for book in books:
        for key in keys[book]:
            if key:
                holders[key].add(book)
    return holders


def is_combined_copy(book: int, keys: Keys, holders: dict[str, set[int]]) -> bool:
    others = [holders[key] - {book} for key in keys[book] if key]
    if not others:
        return False
    covered = sum(1 for sources in others if sources) / len(others)
    single = max(Counter(source for sources in others for source in sources).values(), default=0) / len(others)
    return covered >= COMBINED_COVERAGE and single < MAX_SINGLE_SOURCE_SHARE


def combined_copies(keys: Keys) -> set[int]:
    books = list(range(len(keys)))
    holders = holders_of(keys, books)
    return {book for book in books if is_combined_copy(book, keys, holders)}


def line_sets(analyses: list[BookAnalysis], first_page: int) -> LineSets:
    noise = noise_lines(analyses)
    return [
        [
            frozenset() if page < first_page else frozenset(lines) - noise
            for page, lines in enumerate(analysis.page_lines)
        ]
        for analysis in analyses
    ]


def jaccard(first: frozenset[str], second: frozenset[str]) -> float:
    return len(first & second) / len(first | second)


def pages_by_line(sets: LineSets, books: list[int]) -> dict[str, set[tuple[int, int]]]:
    found: dict[str, set[tuple[int, int]]] = defaultdict(set)
    for book in books:
        for page, lines in enumerate(sets[book]):
            for line in lines:
                found[line].add((book, page))
    return found


def similar_books(book: int, lines: frozenset[str], sets: LineSets, by_line: dict) -> set[int]:
    candidates = {(other, page) for line in lines for other, page in by_line[line] if other != book}
    return {other for other, page in candidates if jaccard(lines, sets[other][page]) >= NEAR_DUPLICATE}


def is_boilerplate(book: int, lines: frozenset[str], sets: LineSets, by_line: dict) -> bool:
    return bool(lines) and len(similar_books(book, lines, sets, by_line)) >= MIN_BOILERPLATE_BOOKS - 1


def boilerplate_pages(sets: LineSets, books: list[int]) -> dict[int, set[int]]:
    by_line = pages_by_line(sets, books)
    return {
        book: {page for page, lines in enumerate(sets[book]) if is_boilerplate(book, lines, sets, by_line)}
        for book in books
    }
