"""Run inside the Atlas Flask environment. All writes go to temporary fixtures."""

import json
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from flask import Flask

from suggestions import suggestions


class TestSuggestions(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        self.queue = directory / "suggestions.sqlite"
        self.atlas = directory / "geo_lab.db"
        db = sqlite3.connect(self.atlas)
        db.execute("CREATE TABLE geo_metadata(gse_id TEXT, object_id INTEGER)")
        db.execute("INSERT INTO geo_metadata VALUES('GSE123', 9)")
        db.commit()
        db.close()
        self.saved = self.atlas.read_bytes()
        self.app = Flask("test_atlas", instance_path=str(directory))
        self.app.config.update(TESTING=True, SUGGESTIONS_DB=self.queue)
        self.app.register_blueprint(suggestions)
        self.client = self.app.test_client()
        patches = [
            patch("database.DB_PATH", self.atlas),
            patch(
                "suggestions._catalog",
                return_value=[
                    {"database": "PRIDE", "accession": "PXD123456", "key": "pride-PXD123456"},
                    {
                        "database": "dbGaP",
                        "accession": "phs000042.v2.p1",
                        "key": "dbgap-phs000042.v2.p1",
                    },
                ],
            ),
        ]
        for mock in patches:
            mock.start()
            self.addCleanup(mock.stop)
        self.url = "/api/suggestions"

    def tearDown(self):
        self.assertEqual(self.atlas.read_bytes(), self.saved)

    def post(self, **values):
        return self.client.post(
            self.url,
            json={"dataset_title": "Test study", **values},
            headers={"Origin": "http://localhost"},
        )

    def test_pending_and_review(self):
        response = self.post(
            dataset_title="  Public   Data  ",
            accession=" gSe 456 ",
            comments=" test ",
            name="curator",
            email="curator@example.org",
            species="rat",
            data_type="RNA",
            status="Reviewed",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["status"], "Pending")
        self.assertEqual(self.queue.stat().st_mode & 0o077, 0)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        runner = self.app.test_cli_runner()
        output = runner.invoke(args=["suggestions", "list"])
        self.assertEqual(output.exit_code, 0, output.exception)
        suggestion = json.loads(output.output)
        self.assertEqual(suggestion["dataset_title"], "Public Data")
        self.assertEqual(suggestion["repository"], "GEO")
        self.assertEqual(suggestion["accession"], "GSE456")
        self.assertEqual(suggestion["comments"], "test")
        self.assertEqual(suggestion["status"], "Pending")
        self.assertEqual(suggestion["email"], "curator@example.org")
        review = ["suggestions", "review", "1", "--status", "reviewed"]
        self.assertEqual(runner.invoke(args=review).exit_code, 0)
        self.assertEqual(runner.invoke(args=["suggestions", "list"]).output, "")
        self.assertNotEqual(runner.invoke(args=review).exit_code, 0)

    def test_accession_duplicates(self):
        for accession, path in [
            ("gse123", "entry/9"),
            ("pxD123456", "dataset/pride-PXD123456"),
            ("PHS000042.V2.P1", "dataset/dbgap-phs000042.v2.p1"),
        ]:
            result = self.post(accession=accession)
            self.assertEqual(result.status_code, 409)
            self.assertEqual(result.json["existing_path"], path)
        existing = self.post(
            dataset_url="https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE123"
        )
        self.assertEqual(existing.status_code, 409)
        self.assertEqual(existing.json["field"], "dataset_url")
        self.assertFalse(self.queue.exists())
        self.assertEqual(self.post(accession="phs000042.v3.p1").status_code, 201)
        duplicate = self.post(repository="dbgap", accession="phs000042.v3.p1")
        self.assertEqual(duplicate.status_code, 409)
        self.assertNotIn("existing_path", duplicate.json)
        self.assertNotIn("email", duplicate.json)

    def test_repository_and_url(self):
        for repo, value in [
            ("GEO", "GSE555"),
            ("MassIVE", "msv000012345"),
            ("Metabolomics Workbench", "ST000045"),
            ("MetaboLights", "MTBLS100"),
            ("PRIDE", "PRD000245"),
            ("Other", "ABC-1357"),
        ]:
            self.assertEqual(self.post(repository=repo, accession=value).status_code, 201)
        link = "https://example.org/studies/one"
        self.assertEqual(self.post(dataset_url=link).status_code, 201)
        self.assertEqual(self.post(dataset_url=link).status_code, 409)
        # Multiple datasets may cite the same paper.
        self.assertEqual(self.post(accession="GSE556", dataset_url=link).status_code, 201)

    def test_bad_input(self):
        for value, field in [
            ({"dataset_title": "  "}, "dataset_title"),
            ({}, "accession"),
            ({"repository": "PRIDE", "accession": "GSE123"}, "accession"),
            ({"accession": "https://example.org/study"}, "accession"),
            ({"accession": "a study title"}, "accession"),
            (
                {
                    "accession": "GSE456",
                    "dataset_url": "https://www.ncbi.nlm.nih.gov/geo/?acc=GSE123",
                },
                "dataset_url",
            ),
            ({"repository": "dbGaP", "accession": "phs000123"}, "accession"),
            ({"dataset_url": "javascript:test"}, "dataset_url"),
            ({"dataset_url": "https://user:pass@example.org"}, "dataset_url"),
            ({"dataset_url": "https://example.org:99999"}, "dataset_url"),
            ({"accession": "GSE523", "email": "me@"}, "email"),
            ({"name": ["a"]}, "name"),
            ({"comments": "a" * 3001}, "comments"),
        ]:
            result = self.post(**value)
            self.assertEqual(result.status_code, 400)
            self.assertEqual(result.json["field"], field)
        for headers in ({"Origin": "https://other.test"}, {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.client.post(self.url, json={}, headers=headers).status_code, 403)
        self.assertEqual(self.client.post(self.url, data="x").status_code, 415)
        self.assertEqual(self.client.post(self.url, json=["x"]).status_code, 400)
        self.assertEqual(
            self.client.post(self.url, data="{", content_type="application/json").status_code, 400
        )
        self.assertEqual(self.post(comments="x" * 70000).status_code, 413)
        self.assertFalse(self.queue.exists())

    def test_write_failure(self):
        self.app.config["SUGGESTIONS_DB"] = self.queue.parent
        result = self.post(accession="GSE456")
        self.assertEqual(result.status_code, 503)
        self.assertFalse(result.json["ok"])
        self.assertNotIn(str(self.queue.parent), result.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
