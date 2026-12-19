"""Adapters for public job feeds. No profile, skill, or title is sent to a board."""
import datetime as dt
import hashlib
import html
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlparse

import requests

from storage import cache_get, cache_put

NAMES = dict(greenhouse="Greenhouse", lever="Lever", ashby="Ashby",
             smartrecruiters="SmartRecruiters", gem="Gem", rippling="Rippling",
             workable="Workable", recruitee="Recruitee", workday="Workday", kula="Kula",
             remotive="Remotive", remoteok="Remote OK", jobicy="Jobicy",
             himalayas="Himalayas", arbeitnow="Arbeitnow", wwr="We Work Remotely",
             jobsforce="JobsForce India", hn="Hacker News")
FEEDS = {"remotive", "remoteok", "jobicy", "himalayas", "arbeitnow", "wwr", "jobsforce", "hn"}

ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{}/postings",
    "gem": "https://api.gem.com/job_board/v0/{}/job_posts/",
    "rippling": "https://api.rippling.com/platform/api/ats/v1/board/{}/jobs",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{}?details=true",
    "recruitee": "https://{}.recruitee.com/api/offers/",
    "kula": "https://careers.kula.ai/{}/feed",
}
HEADERS = {"User-Agent": "JobAgent/3.0 (personal job reader)"}
LOCAL = threading.local()


def request(url, **kwargs):
    if not hasattr(LOCAL, "session"):
        LOCAL.session = requests.Session()
    r = LOCAL.session.request("POST" if "json" in kwargs else "GET", url,
                              headers=HEADERS, timeout=(6, 22), **kwargs)
    r.raise_for_status()
    return r


def get(url, **kwargs):
    return request(url, **kwargs).json()


def timestamp(value):
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (float, int)) or str(value).isdigit():
            n = float(value)
            return n/1000 if n > 1e11 else n
        s = str(value).strip().replace(" UTC", "+00:00").replace("Z", "+00:00")
        try:
            date = dt.datetime.fromisoformat(s)
        except ValueError:
            date = parsedate_to_datetime(str(value))
        if not date.tzinfo:
            date = date.replace(tzinfo=dt.timezone.utc)
        return date.timestamp()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def clean(value):
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?(?:p|div|br|li|h[1-6])\b[^>]*>", "\n", text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>\n]+>", " ", text))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]+", " ", text)).strip()


def join(items, sep=", "):
    return sep.join(x.strip() for x in items if isinstance(x, str) and x.strip())


def remote(loc, flag=True):
    return join(["Remote", loc], " · ") if flag and "remote" not in (loc or "").lower() else loc


def workplace(loc, mode, flag=False):
    """Preserve explicit workplace restrictions even if the description mentions remote work."""
    if isinstance(mode, dict):
        mode = mode.get("name") or mode.get("label") or mode.get("descriptor")
    mode = re.sub("[^a-z]", "", str(mode or "").lower())
    if mode in ("onsite", "office", "inoffice", "officebased", "wfo", "workfromoffice", "hybrid"):
        label = "Hybrid" if mode == "hybrid" else "On-site"
        return loc if (loc or "").lower().startswith(label.lower()) else join([label, loc], " · ")
    return remote(loc, flag or mode in ("remote", "fullyremote", "workfromhome", "wfh"))


