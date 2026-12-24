"""Freelance leads, tasks, portfolio, channels and Telegram POST routes."""

import json
from datetime import datetime
from ..constants import FREELANCE_CHANNELS_PATH, FREELANCE_LEADS_PATH, FREELANCE_PORTFOLIO_PATH, FREELANCE_TASKS_PATH, SESSIONS_DIR
from ..freelance import analyze_freelance_lead, build_freelance_smart_plan, load_freelance_portfolio, scan_remote_freelance_boards
from ..state import tg_login_state
from ..storage import load_json_list
from ..telegram import scan_telegram_channels, tg_send_code, tg_verify_code


class FreelanceRoutesMixin:
    def handle_post_freelance(self, path: str) -> bool:
        if path == "/api/freelance/smart-plan":
            self._send_json(build_freelance_smart_plan())
            return True

        if path == "/api/freelance/analyze":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lead = analyze_freelance_lead(
                payload.get("raw_text", ""),
                payload.get("channel", "Telegram / Direct"),
                payload.get("contact_handle", ""),
            )
            self._send_json({"ok": True, "lead": lead, "freelance_leads": load_json_list(FREELANCE_LEADS_PATH)})
            return True

        if path == "/api/freelance/leads/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = load_json_list(FREELANCE_LEADS_PATH)
            for l in leads:
                if l.get("id") == lid:
                    if "stage" in payload:
                        l["stage"] = payload["stage"]
                    break
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads})
            return True

        if path == "/api/freelance/leads/win":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = load_json_list(FREELANCE_LEADS_PATH)
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            for l in leads:
                if l.get("id") == lid:
                    l["stage"] = "Won"
                    for idx, t in enumerate(l.get("suggested_tasks") or [f"Deliver {l.get('project_title', 'project')}"]):
                        tasks.insert(0, {
                            "id": f"ft_{int(datetime.now().timestamp() * 1000)}_{idx}",
                            "project": l.get("project_title") or l.get("client_name"),
                            "client": l.get("client_name") or "Client",
                            "title": t,
                            "done": False,
                            "created_at": datetime.now().strftime("%Y-%m-%d"),
                        })
                    break
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads, "freelance_tasks": tasks})
            return True

        if path == "/api/freelance/leads/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            lid = payload.get("id", "")
            leads = [l for l in load_json_list(FREELANCE_LEADS_PATH) if l.get("id") != lid]
            FREELANCE_LEADS_PATH.write_text(json.dumps(leads, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_leads": leads})
            return True

        if path == "/api/freelance/tasks/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            tasks.insert(0, {
                "id": f"ft_{int(datetime.now().timestamp() * 1000)}",
                "project": (payload.get("project") or "Client Project").strip(),
                "client": (payload.get("client") or "Client").strip(),
                "title": (payload.get("title") or "").strip(),
                "done": False,
                "created_at": datetime.now().strftime("%Y-%m-%d"),
            })
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return True

        if path == "/api/freelance/tasks/toggle":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tid = payload.get("id", "")
            tasks = load_json_list(FREELANCE_TASKS_PATH)
            for t in tasks:
                if t.get("id") == tid:
                    t["done"] = not bool(t.get("done"))
                    break
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return True

        if path == "/api/freelance/tasks/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            tid = payload.get("id", "")
            tasks = [t for t in load_json_list(FREELANCE_TASKS_PATH) if t.get("id") != tid]
            FREELANCE_TASKS_PATH.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_tasks": tasks})
            return True

        if path == "/api/freelance/portfolio/save":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cur = load_freelance_portfolio()
            for k in ("name", "tagline", "bio", "email", "telegram", "github", "linkedin", "offers", "projects"):
                if k in payload:
                    cur[k] = payload[k]
            FREELANCE_PORTFOLIO_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_portfolio": cur})
            return True

        if path == "/api/freelance/channels/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            chs = load_json_list(FREELANCE_CHANNELS_PATH)
            chs.append({"id": f"ch_{int(datetime.now().timestamp() * 1000)}", "username": (payload.get("username") or "").strip()})
            FREELANCE_CHANNELS_PATH.write_text(json.dumps(chs, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_channels": chs})
            return True

        if path == "/api/freelance/channels/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cid = payload.get("id", "")
            chs = [c for c in load_json_list(FREELANCE_CHANNELS_PATH) if c.get("id") != cid]
            FREELANCE_CHANNELS_PATH.write_text(json.dumps(chs, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "freelance_channels": chs})
            return True

        if path == "/api/freelance/telegram/scan":
            res = scan_telegram_channels()
            self._send_json(res, 200 if res.get("ok") else 400)
            return True

        if path == "/api/freelance/telegram/send-code":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tg_send_code(payload.get("phone", ""))
            self._send_json(res, 200 if res.get("ok") else 400)
            return True

        if path == "/api/freelance/telegram/verify-code":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tg_verify_code(payload.get("code", ""), payload.get("phone", ""), payload.get("password", ""))
            self._send_json(res, 200 if res.get("ok") else 400)
            return True

        if path == "/api/freelance/telegram/reset":
            sp = SESSIONS_DIR / "telegram.session"
            if sp.exists():
                sp.unlink()
            tg_login_state["phone"] = ""
            tg_login_state["phone_code_hash"] = ""
            self._send_json({"ok": True, "message": "Telegram session reset. Wait 2 mins if rate-limited, then click Send OTP."})
            return True

        if path == "/api/freelance/remote/scan":
            res = scan_remote_freelance_boards()
            self._send_json(res)
            return True

        return False
