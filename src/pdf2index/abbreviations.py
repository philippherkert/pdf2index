import re

PARENTHESIS = re.compile(r"\(([^()]{1,100})\)")
SHORT_FORM = re.compile(r"(?=(?:[^A-Z]*[A-Z]){2})[A-Za-z][\w\-/&.]{1,9}")
CLAUSE_END = re.compile(r"[.;:!?()\[\]\"]")


def schwartz_hearst(short: str, text: str) -> str | None:
    short_index, text_index = len(short) - 1, len(text) - 1
    while short_index >= 0:
        char = short[short_index].lower()
        if not char.isalnum():
            short_index -= 1
            continue
        while text_index >= 0 and (
            text[text_index].lower() != char or (short_index == 0 and text_index > 0 and text[text_index - 1].isalnum())
        ):
            text_index -= 1
        if text_index < 0:
            return None
        text_index -= 1
        short_index -= 1
    return text[text.rfind(" ", 0, text_index + 1) + 1 :]


def window_before(short: str, before: str) -> str:
    clause = CLAUSE_END.split(before)[-1]
    words = clause.split()
    return " ".join(words[-min(len(short) + 5, 2 * len(short)) :])


def plausible(short: str, long: str | None) -> bool:
    return long is not None and len(long) > len(short) and short.lower() not in long.lower().split()


def long_form_before(short: str, before: str) -> str | None:
    long = schwartz_hearst(short, window_before(short, before))
    return long if plausible(short, long) else None


def long_form_inside(short: str, inside: str) -> str | None:
    inside = " ".join(inside.split())
    return inside if schwartz_hearst(short, inside) == inside and plausible(short, inside) else None


def last_word(text: str) -> str:
    words = text.split()
    return words[-1] if words else ""


def definition_at(text: str, match: re.Match) -> tuple[str, str] | None:
    inside = match[1].strip()
    before = text[: match.start()]
    if SHORT_FORM.fullmatch(inside):
        long = long_form_before(inside, before)
        return (inside, long) if long else None
    short = last_word(before)
    if SHORT_FORM.fullmatch(short) and len(inside.split()) > 1:
        long = long_form_inside(short, inside)
        return (short, long) if long else None
    return None


def definitions_in(text: str) -> list[tuple[str, str]]:
    found = (definition_at(text, match) for match in PARENTHESIS.finditer(text))
    return [definition for definition in found if definition]
