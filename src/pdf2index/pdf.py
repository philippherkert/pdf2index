from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium


class PdfPasswordError(ValueError):
    pass


@dataclass(frozen=True)
class RawBook:
    pages: list[str]
    labels: list[str]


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


def count_pages(path: Path, password: str | None) -> int:
    pdf = open_pdf(path, password)
    try:
        return len(pdf)
    finally:
        pdf.close()


def read_book(path: Path, password: str | None, on_page: Callable[[], None]) -> RawBook:
    pdf = open_pdf(path, password)
    try:
        pages = []
        for page in pdf:
            pages.append(page_text(page))
            on_page()
        return RawBook(pages, [pdf.get_page_label(number) for number in range(len(pdf))])
    finally:
        pdf.close()
