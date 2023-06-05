from pdf2index import keywords


def test_keyex_abbreviations():
    text = """test text ABC (alternate
    bicycle compressor). with CD(change david) and jo (joint or)"""
    kw = keywords.keyex_abbreviations(text)
    kw_exp = set(
        [
            "alternate bicycle compressor (ABC)",
            "CD (change david)",
            "change david (CD)",
            "ABC (alternate bicycle compressor)",
        ]
    )
    assert kw == kw_exp


def test_keyex_capitalized():
    text = """This is AN Abbreviation TEST. Will
    it WORK?"""
    kw = keywords.keyex_capitalized(text)
    kw_exp = set(["AN", "WORK", "TEST"])
    assert kw == kw_exp


wiki_pages = [
    """Single sign-on (SSO) is an authentication scheme that allows a user to 
log in with a single ID to any of several related, yet independent, software systems.
True single sign-on allows the user to log in once and access services without re-entering 
authentication factors.
""",
    """It should not be confused with same-sign on (Directory Server Authentication), often 
accomplished by using the Lightweight Directory Access Protocol (LDAP) and stored LDAP 
databases on (directory) servers.[1][2]
A simple version of single sign-on can be achieved over IP networks using cookies but 
only if the sites share a common DNS parent domain.[3]
""",
    """For clarity, a distinction is made between Directory Server Authentication (same-sign 
on) and single sign-on: Directory Server Authentication refers to systems requiring 
authentication for each application but using the same credentials from a directory 
server, whereas single sign-on refers to systems where a single authentication 
provides access to multiple applications by passing the authentication token 
seamlessly to configured applications.
""",
    """Conversely, single sign-off or single log-out (SLO) is the property whereby a single 
action of signing out terminates access to multiple software systems.
As different applications and resources support different authentication mechanisms, 
single sign-on must internally store the credentials used for initial authentication 
and translate them to the credentials required for the different mechanisms.
Other shared authentication schemes, such as OpenID and OpenID Connect, offer other 
services that may require users to make choices during a sign-on to a resource, but 
can be configured for single sign-on if those other services (such as user consent) 
are disabled.[4] An increasing number of federated social logons, like Facebook 
Connect, do require the user to enter consent choices upon first registration with a 
new resource, and so are not always single sign-on in the strictest sense.""",
]

wikitext = " ".join(wiki_pages)


def test_keyex_keybert_single():
    kw = keywords.keyex_keybert_single(wikitext)
    kw_exp = {
        'connect',
        'logons',
        'shared',
        'dns',
        'configured',
        'signing',
        'domain',
        'access',
        'sso',
        'openid',
        'server',
        'sign',
        'authentication',
        'single',
        'consent',
    }
    assert kw == kw_exp


def test_keyex_keybert_double():
    kw = keywords.keyex_keybert_double(wikitext)
    kw_exp = {
        'sso authentication',
        'different authentication',
        'shared authentication',
        'single authentication',
        'sign sso',
    }
    assert kw == kw_exp


def test_extract_keywords_from_text():
    kw = keywords.extract_keywords_from_text(wikitext)
    kw_exp = {
        'authentication same_sign',
        'DNS',
        'logons',
        'access',
        'single',
        'sign_on',
        'single sign_on',
        'sso authentication',
        'same_sign',
        'sign_on sso',
        'LDAP',
        'connect',
        'SLO',
        'consent',
        'sso',
        'signing',
        'log_out',
        'openid',
        'sign_off',
        'domain',
        'single authentication',
        'SSO',
        'IP',
        'ID',
        'authentication',
        'shared',
    }
    assert kw == kw_exp


def test_extract_keywords_from_text_list():
    kw = keywords.extract_keywords_from_text_list(wiki_pages)
    kw_exp = {
        'access': {0, 1, 2, 3},
        'allows': {0},
        'authentication': {0, 1, 2, 3},
        'authentication same_sign': {2},
        'authentication scheme': {0},
        'clarity': {2},
        'common': {1},
        'common dns': {1},
        'configured': {2},
        'confused same_sign': {1},
        'connect': {3},
        'consent': {3},
        'cookies': {1},
        'credentials': {3},
        'directory': {1, 2},
        'distinction': {2},
        'DNS': {1},
        'dns': {1},
        'dns parent': {1},
        'domain': {1},
        'ID': {0, 3},
        'id': {0},
        'independent': {0},
        'IP': {1},
        'ip': {1},
        'LDAP': {1},
        'ldap': {1},
        'log': {0},
        'log_out': {3},
        'log_out slo': {3},
        'logons': {3},
        'multiple': {2},
        'networks': {1},
        'openid': {3},
        're_entering': {0},
        'refers': {2},
        'requiring': {2},
        'same_sign': {1, 2},
        'same_sign directory': {1},
        'same_sign single': {2},
        'scheme': {0},
        'server': {1, 2},
        'server authentication': {2},
        'server single': {2},
        'servers': {1},
        'services': {0},
        'shared': {3},
        'shared authentication': {3},
        'sign_off': {3},
        'sign_off single': {3},
        'sign_on': {0, 1, 2, 3},
        'sign_on allows': {0},
        'sign_on sso': {0},
        'signing': {3},
        'single': {0, 1, 2},
        'single authentication': {2},
        'single sign_off': {3},
        'single sign_on': {0, 1, 3},
        'SLO': {3},
        'slo': {3},
        'software': {0},
        'SSO': {0},
        'sso': {0},
        'sso authentication': {0},
        'systems': {0, 2},
        'user': {0, 3},
        'users': {3},
        'using': {2},
    }
    assert kw == kw_exp
