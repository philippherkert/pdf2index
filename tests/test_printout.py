import re
from importlib import resources

import pytest

from pdf2index.index import Entry, Index, Location
from pdf2index.printout import render_pdf
from pdf2index.printout.tabs import DEFAULT_TABS, parse_tabs, section_of
from tests.printed import open_pdf, page_lines, sample_index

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
    objects = list(document[0].get_objects(filter=[1]))
    assert objects
    assert all(obj.get_font().is_embedded for obj in objects)


def test_bundled_fonts_and_licence_ship_as_package_data():
    fonts = resources.files("pdf2index") / "fonts"
    for name in ("DejaVuSansCondensed.ttf", "DejaVuSansCondensed-Bold.ttf", "LICENSE"):
        assert (fonts / name).is_file()


def printed(pages):
    return [(number, lines) for number, lines in enumerate(pages, start=1) if lines]


def test_odd_pages_keep_the_binding_margin_left(pages):
    odd = [lines for number, lines in printed(pages) if number % 2]
    assert len(odd) > 3
    for lines in odd:
        assert 20 - TOLERANCE <= min(line.left for line in lines) <= 21
        assert max(line.right for line in lines) <= 200 + TOLERANCE
    assert max(line.right for lines in odd for line in lines) >= 198


def test_even_pages_keep_the_binding_margin_right(pages):
    even = [lines for number, lines in printed(pages) if not number % 2]
    assert len(even) > 3
    for lines in even:
        assert 10 - TOLERANCE <= min(line.left for line in lines) <= 11
        assert max(line.right for line in lines) <= 190 + TOLERANCE
    assert max(line.right for lines in even for line in lines) >= 188


def text_top(lines) -> float:
    return min(char.top for line in lines for char in line.chars)


def text_bottom(lines) -> float:
    return max(char.bottom for line in lines for char in line.chars)


def test_text_starts_about_8_mm_below_the_top_edge(pages):
    for _, lines in printed(pages)[1:]:
        assert text_top(lines) == pytest.approx(8, abs=0.6)


def test_full_pages_end_about_8_mm_above_the_bottom_edge():
    index = Index(("a",), tuple(Entry(f"a{n:03d}", (Location("a", ("1",)),)) for n in range(200)))
    pages = [page_lines(page) for page in open_pdf(render_pdf(index))]
    assert len(pages) == 4
    for lines in pages[:-1]:
        assert 297 - 8 - 5 <= text_bottom(lines) <= 297 - 8 + TOLERANCE


def test_text_stays_clear_of_the_top_edge(pages):
    for _, lines in printed(pages):
        assert 8 - TOLERANCE <= text_top(lines) <= 11


def test_there_is_no_page_number_footer(pages):
    for _, lines in printed(pages):
        assert not any(line.text.isdigit() for line in lines)


def digit_runs(line_text: str, skip: int):
    return [
        (match.start(), match.group()) for match in re.finditer(r"\d+(?!\d|\()", line_text) if match.start() >= skip
    ]


def entry_groups(lines):
    groups = []
    for line in lines:
        if line.term or not groups:
            groups.append([])
        groups[-1].append(line)
    return groups


def test_exactly_the_listed_pages_are_bold(pages):
    index = sample_index()
    expected = {entry.term: [page for loc in entry.locations for page in loc.bold] for entry in index.entries}
    seen = {}
    for lines in pages:
        for group in entry_groups(lines):
            first = group[0]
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
        for line in lines:
            if line.term:
                assert not any(char.bold for char in line.chars[: len(line.term)])


def long_entry_index():
    pages = tuple(str(100 + n) for n in range(80))
    location = Location("a", pages, pages[::9])
    return Index(
        ("a", "b"), (Entry("aaa", (location, Location("b", pages[:30]))), Entry("bbb", (Location("a", ("1",)),)))
    )


def test_long_entry_wraps_with_hanging_indent_and_never_splits_a_page_number():
    lines = page_lines(open_pdf(render_pdf(long_entry_index()))[0])
    entry = [line for line in lines if not line.text.startswith("1 = a")]
    assert len(entry) > 3
    assert all(line.left >= entry[0].left + 4.9 for line in entry[1:])
    assert all(line.text[-1] in ",|)" for line in entry[:-1])
    joined = " ".join(line.text for line in entry)
    assert joined == "aaa: " + long_entry_index().to_text().splitlines()[0].split(": ", 1)[1]


def test_a_single_very_long_token_is_broken_by_characters():
    token = "x" * 300
    index = Index(("a",), (Entry(token, (Location("a", ("1",)),)),))
    lines = (page_lines(open_pdf(render_pdf(index))[0]))[1:]
    assert all(line.right <= 200 + TOLERANCE for line in lines)
    body = "".join(line.text for line in lines)
    assert body.replace(" ", "") == f"{token}:1(1)"


