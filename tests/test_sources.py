from pathlib import Path

import pytest

from pdf2index import BookSource, Settings, build_index, label_from_filename, sources_from_paths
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
    words = ("river", "kitchen", "letter", "window", "garden")
    paths = [
        make_pdf(tmp_path / f"{label}.pdf", [f"Mimikatz {word}."]) for label, word in zip(labels, words, strict=True)
    ]
    books = [BookSource(path, label) for path, label in zip(paths, labels, strict=True)]
    index = build_index(books, settings=Settings(page_offset=0, max_page_share=1.0, cache=False))
    assert index.legend == {1: "book-2", 2: "book-10", 3: "workbook-1", 4: "workbook-2", 5: "pdf-3"}
    assert index.to_text() == "Mimikatz: 1 (1), 2 (1), 3 (1), 4 (1), 5 (1)\n"


def test_duplicate_labels_are_refused(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz."])
    with pytest.raises(ValueError, match="book-1"):
        build_index([BookSource(path, "book-1"), BookSource(path, "book-1")])
