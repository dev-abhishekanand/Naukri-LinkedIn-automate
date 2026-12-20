import json
import shutil
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from .browser import launch_context
from .config import INBOX_PATH, LI_TRACKER_PATH, RESUME_SRC, ROOT_DIR, SCREENSHOTS_DIR
from .storage import bump_daily_tracker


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

            file_input = page.locator("input[type='file']").first
            if file_input.count() > 0:
                file_input.set_input_files(str(dated_resume))
                page.wait_for_timeout(3500)
                print(f"[naukri] Uploaded dated resume: {dated_resume.name}")

            edit_btn = page.locator(".resumeHeadline .edit, span.edit.icon, [title='Edit']").first
            if edit_btn.count() > 0:
                edit_btn.click()
                page.wait_for_timeout(1200)
                headline_box = page.locator("#resumeHeadlineTxt, textarea").first
                if headline_box.count() > 0:
                    headline_box.fill(build_optimized_headline(profile, max_len=250))
                save_btn = page.locator("button:has-text('Save'):visible").first
                if save_btn.count() > 0:
                    save_btn.click()
                    page.wait_for_timeout(2000)
                    print("[naukri] Resume Headline saved & profile timestamp updated.")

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
                    else:
                        skill_input.press("Enter")
                    page.wait_for_timeout(600)
                skills_save = page.locator("button:has-text('Save'):visible").first
                if skills_save.count() > 0:
                    skills_save.click()
                    page.wait_for_timeout(1500)
                    print("[naukri] Key Skills updated & saved.")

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

            bump_daily_tracker("profile_refreshed", 1)
            return True
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "naukri_error.png"))
            print(f"[naukri] ERROR: {exc}")
            return False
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
                    headline_input.fill(build_optimized_headline(profile, max_len=220))
                save_btn = page.locator("dialog button:has-text('Save'), button:has-text('Save'):visible").first
                if save_btn.count() > 0:
                    save_btn.click()
                    page.wait_for_timeout(2000)
                    print("[linkedin] Headline saved & profile refreshed.")
                if page.locator("dialog[open]").count() > 0:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(600)

            bump_daily_tracker("profile_refreshed", 1, LI_TRACKER_PATH)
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
