from pdf2index.lines import line_shape
from pdf2index.normalize import normalize_page
from pdf2index.pdf import SizedLine

MIN_TITLE_RATIO = 1.15


def body_height(lines: list[SizedLine]) -> float:
    heights = sorted(height for _, height in lines)
    return heights[(len(heights) - 1) // 2]


def page_title(lines: list[SizedLine], repeated: set[str]) -> str:
    kept = [(normalize_page(text), height) for text, height in lines]
    kept = [(text, height) for text, height in kept if line_shape(text) and line_shape(text) not in repeated]
    if not kept:
        return ""
    top = max(height for _, height in kept)
    if top < MIN_TITLE_RATIO * body_height(kept):
        return ""
    return " ".join(text for text, height in kept if height >= top)


def page_titles(sized: list[list[SizedLine]] | None, repeated: set[str]) -> list[str]:
    return [page_title(lines, repeated) for lines in sized or []]
