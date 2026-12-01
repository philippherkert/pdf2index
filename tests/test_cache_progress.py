import pytest

from pdf2index import Settings, build_index, pipeline
from tests.conftest import sources
from tests.pdfs import make_pdf


def cached(tmp_path) -> Settings:
    return Settings(page_offset=0, max_page_share=1.0, cache_dir=tmp_path / "cache")


def test_known_pdf_is_not_read_again(tmp_path, monkeypatch):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz here.", "Rubeus there."])
    first = build_index(sources([path]), settings=cached(tmp_path)).to_text()
    monkeypatch.setattr(pipeline, "read_book", pytest.fail)
    assert build_index(sources([path]), settings=cached(tmp_path)).to_text() == first


def test_changed_pdf_is_read_again(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz here."])
    build_index(sources([path]), settings=cached(tmp_path))
    make_pdf(path, ["Rubeus here."])
    text = build_index(sources([path]), settings=cached(tmp_path)).to_text()
    assert "Rubeus" in text
    assert "Mimikatz" not in text


def test_progress_reports_every_stage_to_completion(tmp_path):
    events = []
    path = make_pdf(tmp_path / "a.pdf", ["Mimikatz here.", "Rubeus there.", "Nothing."])
    build_index(sources([path]), settings=Settings(cache=False), progress=events.append)
    stages = [event.stage for event in events]
    assert {"read", "locate"} <= set(stages)
    for stage in set(stages):
        last = [event for event in events if event.stage == stage][-1]
        assert last.done == last.total
        assert last.eta == 0
    assert all(event.elapsed >= 0 for event in events)
