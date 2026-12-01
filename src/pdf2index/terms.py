import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from wordfreq import zipf_frequency

from pdf2index.matchers import AnyOf, Exact, Matcher, Phrase, Technical, Word
from pdf2index.plurals import fold_plurals
from pdf2index.settings import Settings
from pdf2index.stopwords import STOPWORDS
from pdf2index.tokens import PART, is_junk_token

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


def is_rare_phrase(text: str, settings: Settings) -> bool:
    return zipf(text) < settings.max_phrase_zipf


def phrase_key(text: str) -> str:
    return " ".join(PART.findall(text.lower()))


def group_by_key(counts: dict[str, int]) -> dict[str, Counter]:
    groups: dict[str, Counter] = defaultdict(Counter)
    for surface, count in counts.items():
        groups[phrase_key(surface)][surface] += count
    return groups


def word_matcher(key: str) -> Matcher:
    return Phrase(tuple(key.split())) if " " in key else Word(key)


def best_surface(surfaces: Counter) -> str:
    return max(surfaces, key=lambda surface: (surfaces[surface], surface.islower(), surface))


def word_terms(key: str, surfaces: Counter, rare: bool) -> list[Term]:
    acronyms = [surface for surface in surfaces if ACRONYM.fullmatch(surface)]
    if key in STOPWORDS or is_junk_token(key):
        return []
    if rare and (len(key) >= 3 or acronyms):
        return [Term(best_surface(surfaces), word_matcher(key), "word", key)]
    return [
        Term(acronym, Exact(acronym), "acronym", acronym)
        for acronym in acronyms
        if len(acronym) <= MAX_COMMON_ACRONYM_LENGTH
    ]


def rare_keys(keys: set[str], settings: Settings) -> set[str]:
    families = fold_plurals(keys).values()
    return {key for forms in families if any(is_rare(form, settings) for form in forms) for key in forms}


def select_words(counts: dict[str, int], settings: Settings) -> list[Term]:
    groups = group_by_key(counts)
    rare = rare_keys(set(groups), settings)
    return [term for key, surfaces in groups.items() for term in word_terms(key, surfaces, key in rare)]


def closed_phrases(counts: dict[str, int]) -> set[str]:
    kept = set(counts)
    for phrase, count in counts.items():
        words = phrase.split()
        if len(words) > 2:
            kept -= {sub for sub in (" ".join(words[:-1]), " ".join(words[1:])) if counts.get(sub) == count}
    return kept


def is_title(surface: str) -> bool:
    return all(word[0].isupper() for word in surface.split())


def phrase_matcher(keys: list[str]) -> Matcher:
    phrases = tuple(Phrase(tuple(key.split())) for key in keys)
    return phrases[0] if len(phrases) == 1 else AnyOf(phrases)


def is_phrase_term(forms: list[str], surface: str, settings: Settings) -> bool:
    return is_title(surface) or any(is_rare_phrase(form, settings) for form in forms)


def select_phrases(counts: dict[str, int], settings: Settings, long_forms: set[str]) -> list[Term]:
    groups = group_by_key(counts)
    lemmas = fold_plurals(set(groups))
    totals = {lemma: sum(groups[key].total() for key in keys) for lemma, keys in lemmas.items()}
    frequent = {lemma: total for lemma, total in totals.items() if total >= settings.min_phrase_pages}
    return [
        Term(best_surface(groups[lemma]), phrase_matcher(lemmas[lemma]), "phrase", lemma)
        for lemma in closed_phrases(frequent)
        if lemma not in long_forms and is_phrase_term(lemmas[lemma], best_surface(groups[lemma]), settings)
    ]


def select_technical(counts: dict[str, int]) -> list[Term]:
    return [
        Term(text, Technical(text), "technical", text)
        for text in counts
        if "://" not in text and not is_junk_token(text)
    ]


def short_matcher(short: str, settings: Settings) -> Matcher:
    return Word(short.lower()) if is_rare(short.lower(), settings) else Exact(short)


def definition_terms(short: str, long: str, settings: Settings) -> list[Term]:
    long_key = phrase_key(long)
    long_matcher = Phrase(tuple(long_key.split()))
    matcher = AnyOf((short_matcher(short, settings), long_matcher))
    key = f"{short}\t{long_key}"
    return [
        Term(f"{long} ({short})", matcher, "definition", key),
        Term(f"{short} ({long})", matcher, "definition", key),
        Term(long, long_matcher, "long form", long_key),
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
    long_forms = {term.key for term in defined if term.kind == "long form"}
    return (
        select_words(words, settings)
        + select_phrases(phrases, settings, long_forms)
        + select_technical(technical)
        + defined
    )
