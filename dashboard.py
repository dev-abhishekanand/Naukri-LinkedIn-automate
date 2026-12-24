"""Morning Optimizer Dashboard - entry point.

The implementation lives in the ``dashboard_lib`` package:
  constants  - paths / shared constants
  state      - process-wide runtime state
  profile    - profile.yaml + .env lookup
  storage    - JSON storage, daily tracker, manual queue, learned answers
  digest     - morning digest
  interviews - Gmail interview/assessment scan
  crm        - unified CRM + funnel analytics
  analytics  - scoring, ghost-job detection, company prep, skill gaps, focus
  system     - session health, backup, system analyzer
  freelance  - portfolio, leads, remote boards
  telegram   - Telegram channel scan / login
  ats        - ATS radar
  jobpitch   - job pitch analyzer
  mock_interview - mock interview turns
  processes  - managed subprocess runner
  scheduler  - IST slot scheduler
  snapshot   - /api/status snapshot builder
  routes/*   - POST route mixins grouped by domain
  server     - HTTP Handler + serve()

All original public names are re-exported here for backward compatibility.
"""

from dashboard_lib.constants import (
    ROOT_DIR,
    DATA_DIR,
    LOGS_DIR,
    PROFILE_PATH,
    DIST_DIR,
    SESSIONS_DIR,
    MANUAL_JOBS_PATH,
    NAUKRI_EXTERNAL_PATH,
    APPLIED_JOBS_PATH,
    INBOX_PATH,
    RESUME_PATH,
    RESUME_META_PATH,
    DAILY_TRACKER_PATH,
    JOBPITCH_HISTORY_PATH,
    INTERVIEWS_PATH,
    INTERVIEW_SCAN_META_PATH,
    CRM_OVERRIDES_PATH,
    CRM_CUSTOM_PATH,
    RESUMES_DIR,
    RESUME_VARIANTS_PATH,
    OFFERS_PATH,
    ATS_WATCHLIST_PATH,
    ATS_JOBS_PATH,
    CONTACTS_PATH,
    FREELANCE_LEADS_PATH,
    FREELANCE_TASKS_PATH,
    FREELANCE_CHANNELS_PATH,
    FREELANCE_PORTFOLIO_PATH,
    FREELANCE_REMOTE_PATH,
    SCHEDULER_STATE_PATH,
    ENV_PATH,
    LI_MANUAL_PATH,
    LI_APPLIED_PATH,
    LI_TRACKER_PATH,
    INSTAHYRE_MANUAL_PATH,
    INSTAHYRE_APPLIED_PATH,
    INSTAHYRE_TRACKER_PATH,
    HIRIST_MANUAL_PATH,
    HIRIST_APPLIED_PATH,
    HIRIST_TRACKER_PATH,
    LEARNED_ANSWERS_PATH,
    PENDING_QUESTIONS_PATH,
)

from dashboard_lib.state import (
    state_lock,
    run_state,
    scheduler_state,
    tg_login_state,
    active_proc_ref,
)

from dashboard_lib.profile import load_profile, save_profile, _get_env_or_profile, get_gemini_key
from dashboard_lib.storage import get_active_resume_path, load_json_list, load_manual_jobs, remove_manual_job, load_daily_tracker, bump_manual_applied, load_learned_answers, save_learned_answer
from dashboard_lib.digest import create_gmail_draft, send_morning_digest
from dashboard_lib.interviews import load_interview_scan_meta, _decode_mime_header, _extract_email_body, _fallback_classify_interview_email, reanalyze_existing_interviews, _classify_interview_email, scan_gmail_interviews
from dashboard_lib.crm import _load_crm_overrides, _save_crm_overrides, _norm_company, build_unified_crm, compute_funnel_analytics
from dashboard_lib.analytics import generate_company_prep, calculate_indian_ctc, score_ghost_job, classify_company_type, annotate_manual_jobs, compute_skill_gaps, compute_rejection_insights, compute_daily_focus
from dashboard_lib.system import run_session_health_check, build_backup_zip_bytes, compute_system_analyzer, compute_autoapply_health
from dashboard_lib.freelance import load_freelance_portfolio, render_portfolio_html, build_freelance_smart_plan, analyze_freelance_lead, scan_remote_freelance_boards
from dashboard_lib.telegram import _extract_telegram_msg_links, scan_telegram_channels, tg_send_code, tg_verify_code, tg_list_dialogs
from dashboard_lib.ats import load_ats_watchlist, scan_ats_radar
from dashboard_lib.jobpitch import extract_resume_text, _extract_apply_url, _finalize_job_pitch_action, _offline_job_pitch_fallback, _call_groq_job_pitch, analyze_job_pitch
from dashboard_lib.mock_interview import run_mock_interview_turn
from dashboard_lib.processes import stop_subprocess, run_subprocess
from dashboard_lib.scheduler import _load_completed_slots, _mark_slot_completed, scheduler_loop
from dashboard_lib.ats import DEFAULT_ATS_WATCHLIST
from dashboard_lib.snapshot import build_status_snapshot
from dashboard_lib.server import Handler, serve

# Backward-compatible optimizer re-exports (dashboard.py imported these pre-split).
from optimizer.naukri360 import (
    add_naukri_profile,
    apply_live_profile_overhaul,
    build_profile_audit_report,
    capture_profile_audit_snapshot,
    connect_profile_naukri_session,
    discover_naukri_jobs_for_profile,
    fetch_naukri_performance_telemetry,
    get_profile_storage_dir,
    get_profile_telemetry_summary,
    list_profile_resumes,
    load_naukri_profiles,
    refresh_profile_resume_only,
    run_3day_overhaul_check,
    run_all_profiles_auto_apply,
    run_naukri360_auto_apply,
    save_naukri_profiles,
    score_job_0_100,
    tailor_resume_for_job,
    upload_profile_resume,
)


if __name__ == "__main__":
    serve()
