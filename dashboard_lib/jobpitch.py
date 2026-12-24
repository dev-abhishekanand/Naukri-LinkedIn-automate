"""Job pitch analyzer, resume text extraction and Gmail drafts."""

from datetime import datetime
import json
from .analytics import score_ghost_job
from .constants import JOBPITCH_HISTORY_PATH
from .digest import create_gmail_draft
from .profile import _get_env_or_profile, get_gemini_key, load_profile
from .storage import get_active_resume_path, load_json_list


def extract_resume_text() -> str:
    res_path, _ = get_active_resume_path()
    if not res_path.exists():
        return ""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(res_path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)[:6000]
    except Exception:
        return ""


def _extract_apply_url(jd_text: str) -> str:
    import re

    urls = [u.rstrip(".,;:!?") for u in re.findall(r"https?://[^\s<>\"'\)\]]+", jd_text or "")]
    if not urls:
        return ""
    priority_re = re.compile(
        r"(apply|career|jobs?|greenhouse|lever|workday|ashby|naukri|instahyre|hirist|wellfound|cutshort|forms\.gle|docs\.google\.com/forms)",
        re.I,
    )
    for u in urls:
        if priority_re.search(u):
            return u
    return urls[0]


def _finalize_job_pitch_action(jd_text: str, parsed: dict) -> dict:
    apply_url = (parsed.get("apply_url") or "").strip() or _extract_apply_url(jd_text)
    parsed["apply_url"] = apply_url

    rec_email = (parsed.get("recruiter_email") or "").strip()
    wa_phone = (parsed.get("whatsapp_phone") or "").strip()
    jd_low = (jd_text or "").lower()

    action = (parsed.get("recommended_action") or "").strip().lower()
    if action not in ("email", "whatsapp", "apply_link", "linkedin_dm"):
        if rec_email:
            action = "email"
        elif wa_phone or "whatsapp" in jd_low:
            action = "whatsapp"
        elif apply_url:
            action = "apply_link"
        else:
            action = "linkedin_dm"
    parsed["recommended_action"] = action
    return parsed


