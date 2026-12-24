"""Cross-account application claim registry.

Prevents the same job / company being applied to from two different
Naukri accounts — including when both accounts run in parallel on
separate screens. The first account to claim a job (URL + normalized
company) wins for 14 days; temporary "claimed" entries (run in flight)
expire after 2 hours so a crashed run cannot block a job forever, and
are released explicitly on manual-review/failed/low-match outcomes.
"""
import json
import re
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .config import DATA_DIR
from .storage import atomic_write_json, norm_url

CLAIMS_PATH = DATA_DIR / "naukri360_claims.json"
_CLAIMS_LOCK_PATH = DATA_DIR / ".naukri360_claims.lock"
_URL_COOLDOWN_DAYS = 30
_COMPANY_COOLDOWN_DAYS = 3
_CLAIMED_STALE_HOURS = 2

_THREAD_LOCK = threading.RLock()


def _norm_company_key(company: str) -> str:
    c = (company or "").lower()
    c = re.sub(r"\b(pvt|private|ltd|limited|inc|llc|llp|corp|corporation|india|technologies|technology|solutions|services|systems|software)\b", "", c)
    return re.sub(r"[^a-z0-9]", "", c).strip()


@contextmanager
def _file_lock(timeout: float = 10.0):
    _CLAIMS_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = open(_CLAIMS_LOCK_PATH, "a+")
    deadline = time.time() + timeout
    acquired = False
    try:
        while True:
            try:
                fh.seek(0)
                try:
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                except ImportError:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except Exception:
                if time.time() >= deadline:
                    raise TimeoutError("claims file lock timeout")
                time.sleep(0.05)
        yield
    finally:
        if acquired:
            try:
                fh.seek(0)
                try:
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                except Exception:
                    try:
                        import fcntl

                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                    except Exception:
                        pass
            except Exception:
                pass
        fh.close()


def _seed_claims(claims: dict) -> dict:
    """Seed historical applied/external jobs so dedupe covers pre-claims history."""
    if claims:
        return claims
    seeded: dict = {}
    profiles_dir = DATA_DIR / "profiles"
    if profiles_dir.exists():
        for pdir in sorted(profiles_dir.iterdir()):
            apps_f = pdir / "applications.json"
            if not apps_f.is_file():
                continue
            try:
                apps = json.loads(apps_f.read_text(encoding="utf-8"))
            except Exception:
                continue
            for a in apps if isinstance(apps, list) else []:
                if a.get("status") not in ("applied", "external_apply", "already_applied", "queued_for_approval"):
                    continue
                entry = {
                    "profile_id": pdir.name,
                    "title": a.get("title") or "",
                    "company": a.get("company") or "",
                    "url": a.get("url") or "",
                    "run_id": "seed",
                    "status": "applied",
                    "claimed_at": f"{a.get('date') or ''}T00:00:00",
                    "applied_at": f"{a.get('date') or ''}T00:00:00",
                    "date": a.get("date") or "",
                }
                for key in _keys_for(entry["title"], entry["company"], entry["url"]):
                    seeded.setdefault(key, entry)
    return seeded


def _load_claims() -> dict:
    try:
        data = json.loads(CLAIMS_PATH.read_text(encoding="utf-8")) if CLAIMS_PATH.exists() else {}
        data = data if isinstance(data, dict) else {}
    except Exception:
        data = {}
    return _seed_claims(data)


def _entry_expired(entry: dict, now: datetime, key: str = "") -> bool:
    stamp = entry.get("applied_at") or entry.get("claimed_at") or entry.get("date")
    if not stamp or str(stamp).startswith("T"):
        return True
    try:
        dt = datetime.fromisoformat(str(stamp).replace("Z", ""))
    except Exception:
        try:
            dt = datetime.strptime(str(stamp)[:10], "%Y-%m-%d")
        except Exception:
            return True
    if entry.get("status") == "claimed":
        return (now - dt) > timedelta(hours=_CLAIMED_STALE_HOURS)
    limit = _URL_COOLDOWN_DAYS if str(key).startswith("url:") else _COMPANY_COOLDOWN_DAYS
    return (now - dt).days >= limit


_TITLE_STOPWORDS = {"the", "and", "for", "in", "of", "developer", "engineer", "job", "jobs", "role", "opening", "position"}


