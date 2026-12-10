"""Score index texts against judgment files: recall on (term, page) pairs, junk rate, printed size.

Judgments are written by a person and kept next to the books, never in this repository:
  recall.json: {"pages": [{"book": 1, "page": 14, "terms": [{"term": "Kerberos", "also": ["KRB"]}]}]}
  junk.json:   {"judgments": {"<entry term>": "useful" | "junk" | "borderline"}}

Usage:
  evaluate.py blind  --index NAME=PATH ... --junk junk.json [--sample 150 --seed 1] > batch.json
  evaluate.py score  --index NAME=PATH ... --recall recall.json --junk junk.json [--sample 150 --seed 1]
"""

import argparse
import hashlib
import json
import math
import random
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

LOCATION = r"\d+\([^)]*\)"
LINE = re.compile(rf"^(?P<term>.+?): (?P<books>{LOCATION}(?: \| {LOCATION})*)$")
BOOK = re.compile(r"(?P<book>\d+)\((?P<pages>[^)]*)\)")
DEFINITION = re.compile(r"^(?P<head>.+?) \((?P<tail>[^()]+)\)$")
VERDICTS = {"useful": 0.0, "borderline": 0.5, "junk": 1.0}
WIDTH = 95
LINES_PER_PAGE = 65


@dataclass(frozen=True)
class Entry:
    term: str
    pages: frozenset[tuple[int, str]]


@dataclass(frozen=True)
class RecallItem:
    term: str
    also: tuple[str, ...]
    book: int
    page: str


@dataclass(frozen=True)
class Recall:
    pairs: float
    found: float
    misses: tuple[RecallItem, ...]


class Judgments(dict):
    def __init__(self, verdicts: dict[str, str]):
        unknown = sorted({verdict for verdict in verdicts.values() if verdict not in VERDICTS})
        if unknown:
            raise ValueError(f"unknown verdicts {unknown}; use one of {sorted(VERDICTS)}")
        super().__init__(verdicts)


def parse_entries(text: str) -> list[Entry]:
    entries = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = LINE.match(line.strip())
        if match is None:
            raise ValueError(f"line {number} is not 'term: book(pages)': {line[:80]!r}")
        pages = frozenset(
            (int(book["book"]), page.strip())
            for book in BOOK.finditer(match["books"])
            for page in book["pages"].split(",")
            if page.strip()
        )
        entries.append(Entry(match["term"].strip(), pages))
    return entries


def normalized(term: str) -> str:
    return " ".join(term.casefold().split())


def singular_forms(key: str) -> set[str]:
    head, _, last = key.rpartition(" ")
    forms = {last}
    if last.endswith("ies") and len(last) > 4:
        forms.add(last[:-3] + "y")
    elif last.endswith("es") and len(last) > 3:
        forms.update({last[:-1], last[:-2]})
    elif last.endswith("s") and not last.endswith("ss") and len(last) > 3:
        forms.add(last[:-1])
    return {f"{head} {form}".strip() for form in forms}


def entry_keys(term: str) -> set[str]:
    key = normalized(term)
    parts = {key}
    definition = DEFINITION.match(key)
    if definition:
        parts.update({definition["head"], definition["tail"]})
    return {form for part in parts for form in singular_forms(part)}


def pages_by_key(entries: Iterable[Entry]) -> dict[str, set[tuple[int, str]]]:
    found: dict[str, set[tuple[int, str]]] = {}
    for entry in entries:
        for key in entry_keys(entry.term):
            found.setdefault(key, set()).update(entry.pages)
    return found


def lookup(index: dict[str, set[tuple[int, str]]], item: RecallItem) -> set[tuple[int, str]] | None:
    hits = [index[key] for name in (item.term, *item.also) for key in entry_keys(name) if key in index]
    return set().union(*hits) if hits else None


def recall_of(entries: list[Entry], items: list[RecallItem]) -> Recall:
    index = pages_by_key(entries)
    found = [lookup(index, item) for item in items]
    misses = tuple(
        item for item, pages in zip(items, found, strict=True) if not pages or (item.book, item.page) not in pages
    )
    present = sum(pages is not None for pages in found)
    return Recall((len(items) - len(misses)) / len(items), present / len(items), misses)


def load_recall(path: Path) -> list[RecallItem]:
    data = json.loads(path.read_text())
    return [
        RecallItem(term["term"], tuple(term.get("also", ())), int(page["book"]), str(page["page"]))
        for page in data["pages"]
        for term in page["terms"]
    ]


