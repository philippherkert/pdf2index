import re
from dataclasses import dataclass

BREAK = "|"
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

    @property
    def technical(self) -> bool:
        return TECHNICAL.fullmatch(self.text) is not None

    @property
    def parts(self) -> list[str]:
        return PART.findall(self.text)


def to_chunk(raw: str) -> Chunk:
    text = raw.lstrip(LEADING).rstrip(TRAILING)
    if text.startswith("-") and not re.match(r"--?[A-Za-z]", text):
        text = text.lstrip("-")
    if not text:
        return Chunk("", True, True)
    return Chunk(text, len(text) < len(raw) and not raw.startswith(text), not raw.endswith(text))


def chunks_of(text: str) -> list[Chunk]:
    return [to_chunk(raw) for raw in text.split()]


def page_parts(chunks: list[Chunk]) -> list[str]:
    parts: list[str] = []
    for chunk in chunks:
        if chunk.broken_before:
            parts.append(BREAK)
        parts.extend(chunk.parts)
        if chunk.broken_after:
            parts.append(BREAK)
    return parts
