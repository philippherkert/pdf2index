from pdf2index import Settings, build_index
from tests.conftest import PLAIN, sources
from tests.parse import parse_index
from tests.pdfs import make_pdf

WATERMARK = "Licensed To: Quorvin Blask <qblask@example.test> May 3, 2031\nzT7qWm3XbR8pLk2Vn9"


def stamped(bodies: list[str]) -> list[str]:
    pages = []
    for number, body in enumerate(bodies, start=1):
        header = f"Grimwald Course | Snorkel Studies {number}"
        footer = f"(c) 2031 Pelwick Danto {number}" if number % 2 else f"{number} (c) 2031 Pelwick Danto"
        pages.append(f"{header}\n{body}\n{footer}\n{WATERMARK}")
    return pages


NOUNS = ("river", "kitchen", "letter", "window", "garden", "market", "bridge", "forest", "teacher", "village")


def chapter(topic: str, count: int) -> list[str]:
    return [f"Plain notes on {topic} near the {NOUNS[n]} and the {NOUNS[-1 - n]}." for n in range(count)]


def test_lines_repeating_on_most_pages_yield_no_terms(tmp_path, index_of):
    bodies = chapter("gardens", 8)
    bodies[2] = "The Zubrowka exploit appears here."
    bodies[5] = "Zubrowka again."
    index = index_of([make_pdf(tmp_path / "a.pdf", stamped(bodies))])
    assert index["Zubrowka"] == {"book-1": ["3", "6"]}
    leaked = {"Quorvin", "Blask", "qblask@example.test", "zT7qWm3XbR8pLk2Vn9", "Grimwald", "Pelwick", "Danto"}
    assert not [term for term in index if set(term.split()) & leaked]


def test_line_on_a_few_pages_of_a_book_is_kept(tmp_path, index_of):
    bodies = chapter("gardens", 8)
    for page in (1, 4):
        bodies[page] += "\nZubrowka Quellstrom tooling"
    index = index_of([make_pdf(tmp_path / "a.pdf", stamped(bodies))])
    assert index["Quellstrom"] == {"book-1": ["2", "5"]}


def catalogue_set(tmp_path, copies: int) -> list:
    catalogue = "Our catalogue: Snarflium training and Vexorian certification for everyone."
    paths = []
    for n in range(1, copies + 1):
        bodies = [catalogue, *chapter(("apples", "boats", "clouds")[n - 1], 6)]
        if n == 1:
            bodies[3] = "Snarflium is explained on this content page."
        paths.append(make_pdf(tmp_path / f"b{n}.pdf", stamped(bodies)))
    return paths


def test_page_repeated_in_several_books_is_not_indexed(tmp_path, index_of):
    index = index_of(catalogue_set(tmp_path, 3))
    assert index["Snarflium"] == {"book-1": ["4"]}
    assert "Vexorian" not in index


def test_page_shared_by_only_two_books_is_indexed(tmp_path, index_of):
    index = index_of(catalogue_set(tmp_path, 2))
    assert index["Vexorian"] == {"book-1": ["1"], "book-2": ["1"]}


def three_books_and_their_combination(tmp_path) -> list:
    books = []
    for n, word in enumerate(("Quibblex", "Frobnitz", "Wumpelstock"), start=1):
        bodies = chapter(("apples", "boats", "clouds")[n - 1], 6)
        bodies[2] = f"The {word} technique is described here."
        books.append(stamped(bodies))
    paths = [make_pdf(tmp_path / f"book{n}.pdf", pages) for n, pages in enumerate(books, start=1)]
    combined = make_pdf(tmp_path / "all.pdf", [page for pages in books for page in pages])
    return [*paths, combined]


