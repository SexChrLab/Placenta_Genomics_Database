"""Search individual, publicly listed researchers without indexing addresses."""

import re
import unicodedata
from functools import lru_cache

from study_contacts import PI_REPOSITORIES, study_contacts

# The review lists authors in given-name order, separated by commas or
# conjunctions. Repository names can instead contain "Surname, Given name".
LATIN = str.maketrans({"ß": "ss", "ı": "i", "ø": "o", "ł": "l", "đ": "d"})
AUTHORS = re.compile(r"\s*(?:;|,|\band\b|&)\s*", re.I)
CREDENTIALS = re.compile(r"(?:,\s*|\s+)(?:M\.?D|Ph\.?D|RN|Jr|Sr)\.?(?=\s*[,;]|$)", re.I)


def name_parts(value, authors=False):
    """Keep punctuation and credentials in the original text, outside search links."""
    remaining = value
    clean = CREDENTIALS.sub("", value)
    for name in AUTHORS.split(clean) if authors else clean.split(";"):
        name = re.sub(r"^(?:Dr|Prof)\.?\s+", "", name.strip(), flags=re.I)
        # One MassIVE field appends the academic department to the PI.
        name = re.split(r",\s*(?:School|Faculty|Department) of ", name, maxsplit=1)[0]
        if not name or "@" in name:
            continue
        prefix, actual, tail = remaining.partition(name)
        if actual:
            if prefix:
                yield prefix, False
            yield actual, True
            remaining = tail
    if remaining:
        yield remaining, False


def researchers(record):
    """Return (display name, source role) pairs, one person at a time."""
    people = study_contacts(record)
    role = "Principal investigator" if record.get("database") in PI_REPOSITORIES else people["role"]
    names = [(name, role) for name, person in name_parts(people["name"]) if person]
    role = "Paper contact" if people["paper_emails"] else "Paper author"
    if "name" in people["checks"]:
        role = "Paper author (unverified)"
    names.extend((name, role) for name, person in name_parts(people["author"], True) if person)
    names.extend((item["name"], "PubMed author") for item in people["pubmed"] if item["name"])
    return list(dict.fromkeys(names))


@lru_cache(maxsize=8192)
def words(value):
    # Keep in sync with static/researchers.js, including apostrophes in names.
    value = unicodedata.normalize("NFKD", value.lower().translate(LATIN))
    value = "".join(
        c for c in value if c not in "'’" and not unicodedata.category(c).startswith("M")
    )
    return tuple(re.findall(r"[^\W_]+", value))


def name_query(query):
    """Allow ordinary searches, 'Tuteja lab' and an explicit name-only query."""
    scope = re.match(r"^name:\s*", query, re.I)
    value = query[scope.end() :] if scope else query
    terms = [
        s
        for s in words(CREDENTIALS.sub("", value))
        if s not in {"dr", "prof", "lab", "labs", "laboratory"}
    ]
    if "@" in query or not any(len(s) > 1 for s in terms):
        terms = []
    # Reserve exact words before assigning an initial to a remaining token.
    return bool(scope), sorted(terms, key=lambda s: len(s) == 1)


def matches_name(name, terms):
    if not terms:
        return False
    parts = list(words(name))
    for term in terms:
        if term in parts:
            parts.remove(term)
        elif len(term) == 1:
            # Allow one omitted middle initial after two exact words.
            if not parts and len(terms) == 3 and len(terms[1]) > 1:
                return True
            prefix = next((part for part in parts if part.startswith(term)), None)
            if prefix is None:
                return False
            parts.remove(prefix)
        else:
            return False
    return True


def match_label(people, terms):
    for name, role in people:
        if matches_name(name, terms):
            return f"{name} · {role}"
    return None
