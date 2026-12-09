import re
from collections import Counter

from pdf2index.junk import BARE_NUMBER
from pdf2index.tokens import LEADING, TRAILING

CONTEXT_WORDS = frozenset(
    (
        "port",
        "ports",
        "event",
        "events",
        "id",
        "ids",
        "eventid",
        "code",
        "codes",
        "status",
        "error",
        "errors",
        "rfc",
        "cve",
        "tcp",
        "udp",
        "version",
        "bit",
        "bits",
        "byte",
        "bytes",
    )
)


def is_context(part: str) -> bool:
    return part.lower() in CONTEXT_WORDS


def context_before(parts: list[str], position: int) -> list[str]:
    words: list[str] = []
    while position - len(words) > 0 and len(words) < 2 and is_context(parts[position - len(words) - 1]):
        words.insert(0, parts[position - len(words) - 1])
    return words


def phrases_around(parts: list[str], position: int) -> list[str]:
    number = parts[position]
    phrases = []
    before = context_before(parts, position)
    if before:
        phrases.append(" ".join([*before, number]))
    if position + 1 < len(parts) and is_context(parts[position + 1]):
        phrases.append(f"{number} {parts[position + 1]}")
    return phrases


def number_phrases(pages: list[list[str]]) -> dict[str, int]:
    found: Counter = Counter()
    for parts in pages:
        for position, part in enumerate(parts):
            if BARE_NUMBER.fullmatch(part):
                found.update(phrases_around(parts, position))
    return dict(found)


PROSE_WORD = re.compile(r"[^\W\d_]{2,}")
MIN_PROSE_WORDS = 3
MIN_PROSE_SHARE = 0.6


def is_prose(tokens: list[str]) -> bool:
    words = sum(1 for token in tokens if PROSE_WORD.fullmatch(token.strip(TRAILING + LEADING)))
    return words >= MIN_PROSE_WORDS and words >= MIN_PROSE_SHARE * len(tokens)


def prose_numbers(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        tokens = line.split()
        if is_prose(tokens):
            found.extend(
                token for token in (raw.strip(TRAILING + LEADING) for raw in tokens) if BARE_NUMBER.fullmatch(token)
            )
    return found
