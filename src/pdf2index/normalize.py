import re
import unicodedata

LINE_BREAK = re.compile(r"(\w+)(?:\x02\s*|-[ \t]*\r?\n\s*)(\w+)")
COMPOUND = re.compile(r"\w+(?:-\w+)+")
NEGATION = re.compile(r"(?<=\w)n't\b", re.IGNORECASE)
CLITIC = re.compile(r"(?<=\w)'(?:s|re|ll|ve|d|m)\b", re.IGNORECASE)
O_BULLET = re.compile(r"^o(?=[A-Z][a-z])", re.MULTILINE)
TRANSLATION = str.maketrans(
    {
        "\N{SOFT HYPHEN}": "",
        "\N{HYPHEN}": "-",
        "\N{NON-BREAKING HYPHEN}": "-",
        "\N{FIGURE DASH}": "-",
        "\N{MINUS SIGN}": "-",
        "\N{EN DASH}": " ",
        "\N{EM DASH}": " ",
        "\r": "",
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
    }
)


def without_contractions(text: str) -> str:
    return CLITIC.sub("", NEGATION.sub(" not", text))


def normalize_page(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(TRANSLATION)
    return O_BULLET.sub("", without_contractions(text))


def compounds_in(pages: list[str]) -> set[str]:
    return {match.lower() for page in pages for match in COMPOUND.findall(page)}


def join_line_breaks(text: str, compounds: set[str]) -> str:
    def resolve(match: re.Match) -> str:
        hyphenated = f"{match[1]}-{match[2]}"
        return hyphenated if hyphenated.lower() in compounds else match[1] + match[2]

    return LINE_BREAK.sub(resolve, text)


def join_book_breaks(pages: list[str]) -> list[str]:
    compounds = compounds_in(pages)
    return [join_line_breaks(page, compounds) for page in pages]


def normalize_book(pages: list[str]) -> list[str]:
    return join_book_breaks([normalize_page(page) for page in pages])
