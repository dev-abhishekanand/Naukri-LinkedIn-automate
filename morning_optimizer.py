import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import yaml
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent
SESSIONS_DIR = ROOT_DIR / "sessions"
SCREENSHOTS_DIR = ROOT_DIR / "screenshots"
RESUME_SRC = ROOT_DIR / "Abhishek_Anand_Resume.pdf"
PROFILE_PATH = ROOT_DIR / "profile.yaml"
MANUAL_JOBS_PATH = ROOT_DIR / "manual_apply_jobs.json"
APPLIED_JOBS_PATH = ROOT_DIR / "applied_jobs.json"
INBOX_PATH = ROOT_DIR / "naukri_inbox.json"
DAILY_TRACKER_PATH = ROOT_DIR / "daily_tracker.json"

LI_MANUAL_PATH = ROOT_DIR / "linkedin_manual_jobs.json"
LI_APPLIED_PATH = ROOT_DIR / "linkedin_applied_jobs.json"
LI_TRACKER_PATH = ROOT_DIR / "linkedin_daily_tracker.json"

INSTAHYRE_MANUAL_PATH = ROOT_DIR / "instahyre_manual_jobs.json"
INSTAHYRE_APPLIED_PATH = ROOT_DIR / "instahyre_applied_jobs.json"
INSTAHYRE_TRACKER_PATH = ROOT_DIR / "instahyre_daily_tracker.json"

HIRIST_MANUAL_PATH = ROOT_DIR / "hirist_manual_jobs.json"
HIRIST_APPLIED_PATH = ROOT_DIR / "hirist_applied_jobs.json"
HIRIST_TRACKER_PATH = ROOT_DIR / "hirist_daily_tracker.json"

LEARNED_ANSWERS_PATH = ROOT_DIR / "learned_answers.json"
PENDING_QUESTIONS_PATH = ROOT_DIR / "pending_questions.json"
SEEN_JOBS_PATH = ROOT_DIR / "seen_jobs.json"

DOMAIN_ALLOWLIST = (
    "react", "reactjs", "react.js", "next", "nextjs", "next.js",
    "frontend", "front-end", "front end", "ui developer", "ui engineer", "user interface",
    "javascript", "js developer", "typescript", "ts developer",
    "mern", "mean", "node", "nodejs", "node.js", "express",
    "full stack", "full-stack", "fullstack",
    "web developer", "web engineer", "software engineer", "software developer",
    "sde", "product engineer", "application developer",
    "tailwind", "redux", "graphql", "micro frontend", "micro-frontend",
)

DOMAIN_BLOCKLIST = (
    "java ", "spring", ".net", "dotnet", "c#", "python", "golang", "php", "ruby",
    "android", "ios ", "flutter", "qa ", "testing", "sdet", "devops",
    "sap ", "aem ", "drupal", "wordpress", "shopify", "salesforce",
    "data engineer", "ml ", "ai/ml", "principal", "staff", "architect", "manager", "director",
)


def _is_domain_match(title: str) -> bool:
    t = f" {title.lower()} "
    if any(b in t for b in DOMAIN_BLOCKLIST):
        return False
    return any(a in t for a in DOMAIN_ALLOWLIST)


def _is_exp_allowed(text: str, max_exp: int = 6) -> bool:
    for line in text.splitlines():
        t = line.lower().strip()
        if not t or any(bad in t for bad in ("founded", "established", "in business", "years old", "legacy", "industry")):
            continue
        if not any(kw in t for kw in ("experience", "exp", "yrs", "years", "minimum", "required")):
            continue
        for m in re.finditer(r"(\d+)\s*(?:-|to|\+)?\s*(?:\d+)?\s*(?:yrs?|years?)", t):
            if int(m.group(1)) > max_exp:
                return False
    return True


def _load_seen_history(extra_paths: list[Path]) -> tuple[set[str], set[tuple[str, str]]]:
    seen_urls: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    paths = [SEEN_JOBS_PATH, *extra_paths]
    for p in paths:
        if not p.exists():
            continue
        try:
            items = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(items, dict):
                for u in items.get("urls", []):
                    seen_urls.add(u)
                for k in items.get("keys", []):
                    if isinstance(k, list) and len(k) == 2:
                        seen_keys.add((k[0], k[1]))
            elif isinstance(items, list):
                for j in items:
                    if j.get("url"):
                        seen_urls.add(_norm_url(j["url"]))
                    if j.get("title") or j.get("company"):
                        seen_keys.add(_job_key(j.get("title", ""), j.get("company", "")))
        except Exception:
            pass
    return seen_urls, seen_keys


def _mark_seen(url: str, title: str, company: str):
    data = {"urls": [], "keys": []}
    if SEEN_JOBS_PATH.exists():
        try:
            data = json.loads(SEEN_JOBS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"urls": [], "keys": []}
    cu = _norm_url(url)
    ck = list(_job_key(title, company))
    if cu and cu not in data["urls"]:
        data["urls"].append(cu)
    if ck not in data["keys"]:
        data["keys"].append(ck)
    data["urls"] = data["urls"][-1500:]
    data["keys"] = data["keys"][-1500:]
    SEEN_JOBS_PATH.write_text(json.dumps(data), encoding="utf-8")


