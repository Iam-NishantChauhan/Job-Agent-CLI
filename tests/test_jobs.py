import io
import os
import tempfile
import time
import unittest
from unittest.mock import patch

import app
import matching
import sources
import storage as db
import sync_jobs as sync


P = dict(skills=["sql", "python", "figma"], years=3, max_days=7)
NOW = time.time()


def job(uid=1, **kw):
    data = sources.job("lever", "consulting", uid, "Senior QA Manager", "Remote · India",
                       f"https://example.org/{uid}", "SQL · 1 LPA", NOW-100)
    return {**data, **kw}


class Matching(unittest.TestCase):
    def test_no_designation_salary_or_company_filters(self):
        obsolete = dict(P, min_lpa=200, min_pct=100, locs=["india"], world=False)
        for title in ("Senior QA Manager", "Security Analyst", "Human Resources Intern",
                      "Principal DevOps Lead", "Consultant", "Creative Director", "Sales"):
            match, reason = matching.screen(job(title=title), obsolete, NOW)
            self.assertIsNone(reason)
            self.assertEqual(match["hits"], "sql")
            self.assertEqual(match["score"], 1)
        self.assertIsNone(matching.screen(job(desc="No overlap"), P, NOW)[0])

    def test_skills_preserve_punctuation_and_custom_values(self):
        skills = ["Java", "Go", "C++", "C#", "Node.JS", "javascript", "Postgres", "UX research"]
        self.assertEqual(matching.matched_skills("JavaScript Go-to-market", skills), ["javascript"])
        self.assertEqual(matching.matched_skills("NodeJS Node.js UX research C++ c# PostgreSQL", skills),
                         ["c++", "c#", "node", "postgres", "ux research"])
        self.assertEqual(matching.matched_skills("Go, Golang and SQL", ["Go", "golang", "SQL", "sql"]), ["go", "sql"])

    def test_experience(self):
        for value, expected in [
            ("SQL. 5+ years of experience required", 5),
            ("3 to 6 yrs of industry experience", 3),
            ("Experience: 2–5 years", 2),
            ("4 years working with Python", 4),
            ("5 years of Python experience", 5),
            ("Minimum 2.5 years", 2.5),
            ("6 YOE", 6),
            ("Company founded 30 years ago", None),
            ("5 years of experience preferred", None),
            ("Senior manager", None),
        ]:
            with self.subTest(value):
                self.assertEqual(matching.required_years(value), expected)
        self.assertEqual(matching.screen(job(desc="Python, 4+ years of experience"), P, NOW)[1],
                         "Experience required")
        self.assertIsNotNone(matching.screen(job(desc="SQL, 3-4 years of experience"), P, NOW)[0])
        self.assertIsNone(matching.screen(job(years=4), P, NOW)[0])

    def test_dates(self):
        self.assertIsNotNone(matching.screen(job(posted=NOW-7*86400), P, NOW)[0])
        for fields in (dict(posted=NOW-7*86400-1), dict(posted=None), dict(posted=NOW+20),
                       dict(expires=NOW-1)):
            self.assertIsNone(matching.screen(job(**fields), P, NOW)[0])
        self.assertEqual(sources.timestamp(1700000000000), 1700000000)
        self.assertEqual(sources.timestamp("2024-05-01T00:00:00Z"), sources.timestamp("Wed, 01 May 2024 00:00:00 GMT"))


class Dashboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.replace_value(db, "DB", os.path.join(tmp.name, "test.db"))
        self.replace_value(sync, "STATE", dict(sync.STATE, running=False, new=0, raw=0))
        self.replace_value(sync, "REVISION", 0)
        self.replace_value(app, "tg", lambda msg: self.fail("Tests must not send alerts"))
        mock = patch.dict(app.app.config, TESTING=True)
        mock.start()
        self.addCleanup(mock.stop)
        db.initialize()
        self.client = app.app.test_client()

    def replace_value(self, obj, attr, replacement):
        mock = patch.object(obj, attr, replacement)
        mock.start()
        self.addCleanup(mock.stop)

    def test_old_schema(self):
        with patch.object(db, "DB", db.DB + "legacy"):
            with db.connection() as conn:
                conn.executescript("""
                    CREATE TABLE jobs(id TEXT PRIMARY KEY,company,title,location,url,score REAL,
                                      salary,hits,status DEFAULT 'new',seen REAL);
                    CREATE TABLE kv(k PRIMARY KEY,v);
                    CREATE TABLE co(platform,slug,PRIMARY KEY(platform,slug));
                    INSERT INTO co VALUES('lever','sample');
                    INSERT INTO jobs VALUES('a','Consulting','Analyst','US','https://example.org',88,'','sql','applied',1);
                    INSERT INTO jobs VALUES('b','Demo','Analyst','US','https://example.org',88,'','sql','skip',1);
                """)
                db.put(conn, "profile", dict(P, world=False, locs=["India"], min_lpa=100))
                db.put(conn, "resume_text", "original")
            db.initialize()
            db.initialize()
            self.assertEqual(db.profile(), dict(P, work_modes=["worldwide", "remote_india", "onsite", "hybrid"]))
            self.assertEqual(db.get("resume_text"), "original")
            self.assertIn(("lever", "sample"), sync.boards())
            self.assertEqual(db.listings()["counts"], dict(new=0, applied=1, skip=1))

    def test_profile_validation_and_import(self):
        self.assertEqual(self.client.post("/fetch").json["state"], "profile")
        for invalid in (dict(skills=""), dict(skills="a", years="nan"), dict(skills="sql", max_days="-1")):
            self.assertEqual(self.client.post("/profile", data=invalid).status_code, 400)
        def upload():
            return (io.BytesIO(b"Python SQL 5 years of experience"), "resume.txt")
        parsed = self.client.post("/parse", data={"resume": upload()}).json
        self.assertEqual(parsed["years"], 5)
        self.assertIn("python", parsed["skills"])
        with patch.object(sync,"start") as start:
            result = self.client.post("/profile", data=dict(resume=upload(), skills="Figma", years=3, max_days=4))
            self.assertTrue(result.json["ok"])
            self.assertEqual(db.profile(), dict(skills=["figma"], years=3, max_days=4,
                                                work_modes=["worldwide", "remote_india", "onsite", "hybrid"]))
            self.assertIn("Python", db.get("resume_text"))
            start.assert_called_once()

    @patch("sync_jobs.threading.Thread")
    def test_manual_auto_and_parallel(self, thread):
        db.save_profile(P, None)
        with db.connection() as conn:
            db.put(conn, "last", time.time()-899)
        self.assertEqual(self.client.post("/fetch?auto=1").json["state"], "fresh")
        self.assertEqual(self.client.post("/fetch").json["state"], "started")
        self.assertEqual(self.client.post("/fetch?auto=1").json["state"], "running")
        thread.return_value.start.assert_called_once()
        sync.STATE["running"] = False
        with db.connection() as conn:
            db.put(conn, "last", time.time()-901)
        self.assertEqual(self.client.post("/fetch?auto=1").json["state"], "started")

    def test_fetch_partial_failure_and_history(self):
        def sample(board, cutoff):
            if board[0] == "ashby":
                raise ValueError()
            yield job()
            yield job(2, desc="python and SQL", posted=NOW-900)
            yield job(3, desc="product design")
            yield job(4, desc="sql, 8+ years of experience")
            yield job(5, posted=NOW-8*86400)
        db.save_profile(P, None)
        alerts = []
        with patch.object(sync, "boards", return_value=[("lever","co"),("ashby","broken")]), \
             patch.object(sources, "fetch_co", sample):
            sync.fetch_all(P, 0, alerts.append)
            self.assertEqual(db.get("report")["ok"], 1)
            self.assertEqual(db.get("report")["raw"], 5)
            data = self.client.get("/jobs").json
            self.assertEqual(data["counts"]["new"], 2)
            self.assertLess(data["html"].index("example.org/2"), data["html"].index("example.org/1"))
            self.assertIn("ValueError", self.client.get("/sources").text)
            self.assertNotIn("Min salary", self.client.get("/").text)
            self.client.post("/mark", json={"id":job()["id"],"s":"applied"})
            sync.fetch_all(P, 0, alerts.append)
            self.assertEqual(len(alerts), 1)
            db.save_profile(dict(P, skills=["figma"]), None)
            self.assertEqual(db.listings()["counts"], dict(new=0,applied=1,skip=0))

    def test_pagination_and_age_on_read(self):
        db.save_profile(P, None)
        matches = [matching.screen(job(i), P)[0] for i in range(610)]
        db.store_matches("lever:co", matches, True)
        page = db.listings(page=21)
        self.assertEqual(len(page["rows"]), 10)
        self.assertEqual(page["counts"]["new"], 610)
        with patch("storage.time.time", return_value=NOW+7*86400):
            self.assertEqual(db.listings()["counts"]["new"], 0)

    def test_workday_no_keyword_or_location_prefilter(self):
        def mock_get(url, **kwargs):
            if url.endswith("/jobs"):
                self.assertEqual(kwargs["json"]["searchText"], "")
                return {"total":1,"jobPostings":[dict(externalPath="/job/New",title="Art Director",
                                                      postedOn="Posted Today",locationsText="Paris")]}
            return {"jobPostingInfo":{"jobDescription":"Figma"}}
        with patch.object(sources, "get", mock_get):
            posts = list(sources.workday("acme|wd3|careers", NOW-86400))
            self.assertEqual(posts[0]["desc"], "Figma")

    def test_rippling_all_details(self):
        def mock_get(url):
            if url.endswith("/jobs"):
                return [dict(uuid=str(i),name="Intern",workLocation={"label":"Tokyo"}) for i in range(65)]
            return {"description":{"role":"Figma"},"createdOn": NOW-60}
        with patch.object(sources, "get", mock_get):
            posts = list(sources.rippling("acme"))
            self.assertEqual(len(posts),65)
            self.assertEqual(posts[0]["location"], "Tokyo")

    def test_smartrecruiters_global_pages_and_requirements(self):
        def mock_get(url, **kwargs):
            if "params" in kwargs:
                self.assertNotIn("country",kwargs["params"])
                return dict(content=[dict(id=kwargs["params"]["offset"], name="Sales",releasedDate=NOW-50)],
                            totalFound=2)
            return dict(jobAd=dict(sections=dict(qualifications=dict(text="Figma"))))
        with patch.object(sources,"get",mock_get):
            posts = list(sources.smartrecruiters("demo", NOW-86400))
            self.assertEqual(len(posts),2)
            self.assertEqual(posts[0]["desc"],"Figma")

    def test_lever_lists_and_feed_pagination(self):
        data = [dict(id=1,text="Director",lists=[dict(content="<p>SQL</p>")],createdAt=NOW-50)]
        with patch.object(sources, "get",return_value=data):
            self.assertEqual(next(sources.simple_board("lever","acme"))["desc"],"SQL")
        base = dict(companyName="A", jobTitle="Operations",url="https://example.org",pubDate=NOW-40)
        with patch.object(sources,"get",side_effect=[dict(jobs=[dict(base,id=1)],nextCursor="c"),
                                                    dict(jobs=[dict(base,id=2)])]) as get:
            self.assertEqual(len(list(sources.worldwide("jobicy",NOW-86400))),2)
            self.assertEqual(get.call_args.kwargs["params"],{"count":100,"cursor":"c"})

    def test_daily_trigger_catches_up_once_a_day(self):
        import datetime
        db.save_profile(P, None)
        with patch.object(sync, "start") as start:
            sync.daily_check(datetime.datetime(2026, 12, 18, 6, 59), 7, None)
            start.assert_not_called()
            sync.daily_check(datetime.datetime(2026, 12, 18, 7), 7, None)
            sync.daily_check(datetime.datetime(2026, 12, 18, 9), 7, None)
            start.assert_called_once_with(False, None)
            sync.daily_check(datetime.datetime(2026, 12, 19, 13), 7, None)
            self.assertEqual(start.call_count, 2)

    def test_unavailable_board_does_not_remove_matches(self):
        db.save_profile(P, None)
        db.store_matches("lever:co", [matching.screen(job(), P)[0]], True)
        with patch.object(sources, "fetch_co", side_effect=sources.requests.Timeout()):
            summary, _, _ = sync.collect(("lever","co"), P, NOW, 0)
        self.assertEqual(summary["problem"], "Timed out")
        self.assertEqual(db.listings()["counts"]["new"],1)
        db.store_matches("lever:co", [], True)
        db.save_profile(P, None)
        self.assertEqual(db.listings()["counts"]["new"],0)

    def test_old_profile_run_cannot_write_to_new_profile(self):
        db.save_profile(P, None)
        with patch.object(sources,"fetch_co",return_value=[job()]):
            self.assertIsNone(sync.collect(("lever","co"), P, NOW, -1))
        self.assertEqual(db.listings()["counts"]["new"],0)

    def test_kula_rss_and_restricted_apply_links(self):
        class Response:
            content = b"""<rss><channel><title>Company</title><item><title>Other</title>
              <pubDate>Wed, 01 May 2024 00:00:00 GMT</pubDate>
              <link>https://example.org/job</link>
              <description>&lt;p&gt;SQL&lt;/p&gt;</description></item></channel></rss>"""
        with patch.object(sources, "request", return_value=Response()):
            post = next(sources.rss("kula","sample"))
            self.assertEqual(post["desc"], "SQL")
            self.assertEqual(post["company"], "Company")
        self.assertFalse(sources.valid_url("javascript:alert(1)"))

    def test_details_error_does_not_skip_later_pages(self):
        def mock_get(url, **kwargs):
            if "params" in kwargs:
                return dict(content=[dict(id=kwargs["params"]["offset"], name="Designer",releasedDate=NOW-50)],
                            totalFound=2)
            if url.endswith("/0"):
                raise sources.requests.Timeout()
            return dict(jobAd=dict(sections=dict(qualifications=dict(text="Figma"))))
        with patch.object(sources,"get",mock_get):
            posts = sources.smartrecruiters("demo", NOW-86400)
            self.assertEqual(next(posts)["desc"],"Figma")
            with self.assertRaises(sources.Partial):
                next(posts)

    def test_wwr_cache_and_skill_tags(self):
        class Response:
            content = b"""<rss><channel><ttl>60</ttl><item><title>Demo: Designer</title>
                <link>https://example.org/job</link><skills>Figma</skills>
                <pubDate>Wed, 01 May 2024 00:00:00 GMT</pubDate></item></channel></rss>"""
        with patch.object(sources, "request",return_value=Response()) as request:
            first = next(sources.rss("wwr","all"))
            self.assertEqual(first, next(sources.rss("wwr","all")))
            self.assertEqual(first["desc"],"Figma")
            self.assertEqual(first["company"],"Demo")
            request.assert_called_once()

    def test_jobsforce_structured_minimum_and_fallback(self):
        def mock_get(url, **kwargs):
            if "params" in kwargs:
                item = dict(title="Researcher", location=dict(city="Mumbai", remote=True), hiring=dict(name="Example"),
                            summary="SQL", experience=dict(min_years=5), posted_date=NOW-100,
                            url="https://example.org/1")
                return dict(results=[dict(item,id="a"),dict(item,id="b")],has_more=False)
            if url.endswith("/a"):
                raise sources.requests.Timeout()
            return dict(skills=["Figma"])
        with patch.object(sources,"get",mock_get), patch.object(sources.time,"sleep"):
            feed=sources.jobsforce(NOW-86400)
            self.assertEqual(matching.screen(next(feed), P, NOW)[1],"Experience required")
            self.assertIn("Figma", next(feed)["desc"])
            with self.assertRaises(sources.Partial):
                next(feed)
