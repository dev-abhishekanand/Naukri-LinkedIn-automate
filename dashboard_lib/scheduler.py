"""In-process IST slot scheduler.

Reliability semantics:
- A slot is marked completed only *after* its job finishes successfully
  (subprocess exit code 0, or thread target returning without error).
- Failed slots are retried on later ticks, up to 2 attempts per day.
- While a job is running (in-flight thread or pending subprocess), its
  slot is never re-triggered.
- If the runner is busy with a manual run, the slot stays pending and is
  started on a later tick instead of being burned for the day.
"""
from datetime import datetime, timedelta, timezone
import json
import sys
import threading
import time
import uuid
from optimizer.naukri360 import check_profile_sessions, load_naukri_profiles, refresh_profile_resume_only, run_3day_overhaul_check, run_all_profiles_auto_apply
from optimizer.storage import atomic_write_json, log_portal_line
from .constants import SCHEDULER_STATE_PATH
from .digest import send_morning_digest
from .interviews import scan_gmail_interviews
from .processes import run_subprocess
from .profile import _get_env_or_profile
from .state import run_state, scheduler_state, state_lock

_MAX_ATTEMPTS = 2
_inflight_slots: set[str] = set()
_pending_subprocess: dict[str, tuple[list, str]] = {}
_last_scheduler_error = ""


