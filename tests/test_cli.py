import subprocess
import sys

from tests.parse import parse_index
from tests.pdfs import make_pdf


def run_cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pdf2index", *map(str, args)], capture_output=True, text=True, check=False
    )


def test_cli_writes_the_index(tmp_path):
    first = make_pdf(tmp_path / "Book 1.pdf", ["Cover", "Contents", "Mimikatz here."])
    second = make_pdf(tmp_path / "Workbook 1.pdf", ["Cover", "Contents", "Nothing.", "Mimikatz there."], password="pw")
    out = tmp_path / "index.txt"
    result = run_cli(first, second, "--out", out, "--password", "pw", "--max-page-share", "1", "--no-cache")
    assert result.returncode == 0, result.stderr
    assert parse_index(out.read_text())["Mimikatz"] == {"book-1": ["1"], "workbook-1": ["2"]}


def test_cli_reports_a_wrong_password_without_a_traceback(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz"], password="pw")
    result = run_cli(path, "--out", tmp_path / "i.txt", "--password", "nope", "--no-cache")
    assert result.returncode != 0
    assert "a.pdf" in result.stderr + result.stdout
    assert "Traceback" not in result.stderr
