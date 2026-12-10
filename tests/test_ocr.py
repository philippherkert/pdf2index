import shutil
import warnings

import pypdfium2 as pdfium
import pytest

from pdf2index import Settings, ocr
from tests.pdfs import filler, make_scanned_pdf

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")
OCR = Settings(page_offset=0, max_page_share=1.0, drop_thin=False, cache=False)
PAGES = ["The Zorblatt tool reads it.", "Zorblatt again here.", ("Zorblatt Quaxxle screen",), *filler(6)]


@needs_tesseract
def test_image_only_page_adds_its_page_to_an_existing_entry(tmp_path, index_of):
    index = index_of([make_scanned_pdf(tmp_path / "a.pdf", PAGES)], settings=OCR)
    assert index["Zorblatt"]["book-1"] == ["1", "2", "3"]


@needs_tesseract
def test_word_only_on_an_image_gets_no_entry(tmp_path, index_of):
    index = index_of([make_scanned_pdf(tmp_path / "a.pdf", PAGES)], settings=OCR)
    assert "Quaxxle" not in index
    assert "screen" not in index


@needs_tesseract
def test_image_page_text_is_not_used_when_ocr_is_off(tmp_path, index_of):
    settings = Settings(page_offset=0, max_page_share=1.0, drop_thin=False, cache=False, ocr=False)
    index = index_of([make_scanned_pdf(tmp_path / "a.pdf", PAGES)], settings=settings)
    assert index["Zorblatt"]["book-1"] == ["1", "2"]


def test_missing_tesseract_warns_once_and_still_indexes(tmp_path, index_of, monkeypatch):
    monkeypatch.setattr(ocr, "tesseract_path", lambda: None)
    paths = [make_scanned_pdf(tmp_path / f"{n}.pdf", PAGES) for n in range(2)]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        index = index_of(paths, settings=OCR)
    assert len([w for w in caught if issubclass(w.category, ocr.OcrUnavailableWarning)]) == 1
    assert index["Zorblatt"]["book-1"] == ["1", "2"]


@needs_tesseract
def test_ocr_text_is_cached_per_pdf(tmp_path, index_of, monkeypatch):
    settings = Settings(page_offset=0, max_page_share=1.0, drop_thin=False, cache_dir=tmp_path / "cache")
    path = make_scanned_pdf(tmp_path / "a.pdf", PAGES)
    index_of([path], settings=settings)
    monkeypatch.setattr(ocr, "recognize", lambda *args: pytest.fail("OCR ran again"))
    assert index_of([path], settings=settings)["Zorblatt"]["book-1"] == ["1", "2", "3"]


def test_only_image_pages_without_text_after_the_offset_are_recognized(tmp_path):
    path = make_scanned_pdf(tmp_path / "a.pdf", [("Cover",), "Text page.", ("Shot",), "More text."])
    pdf = pdfium.PdfDocument(path)
    texts = ["", "Text page.", "", "More text."]
    assert ocr.image_only_pages(pdf, texts, first_page=1) == [2]


def test_term_on_most_recognized_pages_is_a_watermark():
    hits = {"Acme": {1, 2, 3, 4}, "Zorblatt": {2}}
    assert ocr.watermark_terms(hits, recognized_pages=4) == {"Acme"}
