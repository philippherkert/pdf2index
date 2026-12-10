from pdf2index import Settings, build_index
from tests.conftest import PLAIN, sources
from tests.pdfs import filler, make_pdf


def test_word_broken_by_a_hyphen_at_line_end_is_found(tmp_path, index_of):
    pages = [*filler(3), "The deauthenti-\ncation frame kicks clients.", "Every deauthentication is logged."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["deauthentication"] == {"book-1": ["4", "5"]}


def test_real_hyphenated_compound_survives_a_line_break(tmp_path, index_of):
    pages = ["Use single sign-on for the portal.", "The portal supports sign-\non with tokens."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert "signon" not in {term.lower() for term in index}


def test_abbreviation_definition_yields_both_directions_on_all_pages(tmp_path, index_of):
    pages = [
        "Nothing here.",
        "The Lightweight Directory Access Protocol (LDAP) stores entries.",
        "Query LDAP with a filter.",
        "A lightweight directory access protocol server answers.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["Lightweight Directory Access Protocol (LDAP)"] == {"book-1": ["2", "3", "4"]}
    assert index["LDAP (Lightweight Directory Access Protocol)"] == {"book-1": ["2", "3", "4"]}
    assert index["LDAP"] == {"book-1": ["2", "3"]}


def test_short_form_first_definition_is_recognised(tmp_path, index_of):
    pages = ["Check the IOC (indicator of compromise) list.", "Another IOC found."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["IOC (indicator of compromise)"] == {"book-1": ["1", "2"]}
    assert index["indicator of compromise (IOC)"] == {"book-1": ["1", "2"]}


def test_parenthesis_that_is_no_definition_yields_no_abbreviation(tmp_path, index_of):
    pages = ["The tool SMB (see below) is old.", "Then Mimikatz (2014) appeared."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not any("(" in term for term in index)


def test_common_english_word_is_dropped_and_rare_one_kept(tmp_path, index_of):
    pages = ["The house has a window and Kerberoasting happens.", "Another house."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert "house" not in index
    assert "window" not in index
    assert "Kerberoasting" in index


def test_rarity_threshold_is_a_setting(tmp_path, index_of):
    pages = ["The house has a window.", "Another house."]
    loose = Settings(page_offset=0, max_page_share=1.0, cache=False, max_zipf=7.0, drop_thin=False)
    assert "house" in index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=loose)


def test_acronym_is_kept_even_when_common(tmp_path, index_of):
    pages = ["Configure the VPN and the DNS server.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["VPN"] == {"book-1": ["1"]}
    assert index["DNS"] == {"book-1": ["1"]}


def test_acronym_that_spells_a_common_word_matches_case_sensitively(tmp_path, index_of):
    pages = ["Spoof the MAC address.", "A mac and cheese dinner."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["MAC"] == {"book-1": ["1"]}
    assert "mac" not in index


def test_capitalised_function_word_is_no_acronym(tmp_path, index_of):
    pages = ["READ THE MANUAL AND IT WORKS.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"THE", "AND", "IT", "the", "and", "it"} & set(index)


def test_technical_tokens_are_kept_on_exact_pages(tmp_path, index_of):
    pages = [
        "Run nmap -sV against the host.",
        "Read /etc/passwd and C:\\Windows\\System32\\config\\SAM today.",
        "Event ID 4624 means a logon. Port 445/tcp is open.",
        "The file is weak. See ntds.dit and sAMAccountName.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["-sV"] == {"book-1": ["1"]}
    assert index["/etc/passwd"] == {"book-1": ["2"]}
    assert index["C:\\Windows\\System32\\config\\SAM"] == {"book-1": ["2"]}
    assert index["4624"] == {"book-1": ["3"]}
    assert index["445/tcp"] == {"book-1": ["3"]}
    assert index["ntds.dit"] == {"book-1": ["4"]}
    assert index["sAMAccountName"] == {"book-1": ["4"]}


def test_moderately_common_word_on_too_many_pages_keeps_only_its_top_pages(tmp_path, index_of):
    pages = [f"The proxy page {i}." for i in range(4)] + filler(6)
    path = make_pdf(tmp_path / "a.pdf", pages)
    strict = Settings(page_offset=0, max_page_share=0.3, share_floor_pages=0, top_pages=2, cache=False, drop_thin=False)
    loose = Settings(page_offset=0, max_page_share=0.5, share_floor_pages=0, top_pages=2, cache=False, drop_thin=False)
    assert len(index_of([path], settings=strict)["proxy"]["book-1"]) == 2
    assert len(index_of([path], settings=loose)["proxy"]["book-1"]) == 4


def test_term_on_few_pages_survives_the_share_limit_in_a_small_corpus(tmp_path, index_of):
    pages = [f"Mimikatz page {i}." for i in range(4)] + filler(6)
    settings = Settings(page_offset=0, max_page_share=0.3, share_floor_pages=4, cache=False)
    assert "Mimikatz" in index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=settings)


def test_recurring_rare_phrase_gets_its_own_entry(tmp_path, index_of):
    pages = ["An unconstrained delegation attack.", "Nothing.", "Abuse unconstrained delegation again."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["unconstrained delegation"] == {"book-1": ["1", "3"]}


def test_phrase_does_not_match_across_punctuation(tmp_path, index_of):
    pages = [
        "An unconstrained delegation attack.",
        "It is unconstrained. Delegation follows.",
        "unconstrained delegation",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["unconstrained delegation"] == {"book-1": ["1", "3"]}


def test_plural_is_merged_into_singular(tmp_path, index_of):
    pages = ["One honeypot.", "Two honeypots.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["honeypot"] == {"book-1": ["1", "2"]}
    assert "honeypots" not in index


def test_entries_are_sorted_case_insensitively(tmp_path):
    pages = ["zeroconf Mimikatz bloodhound Ansible kerberoasting"]
    text = build_index(sources([make_pdf(tmp_path / "a.pdf", pages)]), settings=PLAIN).to_text()
    terms = [line.split(":")[0] for line in text.splitlines()]
    assert terms == sorted(terms, key=str.lower)
    assert len(terms) >= 4


def test_short_form_repeated_inside_its_parenthesis_is_no_definition(tmp_path, index_of):
    pages = ["Use LDAP (LDAP v3 only) here.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not any("(" in term for term in index)


def test_plural_phrase_is_merged_into_singular(tmp_path, index_of):
    pages = ["A kerberos ticket here.", "Many kerberos tickets.", "Nothing.", "Two kerberos tickets."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["kerberos ticket"] == {"book-1": ["1", "2", "4"]}
    assert "kerberos tickets" not in index


def test_fragments_of_a_defined_long_form_get_no_entry(tmp_path, index_of):
    pages = [
        "The Local Security Authority Subsystem Service (LSASS) runs.",
        "Dump the Local Security Authority Subsystem Service memory.",
        "Local Security Authority Subsystem Service again.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    long_form = "local security authority subsystem service"
    fragments = [term for term in index if " " in term and "(" not in term and term.lower() in long_form]
    assert fragments == []
    assert index["LSASS (Local Security Authority Subsystem Service)"] == {"book-1": ["1", "2", "3"]}


def test_hyphenated_compound_keeps_its_hyphen(tmp_path, index_of):
    pages = ["Users must re-authenticate often.", "They re-authenticate daily.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["re-authenticate"] == {"book-1": ["1", "2"]}
    assert "re authenticate" not in index


def test_acronym_is_not_merged_as_a_plural(tmp_path, index_of):
    pages = ["The DN of the entry.", "Resolve it with DNS.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["DN"] == {"book-1": ["1"]}
    assert index["DNS"] == {"book-1": ["2"]}


def test_definition_on_too_many_pages_keeps_only_its_top_pages(tmp_path, index_of):
    pages = [
        "The Lightweight Directory Access Protocol (LDAP) stores.",
        *[f"LDAP {word}." for word in ("bind", "search", "modify", "delete", "compare")],
    ]
    pages += ["A lightweight directory access protocol server.", *filler(3)]
    settings = Settings(page_offset=0, max_page_share=0.5, share_floor_pages=0, top_pages=3, cache=False)
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=settings)
    assert len(index["LDAP (Lightweight Directory Access Protocol)"]["book-1"]) == 3


def test_long_form_is_not_listed_twice_when_its_definition_is_kept(tmp_path, index_of):
    pages = [
        "The Lightweight Directory Access Protocol (LDAP) stores.",
        "Query LDAP.",
        "Lightweight directory access protocol.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert "Lightweight Directory Access Protocol (LDAP)" in index
    assert "Lightweight Directory Access Protocol" not in index


def test_definition_inside_parenthesis_ends_at_a_comma(tmp_path, index_of):
    pages = ["Use LDAPS (LDAP over TLS/SSL, see below) for safety.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["LDAPS (LDAP over TLS/SSL)"] == {"book-1": ["1"]}


def test_urls_get_no_entry_but_hostnames_do(tmp_path, index_of):
    pages = ["See https://tools.example.org/html/rfc4511 for details.", "Browse ldapwiki.com later."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if "://" in term]
    assert index["ldapwiki.com"] == {"book-1": ["2"]}


def test_contractions_leave_no_word_stumps(tmp_path, index_of):
    pages = ["The scanner doesn't stop and ISN'T slow.", "Grimbleton's proxy works.", "Grimbleton's again."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not {"doesn", "isn", "doesn't"} & {term.lower() for term in index}
    assert index["Grimbleton"] == {"book-1": ["2", "3"]}


def test_letter_o_used_as_a_bullet_is_not_glued_to_the_word(tmp_path, index_of):
    pages = ["Options:\noZorblatt username checks\noFrimble password checks", "Zorblatt and Frimble."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert not [term for term in index if term.startswith(("oZ", "oF"))]
    assert index["Zorblatt"] == {"book-1": ["1", "2"]}


def test_percent_encoded_payloads_and_long_blobs_get_no_entry(tmp_path, index_of):
    payload = "%3Cscript%3Ealert%2842%29%3B%3C%2Fscript%3E"
    blob = "QKMJUW4OTYHIZDUMR2MJUW4ORPMJUW4ORPOVZXEL3TMJUW4L3ON5WG6Z3JNYFHG"
    path = "/opt/lists/discovery/filename-dirname-bruteforce/small-directories-lowercase.txt"
    pages = [f"Send {payload} or %00 or %2e%2e%2f now.", f"Decode {blob} first.", f"Use {path} and ../../etc/passwd."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert payload not in index
    assert blob not in index
    assert index["%00"] == {"book-1": ["1"]}
    assert index["%2e%2e%2f"] == {"book-1": ["1"]}
    assert index[path] == {"book-1": ["3"]}
    assert index["../../etc/passwd"] == {"book-1": ["3"]}


SENTENCES = ["The proxy intercepts traffic silently.", "Later the proxy intercepts traffic silently again."]
VERB_OR_ADVERB = {"intercepts", "silently", "later", "again"}


def phrases_in(index: dict) -> list[list[str]]:
    return [term.lower().split() for term in index if " " in term and "(" not in term]


def test_phrase_neither_starts_nor_ends_on_a_verb_or_adverb(tmp_path, index_of):
    phrases = phrases_in(index_of([make_pdf(tmp_path / "a.pdf", SENTENCES)]))
    assert ["proxy", "intercepts", "traffic"] in phrases
    assert not [words for words in phrases if {words[0], words[-1]} & VERB_OR_ADVERB]


def test_phrase_boundaries_are_unchecked_without_tagging(tmp_path, index_of):
    settings = Settings(page_offset=0, max_page_share=1.0, cache=False, tag_phrases=False)
    phrases = phrases_in(index_of([make_pdf(tmp_path / "a.pdf", SENTENCES)], settings=settings))
    assert [words for words in phrases if words[-1] == "silently"]


def test_recurring_phrase_of_common_words_is_kept(tmp_path, index_of):
    pages = ["Never log sensitive data here.", "Nothing.", "Encrypt sensitive data at rest."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["sensitive data"] == {"book-1": ["1", "3"]}


def test_phrase_does_not_begin_with_a_pointing_word(tmp_path, index_of):
    pages = [
        "Open the next proxy chain.",
        "Then the next proxy chain.",
        "Several requests failed.",
        "Several requests.",
    ]
    phrases = phrases_in(index_of([make_pdf(tmp_path / "a.pdf", pages)]))
    assert ["proxy", "chain"] in phrases
    assert not [words for words in phrases if words[0] in {"next", "several"}]


def test_words_inside_paths_and_file_names_are_entries(tmp_path, index_of):
    pages = ["Load /opt/Quazbinpro/settings.json now.", "Nothing.", "Edit C:\\Quazbinpro\\run.bat later."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["/opt/Quazbinpro/settings.json"] == {"book-1": ["1"]}
    assert index["Quazbinpro"] == {"book-1": ["1", "3"]}


def test_singular_joins_its_rare_plural(tmp_path, index_of):
    pages = ["Two breaches happened.", "One breach happened.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["breach"] == {"book-1": ["1", "2"]}


def test_fragment_of_a_long_form_used_on_its_own_gets_an_entry(tmp_path, index_of):
    pages = [
        "The Remote Code Execution (RCE) bug.",
        "Remote code execution again.",
        "Achieve code execution quickly.",
        "Stable code execution matters.",
    ]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["code execution"] == {"book-1": ["1", "2", "3", "4"]}


def test_phrase_joins_its_rarer_plural(tmp_path, index_of):
    pages = ["Check the status codes here.", "One status code there.", "Nothing."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["status code"] == {"book-1": ["1", "2"]}


def test_phrase_repeating_a_word_gets_no_entry(tmp_path, index_of):
    pages = ["Zorblatt Quazbin\nZorblatt Quazbin explained.", "Zorblatt Quazbin\nZorblatt Quazbin again."]
    phrases = phrases_in(index_of([make_pdf(tmp_path / "a.pdf", pages)]))
    assert ["zorblatt", "quazbin"] in phrases
    assert not [words for words in phrases if len(set(words)) < len(words)]


def test_file_name_inside_a_path_is_found_under_its_own_entry(tmp_path, index_of):
    pages = ["Read zorb.log in the folder.", "Then open /var/log/quux/zorb.log again.", "Open /var/log/quux/ now."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["zorb.log"] == {"book-1": ["1", "2"]}


def test_json_records_yield_their_file_names_and_no_glued_phrases(tmp_path, index_of):
    record = 'zorb.log:{"ts":1672896060.7,"uid":"Cx","quux_field":"value"}'
    pages = [f"{record}\n{record}", f"{record}\n{record}"]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["zorb.log"] == {"book-1": ["1", "2"]}
    assert index["quux_field"] == {"book-1": ["1", "2"]}
    assert not [term for term in index if term.lower().startswith("zorb log")]


def test_long_acronym_of_a_common_word_is_kept_when_it_recurs(tmp_path, index_of):
    nouns = ["apples", "rivers", "towers", "lanterns", "meadows", "harbors", "violins", "kettles", "ladders", "mirrors"]
    pages = [f"The browser opened HTTPS to fetch {noun}." for noun in nouns] + ["WARNING: read this first."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)], settings=PLAIN)
    assert len(index["HTTPS"]["book-1"]) == 10
    assert "WARNING" not in index


def test_protocol_versions_are_technical_tokens(tmp_path, index_of):
    pages = ["Browsers speak HTTP/2 to the server.", "Old clients use HTTP/1.1 instead."]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert index["HTTP/2"] == {"book-1": ["1"]}
    assert index["HTTP/1.1"] == {"book-1": ["2"]}


def test_fairly_common_word_on_one_page_gets_no_entry_but_on_two_pages_does(tmp_path, index_of):
    pages = ["The plan was convoluted.", "The firewall logs are dormant.", "Dormant accounts again.", *filler(3)]
    index = index_of([make_pdf(tmp_path / "a.pdf", pages)])
    assert "convoluted" not in index
    assert index["dormant"] == {"book-1": ["2", "3"]}
