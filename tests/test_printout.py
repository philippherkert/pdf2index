import re
from importlib import resources

import pytest

from pdf2index.index import Entry, Index, Location
from pdf2index.printout import render_pdf
from tests.printed import body_lines, open_pdf, page_lines, sample_index

TOLERANCE = 0.4


@pytest.fixture(scope="module")
def pages():
    document = open_pdf(render_pdf(sample_index()))
    return [page_lines(page) for page in document]


def test_pages_are_a4_and_font_is_embedded():
    document = open_pdf(render_pdf(sample_index()))
    width, height = document[0].get_size()
    assert width == pytest.approx(595.28, abs=0.5)
    assert height == pytest.approx(841.89, abs=0.5)
    objects = list(document[1].get_objects(filter=[1]))
    assert objects
    assert all(obj.get_font().is_embedded for obj in objects)


def test_bundled_fonts_and_licence_ship_as_package_data():
    fonts = resources.files("pdf2index") / "fonts"
    for name in ("DejaVuSansCondensed.ttf", "DejaVuSansCondensed-Bold.ttf", "LICENSE"):
        assert (fonts / name).is_file()


def test_odd_pages_keep_the_binding_margin_left(pages):
    for lines in pages[2::2]:
        assert 20 - TOLERANCE <= min(line.left for line in body_lines(lines)) <= 21
        assert 199 <= max(line.right for line in lines) <= 200 + TOLERANCE


def test_even_pages_keep_the_binding_margin_right(pages):
    for lines in pages[1::2]:
        assert 10 - TOLERANCE <= min(line.left for line in lines) <= 11
        assert 185 <= max(line.right for line in body_lines(lines)) <= 190 + TOLERANCE


def test_text_stays_clear_of_the_top_and_bottom_edges(pages):
    for lines in pages:
        assert 8 - TOLERANCE <= min(char.top for line in lines for char in line.chars) <= 10
        assert 286 <= max(char.bottom for line in lines for char in line.chars) <= 297 - 8 + TOLERANCE


def test_running_header_names_first_and_last_term_on_the_page(pages):
    assert len(pages) > 3
    for lines in pages:
        terms = [line.term for line in body_lines(lines) if line.term]
        assert lines[0].text == f"{terms[0]} — {terms[-1]}"


def test_page_number_sits_on_the_outer_edge(pages):
    for number, lines in enumerate(pages, start=1):
        footer = lines[-1]
        assert footer.text == str(number)
        if number % 2:
            assert footer.right == pytest.approx(200, abs=0.3)
        else:
            assert footer.left == pytest.approx(10, abs=0.5)


def test_header_is_aligned_to_the_outer_edge(pages):
    assert pages[2][0].right == pytest.approx(200, abs=0.3)
    assert pages[3][0].left == pytest.approx(10, abs=0.5)


def digit_runs(line_text: str, skip: int):
    return [
        (match.start(), match.group()) for match in re.finditer(r"\d+(?!\d|\()", line_text) if match.start() >= skip
    ]


def entry_groups(lines):
    groups = []
    for line in lines:
        if line.term or line.is_letter_header or not groups:
            groups.append([])
        groups[-1].append(line)
    return groups


def test_exactly_the_listed_pages_are_bold(pages):
    index = sample_index()
    expected = {entry.term: [page for loc in entry.locations for page in loc.bold] for entry in index.entries}
    seen = {}
    for lines in pages:
        for group in entry_groups(body_lines(lines)):
            first = group[0]
            if first.is_letter_header:
                assert all(char.bold for char in first.chars)
                continue
            if not first.term:
                continue
            bold_runs = []
            for line in group:
                skip = len(first.term) + 2 if line is first else 0
                for start, text in digit_runs(line.text, skip):
                    chars = line.chars[start : start + len(text)]
                    assert len({char.bold for char in chars}) == 1
                    if chars[0].bold:
                        bold_runs.append(text)
                bold_text = "".join(char.text for char in line.chars if char.bold)
                assert re.fullmatch(r"\d*", bold_text)
            seen[first.term] = bold_runs
    assert seen == {term: bold for term, bold in expected.items()}
    assert [bold for bold in expected.values() if not bold]


def test_terms_are_never_bold(pages):
    for lines in pages[1:]:
        for line in body_lines(lines):
            if line.term:
                assert not any(char.bold for char in line.chars[: len(line.term)])


def long_entry_index():
    pages = tuple(str(100 + n) for n in range(80))
    location = Location("a", pages, pages[::9])
    return Index(
        ("a", "b"), (Entry("aaa", (location, Location("b", pages[:30]))), Entry("bbb", (Location("a", ("1",)),)))
    )


def test_long_entry_wraps_with_hanging_indent_and_never_splits_a_page_number():
    lines = body_lines(page_lines(open_pdf(render_pdf(long_entry_index()))[0]))
    entry = [line for line in lines if not line.is_letter_header][:-1]
    entry = entry[entry.index(next(line for line in entry if line.term == "aaa")) :]
    assert len(entry) > 3
    assert all(line.left >= entry[0].left + 4.9 for line in entry[1:])
    assert all(line.text[-1] in ",|)" for line in entry[:-1])
    joined = " ".join(line.text for line in entry)
    assert joined == "aaa: " + long_entry_index().to_text().splitlines()[0].split(": ", 1)[1]


def test_a_single_very_long_token_is_broken_by_characters():
    token = "x" * 300
    index = Index(("a",), (Entry(token, (Location("a", ("1",)),)),))
    lines = body_lines(page_lines(open_pdf(render_pdf(index))[0]))[1:]
    assert all(line.right <= 200 + TOLERANCE for line in lines)
    body = "".join(line.text for line in lines if not line.is_letter_header)
    assert body.replace(" ", "") == f"{token}:1(1)"


def test_overlong_header_terms_are_truncated_with_an_ellipsis():
    index = Index(("a",), (Entry("y" * 300, (Location("a", ("1",)),)), Entry("z" * 300, (Location("a", ("2",)),))))
    header = page_lines(open_pdf(render_pdf(index))[0])[0]
    assert "…" in header.text
    assert header.right - header.left <= 180 + TOLERANCE


def test_a_letter_header_is_never_the_last_line_of_a_page():
    for fillers in range(30, 75):
        entries = tuple(Entry(f"a{n:03d}", (Location("a", ("1",)),)) for n in range(fillers))
        entries += tuple(Entry(f"b{n:03d}", (Location("a", ("1",)),)) for n in range(3))
        document = open_pdf(render_pdf(Index(("a",), entries)))
        for page in document:
            assert not body_lines(page_lines(page))[-1].chars[-1].bold


def test_non_letters_share_one_header_at_the_start():
    index = Index(("a",), tuple(Entry(term, (Location("a", ("1",)),)) for term in ("0day", "3des", "Apple", "azure")))
    texts = [line.text for line in body_lines(page_lines(open_pdf(render_pdf(index))[0])) if line.is_letter_header]
    assert texts == ["#", "A"]


def test_legend_names_every_book_on_the_first_page_only():
    lines = page_lines(open_pdf(render_pdf(sample_index()))[0])
    first = " ".join(line.text for line in body_lines(lines)[:2])
    assert "1 = a" in first
    assert "2 = b" in first
    assert lines[0].text.startswith("0day")


def test_bold_does_not_change_the_plain_text():
    index = sample_index()
    assert "*" not in index.to_text()
    assert index.to_text().splitlines()[1] == "aterm 00: 1(0) | 2(9)"
