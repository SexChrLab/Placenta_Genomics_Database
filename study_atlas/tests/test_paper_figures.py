"""Regression checks for the December Atlas release and its 2002–2025 paper subset."""

import unittest
from collections import Counter
from html.parser import HTMLParser

from app import app
from database import DB_PATH
from datasets import SOURCE
from paper_figures import paper_figures, submission_timeline


@unittest.skipUnless(DB_PATH.is_file() and SOURCE.is_file(), "Requires the prepared Atlas catalogs")
class PaperFiguresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = paper_figures()
        cls.studies = data["studies"]
        cls.fields = data["fields"]
        cls.conditions = data["conditions"]
        cls.period = [s for s in cls.studies if 2002 <= s["year"] <= 2025]
        cls.geo = [s for s in cls.period if s["repo"] == "GEO"]

    def test_all_dates_and_links(self):
        self.assertEqual(len(self.studies), 1903)
        self.assertEqual(len({s["loc"] for s in self.studies}), 1903)
        for study in self.studies:
            self.assertRegex(study["loc"], r"^(entry/\d+|dataset/[\w.-]+)$")
            self.assertFalse(study["loc"].endswith(".html"))
            if study["repo"] != "GEO":
                self.assertNotIn("yes", study)
                continue
            if study["year"] < 2002 or study["year"] > 2025:
                self.assertEqual(study["cond"], [])
        reviewed = [s for s in self.studies if s.get("yes") is not None]
        self.assertEqual(len(reviewed), 1200)
        species = Counter(s["species"] for s in reviewed)
        self.assertEqual(species["Homo sapiens"], 666)
        self.assertEqual(species["Mus musculus"], 414)

    def test_website_timeline(self):
        columns = {"id", "title", "repo", "loc", "sample", "year"}
        expected = [{k: v for k, v in row.items() if k in columns} for row in self.period]
        self.assertEqual(submission_timeline(), expected)

    def test_about_views_and_correspondence(self):
        page = app.test_client().get("/about").get_data(as_text=True)
        self.assertNotIn(
            'href="#originals"', page.split('id="figure-nav"', 1)[1].split("</nav>", 1)[0]
        )
        intro = page.split("<h1>About the atlas</h1>", 1)[1].split("</header>", 1)[0]
        self.assertEqual(intro.count("<p>"), 1)
        self.assertIn("1,563 GEO studies", intro)
        self.assertIn("340 datasets", intro)
        self.assertLess(page.index('id="contact"'), page.index('id="originals"'))
        self.assertEqual(page.count('id="originals"'), 1)
        for anchor in ("species", "figure-2"):
            self.assertIn(f'href="#{anchor}"', page)
            self.assertEqual(page.count(f'id="{anchor}"'), 1)
        contact = page.split('<section id="contact"', 1)[-1].split("</section>", 1)[0]
        self.assertIn("Contact the authors", contact)
        self.assertIn("Melissa A. Wilson", contact)
        self.assertIn('href="https://irp.nih.gov/pi/melissa-wilson"', contact)
        self.assertIn('href="mailto:melissa.wilson3@nih.gov', contact)

    def test_original_figure_navigation(self):
        tags = []

        class Gallery(HTMLParser):
            inside = False

            def handle_starttag(self, tag, attrs):
                if tag == "section":
                    self.inside = dict(attrs).get("id") == "originals"
                elif self.inside and tag in ("button", "select", "option", "figure"):
                    tags.append((tag, dict(attrs)))

            def handle_endtag(self, tag):
                if tag == "section":
                    self.inside = False

        response = app.test_client().get("/about")
        self.assertEqual(response.status_code, 200)
        Gallery().feed(response.get_data(as_text=True))
        buttons = {a.get("id"): a.get("aria-label") for tag, a in tags if tag == "button"}
        self.assertEqual(buttons.get("original-prev"), "Previous figure")
        self.assertEqual(buttons.get("original-next"), "Next figure")
        keys = ["1", "2", "3", "4", "5", "6", "S2", "S3"]
        self.assertEqual([a["id"] for tag, a in tags if tag == "select"], ["original-picker"])
        self.assertEqual([a["value"] for tag, a in tags if tag == "option"], keys)
        figures = [a["id"] for tag, a in tags if tag == "figure"]
        self.assertEqual(figures, ["original-" + key for key in keys])

    def test_timeline(self):
        self.assertEqual(
            Counter(s["repo"] for s in self.period),
            {
                "GEO": 1537,
                "PRIDE": 197,
                "Metabolomics Workbench": 45,
                "MassIVE": 41,
                "dbGaP": 25,
                "MetaboLights": 16,
            },
        )
        years = Counter(s["year"] for s in self.period)
        self.assertEqual(
            [years[y] for y in range(2002, 2026)],
            [
                2,
                2,
                8,
                15,
                11,
                16,
                32,
                27,
                30,
                44,
                53,
                53,
                47,
                85,
                93,
                84,
                113,
                91,
                123,
                213,
                202,
                188,
                173,
                156,
            ],
        )
        self.assertEqual(sum(s["sample"] > 0 for s in self.geo), 1497)
        self.assertEqual(sum(s["sample"] for s in self.geo), 29686)

    def test_reporting(self):
        reviewed = [s for s in self.geo if s["yes"] is not None]
        self.assertEqual(len(reviewed), 1193)
        self.assertEqual(sum(s["yes"] == [] for s in reviewed), 195)
        self.assertEqual(len(self.fields), 18)
        self.assertEqual(
            [sum(i in s["yes"] for s in reviewed) for i in range(18)],
            [
                796,
                410,
                340,
                287,
                219,
                158,
                133,
                67,
                223,
                247,
                612,
                100,
                53,
                21,
                25,
                62,
                0,
                5,
            ],
        )

    def test_condition_groups(self):
        named = [s for s in self.geo if s["cond"]]
        self.assertEqual(len(named), 369)
        self.assertEqual(sum(s["human"] for s in named), 227)
        self.assertEqual(
            sum(s["human"] and s["species"] == "Multiple species" for s in self.geo), 33
        )
        self.assertEqual(len(self.conditions), 57)
        self.assertEqual(sum(risk for _, risk in self.conditions), 16)
        counts = Counter()
        for study in named:
            self.assertEqual(study["cond"], sorted(set(study["cond"])))
            self.assertIsNotNone(study["yes"])
            counts.update(study["cond"])
        self.assertEqual(set(counts), set(range(57)))
        self.assertEqual([counts[i] for i in range(5)], [120, 95, 89, 57, 43])
