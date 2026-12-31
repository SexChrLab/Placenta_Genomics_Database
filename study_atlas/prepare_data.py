"""Prepare the two local catalogs from the lab's repository_entries folder."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import import_datasets
import import_geo
from atlas_config import INPUT_DIR, PROJECT


def prepare(
    entries,
    output,
    *,
    previous=import_geo.URL_MAP,
    organisms=import_geo.ORGANISMS,
    coverage=import_datasets.SOURCE_COVERAGE,
):
    """Keep both catalogs together and leave an existing release untouched."""
    if output.exists():
        raise FileExistsError(f"Choose a fresh output directory. {output} already exists.")
    geo = entries / "GEO_entries.xlsx"
    other = entries / "Other_repositories_entries.xlsx"
    for path in (geo, other, previous, organisms, coverage):
        if not path.is_file():
            raise FileNotFoundError(f"Missing input: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "catalogs"
        records = import_datasets.prepare(other, coverage)
        import_datasets.write_catalog(candidate / "data" / "repositories.json", records)
        import_geo.prepare(candidate / "geo_lab.db", geo, previous, organisms)
        candidate.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entries", type=Path, default=PROJECT.parent / "repository_entries")
    parser.add_argument("--output", type=Path, default=INPUT_DIR)
    parser.add_argument(
        "--previous",
        type=Path,
        default=import_geo.URL_MAP,
        help="Previous GEO database or accession-to-URL map",
    )
    parser.add_argument("--organisms", type=Path, default=import_geo.ORGANISMS)
    parser.add_argument("--coverage", type=Path, default=import_datasets.SOURCE_COVERAGE)
    args = parser.parse_args()
    try:
        prepare(**vars(args))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
