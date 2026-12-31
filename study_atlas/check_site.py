"""Verify the static site offline, including links under the GitHub project path."""

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from atlas_config import BASE_PATH, PROJECT, normalize_base_path
from generate_static_site import PUBLIC_ASSETS

PAGES = {"index", "repository", "datasets", "about", "suggest", "404"}
DETAIL = re.compile(r"(?:entry/[0-9]+|dataset/[\w.-]+)\.html")


class PageLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in {"href", "src"} and value:
                self.links.add(value)


def check_site(folder, base_path=BASE_PATH):
    """Check the release directory only. No database or internet access required."""
    base = normalize_base_path(base_path)
    required = {f"{name}.html" for name in PAGES} | {f"static/{name}" for name in PUBLIC_ASSETS}
    required.update({".nojekyll", "data/studies.json", "data/datasets.json"})
    files = set()
    for item in folder.rglob("*"):
        name = item.relative_to(folder).as_posix()
        if item.is_symlink():
            raise ValueError(f"Unexpected symlink: {name}")
        if item.is_file():
            if name not in required and not DETAIL.fullmatch(name):
                raise ValueError(f"Unexpected public file: {name}")
            files.add(name)
    if required - files:
        raise ValueError(f"Missing files: {sorted(required - files)}")

    for index, directory, key in (
        ("studies", "entry", "object_id"),
        ("datasets", "dataset", "key"),
    ):
        text = (folder / "data" / f"{index}.json").read_text(encoding="utf-8")
        if "@" in text:
            raise ValueError(f"Check {index}.json for contact addresses")
        rows = json.loads(text)
        pages = {f"{directory}/{row[key]}.html" for row in rows}
        if not rows or len(pages) != len(rows) or pages - files:
            raise ValueError(f"Missing or duplicate record pages in {index}.json")

    html = sorted(name for name in files if name.endswith(".html"))
    for name in html:
        text = (folder / name).read_text(encoding="utf-8")
        if f'data-site-base="{base}"' not in text:
            raise ValueError(f"Wrong base path in {name}")
        parser = PageLinks()
        parser.feed(text)
        parser.close()
        for url in parser.links:
            link = urlsplit(url)
            if link.scheme in {"https", "http", "mailto"} or not link.path:
                continue
            path = unquote(link.path)
            target = path[len(base) :] or "index.html"
            if link.netloc or not path.startswith(base) or target not in files:
                raise ValueError(f"Broken local link in {name}: {url}")
    print(f"Verified {len(html):,} pages and {len(files):,} files at {base}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=PROJECT / "dist")
    parser.add_argument("--base-path", default=BASE_PATH)
    args = parser.parse_args()
    try:
        check_site(args.public, args.base_path)
    except (OSError, ValueError) as error:
        parser.error(str(error))
