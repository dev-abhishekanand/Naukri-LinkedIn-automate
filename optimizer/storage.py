import json
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from .config import (
    APPLIED_JOBS_PATH,
    DAILY_TRACKER_PATH,
    LEARNED_ANSWERS_PATH,
    LOGS_DIR,
    MANUAL_JOBS_PATH,
    NAUKRI_EXTERNAL_PATH,
    PENDING_QUESTIONS_PATH,
    SEEN_JOBS_PATH,
)


def atomic_write_json(path: Path, data, indent=2):
    """Write JSON via a temp file in the same directory + atomic replace.

    A crashed/killed writer can never leave a half-written state file behind.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def log_portal_line(portal: str, msg: str):
    p = LOGS_DIR / f"{portal}.log"
    stamp = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 65536:
        try:
            lines = p.read_text(encoding="utf-8").splitlines()[-250:]
        except Exception:
            lines = []
        lines.append(stamp)
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        with open(p, "a", encoding="utf-8") as f:
            f.write(stamp + "\n")


def add_naukri_external_job(title: str, company: str, url: str, posted: str, reason: str, score: int = 3):
    add_manual_job(title, company, url, posted, reason, score, NAUKRI_EXTERNAL_PATH, DAILY_TRACKER_PATH)


def norm_url(url: str) -> str:
    return url.split("?")[0].rstrip("/").lower()


def job_key(title: str, company: str) -> tuple[str, str]:
    return (company.strip().lower(), title.strip().lower())


def bump_daily_tracker(field: str, inc: int = 1, tracker_path: Path = DAILY_TRACKER_PATH):
    today = datetime.now().strftime("%Y-%m-%d")
    data = {}
    if tracker_path.exists():
        try:
            data = json.loads(tracker_path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    entry = data.get(today, {"auto_applied": 0, "manual_applied": 0, "manual_queued": 0, "profile_refreshed": 0})
    entry[field] = entry.get(field, 0) + inc
    data[today] = entry
    atomic_write_json(tracker_path, data)


def add_applied_job(
    title: str,
    company: str,
    url: str,
    posted: str,
    score: int = 5,
    applied_path: Path = APPLIED_JOBS_PATH,
    tracker_path: Path = DAILY_TRACKER_PATH,
):
    items = []
    if applied_path.exists():
        try:
            items = json.loads(applied_path.read_text(encoding="utf-8"))
        except Exception:
            items = []
    items.insert(0, {
        "title": title,
        "company": company,
        "url": url,
        "posted": posted or "<=2d",
        "score": score,
        "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "date": datetime.now().strftime("%Y-%m-%d"),
    })
    atomic_write_json(applied_path, items[:200])
    bump_daily_tracker("auto_applied", 1, tracker_path)


def add_manual_job(
    title: str,
    company: str,
    url: str,
    posted: str,
    reason: str,
    score: int = 3,
    manual_path: Path = MANUAL_JOBS_PATH,
    tracker_path: Path = DAILY_TRACKER_PATH,
):
    items = []
    if manual_path.exists():
        try:
            items = json.loads(manual_path.read_text(encoding="utf-8"))
        except Exception:
            items = []

    clean_url = norm_url(url)
    key = job_key(title, company)
    for existing in items:
        if norm_url(existing.get("url", "")) == clean_url or job_key(existing.get("title", ""), existing.get("company", "")) == key:
            return

    items.insert(0, {
        "title": title,
        "company": company,
        "url": url,
        "posted": posted or "<=2d",
        "score": score,
        "reason": reason,
        "added_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    atomic_write_json(manual_path, items[:100])
    bump_daily_tracker("manual_queued", 1, tracker_path)


def load_seen_history(extra_paths: list[Path]) -> tuple[set[str], set[tuple[str, str]]]:
    seen_urls: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    for p in [SEEN_JOBS_PATH, *extra_paths]:
        if not p.exists():
            continue
        try:
            items = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(items, dict):
                for u in items.get("urls", []):
                    seen_urls.add(u)
                for k in items.get("keys", []):
                    if isinstance(k, list) and len(k) == 2:
                        seen_keys.add((k[0], k[1]))
            elif isinstance(items, list):
                for j in items:
                    if j.get("url"):
                        seen_urls.add(norm_url(j["url"]))
                    if j.get("title") or j.get("company"):
                        seen_keys.add(job_key(j.get("title", ""), j.get("company", "")))
        except Exception:
            pass
    return seen_urls, seen_keys


def mark_seen(url: str, title: str, company: str):
    data = {"urls": [], "keys": []}
    if SEEN_JOBS_PATH.exists():
        try:
            data = json.loads(SEEN_JOBS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"urls": [], "keys": []}
    cu = norm_url(url)
    ck = list(job_key(title, company))
    if cu and cu not in data["urls"]:
        data["urls"].append(cu)
    if ck not in data["keys"]:
        data["keys"].append(ck)
    data["urls"] = data["urls"][-1500:]
    data["keys"] = data["keys"][-1500:]
    atomic_write_json(SEEN_JOBS_PATH, data, indent=None)


def load_learned_answers() -> dict:
    if not LEARNED_ANSWERS_PATH.exists():
        return {}
    try:
        return json.loads(LEARNED_ANSWERS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def add_pending_question(question: str):
    q = question.strip()
    if not q:
        return
    items = []
    if PENDING_QUESTIONS_PATH.exists():
        try:
            items = json.loads(PENDING_QUESTIONS_PATH.read_text(encoding="utf-8"))
        except Exception:
            items = []
    if not any(i.lower() == q.lower() for i in items):
        items.append(q)
        atomic_write_json(PENDING_QUESTIONS_PATH, items[:50])


# --- In-process write serialization -------------------------------------
# Parallel per-account apply threads share applied_jobs.json /
# daily_tracker.json / seen_jobs.json. Serialize read-modify-write cycles
# inside this process so concurrent accounts cannot lose each other's
# updates (atomic_write_json alone only prevents torn files).
_WRITE_LOCK = threading.RLock()
_add_applied_job_impl = add_applied_job
_add_manual_job_impl = add_manual_job
_bump_daily_tracker_impl = bump_daily_tracker
_mark_seen_impl = mark_seen


def add_applied_job(*args, **kwargs):
    with _WRITE_LOCK:
        return _add_applied_job_impl(*args, **kwargs)


def add_manual_job(*args, **kwargs):
    with _WRITE_LOCK:
        return _add_manual_job_impl(*args, **kwargs)


def bump_daily_tracker(*args, **kwargs):
    with _WRITE_LOCK:
        return _bump_daily_tracker_impl(*args, **kwargs)


def mark_seen(*args, **kwargs):
    with _WRITE_LOCK:
        return _mark_seen_impl(*args, **kwargs)
