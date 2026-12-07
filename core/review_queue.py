"""
Human Review Queue
Persists jobs that need a human decision (e.g. REVIEW_REQUIRED results) to a local
JSON file so nothing silently disappears after a run. Approving or rejecting an
entry only updates the queue record -- it never submits an application.
"""
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_DIR = Path(__file__).resolve().parent.parent
from common.paths import data_file

REVIEW_QUEUE_FILE = data_file("review_queue.json")

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"

# Statuses that mean a human still has to look at the job before it is done.
REVIEW_STATUSES = frozenset({
    "REVIEW_REQUIRED",
    "DRAFT_SAVED",
    "NEEDS_REVIEW",
    "PENDING_USER_APPLY",
})


def needs_human_review(status: str) -> bool:
    return (status or "").strip().upper() in REVIEW_STATUSES


def _queue_path(path: Optional[Path] = None) -> Path:
    return Path(path) if path is not None else REVIEW_QUEUE_FILE


def _load(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return []
    return data if isinstance(data, list) else []


def _save(path: Path, entries: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    tmp_path.replace(path)


def _dedupe_key(entry: Dict[str, Any]) -> tuple:
    platform = (entry.get("platform") or "").strip().lower()
    job_id = (entry.get("job_id") or "").strip()
    url = (entry.get("url") or "").strip()
    if not job_id and not url:
        # Some portals return neither; keep title/company so distinct jobs
        # from the same platform do not collapse into one entry.
        return (
            platform,
            "",
            "",
            (entry.get("title") or "").strip().lower(),
            (entry.get("company") or "").strip().lower(),
        )
    return (platform, job_id, url)


def enqueue(entry: Dict[str, Any], path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Adds an entry unless platform + job_id + url is already queued.

    Returns the stored record, or None when it was a duplicate.
    """
    queue_file = _queue_path(path)
    entries = _load(queue_file)
    key = _dedupe_key(entry)
    for existing in entries:
        if _dedupe_key(existing) == key:
            return None

    record = {
        "id": uuid.uuid4().hex[:8],
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "platform": (entry.get("platform") or "").strip(),
        "job_id": (entry.get("job_id") or "").strip(),
        "title": (entry.get("title") or "").strip(),
        "company": (entry.get("company") or "").strip(),
        "url": (entry.get("url") or "").strip(),
        "status": (entry.get("status") or "").strip(),
        "reason": (entry.get("reason") or "").strip(),
        "state": PENDING,
    }
    entries.append(record)
    _save(queue_file, entries)
    return record


def list_all(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return _load(_queue_path(path))


def list_pending(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    return [e for e in _load(_queue_path(path)) if e.get("state", PENDING) == PENDING]


def _set_state(entry_id: str, state: str, path: Optional[Path] = None) -> bool:
    queue_file = _queue_path(path)
    entries = _load(queue_file)
    for entry in entries:
        if entry.get("id") == entry_id:
            entry["state"] = state
            entry["reviewed_at"] = datetime.now().isoformat(timespec="seconds")
            _save(queue_file, entries)
            return True
    return False


def approve(entry_id: str, path: Optional[Path] = None) -> bool:
    """Marks an entry approved: retry it or pursue it manually. Submits nothing."""
    return _set_state(entry_id, APPROVED, path)


def reject(entry_id: str, path: Optional[Path] = None) -> bool:
    """Marks an entry rejected: do not pursue this job."""
    return _set_state(entry_id, REJECTED, path)


def mark_done(entry_id: str, path: Optional[Path] = None) -> bool:
    """Removes an entry once its retry or manual follow-up has been handled."""
    queue_file = _queue_path(path)
    entries = _load(queue_file)
    remaining = [e for e in entries if e.get("id") != entry_id]
    if len(remaining) == len(entries):
        return False
    _save(queue_file, remaining)
    return True