def himalayas_job(j):
    countries = j.get("locationRestrictions")
    # An explicit empty country list means worldwide. Missing data is unconfirmed.
    region = "Worldwide" if countries == [] else join(countries or [])
    row = job("himalayas", j["companyName"], j.get("guid") or j.get("applicationLink"), j["title"],
              remote(region), j.get("applicationLink") or j.get("guid"),
              j.get("description"), j.get("pubDate"), expires=j.get("expiryDate"))
    offsets = j.get("timezoneRestrictions") or []
    if offsets:
        hours = {float(v) for v in offsets if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", str(v))}
        # The unrestricted feed can also enumerate every whole-hour offset.
        row["india_timezone_ok"] = 5.5 in hours or set(range(-12, 15)).issubset(hours)
    return row


def job(source, slug, uid, title, location, url, desc, date, company=None, years=None, expires=None):
    return dict(id=f"{source}:{slug}:{uid or url}", company=company or slug, title=clean(title),
                location=clean(location), url=url or "", desc=clean(desc), posted=timestamp(date),
                expires=timestamp(expires), years=years)


def valid_url(url):
    try:
        p = urlparse(url)
        return p.scheme in ("http", "https") and bool(p.hostname)
    except (ValueError, TypeError):
        return False


def simple_board(p, s):
    url = ENDPOINTS[p].format(s)
    data = get(url + ("?content=true" if p == "greenhouse" else ""))
    key = {"greenhouse": "jobs", "ashby": "jobs", "workable": "jobs", "recruitee": "offers"}.get(p)
    rows = data[key] if key else data
    if not isinstance(rows, list):
        raise ValueError("Unexpected job list")
    for j in rows:
        if not isinstance(j, dict):
            continue
        uid, title = j.get("id"), j.get("title")
        if p == "greenhouse":
            loc = (j.get("location") or {}).get("name")
            yield job(p, s, uid, title, workplace(loc, j.get("workplace_type")),
                      j.get("absolute_url") or f"https://job-boards.greenhouse.io/{s}/jobs/{uid}",
                      j.get("content"), j.get("first_published") or j.get("updated_at"),
                      j.get("company_name"), expires=j.get("application_deadline"))
        elif p == "lever":
            cat = j.get("categories") or {}
            loc = join(cat.get("allLocations") or []) or cat.get("location")
            sections = [join([x.get("text"), x.get("content")], "\n") for x in j.get("lists") or []]
            desc = join([j.get("descriptionPlain") or j.get("description"), *sections,
                         j.get("additionalPlain") or j.get("additional")], "\n")
            yield job(p, s, uid, j.get("text"), workplace(loc, j.get("workplaceType")),
                      j.get("hostedUrl") or j.get("applyUrl"), desc, j.get("createdAt"))
        elif p == "ashby":
            loc = join([j.get("location")] + [x.get("location") for x in j.get("secondaryLocations") or []])
            yield job(p, s, uid, title, workplace(loc, j.get("workplaceType"), j.get("isRemote")), j.get("jobUrl") or j.get("applyUrl"),
                      j.get("descriptionPlain") or j.get("descriptionHtml"), j.get("publishedAt"))
        elif p == "gem":
            loc = (j.get("location") or {}).get("name")
            yield job(p, s, uid, title, workplace(loc, j.get("location_type")),
                      j.get("absolute_url") or f"https://jobs.gem.com/{s}/{uid}",
                      j.get("content_plain") or j.get("content"), j.get("first_published_at") or j.get("created_at"))
        elif p == "workable":
            loc = join([j.get("city"), j.get("state"), j.get("country")])
            yield job(p, s, j.get("shortcode"), title, workplace(loc, j.get("workplace_type"), j.get("telecommuting")),
                      j.get("url") or j.get("shortlink"), join([j.get("description"), j.get("requirements")], "\n"),
                      j.get("published_on") or j.get("created_at"), data.get("name"))
        elif p == "recruitee":
            loc = j.get("location") or join([j.get("city"), j.get("country")])
            mode = "hybrid" if j.get("hybrid") else j.get("workplace_type")
            yield job(p, s, uid, title, workplace(loc, mode, j.get("remote")),
                      j.get("careers_url") or f"https://{s}.recruitee.com/o/{j.get('slug', '')}",
                      join([j.get("description"), j.get("requirements")], "\n"),
                      j.get("published_at") or j.get("created_at"))


def detail_jobs(rows, load, workers=3):
    """Share cached details across runs, but never keep a board from returning partial results."""
    def one(item):
        key, data = item
        try:
            result = cache_get(key)
            if result is None:
                result = load(key, data)
                cache_put(key, result, 86400)
            return result
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code == 429:
                raise Partial("Rate limited by source") from error
            return None
        except (requests.RequestException, KeyError, ValueError, TypeError, AttributeError):
            return None

    failures = 0
    with ThreadPoolExecutor(workers) as pool:
        # Keep a bounded queue so changing profiles can stop a large board promptly.
        for start in range(0, len(rows), workers * 3):
            for result in pool.map(one, rows[start:start+workers*3]):
                if result:
                    yield result
                else:
                    failures += 1
    return failures


class Partial(Exception):
    """A feed returned some usable postings before an upstream limit or failure."""


def rippling(s):
    url = ENDPOINTS["rippling"].format(s)
    rows = [(url + "/" + quote(j["uuid"], safe=""), j) for j in get(url) if j.get("uuid")]

    def load(key, j):
        info = get(key)
        desc = info.get("description") or ""
        if isinstance(desc, dict):
            desc = join(desc.values(), "\n")
        loc = join(info.get("workLocations") or []) or (j.get("workLocation") or {}).get("label")
        loc = workplace(loc, info.get("workplaceType") or j.get("workplaceType"))
        return job("rippling", s, j["uuid"], j.get("name"), loc, info.get("url") or j.get("url")
                   or f"https://ats.rippling.com/{s}/jobs/{j['uuid']}", desc, info.get("createdOn"),
                   info.get("companyName"))
    failures = yield from detail_jobs(rows, load)
    if failures:
        raise Partial(f"{failures} details unavailable")


def smartrecruiters(s, cutoff):
    url = ENDPOINTS["smartrecruiters"].format(s)
    offset, seen, failures = 0, set(), 0

    def load(key, j):
        info = get(key)
        sections = info["jobAd"]["sections"]
        desc = join([part.get("text") for part in sections.values() if isinstance(part, dict)], "\n")
        loc = info.get("location") or j.get("location") or {}
        place = loc.get("fullLocation") or join([loc.get("city"), loc.get("country")])
        mode = "hybrid" if loc.get("hybrid") else loc.get("workplaceType")
        return job("smartrecruiters", s, j["id"], j.get("name"), workplace(place, mode, loc.get("remote")),
                   info.get("postingUrl") or f"https://jobs.smartrecruiters.com/{s}/{j['id']}",
                   desc, j.get("releasedDate") or info.get("releasedDate"), (j.get("company") or {}).get("name"))
    while True:
        d = get(url, params={"limit": 100, "offset": offset})
        batch = d["content"]
        if not batch:
            break
        if batch[0]["id"] in seen:
            raise Partial("Repeated page")
        seen.add(batch[0]["id"])
        rows = [(url + "/" + quote(str(j["id"]), safe=""), j) for j in batch
                if (timestamp(j.get("releasedDate")) or cutoff) >= cutoff]
        failures += (yield from detail_jobs(rows, load, 2))
        offset += len(batch)
        if offset >= d.get("totalFound", offset):
            break
    if failures:
        raise Partial(f"{failures} details unavailable")


def workday_base(slug):
    tenant, wd, site = slug.split("|")
    root = f"https://{tenant}.{wd}.myworkdayjobs.com"
    return root + f"/wday/cxs/{tenant}/{site}", root + f"/en-US/{site}"


def wd_age(text):
    text = (text or "").lower()
    if "today" in text:
        return 0
    if "yesterday" in text:
        return 1
    n = re.search(r"(\d+)\+?\s*day", text)
    return int(n[1]) if n else None


def workday(s, cutoff):
    api, public = workday_base(s)
    offset, seen, failures = 0, set(), 0
    now = time.time()

    def load(key, item):
        b, age = item
        path = b["externalPath"]
        info = get(key)["jobPostingInfo"]
        loc = join([info.get("location"), *(info.get("additionalLocations") or [])])
        date = info.get("startDate") or (now-age*86400 if age is not None else None)
        # Preserve the original job id so saved application history survives the upgrade.
        uid = hashlib.md5(path.encode()).hexdigest()[:10]
        place = workplace(loc or b.get("locationsText"), info.get("remoteType") or info.get("workplaceType"))
        return job("workday", s.split("|")[0], uid, b["title"], place,
                   public + path, info.get("jobDescription"), date)

    total = None
    while True:
        d = get(api + "/jobs", json=dict(appliedFacets={}, limit=20, offset=offset, searchText=""))
        if total is None:
            total = d.get("total")
        batch = d["jobPostings"]
        if not batch:
            break
        rows = []
        before = len(seen)
        for b in batch:
            path = b.get("externalPath")
            if not path or path in seen:
                continue
            seen.add(path)
            age = wd_age(b.get("postedOn"))
            if age is None or now-(age-1)*86400 >= cutoff:
                rows.append((api + path, (b, age)))
        if before == len(seen):
            raise Partial("Repeated page")
        failures += (yield from detail_jobs(rows, load))
        offset += len(batch)
        if total is not None and offset >= total:
            break
    if failures:
        raise Partial(f"{failures} details unavailable")


def rss(p, s):
    url = ENDPOINTS[p].format(s) if p == "kula" else "https://weworkremotely.com/remote-jobs.rss"
    cached = cache_get(url) if p == "wwr" else None
    content = cached or request(url).content
    channel = ET.fromstring(content).find("channel")
    if channel is None:
        raise ValueError("Missing channel")
    if p == "wwr" and not cached:
        cache_put(url, content.decode("utf8"), int(channel.findtext("ttl", "60"))*60)
    for item in channel.findall("item"):
        title = item.findtext("title", "")
        link = item.findtext("link")
        if p == "wwr":
            company, _, role = title.partition(": ")
            title = role or title
            loc = remote(item.findtext("country") or item.findtext("region"))
        else:
            company = channel.findtext("title") or s
            loc = join([x.text for x in item.findall("{*}location/*")
                        if (x.text or "").lower() not in ("true", "false")]) or item.findtext("{*}location")
            loc = workplace(loc, item.findtext("{*}workplace"))
        desc = join([item.findtext("description"), item.findtext("skills")], "\n")
        yield job(p, company, item.findtext("guid") or link, title, loc, link, desc, item.findtext("pubDate"))


def hiring_threads(cutoff):
    """The monthly Ask HN hiring posts. Only top-level vacancies, without replies."""
    url = "https://hn.algolia.com/api/v1/search_by_date"
    data = get(url, params={"tags": "story,author_whoishiring", "hitsPerPage": 100})
    for story in data["hits"]:
        if "who is hiring?" not in (story.get("title") or "").lower():
            continue
        if story["created_at_i"] < cutoff - 40*86400:
            break
        thread = story["objectID"]
        page = 0
        while True:
            result = get(url, params={"tags": f"comment,story_{thread}", "hitsPerPage": 100,
                                      "numericFilters": f"created_at_i>={int(cutoff)}", "page": page})
            for hit in result["hits"]:
                if str(hit.get("parent_id")) != thread or not hit.get("comment_text"):
                    continue
                desc = clean(hit["comment_text"])
                parts = desc.split("\n")[0].split("|")
                company = parts[0].strip()[:80] if len(parts) > 1 else hit.get("author")
                title = join(parts[1:], " · ") or desc.split("\n")[0]
                uid = hit["objectID"]
                yield job("hn", "hiring", uid, title[:160], "", f"https://news.ycombinator.com/item?id={uid}",
                          desc, hit["created_at_i"], company)
            page += 1
            if page >= result["nbPages"] or not result["hits"]:
                break


def jobsforce(cutoff):
    url = "https://jobsforceindia.com/api/public/v1/jobs"
    failures = 0
    # This service publishes at most ten pages of 20 results per query.
    for page in range(1, 11):
        data = get(url, params={"per_page": 20, "page": page})
        if not data["results"]:
            break
        for j in data["results"]:
            loc, hiring = j.get("location") or {}, j.get("hiring") or {}
            mode = j.get("work_mode")
            date = j.get("posted_date")
            desc = j.get("summary") or ""
            if (timestamp(date) or 0) >= cutoff:
                key = url + "/" + quote(j["id"], safe="")
                detail = cache_get(key)
                if not detail:
                    time.sleep(.55)
                    try:
                        detail = get(key)
                        cache_put(key, detail, 86400)
                    except (requests.RequestException, ValueError) as exc:
                        if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code == 429:
                            raise Partial("Rate limited by source") from exc
                        failures += 1
                        detail = {}
                detail = detail.get("job") or detail
                mode = detail.get("work_mode") or mode
                if isinstance(detail.get("location"), dict):
                    loc = {**loc, **detail["location"]}
                fields = [detail.get(k) for k in ("skills", "description", "responsibilities", "requirements", "qualifications")]
                desc = join([desc] + [join(v) if isinstance(v, list) else v for v in fields], "\n")
            place = join([loc.get("city"), loc.get("state"), loc.get("country")])
            yield job("jobsforce", "india", j["id"], j["title"], workplace(place, mode, loc.get("remote")),
                      j["url"], desc, date, hiring.get("display") or hiring.get("name"),
                      (j.get("experience") or {}).get("min_years"), j.get("valid_through"))
        if all((timestamp(j.get("posted_date")) or time.time()) < cutoff for j in data["results"]):
            break
        if page == 10 and data.get("total", 0) > 200:
            raise Partial("Latest 200 available via public search")
        if not data.get("has_more"):
            break
        time.sleep(.55)
    if failures:
        raise Partial(f"{failures} details unavailable")


def worldwide(p, cutoff):
    if p == "remotive":
        data = cache_get("remotive")
        if data is None:
            data = get("https://remotive.com/api/remote-jobs")["jobs"]
            cache_put("remotive", data, 6*3600)
        for j in data:
            yield job(p, j["company_name"], j["id"], j["title"], remote(j.get("candidate_required_location")),
                      j["url"], join([j.get("description"), join(j.get("tags") or [])], "\n"), j.get("publication_date"))
        return
    if p == "remoteok":
        for j in get("https://remoteok.com/api"):
            if not j.get("id"):
                continue
            yield job(p, j.get("company") or "Remote OK", j["id"], j.get("position"), remote(j.get("location")),
                      j.get("url"), join([j.get("description"), join(j.get("tags") or [])], "\n"),
                      j.get("date") or j.get("epoch"))
        return

    url, params = {
        "jobicy": ("https://jobicy.com/api/jobs", {"count": 100}),
        "himalayas": ("https://himalayas.app/jobs/api", {"limit": 20}),
        "arbeitnow": ("https://www.arbeitnow.com/api/job-board-api", {"page": 1}),
    }[p]
    seen = set()
    while True:
        data = get(url, params=dict(params))
        batch = data["data" if p == "arbeitnow" else "jobs"]
        if not batch:
            return
        posts = []
        for j in batch:
            if p == "jobicy":
                row = job(p, j["companyName"], j["id"], j["jobTitle"], remote(j.get("jobGeo")), j["url"],
                          j.get("jobDescription"), j.get("pubDate"), expires=j.get("expiryDate"))
            elif p == "himalayas":
                row = himalayas_job(j)
            else:
                row = job(p, j["company_name"], j["slug"], j["title"], remote(j.get("location"), j.get("remote")),
                          j["url"], join([j.get("description"), join(j.get("tags") or [])], "\n"), j.get("created_at"))
            if row["id"] not in seen:
                posts.append(row)
                seen.add(row["id"])
                yield row
        if not posts:
            raise Partial("Repeated page")
        if all(x["posted"] and x["posted"] < cutoff for x in posts):
            return
        if p == "arbeitnow" and (data.get("links") or {}).get("next"):
            params["page"] += 1
        elif data.get("nextCursor"):
            params["cursor"] = data["nextCursor"]
        else:
            return


def fetch_co(board, cutoff):
    p, s = board
    if p in ("wwr", "kula"):
        return rss(p, s)
    if p == "jobsforce":
        return jobsforce(cutoff)
    if p == "hn":
        return hiring_threads(cutoff)
    if p in FEEDS:
        return worldwide(p, cutoff)
    if p == "smartrecruiters":
        return smartrecruiters(s, cutoff)
    if p == "rippling":
        return rippling(s)
    if p == "workday":
        return workday(s, cutoff)
    return simple_board(p, s)


PATTERNS = {
    "greenhouse": r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([\w-]+)",
    "lever": r"jobs\.lever\.co/([\w-]+)",
    "ashby": r"jobs\.ashbyhq\.com/([\w%.-]+)",
    "smartrecruiters": r"smartrecruiters\.com/([\w-]+)",
    "gem": r"jobs\.gem\.com/([\w-]+)",
    "rippling": r"ats\.rippling\.com/([\w-]+)",
    "workable": r"apply\.workable\.com/(?!j/)([\w-]+)",
    "recruitee": r"([\w-]+)\.recruitee\.com",
    "kula": r"careers\.kula\.ai/([\w-]+)",
    "workday": r"([\w-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[a-z]{2}/)?([\w-]+)",
}


def board_links(text):
    for platform, pattern in PATTERNS.items():
        match = re.search(pattern, text, re.I)
        if match and match.groups()[-1] != "wday":
            yield platform, "|".join(match.groups())


def probe_ok(board):
    p, s = board
    try:
        if p == "workday":
            d = get(workday_base(s)[0] + "/jobs", json=dict(appliedFacets={}, limit=1, offset=0, searchText=""))
            return "jobPostings" in d
        if p == "kula":
            return ET.fromstring(request(ENDPOINTS[p].format(s)).content).find("channel") is not None
        url = ENDPOINTS[p].format(s)
        if p == "greenhouse":
            url = url.rsplit("/", 1)[0]
        if p == "lever":
            url += "&limit=1"
        if p == "smartrecruiters":
            url += "?limit=1"
        d = get(url)
        if p == "recruitee":
            return bool(d.get("offers"))
        if p in ("workable", "ashby"):
            return bool(d.get("jobs"))
        if p == "smartrecruiters":
            return bool(d.get("totalFound"))
        return bool(d)
    except (ValueError, requests.RequestException, AttributeError, ET.ParseError):
        return False


def probe(name):
    name = name.lower().strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
        return []
    slugs = {name, name.replace("-", ""), name.replace("-", "_")}
    boards = [(p, s) for s in slugs for p in ENDPOINTS if probe_ok((p, s))]
    if not boards:
        for shard in ("wd1", "wd3", "wd5", "wd12", "wd103"):
            try:
                url = request(f"https://{name}.{shard}.myworkdayjobs.com/").url
                for board in board_links(url):
                    if board[0] == "workday" and probe_ok(board):
                        return [board]
            except requests.RequestException:
                continue
    return boards
