from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pdf2index.index import Entry, Index, Location


def render_location(location: "Location") -> str:
    return f"{location.book}({', '.join(location.pages)})"


def render_entry(entry: "Entry") -> str:
    return f"{entry.term}: {' | '.join(render_location(location) for location in entry.locations)}"


def render_text(index: "Index") -> str:
    return "".join(f"{render_entry(entry)}\n" for entry in index.entries)
