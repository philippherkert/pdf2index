import re

from wordfreq import zipf_frequency

HEX_FRAGMENT = re.compile(r"(?=.*\d)(?=.*[a-f])[0-9a-f]{4,31}")
NUMBER_WITH_UNIT = re.compile(r"\d+(?:z|s|ms|us|ns|m|h|d)")
BARE_NUMBER = re.compile(r"\d{3,6}")
FOOTNOTED = re.compile(r"([^\W\d_]{3,})(\d)")
PAIRS = ("()", "[]", "{}")
QUOTES = "'\"`"
MIN_BASE_ZIPF = 3.0


def is_hex_fragment(key: str) -> bool:
    return HEX_FRAGMENT.fullmatch(key) is not None


def is_number_with_unit(key: str) -> bool:
    return NUMBER_WITH_UNIT.fullmatch(key) is not None


def is_junk_word(key: str) -> bool:
    return is_hex_fragment(key) or is_number_with_unit(key)


def is_unbalanced(text: str) -> bool:
    if "|" in text or any(text.count(quote) % 2 for quote in QUOTES):
        return True
    return any(text.count(opening) != text.count(closing) for opening, closing in PAIRS)


def footnote_base(part: str, page_words: set[str]) -> str | None:
    match = FOOTNOTED.fullmatch(part)
    if match is None or zipf_frequency(part, "en") > 0:
        return None
    base = match[1]
    if base.lower() in page_words or zipf_frequency(base, "en") >= MIN_BASE_ZIPF:
        return base
    return None


def without_footnotes(parts: list[str]) -> list[str]:
    page_words = {part.lower() for part in parts}
    return [footnote_base(part, page_words) or part for part in parts]
