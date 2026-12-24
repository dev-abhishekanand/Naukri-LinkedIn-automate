"""In-process runtime state shared by dashboard modules.

All mutable values are kept as module-level objects so every importer sees
the same instances (mutate them in place; never rebind).
"""

import threading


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
        {"time": "08:30 IST", "label": "Naukri Session Watchdog (alerts on expired login)"},
        {"time": "08:45 IST", "label": "Profile & Resume Optimize Only"},
        {"time": "09:00 IST", "label": "Naukri360 Auto-Apply + Sequential Portal Apply (LinkedIn → Instahyre → Hirist, 25 each)"},
        {"time": "09:05 IST", "label": "Daily Morning Digest (after sequential chain)"},
        {"time": "20:00 IST", "label": "Evening Gmail Interview & Assessment Scan"},
    ],
}




active_proc_ref: list = [None]

