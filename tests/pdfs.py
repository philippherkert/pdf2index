from importlib.resources import files
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont


def make_pdf(path: Path, pages: list[str], password: str | None = None, roman_labels: bool = False) -> Path:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    if password:
        pdf.set_encryption(owner_password=password, user_password=password)
    for number, text in enumerate(pages):
        pdf.add_page()
        if roman_labels and number == 0:
            pdf.set_page_label(label_style="r")
        pdf.multi_cell(0, 6, text)
    pdf.output(str(path))
    return path


def filler(n: int) -> list[str]:
    return [f"This page talks about the weather and the garden number {i}." for i in range(n)]


def make_titled_pdf(path: Path, pages: list[tuple[str, str]]) -> Path:
    pdf = FPDF()
    for title, body in pages:
        pdf.add_page()
        if title:
            pdf.set_font("Helvetica", size=22)
            pdf.multi_cell(0, 12, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(0, 6, body)
    pdf.output(str(path))
    return path


def text_image(text: str):
    font = ImageFont.truetype(str(files("pdf2index") / "fonts" / "DejaVuSansCondensed.ttf"), 64)
    image = Image.new("L", (1600, 300), 255)
    ImageDraw.Draw(image).text((40, 100), text, font=font, fill=0)
    return image


def make_scanned_pdf(path: Path, pages: list[str | tuple[str]]) -> Path:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=11)
    for page in pages:
        pdf.add_page()
        if isinstance(page, tuple):
            pdf.image(text_image(page[0]), x=10, y=20, w=190)
        else:
            pdf.multi_cell(0, 6, page)
    pdf.output(str(path))
    return path
