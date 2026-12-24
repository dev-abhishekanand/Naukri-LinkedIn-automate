"""Job scoring, ghost-job detection, company prep, skill gaps and focus."""

from datetime import datetime
import json
from .constants import JOBPITCH_HISTORY_PATH
from .crm import _norm_company
from .profile import _get_env_or_profile, get_gemini_key, load_profile
from .storage import load_json_list


def generate_company_prep(company: str, role: str = "", round_name: str = "") -> dict:
    import urllib.request
    from urllib.parse import quote_plus

    prof = load_profile()
    skills = ", ".join((prof.get("skills") or ["React.js", "Next.js", "TypeScript", "Node.js"])[:8])
    comp = (company or "Target Company").strip()
    rl = (role or "Frontend / React Engineer").strip()
    rnd = (round_name or "Technical Interview").strip()

    prompt = (
        f"Create a concise interview preparation pack for a candidate ({skills}) interviewing at {comp} "
        f"for {rl} ({rnd}). Return ONLY valid JSON with keys: "
        "company_focus (2-sentence summary of likely engineering focus & interview style), "
        "tech_questions (array of 5 realistic technical/system-design questions), "
        "behavioral_questions (array of 3 STAR behavioral questions), "
        "questions_to_ask (array of 3 smart questions to ask the interviewer)."
    )

    parsed = None
    api_key = get_gemini_key()
    if api_key and api_key.startswith("AIza"):
        req_body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"response_mime_type": "application/json"},
        }).encode("utf-8")
        for model in ("gemini-2.0-flash", "gemini-flash-latest"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=25) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(res_data["candidates"][0]["content"]["parts"][0]["text"])
                break
            except Exception:
                continue

    if parsed is None:
        groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY")
        if groq_key:
            try:
                req_body = json.dumps({
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.3,
                }).encode("utf-8")
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=req_body,
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(data["choices"][0]["message"]["content"])
            except Exception:
                parsed = None

    if not isinstance(parsed, dict):
        parsed = {
            "company_focus": f"{comp} typically evaluates production React/TypeScript fundamentals, UI performance optimization, and clean API integration for {rl}.",
            "tech_questions": [
                f"How would you architect a high-traffic {rl} dashboard at {comp} with minimal re-renders?",
                "Explain React Fiber reconciliation, memoization trade-offs, and Core Web Vitals optimization.",
                "Design an infinite-scroll + debounced search feed with optimistic updates and error recovery.",
                "Compare Next.js SSR, SSG, ISR, and client-side data fetching for SEO vs interactivity.",
                "How do you structure TypeScript generics and discriminated unions for complex API state?",
            ],
            "behavioral_questions": [
                "Tell me about a production performance bottleneck you diagnosed and fixed end-to-end.",
                "Describe a disagreement with a backend/design teammate and how you resolved it.",
                "Tell me about a tight deadline where you had to balance code quality vs shipping speed.",
            ],
            "questions_to_ask": [
                f"What are the biggest frontend or scalability challenges the {comp} team is tackling this quarter?",
                "How does the team measure UI performance, testing coverage, and release quality?",
                "What does success look like in the first 90 days for this role?",
            ],
        }

    q_comp = quote_plus(comp)
    parsed["research_links"] = {
        "glassdoor": f"https://www.glassdoor.co.in/Search/results.htm?keyword={q_comp}",
        "ambitionbox": f"https://www.ambitionbox.com/search?query={q_comp}",
        "linkedin": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(comp + ' Frontend Engineer')}",
    }
    parsed["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return parsed


def calculate_indian_ctc(fixed_lpa: float, variable_lpa: float = 0.0, esops_lpa: float = 0.0, pf_pct: float = 12.0) -> dict:
    fixed = max(0.0, float(fixed_lpa or 0))
    var = max(0.0, float(variable_lpa or 0))
    esop = max(0.0, float(esops_lpa or 0))
    total_ctc = round(fixed + var + esop, 2)

    # Approximate Indian FY25-26 New Regime slabs (in Lakhs) after standard deduction 0.75L
    annual_pf = round(min(fixed * 0.5 * (pf_pct / 100.0), 0.216 * 2), 2)
    taxable = max(0.0, fixed - 0.75)
    tax = 0.0
    if taxable > 12.0:
        slabs = [(4.0, 0.0), (4.0, 0.05), (4.0, 0.10), (4.0, 0.15), (4.0, 0.20), (4.0, 0.25), (999.0, 0.30)]
        rem = taxable
        for width, rate in slabs:
            chunk = min(rem, width)
            tax += chunk * rate
            rem -= chunk
            if rem <= 0:
                break
        tax *= 1.04  # 4% cess
    annual_tax = round(tax, 2)
    net_annual = max(0.0, fixed - annual_pf - annual_tax)
    monthly_in_hand = int(round((net_annual * 100000) / 12.0))
    return {
        "fixed_lpa": round(fixed, 2),
        "variable_lpa": round(var, 2),
        "esops_lpa": round(esop, 2),
        "total_ctc_lpa": total_ctc,
        "annual_pf_lpa": annual_pf,
        "annual_tax_lpa": annual_tax,
        "monthly_in_hand_inr": monthly_in_hand,
    }


def score_ghost_job(title: str, company: str, posted: str = "", jd_text: str = "", company_rejects: dict[str, int] | None = None) -> dict:
    import re

    score = 0
    reasons: list[str] = []
    p_low = (posted or "").lower()
    t_low = (title or "").lower()
    jd_low = (jd_text or "").lower()

    if any(k in p_low for k in ("30+ day", "month ago", "months ago", "reposted")):
        score += 40
        reasons.append(f"Stale/reposted listing ({posted})")
    elif re.search(r"\b(?:1[5-9]|2\d|3\d)\s*days?\s*ago\b", p_low):
        score += 25
        reasons.append(f"Older listing ({posted})")

    spam_kw = ("urgent requirement", "walk-in", "walk in", "training + placement", "multiple openings", "immediate joiners only - bulk")
    if any(k in jd_low or k in t_low for k in spam_kw):
        score += 25
        reasons.append("Bulk/agency-style phrasing")

    if jd_text and len(jd_text.strip()) < 160:
        score += 15
        reasons.append("Very short/vague JD")
    elif jd_text:
        concrete_tech = ("react", "typescript", "javascript", "next.js", "node", "python", "java", "css", "html", "api", "git", "sql")
        if not any(tk in jd_low for tk in concrete_tech):
            score += 20
            reasons.append("No concrete tech stack listed")

    if company_rejects:
        ck = _norm_company(company)
        cnt = company_rejects.get(ck, 0)
        if cnt >= 2:
            score += 25
            reasons.append(f"Repeated ghost/reject history ({cnt}x)")

    score = min(100, score)
    risk = "High" if score >= 50 else ("Medium" if score >= 25 else "Low")
    return {"ghost_score": score, "ghost_risk": risk, "ghost_reasons": reasons}


def classify_company_type(company: str, text: str = "") -> str:
    combined = f"{company} {text}".lower()
    staffing_kw = (
        "consultancy", "consulting", "staffing", "recruitment", "talent solutions",
        "manpower", "placement", "hr services", "hiring for client", "tier-1", "mnc client",
        "tek", "randstad", "adecco", "teamlease", "quess", "kelly", "experis",
    )
    return "Consultancy / Staffing" if any(k in combined for k in staffing_kw) else "Direct / Product"


def annotate_manual_jobs(jobs: list[dict], company_rejects: dict[str, int] | None = None) -> list[dict]:
    out = []
    for j in jobs:
        g = score_ghost_job(j.get("title", ""), j.get("company", ""), j.get("posted", ""), j.get("reason", ""), company_rejects)
        ctype = classify_company_type(j.get("company", ""), f"{j.get('title', '')} {j.get('reason', '')}")
        out.append({**j, **g, "company_type": ctype})
    return out


def compute_skill_gaps() -> dict:
    counts: dict[str, int] = {}
    for hp in load_json_list(JOBPITCH_HISTORY_PATH):
        res = hp.get("result") or {}
        for kw in (res.get("missing_keywords") or []):
            k = str(kw).strip()
            if k:
                counts[k] = counts.get(k, 0) + 1
    ranked = sorted(({"skill": k, "count": v} for k, v in counts.items()), key=lambda x: x["count"], reverse=True)[:8]
    top_skill = ranked[0]["skill"] if ranked else "GraphQL / Micro-frontends"
    return {
        "top_missing": ranked,
        "suggested_project": {
            "title": f"Weekend Proof-of-Work: {top_skill} Production Mini-App",
            "summary": f"Build a focused Next.js + TypeScript demo showcasing {top_skill} with Playwright E2E tests and a Core Web Vitals benchmark in the README.",
        },
    }


def compute_rejection_insights(crm_jobs: list[dict]) -> dict:
    if not crm_jobs:
        return {"ghosted_count": 0, "rejected_count": 0, "best_portal": "-", "takeaway": "Apply and scan Gmail to unlock pattern insights."}
    rejected = [j for j in crm_jobs if j.get("stage") == "Rejected"]
    ghosted = [j for j in crm_jobs if j.get("stage") in ("Applied", "Cold Outreach") and j.get("days_since_activity", 0) >= 14]
    by_p: dict[str, dict[str, int]] = {}
    for j in crm_jobs:
        p = j.get("portal") or "Direct"
        st = by_p.setdefault(p, {"total": 0, "pos": 0})
        st["total"] += 1
        if j.get("stage") in ("Replied", "Assessment", "Interviewing", "Offer"):
            st["pos"] += 1
    best_p = max(by_p.items(), key=lambda kv: (kv[1]["pos"] / (kv[1]["total"] or 1), kv[1]["total"]))[0]
    takeaway = (
        f"{len(ghosted)} application(s) are 14+ days silent (likely ghosted) and {len(rejected)} rejected. "
        f"Highest traction channel: {best_p}."
    )
    return {"ghosted_count": len(ghosted), "rejected_count": len(rejected), "best_portal": best_p, "takeaway": takeaway}


def compute_daily_focus(interviews: list[dict], crm_jobs: list[dict], manual_jobs: list[dict]) -> list[dict]:
    moves: list[dict] = []
    for iv in interviews:
        if iv.get("status") in ("Upcoming", "Pending") and iv.get("category") in ("interview", "assessment"):
            moves.append({
                "type": iv["category"].upper(),
                "title": f"{iv.get('company')} — {iv.get('round') or iv.get('role') or 'Action Needed'}",
                "subtitle": iv.get("scheduled_at") or iv.get("summary", "")[:80],
                "page": "interviews",
            })
        if len(moves) >= 2:
            break
    for c in crm_jobs:
        if c.get("needs_followup"):
            moves.append({
                "type": "FOLLOW-UP",
                "title": f"Follow up: {c.get('company')} ({c.get('title')})",
                "subtitle": f"{c.get('days_since_activity')} days since last touch · {c.get('portal')}",
                "page": "pipeline",
            })
        if len(moves) >= 4:
            break
    for m in manual_jobs:
        if m.get("ghost_risk", "Low") != "High":
            moves.append({
                "type": "HIGH-FIT APPLY",
                "title": f"{m.get('company')} — {m.get('title')}",
                "subtitle": f"{m.get('score', 4)}/5 ★ • {m.get('posted', 'Recent')}",
                "page": "naukri",
            })
        if len(moves) >= 5:
            break
    return moves[:5]

