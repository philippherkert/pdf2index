import re
from collections import defaultdict

from keybert import KeyBERT

kw_model = KeyBERT(model="paraphrase-mpnet-base-v2")


def keyex_keybert_single(text: list[str], **kwargs) -> set[str]:
    del kwargs
    all_keywords = kw_model.extract_keywords(text, stop_words="english", top_n=15, keyphrase_ngram_range=(1, 1))
    return [{keyword_tuple[0] for keyword_tuple in keywords_tuple_list} for keywords_tuple_list in all_keywords]


def keyex_keybert_double(text: list[str], **kwargs) -> set[str]:
    del kwargs
    all_keywords = kw_model.extract_keywords(text, stop_words="english", top_n=5, keyphrase_ngram_range=(2, 2))
    return [{keyword_tuple[0] for keyword_tuple in keywords_tuple_list} for keywords_tuple_list in all_keywords]


def remove_whitespace(text: str) -> str:
    return " ".join(text.split())


def keyex_abbreviations(text: str, **kwargs) -> set[str]:
    del kwargs
    reg = r"(?P<abr>[A-Z]+)\s*\((?P<name>.*?)\)"
    regex = re.compile(reg, re.MULTILINE | re.DOTALL)
    matches = regex.finditer(text)
    keywords = set()
    for match in matches:
        match_dict = match.groupdict()
        abr = match_dict["abr"]
        name = remove_whitespace(match_dict["name"])
        keywords.add(f"{name} ({abr})")
        keywords.add(f"{abr} ({name})")
    return keywords


def keyex_capitalized(text: str, **kwargs) -> set[str]:
    del kwargs
    reg = r"(?P<abr>[A-Z]{2,})"
    regex = re.compile(reg, re.MULTILINE | re.DOTALL)
    matches = regex.finditer(text)
    keywords = set()
    for match in matches:
        match_dict = match.groupdict()
        abr = match_dict["abr"]
        keywords.add(abr)
    return keywords


single_page_strategies = [keyex_abbreviations, keyex_capitalized]
multi_page_strategies = [keyex_keybert_single, keyex_keybert_double]


def extract_keywords_from_text_list(text_list: list[str]) -> dict[str, set[int]]:
    index = defaultdict(set)
    pages_to_skip = 2
    multi_page_keywords = extract_keywords_from_text_list_with_multi_page_strategy(text_list)
    for page_number, page in enumerate(text_list):
        if page_number < pages_to_skip:
            continue
        keywords_on_page = extract_keywords_from_text(page) | multi_page_keywords[page_number]
        for keyword in keywords_on_page:
            index[keyword].add(page_number)
    return index


def sanetize(text: str) -> str:
    return text.replace("-", "_")


def sanetize_all_pages(text_list: list[str]) -> list[str]:
    return [sanetize(text) for text in text_list]


def extract_keywords_from_text_list_with_multi_page_strategy(text_list: list[str]) -> list[set[str]]:
    keywords_on_page = [set() for _ in text_list]
    sanetized_text_list = sanetize_all_pages(text_list)
    for strategy in multi_page_strategies:
        new_keyword_list = strategy(sanetized_text_list)
        keywords_on_page = [prev_keywords | new_keywords for prev_keywords, new_keywords in zip(keywords_on_page, new_keyword_list)]
    return keywords_on_page


def extract_keywords_from_text(text: str) -> set[str]:
    keywords = set()
    sanetized_text = sanetize(text)
    for strategy in single_page_strategies:
        keywords |= strategy(sanetized_text)
    return keywords
