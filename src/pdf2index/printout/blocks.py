from dataclasses import dataclass
from typing import TYPE_CHECKING

from pdf2index.printout import geometry
from pdf2index.printout.atoms import Run, entry_atoms, legend_atoms
from pdf2index.printout.tabs import NON_LETTERS, Tab, section_of
from pdf2index.printout.wrap import Measure, wrap_atoms

if TYPE_CHECKING:
    from pdf2index.index import Entry, Index


@dataclass(frozen=True)
class Line:
    runs: tuple[Run, ...]
    indent: float = 0.0
    height: float = geometry.LINE_HEIGHT
    size: float = geometry.BODY_PT
    ascent: float = geometry.BODY_ASCENT
    term: str | None = None


Block = list[Line]
Section = list[Block]


def grouped_by_section(entries: "tuple[Entry, ...]", tabs: tuple[Tab, ...]) -> dict[str, list["Entry"]]:
    sections: dict[str, list[Entry]] = {label: [] for label in (NON_LETTERS, *(tab.label for tab in tabs))}
    for entry in entries:
        sections[section_of(entry.term, tabs)].append(entry)
    return {label: members for label, members in sections.items() if members}


def heading_line(key: str) -> Line:
    return Line(
        ((key, True),),
        height=geometry.LETTER_HEIGHT,
        size=geometry.LETTER_PT,
        ascent=geometry.LETTER_ASCENT,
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


def entry_block(entry: "Entry", numbers: dict[str, int], measure: Measure) -> Block:
    runs = wrap_atoms(
        entry_atoms(entry, numbers),
        geometry.TEXT_WIDTH,
        geometry.TEXT_WIDTH - geometry.HANGING_INDENT,
        measure,
        geometry.BODY_PT,
    )
    return wrapped_lines(runs, entry.term)


def section_blocks(key: str, entries: list["Entry"], numbers: dict[str, int], measure: Measure) -> Section:
    blocks = [entry_block(entry, numbers, measure) for entry in entries]
    blocks[0].insert(0, heading_line(key))
    return blocks


def all_sections(index: "Index", tabs: tuple[Tab, ...], measure: Measure) -> list[Section]:
    numbers = {label: number for number, label in index.legend.items()}
    sections = [
        section_blocks(label, entries, numbers, measure)
        for label, entries in grouped_by_section(index.entries, tabs).items()
    ]
    if not index.books:
        return sections
    first, *rest = sections or [[]]
    return [[legend_block(index, measure), *first], *rest]
