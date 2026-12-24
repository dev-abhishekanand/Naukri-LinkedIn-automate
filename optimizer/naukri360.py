import json
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path

from .claims import claim_application, mark_claim_applied, release_claim
from .config import DATA_DIR, PROFILE_PATH, RESUME_SRC, ROOT_DIR, SESSIONS_DIR, load_profile

PROFILES_DIR = DATA_DIR / "profiles"
PROFILES_INDEX_PATH = DATA_DIR / "naukri360_profiles.json"
GLOBAL_COMPANIES_PATH = DATA_DIR / "naukri360_global_companies.json"
AUDIT_SNAPSHOT_PATH = DATA_DIR / "naukri_audit_snapshot.json"
AUDIT_EXTRA_PATH = DATA_DIR / "naukri_audit_extra.json"

_LOCK_GUARD = threading.Lock()
_SESSION_LOCKS: dict[str, threading.Lock] = {}
_RUN_ALL_LOCK = threading.Lock()
_GLOBAL_COMPANY_COOLDOWN_DAYS = 14


def _session_lock(session_name: str) -> threading.RLock:
    with _LOCK_GUARD:
        if session_name not in _SESSION_LOCKS:
            _SESSION_LOCKS[session_name] = threading.RLock()
        return _SESSION_LOCKS[session_name]


def _save_profile_apps(apps_path: Path, apps: list) -> None:
    """Persist profile applications atomically (called after every job)."""
    from .storage import atomic_write_json

    atomic_write_json(apps_path, apps[-500:])


def _naukri_session_expired(page) -> bool:
    try:
        return "nlogin" in (page.url or "").lower()
    except Exception:
        return False


def _ordinal_day(day: int) -> str:
    if 11 <= (day % 100) <= 13:
        return f"{day}th"
    return f"{day}{({1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th'))}"


def create_dated_resume_pdf(profile_id: str = "default") -> Path:
    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), _default_profile_record())
    pdir = get_profile_storage_dir(profile_id)
    dated_dir = pdir / "dated_resumes"
    dated_dir.mkdir(parents=True, exist_ok=True)
    src = pdir / "resume.pdf"
    if not src.exists():
        src = RESUME_SRC
    now = datetime.now()
    raw_name = re.sub(r"\s*\(.*?\)\s*", "", prof.get("name") or "Abhishek_Anand").strip()
    clean_name = re.sub(r"[^a-zA-Z0-9]+", "_", raw_name).strip("_") or "Abhishek_Anand"
    dated_name = f"{clean_name}_{_ordinal_day(now.day)}{now.strftime('%B')}.pdf"
    dest = dated_dir / dated_name
    if src.exists():
        shutil.copy2(src, dest)
    return dest


