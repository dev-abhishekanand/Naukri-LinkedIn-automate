"""Filesystem paths and constants shared by the dashboard."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR = DATA_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

PROFILE_PATH = ROOT_DIR / "profile.yaml"
DIST_DIR = ROOT_DIR / "frontend" / "dist"
SESSIONS_DIR = ROOT_DIR / "sessions"

MANUAL_JOBS_PATH = DATA_DIR / "manual_apply_jobs.json"
NAUKRI_EXTERNAL_PATH = DATA_DIR / "naukri_external_jobs.json"
APPLIED_JOBS_PATH = DATA_DIR / "applied_jobs.json"
INBOX_PATH = DATA_DIR / "naukri_inbox.json"
RESUME_PATH = ROOT_DIR / "Abhishek_Anand_Resume.pdf"
RESUME_META_PATH = DATA_DIR / "resume_meta.json"
DAILY_TRACKER_PATH = DATA_DIR / "daily_tracker.json"
JOBPITCH_HISTORY_PATH = DATA_DIR / "jobpitch_history.json"
INTERVIEWS_PATH = DATA_DIR / "interviews.json"
INTERVIEW_SCAN_META_PATH = DATA_DIR / "interview_scan_meta.json"
CRM_OVERRIDES_PATH = DATA_DIR / "crm_overrides.json"
CRM_CUSTOM_PATH = DATA_DIR / "crm_custom_jobs.json"
RESUMES_DIR = ROOT_DIR / "resumes"
RESUME_VARIANTS_PATH = DATA_DIR / "resume_variants.json"
OFFERS_PATH = DATA_DIR / "offers.json"
ATS_WATCHLIST_PATH = DATA_DIR / "ats_watchlist.json"
ATS_JOBS_PATH = DATA_DIR / "ats_radar_jobs.json"
CONTACTS_PATH = DATA_DIR / "contacts.json"
FREELANCE_LEADS_PATH = DATA_DIR / "freelance_leads.json"
FREELANCE_TASKS_PATH = DATA_DIR / "freelance_tasks.json"
FREELANCE_CHANNELS_PATH = DATA_DIR / "freelance_channels.json"
FREELANCE_PORTFOLIO_PATH = DATA_DIR / "freelance_portfolio.json"
FREELANCE_REMOTE_PATH = DATA_DIR / "freelance_remote_jobs.json"
SCHEDULER_STATE_PATH = DATA_DIR / "scheduler_state.json"
ENV_PATH = ROOT_DIR / ".env"

LI_MANUAL_PATH = DATA_DIR / "linkedin_manual_jobs.json"
LI_APPLIED_PATH = DATA_DIR / "linkedin_applied_jobs.json"
LI_TRACKER_PATH = DATA_DIR / "linkedin_daily_tracker.json"

INSTAHYRE_MANUAL_PATH = DATA_DIR / "instahyre_manual_jobs.json"
INSTAHYRE_APPLIED_PATH = DATA_DIR / "instahyre_applied_jobs.json"
INSTAHYRE_TRACKER_PATH = DATA_DIR / "instahyre_daily_tracker.json"

HIRIST_MANUAL_PATH = DATA_DIR / "hirist_manual_jobs.json"
HIRIST_APPLIED_PATH = DATA_DIR / "hirist_applied_jobs.json"
HIRIST_TRACKER_PATH = DATA_DIR / "hirist_daily_tracker.json"

LEARNED_ANSWERS_PATH = DATA_DIR / "learned_answers.json"
PENDING_QUESTIONS_PATH = DATA_DIR / "pending_questions.json"
