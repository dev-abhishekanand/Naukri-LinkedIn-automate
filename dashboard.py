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

ROOT_DIR = Path(__file__).resolve().parent
PROFILE_PATH = ROOT_DIR / "profile.yaml"
DIST_DIR = ROOT_DIR / "frontend" / "dist"
SESSIONS_DIR = ROOT_DIR / "sessions"
MANUAL_JOBS_PATH = ROOT_DIR / "manual_apply_jobs.json"
APPLIED_JOBS_PATH = ROOT_DIR / "applied_jobs.json"
INBOX_PATH = ROOT_DIR / "naukri_inbox.json"
RESUME_PATH = ROOT_DIR / "Abhishek_Anand_Resume.pdf"
RESUME_META_PATH = ROOT_DIR / "resume_meta.json"
DAILY_TRACKER_PATH = ROOT_DIR / "daily_tracker.json"
JOBPITCH_HISTORY_PATH = ROOT_DIR / "jobpitch_history.json"
SCHEDULER_STATE_PATH = ROOT_DIR / "scheduler_state.json"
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

LI_MANUAL_PATH = ROOT_DIR / "linkedin_manual_jobs.json"
LI_APPLIED_PATH = ROOT_DIR / "linkedin_applied_jobs.json"
LI_TRACKER_PATH = ROOT_DIR / "linkedin_daily_tracker.json"

INSTAHYRE_MANUAL_PATH = ROOT_DIR / "instahyre_manual_jobs.json"
INSTAHYRE_APPLIED_PATH = ROOT_DIR / "instahyre_applied_jobs.json"
INSTAHYRE_TRACKER_PATH = ROOT_DIR / "instahyre_daily_tracker.json"

HIRIST_MANUAL_PATH = ROOT_DIR / "hirist_manual_jobs.json"
HIRIST_APPLIED_PATH = ROOT_DIR / "hirist_applied_jobs.json"
HIRIST_TRACKER_PATH = ROOT_DIR / "hirist_daily_tracker.json"

