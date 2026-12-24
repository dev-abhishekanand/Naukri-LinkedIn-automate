"""JSON storage helpers, daily tracker, resume path, learned answers."""

from datetime import datetime
from pathlib import Path
import json
import yaml
from .constants import DAILY_TRACKER_PATH, LEARNED_ANSWERS_PATH, MANUAL_JOBS_PATH, PENDING_QUESTIONS_PATH, PROFILE_PATH, RESUME_META_PATH, RESUME_PATH, ROOT_DIR
from .profile import load_profile


def get_active_resume_path() -> tuple[Path, str]:
    if RESUME_META_PATH.exists():
        try:
            meta = json.loads(RESUME_META_PATH.read_text(encoding="utf-8"))
            name = meta.get("filename") or RESUME_PATH.name
            p = ROOT_DIR / name
            if p.exists():
                return p, name
        except Exception:
            pass
    return RESUME_PATH, RESUME_PATH.name


def load_json_list(path: Path) -> list:
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def load_manual_jobs() -> list:
    return load_json_list(MANUAL_JOBS_PATH)


def remove_manual_job(url: str, path: Path = MANUAL_JOBS_PATH) -> list:
    items = [j for j in load_json_list(path) if j.get("url") != url]
    path.write_text(json.dumps(items, indent=2), encoding="utf-8")
    return items


def load_daily_tracker(path: Path = DAILY_TRACKER_PATH) -> list:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = [{"date": d, **vals} for d, vals in raw.items()]
        rows.sort(key=lambda r: r["date"], reverse=True)
        return rows
    except Exception:
        return []


def bump_manual_applied(path: Path = DAILY_TRACKER_PATH):
    today = datetime.now().strftime("%Y-%m-%d")
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    entry = data.get(today, {"auto_applied": 0, "manual_applied": 0, "manual_queued": 0, "profile_refreshed": 0})
    entry["manual_applied"] = entry.get("manual_applied", 0) + 1
    data[today] = entry
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_learned_answers() -> dict:
    if not LEARNED_ANSWERS_PATH.exists():
        return {}
    try:
        return json.loads(LEARNED_ANSWERS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_learned_answer(question: str, answer: str):
    q = question.strip()
    a = answer.strip()
    if not q or not a:
        return
    learned = load_learned_answers()
    learned[q] = a
    LEARNED_ANSWERS_PATH.write_text(json.dumps(learned, indent=2), encoding="utf-8")

    # Also persist in profile.yaml under learned_answers
    prof = load_profile()
    prof_answers = prof.get("learned_answers") or {}
    prof_answers[q] = a
    prof["learned_answers"] = prof_answers
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(prof, f, sort_keys=False, allow_unicode=True)

    pending = [x for x in load_json_list(PENDING_QUESTIONS_PATH) if x.lower() != q.lower()]
    PENDING_QUESTIONS_PATH.write_text(json.dumps(pending, indent=2), encoding="utf-8")

