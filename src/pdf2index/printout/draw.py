from fpdf import FPDF

from pdf2index.printout import geometry
from pdf2index.printout.blocks import Line
from pdf2index.printout.fonts import select
from pdf2index.printout.paginate import Placed
from pdf2index.printout.wrap import Measure


def draw_line(pdf: FPDF, line: Line, left: float, y: float, measure: Measure) -> None:
    x = left + line.indent
    for text, bold in line.runs:
        select(pdf, bold, geometry.BODY_PT)
        pdf.text(x, y + geometry.BODY_ASCENT, text)
        x += measure(text, bold, geometry.BODY_PT)


def draw_page(pdf: FPDF, placed: list[Placed], number: int, measure: Measure) -> None:
    pdf.add_page()
    for item in placed:
        draw_line(pdf, item.line, geometry.left_margin(number), item.y, measure)


def draw_pages(pdf: FPDF, pages: list[list[Placed]], measure: Measure) -> None:
    for number, placed in enumerate(pages, start=1):
        draw_page(pdf, placed, number, measure)
