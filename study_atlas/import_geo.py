"""Build a GEO catalog from the lab's Answers and Evidence sheets.

The release map reserves older URLs, including series no longer in the Atlas.
A later release can use its predecessor's SQLite catalog instead.
"""

import argparse
import csv
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from atlas_config import DB_PATH, PROJECT

# Columns A:AE in the lab's Answers sheet, followed by AT:BY.
REPOSITORY = """gse_id data_type superseries sample_size title organism_raw characteristics
extracted_molecule extraction_protocol library_strategy library_source library_selection
instrument_model assay_description data_processing platform_id sra_study_id bioproject_id
file_types submission_date last_update_date organization_name contact_name email country pmid
all_pmids pmcid all_pmcids doi all_dois""".split()
ANSWERS = """paper_id matched_paper_key supervisor_name supervisor_email main_topic
sampling_timing single_timepoint delivered_before_collection birthweight_provided
weight_at_collection_provided ga_delivery_provided ga_collection_provided sex_provided
parity_provided gravidity_provided offspring_number_provided race_ethnicity_provided
genetic_ancestry_provided maternal_height_provided maternal_weight_provided maternal_bmi_provided
paternal_height_provided paternal_weight_provided maternal_age_provided paternal_age_provided
delivery_mode_provided pregnancy_complications_collected pregnancy_complications_list
fetal_complications_listed fetal_complications_list hospital_center sample_country""".split()
EVIDENCE = """gse_id question paper_key doi evidence_key answer quote reason confidence
source model title""".split()
EXTRA = """object_id catalog_order submission_year organism organism_names pregnancy_trimester""".split()
NUMERIC = {"sample_size", "pmid", "submission_year", "catalog_order", "object_id"}
COLUMNS = REPOSITORY + ANSWERS + EXTRA
HEADER_PATH = PROJECT / "data" / "geo_headers.csv"
URL_MAP = PROJECT / "data" / "geo_urls.csv"
ORGANISMS = PROJECT / "data" / "organisms.csv"


def values(sheet, header):
    iterator = sheet.iter_rows(values_only=True)
    actual = next(iterator)
    if list(actual) != header:
        raise ValueError(
            f"Unexpected {sheet.title} headers. Check mapping against geo_headers.csv."
        )
    for row in iterator:
        if any(cell is not None for cell in row):
            if len(row) > len(header):
                raise ValueError(f"Unexpected extra values in {sheet.title}")
            yield row + (None,) * (len(header) - len(row))


