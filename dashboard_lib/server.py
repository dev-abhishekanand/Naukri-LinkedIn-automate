"""Dashboard HTTP server (route dispatch + startup)."""

from .http_base import JsonHTTPHandler
from optimizer.ledger import read_run_status, request_run_stop
from .routes.automation import AutomationRoutesMixin
from .routes.jobpitch import JobPitchRoutesMixin
from .routes.pipeline import PipelineRoutesMixin
from .routes.naukri360 import Naukri360RoutesMixin
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse
import json
import mimetypes
import threading
from datetime import datetime
from .constants import DATA_DIR, DIST_DIR
from .profile import save_profile
from .scheduler import scheduler_loop
from .snapshot import build_status_snapshot
from .system import build_backup_zip_bytes


class Handler(
    AutomationRoutesMixin,
    JobPitchRoutesMixin,
    PipelineRoutesMixin,
    Naukri360RoutesMixin,
    JsonHTTPHandler,
):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            self._send_json(build_status_snapshot())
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
        if path.startswith("/api/runs/"):
            run_id = path.rsplit("/", 1)[-1]
            self._send_json(read_run_status(run_id))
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
        if path.startswith("/api/runs/") and path.endswith("/stop"):
            run_id = path[len("/api/runs/"):-len("/stop")]
            request_run_stop(run_id)
            self._send_json({"ok": True, "stopped": True, "run_id": run_id})
            return
        if self.handle_post_automation(path):
            return
        if self.handle_post_jobpitch(path):
            return
        if self.handle_post_pipeline(path):
            return
        if self.handle_post_naukri360(path):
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


def serve(host: str = "0.0.0.0", port: int = 8585):
    """Start the dashboard server (blocks)."""
    threading.Thread(target=scheduler_loop, daemon=True).start()
    print(f"Morning Optimizer Dashboard running on http://localhost:{port} (Scheduler: 08:45 / 09:00 / 09:30 / 20:00 IST)", flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
