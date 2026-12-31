"""Locations shared by the Atlas, static builder and local preview."""

import os
import re
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
BASE_PATH = "/Placenta_Genomics_Database/"
INPUT_DIR = Path(os.environ.get("ATLAS_INPUT_DIR") or PROJECT / "private").expanduser().resolve()
DB_PATH = INPUT_DIR / "geo_lab.db"
CATALOG_PATH = INPUT_DIR / "data" / "repositories.json"


def normalize_base_path(value):
    """Accept a URL path, never a host, file path with traversal, or query."""
    value = value.strip()
    if value in {"", "/"}:
        return "/"
    parts = value.strip("/").split("/")
    if value.startswith("//") or any(
        part in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9._~-]+", part) for part in parts
    ):
        raise ValueError("Use a path such as /Placenta_Genomics_Database/ or /.")
    return "/" + "/".join(parts) + "/"


def require_inputs():
    """Fail before creating any build output when a local catalog is missing."""
    missing = [str(path) for path in (DB_PATH, CATALOG_PATH) if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Missing Atlas inputs: "
            + ", ".join(missing)
            + ". Set ATLAS_INPUT_DIR to your prepared data directory. See README.md."
        )
