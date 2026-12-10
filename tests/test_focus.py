import pypdfium2 as pdfium

from pdf2index import Settings, pdf
from pdf2index.cache import load_analysis
from pdf2index.focus import keyword_score
from pdf2index.lines import repeated_shapes
from pdf2index.titles import page_titles
from tests.pdfs import filler, make_pdf, make_titled_pdf

FOCUS = Settings(page_offset=0, max_term_share=0.25, top_pages=3, cache=False)
BODY = "The Zorblatt tool reads the capture once."
DENSE = "Zorblatt, Zorblatt and Zorblatt: the Zorblatt tool and its Zorblatt options."


def test_term_on_too_many_pages_keeps_its_densest_pages(tmp_path, index_of):
    pages = [BODY] * 10
    pages[4] = DENSE
    pages[7] = DENSE
    index = index_of([make_pdf(tmp_path / "a.pdf", pages + filler(10))], settings=FOCUS)
    listed = index["Zorblatt"]["book-1"]
    assert len(listed) == 3
    assert {"5", "8"} <= set(listed)


def test_page_with_the_term_in_its_title_ranks_first(tmp_path, index_of):
    pages = [("", DENSE)] * 9 + [("Zorblatt", BODY)] + [("", text) for text in filler(10)]
    index = index_of([make_titled_pdf(tmp_path / "a.pdf", pages)], settings=FOCUS)
    assert "10" in index["Zorblatt"]["book-1"]


def test_term_under_the_share_keeps_every_page(tmp_path, index_of):
    pages = [BODY] * 4 + filler(16)
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=FOCUS)
    assert index["Zorblatt"]["book-1"] == ["1", "2", "3", "4"]


def test_title_is_the_largest_line_that_is_not_repeated(tmp_path):
    pages = [("Quux Handbook", f"Body text {n} about nothing.") for n in range(6)]
    pages[3] = ("Zorblatt Basics", "Body text about Zorblatt.")
    path = make_titled_pdf(tmp_path / "a.pdf", pages)
    raw = pdf.read_book(path, None, lambda: None)
    titles = page_titles(raw.sized_lines, repeated_shapes(raw.pages))
    assert titles[3] == "Zorblatt Basics"
    assert titles[0] == ""


def test_pages_before_the_offset_are_never_read(tmp_path, monkeypatch):
    path = make_pdf(tmp_path / "a.pdf", ["Cover secret.", "Contents.", "Body one.", "Body two."])
    seen = []
    original = pdfium.PdfDocument.__getitem__

    def spy(self, index):
        seen.append(index)
        return original(self, index)

    monkeypatch.setattr(pdfium.PdfDocument, "__getitem__", spy)
    raw = pdf.read_book(path, None, lambda: None, first_page=2)
    assert seen == [2, 3]
    assert raw.pages[:2] == ["", ""]
    assert "Body one" in raw.pages[2]


def test_cached_analysis_has_no_text_of_skipped_pages(tmp_path, index_of):
    path = make_pdf(tmp_path / "a.pdf", ["Cover zorblatt.", "Contents.", "Body quux."])
    settings = Settings(cache_dir=tmp_path / "cache")
    index_of([path], settings=settings)
    analysis = load_analysis(next(f for f in (tmp_path / "cache").glob("*.json.gz") if "-ocr" not in f.name))
    assert analysis.texts[:2] == ["", ""]


def test_keyword_score_prefers_a_higher_keybert_rank():
    keywords = ["zorblatt", "quux", "capture"]
    assert keyword_score("zorblatt", keywords) > keyword_score("capture", keywords) > 0
    assert keyword_score("absent", keywords) == 0.0


def test_plural_pages_count_towards_the_limit_of_the_singular(tmp_path, index_of):
    pages = ["The Zorblatt tool runs."] * 4 + ["Two Zorblatts run."] * 4 + filler(12)
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=FOCUS)
    assert len(index["Zorblatt"]["book-1"]) == 3
