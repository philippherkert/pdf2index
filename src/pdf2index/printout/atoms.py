from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pdf2index.index import Entry, Location

Run = tuple[str, bool]


@dataclass(frozen=True)
class Atom:
    runs: tuple[Run, ...]
    glued: bool = False


def plain(text: str) -> Atom:
    return Atom(((text, False),))


def term_atoms(term: str) -> list[Atom]:
    atoms = [plain(word) for word in term.split(" ")]
    atoms[-1] = plain(f"{term.rsplit(' ', maxsplit=1)[-1]}:")
    return atoms


def page_atom(page: str, head: str, tail: str, bold: bool) -> Atom:
    runs = ((head, False), (page, bold), (tail, False))
    return Atom(tuple(run for run in runs if run[0]))


def location_atoms(location: "Location", number: int, is_last: bool) -> list[Atom]:
    last = len(location.pages) - 1
    atoms = [
        page_atom(page, f"{number}(" if position == 0 else "", ")" if position == last else ",", page in location.bold)
        for position, page in enumerate(location.pages)
    ]
    return atoms if is_last else [*atoms, plain("|")]


def entry_atoms(entry: "Entry", numbers: dict[str, int]) -> list[Atom]:
    atoms = term_atoms(entry.term)
    last = len(entry.locations) - 1
    for position, location in enumerate(entry.locations):
        atoms += location_atoms(location, numbers[location.book], position == last)
    return atoms


def legend_atoms(legend: dict[int, str]) -> list[Atom]:
    items = [f"{number} = {label}" for number, label in legend.items()]
    return [plain(item if position == len(items) - 1 else f"{item},") for position, item in enumerate(items)]