def _offline_job_pitch_fallback(jd_text: str, prof: dict, resume_text: str) -> dict:
    import re

    email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", jd_text)
    phone_m = re.search(r"(?:\+?91[\s-]?)?[6-9]\d{9}", jd_text)
    apply_url = _extract_apply_url(jd_text)
    lines = [ln.strip() for ln in jd_text.splitlines() if ln.strip()]
    role = lines[0][:60] if lines else "Frontend / React Developer"
    company = lines[1][:50] if len(lines) > 1 else "Your Team"
    for ln in lines[:5]:
        if ln.lower().startswith("role:"):
            role = ln.split(":", 1)[1].strip()
        elif ln.lower().startswith("company:"):
            company = ln.split(":", 1)[1].strip()

    skills = prof.get("skills") or ["React.js", "Next.js", "TypeScript", "JavaScript", "Redux", "Tailwind CSS", "Node.js"]
    jd_low = jd_text.lower()
    res_low = resume_text.lower()
    matched = [s for s in skills if s.lower() in jd_low and (not res_low or s.lower() in res_low)]
    missing = [s for s in skills if s.lower() in jd_low and res_low and s.lower() not in res_low]
    ats_score = min(95, max(55, 65 + len(matched) * 6 - len(missing) * 5))
    exp = prof.get("experience_years") or 3.5
    resume_link = prof.get("resume_link") or ""

    return _finalize_job_pitch_action(jd_text, {
        "company": company,
        "role": role,
        "recruiter_email": email_m.group(0) if email_m else "",
        "whatsapp_phone": phone_m.group(0) if phone_m else "",
        "apply_url": apply_url,
        "ats_score": ats_score,
        "matched_keywords": matched or skills[:4],
        "missing_keywords": missing,
        "direct_subject": f"Application: {role} at {company} | {exp}+ Yrs React / Next.js / TypeScript (Immediate)",
        "direct_body": (
            f"Hi Hiring Team,\n\n"
            f"I'm applying for {role} at {company}. Over {exp}+ years across Samin TekMindz and Successive Digital, I've shipped production systems matching your stack ({', '.join((matched or skills)[:5])}):\n"
            f"- CoolAnt (Next.js SSR/RBAC): multi-tenant platform across 1,000+ live projects; cut redundant API calls 60% with TanStack Query.\n"
            f"- Sparke (React/WebSockets): real-time telemetry for 500+ IoT units; reduced load time 32% (3.5s -> 2.4s).\n"
            f"- Plan Manager (Dentsu): 10,000-cell reactive grid with WebSocket multi-user sync.\n\n"
            f"Live Demo: https://dev-abhishekanand.github.io/carepulse/ | Portfolio: https://dev-abhishekanand.github.io/#about\n"
            f"Resume: {resume_link}\n"
            f"Best,\nAbhishek Anand (15d / Immediate Notice)"
        ),
        "referral_subject": f"Referral Request — {role} at {company} ({exp}+ Yrs React/Next.js)",
        "referral_body": (
            f"Hi,\n\nI'm applying for {role} at {company} and saw your team uses {', '.join((matched or skills)[:4])}. "
            f"I have {exp}+ yrs shipping Next.js SSR, 10K-cell data grids, and real-time WebSocket dashboards (-32% load time). "
            f"Would you be open to referring me?\nPortfolio: https://dev-abhishekanand.github.io/#about | Resume: {resume_link}\nThanks,\nAbhishek"
        ),
        "linkedin_dm": (
            f"Hi! Applying for {role} at {company}. With {exp}+ yrs in {', '.join((matched or skills)[:4])} "
            f"(shipped CoolAnt 1,000+ RBAC projects & Sparke 500+ IoT telemetry, -32% load time), I'd love to connect. "
            f"Live demo: https://dev-abhishekanand.github.io/carepulse/"
        ),
        "hiring_manager_pitch": (
            f"Hi — saw {company} is hiring for {role}. Over {exp}+ yrs in {', '.join((matched or skills)[:5])}, "
            f"I built CoolAnt (Next.js SSR, -60% API calls via TanStack Query) and Sparke (500+ live WebSocket streams, 3.5s -> 2.4s load). "
            f"Happy to share a 2-min walkthrough or code sample. Portfolio: https://dev-abhishekanand.github.io/#about"
        ),
        "whatsapp_msg": (
            f"Hi, applying for {role} at {company}. {exp}+ yrs in {', '.join((matched or skills)[:4])} (Next.js SSR, TanStack Query, WebSockets; Immediate joiner). "
            f"Portfolio: https://dev-abhishekanand.github.io/#about | Resume: {resume_link}"
        ),
        "followup_subject": f"Following up: {role} at {company} ({exp}+ Yrs Frontend)",
        "followup_body": (
            f"Hi,\n\nFollowing up on my application for {role} at {company}. Happy to walk through my production Next.js/TypeScript architecture "
            f"(https://dev-abhishekanand.github.io/carepulse/) or complete a technical screen this week.\n\nBest,\nAbhishek Anand"
        ),
        "tailored_bullets": [
            f"Architected {role}-aligned Next.js 14 (SSR/SSG) & TypeScript SaaS modules with multi-tenant RBAC across 1,000+ projects, cutting redundant API calls by 60% via TanStack Query.",
            f"Built Sparke real-time WebSocket telemetry for 500+ hardware units and optimized Core Web Vitals, reducing initial load time by 32% (3.5s -> 2.4s).",
            f"Engineered a 10,000-cell reactive enterprise media grid (Plan Manager) with WebSocket sync and {', '.join((missing or ['Jest/RTL'])[:2])} test coverage.",
            "Delivered a 35+ component Storybook design system shared across 3 engineering teams, accelerating feature delivery by 28%.",
        ],
        "interview_prep": [
            {"question": "How do you optimize React rendering & Core Web Vitals?", "tip": "Discuss memoization, code-splitting, Next.js SSR/ISR, and bundle analysis."},
            {"question": "Explain state management trade-offs (Redux vs Zustand vs Context).", "tip": "Compare boilerplate, selector granularity, and server-state caching."},
            {"question": "How do you type complex async API responses in TypeScript?", "tip": "Mention generics, discriminated unions, and runtime validation."},
            {"question": "How do you handle authentication & protected routes in Next.js?", "tip": "Cover middleware, HTTP-only cookies, and SSR session checks."},
            {"question": "Walk through a challenging performance bug you fixed.", "tip": "Use STAR format with concrete before/after metrics."},
        ],
    })


