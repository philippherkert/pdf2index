from pdf2index import Settings
from tests.pdfs import filler, make_pdf

TOPICS = ["apples", "rivers", "towers", "lanterns", "meadows", "harbors", "violins"]


def varied(template: str, count: int) -> list[str]:
    return [template.format(topic=topic) for topic in TOPICS[:count]]


def test_rare_two_letter_word_on_several_pages_gets_an_entry(tmp_path, index_of):
    pages = [*varied("Pipe the {topic} through zq.", 5), "Use qz once.", "And qz twice."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["zq"] == {"book-1": ["1", "2", "3", "4", "5"]}
    assert "qz" not in index


def test_two_character_hex_byte_gets_no_entry(tmp_path, index_of):
    pages = [f"The byte 2f follows on line {i}." for i in range(6)]
    assert "2f" not in index_of([make_pdf(tmp_path / "a.pdf", pages)])


def test_two_character_token_only_in_data_lines_gets_no_entry(tmp_path, index_of):
    hexes = ["c9", "4e", "b8", "1f", "d1", "ff", "7e", "aa"]
    pages = [" ".join(hexes[i:] + hexes[:i]) for i in range(6)]
    pages += varied("The beacon talks to its q7 server about {topic}.", 5)
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"c9", "b8", "d1", "C9"} & set(index)
    assert len(index["q7"]["book-1"]) == 5


def test_digit_first_capitalised_pair_gets_no_entry(tmp_path, index_of):
    pages = varied("The code 1E marks the {topic} in a list.", 6)
    assert "1E" not in index_of([make_pdf(tmp_path / "a.pdf", pages)])


def test_rare_word_on_many_pages_survives_the_share_limit(tmp_path, index_of):
    pages = varied("Zorblatt counts {topic}.", 6) + filler(4)
    settings = Settings(page_offset=0, max_page_share=0.3, share_floor_pages=0, cache=False)
    assert index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=settings)["Zorblatt"]["book-1"] == [
        str(n) for n in range(1, 7)
    ]


def test_acronym_on_many_pages_survives_the_share_limit(tmp_path, index_of):
    pages = varied("The DNS lookup of {topic}.", 6) + filler(4)
    settings = Settings(page_offset=0, max_page_share=0.3, share_floor_pages=0, cache=False)
    assert "DNS" in index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=settings)


def test_acronym_of_a_common_word_on_many_pages_keeps_only_its_top_pages(tmp_path, index_of):
    pages = varied("The ID of the {topic} is shown.", 6) + filler(4)
    settings = Settings(page_offset=0, max_page_share=0.3, share_floor_pages=0, top_pages=2, cache=False)
    assert len(index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=settings)["ID"]["book-1"]) == 2


def test_unbalanced_shell_fragments_get_no_entry(tmp_path, index_of):
    pages = ["Run awk '{print $4,$7}'| sort on $infile now.", "Then awk '{$1=strftime(\"%F\", $1)}' again."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if term.count("'") % 2 or term.count('"') % 2 or "|" in term]
    assert not [term for term in index if term.count("(") != term.count(")")]
    assert not [term for term in index if term.count("{") != term.count("}")]
    assert index["$infile"] == {"book-1": ["1"]}


