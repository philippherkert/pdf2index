from dataclasses import dataclass
from pathlib import Path
from typing import Literal

PageNumbers = Literal["auto", "labels", "offset"]


@dataclass(frozen=True)
class Settings:
    max_zipf: float = 4.0
    max_phrase_zipf: float = 4.5
    max_page_share: float = 0.1
    share_floor_pages: int = 10
    page_numbers: PageNumbers = "auto"
    page_offset: int = 2
    min_phrase_pages: int = 2
    tag_phrases: bool = True
    cache: bool = True
    cache_dir: Path | None = None
