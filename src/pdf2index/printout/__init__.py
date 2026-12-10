from contextlib import ExitStack
from typing import TYPE_CHECKING

from fpdf import FPDF

from pdf2index.printout.blocks import all_blocks
from pdf2index.printout.draw import draw_pages
from pdf2index.printout.fonts import install_fonts, width_measurer
from pdf2index.printout.paginate import paginate

if TYPE_CHECKING:
    from pdf2index.index import Index


def render_pdf(index: "Index") -> bytes:
    pdf = FPDF(unit="mm", format="A4")
    pdf.set_auto_page_break(False)
    pdf.set_creator("pdf2index")
    with ExitStack() as stack:
        install_fonts(pdf, stack)
        measure = width_measurer(pdf)
        draw_pages(pdf, paginate(all_blocks(index, measure)), measure)
        return bytes(pdf.output())
