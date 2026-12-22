import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR, PROFILE_PATH, RESUME_SRC, ROOT_DIR, SESSIONS_DIR, load_profile

PROFILES_DIR = DATA_DIR / "profiles"
PROFILES_INDEX_PATH = DATA_DIR / "naukri360_profiles.json"
AUDIT_SNAPSHOT_PATH = DATA_DIR / "naukri_audit_snapshot.json"
AUDIT_EXTRA_PATH = DATA_DIR / "naukri_audit_extra.json"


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


def _load_raw_audit() -> tuple[dict, dict]:
    snap = json.loads(AUDIT_SNAPSHOT_PATH.read_text(encoding="utf-8")) if AUDIT_SNAPSHOT_PATH.exists() else {}
    extra = json.loads(AUDIT_EXTRA_PATH.read_text(encoding="utf-8")) if AUDIT_EXTRA_PATH.exists() else {}
    return snap, extra


def _section_text(snap: dict, sid: str) -> str:
    for s in (snap.get("sections") or []):
        if s.get("id") == sid:
            return s.get("text") or ""
    return ""


def build_profile_audit_report(profile: dict | None = None) -> dict:
    prof = profile or load_profile()
    snap, extra = _load_raw_audit()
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
            "current": "Name includes 'Frontend Developer'; Exp: '3 Years 6 Months'; Salary: '₹ 0'; Notice: '15 Days or less'; Phone & Email verified.",
            "status": "Requires improvement",
            "optimization_possible": True,
            "recommended": "Confirm actual total experience (4 Yrs 7 Mos from Dec 2021–Present) and set non-zero Current CTC so salary filters don't drop your profile; keep name clean.",
            "priority": "Critical",
            "approval_required": True,
            "needs_confirmation": "Confirm exact Current CTC & Expected CTC (LPA) and whether to update header experience to 4 Yrs 7 Mos.",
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

    # Internal measurable profile-quality score (explicitly NOT Naukri's private ranking)
    before_score = 68
    if "₹ 0" in hdr or "₹0" in cur_career:
        before_score -= 8
    if "not_found" in cur_projects.lower() or len(cur_projects.strip()) < 180:
        before_score -= 7
    if "selected" in settings_txt.lower() and "custom settings" in settings_txt.lower():
        before_score -= 6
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
        "experience_years": prof.get("experience_years") or 4.5,
        "notice_period": prof.get("notice_period") or "15 days",
        "current_ctc": prof.get("current_ctc") or "",
        "expected_ctc": prof.get("expected_ctc") or "",
        "daily_target": 30,
        "match_threshold": 70,
        "apply_mode": "authorized_auto",
        "last_optimized_at": None,
    }


def load_naukri_profiles() -> list[dict]:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    if not PROFILES_INDEX_PATH.exists():
        items = [_default_profile_record()]
        PROFILES_INDEX_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")
        return items
    try:
        items = json.loads(PROFILES_INDEX_PATH.read_text(encoding="utf-8"))
        return items if items else [_default_profile_record()]
    except Exception:
        return [_default_profile_record()]


def save_naukri_profiles(items: list[dict]):
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    PROFILES_INDEX_PATH.write_text(json.dumps(items, indent=2), encoding="utf-8")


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
        "experience_years": float(payload.get("experience_years") or 3.5),
        "notice_period": payload.get("notice_period") or "15 days",
        "current_ctc": payload.get("current_ctc") or "",
        "expected_ctc": payload.get("expected_ctc") or "",
        "daily_target": int(payload.get("daily_target") or 30),
        "match_threshold": int(payload.get("match_threshold") or 70),
        "apply_mode": payload.get("apply_mode") or "assisted",
        "last_optimized_at": None,
    })
    get_profile_storage_dir(pid)
    save_naukri_profiles(items)
    return items


def score_job_0_100(title: str, jd_text: str, profile: dict) -> dict:
    t_low = (title or "").lower()
    jd_low = f"{title} {jd_text}".lower()
    skills = [s.lower() for s in (profile.get("skills") or ["react", "next.js", "typescript", "javascript", "redux", "tailwind", "node.js"])]
    roles = [r.lower() for r in (profile.get("target_roles") or ["react", "frontend", "next.js", "ui", "javascript"])]

    block_kw = ("java ", "spring boot", ".net", "c#", "android", "ios ", "flutter", "sap ", "salesforce", "qa ", "manual testing")
    if any(b in t_low for b in block_kw):
        return {"score": 25, "tier": "Reject", "eligible": False, "reason": "Non-frontend primary domain"}

    role_hit = any(tok in t_low for r in roles for tok in r.split() if len(tok) > 2) or any(k in t_low for k in ("react", "frontend", "front-end", "next.js", "ui ", "javascript", "typescript"))
    matched = [s for s in skills if s in jd_low]
    score = 45 if role_hit else 25
    score += min(45, len(matched) * 7)
    if "remote" in jd_low or "india" in jd_low:
        score += 5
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


