"""Core automation / process-control POST routes."""

from pathlib import Path
import json
import sys
import threading
import uuid
from datetime import datetime
from optimizer.naukri360 import run_all_profiles_auto_apply
from ..constants import RESUME_META_PATH, RESUME_PATH, ROOT_DIR
from ..digest import send_morning_digest
from ..interviews import scan_gmail_interviews
from ..processes import run_subprocess, stop_subprocess
from ..state import run_state, scheduler_state, state_lock
from ..storage import save_learned_answer


class AutomationRoutesMixin:
    def handle_post_automation(self, path: str) -> bool:
        if path == "/api/run":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py"], "Morning Optimizer (Naukri + LinkedIn)")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return True

        if path == "/api/stop":
            stopped = stop_subprocess()
            self._send_json({"ok": True, "stopped": stopped})
            return True

        if path == "/api/apply/naukri":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            max_a = int(payload.get("max_apply", 30))
            dry_run = bool(payload.get("dry_run", False))
            run_id = uuid.uuid4().hex[:12]
            with state_lock:
                if run_state["is_running"]:
                    self._send_json({"ok": False, "message": "Already running"}, 409)
                    return True
                run_state["is_running"] = True
                run_state["last_run"] = "Naukri 360 Auto-Apply (Primary + Secondary)"
                run_state["last_status"] = f"running run={run_id}"
                run_state["run_id"] = run_id

            def _run_naukri_both():
                from optimizer.storage import log_portal_line
                log_portal_line("naukri", "Started Naukri 360 Auto-Apply across Primary & Secondary profiles...")
                try:
                    res = run_all_profiles_auto_apply(per_profile_target=max_a, dry_run=dry_run, run_id=run_id)
                    status = f"success (applied={res.get('total_applied', 0)})" if res.get("ok") else f"failed ({res.get('reason', 'unknown')})"
                    with state_lock:
                        run_state["last_status"] = status
                    log_portal_line("naukri", f"Completed Naukri 360 Auto-Apply: total_applied={res.get('total_applied', 0)}")
                except Exception as exc:
                    with state_lock:
                        run_state["last_status"] = f"error: {exc}"
                    log_portal_line("naukri", f"Naukri 360 Auto-Apply error: {exc}")
                finally:
                    with state_lock:
                        run_state["is_running"] = False

            threading.Thread(target=_run_naukri_both, daemon=True).start()
            self._send_json({"ok": True, "message": "Started Naukri 360 Auto-Apply (Both Profiles)"})
            return True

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
            return True

        if path == "/api/linkedin/refresh":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--linkedin-only"], "LinkedIn Profile Refresh")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return True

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
            return True

        if path == "/api/digest/send":
            res = send_morning_digest()
            self._send_json(res)
            return True

        if path == "/api/interviews/scan":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = scan_gmail_interviews(days_back=int(payload.get("days_back", 1)), notify=False)
            self._send_json(res, 200 if res.get("ok") else 400)
            return True

        if path == "/api/scheduler/toggle":
            scheduler_state["enabled"] = not scheduler_state["enabled"]
            self._send_json({"ok": True, "scheduler": scheduler_state})
            return True

        if path == "/api/questions/answer":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            save_learned_answer(payload.get("question", ""), payload.get("answer", ""))
            self._send_json({"ok": True})
            return True

        if path == "/api/naukri/refresh":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--naukri-only"], "Naukri Profile & Resume Refresh")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return True

        if path == "/api/naukri/inbox":
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--naukri-inbox"], "Naukri Recruiter Inbox")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return True

        if path == "/api/naukri/resume":
            import base64
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            b64 = payload.get("content_base64", "")
            if not b64:
                self._send_json({"error": "Missing file content"}, 400)
                return True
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
            return True

        if path in ("/api/login/naukri", "/api/login/linkedin", "/api/login/instahyre", "/api/login/hirist"):
            portal = path.rsplit("/", 1)[-1]
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--login", portal], f"Login: {portal}")
            self._send_json({"ok": started, "message": f"Opening {portal} login" if started else "Already running"}, 200 if started else 409)
            return True

        return False
