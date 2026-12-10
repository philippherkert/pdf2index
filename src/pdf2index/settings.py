from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pdf2index.printout.tabs import DEFAULT_TABS

PageNumbers = Literal["auto", "labels", "offset"]


@dataclass(frozen=True)
class Settings:
    max_zipf: float = 4.0
    max_phrase_zipf: float = 4.5
    max_page_share: float = 0.1
    max_term_share: float = 0.25
    top_pages: int = 20
    common_zipf: float = 3.0
    min_short_pages: int = 5
    share_floor_pages: int = 10
    page_numbers: PageNumbers = "auto"
    page_offset: int = 2
    min_phrase_pages: int = 2
    min_common_word_pages: int = 2
    tag_phrases: bool = True
    cache: bool = True
    cache_dir: Path | None = None
    keybert: bool = False
    keybert_threads: int = 2
    drop_thin: bool = True
    ocr: bool = True
    flat_word_zipf: float = 3.5
    tabs: str = DEFAULT_TABS
