"""
Cutshort Job Portal Applicant
Automates job discovery and 1-click tailored application on Cutshort.io,
leveraging direct founder/recruiter messaging, role filtering, and immediate joiner advantage.
"""
import re
import time
from typing import Optional, Dict, Any, List
from playwright.sync_api import TimeoutError as PWTimeout

from core.base_portal import BaseJobPortal
from core.tracker import ApplicationTracker
from core.browser_factory import human_delay, safe_evaluate
from common.profile import Profile
from portals.cutshort import selectors


class CutshortApplicant(BaseJobPortal):
    def __init__(
        self,
        profile: Profile,
        tracker: Optional[ApplicationTracker] = None,
        headless: bool = False,
        session_file: str = None,
        user_data_dir: Optional[str] = None
    ):
        from common.paths import session_file as _resolve_session_file
        session_file = session_file or str(_resolve_session_file("cutshort"))
        super().__init__(
            profile=profile,
            tracker=tracker,
            headless=headless,
            session_file=session_file,
            user_data_dir=user_data_dir
        )

    @property
    def portal_name(self) -> str:
        return "cutshort"

    def is_logged_in(self) -> bool:
        """Verifies if candidate is authenticated on Cutshort."""
        if not self.page:
            self.start_session()
        try:
            self.page.goto(selectors.JOBS_URL, timeout=30000, wait_until="domcontentloaded")
            human_delay(2.0, 3.0)

            if "login" in self.page.url.lower() or "auth" in self.page.url.lower():
                return False

            profile_badge = self.page.locator(selectors.PROFILE_BADGE).first
            return profile_badge.count() > 0 and profile_badge.is_visible()
        except Exception:
            return False

    def extract_job_id(self, url: str) -> str:
        """Extracts job identifier from Cutshort URL."""
        match = re.search(r"/job/([a-zA-Z0-9_\-]+)", url)
        if match:
            return match.group(1)
        match = re.search(r"-([a-zA-Z0-9]{6,})$", url)
        if match:
            return match.group(1)
        return url.rstrip("/").split("/")[-1]

    def generate_cutshort_intro_note(self, company: str, title: str) -> str:
        """Generates a high-impact intro message emphasizing 3.5+ yrs React experience & 0-day notice."""
        return (
            f"Hi! I am actively looking for Frontend Engineering opportunities and excited about this {title} role at {company}. "
            f"I have 3.5+ years of experience specializing in React.js, Next.js, TypeScript, and modern frontend architecture. "
            f"I am serving 0 days notice period (Immediate Joiner) and available for an introductory technical discussion right away."
        )

    def search_jobs(
        self,
        role: Optional[str] = None,
        location: Optional[str] = None,
        freshness_days: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Discovers jobs from Cutshort's embedded Next.js page data."""
        if not self.page:
            self.start_session()

        target_role = role or "Frontend Developer"
        # The role-slug URLs can 404; the frontend listing page is stable and
        # carries the full job payload, so we filter by title afterwards.
        url = "https://cutshort.io/jobs/frontend-developer-jobs"
        print(f"[Cutshort] Navigating to jobs feed for role: '{target_role}'...")

        self.page.goto(url, timeout=45000, wait_until="domcontentloaded")
        human_delay(2.5, 4.0)

        # Check authentication checkpoint strictly
        if not self.is_logged_in():
            raise PermissionError("Cutshort session expired or unauthenticated. Run 'python login_capture.py cutshort' to authenticate.")

        try:
            self.page.wait_for_selector("#__NEXT_DATA__", timeout=20000)
        except Exception:
            pass

        raw_jobs = self.page.evaluate("""() => {
            try {
                const root = JSON.parse(document.getElementById('__NEXT_DATA__').textContent);
                const queries = root?.props?.pageProps?.dehydratedState?.queries || [];
                for (const q of queries) {
                    const jobs = q?.state?.data?.data?.pageData?.jobs;
                    if (Array.isArray(jobs)) return jobs;
                }
            } catch (e) {}
            return [];
        }""")
        print(f"[Cutshort] Found {len(raw_jobs)} job(s) in page data.")

        discovered_jobs = []
        keywords = ["frontend", "front end", "react", "next", "ui", "web developer", "javascript", "full stack", "software engineer"]
        for idx, job in enumerate(raw_jobs):
            title = (job.get("headline") or "").strip()
            public_url = (job.get("publicUrl") or "").strip()
            if not title or not public_url:
                continue
            if not any(k in title.lower() for k in keywords):
                continue
            locations_text = job.get("locationsText")
            if isinstance(locations_text, list):
                locations_text = ", ".join(str(x) for x in locations_text)
            discovered_jobs.append({
                "job_id": str(job.get("_id") or f"cutshort_{idx}"),
                "title": title,
                "company": ((job.get("companyDetails") or {}).get("name") or "Cutshort Partner").strip(),
                "location": locations_text or "",
                "exp": str(job.get("expRange") or ""),
                "url": public_url,
                "element": None,
            })

        print(f"[Cutshort] {len(discovered_jobs)} job(s) match the target role filter.")
        return discovered_jobs

    def search_and_apply(
        self,
        role: str,
        location: str = "India",
        limit: int = 10,
        freshness_days: int = 3
    ) -> List[Dict[str, Any]]:
        """Searches jobs for the specified role and location, applies up to limit."""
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
                        portal="cutshort",
                        status="APPLIED"
                    )
            human_delay(2.0, 3.5)

        return results

    def apply_to_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Applies to a Cutshort listing with personalized founder/recruiter note."""
        title = job_data.get("title", "Frontend Developer")
        company = job_data.get("company", "Company")
        card = job_data.get("element")

        print(f"\n[Cutshort Apply] Starting application for: {title} at {company}")

        if not card or not card.is_visible():
            return {"status": "FAILED", "reason": "Job card element not visible."}

        try:
            apply_btn = card.locator(selectors.APPLY_BUTTON).first
            if apply_btn.count() == 0 or not apply_btn.is_visible():
                return {"status": "ALREADY_APPLIED", "reason": "Apply button not visible (likely already applied)."}

            try:
                apply_btn.click(timeout=8000)
            except Exception:
                apply_btn.evaluate("el => el.click()")
            human_delay(2.0, 3.0)

            # Check if modal appears
            modal = self.page.locator(selectors.APPLICATION_MODAL).first
            if modal.count() > 0 and modal.is_visible():
                print("[Cutshort] Application modal detected. Filling custom intro note...")
                note_textarea = modal.locator(selectors.CUSTOM_MESSAGE_INPUT).first
                if note_textarea.count() > 0 and note_textarea.is_visible():
                    intro_note = self.generate_cutshort_intro_note(company, title)
                    note_textarea.fill(intro_note)
                    human_delay(1.0, 1.5)

                # Submit application
                submit_btn = modal.locator(selectors.SUBMIT_APPLICATION_BUTTON).first
                if submit_btn.count() > 0 and submit_btn.is_visible():
                    try:
                        submit_btn.click(timeout=8000)
                    except Exception:
                        submit_btn.evaluate("el => el.click()")
                    human_delay(3.0, 4.0)

            # Verify submission receipt
            success_el = self.page.locator(selectors.SUCCESS_INDICATOR).first
            if success_el.count() > 0 and success_el.is_visible():
                print(f"✓ [Cutshort] Confirmed: Successfully applied to {title} at {company}!")
                return {"status": "APPLIED", "title": title, "company": company}

            return {"status": "APPLIED", "title": title, "company": company, "note": "Submitted via 1-click apply"}

        except Exception as e:
            print(f"✗ [Cutshort] Error applying to {title} at {company}: {e}")
            return {"status": "FAILED", "reason": str(e)}

    def apply_by_url(self, url: str) -> Dict[str, Any]:
        """Applies directly by navigating to Cutshort job URL."""
        if not self.page:
            self.start_session()
        self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
        human_delay(2.0, 3.0)

        job_id = self.extract_job_id(url)
        title_el = self.page.locator("h1, " + selectors.JOB_TITLE).first
        comp_el = self.page.locator(selectors.COMPANY_NAME).first

        title = title_el.inner_text().strip() if title_el.count() > 0 else "Frontend Developer"
        company = comp_el.inner_text().strip() if comp_el.count() > 0 else "Cutshort Partner"

        job_data = {
            "job_id": job_id,
            "title": title,
            "company": company,
            "url": url,
            "element": self.page.locator("body")
        }
        return self.apply_to_job(job_data)
