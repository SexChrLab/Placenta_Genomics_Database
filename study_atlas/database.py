"""Read-only access to the Atlas release built by import_geo.py."""

import re
import sqlite3
from collections import Counter
from contextlib import closing
from functools import lru_cache

from atlas_config import DB_PATH
from researchers import match_label, name_query, researchers

SEARCH_FIELDS = (
    "gse_id",
    "title",
    "organism",
    "data_type",
    "library_strategy",
    "organization_name",
    "instrument_model",
    "platform_id",
    "bioproject_id",
    "sra_study_id",
    "pregnancy_trimester",
    "pregnancy_complications_collected",
    "pregnancy_complications_list",
    "fetal_complications_list",
    "organism_names",
    "organism_raw",
    "sampling_timing",
    "superseries",
    "all_pmids",
    "all_pmcids",
    "all_dois",
    "main_topic",
    "sample_country",
    "country",
    "pmid",
    "pmcid",
    "doi",
)


FILTER_COLUMNS = {
    "organism": "organism",
    "data_type": "data_type",
    "library_strategy": "library_strategy",
    "trimester": "pregnancy_trimester",
    "country": "sample_country",
}

# Keep old reporting links usable. Only an explicit "Yes" qualifies as reported.
REPORTING_COLUMNS = {
    "age_reported": "ga_collection_provided",
    "sex_reported": "sex_provided",
}

# GEO stores several filterable fields as comma-separated display strings.  The
# atlas preserves those source strings, but filters operate on their individual
# values so a multi-assay study remains discoverable under each assay.
MULTI_VALUE_FACETS = {"data_type", "library_strategy", "trimester", "country"}

COUNTRY_ALIASES = {
    "the netherlands": "Netherlands",
    "republic of korea": "South Korea",
    "u.s.": "United States",
    "u.s.a.": "United States",
    "usa": "United States",
    "united states": "United States",
    "united states of america": "United States",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "united kingdom": "United Kingdom",
}

TRIMESTER_ALIASES = {
    "first": "1st",
    "first trimester": "1st",
    "1st": "1st",
    "1st trimester": "1st",
    "second": "2nd",
    "second trimester": "2nd",
    "2nd": "2nd",
    "2nd trimester": "2nd",
    "third": "3rd",
    "third trimester": "3rd",
    "3rd": "3rd",
    "3rd trimester": "3rd",
    "term": "Term",
    "premature": "Premature",
}

MISSING_VALUES = {"", "No", "N/A", "NA", "None", "nan", "Unknown"}

TABLE_COLUMNS = [
    "object_id",
    "gse_id",
    "title",
    "organism",
    "sample_size",
    "data_type",
    "library_strategy",
    "pregnancy_trimester",
    "pregnancy_complications_collected",
    "sample_country",
    "country",
    "pmid",
    "pmcid",
    "doi",
]

# Contact-only notes are not evidence for the study questions shown in the reader.
EVIDENCE_JOIN = """
    LEFT JOIN (
        SELECT gse_id, COUNT(*) AS evidence_count
        FROM evidence_rows WHERE question NOT LIKE 'Supervisor/Contact/%'
        GROUP BY gse_id
    ) ec ON ec.gse_id = geo_metadata.gse_id
"""
REPOSITORY_COUNT_COLUMNS = [
    "COALESCE(ec.evidence_count, 0) AS evidence_count",
    "COALESCE(sr.repair_count, 0) AS repair_count",
]

EXPORT_COLUMNS = [
    "object_id",
    "gse_id",
    "title",
    "organism",
    "sample_size",
    "data_type",
    "library_strategy",
    "library_source",
    "library_selection",
    "instrument_model",
    "platform_id",
    "sra_study_id",
    "bioproject_id",
    "pregnancy_trimester",
    "birthweight_provided",
    "ga_delivery_provided",
    "sampling_timing",
    "single_timepoint",
    "delivered_before_collection",
    "ga_collection_provided",
    "weight_at_collection_provided",
    "offspring_number_provided",
    "sex_provided",
    "race_ethnicity_provided",
    "genetic_ancestry_provided",
    "pregnancy_complications_collected",
    "pregnancy_complications_list",
    "fetal_complications_listed",
    "fetal_complications_list",
    "parity_provided",
    "gravidity_provided",
    "delivery_mode_provided",
    "maternal_age_provided",
    "paternal_age_provided",
    "maternal_height_provided",
    "paternal_height_provided",
    "maternal_weight_provided",
    "paternal_weight_provided",
    "maternal_bmi_provided",
    "organism_names",
    "submission_date",
    "matched_paper_key",
    "hospital_center",
    "sample_country",
    "country",
    "pmid",
    "pmcid",
    "doi",
]


