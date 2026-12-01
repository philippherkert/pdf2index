from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pdf2index.index import Entry, Index, Location


def render_location(location: "Location", numbers: dict[str, int]) -> str:
    return f"{numbers[location.book]} ({', '.join(location.pages)})"


def render_entry(entry: "Entry", numbers: dict[str, int]) -> str:
    return f"{entry.term}: {', '.join(render_location(location, numbers) for location in entry.locations)}"


def render_text(index: "Index") -> str:
    numbers = {label: number for number, label in index.legend.items()}
    return "".join(f"{render_entry(entry, numbers)}\n" for entry in index.entries)
