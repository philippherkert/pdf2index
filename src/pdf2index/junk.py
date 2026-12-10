import re

from wordfreq import zipf_frequency

HEX_FRAGMENT = re.compile(r"(?=.*\d)(?=.*[a-f])[0-9a-f]{4,31}")
NUMBER_WITH_UNIT = re.compile(r"\d+(?:z|s|ms|us|ns|m|h|d)")
BARE_NUMBER = re.compile(r"\d{3,6}")
FOOTNOTED = re.compile(r"([^\W\d_]{3,})(\d)")
PAIRS = ("()", "[]", "{}")
LONG_HEX = re.compile(r"(?:0x)?(?=[0-9a-fA-F]*\d)(?=[0-9a-fA-F]*[a-fA-F])[0-9a-fA-F]{16,}")
GUID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
ENCODED_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9+/=]{9,}")
SEGMENT = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")
MIN_ID_SEGMENTS = 5
MAX_ID_WORD_SHARE = 0.4
MIN_KNOWN_WORD = 4
KNOWN_WORD_ZIPF = 3.0
ESCAPE = re.compile(r"%(?:25)*[0-9A-Fa-f]{2}")
QUOTED_PRINTABLE = re.compile(r"=[0-9A-F]{2}")
QUOTES = "'\"`"
FOOTNOTE_ITEM = re.compile(r"(?:^|\s)(\d)\.\s+\S*[./]\S")


def is_hex_fragment(key: str) -> bool:
    return HEX_FRAGMENT.fullmatch(key) is not None


def is_number_with_unit(key: str) -> bool:
    return NUMBER_WITH_UNIT.fullmatch(key) is not None


def is_junk_word(key: str) -> bool:
    return is_hex_fragment(key) or is_number_with_unit(key)


def known_word_share(text: str) -> float:
    words = [
        segment
        for segment in SEGMENT.findall(text)
        if len(segment) >= MIN_KNOWN_WORD
        and segment.isalpha()
        and zipf_frequency(segment.lower(), "en") >= KNOWN_WORD_ZIPF
    ]
    return sum(map(len, words)) / len(text)


def is_encoded_id(text: str) -> bool:
    if ENCODED_ID.fullmatch(text) is None or len(SEGMENT.findall(text)) < MIN_ID_SEGMENTS:
        return False
    return known_word_share(text) < MAX_ID_WORD_SHARE


def is_hash_like(text: str) -> bool:
    if LONG_HEX.fullmatch(text) or GUID.fullmatch(text):
        return True
    return len(QUOTED_PRINTABLE.findall(text)) >= 2 or is_encoded_id(text)


def is_escaped_path(text: str) -> bool:
    return ESCAPE.search(text) is not None and re.search(r"[^\W\d_]{2,}", ESCAPE.sub("", text)) is not None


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
