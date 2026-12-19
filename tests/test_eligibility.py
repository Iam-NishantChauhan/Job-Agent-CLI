import io
import time
import unittest
from unittest.mock import patch

import eligibility
import matching
import sources
import storage as db
import sync_jobs as sync
import test_jobs

NOW = time.time()
P = {"skills": ["node"], "years": 3, "max_days": 7}


def listing(place, title="Senior Software Engineer - (Node+React)", desc="3+ years of experience", uid=1):
    return sources.job("himalayas", "test", uid, title, place, f"https://example.org/{uid}", desc, NOW-100)


class RemoteMatching(unittest.TestCase):
    def test_node_aliases_and_plus_separator(self):
        for spelling in ("node", "Node.js", "NodeJS", "Node JS", "NODE-JS", "Node+React"):
            with self.subTest(spelling):
                self.assertIn("node", matching.parse_resume(spelling)[0])
                self.assertEqual(matching.matched_skills(spelling, ["Node", "NodeJS", "Node.js", "javascript"]), ["node"])
                self.assertEqual(matching.matched_skills("Node.js", ["NODEJS"]), ["node"])
        self.assertEqual(matching.matched_skills("Node+React C++", ["node", "react", "c", "c++"]),
                         ["node", "react", "c++"])
        self.assertFalse(matching.matched_skills("NodeRED internode nodes", ["node"]))

    def test_india_and_worldwide(self):
        for place in ("Remote · India", "Remote - India", "India (Remote)", "Remote, IN",
                      "Work from home - Pune", "Home based - Worldwide", "Remote · France, India",
                      "REMOTE / Bengaluru", "Remote | Global", "Remote · Anywhere", "Remote, Worldwide",
                      "Remote · Anywhere in the World", "Remote - India only"):
            with self.subTest(place):
                self.assertIsNone(matching.screen(listing(place), P, NOW)[1])
        for place, text in (("India","This is a fully remote position."),
                            ("Remote","You can work remotely from anywhere in the world."),
                            ("Remote","Open to candidates based in India."),
                            ("Remote","Location: India"),
                            ("Remote · APAC","We are hiring in India.")):
            with self.subTest(place, text=text):
                self.assertIsNone(matching.screen(listing(place, desc=text), P, NOW)[1])

    def test_remote_selection_excludes_unknown_foreign_or_office(self):
        remote_only = dict(P, work_modes=["worldwide", "remote_india"])
        for place in ("Remote", "Remote job", "India", "On-site · India", "Hybrid · India",
                      "Remote · Indiana", "Remote · Indianapolis, IN", "Remote · Georgia",
                      "Remote · United States", "Remote · EMEA", "Remote - APAC", "Remote - Asia",
                      "Remote · Anywhere in Europe", "Remote · US Only", "Work from home", ""):
            with self.subTest(place):
                self.assertIsNone(matching.screen(listing(place, desc="Our team has offices in India."), remote_only, NOW)[0])
        self.assertIsNone(matching.screen(listing("Remote · USA", desc="We also have remote teams in India."), P, NOW)[0])

    def test_restrictions_override_region(self):
        for text in ("US based applicants only", "Must be located in the US.",
                     "Candidates must reside in Canada", "UK only",
                     "Must be authorized to work in the United States.",
                     "Open worldwide except India.", "India is not eligible.",
                     "Headquarters: Remote, Poland", "Location: Remote - US",
                     "This position is hybrid.", "This is not a remote role."):
            with self.subTest(text):
                self.assertIsNotNone(matching.screen(listing("Remote · Worldwide", desc=text), P, NOW)[1])

    def test_explicit_pakistan_block(self):
        for place in ("Remote · Pakistan", "Remote · Pakistan only", "Remote · India, Pakistan",
                      "Remote · India, PK", "Remote · Islamabad, India", "Remote – Lahore",
                      "Remote · Karachi", "Remote · PAK", "Remote · 🇵🇰"):
            with self.subTest(place):
                self.assertEqual(matching.screen(listing(place), P, NOW)[1], eligibility.PAKISTAN)
        for j in (listing("Remote · India", title="Node engineer (Pakistan only)"),
                  listing("Remote · Worldwide", desc="Must be based in Pakistan.")):
            self.assertEqual(matching.screen(j, P, NOW)[1], eligibility.PAKISTAN)

    def test_himalayas_country_and_time_zone(self):
        data = dict(companyName="Creative Chaos", title="Senior Software Engineer - (Node+React)",
                    applicationLink="https://example.org/job", pubDate=NOW-120, description="3 years of experience")
        def reason(**extra):
            return matching.screen(sources.himalayas_job(dict(data, **extra)), P, NOW)[1]
        self.assertEqual(reason(locationRestrictions=["Pakistan"]), eligibility.PAKISTAN)
        self.assertIsNone(reason(locationRestrictions=["India","France"]))
        self.assertIsNone(reason(locationRestrictions=[], timezoneRestrictions=[]))
        self.assertIsNone(reason(locationRestrictions=[], timezoneRestrictions=[5.5]))
        self.assertIsNone(reason(locationRestrictions=[], timezoneRestrictions=list(range(-12,15))))
        self.assertEqual(reason(locationRestrictions=[], timezoneRestrictions=[-7,-8]), eligibility.RESTRICTED)
        self.assertIsNotNone(reason())

    def test_structured_workplace_wins(self):
        for mode in ("Hybrid","OnSite","On-site","office"):
            place = sources.workplace("India", mode, True)
            self.assertEqual(eligibility.remote_exclusion(listing(place,desc="Fully remote role")), eligibility.NOT_REMOTE)


