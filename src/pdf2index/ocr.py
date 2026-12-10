import gzip
import json
import shutil
import subprocess
import tempfile
import warnings
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from pdf2index.analysis import BookAnalysis
from pdf2index.cache import cache_path, sha256_of
from pdf2index.entries import Located, Pages
from pdf2index.matchers import PageLookup
from pdf2index.normalize import normalize_page
from pdf2index.pdf import open_pdf
from pdf2index.progress import Tracker
from pdf2index.settings import Settings
from pdf2index.sources import BookSource

OCR_VERSION = "1"
MIN_TEXT_CHARS = 15
RENDER_DPI = 300
WATERMARK_SHARE = 0.5
MIN_WATERMARK_PAGES = 3
Recognized = dict[int, str]


class OcrUnavailableWarning(UserWarning):
    pass


def tesseract_path() -> str | None:
    return shutil.which("tesseract")


def has_image(page: pdfium.PdfPage) -> bool:
    return any(True for _ in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3))


def image_only_pages(pdf: pdfium.PdfDocument, texts: Sequence[str], first_page: int) -> list[int]:
    return [
        number
        for number in range(first_page, len(pdf))
        if len(texts[number].strip()) < MIN_TEXT_CHARS and has_image(pdf[number])
    ]


def recognize(page: pdfium.PdfPage, tesseract: str) -> str:
    with tempfile.TemporaryDirectory() as directory:
        image = Path(directory) / "page.png"
        page.render(scale=RENDER_DPI / 72, grayscale=True).to_pil().save(image)
        result = subprocess.run([tesseract, str(image), "-", "--psm", "3"], capture_output=True, text=True, check=False)
    return result.stdout


def recognize_book(book: BookSource, texts: Sequence[str], settings: Settings, tesseract: str) -> Recognized:
    pdf = open_pdf(book.path, book.password)
    try:
        return {
            number: recognize(pdf[number], tesseract) for number in image_only_pages(pdf, texts, settings.page_offset)
        }
    finally:
        pdf.close()


def ocr_file(book: BookSource, settings: Settings) -> Path | None:
    return cache_path(settings, sha256_of(book.path), "ocr", OCR_VERSION)


def load_recognized(file: Path | None) -> Recognized | None:
    if file is None or not file.exists():
        return None
    try:
        with gzip.open(file, "rt", encoding="utf-8") as stream:
            return {int(number): text for number, text in json.load(stream).items()}
    except (OSError, ValueError):
        return None


def store_recognized(file: Path | None, recognized: Recognized) -> None:
    if file is None:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_suffix(".partial")
    with gzip.open(partial, "wt", encoding="utf-8") as stream:
        json.dump(recognized, stream)
    partial.replace(file)


def recognize_and_store(
    book: BookSource, analysis: BookAnalysis, file: Path | None, settings: Settings, tesseract: str
) -> Recognized:
    recognized = recognize_book(book, analysis.texts, settings, tesseract)
    store_recognized(file, recognized)
    return recognized


def warn_unavailable(tracker: Tracker) -> None:
    message = "tesseract not found: image-only pages are not recognized (install tesseract-ocr to add them)"
    warnings.warn(message, OcrUnavailableWarning, stacklevel=2)
    tracker.note("ocr", message)


def recognized_books(
    books: Sequence[BookSource], analyses: Sequence[BookAnalysis], settings: Settings, tracker: Tracker
) -> list[Recognized]:
    if not settings.ocr:
        return [{} for _ in books]
    files = [ocr_file(book, settings) for book in books]
    found = [load_recognized(file) for file in files]
    tesseract = tesseract_path() if any(item is None for item in found) else None
    if tesseract is None and any(item is None for item in found):
        warn_unavailable(tracker)
        return [item or {} for item in found]
    tracker.start("ocr", sum(item is None for item in found))
    result = []
    for book, analysis, file, item in zip(books, analyses, files, found, strict=True):
        result.append(item if item is not None else recognize_and_store(book, analysis, file, settings, tesseract))
        tracker.advance(item is None)
    tracker.finish()
    return result


def ocr_lookup(recognized: Recognized, indexed: list[int]) -> PageLookup:
    wanted = set(indexed)
    return PageLookup.from_texts({page: normalize_page(text) for page, text in recognized.items() if page in wanted})


def watermark_terms(hits: dict[str, set], recognized_pages: int) -> set[str]:
    floor = max(MIN_WATERMARK_PAGES, WATERMARK_SHARE * recognized_pages)
    return {term for term, spots in hits.items() if len(spots) >= floor}


def ocr_hits(item: Located, lookups: list[PageLookup]) -> Pages:
    hits = {book: lookup.pages(item.term.matcher) - item.pages.get(book, set()) for book, lookup in enumerate(lookups)}
    return {book: pages for book, pages in hits.items() if pages}


def with_ocr_pages(located: list[Located], lookups: list[PageLookup]) -> list[Located]:
    recognized_pages = sum(len(lookup.texts) for lookup in lookups)
    if recognized_pages == 0:
        return located
    hits = {id(item): ocr_hits(item, lookups) for item in located}
    spots = {
        str(key): {(book, page) for book, pages in pages_of.items() for page in pages} for key, pages_of in hits.items()
    }
    marks = watermark_terms(spots, recognized_pages)
    return [item if str(id(item)) in marks else replace(item, extra=hits[id(item)]) for item in located]