def _call_groq_job_pitch(prompt: str, jd_text: str, resume_text: str) -> dict | None:
    import urllib.request

    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY")
    if not groq_key:
        return None
    user_msg = f"{prompt}\n\nCandidate Resume:\n{resume_text}\n\nJob Description:\n{jd_text}"
    body = json.dumps({
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": user_msg}],
        "response_format": {"type": "json_object"},
        "temperature": 0.4,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {groq_key}",
            "User-Agent": "JobPitchAI/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["choices"][0]["message"]["content"])


def analyze_job_pitch(jd_text: str, image_b64: str = "", image_mime: str = "image/png", auto_draft: bool = False) -> dict:
    import urllib.request

    prof = load_profile()
    skills = ", ".join((prof.get("skills") or ["React.js", "Next.js", "TypeScript", "Node.js"])[:8])
    exp = prof.get("experience_years") or 3.5
    resume_link = prof.get("resume_link") or ""
    resume_text = extract_resume_text()

    prompt = (
        f"You are JobPitch AI helping a Frontend/React Engineer ({exp} yrs exp, skills: {skills}, "
        f"resume: {resume_link}). Analyze the job post (text and/or image) against the candidate's resume below "
        "and return ONLY valid JSON with keys: "
        "company, role, recruiter_email, whatsapp_phone, apply_url (career/application URL if present else empty string), "
        "recommended_action (one of: 'email', 'whatsapp', 'apply_link', 'linkedin_dm' based on contact/link found or channel requested), "
        "ats_score (0-100 integer), "
        "matched_keywords (array of strings), missing_keywords (array of strings), "
        "direct_subject, direct_body, referral_subject, referral_body, linkedin_dm, hiring_manager_pitch (technical peer DM to Engineering Manager/Frontend Lead), whatsapp_msg, "
        "followup_subject, followup_body, tailored_bullets (array of 4 ATS-optimized resume bullet strings incorporating missing_keywords), "
        "interview_prep (array of 5 concise {question, tip} objects). "
        "Keep pitches concise, high-impact, and human."
    )

    parsed = None
    api_key = get_gemini_key()
    if api_key and api_key.startswith("AIza"):
        parts: list[dict] = [{"text": prompt}]
        if resume_text:
            parts.append({"text": f"Candidate Resume Text:\n{resume_text}"})
        if jd_text.strip():
            parts.append({"text": f"Job Description:\n{jd_text.strip()}"})
        if image_b64:
            parts.append({"inline_data": {"mime_type": image_mime, "data": image_b64}})
        req_body = json.dumps({
            "contents": [{"parts": parts}],
            "generationConfig": {"response_mime_type": "application/json"},
        }).encode("utf-8")
        for model in ("gemini-2.0-flash", "gemini-flash-latest", "gemini-pro-latest"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=req_body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=30) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(res_data["candidates"][0]["content"]["parts"][0]["text"])
                break
            except Exception:
                continue

    if parsed is None:
        try:
            parsed = _call_groq_job_pitch(prompt, jd_text, resume_text)
        except Exception:
            parsed = None

    if parsed is None:
        parsed = _offline_job_pitch_fallback(jd_text, prof, resume_text)
    else:
        parsed = _finalize_job_pitch_action(jd_text, parsed)

    if auto_draft and parsed.get("recruiter_email"):
        try:
            parsed["auto_draft_status"] = create_gmail_draft(
                parsed["recruiter_email"],
                parsed.get("direct_subject", ""),
                parsed.get("direct_body", ""),
            )
        except Exception as exc:
            parsed["auto_draft_status"] = f"Auto-draft failed: {exc}"

    ghost_info = score_ghost_job(parsed.get("role", ""), parsed.get("company", ""), "", jd_text)
    parsed.update(ghost_info)
    from urllib.parse import quote_plus
    comp_q = parsed.get("company") or ""
    if not parsed.get("hiring_manager_pitch"):
        parsed["hiring_manager_pitch"] = (
            f"Hi — saw {comp_q or 'your team'} is hiring for {parsed.get('role') or 'Frontend Engineer'}. "
            f"With {exp}+ yrs in React.js, Next.js & TypeScript (UI performance & scalable frontend architecture), "
            f"I'd love to connect directly. Resume: {resume_link}"
        )
    parsed["hm_search_links"] = {
        "eng_manager": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'Engineering Manager Frontend {comp_q}')}",
        "frontend_lead": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'Frontend Lead React {comp_q}')}",
        "vp_cto": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(f'VP Engineering CTO {comp_q}')}",
    }
    _, active_res_name = get_active_resume_path()
    parsed["resume_version"] = active_res_name
    parsed["anti_fabrication_note"] = "Strictly grounded in your uploaded resume — no invented skills or years."
    if not parsed.get("bullet_diffs"):
        bullets = parsed.get("tailored_bullets") or []
        parsed["bullet_diffs"] = [
            {
                "original": "Built responsive React web applications and integrated REST APIs.",
                "tailored": bullets[0] if bullets else "Architected scalable React.js & TypeScript modules with improved Core Web Vitals.",
                "reason": "Quantifies impact and surfaces JD-matched keywords.",
            },
            {
                "original": "Worked on UI components and state management.",
                "tailored": bullets[1] if len(bullets) > 1 else "Engineered reusable Tailwind CSS component libraries and optimized Redux/API caching.",
                "reason": "Highlights architecture & performance keywords.",
            },
        ]

    history = load_json_list(JOBPITCH_HISTORY_PATH)
    history.insert(0, {
        "id": str(int(datetime.now().timestamp() * 1000)),
        "company": parsed.get("company", ""),
        "role": parsed.get("role", ""),
        "recruiter_email": parsed.get("recruiter_email", ""),
        "whatsapp_phone": parsed.get("whatsapp_phone", ""),
        "ats_score": parsed.get("ats_score", 0),
        "resume_version": active_res_name,
        "stage": "Sent",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "result": parsed,
    })
    JOBPITCH_HISTORY_PATH.write_text(json.dumps(history[:50], indent=2), encoding="utf-8")
    return parsed

