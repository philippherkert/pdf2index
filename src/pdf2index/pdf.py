from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

SizedLine = tuple[str, float]


class PdfPasswordError(ValueError):
    pass


@dataclass(frozen=True)
class RawBook:
    pages: list[str]
    labels: list[str]
    sized_lines: list[list[SizedLine]] | None = None


def open_pdf(path: Path, password: str | None) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(path, password=password or None)
    except pdfium.PdfiumError as error:
        if "password" in str(error).lower():
            raise PdfPasswordError(f"{path.name}: wrong or missing password") from error
        raise


def page_text(page: pdfium.PdfPage) -> str:
    textpage = page.get_textpage()
    try:
        return textpage.get_text_bounded()
    finally:
        textpage.close()


def char_height(textpage: pdfium.PdfTextPage, index: int, box: pdfium_c.FS_RECTF) -> float | None:
    if not pdfium_c.FPDFText_GetLooseCharBox(textpage, index, box):
        return None
    return round(box.top - box.bottom, 1)


def closed_line(chars: list[str], heights: list[float]) -> SizedLine | None:
    text = "".join(chars).strip()
    return (text, sorted(heights)[len(heights) // 2]) if text and heights else None


def sized_lines(page: pdfium.PdfPage) -> list[SizedLine]:
    textpage = page.get_textpage()
    try:
        box = pdfium_c.FS_RECTF()
        lines: list[SizedLine | None] = []
        chars: list[str] = []
        heights: list[float] = []
        for index in range(pdfium_c.FPDFText_CountChars(textpage)):
            char = chr(pdfium_c.FPDFText_GetUnicode(textpage, index))
            if char in "\r\n":
                lines.append(closed_line(chars, heights))
                chars, heights = [], []
                continue
            chars.append(char)
            height = None if char.isspace() else char_height(textpage, index, box)
            if height:
                heights.append(height)
        lines.append(closed_line(chars, heights))
        return [line for line in lines if line]
    finally:
        textpage.close()


def count_pages(path: Path, password: str | None) -> int:
    pdf = open_pdf(path, password)
    try:
        return len(pdf)
    finally:
        pdf.close()


def read_book(path: Path, password: str | None, on_page: Callable[[], None], first_page: int = 0) -> RawBook:
    pdf = open_pdf(path, password)
    try:
        pages, lines = [], []
        for number in range(len(pdf)):
            if number >= first_page:
                page = pdf[number]
                pages.append(page_text(page))
                lines.append(sized_lines(page))
            else:
                pages.append("")
                lines.append([])
            on_page()
        labels = [pdf.get_page_label(number) if number >= first_page else "" for number in range(len(pdf))]
        return RawBook(pages, labels, lines)
    finally:
        pdf.close()
