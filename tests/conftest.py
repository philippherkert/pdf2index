from pathlib import Path

import pytest

from pdf2index import BookSource, Settings, build_index
from tests.parse import parse_index

PLAIN = Settings(page_offset=0, max_page_share=1.0, cache=False, drop_thin=False)


def sources(paths: list[Path], passwords: dict[Path, str] | None = None) -> list[BookSource]:
    return [BookSource(path, f"book-{n}", (passwords or {}).get(path)) for n, path in enumerate(paths, start=1)]


@pytest.fixture
def index_of():
    def run(paths: list[Path], settings: Settings = PLAIN, passwords=None) -> dict[str, dict[str, list[str]]]:
        index = build_index(sources(paths, passwords), settings=settings)
        return parse_index(index.to_text(), index.legend)

    return run
