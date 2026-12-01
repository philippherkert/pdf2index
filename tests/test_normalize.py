from pdf2index.normalize import normalize_page


def test_ligatures_and_odd_hyphens_are_normalized():
    assert normalize_page("con\ufb01guration of the \ufb02ag sign\u2010on") == "configuration of the flag sign-on"


def test_soft_hyphen_disappears():
    assert normalize_page("authen\u00adtication") == "authentication"


def test_curly_apostrophe_contractions_are_resolved():
    assert normalize_page("Grimbleton\u2019s scanner doesn\u2019t stop") == "Grimbleton scanner does not stop"
