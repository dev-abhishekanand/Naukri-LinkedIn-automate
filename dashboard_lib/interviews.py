"""Gmail interview/assessment scanning and classification."""

from datetime import datetime, timedelta
import json
from .constants import INTERVIEWS_PATH, INTERVIEW_SCAN_META_PATH
from .profile import _get_env_or_profile, get_gemini_key
from .state import run_state, state_lock
from .storage import load_json_list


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

