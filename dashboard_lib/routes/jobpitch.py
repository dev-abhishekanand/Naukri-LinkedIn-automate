"""Job pitch analyzer POST routes."""

import json
from ..constants import JOBPITCH_HISTORY_PATH
from ..digest import create_gmail_draft
from ..jobpitch import analyze_job_pitch
from ..storage import load_json_list


class JobPitchRoutesMixin:
    def handle_post_jobpitch(self, path: str) -> bool:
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
            return True

        if path == "/api/jobpitch/clear-history":
            JOBPITCH_HISTORY_PATH.write_text("[]", encoding="utf-8")
            self._send_json({"ok": True})
            return True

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
            return True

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
            return True

        return False
