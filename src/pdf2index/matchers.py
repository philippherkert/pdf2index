from collections import defaultdict
from dataclasses import dataclass

from pdf2index.analysis import BookAnalysis


@dataclass(frozen=True)
class Word:
    key: str


@dataclass(frozen=True)
class Exact:
    text: str


@dataclass(frozen=True)
class Phrase:
    keys: tuple[str, ...]


@dataclass(frozen=True)
class Technical:
    text: str


@dataclass(frozen=True)
class AnyOf:
    matchers: tuple["Matcher", ...]


Matcher = Word | Exact | Phrase | Technical | AnyOf


class PageLookup:
    def __init__(self, analysis: BookAnalysis, indexed: list[int]):
        self.lower: dict[str, set[int]] = defaultdict(set)
        self.exact: dict[str, set[int]] = defaultdict(set)
        self.technical: dict[str, set[int]] = defaultdict(set)
        self.texts: dict[int, str] = {}
        for page in indexed:
            self.add_page(page, analysis.pages[page], analysis.technical_pages[page])

    def add_page(self, page: int, parts: list[str], technical: list[str]) -> None:
        for part in parts:
            self.lower[part.lower()].add(page)
            self.exact[part].add(page)
        for text in technical:
            self.technical[text].add(page)
        self.texts[page] = f" {' '.join(parts).lower()} "

    def phrase_pages(self, keys: tuple[str, ...]) -> set[int]:
        candidates = set.intersection(*(self.lower.get(key, set()) for key in keys))
        needle = f" {' '.join(keys)} "
        return {page for page in candidates if needle in self.texts[page]}

    def pages(self, matcher: Matcher) -> set[int]:
        match matcher:
            case Word(key):
                return set(self.lower.get(key, ()))
            case Exact(text):
                return set(self.exact.get(text, ()))
            case Technical(text):
                return set(self.technical.get(text, ()))
            case Phrase(keys):
                return self.phrase_pages(keys)
            case AnyOf(matchers):
                return set().union(*(self.pages(inner) for inner in matchers))
