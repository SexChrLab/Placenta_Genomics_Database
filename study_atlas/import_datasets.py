"""Build five non-GEO catalogs from the reviewed workbook and source coverage.

The reviewed sheets include the original metadata. Optionally check an independent
copy for differences before importing. Use full accessions including dbGaP versions.
"""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from atlas_config import CATALOG_PATH, PROJECT
from study_contacts import addresses, text

SOURCE_COVERAGE = PROJECT / "data" / "source_coverage.csv"


# The combined metadata sheet still labels every accession as a GEO series.
# Drive text readbacks omit the tab names. Verify the accession namespace on
# every row, including the version suffix for dbGaP.
REPOSITORIES = {
    "MassIVE": ("massive", r"MSV\d+", "https://massive.ucsd.edu/ProteoSAFe/dataset.jsp?accession="),
    "dbGaP": (
        "dbgap",
        r"phs\d+\.v\d+\.p\d+",
        "https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=",
    ),
    "MetaboLights": ("metabolights", r"MTBLS\d+", "https://www.ebi.ac.uk/metabolights/"),
    "Metabolomics Workbench": (
        "workbench",
        r"ST\d+",
        "https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=",
    ),
    "PRIDE": ("pride", r"(?:PXD|PRD)\d+", "https://www.ebi.ac.uk/pride/archive/projects/"),
}
COVERAGE = {
    "All listed sources included": "All listed sources included",
    "Partial": "Partial sources",
    "Not submitted": "Not submitted",
}
AUTHOR = "Supervisor/Contact/Corresponding author name"
AUTHOR_EMAIL = "Supervisor/Contact/Corresponding author email"
CONTACT = {AUTHOR, AUTHOR_EMAIL}
TOPIC = "Main topic of the publication"
TIMING = "Sampling timing during pregnancy"
PUBLICATIONS = (
    ("PMID", "All PMIDs", r"\d+", "https://pubmed.ncbi.nlm.nih.gov/", "PMID "),
    ("PMCID", "All PMCIDs", r"PMC\d+", "https://pmc.ncbi.nlm.nih.gov/articles/", ""),
    ("DOI", "All DOIs", r"10\.\d+/\S+", "https://doi.org/", ""),
)


def cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def sheets(path):
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True)
        try:
            for tab in book:
                yield tab.title, tab.values
        finally:
            book.close()
    elif path.suffix.lower() == ".csv":
        for block in path.read_text(encoding="utf-8-sig").split("\f"):
            if block.strip():
                yield None, csv.reader(io.StringIO(block))
    else:
        raise ValueError("Expected a workbook (.xlsx) or Drive text readback (.csv)")


def read_tables(path):
    datasets, evidence = {}, []
    for sheet, rows in sheets(path):
        header = [cell(v) for v in next(rows)]
        offset = int(not header[0])  # Drive adds an anonymous index column.
        header = header[offset:]
        if header[0] == "GEO Series ID (GSE___)":
            header[0] = "Dataset ID"
        if header[0] not in ("Dataset ID", "Database") or len(set(header)) != len(header):
            raise ValueError(f"Unexpected or duplicate headers in {path.name}")
        for number, row in enumerate(rows, start=2):
            values = [cell(v) for v in row[offset:]]
            if not any(values):
                continue
            if any(values[len(header) :]):
                raise ValueError(f"Unexpected columns in {path.name} row {number}")
            record = dict(zip(header, values + [""] * (len(header) - len(values))))
            if header[0] == "Database":
                evidence.append(record)
                continue
            accession = record["Dataset ID"]
            database = next(
                (
                    name
                    for name, (_, pattern, _) in REPOSITORIES.items()
                    if re.fullmatch(pattern, accession)
                ),
                None,
            )
            if not database or (sheet and sheet != database):
                raise ValueError(f"Unexpected accession in {path.name} row {number}")
            key = database, accession
            if key in datasets:
                raise ValueError(f"Duplicate accession {key}")
            datasets[key] = record
    if not datasets:
        raise ValueError(f"No dataset records in {path.name}")
    return datasets, evidence


