import pytest

from pdf2index import PdfPasswordError, Settings
from tests.pdfs import filler, make_pdf


def test_rare_word_is_listed_on_every_page_it_occurs_on(tmp_path, index_of):
    pages = filler(30)
    for i in (0, 3, 4, 17, 29):
        pages[i] += " Kerberoasting was observed here."
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["Kerberoasting"] == {"book-1": ["1", "4", "5", "18", "30"]}


def test_default_offset_skips_two_front_pages_and_numbers_from_the_third(tmp_path, index_of):
    pages = ["Kerberoasting on the cover.", "Kerberoasting in contents.", "Kerberoasting body.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=Settings(max_page_share=1.0, cache=False))
    assert index["Kerberoasting"] == {"book-1": ["1"]}


def test_page_labels_from_the_pdf_win_over_the_offset(tmp_path, index_of):
    pages = ["Mimikatz cover.", "Mimikatz legal.", "Mimikatz intro.", "Nothing.", "Mimikatz again."]
    path = make_pdf(tmp_path / "a.pdf", pages, roman_labels=True)
    index = index_of([path], settings=Settings(max_page_share=1.0, cache=False))
    assert index["Mimikatz"] == {"book-1": ["iii", "v"]}


def test_each_book_is_listed_under_its_label(tmp_path, index_of):
    first = make_pdf(tmp_path / "z.pdf", ["Nothing.", "Mimikatz here."])
    second = make_pdf(tmp_path / "a.pdf", ["Mimikatz there."])
    assert index_of([first, second])["Mimikatz"] == {"book-1": ["2"], "book-2": ["1"]}


def test_password_protected_pdf_is_indexed(tmp_path, index_of):
    path = make_pdf(tmp_path / "locked.pdf", ["Nothing.", "Responder poisons names."], password="s3cret")
    index = index_of([path], passwords={path: "s3cret"})
    assert index["Responder"] == {"book-1": ["2"]}


def test_wrong_password_names_the_file(tmp_path, index_of):
    path = make_pdf(tmp_path / "locked.pdf", ["Responder."], password="s3cret")
    with pytest.raises(PdfPasswordError, match=r"locked\.pdf"):
        index_of([path], passwords={path: "wrong"})