def _select_columns(columns):
    return [f"geo_metadata.{column} AS {column}" for column in columns]


def get_db_connection():
    """Open the prepared GEO release in read-only mode."""
    conn = sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.create_function("has_filter_value", 3, _has_filter_value)
    return conn


def _clean_value(value):
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text in MISSING_VALUES else text


def _facet_values(value, facet):
    """Return normalized atomic values from a GEO display field."""
    text = _clean_value(value)
    if not text:
        return []

    if facet == "country":
        # Retain the original wording in the record, but index named countries only.
        if text in ("Not Provided", "Not Applicable", "Not Applicable (Review Article)"):
            return []
        text = text.removeprefix("Multiple countries (including ").removesuffix(")")
        parts = re.split(r"[,;]|\band\b", text)
    else:
        parts = re.split(r"[,;]", text) if facet in MULTI_VALUE_FACETS else [text]
    values = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        normalized_key = part.casefold()
        if facet == "country":
            if normalized_key == "european countries":
                continue
            part = COUNTRY_ALIASES.get(normalized_key, part)
        elif facet == "trimester":
            part = TRIMESTER_ALIASES.get(normalized_key, part)
        values.append(part)
    return values


def _filter_values(value, facet):
    """Keep missing organisms and data types selectable without changing the source index."""
    values = _facet_values(value, facet)
    return ["Unrecorded"] if facet in ("organism", "data_type") and not values else values


def _has_filter_value(value, selected_value, facet):
    """SQLite callback used to match one normalized filter value."""
    selected = str(selected_value).casefold()
    return int(any(item.casefold() == selected for item in _filter_values(value, facet)))


def _table_exists(conn, table_name):
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        [table_name],
    ).fetchone()
    return row is not None


def _row_list(rows):
    return [dict(row) for row in rows]


def _value_counts(conn, column, limit=40):
    sql = f"""
        SELECT {column} AS value, COUNT(*) AS count
        FROM geo_metadata
        WHERE {column} IS NOT NULL
          AND TRIM(CAST({column} AS TEXT)) != ''
          AND TRIM(CAST({column} AS TEXT)) NOT IN ('No', 'N/A', 'NA', 'None', 'nan', 'Unknown')
        GROUP BY {column}
        ORDER BY count DESC, value ASC
        LIMIT ?
    """
    return [
        {"value": row["value"], "count": row["count"]}
        for row in conn.execute(sql, [limit]).fetchall()
    ]


def _facet_value_counts(conn, column, facet, limit):
    """Count each value at most once per study, including multi-assay studies."""
    counts = Counter()
    for row in conn.execute(f"SELECT {column} FROM geo_metadata WHERE {column} IS NOT NULL"):
        counts.update(set(_facet_values(row[0], facet)))

    return [
        {"value": value, "count": count}
        for value, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]
    ]


@lru_cache(maxsize=1)
def _geo_researchers(path, modified):
    """Cache only public names and roles, refreshed when the release changes."""
    with closing(get_db_connection()) as conn:
        rows = conn.execute(
            "SELECT object_id, contact_name, supervisor_name, supervisor_email FROM geo_metadata"
        )
        return {row["object_id"]: researchers(dict(row)) for row in rows}


def geo_researchers():
    return _geo_researchers(DB_PATH, DB_PATH.stat().st_mtime_ns)