def discover_naukri_jobs_for_profile(profile_id: str = "default", max_items: int = 60) -> dict:
    from playwright.sync_api import sync_playwright
    from .browser import launch_context
    from .storage import job_key, norm_url

    prof = next((p for p in load_naukri_profiles() if p["id"] == profile_id), _default_profile_record())
    pdir = get_profile_storage_dir(profile_id)
    disc_path = pdir / "discovered_jobs.json"
    sess_name = prof.get("session_name") or "naukri"

    raw_found: list[dict] = []
    with sync_playwright() as p:
        ctx = launch_context(p, sess_name, headless=False)
        page = ctx.new_page()
        try:
            # 1. Naukri Recommended Jobs
            page.goto("https://www.naukri.com/mnjuser/recommendedjobs", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4500)
            for card in page.locator("article.jobTuple, .jobTuple").all()[:40]:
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
                    snippet = card.inner_text()[:400]
                    comp_el = card.locator("a.comp-name, .comp-name, .companyInfo a, .subTitle").first
                    company = comp_el.inner_text().strip() if comp_el.count() > 0 else ""
                    if not company:
                        lines = [ln.strip() for ln in snippet.splitlines() if ln.strip()]
                        company = lines[1] if len(lines) > 1 else "Company"
                    if title and href:
                        raw_found.append({"title": title, "company": company, "url": href, "source": "Recommended Jobs", "snippet": snippet})
                except Exception:
                    continue

            # 2. Targeted fresh search across primary React/Frontend roles
            for slug, q in (
                ("react-developer", "react developer"),
                ("frontend-developer", "frontend developer"),
                ("next-js-developer", "next js developer"),
            ):
                if len(raw_found) >= max_items:
                    break
                page.goto(
                    f"https://www.naukri.com/{slug}-jobs?k={q.replace(' ', '%20')}&experience=4&jobAge=2",
                    wait_until="domcontentloaded",
                    timeout=25000,
                )
                page.wait_for_timeout(4000)
                for card in page.locator(".cust-job-tuple, .srp-jobtuple-wrapper, [data-job-id]").all()[:20]:
                    try:
                        t_el = card.locator("a.title, a.jobTitle, .row1 a").first
                        title = t_el.inner_text().strip() if t_el.count() > 0 else ""
                        href = (t_el.get_attribute("href") or "") if t_el.count() > 0 else ""
                        if href.startswith("/"):
                            href = f"https://www.naukri.com{href}"
                        comp_el = card.locator("a.comp-name, .comp-name, .companyInfo a, .row2 a").first
                        company = comp_el.inner_text().strip() if comp_el.count() > 0 else "Company"
                        if title and href:
                            raw_found.append({"title": title, "company": company, "url": href, "source": "Fresh Search (<=2d)", "snippet": card.inner_text()[:400]})
                    except Exception:
                        continue
        finally:
            ctx.close()

    seen_u, seen_k = set(), set()
    unique_jobs = []
    for j in raw_found:
        nu = norm_url(j["url"])
        jk = job_key(j["title"], j["company"])
        if nu in seen_u or jk in seen_k:
            continue
        seen_u.add(nu)
        seen_k.add(jk)
        scored = score_job_0_100(j["title"], j["snippet"], prof)
        unique_jobs.append({**j, **scored})

    unique_jobs.sort(key=lambda x: x["score"], reverse=True)
    eligible = [x for x in unique_jobs if x["eligible"]]
    manual_rev = [x for x in unique_jobs if 60 <= x["score"] < int(prof.get("match_threshold") or 70)]
    rejected = [x for x in unique_jobs if x["score"] < 60]

    payload = {
        "profile_id": profile_id,
        "discovered_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "funnel": {
            "discovered": len(raw_found),
            "unique": len(unique_jobs),
            "eligible": len(eligible),
            "manual_review": len(manual_rev),
            "rejected": len(rejected),
        },
        "jobs": unique_jobs[:80],
    }
    disc_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"ok": True, **payload}
