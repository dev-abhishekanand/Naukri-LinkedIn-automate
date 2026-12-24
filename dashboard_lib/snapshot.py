"""Builds the /api/status snapshot."""

import json
import time
from datetime import datetime
from optimizer.naukri360 import build_profile_audit_report, get_profile_storage_dir, get_profile_telemetry_summary, list_profile_resumes, load_naukri_profiles
from .analytics import annotate_manual_jobs, compute_daily_focus, compute_rejection_insights, compute_skill_gaps
from .constants import APPLIED_JOBS_PATH, CONTACTS_PATH, DAILY_TRACKER_PATH, HIRIST_APPLIED_PATH, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH, INBOX_PATH, INSTAHYRE_APPLIED_PATH, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH, INTERVIEWS_PATH, JOBPITCH_HISTORY_PATH, LI_APPLIED_PATH, LI_MANUAL_PATH, LI_TRACKER_PATH, LOGS_DIR, NAUKRI_EXTERNAL_PATH, OFFERS_PATH, PENDING_QUESTIONS_PATH, RESUME_VARIANTS_PATH, SESSIONS_DIR
from .crm import _norm_company, build_unified_crm, compute_funnel_analytics
from .interviews import load_interview_scan_meta
from .needsyou import compute_needs_you
from .profile import _get_env_or_profile, load_profile
from .scheduler import _load_scheduler_state
from .state import run_state, scheduler_state, state_lock
from .storage import get_active_resume_path, load_daily_tracker, load_json_list, load_learned_answers, load_manual_jobs
from .system import compute_autoapply_health, compute_system_analyzer, run_session_health_check


_SNAPSHOT_CACHE: dict = {"at": 0.0, "data": None}
_SNAPSHOT_TTL_SECONDS = 5.0


def build_status_snapshot() -> dict:
    """Cached snapshot (frontend polls every 2s; building is disk-heavy)."""
    now = time.monotonic()
    if _SNAPSHOT_CACHE["data"] is not None and (now - _SNAPSHOT_CACHE["at"]) < _SNAPSHOT_TTL_SECONDS:
        return dict(_SNAPSHOT_CACHE["data"])
    data = _build_status_snapshot_uncached()
    _SNAPSHOT_CACHE["at"] = now
    _SNAPSHOT_CACHE["data"] = data
    return dict(data)


