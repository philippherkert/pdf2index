import re
from dataclasses import dataclass

import pypdfium2 as pdfium
from pypdfium2 import raw

from pdf2index.index import Entry, Index, Location

MM_PER_PT = 25.4 / 72
TERM_LINE = re.compile(r"^(?P<term>.+?): \d+\(")
HEADING = re.compile(r"#|[^\W\d_]+(-[^\W\d_])?")


@dataclass(frozen=True)
class Char:
    text: str
    left: float
    right: float
    top: float
    bottom: float
    bold: bool


@dataclass(frozen=True)
class Line:
    chars: tuple[Char, ...]

    @property
    def text(self) -> str:
        return "".join(char.text for char in self.chars)

    @property
    def left(self) -> float:
        return min(char.left for char in self.chars)

    @property
    def right(self) -> float:
        return max(char.right for char in self.chars)

    @property
    def term(self) -> str | None:
        match = TERM_LINE.match(self.text)
        return match["term"] if match else None

    @property
    def is_letter_header(self) -> bool:
        return all(char.bold for char in self.chars) and HEADING.fullmatch(self.text) is not None


def is_bold(textpage, position: int) -> bool:
    return raw.FPDFText_GetFontWeight(textpage.raw, position) >= 700


def page_lines(page) -> list[Line]:
    textpage = page.get_textpage()
    height = page.get_height()
    lines, current = [], []
    for position in range(textpage.count_chars()):
        text = textpage.get_text_range(position, 1)
        if text in ("\r", "\n"):
            if current:
                lines.append(Line(tuple(current)))
            current = []
            continue
        left, bottom, right, top = textpage.get_charbox(position)
        box = (left * MM_PER_PT, right * MM_PER_PT, (height - top) * MM_PER_PT, (height - bottom) * MM_PER_PT)
        current.append(Char(text, *box, is_bold(textpage, position)))
    if current:
        lines.append(Line(tuple(current)))
    return lines


def open_pdf(data: bytes) -> pdfium.PdfDocument:
    return pdfium.PdfDocument(data)


def sample_index(letters: str = "abcdefghij", per_letter: int = 60) -> Index:
    entries = [Entry("0day", (Location("a", ("5",), ("5",)),))]
    for letter in letters:
        for number in range(per_letter):
            pages = tuple(str(7 * number + step) for step in range(40 if number % 5 == 4 else 1 + number % 4))
            bold = pages[:1] if number % 3 == 0 else ()
            entries.append(Entry(f"{letter}term {number:02d}", (Location("a", pages, bold), Location("b", ("9",)))))
    return Index(("a", "b"), tuple(entries))
