"""Generate a standalone GitHub Pages build of the Placenta Study Atlas."""

import argparse
import json
import shutil
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import render_template

from app import app
from atlas_config import BASE_PATH, PROJECT, normalize_base_path, require_inputs
from database import (
    EXPORT_COLUMNS,
    REPORTING_COLUMNS,
    SEARCH_FIELDS,
    _facet_values,
    get_archived_entries,
    get_atlas_summary,
    get_db_connection,
    get_entry_evidence,
    get_entry_evidence_summary,
    get_entry_supplement_repairs,
    get_filter_options,
    search_with_filters,
)
from datasets import dataset_summary, generate_datasets
from paper_figures import submission_timeline
from researchers import researchers
from study_figure import study_figure

FILTER_KEYS = (
    "organism",
    "data_type",
    "library_strategy",
    "trimester",
    "country",
    "evidence",
    "from_year",
    "to_year",
    *REPORTING_COLUMNS,
)


# Only these files belong in the public build. Never copy a developer's
# entire working tree or arbitrary data files added to static/.
PUBLIC_ASSETS = (
    "atlas.svg",
    "source-sans-3.woff2",
    "source-sans-3-italic.woff2",
    "SourceSans3-OFL.txt",
    "datasets.css",
    "record.css",
    "reporting.css",
    "style.css",
    "suggest.css",
    "summary.css",
    "years.css",
    "about.js",
    "atlas.js",
    "datasets.js",
    "entry.js",
    "figures.js",
    "repository.js",
    "researchers.js",
    "studies.js",
    "suggest.js",
    "summary.js",
    "years.js",
    *(f"figures/Figure_{i}.png" for i in range(1, 7)),
    "figures/Supplementary_Figure_2.png",
    "figures/Supplementary_Figure_3.png",
)


def _copy_assets(destination):
    source = PROJECT / "static"
    for name in PUBLIC_ASSETS:
        asset = source / name
        if asset.resolve() != asset or not asset.is_file():
            raise ValueError(f"Missing or linked asset: {name}")
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(asset, target)


def _write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".html":
        content = "\n".join(line.rstrip() for line in content.splitlines()) + "\n"
    path.write_text(content, encoding="utf-8")


def _study_index_record(entry, repository_row):
    country = entry.get("sample_country")
    evidence_count = int(repository_row.get("evidence_count") or 0)
    repair_count = int(repository_row.get("repair_count") or 0)
    evidence_filters = []
    if evidence_count:
        evidence_filters.append("linked")
    if repair_count:
        evidence_filters.append("supplement_repair")

    search_text = " ".join(str(entry.get(field) or "") for field in SEARCH_FIELDS).casefold()

    return {
        **{field: entry[field] for field in EXPORT_COLUMNS},
        "evidence_count": evidence_count,
        "repair_count": repair_count,
        "submission_year": entry["submission_year"],
        "filters": {
            "organism": _facet_values(entry.get("organism"), "organism"),
            "data_type": _facet_values(entry.get("data_type"), "data_type"),
            "library_strategy": _facet_values(entry.get("library_strategy"), "library_strategy"),
            "trimester": _facet_values(entry.get("pregnancy_trimester"), "trimester"),
            "country": _facet_values(country, "country"),
            "evidence": evidence_filters,
            **{
                name: ["yes"] if entry[column] == "Yes" else []
                for name, column in REPORTING_COLUMNS.items()
            },
            "period": ["paper"] if 2002 <= (entry.get("submission_year") or 0) <= 2025 else [],
        },
        "search": search_text,
        "researchers": researchers(entry),
    }


def generate(output_dir, base_path=BASE_PATH):
    """Only expose a completed build. Never delete or overwrite an existing directory."""
    output = Path(output_dir).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Choose a fresh output directory. {output} already exists.")
    base_path = normalize_base_path(base_path)
    require_inputs()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        build = Path(tmp) / "site"
        _copy_assets(build / "static")
        _render(build, base_path)
        build.rename(output)
    print(f"Generated {output} for {base_path}")


def _render(output, base_path):
    page_context = {
        "site_base": base_path,
        "page_suffix": ".html",
        "static_site": True,
    }

    with closing(get_db_connection()) as conn:
        entries = [
            dict(row) for row in conn.execute("SELECT * FROM geo_metadata ORDER BY catalog_order")
        ]
    repository_data = search_with_filters(page=1, per_page=max(len(entries), 1))
    repository_rows = {row["object_id"]: row for row in repository_data["results"]}
    repository_data["results"] = repository_data["results"][:25]
    repository_data["per_page"] = 25
    repository_data["total_pages"] = (repository_data["total"] + 24) // 25

    selected_filters = {key: [] for key in FILTER_KEYS}
    atlas = get_atlas_summary()
    figure = study_figure(repository_rows.values())
    with app.app_context():
        filter_options = get_filter_options()
        generate_datasets(output, page_context)
        _write_text(output / "404.html", render_template("404.html", **page_context))
        _write_text(
            output / "suggest.html",
            render_template("suggest.html", active_page="suggest", **page_context),
        )
        _write_text(
            output / "about.html",
            render_template(
                "about.html",
                atlas=atlas,
                other=dataset_summary(),
                paper=submission_timeline(),
                figure=figure,
                active_page="about",
                **page_context,
            ),
        )
        for template in ("index.html", "repository.html"):
            _write_text(
                output / template,
                render_template(
                    template,
                    data=repository_data,
                    figure=figure,
                    export_fields=EXPORT_COLUMNS + ["evidence_count"],
                    query="",
                    filter_options=filter_options,
                    selected_filters=selected_filters,
                    active_filter_count=0,
                    active_page="repository",
                    **page_context,
                ),
            )

        for key, accession in get_archived_entries().items():
            _write_text(
                output / "entry" / f"{key}.html",
                render_template(
                    "archived.html", gse_id=accession, active_page="repository", **page_context
                ),
            )
        for index, entry in enumerate(entries, start=1):
            _write_text(
                output / "entry" / f"{entry['object_id']}.html",
                render_template(
                    "entry.html",
                    entry=entry,
                    evidence=get_entry_evidence(entry.get("gse_id")),
                    evidence_summary=get_entry_evidence_summary(entry.get("gse_id")),
                    supplement_repairs=get_entry_supplement_repairs(entry.get("gse_id")),
                    active_page="repository",
                    entry_previous=entries[index - 2]["object_id"] if index > 1 else None,
                    entry_next=entries[index]["object_id"] if index < len(entries) else None,
                    entry_page=(index - 1) // 25 + 1,
                    **page_context,
                ),
            )
            if index % 200 == 0:
                print(f"Generated {index:,} of {len(entries):,} study pages")

    studies = [_study_index_record(entry, repository_rows[entry["object_id"]]) for entry in entries]
    _write_text(
        output / "data" / "studies.json",
        json.dumps(studies, ensure_ascii=False, separators=(",", ":")),
    )
    _write_text(output / ".nojekyll", "")

    print(f"Generated {len(entries):,} GEO study pages")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=PROJECT / "dist", help="Fresh output directory"
    )
    parser.add_argument(
        "--base-path",
        default=BASE_PATH,
        help="URL path where GitHub Pages will serve the site",
    )
    args = parser.parse_args()
    try:
        generate(args.output, args.base_path)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
