"""One background fetch shared by the scheduler, browser tabs and manual refresh."""
import datetime as dt
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

import sources
import storage as db
from boards import COMPANIES
from eligibility import LOCATION_REASONS, location_label
from matching import screen

LOCK = threading.RLock()
STATE = dict(running=False, done=0, total=0, new=0, raw=0, error="", version=0)
DISC = dict(running=False, done=0, total=0, found=0)
REVISION = 0
REFRESH_SECONDS = 15 * 60


def boards():
    fixed = {(p, s) for p, slugs in COMPANIES.items() for s in slugs}
    saved = {tuple(r) for r in db.query("SELECT platform,slug FROM co")}
    return sorted(fixed | saved | {(p, "all") for p in sources.FEEDS})


def reason(error):
    if isinstance(error, sources.Partial):
        return str(error)
    if isinstance(error, requests.HTTPError) and error.response is not None:
        return f"HTTP {error.response.status_code}"
    if isinstance(error, requests.Timeout):
        return "Timed out"
    if isinstance(error, requests.ConnectionError):
        return "Connection failed"
    return type(error).__name__


def collect(board, profile, now, revision):
    platform, slug = board
    stats = Counter()
    batch, new, removed = {}, [], {}
    problem = ""
    key = f"{platform}:{slug}"

    def flush(complete=False):
        with LOCK:
            if revision == REVISION:
                saved = db.store_matches(key, batch.values(), complete, removed)
                new.extend(saved)
                STATE["new"] += len(saved)
                STATE["version"] += bool(batch)
        batch.clear()
        removed.clear()

    try:
        for j in sources.fetch_co(board, now - profile["max_days"]*86400):
            if revision != REVISION:
                return None
            stats["raw"] += 1
            if not sources.valid_url(j["url"]):
                stats["Invalid link"] += 1
                continue
            match, excluded = screen(j, profile)
            if excluded:
                stats[excluded] += 1
                if excluded in LOCATION_REASONS:
                    removed[j["id"]] = excluded
                    batch.pop(j["id"], None)
            else:
                batch[j["id"]] = match
                stats["matched"] += 1
            if platform in sources.FEEDS and len(batch) >= 50:
                flush()
    except Exception as exc:
        problem = reason(exc)
    # Only an entire, successful employer board can retire its missing jobs.
    flush(not problem and platform not in sources.FEEDS)
    record = dict(platform=platform, name=slug if platform not in sources.FEEDS else "",
                  raw=stats["raw"], matched=stats["matched"], problem=problem)
    return record, new, stats


def fetch_all(profile, revision, notify):
    targets = boards()
    now = time.time()
    with LOCK:
        STATE["total"] = len(targets)
    summary, fresh, stats = [], [], Counter()
    with ThreadPoolExecutor(max_workers=12) as pool:
        tasks = {pool.submit(collect, b, profile, now, revision): b for b in targets}
        for future in as_completed(tasks):
            if revision != REVISION:
                for item in tasks:
                    item.cancel()
                return
            result = future.result()
            if result is None:
                continue
            record, new, counts = result
            summary.append(record)
            fresh.extend(new)
            stats.update(counts)
            with LOCK:
                STATE.update(done=len(summary), raw=stats["raw"])
    ok = sum(not r["problem"] for r in summary)
    with LOCK:
        if revision != REVISION:
            return
        with db.connection() as conn:
            if ok or stats["raw"]:
                db.put(conn, "last", time.time())
            else:
                STATE["error"] = "No sources responded. Check your connection and try again."
            db.put(conn, "report", dict(raw=stats["raw"], new=len(fresh), ok=ok,
                                       sources=summary, reasons={k:v for k,v in stats.items()
                                       if k not in ("raw", "matched")}))
            conn.execute("DELETE FROM cache WHERE until<=?", (time.time(),))
    if fresh and notify:
        fresh.sort(key=lambda j: (-j["score"], -j["posted"]))
        notify(f"{len(fresh)} new matches\n" + "\n".join(
            f"{j['company']} · {j['title']} ({sources.NAMES[j['id'].split(':')[0]]})\n"
            f"{location_label(j['location'], j['work_mode'])}\n{j['url']}"
            for j in fresh[:10]))


def worker(profile, revision, notify):
    try:
        fetch_all(profile, revision, notify)
    except Exception as exc:
        with LOCK:
            STATE["error"] = f"Could not finish the fetch ({reason(exc)}). Try again."
    finally:
        with LOCK:
            STATE.update(running=False, version=STATE["version"]+1)
            if revision != REVISION:
                start(True, notify)


def start(force=False, notify=None):
    with LOCK:
        if STATE["running"]:
            return "running"
        settings = db.profile()
        if not settings["skills"]:
            return "profile"
        if not force and time.time() - db.get("last", 0) < REFRESH_SECONDS:
            return "fresh"
        STATE.update(running=True, done=0, total=0, new=0, raw=0, error="")
        threading.Thread(target=worker, args=(settings, REVISION, notify), daemon=True).start()
        return "started"


def save(settings, resume, notify):
    global REVISION
    with LOCK:
        db.save_profile(settings, resume)
        REVISION += 1
        start(True, notify)


def snapshot():
    with LOCK:
        return dict(STATE, discovery=DISC.copy())


def daily_check(now, hour, notify):
    day = now.date().isoformat()
    if now.hour >= hour and db.get("scheduled") != day and db.profile()["skills"]:
        start(False, notify)
        with db.connection() as conn:
            db.put(conn, "scheduled", day)


def scheduler(hour, notify):
    while True:
        time.sleep(60)
        daily_check(dt.datetime.now(), hour, notify)


def discover_names(names, notify):
    added = 0
    try:
        known = set(boards())
        with ThreadPoolExecutor(6) as pool:
            for hits in pool.map(sources.probe, names):
                for pair in hits:
                    if pair not in known:
                        db.query("INSERT OR IGNORE INTO co VALUES(?,?)", pair)
                        known.add(pair)
                        added += 1
                with LOCK:
                    DISC.update(done=DISC["done"]+1, found=added)
    finally:
        with LOCK:
            DISC["running"] = False
        if added:
            changed_boards(notify)


def changed_boards(notify):
    global REVISION
    with LOCK:
        REVISION += 1
        start(True, notify)


def discover(names, notify):
    with LOCK:
        if DISC["running"]:
            return False
        DISC.update(running=True, done=0, total=len(names), found=0)
        threading.Thread(target=discover_names, args=(names, notify), daemon=True).start()
        return True
