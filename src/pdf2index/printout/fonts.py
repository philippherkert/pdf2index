from collections.abc import Callable
from contextlib import ExitStack
from functools import cache
from importlib import resources

from fpdf import FPDF

FAMILY = "DejaVuCondensed"
FILES = {"": "DejaVuSansCondensed.ttf", "B": "DejaVuSansCondensed-Bold.ttf"}


def install_fonts(pdf: FPDF, stack: ExitStack) -> None:
    directory = resources.files("pdf2index") / "fonts"
    for style, name in FILES.items():
        pdf.add_font(FAMILY, style, str(stack.enter_context(resources.as_file(directory / name))))


def select(pdf: FPDF, bold: bool, size: float) -> None:
    pdf.set_font(FAMILY, "B" if bold else "", size)


def width_measurer(pdf: FPDF) -> Callable[[str, bool, float], float]:
    @cache
    def measure(text: str, bold: bool, size: float) -> float:
        select(pdf, bold, size)
        return pdf.get_string_width(text)

    return measure