# Some PRIDE metadata contains UTF-8 read as Windows-1252 (including Greek
# letters in titles). Excel escapes undefined code points as _x00nn_.
_CONTINUATION = r"(?:[\x80-\xbf€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ]|_x00[89ab][0-9a-f]_)"
_MISREAD = re.compile(r"[Â-ß]" + _CONTINUATION + r"|[à-ï]" + _CONTINUATION + r"{2}")


def published_text(value):
    """Repair encoding artifacts in display metadata. Never alter evidence."""

    def decode(match):
        sequence = re.sub(r"_x00(..)_", lambda m: chr(int(m[1], 16)), match[0])
        try:
            raw = b"".join(
                c.encode("cp1252") if ord(c) >= 160 else bytes([ord(c)]) for c in sequence
            )
            return raw.decode("utf-8")
        except UnicodeError:
            return match[0]

    # PXD010757 was encoded twice and lost both closing quotation marks.
    text = _MISREAD.sub(decode, _MISREAD.sub(decode, value))
    return text.replace("_x0092_", "’").replace("â€\ufffd", "”")


def publication_links(row):
    for single, plural, pattern, base, prefix in PUBLICATIONS:
        identifiers = [row[single], *row[plural].split("; ")]
        for identifier in dict.fromkeys(filter(None, identifiers)):
            if not re.fullmatch(pattern, identifier):
                raise ValueError(f"Malformed {single} for {row['Dataset ID']}")
            yield {"label": prefix + identifier, "url": base + quote(identifier)}


def metadata(database, row):
    # Handle contact fields separately from general metadata. Label
    # investigator affiliations separately from sample collection locations.
    details = {
        "Characteristics": row["Characteristics"],
        "Extracted molecule": row["Extracted molecule"],
        "Library strategy": row["Library Strategy"],
        "Library source": row["Library source"],
        "Library selection": row["Library selection"],
        "Extraction protocol": row["Extraction protocol"],
        "Data processing": row["Data processing"],
        "File types and resources": row["File types/resources provided (list)"],
        "Platform": row["Platform ID (list)"],
        "SRA study": row["SRA Study ID (raw data)"],
        "BioSample / BioProject": " ".join(
            filter(
                None, (row["BioSample/BioProject ID"], row["BioSample/BioProject ID (continued)"])
            )
        ),
        "Released" if database == "dbGaP" else "Submitted": row["Submission date"].split(" ")[0],
        "Last updated": row["Last update date"].split(" ")[0],
        "Organization": row["Organization name"],
        "Affiliation country": row["Country"],
    }
    return {label: published_text(value) for label, value in details.items() if value}


def evidence_index(rows, reviewed):
    index = defaultdict(list)
    for row in rows:
        key = row["Database"], row["Dataset ID"]
        question = row["Question"]
        if key not in reviewed or reviewed[key].get(question) != row["Answer"]:
            raise ValueError(f"Evidence does not agree with reviewed answers for {key}")
        paper = row["Paper Key"]
        if paper and paper not in reviewed[key]["Paper Keys"].split("; "):
            raise ValueError(f"Unlinked paper in evidence for {key}")
        if question in CONTACT:
            index[key, question].append(row["Evidence Verification"])
        else:
            index[key, question].append(
                {
                    "paper": paper,
                    "source": Path(row["Source File"]).name,
                    "location": row["Location"],
                    "quote": row["Quote"],
                    "verification": row["Evidence Verification"],
                }
            )
    return index


def metadata_fields(row):
    """The lab workbook places 32 original metadata columns before Paper Keys."""
    columns = list(row)
    if columns[32:34] != ["Paper Keys", "Gemini Status"]:
        raise ValueError("Unexpected metadata columns preceding the reviewed answers")
    return {name: row[name] for name in columns[:32]}


