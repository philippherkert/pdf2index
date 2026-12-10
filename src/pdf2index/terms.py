import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from wordfreq import zipf_frequency

from pdf2index.junk import BARE_NUMBER, is_escaped_path, is_hash_like, is_junk_word, is_unbalanced
from pdf2index.matchers import AnyOf, Exact, Matcher, Phrase, Technical, Word
from pdf2index.plurals import fold_plurals
from pdf2index.settings import Settings
from pdf2index.stopwords import STOPWORDS
from pdf2index.tokens import PART, is_junk_token

ACRONYM = re.compile(r"(?=(?:[^A-Z]*[A-Z]){2})[A-Z][A-Z0-9]+")
MAX_COMMON_ACRONYM_LENGTH = 4
MIN_LONG_ACRONYM_COUNT = 10


@dataclass(frozen=True)
class Term:
    display: str
    matcher: Matcher
    kind: str
    key: str
    share_limited: bool = True


def zipf(text: str) -> float:
    return zipf_frequency(text, "en")


def is_kept_common_acronym(acronym: str, count: int) -> bool:
    return len(acronym) <= MAX_COMMON_ACRONYM_LENGTH or count >= MIN_LONG_ACRONYM_COUNT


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


def is_common(key: str, settings: Settings) -> bool:
    return zipf(key) >= settings.common_zipf


def is_short(key: str) -> bool:
    return len(key) == 2 and key[0].isalpha()


def rare_word_terms(key: str, display: str, settings: Settings, prose: set[str]) -> list[Term]:
    limited = ACRONYM.fullmatch(display) is None and is_common(key, settings)
    if len(key) >= 3 or (ACRONYM.fullmatch(display) and key in prose):
        return [Term(display, word_matcher(key), "word", key, limited)]
    if is_short(key) and key in prose:
        return [Term(display, Word(key), "short", key, limited)]
    return []


def word_terms(key: str, surfaces: Counter, rare: bool, settings: Settings, prose: set[str]) -> list[Term]:
    if key in STOPWORDS or is_junk_token(key) or is_junk_word(key) or any(map(is_hash_like, surfaces)):
        return []
    acronyms = [surface for surface in surfaces if ACRONYM.fullmatch(surface)]
    if rare and (acronyms or len(key) >= 2):
        display = acronyms[0] if acronyms and len(key) < 3 else best_surface(surfaces)
        return rare_word_terms(key, display, settings, prose)
    return [
        Term(acronym, Exact(acronym), "acronym", acronym)
        for acronym in acronyms
        if is_kept_common_acronym(acronym, surfaces[acronym])
    ]


def is_rare_key(key: str, settings: Settings) -> bool:
    return is_rare_phrase(key, settings) if " " in key else is_rare(key, settings)


def rare_keys(keys: set[str], settings: Settings) -> set[str]:
    families = fold_plurals(keys).values()
    return {key for forms in families if any(is_rare_key(form, settings) for form in forms) for key in forms}


def select_words(counts: dict[str, int], settings: Settings, prose: set[str]) -> list[Term]:
    groups = group_by_key(counts)
    rare = rare_keys(set(groups), settings)
    return [
        term for key, surfaces in groups.items() for term in word_terms(key, surfaces, key in rare, settings, prose)
    ]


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
        Term(best_surface(groups[lemma]), phrase_matcher(lemmas[lemma]), "phrase", lemma, is_common(lemma, settings))
        for lemma in closed_phrases(frequent)
        if lemma not in long_forms and is_phrase_term(lemmas[lemma], best_surface(groups[lemma]), settings)
    ]


def is_technical_term(text: str, numbers: set[str]) -> bool:
    if "://" in text or is_junk_token(text) or is_unbalanced(text) or is_hash_like(text) or is_escaped_path(text):
        return False
    return BARE_NUMBER.fullmatch(text) is None or text in numbers


def case_key(text: str) -> str:
    return text if text.startswith("-") else text.lower()


def technical_matcher(surfaces: Counter) -> Matcher:
    matchers = tuple(Technical(text) for text in sorted(surfaces))
    return matchers[0] if len(matchers) == 1 else AnyOf(matchers)


def select_technical(counts: dict[str, int], numbers: set[str]) -> list[Term]:
    groups: dict[str, Counter] = defaultdict(Counter)
    for text, count in counts.items():
        if is_technical_term(text, numbers):
            groups[case_key(text)][text] += count
    return [
        Term(best_surface(surfaces), technical_matcher(surfaces), "technical", key, False)
        for key, surfaces in groups.items()
    ]


def select_numbers(phrases: dict[str, int]) -> list[Term]:
    return [
        Term(best_surface(surfaces), Phrase(tuple(key.split())), "number", key, False)
        for key, surfaces in group_by_key(phrases).items()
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


@dataclass(frozen=True)
class Candidates:
    words: dict[str, int]
    phrases: dict[str, int]
    technical: dict[str, int]
    definitions: dict[str, int]
    numbers: dict[str, int]
    prose_tokens: set[str]


def wanted_numbers(candidates: Candidates) -> set[str]:
    in_phrases = {part for phrase in candidates.numbers for part in phrase.split() if BARE_NUMBER.fullmatch(part)}
    return candidates.prose_tokens | in_phrases


def select_terms(candidates: Candidates, settings: Settings) -> list[Term]:
    defined = select_definitions(candidates.definitions, settings)
    long_forms = {term.key for term in defined if term.kind == "long form"}
    return (
        select_words(candidates.words, settings, candidates.prose_tokens)
        + select_phrases(candidates.phrases, settings, long_forms)
        + select_technical(candidates.technical, wanted_numbers(candidates))
        + select_numbers(candidates.numbers)
        + defined
    )
