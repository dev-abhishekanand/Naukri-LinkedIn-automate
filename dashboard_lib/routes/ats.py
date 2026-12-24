"""ATS radar and mock interview POST routes."""

import json
from datetime import datetime
from ..ats import load_ats_watchlist, scan_ats_radar
from ..constants import ATS_WATCHLIST_PATH
from ..mock_interview import run_mock_interview_turn


class AtsRoutesMixin:
    def handle_post_ats(self, path: str) -> bool:
        if path == "/api/ats/scan":
            res = scan_ats_radar()
            self._send_json(res)
            return True

        if path == "/api/ats/watchlist/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            wl = load_ats_watchlist()
            wl.append({
                "id": f"ats_{int(datetime.now().timestamp() * 1000)}",
                "name": (payload.get("name") or payload.get("slug") or "").strip(),
                "ats_type": (payload.get("ats_type") or "greenhouse").lower(),
                "slug": (payload.get("slug") or "").strip(),
            })
            ATS_WATCHLIST_PATH.write_text(json.dumps(wl, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "ats_watchlist": wl})
            return True

        if path == "/api/ats/watchlist/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            bid = payload.get("id", "")
            wl = [b for b in load_ats_watchlist() if b.get("id") != bid]
            ATS_WATCHLIST_PATH.write_text(json.dumps(wl, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "ats_watchlist": wl})
            return True

        if path == "/api/mock-interview/turn":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = run_mock_interview_turn(
                payload.get("company", ""),
                payload.get("role", ""),
                payload.get("mode", "technical"),
                payload.get("history", []),
                payload.get("user_answer", ""),
            )
            self._send_json({"ok": True, **res})
            return True

        return False
