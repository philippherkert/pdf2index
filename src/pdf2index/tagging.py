import importlib.util
from collections.abc import Iterator
from functools import cache

from pdf2index.settings import Settings

MODEL = "en_core_web_sm"
BATCH = 32
START_VETO_POS = frozenset({"ADV", "AUX", "ADP", "SCONJ", "CCONJ", "PRON", "DET", "PART", "INTJ"})
START_VETO_TAG = frozenset({"VB", "VBZ", "VBP", "VBD", "MD"})
END_VETO_POS = frozenset({"VERB", "AUX", "ADV", "ADP", "ADJ", "SCONJ", "CCONJ", "PRON", "DET", "PART", "INTJ"})

Boundaries = dict[int, tuple[bool, bool]]


def tagger_installed() -> bool:
    return importlib.util.find_spec("spacy") is not None and importlib.util.find_spec(MODEL) is not None


def tagging_enabled(settings: Settings) -> bool:
    return settings.tag_phrases and tagger_installed()


@cache
def load_tagger():
    import spacy  # noqa: PLC0415

    return spacy.load(MODEL, disable=["parser", "ner", "lemmatizer"])


def can_start(token) -> bool:
    return token.pos_ not in START_VETO_POS and token.tag_ not in START_VETO_TAG


def can_end(token) -> bool:
    return token.pos_ not in END_VETO_POS


def boundaries_of(doc) -> Boundaries:
    return {token.idx: (can_start(token), can_end(token)) for token in doc}


def page_boundaries(texts: list[str], enabled: bool) -> Iterator[Boundaries]:
    if not enabled:
        return ({} for _ in texts)
    return (boundaries_of(doc) for doc in load_tagger().pipe(texts, batch_size=BATCH))
