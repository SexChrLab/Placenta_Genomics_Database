"""Exercise the loopback preview without starting a server or using a real queue."""

import sqlite3
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import app
from atlas_config import BASE_PATH
from preview import create_preview, main


class TestPreview(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.public = self.root / "public"
        self.review = self.root / "review"
        self.queue = self.root / "private" / "suggestions.sqlite"
        for folder in (self.public, self.review):
            folder.mkdir()
            (folder / "index.html").write_text(folder.name)
        (self.public / "static").mkdir()
        (self.public / "static" / "style.css").write_text("body{}")
        (self.public / "suggest.html").write_text("form")
        (self.root / "offsite.txt").write_text("private")
        (self.public / "link").symlink_to(self.root / "offsite.txt")
        self.server = create_preview(self.public, self.review)
        self.client = self.server.test_client()

    def test_mounted_files(self):
        self.assertEqual(BASE_PATH, "/Placenta_Genomics_Database/")
        self.assertEqual(self.server.instance_path, app.instance_path)
        self.assertEqual(self.client.get("/").location, BASE_PATH)
        for path, text in [
            (BASE_PATH, "public"),
            (BASE_PATH + "suggest.html", "form"),
            ("/figure-review/", "review"),
            (BASE_PATH + "static/style.css", "body{}"),
        ]:
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_data(as_text=True), text)
                if text != "body{}":
                    self.assertEqual(response.cache_control.no_store, True)
        without_review = create_preview(self.public)
        self.assertEqual(without_review.test_client().get("/figure-review/").status_code, 404)

    def test_site_root_and_nested_path(self):
        for path, url in [("/", "/"), ("research/atlas", "/research/atlas/")]:
            with self.subTest(path=path):
                client = create_preview(self.public, base_path=path).test_client()
                with client.get("/", follow_redirects=True) as home:
                    self.assertEqual(home.request.path, url)
                    self.assertEqual(home.get_data(as_text=True), "public")
                with client.get(url + "static/style.css") as asset:
                    self.assertEqual(asset.get_data(as_text=True), "body{}")
                self.assertEqual(client.post(url + "api/suggestions", json={}).status_code, 404)
                enabled = create_preview(self.public, base_path=path, with_suggestions=True)
                options = enabled.test_client().options(url + "api/suggestions")
                self.assertEqual(options.headers.get("X-Atlas-Suggestions"), "1")
        with self.assertRaisesRegex(ValueError, "different"):
            create_preview(self.public, self.review, base_path="figure-review")

    def test_static_preview_does_not_accept_suggestions(self):
        api = BASE_PATH + "api/suggestions"
        self.assertNotIn("SUGGESTIONS_DB", self.server.config)
        self.assertEqual(self.client.options(api).status_code, 404)
        self.assertEqual(self.client.post(api, json={}).status_code, 404)
        with self.assertRaisesRegex(ValueError, "--with-suggestions"):
            create_preview(self.public, queue=self.queue)
        self.assertFalse(self.queue.exists())

    def test_no_outside_files(self):
        for path in (
            "/static/style.css",
            "/offsite.txt",
            "/private/suggestions.sqlite",
            BASE_PATH + "../offsite.txt",
            BASE_PATH + "%2e%2e/offsite.txt",
            BASE_PATH + "link",
            "/figure-review/suggest.html",
            BASE_PATH + "geo_lab.db",
        ):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        self.assertFalse(self.queue.exists())
        for folder in (self.public, self.review):
            with self.assertRaisesRegex(ValueError, "outside"):
                create_preview(
                    self.public,
                    self.review,
                    queue=folder / "private" / "queue.sqlite",
                    with_suggestions=True,
                )
        with self.assertRaisesRegex(ValueError, "index.html"):
            create_preview(self.root)

    def test_api_prefix(self):
        enabled = create_preview(self.public, with_suggestions=True)
        self.assertEqual(
            enabled.config["SUGGESTIONS_DB"],
            Path(app.instance_path).resolve() / "suggestions.sqlite",
        )
        client = create_preview(
            self.public, self.review, self.queue, with_suggestions=True
        ).test_client()
        api = BASE_PATH + "api/suggestions"
        options = client.options(api)
        self.assertEqual(set(options.allow), {"OPTIONS", "POST"})
        self.assertEqual(options.headers.get("X-Atlas-Suggestions"), "1")
        self.assertEqual(client.get(api).status_code, 405)
        for path in ("/api/suggestions", "/figure-review/api/suggestions"):
            self.assertEqual(client.post(path, json={}).status_code, 404)
        self.assertFalse(self.queue.exists())
        payload = {"dataset_title": "Fixture", "dataset_url": "https://example.org/sample"}
        result = client.post(api, json=payload, headers={"Origin": "http://localhost"})
        self.assertEqual(result.status_code, 201)
        with closing(sqlite3.connect(self.queue)) as db:
            self.assertEqual(
                db.execute("SELECT status FROM suggestions").fetchall(), [("Pending",)]
            )
        self.assertEqual(client.get(BASE_PATH + "../private/suggestions.sqlite").status_code, 404)

    def test_cli(self):
        args = [
            "preview.py",
            "--public",
            str(self.public),
            "--base-path",
            "/",
            "--with-suggestions",
            "--queue",
            str(self.queue),
        ]
        with patch.object(sys, "argv", args), patch("preview.Flask.run") as run:
            main()
            run.assert_called_once_with(
                host="127.0.0.1", port=5287, debug=False, use_reloader=False
            )
        self.assertFalse(self.queue.exists())


if __name__ == "__main__":
    unittest.main()
