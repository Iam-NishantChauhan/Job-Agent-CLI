import unittest
from unittest.mock import patch

import eligibility
import matching
import sources
import storage as db
import sync_jobs as sync
import test_jobs
from test_eligibility import NOW, P, listing


class WorkModes(unittest.TestCase):
    def test_defaults_and_individual_selections(self):
        cases = [
            ("Remote · Worldwide", "worldwide"),
            ("Remote · Anywhere", "worldwide"),
            ("Remote · India", "remote_india"),
            ("Remote · France, India", "remote_india"),
            ("Hybrid · Bengaluru", "hybrid"),
            ("Hyderabad (hybrid)", "hybrid"),
            ("On-site · IN", "onsite"),
            ("Onsite - Pune", "onsite"),
            ("WFO · Gurgaon", "onsite"),
            ("Work from office - Mumbai", "onsite"),
            ("Bengaluru", "unspecified"),
            ("India", "unspecified"),
        ]
        for place, expected in cases:
            with self.subTest(place=place):
                post = listing(place)
                result, reason = matching.screen(post, P, NOW)
                self.assertIsNone(reason)
                self.assertEqual(result["work_mode"], expected)
                for selected in eligibility.WORK_MODES:
                    _, reason = matching.screen(post, dict(P, work_modes=[selected]), NOW)
                    self.assertEqual(reason, None if expected == selected else eligibility.UNSELECTED)

    def test_no_foreign_offices_or_unconfirmed_remote_jobs(self):
        for place in ("Remote", "APAC", "Hybrid · London", "Dubai", "On-site · New York",
                      "Hybrid · Worldwide", "Remote · US", "On-site · Indianapolis, IN",
                      "Hybrid · Karachi", "India, Pakistan", "On-site · Hyderabad, Pakistan"):
            with self.subTest(place=place):
                post = listing(place, desc="We have teams in India.")
                self.assertIsNone(matching.screen(post, P, NOW)[0])
        for desc in ("Must be based in Canada.", "US citizens only", "India is excluded."):
            self.assertIsNone(matching.screen(listing("Hybrid · Bengaluru", desc=desc), P, NOW)[0])

    def test_office_evidence_and_remote_boilerplate(self):
        for location, desc, mode in [
            ("Bangalore", "This position is hybrid.", "hybrid"),
            ("India", "Location: Bengaluru (Hybrid)", "hybrid"),
            ("Chennai", "Work from office", "onsite"),
            ("Delhi", "3 days per week in our office", "hybrid"),
            ("", "Location: Pune\nWork mode: Hybrid", "hybrid"),
            ("", "Location: Chennai\nThis role is on-site.", "onsite"),
            ("Remote", "Open to candidates based in India.", "remote_india"),
            ("Remote", "You can work remotely from anywhere in the world.", "worldwide"),
            ("Hybrid · Mumbai", "Our other teams are fully remote.", "hybrid"),
        ]:
            with self.subTest(place=location, desc=desc):
                self.assertEqual(eligibility.classify_work(listing(location, desc=desc)), (mode, None))

    def test_conflicting_office_and_company_mentions(self):
        for place, desc in [
            ("Remote · India", "Work Location: London, UK. This is an onsite job."),
            ("", "We have an office in India."),
            ("Hybrid", "Our team is based in Bengaluru."),
            ("Hybrid · Toronto", "We have an office in India."),
        ]:
            with self.subTest(place=place, desc=desc):
                self.assertIsNone(matching.screen(listing(place, desc=desc), P, NOW)[0])

    def test_display_labels(self):
        self.assertEqual(eligibility.location_label("Hyderabad (Hybrid)", "hybrid"), "Hybrid · Hyderabad")
        self.assertEqual(eligibility.location_label("WFO · Pune", "onsite"), "On-site · Pune")
        self.assertEqual(eligibility.location_label("Remote, IN", "remote_india"), "Remote · India")
        self.assertEqual(eligibility.location_label("Bengaluru", "unspecified"),
                         "Work mode unspecified · Bengaluru")

    def test_same_skill_experience_and_age_rules(self):
        for place in ("Hybrid · Pune", "On-site · Mumbai"):
            self.assertEqual(matching.screen(listing(place), dict(P, skills=["ruby"]), NOW)[1],
                             "No matching skills")
            self.assertEqual(matching.screen(listing(place), dict(P, years=1), NOW)[1],
                             "Experience required")
            self.assertEqual(matching.screen(listing(place), P, NOW+8*86400)[1], "Outside date range")
            self.assertIsNone(matching.screen(listing(place, desc=""), P, NOW)[1])

    def test_board_mode_flags(self):
        self.assertEqual(sources.workplace("Pune", "WORK_FROM_OFFICE", True), "On-site · Pune")
        self.assertEqual(sources.workplace("India", {"descriptor": "Hybrid"}, True), "Hybrid · India")
        data = {"jobs": [dict(title="Node engineer", workplaceType="Hybrid", location="Delhi",
                              isRemote=True, publishedAt=NOW-30)]}
        with patch.object(sources, "get", return_value=data):
            row = next(sources.simple_board("ashby", "example"))
        self.assertEqual(matching.screen(row, P, NOW)[0]["work_mode"], "hybrid")


