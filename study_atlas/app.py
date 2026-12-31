"""
Flask application for the Placenta Study Atlas.

Search GEO and five other repositories, with separate records and publication evidence.
"""

import csv
import io
import re
from collections import Counter

from flask import Flask, Response, jsonify, redirect, render_template, request, url_for

from atlas_config import require_inputs
from database import (
    EXPORT_COLUMNS,
    REPORTING_COLUMNS,
    _facet_values,
    clean_display,
    export_rows,
    geo_researchers,
    get_archived_entries,
    get_atlas_summary,
    get_entry_by_id,
    get_entry_evidence,
    get_entry_evidence_summary,
    get_entry_supplement_repairs,
    get_figure_rows,
    get_filter_options,
    search_with_filters,
    submission_year_bounds,
)
from datasets import dataset_pages, dataset_researchers, dataset_summary
from paper_figures import submission_timeline
from researchers import name_parts
from study_contacts import study_contacts
from study_figure import study_figure
from suggestions import suggestions

app = Flask(__name__)
app.register_blueprint(dataset_pages)
app.register_blueprint(suggestions)
app.jinja_env.filters["display"] = clean_display
app.jinja_env.filters["study_contacts"] = study_contacts
app.jinja_env.filters["name_parts"] = name_parts


@app.template_global()
def other_researchers(datasets):
    """One group per accession in the opposite index, for cross-repository hits."""
    groups = geo_researchers().values() if datasets else dataset_researchers()
    return [[name for name, role in group] for group in groups if group]


@app.template_filter("sample_location")
def sample_location(value):
    return value if _facet_values(value, "country") else ""


@app.template_filter("reading_excerpt")
def reading_excerpt(value):
    """Prefer whole introductory sentences, without altering the full text."""
    value = " ".join(value.split())
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s+[A-Z])", value[:320])]
    if ends and ends[-1] >= 90:
        return value[: ends[-1]]
    return value[:295].rsplit(" ", 1)[0].rstrip(",.") + "…"


@app.template_filter("answer")
def display_answer(value):
    """Preserve explicit negative answers in reporting and evidence fields."""
    return "No" if str(value).strip() == "No" else clean_display(value)


