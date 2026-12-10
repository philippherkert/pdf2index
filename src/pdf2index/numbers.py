import re

from pdf2index.junk import BARE_NUMBER
from pdf2index.tokens import LEADING, TRAILING

CONTEXT_WORDS = frozenset(
    [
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
    ]
)


PORT_WORDS = frozenset(["port", "ports", "tcp", "udp"])
SMALL_NUMBER = re.compile(r"\d{1,2}")


def is_context(token: str) -> bool:
    return token.lower() in CONTEXT_WORDS


def context_before(tokens: list[str], position: int) -> list[str]:
    words: list[str] = []
    while position - len(words) > 0 and len(words) < 2 and is_context(tokens[position - len(words) - 1]):
        words.insert(0, tokens[position - len(words) - 1])
    return words


def line_tokens(line: str) -> list[str]:
    return [raw.strip(TRAILING + LEADING) for raw in line.split()]


def is_phrase_number(tokens: list[str], position: int) -> bool:
    if BARE_NUMBER.fullmatch(tokens[position]):
        return True
    after_port_word = position > 0 and tokens[position - 1].lower() in PORT_WORDS
    return after_port_word and SMALL_NUMBER.fullmatch(tokens[position]) is not None


def number_phrases(text: str) -> list[str]:
    phrases = []
    for line in text.splitlines():
        tokens = line_tokens(line)
        for position, token in enumerate(tokens):
            before = context_before(tokens, position) if is_phrase_number(tokens, position) else []
            phrases.extend(" ".join([*before[start:], token]) for start in range(len(before)))
    return phrases


PROSE_WORD = re.compile(r"[^\W\d_]{2,}")
SHORT_TOKEN = re.compile(r"[^\W\d_]\w")
FUNCTION_WORDS = frozenset(
    [
        "a",
        "the",
        "and",
        "of",
        "to",
        "is",
        "in",
        "for",
        "that",
        "with",
        "this",
        "are",
        "from",
        "on",
        "by",
        "as",
        "or",
        "an",
        "it",
        "can",
        "was",
        "will",
        "not",
        "which",
        "when",
        "if",
        "you",
        "we",
        "its",
        "their",
    ]
)
MIN_PROSE_WORDS = 3
MIN_PROSE_SHARE = 0.6


def is_prose(tokens: list[str]) -> bool:
    words = [token for token in tokens if PROSE_WORD.fullmatch(token)]
    has_function_word = any(token.lower() in FUNCTION_WORDS for token in tokens)
    return has_function_word and len(words) >= MIN_PROSE_WORDS and len(words) >= MIN_PROSE_SHARE * len(tokens)


def is_lookup_token(token: str) -> bool:
    return BARE_NUMBER.fullmatch(token) is not None or SHORT_TOKEN.fullmatch(token) is not None


def prose_tokens(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        tokens = line_tokens(line)
        if is_prose(tokens):
            found.extend(token.lower() for token in tokens if is_lookup_token(token))
    return found
