import argparse
import re
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from wordfreq import zipf_frequency

from pdf2index import Settings, build_index, sources_from_paths
from pdf2index.normalize import normalize_book
from pdf2index.plurals import singular_keys

V1_COMMIT = "5452900"
V1_FILES = ("__init__.py", "__main__.py", "keywords.py", "pdf.py")
V1_LINE = re.compile(r"^(?P<term>.+?): (?P<books>\d+\(.*\))$")
V2_LINE = re.compile(r"^(?P<term>.+?): (?P<books>\d+ \(.*\))$")
LOCATION = re.compile(r"(?P<book>\d+) ?\((?P<pages>[^)]*)\)")
Pages = set[tuple[int, str]]


@dataclass
class Run:
    entries: dict[str, Pages]
    originals: dict[str, str]
    seconds: float


def term_key(term: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", term.lower()))


def parse(text: str, line_pattern: re.Pattern, book_numbers: dict[str, int]) -> tuple[dict[str, Pages], dict]:
    entries: dict[str, Pages] = {}
    originals: dict[str, str] = {}
    for line in text.splitlines():
        match = line_pattern.match(line)
        if match is None:
            continue
        pages = {
            (book_numbers[location["book"]], page)
            for location in LOCATION.finditer(match["books"])
            for page in location["pages"].split(", ")
            if page
        }
        entries.setdefault(term_key(match["term"]), set()).update(pages)
        originals[term_key(match["term"])] = match["term"]
    return entries, originals


def install_v1(repo: Path, target: Path) -> None:
    package = target / "pdf2index"
    package.mkdir(parents=True, exist_ok=True)
    for name in V1_FILES:
        source = subprocess.run(
            ["git", "-C", str(repo), "show", f"{V1_COMMIT}:src/pdf2index/{name}"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        (package / name).write_text(source)


def fold_into(v1: Run, v2: Run) -> None:
    for key in list(v1.entries):
        singular = next((form for form in singular_keys(key) if form in v2.entries), None)
        if key not in v2.entries and singular is not None:
            v1.entries.setdefault(singular, set()).update(v1.entries.pop(key))


def read_v1(pdfs: list[Path], out: Path) -> Run:
    return Run(*parse(out.read_text(), V1_LINE, {str(n): n for n in range(1, len(pdfs) + 1)}), 0.0)


def run_v1(pdfs: list[Path], python: Path, source: Path, out: Path) -> Run:
    call = f"from pdf2index.__main__ import main; main({[str(p.resolve()) for p in pdfs]!r}, out={str(out)!r})"
    started = time.monotonic()
    subprocess.run([str(python), "-c", call], check=True, cwd=source)
    run = read_v1(pdfs, out)
    run.seconds = time.monotonic() - started
    return run


def run_v2(pdfs: list[Path], settings: Settings) -> Run:
    sources = sources_from_paths(pdfs)
    started = time.monotonic()
    index = build_index(sources, settings)
    seconds = time.monotonic() - started
    positions = {source.label: position for position, source in enumerate(sources, start=1)}
    numbers = {str(number): positions[label] for number, label in index.legend.items()}
    return Run(*parse(index.to_text(), V2_LINE, numbers), seconds)


def page_texts(pdfs: list[Path], offset: int) -> dict[tuple[int, str], str]:
    texts = {}
    for book, path in enumerate(pdfs, start=1):
        pdf = pdfium.PdfDocument(path)
        raw = [page.get_textpage().get_text_bounded() for page in pdf]
        for index, text in enumerate(normalize_book(raw)):
            if index >= offset:
                texts[book, str(index + 1 - offset)] = " ".join(re.findall(r"[^\W_]+", text.lower()))
    return texts


DEFINITION = re.compile(r"^(?P<first>.+) \((?P<second>[^()]+)\)$")


def needles(term: str) -> set[str]:
    match = DEFINITION.match(term)
    forms = [match["first"], match["second"]] if match else [term]
    keys = {term_key(form) for form in forms}
    return (
        keys
        | {f"{key}{ending}" for key in keys for ending in ("s", "es")}
        | {f"{key[:-1]}ies" for key in keys if key.endswith("y")}
    )


def truth(term: str, texts: dict[tuple[int, str], str]) -> Pages:
    wanted = [f" {needle} " for needle in needles(term)]
    return {page for page, text in texts.items() if any(needle in f" {text} " for needle in wanted)}


def recall(found: Pages, expected: Pages) -> float:
    return len(found & expected) / len(expected) if expected else 1.0


def precision(found: Pages, expected: Pages) -> float:
    return len(found & expected) / len(found) if found else 1.0


def why_missing(key: str, pages: Pages, total_pages: int, settings: Settings) -> str:
    if len(pages) > max(settings.share_floor_pages, settings.max_page_share * total_pages):
        return "too many pages"
    if zipf_frequency(key, "en") >= settings.max_zipf:
        return "common English"
    return "other"


def report_missing(v1: Run, v2: Run, texts, settings: Settings) -> None:
    missing = sorted(set(v1.entries) - set(v2.entries))
    reasons: dict[str, list[str]] = {}
    for key in missing:
        reasons.setdefault(why_missing(key, truth(key, texts), len(texts), settings), []).append(key)
    print(f"\nterms in v1 missing from v2: {len(missing)} of {len(v1.entries)}")
    for reason, keys in sorted(reasons.items()):
        print(f"  {reason}: {len(keys)}  e.g. {', '.join(keys[:25])}")


def report_new(v1: Run, v2: Run) -> None:
    new = sorted(set(v2.entries) - set(v1.entries))
    print(f"\nterms new in v2: {len(new)} of {len(v2.entries)}  e.g. {', '.join(new[:: max(1, len(new) // 40)])}")


def report_shared(v1: Run, v2: Run, texts) -> None:
    shared = sorted(set(v1.entries) & set(v2.entries))
    rows = [(key, truth(v2.originals[key], texts)) for key in shared]
    rows = [(key, expected) for key, expected in rows if expected]
    for name, run in (("v1", v1), ("v2", v2)):
        recalls = [recall(run.entries[key], expected) for key, expected in rows]
        precisions = [precision(run.entries[key], expected) for key, expected in rows]
        complete = sum(1 for value in recalls if value == 1.0)
        print(
            f"  {name}: mean page recall {statistics.mean(recalls):.3f}, mean precision "
            f"{statistics.mean(precisions):.3f}, terms with every page {complete}/{len(rows)}"
        )
    worse = [key for key, expected in rows if recall(v2.entries[key], expected) < recall(v1.entries[key], expected)]
    print(f"  shared terms where v2 finds fewer pages than v1: {len(worse)}  {', '.join(worse[:20])}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare pdf2index v1 (KeyBERT) with v2 on the same PDFs")
    parser.add_argument("pdfs", nargs="+", type=Path)
    parser.add_argument("--v1-venv", type=Path, default=Path("/var/tmp/pdf2index-v1/venv"))
    parser.add_argument("--work", type=Path, default=Path("/var/tmp/pdf2index-v1"))
    parser.add_argument("--v1-index", type=Path, help="reuse this v1 output instead of running v1 again")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    install_v1(repo, args.work / "src")
    settings = Settings(cache=False)
    if args.v1_index:
        v1 = read_v1(args.pdfs, args.v1_index)
    else:
        v1 = run_v1(args.pdfs, args.v1_venv / "bin" / "python", args.work / "src", args.work / "v1_index.txt")
    v2 = run_v2(args.pdfs, settings)
    fold_into(v1, v2)
    texts = page_texts(args.pdfs, settings.page_offset)
    print(f"pages: {len(texts)}  v1 terms: {len(v1.entries)} in {v1.seconds:.1f}s  v2 terms: {len(v2.entries)}", end="")
    print(f" in {v2.seconds:.1f}s")
    report_missing(v1, v2, texts, settings)
    report_new(v1, v2)
    print(f"\nshared terms: {len(set(v1.entries) & set(v2.entries))} (page recall against a word-boundary search)")
    report_shared(v1, v2, texts)


if __name__ == "__main__":
    sys.exit(main())