def _title_tokens(title: str) -> set[str]:
    toks = set(re.findall(r"[a-z0-9]+", (title or "").lower())) - _TITLE_STOPWORDS
    return toks or set(re.findall(r"[a-z0-9]+", (title or "").lower()))


def _titles_similar(a: str, b: str) -> bool:
    ta, tb = _title_tokens(a), _title_tokens(b)
    if not ta or not tb:
        return False
    if ta == tb:
        return True
    inter = len(ta & tb)
    union = len(ta | tb)
    return union > 0 and (inter / union) >= 0.6


def _keys_for(title: str, company: str, url: str) -> list[str]:
    keys = []
    if url:
        keys.append("url:" + norm_url(url))
    ck = _norm_company_key(company)
    if ck:
        keys.append("company:" + ck)
    return keys


def claim_owner(title: str, company: str, url: str) -> str:
    """Return the profile_id owning a live claim for this job/company, else ''."""
    now = datetime.now()
    with _THREAD_LOCK:
        claims = _load_claims()
        for key in _keys_for(title, company, url):
            entry = claims.get(key)
            if entry and not _entry_expired(entry, now, key):
                if key.startswith("url:"):
                    return str(entry.get("profile_id") or "")
                if _titles_similar(str(entry.get("title") or ""), title):
                    return str(entry.get("profile_id") or "")
    return ""


def claim_application(profile_id: str, title: str, company: str, url: str, run_id: str = "") -> tuple[bool, str]:
    """Atomically claim this job+company for profile_id.

    Returns (True, "claimed"/"already_owned") or (False, "claimed_by:<profile_id>").
    """
    now = datetime.now()
    keys = _keys_for(title, company, url)
    if not keys:
        return True, "no_keys"
    with _THREAD_LOCK, _file_lock():
        claims = _load_claims()
        # Prune expired entries opportunistically (per-key expiry).
        claims = {k: v for k, v in claims.items() if not _entry_expired(v, now, k)}
        for key in keys:
            existing = claims.get(key)
            if not existing:
                continue
            owner = str(existing.get("profile_id") or "")
            if owner == profile_id:
                return True, "already_owned"
            if key.startswith("url:"):
                atomic_write_json(CLAIMS_PATH, claims)
                return False, f"claimed_by:{owner}"
            # Company-level: block only same/similar role at that company,
            # and only within the short company cooldown window.
            if _titles_similar(str(existing.get("title") or ""), title):
                atomic_write_json(CLAIMS_PATH, claims)
                return False, f"claimed_by:{owner}"
        entry = {
            "profile_id": profile_id,
            "title": title,
            "company": company,
            "url": url,
            "run_id": run_id,
            "status": "claimed",
            "claimed_at": now.isoformat(timespec="seconds"),
            "date": now.strftime("%Y-%m-%d"),
        }
        for key in keys:
            if key.startswith("company:") and key in claims and str(claims[key].get("profile_id") or "") != profile_id:
                # Dissimilar role at same company: keep the existing company
                # entry (first claim wins) but still claim the job URL.
                continue
            claims[key] = entry
        atomic_write_json(CLAIMS_PATH, claims)
        return True, "claimed"


def mark_claim_applied(profile_id: str, title: str, company: str, url: str, run_id: str = "") -> None:
    now = datetime.now()
    with _THREAD_LOCK, _file_lock():
        claims = _load_claims()
        changed = False
        for key in _keys_for(title, company, url):
            entry = claims.get(key)
            if entry and str(entry.get("profile_id") or "") == profile_id:
                entry = {**entry, "status": "applied", "applied_at": now.isoformat(timespec="seconds")}
                claims[key] = entry
                changed = True
        if changed:
            atomic_write_json(CLAIMS_PATH, claims)


def release_claim(profile_id: str, title: str, company: str, url: str, run_id: str = "") -> None:
    """Release a temporary claim (only entries still in 'claimed' state)."""
    with _THREAD_LOCK, _file_lock():
        claims = _load_claims()
        changed = False
        for key in _keys_for(title, company, url):
            entry = claims.get(key)
            if (
                entry
                and str(entry.get("profile_id") or "") == profile_id
                and entry.get("status") == "claimed"
                and (not run_id or str(entry.get("run_id") or "") in ("", run_id))
            ):
                del claims[key]
                changed = True
        if changed:
            atomic_write_json(CLAIMS_PATH, claims)
