"""Checks for both result indexes and GEO's filtered summary."""

import json
import re
import unittest

from app import app
from database import DB_PATH
from datasets import SOURCE


@unittest.skipUnless(DB_PATH.is_file() and SOURCE.is_file(), "Requires the prepared Atlas catalogs")
class ResultControlsTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_type_a_page(self):
        for url in ("/repository?page=18", "/datasets"):
            page = self.client.get(url).get_data(as_text=True)
            self.assertIn('<input id="jumpPage" type="text" inputmode="numeric"', page)
            self.assertNotIn('<select id="jumpPage"', page)
            self.assertIn('enterkeyhint="go"', page)
            self.assertIn('type="button">Go</button>', page)
            if url.startswith("/repository"):
                self.assertIn('value="18" size="3"', page)
                self.assertIn("of <span>63</span>", page)
                self.assertIn("426–450 of", page)

    def test_filtered_breakdown_counts_all_pages(self):
        selected = [
            "Homo sapiens",
            "Multiple species",
            "Bos taurus",
            "Macaca mulatta",
            "Macaca fascicularis",
            "Oryctolagus cuniculus",
            "Papio hamadryas",
        ]
        query = {"organism": selected, "page": 18}
        page = self.client.get("/repository", query_string=query).get_data(as_text=True)
        self.assertIn("of <span>39</span>", page)
        self.assertIn('id="breakdownToggle"', page)
        self.assertNotIn("Pregnancy annotations", page)
        self.assertNotIn("answer-counts", page)
        self.assertNotIn("Reported details", page)
        self.assertNotIn('name="sex_reported"', page)
        self.assertNotIn('name="age_reported"', page)
        self.assertNotIn(">Share</th>", page)
        self.assertIn(">Studies</th>", page)
        self.assertIn("With paper evidence", page)
        totals = json.loads(re.search(r'id="breakdownData">(.*?)</script>', page).group(1))
        self.assertEqual(set(totals), {"total", "types"})
        self.assertEqual(totals["total"], 953)
        self.assertEqual(sorted(totals["types"].values(), reverse=True)[:4], [422, 203, 105, 63])

    def test_count_filters_keep_the_current_study_set(self):
        query = {
            "organism": [
                "Homo sapiens",
                "Multiple species",
                "Bos taurus",
                "Macaca mulatta",
                "Macaca fascicularis",
                "Oryctolagus cuniculus",
                "Papio hamadryas",
            ],
            "data_type": "Expression profiling by high throughput sequencing",
        }
        matches = self.client.get("/api/search", query_string=query).get_json()
        self.assertEqual((matches["total"], matches["total_pages"]), (422, 17))
        query["required_type"] = "Expression profiling by array"
        subset = self.client.get("/api/search", query_string=query).get_json()
        self.assertEqual({r["gse_id"] for r in subset["results"]}, {"GSE288995", "GSE76685"})
        self.assertEqual(subset["total"], 2)
        page = self.client.get("/repository", query_string=query).get_data(as_text=True)
        self.assertIn('name="required_type" value="Expression profiling by array"', page)
        self.assertIn("Also Expression profiling by array ×", page)
        first, second = [r["object_id"] for r in subset["results"]]
        reader = self.client.get(f"/entry/{first}", query_string=query).get_data(as_text=True)
        self.assertIn(f'href="/entry/{second}?', reader)
        csv = self.client.get("/repository/export.csv", query_string=query).get_data(as_text=True)
        self.assertEqual(csv.count("GSE288995"), 1)
        self.assertEqual(csv.count("GSE76685"), 1)

    def test_bookmarked_reporting_flags_can_still_be_cleared(self):
        html = self.client.get("/repository?age_reported=yes&sex_reported=yes").get_data(
            as_text=True
        )
        self.assertIn("363 studies", html)
        self.assertNotIn("Reported details", html)
        self.assertIn('aria-label="Remove Gestational age reported"', html)
        self.assertIn('aria-label="Remove Offspring sex reported"', html)
