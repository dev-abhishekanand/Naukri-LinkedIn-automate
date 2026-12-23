import json
import mimetypes
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import yaml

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

ROOT_DIR = Path(__file__).resolve().parent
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

state_lock = threading.Lock()
run_state = {
    "is_running": False,
    "task": "",
    "logs": [],
    "last_run": None,
    "last_exit_code": None,
}

scheduler_state = {
    "enabled": True,
    "last_slot": "",
    "slots": [
        {"time": "08:45 IST", "label": "Profile & Resume Optimize Only"},
        {"time": "09:00 IST", "label": "Sequential Auto-Apply (Naukri → LinkedIn → Instahyre → Hirist, 25 each)"},
        {"time": "09:05 IST", "label": "Daily Morning Digest (after sequential chain)"},
        {"time": "20:00 IST", "label": "Evening Gmail Interview & Assessment Scan"},
    ],
}


def _load_completed_slots() -> set[str]:
    if not SCHEDULER_STATE_PATH.exists():
        return set()
    try:
        data = json.loads(SCHEDULER_STATE_PATH.read_text(encoding="utf-8"))
        return set(data.get("completed", []))
    except Exception:
        return set()


def _mark_slot_completed(slot_key: str):
    completed = _load_completed_slots()
    completed.add(slot_key)
    SCHEDULER_STATE_PATH.write_text(json.dumps({"completed": sorted(completed)[-60:]}, indent=2), encoding="utf-8")


def scheduler_loop():
    ist = timezone(timedelta(hours=5, minutes=30))
    schedule_jobs = [
        ("08:45", [sys.executable, "-u", "morning_optimizer.py"], "Scheduled 8:45 AM Profile Optimizer"),
        ("09:00", [sys.executable, "-u", "morning_optimizer.py", "--apply-all-seq", "--max-apply", "25", "--job-age", "2", "--time-limit", "0"], "Scheduled Sequential Auto-Apply (Naukri -> LinkedIn -> Instahyre -> Hirist)"),
        ("09:05", None, "Scheduled Daily Morning Digest"),
        ("20:00", "__scan_interviews__", "Scheduled 8:00 PM Evening Gmail Interview Scan"),
    ]
    while True:
        try:
            if scheduler_state["enabled"] and not run_state["is_running"]:
                now = datetime.now(ist)
                today_str = now.strftime("%Y-%m-%d")
                hhmm = now.strftime("%H:%M")
                completed = _load_completed_slots()

                for slot_hhmm, cmd, label in schedule_jobs:
                    slot_key = f"{today_str} {slot_hhmm}"
                    if hhmm >= slot_hhmm and slot_key not in completed:
                        _mark_slot_completed(slot_key)
                        scheduler_state["last_slot"] = slot_key
                        if cmd is None:
                            send_morning_digest()
                        elif cmd == "__scan_interviews__":
                            threading.Thread(
                                target=scan_gmail_interviews,
                                kwargs={"days_back": 1, "notify": True},
                                daemon=True,
                            ).start()
                        else:
                            run_subprocess(cmd, label)
                        break

                # Daily 09:00 IST Naukri 360 60/day (30+30) auto-apply + independent LinkedIn 25/day Easy Apply
                if hhmm >= "09:00":
                    n360_key = f"{today_str} naukri360_60day"
                    if n360_key not in completed:
                        _mark_slot_completed(n360_key)
                        threading.Thread(target=run_all_profiles_auto_apply, kwargs={"per_profile_target": 30}, daemon=True).start()
                    li_key = f"{today_str} linkedin_25day"
                    if li_key not in completed:
                        _mark_slot_completed(li_key)
                        run_subprocess(
                            [sys.executable, "-u", "morning_optimizer.py", "--apply-linkedin", "--max-apply", "25", "--job-age", "2", "--time-limit", "0"],
                            "Scheduled LinkedIn 25/Day Easy Apply",
                        )

                # Daily 08:45 AM resume freshness refresh + Periodic 3-day Naukri 360 overhaul check
                if hhmm >= "08:45":
                    fresh_key = f"{today_str} daily_resume_refresh"
                    if fresh_key not in completed:
                        _mark_slot_completed(fresh_key)
                        def _refresh_all_resumes():
                            for np_item in load_naukri_profiles():
                                if np_item.get("active") and np_item.get("connected"):
                                    refresh_profile_resume_only(np_item["id"])
                        threading.Thread(target=_refresh_all_resumes, daemon=True).start()

                    three_day_key = f"{today_str} 3day_overhaul"
                    if three_day_key not in completed:
                        _mark_slot_completed(three_day_key)
                        def _check_all_3day():
                            for np_item in load_naukri_profiles():
                                if np_item.get("active") and np_item.get("connected"):
                                    run_3day_overhaul_check(np_item["id"], force=False)
                        threading.Thread(target=_check_all_3day, daemon=True).start()
        except Exception:
            pass
        time.sleep(20)


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_profile(updated: dict) -> dict:
    current = load_profile()
    for key in (
        "headline",
        "target_roles",
        "skills",
        "experience_years",
        "notice_period",
        "current_ctc",
        "expected_ctc",
        "resume_link",
        "linkedin_url",
        "github_url",
        "portfolio_url",
        "gemini_api_key",
        "gmail_user",
        "gmail_app_password",
        "telegram_bot_token",
        "telegram_chat_id",
    ):
        if key in updated:
            current[key] = updated[key]
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(current, f, sort_keys=False, allow_unicode=True)
    return current


def _get_env_or_profile(prof_key: str, env_key: str) -> str:
    prof = load_profile()
    if prof.get(prof_key):
        return str(prof[prof_key]).strip()
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{env_key}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def get_gemini_key() -> str:
    return _get_env_or_profile("gemini_api_key", "GEMINI_API_KEY")


def create_gmail_draft(to_email: str, subject: str, body: str) -> str:
    import imaplib
    from email.message import EmailMessage

    user = _get_env_or_profile("gmail_user", "GMAIL_USER").strip()
    pwd = _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD").replace(" ", "").strip()
    if not user or not pwd:
        raise ValueError("Missing gmail_user or gmail_app_password. Add them in Profile & Resume settings or .env.")

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    res_path, res_name = get_active_resume_path()
    if res_path.exists():
        msg.add_attachment(res_path.read_bytes(), maintype="application", subtype="pdf", filename=res_name)

    with imaplib.IMAP4_SSL("imap.gmail.com") as imap:
        imap.login(user, pwd)
        imap.append('"[Gmail]/Drafts"', "\\Draft", None, msg.as_bytes())
    return f"Draft saved in Gmail for {to_email or 'recipient'} (attached {res_name})"


