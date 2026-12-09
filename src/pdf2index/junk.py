import re

from wordfreq import zipf_frequency

HEX_FRAGMENT = re.compile(r"(?=.*\d)(?=.*[a-f])[0-9a-f]{4,31}")
NUMBER_WITH_UNIT = re.compile(r"\d+(?:z|s|ms|us|ns|m|h|d)")
BARE_NUMBER = re.compile(r"\d{3,6}")
FOOTNOTED = re.compile(r"([^\W\d_]{3,})(\d)")
PAIRS = ("()", "[]", "{}")
QUOTES = "'\"`"
FOOTNOTE_ITEM = re.compile(r"(?:^|\s)(\d)\.\s+\S*[./]\S")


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


def footnote_numbers(text: str) -> set[str]:
    return set(FOOTNOTE_ITEM.findall(text))


def footnote_base(part: str, notes: set[str]) -> str | None:
    match = FOOTNOTED.fullmatch(part)
    if match is None or match[2] not in notes or zipf_frequency(part, "en") > 0:
        return None
    return match[1]


def without_footnotes(parts: list[str], notes: set[str]) -> list[str]:
    if not notes:
        return parts
    return [footnote_base(part, notes) or part for part in parts]
