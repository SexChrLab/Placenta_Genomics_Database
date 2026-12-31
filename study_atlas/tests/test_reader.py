"""Reading sample descriptions and checking paper evidence on both record types."""

import json
import re
import unittest

from app import app, characteristic_groups
from database import DB_PATH, get_figure_rows
from datasets import SOURCE


class SampleCharacteristicsTest(unittest.TestCase):
    def test_colon_inside_prose_preserves_the_whole_description(self):
        passage = "Free text about the original sample collection. " * 4 + "Ratio 10:1."
        groups = dict(characteristic_groups("Tissue: placenta | " + passage + " | Tissue: blood"))
        self.assertEqual(groups["Tissue"], ["placenta", "blood"])
        self.assertEqual(groups["Other characteristics"], [passage])

    def test_extended_labels_and_colons_in_values(self):
        label = "Group (" + "description " * 10 + ")"
        groups = dict(characteristic_groups(label + ": Condition: 1"))
        self.assertEqual(groups, {label: ["Condition: 1"]})


@unittest.skipUnless(DB_PATH.is_file() and SOURCE.is_file(), "Requires the prepared Atlas catalogs")
class ReaderTest(unittest.TestCase):
    def page(self, url):
        response = app.test_client().get(url)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_unannotated_series_and_long_characteristics(self):
        self.assertIn("No paper annotations are available", self.page("/entry/1744"))
        for key in (1595, 1684):
            page = self.page(f"/entry/{key}")
            self.assertIn("<dt>Other characteristics</dt>", page)
            self.assertNotRegex(page, r"<dt>[^<]{151,}</dt>")
        self.assertIn('class="long-label"', self.page("/entry/191"))

    def test_shared_navigation_and_evidence_guidance(self):
        geo = self.page("/entry/1793?period=paper&evidence=linked")
        dataset = self.page("/dataset/pride-PXD045297?annotated=1")
        self.assertIn('id="evidence"', geo)
        self.assertIn("Workbook answer", geo)
        self.assertIn('id="questions-2"', dataset)
        self.assertIn("Partial coverage", dataset)
        for page in (geo, dataset):
            self.assertIn("any available excerpts", page)
            self.assertIn("static/entry.js", page)
        self.assertLess(dataset.index("static/entry.js"), dataset.index("static/datasets.js"))

    def test_study_dots_keep_their_keys_when_filtered(self):
        page = self.page("/repository?organism=Homo+sapiens&evidence=linked")
        dots = re.findall(r'<circle [^>]*data-study="(\d+)"( class="dim")?', page)
        rows = get_figure_rows("", {"organism": ["Homo sapiens"], "evidence": ["linked"]})
        self.assertCountEqual([int(key) for key, _ in dots], [row["object_id"] for row in rows])
        self.assertEqual(
            {int(key) for key, dim in dots if not dim},
            {row["object_id"] for row in rows if row["matches"]},
        )

    def test_dataset_dots_match_visible_and_later_pages(self):
        page = self.page("/datasets")
        keys = [row["key"] for row in json.loads(SOURCE.read_text(encoding="utf-8"))]
        self.assertCountEqual(re.findall(r'data-study="([^"]+)"', page), keys)
        self.assertCountEqual(re.findall(r'<article class="study-result" id="([^"]+)"', page), keys)
        self.assertIn('aria-controls="facets"', page)
        self.assertIn('id="facets"', page)
