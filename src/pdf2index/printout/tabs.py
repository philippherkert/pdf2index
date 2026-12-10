import re
import string
import unicodedata
from dataclasses import dataclass

DEFAULT_TABS = ",".join([*"ABCDEFGHIJKLMNOPQRS", "Sch", "St", *"TUVWXYZ"])
NON_LETTERS = "#"
LETTER_RANGE = re.compile(r"(?P<first>[A-Z])(?:-(?P<last>[A-Z]))?")
PREFIX = re.compile(r"[A-Z][a-z]+")


@dataclass(frozen=True)
class Tab:
    label: str
    letters: frozenset[str] = frozenset()
    prefix: str | None = None


def letter_tab(label: str) -> Tab | None:
    match = LETTER_RANGE.fullmatch(label)
    if match is None:
        return None
    first, last = match["first"], match["last"] or match["first"]
    if first > last:
        raise ValueError(f"tab {label!r}: the range runs backwards")
    return Tab(label, frozenset(string.ascii_uppercase[ord(first) - ord("A") : ord(last) - ord("A") + 1]))


def parsed_tab(label: str) -> Tab:
    tab = letter_tab(label)
    if tab is not None:
        return tab
    if PREFIX.fullmatch(label):
        return Tab(label, prefix=label.casefold())
    raise ValueError(f"tab {label!r}: use a letter (A), a letter range (X-Z) or a prefix (Sch)")


def check_coverage(tabs: tuple[Tab, ...]) -> None:
    covered = [letter for tab in tabs for letter in tab.letters]
    doubled = sorted({letter for letter in covered if covered.count(letter) > 1})
    missing = sorted(set(string.ascii_uppercase) - set(covered))
    prefixes = [tab.prefix for tab in tabs if tab.prefix]
    if doubled or missing:
        raise ValueError(f"tabs must cover A-Z once each: missing {missing or 'none'}, doubled {doubled or 'none'}")
    if len(prefixes) != len(set(prefixes)):
        raise ValueError("a prefix tab appears twice")


def parse_tabs(spec: str) -> tuple[Tab, ...]:
    tabs = tuple(parsed_tab(label.strip()) for label in spec.split(","))
    check_coverage(tabs)
    return tabs


def base_letter(char: str) -> str:
    return unicodedata.normalize("NFD", char)[:1].upper()


def section_of(term: str, tabs: tuple[Tab, ...]) -> str:
    letter = base_letter(term[:1])
    owner = next((tab for tab in tabs if letter in tab.letters), None)
    if owner is None:
        return NON_LETTERS
    folded = term.casefold()
    prefixes = [
        tab for tab in tabs if tab.prefix and tab.prefix[0] == letter.casefold() and folded.startswith(tab.prefix)
    ]
    return max(prefixes, key=lambda tab: len(tab.prefix), default=owner).label
