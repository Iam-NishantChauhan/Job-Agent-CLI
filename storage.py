"""SQLite storage, compatible with the original agent.db."""
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from eligibility import PAKISTAN, WORK_MODES, pakistan_listing
from matching import CANONICAL, screen, skills_list

DB = os.environ.get("JOBAGENT_DB") or str(Path(__file__).with_name("agent.db"))
MATCH_VERSION = 3
# Active values below zero survive profile rematching until the board lists the job again.
RETIRED, BLOCKED = -1, -2


@contextmanager
def connection():
    db = sqlite3.connect(DB, timeout=20)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,company,title,location,url,score REAL,
                salary,hits,status DEFAULT 'new',seen REAL);
            CREATE TABLE IF NOT EXISTS kv(k PRIMARY KEY,v);
            CREATE TABLE IF NOT EXISTS co(platform,slug,PRIMARY KEY(platform,slug));
            CREATE TABLE IF NOT EXISTS jd(id PRIMARY KEY,t);
            CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, until REAL, data TEXT);
        """)
        columns = {r["name"] for r in db.execute("PRAGMA table_info(jobs)")}
        for name, kind in (("years", "REAL"), ("expires", "REAL"), ("active", "INTEGER DEFAULT 1"),
                           ("board", "TEXT"), ("work_mode", "TEXT")):
            if name not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {name} {kind}")
        db.execute("CREATE INDEX IF NOT EXISTS inbox ON jobs(status,active,seen)")
        if get("match_version", 0, db) != MATCH_VERSION:
            rematch(db, profile(db))
            put(db, "match_version", MATCH_VERSION)
            put(db, "report", {})
            put(db, "last", 0)


def query(sql, args=()):
    with connection() as db:
        return db.execute(sql, args).fetchall()


def get(key, default=None, db=None):
    if db is None:
        with connection() as db:
            return get(key, default, db)
    row = db.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (key, json.dumps(value)))


def profile(db=None):
    saved = get("profile", {}, db)
    return dict(skills=skills_list(saved.get("skills", [])), years=saved.get("years", 0),
                max_days=int(saved.get("max_days") or 7),
                work_modes=saved.get("work_modes", list(WORK_MODES)))


def rematch(db, settings):
    # Keep the marks on reviewed jobs while updating eligibility if the user restores one.
    rows = db.execute("""SELECT jobs.*,jd.t AS description FROM jobs LEFT JOIN jd USING(id)""")
    for row in rows:
        job = dict(row, desc=row["description"] or "", posted=row["seen"])
        if pakistan_listing(job):
            db.execute("UPDATE jobs SET active=? WHERE id=?", (BLOCKED, row["id"]))
            continue
        if row["active"] < 0:
            continue
        match, _ = screen(job, settings)
        if match:
            db.execute("UPDATE jobs SET hits=?,score=?,years=?,work_mode=?,active=1 WHERE id=?",
                       (match["hits"], match["score"], match["years"], match["work_mode"], row["id"]))
        else:
            db.execute("UPDATE jobs SET active=0 WHERE id=?", (row["id"],))


def save_profile(settings, resume):
    with connection() as db:
        put(db, "profile", settings)
        if resume is not None:
            put(db, "resume_text", resume)
        put(db, "last", 0)
        rematch(db, settings)


def cache_get(key):
    rows = query("SELECT data FROM cache WHERE key=? AND until>?", (key, time.time()))
    return json.loads(rows[0][0]) if rows else None


def cache_put(key, data, seconds):
    query("INSERT OR REPLACE INTO cache VALUES(?,?,?)", (key, time.time()+seconds, json.dumps(data)))


def store_matches(board, matches, complete, excluded=None):
    """An update never resets an applied/skipped mark or re-alerts for a known id."""
    new = []
    with connection() as db:
        if complete:
            db.execute("UPDATE jobs SET active=? WHERE board=? AND active>=0", (RETIRED, board))
        if excluded:
            # Shared feeds can change a job's restrictions without changing its ID.
            db.executemany("UPDATE jobs SET active=? WHERE id=?",
                           ((BLOCKED if why == PAKISTAN else RETIRED, jid)
                            for jid, why in excluded.items()))
        for j in matches:
            values = (j["company"], j["title"], j["location"], j["url"], j["score"],
                      j["hits"], j["posted"], j["years"], j.get("expires"), board, j.get("work_mode"), j["id"])
            inserted = db.execute("""INSERT OR IGNORE INTO jobs
                (company,title,location,url,score,hits,seen,years,expires,board,work_mode,id)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", values)
            if inserted.rowcount:
                new.append(j)
            else:
                db.execute("""UPDATE jobs SET company=?,title=?,location=?,url=?,score=?,hits=?,
                           seen=?,years=?,expires=?,board=?,work_mode=?,active=1 WHERE id=?""", values)
            db.execute("INSERT OR REPLACE INTO jd VALUES(?,?)", (j["id"], j["desc"]))
    return new


def listings(page=1, status="new", order="best", search=""):
    now = time.time()
    cutoff = now - profile()["max_days"] * 86400
    visible = """active<>? AND (status!='new' OR (active=1 AND seen BETWEEN ? AND ?
                  AND (expires IS NULL OR expires>?)))"""
    params = [BLOCKED, cutoff, now, now]
    if search:
        term = search.lower()
        visible += """ AND (instr(lower(company||' '||title||' '||coalesce(location,'')||' '||hits),?)>0
                      OR instr(coalesce(work_mode,''),?)>0
                      OR instr(', '||lower(hits)||', ',?)>0)"""
        params.extend([term, term.replace("on-site", "onsite"), ", " + CANONICAL.get(term, term) + ", "])
    counts = dict.fromkeys(("new", "applied", "skip"), 0)
    counts.update(dict(query(f"SELECT status,count(*) FROM jobs WHERE {visible} GROUP BY status", params)))
    status = status if status in counts else "new"
    pages = max(1, (counts[status] + 29)//30)
    page = min(max(page, 1), pages)
    sort = "seen DESC,score DESC" if order == "recent" else "score DESC,seen DESC"
    rows = query(f"""SELECT * FROM jobs WHERE {visible} AND status=?
                     ORDER BY {sort},id LIMIT 30 OFFSET ?""", [*params, status, (page-1)*30])
    return dict(rows=rows, page=page, pages=pages, counts=counts, status=status, now=now)