def _load_learned_answers() -> dict:
    if not LEARNED_ANSWERS_PATH.exists():
        return {}
    try:
        return json.loads(LEARNED_ANSWERS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _add_pending_question(question: str):
    q = question.strip()
    if not q:
        return
    items = []
    if PENDING_QUESTIONS_PATH.exists():
        try:
            items = json.loads(PENDING_QUESTIONS_PATH.read_text(encoding="utf-8"))
        except Exception:
            items = []
    if not any(i.lower() == q.lower() for i in items):
        items.append(q)
        PENDING_QUESTIONS_PATH.write_text(json.dumps(items[:50], indent=2), encoding="utf-8")


def _answer_linkedin_modal(page, profile: dict):
    learned = _load_learned_answers()
    exp = str(profile.get("experience_years") or "3")
    notice = str(profile.get("notice_period") or "15")
    curr_ctc = str(profile.get("current_ctc") or "10")
    exp_ctc = str(profile.get("expected_ctc") or "16")

    # Fill visible text/number inputs inside the Easy Apply dialog
    inputs = page.locator("dialog input:visible:not([type='file']):not([type='radio']):not([type='checkbox'])").all()
    for inp in inputs:
        try:
            if (inp.input_value() or "").strip():
                continue
            inp_id = inp.get_attribute("id") or ""
            lbl = page.locator(f"label[for='{inp_id}']").first
            q_text = (lbl.inner_text().strip() if lbl.count() > 0 else inp.get_attribute("aria-label") or "").strip()
            q_low = q_text.lower()

            ans = None
            for k, v in learned.items():
                if k.lower() in q_low or q_low in k.lower():
                    ans = str(v)
                    break
            if ans is None:
                if "notice" in q_low:
                    ans = notice
                elif "expected" in q_low or "ectc" in q_low:
                    ans = exp_ctc
                elif "current" in q_low or "ctc" in q_low or "salary" in q_low:
                    ans = curr_ctc
                elif "year" in q_low or "experience" in q_low:
                    ans = exp
                elif q_text:
                    _add_pending_question(q_text)
                    ans = exp
            if ans:
                inp.fill(ans)
        except Exception:
            pass

    # Select first valid option in unanswered <select> dropdowns
    selects = page.locator("dialog select:visible").all()
    for sel in selects:
        try:
            val = sel.input_value()
            if not val or val.lower().startswith("select"):
                opts = sel.locator("option").all()
                if len(opts) > 1:
                    sel.select_option(index=1)
        except Exception:
            pass

    # Click 'Yes' radio buttons if none selected in a fieldset
    fieldsets = page.locator("dialog fieldset:visible").all()
    for fs in fieldsets:
        try:
            if fs.locator("input[type='radio']:checked").count() == 0:
                yes_lbl = fs.locator("label:has-text('Yes')").first
                if yes_lbl.count() > 0:
                    yes_lbl.click()
                elif fs.locator("label").count() > 0:
                    fs.locator("label").first.click()
        except Exception:
            pass


def _bump_daily_tracker(field: str, inc: int = 1, tracker_path: Path = DAILY_TRACKER_PATH):
    today = datetime.now().strftime("%Y-%m-%d")
    data = {}
    if tracker_path.exists():
        try:
            data = json.loads(tracker_path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    entry = data.get(today, {"auto_applied": 0, "manual_applied": 0, "manual_queued": 0, "profile_refreshed": 0})
    entry[field] = entry.get(field, 0) + inc
    data[today] = entry
    tracker_path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _add_applied_job(
    title: str,
    company: str,
    url: str,
    posted: str,
    score: int = 5,
    applied_path: Path = APPLIED_JOBS_PATH,
    tracker_path: Path = DAILY_TRACKER_PATH,
):
    items = []
    if applied_path.exists():
        try:
            items = json.loads(applied_path.read_text(encoding="utf-8"))
        except Exception:
            items = []
    items.insert(0, {
        "title": title,
        "company": company,
        "url": url,
        "posted": posted or "<=2d",
        "score": score,
        "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "date": datetime.now().strftime("%Y-%m-%d"),
    })
    applied_path.write_text(json.dumps(items[:200], indent=2), encoding="utf-8")
    _bump_daily_tracker("auto_applied", 1, tracker_path)


def _score_job(title: str, snippet: str, profile: dict) -> int:
    text = f"{title} {snippet}".lower()
    roles = [r.lower() for r in (profile.get("target_roles") or [])]
    skills = [s.lower() for s in (profile.get("skills") or [])]

    role_hit = any(r in title.lower() or any(w in title.lower() for w in r.split() if len(w) > 3) for r in roles)
    matched_skills = sum(1 for s in skills if s in text)
    skill_score = min(2, round((matched_skills / max(1, min(len(skills), 5))) * 2))
    score = (3 if role_hit else 1) + skill_score
    return max(1, min(5, score))


def _answer_naukri_questionnaire(job_page, profile: dict):
    drawer = job_page.locator(".chatbot_Drawer, .botItem, div[class*='chatbot']").first
    if drawer.count() == 0:
        return
    exp = str(profile.get("experience_years") or "3")
    notice = str(profile.get("notice_period") or "15 days")
    curr_ctc = str(profile.get("current_ctc") or "10")
    exp_ctc = str(profile.get("expected_ctc") or "16")

    for _ in range(5):
        inp = job_page.locator(".chatbot_Drawer input:visible, .chatbot_Drawer textarea:visible").first
        if inp.count() == 0:
            break
        q_text = job_page.locator(".chatbot_Drawer").inner_text().lower()
        val = exp
        if "notice" in q_text:
            val = notice
        elif "expected" in q_text or "ectc" in q_text:
            val = exp_ctc
        elif "current" in q_text or "ctc" in q_text or "salary" in q_text:
            val = curr_ctc
        inp.fill(val)
        job_page.wait_for_timeout(400)
        save_btn = job_page.locator(".chatbot_Drawer button:has-text('Save'), .chatbot_Drawer .sendMsg").first
        if save_btn.count() > 0:
            save_btn.click()
            job_page.wait_for_timeout(1000)
        else:
            inp.press("Enter")
            job_page.wait_for_timeout(1000)


def _norm_url(url: str) -> str:
    return url.split("?")[0].rstrip("/").lower()


def _job_key(title: str, company: str) -> tuple[str, str]:
    return (company.strip().lower(), title.strip().lower())


def _add_manual_job(
    title: str,
    company: str,
    url: str,
    posted: str,
    reason: str,
    score: int = 3,
    manual_path: Path = MANUAL_JOBS_PATH,
    tracker_path: Path = DAILY_TRACKER_PATH,
):
    items = []
    if manual_path.exists():
        try:
            items = json.loads(manual_path.read_text(encoding="utf-8"))
        except Exception:
            items = []

    clean_url = _norm_url(url)
    key = _job_key(title, company)
    for existing in items:
        if _norm_url(existing.get("url", "")) == clean_url or _job_key(existing.get("title", ""), existing.get("company", "")) == key:
            return

    items.insert(0, {
        "title": title,
        "company": company,
        "url": url,
        "posted": posted or "<=2d",
        "score": score,
        "reason": reason,
        "added_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    manual_path.write_text(json.dumps(items[:100], indent=2), encoding="utf-8")
    _bump_daily_tracker("manual_queued", 1, tracker_path)


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def build_optimized_headline(profile: dict, max_len: int = 220) -> str:
    if profile.get("headline"):
        return str(profile["headline"])[:max_len]
    roles = profile.get("target_roles") or ["React.js Developer", "Frontend Engineer", "Next.js Developer"]
    skills = profile.get("skills") or [
        "React.js", "Next.js", "TypeScript", "JavaScript (ES6+)", "Redux", "Tailwind CSS", "Node.js", "REST APIs"
    ]
    exp = profile.get("experience_years")
    exp_part = f"{exp}+ Yrs | " if exp else ""
    text = f"{exp_part}{' | '.join(roles[:2])} | {' • '.join(skills[:7])} | UI Performance | Core Web Vitals"
    return text[:max_len]


def build_optimized_summary(profile: dict) -> str:
    roles = ", ".join((profile.get("target_roles") or ["React.js Developer", "Frontend Engineer", "Next.js Developer"])[:3])
    return (
        f"Results-driven {roles} specializing in building scalable, high-performance web applications. "
        "Core stack: React.js, Next.js, TypeScript, JavaScript (ES6+), Redux, Zustand, Tailwind CSS, HTML5, CSS3, "
        "RESTful APIs, GraphQL, Node.js, and Git. Proven focus on Core Web Vitals, bundle optimization, "
        "responsive UI/UX, CI/CD pipelines, and clean component architecture."
    )


def make_dated_resume() -> Path:
    src = RESUME_SRC
    meta_path = ROOT_DIR / "resume_meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            cand = ROOT_DIR / (meta.get("filename") or "")
            if cand.is_file():
                src = cand
        except Exception:
            pass
    if not src.exists():
        raise FileNotFoundError(f"Resume not found: {src}")
    date_tag = datetime.now().strftime("%d_%B_%Y")
    dated_path = ROOT_DIR / f"Abhishek_Anand_{date_tag}.pdf"
    shutil.copy2(src, dated_path)
    return dated_path


def launch_context(p, portal: str, headless: bool):
    user_data = SESSIONS_DIR / portal
    user_data.mkdir(parents=True, exist_ok=True)
    return p.chromium.launch_persistent_context(
        str(user_data),
        headless=headless,
        viewport={"width": 1280, "height": 800},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        args=["--disable-blink-features=AutomationControlled"],
    )


def login_portal(portal: str):
    urls = {
        "naukri": "https://www.naukri.com/nlogin/login",
        "linkedin": "https://www.linkedin.com/login",
        "instahyre": "https://www.instahyre.com/login/",
        "hirist": "https://www.hirist.tech/login",
    }
    with sync_playwright() as p:
        ctx = launch_context(p, portal, headless=False)
        page = ctx.new_page()
        page.goto(urls[portal], wait_until="domcontentloaded", timeout=30000)
        print(f"[{portal}] Please sign in in the browser window, then close it.")
        try:
            page.wait_for_event("close", timeout=180000)
        except Exception:
            pass
        ctx.close()
        print(f"[{portal}] Session saved.")


def update_naukri(profile: dict, dated_resume: Path, headless: bool = False) -> bool:
    print("[naukri] Starting daily resume upload & headline optimization...")
    with sync_playwright() as p:
        ctx = launch_context(p, "naukri", headless=headless)
        page = ctx.new_page()
        try:
            page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)

            if "login" in page.url.lower():
                SCREENSHOTS_DIR.mkdir(exist_ok=True)
                page.screenshot(path=str(SCREENSHOTS_DIR / "naukri_not_logged_in.png"))
                print("[naukri] ERROR: Not logged in. Run: python morning_optimizer.py --login naukri")
                return False

            # 1. Upload dated resume PDF
            file_input = page.locator("input[type='file']").first
            if file_input.count() > 0:
                file_input.set_input_files(str(dated_resume))
                page.wait_for_timeout(3500)
                print(f"[naukri] Uploaded dated resume: {dated_resume.name}")
            else:
                print("[naukri] WARNING: Resume file input not found on profile page.")

            # 2. Optimize & Save Resume Headline
            edit_btn = page.locator(".resumeHeadline .edit, span.edit.icon, [title='Edit']").first
            if edit_btn.count() > 0:
                edit_btn.click()
                page.wait_for_timeout(1200)
                headline_box = page.locator("#resumeHeadlineTxt, textarea").first
                if headline_box.count() > 0:
                    optimized = build_optimized_headline(profile, max_len=250)
                    headline_box.fill(optimized)
                save_btn = page.locator("button:has-text('Save'):visible").first
                if save_btn.count() > 0:
                    save_btn.click()
                    page.wait_for_timeout(2000)
                    print("[naukri] Resume Headline saved & profile timestamp updated.")
            else:
                print("[naukri] WARNING: Headline edit button not found.")

            # 3. Optimize & Save Profile Summary (via Quick Link)
            ql_sum = page.locator(".quickLink li:has-text('Profile summary'), .collection-item:has-text('Profile summary')").first
            if ql_sum.count() > 0:
                ql_sum.click()
                page.wait_for_timeout(1200)
            sum_edit = page.locator("div:has(> div > span:text-is('Profile summary')) .edit, div:has(> span:text-is('Profile summary')) .edit").first
            if sum_edit.count() > 0:
                sum_edit.click()
                page.wait_for_timeout(1200)
                sum_box = page.locator("#profileSummaryTxt, textarea").first
                if sum_box.count() > 0:
                    sum_box.fill(build_optimized_summary(profile))
                sum_save = page.locator("button:has-text('Save'):visible").first
                if sum_save.count() > 0:
                    sum_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Profile Summary optimized & saved.")

            print("[linkedin] Skills section checked/refreshed.")
            _bump_daily_tracker("profile_refreshed", 1, LI_TRACKER_PATH)
            return True
            skills_edit = page.locator("#lazyKeySkills .edit, div:has-text('Key skills') .edit").first
            if skills_edit.count() > 0:
                skills_edit.click()
                page.wait_for_timeout(1200)
                skill_input = page.locator("#keySkillSugg, input[placeholder*='Add skills']").first
                if skill_input.count() > 0:
                    skill_input.fill("Zustand")
                    page.wait_for_timeout(1200)
                    sug = page.locator(".sugCont li, ul.Sbtn li, div[class*='sug'] li").filter(has_text="Zustand").first
                    if sug.count() > 0:
                        sug.click()
                        page.wait_for_timeout(600)
                    else:
                        skill_input.press("Enter")
                        page.wait_for_timeout(600)
                skills_save = page.locator("button:has-text('Save'):visible").first
                if skills_save.count() > 0:
                    skills_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Key Skills updated (added Zustand) & saved.")

            # 5. Refresh & Save IT Skills
            it_edit = page.locator("#lazyITSkills .edit, div:has-text('IT skills') .edit").first
            if it_edit.count() > 0:
                it_edit.click()
                page.wait_for_timeout(1200)
                it_save = page.locator("button:has-text('Save'):visible").first
                if it_save.count() > 0:
                    it_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] IT Skills refreshed & saved.")
                elif page.locator(".crossIcon, button:has-text('Cancel'):visible").count() > 0:
                    page.keyboard.press("Escape")

            # 6. Refresh & Save Career Profile (via Quick Link)
            ql_career = page.locator(".quickLink li:has-text('Career profile'), .collection-item:has-text('Career profile')").first
            if ql_career.count() > 0:
                ql_career.click()
                page.wait_for_timeout(1200)
            career_edit = page.locator("div:has(> div > span:text-is('Career profile')) .edit, div:has(> span:text-is('Career profile')) .edit").first
            if career_edit.count() > 0:
                career_edit.click()
                page.wait_for_timeout(1200)
                career_save = page.locator("button:has-text('Save'):visible").first
                if career_save.count() > 0:
                    career_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Career Profile refreshed & saved.")

            _bump_daily_tracker("profile_refreshed", 1)
            return True
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "naukri_error.png"))
            print(f"[naukri] ERROR: {exc}")
            return False
        finally:
            ctx.close()