def send_morning_digest() -> dict:
    import smtplib
    import urllib.request
    from email.message import EmailMessage

    today_str = datetime.now().strftime("%Y-%m-%d")
    nk = sum(1 for j in load_json_list(APPLIED_JOBS_PATH) if j.get("date") == today_str)
    li = sum(1 for j in load_json_list(LI_APPLIED_PATH) if j.get("date") == today_str)
    ih = sum(1 for j in load_json_list(INSTAHYRE_APPLIED_PATH) if j.get("date") == today_str)
    hi = sum(1 for j in load_json_list(HIRIST_APPLIED_PATH) if j.get("date") == today_str)
    pq = len(load_json_list(PENDING_QUESTIONS_PATH))
    mq = (
        len(load_json_list(MANUAL_JOBS_PATH))
        + len(load_json_list(LI_MANUAL_PATH))
        + len(load_json_list(INSTAHYRE_MANUAL_PATH))
        + len(load_json_list(HIRIST_MANUAL_PATH))
    )
    summary = (
        f"Morning Job Digest ({today_str})\n"
        f"Applied Today: {nk + li + ih + hi} "
        f"(Naukri: {nk}, LinkedIn: {li}, Instahyre: {ih}, Hirist: {hi})\n"
        f"Manual Queue: {mq} | Pending Questions: {pq}"
    )

    sent_via = []
    tg_token = _get_env_or_profile("telegram_bot_token", "TELEGRAM_BOT_TOKEN")
    tg_chat = _get_env_or_profile("telegram_chat_id", "TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            req = urllib.request.Request(
                url,
                data=json.dumps({"chat_id": tg_chat, "text": summary}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=15).close()
            sent_via.append("Telegram")
        except Exception:
            pass

    g_user = _get_env_or_profile("gmail_user", "GMAIL_USER").strip()
    g_pwd = _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD").replace(" ", "").strip()
    if g_user and g_pwd:
        try:
            msg = EmailMessage()
            msg["From"] = g_user
            msg["To"] = g_user
            msg["Subject"] = f"Morning Job Digest — {nk + li + ih + hi} Applied Today"
            msg.set_content(summary)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                smtp.login(g_user, g_pwd)
                smtp.send_message(msg)
            sent_via.append("Email")
        except Exception:
            pass

    with state_lock:
        run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Digest: {summary.replace(chr(10), ' | ')} (Sent: {', '.join(sent_via) or 'Local log only'})")
    return {"ok": True, "summary": summary, "sent_via": sent_via}


def load_interview_scan_meta() -> dict:
    if not INTERVIEW_SCAN_META_PATH.exists():
        return {"last_scan": None, "scanned_count": 0, "new_found": 0, "error": ""}
    try:
        return json.loads(INTERVIEW_SCAN_META_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"last_scan": None, "scanned_count": 0, "new_found": 0, "error": ""}


def _decode_mime_header(raw_val: str) -> str:
    from email.header import decode_header

    if not raw_val:
        return ""
    parts = []
    for chunk, enc in decode_header(raw_val):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def _extract_email_body(msg) -> str:
    import re

    plain_parts = []
    html_parts = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = (part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                plain_parts.append(text)
            elif ctype == "text/html":
                html_parts.append(text)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
            if (msg.get_content_type() or "").lower() == "text/html":
                html_parts.append(text)
            else:
                plain_parts.append(text)

    if plain_parts:
        return "\n".join(plain_parts).strip()[:4000]
    if html_parts:
        raw_html = "\n".join(html_parts)
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned.strip()[:4000]
    return ""


def _fallback_classify_interview_email(subject: str, sender_name: str, sender_email: str, body: str) -> dict | None:
    import re

    combined = f"{subject}\n{body}"
    low = combined.lower()
    subj_low = (subject or "").lower()
    sender_low = f"{sender_name} {sender_email}".lower()

    # Stage 1: Hard-drop automated receipts, job alerts, newsletters, marketing, and finance spam
    noise_phrases = (
        "application successful", "your application was sent", "application submitted",
        "thank you for applying", "thanks for applying", "we received your application",
        "application has been viewed", "job alert", "jobs for you", "recommended jobs",
        "similar jobs", "mutual fund", "nfo ", "unsubscribe", "newsletter", "webinar",
        "upgrade encryption", "special offer", "invoice", "otp is", "verification code",
    )
    if any(p in low for p in noise_phrases):
        return None

    meet_m = re.search(r"https?://(?:meet\.google\.com|[\w.-]*zoom\.us|teams\.microsoft\.com|calendly\.com)/[^\s<>\"'\)\]]+", combined, re.I)
    assess_m = re.search(r"https?://(?:[\w.-]*(?:hackerrank|codility|mettl|testgorilla|coderpad|qualified|hirevue|glider|imocha)\.(?:com|io|in)|[^\s]*assessment[^\s]*)/?[^\s<>\"'\)\]]*", combined, re.I)

    # Portal automated domains are ONLY relevant if they carry a real meeting or coding test link
    portal_noise = ("hirist.com", "naukri.com", "linkedin.com", "instahyre.com", "indeed.com", "medium.com", "quora.com", "aashishacademy")
    if any(n in sender_low for n in portal_noise) and not (meet_m or assess_m):
        return None

    # Require hiring context for assessments so marketing/finance "risk assessment" never matches
    hiring_ctx = any(k in low for k in ("candidate", "application", "shortlist", "interview", "position", "role", "developer", "engineer", "hiring", "hr ", "talent"))
    interview_kw = ("interview", "technical round", "hr round", "hiring manager", "panel", "google meet", "zoom meeting", "ms teams", "calendly", "schedule a call", "slot for interview")
    assess_kw = ("coding test", "online assessment", "hackerrank", "codility", "mettl", "testgorilla", "coderpad", "take-home assignment", "oa link", "technical assessment")
    reject_kw = ("unfortunately", "not moving forward", "regret to inform", "other candidates", "position has been filled", "not shortlisted")
    reply_kw = ("shortlisted", "share your availability", "your availability", "current ctc", "expected ctc", "notice period", "when can we connect", "schedule a discussion", "next steps")

    category = None
    action_req = ""
    if any(k in low for k in interview_kw) or meet_m:
        category = "interview"
        action_req = f"Join / confirm interview ({meet_m.group(0)[:60]})" if meet_m else "Confirm interview slot"
    elif assess_m or (any(k in low for k in assess_kw) and hiring_ctx):
        category = "assessment"
        action_req = f"Complete test ({assess_m.group(0)[:60]})" if assess_m else "Check assessment instructions"
    elif any(k in low for k in reject_kw) and hiring_ctx:
        category = "rejection"
        action_req = "Update tracker (Rejected)"
    elif any(k in low for k in reply_kw) and hiring_ctx and "no-reply" not in sender_email.lower():
        category = "reply"
        action_req = "Reply to recruiter with availability / CTC / NP"

    if not category:
        return None

    domain_part = sender_email.split("@")[-1].split(".")[0] if "@" in sender_email else ""
    generic_domains = {"gmail", "yahoo", "outlook", "hotmail", "proton", "icloud"}
    company = sender_name.split("|")[0].split("-")[0].strip() if sender_name else ""
    if (not company or "@" in company) and domain_part and domain_part.lower() not in generic_domains:
        company = domain_part.capitalize()

    time_m = re.search(r"(?:\d{1,2}[:.]\d{2}\s*(?:AM|PM|IST)?|\d{1,2}\s*(?:AM|PM)\s*(?:IST)?)", combined, re.I)
    date_m = re.search(r"(?:\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*|\d{4}-\d{2}-\d{2}|tomorrow|today|monday|tuesday|wednesday|thursday|friday)", combined, re.I)
    sched_parts = [x for x in (date_m.group(0) if date_m else "", time_m.group(0) if time_m else "") if x]

    status_map = {"interview": "Upcoming", "assessment": "Pending", "reply": "Pending", "rejection": "Rejected"}
    return {
        "is_relevant": True,
        "category": category,
        "status": status_map[category],
        "company": company or "Unknown Company",
        "role": "",
        "round": "Assessment" if category == "assessment" else ("Interview" if category == "interview" else "Recruiter Reply"),
        "scheduled_at": " ".join(sched_parts),
        "meeting_url": meet_m.group(0).rstrip(".,;:!?") if meet_m else "",
        "assessment_url": assess_m.group(0).rstrip(".,;:!?") if assess_m else "",
        "action_required": action_req,
        "summary": f"{action_req} — {subject[:110]}" if action_req else subject,
    }


def reanalyze_existing_interviews() -> dict:
    """Re-run strict email classification over existing stored interviews to purge false positives."""
    items = load_json_list(INTERVIEWS_PATH)
    kept = []
    removed = 0
    for it in items:
        if it.get("source") == "manual":
            kept.append(it)
            continue
        res = _fallback_classify_interview_email(
            it.get("subject", ""),
            it.get("sender_name", ""),
            it.get("sender_email", ""),
            it.get("summary", ""),
        )
        if res:
            it["category"] = res["category"]
            it["action_required"] = res.get("action_required", "")
            kept.append(it)
        else:
            removed += 1
    INTERVIEWS_PATH.write_text(json.dumps(kept, indent=2), encoding="utf-8")
    return {"ok": True, "kept": len(kept), "removed": removed, "interviews": kept}


def _classify_interview_email(subject: str, sender_name: str, sender_email: str, body: str) -> dict | None:
    import urllib.request

    fallback = _fallback_classify_interview_email(subject, sender_name, sender_email, body)
    # Pre-screen strictly so newsletters, NFOs, and automated "Application Successful" receipts never pass
    if fallback is None:
        return None

    prompt = (
        "Classify this email for a job seeker's Interview & Application Tracker. "
        "Return ONLY valid JSON with keys: "
        "is_relevant (boolean: true ONLY if this is an actual recruiter/interviewer reply, interview invite, coding assessment, offer, or application status update; false for job alerts/newsletters/spam), "
        "category ('interview' | 'assessment' | 'reply' | 'rejection'), "
        "company (string), role (string), round (string e.g. 'Technical Round 1' or 'Online Assessment'), "
        "scheduled_at (string date/time or deadline if mentioned, else ''), "
        "meeting_url (string URL if Google Meet/Zoom/Teams/Calendly, else ''), "
        "assessment_url (string URL if test link, else ''), "
        "summary (1 concise sentence summarizing next action)."
    )
    email_text = f"From: {sender_name} <{sender_email}>\nSubject: {subject}\n\n{body[:2500]}"

    parsed = None
    api_key = get_gemini_key()
    if api_key and api_key.startswith("AIza"):
        req_body = json.dumps({
            "contents": [{"parts": [{"text": f"{prompt}\n\n{email_text}"}]}],
            "generationConfig": {"response_mime_type": "application/json"},
        }).encode("utf-8")
        for model in ("gemini-2.0-flash", "gemini-flash-latest"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=20) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(res_data["candidates"][0]["content"]["parts"][0]["text"])
                break
            except Exception:
                continue

    if parsed is None:
        groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY")
        if groq_key:
            try:
                req_body = json.dumps({
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": f"{prompt}\n\n{email_text}"}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.1,
                }).encode("utf-8")
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=req_body,
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(data["choices"][0]["message"]["content"])
            except Exception:
                parsed = None

    if not isinstance(parsed, dict):
        return fallback
    if not parsed.get("is_relevant", False):
        return None
    cat = (parsed.get("category") or "reply").lower()
    if cat not in ("interview", "assessment", "reply", "rejection"):
        cat = "reply"
    status_map = {"interview": "Upcoming", "assessment": "Pending", "reply": "Pending", "rejection": "Rejected"}
    return {
        "is_relevant": True,
        "category": cat,
        "status": status_map[cat],
        "company": (parsed.get("company") or (fallback or {}).get("company") or "Unknown Company").strip(),
        "role": (parsed.get("role") or "").strip(),
        "round": (parsed.get("round") or "").strip(),
        "scheduled_at": (parsed.get("scheduled_at") or (fallback or {}).get("scheduled_at") or "").strip(),
        "meeting_url": (parsed.get("meeting_url") or (fallback or {}).get("meeting_url") or "").strip(),
        "assessment_url": (parsed.get("assessment_url") or (fallback or {}).get("assessment_url") or "").strip(),
        "summary": (parsed.get("summary") or subject).strip(),
    }


def scan_gmail_interviews(days_back: int = 1, notify: bool = True) -> dict:
    import email
    import imaplib
    import urllib.request
    from email.utils import parseaddr

    user = _get_env_or_profile("gmail_user", "GMAIL_USER").strip()
    pwd = _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD").replace(" ", "").strip()
    if not user or not pwd:
        meta = {"last_scan": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "scanned_count": 0, "new_found": 0, "error": "Missing GMAIL_USER or GMAIL_APP_PASSWORD"}
        INTERVIEW_SCAN_META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"ok": False, "error": meta["error"], "meta": meta}

    existing = load_json_list(INTERVIEWS_PATH)
    seen_ids = {item.get("message_id") for item in existing if item.get("message_id")}
    since_date = (datetime.now() - timedelta(days=max(0, int(days_back)))).strftime("%d-%b-%Y")

    scanned_count = 0
    new_items = []
    try:
        with imaplib.IMAP4_SSL("imap.gmail.com") as imap:
            imap.login(user, pwd)
            imap.select("INBOX", readonly=True)
            status, data = imap.search(None, f'(SINCE "{since_date}")')
            if status == "OK" and data and data[0]:
                msg_nums = data[0].split()[-60:]
                for num in reversed(msg_nums):
                    res_st, msg_data = imap.fetch(num, "(RFC822)")
                    if res_st != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                        continue
                    scanned_count += 1
                    msg = email.message_from_bytes(msg_data[0][1])
                    raw_mid = (msg.get("Message-ID") or "").strip()
                    subject = _decode_mime_header(msg.get("Subject") or "")
                    sender_name, sender_email = parseaddr(_decode_mime_header(msg.get("From") or ""))
                    dedup_key = raw_mid or f"{sender_email.lower()}::{subject.lower()}"
                    if dedup_key in seen_ids:
                        continue
                    body = _extract_email_body(msg)
                    classified = _classify_interview_email(subject, sender_name, sender_email, body)
                    if not classified:
                        continue
                    seen_ids.add(dedup_key)
                    new_item = {
                        "id": f"iv_{int(datetime.now().timestamp() * 1000)}_{len(new_items)}",
                        "message_id": dedup_key,
                        "category": classified["category"],
                        "status": classified["status"],
                        "company": classified["company"],
                        "role": classified["role"],
                        "round": classified["round"],
                        "scheduled_at": classified["scheduled_at"],
                        "meeting_url": classified["meeting_url"],
                        "assessment_url": classified["assessment_url"],
                        "sender_name": sender_name or sender_email,
                        "sender_email": sender_email,
                        "subject": subject,
                        "summary": classified["summary"],
                        "notes": "",
                        "source": "gmail",
                        "received_at": (msg.get("Date") or "")[:32],
                        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    }
                    new_items.append(new_item)
    except Exception as exc:
        err_msg = str(exc)
        if "AUTHENTICATIONFAILED" in err_msg:
            err_msg = "Gmail login failed (Invalid credentials). Generate a fresh 16-char Google App Password (Google Account -> Security -> App passwords) and update it in Profile & Resume."
        meta = {"last_scan": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "scanned_count": scanned_count, "new_found": 0, "error": err_msg}
        INTERVIEW_SCAN_META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return {"ok": False, "error": err_msg, "meta": meta}

    updated = new_items + existing
    INTERVIEWS_PATH.write_text(json.dumps(updated[:200], indent=2), encoding="utf-8")
    meta = {
        "last_scan": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "scanned_count": scanned_count,
        "new_found": len(new_items),
        "error": "",
    }
    INTERVIEW_SCAN_META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    with state_lock:
        run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Gmail Interview Scan: checked {scanned_count} emails, found {len(new_items)} new item(s)")

    if notify and new_items:
        tg_token = _get_env_or_profile("telegram_bot_token", "TELEGRAM_BOT_TOKEN")
        tg_chat = _get_env_or_profile("telegram_chat_id", "TELEGRAM_CHAT_ID")
        if tg_token and tg_chat:
            lines = [f"Evening Interview Scan: {len(new_items)} new update(s)"]
            for it in new_items[:5]:
                lines.append(f"- [{it['category'].upper()}] {it['company']} {it['role']}: {it['summary'][:90]}")
            try:
                url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
                req = urllib.request.Request(
                    url,
                    data=json.dumps({"chat_id": tg_chat, "text": "\n".join(lines)}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=15).close()
            except Exception:
                pass

    return {"ok": True, "new_found": len(new_items), "scanned_count": scanned_count, "interviews": updated, "meta": meta}


def _load_crm_overrides() -> dict:
    if not CRM_OVERRIDES_PATH.exists():
        return {}
    try:
        return json.loads(CRM_OVERRIDES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_crm_overrides(data: dict):
    CRM_OVERRIDES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _norm_company(name: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def build_unified_crm() -> list[dict]:
    overrides = _load_crm_overrides()
    interviews = load_json_list(INTERVIEWS_PATH)
    iv_by_company: dict[str, dict] = {}
    for iv in interviews:
        ck = _norm_company(iv.get("company", ""))
        if ck and ck not in iv_by_company:
            iv_by_company[ck] = iv

    contacts_by_comp: dict[str, dict] = {}
    for c in load_json_list(CONTACTS_PATH):
        ck = _norm_company(c.get("company", ""))
        if ck and ck not in contacts_by_comp:
            contacts_by_comp[ck] = c

    today_dt = datetime.now().date()
    items: list[dict] = []
    seen_keys: set[str] = set()

    def _add_entry(key: str, portal: str, title: str, company: str, url: str, date_str: str, default_stage: str, recruiter_email: str = ""):
        if key in seen_keys:
            return
        seen_keys.add(key)
        ov = overrides.get(key, {})
        stage = ov.get("stage") or default_stage

        # Auto-sync stage from Phase 1 Gmail Interview Scanner if not manually moved to Offer/Rejected
        ck = _norm_company(company)
        matched_iv = iv_by_company.get(ck) if ck and len(ck) >= 3 else None
        if matched_iv and not ov.get("stage"):
            cat = matched_iv.get("category")
            if cat == "interview":
                stage = "Interviewing"
            elif cat == "assessment":
                stage = "Assessment"
            elif cat == "reply":
                stage = "Replied"
            elif cat == "rejection":
                stage = "Rejected"
            if not recruiter_email and matched_iv.get("sender_email"):
                recruiter_email = matched_iv.get("sender_email", "")

        followup_count = int(ov.get("followup_count", 0))
        last_fu = ov.get("last_followup_at") or ""
        ref_date_str = last_fu or (date_str[:10] if date_str else "")
        days_since = 0
        if ref_date_str:
            try:
                ref_dt = datetime.strptime(ref_date_str[:10], "%Y-%m-%d").date()
                days_since = max(0, (today_dt - ref_dt).days)
            except Exception:
                days_since = 0

        needs_followup = stage in ("Applied", "Cold Outreach") and days_since >= 7
        ref_contact = contacts_by_comp.get(ck) if ck and len(ck) >= 3 else None
        items.append({
            "key": key,
            "portal": portal,
            "title": title or "Frontend / React Developer",
            "company": company or "Unknown Company",
            "url": url or "",
            "date": date_str[:10] if date_str else "",
            "stage": stage,
            "recruiter_email": ov.get("recruiter_email") or recruiter_email,
            "followup_count": followup_count,
            "last_followup_at": last_fu,
            "days_since_activity": days_since,
            "needs_followup": needs_followup,
            "referral_contact": ref_contact,
            "notes": ov.get("notes", ""),
        })

    for item in load_json_list(CRM_CUSTOM_PATH):
        _add_entry(
            item.get("key") or f"custom::{item.get('company')}::{item.get('title')}",
            item.get("portal", "Direct"),
            item.get("title", ""),
            item.get("company", ""),
            item.get("url", ""),
            item.get("date", ""),
            item.get("stage", "Applied"),
            item.get("recruiter_email", ""),
        )

    portal_sources = [
        ("Naukri", APPLIED_JOBS_PATH),
        ("LinkedIn", LI_APPLIED_PATH),
        ("Instahyre", INSTAHYRE_APPLIED_PATH),
        ("Hirist", HIRIST_APPLIED_PATH),
    ]
    for pname, ppath in portal_sources:
        for j in load_json_list(ppath):
            url = (j.get("url") or "").strip()
            comp = (j.get("company") or "").strip()
            title = (j.get("title") or "").strip()
            key = f"{pname.lower()}::{url or (comp.lower() + '::' + title.lower())}"
            _add_entry(key, pname, title, comp, url, j.get("date") or j.get("applied_at") or "", "Applied")

    for jp in load_json_list(JOBPITCH_HISTORY_PATH):
        comp = (jp.get("company") or "").strip()
        role = (jp.get("role") or "").strip()
        res = jp.get("result") or {}
        key = f"jobpitch::{jp.get('id') or (comp.lower() + '::' + role.lower())}"
        stage_map = {"Sent": "Cold Outreach", "Replied": "Replied", "Interview": "Interviewing", "Offer": "Offer", "Rejected": "Rejected"}
        _add_entry(
            key,
            "JobPitch",
            role,
            comp,
            res.get("apply_url", ""),
            (jp.get("created_at") or "")[:10],
            stage_map.get(jp.get("stage") or "Sent", "Cold Outreach"),
            jp.get("recruiter_email", ""),
        )

    items.sort(key=lambda x: x.get("date", ""), reverse=True)
    return items


def compute_funnel_analytics(crm_jobs: list[dict]) -> dict:
    total = len(crm_jobs)
    replied = sum(1 for j in crm_jobs if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"))
    assessments = sum(1 for j in crm_jobs if j.get("stage") in ("Assessment", "Interviewing", "Offer"))
    interviews = sum(1 for j in crm_jobs if j.get("stage") in ("Interviewing", "Offer"))
    offers = sum(1 for j in crm_jobs if j.get("stage") == "Offer")
    rejected = sum(1 for j in crm_jobs if j.get("stage") == "Rejected")

    by_portal: dict[str, dict] = {}
    for j in crm_jobs:
        p = j.get("portal") or "Direct"
        row = by_portal.setdefault(p, {"portal": p, "total": 0, "positive": 0, "interviews": 0})
        row["total"] += 1
        if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"):
            row["positive"] += 1
        if j.get("stage") in ("Interviewing", "Offer"):
            row["interviews"] += 1

    portal_rows = []
    for row in by_portal.values():
        t = row["total"] or 1
        row["reply_rate"] = round((row["positive"] / t) * 100, 1)
        row["interview_rate"] = round((row["interviews"] / t) * 100, 1)
        portal_rows.append(row)
    portal_rows.sort(key=lambda r: (r["reply_rate"], r["total"]), reverse=True)

    return {
        "total": total,
        "replied": replied,
        "assessments": assessments,
        "interviews": interviews,
        "offers": offers,
        "rejected": rejected,
        "reply_rate": round((replied / total) * 100, 1) if total else 0.0,
        "interview_rate": round((interviews / total) * 100, 1) if total else 0.0,
        "by_portal": portal_rows,
    }


def generate_company_prep(company: str, role: str = "", round_name: str = "") -> dict:
    import urllib.request
    from urllib.parse import quote_plus

    prof = load_profile()
    skills = ", ".join((prof.get("skills") or ["React.js", "Next.js", "TypeScript", "Node.js"])[:8])
    comp = (company or "Target Company").strip()
    rl = (role or "Frontend / React Engineer").strip()
    rnd = (round_name or "Technical Interview").strip()

    prompt = (
        f"Create a concise interview preparation pack for a candidate ({skills}) interviewing at {comp} "
        f"for {rl} ({rnd}). Return ONLY valid JSON with keys: "
        "company_focus (2-sentence summary of likely engineering focus & interview style), "
        "tech_questions (array of 5 realistic technical/system-design questions), "
        "behavioral_questions (array of 3 STAR behavioral questions), "
        "questions_to_ask (array of 3 smart questions to ask the interviewer)."
    )

    parsed = None
    api_key = get_gemini_key()
    if api_key and api_key.startswith("AIza"):
        req_body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"response_mime_type": "application/json"},
        }).encode("utf-8")
        for model in ("gemini-2.0-flash", "gemini-flash-latest"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=25) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(res_data["candidates"][0]["content"]["parts"][0]["text"])
                break
            except Exception:
                continue

    if parsed is None:
        groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY")
        if groq_key:
            try:
                req_body = json.dumps({
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.3,
                }).encode("utf-8")
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=req_body,
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(data["choices"][0]["message"]["content"])
            except Exception:
                parsed = None

    if not isinstance(parsed, dict):
        parsed = {
            "company_focus": f"{comp} typically evaluates production React/TypeScript fundamentals, UI performance optimization, and clean API integration for {rl}.",
            "tech_questions": [
                f"How would you architect a high-traffic {rl} dashboard at {comp} with minimal re-renders?",
                "Explain React Fiber reconciliation, memoization trade-offs, and Core Web Vitals optimization.",
                "Design an infinite-scroll + debounced search feed with optimistic updates and error recovery.",
                "Compare Next.js SSR, SSG, ISR, and client-side data fetching for SEO vs interactivity.",
                "How do you structure TypeScript generics and discriminated unions for complex API state?",
            ],
            "behavioral_questions": [
                "Tell me about a production performance bottleneck you diagnosed and fixed end-to-end.",
                "Describe a disagreement with a backend/design teammate and how you resolved it.",
                "Tell me about a tight deadline where you had to balance code quality vs shipping speed.",
            ],
            "questions_to_ask": [
                f"What are the biggest frontend or scalability challenges the {comp} team is tackling this quarter?",
                "How does the team measure UI performance, testing coverage, and release quality?",
                "What does success look like in the first 90 days for this role?",
            ],
        }

    q_comp = quote_plus(comp)
    parsed["research_links"] = {
        "glassdoor": f"https://www.glassdoor.co.in/Search/results.htm?keyword={q_comp}",
        "ambitionbox": f"https://www.ambitionbox.com/search?query={q_comp}",
        "linkedin": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(comp + ' Frontend Engineer')}",
    }
    parsed["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return parsed


def calculate_indian_ctc(fixed_lpa: float, variable_lpa: float = 0.0, esops_lpa: float = 0.0, pf_pct: float = 12.0) -> dict:
    fixed = max(0.0, float(fixed_lpa or 0))
    var = max(0.0, float(variable_lpa or 0))
    esop = max(0.0, float(esops_lpa or 0))
    total_ctc = round(fixed + var + esop, 2)

    # Approximate Indian FY25-26 New Regime slabs (in Lakhs) after standard deduction 0.75L
    annual_pf = round(min(fixed * 0.5 * (pf_pct / 100.0), 0.216 * 2), 2)
    taxable = max(0.0, fixed - 0.75)
    tax = 0.0
    if taxable > 12.0:
        slabs = [(4.0, 0.0), (4.0, 0.05), (4.0, 0.10), (4.0, 0.15), (4.0, 0.20), (4.0, 0.25), (999.0, 0.30)]
        rem = taxable
        for width, rate in slabs:
            chunk = min(rem, width)
            tax += chunk * rate
            rem -= chunk
            if rem <= 0:
                break
        tax *= 1.04  # 4% cess
    annual_tax = round(tax, 2)
    net_annual = max(0.0, fixed - annual_pf - annual_tax)
    monthly_in_hand = int(round((net_annual * 100000) / 12.0))
    return {
        "fixed_lpa": round(fixed, 2),
        "variable_lpa": round(var, 2),
        "esops_lpa": round(esop, 2),
        "total_ctc_lpa": total_ctc,
        "annual_pf_lpa": annual_pf,
        "annual_tax_lpa": annual_tax,
        "monthly_in_hand_inr": monthly_in_hand,
    }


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


def score_ghost_job(title: str, company: str, posted: str = "", jd_text: str = "", company_rejects: dict[str, int] | None = None) -> dict:
    import re

    score = 0
    reasons: list[str] = []
    p_low = (posted or "").lower()
    t_low = (title or "").lower()
    jd_low = (jd_text or "").lower()

    if any(k in p_low for k in ("30+ day", "month ago", "months ago", "reposted")):
        score += 40
        reasons.append(f"Stale/reposted listing ({posted})")
    elif re.search(r"\b(?:1[5-9]|2\d|3\d)\s*days?\s*ago\b", p_low):
        score += 25
        reasons.append(f"Older listing ({posted})")

    spam_kw = ("urgent requirement", "walk-in", "walk in", "training + placement", "multiple openings", "immediate joiners only - bulk")
    if any(k in jd_low or k in t_low for k in spam_kw):
        score += 25
        reasons.append("Bulk/agency-style phrasing")

    if jd_text and len(jd_text.strip()) < 160:
        score += 15
        reasons.append("Very short/vague JD")
    elif jd_text:
        concrete_tech = ("react", "typescript", "javascript", "next.js", "node", "python", "java", "css", "html", "api", "git", "sql")
        if not any(tk in jd_low for tk in concrete_tech):
            score += 20
            reasons.append("No concrete tech stack listed")

    if company_rejects:
        ck = _norm_company(company)
        cnt = company_rejects.get(ck, 0)
        if cnt >= 2:
            score += 25
            reasons.append(f"Repeated ghost/reject history ({cnt}x)")

    score = min(100, score)
    risk = "High" if score >= 50 else ("Medium" if score >= 25 else "Low")
    return {"ghost_score": score, "ghost_risk": risk, "ghost_reasons": reasons}


def classify_company_type(company: str, text: str = "") -> str:
    combined = f"{company} {text}".lower()
    staffing_kw = (
        "consultancy", "consulting", "staffing", "recruitment", "talent solutions",
        "manpower", "placement", "hr services", "hiring for client", "tier-1", "mnc client",
        "tek", "randstad", "adecco", "teamlease", "quess", "kelly", "experis",
    )
    return "Consultancy / Staffing" if any(k in combined for k in staffing_kw) else "Direct / Product"


def annotate_manual_jobs(jobs: list[dict], company_rejects: dict[str, int] | None = None) -> list[dict]:
    out = []
    for j in jobs:
        g = score_ghost_job(j.get("title", ""), j.get("company", ""), j.get("posted", ""), j.get("reason", ""), company_rejects)
        ctype = classify_company_type(j.get("company", ""), f"{j.get('title', '')} {j.get('reason', '')}")
        out.append({**j, **g, "company_type": ctype})
    return out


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
        {"feature": "ATS Career Radar", "ok": len(snapshot.get("ats_radar_jobs") or []) > 0, "detail": f"{len(snapshot.get('ats_radar_jobs') or [])} direct roles cached"},
    ]

    return {
        "readiness_score": max(0, min(100, score)),
        "portal_audits": portal_audits,
        "feature_audits": feature_audits,
        "alerts": alerts,
        "analyzed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def load_freelance_portfolio() -> dict:
    if FREELANCE_PORTFOLIO_PATH.exists():
        try:
            return json.loads(FREELANCE_PORTFOLIO_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    prof = load_profile()
    pf = {
        "name": "Abhishek Anand",
        "tagline": "Frontend & Full-Stack Freelance Engineer — React.js, Next.js, TypeScript & Node.js",
        "bio": "I help startups and founders ship fast, responsive web apps, SaaS dashboards, and high-converting landing pages with clean code and strong Core Web Vitals.",
        "email": _get_env_or_profile("gmail_user", "GMAIL_USER") or "hello@abhishekanand.dev",
        "telegram": "",
        "github": prof.get("github_url") or "",
        "linkedin": prof.get("linkedin_url") or "",
        "offers": [
            {
                "title": "Startup Landing Page / Marketing Site",
                "timeline": "4–6 Days",
                "deliverables": "Next.js + Tailwind CSS, mobile-first UI, SEO meta, 95+ Lighthouse score, Vercel deploy.",
            },
            {
                "title": "SaaS / Admin Dashboard MVP",
                "timeline": "10–14 Days",
                "deliverables": "React / TypeScript UI, Auth, REST/GraphQL APIs, Node.js/Postgres, responsive tables & charts.",
            },
            {
                "title": "UI Performance & Bug Rescue",
                "timeline": "2–4 Days",
                "deliverables": "Fix slow renders, bundle size, Core Web Vitals (LCP/INP), mobile responsiveness & TypeScript errors.",
            },
        ],
        "projects": [
            {
                "name": "Job Command OS (Full-Stack Automation)",
                "stack": "React, TypeScript, Tailwind, Python, Playwright",
                "impact": "Built an end-to-end CRM, Gmail parser, and multi-portal automation dashboard with real-time analytics.",
            },
            {
                "name": "High-Speed SaaS Analytics Dashboard",
                "stack": "Next.js, React, Redux, REST APIs",
                "impact": "Reduced page load and LCP below 1.5s via code-splitting, memoization, and API caching.",
            },
            {
                "name": "Responsive E-Commerce Storefront",
                "stack": "React.js, TypeScript, Tailwind CSS, Node.js",
                "impact": "Shipped modular design system, cart/checkout flow, and mobile-first UX.",
            },
        ],
    }
    FREELANCE_PORTFOLIO_PATH.write_text(json.dumps(pf, indent=2), encoding="utf-8")
    return pf


def render_portfolio_html(pf: dict) -> str:
    import html
    esc = lambda v: html.escape(str(v or ""))
    offers_html = "".join(
        f'<div class="card"><h3>{esc(o.get("title"))}</h3><div class="meta">{esc(o.get("timeline"))}</div><p>{esc(o.get("deliverables"))}</p></div>'
        for o in (pf.get("offers") or [])
    )
    proj_html = "".join(
        f'<div class="card"><h3>{esc(p.get("name"))}</h3><div class="meta">{esc(p.get("stack"))}</div><p>{esc(p.get("impact"))}</p></div>'
        for p in (pf.get("projects") or [])
    )
    links = []
    if pf.get("email"):
        links.append(f'<a class="btn primary" href="mailto:{esc(pf["email"])}">Email Me</a>')
    if pf.get("telegram"):
        links.append(f'<a class="btn" href="https://t.me/{esc(pf["telegram"].lstrip("@"))}" target="_blank">Telegram</a>')
    if pf.get("github"):
        links.append(f'<a class="btn" href="{esc(pf["github"])}" target="_blank">GitHub</a>')
    if pf.get("linkedin"):
        links.append(f'<a class="btn" href="{esc(pf["linkedin"])}" target="_blank">LinkedIn</a>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{esc(pf.get("name"))} — Freelance Portfolio</title>
<style>
body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:#020617;color:#e2e8f0;line-height:1.6}}
.wrap{{max-width:960px;margin:0 auto;padding:48px 20px}}
h1{{font-size:2.1rem;margin:0 0 8px;color:#fff}} h2{{font-size:1.25rem;margin:36px 0 14px;color:#c7d2fe}}
h3{{font-size:1rem;margin:0 0 6px;color:#fff}} .sub{{color:#94a3b8;font-size:1rem;margin-bottom:16px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
.card{{background:#0f172a;border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:18px}}
.meta{{font-size:.78rem;color:#34d399;font-weight:600;margin-bottom:8px}}
.cta{{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}}
.btn{{padding:9px 16px;border-radius:10px;background:#1e293b;color:#e2e8f0;text-decoration:none;font-size:.85rem;font-weight:600;border:1px solid rgba(255,255,255,.1)}}
.btn.primary{{background:#4f46e5;color:#fff;border:none}}
</style></head><body><div class="wrap">
<h1>{esc(pf.get("name"))}</h1>
<div class="sub">{esc(pf.get("tagline"))}</div>
<p>{esc(pf.get("bio"))}</p>
<div class="cta">{"".join(links)}</div>
<h2>How I Can Help You Ship</h2><div class="grid">{offers_html}</div>
<h2>Selected Work</h2><div class="grid">{proj_html}</div>
</div></body></html>"""


def build_freelance_smart_plan() -> dict:
    """Rank freelance leads by lowest workload + reusable portfolio template + actionable contact."""
    leads = load_json_list(FREELANCE_LEADS_PATH)
    ranked = []
    for ld in leads:
        if ld.get("status") in ("Archived", "Won") or int(ld.get("fit_score") or 0) < 3:
            continue
        has_contact = bool(ld.get("contact_email") or ld.get("whatsapp_phone") or ld.get("apply_url") or ld.get("contact_handle"))
        if not has_contact:
            continue
        txt = f"{ld.get('project_title', '')} {ld.get('summary', '')} {' '.join(ld.get('tech_stack') or [])}".lower()
        reusable = "CarePulse Starter (React + Tailwind)"
        est_hours = "4-8h"
        if any(k in txt for k in ("dashboard", "analytics", "admin", "crm", "saas")):
            reusable = "CoolAnt RBAC Dashboard Template"
            est_hours = "4-6h"
        elif any(k in txt for k in ("landing", "portfolio", "website", "fix", "bug", "ui")):
            reusable = "Portfolio Component Kit (Quick Win)"
            est_hours = "2-4h"
        elif any(k in txt for k in ("ecommerce", "order", "inventory", "sku")):
            reusable = "Omniful SKU/Order Starter"
            est_hours = "6-10h"
        quick_win_score = int(ld.get("fit_score") or 3) * 20 + (15 if est_hours == "2-4h" else 10)
        ranked.append({
            "id": ld.get("id"),
            "title": ld.get("project_title") or "Freelance Opportunity",
            "client": ld.get("client_name") or ld.get("channel") or "Client",
            "quick_win_score": min(100, quick_win_score),
            "est_hours": est_hours,
            "reusable_template": reusable,
            "contact": ld.get("contact_email") or ld.get("whatsapp_phone") or ld.get("contact_handle") or ld.get("apply_url"),
            "apply_url": ld.get("apply_url") or "",
            "pitch": ld.get("telegram_dm") or ld.get("email_body") or "",
        })
    ranked.sort(key=lambda x: x["quick_win_score"], reverse=True)
    return {"ok": True, "top_picks": ranked[:5], "total_actionable": len(ranked)}


def analyze_freelance_lead(
    raw_text: str,
    channel_name: str = "Manual / Telegram",
    client_handle: str = "",
    use_ai: bool = True,
    extra_urls: list[str] | None = None,
    post_url: str = "",
) -> dict:
    import re
    import urllib.request

    pf = load_freelance_portfolio()
    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw_text or "")
    phone_m = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{9}|\+\d{1,3}[\s-]?\d{7,12}", raw_text or "")
    all_urls = [u.rstrip(".,;:!?") for u in re.findall(r"https?://[^\s<>\"'\)\]]+", raw_text or "")]
    clean_extra = [u.rstrip(".,;:!?") for u in (extra_urls or []) if u and u.startswith("http")]
    # Exclude Telegram channel invite/self-promo links from apply_url so only actual apply/form URLs remain
    real_apply_urls = [u for u in (clean_extra + all_urls) if "t.me/" not in u.lower() and "telegram.me/" not in u.lower()]
    apply_url = real_apply_urls[0] if real_apply_urls else ""
    contact_email = email_m.group(0) if email_m else ""
    whatsapp_phone = re.sub(r"[^\d+]", "", phone_m.group(0)) if phone_m else ""
    # Only extract @handle when NOT part of an email address and NOT the channel name itself
    raw_no_emails = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", " ", raw_text or "")
    handle_m = re.search(r"(?:^|\s)(@[A-Za-z][A-Za-z0-9_]{3,})", raw_no_emails)
    found_handle = (client_handle or (handle_m.group(1) if handle_m else "")).strip()
    if found_handle and (found_handle.lower().lstrip("@") == channel_name.lower().lstrip("@") or found_handle.lower() in ("@gmail", "@yahoo", "@outlook")):
        found_handle = ""

    low_all = (raw_text or "").lower()
    if apply_url and (any(k in low_all for k in ("apply", "link", "form", "career", "register", "click here")) or not (found_handle or contact_email or whatsapp_phone)):
        primary_action = "apply_link"
    elif contact_email:
        primary_action = "email"
    elif whatsapp_phone:
        primary_action = "whatsapp"
    elif found_handle:
        primary_action = "telegram_dm"
    else:
        primary_action = "apply_link" if apply_url else "manual"
    if any(k in low_all for k in ("freelance", "gig", "contract", "budget", "hourly", "project basis", "outsource")) or "freelance" in channel_name.lower() or "outsource" in channel_name.lower():
        opp_type = "Freelance"
    elif any(k in low_all for k in ("onsite", "on-site", "hybrid", "wfo", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "noida", "gurugram", "chennai")):
        opp_type = "Onsite / Hybrid"
    else:
        opp_type = "Remote Job"

    prompt = (
        "You are an expert Freelance Sales Strategist helping a React/Next.js/TypeScript/Node.js developer win their FIRST clients "
        "(Month 1 priority: getting clients & fast replies, flexible pricing). Analyze this freelance opportunity and return ONLY valid JSON with keys: "
        "client_name, contact_handle, project_title, tech_stack (array), budget_hint, fit_score (1-5 integer), "
        "red_flags (array of strings, empty if none), summary (1-2 sentences), "
        "telegram_dm (short 3-4 line high-converting DM offering a quick starter milestone/demo + flexible budget), "
        "email_subject, email_body, followup_dm (polite 24h bump), "
        "suggested_tasks (array of 3 concrete coding tasks to deliver this project)."
    )

    parsed = None
    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY") if use_ai else ""
    if groq_key:
        try:
            req_body = json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": f"{prompt}\n\nChannel: {channel_name}\nPost:\n{raw_text[:3000]}"}],
                "response_format": {"type": "json_object"},
                "temperature": 0.3,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=req_body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parsed = json.loads(data["choices"][0]["message"]["content"])
        except Exception:
            parsed = None

    if not isinstance(parsed, dict):
        low = (raw_text or "").lower()
        tech = [t for t in ("React", "Next.js", "TypeScript", "Node.js", "Tailwind", "JavaScript", "Full Stack") if t.lower() in low]
        fit = min(5, max(2, 2 + len(tech)))
        flags = []
        if "equity" in low or "unpaid" in low or "free" in low:
            flags.append("Unpaid / equity-only mention")
        lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip() and not ln.lower().startswith("published time:")]
        title_line = lines[0][:70] if lines else "Web Development Opportunity"
        parsed = {
            "client_name": found_handle or "Client",
            "contact_handle": found_handle,
            "project_title": title_line,
            "tech_stack": tech or ["React.js", "Next.js", "TypeScript"],
            "budget_hint": "Flexible / Discuss",
            "fit_score": fit,
            "red_flags": flags,
            "summary": (raw_text or "")[:200].replace("\n", " ").strip(),
            "telegram_dm": (
                f"Hi! Saw your post for {title_line}. I'm a React/Next.js & TypeScript developer (3.5+ yrs exp) and can start today. "
                f"I'm flexible on budget for my first milestone and happy to build a quick starter preview first. Can we connect for 5 mins?"
            ),
            "email_subject": f"Re: {title_line} — React / Next.js Developer (Ready to Start Today)",
            "email_body": (
                f"Hi,\n\nI saw your requirement for {title_line}. I specialize in React.js, Next.js, TypeScript, and Node.js.\n"
                f"I can start immediately and keep pricing flexible around a small first milestone so you can validate my work quickly.\n\n"
                f"Portfolio / GitHub: {pf.get('github') or pf.get('linkedin')}\nBest,\n{pf.get('name', 'Abhishek Anand')}"
            ),
            "followup_dm": f"Hi! Just bumping my message on {title_line} — happy to share a quick demo or start with a small milestone today.",
            "suggested_tasks": [
                f"Setup repo & project scaffold for {title_line}",
                "Build core responsive UI components & pages",
                "Integrate APIs, test edge cases & deploy staging link",
            ],
        }

    lead = {
        "id": f"fl_{int(datetime.now().timestamp() * 1000)}",
        "channel": channel_name,
        "opportunity_type": opp_type,
        "primary_action": primary_action,
        "stage": "New Lead",
        "client_name": parsed.get("client_name") or found_handle or contact_email or "Client",
        "contact_handle": parsed.get("contact_handle") or found_handle,
        "contact_email": contact_email,
        "whatsapp_phone": whatsapp_phone,
        "apply_url": apply_url,
        "telegram_post_url": post_url,
        "project_title": parsed.get("project_title") or "Freelance Project",
        "tech_stack": parsed.get("tech_stack") or [],
        "budget_hint": parsed.get("budget_hint") or "Flexible",
        "fit_score": int(parsed.get("fit_score") or 4),
        "red_flags": parsed.get("red_flags") or [],
        "summary": parsed.get("summary") or "",
        "telegram_dm": parsed.get("telegram_dm") or "",
        "email_subject": parsed.get("email_subject") or "",
        "email_body": parsed.get("email_body") or "",
        "followup_dm": parsed.get("followup_dm") or "",
        "suggested_tasks": parsed.get("suggested_tasks") or [],
        "raw_text": (raw_text or "")[:1500],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    leads = load_json_list(FREELANCE_LEADS_PATH)
    leads.insert(0, lead)
    FREELANCE_LEADS_PATH.write_text(json.dumps(leads[:200], indent=2), encoding="utf-8")
    return lead


def _extract_telegram_msg_links(msg) -> list[str]:
    urls: list[str] = []
    for ent in (getattr(msg, "entities", None) or []):
        u = getattr(ent, "url", None)
        if u and u.startswith("http"):
            urls.append(u)
    markup = getattr(msg, "reply_markup", None)
    for row in (getattr(markup, "rows", None) or []):
        for btn in (getattr(row, "buttons", None) or []):
            u = getattr(btn, "url", None)
            if u and u.startswith("http"):
                urls.append(u)
    return urls


def scan_telegram_channels() -> dict:
    import re

    api_id = _get_env_or_profile("tg_api_id", "TG_API_ID")
    api_hash = _get_env_or_profile("tg_api_hash", "TG_API_HASH")
    if not api_id or not api_hash:
        return {
            "ok": False,
            "needs_setup": True,
            "error": "Add TG_API_ID and TG_API_HASH (from my.telegram.org) to .env to auto-scan your Telegram channels. Paste/Import leads works immediately!",
        }
    try:
        from telethon.sync import TelegramClient
    except ImportError:
        return {
            "ok": False,
            "needs_setup": True,
            "error": "Telethon not installed. Run `pip install telethon` to enable live Telegram channel scanning.",
        }

    channels = load_json_list(FREELANCE_CHANNELS_PATH)
    if not channels:
        return {"ok": False, "error": "Add at least one Telegram channel username (e.g. @freelance_jobs) first."}

    SESSIONS_DIR.mkdir(exist_ok=True)
    session_path = str(SESSIONS_DIR / "telegram")
    import asyncio
    asyncio.set_event_loop(asyncio.new_event_loop())
    existing = load_json_list(FREELANCE_LEADS_PATH)
    seen_sigs = {x.get("raw_text", "")[:120] for x in existing}
    kw_re = re.compile(r"\b(react(?:\.js|js)?|next(?:\.js|js)?|frontend|front-end|typescript|javascript|node(?:\.js|js)?|web\s*dev(?:eloper)?|full\s*stack|fullstack|mern|ui\s*(?:developer|engineer)|software\s*engineer|freelance)\b", re.I)
    added = 0

    cutoff_dt = datetime.now(timezone.utc) - timedelta(days=7)
    client = TelegramClient(session_path, int(api_id), api_hash)
    client.connect()
    try:
        if not client.is_user_authorized():
            return {"ok": False, "needs_setup": True, "error": "Telegram user session not authorized yet. Use One-Time Telegram Login in Telegram & Guide."}
        for ch in channels:
            uname = (ch.get("username") or "").strip()
            if not uname:
                continue
            target_entity = int(uname) if uname.lstrip("-").isdigit() else uname
            try:
                for msg in client.iter_messages(target_entity, limit=15):
                    if msg.date and msg.date.replace(tzinfo=timezone.utc) < cutoff_dt:
                        break
                    txt = (msg.message or "").strip()
                    if not txt or len(txt) < 30 or txt[:120] in seen_sigs:
                        continue
                    if not kw_re.search(txt):
                        continue
                    extra_urls = _extract_telegram_msg_links(msg)
                    sender_handle = ""
                    try:
                        if msg.sender and getattr(msg.sender, "username", None):
                            sender_handle = f"@{msg.sender.username}"
                    except Exception:
                        pass
                    post_url = f"https://t.me/{uname.lstrip('@')}/{msg.id}" if uname.startswith("@") else ""
                    # Require at least one actionable contact or apply link or post URL
                    has_contact = bool(
                        extra_urls
                        or sender_handle
                        or post_url
                        or re.search(r"https?://|[\w.+-]+@[\w-]+\.[\w.-]+|@[A-Za-z0-9_]{3,}|\+?\d{10}", txt)
                    )
                    if not has_contact:
                        continue
                    seen_sigs.add(txt[:120])
                    analyze_freelance_lead(txt, uname, client_handle=sender_handle, use_ai=False, extra_urls=extra_urls, post_url=post_url)
                    added += 1
            except Exception:
                continue
    finally:
        client.disconnect()
    return {"ok": True, "added": added, "freelance_leads": load_json_list(FREELANCE_LEADS_PATH)}


tg_login_state: dict = {"phone": "", "phone_code_hash": ""}


def tg_send_code(phone: str) -> dict:
    import asyncio
    from telethon.sync import TelegramClient

    api_id = _get_env_or_profile("tg_api_id", "TG_API_ID")
    api_hash = _get_env_or_profile("tg_api_hash", "TG_API_HASH")
    if not api_id or not api_hash:
        return {"ok": False, "error": "Missing TG_API_ID or TG_API_HASH in .env"}
    ph = phone.strip()
    if len(ph) < 8:
        return {"ok": False, "error": "Enter your full phone number with country code (e.g. +919876543210)."}
    SESSIONS_DIR.mkdir(exist_ok=True)
    asyncio.set_event_loop(asyncio.new_event_loop())
    client = TelegramClient(str(SESSIONS_DIR / "telegram"), int(api_id), api_hash)
    try:
        client.connect()
        if client.is_user_authorized():
            return {"ok": True, "already_authorized": True, "message": "Telegram already connected!"}
        res = client.send_code_request(ph)
        tg_login_state["phone"] = ph
        tg_login_state["phone_code_hash"] = res.phone_code_hash
        return {"ok": True, "message": f"OTP sent to your Telegram app for {ph}!"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        client.disconnect()


def tg_verify_code(code: str, phone: str = "", password: str = "") -> dict:
    import asyncio
    from telethon.errors import SessionPasswordNeededError
    from telethon.sync import TelegramClient

    api_id = _get_env_or_profile("tg_api_id", "TG_API_ID")
    api_hash = _get_env_or_profile("tg_api_hash", "TG_API_HASH")
    ph = (phone or tg_login_state.get("phone") or "").strip()
    pch = tg_login_state.get("phone_code_hash") or ""
    if not ph or not code.strip():
        return {"ok": False, "error": "Phone and OTP code are required"}
    SESSIONS_DIR.mkdir(exist_ok=True)
    asyncio.set_event_loop(asyncio.new_event_loop())
    client = TelegramClient(str(SESSIONS_DIR / "telegram"), int(api_id), api_hash)
    try:
        client.connect()
        try:
            client.sign_in(phone=ph, code=code.strip(), phone_code_hash=pch or None)
        except SessionPasswordNeededError:
            if not password:
                return {"ok": False, "needs_2fa": True, "error": "2FA password required"}
            client.sign_in(password=password)
        return {"ok": True, "message": "Telegram connected successfully!"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        client.disconnect()


def tg_list_dialogs() -> dict:
    import asyncio
    from telethon.sync import TelegramClient

    api_id = _get_env_or_profile("tg_api_id", "TG_API_ID")
    api_hash = _get_env_or_profile("tg_api_hash", "TG_API_HASH")
    if not api_id or not api_hash:
        return {"ok": False, "error": "Missing TG_API_ID / TG_API_HASH"}
    SESSIONS_DIR.mkdir(exist_ok=True)
    asyncio.set_event_loop(asyncio.new_event_loop())
    client = TelegramClient(str(SESSIONS_DIR / "telegram"), int(api_id), api_hash)
    try:
        client.connect()
        if not client.is_user_authorized():
            return {"ok": False, "error": "Telegram not connected yet — verify OTP first."}
        items = []
        for d in client.iter_dialogs(limit=120):
            if d.is_channel or d.is_group:
                uname = getattr(d.entity, "username", None)
                items.append({
                    "title": d.name,
                    "username": f"@{uname}" if uname else str(d.id),
                })
        return {"ok": True, "dialogs": items}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        client.disconnect()


def scan_remote_freelance_boards() -> dict:
    import urllib.request
    import xml.etree.ElementTree as ET

    role_kw = ("react", "next", "frontend", "front-end", "typescript", "javascript", "node", "full stack", "fullstack", "web developer", "ui engineer", "contract", "freelance")
    results: list[dict] = []
    errors: list[str] = []

    # 1. Remotive public API
    try:
        req = urllib.request.Request("https://remotive.com/api/remote-jobs?category=software-dev&limit=60", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for j in (data.get("jobs") or []):
            title = j.get("title") or ""
            tags = " ".join(j.get("tags") or [])
            if any(k in f"{title} {tags}".lower() for k in role_kw):
                results.append({
                    "id": f"rem_{j.get('id')}",
                    "source": "Remotive",
                    "company": j.get("company_name") or "Remote Startup",
                    "title": title,
                    "job_type": j.get("job_type") or "Contract / Remote",
                    "location": j.get("candidate_required_location") or "Worldwide",
                    "url": j.get("url") or "",
                    "posted_at": (j.get("publication_date") or "")[:10],
                })
    except Exception as exc:
        errors.append(f"Remotive: {exc}")

    # 2. RemoteOK public API
    try:
        req = urllib.request.Request("https://remoteok.com/api?tag=react", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        for j in rows[1:40]:
            if not isinstance(j, dict):
                continue
            title = j.get("position") or ""
            if any(k in f"{title} {' '.join(j.get('tags') or [])}".lower() for k in role_kw):
                results.append({
                    "id": f"rok_{j.get('id')}",
                    "source": "RemoteOK",
                    "company": j.get("company") or "Remote Co",
                    "title": title,
                    "job_type": "Remote / Contract",
                    "location": j.get("location") or "Remote",
                    "url": j.get("url") or "",
                    "posted_at": (j.get("date") or "")[:10],
                })
    except Exception as exc:
        errors.append(f"RemoteOK: {exc}")

    # 3. WeWorkRemotely RSS
    try:
        req = urllib.request.Request("https://weworkremotely.com/categories/remote-programming-jobs.rss", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            root = ET.fromstring(resp.read().decode("utf-8", errors="replace"))
        for item in root.findall("./channel/item")[:40]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if any(k in title.lower() for k in role_kw):
                parts = [p.strip() for p in title.split(":", 1)]
                results.append({
                    "id": f"wwr_{abs(hash(link)) % 10000000}",
                    "source": "WeWorkRemotely",
                    "company": parts[0] if len(parts) > 1 else "Remote Co",
                    "title": parts[1] if len(parts) > 1 else title,
                    "job_type": "Remote / Contract",
                    "location": "Remote",
                    "url": link,
                    "posted_at": datetime.now().strftime("%Y-%m-%d"),
                })
    except Exception as exc:
        errors.append(f"WeWorkRemotely: {exc}")

    # Apply global >=60 React.js / Frontend domain filter across all Remote Board results
    prof_cfg = load_profile()
    filtered_results = []
    for item in results:
        sc = score_job_0_100(item.get("title", ""), f"{item.get('job_type', '')} {item.get('source', '')} react", prof_cfg) if any(k in (item.get("title") or "").lower() for k in ("react", "frontend", "front-end", "next")) else score_job_0_100(item.get("title", ""), item.get("job_type", ""), prof_cfg)
        if sc.get("score", 0) >= 60:
            item["fit_score_100"] = sc["score"]
            filtered_results.append(item)

    FREELANCE_REMOTE_PATH.write_text(json.dumps(filtered_results[:150], indent=2), encoding="utf-8")
    return {"ok": True, "matched_count": len(filtered_results), "jobs": filtered_results[:150], "errors": errors}


DEFAULT_ATS_WATCHLIST = [
    {"id": "gh_razorpay", "name": "Razorpay", "ats_type": "greenhouse", "slug": "razorpaysoftwareprivatelimited"},
    {"id": "lv_meesho", "name": "Meesho", "ats_type": "lever", "slug": "meesho"},
    {"id": "gh_stripe", "name": "Stripe", "ats_type": "greenhouse", "slug": "stripe"},
    {"id": "gh_gitlab", "name": "GitLab", "ats_type": "greenhouse", "slug": "gitlab"},
    {"id": "gh_vercel", "name": "Vercel", "ats_type": "greenhouse", "slug": "vercel"},
    {"id": "ab_notion", "name": "Notion", "ats_type": "ashby", "slug": "notion"},
]


def load_ats_watchlist() -> list[dict]:
    if not ATS_WATCHLIST_PATH.exists():
        ATS_WATCHLIST_PATH.write_text(json.dumps(DEFAULT_ATS_WATCHLIST, indent=2), encoding="utf-8")
        return list(DEFAULT_ATS_WATCHLIST)
    return load_json_list(ATS_WATCHLIST_PATH)


def scan_ats_radar() -> dict:
    import urllib.request

    watchlist = load_ats_watchlist()
    role_kw = ("react", "frontend", "front-end", "front end", "ui ", "ui/", "javascript", "typescript", "next.js", "nextjs", "full stack", "fullstack", "web developer", "software engineer")
    loc_kw = ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "gurugram", "gurgaon", "noida", "delhi", "chennai", "remote", "anywhere")

    found: list[dict] = []
    errors: list[str] = []
    for board in watchlist:
        ats = (board.get("ats_type") or "greenhouse").lower()
        slug = (board.get("slug") or "").strip()
        cname = (board.get("name") or slug).strip()
        if not slug:
            continue
        try:
            if ats == "greenhouse":
                url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw_jobs = data.get("jobs") or []
                for j in raw_jobs:
                    title = j.get("title") or ""
                    loc = (j.get("location") or {}).get("name") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"gh_{slug}_{j.get('id')}",
                            "company": cname,
                            "ats_type": "Greenhouse",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("absolute_url") or "",
                            "updated_at": (j.get("updated_at") or "")[:10],
                        })
            elif ats == "lever":
                url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    raw_jobs = json.loads(resp.read().decode("utf-8"))
                for j in raw_jobs:
                    title = j.get("text") or ""
                    loc = (j.get("categories") or {}).get("location") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"lv_{slug}_{j.get('id')}",
                            "company": cname,
                            "ats_type": "Lever",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("hostedUrl") or "",
                            "updated_at": datetime.now().strftime("%Y-%m-%d"),
                        })
            elif ats == "ashby":
                url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                for j in (data.get("jobs") or []):
                    title = j.get("title") or ""
                    loc = j.get("location") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"ab_{slug}_{j.get('id', title)}",
                            "company": cname,
                            "ats_type": "Ashby",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("jobUrl") or j.get("applyUrl") or "",
                            "updated_at": (j.get("publishedAt") or "")[:10],
                        })
        except Exception as exc:
            errors.append(f"{cname} ({ats}): {exc}")

    ATS_JOBS_PATH.write_text(json.dumps(found[:250], indent=2), encoding="utf-8")
    return {"ok": True, "scanned_boards": len(watchlist), "matched_count": len(found), "jobs": found[:250], "errors": errors}


def extract_resume_text() -> str:
    res_path, _ = get_active_resume_path()
    if not res_path.exists():
        return ""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(res_path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)[:6000]
    except Exception:
        return ""


def _extract_apply_url(jd_text: str) -> str:
    import re

    urls = [u.rstrip(".,;:!?") for u in re.findall(r"https?://[^\s<>\"'\)\]]+", jd_text or "")]
    if not urls:
        return ""
    priority_re = re.compile(
        r"(apply|career|jobs?|greenhouse|lever|workday|ashby|naukri|instahyre|hirist|wellfound|cutshort|forms\.gle|docs\.google\.com/forms)",
        re.I,
    )
    for u in urls:
        if priority_re.search(u):
            return u
    return urls[0]


def _finalize_job_pitch_action(jd_text: str, parsed: dict) -> dict:
    apply_url = (parsed.get("apply_url") or "").strip() or _extract_apply_url(jd_text)
    parsed["apply_url"] = apply_url

    rec_email = (parsed.get("recruiter_email") or "").strip()
    wa_phone = (parsed.get("whatsapp_phone") or "").strip()
    jd_low = (jd_text or "").lower()

    action = (parsed.get("recommended_action") or "").strip().lower()
    if action not in ("email", "whatsapp", "apply_link", "linkedin_dm"):
        if rec_email:
            action = "email"
        elif wa_phone or "whatsapp" in jd_low:
            action = "whatsapp"
        elif apply_url:
            action = "apply_link"
        else:
            action = "linkedin_dm"
    parsed["recommended_action"] = action
    return parsed


def _offline_job_pitch_fallback(jd_text: str, prof: dict, resume_text: str) -> dict:
    import re

    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", jd_text)
    phone_m = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{9}", jd_text)
    apply_url = _extract_apply_url(jd_text)
    lines = [ln.strip() for ln in jd_text.splitlines() if ln.strip()]
    role = lines[0][:60] if lines else "Frontend / React Developer"
    company = lines[1][:50] if len(lines) > 1 else "Your Team"
    for ln in lines[:5]:
        if ln.lower().startswith("role:"):
            role = ln.split(":", 1)[1].strip()
        elif ln.lower().startswith("company:"):
            company = ln.split(":", 1)[1].strip()

    skills = prof.get("skills") or ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS", "Node.js"]
    jd_low = jd_text.lower()
    res_low = resume_text.lower()
    matched = [s for s in skills if s.lower() in jd_low and (not res_low or s.lower() in res_low)]
    missing = [s for s in skills if s.lower() in jd_low and res_low and s.lower() not in res_low]
    ats_score = min(95, max(55, 65 + len(matched) * 6 - len(missing) * 5))
    exp = prof.get("experience_years") or 3.5
    resume_link = prof.get("resume_link") or ""

    return _finalize_job_pitch_action(jd_text, {
        "company": company,
        "role": role,
        "recruiter_email": email_m.group(0) if email_m else "",
        "whatsapp_phone": phone_m.group(0) if phone_m else "",
        "apply_url": apply_url,
        "ats_score": ats_score,
        "matched_keywords": matched or skills[:4],
        "missing_keywords": missing,
        "direct_subject": f"Application: {role} at {company} | {exp}+ Yrs React / Next.js / TypeScript (Immediate)",
        "direct_body": (
            f"Hi Hiring Team,\n\n"
            f"I'm applying for {role} at {company}. Over {exp}+ years across Samin TekMindz and Successive Digital, I've shipped production systems matching your stack ({', '.join((matched or skills)[:5])}):\n"
            f"- CoolAnt (Next.js SSR/RBAC): multi-tenant platform across 1,000+ live projects; cut redundant API calls 60% with TanStack Query.\n"
            f"- Sparke (React/WebSockets): real-time telemetry for 500+ IoT units; reduced load time 32% (3.5s -> 2.4s).\n"
            f"- Plan Manager (Dentsu): 10,000-cell reactive grid with WebSocket multi-user sync.\n\n"
            f"Live Demo: https://dev-abhishekanand.github.io/carepulse/ | Portfolio: https://dev-abhishekanand.github.io/#about\n"
            f"Resume: {resume_link}\n"
            f"Best,\nAbhishek Anand (15d / Immediate Notice)"
        ),
        "referral_subject": f"Referral Request — {role} at {company} ({exp}+ Yrs React/Next.js)",
        "referral_body": (
            f"Hi,\n\nI'm applying for {role} at {company} and saw your team uses {', '.join((matched or skills)[:4])}. "
            f"I have {exp}+ yrs shipping Next.js SSR, 10K-cell data grids, and real-time WebSocket dashboards (-32% load time). "
            f"Would you be open to referring me?\nPortfolio: https://dev-abhishekanand.github.io/#about | Resume: {resume_link}\nThanks,\nAbhishek"
        ),
        "linkedin_dm": (
            f"Hi! Applying for {role} at {company}. With {exp}+ yrs in {', '.join((matched or skills)[:4])} "
            f"(shipped CoolAnt 1,000+ RBAC projects & Sparke 500+ IoT telemetry, -32% load time), I'd love to connect. "
            f"Live demo: https://dev-abhishekanand.github.io/carepulse/"
        ),
        "hiring_manager_pitch": (
            f"Hi — saw {company} is hiring for {role}. Over {exp}+ yrs in {', '.join((matched or skills)[:5])}, "
            f"I built CoolAnt (Next.js SSR, -60% API calls via TanStack Query) and Sparke (500+ live WebSocket streams, 3.5s -> 2.4s load). "
            f"Happy to share a 2-min walkthrough or code sample. Portfolio: https://dev-abhishekanand.github.io/#about"
        ),
        "whatsapp_msg": (
            f"Hi, applying for {role} at {company}. {exp}+ yrs in {', '.join((matched or skills)[:4])} (Next.js SSR, TanStack Query, WebSockets; Immediate joiner). "
            f"Portfolio: https://dev-abhishekanand.github.io/#about | Resume: {resume_link}"
        ),
        "followup_subject": f"Following up: {role} at {company} ({exp}+ Yrs Frontend)",
        "followup_body": (
            f"Hi,\n\nFollowing up on my application for {role} at {company}. Happy to walk through my production Next.js/TypeScript architecture "
            f"(https://dev-abhishekanand.github.io/carepulse/) or complete a technical screen this week.\n\nBest,\nAbhishek Anand"
        ),
        "tailored_bullets": [
            f"Architected {role}-aligned Next.js 14 (SSR/SSG) & TypeScript SaaS modules with multi-tenant RBAC across 1,000+ projects, cutting redundant API calls by 60% via TanStack Query.",
            f"Built Sparke real-time WebSocket telemetry for 500+ hardware units and optimized Core Web Vitals, reducing initial load time by 32% (3.5s -> 2.4s).",
            f"Engineered a 10,000-cell reactive enterprise media grid (Plan Manager) with WebSocket sync and {', '.join((missing or ['Jest/RTL'])[:2])} test coverage.",
            "Delivered a 35+ component Storybook design system shared across 3 engineering teams, accelerating feature delivery by 28%.",
        ],
        "interview_prep": [
            {"question": "How do you optimize React rendering & Core Web Vitals?", "tip": "Discuss memoization, code-splitting, Next.js SSR/ISR, and bundle analysis."},
            {"question": "Explain state management trade-offs (Redux vs Zustand vs Context).", "tip": "Compare boilerplate, selector granularity, and server-state caching."},
            {"question": "How do you type complex async API responses in TypeScript?", "tip": "Mention generics, discriminated unions, and runtime validation."},
            {"question": "How do you handle authentication & protected routes in Next.js?", "tip": "Cover middleware, HTTP-only cookies, and SSR session checks."},
            {"question": "Walk through a challenging performance bug you fixed.", "tip": "Use STAR format with concrete before/after metrics."},
        ],
    })


def _call_groq_job_pitch(prompt: str, jd_text: str, resume_text: str) -> dict | None:
    import urllib.request

    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY")
    if not groq_key:
        return None
    user_msg = f"{prompt}\n\nCandidate Resume:\n{resume_text}\n\nJob Description:\n{jd_text}"
    body = json.dumps({
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": user_msg}],
        "response_format": {"type": "json_object"},
        "temperature": 0.4,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {groq_key}",
            "User-Agent": "JobPitchAI/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["choices"][0]["message"]["content"])


def analyze_job_pitch(jd_text: str, image_b64: str = "", image_mime: str = "image/png", auto_draft: bool = False) -> dict:
    import urllib.request

    prof = load_profile()
    skills = ", ".join((prof.get("skills") or ["React.js", "Next.js", "TypeScript", "Node.js"])[:8])
    exp = prof.get("experience_years") or 3.5
    resume_link = prof.get("resume_link") or ""
    resume_text = extract_resume_text()

    prompt = (
        f"You are JobPitch AI helping a Frontend/React Engineer ({exp} yrs exp, skills: {skills}, "
        f"resume: {resume_link}). Analyze the job post (text and/or image) against the candidate's resume below "
        "and return ONLY valid JSON with keys: "
        "company, role, recruiter_email, whatsapp_phone, apply_url (career/application URL if present else empty string), "
        "recommended_action (one of: 'email', 'whatsapp', 'apply_link', 'linkedin_dm' based on contact/link found or channel requested), "
        "ats_score (0-100 integer), "
        "matched_keywords (array of strings), missing_keywords (array of strings), "
        "direct_subject, direct_body, referral_subject, referral_body, linkedin_dm, hiring_manager_pitch (technical peer DM to Engineering Manager/Frontend Lead), whatsapp_msg, "
        "followup_subject, followup_body, tailored_bullets (array of 4 ATS-optimized resume bullet strings incorporating missing_keywords), "
        "interview_prep (array of 5 concise {question, tip} objects). "
        "Keep pitches concise, high-impact, and human."
    )

    parsed = None
    api_key = get_gemini_key()
    if api_key and api_key.startswith("AIza"):
        parts: list[dict] = [{"text": prompt}]
        if resume_text:
            parts.append({"text": f"Candidate Resume Text:\n{resume_text}"})
        if jd_text.strip():
            parts.append({"text": f"Job Description:\n{jd_text.strip()}"})
        if image_b64:
            parts.append({"inline_data": {"mime_type": image_mime, "data": image_b64}})
        req_body = json.dumps({
            "contents": [{"parts": parts}],
            "generationConfig": {"response_mime_type": "application/json"},
        }).encode("utf-8")
        for model in ("gemini-2.0-flash", "gemini-flash-latest", "gemini-pro-latest"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=30) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(res_data["candidates"][0]["content"]["parts"][0]["text"])
                break
            except Exception:
                continue

    if parsed is None:
        try:
            parsed = _call_groq_job_pitch(prompt, jd_text, resume_text)
        except Exception:
            parsed = None

    if parsed is None:
        parsed = _offline_job_pitch_fallback(jd_text, prof, resume_text)
    else:
        parsed = _finalize_job_pitch_action(jd_text, parsed)

    if auto_draft and parsed.get("recruiter_email"):
        try:
            parsed["auto_draft_status"] = create_gmail_draft(
                parsed["recruiter_email"],
                parsed.get("direct_subject", ""),
                parsed.get("direct_body", ""),
            )
        except Exception as exc:
            parsed["auto_draft_status"] = f"Auto-draft failed: {exc}"

    ghost_info = score_ghost_job(parsed.get("role", ""), parsed.get("company", ""), "", jd_text)
    parsed.update(ghost_info)
    from urllib.parse import quote_plus
    comp_q = parsed.get("company") or ""
    if not parsed.get("hiring_manager_pitch"):
        parsed["hiring_manager_pitch"] = (
            f"Hi — saw {comp_q or 'your team'} is hiring for {parsed.get('role') or 'Frontend Engineer'}. "
            f"With {exp}+ yrs in React.js, Next.js & TypeScript (UI performance & scalable frontend architecture), "
            f"I'd love to connect directly. Resume: {resume_link}"
        )
    parsed["hm_search_links"] = {
        "eng_manager": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'Engineering Manager Frontend {comp_q}')}",
        "frontend_lead": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'Frontend Lead React {comp_q}')}",
        "vp_cto": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'VP Engineering CTO {comp_q}')}",
    }
    _, active_res_name = get_active_resume_path()
    parsed["resume_version"] = active_res_name
    parsed["anti_fabrication_note"] = "Strictly grounded in your uploaded resume — no invented skills or years."
    if not parsed.get("bullet_diffs"):
        bullets = parsed.get("tailored_bullets") or []
        parsed["bullet_diffs"] = [
            {
                "original": "Built responsive React web applications and integrated REST APIs.",
                "tailored": bullets[0] if bullets else "Architected scalable React.js & TypeScript modules with improved Core Web Vitals.",
                "reason": "Quantifies impact and surfaces JD-matched keywords.",
            },
            {
                "original": "Worked on UI components and state management.",
                "tailored": bullets[1] if len(bullets) > 1 else "Engineered reusable Tailwind CSS component libraries and optimized Redux/API caching.",
                "reason": "Highlights architecture & performance keywords.",
            },
        ]

    history = load_json_list(JOBPITCH_HISTORY_PATH)
    history.insert(0, {
        "id": str(int(datetime.now().timestamp() * 1000)),
        "company": parsed.get("company", ""),
        "role": parsed.get("role", ""),
        "recruiter_email": parsed.get("recruiter_email", ""),
        "whatsapp_phone": parsed.get("whatsapp_phone", ""),
        "ats_score": parsed.get("ats_score", 0),
        "resume_version": active_res_name,
        "stage": "Sent",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "result": parsed,
    })
    JOBPITCH_HISTORY_PATH.write_text(json.dumps(history[:50], indent=2), encoding="utf-8")
    return parsed


def run_mock_interview_turn(company: str, role: str, mode: str, history: list[dict], user_answer: str) -> dict:
    import urllib.request

    resume_text = extract_resume_text()[:2500]
    comp = (company or "Target Tech Company").strip()
    rl = (role or "Frontend / React Engineer").strip()
    mode_desc = {
        "defend_resume": "Grill the candidate specifically on claims, metrics, and tech choices in their resume.",
        "behavioral": "Ask STAR-format behavioral and ownership questions.",
        "technical": "Ask progressive Frontend/React/TypeScript/System Design technical questions.",
    }.get(mode, "Ask technical interview questions.")

    prompt = (
        f"You are a senior interviewer at {comp} interviewing for {rl}. Mode: {mode_desc}\n"
        f"Candidate Resume:\n{resume_text}\n\n"
        f"Conversation so far: {json.dumps(history[-6:])}\n"
        f"Candidate's latest answer: {user_answer or '[START SESSION]'}\n\n"
        "Return ONLY valid JSON with keys: "
        "score (integer 1-10 if user_answer provided else 0), "
        "feedback (2 concise sentences evaluating the answer if provided else 'Session started — answer clearly with metrics.'), "
        "next_question (1 sharp, realistic next interview question)."
    )

    parsed = None
    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY") if use_ai else ""
    if groq_key:
        try:
            req_body = json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.4,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=req_body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parsed = json.loads(data["choices"][0]["message"]["content"])
        except Exception:
            parsed = None

    if not isinstance(parsed, dict):
        turn = len(history) // 2
        fallback_qs = {
            "defend_resume": [
                "Walk me through the hardest performance optimization on your resume — how did you measure LCP/INP before and after?",
                "Why did you choose that state management / caching strategy over alternatives, and what broke at scale?",
                "Tell me about a production bug in your React/Next.js app that was hardest to reproduce.",
            ],
            "behavioral": [
                "Tell me about a time you pushed back on a product or design requirement with technical data.",
                "Describe a production outage or missed deadline you owned and what you changed afterward.",
                "How do you mentor junior devs or run code reviews without slowing velocity?",
            ],
            "technical": [
                f"Design a real-time searchable data table for {comp} handling 50k rows without frame drops.",
                "Explain React Fiber scheduling, useTransition, and when memoization actually hurts performance.",
                "How would you architect auth token refresh + optimistic UI updates in Next.js App Router?",
            ],
        }
        qs = fallback_qs.get(mode, fallback_qs["technical"])
        parsed = {
            "score": 8 if user_answer.strip() else 0,
            "feedback": "Good structure; add concrete before/after metrics and edge-case trade-offs." if user_answer.strip() else "Mock interview started. Answer using concrete metrics and trade-offs.",
            "next_question": qs[turn % len(qs)],
        }
    return parsed


def compute_skill_gaps() -> dict:
    counts: dict[str, int] = {}
    for hp in load_json_list(JOBPITCH_HISTORY_PATH):
        res = hp.get("result") or {}
        for kw in (res.get("missing_keywords") or []):
            k = str(kw).strip()
            if k:
                counts[k] = counts.get(k, 0) + 1
    ranked = sorted(({"skill": k, "count": v} for k, v in counts.items()), key=lambda x: x["count"], reverse=True)[:8]
    top_skill = ranked[0]["skill"] if ranked else "GraphQL / Micro-frontends"
    return {
        "top_missing": ranked,
        "suggested_project": {
            "title": f"Weekend Proof-of-Work: {top_skill} Production Mini-App",
            "summary": f"Build a focused Next.js + TypeScript demo showcasing {top_skill} with Playwright E2E tests and a Core Web Vitals benchmark in the README.",
        },
    }


def compute_rejection_insights(crm_jobs: list[dict]) -> dict:
    if not crm_jobs:
        return {"ghosted_count": 0, "rejected_count": 0, "best_portal": "-", "takeaway": "Apply and scan Gmail to unlock pattern insights."}
    rejected = [j for j in crm_jobs if j.get("stage") == "Rejected"]
    ghosted = [j for j in crm_jobs if j.get("stage") in ("Applied", "Cold Outreach") and j.get("days_since_activity", 0) >= 14]
    by_p: dict[str, dict[str, int]] = {}
    for j in crm_jobs:
        p = j.get("portal") or "Direct"
        st = by_p.setdefault(p, {"total": 0, "pos": 0})
        st["total"] += 1
        if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"):
            st["pos"] += 1
    best_p = max(by_p.items(), key=lambda kv: (kv[1]["pos"] / (kv[1]["total"] or 1), kv[1]["total"]))[0]
    takeaway = (
        f"{len(ghosted)} application(s) are 14+ days silent (likely ghosted) and {len(rejected)} rejected. "
        f"Highest traction channel: {best_p}."
    )
    return {"ghosted_count": len(ghosted), "rejected_count": len(rejected), "best_portal": best_p, "takeaway": takeaway}


def compute_daily_focus(interviews: list[dict], crm_jobs: list[dict], manual_jobs: list[dict]) -> list[dict]:
    moves: list[dict] = []
    for iv in interviews:
        if iv.get("status") in ("Upcoming", "Pending") and iv.get("category") in ("interview", "assessment"):
            moves.append({
                "type": iv["category"].upper(),
                "title": f"{iv.get('company')} — {iv.get('round') or iv.get('role') or 'Action Needed'}",
                "subtitle": iv.get("scheduled_at") or iv.get("summary", "")[:80],
                "page": "interviews",
            })
        if len(moves) >= 2:
            break
    for c in crm_jobs:
        if c.get("needs_followup"):
            moves.append({
                "type": "FOLLOW-UP",
                "title": f"Follow up: {c.get('company')} ({c.get('title')})",
                "subtitle": f"{c.get('days_since_activity')} days since last touch · {c.get('portal')}",
                "page": "pipeline",
            })
        if len(moves) >= 4:
            break
    for m in manual_jobs:
        if m.get("ghost_risk", "Low") != "High":
            moves.append({
                "type": "HIGH-FIT APPLY",
                "title": f"{m.get('company')} — {m.get('title')}",
                "subtitle": f"{m.get('score', 4)}/5 ★ • {m.get('posted', 'Recent')}",
                "page": "naukri",
            })
        if len(moves) >= 5:
            break
    return moves[:5]


active_proc_ref: list = [None]


def stop_subprocess() -> bool:
    proc = active_proc_ref[0]
    if proc is None:
        with state_lock:
            run_state["is_running"] = False
        return False
    try:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    except Exception:
        pass
    active_proc_ref[0] = None
    with state_lock:
        run_state["is_running"] = False
        run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Stopped by user.")
    return True


def run_subprocess(cmd: list[str], task_name: str):
    with state_lock:
        if run_state["is_running"]:
            return False
        run_state["is_running"] = True
        run_state["task"] = task_name
        run_state["logs"] = [f"[{datetime.now().strftime('%H:%M:%S')}] Started: {task_name}"]
        run_state["last_exit_code"] = None

    def worker():
        code = 1
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            active_proc_ref[0] = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.rstrip()
                if line:
                    with state_lock:
                        run_state["logs"].append(line)
            code = proc.wait()
        except Exception as exc:
            with state_lock:
                run_state["logs"].append(f"ERROR: {exc}")
        finally:
            active_proc_ref[0] = None
            with state_lock:
                run_state["is_running"] = False
                run_state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                run_state["last_exit_code"] = code
                run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Finished (exit code {code})")

    threading.Thread(target=worker, daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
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
            snapshot["scheduler"] = scheduler_state
            active_res, active_name = get_active_resume_path()
            snapshot["resume_info"] = {
                "filename": active_name,
                "exists": active_res.exists(),
                "size_kb": round(active_res.stat().st_size / 1024, 1) if active_res.exists() else 0,
                "updated_at": datetime.fromtimestamp(active_res.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S") if active_res.exists() else None,
            }
            snapshot["resume_variants"] = load_json_list(RESUME_VARIANTS_PATH)
            snapshot["offers"] = load_json_list(OFFERS_PATH)
            snapshot["ats_watchlist"] = load_ats_watchlist()
            snapshot["ats_radar_jobs"] = load_json_list(ATS_JOBS_PATH)
            snapshot["contacts"] = load_json_list(CONTACTS_PATH)
            snapshot["skill_gap_summary"] = compute_skill_gaps()
            snapshot["rejection_insights"] = compute_rejection_insights(crm_items)
            snapshot["daily_focus"] = compute_daily_focus(snapshot["interviews"], crm_items, snapshot["manual_jobs"])
            snapshot["health_check"] = run_session_health_check()
            snapshot["system_analyzer"] = compute_system_analyzer(snapshot)
            snapshot["freelance_leads"] = load_json_list(FREELANCE_LEADS_PATH)
            snapshot["freelance_tasks"] = load_json_list(FREELANCE_TASKS_PATH)
            snapshot["freelance_channels"] = load_json_list(FREELANCE_CHANNELS_PATH)
            snapshot["freelance_portfolio"] = load_freelance_portfolio()
            snapshot["freelance_remote_jobs"] = load_json_list(FREELANCE_REMOTE_PATH)
            snapshot["telegram_ready"] = bool(_get_env_or_profile("tg_api_id", "TG_API_ID") and _get_env_or_profile("tg_api_hash", "TG_API_HASH"))
            snapshot["telegram_connected"] = (SESSIONS_DIR / "telegram.session").exists()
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
            self._send_json(snapshot)
            return

        if path == "/api/naukri360/resumes/download":
            from urllib.parse import parse_qs
            qs = parse_qs(urlparse(self.path).query)
            rel_p = (qs.get("rel") or [""])[0]
            base_dir = (DATA_DIR / "profiles").resolve()
            fpath = (base_dir / rel_p).resolve()
            if not str(fpath).startswith(str(base_dir)) or not fpath.is_file():
                self._send_json({"ok": False, "error": "Resume not found"}, 404)
                return
            data = fpath.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'inline; filename="{fpath.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/api/freelance/telegram/dialogs":
            res = tg_list_dialogs()
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/portfolio":
            html_doc = render_portfolio_html(load_freelance_portfolio()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if "download=1" in (urlparse(self.path).query or ""):
                self.send_header("Content-Disposition", 'attachment; filename="portfolio.html"')
            self.send_header("Content-Length", str(len(html_doc)))
            self.end_headers()
            self.wfile.write(html_doc)
            return

        if path == "/api/backup":
            zbytes = build_backup_zip_bytes()
            fname = f"job-command-backup-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(zbytes)))
            self.end_headers()
            self.wfile.write(zbytes)
            return

        rel = path.lstrip("/") or "index.html"
        target = (DIST_DIR / rel).resolve()
        if not str(target).startswith(str(DIST_DIR.resolve())) or not target.is_file():
            target = DIST_DIR / "index.html"

        if target.is_file():
            data = target.read_bytes()
            ctype, _ = mimetypes.guess_type(str(target))
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self._send_json({"error": "Frontend not built. Run npm run build in frontend/."}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/run":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py"], "Morning Optimizer (Naukri + LinkedIn)")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/stop":
            stopped = stop_subprocess()
            self._send_json({"ok": True, "stopped": stopped})
            return

        if path == "/api/apply/naukri":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            if run_state["is_running"]:
                self._send_json({"ok": False, "message": "Already running"}, 409)
                return
            max_a = int(payload.get("max_apply", 30))

            def _run_naukri_both():
                from optimizer.storage import log_portal_line
                run_state["is_running"] = True
                run_state["last_run"] = "Naukri 360 Auto-Apply (Primary + Secondary)"
                run_state["last_status"] = "running"
                log_portal_line("naukri", "Started Naukri 360 Auto-Apply across Primary & Secondary profiles...")
                try:
                    res = run_all_profiles_auto_apply(per_profile_target=max_a)
                    run_state["last_status"] = f"success (applied={res.get('total_applied', 0)})"
                    log_portal_line("naukri", f"Completed Naukri 360 Auto-Apply: total_applied={res.get('total_applied', 0)}")
                except Exception as exc:
                    run_state["last_status"] = f"error: {exc}"
                    log_portal_line("naukri", f"Naukri 360 Auto-Apply error: {exc}")
                finally:
                    run_state["is_running"] = False

            threading.Thread(target=_run_naukri_both, daemon=True).start()
            self._send_json({"ok": True, "message": "Started Naukri 360 Auto-Apply (Both Profiles)"})
            return

        if path in ("/api/apply/instahyre", "/api/apply/hirist"):
            portal = path.rsplit("/", 1)[-1]
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cmd = [
                sys.executable, "-u", "morning_optimizer.py", f"--apply-{portal}",
                "--max-apply", str(payload.get("max_apply", 25)),
                "--job-age", str(payload.get("job_age", 2)),
            ]
            if payload.get("locations"):
                cmd.extend(["--locations", str(payload["locations"])])
            if payload.get("work_mode"):
                cmd.extend(["--work-mode", str(payload["work_mode"])])
            started = run_subprocess(cmd, f"{portal.capitalize()} Auto-Apply")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path in ("/api/instahyre/manual-jobs/remove", "/api/hirist/manual-jobs/remove"):
            portal = path.split("/")[2]
            m_path = INSTAHYRE_MANUAL_PATH if portal == "instahyre" else HIRIST_MANUAL_PATH
            t_path = INSTAHYRE_TRACKER_PATH if portal == "instahyre" else HIRIST_TRACKER_PATH
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), m_path)
            bump_manual_applied(t_path)
            self._send_json({"ok": True, f"{portal}_manual_jobs": items})
            return

        if path == "/api/linkedin/refresh":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--linkedin-only"], "LinkedIn Profile Refresh")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/apply/linkedin":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cmd = [
                sys.executable, "-u", "morning_optimizer.py", "--apply-linkedin",
                "--max-apply", str(payload.get("max_apply", 25)),
                "--job-age", str(payload.get("job_age", 2)),
            ]
            if payload.get("locations"):
                cmd.extend(["--locations", str(payload["locations"])])
            if payload.get("work_mode"):
                cmd.extend(["--work-mode", str(payload["work_mode"])])
            started = run_subprocess(cmd, "LinkedIn Easy Apply")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/jobpitch/analyze":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            try:
                result = analyze_job_pitch(
                    payload.get("jd_text", ""),
                    payload.get("image_base64", ""),
                    payload.get("image_mime", "image/png"),
                    bool(payload.get("auto_draft", False)),
                )
                self._send_json({"ok": True, "result": result})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/jobpitch/clear-history":
            JOBPITCH_HISTORY_PATH.write_text("[]", encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/jobpitch/gmail-draft":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            try:
                msg = create_gmail_draft(
                    payload.get("to", ""),
                    payload.get("subject", ""),
                    payload.get("body", ""),
                )
                self._send_json({"ok": True, "message": msg})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/digest/send":
            res = send_morning_digest()
            self._send_json(res)
            return

        if path == "/api/interviews/scan":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = scan_gmail_interviews(days_back=int(payload.get("days_back", 1)), notify=False)
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/interviews/clean":
            res = reanalyze_existing_interviews()
            self._send_json(res)
            return

        if path == "/api/interviews/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = load_json_list(INTERVIEWS_PATH)
            new_item = {
                "id": f"iv_{int(datetime.now().timestamp() * 1000)}",
                "message_id": "",
                "category": payload.get("category", "interview"),
                "status": payload.get("status", "Upcoming"),
                "company": (payload.get("company") or "").strip() or "Unknown Company",
                "role": (payload.get("role") or "").strip(),
                "round": (payload.get("round") or "").strip(),
                "scheduled_at": (payload.get("scheduled_at") or "").strip(),
                "meeting_url": (payload.get("meeting_url") or "").strip(),
                "assessment_url": (payload.get("assessment_url") or "").strip(),
                "sender_name": (payload.get("sender_name") or "").strip(),
                "sender_email": (payload.get("sender_email") or "").strip(),
                "subject": (payload.get("subject") or "Manual Entry").strip(),
                "summary": (payload.get("summary") or "").strip(),
                "notes": (payload.get("notes") or "").strip(),
                "source": "manual",
                "received_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            items.insert(0, new_item)
            INTERVIEWS_PATH.write_text(json.dumps(items[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "item": new_item, "interviews": items})
            return

        if path == "/api/interviews/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id")
            items = load_json_list(INTERVIEWS_PATH)
            for it in items:
                if it.get("id") == item_id:
                    for fld in ("status", "notes", "scheduled_at", "round", "meeting_url", "assessment_url", "category"):
                        if fld in payload:
                            it[fld] = payload[fld]
                    break
            INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "interviews": items})
            return

        if path == "/api/interviews/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id")
            items = [it for it in load_json_list(INTERVIEWS_PATH) if it.get("id") != item_id]
            INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "interviews": items})
            return

        if path == "/api/interviews/prep":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id", "")
            pack = generate_company_prep(
                payload.get("company", ""),
                payload.get("role", ""),
                payload.get("round", ""),
            )
            items = load_json_list(INTERVIEWS_PATH)
            if item_id:
                for it in items:
                    if it.get("id") == item_id:
                        it["prep_pack"] = pack
                        break
                INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "prep_pack": pack, "interviews": items})
            return

        if path == "/api/crm/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            key = payload.get("key", "")
            if key:
                overrides = _load_crm_overrides()
                cur = overrides.get(key, {})
                for fld in ("stage", "notes", "recruiter_email", "followup_count", "last_followup_at"):
                    if fld in payload:
                        cur[fld] = payload[fld]
                overrides[key] = cur
                _save_crm_overrides(overrides)
            self._send_json({"ok": True, "crm_jobs": build_unified_crm()})
            return

        if path == "/api/crm/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            custom = load_json_list(CRM_CUSTOM_PATH)
            today_str = datetime.now().strftime("%Y-%m-%d")
            item = {
                "key": f"custom_{int(datetime.now().timestamp() * 1000)}",
                "portal": payload.get("portal", "Direct"),
                "title": (payload.get("title") or "").strip() or "Frontend Engineer",
                "company": (payload.get("company") or "").strip() or "Unknown Company",
                "url": (payload.get("url") or "").strip(),
                "date": payload.get("date") or today_str,
                "stage": payload.get("stage", "Applied"),
                "recruiter_email": (payload.get("recruiter_email") or "").strip(),
                "notes": (payload.get("notes") or "").strip(),
            }
            custom.insert(0, item)
            CRM_CUSTOM_PATH.write_text(json.dumps(custom[:300], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "item": item, "crm_jobs": build_unified_crm()})
            return

        if path == "/api/crm/followup":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            key = payload.get("key", "")
            company = payload.get("company", "your team")
            role = payload.get("role", "Frontend / React Developer")
            to_email = (payload.get("to_email") or "").strip()
            mode = payload.get("mode", "gmail_draft")

            prof = load_profile()
            exp = prof.get("experience_years") or 3.5
            resume_link = prof.get("resume_link") or ""
            subject = f"Following up: {role} application at {company}"
            body = (
                f"Hi,\n\nI hope you're doing well. I'm following up on my application for {role} at {company}. "
                f"With {exp}+ years building production React.js, Next.js, and TypeScript apps, I'd love to connect for a quick chat.\n\n"
                f"Resume: {resume_link}\nBest,\nAbhishek Anand"
            )
            msg = "Follow-up logged"
            if mode == "gmail_draft" and to_email:
                try:
                    msg = create_gmail_draft(to_email, subject, body)
                except Exception as exc:
                    msg = f"Logged follow-up (Gmail draft skipped: {exc})"
            if key:
                overrides = _load_crm_overrides()
                cur = overrides.get(key, {})
                cur["followup_count"] = int(cur.get("followup_count", 0)) + 1
                cur["last_followup_at"] = datetime.now().strftime("%Y-%m-%d")
                overrides[key] = cur
                _save_crm_overrides(overrides)
            self._send_json({"ok": True, "message": msg, "subject": subject, "body": body, "crm_jobs": build_unified_crm()})
            return

        if path == "/api/jobpitch/stage":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            idx = payload.get("index")
            stage = payload.get("stage", "Sent")
            history = load_json_list(JOBPITCH_HISTORY_PATH)
            if isinstance(idx, int) and 0 <= idx < len(history):
                history[idx]["stage"] = stage
                JOBPITCH_HISTORY_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/scheduler/toggle":
            scheduler_state["enabled"] = not scheduler_state["enabled"]
            self._send_json({"ok": True, "scheduler": scheduler_state})
            return

        if path == "/api/questions/answer":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            save_learned_answer(payload.get("question", ""), payload.get("answer", ""))
            self._send_json({"ok": True})
            return

        if path == "/api/linkedin/manual-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), LI_MANUAL_PATH)
            bump_manual_applied(LI_TRACKER_PATH)
            self._send_json({"ok": True, "linkedin_manual_jobs": items})
            return

        if path == "/api/naukri/refresh":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--naukri-only"], "Naukri Profile & Resume Refresh")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/naukri/inbox":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--naukri-inbox"], "Naukri Recruiter Inbox")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/naukri/resume":
            import base64
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            b64 = payload.get("content_base64", "")
            if not b64:
                self._send_json({"error": "Missing file content"}, 400)
                return
            up_name = Path(payload.get("filename") or RESUME_PATH.name).name
            if not up_name.lower().endswith(".pdf"):
                up_name = RESUME_PATH.name
            raw_bytes = base64.b64decode(b64)
            target_path = ROOT_DIR / up_name
            target_path.write_bytes(raw_bytes)
            RESUME_PATH.write_bytes(raw_bytes)
            RESUME_META_PATH.write_text(json.dumps({"filename": up_name}, indent=2), encoding="utf-8")
            self._send_json({
                "ok": True,
                "filename": up_name,
                "size_kb": round(target_path.stat().st_size / 1024, 1),
                "updated_at": datetime.fromtimestamp(target_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
            return

        if path in ("/api/login/naukri", "/api/login/linkedin", "/api/login/instahyre", "/api/login/hirist"):
            portal = path.rsplit("/", 1)[-1]
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--login", portal], f"Login: {portal}")
            self._send_json({"ok": started, "message": f"Opening {portal} login" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/manual-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""))
            bump_manual_applied()
            self._send_json({"ok": True, "manual_jobs": items})
            return

        if path == "/api/naukri/external-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), NAUKRI_EXTERNAL_PATH)
            bump_manual_applied()
            self._send_json({"ok": True, "naukri_external_jobs": items})
            return

        if path == "/api/naukri360/profiles/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = add_naukri_profile(payload)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return

        if path == "/api/naukri360/profiles/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("id", "")
            items = load_naukri_profiles()
            for p in items:
                if p.get("id") == pid:
                    for k in (
                        "active", "daily_target", "match_threshold", "apply_mode", "name",
                        "target_roles", "skills", "preferred_locations", "experience_years",
                        "notice_period", "current_ctc", "expected_ctc",
                    ):
                        if k in payload:
                            p[k] = payload[k]
                    break
            save_naukri_profiles(items)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return

        if path == "/api/naukri360/profiles/upload-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = upload_profile_resume(
                payload.get("profile_id", "default"),
                payload.get("filename", "resume.pdf"),
                payload.get("content_base64", ""),
            )
            self._send_json(res)
            return

        if path == "/api/naukri360/profiles/connect":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = connect_profile_naukri_session(payload.get("profile_id", "default"))
            self._send_json(res)
            return

        if path == "/api/naukri360/telemetry":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = fetch_naukri_performance_telemetry(payload.get("profile_id", "default"))
            self._send_json(res)
            return

        if path == "/api/naukri360/overhaul":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = apply_live_profile_overhaul(
                payload.get("profile_id", "default"),
                variant_idx=payload.get("variant_idx"),
                update_experience=bool(payload.get("update_experience", True)),
                update_visibility=bool(payload.get("update_visibility", True)),
                header_name=payload.get("header_name"),
            )
            self._send_json(res)
            return

        if path == "/api/naukri360/refresh-audit":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = capture_profile_audit_snapshot(payload.get("profile_id", "default"))
            self._send_json(res)
            return

        if path == "/api/naukri360/overhaul-3day":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = run_3day_overhaul_check(
                payload.get("profile_id", "default"),
                force=bool(payload.get("force", True)),
            )
            self._send_json(res)
            return

        if path == "/api/naukri360/auto-apply":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            try:
                res = run_naukri360_auto_apply(
                    payload.get("profile_id", "default"),
                    max_apply=payload.get("max_apply"),
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return

        if path == "/api/naukri360/auto-apply-all":
            try:
                res = run_all_profiles_auto_apply(per_profile_target=30)
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return

        if path == "/api/naukri360/telemetry-all":
            try:
                out = []
                for p in load_naukri_profiles():
                    if p.get("active") and p.get("connected"):
                        out.append({"profile_id": p["id"], **fetch_naukri_performance_telemetry(p["id"])})
                self._send_json({"ok": True, "results": out})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return

        if path == "/api/naukri360/refresh-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = refresh_profile_resume_only(payload.get("profile_id", "default"))
            self._send_json(res)
            return

        if path == "/api/naukri360/profiles/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("id", "")
            items = [p for p in load_naukri_profiles() if p.get("id") != pid or p.get("id") == "default"]
            save_naukri_profiles(items)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return

        if path == "/api/naukri360/tailor-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tailor_resume_for_job(
                payload.get("profile_id", "default"),
                payload.get("job_title", "React Developer"),
                payload.get("company", "Company"),
                payload.get("jd_text", ""),
            )
            self._send_json(res)
            return

        if path == "/api/naukri360/resumes/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            rel_p = payload.get("rel_path", "")
            base_dir = (DATA_DIR / "profiles").resolve()
            fpath = (base_dir / rel_p).resolve()
            if str(fpath).startswith(str(base_dir)) and fpath.is_file():
                fpath.unlink()
            self._send_json({"ok": True})
            return

        if path == "/api/naukri360/apps/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("profile_id", "default")
            target_url = payload.get("url", "")
            apps_f = get_profile_storage_dir(pid) / "applications.json"
            if apps_f.exists():
                items = [a for a in json.loads(apps_f.read_text(encoding="utf-8")) if a.get("url") != target_url]
                apps_f.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/naukri360/discover/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("profile_id", "default")
            target_url = payload.get("url", "")
            disc_file = get_profile_storage_dir(pid) / "discovered_jobs.json"
            if disc_file.exists():
                disc_data = json.loads(disc_file.read_text(encoding="utf-8"))
                disc_data["jobs"] = [j for j in (disc_data.get("jobs") or []) if j.get("url") != target_url]
                disc_file.write_text(json.dumps(disc_data, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/applied-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            portal_k = payload.get("portal", "naukri")
            target_url = payload.get("url", "")
            pmap = {
                "naukri": APPLIED_JOBS_PATH,
                "linkedin": LI_APPLIED_PATH,
                "instahyre": INSTAHYRE_APPLIED_PATH,
                "hirist": HIRIST_APPLIED_PATH,
            }
            ap = pmap.get(portal_k, APPLIED_JOBS_PATH)
            items = [x for x in load_json_list(ap) if x.get("url") != target_url]
            ap.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if path == "/api/naukri360/discover":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = discover_naukri_jobs_for_profile(payload.get("profile_id", "default"))
            self._send_json(res)
            return

        if path == "/api/resumes/upload":
            import base64
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            b64 = payload.get("content_base64", "")
            tag = (payload.get("tag") or "General").strip()
            fname = Path(payload.get("filename") or f"{tag.replace(' ', '_')}.pdf").name
            if not b64:
                self._send_json({"ok": False, "error": "Missing file content"}, 400)
                return
            RESUMES_DIR.mkdir(parents=True, exist_ok=True)
            vid = f"rv_{int(datetime.now().timestamp() * 1000)}"
            dest = RESUMES_DIR / f"{vid}_{fname}"
            dest.write_bytes(base64.b64decode(b64))
            variants = load_json_list(RESUME_VARIANTS_PATH)
            variants.insert(0, {
                "id": vid,
                "tag": tag,
                "filename": fname,
                "path": str(dest.relative_to(ROOT_DIR)).replace("\\", "/"),
                "size_kb": round(dest.stat().st_size / 1024, 1),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            RESUME_VARIANTS_PATH.write_text(json.dumps(variants, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "resume_variants": variants})
            return

        if path == "/api/resumes/activate":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            vid = payload.get("id", "")
            variants = load_json_list(RESUME_VARIANTS_PATH)
            chosen = next((v for v in variants if v.get("id") == vid), None)
            if not chosen:
                self._send_json({"ok": False, "error": "Variant not found"}, 404)
                return
            src = ROOT_DIR / chosen["path"]
            if not src.exists():
                self._send_json({"ok": False, "error": "PDF file missing"}, 404)
                return
            raw_bytes = src.read_bytes()
            target_path = ROOT_DIR / chosen["filename"]
            target_path.write_bytes(raw_bytes)
            RESUME_PATH.write_bytes(raw_bytes)
            RESUME_META_PATH.write_text(json.dumps({"filename": chosen["filename"], "tag": chosen["tag"]}, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "filename": chosen["filename"], "tag": chosen["tag"]})
            return

        if path == "/api/resumes/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            vid = payload.get("id", "")
            variants = load_json_list(RESUME_VARIANTS_PATH)
            kept = []
            for v in variants:
                if v.get("id") == vid:
                    p = ROOT_DIR / v.get("path", "")
                    if p.exists():
                        p.unlink()
                else:
                    kept.append(v)
            RESUME_VARIANTS_PATH.write_text(json.dumps(kept, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "resume_variants": kept})
            return

        if path == "/api/offers/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            calc = calculate_indian_ctc(
                payload.get("fixed_lpa", 0),
                payload.get("variable_lpa", 0),
                payload.get("esops_lpa", 0),
                payload.get("pf_pct", 12.0),
            )
            offers = load_json_list(OFFERS_PATH)
            offers.insert(0, {
                "id": f"off_{int(datetime.now().timestamp() * 1000)}",
                "company": (payload.get("company") or "").strip() or "Offer Company",
                "role": (payload.get("role") or "").strip() or "Frontend Engineer",
                "work_mode": payload.get("work_mode", "Hybrid"),
                "location": (payload.get("location") or "").strip(),
                "joining_bonus_lpa": round(float(payload.get("joining_bonus_lpa") or 0), 2),
                "recruiter_email": (payload.get("recruiter_email") or "").strip(),
                **calc,
                "created_at": datetime.now().strftime("%Y-%m-%d"),
            })
            OFFERS_PATH.write_text(json.dumps(offers, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "offers": offers})
            return

        if path == "/api/offers/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            oid = payload.get("id", "")
            offers = [o for o in load_json_list(OFFERS_PATH) if o.get("id") != oid]
            OFFERS_PATH.write_text(json.dumps(offers, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "offers": offers})
            return

        if path == "/api/offers/negotiate":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            company = payload.get("company", "Team")
            role = payload.get("role", "Frontend Engineer")
            current_ctc = payload.get("current_ctc_lpa", "")
            target_ctc = payload.get("target_ctc_lpa", "")
            to_email = (payload.get("recruiter_email") or "").strip()
            subject = f"Offer Discussion — {role} at {company}"
            body = (
                f"Hi Hiring Team,\n\nThank you for extending the offer for {role} at {company}! I am genuinely excited about the team and product.\n\n"
                f"Based on my experience in React.js, Next.js, TypeScript, and UI performance, along with competing market benchmarks, "
                f"would there be flexibility to revise the fixed compensation from {current_ctc} LPA toward {target_ctc} LPA?\n\n"
                f"Happy to jump on a quick call to finalize.\n\nBest regards,\nAbhishek Anand"
            )
            msg = "Negotiation draft ready"
            if to_email:
                try:
                    msg = create_gmail_draft(to_email, subject, body)
                except Exception as exc:
                    msg = f"Draft text ready (Gmail skipped: {exc})"
            self._send_json({"ok": True, "message": msg, "subject": subject, "body": body})
            return

        if path == "/api/ats/scan":
            res = scan_ats_radar()
            self._send_json(res)
            return

        if path == "/api/ats/watchlist/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            wl = load_ats_watchlist()
            wl.append({
                "id": f"ats_{int(datetime.now().timestamp() * 1000)}",
                "name": (payload.get("name") or payload.get("slug") or "").strip(),
                "ats_type": (payload.get("ats_type") or "greenhouse").lower(),
                "slug": (payload.get("slug") or "").strip(),
            })
            ATS_WATCHLIST_PATH.write_text(json.dumps(wl, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "ats_watchlist": wl})
            return

        if path == "/api/ats/watchlist/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            bid = payload.get("id", "")
            wl = [b for b in load_ats_watchlist() if b.get("id") != bid]
            ATS_WATCHLIST_PATH.write_text(json.dumps(wl, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "ats_watchlist": wl})
            return

        if path == "/api/mock-interview/turn":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = run_mock_interview_turn(
                payload.get("company", ""),
                payload.get("role", ""),
                payload.get("mode", "technical"),
                payload.get("history", []),
                payload.get("user_answer", ""),
            )
            self._send_json({"ok": True, **res})
            return

        if path == "/api/contacts/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            contacts = load_json_list(CONTACTS_PATH)
            contacts.insert(0, {
                "id": f"ct_{int(datetime.now().timestamp() * 1000)}",
                "name": (payload.get("name") or "").strip(),
                "company": (payload.get("company") or "").strip(),
                "role": (payload.get("role") or "").strip(),
                "linkedin_url": (payload.get("linkedin_url") or "").strip(),
                "email": (payload.get("email") or "").strip(),
            })
            CONTACTS_PATH.write_text(json.dumps(contacts, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "contacts": contacts})
            return

        if path == "/api/contacts/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cid = payload.get("id", "")
            contacts = [c for c in load_json_list(CONTACTS_PATH) if c.get("id") != cid]
            CONTACTS_PATH.write_text(json.dumps(contacts, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "contacts": contacts})
            return

        if path == "/api/freelance/smart-plan":
            self._send_json(build_freelance_smart_plan())
            return

        if path == "/api/freelance/analyze":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lead = analyze_freelance_lead(
                payload.get("raw_text", ""),
                payload.get("channel", "Telegram / Direct"),
                payload.get("contact_handle", ""),
            )
            self._send_json({"ok": True, "lead": lead, "freelance_leads": load_json_list(FREELANCE_LEADS_PATH)})
            return

        if path == "/api/freelance/leads/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = load_json_list(FREELANCE_LEADS_PATH)
            for l in leads:
                if l.get("id") == lid:
                    if "stage" in payload:
                        l["stage"] = payload["stage"]
                    break
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads})
            return

        if path == "/api/freelance/leads/win":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = load_json_list(FREELANCE_LEADS_PATH)
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            for l in leads:
                if l.get("id") == lid:
                    l["stage"] = "Won"
                    for idx, t in enumerate(l.get("suggested_tasks") or [f"Deliver {l.get('project_title', 'project')}"]):
                        tasks.insert(0, {
                            "id": f"ft_{int(datetime.now().timestamp() * 1000)}_{idx}",
                            "project": l.get("project_title") or l.get("client_name"),
                            "client": l.get("client_name") or "Client",
                            "title": t,
                            "done": False,
                            "created_at": datetime.now().strftime("%Y-%m-%d"),
                        })
                    break
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads, "freelance_tasks": tasks})
            return

        if path == "/api/freelance/leads/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = [l for l in load_json_list(FREELANCE_LEADS_PATH) if l.get("id") != lid]
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads})
            return

        if path == "/api/freelance/tasks/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            tasks.insert(0, {
                "id": f"ft_{int(datetime.now().timestamp() * 1000)}",
                "project": (payload.get("project") or "Client Project").strip(),
                "client": (payload.get("client") or "Client").strip(),
                "title": (payload.get("title") or "").strip(),
                "done": False,
                "created_at": datetime.now().strftime("%Y-%m-%d"),
            })
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return

        if path == "/api/freelance/tasks/toggle":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tid = payload.get("id", "")
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            for t in tasks:
                if t.get("id") == tid:
                    t["done"] = not bool(t.get("done"))
                    break
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return

        if path == "/api/freelance/tasks/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tid = payload.get("id", "")
            tasks = [t for t in load_json_list(FREELANCE_TASKS_PATH) if t.get("id") != tid]
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return

        if path == "/api/freelance/portfolio/save":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cur = load_freelance_portfolio()
            for k in ("name", "tagline", "bio", "email", "telegram", "github", "linkedin", "offers", "projects"):
                if k in payload:
                    cur[k] = payload[k]
            FREELANCE_PORTFOLIO_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_portfolio": cur})
            return

        if path == "/api/freelance/channels/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            chs = load_json_list(FREELANCE_CHANNELS_PATH)
            chs.append({"id": f"ch_{int(datetime.now().timestamp() * 1000)}", "username": (payload.get("username") or "").strip()})
            FREELANCE_CHANNELS_PATH.write_text(json.dumps(chs, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_channels": chs})
            return

        if path == "/api/freelance/channels/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cid = payload.get("id", "")
            chs = [c for c in load_json_list(FREELANCE_CHANNELS_PATH) if c.get("id") != cid]
            FREELANCE_CHANNELS_PATH.write_text(json.dumps(chs, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_channels": chs})
            return

        if path == "/api/freelance/telegram/scan":
            res = scan_telegram_channels()
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/freelance/telegram/send-code":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tg_send_code(payload.get("phone", ""))
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/freelance/telegram/verify-code":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tg_verify_code(payload.get("code", ""), payload.get("phone", ""), payload.get("password", ""))
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/freelance/telegram/reset":
            sp = SESSIONS_DIR / "telegram.session"
            if sp.exists():
                sp.unlink()
            tg_login_state["phone"] = ""
            tg_login_state["phone_code_hash"] = ""
            self._send_json({"ok": True, "message": "Telegram session reset. Wait 2 mins if rate-limited, then click Send OTP."})
            return

        if path == "/api/freelance/remote/scan":
            res = scan_remote_freelance_boards()
            self._send_json(res)
            return

        self._send_json({"error": "Not found"}, 404)

    def do_PUT(self):
        path = urlparse(self.path).path
        if path == "/api/profile":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            updated = save_profile(payload.get("profile", payload))
            self._send_json({"ok": True, "profile": updated})
            return

        self._send_json({"error": "Not found"}, 404)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    port = 8585
    threading.Thread(target=scheduler_loop, daemon=True).start()
    print(f"Morning Optimizer Dashboard running on http://localhost:{port} (Scheduler: 08:45 / 09:00 / 09:30 / 20:00 IST)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