def old_keys(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as stream:
            rows = [(r["gse_id"], int(r["object_id"])) for r in csv.DictReader(stream)]
    else:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT gse_id, object_id FROM geo_metadata").fetchall()
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='geo_archive'").fetchone():
                rows += db.execute("SELECT gse_id, object_id FROM geo_archive").fetchall()
    if any(not re.fullmatch(r"GSE[0-9]+", gse) or key < 1 for gse, key in rows):
        raise ValueError("Invalid accession or URL ID in previous release")
    if not rows or len(dict(rows)) != len(rows) or len({r[1] for r in rows}) != len(rows):
        raise ValueError("Previous release has no stable set of keys")
    return dict(rows)


def taxonomy(path):
    names = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            old, new = row["organism_old"], row["organism"]
            if old.startswith("taxid:") and new and new != "NA":
                if names.setdefault(old, new) != new:
                    raise ValueError(f"Inconsistent taxonomy lookup for {old}")
    return names


def stages(value):
    # The workbook has free text, including mouse embryonic days. Do not infer
    # a trimester from days, gestational weeks, or delivery.
    timing = " ".join((value or "").lower().split()).replace("‑", "-")
    # A single noun can apply to a whole list, e.g. "first, second, and
    # third trimesters" or "first- and second-trimester". Require an
    # unbroken list so "first visit in the second trimester" stays second.
    ordinal = r"(?:first|second|third|1st|2nd|3rd)"
    separator = r"-? *(?:, *(?:(?:and|or) )?|(?:and|or) |/ *)(?:(?:early|mid|late)[ -])?"
    ending = rf"(?:{separator}{ordinal}\b)*[ -]+trimesters?\b"
    tags = []
    for number, word, label in ((1, "first", "1st"), (2, "second", "2nd"), (3, "third", "3rd")):
        if re.search(rf"\b(?:{word}|{label})\b{ending}|\btrimester {number}\b", timing):
            tags.append(label)
    if re.search(r"(?<![\w-])(?<!pre )(?<!post )(?:full-)?term\b", timing):
        tags.append("Term")
    if re.search(r"\b(pre[ -]?term|premature)\b", timing):
        tags.append("Premature")
    return ", ".join(tags) or None


def prepare(output, workbook, previous=URL_MAP, organism_table=ORGANISMS):
    if output.exists():
        raise FileExistsError(f"Use a fresh output path. {output} already exists.")
    output.parent.mkdir(parents=True, exist_ok=True)
    keys = old_keys(previous)
    next_id = max(keys.values()) + 1
    names = taxonomy(organism_table)
    with HEADER_PATH.open(encoding="utf8", newline="") as f:
        answers_header, evidence_header = csv.reader(f)
    w = load_workbook(workbook, data_only=True, read_only=True)
    try:
        with TemporaryDirectory(dir=output.parent) as folder:
            pending = Path(folder) / "catalog.db"
            with closing(sqlite3.connect(pending)) as db, db:
                db.execute(
                    "CREATE TABLE geo_metadata ("
                    + ", ".join(
                        name + (" INTEGER" if name in NUMERIC else " TEXT") for name in COLUMNS
                    )
                    + ", PRIMARY KEY(object_id), UNIQUE(gse_id), UNIQUE(catalog_order))"
                )
                db.execute(
                    "CREATE TABLE geo_archive (object_id INTEGER PRIMARY KEY, gse_id TEXT UNIQUE)"
                )
                db.execute(
                    "CREATE TABLE evidence_rows (id INTEGER PRIMARY KEY, "
                    + ", ".join(name + " TEXT" for name in EVIDENCE)
                    + ", pmcid TEXT, evidence_source_type TEXT, selected INTEGER)"
                )
                # The final sheet embeds supplemental sources in Evidence. Do not
                # import repair rows a second time from the historical pipeline.
                db.execute("""CREATE TABLE supplement_repair_rows (
                    id INTEGER PRIMARY KEY, gse_id TEXT, paper_key TEXT, question TEXT,
                    paper_answer TEXT, supplement_answer TEXT, merge_action TEXT,
                    confidence TEXT, reason TEXT, quote TEXT, source TEXT)""")
                db.execute("CREATE TABLE release (workbook TEXT, sha256 TEXT)")
                db.execute(
                    "INSERT INTO release VALUES (?,?)",
                    (workbook.name, hashlib.sha256(workbook.read_bytes()).hexdigest()),
                )
                selected = {}
                insert = "INSERT INTO geo_metadata VALUES (" + ",".join("?" for _ in COLUMNS) + ")"
                for order, row in enumerate(values(w["Answers"], answers_header), 1):
                    gse = row[0]
                    if not re.fullmatch(r"GSE\d+", gse or "") or gse in selected:
                        raise ValueError(
                            f"Duplicate or invalid accession at Answers row {order + 1}"
                        )
                    key = keys.pop(gse, None)
                    if key is None:
                        key, next_id = next_id, next_id + 1
                    taxa = [x.strip() for x in re.split(r"[,|]", row[5] or "") if x.strip()]
                    species = list(dict.fromkeys(names.get(x, x) for x in taxa))
                    organism = "Multiple species" if len(species) > 1 else next(iter(species), None)
                    # Some submissions use "May 27 2025", others "05/27/2025".
                    match = re.search(r"\b(\d{4})$", row[19] or "")
                    if not match:
                        raise ValueError(f"Missing or unexpected submission date for {gse}")
                    year = int(match[1])
                    selected[gse] = dict(zip(answers_header[47:], row[47:])) if row[46] else {}
                    db.execute(
                        insert,
                        (
                            *row[:31],
                            *row[45:],
                            key,
                            order,
                            year,
                            organism,
                            ", ".join(species) or None,
                            stages(row[50]),
                        ),
                    )
                db.executemany(
                    "INSERT INTO geo_archive (gse_id,object_id) VALUES (?,?)", keys.items()
                )
                matched = set()
                for row in values(w["Evidence"], evidence_header):
                    gse, question, paper, doi, _, answer = row[:6]
                    heading = (
                        question + " (yes/no)"
                        if question == "Samples from pregnancy complications collected"
                        else question
                    )
                    if heading not in selected.get(gse, {}):
                        raise ValueError(f"Evidence does not match Answers for {gse}, {question}")
                    is_final = selected[gse][heading] == answer
                    if is_final:
                        matched.add((gse, heading))
                    pmcid = paper if re.fullmatch("PMC[0-9]+", paper or "") else None
                    kind = (
                        "Supplement"
                        if re.search("supplement", row[9] or "", re.I)
                        else "Publication"
                    )
                    db.execute(
                        "INSERT INTO evidence_rows VALUES (NULL,"
                        + ",".join("?" for _ in range(15))
                        + ")",
                        (*row, pmcid, kind, int(is_final)),
                    )
                missing = {
                    (k, q) for k, values_by_question in selected.items() for q in values_by_question
                } - matched
                if missing or not matched:
                    raise ValueError(f"Missing source matches for {len(missing)} workbook answers")
                db.execute("CREATE INDEX idx_evidence_gse ON evidence_rows(gse_id)")
                db.execute("CREATE INDEX idx_organism ON geo_metadata(organism)")
                if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Invalid SQLite output")
                print(
                    len(selected),
                    "series,",
                    sum(bool(a) for a in selected.values()),
                    "annotated,",
                    len(matched),
                    "matched question pairs,",
                    len(keys),
                    "former URLs",
                )
            pending.rename(output)
    finally:
        w.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--previous", type=Path, default=URL_MAP)
    parser.add_argument("--organisms", type=Path, default=ORGANISMS)
    parser.add_argument("--output", type=Path, default=DB_PATH)
    args = parser.parse_args()
    prepare(args.output, args.workbook, args.previous, args.organisms)