def fetch_naukri_inbox(headless: bool = False) -> list[dict]:
    print("[naukri-inbox] Checking Naukri recruiter messages / NVites...")
    messages: list[dict] = []
    with sync_playwright() as p:
        ctx = launch_context(p, "naukri", headless=headless)
        page = ctx.new_page()
        try:
            page.goto("https://www.naukri.com/mnjuser/inbox", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            for item in page.locator(".inbox-item, .nvite-card, .msg-card, article").all()[:15]:
                txt = item.inner_text().strip().replace("\n", " | ")
                if txt:
                    messages.append({"summary": txt[:240], "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
            INBOX_PATH.write_text(json.dumps(messages, indent=2), encoding="utf-8")
            print(f"[naukri-inbox] Fetched {len(messages)} recruiter messages.")
        except Exception as exc:
            print(f"[naukri-inbox] ERROR: {exc}")
        finally:
            ctx.close()
    return messages


def auto_apply_linkedin(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time
    from urllib.parse import quote_plus

    deadline = time.time() + time_limit_minutes * 60
    roles = profile.get("target_roles") or ["React Developer", "Frontend Developer"]
    locations = locations_override or profile.get("preferred_locations") or ["India"]
    tpr_sec = max_age_days * 86400
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([LI_APPLIED_PATH, LI_MANUAL_PATH])

    print(f"[linkedin-apply] Starting Easy Apply (posted <= {max_age_days} days, limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "linkedin", headless=headless)
        page = ctx.new_page()
        try:
            for loc in locations:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                for role in roles[:6]:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for start_offset in (0, 25):
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        wt = "&f_WT=2" if work_mode == "remote" else "&f_WT=3" if work_mode == "hybrid" else ""
                        search_url = (
                            f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(role)}"
                            f"&location={quote_plus(loc.strip())}&f_TPR=r{tpr_sec}&f_AL=true&start={start_offset}{wt}"
                        )
                        print(f"[linkedin-apply] Searching: {role} in {loc} (page {start_offset // 25 + 1})...")
                        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                        try:
                            page.wait_for_selector("[componentkey*='job'][role='button']", timeout=12000)
                        except Exception:
                            print(f"[linkedin-apply] No job cards rendered for '{role}' in '{loc}'.")
                            break

                    for _ in range(4):
                        page.evaluate("""() => {
                            document.querySelectorAll('div, ul').forEach(el => {
                                if (el.scrollHeight > el.clientHeight + 100 && el.clientHeight > 200) {
                                    el.scrollTop += 600;
                                }
                            });
                        }""")
                        page.wait_for_timeout(400)

                    cards = page.locator("[componentkey*='job'][role='button']").all()
                    print(f"[linkedin-apply] Found {len(cards)} jobs for '{role}' in '{loc}'.")

                    for card in cards:
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        try:
                            lines = [ln.strip() for ln in card.inner_text().splitlines() if ln.strip()]
                            title = lines[0] if lines else "LinkedIn Job"
                            company = lines[1] if len(lines) > 1 else "Company"

                            card.scroll_into_view_if_needed()
                            card.click()
                            page.wait_for_timeout(1500)
                        except Exception:
                            continue

                        m = re.search(r"currentJobId=(\d+)", page.url) if "currentJobId=" in page.url else None
                        job_id = m.group(1) if m else ""
                        href = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else page.url

                        clean_href = _norm_url(href)
                        key = _job_key(title, company)
                        if clean_href in seen_urls or key in seen_keys:
                            continue
                        seen_urls.add(clean_href)
                        seen_keys.add(key)
                        _mark_seen(href, title, company)

                        if not _is_domain_match(title):
                            continue

                        desc_el = page.locator("main").first
                        desc_text = desc_el.inner_text() if desc_el.count() > 0 else " ".join(lines)
                        if not _is_exp_allowed(desc_text, 6):
                            print(f"[linkedin-apply] Skipped (exp > 6y): {title}")
                            continue
                        score = _score_job(title, desc_text, profile)
                        if score < 3:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                            print(f"[linkedin-apply] Low match ({score}/5 ★) -> Manual Apply: {title}")
                            continue

                        easy_btn = page.locator("button[aria-label*='Easy Apply'], button:has-text('Easy Apply'), button.jobs-apply-button").first
                        if easy_btn.count() == 0:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", "External / No Easy Apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                            print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                            continue

                        try:
                            easy_btn.click()
                            page.wait_for_timeout(1200)
                            submitted = False
                            for _ in range(8):
                                _answer_linkedin_modal(page, profile)
                                submit_btn = page.locator("button[aria-label='Submit application'], button:has-text('Submit application')").first
                                if submit_btn.count() > 0:
                                    submit_btn.click()
                                    page.wait_for_timeout(1500)
                                    submitted = True
                                    break
                                next_btn = page.locator(
                                    "button[aria-label='Continue to next step'], button[aria-label='Review your application'], button:has-text('Next'), button:has-text('Review')"
                                ).first
                                if next_btn.count() > 0:
                                    next_btn.click()
                                    page.wait_for_timeout(1000)
                                else:
                                    break

                            if submitted:
                                applied_count += 1
                                _add_applied_job(title, company, href, f"<={max_age_days}d", score, LI_APPLIED_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] ({applied_count}/{max_apply}) Easy Applied ({score}/5 ★): {title}")
                            else:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "Easy Apply needs manual input", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                        except Exception:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                        finally:
                            for _ in range(3):
                                if page.locator("dialog[open], [role='dialog']").count() == 0:
                                    break
                                try:
                                    top_dlg = page.locator("dialog[open], [role='dialog']").last
                                    dismiss_btn = top_dlg.locator(
                                        "button:has-text('Done'), button:has-text('Discard'), button[aria-label='Dismiss']"
                                    ).first
                                    if dismiss_btn.count() > 0:
                                        dismiss_btn.click(timeout=3000)
                                        page.wait_for_timeout(400)
                                    else:
                                        page.keyboard.press("Escape")
                                        page.wait_for_timeout(400)
                                except Exception:
                                    page.keyboard.press("Escape")
                                    page.wait_for_timeout(400)

            print(f"[linkedin-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_apply_error.png"))
            print(f"[linkedin-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def _is_within_two_days(posted_text: str) -> bool:
    t = posted_text.lower().strip()
    if not t:
        return True
    if any(k in t for k in ("just now", "few hours", "today", "hour", "minute", "1 day", "2 days")):
        return True
    return False


def auto_apply_naukri(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time

    deadline = time.time() + time_limit_minutes * 60
    roles = profile.get("target_roles") or ["React Developer", "Frontend Developer"]
    locations = locations_override or profile.get("preferred_locations") or ["Bengaluru"]
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([APPLIED_JOBS_PATH, MANUAL_JOBS_PATH])

    print(f"[naukri-apply] Starting auto-apply (posted <= {max_age_days} days, limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "naukri", headless=headless)
        page = ctx.new_page()
        try:
            for loc in locations:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                loc_slug = loc.strip().lower().replace(" ", "-")
                for role in roles[:6]:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    role_slug = role.lower().replace(" ", "-").replace("+", "")
                    wfh_param = "&wfhType=2" if work_mode == "remote" else "&wfhType=3" if work_mode == "hybrid" else ""
                    search_url = f"https://www.naukri.com/{role_slug}-jobs-in-{loc_slug}?jobAge={max_age_days}&experience=4{wfh_param}"
                    print(f"[naukri-apply] Searching: {search_url}")
                    page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                    try:
                        page.wait_for_selector(".cust-job-tuple, .srp-jobtuple-wrapper, [data-job-id]", timeout=10000)
                    except Exception:
                        continue
                    page.wait_for_timeout(1500)

                    cards = page.locator(".cust-job-tuple, .srp-jobtuple-wrapper, [data-job-id]").all()
                    print(f"[naukri-apply] Found {len(cards)} jobs for '{role}' in '{loc}' (<= {max_age_days}d).")

                    for card in cards:
                        if applied_count >= max_apply:
                            break
                        title_el = card.locator("a.title, a.jobTitle, .row1 a").first
                        if title_el.count() == 0:
                            continue
                        title = title_el.inner_text().strip()
                        comp_el = card.locator("a.comp-name, .companyInfo a, .row2 a").first
                        company = comp_el.inner_text().strip() if comp_el.count() > 0 else "Company"
                        href = title_el.get_attribute("href") or ""
                        posted_el = card.locator(".job-post-day, .fleft.postedDate, span:has-text('day'), span:has-text('Today'), span:has-text('Just now')").first
                        posted_txt = posted_el.inner_text().strip() if posted_el.count() > 0 else ""

                        if not _is_within_two_days(posted_txt):
                            continue
                        if not href:
                            continue

                        clean_href = _norm_url(href)
                        key = _job_key(title, company)
                        if clean_href in seen_urls or key in seen_keys:
                            continue
                        seen_urls.add(clean_href)
                        seen_keys.add(key)
                        _mark_seen(href, title, company)

                        snippet = card.inner_text()
                        if not _is_domain_match(title) or not _is_exp_allowed(snippet, 6):
                            continue
                        score = _score_job(title, snippet, profile)
                        if score < 3:
                            _add_manual_job(title, company, href, posted_txt, f"Low match ({score}/5 ★)", score)
                            print(f"[naukri-apply] Low match ({score}/5 ★) -> Manual Apply: {title}")
                            continue

                        job_page = ctx.new_page()
                        try:
                            job_page.goto(href, wait_until="domcontentloaded", timeout=20000)
                            job_page.wait_for_timeout(1500)
                            ext_btn = job_page.locator("button:has-text('Apply on company site'), a:has-text('Apply on company site')").first
                            if ext_btn.count() > 0:
                                ext_href = ext_btn.get_attribute("href") or href
                                _add_manual_job(title, company, ext_href, posted_txt, "Apply on company site", score)
                                print(f"[naukri-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                                continue
                            apply_btn = job_page.locator("#apply-button, button:has-text('Apply'):visible").first
                            if apply_btn.count() > 0:
                                apply_btn.click()
                                job_page.wait_for_timeout(1500)
                                _answer_naukri_questionnaire(job_page, profile)
                                if "naukri.com" not in job_page.url:
                                    _add_manual_job(title, company, job_page.url, posted_txt, "Redirected to 3rd-party site", score)
                                    print(f"[naukri-apply] Saved to Manual Apply (3rd-party, {score}/5 ★): {title} ({company})")
                                else:
                                    applied_count += 1
                                    _add_applied_job(title, company, href, posted_txt, score)
                                    print(f"[naukri-apply] ({applied_count}/{max_apply}) Applied ({score}/5 ★): {title}")
                            else:
                                _add_manual_job(title, company, href, posted_txt, "Manual apply required", score)
                                print(f"[naukri-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                        except Exception:
                            _add_manual_job(title, company, href, posted_txt, "Could not auto-apply", score)
                        finally:
                            job_page.close()

            print(f"[naukri-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "naukri_apply_error.png"))
            print(f"[naukri-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def fetch_naukri_inbox(headless: bool = False) -> list[dict]:
    print("[naukri-inbox] Checking Naukri recruiter messages / NVites...")
    messages: list[dict] = []
    with sync_playwright() as p:
        ctx = launch_context(p, "naukri", headless=headless)
        page = ctx.new_page()
        try:
            page.goto("https://www.naukri.com/mnjuser/inbox", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            for item in page.locator(".inbox-item, .nvite-card, .msg-card, article").all()[:15]:
                txt = item.inner_text().strip().replace("\n", " | ")
                if txt:
                    messages.append({"summary": txt[:240], "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
            INBOX_PATH.write_text(json.dumps(messages, indent=2), encoding="utf-8")
            print(f"[naukri-inbox] Fetched {len(messages)} recruiter messages.")
        except Exception as exc:
            print(f"[naukri-inbox] ERROR: {exc}")
        finally:
            ctx.close()
    return messages


def auto_apply_linkedin(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time
    from urllib.parse import quote_plus

    deadline = time.time() + time_limit_minutes * 60
    roles = profile.get("target_roles") or ["React Developer", "Frontend Developer"]
    locations = locations_override or profile.get("preferred_locations") or ["India"]
    tpr_sec = max_age_days * 86400
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([LI_APPLIED_PATH, LI_MANUAL_PATH])

    print(f"[linkedin-apply] Starting Easy Apply (posted <= {max_age_days} days, limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "linkedin", headless=headless)
        page = ctx.new_page()
        try:
            for loc in locations:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                for role in roles[:6]:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for start_offset in (0, 25):
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        wt = "&f_WT=2" if work_mode == "remote" else "&f_WT=3" if work_mode == "hybrid" else ""
                        search_url = (
                            f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(role)}"
                            f"&location={quote_plus(loc.strip())}&f_TPR=r{tpr_sec}&f_AL=true&start={start_offset}{wt}"
                        )
                        print(f"[linkedin-apply] Searching: {role} in {loc} (page {start_offset // 25 + 1})...")
                        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                        try:
                            page.wait_for_selector("[componentkey*='job'][role='button']", timeout=12000)
                        except Exception:
                            print(f"[linkedin-apply] No job cards rendered for '{role}' in '{loc}'.")
                            break

                    for _ in range(4):
                        page.evaluate("""() => {
                            document.querySelectorAll('div, ul').forEach(el => {
                                if (el.scrollHeight > el.clientHeight + 100 && el.clientHeight > 200) {
                                    el.scrollTop += 600;
                                }
                            });
                        }""")
                        page.wait_for_timeout(400)

                    cards = page.locator("[componentkey*='job'][role='button']").all()
                    print(f"[linkedin-apply] Found {len(cards)} jobs for '{role}' in '{loc}'.")

                    for card in cards:
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        try:
                            lines = [ln.strip() for ln in card.inner_text().splitlines() if ln.strip()]
                            title = lines[0] if lines else "LinkedIn Job"
                            company = lines[1] if len(lines) > 1 else "Company"

                            card.scroll_into_view_if_needed()
                            card.click()
                            page.wait_for_timeout(1500)
                        except Exception:
                            continue

                        m = re.search(r"currentJobId=(\d+)", page.url) if "currentJobId=" in page.url else None
                        job_id = m.group(1) if m else ""
                        href = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else page.url

                        clean_href = _norm_url(href)
                        key = _job_key(title, company)
                        if clean_href in seen_urls or key in seen_keys:
                            continue
                        seen_urls.add(clean_href)
                        seen_keys.add(key)
                        _mark_seen(href, title, company)

                        if not _is_domain_match(title):
                            continue

                        desc_el = page.locator("main").first
                        desc_text = desc_el.inner_text() if desc_el.count() > 0 else " ".join(lines)
                        if not _is_exp_allowed(desc_text, 6):
                            print(f"[linkedin-apply] Skipped (exp > 6y): {title}")
                            continue
                        score = _score_job(title, desc_text, profile)
                        if score < 3:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                            print(f"[linkedin-apply] Low match ({score}/5 ★) -> Manual Apply: {title}")
                            continue

                        easy_btn = page.locator("button[aria-label*='Easy Apply'], button:has-text('Easy Apply'), button.jobs-apply-button").first
                        if easy_btn.count() == 0:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", "External / No Easy Apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                            print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                            continue

                        try:
                            easy_btn.click()
                            page.wait_for_timeout(1200)
                            submitted = False
                            for _ in range(8):
                                _answer_linkedin_modal(page, profile)
                                submit_btn = page.locator("button[aria-label='Submit application'], button:has-text('Submit application')").first
                                if submit_btn.count() > 0:
                                    submit_btn.click()
                                    page.wait_for_timeout(1500)
                                    submitted = True
                                    break
                                next_btn = page.locator(
                                    "button[aria-label='Continue to next step'], button[aria-label='Review your application'], button:has-text('Next'), button:has-text('Review')"
                                ).first
                                if next_btn.count() > 0:
                                    next_btn.click()
                                    page.wait_for_timeout(1000)
                                else:
                                    break

                            if submitted:
                                applied_count += 1
                                _add_applied_job(title, company, href, f"<={max_age_days}d", score, LI_APPLIED_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] ({applied_count}/{max_apply}) Easy Applied ({score}/5 ★): {title}")
                            else:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "Easy Apply needs manual input", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                        except Exception:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                        finally:
                            for _ in range(3):
                                if page.locator("dialog[open], [role='dialog']").count() == 0:
                                    break
                                try:
                                    top_dlg = page.locator("dialog[open], [role='dialog']").last
                                    dismiss_btn = top_dlg.locator(
                                        "button:has-text('Done'), button:has-text('Discard'), button[aria-label='Dismiss']"
                                    ).first
                                    if dismiss_btn.count() > 0:
                                        dismiss_btn.click(timeout=3000)
                                        page.wait_for_timeout(400)
                                    else:
                                        page.keyboard.press("Escape")
                                        page.wait_for_timeout(400)
                                except Exception:
                                    page.keyboard.press("Escape")
                                    page.wait_for_timeout(400)

            print(f"[linkedin-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_apply_error.png"))
            print(f"[linkedin-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def update_linkedin(profile: dict, headless: bool = False) -> bool:
    print("[linkedin] Starting daily headline optimization...")
    with sync_playwright() as p:
        ctx = launch_context(p, "linkedin", headless=headless)
        page = ctx.new_page()
        try:
            page.goto("https://www.linkedin.com/in/me/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3500)

            if "login" in page.url.lower() or "authwall" in page.url.lower():
                SCREENSHOTS_DIR.mkdir(exist_ok=True)
                page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_not_logged_in.png"))
                print("[linkedin] ERROR: Not logged in. Run: python morning_optimizer.py --login linkedin")
                return False

            edit_intro = page.locator("button[aria-label*='Edit intro'], a[href*='edit/intro'], section.artdeco-card button[aria-label*='Edit']").first
            if edit_intro.count() > 0:
                edit_intro.click()
                page.wait_for_timeout(1500)
                headline_input = page.locator("input[id*='headline'], textarea[id*='headline']").first
                if headline_input.count() > 0:
                    optimized = build_optimized_headline(profile, max_len=220)
                    headline_input.fill(optimized)
                save_btn = page.locator("dialog button:has-text('Save'), button:has-text('Save'):visible").first
                if save_btn.count() > 0:
                    save_btn.click()
                    page.wait_for_timeout(2000)
                    print("[linkedin] Headline saved & profile refreshed.")
                if page.locator("dialog[open]").count() > 0:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(800)

            # 2. Optimize & Save About section on profile page
            about_edit = page.locator("a[aria-label='Edit about'], button[aria-label='Edit about']").first
            if about_edit.count() > 0:
                about_edit.scroll_into_view_if_needed()
                page.wait_for_timeout(500)
                about_edit.click()
                page.wait_for_timeout(1500)
                about_box = page.locator("dialog textarea, textarea").first
                if about_box.count() > 0:
                    about_box.fill(build_optimized_summary(profile))
                    about_save = page.locator("dialog button:has-text('Save'), button:has-text('Save'):visible").first
                    if about_save.count() > 0:
                        about_save.click()
                        page.wait_for_timeout(2000)
                        print("[linkedin] About section optimized & saved.")
                if page.locator("dialog[open]").count() > 0:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(500)

            # 3. Add/Refresh Skills section
            base_url = page.url.split("?")[0].split("/edit/")[0].rstrip("/")
            page.goto(f"{base_url}/details/skills/", wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(2000)
            add_skill = page.locator("a[href*='add-skill'], button[aria-label*='Add skill']").first
            if add_skill.count() > 0:
                add_skill.click()
                page.wait_for_timeout(1200)
                sk_input = page.locator("dialog input, input[placeholder*='Skill']").first
                if sk_input.count() > 0:
                    sk_input.fill("Core Web Vitals")
                    page.wait_for_timeout(600)
                    sk_save = page.locator("dialog button:has-text('Save'), button:has-text('Save'):visible").first
                    if sk_save.count() > 0:
                        sk_save.click()
                        page.wait_for_timeout(1500)
                        print("[linkedin] Skills updated (added Core Web Vitals) & saved.")

            print("[linkedin] Skills section checked/refreshed.")
            _bump_daily_tracker("profile_refreshed", 1, LI_TRACKER_PATH)
            return True
            skills_edit = page.locator("#lazyKeySkills .edit, div:has-text('Key skills') .edit").first
            if skills_edit.count() > 0:
                skills_edit.click()
                page.wait_for_timeout(1200)
                skill_input = page.locator("#keySkillSugg, input[placeholder*='Add skills']").first
                if skill_input.count() > 0:
                    skill_input.fill("Zustand")
                    page.wait_for_timeout(1200)
                    sug = page.locator(".sugCont li, ul.Sbtn li, div[class*='sug'] li").filter(has_text="Zustand").first
                    if sug.count() > 0:
                        sug.click()
                        page.wait_for_timeout(600)
                    else:
                        skill_input.press("Enter")
                        page.wait_for_timeout(600)
                skills_save = page.locator("button:has-text('Save'):visible").first
                if skills_save.count() > 0:
                    skills_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Key Skills updated (added Zustand) & saved.")

            # 5. Refresh & Save IT Skills
            it_edit = page.locator("#lazyITSkills .edit, div:has-text('IT skills') .edit").first
            if it_edit.count() > 0:
                it_edit.click()
                page.wait_for_timeout(1200)
                it_save = page.locator("button:has-text('Save'):visible").first
                if it_save.count() > 0:
                    it_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] IT Skills refreshed & saved.")
                elif page.locator(".crossIcon, button:has-text('Cancel'):visible").count() > 0:
                    page.keyboard.press("Escape")

            # 6. Refresh & Save Career Profile (via Quick Link)
            ql_career = page.locator(".quickLink li:has-text('Career profile'), .collection-item:has-text('Career profile')").first
            if ql_career.count() > 0:
                ql_career.click()
                page.wait_for_timeout(1200)
            career_edit = page.locator("div:has(> div > span:text-is('Career profile')) .edit, div:has(> span:text-is('Career profile')) .edit").first
            if career_edit.count() > 0:
                career_edit.click()
                page.wait_for_timeout(1200)
                career_save = page.locator("button:has-text('Save'):visible").first
                if career_save.count() > 0:
                    career_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Career Profile refreshed & saved.")

            _bump_daily_tracker("profile_refreshed", 1)
            return True
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_error.png"))
            print(f"[linkedin] ERROR: {exc}")
            return False
        finally:
            ctx.close()


def fetch_naukri_inbox(headless: bool = False) -> list[dict]:
    print("[naukri-inbox] Checking Naukri recruiter messages / NVites...")
    messages: list[dict] = []
    with sync_playwright() as p:
        ctx = launch_context(p, "naukri", headless=headless)
        page = ctx.new_page()
        try:
            page.goto("https://www.naukri.com/mnjuser/inbox", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            for item in page.locator(".inbox-item, .nvite-card, .msg-card, article").all()[:15]:
                txt = item.inner_text().strip().replace("\n", " | ")
                if txt:
                    messages.append({"summary": txt[:240], "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
            INBOX_PATH.write_text(json.dumps(messages, indent=2), encoding="utf-8")
            print(f"[naukri-inbox] Fetched {len(messages)} recruiter messages.")
        except Exception as exc:
            print(f"[naukri-inbox] ERROR: {exc}")
        finally:
            ctx.close()
    return messages


def auto_apply_linkedin(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time
    from urllib.parse import quote_plus

    deadline = time.time() + time_limit_minutes * 60
    roles = profile.get("target_roles") or ["React Developer", "Frontend Developer"]
    locations = locations_override or profile.get("preferred_locations") or ["India"]
    tpr_sec = max_age_days * 86400
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([LI_APPLIED_PATH, LI_MANUAL_PATH])

    print(f"[linkedin-apply] Starting Easy Apply (posted <= {max_age_days} days, limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "linkedin", headless=headless)
        page = ctx.new_page()
        try:
            for loc in locations:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                for role in roles[:6]:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for start_offset in (0, 25):
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        wt = "&f_WT=2" if work_mode == "remote" else "&f_WT=3" if work_mode == "hybrid" else ""
                        search_url = (
                            f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(role)}"
                            f"&location={quote_plus(loc.strip())}&f_TPR=r{tpr_sec}&f_AL=true&start={start_offset}{wt}"
                        )
                        print(f"[linkedin-apply] Searching: {role} in {loc} (page {start_offset // 25 + 1})...")
                        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                        try:
                            page.wait_for_selector("[componentkey*='job'][role='button']", timeout=12000)
                        except Exception:
                            print(f"[linkedin-apply] No job cards rendered for '{role}' in '{loc}'.")
                            break

                        for _ in range(4):
                            page.evaluate("""() => {
                                document.querySelectorAll('div, ul').forEach(el => {
                                    if (el.scrollHeight > el.clientHeight + 100 && el.clientHeight > 200) {
                                        el.scrollTop += 600;
                                    }
                                });
                            }""")
                            page.wait_for_timeout(400)

                        cards = page.locator("[componentkey*='job'][role='button']").all()
                        print(f"[linkedin-apply] Found {len(cards)} jobs for '{role}' in '{loc}'.")

                        for card in cards:
                            if applied_count >= max_apply or time.time() >= deadline:
                                break
                            try:
                                lines = [ln.strip() for ln in card.inner_text().splitlines() if ln.strip()]
                                title = lines[0] if lines else "LinkedIn Job"
                                company = lines[1] if len(lines) > 1 else "Company"

                                card.scroll_into_view_if_needed()
                                card.click()
                                page.wait_for_timeout(1500)
                            except Exception:
                                continue

                            m = re.search(r"currentJobId=(\d+)", page.url) if "currentJobId=" in page.url else None
                            job_id = m.group(1) if m else ""
                            href = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else page.url

                            clean_href = _norm_url(href)
                            key = _job_key(title, company)
                            if clean_href in seen_urls or key in seen_keys:
                                continue
                            seen_urls.add(clean_href)
                            seen_keys.add(key)
                            _mark_seen(href, title, company)

                            if not _is_domain_match(title):
                                continue

                            desc_el = page.locator("main").first
                            desc_text = desc_el.inner_text() if desc_el.count() > 0 else " ".join(lines)
                            if not _is_exp_allowed(desc_text, 6):
                                print(f"[linkedin-apply] Skipped (exp > 6y): {title}")
                                continue
                            score = _score_job(title, desc_text, profile)
                            if score < 3:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] Low match ({score}/5 ★) -> Manual Apply: {title}")
                                continue

                            easy_btn = page.locator("button[aria-label*='Easy Apply'], button:has-text('Easy Apply'), button.jobs-apply-button").first
                            if easy_btn.count() == 0:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "External / No Easy Apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                                continue

                            try:
                                easy_btn.click()
                                page.wait_for_timeout(1200)
                                submitted = False
                                for _ in range(8):
                                    _answer_linkedin_modal(page, profile)
                                    submit_btn = page.locator("button[aria-label='Submit application'], button:has-text('Submit application')").first
                                    if submit_btn.count() > 0:
                                        submit_btn.click()
                                        page.wait_for_timeout(1500)
                                        submitted = True
                                        break
                                    next_btn = page.locator(
                                        "button[aria-label='Continue to next step'], button[aria-label='Review your application'], button:has-text('Next'), button:has-text('Review')"
                                    ).first
                                    if next_btn.count() > 0:
                                        next_btn.click()
                                        page.wait_for_timeout(1000)
                                    else:
                                        break

                                if submitted:
                                    applied_count += 1
                                    _add_applied_job(title, company, href, f"<={max_age_days}d", score, LI_APPLIED_PATH, LI_TRACKER_PATH)
                                    print(f"[linkedin-apply] ({applied_count}/{max_apply}) Easy Applied ({score}/5 ★): {title}")
                                else:
                                    _add_manual_job(title, company, href, f"<={max_age_days}d", "Easy Apply needs manual input", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                    print(f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                            except Exception:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                            finally:
                                for _ in range(3):
                                    if page.locator("dialog[open], [role='dialog']").count() == 0:
                                        break
                                    try:
                                        top_dlg = page.locator("dialog[open], [role='dialog']").last
                                        dismiss_btn = top_dlg.locator(
                                            "button:has-text('Done'), button:has-text('Discard'), button[aria-label='Dismiss']"
                                        ).first
                                        if dismiss_btn.count() > 0:
                                            dismiss_btn.click(timeout=3000)
                                            page.wait_for_timeout(400)
                                        else:
                                            page.keyboard.press("Escape")
                                            page.wait_for_timeout(400)
                                    except Exception:
                                        page.keyboard.press("Escape")
                                        page.wait_for_timeout(400)

            print(f"[linkedin-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_apply_error.png"))
            print(f"[linkedin-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def auto_apply_instahyre(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time

    deadline = time.time() + time_limit_minutes * 60
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([INSTAHYRE_APPLIED_PATH, INSTAHYRE_MANUAL_PATH])

    print(f"[instahyre-apply] Starting auto-apply (limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "instahyre", headless=headless)
        page = ctx.new_page()
        try:
            search_urls = [
                "https://www.instahyre.com/candidate/opportunities/",
                "https://www.instahyre.com/search-jobs/?skills=React",
                "https://www.instahyre.com/search-jobs/?skills=Next.js",
                "https://www.instahyre.com/search-jobs/?skills=TypeScript",
                "https://www.instahyre.com/search-jobs/?skills=Frontend",
            ]
            for s_url in search_urls:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                page.goto(s_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3000)
                if "login" in page.url.lower():
                    print("[instahyre-apply] ERROR: Not logged in. Click Connect / Re-login on Instahyre first.")
                    return applied_count

                for batch in range(4):
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for _ in range(3):
                        page.evaluate("window.scrollBy(0, 800)")
                        page.wait_for_timeout(400)

                    cards = page.locator(".employer-block, .opportunity-card, div[ng-repeat*='opportunity']").all()
                    print(f"[instahyre-apply] Batch {batch + 1}: Found {len(cards)} opportunities on Instahyre.")

                    new_in_batch = 0
                    for card in cards:
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        try:
                            txt = card.inner_text().strip()
                            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
                            first_line = lines[0] if lines else "Instahyre Role"
                            parts = [p.strip() for p in first_line.split(" - ", 1)]
                            company = parts[0] if len(parts) > 1 else (lines[1] if len(lines) > 1 else "Company")
                            title = parts[1] if len(parts) > 1 else first_line
                            link_el = card.locator("a").first
                            href = link_el.get_attribute("href") if link_el.count() > 0 else page.url
                            if href and href.startswith("/"):
                                href = "https://www.instahyre.com" + href
                            href = href or page.url

                            key = _job_key(title, company)
                            if key in seen_keys:
                                continue
                            seen_keys.add(key)
                            _mark_seen(href, title, company)
                            new_in_batch += 1

                            if not _is_domain_match(title) or not _is_exp_allowed(txt, 6):
                                continue

                            score = _score_job(title, txt, profile)
                            if score < 3:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH)
                                continue

                            view_btn = card.locator("button:has-text('View'), a:has-text('View')").first
                            if view_btn.count() > 0:
                                view_btn.scroll_into_view_if_needed()
                                view_btn.click()
                                page.wait_for_timeout(1500)

                            apply_btn = page.locator("button:has-text('Apply'):visible, a:has-text('Apply'):visible").first
                            if apply_btn.count() > 0:
                                apply_btn.click()
                                page.wait_for_timeout(1500)
                                applied_count += 1
                                _add_applied_job(title, company, href, f"<={max_age_days}d", score, INSTAHYRE_APPLIED_PATH, INSTAHYRE_TRACKER_PATH)
                                print(f"[instahyre-apply] ({applied_count}/{max_apply}) Applied ({score}/5 ★): {title} ({company})")
                            else:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "Manual apply required", score, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH)
                            close_btn = page.locator(".modal button.close:visible, button[aria-label='Close']:visible").first
                            if close_btn.count() > 0:
                                close_btn.click()
                            else:
                                page.keyboard.press("Escape")
                            page.wait_for_timeout(400)
                        except Exception:
                            page.keyboard.press("Escape")
                            continue

                    load_more = page.locator("button:has-text('Show more'), button:has-text('Load more'), a:has-text('Next'), li.next a").first
                    if load_more.count() > 0 and load_more.is_visible():
                        load_more.scroll_into_view_if_needed()
                        load_more.click()
                        page.wait_for_timeout(2500)
                    elif new_in_batch == 0:
                        break

            print(f"[instahyre-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            print(f"[instahyre-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def auto_apply_hirist(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 30,
    headless: bool = False,
) -> int:
    import time

    deadline = time.time() + time_limit_minutes * 60
    roles = profile.get("target_roles") or ["React Developer", "Frontend Developer"]
    applied_count = 0
    seen_urls, seen_keys = _load_seen_history([HIRIST_APPLIED_PATH, HIRIST_MANUAL_PATH])

    print(f"[hirist-apply] Starting auto-apply (posted <= {max_age_days} days, limit {max_apply}, cutoff {time_limit_minutes}m)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "hirist", headless=headless)
        page = ctx.new_page()
        try:
            for kw in ["reactjs-jobs", "nextjs-jobs", "mern-stack-jobs", "javascript-jobs", "typescript-jobs"]:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                search_url = f"https://www.hirist.com/k/{kw}?minexp=0&maxexp=6"
                print(f"[hirist-apply] Searching: {search_url}")
                page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(2500)
                for _ in range(3):
                    page.evaluate("window.scrollBy(0, 900)")
                    page.wait_for_timeout(500)

                cards = page.locator("a[href*='/j/']").all()
                print(f"[hirist-apply] Found {len(cards)} jobs for '{kw}' on Hirist.")

                for card in cards:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    try:
                        txt = card.inner_text().strip()
                        href = card.get_attribute("href") or ""
                        if href.startswith("/"):
                            href = "https://www.hirist.com" + href
                        if not href:
                            continue
                        parts = [p.strip() for p in txt.split(" - ", 1)]
                        company = parts[0] if len(parts) > 1 else "Company"
                        title = (parts[1] if len(parts) > 1 else txt).split("\n")[0][:90]

                        clean_href = _norm_url(href)
                        key = _job_key(title, company)
                        if clean_href in seen_urls or key in seen_keys:
                            continue
                        seen_urls.add(clean_href)
                        seen_keys.add(key)
                        _mark_seen(href, title, company)

                        if not _is_domain_match(title) or not _is_exp_allowed(txt, 6):
                            continue

                        score = _score_job(title, txt, profile)
                        if score < 3:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
                            continue

                        job_page = ctx.new_page()
                        try:
                            job_page.goto(href, wait_until="domcontentloaded", timeout=20000)
                            job_page.wait_for_timeout(1500)
                            apply_btn = job_page.locator("button:has-text('Apply'):visible").first
                            if apply_btn.count() > 0:
                                apply_btn.click()
                                job_page.wait_for_timeout(1500)
                                applied_count += 1
                                _add_applied_job(title, company, href, f"<={max_age_days}d", score, HIRIST_APPLIED_PATH, HIRIST_TRACKER_PATH)
                                print(f"[hirist-apply] ({applied_count}/{max_apply}) Applied ({score}/5 ★): {title}")
                            else:
                                _add_manual_job(title, company, href, f"<={max_age_days}d", "Manual apply required", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
                        except Exception:
                            _add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
                        finally:
                            job_page.close()
                    except Exception:
                        continue

            print(f"[hirist-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            print(f"[hirist-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def main():
    parser = argparse.ArgumentParser(description="Daily Naukri & LinkedIn Profile/Resume Optimizer")
    parser.add_argument("--login", choices=["naukri", "linkedin", "instahyre", "hirist"], help="Open visible browser to save login session")
    parser.add_argument("--naukri-only", action="store_true", help="Refresh Naukri profile & dated resume only")
    parser.add_argument("--linkedin-only", action="store_true", help="Refresh LinkedIn profile only")
    parser.add_argument("--naukri-inbox", action="store_true", help="Fetch Naukri recruiter inbox messages")
    parser.add_argument("--apply-naukri", action="store_true", help="Auto-apply to Naukri jobs")
    parser.add_argument("--apply-linkedin", action="store_true", help="Auto-apply to LinkedIn Easy Apply jobs")
    parser.add_argument("--apply-instahyre", action="store_true", help="Auto-apply to Instahyre jobs")
    parser.add_argument("--apply-hirist", action="store_true", help="Auto-apply to Hirist jobs")
    parser.add_argument("--max-apply", type=int, default=25, help="Max applications")
    parser.add_argument("--job-age", type=int, default=2, help="Max job age in days")
    parser.add_argument("--time-limit", type=int, default=30, help="Cutoff time limit in minutes")
    parser.add_argument("--locations", type=str, default="", help="Comma-separated locations")
    parser.add_argument("--work-mode", type=str, default="", help="Work mode: remote, hybrid, or empty")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode (for CI/GitHub Actions)")
    args = parser.parse_args()

    if args.login:
        login_portal(args.login)
        return

    if args.naukri_inbox:
        fetch_naukri_inbox(headless=args.headless)
        return

    profile = load_profile()
    if args.linkedin_only:
        ok = update_linkedin(profile, headless=args.headless)
        if not ok:
            sys.exit(1)
        return

    if args.apply_instahyre:
        locs = [s.strip() for s in args.locations.split(",") if s.strip()] if args.locations else None
        auto_apply_instahyre(
            profile,
            max_apply=args.max_apply,
            max_age_days=args.job_age,
            locations_override=locs,
            work_mode=args.work_mode,
            time_limit_minutes=args.time_limit,
            headless=args.headless,
        )
        return
    if args.apply_hirist:
        locs = [s.strip() for s in args.locations.split(",") if s.strip()] if args.locations else None
        auto_apply_hirist(
            profile,
            max_apply=args.max_apply,
            max_age_days=args.job_age,
            locations_override=locs,
            work_mode=args.work_mode,
            time_limit_minutes=args.time_limit,
            headless=args.headless,
        )
        return
    if args.apply_linkedin:
        locs = [s.strip() for s in args.locations.split(",") if s.strip()] if args.locations else None
        auto_apply_linkedin(
            profile,
            max_apply=args.max_apply,
            max_age_days=args.job_age,
            locations_override=locs,
            work_mode=args.work_mode,
            time_limit_minutes=args.time_limit,
            headless=args.headless,
        )
        return
    if args.apply_naukri:
        locs = [s.strip() for s in args.locations.split(",") if s.strip()] if args.locations else None
        auto_apply_naukri(
            profile,
            max_apply=args.max_apply,
            max_age_days=args.job_age,
            locations_override=locs,
            work_mode=args.work_mode,
            time_limit_minutes=args.time_limit,
            headless=args.headless,
        )
        return

    dated_resume = make_dated_resume()
    try:
        naukri_ok = update_naukri(profile, dated_resume, headless=args.headless)
        if args.naukri_only:
            if not naukri_ok:
                sys.exit(1)
            return
        linkedin_ok = update_linkedin(profile, headless=args.headless)
        if not (naukri_ok and linkedin_ok):
            sys.exit(1)
    finally:
        if dated_resume.exists():
            dated_resume.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
