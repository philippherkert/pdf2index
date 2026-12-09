import re
from dataclasses import dataclass

from pdf2index.junk import without_footnotes

BREAK = "|"
WHITESPACE_RUN = re.compile(r"\S+")
PART = re.compile(r"\w+")
LEADING = "\"'([{<"
TRAILING = "\"')]}>,;:!?."
TECHNICAL = re.compile(
    "|".join(
        [
            r"--?[A-Za-z][\w-]*",
            r"(?:~|\.{1,2})?/[\w.\-/]*\w",
            r"[A-Za-z]:\\\S*",
            r"\\\\\S+",
            r"HK[A-Z_]+\\\S*",
            r"\w+://\S+",
            r"\d{1,5}/(?:tcp|udp|TCP|UDP)",
            r"(?:tcp|udp|TCP|UDP)/\d{1,5}",
            r"\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?(?::\d+)?",
            r"[0-9a-fA-F]{32,}",
            r"\d{3,6}",
            r"[\w-]*[A-Za-z][\w-]*(?:\.[\w-]{2,})*\.[A-Za-z][A-Za-z0-9]{1,4}",
            r"\S*\w[=@$%]\S*|[$%]\w\S*",
            r"(?=\S*\d)[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+",
        ]
    )
)
PERCENT_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")
NESTED_ESCAPE = re.compile(r"%(?:25)*[0-9A-Fa-f]{2}")
PATH_START = re.compile(r"(?:~|\.{1,2})?/|[A-Za-z]:\\|\\\\")
MAX_TOKEN_LENGTH = 40
MAX_ENCODED_LENGTH = 12
MAX_ENCODED_SHARE = 0.5


def encoded_share(text: str) -> float:
    return 3 * len(PERCENT_ESCAPE.findall(text)) / len(text)


def is_junk_token(text: str) -> bool:
    if len(text) > MAX_ENCODED_LENGTH and encoded_share(text) >= MAX_ENCODED_SHARE:
        return True
    return len(text) > MAX_TOKEN_LENGTH and PATH_START.match(text) is None


@dataclass(frozen=True)
class Chunk:
    text: str
    broken_before: bool
    broken_after: bool
    start: int = 0

    @property
    def technical(self) -> bool:
        return TECHNICAL.fullmatch(self.text) is not None

    @property
    def parts(self) -> list[str]:
        return PART.findall(self.text)

    @property
    def word_parts(self) -> list[str]:
        return PART.findall(NESTED_ESCAPE.sub(" ", self.text)) if self.technical else self.parts


def to_chunk(raw: str, offset: int = 0) -> Chunk:
    text = raw.lstrip(LEADING).rstrip(TRAILING)
    if text.startswith("-") and not re.match(r"--?[A-Za-z]", text):
        text = text.lstrip("-")
    if not text:
        return Chunk("", True, True, offset)
    broken_before = len(text) < len(raw) and not raw.startswith(text)
    return Chunk(text, broken_before, not raw.endswith(text), offset + raw.find(text))


def chunks_of(text: str) -> list[Chunk]:
    return [to_chunk(match[0], match.start()) for match in WHITESPACE_RUN.finditer(text)]


def chunk_parts(chunk: Chunk, notes: set[str]) -> list[str]:
    return chunk.word_parts if chunk.technical else without_footnotes(chunk.word_parts, notes)


def page_parts(chunks: list[Chunk], notes: set[str]) -> list[str]:
    parts: list[str] = []
    for chunk in chunks:
        if chunk.broken_before:
            parts.append(BREAK)
        parts.extend(chunk_parts(chunk, notes))
        if chunk.broken_after:
            parts.append(BREAK)
    return parts