@app.template_filter("evidence_topics")
def evidence_topics(notes, supplements):
    """Preserve all answers and their sources. Supplement rows annotate existing notes."""
    headings = {
        "Publication topic": ("Main topic",),
        "Sampling": (
            "Sampling timing",
            "Samples collected at",
            "Offspring delivered",
            "Hospital/",
            "Country where",
        ),
        "Pregnancy and offspring": (
            "Gestational Age",
            "Birthweight",
            "Weight of offspring",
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
    topics = {title: {} for title in headings}
    actions = {(s["paper_key"], s["question"], s["quote"]): s["merge_action"] for s in supplements}
    for note in notes:
        question = note["question"]
        heading = next(
            (name for name, prefixes in headings.items() if question.startswith(prefixes)),
            "Other questions",
        )
        group = topics.setdefault(heading, {})
        label = question.split(" (yes/no")[0].removesuffix(" (list)")
        item = group.setdefault(question, dict(label=label, answers={}, supplements=0))
        is_supplement = note["evidence_source_type"] in ("Supplement repair", "Supplement")
        action = (
            actions.get((note["paper_key"], question, note["quote"])) if is_supplement else None
        )
        item["supplements"] += int(is_supplement)
        # Some location excerpts are correspondence addresses. Keep any
        # institution quoted after an email, without the sender's identity.
        quote = note["quote"] or ""
        if "@" in quote:
            tail = re.split(r"\S+@\S+", quote)[-1].strip()
            quote = "[email omitted] " + tail if re.search(r"[a-zA-Z]", tail) else ""
        withheld = (note["quote"] and not quote) or quote.lower().startswith(
            ("address correspondence", "correspondence", "corresponding author")
        )
        answer = (note["answer"] or "").strip() or "Not reported"
        if note.get("selected"):
            item["selected"] = answer
        item["answers"].setdefault(answer, []).append(
            dict(note, quote=quote, action=action, supplement=is_supplement, withheld=withheld)
        )
    return {heading: items for heading, items in topics.items() if items}


@app.template_filter("characteristic_groups")
def characteristic_groups(value):
    """Group GEO terms without assuming alignment between independent lists."""
    groups = {}
    for term in (value or "").split("|"):
        # GEO occasionally embeds an email in a free-text reagent description.
        term = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[email omitted]", term.strip())
        if not term:
            continue
        name, separator, detail = term.partition(":")
        # A colon deep in a paragraph (for example, a ratio in a description)
        # is part of the value. Keep the entire passage, including that colon.
        if not separator or not name.strip() or not detail.strip() or len(name.strip()) > 150:
            name, detail = "Other characteristics", term
        groups.setdefault(name.strip(), []).append(detail.strip())
    return groups.items()


def _selected_filters():
    # Mirror AtlasYears.read for bookmarks and server-rendered exports.
    def year(key):
        value = request.args.get(key, "")
        return int(value) if re.fullmatch(r"[1-9][0-9]{3}", value) else None

    start, end = year("from_year"), year("to_year")
    if start is None and end is None and request.args.get("period") == "paper":
        start, end = 2002, 2025
    if start is not None and end is not None and start > end:
        start, end = end, start
    first, last = submission_year_bounds()
    start = min(last, max(first, start or first))
    end = max(first, min(last, end or last))
    return {
        "organism": request.args.getlist("organism"),
        "data_type": request.args.getlist("data_type"),
        "required_type": list(dict.fromkeys(request.args.getlist("required_type"))),
        "library_strategy": request.args.getlist("library_strategy"),
        "trimester": request.args.getlist("trimester"),
        "country": request.args.getlist("country"),
        "evidence": request.args.getlist("evidence"),
        "from_year": [start] if start != first else [],
        "to_year": [end] if end != last else [],
        **{key: ["yes"] if "yes" in request.args.getlist(key) else [] for key in REPORTING_COLUMNS},
    }


def _active_filters(filters):
    return {key: values for key, values in filters.items() if values}


def _results_breakdown(figure_rows):
    """Reuse the study map’s complete match set, independent of pagination."""
    types = Counter()
    total = 0
    for row in figure_rows:
        if row["matches"]:
            total += 1
            types.update(set(_facet_values(row["data_type"], "data_type")) or {"Unrecorded"})
    return {"total": total, "types": types}


@app.route("/")
def index():
    """Open the working index directly, preserving bookmarked queries."""
    if request.args:
        return redirect(url_for("repository", **request.args))
    return repository()


@app.route("/suggest")
def suggest():
    return render_template("suggest.html", active_page="suggest")


@app.route("/about")
def about():
    atlas = get_atlas_summary()
    rows = get_figure_rows()
    return render_template(
        "about.html",
        atlas=atlas,
        other=dataset_summary(),
        paper=submission_timeline(),
        figure=study_figure(rows),
        active_page="about",
    )


@app.route("/repository")
def repository():
    """Filterable study list."""
    query = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    filters = _selected_filters()
    active_filters = _active_filters(filters)

    data = search_with_filters(
        query=query,
        filters=active_filters,
        page=page,
        per_page=25,
    )

    figure_rows = get_figure_rows(query, active_filters)
    return render_template(
        "index.html" if request.endpoint == "index" else "repository.html",
        data=data,
        figure=study_figure(figure_rows),
        results_breakdown=_results_breakdown(figure_rows),
        query=query,
        filter_options=get_filter_options(query, active_filters),
        selected_filters=filters,
        active_filter_count=sum(map(len, active_filters.values())),
        active_page="repository",
    )


@app.route("/repository/export.csv")
def repository_export():
    """Download the current study-index result as CSV."""
    query = request.args.get("q", "").strip()
    filters = _active_filters(_selected_filters())
    rows = export_rows(query=query, filters=filters)

    output = io.StringIO()
    fieldnames = EXPORT_COLUMNS + ["evidence_count"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: "'" + value
                if isinstance(value, str) and re.match(r"\s*[=+@-]", value)
                else value
                for key, value in row.items()
            }
        )

    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=placenta_study_index.csv"
    return response


@app.route("/entry/<int:object_id>")
def entry_detail(object_id):
    """Detail page for a single study."""
    entry = get_entry_by_id(object_id)
    if not entry:
        old_accession = get_archived_entries().get(object_id)
        if old_accession:
            return render_template("archived.html", gse_id=old_accession, active_page="repository")
        return render_template("404.html"), 404

    filters = _active_filters(_selected_filters())
    rows = get_figure_rows(request.args.get("q", "").strip(), filters)
    ids = [row["object_id"] for row in rows if row["matches"]]
    position = ids.index(object_id) if object_id in ids else None

    return render_template(
        "entry.html",
        entry=entry,
        evidence=get_entry_evidence(entry.get("gse_id")),
        evidence_summary=get_entry_evidence_summary(entry.get("gse_id")),
        supplement_repairs=get_entry_supplement_repairs(entry.get("gse_id")),
        entry_previous=ids[position - 1] if position else None,
        entry_next=ids[position + 1] if position is not None and position + 1 < len(ids) else None,
        entry_page=position // 25 + 1 if position is not None else 1,
        active_page="repository",
    )


@app.route("/api/search")
def api_search():
    """JSON API for search and filtered study-index requests."""
    query = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    filters = _active_filters(_selected_filters())
    return jsonify(search_with_filters(query=query, filters=filters, page=page))


if __name__ == "__main__":
    try:
        require_inputs()
    except FileNotFoundError as error:
        raise SystemExit(str(error)) from None
    app.run(host="127.0.0.1", port=5000, debug=False)
