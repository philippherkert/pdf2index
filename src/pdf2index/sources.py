import re
from dataclasses import dataclass
from pathlib import Path

LABELLED_NAME = re.compile(r"(?<![a-z])(work)?book[\s_-]*(\d+)", re.IGNORECASE)
LABEL = re.compile(r"(?P<kind>workbook|book|pdf)-(?P<number>\d+)")
KIND_ORDER = {"book": 0, "workbook": 1}


@dataclass(frozen=True)
class BookSource:
    path: Path
    label: str
    password: str | None = None


def label_from_filename(path: Path) -> str | None:
    match = LABELLED_NAME.search(Path(path).stem)
    if match is None:
        return None
    kind = "workbook" if match[1] else "book"
    return f"{kind}-{int(match[2])}"


def sources_from_paths(paths: list[Path], password: str | None = None) -> list[BookSource]:
    return [
        BookSource(Path(path), label_from_filename(path) or f"pdf-{position}", password)
        for position, path in enumerate(paths, start=1)
    ]


def label_order(label: str, position: int) -> tuple[int, int, int]:
    match = LABEL.fullmatch(label)
    if match is None or match["kind"] not in KIND_ORDER:
        return (len(KIND_ORDER), 0, position)
    return (KIND_ORDER[match["kind"]], int(match["number"]), position)
