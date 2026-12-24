"""Telethon-based Telegram channel scanning and login flow."""

from datetime import datetime, timedelta, timezone
from .constants import FREELANCE_CHANNELS_PATH, FREELANCE_LEADS_PATH, SESSIONS_DIR
from .freelance import analyze_freelance_lead
from .profile import _get_env_or_profile
from .state import tg_login_state
from .storage import load_json_list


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

