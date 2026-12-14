import importlib.util
import os
import subprocess
import sys

import pypdfium2 as pdfium
import pytest

from tests.parse import parse_index
from tests.pdfs import make_pdf
from tests.printed import page_lines


def run_cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pdf2index", *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        env={key: value for key, value in os.environ.items() if key not in ("FORCE_COLOR", "GITHUB_ACTIONS")}
        | {"NO_COLOR": "1"},
    )


def test_cli_writes_the_index(tmp_path):
    first = make_pdf(tmp_path / "Book 1.pdf", ["Cover", "Contents", "Mimikatz here."])
    second = make_pdf(tmp_path / "Workbook 1.pdf", ["Cover", "Contents", "Nothing.", "Mimikatz there."], password="pw")
    out = tmp_path / "index.txt"
    result = run_cli(first, second, "--out", out, "--password", "pw", "--max-page-share", "1", "--no-cache")
    assert result.returncode == 0, result.stderr
    assert parse_index(out.read_text(), {1: "book-1", 2: "workbook-1"})["Mimikatz"] == {
        "book-1": ["1"],
        "workbook-1": ["2"],
    }


def test_cli_reports_a_wrong_password_without_a_traceback(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz"], password="pw")
    result = run_cli(path, "--out", tmp_path / "i.txt", "--password", "nope", "--no-cache")
    assert result.returncode != 0
    assert "a.pdf" in result.stderr + result.stdout
    assert "Traceback" not in result.stderr


def test_cli_names_a_skipped_combined_copy(tmp_path):
    books = [[f"Zorblatt {word} lesson."] for word in ("first", "second", "third")]
    paths = [make_pdf(tmp_path / f"Book {n}.pdf", pages) for n, pages in enumerate(books, start=1)]
    combined = make_pdf(tmp_path / "all.pdf", [page for pages in books for page in pages])
    result = run_cli(*paths, combined, "--out", tmp_path / "i.txt", "--page-offset", "0", "--no-cache")
    assert result.returncode == 0, result.stderr
    assert "skipped pdf-4: combined copy" in " ".join(result.stderr.split())


@pytest.mark.skipif(importlib.util.find_spec("keybert") is not None, reason="keybert extra is installed")
def test_cli_keybert_mode_without_the_extra_says_how_to_install_it(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Zorblatt here."])
    result = run_cli(path, "--out", tmp_path / "i.txt", "--page-offset", "0", "--keybert", "--no-cache")
    assert result.returncode != 0
    assert "pdf2index[keybert]" in result.stderr
    assert "Traceback" not in result.stderr


def test_cli_limits_a_frequent_term_to_its_top_pages(tmp_path):
    nouns = ["apples", "rivers", "towers", "lanterns", "meadows", "harbors"]
    pages = ["Cover", "Contents", *[f"Mimikatz dumps {noun}." for noun in nouns], *[f"Plain {noun}." for noun in nouns]]
    out = tmp_path / "index.txt"
    result = run_cli(make_pdf(tmp_path / "a.pdf", pages), "--out", out, "--top-pages", "2", "--no-cache")
    assert result.returncode == 0, result.stderr
    assert len(parse_index(out.read_text(), {1: "a"})["Mimikatz"]["a"]) == 2


def test_cli_writes_a_print_ready_pdf_next_to_the_text(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Cover", "Contents", "Mimikatz here."])
    out = tmp_path / "index.txt"
    result = run_cli(path, "--out", out, "--max-page-share", "1", "--no-cache")
    assert result.returncode == 0, result.stderr
    pdf = pdfium.PdfDocument(out.with_suffix(".pdf"))
    assert any("Mimikatz" in line.text for line in page_lines(pdf[0]))


def test_cli_refuses_an_out_path_that_is_a_pdf(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz"])
    result = run_cli(path, "--out", tmp_path / "index.pdf", "--no-cache")
    assert result.returncode != 0
    assert ".pdf" in result.stderr + result.stdout
    assert "Traceback" not in result.stderr


def test_cli_keeps_thin_entries_and_skips_ocr_when_asked(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Cover", "Contents", "The host zq81box answered.", "Nothing."])
    default, kept = tmp_path / "default.txt", tmp_path / "kept.txt"
    assert run_cli(path, "--out", default, "--no-cache").returncode == 0
    result = run_cli(path, "--out", kept, "--no-cache", "--keep-thin", "--no-ocr")
    assert result.returncode == 0, result.stderr
    assert "zq81box" not in parse_index(default.read_text(), {1: "pdf-1"})
    assert "zq81box" in parse_index(kept.read_text(), {1: "pdf-1"})


def test_cli_files_sections_under_the_given_tabs(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Cover", "Contents", "Mimikatz here.", "Zorblatt there."])
    out = tmp_path / "index.txt"
    result = run_cli(path, "--out", out, "--max-page-share", "1", "--no-cache", "--tabs", "A-M,N-Z")
    assert result.returncode == 0, result.stderr
    pdf = pdfium.PdfDocument(out.with_suffix(".pdf"))
    first_terms = [next((line.term for line in page_lines(page) if line.term), None) for page in pdf]
    assert first_terms == ["Mimikatz", None, "Zorblatt"]


def test_cli_refuses_a_tab_list_that_misses_letters(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz"])
    result = run_cli(path, "--out", tmp_path / "index.txt", "--no-cache", "--tabs", "A-M")
    assert result.returncode != 0
    assert "--tabs" in result.stderr + result.stdout
    assert "Traceback" not in result.stderr
