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


def needed(line: Line) -> float:
    return line.height + (geometry.LINE_HEIGHT if line.heading else 0.0)


def paginate(blocks: list[list[Line]]) -> list[list[Placed]]:
    pages: list[list[Placed]] = [[]]
    y = geometry.BODY_TOP
    for block in blocks:
        if pages[-1] and y + block_height(block) > geometry.BODY_BOTTOM and block_height(block) <= CAPACITY:
            pages.append([])
            y = geometry.BODY_TOP
        for line in block:
            if pages[-1] and y + needed(line) > geometry.BODY_BOTTOM:
                pages.append([])
                y = geometry.BODY_TOP
            pages[-1].append(Placed(line, y))
            y += line.height
    return pages
