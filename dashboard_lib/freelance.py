"""Freelance portfolio, lead analysis and remote job boards."""

from datetime import datetime
import json
from optimizer.naukri360 import score_job_0_100
from .constants import FREELANCE_LEADS_PATH, FREELANCE_PORTFOLIO_PATH, FREELANCE_REMOTE_PATH
from .profile import _get_env_or_profile, load_profile
from .storage import load_json_list


def load_freelance_portfolio() -> dict:
    if FREELANCE_PORTFOLIO_PATH.exists():
        try:
            return json.loads(FREELANCE_PORTFOLIO_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    prof = load_profile()
    pf = {
        "name": "Abhishek Anand",
        "tagline": "Frontend & Full-Stack Freelance Engineer — React.js, Next.js, TypeScript & Node.js",
        "bio": "I help startups and founders ship fast, responsive web apps, SaaS dashboards, and high-converting landing pages with clean code and strong Core Web Vitals.",
        "email": _get_env_or_profile("gmail_user", "GMAIL_USER") or "hello@abhishekanand.dev",
        "telegram": "",
        "github": prof.get("github_url") or "",
        "linkedin": prof.get("linkedin_url") or "",
        "offers": [
            {
                "title": "Startup Landing Page / Marketing Site",
                "timeline": "4–6 Days",
                "deliverables": "Next.js + Tailwind CSS, mobile-first UI, SEO meta, 95+ Lighthouse score, Vercel deploy.",
            },
            {
                "title": "SaaS / Admin Dashboard MVP",
                "timeline": "10–14 Days",
                "deliverables": "React / TypeScript UI, Auth, REST/GraphQL APIs, Node.js/Postgres, responsive tables & charts.",
            },
            {
                "title": "UI Performance & Bug Rescue",
                "timeline": "2–4 Days",
                "deliverables": "Fix slow renders, bundle size, Core Web Vitals (LCP/INP), mobile responsiveness & TypeScript errors.",
            },
        ],
        "projects": [
            {
                "name": "Job Command OS (Full-Stack Automation)",
                "stack": "React, TypeScript, Tailwind, Python, Playwright",
                "impact": "Built an end-to-end CRM, Gmail parser, and multi-portal automation dashboard with real-time analytics.",
            },
            {
                "name": "High-Speed SaaS Analytics Dashboard",
                "stack": "Next.js, React, Redux, REST APIs",
                "impact": "Reduced page load and LCP below 1.5s via code-splitting, memoization, and API caching.",
            },
            {
                "name": "Responsive E-Commerce Storefront",
                "stack": "React.js, TypeScript, Tailwind CSS, Node.js",
                "impact": "Shipped modular design system, cart/checkout flow, and mobile-first UX.",
            },
        ],
    }
    FREELANCE_PORTFOLIO_PATH.write_text(json.dumps(pf, indent=2), encoding="utf-8")
    return pf


def render_portfolio_html(pf: dict) -> str:
    import html
    esc = lambda v: html.escape(str(v or ""))
    offers_html = "".join(
        f'<div class="card"><h3>{esc(o.get("title"))}</h3><div class="meta">{esc(o.get("timeline"))}</div><p>{esc(o.get("deliverables"))}</p></div>'
        for o in (pf.get("offers") or [])
    )
    proj_html = "".join(
        f'<div class="card"><h3>{esc(p.get("name"))}</h3><div class="meta">{esc(p.get("stack"))}</div><p>{esc(p.get("impact"))}</p></div>'
        for p in (pf.get("projects") or [])
    )
    links = []
    if pf.get("email"):
        links.append(f'<a class="btn primary" href="mailto:{esc(pf["email"])}">Email Me</a>')
    if pf.get("telegram"):
        links.append(f'<a class="btn" href="https://t.me/{esc(pf["telegram"].lstrip("@"))}" target="_blank">Telegram</a>')
    if pf.get("github"):
        links.append(f'<a class="btn" href="{esc(pf["github"])}" target="_blank">GitHub</a>')
    if pf.get("linkedin"):
        links.append(f'<a class="btn" href="{esc(pf["linkedin"])}" target="_blank">LinkedIn</a>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{esc(pf.get("name"))} — Freelance Portfolio</title>
<style>
body{{margin:0;font-family:system-ui,-apple-system,sans-serif;background:#020617;color:#e2e8f0;line-height:1.6}}
.wrap{{max-width:960px;margin:0 auto;padding:48px 20px}}
h1{{font-size:2.1rem;margin:0 0 8px;color:#fff}} h2{{font-size:1.25rem;margin:36px 0 14px;color:#c7d2fe}}
h3{{font-size:1rem;margin:0 0 6px;color:#fff}} .sub{{color:#94a3b8;font-size:1rem;margin-bottom:16px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
.card{{background:#0f172a;border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:18px}}
.meta{{font-size:.78rem;color:#34d399;font-weight:600;margin-bottom:8px}}
.cta{{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}}
.btn{{padding:9px 16px;border-radius:10px;background:#1e293b;color:#e2e8f0;text-decoration:none;font-size:.85rem;font-weight:600;border:1px solid rgba(255,255,255,.1)}}
.btn.primary{{background:#4f46e5;color:#fff;border:none}}
</style></head><body><div class="wrap">
<h1>{esc(pf.get("name"))}</h1>
<div class="sub">{esc(pf.get("tagline"))}</div>
<p>{esc(pf.get("bio"))}</p>
<div class="cta">{"".join(links)}</div>
<h2>How I Can Help You Ship</h2><div class="grid">{offers_html}</div>
<h2>Selected Work</h2><div class="grid">{proj_html}</div>
</div></body></html>"""


def build_freelance_smart_plan() -> dict:
    """Rank freelance leads by lowest workload + reusable portfolio template + actionable contact."""
    leads = load_json_list(FREELANCE_LEADS_PATH)
    ranked = []
    for ld in leads:
        if ld.get("status") in ("Archived", "Won") or int(ld.get("fit_score") or 0) < 3:
            continue
        has_contact = bool(ld.get("contact_email") or ld.get("whatsapp_phone") or ld.get("apply_url") or ld.get("contact_handle"))
        if not has_contact:
            continue
        txt = f"{ld.get('project_title', '')} {ld.get('summary', '')} {' '.join(ld.get('tech_stack') or [])}".lower()
        reusable = "CarePulse Starter (React + Tailwind)"
        est_hours = "4-8h"
        if any(k in txt for k in ("dashboard", "analytics", "admin", "crm", "saas")):
            reusable = "CoolAnt RBAC Dashboard Template"
            est_hours = "4-6h"
        elif any(k in txt for k in ("landing", "portfolio", "website", "fix", "bug", "ui")):
            reusable = "Portfolio Component Kit (Quick Win)"
            est_hours = "2-4h"
        elif any(k in txt for k in ("ecommerce", "order", "inventory", "sku")):
            reusable = "Omniful SKU/Order Starter"
            est_hours = "6-10h"
        quick_win_score = int(ld.get("fit_score") or 3) * 20 + (15 if est_hours == "2-4h" else 10)
        ranked.append({
            "id": ld.get("id"),
            "title": ld.get("project_title") or "Freelance Opportunity",
            "client": ld.get("client_name") or ld.get("channel") or "Client",
            "quick_win_score": min(100, quick_win_score),
            "est_hours": est_hours,
            "reusable_template": reusable,
            "contact": ld.get("contact_email") or ld.get("whatsapp_phone") or ld.get("contact_handle") or ld.get("apply_url"),
            "apply_url": ld.get("apply_url") or "",
            "pitch": ld.get("telegram_dm") or ld.get("email_body") or "",
        })
    ranked.sort(key=lambda x: x["quick_win_score"], reverse=True)
    return {"ok": True, "top_picks": ranked[:5], "total_actionable": len(ranked)}


def analyze_freelance_lead(
    raw_text: str,
    channel_name: str = "Manual / Telegram",
    client_handle: str = "",
    use_ai: bool = True,
    extra_urls: list[str] | None = None,
    post_url: str = "",
) -> dict:
    import re
    import urllib.request

    pf = load_freelance_portfolio()
    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw_text or "")
    phone_m = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{9}|\+\d{1,3}[\s-]?\d{7,12}", raw_text or "")
    all_urls = [u.rstrip(".,;:!?") for u in re.findall(r"https?://[^\s<>\"'\)\]]+", raw_text or "")]
    clean_extra = [u.rstrip(".,;:!?") for u in (extra_urls or []) if u and u.startswith("http")]
    # Exclude Telegram channel invite/self-promo links from apply_url so only actual apply/form URLs remain
    real_apply_urls = [u for u in (clean_extra + all_urls) if "t.me/" not in u.lower() and "telegram.me/" not in u.lower()]
    apply_url = real_apply_urls[0] if real_apply_urls else ""
    contact_email = email_m.group(0) if email_m else ""
    whatsapp_phone = re.sub(r"[^\d+]", "", phone_m.group(0)) if phone_m else ""
    # Only extract @handle when NOT part of an email address and NOT the channel name itself
    raw_no_emails = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", " ", raw_text or "")
    handle_m = re.search(r"(?:^|\s)(@[A-Za-z][A-Za-z0-9_]{3,})", raw_no_emails)
    found_handle = (client_handle or (handle_m.group(1) if handle_m else "")).strip()
    if found_handle and (found_handle.lower().lstrip("@") == channel_name.lower().lstrip("@") or found_handle.lower() in ("@gmail", "@yahoo", "@outlook")):
        found_handle = ""

    low_all = (raw_text or "").lower()
    if apply_url and (any(k in low_all for k in ("apply", "link", "form", "career", "register", "click here")) or not (found_handle or contact_email or whatsapp_phone)):
        primary_action = "apply_link"
    elif contact_email:
        primary_action = "email"
    elif whatsapp_phone:
        primary_action = "whatsapp"
    elif found_handle:
        primary_action = "telegram_dm"
    else:
        primary_action = "apply_link" if apply_url else "manual"
    if any(k in low_all for k in ("freelance", "gig", "contract", "budget", "hourly", "project basis", "outsource")) or "freelance" in channel_name.lower() or "outsource" in channel_name.lower():
        opp_type = "Freelance"
    elif any(k in low_all for k in ("onsite", "on-site", "hybrid", "wfo", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "noida", "gurugram", "chennai")):
        opp_type = "Onsite / Hybrid"
    else:
        opp_type = "Remote Job"

    prompt = (
        "You are an expert Freelance Sales Strategist helping a React/Next.js/TypeScript/Node.js developer win their FIRST clients "
        "(Month 1 priority: getting clients & fast replies, flexible pricing). Analyze this freelance opportunity and return ONLY valid JSON with keys: "
        "client_name, contact_handle, project_title, tech_stack (array), budget_hint, fit_score (1-5 integer), "
        "red_flags (array of strings, empty if none), summary (1-2 sentences), "
        "telegram_dm (short 3-4 line high-converting DM offering a quick starter milestone/demo + flexible budget), "
        "email_subject, email_body, followup_dm (polite 24h bump), "
        "suggested_tasks (array of 3 concrete coding tasks to deliver this project)."
    )

    parsed = None
    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY") if use_ai else ""
    if groq_key:
        try:
            req_body = json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": f"{prompt}\n\nChannel: {channel_name}\nPost:\n{raw_text[:3000]}"}],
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
        low = (raw_text or "").lower()
        tech = [t for t in ("React", "Next.js", "TypeScript", "Node.js", "Tailwind", "JavaScript", "Full Stack") if t.lower() in low]
        fit = min(5, max(2, 2 + len(tech)))
        flags = []
        if "equity" in low or "unpaid" in low or "free" in low:
            flags.append("Unpaid / equity-only mention")
        lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip() and not ln.lower().startswith("published time:")]
        title_line = lines[0][:70] if lines else "Web Development Opportunity"
        parsed = {
            "client_name": found_handle or "Client",
            "contact_handle": found_handle,
            "project_title": title_line,
            "tech_stack": tech or ["React.js", "Next.js", "TypeScript"],
            "budget_hint": "Flexible / Discuss",
            "fit_score": fit,
            "red_flags": flags,
            "summary": (raw_text or "")[:200].replace("\n", " ").strip(),
            "telegram_dm": (
                f"Hi! Saw your post for {title_line}. I'm a React/Next.js & TypeScript developer (3.5+ yrs exp) and can start today. "
                f"I'm flexible on budget for my first milestone and happy to build a quick starter preview first. Can we connect for 5 mins?"
            ),
            "email_subject": f"Re: {title_line} — React / Next.js Developer (Ready to Start Today)",
            "email_body": (
                f"Hi,\n\nI saw your requirement for {title_line}. I specialize in React.js, Next.js, TypeScript, and Node.js.\n"
                f"I can start immediately and keep pricing flexible around a small first milestone so you can validate my work quickly.\n\n"
                f"Portfolio / GitHub: {pf.get('github') or pf.get('linkedin')}\nBest,\n{pf.get('name', 'Abhishek Anand')}"
            ),
            "followup_dm": f"Hi! Just bumping my message on {title_line} — happy to share a quick demo or start with a small milestone today.",
            "suggested_tasks": [
                f"Setup repo & project scaffold for {title_line}",
                "Build core responsive UI components & pages",
                "Integrate APIs, test edge cases & deploy staging link",
            ],
        }

    lead = {
        "id": f"fl_{int(datetime.now().timestamp() * 1000)}",
        "channel": channel_name,
        "opportunity_type": opp_type,
        "primary_action": primary_action,
        "stage": "New Lead",
        "client_name": parsed.get("client_name") or found_handle or contact_email or "Client",
        "contact_handle": parsed.get("contact_handle") or found_handle,
        "contact_email": contact_email,
        "whatsapp_phone": whatsapp_phone,
        "apply_url": apply_url,
        "telegram_post_url": post_url,
        "project_title": parsed.get("project_title") or "Freelance Project",
        "tech_stack": parsed.get("tech_stack") or [],
        "budget_hint": parsed.get("budget_hint") or "Flexible",
        "fit_score": int(parsed.get("fit_score") or 4),
        "red_flags": parsed.get("red_flags") or [],
        "summary": parsed.get("summary") or "",
        "telegram_dm": parsed.get("telegram_dm") or "",
        "email_subject": parsed.get("email_subject") or "",
        "email_body": parsed.get("email_body") or "",
        "followup_dm": parsed.get("followup_dm") or "",
        "suggested_tasks": parsed.get("suggested_tasks") or [],
        "raw_text": (raw_text or "")[:1500],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    leads = load_json_list(FREELANCE_LEADS_PATH)
    leads.insert(0, lead)
    FREELANCE_LEADS_PATH.write_text(json.dumps(leads[:200], indent=2), encoding="utf-8")
    return lead


def scan_remote_freelance_boards() -> dict:
    import urllib.request
    import xml.etree.ElementTree as ET

    role_kw = ("react", "next", "frontend", "front-end", "typescript", "javascript", "node", "full stack", "fullstack", "web developer", "ui engineer", "contract", "freelance")
    results: list[dict] = []
    errors: list[str] = []

    # 1. Remotive public API
    try:
        req = urllib.request.Request("https://remotive.com/api/remote-jobs?category=software-dev&limit=60", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for j in (data.get("jobs") or []):
            title = j.get("title") or ""
            tags = " ".join(j.get("tags") or [])
            if any(k in f"{title} {tags}".lower() for k in role_kw):
                results.append({
                    "id": f"rem_{j.get('id')}",
                    "source": "Remotive",
                    "company": j.get("company_name") or "Remote Startup",
                    "title": title,
                    "job_type": j.get("job_type") or "Contract / Remote",
                    "location": j.get("candidate_required_location") or "Worldwide",
                    "url": j.get("url") or "",
                    "posted_at": (j.get("publication_date") or "")[:10],
                })
    except Exception as exc:
        errors.append(f"Remotive: {exc}")

    # 2. RemoteOK public API
    try:
        req = urllib.request.Request("https://remoteok.com/api?tag=react", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        for j in rows[1:40]:
            if not isinstance(j, dict):
                continue
            title = j.get("position") or ""
            if any(k in f"{title} {' '.join(j.get('tags') or [])}".lower() for k in role_kw):
                results.append({
                    "id": f"rok_{j.get('id')}",
                    "source": "RemoteOK",
                    "company": j.get("company") or "Remote Co",
                    "title": title,
                    "job_type": "Remote / Contract",
                    "location": j.get("location") or "Remote",
                    "url": j.get("url") or "",
                    "posted_at": (j.get("date") or "")[:10],
                })
    except Exception as exc:
        errors.append(f"RemoteOK: {exc}")

    # 3. WeWorkRemotely RSS
    try:
        req = urllib.request.Request("https://weworkremotely.com/categories/remote-programming-jobs.rss", headers={"User-Agent": "JobCommand/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            root = ET.fromstring(resp.read().decode("utf-8", errors="replace"))
        for item in root.findall("./channel/item")[:40]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if any(k in title.lower() for k in role_kw):
                parts = [p.strip() for p in title.split(":", 1)]
                results.append({
                    "id": f"wwr_{abs(hash(link)) % 10000000}",
                    "source": "WeWorkRemotely",
                    "company": parts[0] if len(parts) > 1 else "Remote Co",
                    "title": parts[1] if len(parts) > 1 else title,
                    "job_type": "Remote / Contract",
                    "location": "Remote",
                    "url": link,
                    "posted_at": datetime.now().strftime("%Y-%m-%d"),
                })
    except Exception as exc:
        errors.append(f"WeWorkRemotely: {exc}")

    # Apply global >=60 React.js / Frontend domain filter across all Remote Board results
    prof_cfg = load_profile()
    filtered_results = []
    for item in results:
        sc = score_job_0_100(item.get("title", ""), f"{item.get('job_type', '')} {item.get('source', '')} react", prof_cfg) if any(k in (item.get("title") or "").lower() for k in ("react", "frontend", "front-end", "next")) else score_job_0_100(item.get("title", ""), item.get("job_type", ""), prof_cfg)
        if sc.get("score", 0) >= 60:
            item["fit_score_100"] = sc["score"]
            filtered_results.append(item)

    FREELANCE_REMOTE_PATH.write_text(json.dumps(filtered_results[:150], indent=2), encoding="utf-8")
    return {"ok": True, "matched_count": len(filtered_results), "jobs": filtered_results[:150], "errors": errors}

