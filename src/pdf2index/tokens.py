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
            r"[A-Z]{2,}/\d(?:\.\d)?",
            r"\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?(?::\d+)?",
            r"[0-9a-fA-F]{32,}",
            r"\d{3,6}",
            r"[\w-]*[A-Za-z][\w-]*(?:\.[\w-]{2,})*\.[A-Za-z][A-Za-z0-9]{1,4}",
            r"\S*\w[=@$%]\S*|[$%]\w\S*",
            r"(?=\S*\d)[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+",
        ]
    )
)
FILE_NAME = re.compile(r"[\w-]*[A-Za-z][\w-]*(?:\.[\w-]{2,})*\.[A-Za-z][A-Za-z0-9]{1,4}")
JSON_GLUE = re.compile(r'[{\[]"|":|",|"[}\]]')
JSON_PIECE = re.compile(r'[^{}\[\]",:]+')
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
    def technical_names(self) -> list[str]:
        if not self.technical:
            return []
        base = re.split(r"[/\\]", self.text)[-1]
        inside_path = base != self.text and PATH_START.match(self.text) is not None
        return [self.text, base] if inside_path and FILE_NAME.fullmatch(base) else [self.text]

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


def json_pieces(raw: str, offset: int) -> list[Chunk]:
    pieces = [to_chunk(piece[0], offset + piece.start()) for piece in JSON_PIECE.finditer(raw)]
    return [Chunk(piece.text, True, True, piece.start) for piece in pieces if piece.text]


def whitespace_run_chunks(raw: str, offset: int) -> list[Chunk]:
    chunk = to_chunk(raw, offset)
    if chunk.technical or JSON_GLUE.search(raw) is None:
        return [chunk]
    return json_pieces(raw, offset) or [chunk]


def chunks_of(text: str) -> list[Chunk]:
    return [
        chunk for match in WHITESPACE_RUN.finditer(text) for chunk in whitespace_run_chunks(match[0], match.start())
    ]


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
