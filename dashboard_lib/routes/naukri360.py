"""Naukri 360 profile, discovery, telemetry and auto-apply POST routes."""

import json
import threading
import uuid
from optimizer.naukri360 import add_naukri_profile, apply_live_profile_overhaul, capture_profile_audit_snapshot, check_profile_sessions, connect_profile_naukri_session, discover_naukri_jobs_for_profile, fetch_naukri_performance_telemetry, get_profile_storage_dir, load_naukri_profiles, refresh_profile_resume_only, run_3day_overhaul_check, run_all_profiles_auto_apply, run_naukri360_auto_apply, save_naukri_profiles, sync_profile_from_yaml, tailor_resume_for_job, upload_profile_resume
from ..constants import DATA_DIR
from ..needsyou import approve_tier_c_job, mark_app_applied
from ..state import run_state, state_lock


class Naukri360RoutesMixin:
    def handle_post_naukri360(self, path: str) -> bool:
        if path == "/api/naukri360/profiles/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = add_naukri_profile(payload)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return True

        if path == "/api/naukri360/profiles/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("id", "")
            items = load_naukri_profiles()
            for p in items:
                if p.get("id") == pid:
                    for k in (
                        "active", "daily_target", "match_threshold", "apply_mode", "name",
                        "target_roles", "skills", "preferred_locations", "experience_years",
                        "notice_period", "current_ctc", "expected_ctc",
                    ):
                        if k in payload:
                            p[k] = payload[k]
                    break
            save_naukri_profiles(items)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return True

        if path == "/api/naukri360/profiles/upload-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = upload_profile_resume(
                payload.get("profile_id", "default"),
                payload.get("filename", "resume.pdf"),
                payload.get("content_base64", ""),
            )
            self._send_json(res)
            return True

        if path == "/api/naukri360/profiles/connect":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = connect_profile_naukri_session(payload.get("profile_id", "default"))
            self._send_json(res)
            return True

        if path == "/api/naukri360/telemetry":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = fetch_naukri_performance_telemetry(payload.get("profile_id", "default"))
            self._send_json(res)
            return True

        if path == "/api/naukri360/overhaul":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = apply_live_profile_overhaul(
                payload.get("profile_id", "default"),
                variant_idx=payload.get("variant_idx"),
                update_experience=bool(payload.get("update_experience", True)),
                update_visibility=bool(payload.get("update_visibility", True)),
                header_name=payload.get("header_name"),
            )
            self._send_json(res)
            return True

        if path == "/api/naukri360/refresh-audit":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = capture_profile_audit_snapshot(payload.get("profile_id", "default"))
            self._send_json(res)
            return True

        if path == "/api/naukri360/overhaul-3day":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = run_3day_overhaul_check(
                payload.get("profile_id", "default"),
                force=bool(payload.get("force", True)),
            )
            self._send_json(res)
            return True

        if path == "/api/naukri360/auto-apply":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("profile_id", "default")
            run_id = uuid.uuid4().hex[:12]

            def _run_single():
                try:
                    res = run_naukri360_auto_apply(
                        pid,
                        max_apply=payload.get("max_apply"),
                        dry_run=bool(payload.get("dry_run", False)),
                        run_id=run_id,
                    )
                    with state_lock:
                        run_state["last_status"] = f"{pid}: applied={res.get('applied', 0)} external={res.get('external', 0)} failed={res.get('failed', 0)} run={run_id}"
                except Exception as exc:
                    with state_lock:
                        run_state["last_status"] = f"{pid}: error {exc} run={run_id}"

            threading.Thread(target=_run_single, daemon=True).start()
            self._send_json({"ok": True, "started": True, "run_id": run_id, "profile_id": pid}, 202)
            return True

        if path == "/api/naukri360/auto-apply-all":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                payload = json.loads(raw) if raw.strip() else {}
            except Exception:
                payload = {}
            with state_lock:
                if run_state["is_running"]:
                    self._send_json({"ok": False, "message": "Already running"}, 409)
                    return True
                run_id = uuid.uuid4().hex[:12]
                run_state["is_running"] = True
                run_state["last_run"] = "Naukri360 Auto-Apply (all accounts)"
                run_state["last_status"] = f"running run={run_id}"
                run_state["run_id"] = run_id

            def _run_all():
                try:
                    res = run_all_profiles_auto_apply(per_profile_target=30, dry_run=bool(payload.get("dry_run", False)), run_id=run_id)
                    with state_lock:
                        run_state["last_status"] = f"success (applied={res.get('total_applied', 0)}) run={run_id}" if res.get("ok") else f"failed ({res.get('error') or res.get('reason')}) run={run_id}"
                except Exception as exc:
                    with state_lock:
                        run_state["last_status"] = f"error: {exc} run={run_id}"
                finally:
                    with state_lock:
                        run_state["is_running"] = False

            threading.Thread(target=_run_all, daemon=True).start()
            self._send_json({"ok": True, "started": True, "run_id": run_id}, 202)
            return True

        if path == "/api/naukri360/telemetry-all":
            try:
                out = []
                for p in load_naukri_profiles():
                    if p.get("active") and p.get("connected"):
                        out.append({"profile_id": p["id"], **fetch_naukri_performance_telemetry(p["id"])})
                self._send_json({"ok": True, "results": out})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return True

        if path == "/api/naukri360/refresh-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = refresh_profile_resume_only(payload.get("profile_id", "default"))
            self._send_json(res)
            return True

        if path == "/api/naukri360/profiles/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("id", "")
            items = [p for p in load_naukri_profiles() if p.get("id") != pid or p.get("id") == "default"]
            save_naukri_profiles(items)
            self._send_json({"ok": True, "naukri360_profiles": items})
            return True

        if path == "/api/naukri360/tailor-resume":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = tailor_resume_for_job(
                payload.get("profile_id", "default"),
                payload.get("job_title", "React Developer"),
                payload.get("company", "Company"),
                payload.get("jd_text", ""),
            )
            self._send_json(res)
            return True

        if path == "/api/naukri360/resumes/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            rel_p = payload.get("rel_path", "")
            base_dir = (DATA_DIR / "profiles").resolve()
            fpath = (base_dir / rel_p).resolve()
            if str(fpath).startswith(str(base_dir)) and fpath.is_file():
                fpath.unlink()
            self._send_json({"ok": True})
            return True

        if path == "/api/naukri360/apps/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("profile_id", "default")
            target_url = payload.get("url", "")
            apps_f = get_profile_storage_dir(pid) / "applications.json"
            if apps_f.exists():
                items = [a for a in json.loads(apps_f.read_text(encoding="utf-8")) if a.get("url") != target_url]
                apps_f.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return True

        if path == "/api/naukri360/profiles/sync-from-yaml":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw) if raw.strip() else {}
            res = sync_profile_from_yaml(payload.get("profile_id") or None)
            self._send_json({"ok": True, **res, "naukri360_profiles": load_naukri_profiles()})
            return True

        if path == "/api/naukri360/sessions/check":
            results = check_profile_sessions()
            self._send_json({"ok": all(r.get("valid") for r in results), "results": results})
            return True

        if path == "/api/naukri360/apps/mark-applied":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = mark_app_applied(payload.get("profile_id", "default"), payload.get("url", ""))
            self._send_json(res, 200 if res.get("ok") else 404)
            return True

        if path == "/api/naukri360/tier-c/approve":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = approve_tier_c_job(payload.get("profile_id", "default"), payload.get("url", ""))
            self._send_json({"ok": True, **res})
            return True

        if path == "/api/naukri360/discover/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            pid = payload.get("profile_id", "default")
            target_url = payload.get("url", "")
            disc_file = get_profile_storage_dir(pid) / "discovered_jobs.json"
            if disc_file.exists():
                disc_data = json.loads(disc_file.read_text(encoding="utf-8"))
                disc_data["jobs"] = [j for j in (disc_data.get("jobs") or []) if j.get("url") != target_url]
                disc_file.write_text(json.dumps(disc_data, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return True

        if path == "/api/naukri360/discover":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            res = discover_naukri_jobs_for_profile(payload.get("profile_id", "default"))
            self._send_json(res)
            return True

        return False
