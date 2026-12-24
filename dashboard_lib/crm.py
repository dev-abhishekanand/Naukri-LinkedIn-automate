"""Unified CRM view and funnel analytics."""

from datetime import datetime
import json
from .constants import APPLIED_JOBS_PATH, CONTACTS_PATH, CRM_CUSTOM_PATH, CRM_OVERRIDES_PATH, HIRIST_APPLIED_PATH, INSTAHYRE_APPLIED_PATH, INTERVIEWS_PATH, JOBPITCH_HISTORY_PATH, LI_APPLIED_PATH
from .storage import load_json_list


def _load_crm_overrides() -> dict:
    if not CRM_OVERRIDES_PATH.exists():
        return {}
    try:
        return json.loads(CRM_OVERRIDES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_crm_overrides(data: dict):
    CRM_OVERRIDES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _norm_company(name: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def build_unified_crm() -> list[dict]:
    overrides = _load_crm_overrides()
    interviews = load_json_list(INTERVIEWS_PATH)
    iv_by_company: dict[str, dict] = {}
    for iv in interviews:
        ck = _norm_company(iv.get("company", ""))
        if ck and ck not in iv_by_company:
            iv_by_company[ck] = iv

    contacts_by_comp: dict[str, dict] = {}
    for c in load_json_list(CONTACTS_PATH):
        ck = _norm_company(c.get("company", ""))
        if ck and ck not in contacts_by_comp:
            contacts_by_comp[ck] = c

    today_dt = datetime.now().date()
    items: list[dict] = []
    seen_keys: set[str] = set()

    def _add_entry(key: str, portal: str, title: str, company: str, url: str, date_str: str, default_stage: str, recruiter_email: str = ""):
        if key in seen_keys:
            return
        seen_keys.add(key)
        ov = overrides.get(key, {})
        stage = ov.get("stage") or default_stage

        # Auto-sync stage from Phase 1 Gmail Interview Scanner if not manually moved to Offer/Rejected
        ck = _norm_company(company)
        matched_iv = iv_by_company.get(ck) if ck and len(ck) >= 3 else None
        if matched_iv and not ov.get("stage"):
            cat = matched_iv.get("category")
            if cat == "interview":
                stage = "Interviewing"
            elif cat == "assessment":
                stage = "Assessment"
            elif cat == "reply":
                stage = "Replied"
            elif cat == "rejection":
                stage = "Rejected"
            if not recruiter_email and matched_iv.get("sender_email"):
                recruiter_email = matched_iv.get("sender_email", "")

        followup_count = int(ov.get("followup_count", 0))
        last_fu = ov.get("last_followup_at") or ""
        ref_date_str = last_fu or (date_str[:10] if date_str else "")
        days_since = 0
        if ref_date_str:
            try:
                ref_dt = datetime.strptime(ref_date_str[:10], "%Y-%m-%d").date()
                days_since = max(0, (today_dt - ref_dt).days)
            except Exception:
                days_since = 0

        needs_followup = stage in ("Applied", "Cold Outreach") and days_since >= 7
        ref_contact = contacts_by_comp.get(ck) if ck and len(ck) >= 3 else None
        items.append({
            "key": key,
            "portal": portal,
            "title": title or "Frontend / React Developer",
            "company": company or "Unknown Company",
            "url": url or "",
            "date": date_str[:10] if date_str else "",
            "stage": stage,
            "recruiter_email": ov.get("recruiter_email") or recruiter_email,
            "followup_count": followup_count,
            "last_followup_at": last_fu,
            "days_since_activity": days_since,
            "needs_followup": needs_followup,
            "referral_contact": ref_contact,
            "notes": ov.get("notes", ""),
        })

    for item in load_json_list(CRM_CUSTOM_PATH):
        _add_entry(
            item.get("key") or f"custom::{item.get('company')}::{item.get('title')}",
            item.get("portal", "Direct"),
            item.get("title", ""),
            item.get("company", ""),
            item.get("url", ""),
            item.get("date", ""),
            item.get("stage", "Applied"),
            item.get("recruiter_email", ""),
        )

    portal_sources = [
        ("Naukri", APPLIED_JOBS_PATH),
        ("LinkedIn", LI_APPLIED_PATH),
        ("Instahyre", INSTAHYRE_APPLIED_PATH),
        ("Hirist", HIRIST_APPLIED_PATH),
    ]
    for pname, ppath in portal_sources:
        for j in load_json_list(ppath):
            url = (j.get("url") or "").strip()
            comp = (j.get("company") or "").strip()
            title = (j.get("title") or "").strip()
            key = f"{pname.lower()}::{url or (comp.lower() + '::' + title.lower())}"
            _add_entry(key, pname, title, comp, url, j.get("date") or j.get("applied_at") or "", "Applied")

    for jp in load_json_list(JOBPITCH_HISTORY_PATH):
        comp = (jp.get("company") or "").strip()
        role = (jp.get("role") or "").strip()
        res = jp.get("result") or {}
        key = f"jobpitch::{jp.get('id') or (comp.lower() + '::' + role.lower())}"
        stage_map = {"Sent": "Cold Outreach", "Replied": "Replied", "Interview": "Interviewing", "Offer": "Offer", "Rejected": "Rejected"}
        _add_entry(
            key,
            "JobPitch",
            role,
            comp,
            res.get("apply_url", ""),
            (jp.get("created_at") or "")[:10],
            stage_map.get(jp.get("stage") or "Sent", "Cold Outreach"),
            jp.get("recruiter_email", ""),
        )

    items.sort(key=lambda x: x.get("date", ""), reverse=True)
    return items


def compute_funnel_analytics(crm_jobs: list[dict]) -> dict:
    total = len(crm_jobs)
    replied = sum(1 for j in crm_jobs if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"))
    assessments = sum(1 for j in crm_jobs if j.get("stage") in ("Assessment", "Interviewing", "Offer"))
    interviews = sum(1 for j in crm_jobs if j.get("stage") in ("Interviewing", "Offer"))
    offers = sum(1 for j in crm_jobs if j.get("stage") == "Offer")
    rejected = sum(1 for j in crm_jobs if j.get("stage") == "Rejected")

    by_portal: dict[str, dict] = {}
    for j in crm_jobs:
        p = j.get("portal") or "Direct"
        row = by_portal.setdefault(p, {"portal": p, "total": 0, "positive": 0, "interviews": 0})
        row["total"] += 1
        if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"):
            row["positive"] += 1
        if j.get("stage") in ("Interviewing", "Offer"):
            row["interviews"] += 1

    portal_rows = []
    for row in by_portal.values():
        t = row["total"] or 1
        row["reply_rate"] = round((row["positive"] / t) * 100, 1)
        row["interview_rate"] = round((row["interviews"] / t) * 100, 1)
        portal_rows.append(row)
    portal_rows.sort(key=lambda r: (r["reply_rate"], r["total"]), reverse=True)

    return {
        "total": total,
        "replied": replied,
        "assessments": assessments,
        "interviews": interviews,
        "offers": offers,
        "rejected": rejected,
        "reply_rate": round((replied / total) * 100, 1) if total else 0.0,
        "interview_rate": round((interviews / total) * 100, 1) if total else 0.0,
        "by_portal": portal_rows,
    }

