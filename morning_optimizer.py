import argparse
import os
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
    if not RESUME_SRC.exists():
        raise FileNotFoundError(f"Resume not found: {RESUME_SRC}")
    date_tag = datetime.now().strftime("%d_%B_%Y")
    dated_path = ROOT_DIR / f"Abhishek_Anand_{date_tag}.pdf"
    shutil.copy2(RESUME_SRC, dated_path)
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

            # 4. Optimize & Save Key Skills (add high-demand skill if missing)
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

            # 4. Optimize & Save Key Skills (add high-demand skill if missing)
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

            return True
        except Exception as exc:
            SCREENSHOTS_DIR.mkdir(exist_ok=True)
            page.screenshot(path=str(SCREENSHOTS_DIR / "linkedin_error.png"))
            print(f"[linkedin] ERROR: {exc}")
            return False
        finally:
            ctx.close()


def main():
    parser = argparse.ArgumentParser(description="Daily Naukri & LinkedIn Profile/Resume Optimizer")
    parser.add_argument("--login", choices=["naukri", "linkedin"], help="Open visible browser to save login session")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode (for CI/GitHub Actions)")
    args = parser.parse_args()

    if args.login:
        login_portal(args.login)
        return

    profile = load_profile()
    dated_resume = make_dated_resume()
    try:
        naukri_ok = update_naukri(profile, dated_resume, headless=args.headless)
        linkedin_ok = update_linkedin(profile, headless=args.headless)
        if not (naukri_ok and linkedin_ok):
            sys.exit(1)
    finally:
        if dated_resume.exists():
            dated_resume.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