def _load_scheduler_state() -> dict:
    state = {"completed": [], "attempts": {}, "failed": {}}
    if not SCHEDULER_STATE_PATH.exists():
        return state
    try:
        data = json.loads(SCHEDULER_STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            state["completed"] = list(data.get("completed") or [])
            state["attempts"] = dict(data.get("attempts") or {})
            state["failed"] = dict(data.get("failed") or {})
    except Exception:
        pass
    return state


def _save_scheduler_state(state: dict) -> None:
    completed = sorted(set(state.get("completed") or []))[-60:]
    attempts = {k: v for k, v in (state.get("attempts") or {}).items() if k not in completed}
    failed = {k: v for k, v in (state.get("failed") or {}).items() if k not in completed}
    atomic_write_json(
        SCHEDULER_STATE_PATH,
        {"completed": completed, "attempts": attempts, "failed": failed},
    )


def _load_completed_slots() -> set[str]:
    return set(_load_scheduler_state()["completed"])


def _mark_slot_completed(slot_key: str):
    state = _load_scheduler_state()
    completed = set(state["completed"])
    completed.add(slot_key)
    state["completed"] = sorted(completed)
    state["attempts"].pop(slot_key, None)
    state["failed"].pop(slot_key, None)
    _save_scheduler_state(state)


def _slot_attempts(slot_key: str) -> int:
    try:
        return int(_load_scheduler_state()["attempts"].get(slot_key, 0))
    except Exception:
        return 0


def _record_slot_attempt(slot_key: str) -> int:
    state = _load_scheduler_state()
    attempts = int(state["attempts"].get(slot_key, 0)) + 1
    state["attempts"][slot_key] = attempts
    _save_scheduler_state(state)
    return attempts


def _record_slot_failure(slot_key: str, error: str):
    state = _load_scheduler_state()
    state["failed"][slot_key] = error
    _save_scheduler_state(state)


def _slot_due(slot_key: str, completed: set[str]) -> bool:
    return (
        slot_key not in completed
        and slot_key not in _inflight_slots
        and slot_key not in _pending_subprocess
        and _slot_attempts(slot_key) < _MAX_ATTEMPTS
    )


def _run_tracked_slot(slot_key: str, fn, *args, **kwargs):
    try:
        res = fn(*args, **kwargs)
        if isinstance(res, dict) and (res.get("skipped") or res.get("ok") is False):
            _record_slot_failure(slot_key, str(res.get("reason") or res.get("error") or "job_reported_failure"))
            return
        _mark_slot_completed(slot_key)
    except Exception as exc:
        _record_slot_failure(slot_key, f"{type(exc).__name__}: {exc}")
    finally:
        _inflight_slots.discard(slot_key)


def _start_tracked_thread(slot_key: str, fn, *args, **kwargs) -> bool:
    if slot_key in _inflight_slots:
        return False
    _record_slot_attempt(slot_key)
    _inflight_slots.add(slot_key)
    threading.Thread(target=_run_tracked_slot, args=(slot_key, fn, *args), kwargs=kwargs, daemon=True).start()
    return True


def _start_pending_subprocess(slot_key: str, cmd: list, label: str) -> bool:
    if run_subprocess(cmd, label):
        _record_slot_attempt(slot_key)
        _pending_subprocess[slot_key] = (cmd, label)
        return True
    # Runner busy (e.g. manual run): keep the slot pending for a later tick.
    _pending_subprocess[slot_key] = (cmd, label)
    return False


def _resolve_pending_subprocess():
    for slot_key, (cmd, label) in list(_pending_subprocess.items()):
        with state_lock:
            running = run_state["is_running"]
            task = run_state.get("task", "")
            code = run_state.get("last_exit_code")
        if running:
            continue
        if task == label and code is not None:
            # Our scheduled subprocess just finished.
            del _pending_subprocess[slot_key]
            if code == 0:
                _mark_slot_completed(slot_key)
            else:
                _record_slot_failure(slot_key, f"exit_code={code}")
                if _slot_attempts(slot_key) < _MAX_ATTEMPTS:
                    _start_pending_subprocess(slot_key, cmd, label)
            continue
        if task != label:
            # Never started (runner was busy) or superseded by another run:
            # try to start it now that the runner is free.
            if _slot_attempts(slot_key) < _MAX_ATTEMPTS:
                _start_pending_subprocess(slot_key, cmd, label)
            else:
                del _pending_subprocess[slot_key]


def _send_telegram_alert(text: str) -> None:
    import urllib.request

    token = _get_env_or_profile("telegram_bot_token", "TELEGRAM_BOT_TOKEN")
    chat = _get_env_or_profile("telegram_chat_id", "TELEGRAM_CHAT_ID")
    if not token or not chat:
        log_portal_line("scheduler", f"Telegram alert not sent (bot token/chat missing): {text}")
        return
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=json.dumps({"chat_id": chat, "text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=15).close()
    except Exception as exc:
        log_portal_line("scheduler", f"Telegram alert failed: {exc}")


def _session_watchdog_run() -> dict:
    results = check_profile_sessions()
    invalid = [r for r in results if not r.get("valid")]
    summary = ", ".join(f"{r['profile_id']}:{'OK' if r.get('valid') else 'EXPIRED'}" for r in results) or "no active profiles"
    log_portal_line("scheduler", f"Session watchdog: {summary}")
    if invalid:
        names = ", ".join(r["profile_id"] for r in invalid)
        _send_telegram_alert(
            f"Naukri session expired for: {names}. Auto-apply will be skipped for those accounts. "
            "Re-login from the dashboard Naukri360 screen (Connect button) before 09:00."
        )
    # The check itself ran successfully; expiry is reported, not retried.
    return {"ok": True, "results": results, "invalid": [r["profile_id"] for r in invalid]}


def scheduler_loop():
    global _last_scheduler_error
    ist = timezone(timedelta(hours=5, minutes=30))
    schedule_jobs = [
        ("08:30", "__session_watchdog__", "Scheduled 8:30 AM Naukri Session Watchdog"),
        ("08:45", [sys.executable, "-u", "morning_optimizer.py"], "Scheduled 8:45 AM Profile Optimizer"),
        ("09:00", [sys.executable, "-u", "morning_optimizer.py", "--apply-all-seq", "--max-apply", "25", "--job-age", "2", "--time-limit", "0"], "Scheduled Sequential Auto-Apply (LinkedIn -> Instahyre -> Hirist)"),
        ("09:05", None, "Scheduled Daily Morning Digest"),
        ("20:00", "__scan_interviews__", "Scheduled 8:00 PM Evening Gmail Interview Scan"),
    ]
    while True:
        try:
            _resolve_pending_subprocess()
            if scheduler_state["enabled"] and not run_state["is_running"]:
                now = datetime.now(ist)
                today_str = now.strftime("%Y-%m-%d")
                hhmm = now.strftime("%H:%M")
                completed = _load_completed_slots()

                for slot_hhmm, cmd, label in schedule_jobs:
                    slot_key = f"{today_str} {slot_hhmm}"
                    if hhmm >= slot_hhmm and _slot_due(slot_key, completed):
                        scheduler_state["last_slot"] = slot_key
                        if cmd is None:
                            _record_slot_attempt(slot_key)
                            try:
                                send_morning_digest()
                                _mark_slot_completed(slot_key)
                            except Exception as exc:
                                _record_slot_failure(slot_key, f"{type(exc).__name__}: {exc}")
                        elif cmd == "__scan_interviews__":
                            _start_tracked_thread(slot_key, scan_gmail_interviews, days_back=1, notify=True)
                        elif cmd == "__session_watchdog__":
                            _start_tracked_thread(slot_key, _session_watchdog_run)
                        else:
                            _start_pending_subprocess(slot_key, cmd, label)
                        break

                # Daily 09:00 IST Naukri 360 auto-apply + independent LinkedIn 25/day Easy Apply
                if hhmm >= "09:00":
                    n360_key = f"{today_str} naukri360_60day"
                    if _slot_due(n360_key, completed):
                        _start_tracked_thread(n360_key, run_all_profiles_auto_apply, per_profile_target=30, run_id=uuid.uuid4().hex[:12])
                    li_key = f"{today_str} linkedin_25day"
                    if _slot_due(li_key, completed):
                        _start_pending_subprocess(
                            li_key,
                            [sys.executable, "-u", "morning_optimizer.py", "--apply-linkedin", "--max-apply", "25", "--job-age", "2", "--time-limit", "0"],
                            "Scheduled LinkedIn 25/Day Easy Apply",
                        )

                # Daily 08:45 AM resume freshness refresh + Periodic 3-day Naukri 360 overhaul check
                if hhmm >= "08:45":
                    fresh_key = f"{today_str} daily_resume_refresh"
                    if _slot_due(fresh_key, completed):
                        def _refresh_all_resumes():
                            for np_item in load_naukri_profiles():
                                if np_item.get("active") and np_item.get("connected"):
                                    refresh_profile_resume_only(np_item["id"])
                        _start_tracked_thread(fresh_key, _refresh_all_resumes)

                    three_day_key = f"{today_str} 3day_overhaul"
                    if _slot_due(three_day_key, completed):
                        def _check_all_3day():
                            for np_item in load_naukri_profiles():
                                if np_item.get("active") and np_item.get("connected"):
                                    run_3day_overhaul_check(np_item["id"], force=False)
                        _start_tracked_thread(three_day_key, _check_all_3day)
            _last_scheduler_error = ""
        except Exception as exc:
            msg = f"{type(exc).__name__}: {exc}"
            if msg != _last_scheduler_error:
                _last_scheduler_error = msg
                try:
                    log_portal_line("scheduler", f"scheduler_loop error: {msg}")
                except Exception:
                    pass
        time.sleep(20)
