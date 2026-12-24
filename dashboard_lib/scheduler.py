"""In-process IST slot scheduler."""

from datetime import datetime, timedelta, timezone
import json
import sys
import threading
import time
from optimizer.naukri360 import load_naukri_profiles, refresh_profile_resume_only, run_3day_overhaul_check, run_all_profiles_auto_apply
from .constants import SCHEDULER_STATE_PATH
from .digest import send_morning_digest
from .interviews import scan_gmail_interviews
from .processes import run_subprocess
from .state import run_state, scheduler_state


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

