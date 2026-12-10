import json

import pytest

from tools.evaluate import (
    Judgments,
    RecallItem,
    blind_batch,
    combined_score,
    entry_keys,
    junk_rate,
    parse_entries,
    printed_pages,
    recall_of,
    sample_terms,
    score_table,
)

INDEX = """\
Kerberos: 1(4, 5) | 2(9)
kerberos: 3(1)
TGT (ticket granting ticket): 1(7)
 cipher suites: 2(3)
a: b: 1(2)
"""


def test_parse_keeps_terms_with_colons_and_strips_edges():
    entries = parse_entries(INDEX)
    assert [entry.term for entry in entries] == [
        "Kerberos",
        "kerberos",
        "TGT (ticket granting ticket)",
        "cipher suites",
        "a: b",
    ]
    assert entries[0].pages == {(1, "4"), (1, "5"), (2, "9")}


def test_parse_refuses_a_malformed_line():
    with pytest.raises(ValueError, match="line 1"):
        parse_entries("no pages here\n")


def test_keys_fold_case_plurals_and_both_halves_of_a_definition():
    assert "kerberos" in entry_keys("Kerberos")
    assert "cipher suite" in entry_keys("cipher suites")
    assert {"tgt", "ticket granting ticket"} <= entry_keys("TGT (ticket granting ticket)")
    assert "policy" in entry_keys("policies")


def test_keys_do_not_strip_an_s_that_is_part_of_the_word():
    assert "dn" not in entry_keys("DNS")
    assert "dns" in entry_keys("DNS")


def item(term, book, page, *also):
    return RecallItem(term, tuple(also), book, str(page))


def test_recall_counts_pairs_and_unions_case_variants():
    entries = parse_entries(INDEX)
    items = [item("kerberos", 3, 1), item("Kerberos", 1, 4), item("Kerberos", 1, 99)]
    result = recall_of(entries, items)
    assert result.pairs == pytest.approx(2 / 3)
    assert result.found == 1.0


def test_recall_accepts_singular_query_for_plural_entry_and_alternatives():
    entries = parse_entries(INDEX)
    items = [item("cipher suite", 2, 3), item("ticket granting tickets", 1, 7), item("TGS", 1, 7, "TGT")]
    assert recall_of(entries, items).pairs == 1.0


def test_recall_found_counts_a_term_listed_elsewhere():
    entries = parse_entries(INDEX)
    result = recall_of(entries, [item("Kerberos", 6, 1), item("NTLM", 1, 1)])
    assert result.pairs == 0.0
    assert result.found == 0.5


def test_recall_does_not_match_a_longer_entry():
    assert recall_of(parse_entries("Kerberos ticket: 1(4)\n"), [item("Kerberos", 1, 4)]).pairs == 0.0


def test_sample_is_seeded_capped_and_shared_between_variants():
    terms = [f"t{n}" for n in range(500)]
    first = sample_terms(terms, 150, 7)
    assert first == sample_terms(list(reversed(terms)), 150, 7)
    assert first != sample_terms(terms, 150, 8)
    assert len(set(first)) == 150
    assert set(sample_terms(terms[:10], 150, 7)) == set(terms[:10])
    subset = terms[:250]
    assert set(first) & set(subset) <= set(sample_terms(subset, 150, 7))


def test_junk_rate_counts_borderline_half_and_reports_unjudged():
    judgments = Judgments({"a": "useful", "b": "junk", "c": "borderline"})
    rate, missing = junk_rate(["a", "b", "c", "d"], judgments)
    assert rate == pytest.approx(1.5 / 3)
    assert missing == ["d"]


def test_judgments_refuse_unknown_verdicts():
    with pytest.raises(ValueError, match="maybe"):
        Judgments({"a": "maybe"})


def test_blind_batch_hides_variants_and_skips_judged_terms():
    samples = {"v1": ["a", "b"], "v2": ["b", "c"]}
    batch = blind_batch(samples, Judgments({"a": "junk"}), seed=1)
    assert sorted(batch) == ["b", "c"]


def test_printed_pages_wrap_long_lines():
    assert printed_pages("x\n" * 65, width=95, lines_per_page=65) == 1.0
    assert printed_pages("y" * 190 + "\n", width=95, lines_per_page=65) == pytest.approx(2 / 65)


def test_combined_score_is_weighted_harmonic_mean():
    assert combined_score(0.5, 0.5, beta=1) == pytest.approx(0.5)
    assert combined_score(1.0, 0.0, beta=1) == 0.0
    assert combined_score(0.9, 0.5, beta=2) > combined_score(0.5, 0.9, beta=2)


def test_score_table_from_files(tmp_path):
    index = tmp_path / "a.txt"
    index.write_text(INDEX)
    recall = tmp_path / "recall.json"
    recall.write_text(json.dumps({"pages": [{"book": 1, "page": 4, "terms": [{"term": "kerberos", "also": []}]}]}))
    junk = tmp_path / "junk.json"
    junk.write_text(json.dumps({"judgments": {entry.term: "useful" for entry in parse_entries(INDEX)}}))
    rows = score_table({"a": index}, recall, junk, sample=2, seed=3)
    assert rows[0]["variant"] == "a"
    assert rows[0]["recall"] == 1.0
    assert rows[0]["entries"] == 5
