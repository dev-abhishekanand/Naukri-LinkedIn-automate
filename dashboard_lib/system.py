"""Session health + autoapply health."""

from datetime import datetime
from .constants import SESSIONS_DIR
from .profile import _get_env_or_profile, get_gemini_key


def run_session_health_check() -> dict:
    portals = {}
    warnings = []
    for p in ("naukri", "linkedin", "instahyre", "hirist"):
        pdir = SESSIONS_DIR / p
        has_files = pdir.exists() and any(pdir.iterdir())
        portals[p] = has_files
        if not has_files:
            warnings.append(f"{p.capitalize()} session missing — click Login to refresh cookies.")

    gmail_ok = bool(_get_env_or_profile("gmail_user", "GMAIL_USER") and _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD"))
    ai_ok = bool(_get_env_or_profile("groq_api_key", "GROQ_API_KEY") or (get_gemini_key().startswith("AIza")))
    if not gmail_ok:
        warnings.append("Gmail credentials missing for Interview Scanner & Drafts.")
    if not ai_ok:
        warnings.append("No Groq or Gemini API key configured; JobPitch AI will use offline fallback.")
    return {
        "ok": len(warnings) == 0,
        "portals": portals,
        "gmail_configured": gmail_ok,
        "ai_configured": ai_ok,
        "warnings": warnings,
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def compute_autoapply_health() -> dict:
    """Recent auto-apply run summaries from the run ledger (P2 observability)."""
    from optimizer.ledger import read_live_runs, read_recent_run_summaries
    from optimizer.naukri360 import load_naukri_profiles

    recent = read_recent_run_summaries(limit=10)
    live_runs = read_live_runs()
    last = recent[0] if recent else None
    by_profile: dict[str, dict] = {}
    history_by_profile: dict[str, list] = {}
    for rec in recent:
        pid = rec.get("profile_id") or ""
        if pid:
            history_by_profile.setdefault(pid, []).append(rec)
            if pid not in by_profile:
                by_profile[pid] = rec
    sessions = {}
    try:
        for p in load_naukri_profiles():
            sessions[str(p.get("id"))] = str(p.get("session_name") or "")
    except Exception:
        sessions = {}
    return {
        "recent_runs": recent[:5],
        "last_run": last,
        "last_engine": (last or {}).get("engine"),
        "last_profile_id": (last or {}).get("profile_id"),
        "last_applied": (last or {}).get("applied"),
        "last_reason": (last or {}).get("reason"),
        "last_at": (last or {}).get("ts"),
        "by_profile": by_profile,
        "history_by_profile": history_by_profile,
        "live_runs": live_runs,
        "live_by_profile": {r.get("profile_id"): r for r in live_runs if r.get("profile_id")},
        "sessions_by_profile": sessions,
        "sessions_distinct": len(set(sessions.values())) == len(sessions) if sessions else False,
    }

