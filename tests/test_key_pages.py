from pdf2index import Settings, build_index
from tests.conftest import sources
from tests.pdfs import filler, make_pdf, make_titled_pdf

KEY = Settings(page_offset=0, max_page_share=1.0, max_term_share=1.0, cache=False, drop_thin=False, ocr=False)
WORDS = ["apple", "river", "candle", "forest", "window", "garden", "pencil", "basket"]


def once(n: int) -> str:
    return f"The Zorblatt tool reads the {WORDS[n]} and writes a long report about what it saw there."


DENSE = "Zorblatt, Zorblatt and Zorblatt: the Zorblatt tool and its Zorblatt options."


def bold_pages(paths, term="Zorblatt"):
    index = build_index(sources(paths), settings=KEY)
    entry = next(entry for entry in index.entries if entry.term == term)
    return {location.book: location.bold for location in entry.locations}


def test_page_where_the_term_is_dense_is_bold(tmp_path):
    pages = [once(n) for n in range(6)]
    pages[3] = DENSE
    assert bold_pages([make_pdf(tmp_path / "a.pdf", pages + filler(6))]) == {"book-1": ("4",)}


def test_page_with_the_term_in_its_title_is_bold(tmp_path):
    pages = [("", once(n)) for n in range(6)]
    pages[2] = ("Zorblatt", "Some other words on this page about the weather and more.")
    path = make_titled_pdf(tmp_path / "a.pdf", pages + [("", text) for text in filler(6)])
    assert bold_pages([path]) == {"book-1": ("3",)}


def test_evenly_spread_term_has_no_bold_page(tmp_path):
    assert bold_pages([make_pdf(tmp_path / "a.pdf", [once(n) for n in range(6)] + filler(6))]) == {"book-1": ()}


def test_term_on_two_pages_has_no_bold_page(tmp_path):
    assert bold_pages([make_pdf(tmp_path / "a.pdf", [once(0), DENSE, *filler(6)])]) == {"book-1": ()}


def test_only_a_third_of_the_pages_is_bold(tmp_path):
    pages = [("Zorblatt" if n < 6 else "", once(n % 8)) for n in range(9)]
    path = make_titled_pdf(tmp_path / "a.pdf", pages + [("", text) for text in filler(6)])
    assert len(bold_pages([path])["book-1"]) == 3


def test_text_output_has_no_bold_marks(tmp_path):
    pages = [once(n) for n in range(5)] + [DENSE]
    index = build_index(sources([make_pdf(tmp_path / "a.pdf", pages + filler(6))]), settings=KEY)
    assert "Zorblatt: 1(1, 2, 3, 4, 5, 6)\n" in index.to_text()
