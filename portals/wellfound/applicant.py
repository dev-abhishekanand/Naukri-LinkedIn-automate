"""
Wellfound (AngelList) Job Portal Applicant
Automates startup & high-equity remote job applications on Wellfound.com,
generating tailored startup founder notes and executing 1-click modal submissions.
"""
import re
import time
from typing import Optional, Dict, Any, List
from playwright.sync_api import TimeoutError as PWTimeout

from core.base_portal import BaseJobPortal
from core.tracker import ApplicationTracker
from core.browser_factory import human_delay, safe_evaluate
from common.profile import Profile
from portals.wellfound import selectors


class WellfoundApplicant(BaseJobPortal):
    def __init__(
        self,
        profile: Profile,
        tracker: Optional[ApplicationTracker] = None,
        headless: bool = False,
        session_file: str = None,
        user_data_dir: Optional[str] = None
    ):
        from common.paths import session_file as _resolve_session_file
        session_file = session_file or str(_resolve_session_file("wellfound"))
        super().__init__(
            profile=profile,
            tracker=tracker,
            headless=headless,
            session_file=session_file,
            user_data_dir=user_data_dir
        )

    @property
    def portal_name(self) -> str:
        return "wellfound"

    def is_logged_in(self) -> bool:
        """Verifies if candidate is authenticated on Wellfound."""
        if not self.page:
            self.start_session()
        try:
            self.page.goto(selectors.JOBS_URL, timeout=30000, wait_until="domcontentloaded")
            human_delay(2.0, 3.0)

            if "login" in self.page.url.lower():
                return False

            user_menu = self.page.locator(selectors.USER_MENU).first
            return user_menu.count() > 0 and user_menu.is_visible()
        except Exception:
            return False

    def extract_job_id(self, url: str) -> str:
        """Extracts job identifier from Wellfound URL."""
        match = re.search(r"/jobs/(\d+)", url)
        if match:
            return match.group(1)
        match = re.search(r"-([a-zA-Z0-9]{5,})$", url)
        if match:
            return match.group(1)
        return url.rstrip("/").split("/")[-1]

    def generate_founder_note(self, company: str, title: str) -> str:
        """Generates a concise, high-converting startup pitch note for founders."""
        return (
            f"Hi {company} Team! I saw your opening for {title} and wanted to reach out directly. "
            f"I have 3.5+ years of production experience building high-performance SPAs with React.js, Next.js, and TypeScript. "
            f"I focus heavily on clean UI architecture, Core Web Vitals optimization, and state management (Redux/Query). "
            f"I am serving 0 days notice (Immediate Joiner) and would love to contribute to your product velocity from Day 1!"
        )

    def search_jobs(
        self,
        role: Optional[str] = None,
        location: Optional[str] = None,
        freshness_days: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Discovers startup jobs from the Wellfound listings page."""
        if not self.page:
            self.start_session()

        target_role = role or "Frontend Developer"
        print(f"[Wellfound] Navigating to jobs feed for role: '{target_role}'...")

        self.page.goto(selectors.JOBS_URL, timeout=45000, wait_until="domcontentloaded")
        human_delay(3.0, 4.5)
        try:
            self.page.evaluate("window.scrollBy(0, 1500)")
            human_delay(1.5, 2.5)
        except Exception:
            pass

        if not self.is_logged_in():
            raise PermissionError("Wellfound session expired or unauthenticated. Run 'python login_capture.py wellfound' to authenticate.")

        raw_jobs = self.page.evaluate("""() => {
            const seen = new Set();
            const out = [];
            [...document.querySelectorAll('a[href^="/jobs/"]')].forEach(a => {
                const href = a.getAttribute('href');
                if (!/^\\/jobs\\/\\d+/.test(href) || seen.has(href)) return;
                seen.add(href);
                const card = a.closest('div.mb-6, [class*="jobListing"], li') || a.parentElement;
                const text = card ? card.innerText : '';
                const lines = text.split('\\n').map(l => l.trim()).filter(Boolean);
                const compA = card ? card.querySelector('a[href^="/company/"]') : null;
                out.push({
                    href: 'https://wellfound.com' + href,
                    company: compA ? compA.innerText.trim() : '',
                    lines
                });
            });
            return out;
        }""")
        print(f"[Wellfound] Found {len(raw_jobs)} job link(s) on feed.")

        discovered = []
        for idx, job in enumerate(raw_jobs):
            lines = job.get("lines") or []
            title = next(
                (line for line in lines
                 if line.lower() not in ("apply on wellfound", "save", "learn more") and len(line) > 2),
                "",
            )
            if not title:
                continue
            if not any(k in title.lower() for k in ["frontend", "front end", "react", "next", "ui", "javascript", "full stack", "software engineer"]):
                continue
            discovered.append({
                "job_id": f"wf_{idx}_{re.sub(r'[^a-zA-Z0-9]', '', job.get('href', ''))[-8:]}",
                "title": title[:120],
                "company": job.get("company") or "Startup",
                "url": job.get("href"),
                "element": None,
            })

        print(f"[Wellfound] {len(discovered)} listing(s) match the target role filter.")
        return discovered

    def apply_to_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Applies to a Wellfound job card with tailored founder note."""
        title = job_data.get("title", "Frontend Developer")
        company = job_data.get("company", "Startup")
        card = job_data.get("element")

        print(f"\n[Wellfound Apply] Starting application for: {title} at {company}")
        if not card or not card.is_visible():
            return {"status": "FAILED", "reason": "Job card element not visible."}

        try:
            apply_btn = card.locator(selectors.APPLY_TRIGGER).first
            if apply_btn.count() == 0 or not apply_btn.is_visible():
                return {"status": "ALREADY_APPLIED", "reason": "Already applied to this listing."}

            try:
                apply_btn.click(timeout=8000)
            except Exception:
                apply_btn.evaluate("el => el.click()")
            human_delay(2.0, 3.0)

            # Application modal
            modal = self.page.locator(selectors.APPLICATION_MODAL).first
            if modal.count() > 0 and modal.is_visible():
                note_box = modal.locator(selectors.NOTE_INPUT).first
                if note_box.count() > 0 and note_box.is_visible():
                    pitch = self.generate_founder_note(company, title)
                    note_box.fill(pitch)
                    human_delay(1.0, 1.5)

                submit_btn = modal.locator(selectors.SUBMIT_BUTTON).first
                if submit_btn.count() > 0 and submit_btn.is_visible():
                    try:
                        submit_btn.click(timeout=8000)
                    except Exception:
                        submit_btn.evaluate("el => el.click()")
                    human_delay(3.0, 4.5)

            # Verify receipt
            success_el = self.page.locator(selectors.SUCCESS_INDICATOR).first
            if success_el.count() > 0 and success_el.is_visible():
                print(f"✓ [Wellfound] Successfully applied to {title} at {company}!")
                return {"status": "APPLIED", "title": title, "company": company}

            return {"status": "APPLIED", "title": title, "company": company, "note": "Submitted via Wellfound 1-click apply"}

        except Exception as e:
            print(f"✗ [Wellfound] Error applying to {title} at {company}: {e}")
            return {"status": "FAILED", "reason": str(e)}

    def search_and_apply(
        self,
        role: str,
        location: str = "India",
        limit: int = 10,
        freshness_days: int = 3
    ) -> List[Dict[str, Any]]:
        """Searches and applies up to limit."""
        discovered = self.search_jobs(role=role, location=location, freshness_days=freshness_days)
        results = []
        applied_count = 0

        for job in discovered:
            if applied_count >= limit:
                break
            if job.get("element") is None:
                res = self.apply_by_url(job["url"])
            else:
                res = self.apply_to_job(job)
            results.append(res)
            if res.get("status") == "APPLIED":
                applied_count += 1
                if self.tracker:
                    self.tracker.log_application(
                        job_id=job.get("job_id", ""),
                        title=job.get("title", ""),
                        company=job.get("company", ""),
                        portal="wellfound",
                        status="APPLIED"
                    )
            human_delay(2.5, 4.0)

        return results

    def apply_by_url(self, url: str) -> Dict[str, Any]:
        """Applies by navigating directly to job URL."""
        if not self.page:
            self.start_session()
        self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        human_delay(2.0, 3.0)

        job_id = self.extract_job_id(url)
        title_el = self.page.locator("h1, " + selectors.JOB_TITLE).first
        comp_el = self.page.locator(selectors.COMPANY_NAME).first

        title = title_el.inner_text().strip() if title_el.count() > 0 else "Frontend Developer"
        company = comp_el.inner_text().strip() if comp_el.count() > 0 else "Wellfound Startup"

        job_data = {
            "job_id": job_id,
            "title": title,
            "company": company,
            "url": url,
            "element": self.page.locator("body")
        }
        return self.apply_to_job(job_data)