def test_neither_a_guid_nor_its_pieces_get_an_entry(tmp_path, index_of):
    guid = "3f2504e0-4f89-11d3-9a0c-0305e82c3301"
    pages = [f"Zorblatt session {guid} started.", "Key 7C9E6679-7425-40DE-944B-E07FC1F90AE7 stored."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    pieces = {"3f2504e0", "4f89", "11d3", "9a0c", "0305e82c3301", "7425", "40de", "944b", "e07fc1f90ae7"}
    assert not pieces & {term.lower() for term in index}
    assert not {guid, "7C9E6679-7425-40DE-944B-E07FC1F90AE7"} & set(index)
    assert index["Zorblatt"] == {"book-1": ["1"]}


def test_percent_encoded_path_yields_its_words_not_escape_fragments(tmp_path, index_of):
    pages = ["Request /view?f=%252Fhome%252Fzorblatt%252Fnotes now.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if term.lower().startswith(("252", "2f"))]
    assert index["zorblatt"] == {"book-1": ["1"]}


def test_footnote_digit_glued_to_a_word_is_dropped(tmp_path, index_of):
    pages = [
        "The Zorblatt2 method is fast.\n2. https://example.org/zorb",
        "Read the tutorial3 first.\n3. https://example.org/tut",
        "Hash with sha1 and python3.\n1. https://example.org/hash",
        "Zorblatt again.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"zorblatt2", "tutorial3"} & {term.lower() for term in index}
    assert index["Zorblatt"] == {"book-1": ["1", "4"]}
    assert index["sha1"] == {"book-1": ["3"]}
    assert index["python3"] == {"book-1": ["3"]}


def test_word_with_a_digit_but_no_footnote_list_keeps_its_digit(tmp_path, index_of):
    pages = ["Facility quazlocal3 differs from quazlocal here.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["quazlocal3"] == {"book-1": ["1"]}


def test_case_variants_of_a_technical_token_merge_into_the_frequent_spelling(tmp_path, index_of):
    pages = [
        "Open C:\\Zorb\\File.exe here.",
        "Open C:\\Zorb\\File.exe again.",
        "Open c:\\zorb\\file.exe there.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["C:\\Zorb\\File.exe"] == {"book-1": ["1", "2", "3"]}
    assert "c:\\zorb\\file.exe" not in index


def test_flags_differing_in_case_stay_apart(tmp_path, index_of):
    pages = ["Run zorb -v for verbose.", "Run zorb -V for the version."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["-v"] == {"book-1": ["1"]}
    assert index["-V"] == {"book-1": ["2"]}


def test_number_with_a_context_word_is_indexed_alone_and_as_a_phrase(tmp_path, index_of):
    pages = ["Open port 8100 now.", "2 8100 17 33", "Look for event ID 4624 here.", "4624 0 12 7"]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["8100"] == {"book-1": ["1", "2"]}
    assert index["port 8100"] == {"book-1": ["1"]}
    assert index["4624"] == {"book-1": ["3", "4"]}
    assert index["event ID 4624"] == {"book-1": ["3"]}


def test_number_followed_by_a_context_word_is_no_phrase(tmp_path, index_of):
    pages = ["Frame of 1514 bytes and 001 TCP seen in the capture.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"1514 bytes", "001 TCP"} & set(index)


def test_number_in_a_sentence_is_kept_and_number_in_data_lines_is_not(tmp_path, index_of):
    pages = ["Look for 4671 in the security log of the host.", "1320 126654 0x1f 44 2210\n9 8812 77 3 51900 22"]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["4671"] == {"book-1": ["1"]}
    assert not {"1320", "126654", "8812", "51900"} & set(index)


def test_time_fragments_get_no_entry_but_addresses_and_sizes_do(tmp_path, index_of):
    pages = ["At 12Z and after 1297s it ended.", "Use 10.1.2.30 and 128-bit keys."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"12Z", "1297s"} & set(index)
    assert index["10.1.2.30"] == {"book-1": ["2"]}
    assert index["128-bit"] == {"book-1": ["2"]}


def test_hyphenated_compound_is_judged_like_a_phrase(tmp_path, index_of):
    pages = ["Check the Message-ID header first.", "Nothing."]
    assert index_of([make_pdf(tmp_path / "a.pdf", pages)])["Message-ID"] == {"book-1": ["1"]}


def test_protocol_before_port_is_a_technical_token(tmp_path, index_of):
    pages = ["Port TCP/5985 is open and 445/tcp too.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["TCP/5985"] == {"book-1": ["1"]}
    assert index["445/tcp"] == {"book-1": ["1"]}


HASHES = [
    "5f4dcc3b5aa765d61d8327deb882cf99",
    "da39a3ee5e6b4b0d3255bfef95601890afd80709",
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "0x00ab00cd00ef0012",
]
ENCODED_IDS = ["Qx7fK2pL9mZ4tR8wB3", "9fHq2LmX7tPz4Kd8Wn1Y", "QWxhZGRpbjpvcGVuIHNlc2FtZQ", "SGVsbG8gV29ybGQhIQ=="]
NAMED = ["secp256r1", "ZorbProxy2", "Win7ZorbFighter", "sAMAccountName", "zorbminer1"]


def test_hashes_and_encoded_ids_get_no_entry_but_named_tokens_do(tmp_path, index_of):
    pages = [f"The analyst saw {token} in the log of the host." for token in HASHES + ENCODED_IDS + NAMED]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {token.lower() for token in HASHES + ENCODED_IDS} & {term.lower() for term in index}
    assert set(NAMED) <= set(index)


def test_quoted_printable_runs_get_no_entry(tmp_path, index_of):
    pages = ["Subject =F0=9F=87=AB=F0=9F=87=B7= arrived for the user.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if "=F0" in term]


def test_percent_escaped_path_gets_no_entry_but_its_words_and_bare_escapes_do(tmp_path, index_of):
    pages = ["Open %5cProgram%5cZorbservice%5cagent.exe here.", "Send %00 or %2e%2e%2f to the server."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if "%5c" in term.lower()]
    assert index["Zorbservice"] == {"book-1": ["1"]}
    assert index["%00"] == {"book-1": ["2"]}
    assert index["%2e%2e%2f"] == {"book-1": ["2"]}


def test_well_known_port_after_a_port_word_is_a_phrase_but_other_small_numbers_are_not(tmp_path, index_of):
    pages = ["The client connects on TCP port 21 first.", "Mail goes to port 25 there.", "See version 2 and code 7."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["TCP port 21"] == {"book-1": ["1"]}
    assert index["port 21"] == {"book-1": ["1"]}
    assert index["port 25"] == {"book-1": ["2"]}
    assert not {"version 2", "code 7", "21", "25"} & set(index)
