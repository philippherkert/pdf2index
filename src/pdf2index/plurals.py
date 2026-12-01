def singular_forms(word: str) -> list[str]:
    forms = [word[:-1]] if word.endswith("s") and not word.endswith("ss") else []
    if word.endswith("es"):
        forms.append(word[:-2])
    if word.endswith("ies"):
        forms.append(word[:-3] + "y")
    return forms


def singular_keys(key: str) -> list[str]:
    head, _, last = key.rpartition(" ")
    return [f"{head} {form}".strip() for form in singular_forms(last)]


def fold_plurals(keys: set[str]) -> dict[str, list[str]]:
    folded: dict[str, list[str]] = {}
    for key in sorted(keys):
        lemma = next((form for form in singular_keys(key) if form in keys), key)
        folded.setdefault(lemma, []).append(key)
    return folded
