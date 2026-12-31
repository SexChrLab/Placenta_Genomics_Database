"""Names must resolve to one recorded person and one result per accession."""

import csv
import io
import json
import re
import unittest

from app import app
from database import DB_PATH, geo_researchers, get_figure_rows, search_with_filters
from datasets import SOURCE, _catalog, _index
from researchers import match_label, name_parts, name_query, researchers


def find(people, term):
    return match_label(people, name_query(term)[1])


class NameTest(unittest.TestCase):
    def test_one_person_at_a_time(self):
        value = "Kaela M. Varberg, Michael J. Soares, and Elin Grundberg"
        people = researchers(dict(contact_name="Brian,,Cox", supervisor_name=value))
        self.assertEqual(len(people), 4)
        self.assertEqual("".join(t for t, _ in name_parts(value, True)), value)
        self.assertEqual(find(people, "Cox, Brian"), "Brian Cox · GEO contact")
        for query in ("Michael Soares", "M. J. Soares", "Soares lab", "NAME:soares, michael"):
            self.assertEqual(find(people, query), "Michael J. Soares · Paper author")
        for query in (
            "Kaela Soares",
            "Elin Cox",
            "S. Soares",
            "Michael X Soares",
            "M. J.",
            "lab",
            "name:",
            "a@b.com",
        ):
            self.assertIsNone(find(people, query))

    def test_roles_and_diacritics(self):
        row = dict(
            database="dbGaP",
            contact_name="Wilson, Melissa A., Ph.D; Jane Li",
            email="Anne-Sophie Pépin <a@example.org>",
            supervisor_name="Catherine O’Neil",
        )
        people = researchers(row)
        self.assertEqual(
            find(people, "Dr. Melissa Wilson, Ph.D"), "Wilson, Melissa A. · Principal investigator"
        )
        self.assertEqual(find(people, "li"), "Jane Li · Principal investigator")
        self.assertEqual(find(people, "Anne Sophie Pepin"), "Anne-Sophie Pépin · PubMed author")
        self.assertEqual(find(people, "oneil"), "Catherine O’Neil · Paper author")
        self.assertNotIn("@", str(people))
        self.assertNotIn("@", str(researchers(dict(contact_name="a@example.org"))))
        self.assertIsNone(find(people, "Melissa Li"))
        self.assertIsNone(find(people, "Lin"))


@unittest.skipUnless(DB_PATH.is_file() and SOURCE.is_file(), "Requires the prepared Atlas catalogs")
class ResearcherTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_same_name_in_both_catalogs(self):
        for query in ("tuteja lab", "GEETU TUTEJA", "name:Tuteja, Geetu"):
            data = self.client.get("/api/search", query_string={"q": query}).get_json()
            self.assertEqual(data["total"], 13)
            self.assertEqual(data["name_count"], 13)
            self.assertEqual(len({r["gse_id"] for r in data["results"]}), 13)
            self.assertNotIn("@", json.dumps(data))
        other = _index(_catalog())
        self.assertEqual(
            [d["accession"] for d in other if find(d["researchers"], "Geetu Tuteja")],
            ["MSV000082849"],
        )
        self.assertEqual(
            [d["accession"] for d in other if find(d["researchers"], "Melissa Wilson")],
            ["phs002240.v1.p1"],
        )
        self.assertEqual(search_with_filters("Melissa Wilson")["total"], 0)
        self.assertEqual(search_with_filters("name:Li")["total"], 33)
        self.assertGreater(search_with_filters("Li")["total"], 33)

    def test_author_query_paging_filters_and_csv(self):
        term = "Michael J. Soares"
        rows = search_with_filters(term, per_page=100)
        ids = [r["object_id"] for r in rows["results"]]
        self.assertEqual(len(ids), 28)
        self.assertEqual(search_with_filters("Kaela Soares")["total"], 0)
        self.assertEqual(
            search_with_filters("Soares Michael", page=2)["results"], rows["results"][25:]
        )
        self.assertEqual([r["object_id"] for r in get_figure_rows(term) if r["matches"]], ids)
        page = self.client.get(f"/entry/{ids[25]}", query_string={"q": term}).get_data(as_text=True)
        self.assertIn(f"page=2#study-{ids[25]}", page)
        self.assertIn(f'href="/entry/{ids[24]}?', page)
        params = {"q": term, "evidence": "linked"}
        data = self.client.get("/api/search", query_string=params).get_json()
        download = self.client.get("/repository/export.csv", query_string=params).get_data(
            as_text=True
        )
        self.assertEqual(
            [int(r["object_id"]) for r in csv.DictReader(io.StringIO(download))],
            [r["object_id"] for r in rows["results"] if r["evidence_count"]],
        )
        self.assertEqual(data["total"], 25)
        self.assertNotIn("@", download)
        self.assertNotIn("matched_researcher", download)

    def test_name_links_and_footer(self):
        for path, target in (
            ("/entry/29", "/repository?q=name%3AMichael%20J.%20Soares"),
            ("/dataset/dbgap-phs002240.v1.p1", "/datasets?q=name%3AMelissa%20A.%20Wilson"),
            ("/repository?q=Michael+Soares", "Michael J. Soares · Paper contact"),
            ("/datasets", "other-researchers"),
            ("/about", "Search help"),
        ):
            html = self.client.get(path).get_data(as_text=True)
            self.assertIn(target, html)
            self.assertNotIn("Back to top", html)
            self.assertNotIn("return-top", html)
            for group in re.findall(r'id="other-researchers">(.*?)</script>', html):
                self.assertNotIn("@", group)

    def test_each_listed_name_finds_its_record(self):
        groups = list(geo_researchers().values()) + [researchers(row) for row in _catalog()]
        for people in groups:
            for name, _role in people:
                self.assertTrue(find(people, name), name)
                self.assertNotIn("@", name)
