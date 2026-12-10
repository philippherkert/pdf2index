import gzip
import importlib.util
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path

from pdf2index.cache import cache_path, sha256_of
from pdf2index.progress import Tracker
from pdf2index.settings import Settings
from pdf2index.tokens import PART

MODEL = "paraphrase-mpnet-base-v2"
UNIGRAMS = 15
BIGRAMS = 5
KEYWORD_VERSION = "2.5.0"

Extractor = Callable[[str], list[str]]
PageKeywords = dict[int, list[str]]


class MissingExtraError(RuntimeError):
    pass


def keybert_installed() -> bool:
    return importlib.util.find_spec("keybert") is not None


def load_extractor(settings: Settings) -> Extractor:
    if not keybert_installed():
        raise MissingExtraError("the KeyBERT mode needs the optional extra: pip install 'pdf2index[keybert]'")
    import torch  # noqa: PLC0415
    from keybert import KeyBERT  # noqa: PLC0415

    torch.set_num_threads(settings.keybert_threads)
    return partial(page_keywords, KeyBERT(model=MODEL))


def top_keywords(model, text: str, words: int, count: int, document) -> list[str]:
    try:
        found = model.extract_keywords(
            text, stop_words="english", top_n=count, keyphrase_ngram_range=(words, words), doc_embeddings=document
        )
    except ValueError:
        return []
    return [keyword for keyword, _ in found]


def page_keywords(model, text: str) -> list[str]:
    if PART.search(text) is None:
        return []
    document = model.model.embed([text])
    return top_keywords(model, text, 1, UNIGRAMS, document) + top_keywords(model, text, 2, BIGRAMS, document)


def keyword_file(settings: Settings, path: Path) -> Path | None:
    return cache_path(settings, sha256_of(path), "keybert", KEYWORD_VERSION) if settings.cache else None


def load_keywords(file: Path | None) -> PageKeywords:
    if file is None or not file.exists():
        return {}
    try:
        with gzip.open(file, "rt", encoding="utf-8") as stream:
            return {int(page): keywords for page, keywords in json.load(stream).items()}
    except (OSError, ValueError):
        return {}


def store_keywords(file: Path | None, keywords: PageKeywords) -> None:
    if file is None:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = file.with_suffix(".partial")
    with gzip.open(partial_file, "wt", encoding="utf-8") as stream:
        json.dump(keywords, stream)
    partial_file.replace(file)


class LazyExtractor:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.extractor: Extractor | None = None

    def __call__(self, text: str) -> list[str]:
        if self.extractor is None:
            self.extractor = load_extractor(self.settings)
        return self.extractor(text)


def book_keywords(texts: list[str], pages: list[int], file: Path | None, extract: Extractor, tracker: Tracker):
    known = load_keywords(file)
    missing = [page for page in pages if page not in known]
    for page in pages:
        if page in missing:
            known[page] = extract(texts[page])
        tracker.advance()
    if missing:
        store_keywords(file, known)
    return {page: known[page] for page in pages}


def all_keywords(paths: list[Path], texts: list[list[str]], pages: list[list[int]], settings: Settings, tracker):
    extract = LazyExtractor(settings)
    tracker.start("keywords", sum(len(book) for book in pages))
    found = [
        book_keywords(book_texts, book_pages, keyword_file(settings, path), extract, tracker)
        for path, book_texts, book_pages in zip(paths, texts, pages, strict=True)
    ]
    tracker.finish()
    return found
