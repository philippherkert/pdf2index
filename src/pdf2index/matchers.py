from collections import Counter, defaultdict
from dataclasses import dataclass

from pdf2index.analysis import BookAnalysis
from pdf2index.tokens import chunks_of, page_parts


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
        self.counts: dict[int, Counter] = {}
        self.titles: dict[int, str] = {}
        for page in indexed:
            self.add_page(page, analysis.pages[page], analysis.technical_pages[page])
            self.titles[page] = f" {' '.join(page_parts(chunks_of(analysis.titles[page]), set())).lower()} "

    @classmethod
    def from_texts(cls, texts: dict[int, str]) -> "PageLookup":
        lookup = cls.__new__(cls)
        lookup.lower, lookup.exact, lookup.technical = defaultdict(set), defaultdict(set), defaultdict(set)
        lookup.texts, lookup.counts, lookup.titles = {}, {}, {}
        for page, text in texts.items():
            chunks = chunks_of(text)
            lookup.add_page(
                page, page_parts(chunks, set()), sorted({name for c in chunks for name in c.technical_names})
            )
            lookup.titles[page] = " "
        return lookup

    def add_page(self, page: int, parts: list[str], technical: list[str]) -> None:
        for part in parts:
            self.lower[part.lower()].add(page)
            self.exact[part].add(page)
        for text in technical:
            self.technical[text].add(page)
        self.texts[page] = f" {' '.join(parts).lower()} "
        self.counts[page] = Counter(part.lower() for part in parts)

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

    def occurrences(self, matcher: Matcher, page: int) -> int:
        match matcher:
            case Word(key):
                return self.counts[page][key]
            case Exact(text):
                return self.counts[page][text.lower()]
            case Technical(text):
                return int(page in self.technical.get(text, ()))
            case Phrase(keys):
                return self.texts[page].count(f" {' '.join(keys)} ")
            case AnyOf(matchers):
                return sum(self.occurrences(inner, page) for inner in matchers)

    def density(self, matcher: Matcher, page: int) -> float:
        return self.occurrences(matcher, page) / max(1, self.counts[page].total())

    def in_title(self, matcher: Matcher, page: int) -> bool:
        title = self.titles[page]
        match matcher:
            case Word(key):
                return f" {key} " in title
            case Exact(text):
                return f" {text.lower()} " in title
            case Technical(text):
                return text.lower() in title
            case Phrase(keys):
                return f" {' '.join(keys)} " in title
            case AnyOf(matchers):
                return any(self.in_title(inner, page) for inner in matchers)
