import json
import mimetypes
import subprocess
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT_DIR = Path(__file__).resolve().parent
PROFILE_PATH = ROOT_DIR / "profile.yaml"
DIST_DIR = ROOT_DIR / "frontend" / "dist"
SESSIONS_DIR = ROOT_DIR / "sessions"
MANUAL_JOBS_PATH = ROOT_DIR / "manual_apply_jobs.json"


def load_manual_jobs() -> list:
    if not MANUAL_JOBS_PATH.exists():
        return []
    try:
        return json.loads(MANUAL_JOBS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def remove_manual_job(url: str) -> list:
    items = [j for j in load_manual_jobs() if j.get("url") != url]
    MANUAL_JOBS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
    return items

state_lock = threading.Lock()
run_state = {
    "is_running": False,
    "task": "",
    "logs": [],
    "last_run": None,
    "last_exit_code": None,
}


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_profile(updated: dict) -> dict:
    current = load_profile()
    for key in ("headline", "target_roles", "skills", "experience_years"):
        if key in updated:
            current[key] = updated[key]
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(current, f, sort_keys=False, allow_unicode=True)
    return current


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
            }
            snapshot["profile"] = load_profile()
            snapshot["manual_jobs"] = load_manual_jobs()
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
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--apply-naukri"], "Naukri Auto-Apply (<=2 Days)")
            self._send_json({"ok": started, "message": "Started" if started else "Already running"}, 200 if started else 409)
            return

        if path in ("/api/login/naukri", "/api/login/linkedin"):
            portal = path.rsplit("/", 1)[-1]
            started = run_subprocess([sys.executable, "-u", "morning_optimizer.py", "--login", portal], f"Login: {portal}")
            self._send_json({"ok": started, "message": f"Opening {portal} login" if started else "Already running"}, 200 if started else 409)
            return

        if path == "/api/manual-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""))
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
    print(f"Morning Optimizer Dashboard running on http://localhost:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
