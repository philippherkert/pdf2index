import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from wordfreq import zipf_frequency

from pdf2index.matchers import AnyOf, Exact, Matcher, Phrase, Technical, Word
from pdf2index.settings import Settings
from pdf2index.stopwords import STOPWORDS
from pdf2index.tokens import PART

ACRONYM = re.compile(r"(?=(?:[^A-Z]*[A-Z]){2})[A-Z][A-Z0-9]+")
MAX_COMMON_ACRONYM_LENGTH = 4


@dataclass(frozen=True)
class Term:
    display: str
    matcher: Matcher
    kind: str
    key: str


def zipf(text: str) -> float:
    return zipf_frequency(text, "en")


def is_rare(text: str, settings: Settings) -> bool:
    return zipf(text) < settings.max_zipf


def group_by_key(counts: dict[str, int]) -> dict[str, Counter]:
    groups: dict[str, Counter] = defaultdict(Counter)
    for surface, count in counts.items():
        groups[surface.lower()][surface] += count
    return groups


def best_surface(surfaces: Counter) -> str:
    return max(surfaces, key=lambda surface: (surfaces[surface], surface.islower(), surface))


def word_terms(key: str, surfaces: Counter, settings: Settings) -> list[Term]:
    acronyms = [surface for surface in surfaces if ACRONYM.fullmatch(surface)]
    if key in STOPWORDS:
        return []
    if is_rare(key, settings) and (len(key) >= 3 or acronyms):
        return [Term(best_surface(surfaces), Word(key), "word", key)]
    return [
        Term(acronym, Exact(acronym), "acronym", acronym)
        for acronym in acronyms
        if len(acronym) <= MAX_COMMON_ACRONYM_LENGTH
    ]


def select_words(counts: dict[str, int], settings: Settings) -> list[Term]:
    return [term for key, surfaces in group_by_key(counts).items() for term in word_terms(key, surfaces, settings)]


def closed_phrases(counts: dict[str, int]) -> set[str]:
    kept = set(counts)
    for phrase, count in counts.items():
        words = phrase.split()
        if len(words) > 2:
            kept -= {sub for sub in (" ".join(words[:-1]), " ".join(words[1:])) if counts.get(sub) == count}
    return kept


def is_title(surface: str) -> bool:
    return all(word[0].isupper() for word in surface.split())


def select_phrases(counts: dict[str, int], settings: Settings, excluded: set[str]) -> list[Term]:
    groups = group_by_key(counts)
    totals = {key: sum(surfaces.values()) for key, surfaces in groups.items()}
    frequent = {key: total for key, total in totals.items() if total >= settings.min_phrase_pages}
    return [
        Term(best_surface(groups[key]), Phrase(tuple(key.split())), "phrase", key)
        for key in closed_phrases(frequent) - excluded
        if is_rare(key, settings) or is_title(best_surface(groups[key]))
    ]


def select_technical(counts: dict[str, int]) -> list[Term]:
    return [Term(text, Technical(text), "technical", text) for text in counts]


def short_matcher(short: str, settings: Settings) -> Matcher:
    return Word(short.lower()) if is_rare(short.lower(), settings) else Exact(short)


def phrase_key(text: str) -> str:
    return " ".join(PART.findall(text.lower()))


def definition_terms(short: str, long: str, settings: Settings) -> list[Term]:
    matcher = AnyOf((short_matcher(short, settings), Phrase(tuple(phrase_key(long).split()))))
    key = f"{short}\t{phrase_key(long)}"
    return [
        Term(f"{long} ({short})", matcher, "definition", key),
        Term(f"{short} ({long})", matcher, "definition", key),
    ]


def select_definitions(counts: dict[str, int], settings: Settings) -> list[Term]:
    groups: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for definition, count in counts.items():
        short, long = definition.split("\t")
        groups[short, phrase_key(long)][long] += count
    return [
        term for (short, _), longs in groups.items() for term in definition_terms(short, best_surface(longs), settings)
    ]


def select_terms(words, phrases, technical, definitions, settings: Settings) -> list[Term]:
    defined = select_definitions(definitions, settings)
    long_forms = {term.key.split("\t")[1] for term in defined}
    return (
        select_words(words, settings)
        + select_phrases(phrases, settings, long_forms)
        + select_technical(technical)
        + defined
    )
