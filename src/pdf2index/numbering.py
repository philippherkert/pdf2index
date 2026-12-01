from pdf2index.analysis import BookAnalysis
from pdf2index.settings import Settings


def offset_number(pdf_index: int, settings: Settings) -> str:
    return str(pdf_index + 1 - settings.page_offset)


def uses_labels(labels: list[str], settings: Settings) -> bool:
    if settings.page_numbers == "auto":
        return any(labels)
    return settings.page_numbers == "labels"


def page_number(analysis: BookAnalysis, pdf_index: int, settings: Settings) -> str | None:
    if pdf_index < settings.page_offset:
        return None
    if uses_labels(analysis.labels, settings):
        return analysis.labels[pdf_index] or None
    return offset_number(pdf_index, settings)


def page_numbers(analysis: BookAnalysis, settings: Settings) -> list[str | None]:
    return [page_number(analysis, pdf_index, settings) for pdf_index in range(len(analysis.pages))]
