import hashlib
import re
from collections import Counter

DIGITS = re.compile(r"\d+")
SPACE = re.compile(r"\s+")
REPEATED_SHARE = 0.5
MIN_REPEATED_PAGES = 5


def line_shape(line: str) -> str:
    return SPACE.sub(" ", DIGITS.sub("", line)).strip()


def shape_id(shape: str) -> str:
    return hashlib.blake2b(shape.encode(), digest_size=6).hexdigest()


def page_shapes(text: str) -> list[str]:
    return [shape for line in text.split("\n") if (shape := line_shape(line))]


def repeated_shapes(pages: list[str]) -> set[str]:
    counts = Counter(shape for page in pages for shape in set(page_shapes(page)))
    needed = max(MIN_REPEATED_PAGES, REPEATED_SHARE * len(pages))
    return {shape for shape, count in counts.items() if count >= needed}


def without_shapes(text: str, shapes: set[str]) -> str:
    return "\n".join(line for line in text.split("\n") if line_shape(line) not in shapes)