def test_combined_copy_of_the_other_inputs_is_skipped_and_reported(tmp_path):
    events = []
    index = build_index(sources(three_books_and_their_combination(tmp_path)), settings=PLAIN, progress=events.append)
    entries = parse_index(index.to_text(), index.legend)
    assert entries["Quibblex"] == {"book-1": ["3"]}
    assert entries["Wumpelstock"] == {"book-3": ["3"]}
    assert [skipped.label for skipped in index.skipped] == ["book-4"]
    assert "combined copy" in index.skipped[0].reason
    assert index.books == ("book-1", "book-2", "book-3")
    assert any(event.stage == "skip" and "book-4" in event.detail for event in events)


def test_book_whose_pages_all_appear_in_one_other_input_is_kept(tmp_path):
    first, _, _, combined = three_books_and_their_combination(tmp_path)
    index = build_index(sources([first, combined]), settings=PLAIN)
    assert index.skipped == ()
    assert parse_index(index.to_text(), index.legend)["Quibblex"] == {"book-1": ["3"], "book-2": ["3"]}


def test_combined_copy_is_skipped_with_the_cache_on(tmp_path):
    settings = Settings(page_offset=0, max_page_share=1.0, cache_dir=tmp_path / "cache")
    paths = three_books_and_their_combination(tmp_path)
    build_index(sources(paths), settings=settings)
    assert [skipped.label for skipped in build_index(sources(paths), settings=settings).skipped] == ["book-4"]


ROADMAP = "Course Plan\nPart A: Zorblax Basics\nPart B: Quazbin Attacks\nPart C: Wexford Defence\nPart D: Capstone"


def roadmap_book(pages: int, roadmap_every: int) -> list[str]:
    bodies = [f"Plain notes page {n}." for n in range(pages)]
    for page in range(0, pages, roadmap_every):
        bodies[page] = f"{ROADMAP}\nNotes: the Frimblewick topic of the {NOUNS[page // roadmap_every]} starts."
    bodies[15] = "Quazbin attacks in depth."
    bodies[16] = "More Quazbin attacks."
    bodies[33] = "Part A: Zorblax Basics"
    return bodies


def test_block_of_lines_repeated_on_a_tenth_of_the_pages_is_stripped(tmp_path, index_of):
    index = index_of([make_pdf(tmp_path / "a.pdf", stamped(roadmap_book(60, 10)))])
    assert index["Quazbin"] == {"book-1": ["16", "17"]}
    assert index["Frimblewick"] == {"book-1": ["1", "11", "21", "31", "41", "51"]}
    assert "Wexford" not in index


def test_frequent_line_outside_the_block_is_kept(tmp_path, index_of):
    index = index_of([make_pdf(tmp_path / "a.pdf", stamped(roadmap_book(60, 10)))])
    assert index["Zorblax"] == {"book-1": ["34"]}


def test_rarer_block_is_kept(tmp_path, index_of):
    index = index_of([make_pdf(tmp_path / "a.pdf", stamped(roadmap_book(60, 20)))])
    assert index["Wexford"] == {"book-1": ["1", "21", "41"]}


def title_page(number: int) -> str:
    return (
        f"Grand Course of Snorkeling\nCopyright 2031 Pelwick Danto and Merribel Faust\n"
        f"Section {number}: {('Reefs', 'Currents', 'Wrecks')[number - 1]}\nWelcome to the course, section {number}!"
    )


def pointer_page(title: str) -> str:
    return f"Exercise: {title}\nPlease go to the exercise in the workbook.\nNotes about {title.lower()} follow here."


def test_near_identical_page_in_three_books_is_not_indexed(tmp_path, index_of):
    titles = ("Mapping Lagoons", "Tidal Charts", "Kelp Forests")
    books = [[title_page(n), pointer_page(titles[n - 1]), f"Quorzle on {titles[n - 1]}."] for n in (1, 2, 3)]
    index = index_of([make_pdf(tmp_path / f"b{n}.pdf", pages) for n, pages in enumerate(books, start=1)])
    assert not {"Pelwick", "Danto", "Merribel", "Faust", "2031", "Snorkeling"} & set(index)
    assert index["Lagoons"] == {"book-1": ["2", "3"]}
    assert index["Quorzle"] == {"book-1": ["3"], "book-2": ["3"], "book-3": ["3"]}
