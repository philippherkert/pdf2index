import re
import unicodedata

LINE_BREAK = re.compile(r"(\w+)(?:\x02\s*|-[ \t]*\r?\n\s*)(\w+)")
COMPOUND = re.compile(r"\w+(?:-\w+)+")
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


def normalize_page(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(TRANSLATION)


def compounds_in(pages: list[str]) -> set[str]:
    return {match.lower() for page in pages for match in COMPOUND.findall(page)}


def join_line_breaks(text: str, compounds: set[str]) -> str:
    def resolve(match: re.Match) -> str:
        hyphenated = f"{match[1]}-{match[2]}"
        return hyphenated if hyphenated.lower() in compounds else match[1] + match[2]

    return LINE_BREAK.sub(resolve, text)


def normalize_book(pages: list[str]) -> list[str]:
    normalized = [normalize_page(page) for page in pages]
    compounds = compounds_in(normalized)
    return [join_line_breaks(page, compounds) for page in normalized]
