import re
from collections import Counter
from dataclasses import dataclass

from pdf2index.abbreviations import definitions_in
from pdf2index.normalize import normalize_book
from pdf2index.pdf import RawBook
from pdf2index.stopwords import STOPWORDS
from pdf2index.tokens import Chunk, chunks_of, page_parts

MAX_PHRASE_WORDS = 4
WORDLIKE = re.compile(r"(?=.*[^\W\d_])\w{2,}")
COMPOUND = re.compile(r"(?=.*[^\W\d_])\w+(?:-\w+)+")


@dataclass
class BookAnalysis:
    labels: list[str]
    pages: list[list[str]]
    technical_pages: list[list[str]]
    words: dict[str, int]
    phrases: dict[str, int]
    technical: dict[str, int]
    definitions: dict[str, int]


def is_phrase_word(part: str) -> bool:
    return WORDLIKE.fullmatch(part) is not None and part.lower() not in STOPWORDS


def is_compound(chunk: Chunk) -> bool:
    return not chunk.technical and COMPOUND.fullmatch(chunk.text) is not None


def chunk_tokens(chunk: Chunk) -> list[str | None]:
    if chunk.technical:
        return [None]
    if is_compound(chunk):
        return [chunk.text]
    return [part if is_phrase_word(part) else None for part in chunk.parts]


def phrase_tokens(chunks: list[Chunk]) -> list[str | None]:
    tokens: list[str | None] = []
    for chunk in chunks:
        if chunk.broken_before:
            tokens.append(None)
        tokens.extend(chunk_tokens(chunk))
        if chunk.broken_after:
            tokens.append(None)
    return tokens


def runs_of(tokens: list[str | None]) -> list[list[str]]:
    runs: list[list[str]] = [[]]
    for token in tokens:
        if token is None:
            runs.append([])
        else:
            runs[-1].append(token)
    return [run for run in runs if len(run) > 1]


def ngrams(run: list[str]) -> list[str]:
    return [
        " ".join(run[start : start + size])
        for size in range(2, MAX_PHRASE_WORDS + 1)
        for start in range(len(run) - size + 1)
    ]


def page_words(chunks: list[Chunk]) -> list[str]:
    parts = [part for chunk in chunks if not chunk.technical for part in chunk.parts if WORDLIKE.fullmatch(part)]
    return parts + [chunk.text for chunk in chunks if is_compound(chunk)]


def analyze_book(raw: RawBook) -> BookAnalysis:
    texts = normalize_book(raw.pages)
    paged_chunks = [chunks_of(text) for text in texts]
    words, phrases, technical, definitions = Counter(), Counter(), Counter(), Counter()
    for text, chunks in zip(texts, paged_chunks, strict=True):
        words.update(page_words(chunks))
        phrases.update(gram for run in runs_of(phrase_tokens(chunks)) for gram in ngrams(run))
        technical.update(chunk.text for chunk in chunks if chunk.technical)
        definitions.update("\t".join(definition) for definition in definitions_in(text))
    return BookAnalysis(
        labels=raw.labels,
        pages=[page_parts(chunks) for chunks in paged_chunks],
        technical_pages=[sorted({chunk.text for chunk in chunks if chunk.technical}) for chunks in paged_chunks],
        words=dict(words),
        phrases=dict(phrases),
        technical=dict(technical),
        definitions=dict(definitions),
    )