def prepare(answers_path, coverage_path=SOURCE_COVERAGE, metadata_path=None):
    reviewed, notes = read_tables(answers_path)
    records = {key: metadata_fields(row) for key, row in reviewed.items()}
    if metadata_path is not None:
        original, _ = read_tables(metadata_path)
        if original != records:
            raise ValueError("Metadata differs between workbooks")
    coverage = {}
    with coverage_path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            key = row["database"], row["dataset_id"]
            if key in coverage:
                raise ValueError(f"Duplicate source coverage for {key}")
            coverage[key] = row
    if records.keys() != reviewed.keys() or records.keys() != coverage.keys():
        raise ValueError("Metadata, reviewed answers and coverage must cover the same dataset keys")

    evidence = evidence_index(notes, reviewed)
    catalog = []
    for key, row in records.items():
        database, accession = key
        slug, _, base = REPOSITORIES[database]
        review, log = reviewed[key], coverage[key]
        status = review["Gemini Status"]
        if status != log["status"].split(";")[0] or review["Paper Keys"] != log["paper_keys"]:
            raise ValueError(f"Source coverage does not match reviewed answers for {key}")
        questions = [
            q for q in review if q not in row and q not in CONTACT | {"Gemini Status", "Paper Keys"}
        ]
        if len(questions) != 28 or questions[:2] != [TOPIC, TIMING]:
            raise ValueError(f"Unexpected question headers for {key}")
        answers = []
        if status == "Answered":
            for question in questions:
                value = review[question]
                citations = evidence.pop((key, question), [])
                if not value or value == "Needs review" or not citations:
                    raise ValueError(
                        f"Missing reviewed answer or evidence status for {key}, {question}"
                    )
                answers.append(
                    {
                        "question": question,
                        "answer": "None listed" if value == "[]" else value,
                        "evidence": citations,
                    }
                )
        # ST002441 includes contact and funding details after the study description.
        description = (
            row["Assay description"]
            .partition("For more information on MARCH please contact")[0]
            .strip()
        )
        checks = []
        for question, label in [(AUTHOR, "name"), (AUTHOR_EMAIL, "email")]:
            citations = evidence.pop((key, question), [])
            if text(review.get(question)) and not any(
                v in {"Matched source text", "Quote matched source text", "PDF page checked"}
                for v in citations
            ):
                checks.append(label)
        catalog.append(
            {
                "key": f"{slug}-{accession}",
                "database": database,
                "accession": accession,
                "title": published_text(row["Title"]),
                "organism": published_text(row["Organism"]),
                "data_type": row["Data type"],
                "sample_size": row["Sample size (placenta)"],
                "description": published_text(description),
                "instrument": published_text(row["Instrument model"]),
                "url": base + accession,
                "status": status,
                "topic": review[TOPIC],
                "timing": review[TIMING],
                "coverage": COVERAGE[log["coverage"]],
                "omitted": [s.split(": ", 1)[0] for s in log["omitted_sources"].split("; ") if s],
                "pmid": row["PMID"],
                "pmcid": row["PMCID"],
                "doi": row["DOI"],
                "publications": list(publication_links(row)),
                "metadata": metadata(database, row),
                "answers": answers,
                "contact_name": published_text(row["Contact name"]),
                "email": row["E-mail(s)"],
                "supervisor_name": text(review.get(AUTHOR)),
                "supervisor_email": text(review.get(AUTHOR_EMAIL)),
                "contact_checks": checks,
            }
        )
    if evidence:
        raise ValueError("Evidence rows remain unassigned")
    return catalog


def write_catalog(output, records):
    payload = json.dumps(records, ensure_ascii=False, separators=(",", ":"))
    if re.search(r"/Users/|/private/|docs\.google\.com/|drive\.google\.com/", payload, re.I):
        raise ValueError("Local path or private link in output")
    # The catalog is a build input. Only dedicated study contact fields may
    # contain addresses. They never enter the directory JSON or CSV.
    for record in records:
        rest = record.copy()
        for field in ("email", "supervisor_email"):
            raw = rest.pop(field)
            if raw and not all(addresses(v) for v in re.split(r"[,;]|\s+and\s+", raw)):
                raise ValueError(f"Check {field} for {record['key']}")
        if "@" in json.dumps(rest):
            raise ValueError(f"Unexpected address outside contact fields for {record['key']}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(payload + "\n")
    print(f"{len(records)} datasets", dict(Counter(r["status"] for r in records)))
    print("Source coverage", dict(Counter(r["coverage"] for r in records)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed_answers", type=Path)
    parser.add_argument("--coverage", type=Path, default=SOURCE_COVERAGE)
    parser.add_argument("--metadata", type=Path, help="Optional independent metadata workbook")
    parser.add_argument("--output", type=Path, default=CATALOG_PATH)
    args = parser.parse_args()
    write_catalog(args.output, prepare(args.reviewed_answers, args.coverage, args.metadata))
