import re

LOCATION = r"\d+\([^)]*\)"
LINE = re.compile(rf"^(?P<term>.+?): (?P<books>{LOCATION}(?: \| {LOCATION})*)$")
BOOK = re.compile(r"(?P<book>\d+)\((?P<pages>[^)]*)\)")


def parse_index(text: str, legend: dict[int, str]) -> dict[str, dict[str, list[str]]]:
    entries = {}
    for line in text.splitlines():
        match = LINE.match(line)
        assert match, f"malformed index line: {line!r}"
        entries[match["term"]] = {
            legend[int(book["book"])]: book["pages"].split(", ") for book in BOOK.finditer(match["books"])
        }
    return entries
