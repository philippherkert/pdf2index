from fpdf import FPDF

from pdf2index.printout import geometry
from pdf2index.printout.blocks import Line
from pdf2index.printout.fonts import select
from pdf2index.printout.paginate import Placed
from pdf2index.printout.wrap import Measure

DASH = " — "
ELLIPSIS = "…"


def ellipsize(text: str, limit: float, measure: Measure) -> str:
    if measure(text, False, geometry.SMALL_PT) <= limit:
        return text
    while text and measure(text + ELLIPSIS, False, geometry.SMALL_PT) > limit:
        text = text[:-1]
    return text + ELLIPSIS


def header_text(first: str, last: str, measure: Measure) -> str:
    whole = f"{first}{DASH}{last}"
    if measure(whole, False, geometry.SMALL_PT) <= geometry.TEXT_WIDTH:
        return whole
    half = (geometry.TEXT_WIDTH - measure(DASH, False, geometry.SMALL_PT)) / 2
    return f"{ellipsize(first, half, measure)}{DASH}{ellipsize(last, half, measure)}"


def draw_line(pdf: FPDF, line: Line, left: float, y: float, measure: Measure) -> None:
    x = left + line.indent
    for text, bold in line.runs:
        select(pdf, bold, line.size)
        pdf.text(x, y + line.ascent, text)
        x += measure(text, bold, line.size)


def draw_aligned(pdf: FPDF, text: str, page_number: int, baseline: float, measure: Measure) -> None:
    left = geometry.left_margin(page_number)
    width = measure(text, False, geometry.SMALL_PT)
    x = left + geometry.TEXT_WIDTH - width if geometry.outer_edge_is_right(page_number) else left
    select(pdf, False, geometry.SMALL_PT)
    pdf.text(x, baseline, text)


def page_terms(placed: list[Placed], carried: str | None) -> tuple[str, str] | None:
    terms = [item.line.term for item in placed if item.line.term]
    if terms:
        return terms[0], terms[-1]
    return (carried, carried) if carried else None


def draw_page(pdf: FPDF, placed: list[Placed], number: int, carried: str | None, measure: Measure) -> None:
    pdf.add_page()
    span = page_terms(placed, carried)
    if span:
        draw_aligned(pdf, header_text(*span, measure), number, geometry.HEADER_BASELINE, measure)
    for item in placed:
        draw_line(pdf, item.line, geometry.left_margin(number), item.y, measure)
    draw_aligned(pdf, str(number), number, geometry.FOOTER_BASELINE, measure)


def draw_pages(pdf: FPDF, pages: list[list[Placed]], measure: Measure) -> None:
    carried = None
    for number, placed in enumerate(pages, start=1):
        draw_page(pdf, placed, number, carried, measure)
        carried = page_terms(placed, carried)[1] if page_terms(placed, carried) else carried