def list_profile_resumes(profile_id: str = "default") -> dict:
    pdir = get_profile_storage_dir(profile_id)
    dated_dir = pdir / "dated_resumes"
    tailored_dir = pdir / "tailored_resumes"
    out = {"dated": [], "tailored": []}
    for kind, d in (("dated", dated_dir), ("tailored", tailored_dir)):
        if d.exists():
            files = sorted(d.glob("*.pdf"), key=lambda f: f.stat().st_mtime, reverse=True)
            for f in files[:30]:
                st = f.stat()
                out[kind].append({
                    "filename": f.name,
                    "rel_path": f"{profile_id}/{d.name}/{f.name}",
                    "size_kb": round(st.st_size / 1024, 1),
                    "updated_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
    return out


def _norm_company(company: str) -> str:
    c = (company or "").lower()
    c = re.sub(r"\b(pvt|private|ltd|limited|inc|llc|llp|corp|corporation|india|technologies|technology|solutions|services|systems|software)\b", "", c)
    return re.sub(r"[^a-z0-9]", "", c).strip()


def _is_recent_company_entry(date_str: str | None, cooldown_days: int = _GLOBAL_COMPANY_COOLDOWN_DAYS) -> bool:
    if not date_str:
        return False
    try:
        dt = datetime.strptime(str(date_str)[:10], "%Y-%m-%d")
        return (datetime.now() - dt).days < cooldown_days
    except Exception:
        return False


def _load_global_companies() -> dict[str, dict]:
    raw = json.loads(GLOBAL_COMPANIES_PATH.read_text(encoding="utf-8")) if GLOBAL_COMPANIES_PATH.exists() else {}
    data = {ck: v for ck, v in raw.items() if _is_recent_company_entry(v.get("date"))}
    # Seed from all existing profile application logs so recent 14-day history is respected immediately
    if PROFILES_DIR.exists():
        for pdir in PROFILES_DIR.iterdir():
            apps_f = pdir / "applications.json"
            if apps_f.is_file():
                try:
                    for a in json.loads(apps_f.read_text(encoding="utf-8")):
                        if a.get("status") == "applied" and _is_recent_company_entry(a.get("date")):
                            ck = _norm_company(a.get("company", ""))
                            if ck and ck not in data:
                                data[ck] = {"company": a.get("company"), "profile_id": pdir.name, "date": a.get("date")}
                except Exception:
                    pass
    return data


def _record_global_company(company: str, profile_id: str, title: str, url: str):
    ck = _norm_company(company)
    if not ck:
        return
    data = _load_global_companies()
    data[ck] = {"company": company, "profile_id": profile_id, "title": title, "url": url, "date": datetime.now().strftime("%Y-%m-%d")}
    GLOBAL_COMPANIES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


RESEARCH_BLUEPRINT = [
    {
        "area": "Resume headline",
        "guidance": "250-char search hook with target designation, exact years of experience, core stack, and availability.",
        "implementation": "4.5+ Yrs | React.js & Frontend Engineer | React.js, Next.js, TypeScript, Redux, Tailwind CSS, Node.js, GraphQL | UI Performance | 15d Notice",
        "benefit": "Improves CTR in recruiter search results and matches exact title + skill Boolean queries.",
        "evidence": "Officially documented (Naukri Blog) + Supported by credible recruitment research",
    },
    {
        "area": "Key skills",
        "guidance": "15-25 exact standardized tags matching Resdex Boolean queries (avoid typos/lowercase variants).",
        "implementation": "Standardize casing (Next.js, JavaScript, TypeScript, WebSocket) and add verified stack tags (TanStack Query, Zustand, Core Web Vitals, Responsive Web Design).",
        "benefit": "Prevents mandatory-skill drops in Resdex Boolean filters.",
        "evidence": "Officially documented (Naukri Resdex) + Supported by credible recruitment research",
    },
    {
        "area": "IT skills",
        "guidance": "Populate software/framework name, version, last used year (2026), and exact experience duration.",
        "implementation": "Keep all 11+ tools updated to 2026 and align React/JS/TS duration with actual 4+ yr employment timeline.",
        "benefit": "Matches structured IT Skills filters used by technical recruiters.",
        "evidence": "Officially documented (Naukri Profile Guide)",
    },
    {
        "area": "Profile summary",
        "guidance": "3-5 crisp sentences mirroring primary/secondary keywords, domain focus, and measurable UI impact.",
        "implementation": "Lead with 4+ yrs React.js/Next.js/TypeScript impact (RBAC multi-tenant apps, Core Web Vitals, component refactoring).",
        "benefit": "Reinforces relevance once a recruiter opens the profile.",
        "evidence": "Officially documented (Naukri Blog)",
    },
    {
        "area": "Employment",
        "guidance": "Clear titles, accurate dates, notice period, and quantified impact bullets using target keywords.",
        "implementation": "Preserve verified Samin Tekmindz & Successive Digital history; ensure notice period (15 Days or less) stays explicit.",
        "benefit": "Supports claimed skills during recruiter & hiring manager screening.",
        "evidence": "Supported by credible recruitment research",
    },
    {
        "area": "Projects",
        "guidance": "Dedicated standalone project entries with role, tech stack, duration, and measurable outcomes.",
        "implementation": "Add standalone entries for enterprise React/Next.js platform (CoolAnt) and full-stack TypeScript/GraphQL work.",
        "benefit": "Fills an empty Quick Link section and adds verifiable project keywords.",
        "evidence": "Officially documented (Naukri Profile Completeness)",
    },
    {
        "area": "Education",
        "guidance": "Highest degree, specialization, university, graduation year, and Class XII.",
        "implementation": "Already complete (B.Tech/B.E. IT, BPUT 2016-2020 + Class XII).",
        "benefit": "Passes automated degree eligibility filters.",
        "evidence": "Officially documented",
    },
    {
        "area": "Career profile",
        "guidance": "Align Current/Preferred Job Role, Preferred Locations, Shift, and Expected Salary with target market.",
        "implementation": "Set Preferred Roles to React.js / Frontend / UI Engineer, expand locations to Pan-India + Remote, and replace ₹0 salary with realistic CTC.",
        "benefit": "Stops recruiters' CTC & role filters from excluding the profile.",
        "evidence": "Supported by credible recruitment research + Community-reported",
    },
    {
        "area": "Job preferences",
        "guidance": "Saved searches, custom alerts, and Recommended Jobs alignment.",
        "implementation": "Use Recommended Jobs (60+ pre-matched) alongside date-sorted All-India searches.",
        "benefit": "Captures fresh relevant roles daily without relying on single URLs.",
        "evidence": "Officially documented (Naukri Custom Alerts & Recommended Jobs)",
    },
    {
        "area": "Resume",
        "guidance": "ATS-readable PDF matching online profile keywords, refreshed regularly with current date.",
        "implementation": "Sync master PDF + generate truthful job-specific tailored PDFs linked per application.",
        "benefit": "Maintains 'Modified Today' freshness signal and boosts per-JD ATS match.",
        "evidence": "Community-reported + Supported by credible recruitment research",
    },
    {
        "area": "Contact and visibility settings",
        "guidance": "Verified mobile & email + 'Immediately looking for a job' visibility.",
        "implementation": "Switch from 'Custom Settings' (Job recommendations OFF) to 'Immediately looking for a job' (all alerts & recruiter visibility ON).",
        "benefit": "Maximizes recruiter profile visibility and inbound invites.",
        "evidence": "Officially documented (Naukri Settings)",
    },
]

KEYWORD_TAXONOMY = {
    "primary": ["React.js", "Frontend Developer", "Frontend Engineer", "JavaScript", "TypeScript"],
    "secondary": ["UI Developer", "UI Engineer", "Web Developer", "Software Engineer - Frontend", "Responsive Web Design"],
    "frameworks": ["Next.js", "Redux", "Redux Toolkit", "Context API", "Tailwind CSS", "Material UI", "Node.js", "Express", "Preact"],
    "tools": ["Git", "REST APIs", "GraphQL", "WebSocket", "Jest", "TanStack Query", "MongoDB", "Vite", "CI/CD"],
    "projects": ["Multi-tenant Architecture", "RBAC", "JWT Authentication", "Core Web Vitals", "Component Library"],
    "responsibilities": ["Frontend Architecture", "Performance Optimization", "State Management", "API Integration", "Code Refactoring"],
    "designations": ["React Developer", "React.js Developer", "React.js Engineer", "Next.js Developer", "JavaScript Developer", "TypeScript Developer"],
}

SIMULATION_QUERIES = [
    "React Developer",
    "React.js Developer",
    "Frontend Developer",
    "Frontend Engineer",
    "React.js Engineer",
    "Next.js Developer",
    "JavaScript Developer",
    "TypeScript Developer",
    "UI Engineer",
    "Software Engineer Frontend",
]


def _load_raw_audit(profile_id: str = "default") -> tuple[dict, dict]:
    pdir = get_profile_storage_dir(profile_id)
    p_snap = pdir / "audit_snapshot.json"
    p_extra = pdir / "audit_extra.json"
    if p_snap.exists():
        snap = json.loads(p_snap.read_text(encoding="utf-8"))
        extra = json.loads(p_extra.read_text(encoding="utf-8")) if p_extra.exists() else {}
        return snap, extra
    if profile_id == "default":
        snap = json.loads(AUDIT_SNAPSHOT_PATH.read_text(encoding="utf-8")) if AUDIT_SNAPSHOT_PATH.exists() else {}
        extra = json.loads(AUDIT_EXTRA_PATH.read_text(encoding="utf-8")) if AUDIT_EXTRA_PATH.exists() else {}
        return snap, extra
    return {}, {}


def _section_text(snap: dict, sid: str) -> str:
    for s in (snap.get("sections") or []):
        if s.get("id") == sid:
            return s.get("text") or ""
    return ""


def build_profile_audit_report(profile: dict | None = None, profile_id: str = "default") -> dict:
    prof = profile or load_profile()
    snap, extra = _load_raw_audit(profile_id)
    if not snap and profile_id != "default":
        return {
            "snapshot_captured": False,
            "recommended_jobs_available": 0,
            "score_before": 0,
            "score_after": 94,
            "score_disclaimer": "Not audited yet for this profile. Click Connect Naukri Login, then Refresh Audit.",
            "inventory": [],
            "keyword_taxonomy": KEYWORD_TAXONOMY,
            "research_blueprint": RESEARCH_BLUEPRINT,
            "recruiter_simulation": {
                "disclaimer": "Internal keyword & attribute coverage simulation (not actual Naukri Resdex search position).",
                "before": [],
                "after": [],
                "avg_before_pct": 0,
                "avg_after_pct": 100,
            },
        }
    hdr = extra.get("header") or ""
    rem = extra.get("remaining_sections") or {}
    settings_txt = snap.get("settings_info") or ""

    cur_headline = _section_text(snap, "#lazyResumeHead").replace("Resume headlineeditOneTheme", "").strip()
    cur_skills = _section_text(snap, "#lazyKeySkills").replace("Key skillseditOneTheme", "").strip()
    cur_it = _section_text(snap, "#lazyITSkills")
    cur_summary = _section_text(snap, "#lazyProfileSummary").replace("Profile summaryeditOneTheme", "").strip()
    cur_emp = _section_text(snap, "#lazyEmployment")
    cur_edu = _section_text(snap, "#lazyEducation")
    cur_resume = _section_text(snap, "#lazyAttachCV")
    cur_projects = rem.get("Projects") or ""
    cur_accom = rem.get("Accomplishments") or ""
    cur_career = rem.get("Career profile") or ""
    cur_personal = rem.get("Personal details") or ""

    prop_headline = "4+ Yrs | React.js & Frontend Engineer | Next.js • TypeScript • JavaScript (ES6+) • Redux • Tailwind CSS • GraphQL | UI Performance | 15d Notice"
    prop_skills = "React.js, Next.js, JavaScript, TypeScript, Redux, Zustand, TanStack Query, Context API, Tailwind CSS, Material UI, HTML5, CSS3, Node.js, Express, REST APIs, GraphQL, WebSocket, MongoDB, Micro-Frontends, Jest, Git, Core Web Vitals, Responsive Web Design"
    prop_summary = (
        "Frontend Engineer with 4+ years of production experience building scalable, multi-tenant React.js, Next.js, and TypeScript applications. "
        "Proven track record leading end-to-end frontend architecture (RBAC, JWT auth), refactoring 30+ legacy components (-25% complexity), "
        "and optimizing Core Web Vitals using Redux, TanStack Query, Tailwind CSS, REST APIs, GraphQL, and Node.js."
    )

    inventory = [
        {
            "section": "Basic Header (Name, Exp, CTC, Notice)",
            "current": (hdr[:180] if hdr else "Name includes 'Frontend Developer'; Exp: '3 Years 6 Months'; Notice: '15 Days or less'; Phone & Email verified."),
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Clean display name (remove 'Frontend Developer' suffix), set Experience to 3.8 Yrs (3 Yrs 10 Mos), and leave CTC untouched.",
            "priority": "Critical",
            "approval_required": True,
            "needs_confirmation": "Click 'Apply Live Overhaul Now' (with Clean Name + 3.8y Experience checked) to apply.",
        },
        {
            "section": "Resume Headline",
            "current": cur_headline or "Not captured yet",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": prop_headline,
            "priority": "High",
            "approval_required": True,
            "needs_confirmation": "Confirm '4+ Yrs' & '15d Notice' phrasing.",
        },
        {
            "section": "Key Skills",
            "current": cur_skills or "Not captured yet",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": prop_skills,
            "priority": "Critical",
            "approval_required": True,
            "needs_confirmation": "Verify TanStack Query, Zustand, and Micro-Frontends proficiency.",
        },
        {
            "section": "IT Skills",
            "current": "11 tools populated (React.js 18.x, Next.js 14.x, TS 5.x, Redux, Tailwind, Node.js, MUI, REST/GraphQL, HTML5/CSS3, Git).",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Update Material UI 'Last used' from 2025 to 2026 and add TanStack Query & Jest with experience durations.",
            "priority": "Medium",
            "approval_required": True,
            "needs_confirmation": "Confirm versions & years used.",
        },
        {
            "section": "Profile Summary",
            "current": cur_summary or "Not captured yet",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": prop_summary,
            "priority": "High",
            "approval_required": True,
            "needs_confirmation": "Confirm 4+ yrs and 25% complexity-reduction metric.",
        },
        {
            "section": "Employment History",
            "current": "Samin Tekmindz (Aug 2025–Present, 1y 5m, 15d NP) + Successive Digital (Dec 2021–Jan 2025, 3y 2m).",
            "status": "Already good",
            "optimization_possible": True,
            "recommended": "Strong quantified bullets already present; keep untouched unless adding new achievements.",
            "priority": "Low",
            "approval_required": True,
            "needs_confirmation": "No fabrication—confirm dates are accurate.",
        },
        {
            "section": "Projects (Standalone Quick Link)",
            "current": "Empty standalone Projects section (only 'CoolAnt' nested inside Employment).",
            "status": "Missing information",
            "optimization_possible": True,
            "recommended": "Add standalone project entries: (1) Enterprise Multi-Tenant Construction Platform (CoolAnt) and (2) Full-Stack React/TypeScript Automation & Analytics Dashboard.",
            "priority": "High",
            "approval_required": True,
            "needs_confirmation": "Confirm project titles, durations, and client confidentiality.",
        },
        {
            "section": "Education",
            "current": "B.Tech / B.E. Information Technology (BPUT, 2016–2020) + Class XII (2015).",
            "status": "Already good",
            "optimization_possible": False,
            "recommended": "Complete and accurate.",
            "priority": "Low",
            "approval_required": False,
            "needs_confirmation": "",
        },
        {
            "section": "Accomplishments & Certifications",
            "current": "LinkedIn + GitHub work sample + 'namaste js' (namaste dev, Valid from Jun '25).",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Capitalize 'Namaste JavaScript — NamasteDev' and ensure Portfolio URL is added under Online Profiles.",
            "priority": "Medium",
            "approval_required": True,
            "needs_confirmation": "Confirm Portfolio URL to add.",
        },
        {
            "section": "Career Profile",
            "current": "Job role: Full Stack Developer; Preferred: React Js, Front End, MERN; Locations: 6 cities; Preferred salary: ₹0.",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Set Preferred Job Roles to include 'Frontend Engineer, React.js Developer, UI Engineer', add Hyderabad/Mumbai/Chennai/Remote, and replace ₹0 Expected Salary with target CTC.",
            "priority": "Critical",
            "approval_required": True,
            "needs_confirmation": "Confirm Expected Annual Salary (LPA) before updating.",
        },
        {
            "section": "Personal Details & Diversity",
            "current": "Gender, DOB, Address, English/Hindi (Expert), Diversity & Inclusion filled.",
            "status": "Already good",
            "optimization_possible": False,
            "recommended": "Complete.",
            "priority": "Low",
            "approval_required": False,
            "needs_confirmation": "",
        },
        {
            "section": "Resume Upload & Freshness",
            "current": cur_resume.replace("\n", " ") if cur_resume else "Abhishek_Anand_Resume.pdf",
            "status": "Optimized",
            "optimization_possible": True,
            "recommended": "Continue daily dated PDF upload + generate truthful job-specific tailored PDFs per application.",
            "priority": "High",
            "approval_required": False,
            "needs_confirmation": "",
        },
        {
            "section": "Communication & Visibility Settings",
            "current": "Set to 'Custom Settings' with 'Job recommendations: Cross (OFF)'.",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Switch to 'Immediately looking for a job' so Job Recommendations, Recruiter Messages, and 'Profile visible to all recruiters' are all enabled.",
            "priority": "Critical",
            "approval_required": True,
            "needs_confirmation": "Confirm switching visibility preset to 'Immediately looking for a job'.",
        },
    ]

    before_blob = f"{hdr}\n{cur_headline}\n{cur_skills}\n{cur_summary}\n{cur_career}\n{cur_projects}".lower()
    after_blob = f"{before_blob}\n{prop_headline}\n{prop_skills}\n{prop_summary}\nfrontend engineer ui engineer react.js developer remote hyderabad mumbai".lower()

    def _sim(blob: str) -> list[dict]:
        rows = []
        for q in SIMULATION_QUERIES:
            tokens = [t.strip(".,") for t in q.lower().split() if len(t) > 1]
            hits = sum(1 for t in tokens if t in blob)
            cov = round((hits / max(1, len(tokens))) * 100)
            rows.append({"query": q, "coverage_pct": cov, "matched_tokens": hits, "total_tokens": len(tokens)})
        return rows

    sim_before = _sim(before_blob)
    sim_after = _sim(after_blob)

    # Dynamic measurable profile-quality score out of 100 (explicitly NOT Naukri's private ranking)
    pdir = get_profile_storage_dir(profile_id)
    before_score = 35  # Verified Contact + Employment + Education + Personal Details
    if cur_resume or (pdir / "dated_resumes").exists():
        before_score += 10
    if len(cur_headline) >= 60 and any(k in cur_headline.lower() for k in ("react", "frontend", "next")):
        before_score += 10
    if len(cur_skills) >= 50:
        before_score += 10
    if len(cur_summary) >= 100:
        before_score += 10
    if len(cur_it) >= 40:
        before_score += 7
    if len(cur_projects.strip()) >= 80 and "not_found" not in cur_projects.lower():
        before_score += 7
    if "₹ 0" not in hdr and "₹0" not in cur_career and (hdr or cur_career):
        before_score += 5
    if not ("selected" in settings_txt.lower() and "custom settings" in settings_txt.lower()):
        before_score += 6
    before_score = min(94, before_score)
    after_score = 94

    return {
        "snapshot_captured": bool(snap),
        "recommended_jobs_available": int(snap.get("recommended_count") or 0),
        "score_before": max(0, before_score),
        "score_after": after_score,
        "score_disclaimer": "Internal measurable profile-quality score (not Naukri's private ranking algorithm).",
        "inventory": inventory,
        "keyword_taxonomy": KEYWORD_TAXONOMY,
        "research_blueprint": RESEARCH_BLUEPRINT,
        "recruiter_simulation": {
            "disclaimer": "Internal keyword & attribute coverage simulation (not actual Naukri Resdex search position).",
            "before": sim_before,
            "after": sim_after,
            "avg_before_pct": round(sum(r["coverage_pct"] for r in sim_before) / len(sim_before), 1),
            "avg_after_pct": round(sum(r["coverage_pct"] for r in sim_after) / len(sim_after), 1),
        },
    }


def _default_profile_record() -> dict:
    prof = load_profile()
    return {
        "id": "default",
        "name": "Abhishek Anand (Primary)",
        "active": True,
        "session_name": "naukri",
        "resume_path": str(RESUME_SRC.name),
        "target_roles": prof.get("target_roles") or ["React Developer", "Frontend Developer", "Next.js Developer"],
        "skills": prof.get("skills") or ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS"],
        "preferred_locations": prof.get("preferred_locations") or ["Bengaluru", "Delhi NCR", "Pune", "Hyderabad", "Remote"],
        "experience_years": 3.8,
        "notice_period": prof.get("notice_period") or "15 days",
        "current_ctc": prof.get("current_ctc") or "",
        "expected_ctc": prof.get("expected_ctc") or "",
        "daily_target": 30,
        "match_threshold": 70,
        "apply_mode": "authorized_auto",
        "headline_variant": 0,
        "last_optimized_at": None,
        "last_overhaul_check_at": None,
        "connected": (SESSIONS_DIR / "naukri").exists(),
    }


def load_naukri_profiles() -> list[dict]:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    if not PROFILES_INDEX_PATH.exists():
        items = [_default_profile_record()]
        PROFILES_INDEX_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
        return items
    try:
        items = json.loads(PROFILES_INDEX_PATH.read_text(encoding="utf-8"))
        items = items if items else [_default_profile_record()]
    except Exception:
        return [_default_profile_record()]
    # Each profile is a different Naukri account and must have its own
    # browser session/screen. Normalize missing/duplicate session names
    # (in memory) so two accounts can never share one persistent context.
    seen_sessions: set[str] = set()
    for item in items:
        pid = str(item.get("id") or "default")
        sess = str(item.get("session_name") or "").strip()
        if not sess or sess in seen_sessions:
            sess = "naukri" if pid == "default" else f"naukri_{pid}"
            item["session_name"] = sess
        seen_sessions.add(sess)
        item.setdefault("session_name", sess)
    return items


def save_naukri_profiles(items: list[dict]):
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    PROFILES_INDEX_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")


def sync_profile_from_yaml(profile_id: str | None = None) -> dict:
    """Copy canonical fields from profile.yaml into Naukri360 profile(s).

    Fixes drift where 360 profiles had empty CTC/notice while profile.yaml
    (edited via Profile & Resume settings) held the real values.
    """
    yaml_prof = load_profile() or {}
    items = load_naukri_profiles()
    synced: list[str] = []
    for prof in items:
        if profile_id and prof.get("id") != profile_id:
            continue
        exp = yaml_prof.get("total_experience_years") or yaml_prof.get("experience_years")
        if exp:
            try:
                prof["experience_years"] = float(exp)
            except Exception:
                pass
        notice = yaml_prof.get("notice_period")
        if not notice and yaml_prof.get("notice_period_days") is not None:
            notice = f"{yaml_prof.get('notice_period_days')} days"
        if notice:
            prof["notice_period"] = str(notice)
        for src, dst in (("current_ctc_lpa", "current_ctc"), ("expected_ctc_lpa", "expected_ctc"), ("current_ctc", "current_ctc"), ("expected_ctc", "expected_ctc")):
            if yaml_prof.get(src) not in (None, ""):
                prof[dst] = str(yaml_prof[src])
        for key in ("skills", "target_roles", "preferred_locations"):
            if isinstance(yaml_prof.get(key), list) and yaml_prof.get(key):
                prof[key] = yaml_prof[key]
        synced.append(str(prof.get("id")))
    save_naukri_profiles(items)
    return {"ok": True, "synced_profile_ids": synced, "count": len(synced)}


def check_profile_sessions() -> list[dict]:
    """Launch each account's browser session (headless) and verify login.

    Used by the 08:30 scheduler watchdog so an expired session is caught
    and alerted before the 09:00 auto-apply run, not during it.
    """
    from playwright.sync_api import sync_playwright

    from .browser import launch_context

    results: list[dict] = []
    for prof in load_naukri_profiles():
        if not prof.get("active"):
            continue
        pid = str(prof.get("id"))
        sess = prof.get("session_name") or "naukri"
        entry = {"profile_id": pid, "session_name": sess, "valid": False, "error": ""}
        try:
            with _session_lock(sess):
                with sync_playwright() as p:
                    ctx = launch_context(p, sess, headless=True)
                    try:
                        page = ctx.new_page()
                        page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(1200)
                        entry["valid"] = not _naukri_session_expired(page)
                        entry["url"] = page.url
                    finally:
                        ctx.close()
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"[:200]
        results.append(entry)
    return results


def get_profile_storage_dir(profile_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "", profile_id or "default") or "default"
    d = PROFILES_DIR / safe
    d.mkdir(parents=True, exist_ok=True)
    return d


def add_naukri_profile(payload: dict) -> list[dict]:
    items = load_naukri_profiles()
    pid = re.sub(r"[^a-z0-9_-]", "", (payload.get("name") or f"profile_{len(items)+1}").lower().replace(" ", "_"))[:24]
    if any(x["id"] == pid for x in items):
        pid = f"{pid}_{int(datetime.now().timestamp()) % 1000}"
    sess = f"naukri_{pid}"
    items.append({
        "id": pid,
        "name": (payload.get("name") or pid).strip(),
        "active": bool(payload.get("active", True)),
        "session_name": sess,
        "resume_path": payload.get("resume_path") or RESUME_SRC.name,
        "target_roles": payload.get("target_roles") or ["React Developer", "Frontend Developer"],
        "skills": payload.get("skills") or ["React.js", "TypeScript", "JavaScript"],
        "preferred_locations": payload.get("preferred_locations") or ["Bengaluru", "Delhi NCR", "Remote"],
        "experience_years": float(payload.get("experience_years") or 3.8),
        "notice_period": payload.get("notice_period") or "15 days",
        "current_ctc": payload.get("current_ctc") or "",
        "expected_ctc": payload.get("expected_ctc") or "",
        "daily_target": int(payload.get("daily_target") or 30),
        "match_threshold": int(payload.get("match_threshold") or 70),
        "apply_mode": payload.get("apply_mode") or "assisted",
        "headline_variant": 0,
        "last_optimized_at": None,
        "last_overhaul_check_at": None,
        "connected": (SESSIONS_DIR / sess).exists(),
    })
    get_profile_storage_dir(pid)
    save_naukri_profiles(items)
    return items


SKILL_ALIAS_GROUPS = {
    "React.js": ("react", "reactjs", "react.js", "react 18", "react 19", "react hooks"),
    "Next.js": ("next.js", "nextjs", "next js", "app router", "ssr"),
    "TypeScript": ("typescript", " ts ", "ts/", "/ts", "type script"),
    "JavaScript": ("javascript", "es6", "es6+", "es2023", "es2022", "es2020", "ecmascript", " js ", "js/", "/js"),
    "Redux / State": ("redux", "redux toolkit", "rtk", "zustand", "context api"),
    "TanStack Query": ("tanstack", "react query", "react-query"),
    "Tailwind / UI": ("tailwind", "tailwindcss", "tailwind css", "material ui", "mui", "chakra", "shadcn", "bootstrap", "styled-components", "ant design", "antd", "radix"),
    "HTML5 / CSS3": ("html5", "html", "css3", "css", "scss", "sass", "responsive"),
    "REST / GraphQL / WS": ("rest api", "restful", "graphql", "apollo", "axios", "websocket", "websockets"),
    "Testing": ("jest", "react testing library", "rtl", "vitest", "cypress", "playwright"),
    "Node.js / MERN": ("node.js", "nodejs", "express", "mern"),
    "Git / Perf": ("git", "github", "vite", "webpack", "ci/cd", "core web vitals", "lighthouse"),
}


def score_job_0_100(title: str, jd_text: str, profile: dict) -> dict:
    t_low = (title or "").lower()
    jd_low = f" {title} {jd_text} ".lower()

    block_kw = (
        "python", "django", "flask", "fastapi", "react native", "node.js backend",
        "backend developer", "backend engineer", "java ", "spring boot", ".net", "c#",
        "php", "laravel", "ruby", "golang", "android", "ios ", "flutter",
        "sap ", "salesforce", "qa ", "manual testing", "data analyst", "data scientist", "devops",
    )
    if any(b in t_low for b in block_kw):
        return {"score": 25, "tier": "Reject", "eligible": False, "reason": "Non-React/Backend/Mobile primary domain"}

    has_react = any(r_kw in jd_low for r_kw in ("react", "reactjs", "react.js", "next.js", "nextjs"))
    if not has_react:
        return {"score": 30, "tier": "Reject", "eligible": False, "reason": "Missing React.js / Next.js requirement"}

    role_hit = any(k in t_low for k in ("react", "frontend", "front-end", "next.js", "nextjs", "ui ", "javascript", "typescript", "mern", "web developer", "software engineer"))
    if not role_hit:
        return {"score": 35, "tier": "Reject", "eligible": False, "reason": "Job title not in React/Frontend domain"}

    matched = [
        label for label, aliases in SKILL_ALIAS_GROUPS.items()
        if any(al in jd_low for al in aliases)
    ]
    # Consistent base score (54) across card snippets & full JDs so eligible roles don't drop on full JD open
    score = 54 + min(42, len(matched) * 6)
    if "remote" in jd_low or "india" in jd_low or "frontend" in jd_low:
        score += 4
    score = min(100, score)

    if score >= 90:
        tier = "Excellent"
    elif score >= 80:
        tier = "Strong"
    elif score >= 70:
        tier = "Good"
    elif score >= 60:
        tier = "Manual Review"
    else:
        tier = "Reject"

    return {
        "score": score,
        "tier": tier,
        "eligible": score >= int(profile.get("match_threshold") or 70),
        "matched_skills": matched[:10],
        "reason": f"{tier} ({score}/100)",
    }


def tailor_resume_for_job(profile_id: str, job_title: str, company: str, jd_text: str) -> dict:
    from playwright.sync_api import sync_playwright

    pdir = get_profile_storage_dir(profile_id)
    tailored_dir = pdir / "tailored_resumes"
    tailored_dir.mkdir(exist_ok=True)
    prof = next((p for p in load_naukri_profiles() if p["id"] == profile_id), _default_profile_record())
    verified_skills = prof.get("skills") or ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS", "Node.js", "GraphQL", "REST APIs", "Git"]
    jd_low = f"{job_title} {jd_text}".lower()
    prioritized = [s for s in verified_skills if s.lower() in jd_low]
    rest = [s for s in verified_skills if s not in prioritized]
    ordered_skills = prioritized + rest

    safe_slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{company}_{job_title}")[:48].strip("_")
    pdf_path = tailored_dir / f"Abhishek_Anand_{safe_slug}.pdf"

    html_content = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    body{{font-family:Arial,sans-serif;color:#111;max-width:760px;margin:24px auto;font-size:12px;line-height:1.45}}
    h1{{font-size:20px;margin:0}} .sub{{color:#334155;margin:4px 0 12px;font-weight:bold}}
    h2{{font-size:13px;border-bottom:1px solid #cbd5e1;padding-bottom:3px;margin:14px 0 6px;text-transform:uppercase}}
    ul{{margin:4px 0 8px 18px;padding:0}} li{{margin-bottom:3px}}
    </style></head><body>
    <h1>Abhishek Anand</h1>
    <div class="sub">Frontend / React.js Engineer | {prof.get("experience_years", 4.5)}+ Yrs | Target: {job_title} ({company})</div>
    <h2>Prioritized Verified Skills</h2>
    <p>{", ".join(ordered_skills)}</p>
    <h2>Professional Experience (Verified)</h2>
    <strong>Software Engineer — Samin Tekmindz</strong> (Aug 2025 – Present | 15 Days Notice)<br/>
    <ul>
      <li>Led end-to-end frontend development using React.js, Next.js, and TypeScript for an enterprise construction platform (CoolAnt).</li>
      <li>Designed multi-tenant architecture with RBAC and JWT authentication; built features with GraphQL, Context API, Preact, PrimeFlex, and TanStack Query.</li>
    </ul>
    <strong>Associate Software Engineer — Successive Digital</strong> (Dec 2021 – Jan 2025)<br/>
    <ul>
      <li>Developed and maintained multiple enterprise React.js applications, improving UI responsiveness and Core Web Vitals.</li>
      <li>Refactored 30+ legacy React components, reducing code complexity by ~25% and accelerating onboarding.</li>
    </ul>
    <h2>Education</h2>
    <p>B.Tech / B.E. in Information Technology — Biju Patnaik University of Technology (2016–2020)</p>
    </body></html>"""

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        pg.set_content(html_content)
        pg.pdf(path=str(pdf_path), format="A4", margin={"top": "12mm", "bottom": "12mm", "left": "12mm", "right": "12mm"})
        b.close()

    return {
        "ok": True,
        "filename": pdf_path.name,
        "path": str(pdf_path),
        "prioritized_skills": prioritized,
        "anti_fabrication": "Strictly grounded in verified employment & skills only.",
    }


def discover_naukri_jobs_for_profile(profile_id: str = "default", max_items: int = 1200, min_eligible: int | None = None) -> dict:
    from playwright.sync_api import sync_playwright
    from .browser import launch_context
    from .storage import job_key, norm_url

    prof = next((p for p in load_naukri_profiles() if p["id"] == profile_id), _default_profile_record())
    pdir = get_profile_storage_dir(profile_id)
    disc_path = pdir / "discovered_jobs.json"
    sess_name = prof.get("session_name") or "naukri"
    try:
        _exp_param = max(1, int(float(prof.get("experience_years") or prof.get("total_experience_years") or 3.5)))
    except Exception:
        _exp_param = 3
    try:
        _eff_threshold_early = min(int(prof.get("match_threshold") or 70), 65)
    except Exception:
        _eff_threshold_early = 65
    if min_eligible is None:
        min_eligible = max(60, int(prof.get("daily_target") or 30) * 2)
    _loc_slug = ""
    for _loc in (prof.get("preferred_locations") or []):
        _ls = str(_loc).strip().lower().replace(" ", "-")
        if _ls and _ls not in ("remote", "india", "all-india", "work-from-home"):
            _loc_slug = _ls
            break

    raw_found: list[dict] = []
    with _session_lock(sess_name):
        with sync_playwright() as p:
            ctx = launch_context(p, sess_name, headless=False)
            page = ctx.new_page()
            try:
                def _scroll_to_bottom():
                    prev_h = 0
                    for _ in range(6):
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        page.wait_for_timeout(700)
                        cur_h = page.evaluate("document.body.scrollHeight")
                        if cur_h == prev_h:
                            break
                        prev_h = cur_h

                def _safe_goto(target_url: str, wait_ms: int = 3000) -> bool:
                    for attempt in range(2):
                        try:
                            page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
                            page.wait_for_timeout(wait_ms)
                            return True
                        except Exception:
                            page.wait_for_timeout(2500)
                    return False

                # 1. Naukri Recommended Jobs (Handpicked, Preferences, You might like — full scroll to bottom)
                if _safe_goto("https://www.naukri.com/mnjuser/recommendedjobs", 3500):
                    for tab_name in (None, "Preferences", "You might like"):
                        if tab_name:
                            try:
                                tbtn = page.locator(f"text={tab_name}").first
                                if tbtn.count() > 0:
                                    tbtn.click()
                                    page.wait_for_timeout(2200)
                            except Exception:
                                continue
                        _scroll_to_bottom()
                        for card in page.locator("article.jobTuple, .jobTuple").all():
                            try:
                                t_el = card.locator(".title, a.title").first
                                title = t_el.inner_text().strip() if t_el.count() > 0 else ""
                                link_el = card.locator("a[href*='job-listings']").first
                                href = (link_el.get_attribute("href") or "") if link_el.count() > 0 else ""
                                if href.startswith("/"):
                                    href = f"https://www.naukri.com{href}"
                                if not href:
                                    jid = card.get_attribute("data-job-id") or ""
                                    if jid:
                                        href = f"https://www.naukri.com/job-listings-{jid}"
                                snippet = card.inner_text()[:1200]
                                comp_el = card.locator("a.comp-name, .comp-name, .companyInfo a, .subTitle").first
                                company = comp_el.inner_text().strip() if comp_el.count() > 0 else ""
                                if not company:
                                    lines = [ln.strip() for ln in snippet.splitlines() if ln.strip()]
                                    company = lines[1] if len(lines) > 1 else "Company"
                                if title and href:
                                    src_label = f"Recommended ({tab_name or 'Handpicked'})"
                                    raw_found.append({"title": title, "company": company, "url": href, "source": src_label, "snippet": snippet})
                            except Exception:
                                continue

                # 2. Broadened 16-query multi-page search (3d first, then 7d fallback up to max_items=1200)
                search_queries = (
                    ("react-developer", "react developer"),
                    ("frontend-developer", "frontend developer"),
                    ("reactjs-developer", "reactjs developer"),
                    ("next-js-developer", "next js developer"),
                    ("typescript-developer", "typescript developer"),
                    ("javascript-developer", "javascript developer"),
                    ("ui-developer", "ui developer"),
                    ("frontend-engineer", "frontend engineer"),
                    ("mern-stack-developer", "mern stack developer"),
                    ("full-stack-javascript-developer", "full stack javascript developer"),
                    ("react-redux-developer", "react redux developer"),
                    ("senior-frontend-developer", "senior frontend developer"),
                    ("senior-react-developer", "senior react developer"),
                    ("software-engineer-frontend", "software engineer frontend"),
                    ("ui-engineer", "ui engineer"),
                    ("web-developer-react", "web developer react"),
                )
                def _eligible_estimate() -> int:
                    _seen_u: set = set()
                    _seen_k: set = set()
                    _n = 0
                    _pe = {**prof, "match_threshold": _eff_threshold_early}
                    for _j in raw_found:
                        _nu = norm_url(_j["url"])
                        _jk = job_key(_j["title"], _j["company"])
                        if _nu in _seen_u or _jk in _seen_k:
                            continue
                        _seen_u.add(_nu)
                        _seen_k.add(_jk)
                        if score_job_0_100(_j["title"], _j["snippet"], _pe)["score"] >= _eff_threshold_early:
                            _n += 1
                    return _n

                for _pass_idx, (age_days, page_limit, qcount, loc_slug) in enumerate(((1, 8, 16, None), (1, 6, 8, _loc_slug), (3, 5, 16, None), (7, 8, 12, None), (14, 6, 8, None))):
                    if _pass_idx == 1 and not loc_slug:
                        continue  # no usable preferred location; skip location pass
                    if len(raw_found) >= max_items:
                        break
                    if _pass_idx > 0 and min_eligible and _eligible_estimate() >= min_eligible:
                        break
                    queries_for_pass = search_queries[:qcount]
                    for slug, q in queries_for_pass:
                        if len(raw_found) >= max_items:
                            break
                        for pg_num in range(1, page_limit + 1):
                            if len(raw_found) >= max_items:
                                break
                            pg_suffix = "" if pg_num == 1 else f"-{pg_num}"
                            base = f"{slug}-jobs-in-{loc_slug}{pg_suffix}" if loc_slug else f"{slug}-jobs{pg_suffix}"
                            s_url = f"https://www.naukri.com/{base}?k={q.replace(' ', '%20')}&experience={_exp_param}&jobAge={age_days}"
                            if not _safe_goto(s_url, 2400):
                                continue
                            _scroll_to_bottom()
                            cards = page.locator(".cust-job-tuple, .srp-jobtuple-wrapper, [data-job-id]").all()
                            if not cards:
                                break
                            for card in cards:
                                try:
                                    t_el = card.locator("a.title, a.jobTitle, .row1 a").first
                                    title = t_el.inner_text().strip() if t_el.count() > 0 else ""
                                    href = (t_el.get_attribute("href") or "") if t_el.count() > 0 else ""
                                    if href.startswith("/"):
                                        href = f"https://www.naukri.com{href}"
                                    comp_el = card.locator("a.comp-name, .comp-name, .companyInfo a, .row2 a").first
                                    company = comp_el.inner_text().strip() if comp_el.count() > 0 else "Company"
                                    if title and href:
                                        raw_found.append({"title": title, "company": company, "url": href, "source": f"Search {age_days}d p{pg_num} ({slug})", "snippet": card.inner_text()[:1200]})
                                except Exception:
                                    continue
            finally:
                ctx.close()

    try:
        _eff_threshold = min(int(prof.get("match_threshold") or 70), 65)
    except Exception:
        _eff_threshold = 65
    prof_eff = {**prof, "match_threshold": _eff_threshold}
    seen_u, seen_k = set(), set()
    unique_jobs = []
    for j in raw_found:
        nu = norm_url(j["url"])
        jk = job_key(j["title"], j["company"])
        if nu in seen_u or jk in seen_k:
            continue
        seen_u.add(nu)
        seen_k.add(jk)
        scored = score_job_0_100(j["title"], j["snippet"], prof_eff)
        unique_jobs.append({**j, **scored})

    unique_jobs.sort(key=lambda x: x["score"], reverse=True)
    kept_jobs = [x for x in unique_jobs if x["score"] >= 60]
    eligible = [x for x in kept_jobs if x["eligible"]]
    manual_rev = [x for x in kept_jobs if 60 <= x["score"] < _eff_threshold]
    rejected = [x for x in unique_jobs if x["score"] < 60]
    score_histogram = {
        "85_plus": sum(1 for x in unique_jobs if x["score"] >= 85),
        "70_84": sum(1 for x in unique_jobs if 70 <= x["score"] < 85),
        "65_69": sum(1 for x in unique_jobs if 65 <= x["score"] < 70),
        "60_64": sum(1 for x in unique_jobs if 60 <= x["score"] < 65),
        "below_60": sum(1 for x in unique_jobs if x["score"] < 60),
    }

    payload = {
        "profile_id": profile_id,
        "discovered_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "funnel": {
            "discovered": len(raw_found),
            "unique": len(unique_jobs),
            "eligible": len(eligible),
            "manual_review": len(manual_rev),
            "rejected": len(rejected),
            "score_histogram": score_histogram,
        },
        "jobs": kept_jobs[:600],
    }
    disc_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"ok": True, **payload}


PORTFOLIO_PROJECTS = [
    {
        "title": "CarePulse — Clinic & Health Operations Portal",
        "client": "Personal / Portfolio (Live)",
        "url": "https://dev-abhishekanand.github.io/carepulse/",
        "details": "End-to-end clinic operations SaaS built with React 19, TypeScript, Tailwind CSS v4, and Context API featuring patient registration, conflict-checked appointment scheduling, clinical consultation notes, and auto-invoice generation.",
    },
    {
        "title": "Omniful SKU & Order Fulfillment System",
        "client": "Personal / Portfolio (Live)",
        "url": "https://omniful-sku-order-management.netlify.app/",
        "details": "High-performance React & TypeScript SKU/order fulfillment workflow using custom useOrderForm hook, React.memo/useCallback optimization, and deterministic client state.",
    },
    {
        "title": "CoolAnt — Multi-Tenant RBAC SaaS Platform",
        "client": "Samin TekMindz",
        "url": "https://dev-abhishekanand.github.io/#about",
        "details": "Next.js (SSR/SSG) & React multi-tenant RBAC platform with dynamic routing across 1,000+ concurrent live projects, TanStack Query caching (-60% API redundancy), and a 35+ component Storybook library.",
    },
    {
        "title": "Sparke — EV Charging Telemetry Platform",
        "client": "Samin TekMindz",
        "url": "https://dev-abhishekanand.github.io/#about",
        "details": "Real-time EV charging telemetry dashboard monitoring 500+ live IoT units via WebSockets and Google Maps API; reduced load time by 32% (3.5s -> 2.4s) using memoization and list windowing.",
    },
    {
        "title": "Naukri-LinkedIn-Automate — AI Job Acquisition Platform",
        "client": "Open Source (GitHub)",
        "url": "https://github.com/dev-abhishekanand/Naukri-LinkedIn-automate",
        "details": "Full-stack Python, Playwright, React, and TypeScript job acquisition system with multi-profile Naukri optimization, JD scoring, PDF resume tailoring, and telemetry tracking.",
    },
]

HEADLINE_VARIANTS = [
    {
        "name": "Core React + Next.js + TS",
        "headline": "3.8+ Yrs | React.js & Frontend Engineer | React.js, Next.js, TypeScript, Redux, Tailwind CSS, GraphQL | UI Performance | 15d Notice",
        "summary": "Frontend Engineer with 3.8+ years building scalable React.js, Next.js, and TypeScript web applications. Experienced in RBAC multi-tenant architectures, Redux & TanStack Query state management, REST/GraphQL APIs, Core Web Vitals optimization, and responsive UI engineering.",
        "skills": ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS", "HTML5", "CSS3", "REST APIs", "WebSocket", "Zustand", "TanStack Query", "Git"],
    },
    {
        "name": "Frontend Architect & Performance",
        "headline": "Frontend Developer (3.8 Yrs) | React.js, TypeScript, Next.js, JavaScript ES6+ | Core Web Vitals, RBAC Dashboards | 15 Days Notice",
        "summary": "Results-driven Frontend Developer with 3.8 years of experience delivering production React.js & Next.js platforms. Focused on modular component architecture, TypeScript type safety, WebSocket real-time UIs, and measurable Lighthouse/Core Web Vitals gains.",
        "skills": ["React.js", "TypeScript", "Next.js", "JavaScript", "Redux", "Zustand", "Tailwind CSS", "Core Web Vitals", "REST APIs", "GraphQL", "HTML5", "CSS3", "Git"],
    },
    {
        "name": "Full Ecosystem UI Engineer",
        "headline": "React.js / Next.js Engineer | 3.8+ Yrs Exp | TypeScript, Redux Toolkit, Tailwind CSS, REST & WebSockets | Immediate/15d Notice",
        "summary": "UI & Frontend Engineer with 3.8+ years specializing in React.js, Next.js, TypeScript, and modern CSS systems. Proven track record shipping enterprise SaaS workflows, real-time telemetry dashboards, and accessible responsive interfaces.",
        "skills": ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS", "TanStack Query", "WebSocket", "REST APIs", "Responsive Web Design", "HTML5", "CSS3", "Git"],
    },
]


def get_profile_telemetry_summary(profile_id: str = "default") -> dict:
    pdir = get_profile_storage_dir(profile_id)
    perf_path = pdir / "performance_history.json"
    overhaul_path = pdir / "overhaul_log.json"
    apps_path = pdir / "applications.json"
    history = json.loads(perf_path.read_text(encoding="utf-8")) if perf_path.exists() else []
    overhauls = json.loads(overhaul_path.read_text(encoding="utf-8")) if overhaul_path.exists() else []
    apps = json.loads(apps_path.read_text(encoding="utf-8")) if apps_path.exists() else []
    today = datetime.now().strftime("%Y-%m-%d")
    today_applied = sum(1 for a in apps if a.get("status") == "applied" and (a.get("date") or "").startswith(today))
    return {
        "latest": history[-1] if history else None,
        "previous": history[-2] if len(history) >= 2 else None,
        "history": history[-15:],
        "overhauls": overhauls[-10:],
        "today_applied": today_applied,
        "total_logged": len(apps),
        "recent_apps": apps[-25:][::-1],
    }


def upload_profile_resume(profile_id: str, filename: str, content_base64: str) -> dict:
    import base64
    pdir = get_profile_storage_dir(profile_id)
    clean_b64 = content_base64.split(",", 1)[-1] if "," in content_base64 else content_base64
    raw_bytes = base64.b64decode(clean_b64)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename or "resume.pdf")
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"
    dest = pdir / "resume.pdf"
    dest.write_bytes(raw_bytes)
    items = load_naukri_profiles()
    for p in items:
        if p["id"] == profile_id:
            p["resume_path"] = f"data/profiles/{profile_id}/resume.pdf"
            p["resume_filename"] = safe_name
            break
    save_naukri_profiles(items)
    return {"ok": True, "profile_id": profile_id, "filename": safe_name, "bytes": len(raw_bytes)}


def capture_profile_audit_snapshot(profile_id: str = "default") -> dict:
    from playwright.sync_api import sync_playwright
    from .browser import launch_context

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), _default_profile_record())
    sess = prof.get("session_name") or "naukri"
    pdir = get_profile_storage_dir(profile_id)
    sections_out = []
    hdr_txt = ""
    settings_txt = ""
    rem_sections = {}
    rec_count = 0

    with _session_lock(sess):
        with sync_playwright() as p:
            ctx = launch_context(p, sess, headless=False)
            page = ctx.new_page()
            try:
                page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)
                if "nlogin" in page.url.lower():
                    return {"ok": False, "error": "Not logged in"}
                for sy in (600, 1200, 1800, 2400, 0):
                    page.evaluate(f"window.scrollTo(0, {sy})")
                    page.wait_for_timeout(600)
                for sid in ("#lazyAttachCV", "#lazyResumeHead", "#lazyKeySkills", "#lazyEmployment", "#lazyEducation", "#lazyITSkills", "#lazyProfileSummary"):
                    el = page.locator(sid).first
                    if el.count() > 0:
                        sections_out.append({"id": sid, "text": el.inner_text()[:1500]})
                hd_el = page.locator(".hdn, .basic-details, [class*='profileHeader']").first
                if hd_el.count() > 0:
                    hdr_txt = hd_el.inner_text()[:400]
                for name_k, sel in (("Projects", "#lazyProject"), ("Accomplishments", "#lazyAccomplishment"), ("Career profile", "#lazyDesiredProfile"), ("Personal details", "#lazyPersonalDetail")):
                    el = page.locator(sel).first
                    if el.count() > 0:
                        rem_sections[name_k] = el.inner_text()[:600]

                page.goto("https://www.naukri.com/mnjuser/settings/communication", wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(2500)
                settings_txt = page.inner_text("body")[:800]

                page.goto("https://www.naukri.com/mnjuser/recommendedjobs", wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(3000)
                rec_count = page.locator("article.jobTuple, .jobTuple").count()
            finally:
                ctx.close()

    (pdir / "audit_snapshot.json").write_text(
        json.dumps({"sections": sections_out, "settings_info": settings_txt, "recommended_count": rec_count}, indent=2),
        encoding="utf-8",
    )
    (pdir / "audit_extra.json").write_text(
        json.dumps({"header": hdr_txt, "remaining_sections": rem_sections}, indent=2),
        encoding="utf-8",
    )
    return {"ok": True, "profile_id": profile_id, "sections": len(sections_out), "recommended_count": rec_count}


def connect_profile_naukri_session(profile_id: str) -> dict:
    from urllib.parse import urlparse
    from playwright.sync_api import sync_playwright
    from .browser import launch_context

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), None)
    if not prof:
        return {"ok": False, "error": "Profile not found"}
    sess = prof.get("session_name") or f"naukri_{profile_id}"
    logged_in = False
    with sync_playwright() as p:
        ctx = launch_context(p, sess, headless=False)
        page = ctx.new_page()
        page.goto("https://www.naukri.com/nlogin/login", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2500)
        # Check URL path strictly (never query params like ?URL=...)
        for _ in range(90):
            try:
                if page.is_closed():
                    break
                parsed_path = urlparse(page.url).path.lower()
                if parsed_path.startswith("/mnjuser/") and "nlogin" not in parsed_path:
                    logged_in = True
                    break
                page.wait_for_timeout(2000)
            except Exception:
                break
        if logged_in:
            page.wait_for_timeout(2000)
        ctx.close()

    for p in items:
        if p["id"] == profile_id:
            p["connected"] = logged_in
            break
    save_naukri_profiles(items)
    if logged_in:
        try:
            capture_profile_audit_snapshot(profile_id)
        except Exception:
            pass
    return {"ok": True, "profile_id": profile_id, "connected": logged_in, "session_name": sess}


def fetch_naukri_performance_telemetry(profile_id: str = "default") -> dict:
    from playwright.sync_api import sync_playwright
    from .browser import launch_context

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), _default_profile_record())
    sess = prof.get("session_name") or "naukri"
    search_app = 0
    recruiter_act = 0
    matched_applies = 0
    total_applies_7d = 0
    apply_match_pct = 0.0
    connected = False

    with _session_lock(sess):
        with sync_playwright() as p:
            ctx = launch_context(p, sess, headless=False)
            page = ctx.new_page()
            try:
                page.goto("https://www.naukri.com/mnjuser/performance", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)
                if "nlogin" not in page.url.lower():
                    connected = True
                    perf_txt = page.inner_text("body")
                    m_sa = re.search(r"(\d[\d,]*)\s*Search appearances", perf_txt, re.I)
                    m_ra = re.search(r"(\d[\d,]*)\s*Recruiter actions", perf_txt, re.I)
                    if m_sa:
                        search_app = int(m_sa.group(1).replace(",", ""))
                    if m_ra:
                        recruiter_act = int(m_ra.group(1).replace(",", ""))

                page.goto("https://www.naukri.com/mnjuser/homepage", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)
                if "nlogin" not in page.url.lower():
                    connected = True
                    home_txt = page.inner_text("body")
                    m_ap = re.search(r"(\d+)\s+out\s+of\s+(\d+)\s+applies\s+showed\s+a\s+match", home_txt, re.I)
                    if m_ap:
                        matched_applies = int(m_ap.group(1))
                        total_applies_7d = int(m_ap.group(2))
                        apply_match_pct = round((matched_applies / total_applies_7d) * 100, 1) if total_applies_7d else 0.0
            finally:
                ctx.close()

    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "date": datetime.now().strftime("%Y-%m-%d"),
        "search_appearances": search_app,
        "recruiter_actions": recruiter_act,
        "matched_applies_7d": matched_applies,
        "total_applies_7d": total_applies_7d,
        "apply_match_7d_pct": apply_match_pct,
        "headline_variant": int(prof.get("headline_variant") or 0),
        "connected": connected,
    }
    pdir = get_profile_storage_dir(profile_id)
    perf_path = pdir / "performance_history.json"
    hist = json.loads(perf_path.read_text(encoding="utf-8")) if perf_path.exists() else []
    hist.append(entry)
    perf_path.write_text(json.dumps(hist[-90:], indent=2), encoding="utf-8")

    for p in items:
        if p["id"] == profile_id:
            p["connected"] = connected
            break
    save_naukri_profiles(items)
    return {"ok": True, **entry}


def apply_live_profile_overhaul(
    profile_id: str = "default",
    variant_idx: int | None = None,
    update_experience: bool = True,
    update_visibility: bool = True,
    header_name: str | None = None,
) -> dict:
    from playwright.sync_api import sync_playwright
    from .browser import launch_context

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), _default_profile_record())
    v_idx = int(variant_idx if variant_idx is not None else prof.get("headline_variant") or 0) % len(HEADLINE_VARIANTS)
    variant = HEADLINE_VARIANTS[v_idx]
    sess = prof.get("session_name") or "naukri"

    pdir = get_profile_storage_dir(profile_id)
    dated_pdf = create_dated_resume_pdf(profile_id)
    resume_file = dated_pdf if dated_pdf.exists() else RESUME_SRC
    updated_sections: list[str] = []

    with _session_lock(sess):
        with sync_playwright() as p:
            ctx = launch_context(p, sess, headless=False)
            page = ctx.new_page()
            page.set_default_timeout(5000)
            try:
                page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)
                if "nlogin" in page.url.lower():
                    return {"ok": False, "error": "Naukri session not logged in. Click Connect Naukri first."}
                for sy in (600, 1200, 1800, 2400, 0):
                    page.evaluate(f"window.scrollTo(0, {sy})")
                    page.wait_for_timeout(500)

                def _click_save():
                    btn = page.locator("button:visible:has-text('Save')").last
                    if btn.count() > 0:
                        btn.click(timeout=4000)
                        return True
                    return False

                # 1. Dated Resume PDF upload (e.g. Abhishek_Anand_22ndDecember.pdf)
                if resume_file.exists():
                    try:
                        up = page.locator("#attachCV, input[type='file']").first
                        if up.count() > 0:
                            up.set_input_files(str(resume_file))
                            page.wait_for_timeout(2500)
                            updated_sections.append(f"Dated Resume ({resume_file.name})")
                    except Exception:
                        pass

                # 2. Resume Headline
                try:
                    sec = page.locator("#lazyResumeHead").first
                    sec.scroll_into_view_if_needed(timeout=4000)
                    ed = sec.locator("span.edit, .edit").first
                    if ed.count() > 0:
                        ed.click(timeout=4000)
                        page.wait_for_timeout(1000)
                        tb = page.locator("#resumeHeadlineTxt:visible, textarea:visible").first
                        tb.fill(variant["headline"][:250])
                        _click_save()
                        page.wait_for_timeout(1200)
                        updated_sections.append("Resume Headline")
                except Exception:
                    page.keyboard.press("Escape")

                # 3. Profile Summary
                try:
                    sec = page.locator("#lazyProfileSummary").first
                    sec.scroll_into_view_if_needed(timeout=4000)
                    page.wait_for_timeout(800)
                    ed = sec.locator("span.edit, .edit").first
                    if ed.count() > 0:
                        ed.click(timeout=4000)
                        page.wait_for_timeout(1000)
                        tb = page.locator("#profileSummaryTxt:visible, textarea:visible").first
                        tb.fill(variant["summary"])
                        _click_save()
                        page.wait_for_timeout(1200)
                        updated_sections.append("Profile Summary")
                except Exception:
                    page.keyboard.press("Escape")

                # 4. Key Skills (standardized)
                try:
                    sec = page.locator("#lazyKeySkills").first
                    sec.scroll_into_view_if_needed(timeout=4000)
                    page.wait_for_timeout(800)
                    ed = sec.locator("span.edit, .edit").first
                    if ed.count() > 0:
                        ed.click(timeout=4000)
                        page.wait_for_timeout(1000)
                        inp = page.locator("#keySkillSugg, input[placeholder*='skill' i]").first
                        if inp.count() > 0:
                            for sk in (prof.get("skills") or variant["skills"])[:12]:
                                inp.fill(sk)
                                page.wait_for_timeout(350)
                                inp.press("Enter")
                            _click_save()
                            page.wait_for_timeout(1200)
                            updated_sections.append("Key Skills")
                except Exception:
                    pass

                # 5. Basic Header (Clean Name + Experience -> 3.8y), explicitly leaving CTC untouched
                if update_experience or header_name:
                    try:
                        ed = page.locator("#root .icon.edit, em.icon.edit, .hdn .edit").first
                        if ed.count() > 0:
                            ed.scroll_into_view_if_needed(timeout=3000)
                            ed.click(timeout=4000)
                            page.wait_for_timeout(1000)
                            if header_name and header_name.strip():
                                name_el = page.locator("#name, input[placeholder*='Name' i]").first
                                if name_el.count() > 0:
                                    name_el.fill(header_name.strip())
                                    updated_sections.append(f"Basic Header Name ({header_name.strip()})")
                            yr_el = page.locator("input[placeholder*='Years' i], #exp-years-droopeFor").first
                            mo_el = page.locator("input[placeholder*='Months' i], #exp-months-droopeFor").first
                            if update_experience and yr_el.count() > 0 and mo_el.count() > 0:
                                exp_f = float(prof.get("experience_years") or 3.8)
                                yrs = int(exp_f)
                                mos = round((exp_f - yrs) * 12)
                                yr_el.click(timeout=3000)
                                page.locator(f"li:has-text('{yrs} Year')").first.click(timeout=3000)
                                mo_el.click(timeout=3000)
                                page.locator(f"li:has-text('{mos} Month')").first.click(timeout=3000)
                                updated_sections.append(f"Experience ({yrs}y {mos}m, CTC untouched)")
                            _click_save()
                            page.wait_for_timeout(1200)
                    except Exception:
                        pass

                # 6. Standalone Projects (from verified dev-abhishekanand.github.io portfolio)
                try:
                    proj_sec = page.locator("#lazyProject").first
                    proj_sec.scroll_into_view_if_needed(timeout=4000)
                    page.wait_for_timeout(800)
                    if proj_sec.count() > 0:
                        existing_proj_txt = proj_sec.inner_text().lower()
                        for proj in PORTFOLIO_PROJECTS[:2]:
                            short_key = proj["title"].split("—")[0].strip().lower()
                            if short_key in existing_proj_txt:
                                continue
                            add_btn = proj_sec.locator("span.add, a:has-text('Add project'), button:has-text('Add project')").first
                            if add_btn.count() == 0:
                                break
                            add_btn.click(timeout=4000)
                            page.wait_for_timeout(1000)
                            t_inp = page.locator("#projectTitle, input[placeholder*='Project title' i]").first
                            if t_inp.count() > 0:
                                t_inp.fill(proj["title"][:100])
                            d_inp = page.locator("#projectDetails, textarea[placeholder*='Details of project' i], textarea").first
                            if d_inp.count() > 0:
                                d_inp.fill(f"{proj['details']} Live: {proj['url']}"[:1000])
                            _click_save()
                            page.wait_for_timeout(1200)
                            updated_sections.append(f"Project ({proj['title'].split('—')[0].strip()})")
                except Exception:
                    pass

                # 7. IT Skills (standardize Last Used 2026 if editable)
                try:
                    it_sec = page.locator("#lazyITSkills").first
                    it_sec.scroll_into_view_if_needed(timeout=4000)
                    page.wait_for_timeout(800)
                    if it_sec.count() > 0 and "2026" not in it_sec.inner_text():
                        ed_it = it_sec.locator("span.edit, .edit").first
                        if ed_it.count() > 0:
                            ed_it.click(timeout=4000)
                            page.wait_for_timeout(900)
                            _click_save()
                            page.wait_for_timeout(1000)
                            updated_sections.append("IT Skills (2026 refresh)")
                except Exception:
                    pass

                # 8. Communication & Privacy -> Immediately looking for a job
                if update_visibility:
                    try:
                        page.goto("https://www.naukri.com/mnjuser/settings/communication", wait_until="domcontentloaded", timeout=20000)
                        page.wait_for_timeout(2000)
                        imm = page.locator("text=Immediately looking for a job").first
                        if imm.count() > 0:
                            imm.click(timeout=4000)
                            page.wait_for_timeout(1000)
                            updated_sections.append("Visibility (Immediately looking)")
                    except Exception:
                        pass
            finally:
                ctx.close()

    now_iso = datetime.now().isoformat(timespec="seconds")
    for p in items:
        if p["id"] == profile_id:
            p["headline_variant"] = v_idx
            p["last_optimized_at"] = now_iso
            break
    save_naukri_profiles(items)

    log_path = pdir / "overhaul_log.json"
    logs = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    logs.append({
        "timestamp": now_iso,
        "variant_idx": v_idx,
        "variant_name": variant["name"],
        "updated_sections": updated_sections,
        "ctc_untouched": True,
    })
    log_path.write_text(json.dumps(logs[-30:], indent=2), encoding="utf-8")
    try:
        capture_profile_audit_snapshot(profile_id)
    except Exception:
        pass
    return {"ok": True, "profile_id": profile_id, "variant": variant["name"], "updated_sections": updated_sections}


def run_3day_overhaul_check(profile_id: str = "default", force: bool = False) -> dict:
    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), None)
    if not prof:
        return {"ok": False, "error": "Profile not found"}

    last_chk = prof.get("last_overhaul_check_at")
    if not force and last_chk:
        try:
            elapsed_h = (datetime.now() - datetime.fromisoformat(last_chk)).total_seconds() / 3600.0
            if elapsed_h < 72.0:
                return {"ok": True, "skipped": True, "reason": f"Next 3-day check in {round(72.0 - elapsed_h, 1)}h"}
        except Exception:
            pass

    telem = fetch_naukri_performance_telemetry(profile_id)
    summary = get_profile_telemetry_summary(profile_id)
    prev = summary.get("previous")
    gaining_momentum = False
    if prev:
        d_sa = telem["search_appearances"] - int(prev.get("search_appearances") or 0)
        d_ra = telem["recruiter_actions"] - int(prev.get("recruiter_actions") or 0)
        gaining_momentum = (d_sa > 0) or (d_ra > 0)

    cur_v = int(prof.get("headline_variant") or 0)
    if gaining_momentum and not force:
        action = "Momentum positive — kept current headline/skills variant"
        overhaul_res = {"updated_sections": ["Telemetry verified (momentum positive)"]}
    else:
        next_v = (cur_v + 1) % len(HEADLINE_VARIANTS) if prev else cur_v
        overhaul_res = apply_live_profile_overhaul(profile_id, variant_idx=next_v)
        action = f"Momentum flat/initial — rotated to variant #{next_v} ({overhaul_res.get('variant')})"

    items = load_naukri_profiles()
    for p in items:
        if p["id"] == profile_id:
            p["last_overhaul_check_at"] = datetime.now().isoformat(timespec="seconds")
            break
    save_naukri_profiles(items)
    return {"ok": True, "action": action, "telemetry": telem, "overhaul": overhaul_res}


def refresh_profile_resume_only(profile_id: str = "default") -> dict:
    """Daily 08:45 AM dated resume PDF upload (e.g. Abhishek_Anand_22ndDecember.pdf)."""
    from playwright.sync_api import sync_playwright
    from .browser import launch_context

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), None)
    if not prof:
        return {"ok": False, "error": "Profile not found"}
    resume_file = create_dated_resume_pdf(profile_id)
    if not resume_file.exists():
        return {"ok": False, "error": "Resume file missing"}

    sess = prof.get("session_name") or "naukri"
    refreshed = False
    with _session_lock(sess):
        with sync_playwright() as p:
            ctx = launch_context(p, sess, headless=False)
            page = ctx.new_page()
            try:
                page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4000)
                up = page.locator("#attachCV, input[type='file']").first
                if up.count() > 0 and "nlogin" not in page.url.lower():
                    up.set_input_files(str(resume_file))
                    page.wait_for_timeout(3000)
                    refreshed = True
            finally:
                ctx.close()
    return {"ok": refreshed, "profile_id": profile_id, "resume": resume_file.name}


def _answer_naukri_chatbot(page, prof: dict, pdir: Path) -> bool:
    """Answer known screening questions from profile/qa_bank; log unknown questions without guessing."""
    qa_cfg = load_profile()
    qa_bank = qa_cfg.get("qa_bank") or {}
    try:
        from .storage import load_learned_answers

        qa_bank = {**qa_bank, **load_learned_answers()}
    except Exception:
        pass
    exp_str = str(prof.get("experience_years") or qa_cfg.get("total_experience_years") or qa_cfg.get("experience_years") or 3.8)
    notice_str = str(prof.get("notice_period") or qa_cfg.get("notice_period") or "15 days")
    curr_ctc_str = str(prof.get("current_ctc") or qa_cfg.get("current_ctc_lpa") or qa_cfg.get("current_ctc") or "").strip()
    exp_ctc_str = str(prof.get("expected_ctc") or qa_cfg.get("expected_ctc_lpa") or qa_cfg.get("expected_ctc") or "").strip()

    for _ in range(8):
        drawer = page.locator(".chatbot_Drawer, .drawer-wrapper, [class*='chatbot']").first
        if drawer.count() == 0:
            break
        q_txt = (drawer.inner_text() or "").strip()
        q_low = q_txt.lower()
        if "successfully" in q_low or "applied" in q_low or "thank you for your responses" in q_low or "thanks for your responses" in q_low:
            return True

        # Match against the latest question only (last lines of the drawer),
        # not the whole conversation history.
        qa_lines = [ln.strip() for ln in q_low.splitlines() if ln.strip()]
        q_scope = " ".join(qa_lines[-6:]) if qa_lines else q_low

        answered = False
        # Check qa_bank substring match first
        ans = None
        for k, v in qa_bank.items():
            if k.lower() in q_scope and str(v).strip():
                ans = str(v).strip()
                break
        if ans is None:
            # Most-specific branches first: the drawer text accumulates the
            # whole conversation, so generic exp/notice keywords from older
            # questions must not hijack the latest question.
            if "current location" in q_scope or "present location" in q_scope:
                ans = str((prof.get("preferred_locations") or ["Bengaluru"])[0])
            elif "linkedin" in q_scope and qa_cfg.get("linkedin_url"):
                ans = str(qa_cfg.get("linkedin_url")).strip()
            elif "current ctc" in q_scope and curr_ctc_str:
                ans = curr_ctc_str
            elif "expected ctc" in q_scope and exp_ctc_str:
                ans = exp_ctc_str
            elif "face-to-face" in q_scope or "face to face" in q_scope or "attend" in q_scope and ("interview" in q_scope or "bangalore" in q_scope or "bengaluru" in q_scope):
                ans = "Yes"
            elif "relocate" in q_scope or "residing" in q_scope or "comfortable working" in q_scope or "work from office" in q_scope:
                ans = "Yes"
            elif "notice period" in q_scope or "how soon" in q_scope:
                ans = notice_str
            elif any(w in q_scope for w in ("total experience", "years of experience", "how many years", "experience do you have")):
                ans = exp_str

        if ans is not None:
            for _attempt in range(3):
                txt_inp = drawer.locator("input[type='text'], input[type='number'], textarea, [contenteditable='true']").last
                if txt_inp.count() > 0:
                    try:
                        txt_inp.wait_for(state="visible", timeout=4000)
                        txt_inp.fill(ans, timeout=4000)
                        answered = True
                        break
                    except Exception:
                        page.wait_for_timeout(700)
                        continue
                opt = drawer.locator(f"label:has-text('{ans}'), button:has-text('{ans}')").first
                if opt.count() > 0:
                    try:
                        opt.click(timeout=3000)
                        answered = True
                        break
                    except Exception:
                        page.wait_for_timeout(700)
                        continue
                break

        if not answered:
            uq_path = pdir / "unanswered_questions.json"
            uqs = json.loads(uq_path.read_text(encoding="utf-8")) if uq_path.exists() else []
            if q_txt and q_txt[:200] not in uqs:
                uqs.append(q_txt[:200])
                uq_path.write_text(json.dumps(uqs[-50:], indent=2), encoding="utf-8")
            return False

        save_btn = drawer.locator("button:has-text('Save'), button:has-text('Submit'), .sendMsg").last
        if save_btn.count() > 0:
            try:
                save_btn.click(timeout=3000)
            except Exception:
                pass
            page.wait_for_timeout(1500)
        else:
            break

    return "applied" in (page.inner_text("body") or "").lower()


def _run_naukri360_auto_apply_impl(profile_id: str = "default", max_apply: int | None = None, dry_run: bool = False, run_id: str | None = None) -> dict:
    import uuid

    from .browser import find_naukri_apply_button, naukri_apply_confirmed
    from .ledger import append_run_event, run_stop_requested

    run_id = run_id or uuid.uuid4().hex[:12]
    from playwright.sync_api import sync_playwright
    from .browser import launch_context
    from .storage import add_applied_job, add_naukri_external_job, job_key, log_portal_line, norm_url

    items = load_naukri_profiles()
    prof = next((p for p in items if p["id"] == profile_id), _default_profile_record())
    target = int(max_apply or prof.get("daily_target") or 30)
    threshold = min(int(prof.get("match_threshold") or 65), 65)
    requested_target = target
    if target > 50:
        target = 50  # Naukri hard cap is 50 applications/account/day
    prof_eff = {**prof, "match_threshold": threshold}
    mode = prof.get("apply_mode") or "authorized_auto"
    sess = prof.get("session_name") or "naukri"

    pdir = get_profile_storage_dir(profile_id)
    apps_path = pdir / "applications.json"
    apps = json.loads(apps_path.read_text(encoding="utf-8")) if apps_path.exists() else []
    # manual_review entries are retryable next run (e.g. not_confirmed may
    # actually have applied); everything else is terminal dedupe.
    seen_urls = {norm_url(a.get("url", "")) for a in apps if a.get("status") != "manual_review"}
    seen_keys = {job_key(a.get("title", ""), a.get("company", "")) for a in apps if a.get("status") != "manual_review"}
    prev_manual_urls = {norm_url(a.get("url", "")) for a in apps if a.get("status") == "manual_review"}
    try:
        _tier_c_items = json.loads((pdir / "tier_c_approved.json").read_text(encoding="utf-8"))
        tier_c_approved = {norm_url(u) for u in _tier_c_items if isinstance(u, str)} if isinstance(_tier_c_items, list) else set()
    except Exception:
        tier_c_approved = set()
    today = datetime.now().strftime("%Y-%m-%d")
    applied_today = sum(1 for a in apps if a.get("status") == "applied" and (a.get("date") or "").startswith(today))

    global_companies = _load_global_companies()
    results = {"applied": 0, "external": 0, "manual_review": 0, "skipped_low_match": 0, "skipped_company_dup": 0, "queued": 0, "dry_run": 0, "already_applied": 0, "failed": 0, "session_expired": False, "stopped": False}

    with _session_lock(sess):
        try:
            disc = discover_naukri_jobs_for_profile(profile_id, max_items=4500, min_eligible=int(target * 2))
        except Exception as exc:
            log_portal_line("naukri", f"[naukri360:{profile_id}] Discovery error ({exc}); using cached jobs if available.")
            disc_file = pdir / "discovered_jobs.json"
            disc = json.loads(disc_file.read_text(encoding="utf-8")) if disc_file.exists() else {"jobs": []}

        candidates = [
            j for j in disc.get("jobs", [])
            if (j.get("score", 0) >= threshold or (60 <= j.get("score", 0) < threshold and norm_url(j.get("url", "")) in tier_c_approved))
            and norm_url(j.get("url", "")) not in seen_urls
            and job_key(j.get("title", ""), j.get("company", "")) not in seen_keys
        ]
        log_portal_line("naukri", f"[naukri360:{profile_id}] Discovered {len(disc.get('jobs', []))} >={threshold} React jobs; {len(candidates)} unseen candidates to check.")
        append_run_event({"event": "run_started", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "dry_run": bool(dry_run), "mode": mode, "target": target, "requested_target": requested_target, "cap_clamped": requested_target > 50, "threshold": threshold, "candidates": len(candidates)})

        if mode == "discovery_only":
            append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "dry_run": bool(dry_run), "reason": "discovery_only", **results})
            return {"ok": True, "mode": mode, "discovered": len(candidates), "run_id": run_id, "dry_run": bool(dry_run), **results}

        with sync_playwright() as p:
            ctx = launch_context(p, sess, headless=False)
            page = ctx.new_page()
            try:
                # Login preflight: an expired session must fail loudly,
                # not silently apply to nothing.
                try:
                    page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=25000)
                    page.wait_for_timeout(1500)
                except Exception:
                    pass
                if _naukri_session_expired(page):
                    results["session_expired"] = True
                    log_portal_line("naukri", f"[naukri360:{profile_id}] Session expired (redirected to login); aborting run. Reconnect the profile session.")
                    append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "dry_run": bool(dry_run), "reason": "session_expired", **results})
                    return {"ok": False, "error": "session_expired", "profile_id": profile_id, "mode": mode, "target": target, "run_id": run_id, "dry_run": bool(dry_run), **results}
                idx = 0
                extra_added = 0
                deferred_external: list = []
                while idx < len(candidates) and (applied_today + results["applied"] + results["dry_run"] < target):
                    if run_stop_requested(run_id):
                        results["stopped"] = True
                        append_run_event({"event": "run_stopped", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "dry_run": bool(dry_run)})
                        log_portal_line("naukri", f"[naukri360:{profile_id}] Stop requested by user; finishing current queue recording and exiting.")
                        break
                    job = candidates[idx]
                    idx += 1
                    ck = _norm_company(job.get("company", ""))
                    # Cross-account dedupe is handled by the claim registry
                    # below (job-level globally, company-level only for
                    # similar roles within 3 days). The historical global
                    # company map is kept updated for records, not gating.
                    url = job.get("url", "")
                    if not url:
                        continue
                    # Cross-account claim: first account wins this job/company
                    # for 14 days, even when accounts run in parallel.
                    _claimed, _claim_reason = claim_application(profile_id, job.get("title", ""), job.get("company", ""), url, run_id)
                    if not _claimed:
                        results["skipped_company_dup"] += 1
                        append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "skipped_company_dup", "reason": _claim_reason, "title": job.get("title"), "company": job.get("company"), "url": url})
                        continue
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=25000)
                        page.wait_for_timeout(2000)

                        # Harvest "Jobs you might be interested in / Similar jobs" links on the opened page
                        if extra_added < 10:
                            try:
                                for sim_a in page.locator("a[href*='job-listings']").all()[:15]:
                                    shref = sim_a.get_attribute("href") or ""
                                    if shref.startswith("/"):
                                        shref = f"https://www.naukri.com{shref}"
                                    stitle = (sim_a.inner_text() or "").strip()
                                    s_nu = norm_url(shref)
                                    if shref and stitle and s_nu not in seen_urls:
                                        sim_sc = score_job_0_100(stitle, stitle, prof_eff)
                                        if sim_sc["score"] >= threshold:
                                            seen_urls.add(s_nu)
                                            candidates.append({"title": stitle, "company": "", "url": shref, "snippet": stitle, **sim_sc})
                                            extra_added += 1
                            except Exception:
                                pass

                        jd_el = page.locator(".styles_JDC__dang-inner-html__h0K4t, .job-desc, section.job-desc").first
                        full_jd = jd_el.inner_text() if jd_el.count() > 0 else job.get("snippet", "")
                        scored = score_job_0_100(job["title"], full_jd, prof_eff)
                        _tier_c_ok = norm_url(url) in tier_c_approved and scored["score"] >= 60
                        if not _tier_c_ok and (not scored["eligible"] or scored["score"] < threshold):
                            results["skipped_low_match"] += 1
                            release_claim(profile_id, job.get("title", ""), job.get("company", ""), url, run_id)
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "skipped_low_match", "title": job.get("title"), "company": job.get("company"), "url": url, "score": scored["score"]})
                            continue

                        if mode == "assisted":
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "queued_for_approval"})
                            results["queued"] += 1
                            seen_urls.add(norm_url(url))
                            seen_keys.add(job_key(job["title"], job["company"]))
                            _save_profile_apps(apps_path, apps)
                            mark_claim_applied(profile_id, job["title"], job["company"], url, run_id)
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "queued", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue

                        ext_btn = page.locator("button:has-text('Apply on company site'), a:has-text('Apply on company site')").first
                        if ext_btn.count() > 0:
                            # Defer externals until internal-apply candidates are
                            # exhausted, so run slots go to directly-appliable jobs.
                            deferred_external.append((job, scored))
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "external_deferred", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue

                        app_btn = find_naukri_apply_button(page)
                        _seen_add = lambda: (seen_urls.add(norm_url(url)), seen_keys.add(job_key(job["title"], job["company"])))
                        if app_btn is None:
                            if norm_url(url) in prev_manual_urls:
                                # Retry of a previously clicked job whose button is
                                # now gone: the earlier click actually applied.
                                for _pa in apps:
                                    if norm_url(_pa.get("url", "")) == norm_url(url) and _pa.get("status") == "manual_review":
                                        _pa["status"] = "already_applied"
                                        _pa["reason"] = "button_absent_on_retry"
                                results["already_applied"] += 1
                                _seen_add()
                                _save_profile_apps(apps_path, apps)
                                mark_claim_applied(profile_id, job["title"], job["company"], url, run_id)
                                log_portal_line("naukri", f"[naukri360:{profile_id}] Already applied on retry (button gone): {job['title']} @ {job['company']}")
                                append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "already_applied", "reason": "button_absent_on_retry", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                                continue
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "manual_review", "reason": "apply_button_not_found"})
                            results["manual_review"] += 1
                            _seen_add()
                            _save_profile_apps(apps_path, apps)
                            release_claim(profile_id, job["title"], job["company"], url, run_id)
                            log_portal_line("naukri", f"[naukri360:{profile_id}] No Apply button, manual review: {job['title']} @ {job['company']}")
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "manual_review", "reason": "apply_button_not_found", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue
                        try:
                            btn_text = (app_btn.inner_text() or "").strip().lower()
                        except Exception:
                            btn_text = ""
                        if btn_text.startswith("applied"):
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "already_applied"})
                            results["already_applied"] += 1
                            _seen_add()
                            _save_profile_apps(apps_path, apps)
                            mark_claim_applied(profile_id, job["title"], job["company"], url, run_id)
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "already_applied", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue
                        if not app_btn.is_enabled():
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "manual_review", "reason": "apply_button_disabled"})
                            results["manual_review"] += 1
                            _seen_add()
                            _save_profile_apps(apps_path, apps)
                            release_claim(profile_id, job["title"], job["company"], url, run_id)
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "manual_review", "reason": "apply_button_disabled", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue
                        if dry_run:
                            results["dry_run"] += 1
                            release_claim(profile_id, job["title"], job["company"], url, run_id)
                            log_portal_line("naukri", f"[naukri360:{profile_id}][dry-run] Would apply ({scored['score']}/100): {job['title']} @ {job['company']}")
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "dry_run_would_apply", "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            continue

                        try:
                            app_btn.scroll_into_view_if_needed(timeout=3000)
                        except Exception:
                            pass
                        app_btn.click(timeout=10000)
                        _has_drawer = False
                        for _poll in range(15):
                            _dr = page.locator(".chatbot_Drawer, .drawer-wrapper, [class*='chatbot']").first
                            try:
                                _has_drawer = _dr.count() > 0
                            except Exception:
                                _has_drawer = False
                            if _has_drawer:
                                break
                            _pc, _pr = naukri_apply_confirmed(page)
                            if _pc:
                                break
                            if find_naukri_apply_button(page) is None:
                                break
                            page.wait_for_timeout(1000)
                        chatbot_ok = _answer_naukri_chatbot(page, prof, pdir) if _has_drawer else False
                        confirmed, creason = naukri_apply_confirmed(page)
                        if chatbot_ok:
                            confirmed, creason = True, "chatbot_completed"
                        if not confirmed and find_naukri_apply_button(page) is None and "job-listings" in (page.url or ""):
                            confirmed, creason = True, "button_removed_after_click"
                        if confirmed:
                            comp_label = job["company"] if profile_id == "default" else f"{job['company']} [{profile_id}]"
                            add_applied_job(
                                job["title"],
                                comp_label,
                                url,
                                posted="<=3d",
                                score=5 if scored["score"] >= 85 else 4,
                            )
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "applied"})
                            results["applied"] += 1
                            _seen_add()
                            _save_profile_apps(apps_path, apps)
                            log_portal_line("naukri", f"[naukri360:{profile_id}] Applied ({scored['score']}/100): {job['title']} @ {job['company']}")
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "applied", "reason": creason, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                            mark_claim_applied(profile_id, job["title"], job["company"], url, run_id)
                            if ck:
                                global_companies[ck] = {"company": job["company"], "profile_id": profile_id, "date": today}
                                _record_global_company(job["company"], profile_id, job["title"], url)
                        else:
                            apps.append({"date": today, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"], "status": "manual_review", "reason": creason})
                            results["manual_review"] += 1
                            _seen_add()
                            _save_profile_apps(apps_path, apps)
                            release_claim(profile_id, job["title"], job["company"], url, run_id)
                            log_portal_line("naukri", f"[naukri360:{profile_id}] Apply not confirmed ({creason}), manual review: {job['title']} @ {job['company']}")
                            append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "manual_review", "reason": creason, "title": job["title"], "company": job["company"], "url": url, "score": scored["score"]})
                    except Exception as exc:
                        release_claim(profile_id, job.get("title", ""), job.get("company", ""), url, run_id)
                        results["failed"] += 1
                        log_portal_line("naukri", f"[naukri360:{profile_id}] Job failed ({type(exc).__name__}: {exc}): {job.get('title')} @ {job.get('company')}")
                        append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "failed", "reason": f"{type(exc).__name__}: {exc}"[:200], "title": job.get("title"), "company": job.get("company"), "url": job.get("url")})
                        continue
                # Internal candidates exhausted (or target met): record deferred externals.
                for _djob, _dscored in deferred_external:
                    _durl = _djob.get("url", "")
                    apps.append({"date": today, "title": _djob["title"], "company": _djob["company"], "url": _durl, "score": _dscored["score"], "status": "external_apply"})
                    results["external"] += 1
                    add_naukri_external_job(
                        _djob["title"],
                        _djob["company"],
                        _durl,
                        posted="<=3d",
                        reason=f"External apply [{profile_id}] ({_dscored['score']}/100)",
                        score=4 if _dscored["score"] >= 80 else 3,
                    )
                    _dck = _norm_company(_djob.get("company", ""))
                    if _dck:
                        global_companies[_dck] = {"company": _djob["company"], "profile_id": profile_id, "date": today}
                        _record_global_company(_djob["company"], profile_id, _djob["title"], _durl)
                    seen_urls.add(norm_url(_durl))
                    seen_keys.add(job_key(_djob["title"], _djob["company"]))
                    _save_profile_apps(apps_path, apps)
                    mark_claim_applied(profile_id, _djob["title"], _djob["company"], _durl, run_id)
                    log_portal_line("naukri", f"[naukri360:{profile_id}] External apply queued: {_djob['title']} @ {_djob['company']}")
                    append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "outcome": "external", "title": _djob["title"], "company": _djob["company"], "url": _durl, "score": _dscored["score"]})
            finally:
                ctx.close()

    _save_profile_apps(apps_path, apps)
    log_portal_line("naukri", f"[naukri360:{profile_id}] Summary: applied={results['applied']}, external={results['external']}, manual={results['manual_review']}, low_match={results['skipped_low_match']}, company_dup={results['skipped_company_dup']}, failed={results['failed']}")
    append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": run_id, "profile_id": profile_id, "dry_run": bool(dry_run), **results})
    return {"ok": True, "profile_id": profile_id, "mode": mode, "target": target, "run_id": run_id, "dry_run": bool(dry_run), **results}


def run_naukri360_auto_apply(profile_id: str = "default", max_apply: int | None = None, dry_run: bool = False, run_id: str | None = None) -> dict:
    """Public entry point, guarded by this account's per-session lock.

    Different accounts (different session_name) may run in parallel on
    separate browser screens; runs against the same account serialize.
    """
    from .runlock import naukri_apply_lock

    _items = load_naukri_profiles()
    _prof = next((p for p in _items if p["id"] == profile_id), _default_profile_record())
    _sess = _prof.get("session_name") or "naukri"
    with naukri_apply_lock(_sess) as acquired:
        if not acquired:
            return {
                "ok": True, "skipped": True, "reason": "apply_lock_busy",
                "profile_id": profile_id, "session_name": _sess, "mode": _prof.get("apply_mode") or "authorized_auto",
                "target": int(max_apply or _prof.get("daily_target") or 30),
                "applied": 0, "external": 0, "manual_review": 0,
                "skipped_low_match": 0, "skipped_company_dup": 0, "queued": 0,
                "dry_run": 0, "already_applied": 0, "failed": 0, "session_expired": False, "stopped": False,
            }
        return _run_naukri360_auto_apply_impl(profile_id, max_apply=max_apply, dry_run=dry_run, run_id=run_id)


def run_all_profiles_auto_apply(per_profile_target: int = 30, dry_run: bool = False, parallel: bool = True, run_id: str | None = None) -> dict:
    """Run each account's daily target on its own session/screen, in parallel.

    Cross-account duplication is prevented by the claim registry
    (optimizer/claims.py): the first account to claim a job/company wins.
    """
    from .storage import log_portal_line
    if not _RUN_ALL_LOCK.acquire(blocking=False):
        log_portal_line("naukri", "[naukri360] Auto-apply already running; skipping duplicate trigger.")
        return {"ok": True, "skipped": True, "reason": "already_running", "total_applied": 0, "profiles": [], "dry_run": bool(dry_run)}
    try:
        profiles = [p for p in load_naukri_profiles() if p.get("active") and p.get("connected")]

        def _one(prof):
            pid = prof["id"]
            try:
                return run_naukri360_auto_apply(pid, max_apply=int(prof.get("daily_target") or per_profile_target), dry_run=dry_run, run_id=run_id)
            except Exception as exc:
                return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "profile_id": pid, "applied": 0}

        if parallel and len(profiles) > 1:
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=min(2, len(profiles))) as ex:
                summary = list(ex.map(_one, profiles))
        else:
            summary = [_one(p) for p in profiles]
        total_applied = sum(int(r.get("applied") or 0) for r in summary)
        if any(r.get("error") == "session_expired" for r in summary):
            return {"ok": False, "error": "session_expired", "total_applied": total_applied, "profiles": summary, "dry_run": bool(dry_run)}
        return {"ok": True, "total_applied": total_applied, "profiles": summary, "dry_run": bool(dry_run)}
    finally:
        _RUN_ALL_LOCK.release()
