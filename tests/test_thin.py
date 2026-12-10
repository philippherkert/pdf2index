from pdf2index import Settings
from tests.pdfs import filler, make_pdf, make_titled_pdf

THIN = Settings(page_offset=0, max_page_share=1.0, cache=False)
KEEP_THIN = Settings(page_offset=0, max_page_share=1.0, cache=False, drop_thin=False)


def build(tmp_path, index_of, pages, settings=THIN):
    return index_of([make_pdf(tmp_path / "a.pdf", pages + filler(6))], settings=settings)


def test_token_with_a_digit_on_one_page_is_dropped(tmp_path, index_of):
    index = build(tmp_path, index_of, ["The host zq81box answered.", "Nothing here about it."])
    assert "zq81box" not in index


def test_token_with_a_digit_on_two_pages_stays(tmp_path, index_of):
    index = build(tmp_path, index_of, ["The host zq81box answered.", "Again zq81box answered."])
    assert index["zq81box"]["book-1"] == ["1", "2"]


def test_rare_word_without_digit_on_one_page_stays(tmp_path, index_of):
    index = build(tmp_path, index_of, ["The Zorblatt tool answered.", "Nothing here about it."])
    assert "Zorblatt" in index


FLAT = ["A primitive tool reads it.", "The primitive way works.", "Some primitive answer here."]


def test_fairly_common_word_once_per_page_and_never_in_a_title_is_dropped(tmp_path, index_of):
    assert "primitive" not in build(tmp_path, index_of, FLAT)


def test_fairly_common_word_twice_on_a_page_stays(tmp_path, index_of):
    pages = [*FLAT[:2], "A primitive tool, primitive and plain."]
    assert build(tmp_path, index_of, pages)["primitive"]["book-1"] == ["1", "2", "3"]


def test_fairly_common_word_in_a_page_title_stays(tmp_path, index_of):
    pages = [("", FLAT[0]), ("", FLAT[1]), ("Primitive", "Some answer here.")] + [("", text) for text in filler(6)]
    index = index_of([make_titled_pdf(tmp_path / "a.pdf", pages)], settings=THIN)
    assert index["primitive"]["book-1"] == ["1", "2", "3"]


def test_rarer_common_word_once_per_page_stays(tmp_path, index_of):
    pages = ["We refute it.", "They refute that.", "Others refute this."]
    assert build(tmp_path, index_of, pages)["refute"]["book-1"] == ["1", "2", "3"]


def test_phrase_of_common_words_once_on_two_pages_is_dropped(tmp_path, index_of):
    pages = ["Check the remote system first.", "Then the remote system answers."]
    assert "remote system" not in build(tmp_path, index_of, pages)


def test_phrase_with_a_rare_word_once_on_two_pages_stays(tmp_path, index_of):
    pages = ["Check the zorblatt system first.", "Then the zorblatt system answers."]
    assert "zorblatt system" in build(tmp_path, index_of, pages)


def test_phrase_of_common_words_on_three_pages_stays(tmp_path, index_of):
    pages = ["Check the remote system first.", "Then the remote system answers.", "A remote system again."]
    assert "remote system" in build(tmp_path, index_of, pages)


def test_lowercase_compound_of_common_words_on_one_page_is_dropped(tmp_path, index_of):
    assert "widely-known" not in build(tmp_path, index_of, ["A widely-known trick.", "Nothing more."])


def test_compound_with_a_rarer_part_on_one_page_stays(tmp_path, index_of):
    assert "zorblatt-based" in build(tmp_path, index_of, ["A zorblatt-based trick.", "Nothing more."])


def test_thin_entries_stay_when_asked(tmp_path, index_of):
    index = build(tmp_path, index_of, ["The host zq81box answered.", *FLAT], settings=KEEP_THIN)
    assert {"zq81box", "primitive"} <= set(index)


def test_compound_of_common_words_once_per_page_on_several_pages_stays(tmp_path, index_of):
    pages = ["A case-sensitive trick.", "The case-sensitive way.", "Some case-sensitive answer."]
    assert build(tmp_path, index_of, pages)["case-sensitive"]["book-1"] == ["1", "2", "3"]
