"""Contact fields for individual study pages, separate from search and exports."""

import re

# Repository extraction uses explicitly listed investigators in these two sources.
# dbGaP's email column instead contains named authors from linked PubMed records.
PI_REPOSITORIES = {"MassIVE", "dbGaP"}
ADDRESS = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", re.ASCII)
MISSING = {
    "",
    "n/a",
    "n/a n/a",
    "na",
    "not provided",
    "not applicable",
    "not reported",
    "none",
    "unknown",
    "needs review",
    "nan",
    "[]",
}


def text(value):
    value = " ".join(str(value or "").split())
    return "" if value.casefold() in MISSING else value


def addresses(raw):
    """Preserve explicit name <address> pairs. Never zip independent lists."""
    result = []
    seen = set()
    for token in re.split(r"[,;]|\s+and\s+", text(raw)):
        name, bracket, address = token.strip().partition("<")
        if not bracket:
            address, name = name, ""
        elif not address.endswith(">"):
            continue
        else:
            address = address[:-1]
        address = address.strip()
        if not ADDRESS.fullmatch(address) or "@" in name:
            continue
        identity = (name.strip(), address.casefold())
        if identity not in seen:
            result.append({"name": name.strip(), "email": address})
            seen.add(identity)
    return result


def study_contacts(record):
    """Read only the designated repository and paper-review contact columns."""
    repository = record.get("database", "GEO")
    name = text(record.get("contact_name"))
    if repository == "GEO":
        # GEO uses First,Middle,Last, often with an empty middle name.
        name = text(re.sub(r",+", " ", name))
    organization = text(
        record.get("organization_name") or record.get("metadata", {}).get("Organization")
    )
    if organization == "厦门大学":
        # Official bilingual name, https://www.xmu.edu.cn/sdgl/smdxzc.htm
        organization = "Xiamen University (厦门大学)"
    role = "GEO contact" if repository == "GEO" else "Repository contact"
    if repository in PI_REPOSITORIES:
        role = "Principal investigators" if ";" in name else "Principal investigator"
    repo = addresses(record.get("email"))
    paper = addresses(record.get("supervisor_email"))
    author = text(record.get("supervisor_name"))
    # The paper review can use last authorship when correspondence is unspecified.
    # Names alone therefore do not establish a PI or corresponding author role.
    summary = " · ".join(filter(None, (name or author, organization)))
    return dict(
        name=name,
        role=role,
        organization=organization,
        summary=summary,
        emails=repo if repository != "dbGaP" else [],
        pubmed=repo if repository == "dbGaP" else [],
        author=author,
        paper_emails=paper,
        checks=record.get("contact_checks", []),
    )