def test_non_letters_share_one_header_at_the_start():
    index = Index(("a",), tuple(Entry(term, (Location("a", ("1",)),)) for term in ("0day", "3des", "Apple", "azure")))
    assert sections_of(index) == [("#", ["0day", "3des"]), ("A", ["Apple", "azure"])]


def test_legend_names_every_book_on_the_first_page_only():
    lines = page_lines(open_pdf(render_pdf(sample_index()))[0])
    first = " ".join(line.text for line in (lines)[:2])
    assert "1 = a" in first
    assert "2 = b" in first
    assert lines[0].text.startswith("1 = a")


def test_bold_does_not_change_the_plain_text():
    index = sample_index()
    assert "*" not in index.to_text()
    assert index.to_text().splitlines()[1] == "aterm 00: 1(0) | 2(9)"


def placed_terms(data: bytes) -> list[tuple[int, int, str]]:
    return [
        (number, position, line.term)
        for number, page in enumerate(open_pdf(data), start=1)
        for position, line in enumerate(page_lines(page))
        if line.term
    ]


def sections_of(index: Index, tabs: str = DEFAULT_TABS) -> list[tuple[str, list[str]]]:
    parsed = parse_tabs(tabs)
    placed = placed_terms(render_pdf(index, tabs))
    sections, pages_of = [], {}
    for number, position, term in placed:
        label = section_of(term, parsed)
        if not sections or sections[-1][0] != label:
            assert number % 2 == 1
            assert position == (1 if not sections else 0)
            sections.append((label, []))
        sections[-1][1].append(term)
        pages_of.setdefault(number, set()).add(label)
    assert all(len(labels) == 1 for labels in pages_of.values())
    return sections


def test_sections_start_at_the_top_of_a_front_page_and_never_share_one():
    labels = [label for label, _ in sections_of(sample_index())]
    assert labels == ["#", "A", "B", "CD", "E", "F", "G", "H", "IJ"]


def test_blank_back_pages_only_precede_a_section_start(pages):
    placed = placed_terms(render_pdf(sample_index()))
    tabs = parse_tabs(DEFAULT_TABS)
    starts = {
        number
        for (number, _, term), (_, _, before) in zip(placed[1:], placed, strict=False)
        if section_of(term, tabs) != section_of(before, tabs)
    }
    blanks = [number for number, lines in enumerate(pages, start=1) if not lines]
    assert blanks
    assert all(number % 2 == 0 and number + 1 in starts for number in blanks)


def test_legend_and_first_section_share_the_first_page():
    assert placed_terms(render_pdf(sample_index()))[0] == (1, 1, "0day")


def test_sections_have_no_headings(pages):
    for _, lines in printed(pages):
        assert not any(all(char.bold for char in line.chars) for line in lines)


def entry(term: str) -> Entry:
    return Entry(term, (Location("a", ("1",)),))


S_TERMS = ("0day", "Sample", "scan", "Scheduler", "schema", "SSH", "Stack", "sticky", "syslog", "tar")


def test_s_is_split_into_s_sch_and_st_in_that_order():
    index = Index(("a",), tuple(entry(term) for term in S_TERMS))
    assert sections_of(index) == [
        ("#", ["0day"]),
        ("S", ["Sample", "scan", "SSH", "syslog"]),
        ("Sch", ["Scheduler", "schema"]),
        ("St", ["Stack", "sticky"]),
        ("T-V", ["tar"]),
    ]


def test_non_letters_come_first_even_when_they_sort_after_letters():
    index = Index(("a",), tuple(entry(term) for term in ("apple", "~tilde")))
    assert [label for label, _ in sections_of(index)] == ["#", "A"]


def test_sections_do_not_reorder_the_text():
    index = Index(("a",), tuple(entry(term) for term in S_TERMS))
    assert [line.split(":")[0] for line in index.to_text().splitlines()] == list(S_TERMS)


def test_a_range_tab_forms_one_section_named_by_its_label():
    index = Index(("a",), tuple(entry(term) for term in ("apple", "banana", "cherry", "zebra")))
    assert sections_of(index, "A-B,C-Y,Z") == [("A-B", ["apple", "banana"]), ("C-Y", ["cherry"]), ("Z", ["zebra"])]


def test_prefix_tabs_follow_the_tab_order_given():
    index = Index(("a",), tuple(entry(term) for term in S_TERMS))
    assert sections_of(index, "A-R,St,S,T-Z") == [
        ("#", ["0day"]),
        ("St", ["Stack", "sticky"]),
        ("S", ["Sample", "scan", "Scheduler", "schema", "SSH", "syslog"]),
        ("T-Z", ["tar"]),
    ]


def test_sections_without_terms_get_no_page():
    index = Index(("a",), tuple(entry(term) for term in ("apple", "zebra")))
    assert len(open_pdf(render_pdf(index))) == 3
