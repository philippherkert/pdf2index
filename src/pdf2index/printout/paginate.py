from dataclasses import dataclass

from pdf2index.printout import geometry
from pdf2index.printout.blocks import Line

CAPACITY = geometry.BODY_BOTTOM - geometry.BODY_TOP


@dataclass(frozen=True)
class Placed:
    line: Line
    y: float


def block_height(block: list[Line]) -> float:
    return sum(line.height for line in block)


def paginate(sections: list[list[list[Line]]]) -> list[list[Placed]]:
    pages: list[list[Placed]] = [[]]
    y = geometry.BODY_TOP

    def new_page() -> None:
        nonlocal y
        pages.append([])
        y = geometry.BODY_TOP

    for section in sections:
        if pages[-1]:
            new_page()
        if len(pages) % 2 == 0:
            new_page()
        for block in section:
            if pages[-1] and y + block_height(block) > geometry.BODY_BOTTOM and block_height(block) <= CAPACITY:
                new_page()
            for line in block:
                if pages[-1] and y + line.height > geometry.BODY_BOTTOM:
                    new_page()
                pages[-1].append(Placed(line, y))
                y += line.height
    return pages