def _build_status_snapshot_uncached() -> dict:
    with state_lock:
        snapshot = dict(run_state)
        snapshot["logs"] = list(run_state["logs"])
    snapshot["sessions"] = {
        "naukri": (SESSIONS_DIR / "naukri").exists(),
        "linkedin": (SESSIONS_DIR / "linkedin").exists(),
        "instahyre": (SESSIONS_DIR / "instahyre").exists(),
        "hirist": (SESSIONS_DIR / "hirist").exists(),
    }
    snapshot["profile"] = load_profile()
    reject_counts: dict[str, int] = {}
    for iv in load_json_list(INTERVIEWS_PATH):
        if iv.get("category") == "rejection":
            ck = _norm_company(iv.get("company", ""))
            if ck:
                reject_counts[ck] = reject_counts.get(ck, 0) + 1
    snapshot["manual_jobs"] = annotate_manual_jobs(load_manual_jobs(), reject_counts)
    snapshot["naukri_external_jobs"] = annotate_manual_jobs(load_json_list(NAUKRI_EXTERNAL_PATH), reject_counts)
    snapshot["portal_logs"] = {
        p: (LOGS_DIR / f"{p}.log").read_text(encoding="utf-8").splitlines()[-120:]
        if (LOGS_DIR / f"{p}.log").exists()
        else []
        for p in ("naukri", "linkedin", "instahyre", "hirist")
    }
    applied = load_json_list(APPLIED_JOBS_PATH)
    today_str = datetime.now().strftime("%Y-%m-%d")
    snapshot["applied_jobs"] = applied
    snapshot["applied_today"] = sum(1 for j in applied if j.get("date") == today_str)
    snapshot["naukri_inbox"] = load_json_list(INBOX_PATH)
    snapshot["daily_tracker"] = load_daily_tracker(DAILY_TRACKER_PATH)
    li_applied = load_json_list(LI_APPLIED_PATH)
    snapshot["linkedin_manual_jobs"] = annotate_manual_jobs(load_json_list(LI_MANUAL_PATH), reject_counts)
    snapshot["linkedin_applied_jobs"] = li_applied
    snapshot["linkedin_applied_today"] = sum(1 for j in li_applied if j.get("date") == today_str)
    snapshot["linkedin_daily_tracker"] = load_daily_tracker(LI_TRACKER_PATH)
    ih_applied = load_json_list(INSTAHYRE_APPLIED_PATH)
    snapshot["instahyre_manual_jobs"] = annotate_manual_jobs(load_json_list(INSTAHYRE_MANUAL_PATH), reject_counts)
    snapshot["instahyre_applied_jobs"] = ih_applied
    snapshot["instahyre_applied_today"] = sum(1 for j in ih_applied if j.get("date") == today_str)
    snapshot["instahyre_daily_tracker"] = load_daily_tracker(INSTAHYRE_TRACKER_PATH)
    hi_applied = load_json_list(HIRIST_APPLIED_PATH)
    snapshot["hirist_manual_jobs"] = annotate_manual_jobs(load_json_list(HIRIST_MANUAL_PATH), reject_counts)
    snapshot["hirist_applied_jobs"] = hi_applied
    snapshot["hirist_applied_today"] = sum(1 for j in hi_applied if j.get("date") == today_str)
    snapshot["hirist_daily_tracker"] = load_daily_tracker(HIRIST_TRACKER_PATH)
    snapshot["jobpitch_history"] = load_json_list(JOBPITCH_HISTORY_PATH)
    snapshot["interviews"] = load_json_list(INTERVIEWS_PATH)
    snapshot["interview_scan_meta"] = load_interview_scan_meta()
    crm_items = build_unified_crm()
    snapshot["crm_jobs"] = crm_items
    snapshot["crm_followup_due"] = sum(1 for c in crm_items if c.get("needs_followup"))
    snapshot["funnel_analytics"] = compute_funnel_analytics(crm_items)
    snapshot["pending_questions"] = load_json_list(PENDING_QUESTIONS_PATH)
    snapshot["learned_answers"] = load_learned_answers()
    _sched = _load_scheduler_state()
    _today = datetime.now().strftime("%Y-%m-%d")
    snapshot["scheduler"] = {
        **scheduler_state,
        "attempts": _sched.get("attempts") or {},
        "failed": _sched.get("failed") or {},
        "completed_today": [c for c in (_sched.get("completed") or []) if str(c).startswith(_today)],
    }
    active_res, active_name = get_active_resume_path()
    snapshot["resume_info"] = {
        "filename": active_name,
        "exists": active_res.exists(),
        "size_kb": round(active_res.stat().st_size / 1024, 1) if active_res.exists() else 0,
        "updated_at": datetime.fromtimestamp(active_res.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if active_res.exists() else None,
    }
    snapshot["resume_variants"] = load_json_list(RESUME_VARIANTS_PATH)
    snapshot["offers"] = load_json_list(OFFERS_PATH)
    snapshot["contacts"] = load_json_list(CONTACTS_PATH)
    snapshot["skill_gap_summary"] = compute_skill_gaps()
    snapshot["rejection_insights"] = compute_rejection_insights(crm_items)
    snapshot["daily_focus"] = compute_daily_focus(snapshot["interviews"], crm_items, snapshot["manual_jobs"])
    snapshot["health_check"] = run_session_health_check()
    snapshot["autoapply_health"] = compute_autoapply_health()
    snapshot["needs_you"] = compute_needs_you()
    snapshot["system_analyzer"] = compute_system_analyzer(snapshot)
    snapshot["naukri360_profiles"] = load_naukri_profiles()
    snapshot["naukri360_report"] = build_profile_audit_report(snapshot["profile"], profile_id="default")
    snapshot["naukri360_reports_by_profile"] = {
        p["id"]: build_profile_audit_report(p, profile_id=p["id"])
        for p in snapshot["naukri360_profiles"]
    }
    disc_file = get_profile_storage_dir("default") / "discovered_jobs.json"
    snapshot["naukri360_discovery"] = json.loads(disc_file.read_text(encoding="utf-8")) if disc_file.exists() else {"funnel": {}, "jobs": []}
    snapshot["naukri360_discovery_by_profile"] = {
        p["id"]: (
            json.loads((get_profile_storage_dir(p["id"]) / "discovered_jobs.json").read_text(encoding="utf-8"))
            if (get_profile_storage_dir(p["id"]) / "discovered_jobs.json").exists()
            else {"funnel": {}, "jobs": []}
        )
        for p in snapshot["naukri360_profiles"]
    }
    snapshot["naukri360_telemetry"] = {
        p["id"]: get_profile_telemetry_summary(p["id"])
        for p in snapshot["naukri360_profiles"]
    }
    snapshot["naukri360_resumes_by_profile"] = {
        p["id"]: list_profile_resumes(p["id"])
        for p in snapshot["naukri360_profiles"]
    }
    return snapshot
