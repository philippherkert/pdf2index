from dataclasses import dataclass
from typing import TYPE_CHECKING

from pdf2index.printout import geometry
from pdf2index.printout.atoms import Run, entry_atoms
from pdf2index.printout.tabs import NON_LETTERS, Tab, section_of
from pdf2index.printout.wrap import Measure, wrap_atoms

if TYPE_CHECKING:
    from pdf2index.index import Entry, Index


@dataclass(frozen=True)
class Line:
    runs: tuple[Run, ...]
    indent: float = 0.0
    height: float = geometry.LINE_HEIGHT
    term: str | None = None


Block = list[Line]
Section = list[Block]


def grouped_by_section(entries: "tuple[Entry, ...]", tabs: tuple[Tab, ...]) -> list[list["Entry"]]:
    sections: dict[str, list[Entry]] = {label: [] for label in (NON_LETTERS, *(tab.label for tab in tabs))}
    for entry in entries:
        sections[section_of(entry.term, tabs)].append(entry)
    return [members for members in sections.values() if members]


def wrapped_lines(runs_per_line, term: str | None = None) -> list[Line]:
    return [
        Line(runs, indent=0.0 if position == 0 else geometry.HANGING_INDENT, term=term if position == 0 else None)
        for position, runs in enumerate(runs_per_line)
    ]


def entry_block(entry: "Entry", numbers: dict[str, int], measure: Measure) -> Block:
    runs = wrap_atoms(
        entry_atoms(entry, numbers),
        geometry.TEXT_WIDTH,
        geometry.TEXT_WIDTH - geometry.HANGING_INDENT,
        measure,
        geometry.BODY_PT,
    )
    return wrapped_lines(runs, entry.term)


def section_blocks(entries: list["Entry"], numbers: dict[str, int], measure: Measure) -> Section:
    return [entry_block(entry, numbers, measure) for entry in entries]


def all_sections(index: "Index", tabs: tuple[Tab, ...], measure: Measure) -> list[Section]:
    numbers = {label: number for number, label in index.legend.items()}
    return [section_blocks(entries, numbers, measure) for entries in grouped_by_section(index.entries, tabs)]
