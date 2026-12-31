"""Keep publication contacts separate from repository personnel and exports."""

import json
import unittest

from app import app
from database import DB_PATH, get_entry_by_id
from datasets import SOURCE
from study_contacts import addresses, study_contacts


class ContactTest(unittest.TestCase):
    def test_multiple_addresses_and_invalid_links(self):
        result = addresses("A <a@example.org>; b@example.org, A <a@example.org> and c@example.org")
        self.assertEqual([entry["name"] for entry in result], ["A", "", ""])
        self.assertEqual(len(result), 3)
        for value in (
            "Not Provided",
            "not-an-email",
            "x@y.com?body=test",
            "a@b.co\nBcc:someone@example.org",
        ):
            self.assertEqual(addresses(value), [])

    def test_roles_and_empty_values(self):
        person = study_contacts(
            dict(
                contact_name="First,,Last",
                supervisor_name="Last Author",
                supervisor_email="Not Provided",
            )
        )
        self.assertEqual(person["name"], "First Last")
        self.assertEqual(person["role"], "GEO contact")
        self.assertEqual(person["author"], "Last Author")
        self.assertFalse(person["paper_emails"])
        self.assertFalse(study_contacts({"contact_name": "N/A N/A"})["name"])

    def test_dbgap_preserves_published_author_attribution(self):
        result = study_contacts(
            dict(database="dbGaP", contact_name="Investigator", email="Author <author@example.org>")
        )
        self.assertEqual(result["role"], "Principal investigator")
        self.assertFalse(result["emails"])
        self.assertEqual(result["pubmed"][0]["name"], "Author")


@unittest.skipUnless(DB_PATH.is_file() and SOURCE.is_file(), "Requires release data")
class ContactPageTest(unittest.TestCase):
    def test_submission_retains_contact_details_without_header_shortcut(self):
        client = app.test_client()
        row = get_entry_by_id(1736)
        page = client.get("/entry/1736").get_data(as_text=True)
        self.assertNotIn('href="#submission"', page)
        self.assertIn('id="submission"', page)
        self.assertIn("Submission and contacts", page)
        self.assertIn("Xiamen University", page)
        self.assertIn(row["organization_name"], page)
        self.assertIn(row["contact_name"], page)
        self.assertIn("mailto:" + row["email"], page)
        self.assertNotIn("Principal investigator", page)
        self.assertNotIn("Paper contact", page)
        self.assertIn("Paper contact", client.get("/entry/1793").get_data(as_text=True))
        for url in (
            "/api/search?q=" + row["gse_id"],
            "/repository/export.csv",
            "/data/datasets.json",
        ):
            self.assertNotRegex(
                client.get(url).get_data(as_text=True), r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}"
            )

    def test_non_geo_coverage_and_verification(self):
        records = json.loads(SOURCE.read_text())
        self.assertEqual(sum(bool(row["contact_name"]) for row in records), 340)
        self.assertEqual(
            sum(study_contacts(r)["role"].startswith("Principal") for r in records), 70
        )
        row = next(r for r in records if "email" in r["contact_checks"])
        page = app.test_client().get("/dataset/" + row["key"]).get_data(as_text=True)
        self.assertNotIn('href="#repository-details"', page)
        self.assertIn('id="repository-details"', page)
        self.assertIn("Repository and contacts", page)
        self.assertIn("could not verify", page)
        self.assertIn("Paper contact", page)
