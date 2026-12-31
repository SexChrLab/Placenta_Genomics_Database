"""Exercise the release process with disposable inputs and no publication data."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from atlas_config import BASE_PATH, normalize_base_path
from check_site import check_site
from generate_static_site import _copy_assets, generate
from import_datasets import metadata_fields, write_catalog
from import_geo import old_keys
from prepare_data import prepare


class BuildTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_project_path(self):
        self.assertEqual(BASE_PATH, "/Placenta_Genomics_Database/")
        self.assertEqual(normalize_base_path("lab/atlas"), "/lab/atlas/")
        self.assertEqual(normalize_base_path("/"), "/")
        for value in ("//example.org", "../private", "/./", "https://example.org", "/a?b"):
            with self.subTest(path=value), self.assertRaises(ValueError):
                normalize_base_path(value)

    def test_never_replace_existing_data_or_site(self):
        marker = self.root / "keep.json"
        marker.write_text("original")
        with self.assertRaises(FileExistsError):
            generate(self.root)
        with self.assertRaises(FileExistsError):
            prepare(self.root, self.root)
        with self.assertRaises(FileExistsError):
            write_catalog(marker, [])
        self.assertEqual(marker.read_text(), "original")

    def test_failed_build_leaves_no_partial_files(self):
        output = self.root / "site"
        with (
            patch("generate_static_site.require_inputs"),
            patch("generate_static_site._render", side_effect=ValueError("invalid input")),
        ):
            with self.assertRaisesRegex(ValueError, "invalid input"):
                generate(output)
        self.assertFalse(output.exists())

    def test_stable_urls(self):
        path = self.root / "urls.csv"
        path.write_text("gse_id,object_id\nGSE1,42\nGSE2,2\n")
        self.assertEqual(old_keys(path), {"GSE1": 42, "GSE2": 2})
        for row in ["GSE2,42", "GSE1,2", "other,2", "GSE2,0"]:
            path.write_text("gse_id,object_id\nGSE1,42\n" + row + "\n")
            with self.subTest(row=row), self.assertRaises(ValueError):
                old_keys(path)

    def test_separate_metadata_from_reviewed_fields(self):
        fields = {f"Field {i}": i for i in range(32)}
        reviewed = {**fields, "Paper Keys": "", "Gemini Status": "No publication listed"}
        self.assertEqual(metadata_fields(reviewed), fields)
        with self.assertRaises(ValueError):
            metadata_fields({"unexpected": "", **reviewed})

    def test_public_build_checks(self):
        root = self.root
        _copy_assets(root / "static")
        (root / ".nojekyll").touch()
        for folder in ("dataset", "entry", "data"):
            (root / folder).mkdir()
        (root / "data" / "studies.json").write_text('[{"object_id":1}]')
        (root / "data" / "datasets.json").write_text('[{"key":"a"}]')
        page = (
            f'<body data-site-base="{BASE_PATH}"><a href="{BASE_PATH}about.html">About</a></body>'
        )
        for name in (
            "index",
            "repository",
            "datasets",
            "about",
            "suggest",
            "404",
            "entry/1",
            "dataset/a",
        ):
            (root / f"{name}.html").write_text(page)
        check_site(root)
        (root / "index.html").write_text(page.replace("about.html", "missing.html"))
        with self.assertRaisesRegex(ValueError, "Broken local link"):
            check_site(root)
        (root / "private.sqlite").touch()
        with self.assertRaisesRegex(ValueError, "Unexpected public file"):
            check_site(root)
