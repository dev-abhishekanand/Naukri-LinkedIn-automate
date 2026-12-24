"""Pipeline, CRM, interviews, offers, contacts, resumes and queue-cleanup POST routes."""

from pathlib import Path
import json
from datetime import datetime
from ..analytics import calculate_indian_ctc, generate_company_prep
from ..constants import APPLIED_JOBS_PATH, CONTACTS_PATH, CRM_CUSTOM_PATH, HIRIST_APPLIED_PATH, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH, INSTAHYRE_APPLIED_PATH, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH, INTERVIEWS_PATH, LI_APPLIED_PATH, LI_MANUAL_PATH, LI_TRACKER_PATH, NAUKRI_EXTERNAL_PATH, OFFERS_PATH, RESUMES_DIR, RESUME_META_PATH, RESUME_PATH, RESUME_VARIANTS_PATH, ROOT_DIR
from ..crm import _load_crm_overrides, _save_crm_overrides, build_unified_crm
from ..digest import create_gmail_draft
from ..interviews import reanalyze_existing_interviews
from ..profile import load_profile
from ..storage import bump_manual_applied, load_json_list, remove_manual_job


class PipelineRoutesMixin:
    def handle_post_pipeline(self, path: str) -> bool:
        if path in ("/api/instahyre/manual-jobs/remove", "/api/hirist/manual-jobs/remove"):
            portal = path.split("/")[2]
            m_path = INSTAHYRE_MANUAL_PATH if portal == "instahyre" else HIRIST_MANUAL_PATH
            t_path = INSTAHYRE_TRACKER_PATH if portal == "instahyre" else HIRIST_TRACKER_PATH
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), m_path)
            bump_manual_applied(t_path)
            self._send_json({"ok": True, f"{portal}_manual_jobs": items})
            return True

        if path == "/api/interviews/clean":
            res = reanalyze_existing_interviews()
            self._send_json(res)
            return True

        if path == "/api/interviews/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = load_json_list(INTERVIEWS_PATH)
            new_item = {
                "id": f"iv_{int(datetime.now().timestamp() * 1000)}",
                "message_id": "",
                "category": payload.get("category", "interview"),
                "status": payload.get("status", "Upcoming"),
                "company": (payload.get("company") or "").strip() or "Unknown Company",
                "role": (payload.get("role") or "").strip(),
                "round": (payload.get("round") or "").strip(),
                "scheduled_at": (payload.get("scheduled_at") or "").strip(),
                "meeting_url": (payload.get("meeting_url") or "").strip(),
                "assessment_url": (payload.get("assessment_url") or "").strip(),
                "sender_name": (payload.get("sender_name") or "").strip(),
                "sender_email": (payload.get("sender_email") or "").strip(),
                "subject": (payload.get("subject") or "Manual Entry").strip(),
                "summary": (payload.get("summary") or "").strip(),
                "notes": (payload.get("notes") or "").strip(),
                "source": "manual",
                "received_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            items.insert(0, new_item)
            INTERVIEWS_PATH.write_text(json.dumps(items[:200], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "item": new_item, "interviews": items})
            return True

        if path == "/api/interviews/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id")
            items = load_json_list(INTERVIEWS_PATH)
            for it in items:
                if it.get("id") == item_id:
                    for fld in ("status", "notes", "scheduled_at", "round", "meeting_url", "assessment_url", "category"):
                        if fld in payload:
                            it[fld] = payload[fld]
                    break
            INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "interviews": items})
            return True

        if path == "/api/interviews/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id")
            items = [it for it in load_json_list(INTERVIEWS_PATH) if it.get("id") != item_id]
            INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "interviews": items})
            return True

        if path == "/api/interviews/prep":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            item_id = payload.get("id", "")
            pack = generate_company_prep(
                payload.get("company", ""),
                payload.get("role", ""),
                payload.get("round", ""),
            )
            items = load_json_list(INTERVIEWS_PATH)
            if item_id:
                for it in items:
                    if it.get("id") == item_id:
                        it["prep_pack"] = pack
                        break
                INTERVIEWS_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "prep_pack": pack, "interviews": items})
            return True

        if path == "/api/crm/update":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            key = payload.get("key", "")
            if key:
                overrides = _load_crm_overrides()
                cur = overrides.get(key, {})
                for fld in ("stage", "notes", "recruiter_email", "followup_count", "last_followup_at"):
                    if fld in payload:
                        cur[fld] = payload[fld]
                overrides[key] = cur
                _save_crm_overrides(overrides)
            self._send_json({"ok": True, "crm_jobs": build_unified_crm()})
            return True

        if path == "/api/crm/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            custom = load_json_list(CRM_CUSTOM_PATH)
            today_str = datetime.now().strftime("%Y-%m-%d")
            item = {
                "key": f"custom_{int(datetime.now().timestamp() * 1000)}",
                "portal": payload.get("portal", "Direct"),
                "title": (payload.get("title") or "").strip() or "Frontend Engineer",
                "company": (payload.get("company") or "").strip() or "Unknown Company",
                "url": (payload.get("url") or "").strip(),
                "date": payload.get("date") or today_str,
                "stage": payload.get("stage", "Applied"),
                "recruiter_email": (payload.get("recruiter_email") or "").strip(),
                "notes": (payload.get("notes") or "").strip(),
            }
            custom.insert(0, item)
            CRM_CUSTOM_PATH.write_text(json.dumps(custom[:300], indent=2), encoding="utf-8")
            self._send_json({"ok": True, "item": item, "crm_jobs": build_unified_crm()})
            return True

        if path == "/api/crm/followup":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            key = payload.get("key", "")
            company = payload.get("company", "your team")
            role = payload.get("role", "Frontend / React Developer")
            to_email = (payload.get("to_email") or "").strip()
            mode = payload.get("mode", "gmail_draft")

            prof = load_profile()
            exp = prof.get("experience_years") or 3.5
            resume_link = prof.get("resume_link") or ""
            subject = f"Following up: {role} application at {company}"
            body = (
                f"Hi,\n\nI hope you're doing well. I'm following up on my application for {role} at {company}. "
                f"With {exp}+ years building production React.js, Next.js, and TypeScript apps, I'd love to connect for a quick chat.\n\n"
                f"Resume: {resume_link}\nBest,\nAbhishek Anand"
            )
            msg = "Follow-up logged"
            if mode == "gmail_draft" and to_email:
                try:
                    msg = create_gmail_draft(to_email, subject, body)
                except Exception as exc:
                    msg = f"Logged follow-up (Gmail draft skipped: {exc})"
            if key:
                overrides = _load_crm_overrides()
                cur = overrides.get(key, {})
                cur["followup_count"] = int(cur.get("followup_count", 0)) + 1
                cur["last_followup_at"] = datetime.now().strftime("%Y-%m-%d")
                overrides[key] = cur
                _save_crm_overrides(overrides)
            self._send_json({"ok": True, "message": msg, "subject": subject, "body": body, "crm_jobs": build_unified_crm()})
            return True

        if path == "/api/linkedin/manual-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), LI_MANUAL_PATH)
            bump_manual_applied(LI_TRACKER_PATH)
            self._send_json({"ok": True, "linkedin_manual_jobs": items})
            return True

        if path == "/api/manual-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""))
            bump_manual_applied()
            self._send_json({"ok": True, "manual_jobs": items})
            return True

        if path == "/api/naukri/external-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            items = remove_manual_job(payload.get("url", ""), NAUKRI_EXTERNAL_PATH)
            bump_manual_applied()
            self._send_json({"ok": True, "naukri_external_jobs": items})
            return True

        if path == "/api/applied-jobs/remove":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            portal_k = payload.get("portal", "naukri")
            target_url = payload.get("url", "")
            pmap = {
                "naukri": APPLIED_JOBS_PATH,
                "linkedin": LI_APPLIED_PATH,
                "instahyre": INSTAHYRE_APPLIED_PATH,
                "hirist": HIRIST_APPLIED_PATH,
            }
            ap = pmap.get(portal_k, APPLIED_JOBS_PATH)
            items = [x for x in load_json_list(ap) if x.get("url") != target_url]
            ap.write_text(json.dumps(items, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return True

        if path == "/api/resumes/upload":
            import base64
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            b64 = payload.get("content_base64", "")
            tag = (payload.get("tag") or "General").strip()
            fname = Path(payload.get("filename") or f"{tag.replace(' ', '_')}.pdf").name
            if not b64:
                self._send_json({"ok": False, "error": "Missing file content"}, 400)
                return True
            RESUMES_DIR.mkdir(parents=True, exist_ok=True)
            vid = f"rv_{int(datetime.now().timestamp() * 1000)}"
            dest = RESUMES_DIR / f"{vid}_{fname}"
            dest.write_bytes(base64.b64decode(b64))
            variants = load_json_list(RESUME_VARIANTS_PATH)
            variants.insert(0, {
                "id": vid,
                "tag": tag,
                "filename": fname,
                "path": str(dest.relative_to(ROOT_DIR)).replace("\\", "/"),
                "size_kb": round(dest.stat().st_size / 1024, 1),
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            })
            RESUME_VARIANTS_PATH.write_text(json.dumps(variants, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "resume_variants": variants})
            return True

        if path == "/api/resumes/activate":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            vid = payload.get("id", "")
            variants = load_json_list(RESUME_VARIANTS_PATH)
            chosen = next((v for v in variants if v.get("id") == vid), None)
            if not chosen:
                self._send_json({"ok": False, "error": "Variant not found"}, 404)
                return True
            src = ROOT_DIR / chosen["path"]
            if not src.exists():
                self._send_json({"ok": False, "error": "PDF file missing"}, 404)
                return True
            raw_bytes = src.read_bytes()
            target_path = ROOT_DIR / chosen["filename"]
            target_path.write_bytes(raw_bytes)
            RESUME_PATH.write_bytes(raw_bytes)
            RESUME_META_PATH.write_text(json.dumps({"filename": chosen["filename"], "tag": chosen["tag"]}, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "filename": chosen["filename"], "tag": chosen["tag"]})
            return True

        if path == "/api/resumes/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            vid = payload.get("id", "")
            variants = load_json_list(RESUME_VARIANTS_PATH)
            kept = []
            for v in variants:
                if v.get("id") == vid:
                    p = ROOT_DIR / v.get("path", "")
                    if p.exists():
                        p.unlink()
                else:
                    kept.append(v)
            RESUME_VARIANTS_PATH.write_text(json.dumps(kept, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "resume_variants": kept})
            return True

        if path == "/api/offers/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            calc = calculate_indian_ctc(
                payload.get("fixed_lpa", 0),
                payload.get("variable_lpa", 0),
                payload.get("esops_lpa", 0),
                payload.get("pf_pct", 12.0),
            )
            offers = load_json_list(OFFERS_PATH)
            offers.insert(0, {
                "id": f"off_{int(datetime.now().timestamp() * 1000)}",
                "company": (payload.get("company") or "").strip() or "Offer Company",
                "role": (payload.get("role") or "").strip() or "Frontend Engineer",
                "work_mode": payload.get("work_mode", "Hybrid"),
                "location": (payload.get("location") or "").strip(),
                "joining_bonus_lpa": round(float(payload.get("joining_bonus_lpa") or 0), 2),
                "recruiter_email": (payload.get("recruiter_email") or "").strip(),
                **calc,
                "created_at": datetime.now().strftime("%Y-%m-%d"),
            })
            OFFERS_PATH.write_text(json.dumps(offers, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "offers": offers})
            return True

        if path == "/api/offers/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            oid = payload.get("id", "")
            offers = [o for o in load_json_list(OFFERS_PATH) if o.get("id") != oid]
            OFFERS_PATH.write_text(json.dumps(offers, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "offers": offers})
            return True

        if path == "/api/offers/negotiate":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            company = payload.get("company", "Team")
            role = payload.get("role", "Frontend Engineer")
            current_ctc = payload.get("current_ctc_lpa", "")
            target_ctc = payload.get("target_ctc_lpa", "")
            to_email = (payload.get("recruiter_email") or "").strip()
            subject = f"Offer Discussion — {role} at {company}"
            body = (
                f"Hi Hiring Team,\n\nThank you for extending the offer for {role} at {company}! I am genuinely excited about the team and product.\n\n"
                f"Based on my experience in React.js, Next.js, TypeScript, and UI performance, along with competing market benchmarks, "
                f"would there be flexibility to revise the fixed compensation from {current_ctc} LPA toward {target_ctc} LPA?\n\n"
                f"Happy to jump on a quick call to finalize.\n\nBest regards,\nAbhishek Anand"
            )
            msg = "Negotiation draft ready"
            if to_email:
                try:
                    msg = create_gmail_draft(to_email, subject, body)
                except Exception as exc:
                    msg = f"Draft text ready (Gmail skipped: {exc})"
            self._send_json({"ok": True, "message": msg, "subject": subject, "body": body})
            return True

        if path == "/api/contacts/add":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            contacts = load_json_list(CONTACTS_PATH)
            contacts.insert(0, {
                "id": f"ct_{int(datetime.now().timestamp() * 1000)}",
                "name": (payload.get("name") or "").strip(),
                "company": (payload.get("company") or "").strip(),
                "role": (payload.get("role") or "").strip(),
                "linkedin_url": (payload.get("linkedin_url") or "").strip(),
                "email": (payload.get("email") or "").strip(),
            })
            CONTACTS_PATH.write_text(json.dumps(contacts, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "contacts": contacts})
            return True

        if path == "/api/contacts/delete":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw)
            cid = payload.get("id", "")
            contacts = [c for c in load_json_list(CONTACTS_PATH) if c.get("id") != cid]
            CONTACTS_PATH.write_text(json.dumps(contacts, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "contacts": contacts})
            return True

        return False