def _build_where(conn, query=None, filters=None):
    where_clauses = []
    params = []

    if query:
        names_only, terms = name_query(query)
        directory = geo_researchers()
        conn.create_function("matched_person", 1, lambda key: match_label(directory[key], terms))
        search_clauses = ["matched_person(geo_metadata.object_id) IS NOT NULL"]
        if not names_only:
            search_clauses.extend(
                f"instr(lower(geo_metadata.{col}), lower(?))" for col in SEARCH_FIELDS
            )
            params.extend([query] * len(SEARCH_FIELDS))
        where_clauses.append(f"({' OR '.join(search_clauses)})")

    filters = filters or {}
    for filter_name, values in filters.items():
        if filter_name in ("from_year", "to_year") and values:
            comparison = ">=" if filter_name == "from_year" else "<="
            where_clauses.append(f"geo_metadata.submission_year {comparison} ?")
            params.append(values[0])
            continue
        if filter_name == "required_type":
            # Each count in Breakdown narrows the currently matching studies.
            for value in values:
                where_clauses.append("has_filter_value(geo_metadata.data_type, ?, 'data_type')")
                params.append(value)
            continue
        if filter_name in REPORTING_COLUMNS:
            if "yes" in values:
                where_clauses.append(f"geo_metadata.{REPORTING_COLUMNS[filter_name]} = 'Yes'")
            continue
        if filter_name == "period":
            if "paper" in values:
                where_clauses.append("geo_metadata.submission_year BETWEEN 2002 AND 2025")
            continue
        if filter_name == "evidence":
            if "linked" in values and _table_exists(conn, "evidence_rows"):
                where_clauses.append(
                    "EXISTS (SELECT 1 FROM evidence_rows er WHERE er.gse_id = geo_metadata.gse_id)"
                )
            if "supplement_repair" in values and _table_exists(conn, "supplement_repair_rows"):
                where_clauses.append(
                    "EXISTS (SELECT 1 FROM supplement_repair_rows sr WHERE sr.gse_id = geo_metadata.gse_id)"
                )
            continue

        column = FILTER_COLUMNS.get(filter_name)
        if not column or not values:
            continue
        source_column = f"geo_metadata.{column}"
        matches = [f"has_filter_value({source_column}, ?, ?)" for _ in values]
        where_clauses.append(f"({' OR '.join(matches)})")
        for value in values:
            params.extend([value, filter_name])

    return (" AND ".join(where_clauses) if where_clauses else "1=1"), params


def _linked_counts(conn, table, where="1=1", params=()):
    """Count notes and distinct studies only for GSEs in the selected Atlas set."""
    if not _table_exists(conn, table):
        return 0, 0
    return conn.execute(
        f"""
        SELECT COUNT(*), COUNT(DISTINCT gse_id)
        FROM {table}
        WHERE gse_id IN (SELECT gse_id FROM geo_metadata WHERE {where})
        """,
        params,
    ).fetchone()


def get_figure_rows(query=None, filters=None):
    """Keep every point in place, marking all matches across result pages."""
    with closing(get_db_connection()) as conn:
        where, params = _build_where(conn, query, filters)
        return _row_list(
            conn.execute(
                f"""
            SELECT object_id, organism, data_type, ({where}) AS matches,
                   EXISTS (SELECT 1 FROM evidence_rows e
                           WHERE e.gse_id = geo_metadata.gse_id) AS evidence_count
            FROM geo_metadata ORDER BY catalog_order
            """,
                params,
            )
        )


