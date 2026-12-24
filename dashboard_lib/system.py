"""Session health, backup zip and system analyzer."""

from datetime import datetime
from .constants import DATA_DIR, PROFILE_PATH, SESSIONS_DIR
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


def build_backup_zip_bytes() -> bytes:
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if PROFILE_PATH.exists():
            zf.write(PROFILE_PATH, PROFILE_PATH.name)
        for jf in sorted(DATA_DIR.glob("*.json")):
            zf.write(jf, f"data/{jf.name}")
    return buf.getvalue()


def compute_system_analyzer(snapshot: dict) -> dict:
    today_str = datetime.now().strftime("%Y-%m-%d")
    sessions = snapshot.get("sessions") or {}
    portal_defs = [
        ("naukri", "Naukri", "applied_today", "daily_tracker", "manual_jobs"),
        ("linkedin", "LinkedIn", "linkedin_applied_today", "linkedin_daily_tracker", "linkedin_manual_jobs"),
        ("instahyre", "Instahyre", "instahyre_applied_today", "instahyre_daily_tracker", "instahyre_manual_jobs"),
        ("hirist", "Hirist", "hirist_applied_today", "hirist_daily_tracker", "hirist_manual_jobs"),
    ]
    portal_audits = []
    alerts = []
    score = 100

    for pkey, pname, app_key, trk_key, man_key in portal_defs:
        applied_today = int(snapshot.get(app_key) or 0)
        trk_rows = snapshot.get(trk_key) or []
        today_row = next((r for r in trk_rows if r.get("date") == today_str), {})
        queued_today = int(today_row.get("manual_queued") or 0)
        refreshed_today = int(today_row.get("profile_refreshed") or 0)
        sess_ok = bool(sessions.get(pkey))
        denom = applied_today + queued_today
        yield_pct = round((applied_today / denom) * 100, 1) if denom > 0 else (100.0 if applied_today > 0 else 0.0)

        if not sess_ok:
            status = "Critical"
            note = "Session expired / missing — re-login required."
            score -= 15
            alerts.append({"severity": "Critical", "area": pname, "message": note, "page": pkey})
        elif queued_today >= 10 and applied_today == 0:
            status = "Critical"
            note = f"0% auto-apply yield ({queued_today} queued to manual today)."
            score -= 15
            alerts.append({"severity": "Critical", "area": pname, "message": note, "page": pkey})
        elif denom >= 5 and yield_pct < 30.0:
            status = "Degraded"
            note = f"Low auto-apply yield ({yield_pct}% — {applied_today} applied vs {queued_today} manual)."
            score -= 8
            alerts.append({"severity": "Warning", "area": pname, "message": note, "page": pkey})
        else:
            status = "Healthy"
            note = f"{applied_today} applied today ({yield_pct}% yield)."

        portal_audits.append({
            "portal": pname,
            "key": pkey,
            "session_ok": sess_ok,
            "applied_today": applied_today,
            "queued_today": queued_today,
            "refreshed_today": refreshed_today,
            "yield_pct": yield_pct,
            "status": status,
            "note": note,
        })

    # Feature & Indian Job Seeker Readiness Checks
    nk_refreshed = any(a["key"] == "naukri" and a["refreshed_today"] > 0 for a in portal_audits)
    if not nk_refreshed:
        score -= 5
        alerts.append({"severity": "Warning", "area": "Naukri Rank", "message": "Naukri profile not refreshed today — refresh to stay in top-10 Indian recruiter searches.", "page": "naukri"})

    pq_count = len(snapshot.get("pending_questions") or [])
    if pq_count > 0:
        score -= min(10, pq_count * 2)
        alerts.append({"severity": "Warning", "area": "LinkedIn Easy Apply", "message": f"{pq_count} unanswered form question(s) recorded.", "page": "linkedin"})

    iv_meta = snapshot.get("interview_scan_meta") or {}
    if iv_meta.get("error"):
        score -= 8
        alerts.append({"severity": "Warning", "area": "Gmail Scanner", "message": iv_meta["error"], "page": "interviews"})

    prof = snapshot.get("profile") or {}
    indian_ready = bool(prof.get("notice_period") and prof.get("current_ctc") and prof.get("expected_ctc"))
    if not indian_ready:
        score -= 5
        alerts.append({"severity": "Info", "area": "Indian Profile", "message": "Set Notice Period, Current CTC & Expected CTC in Profile for auto-fill & HR screening.", "page": "profile"})

    feature_audits = [
        {"feature": "Naukri 9 AM Search Rank", "ok": nk_refreshed, "detail": "Refreshed today" if nk_refreshed else "Pending refresh today"},
        {"feature": "Gmail Interview Scanner (20:00 IST)", "ok": not bool(iv_meta.get("error")), "detail": f"Last scan: {iv_meta.get('last_scan') or 'Never'}"},
        {"feature": "Follow-Up Queue (7+ Days)", "ok": (snapshot.get("crm_followup_due") or 0) == 0, "detail": f"{snapshot.get('crm_followup_due') or 0} follow-up(s) due"},
        {"feature": "Indian NP & CTC Auto-Fill", "ok": indian_ready, "detail": "Configured" if indian_ready else "Missing NP/CTC in Profile"},
    ]

    return {
        "readiness_score": max(0, min(100, score)),
        "portal_audits": portal_audits,
        "feature_audits": feature_audits,
        "alerts": alerts,
        "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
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

