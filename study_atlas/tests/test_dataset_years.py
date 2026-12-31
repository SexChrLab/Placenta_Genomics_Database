"""Check years and searchable metadata from the five non-GEO repositories."""

import unittest

from app import app
from datasets import SOURCE, _catalog, _index


@unittest.skipUnless(SOURCE.is_file(), "Requires the prepared repository catalog")
class DatasetYearTest(unittest.TestCase):
    def test_search_index_dates_and_organizations(self):
        records = _catalog()
        rows = app.test_client().get("/data/datasets.json").get_json()
        self.assertEqual(len(rows), len(records))
        for row, record in zip(rows, records):
            field = "Released" if row["database"] == "dbGaP" else "Submitted"
            year = int(record["metadata"][field][:4])
            self.assertEqual(row["year"], year)
            self.assertEqual(row["paper_period"], 2002 <= year <= 2025)
            self.assertEqual(row["organization"], record["metadata"].get("Organization", ""))
            self.assertNotIn("@", str(row))
        self.assertEqual(sum(row["paper_period"] for row in rows), 324)

    def test_range_covers_full_catalog(self):
        html = app.test_client().get("/datasets").get_data(as_text=True)
        self.assertIn('data-first="2007" data-last="2026"', html)
        for field in ("from_year", "to_year"):
            self.assertIn(f'form="datasetSearch" name="{field}"', html)
        self.assertNotIn('name="period"', html)

    def test_undated_record_and_contact_data_do_not_fill_index_fields(self):
        record = dict(
            _catalog()[0],
            metadata={
                "Last updated": "2025-09-30",
                "Organization": "Lab <staff@example.org>",
                "Contact name": "Contact person",
            },
        )
        (row,) = _index([record])
        self.assertIsNone(row["year"])
        self.assertFalse(row["paper_period"])
        self.assertEqual(row["organization"], "")
        self.assertNotIn("Contact person", str(row))