def load_judgments(path: Path) -> Judgments:
    if not path.exists():
        return Judgments({})
    return Judgments(json.loads(path.read_text())["judgments"])


def sample_rank(term: str, seed: int) -> str:
    return hashlib.blake2b(f"{seed}:{term}".encode(), digest_size=8).hexdigest()


def sample_terms(terms: list[str], size: int, seed: int) -> list[str]:
    return sorted(set(terms), key=lambda term: sample_rank(term, seed))[:size]


def junk_rate(terms: list[str], judgments: Judgments) -> tuple[float, list[str]]:
    judged = [VERDICTS[judgments[term]] for term in terms if term in judgments]
    missing = [term for term in terms if term not in judgments]
    return (sum(judged) / len(judged) if judged else math.nan), missing


def blind_batch(samples: dict[str, list[str]], judgments: Judgments, seed: int) -> list[str]:
    pending = sorted({term for terms in samples.values() for term in terms if term not in judgments})
    random.Random(seed).shuffle(pending)
    return pending


def printed_pages(text: str, width: int = WIDTH, lines_per_page: int = LINES_PER_PAGE) -> float:
    lines = sum(max(1, math.ceil(len(line) / width)) for line in text.splitlines())
    return lines / lines_per_page


def combined_score(recall: float, precision: float, beta: float) -> float:
    if recall == 0 or precision == 0:
        return 0.0
    weight = beta * beta
    return (1 + weight) * precision * recall / (weight * precision + recall)


def variant_samples(indexes: dict[str, Path], sample: int, seed: int) -> dict[str, list[str]]:
    return {
        name: sample_terms([entry.term for entry in parse_entries(path.read_text())], sample, seed)
        for name, path in indexes.items()
    }


def score_row(name: str, path: Path, items: list[RecallItem], judgments: Judgments, sample: list[str]) -> dict:
    text = path.read_text()
    entries = parse_entries(text)
    recall = recall_of(entries, items)
    junk, missing = junk_rate(sample, judgments)
    clean = 1 - junk
    return {
        "variant": name,
        "recall": recall.pairs,
        "found": recall.found,
        "junk": junk,
        "unjudged": len(missing),
        "entries": len(entries),
        "useful": len(entries) * clean,
        "pages": printed_pages(text),
        "f1": combined_score(recall.pairs, clean, beta=1),
        "f2": combined_score(recall.pairs, clean, beta=2),
        "misses": recall.misses,
    }


def score_table(indexes: dict[str, Path], recall: Path, junk: Path, sample: int, seed: int) -> list[dict]:
    items = load_recall(recall)
    judgments = load_judgments(junk)
    samples = variant_samples(indexes, sample, seed)
    return [score_row(name, path, items, judgments, samples[name]) for name, path in indexes.items()]


def markdown(rows: list[dict]) -> str:
    header = "| variant | recall (pairs) | term found | junk rate | entries | useful entries | pages | F1 | F2 |"
    lines = [header, "|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        unjudged = f" ({row['unjudged']} unjudged)" if row["unjudged"] else ""
        lines.append(
            f"| {row['variant']} | {row['recall']:.3f} | {row['found']:.3f} | {row['junk']:.3f}{unjudged} "
            f"| {row['entries']} | {row['useful']:.0f} | {row['pages']:.0f} | {row['f1']:.3f} | {row['f2']:.3f} |"
        )
    return "\n".join(lines)


def named_paths(values: list[str]) -> dict[str, Path]:
    pairs = [value.split("=", 1) for value in values]
    return {name: Path(path) for name, path in pairs}


def arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["blind", "score"])
    parser.add_argument("--index", action="append", required=True, help="NAME=PATH of an index text")
    parser.add_argument("--recall", type=Path)
    parser.add_argument("--junk", type=Path, required=True)
    parser.add_argument("--sample", type=int, default=150)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--misses", action="store_true", help="list missed (term, page) pairs per variant")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = arguments(argv)
    indexes = named_paths(args.index)
    if args.command == "blind":
        batch = blind_batch(variant_samples(indexes, args.sample, args.seed), load_judgments(args.junk), args.seed)
        print(json.dumps(batch, indent=0, ensure_ascii=False))
        return 0
    rows = score_table(indexes, args.recall, args.junk, args.sample, args.seed)
    print(markdown(rows))
    if args.misses:
        for row in rows:
            print(f"\n## misses {row['variant']}")
            for miss in row["misses"]:
                print(f"{miss.term} {miss.book}({miss.page})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
