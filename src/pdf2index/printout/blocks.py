from dataclasses import dataclass
from typing import TYPE_CHECKING

from pdf2index.printout import geometry
from pdf2index.printout.atoms import Run, entry_atoms, legend_atoms
from pdf2index.printout.wrap import Measure, wrap_atoms

if TYPE_CHECKING:
    from pdf2index.index import Index


@dataclass(frozen=True)
class Line:
    runs: tuple[Run, ...]
    indent: float = 0.0
    height: float = geometry.LINE_HEIGHT
    size: float = geometry.BODY_PT
    ascent: float = geometry.BODY_ASCENT
    term: str | None = None
    heading: bool = False


def letter_key(term: str) -> str:
    first = term[:1]
    return first.upper()[:1] if first.isalpha() else "#"


def heading_line(key: str) -> Line:
    return Line(
        ((key, True),),
        height=geometry.LETTER_HEIGHT,
        size=geometry.LETTER_PT,
        ascent=geometry.LETTER_ASCENT,
        heading=True,
    )


def wrapped_lines(runs_per_line, term: str | None = None) -> list[Line]:
    return [
        Line(runs, indent=0.0 if position == 0 else geometry.HANGING_INDENT, term=term if position == 0 else None)
        for position, runs in enumerate(runs_per_line)
    ]


def legend_block(index: "Index", measure: Measure) -> list[Line]:
    runs = wrap_atoms(
        legend_atoms(index.legend),
        geometry.TEXT_WIDTH,
        geometry.TEXT_WIDTH - geometry.HANGING_INDENT,
        measure,
        geometry.BODY_PT,
    )
    lines = wrapped_lines(runs)
    last = lines[-1]
    lines[-1] = Line(last.runs, last.indent, last.height + geometry.LEGEND_GAP)
    return lines


def entry_blocks(index: "Index", measure: Measure) -> list[list[Line]]:
    numbers = {label: number for number, label in index.legend.items()}
    blocks, key = [], None
    for entry in index.entries:
        runs = wrap_atoms(
            entry_atoms(entry, numbers),
            geometry.TEXT_WIDTH,
            geometry.TEXT_WIDTH - geometry.HANGING_INDENT,
            measure,
            geometry.BODY_PT,
        )
        lines = wrapped_lines(runs, entry.term)
        if letter_key(entry.term) != key:
            key = letter_key(entry.term)
            lines.insert(0, heading_line(key))
        blocks.append(lines)
    return blocks


def all_blocks(index: "Index", measure: Measure) -> list[list[Line]]:
    blocks = entry_blocks(index, measure)
    return [legend_block(index, measure), *blocks] if index.books else blocks