LEARNED_ANSWERS_PATH = ROOT_DIR / "learned_answers.json"
PENDING_QUESTIONS_PATH = ROOT_DIR / "pending_questions.json"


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
        {"time": "09:00 - 09:30 IST", "label": "Naukri Auto-Apply (Max 25)"},
        {"time": "09:30 - 10:00 IST", "label": "LinkedIn Easy Apply (Max 25)"},
        {"time": "10:00 - 10:20 IST", "label": "Instahyre Auto-Apply (Max 25)"},
        {"time": "10:20 - 10:45 IST", "label": "Hirist Auto-Apply (Max 25)"},
        {"time": "10:50 IST", "label": "Daily Morning Digest"},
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
        ("09:00", [sys.executable, "-u", "morning_optimizer.py", "--apply-naukri", "--max-apply", "25", "--job-age", "2", "--time-limit", "30"], "Scheduled 9:00 AM Naukri Auto-Apply (25)"),
        ("09:30", [sys.executable, "-u", "morning_optimizer.py", "--apply-linkedin", "--max-apply", "25", "--job-age", "2", "--time-limit", "30"], "Scheduled 9:30 AM LinkedIn Easy Apply (25)"),
        ("10:00", [sys.executable, "-u", "morning_optimizer.py", "--apply-instahyre", "--max-apply", "25", "--time-limit", "20"], "Scheduled 10:00 AM Instahyre Auto-Apply (25)"),
        ("10:20", [sys.executable, "-u", "morning_optimizer.py", "--apply-hirist", "--max-apply", "25", "--time-limit", "25"], "Scheduled 10:20 AM Hirist Auto-Apply (25)"),
        ("10:50", None, "Scheduled 10:50 AM Daily Morning Digest"),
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
                        else:
                            run_subprocess(cmd, label)
                        break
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

    user = _get_env_or_profile("gmail_user", "GMAIL_USER")
    pwd = _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD")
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

    g_user = _get_env_or_profile("gmail_user", "GMAIL_USER")
    g_pwd = _get_env_or_profile("gmail_app_password", "GMAIL_APP_PASSWORD")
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
        "direct_subject": f"Application for {role} | {exp}+ Yrs React / Next.js / TypeScript",
        "direct_body": (
            f"Hi Hiring Team,\n\nI noticed {company} is hiring for {role}. With {exp}+ years building "
            f"high-performance web apps in {', '.join(skills[:4])}, I'd love to contribute.\n\n"
            f"Resume: {resume_link}\nBest,\nAbhishek Anand"
        ),
        "referral_subject": f"Quick Referral Request — {role} at {company}",
        "referral_body": (
            f"Hi,\n\nI'm applying for {role} at {company} ({exp}+ yrs in React.js, Next.js, TypeScript). "
            f"Would you be open to referring me?\nResume: {resume_link}\nThanks,\nAbhishek"
        ),
        "linkedin_dm": (
            f"Hi! Saw {company} is hiring for {role}. I have {exp}+ yrs in React.js, Next.js & TypeScript "
            f"and would love to connect. Resume: {resume_link}"
        ),
        "whatsapp_msg": (
            f"Hi, applying for {role} at {company} ({exp}+ yrs React/Next.js/TS). Resume: {resume_link}"
        ),
        "followup_subject": f"Following up: {role} at {company}",
        "followup_body": (
            f"Hi,\n\nFollowing up on my application for {role} at {company}. Happy to share a quick demo or chat this week.\n\nBest,\nAbhishek"
        ),
        "tailored_bullets": [
            f"Architected scalable {role} features using React.js, Next.js, TypeScript, and Redux, improving Core Web Vitals.",
            "Built reusable component libraries with Tailwind CSS and optimized bundle size and API caching.",
            "Integrated RESTful & GraphQL APIs with Node.js/Express backends and automated CI/CD checks.",
            "Collaborated across product & design teams to ship responsive, accessible UIs on tight timelines.",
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
        "direct_subject, direct_body, referral_subject, referral_body, linkedin_dm, whatsapp_msg, "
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

    history = load_json_list(JOBPITCH_HISTORY_PATH)
    history.insert(0, {
        "id": str(int(datetime.now().timestamp() * 1000)),
        "company": parsed.get("company", ""),
        "role": parsed.get("role", ""),
        "recruiter_email": parsed.get("recruiter_email", ""),
        "whatsapp_phone": parsed.get("whatsapp_phone", ""),
        "ats_score": parsed.get("ats_score", 0),
        "stage": "Sent",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "result": parsed,
    })
    JOBPITCH_HISTORY_PATH.write_text(json.dumps(history[:50], indent=2), encoding="utf-8")
    return parsed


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
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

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
            snapshot["manual_jobs"] = load_manual_jobs()
            applied = load_json_list(APPLIED_JOBS_PATH)
            today_str = datetime.now().strftime("%Y-%m-%d")
            snapshot["applied_jobs"] = applied
            snapshot["applied_today"] = sum(1 for j in applied if j.get("date") == today_str)
            snapshot["naukri_inbox"] = load_json_list(INBOX_PATH)
            snapshot["daily_tracker"] = load_daily_tracker(DAILY_TRACKER_PATH)
            li_applied = load_json_list(LI_APPLIED_PATH)
            snapshot["linkedin_manual_jobs"] = load_json_list(LI_MANUAL_PATH)
            snapshot["linkedin_applied_jobs"] = li_applied
            snapshot["linkedin_applied_today"] = sum(1 for j in li_applied if j.get("date") == today_str)
            snapshot["linkedin_daily_tracker"] = load_daily_tracker(LI_TRACKER_PATH)
            ih_applied = load_json_list(INSTAHYRE_APPLIED_PATH)
            snapshot["instahyre_manual_jobs"] = load_json_list(INSTAHYRE_MANUAL_PATH)
            snapshot["instahyre_applied_jobs"] = ih_applied
            snapshot["instahyre_applied_today"] = sum(1 for j in ih_applied if j.get("date") == today_str)
            snapshot["instahyre_daily_tracker"] = load_daily_tracker(INSTAHYRE_TRACKER_PATH)
            hi_applied = load_json_list(HIRIST_APPLIED_PATH)
            snapshot["hirist_manual_jobs"] = load_json_list(HIRIST_MANUAL_PATH)
            snapshot["hirist_applied_jobs"] = hi_applied
            snapshot["hirist_applied_today"] = sum(1 for j in hi_applied if j.get("date") == today_str)
            snapshot["hirist_daily_tracker"] = load_daily_tracker(HIRIST_TRACKER_PATH)
            snapshot["jobpitch_history"] = load_json_list(JOBPITCH_HISTORY_PATH)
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
            self._send_json(snapshot)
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

        if path == "/api/apply/naukri":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cmd = [
                sys.executable, "-u", "morning_optimizer.py", "--apply-naukri",
                "--max-apply", str(payload.get("max_apply", 25)),
                "--job-age", str(payload.get("job_age", 2)),
            ]
            if payload.get("locations"):
                cmd.extend(["--locations", str(payload["locations"])])
            if payload.get("work_mode"):
                cmd.extend(["--work-mode", str(payload["work_mode"])])
            started = run_subprocess(cmd, "Naukri Auto-Apply")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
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
    print(f"Morning Optimizer Dashboard running on http://localhost:{port} (Scheduler: 08:45 / 09:00 / 09:30 IST)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
