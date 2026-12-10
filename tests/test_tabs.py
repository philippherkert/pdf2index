import pytest

from pdf2index.printout.tabs import DEFAULT_TABS, parse_tabs, section_of

LEITZ_1201 = [
    "A",
    "B",
    "CD",
    "E",
    "F",
    "G",
    "H",
    "IJ",
    "K",
    "L",
    "M",
    "NO",
    "PQ",
    "R",
    "S",
    "Sch",
    "St",
    "T-V",
    "W",
    "X-Z",
]


def test_default_tabs_are_the_20_tabs_of_the_owners_divider_as_printed():
    assert [tab.label for tab in parse_tabs(DEFAULT_TABS)] == LEITZ_1201


def test_a_run_of_capitals_is_a_range_written_without_a_dash():
    assert parse_tabs("A-B,CDE,F-Z")[1].letters == frozenset("CDE")


@pytest.mark.parametrize(
    ("term", "label"),
    [
        ("scan", "S"),
        ("Scheduler", "Sch"),
        ("SCHEMA", "Sch"),
        ("Stack", "St"),
        ("syslog", "S"),
        ("Iptables", "IJ"),
        ("jq", "IJ"),
        ("cat", "CD"),
        ("Unix", "T-V"),
        ("xz", "X-Z"),
        ("0day", "#"),
        ("Ärger", "A"),
        ("_init", "#"),
    ],
)
def test_terms_go_to_their_tab(term, label):
    assert section_of(term, parse_tabs(DEFAULT_TABS)) == label


@pytest.mark.parametrize(
    "spec",
    [
        "A-Y",
        "A-Z,M",
        "A-Z,",
        "A-Z,Z-A",
        "A-Z,Xyz-Q",
        "A-Z,1",
        "A-Z,Qu,Qu",
        "A-L,Sch,M-Z" + ",Ä",
        "A-C,ED,F-Z",
        "A-C,DF,E,G-Z",
    ],
)
def test_invalid_tab_lists_are_refused(spec):
    with pytest.raises(ValueError):
        parse_tabs(spec)


def test_a_prefix_tab_needs_a_letter_tab_for_its_initial():
    assert [tab.label for tab in parse_tabs("A-Z,Qu")] == ["A-Z", "Qu"]
