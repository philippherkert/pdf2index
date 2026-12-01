from pathlib import Path

import pytest

from pdf2index import BookSource, Settings, build_index, label_from_filename, sources_from_paths
from tests.parse import parse_index
from tests.pdfs import make_pdf


@pytest.mark.parametrize(
    ("name", "label"),
    [
        ("Course - Book 3_xyz.pdf", "book-3"),
        ("BOOK 12 Advanced.pdf", "book-12"),
        ("x_book-2.pdf", "book-2"),
        ("Course Workbook 1 Labs.pdf", "workbook-1"),
        ("workbook_02.pdf", "workbook-2"),
        ("notebook 4.pdf", None),
        ("slides.pdf", None),
    ],
)
def test_label_is_derived_from_the_filename(name, label):
    assert label_from_filename(Path(name)) == label


def test_unlabelled_files_get_numbered_labels_in_input_order():
    paths = [Path("Book 2.pdf"), Path("notes.pdf"), Path("Workbook 1.pdf"), Path("extra.pdf")]
    assert [source.label for source in sources_from_paths(paths)] == ["book-2", "pdf-2", "workbook-1", "pdf-4"]


def test_books_come_before_workbooks_ordered_by_number(tmp_path):
    labels = ["workbook-2", "book-10", "pdf-3", "workbook-1", "book-2"]
    paths = [make_pdf(tmp_path / f"{label}.pdf", ["Mimikatz."]) for label in labels]
    books = [BookSource(path, label) for path, label in zip(paths, labels, strict=True)]
    text = build_index(books, settings=Settings(page_offset=0, max_page_share=1.0, cache=False)).to_text()
    assert list(parse_index(text)["Mimikatz"]) == ["book-2", "book-10", "workbook-1", "workbook-2", "pdf-3"]
    assert text.startswith("Mimikatz: book-2(1) | book-10(1) | workbook-1(1)")


def test_duplicate_labels_are_refused(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz."])
    with pytest.raises(ValueError, match="book-1"):
        build_index([BookSource(path, "book-1"), BookSource(path, "book-1")])
