from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pdf2index.analysis import BookAnalysis, analyze_book
from pdf2index.cache import cache_file, load_analysis, sha256_of, store_analysis
from pdf2index.duplicates import Keys, boilerplate_pages, combined_copies, line_sets, page_keys
from pdf2index.entries import Located, build_entries, merge_plurals
from pdf2index.focus import focus_frequent
from pdf2index.index import Index, Skipped
from pdf2index.key_pages import with_key_pages
from pdf2index.keybert import PageKeywords, all_keywords
from pdf2index.keybert_terms import caps_in, keybert_terms
from pdf2index.matchers import PageLookup
from pdf2index.numbering import page_numbers
from pdf2index.ocr import ocr_lookup, recognized_books, with_ocr_pages
from pdf2index.pdf import count_pages, read_book
from pdf2index.progress import ProgressCallback, Tracker
from pdf2index.settings import Settings
from pdf2index.sources import BookSource, label_order
from pdf2index.tagging import tagging_enabled
from pdf2index.terms import Candidates, Term, select_terms
from pdf2index.thin import drop_thin

LOCATE_BATCH = 500


def require_unique_labels(books: Sequence[BookSource]) -> None:
    duplicates = [label for label, count in Counter(book.label for book in books).items() if count > 1]
    if duplicates:
        raise ValueError(f"duplicate book labels: {', '.join(sorted(duplicates))}")


def pages_to_read(book: BookSource, cached: BookAnalysis | None) -> int:
    if cached is not None:
        return len(cached.pages)
    return count_pages(book.path, book.password)


def analyze(book: BookSource, settings: Settings, tracker: Tracker, cached: BookAnalysis | None) -> BookAnalysis:
    if cached is not None:
        tracker.advance(len(cached.pages))
        return cached
    raw = read_book(book.path, book.password, tracker.advance, settings.page_offset)
    return analyze_book(raw, tagging_enabled(settings))


def analyze_all(books: Sequence[BookSource], settings: Settings, tracker: Tracker) -> list[BookAnalysis]:
    files = [cache_file(settings, sha256_of(book.path)) for book in books]
    cached = [load_analysis(file) for file in files]
    tracker.start("read", sum(pages_to_read(*pair) for pair in zip(books, cached, strict=True)))
    analyses = []
    for book, file, hit in zip(books, files, cached, strict=True):
        analysis = analyze(book, settings, tracker, hit)
        if hit is None:
            store_analysis(file, analysis)
        analyses.append(analysis)
    tracker.finish()
    return analyses


def summed(analyses: list[BookAnalysis], field: str) -> dict[str, int]:
    total: Counter = Counter()
    for analysis in analyses:
        total.update(getattr(analysis, field))
    return dict(total)


def candidates_of(analyses: list[BookAnalysis], settings: Settings) -> Candidates:
    return Candidates(
        words=summed(analyses, "words"),
        phrases=summed(analyses, "phrases"),
        technical=summed(analyses, "technical"),
        definitions=summed(analyses, "definitions"),
        numbers=summed(analyses, "number_phrases"),
        prose_tokens=set(summed(analyses, "prose_tokens")),
    )


def collect_terms(analyses: list[BookAnalysis], settings: Settings) -> list[Term]:
    return select_terms(candidates_of(analyses, settings), settings)


def hybrid_terms(
    paths: list[Path], analyses: list[BookAnalysis], pages: list[list[int]], settings: Settings, tracker: Tracker
) -> tuple[list[Term], list[PageKeywords]]:
    found = all_keywords(paths, [analysis.texts for analysis in analyses], pages, settings, tracker)
    keywords = [keyword for book in found for page in book.values() for keyword in page]
    caps = caps_in([analysis.texts[page] for analysis, book in zip(analyses, pages, strict=True) for page in book])
    return keybert_terms(keywords, caps, candidates_of(analyses, settings), settings), found


def locate(terms: list[Term], lookups: list[PageLookup], tracker: Tracker) -> list[Located]:
    tracker.start("locate", len(terms))
    located = []
    for done, term in enumerate(terms, start=1):
        located.append(Located(term, {book: lookup.pages(term.matcher) for book, lookup in enumerate(lookups)}))
        if done % LOCATE_BATCH == 0:
            tracker.advance(LOCATE_BATCH)
    tracker.finish()
    return located


COMBINED_REASON = "combined copy of the other inputs: nearly all its pages appear in them"


def indexed_pages(numbers: list[str | None], excluded: set[int]) -> list[int]:
    return [page for page, number in enumerate(numbers) if number is not None and page not in excluded]


def skip_combined(books: Sequence[BookSource], keys: Keys, tracker: Tracker) -> tuple[list[int], list[Skipped]]:
    combined = combined_copies(keys)
    skipped = [Skipped(books[book].label, COMBINED_REASON) for book in sorted(combined)]
    for item in skipped:
        tracker.note("skip", f"{item.label}: {item.reason}")
    return [book for book in range(len(books)) if book not in combined], skipped


def build_index(
    books: Sequence[BookSource], settings: Settings | None = None, progress: ProgressCallback | None = None
) -> Index:
    settings = settings or Settings()
    require_unique_labels(books)
    tracker = Tracker(progress)
    every_analysis = analyze_all(books, settings, tracker)
    keys = page_keys(every_analysis, settings.page_offset)
    active, skipped = skip_combined(books, keys, tracker)
    boilerplate = boilerplate_pages(line_sets(every_analysis, settings.page_offset), active)
    analyses = [every_analysis[book] for book in active]
    numbers = [page_numbers(analysis, settings) for analysis in analyses]
    pages = [indexed_pages(book_numbers, boilerplate[book]) for book_numbers, book in zip(numbers, active, strict=True)]
    lookups = [PageLookup(analysis, book_pages) for analysis, book_pages in zip(analyses, pages, strict=True)]
    keywords: list[PageKeywords] = []
    if settings.keybert:
        terms, keywords = hybrid_terms([books[book].path for book in active], analyses, pages, settings, tracker)
    else:
        terms = collect_terms(analyses, settings)
    located = drop_thin(merge_plurals(locate(terms, lookups, tracker)), lookups, settings)
    recognized = recognized_books([books[book] for book in active], analyses, settings, tracker)
    located = with_ocr_pages(located, [ocr_lookup(*pair) for pair in zip(recognized, pages, strict=True)])
    located = with_key_pages(focus_frequent(located, lookups, keywords, settings), lookups, keywords)
    labels = [books[book].label for book in active]
    ordered = sorted(labels, key=lambda label: label_order(label, labels.index(label)))
    return Index(tuple(ordered), build_entries(located, labels, numbers, settings), tuple(skipped))
