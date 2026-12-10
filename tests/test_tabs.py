import pytest

from pdf2index.printout.tabs import DEFAULT_TABS, parse_tabs, section_of


def test_default_tabs_are_the_alphabet_with_sch_and_st_after_s():
    labels = [tab.label for tab in parse_tabs(DEFAULT_TABS)]
    assert labels == [*"ABCDEFGHIJKLMNOPQRS", "Sch", "St", *"TUVWXYZ"]


def test_the_owners_divider_parses():
    spec = "A,B,C,D,E,F,G,H,I-J,K,L,M,N,O,P-Q,R,S,Sch,St,T,U-V,W,X-Z"
    assert len(parse_tabs(spec)) == 23


@pytest.mark.parametrize(
    ("term", "label"),
    [
        ("scan", "S"),
        ("Scheduler", "Sch"),
        ("SCHEMA", "Sch"),
        ("Stack", "St"),
        ("syslog", "S"),
        ("Iptables", "I-J"),
        ("jq", "I-J"),
        ("xz", "X-Z"),
        ("0day", "#"),
        ("_init", "#"),
    ],
)
def test_terms_go_to_their_tab(term, label):
    tabs = parse_tabs("A,B,C,D,E,F,G,H,I-J,K,L,M,N,O,P-Q,R,S,Sch,St,T,U-V,W,X-Z")
    assert section_of(term, tabs) == label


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
    ],
)
def test_invalid_tab_lists_are_refused(spec):
    with pytest.raises(ValueError):
        parse_tabs(spec)


def test_a_prefix_tab_needs_a_letter_tab_for_its_initial():
    assert [tab.label for tab in parse_tabs("A-Z,Qu")] == ["A-Z", "Qu"]
