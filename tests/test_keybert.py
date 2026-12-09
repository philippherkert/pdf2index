import importlib.util

import pytest

from pdf2index import Settings, build_index, keybert
from tests.conftest import sources
from tests.parse import parse_index
from tests.pdfs import make_pdf

WATERMARK = "Licensed to Quimby Frobisher"


class FakeExtractor:
    def __init__(self, picks: dict[str, list[str]]):
        self.picks = picks
        self.seen: list[str] = []

    def __call__(self, text: str) -> list[str]:
        self.seen.append(text)
        return [keyword for marker, keywords in self.picks.items() if marker in text for keyword in keywords]


@pytest.fixture
def fake(monkeypatch):
    def install(picks: dict[str, list[str]]) -> FakeExtractor:
        extractor = FakeExtractor(picks)
        monkeypatch.setattr(keybert, "load_extractor", lambda settings: extractor)
        return extractor

    return install


def hybrid(tmp_path, **overrides) -> Settings:
    values = {"page_offset": 0, "max_page_share": 1.0, "cache_dir": tmp_path / "cache", "keybert": True}
    return Settings(**(values | overrides))


def index_text(paths, settings, progress=None) -> dict:
    index = build_index(sources(paths), settings=settings, progress=progress)
    return parse_index(index.to_text(), index.legend)


def test_keyword_picked_on_one_page_lists_every_page_it_is_on(tmp_path, fake):
    fake({"alpha": ["garden", "packet capture"]})
    pages = ["The alpha page has a garden and a packet capture.", "A garden again.", "Another packet capture here."]
    index = index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert index["garden"] == {"book-1": ["1", "2"]}
    assert index["packet capture"] == {"book-1": ["1", "3"]}


def test_common_word_picked_by_keybert_is_kept_unlike_the_standard_pipeline(tmp_path, fake):
    fake({"alpha": ["garden"]})
    pages = ["The alpha page has a garden.", "Nothing."]
    assert "garden" in index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert "garden" not in index_text([make_pdf(tmp_path / "b.pdf", pages)], hybrid(tmp_path, keybert=False))


def test_each_page_is_given_to_keybert_once_without_watermarks(tmp_path, fake):
    extractor = fake({})
    topics = ["apples", "rivers", "towers", "lanterns", "meadows"]
    pages = [
        f"{WATERMARK}\n73519264\nThe page about {topic} and more.\n{number}" for number, topic in enumerate(topics)
    ]
    build_index(sources([make_pdf(tmp_path / "a.pdf", pages)]), settings=hybrid(tmp_path))
    assert len(extractor.seen) == len(pages)
    assert not [text for text in extractor.seen if "Frobisher" in text or "73519264" in text]
    assert [topic for topic in topics if any(topic in text for text in extractor.seen)] == topics


def test_pages_before_the_offset_are_not_given_to_keybert(tmp_path, fake):
    extractor = fake({})
    pages = ["Cover zorblatt.", "Contents quazbin.", "Body apples.", "Body rivers."]
    build_index(sources([make_pdf(tmp_path / "a.pdf", pages)]), settings=hybrid(tmp_path, page_offset=2))
    assert len(extractor.seen) == 2
    assert not [text for text in extractor.seen if "zorblatt" in text or "quazbin" in text]


def test_keywords_are_cached_per_pdf(tmp_path, fake):
    path = make_pdf(tmp_path / "a.pdf", ["The alpha page has a garden.", "A garden again."])
    fake({"alpha": ["garden"]})
    first = build_index(sources([path]), settings=hybrid(tmp_path)).to_text()
    again = fake({})
    assert build_index(sources([path]), settings=hybrid(tmp_path)).to_text() == first
    assert again.seen == []


def test_junk_keywords_get_no_entry(tmp_path, fake):
    fake({"alpha": ["45ad", "1297s", "the", "1320", "123456789"]})
    pages = ["1320 4 17 2\nThe alpha page 45ad and 1297s and the end of 123456789."]
    assert index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path)) == {}


def test_all_caps_words_and_definitions_are_candidates(tmp_path, fake):
    fake({})
    pages = ["The Zorblatt Quazbin Protocol (ZQP) uses DNS.", "Query ZQP and DNS again.", "Nothing."]
    index = index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert index["DNS"] == {"book-1": ["1", "2"]}
    assert index["ZQP (Zorblatt Quazbin Protocol)"] == {"book-1": ["1", "2"]}


def test_plural_and_case_variants_merge(tmp_path, fake):
    fake({"alpha": ["honeypots", "honeypot"]})
    pages = ["The alpha page: one Honeypot.", "Two honeypots.", "A honeypot."]
    index = index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert index["honeypot"] == {"book-1": ["1", "2", "3"]}
    assert "honeypots" not in index


def test_progress_reports_keyword_pages_with_an_eta(tmp_path, fake):
    fake({})
    events = []
    pages = ["Apples here.", "Rivers here.", "Towers here."]
    build_index(sources([make_pdf(tmp_path / "a.pdf", pages)]), settings=hybrid(tmp_path), progress=events.append)
    keyword_events = [event for event in events if event.stage == "keywords"]
    assert [event.done for event in keyword_events][-1] == keyword_events[-1].total == 3
    assert keyword_events[-1].eta == 0


@pytest.mark.skipif(importlib.util.find_spec("keybert") is None, reason="keybert extra not installed")
def test_real_keybert_picks_a_salient_word(tmp_path):
    pages = ["Zorblatt engines compress zorblatt archives; every zorblatt archive needs a zorblatt engine."]
    index = index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert "zorblatt" in {term.lower() for term in index}


def test_bigram_across_a_technical_token_gets_no_entry(tmp_path, fake):
    fake({"alpha": ["zorbex com", "packet capture"]})
    pages = ["The alpha page: visit zorbex.com for a packet capture.", "Another packet capture."]
    index = index_text([make_pdf(tmp_path / "a.pdf", pages)], hybrid(tmp_path))
    assert "zorbex com" not in index
    assert index["packet capture"] == {"book-1": ["1", "2"]}
