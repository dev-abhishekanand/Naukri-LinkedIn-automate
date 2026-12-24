"""Needs-You inbox: everything that requires the user's attention.

Aggregates, across all Naukri accounts:
- manual_review applications (apply clicked but not confirmed / no button)
- external_apply queue (company-site jobs awaiting a manual visit)
- Tier-C discovery candidates (score 60-64) that can be approved for the
  next run
- pending chatbot screening questions
"""
import json
from datetime import datetime

from optimizer.naukri360 import get_profile_storage_dir, load_naukri_profiles
from optimizer.storage import atomic_write_json, norm_url

from .constants import DATA_DIR
from .storage import load_json_list, load_learned_answers

PENDING_QUESTIONS_PATH = DATA_DIR / "pending_questions.json"


def _load_json(path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
        return data
    except Exception:
        return default


def _approved_urls(profile_id: str) -> set[str]:
    items = _load_json(get_profile_storage_dir(profile_id) / "tier_c_approved.json", [])
    return {norm_url(u) for u in items if isinstance(u, str)} if isinstance(items, list) else set()


def mark_app_applied(profile_id: str, url: str) -> dict:
    """Flip an application record to applied (user completed it manually)."""
    from optimizer.claims import mark_claim_applied
    from optimizer.storage import add_applied_job

    apps_path = get_profile_storage_dir(profile_id) / "applications.json"
    apps = _load_json(apps_path, [])
    if not isinstance(apps, list):
        return {"ok": False, "error": "applications file unreadable"}
    target_url = norm_url(url)
    for app in apps:
        if norm_url(app.get("url", "")) == target_url:
            app["status"] = "applied"
            app["date"] = datetime.now().strftime("%Y-%m-%d")
            atomic_write_json(apps_path, apps[-500:])
            mark_claim_applied(profile_id, app.get("title", ""), app.get("company", ""), app.get("url", ""))
            try:
                add_applied_job(
                    app.get("title", ""),
                    app.get("company", ""),
                    app.get("url", ""),
                    posted="<=3d",
                    score=5 if int(app.get("score") or 0) >= 85 else 4,
                )
            except Exception:
                pass
            return {"ok": True, "profile_id": profile_id, "url": url}
    return {"ok": False, "error": "application not found"}


def approve_tier_c_job(profile_id: str, url: str) -> dict:
    path = get_profile_storage_dir(profile_id) / "tier_c_approved.json"
    items = _load_json(path, [])
    if not isinstance(items, list):
        items = []
    if url and url not in items:
        items.append(url)
    atomic_write_json(path, items)
    return {"ok": True, "profile_id": profile_id, "url": url, "approved_count": len(items)}


def compute_needs_you() -> dict:
    manual_review: list[dict] = []
    external: list[dict] = []
    tier_c: list[dict] = []
    try:
        profiles = load_naukri_profiles()
    except Exception:
        profiles = []
    for prof in profiles:
        pid = str(prof.get("id") or "default")
        pdir = get_profile_storage_dir(pid)
        apps = _load_json(pdir / "applications.json", [])
        if isinstance(apps, list):
            seen_urls = {norm_url(a.get("url", "")) for a in apps}
            _you_seen: set = set()
            for app in reversed(apps):
                status = app.get("status")
                _dedupe_key = (pid, status, norm_url(app.get("url", "")))
                if _dedupe_key in _you_seen:
                    continue
                _you_seen.add(_dedupe_key)
                if status == "manual_review":
                    manual_review.append({**app, "profile_id": pid})
                elif status == "external_apply":
                    external.append({**app, "profile_id": pid})
        else:
            seen_urls = set()
        disc = _load_json(pdir / "discovered_jobs.json", {})
        approved = _approved_urls(pid)
        if isinstance(disc, dict):
            for job in disc.get("jobs") or []:
                score = int(job.get("score") or 0)
                url_n = norm_url(job.get("url", ""))
                if 60 <= score < 65 and url_n not in seen_urls:
                    tier_c.append({
                        "profile_id": pid,
                        "title": job.get("title"),
                        "company": job.get("company"),
                        "url": job.get("url"),
                        "score": score,
                        "source": job.get("source"),
                        "approved": url_n in approved,
                    })
    pending_questions = load_json_list(PENDING_QUESTIONS_PATH)
    learned = load_learned_answers()
    pending = [
        {"question": q, "already_answered": q in learned}
        for q in pending_questions
        if isinstance(q, str)
    ]
    return {
        "manual_review": manual_review[:50],
        "external": external[:50],
        "tier_c": tier_c[:50],
        "pending_questions": pending[:50],
        "counts": {
            "manual_review": len(manual_review),
            "external": len(external),
            "tier_c": len(tier_c),
            "pending_questions": len(pending),
            "total": len(manual_review) + len(external) + len(tier_c) + len(pending),
        },
    }
