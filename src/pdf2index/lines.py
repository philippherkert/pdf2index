import hashlib
import re
from collections import Counter

DIGITS = re.compile(r"\d+")
SPACE = re.compile(r"\s+")
ID_NUMBER = re.compile(r"\d{7,}")
REPEATED_SHARE = 0.5
BLOCK_SHARE = 0.08
MIN_REPEATED_PAGES = 5
MIN_BLOCK_LINES = 3


def line_shape(line: str) -> str:
    shape = SPACE.sub(" ", DIGITS.sub("", line)).strip()
    if shape or ID_NUMBER.fullmatch(line.strip()) is None:
        return shape
    return line.strip()


def shape_id(shape: str) -> str:
    return hashlib.blake2b(shape.encode(), digest_size=6).hexdigest()


def page_shapes(text: str) -> list[str]:
    return [shape for line in text.split("\n") if (shape := line_shape(line))]


def shapes_on_share(pages: list[str], share: float) -> set[str]:
    counts = Counter(shape for page in pages for shape in set(page_shapes(page)))
    needed = max(MIN_REPEATED_PAGES, share * len(pages))
    return {shape for shape, count in counts.items() if count >= needed}


def repeated_shapes(pages: list[str]) -> set[str]:
    return shapes_on_share(pages, REPEATED_SHARE)


def block_shapes(pages: list[str]) -> set[str]:
    return shapes_on_share(pages, BLOCK_SHARE) - repeated_shapes(pages)


def without_shapes(text: str, shapes: set[str]) -> str:
    return "\n".join(line for line in text.split("\n") if line_shape(line) not in shapes)


def without_blocks(text: str, repeated: set[str], frequent: set[str]) -> str:
    in_block = len(set(page_shapes(text)) & frequent) >= MIN_BLOCK_LINES
    return without_shapes(text, repeated | frequent if in_block else repeated)
