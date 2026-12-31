"""Additional repository accessions, kept separate from the GEO study series."""

import json
import re
from collections import Counter
from functools import lru_cache

from flask import Blueprint, abort, jsonify, render_template

from atlas_config import CATALOG_PATH as SOURCE
from researchers import researchers
from study_figure import study_figure

dataset_pages = Blueprint("datasets", __name__)


@lru_cache(maxsize=1)
def _records(modified):
    """Reload a replacement workbook extract without restarting Flask."""
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def _catalog():
    return _records(SOURCE.stat().st_mtime_ns)


def dataset_researchers():
    return (researchers(row) for row in _catalog())


def record_year(record):
    """Use the release year if the repository lacks a submission date."""
    metadata = record["metadata"]
    date = (metadata.get("Submitted") or metadata.get("Released") or "")[:4]
    return int(date) if len(date) == 4 and date.isdigit() else None


def _index(records):
    # Only the index goes into the search/download file. Answers stay beside
    # their citations and qualifications on the individual record pages.
    columns = (
        "key",
        "database",
        "accession",
        "title",
        "organism",
        "data_type",
        "sample_size",
        "instrument",
        "status",
        "coverage",
        "url",
    )

    index = []
    for record in records:
        metadata = record["metadata"]
        year = record_year(record)
        organization = metadata.get("Organization") or ""
        index.append(
            {
                **{field: record[field] for field in columns},
                "year": year,
                "researchers": researchers(record),
                "paper_period": 2002 <= (year or 0) <= 2025,
                "organization": organization if "@" not in organization else "",
                "publications": " | ".join(ref["label"] for ref in record["publications"]),
            }
        )
    return index


def dataset_summary():
    records = _catalog()
    return {
        "total": len(records),
        "paper_total": sum(2002 <= (record_year(r) or 0) <= 2025 for r in records),
    }


def _directory(records, **context):
    totals = Counter(row["database"] for row in records)
    annotated = Counter(row["database"] for row in records if row["answers"])
    # Reuse the atlas geometry, keeping accession keys separate from GEO IDs.
    figure = study_figure(
        [
            dict(
                object_id=row["key"],
                evidence_count=len(row["answers"]),
                organism="Multiple species"
                if ";" in row["organism"]
                else row["organism"].split(" (")[0],
            )
            for row in records
        ]
    )
    figure["radius"] = min(9, figure["radius"] * 1.4)
    index = _index(records)
    years = [row["year"] for row in index if row["year"] is not None]
    return render_template(
        "datasets.html",
        figure=figure,
        active_page="datasets",
        datasets=records,
        totals=totals.most_common(),
        annotated=annotated,
        first_year=min(years, default=None),
        last_year=max(years, default=None),
        index=index,
        annotated_count=sum(annotated.values()),
        **context,
    )


def _sections(record):
    """Group questions by their workbook labels, independent of column order."""
    groups = {
        "Study and sampling": (
            "Main topic",
            "Sampling timing",
            "Samples collected at",
            "Offspring delivered",
            "Hospital/",
            "Country where",
        ),
        "Pregnancy and offspring": (
            "Birthweight",
            "Weight of offspring",
            "Gestational Age",
            "Sex of Offspring",
            "Number of offspring",
            "Mode of delivery",
        ),
        "Complications": (
            "Samples from pregnancy",
            "Pregnancy complications",
            "Fetal complications",
        ),
        "Parents and ancestry": (
            "Maternal",
            "Paternal",
            "Self-reported",
            "Genetic ancestry",
            "Parity",
            "Gravidity",
        ),
    }
    sections = {heading: [] for heading in groups}
    for item in record["answers"]:
        question = item["question"]
        heading = next(
            (name for name, prefixes in groups.items() if question.startswith(prefixes)),
            "Other questions",
        )
        label = question.split(" (yes/no")[0].removesuffix(" (list)")
        check = any(
            note["verification"]
            in {
                "Quote could not be matched",
                "Some citations did not match",
            }
            for note in item["evidence"]
        )
        if item["answer"].casefold() not in {
            "no",
            "unclear",
            "not provided",
            "none listed",
            "not applicable",
        }:
            check |= all(
                note["verification"] in {"No verified quote", "No supporting quote saved"}
                for note in item["evidence"]
            )
        sections.setdefault(heading, []).append(dict(item, label=label, check=check))
    return {heading: values for heading, values in sections.items() if values}


def _detail(records, position, **context):
    record = records[position]
    sections = _sections(record)
    answers = {item["label"]: item["answer"] for group in sections.values() for item in group}
    previews = {
        "Study and sampling": record["timing"] if record["timing"] != "Not Provided" else "",
        "Pregnancy and offspring": "Gestational age, birthweight and delivery",
        "Complications": answers.get("Pregnancy complications in data set", ""),
        "Parents and ancestry": "Age, parity, ancestry and body measurements",
    }
    if previews["Complications"] == "None listed":
        previews["Complications"] = "Pregnancy and fetal complications"
    return render_template(
        "dataset.html",
        active_page="datasets",
        dataset=record,
        sections=sections,
        previews=previews,
        position=position,
        short_fields=[
            (k, v)
            for k, v in record["metadata"].items()
            if len(v) <= 180 and k not in ("Organization", "Affiliation country")
        ],
        previous=records[position - 1] if position else None,
        following=records[position + 1] if position + 1 < len(records) else None,
        **context,
    )


@dataset_pages.route("/datasets")
def directory():
    return _directory(_catalog())


@dataset_pages.route("/data/datasets.json")
def index_data():
    return jsonify(_index(_catalog()))


@dataset_pages.route("/dataset/<key>")
def detail(key):
    records = _catalog()
    for position, record in enumerate(records):
        if record["key"] == key:
            return _detail(records, position)
    abort(404)


def generate_datasets(output, page_context):
    records = _catalog()
    (output / "data").mkdir(exist_ok=True)
    (output / "dataset").mkdir(exist_ok=True)
    (output / "data/datasets.json").write_text(
        json.dumps(_index(records), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (output / "datasets.html").write_text(_directory(records, **page_context), encoding="utf-8")
    for position, record in enumerate(records):
        if not re.fullmatch(r"[\w.-]+", record["key"]):
            raise ValueError(f"Invalid dataset key: {record['key']!r}")
        path = output / "dataset" / (record["key"] + ".html")
        path.write_text(_detail(records, position, **page_context), encoding="utf-8")
