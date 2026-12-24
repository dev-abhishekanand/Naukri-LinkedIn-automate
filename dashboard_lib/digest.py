"""Daily morning digest (Telegram + email)."""

from datetime import datetime
import json
from .constants import APPLIED_JOBS_PATH, HIRIST_APPLIED_PATH, HIRIST_MANUAL_PATH, INSTAHYRE_APPLIED_PATH, INSTAHYRE_MANUAL_PATH, LI_APPLIED_PATH, LI_MANUAL_PATH, MANUAL_JOBS_PATH, PENDING_QUESTIONS_PATH
from .profile import _get_env_or_profile
from .state import run_state, state_lock
from .storage import get_active_resume_path, load_json_list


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

