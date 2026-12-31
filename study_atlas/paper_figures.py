"""Build the website timeline and retain the paper review data for verification."""

import json
from contextlib import closing
from pathlib import Path

from database import get_db_connection
from datasets import _catalog, record_year

# The workbook contains other binary questions about study design and disease.
# Only the following 18 ask whether a specific detail was provided.
FIELDS = {
    "ga_collection_provided": "Gestational age at collection",
    "sex_provided": "Offspring sex",
    "maternal_age_provided": "Maternal age at collection",
    "ga_delivery_provided": "Gestational age at delivery",
    "delivery_mode_provided": "Mode of delivery",
    "birthweight_provided": "Birthweight",
    "parity_provided": "Parity",
    "gravidity_provided": "Gravidity",
    "offspring_number_provided": "Number of offspring",
    "weight_at_collection_provided": "Offspring weight at collection",
    "genetic_ancestry_provided": "Genetic ancestry or strain",
    "race_ethnicity_provided": "Maternal race or ethnicity",
    "maternal_bmi_provided": "Maternal pre-pregnancy BMI",
    "maternal_height_provided": "Maternal height",
    "maternal_weight_provided": "Maternal pre-pregnancy weight",
    "paternal_age_provided": "Paternal age at collection",
    "paternal_height_provided": "Paternal height",
    "paternal_weight_provided": "Paternal weight",
}
CONDITIONS = Path(__file__).parent / "data" / "figure_conditions.json"


def _geo_record(row):
    return {
        "id": row["gse_id"],
        "title": row["title"],
        "year": row["submission_year"],
        "repo": "GEO",
        "loc": f"entry/{row['object_id']}",
        "sample": row["sample_size"],
    }


def _other_records():
    for row in _catalog():
        yield {
            "id": row["accession"],
            "title": row["title"],
            "repo": row["database"],
            "year": record_year(row),
            "loc": "dataset/" + row["key"],
        }


def submission_timeline():
    """Only the paper-period records and fields needed by the yearly chart."""
    with closing(get_db_connection()) as conn:
        rows = conn.execute("""
            SELECT gse_id, object_id, title, submission_year, sample_size
            FROM geo_metadata WHERE submission_year BETWEEN 2002 AND 2025
            ORDER BY catalog_order
        """)
        studies = [_geo_record(row) for row in rows]
    studies.extend(row for row in _other_records() if 2002 <= (row["year"] or 0) <= 2025)
    return studies


def _geo_study(row, by_gse):
    # A reviewed series with no reported fields has an empty list. Missing paper
    # annotations have no assessment and must stay out of the denominator.
    yes = None
    if row["matched_paper_key"] is not None:
        yes = [i for i, key in enumerate(FIELDS) if row[key] == "Yes"]

    # Figure 5 uses the lab's reviewed categories. A study can contribute to
    # several, and a positive complication flag alone does not name a condition.
    study = row["gse_id"]
    year = row["submission_year"]
    conditions = by_gse.get(study, []) if year and 2002 <= year <= 2025 else []
    return {
        **_geo_record(row),
        "species": row["organism"],
        "human": "Homo sapiens" in (row["organism_names"] or "").split(", "),
        "cond": conditions,
        "yes": yes,
    }


def paper_figures():
    """Build the full comparison data for offline figure checks."""
    mapping = json.loads(CONDITIONS.read_text(encoding="utf-8"))
    with closing(get_db_connection()) as conn:
        rows = conn.execute(f"""
            SELECT gse_id, object_id, title, submission_year, sample_size, organism,
                   organism_names, matched_paper_key, {", ".join(FIELDS)}
            FROM geo_metadata ORDER BY catalog_order
        """)
        studies = [_geo_study(row, mapping["by_gse"]) for row in rows]

    studies.extend(_other_records())
    return {
        "fields": list(FIELDS.values()),
        "conditions": mapping["conditions"],
        "studies": studies,
    }
