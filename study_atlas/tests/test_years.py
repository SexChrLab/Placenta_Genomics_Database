"""GEO year bounds, reporting flags, counts, and exports share one selection."""

import csv
import unittest
from io import StringIO

from app import app
from database import DB_PATH, get_db_connection, get_filter_options
from generate_static_site import _study_index_record


@unittest.skipUnless(DB_PATH.is_file(), "Requires the prepared GEO catalog")
class YearFilterTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def search(self, params):
        return self.client.get("/api/search?" + params).get_json()

    def test_year_endpoints_and_paper_bookmarks(self):
        for query, expected in (
            ("period=paper", 1537),
            ("from_year=2002&to_year=2025&evidence=linked", 1193),
            ("from_year=2026", 25),
            ("to_year=2001", 1),
            ("from_year=2025&to_year=2025", 107),
            ("from_year=2025&to_year=2024", 230),
            ("period=paper&from_year=2026", 25),
            ("from_year=bad&to_year=10000", 1563),
            ("from_year=1900&to_year=2099", 1563),
        ):
            with self.subTest(query=query):
                self.assertEqual(self.search(query)["total"], expected)

    def test_reporting_fields_are_independent_and_require_yes(self):
        self.assertEqual(self.search("age_reported=yes")["total"], 800)
        self.assertEqual(self.search("sex_reported=yes")["total"], 411)
        self.assertEqual(self.search("age_reported=yes&sex_reported=yes")["total"], 363)
        options = get_filter_options(
            filters={"from_year": [2024], "to_year": [2024], "age_reported": ["yes"]}
        )
        self.assertEqual(options["year_bounds"], (2001, 2026))
        self.assertEqual(options["age_reported"][0]["count"], 50)
        self.assertEqual(options["sex_reported"][0]["count"], 25)
        self.assertEqual(options["evidence"][0]["count"], 50)

    def test_matches_across_index_api_export_and_navigation(self):
        query = "from_year=2021&to_year=2021&age_reported=yes&sex_reported=yes"
        conn = get_db_connection()
        try:
            rows = conn.execute("SELECT * FROM geo_metadata ORDER BY catalog_order")
            index = [_study_index_record(dict(row), {}) for row in rows]
        finally:
            conn.close()
        ids = [
            row["object_id"]
            for row in index
            if row["submission_year"] == 2021
            and row["filters"]["age_reported"] == ["yes"]
            and row["filters"]["sex_reported"] == ["yes"]
        ]
        self.assertEqual(len(ids), 41)
        result = self.search(query)
        self.assertEqual(result["total"], len(ids))
        self.assertEqual([row["object_id"] for row in result["results"]], ids[:25])
        csv_text = self.client.get("/repository/export.csv?" + query).get_data(as_text=True)
        self.assertEqual([int(row["object_id"]) for row in csv.DictReader(StringIO(csv_text))], ids)
        page = self.client.get(f"/entry/{ids[25]}?{query}").get_data(as_text=True)
        self.assertIn(f'href="/entry/{ids[24]}?', page)
        self.assertIn(f'href="/entry/{ids[26]}?', page)
        self.assertIn(f"page=2#study-{ids[25]}", page)
        self.assertNotIn("contact_name", index[0])
        self.assertNotIn("email", index[0])
        self.assertFalse(any("@" in row["search"] for row in index))

    def test_year_chip_and_facets(self):
        page = self.client.get("/repository?period=paper&sex_reported=yes").get_data(as_text=True)
        self.assertIn("Submitted 2002–2025", page)
        self.assertIn(
            'href="?q=&sex_reported=yes" aria-label="Remove submission year filter"', page
        )
        self.assertIn('name="from_year"', page)
        self.assertIn('name="to_year"', page)
        self.assertIn("Show more", page)
        self.assertNotIn("Show 14 more", page)
        self.assertNotIn("2002–2025 only", page)
        self.assertIn("With paper evidence", page)

    def test_public_identifiers_and_organization_are_searchable(self):
        for term in ("PRJNA1332729", "BGISEQ-500", "GPL23479", "厦门大学", "SRX31201270"):
            with self.subTest(term=term):
                self.assertGreater(self.search("q=" + term)["total"], 0)
