"""Private review queue for missing public datasets. Never writes to the Atlas."""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote, urlsplit

import click
from flask import Blueprint, current_app, request
from werkzeug.exceptions import RequestEntityTooLarge

from database import get_db_connection
from datasets import _catalog
from import_datasets import REPOSITORIES

suggestions = Blueprint("suggestions", __name__)
LIMITS = {
    "dataset_title": 500,
    "repository": 64,
    "accession": 80,
    "dataset_url": 2048,
    "species": 100,
    "data_type": 150,
    "comments": 3000,
    "name": 150,
    "email": 254,
}
PATTERNS = {"GEO": r"GSE\d+", **{repo: spec[1] for repo, spec in REPOSITORIES.items()}}
REPO_NAMES = {name.lower(): name for name in [*PATTERNS, "Other", "Unknown"]}
MAX_BODY = 65536


def _queue():
    path = Path(
        current_app.config.get("SUGGESTIONS_DB")
        or Path(current_app.instance_path) / "suggestions.sqlite"
    )
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS suggestions (
                id INTEGER PRIMARY KEY, submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                dataset_title TEXT NOT NULL, repository TEXT NOT NULL, accession TEXT NOT NULL,
                dataset_url TEXT NOT NULL, species TEXT, data_type TEXT, comments TEXT,
                name TEXT, email TEXT, status TEXT NOT NULL DEFAULT 'Pending', reviewed_at TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS suggestion_accession
                ON suggestions(repository, accession COLLATE NOCASE) WHERE accession != '';
            CREATE UNIQUE INDEX IF NOT EXISTS suggestion_url
                ON suggestions(dataset_url) WHERE accession = '';
        """)
        return conn
    except Exception:
        conn.close()
        raise


def _error(message, status=400, **details):
    return {"ok": False, "message": message, **details}, status


def _url_accession(url):
    """Recognize repository links without contacting any external service."""
    parts = urlsplit(url)
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.username is not None
        or parts.port == 0
        or re.search(r"[\s\\]", url)
    ):
        raise ValueError
    sites = ("ncbi.nlm.nih.gov", "ebi.ac.uk", "massive.ucsd.edu", "metabolomicsworkbench.org")
    if not any(parts.hostname == host or parts.hostname.endswith("." + host) for host in sites):
        return ""
    # A publication URL need not contain any accession. Infer only a single clear match.
    matches = re.findall(
        r"\b(?:" + "|".join(PATTERNS.values()) + r")\b",
        unquote(parts.path + "?" + parts.query),
        re.I | re.ASCII,
    )
    return matches[0] if len(matches) == 1 else ""


def _validate(item):
    for field, limit in LIMITS.items():
        value = item[field]
        if (
            not isinstance(value, str)
            or len(value) > limit
            or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]", value)
        ):
            return _error(f"Enter text of at most {limit} characters.", field=field)
        item[field] = value.strip() if field == "comments" else " ".join(value.split())

    if not item["dataset_title"]:
        return _error("Enter a dataset or study title.", field="dataset_title")
    repo = REPO_NAMES.get(item["repository"].lower() or "unknown")
    if not repo:
        return _error("Choose a repository, Other or Unknown.", field="repository")
    accession = item["accession"]
    if item["dataset_url"]:
        try:
            detected = _url_accession(item["dataset_url"])
        except ValueError:
            return _error("Enter a complete http:// or https:// link.", field="dataset_url")
        if detected and accession and detected.lower() != "".join(accession.split()).lower():
            return _error(
                "The accession and repository link identify different datasets.",
                field="dataset_url",
            )
        accession = accession or detected
    elif not accession:
        return _error("Enter an accession or a public link.", field="accession")

    if accession:
        compact = "".join(accession.split())
        detected = next(
            (
                name
                for name, pattern in PATTERNS.items()
                if re.fullmatch(pattern, compact, re.I | re.ASCII)
            ),
            None,
        )
        if detected is None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]*", accession):
            return _error(
                "Enter a single accession or use the public link field.", field="accession"
            )
        if accession.lower().startswith(("http:", "https:")):
            return _error("Enter the URL in the public link field.", field="accession")
        if repo in PATTERNS and repo != detected:
            hint = " Include the version, for example phs000123.v1.p1." if repo == "dbGaP" else ""
            return _error(f"Check the accession for {repo}." + hint, field="accession")
        if detected:
            repo = detected
            item["accession"] = compact.lower() if repo == "dbGaP" else compact.upper()

    item["repository"] = repo
    if item["email"] and not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", item["email"]):
        return _error("Enter a valid email address or leave it blank.", field="email")


def _existing_path(item):
    accession = item["accession"]
    if not accession:
        return None
    if item["repository"] == "GEO":
        with closing(get_db_connection()) as conn:
            row = conn.execute(
                "SELECT object_id FROM geo_metadata WHERE gse_id = ?", (accession,)
            ).fetchone()
        return f"entry/{row[0]}" if row else None
    return next(
        (
            "dataset/" + row["key"]
            for row in _catalog()
            if row["database"] == item["repository"] and row["accession"] == accession
        ),
        None,
    )


@suggestions.after_request
def identify_queue(response):
    # Some static hosts advertise POST for all paths. Only offer the form on our own API.
    if request.method == "OPTIONS":
        response.headers["X-Atlas-Suggestions"] = "1"
    response.headers["Cache-Control"] = "no-store"
    return response


@suggestions.post("/api/suggestions")
def submit():
    """Accept only JSON. Browsers cannot post it cross-origin without preflight."""
    if (
        request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/")
        or request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
    ):
        return _error("Open the submission form on the Atlas website.", 403)
    if request.mimetype != "application/json":
        return _error("Send the suggestion as JSON.", 415)
    try:
        request.max_content_length = MAX_BODY
        payload = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return _error("The suggestion is too long. Shorten your notes and try again.", 413)
    except RecursionError:
        payload = None
    if not isinstance(payload, dict):
        return _error("Enter the dataset information and try again.")
    item = {field: payload.get(field, "") for field in LIMITS}
    problem = _validate(item)
    if problem:
        return problem
    field = "accession" if payload.get("accession", "").strip() else "dataset_url"
    try:
        existing = _existing_path(item)
        if existing:
            return _error(
                "This dataset is already in the Atlas.", 409, field=field, existing_path=existing
            )
        with closing(_queue()) as conn, conn:
            conn.execute(
                "INSERT INTO suggestions ("
                + ", ".join(LIMITS)
                + ") VALUES ("
                + ", ".join(":" + key for key in LIMITS)
                + ")",
                item,
            )
    except sqlite3.IntegrityError:
        return _error("This dataset has already been suggested.", 409, field=field)
    except (OSError, sqlite3.Error, ValueError):
        return _error("We could not save your suggestion. Please try again later.", 503)
    return {
        "ok": True,
        "status": "Pending",
        "message": "Your dataset suggestion is pending review.",
    }, 201


@suggestions.cli.command("list")
def list_pending():
    """List pending suggestions privately in the terminal."""
    with closing(_queue()) as conn:
        rows = conn.execute("SELECT * FROM suggestions WHERE status = 'Pending' ORDER BY id")
        for row in rows:
            click.echo(json.dumps(dict(row), indent=2))


@suggestions.cli.command("review")
@click.argument("id", type=click.IntRange(min=1))
@click.option("--status", type=click.Choice(["reviewed", "declined"]), required=True)
def review(id, status):
    """Record a review decision without changing either public catalog."""
    with closing(_queue()) as conn, conn:
        result = conn.execute(
            "UPDATE suggestions SET status=?, reviewed_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND status='Pending'",
            (status.title(), id),
        )
        if not result.rowcount:
            raise click.ClickException("No pending suggestion has that ID.")
    click.echo(f"Marked suggestion {id} as {status}.")
