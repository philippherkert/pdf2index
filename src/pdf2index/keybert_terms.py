import re
from collections import Counter

from pdf2index.junk import BARE_NUMBER, is_hash_like, is_junk_word
from pdf2index.matchers import Exact
from pdf2index.plurals import fold_plurals
from pdf2index.settings import Settings
from pdf2index.stopwords import STOPWORDS
from pdf2index.terms import (
    Candidates,
    Term,
    best_surface,
    group_by_key,
    is_common,
    is_kept_common_acronym,
    is_rare,
    phrase_key,
    phrase_matcher,
    rare_word_terms,
    select_definitions,
    wanted_numbers,
)
from pdf2index.tokens import is_junk_token

CAPS = re.compile(r"\b[A-Z]{2,}\b")


def is_junk_key(key: str, numbers: set[str]) -> bool:
    if not key or key in STOPWORDS or is_junk_token(key):
        return True
    if key.isdigit():
        return BARE_NUMBER.fullmatch(key) is None or key not in numbers
    return any(is_junk_word(part) or is_hash_like(part) for part in key.split())


def display_of(key: str, surfaces: dict[str, Counter]) -> str:
    return best_surface(surfaces[key]) if key in surfaces else key


def unigram_terms(keys: set[str], surfaces: dict[str, Counter], numbers: set[str], settings: Settings) -> list[Term]:
    return [
        term
        for key in sorted(keys)
        if not is_junk_key(key, numbers)
        for term in rare_word_terms(key, display_of(key, surfaces), settings, numbers)
    ]


def bigram_terms(keys: set[str], surfaces: dict[str, Counter], numbers: set[str], settings: Settings) -> list[Term]:
    lemmas = fold_plurals({key for key in keys if not is_junk_key(key, numbers)})
    return [
        Term(display_of(lemma, surfaces), phrase_matcher(forms), "keyphrase", lemma, is_common(lemma, settings))
        for lemma, forms in lemmas.items()
    ]


def caps_terms(
    caps: set[str], taken: set[str], prose: set[str], counts: dict[str, int], settings: Settings
) -> list[Term]:
    terms = []
    for acronym in sorted(caps):
        key = acronym.lower()
        if key in taken or key in STOPWORDS:
            continue
        if is_rare(key, settings):
            terms.extend(rare_word_terms(key, acronym, settings, prose))
        elif is_kept_common_acronym(acronym, counts.get(acronym, 0)):
            terms.append(Term(acronym, Exact(acronym), "acronym", acronym))
    return terms


def keybert_terms(keywords: list[str], caps: set[str], candidates: Candidates, settings: Settings) -> list[Term]:
    keys = {phrase_key(keyword) for keyword in keywords}
    surfaces = group_by_key(candidates.words) | group_by_key(candidates.phrases)
    numbers = wanted_numbers(candidates)
    unigrams = unigram_terms({key for key in keys if " " not in key}, surfaces, numbers, settings)
    phrase_keys = set(group_by_key(candidates.phrases))
    bigrams = bigram_terms({key for key in keys if key in phrase_keys}, surfaces, numbers, settings)
    caps_found = caps_terms(caps, {term.key for term in unigrams}, numbers, candidates.words, settings)
    return unigrams + bigrams + caps_found + select_definitions(candidates.definitions, settings)


def caps_in(texts: list[str]) -> set[str]:
    return {match for text in texts for match in CAPS.findall(text)}
