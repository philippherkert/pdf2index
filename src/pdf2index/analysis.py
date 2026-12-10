import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

from pdf2index.abbreviations import definitions_in
from pdf2index.junk import footnote_numbers
from pdf2index.lines import block_shapes, page_shapes, repeated_shapes, shape_id, without_blocks
from pdf2index.normalize import join_book_breaks, normalize_page
from pdf2index.numbers import number_phrases, prose_tokens
from pdf2index.pdf import RawBook
from pdf2index.stopwords import STOPWORDS
from pdf2index.tagging import Boundaries, page_boundaries
from pdf2index.titles import page_titles
from pdf2index.tokens import PART, Chunk, chunk_parts, chunks_of, page_parts

MAX_PHRASE_WORDS = 4
POINTING_WORDS = frozenset(
    [
        "following",
        "next",
        "previous",
        "many",
        "several",
        "various",
        "different",
        "multiple",
        "certain",
        "entire",
        "given",
        "particular",
        "additional",
        "one",
        "two",
        "three",
        "four",
        "five",
        "useful",
        "easy",
    ]
)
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
    page_lines: list[list[str]]
    repeated_lines: list[str]
    texts: list[str]
    prose_tokens: dict[str, int]
    number_phrases: dict[str, int]
    titles: list[str]


def is_phrase_word(part: str) -> bool:
    lower = part.lower()
    return WORDLIKE.fullmatch(part) is not None and lower not in STOPWORDS and lower not in POINTING_WORDS


def is_compound(chunk: Chunk) -> bool:
    return not chunk.technical and COMPOUND.fullmatch(chunk.text) is not None


@dataclass(frozen=True)
class PhraseToken:
    text: str
    can_start: bool
    can_end: bool


def token_at(text: str, start: int, boundaries: Boundaries) -> PhraseToken:
    return PhraseToken(text, *boundaries.get(start, (True, True)))


def chunk_tokens(chunk: Chunk, boundaries: Boundaries) -> list[PhraseToken | None]:
    if chunk.technical:
        return [None]
    if is_compound(chunk):
        return [token_at(chunk.text, chunk.start, boundaries)]
    return [
        token_at(part[0], chunk.start + part.start(), boundaries) if is_phrase_word(part[0]) else None
        for part in PART.finditer(chunk.text)
    ]


def phrase_tokens(chunks: list[Chunk], boundaries: Boundaries) -> list[PhraseToken | None]:
    tokens: list[PhraseToken | None] = []
    for chunk in chunks:
        if chunk.broken_before:
            tokens.append(None)
        tokens.extend(chunk_tokens(chunk, boundaries))
        if chunk.broken_after:
            tokens.append(None)
    return tokens


def runs_of(tokens: list[PhraseToken | None]) -> list[list[PhraseToken]]:
    runs: list[list[PhraseToken]] = [[]]
    for token in tokens:
        if token is None:
            runs.append([])
        else:
            runs[-1].append(token)
    return [run for run in runs if len(run) > 1]


def is_ngram(tokens: list[PhraseToken]) -> bool:
    distinct = len({token.text.lower() for token in tokens}) == len(tokens)
    return distinct and tokens[0].can_start and tokens[-1].can_end


def ngrams(run: list[PhraseToken]) -> list[str]:
    grams = [
        run[start : start + size] for size in range(2, MAX_PHRASE_WORDS + 1) for start in range(len(run) - size + 1)
    ]
    return [" ".join(token.text for token in gram) for gram in grams if is_ngram(gram)]


def page_words(chunks: list[Chunk], notes: set[str]) -> list[str]:
    parts = [part for chunk in chunks for part in chunk_parts(chunk, notes)]
    return [part for part in parts if WORDLIKE.fullmatch(part)] + [chunk.text for chunk in chunks if is_compound(chunk)]


def line_ids(page: str) -> list[str]:
    return [shape_id(shape) for shape in page_shapes(page)]


def analyze_book(raw: RawBook, tag_phrases: bool) -> BookAnalysis:
    normalized = [normalize_page(page) for page in raw.pages]
    repeated = repeated_shapes(normalized)
    frequent = block_shapes(normalized)
    texts = join_book_breaks([without_blocks(page, repeated, frequent) for page in normalized])
    paged_chunks = [chunks_of(text) for text in texts]
    words, phrases, technical, definitions = Counter(), Counter(), Counter(), Counter()
    boundaries: Iterator[Boundaries] = page_boundaries(texts, tag_phrases)
    for text, chunks, page_bounds in zip(texts, paged_chunks, boundaries, strict=True):
        words.update(page_words(chunks, footnote_numbers(text)))
        phrases.update(gram for run in runs_of(phrase_tokens(chunks, page_bounds)) for gram in ngrams(run))
        technical.update(name for chunk in chunks for name in chunk.technical_names)
        definitions.update("\t".join(definition) for definition in definitions_in(text))
    return BookAnalysis(
        labels=raw.labels,
        pages=[page_parts(chunks, footnote_numbers(text)) for text, chunks in zip(texts, paged_chunks, strict=True)],
        technical_pages=[
            sorted({name for chunk in chunks for name in chunk.technical_names}) for chunks in paged_chunks
        ],
        words=dict(words),
        phrases=dict(phrases),
        technical=dict(technical),
        definitions=dict(definitions),
        page_lines=[line_ids(page) for page in normalized],
        repeated_lines=sorted(shape_id(shape) for shape in repeated),
        texts=texts,
        prose_tokens=dict(Counter(token for text in texts for token in prose_tokens(text))),
        number_phrases=dict(Counter(phrase for text in texts for phrase in number_phrases(text))),
        titles=page_titles(raw.sized_lines, repeated) or [""] * len(texts),
    )