class EligibilityStorage(unittest.TestCase):
    setUp = test_jobs.Dashboard.setUp
    replace_value = test_jobs.Dashboard.replace_value

    def test_profile_and_search_share_aliases(self):
        with patch.object(sync, "start"):
            for data in (dict(skills="Node, Node.JS, NODEJS"),
                         dict(resume=(io.BytesIO(b"Skills: Node.js"), "resume.txt"))):
                response = self.client.post("/profile", data=data)
                self.assertTrue(response.json["ok"])
                self.assertEqual(db.profile()["skills"], ["node"])
        db.store_matches("himalayas:all", [matching.screen(listing("Remote · India", title="Developer",desc="Node"), P)[0]],False)
        for term in ("Node.js", "nodeJS", "Node"):
            self.assertEqual(self.client.get("/jobs",query_string={"q":term}).json["counts"]["new"],1)

    def test_existing_jobs_rechecked_and_marks_preserved(self):
        db.save_profile(P, None)
        rows = [dict(listing(place,uid=i), hits="node",score=1,years=3)
                for i,place in enumerate(["Remote · India", "Remote · Pakistan", "Remote · USA",
                                          "Remote · Pakistan", "Remote · India"])]
        db.store_matches("himalayas:all",rows,False)
        db.query("UPDATE jobs SET status='applied' WHERE id IN (?,?)",(rows[-1]["id"], rows[-2]["id"]))
        db.query("DELETE FROM kv WHERE k='match_version'")
        db.initialize()
        db.initialize()
        self.assertEqual(db.listings()["counts"],dict(new=1,applied=1,skip=0))
        self.assertEqual(len(db.query("SELECT 1 FROM jobs WHERE status='applied'")),2)
        self.assertEqual(self.client.get("/tailor",query_string={"id":rows[1]["id"]}).status_code,404)
        self.assertNotIn("Pakistan", self.client.get("/jobs").json["html"])

    def test_updated_restriction_retires_feed_job_and_never_alerts(self):
        db.save_profile(P, None)
        db.store_matches("himalayas:all", [matching.screen(listing("Remote · Worldwide"), P)[0]],False)
        alerts = []
        items = [listing("Remote · Pakistan"), listing("Remote · India",uid=2),
                 listing("Remote · Pakistan",uid=3), listing("Remote · USA",uid=4)]
        with patch.object(sync,"boards",return_value=[("himalayas","all")]), patch.object(sources,"fetch_co",return_value=items):
            sync.fetch_all(P,0,alerts.append)
        self.assertEqual(len(alerts),1)
        self.assertIn("example.org/2",alerts[0])
        self.assertNotIn("example.org/3",alerts[0])
        self.assertEqual(db.get("report")["reasons"][eligibility.PAKISTAN],2)
        db.save_profile(P,None)
        self.assertEqual([r["id"] for r in db.listings()["rows"]],[items[1]["id"]])