def get_atlas_summary():
    """Calculate the collection and manuscript totals displayed on About."""
    with closing(get_db_connection()) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COUNT(CASE WHEN submission_year BETWEEN 2002 AND 2025 THEN 1 END) AS paper_total,
                   COALESCE(SUM(sample_size), 0) AS sample_total,
                   COUNT(CASE WHEN CAST(pmid AS TEXT) != ''
                                   OR TRIM(pmcid) != ''
                                   OR TRIM(doi) != '' THEN 1 END) AS publication_links,
                   COUNT(CASE WHEN EXISTS (
                       SELECT 1 FROM evidence_rows e WHERE e.gse_id = geo_metadata.gse_id
                   ) THEN 1 END) AS studies_with_evidence
            FROM geo_metadata
            """
        ).fetchone()
    return dict(row)


def get_archived_entries():
    """Map previously assigned URLs to their original GEO accessions."""
    with closing(get_db_connection()) as conn:
        return dict(conn.execute("SELECT object_id, gse_id FROM geo_archive"))


def submission_year_bounds():
    """The complete GEO collection defines the available range, even on an empty search."""
    with closing(get_db_connection()) as conn:
        return tuple(
            conn.execute(
                "SELECT MIN(submission_year), MAX(submission_year) FROM geo_metadata"
            ).fetchone()
        )


def get_filter_options(query=None, filters=None):
    """Return filter options with counts for the repository sidebar."""
    with closing(get_db_connection()) as conn:
        where, params = _build_where(conn, query, {**(filters or {}), "period": ["paper"]})
        period_count = conn.execute(
            f"SELECT COUNT(*) FROM geo_metadata WHERE {where}", params
        ).fetchone()[0]
        other = {k: v for k, v in (filters or {}).items() if k != "evidence"}
        where, params = _build_where(conn, query, other)
        _, evidence_count = _linked_counts(conn, "evidence_rows", where, params)
        _, repair_count = _linked_counts(conn, "supplement_repair_rows", where, params)
        organisms = _value_counts(conn, "organism", 1000)
        missing = conn.execute(
            "SELECT COUNT(*) FROM geo_metadata WHERE has_filter_value(organism, 'Unrecorded', 'organism')"
        ).fetchone()[0]
        if missing:
            organisms.append({"value": "Unrecorded", "count": missing})

        data_types = _facet_value_counts(conn, "data_type", "data_type", 80)
        strategies = _facet_value_counts(conn, "library_strategy", "library_strategy", 80)
        countries = _facet_value_counts(conn, "sample_country", "country", 300)
        options = {
            "year_bounds": submission_year_bounds(),
            "period": [{"value": "paper", "count": period_count}],
            "organisms": organisms,
            "data_types": data_types[:12],
            "data_types_more": data_types[12:],
            "library_strategies": strategies[:12],
            "library_strategies_more": strategies[12:],
            "trimesters": _facet_value_counts(conn, "pregnancy_trimester", "trimester", 20),
            "countries": countries[:12],
            "countries_more": countries[12:],
            "evidence": [
                {"value": "linked", "label": "Workbook evidence linked", "count": evidence_count},
                {
                    "value": "supplement_repair",
                    "label": "Supplement repair finding",
                    "count": repair_count,
                },
            ],
        }
        for name in REPORTING_COLUMNS:
            # Each reporting flag is counted within the other active filters.
            where, params = _build_where(conn, query, {**(filters or {}), name: ["yes"]})
            count = conn.execute(
                f"SELECT COUNT(*) FROM geo_metadata WHERE {where}", params
            ).fetchone()[0]
            options[name] = [{"value": "yes", "count": count}]
        order = ["1st", "2nd", "3rd", "Premature", "Term"]
        options["trimesters"].sort(
            key=lambda option: (
                order.index(option["value"]) if option["value"] in order else len(order)
            )
        )
        if query or filters:
            # Retain the full list of choices. Each count reflects the query
            # and all filters except its own group, as on the static site.
            groups = {
                "organism": "organisms",
                "data_type": "data_types",
                "library_strategy": "library_strategies",
                "trimester": "trimesters",
                "country": "countries",
            }
            for name, key in groups.items():
                other = {k: v for k, v in (filters or {}).items() if k != name}
                where, params = _build_where(conn, query, other)
                column = FILTER_COLUMNS[name]
                counts = Counter()
                for row in conn.execute(f"SELECT {column} FROM geo_metadata WHERE {where}", params):
                    counts.update(set(_filter_values(row[0], name)))
                for option in options[key] + options.get(key + "_more", []):
                    option["count"] = counts[option["value"]]
    return options


def search_with_filters(query=None, filters=None, page=1, per_page=25):
    """Search and filter repository rows with pagination."""
    page = max(page, 1)
    with closing(get_db_connection()) as conn:
        offset = (page - 1) * per_page
        where_sql, params = _build_where(conn, query=query, filters=filters)
        selected_columns = ", ".join(_select_columns(TABLE_COLUMNS) + REPOSITORY_COUNT_COLUMNS)
        if query:
            selected_columns += ", matched_person(geo_metadata.object_id) AS matched_researcher"

        rows = conn.execute(
            f"""
            SELECT {selected_columns}
            FROM geo_metadata
            {EVIDENCE_JOIN}
            LEFT JOIN (
                SELECT gse_id, COUNT(*) AS repair_count
                FROM supplement_repair_rows
                GROUP BY gse_id
            ) sr ON sr.gse_id = geo_metadata.gse_id
            WHERE {where_sql}
            ORDER BY catalog_order
            LIMIT ? OFFSET ?
            """,
            params + [per_page, offset],
        ).fetchall()
        people = "COUNT(matched_person(geo_metadata.object_id))" if query else "0"
        total, name_count = conn.execute(
            f"SELECT COUNT(*), {people} FROM geo_metadata WHERE {where_sql}", params
        ).fetchone()

    return {
        "results": _row_list(rows),
        "name_count": name_count,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page,
    }


def export_rows(query=None, filters=None, limit=10000):
    """Return raw rows for CSV export using the current repository query."""
    with closing(get_db_connection()) as conn:
        where_sql, params = _build_where(conn, query=query, filters=filters)
        selected_columns = ", ".join(_select_columns(EXPORT_COLUMNS) + REPOSITORY_COUNT_COLUMNS[:1])
        rows = conn.execute(
            f"""
            SELECT {selected_columns}
            FROM geo_metadata
            {EVIDENCE_JOIN}
            WHERE {where_sql}
            ORDER BY catalog_order
            LIMIT ?
            """,
            params + [limit],
        ).fetchall()
    return _row_list(rows)


def get_all_entries(page=1, per_page=25):
    """Compatibility wrapper for API callers."""
    return search_with_filters(page=page, per_page=per_page)


def search_entries(query, page=1, per_page=25):
    """Compatibility wrapper for API callers."""
    return search_with_filters(query=query, page=page, per_page=per_page)


def get_entry_by_id(object_id):
    """Get a single entry by its object_id."""
    with closing(get_db_connection()) as conn:
        result = conn.execute(
            "SELECT * FROM geo_metadata WHERE object_id = ?", [object_id]
        ).fetchone()
    return dict(result) if result else None


def get_entry_evidence(gse_id, limit=-1):
    """Return all non-contact evidence for the reader. Keep the search index unchanged."""
    if not gse_id:
        return []

    with closing(get_db_connection()) as conn:
        if not _table_exists(conn, "evidence_rows"):
            return []

        rows = conn.execute(
            """
            SELECT
                paper_key,
                question,
                answer,
                confidence,
                quote,
                source,
                evidence_source_type,
                selected,
                reason,
                pmcid,
                doi
            FROM evidence_rows
            WHERE gse_id = ? AND question NOT LIKE 'Supervisor/Contact/%'
            ORDER BY
                CASE
                    WHEN question = 'Main topic of the publication' THEN 1
                    WHEN question = 'Sampling timing during pregnancy' THEN 2
                    WHEN question LIKE 'Samples collected at single pregnancy time point%' THEN 3
                    WHEN question LIKE 'Gestational Age%' THEN 4
                    WHEN question LIKE 'Birthweight%' THEN 5
                    WHEN question LIKE 'Samples from pregnancy complications%' THEN 6
                    WHEN question LIKE 'Pregnancy complications%' THEN 7
                    WHEN question LIKE 'Fetal complications%' THEN 8
                    WHEN quote IS NOT NULL AND TRIM(quote) != '' THEN 9
                    ELSE 10
                END,
                selected DESC, id
            LIMIT ?
            """,
            [gse_id, limit],
        ).fetchall()
    return _row_list(rows)


def get_entry_evidence_summary(gse_id):
    """Return compact evidence counts for a GEO study."""
    if not gse_id:
        return {"evidence_count": 0, "repair_count": 0}

    with closing(get_db_connection()) as conn:
        evidence_count = 0
        repair_count = 0
        if _table_exists(conn, "evidence_rows"):
            evidence_count = conn.execute(
                "SELECT COUNT(*) FROM evidence_rows WHERE gse_id = ? AND question NOT LIKE 'Supervisor/Contact/%'",
                [gse_id],
            ).fetchone()[0]
        if _table_exists(conn, "supplement_repair_rows"):
            repair_count = conn.execute(
                "SELECT COUNT(*) FROM supplement_repair_rows WHERE gse_id = ? AND question NOT LIKE 'Supervisor/Contact/%'",
                [gse_id],
            ).fetchone()[0]
    return {"evidence_count": evidence_count, "repair_count": repair_count}


def get_entry_supplement_repairs(gse_id, limit=-1):
    """Return supplement repair findings linked to a GEO study."""
    if not gse_id:
        return []

    with closing(get_db_connection()) as conn:
        if not _table_exists(conn, "supplement_repair_rows"):
            return []

        rows = conn.execute(
            """
            SELECT
                paper_key,
                question,
                paper_answer,
                supplement_answer,
                merge_action,
                confidence,
                quote,
                source,
                reason
            FROM supplement_repair_rows
            WHERE gse_id = ? AND question NOT LIKE 'Supervisor/Contact/%'
            ORDER BY id
            LIMIT ?
            """,
            [gse_id, limit],
        ).fetchall()
    return _row_list(rows)


def clean_display(value, fallback="Not reported"):
    """Normalize display values for templates and API consumers."""
    return _clean_value(value) or fallback