class ModePreferences(unittest.TestCase):
    setUp = test_jobs.Dashboard.setUp
    replace_value = test_jobs.Dashboard.replace_value

    def test_profile_selection_round_trip(self):
        form = dict(skills="Node.js", years="3", max_days="7")
        self.assertEqual(db.profile()["work_modes"], list(eligibility.WORK_MODES))
        with patch.object(sync, "start"):
            for invalid in ([""], ["hybrid", "overseas"]):
                self.assertEqual(self.client.post("/profile", data=dict(form, work_modes=invalid)).status_code, 400)
            payload = dict(form, work_modes=["", "onsite", "hybrid", "hybrid"])
            self.assertTrue(self.client.post("/profile", data=payload).json["ok"])
            self.assertTrue(self.client.post("/profile", data=form).json["ok"])
        self.assertEqual(db.profile()["work_modes"], ["onsite", "hybrid"])
        html = self.client.get("/").text
        self.assertIn('value="onsite" checked', html)
        self.assertNotIn('value="worldwide" checked', html)
        self.assertNotIn("Only remote roles", html)

    def test_upgrade_rechecks_saved_jobs_preserving_history(self):
        posts = [listing(place, uid=i) for i, place in enumerate([
            "Hybrid · Mumbai", "On-site · Hyderabad", "Remote · India", "Remote · Pakistan"])]
        db.store_matches("sample", [dict(j, score=1, hits="node", years=3) for j in posts], False)
        with db.connection() as conn:
            db.put(conn, "profile", P)
            db.put(conn, "match_version", 2)
            db.put(conn, "last", NOW)
            conn.execute("UPDATE jobs SET active=0 WHERE id=?", (posts[0]["id"],))
            conn.execute("UPDATE jobs SET status='applied' WHERE id=?", (posts[1]["id"],))
        db.initialize()
        self.assertEqual(db.get("last"), 0)
        self.assertEqual(db.listings()["counts"], {"new": 2, "applied": 1, "skip": 0})
        db.save_profile(dict(P, work_modes=["remote_india"]), None)
        self.assertEqual(db.listings()["counts"], {"new": 1, "applied": 1, "skip": 0})
        db.save_profile(P, None)
        self.assertEqual(len(db.listings()["rows"]), 2)
        self.assertIn("Hybrid · Mumbai", self.client.get("/jobs").json["html"])

    def test_alerts_and_dashboard_share_selected_modes(self):
        posts = [listing(place, uid=i) for i, place in enumerate([
            "On-site · Mumbai", "Hybrid · Pune", "Remote · India", "Remote · Worldwide",
            "Hybrid · London", "Hybrid · Pakistan", "India"])]
        selected = dict(P, work_modes=["hybrid", "onsite"])
        db.save_profile(selected, None)
        alerts = []
        with patch.object(sync, "boards", return_value=[("lever", "demo")]), \
             patch.object(sources, "fetch_co", return_value=posts):
            sync.fetch_all(selected, 0, alerts.append)
            sync.fetch_all(selected, 0, alerts.append)
        self.assertEqual(len(alerts), 1)
        self.assertIn("On-site · Mumbai", alerts[0])
        self.assertIn("Hybrid · Pune", alerts[0])
        self.assertNotIn("Remote", alerts[0])
        self.assertEqual(db.listings()["counts"]["new"], 2)
        self.assertEqual(db.get("report")["reasons"][eligibility.UNSELECTED], 3)
