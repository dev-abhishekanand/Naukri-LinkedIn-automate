"""
LinkedIn Easy Apply. Requires session_linkedin.json from login_capture.py.

LinkedIn's automation detection is meaningfully tighter than Naukri's — keep
pace_seconds_between_actions generous, and expect this to need more manual
babysitting than the Naukri script. Stop instantly on any CAPTCHA, login
prompt, or "you've reached the Easy Apply limit" message.

Usage:
    python linkedin_apply.py
"""
import os
import sys
import argparse
import csv
import time
import re
import html
import urllib.parse
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
from common.browser_factory import launch_chrome_browser, create_stealth_context

from common.profile import Profile
from common import llm
from common.linkedin_referral_helper import (
    extract_people_from_job_page,
    send_referral_outreach,
    is_already_contacted,
)
from google_sheets_logger import append_applied_job, append_external_job, external_job_url_exists


class SkipJob(Exception):
    pass


def parse_linkedin_guest_cards(search_html: str) -> list:
    """Parses job cards from LinkedIn's guest job-search HTML fragment.

    The logged-in jobs UI uses obfuscated markup that changes constantly; the
    guest endpoint returns stable ``base-search-card`` markup instead.
    """
    cards = []
    for block in re.findall(r"<li>(.*?)</li>", search_html or "", re.S):
        href_match = re.search(r'href="(https://[^"]*?/jobs/view/[^"?]+)', block)
        if not href_match:
            continue
        title_match = re.search(r"base-search-card__title[^>]*>\s*([^<]+)", block)
        company_match = re.search(r"base-search-card__subtitle[^>]*>\s*(?:<a[^>]*>)?\s*([^<]+)", block)
        location_match = re.search(r"job-search-card__location[^>]*>\s*([^<]+)", block)
        cards.append({
            "title": html.unescape(title_match.group(1)).strip() if title_match else "",
            "company": html.unescape(company_match.group(1)).strip() if company_match else "",
            "location": html.unescape(location_match.group(1)).strip() if location_match else "",
            "href": href_match.group(1),
        })

    seen = set()
    unique = []
    for card in cards:
        if card["href"] not in seen:
            seen.add(card["href"])
            unique.append(card)
    return unique


def close_modal(page):
    try:
        dismiss_btn = page.locator('button[aria-label="Dismiss"], button[data-test-modal-close-btn]').first
        if dismiss_btn.is_visible():
            dismiss_btn.click()
            time.sleep(1)
        else:
            page.keyboard.press("Escape")
            time.sleep(1)
        discard_btn = page.locator('button[data-control-name="discard_application_confirm_btn"], button:has-text("Discard")').first
        if discard_btn.is_visible():
            discard_btn.click()
            time.sleep(1)
    except Exception:
        pass


from common.paths import data_file, session_file as _resolve_session_file
SESSION_FILE = str(_resolve_session_file("linkedin"))
LOG_FILE = data_file("linkedin_applications_log.csv")
EXTERNAL_LOG_FILE = data_file("linkedin_external_jobs.csv")

STOP_PHRASES = [
    "easy apply limit", "unusual activity", "verify it's you",
    "captcha", "security verification", "we've restricted",
]


def log_row(row: list):
    new_file = not Path(LOG_FILE).exists()
    with open(LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["timestamp", "source", "title", "company", "status", "reason"])
        w.writerow(row)


def log_unapplied_job(card: dict, reason: str):
    """Logs any job not applied via Easy Apply to external_jobs.csv and Google Sheets."""
    new_file = not Path(EXTERNAL_LOG_FILE).exists() or Path(EXTERNAL_LOG_FILE).stat().st_size == 0
    with open(EXTERNAL_LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow([
                "timestamp", "platform", "job_id", "title", "company",
                "location", "experience", "job_url", "status", "notes"
            ])
        w.writerow([
            datetime.now().isoformat(),
            "linkedin",
            card.get("jobId", ""),
            card.get("title", ""),
            card.get("company", ""),
            card.get("location", ""),
            card.get("exp", ""),
            card.get("href", ""),
            "PENDING",
            reason,
        ])

    job_url = card.get("href", "")
    try:
        if job_url and external_job_url_exists(job_url):
            print(f"Google Sheets: Job already in tracker ({job_url})")
            return

        append_external_job({
            "discovered_at": datetime.now().isoformat(),
            "platform": "linkedin",
            "jobId": card.get("jobId", ""),
            "title": card.get("title", ""),
            "company": card.get("company", ""),
            "location": card.get("location", ""),
            "exp": card.get("exp", ""),
            "href": job_url,
            "status": "PENDING",
            "notes": reason,
            "tailored_resume_path": card.get("tailored_resume_path", ""),
        })
        print(f"Google Sheets: unapplied LinkedIn job logged ({card.get('title')} @ {card.get('company')})")
    except Exception as e:
        print(f"Google Sheets logging failed: {e}")


def log_applied_job(card: dict):
    """Logs successfully applied LinkedIn Easy Apply jobs to Google Sheets."""
    try:
        append_applied_job({
            "discovered_at": datetime.now().isoformat(),
            "platform": "linkedin",
            "jobId": card.get("jobId", ""),
            "title": card.get("title", ""),
            "company": card.get("company", ""),
            "location": card.get("location", ""),
            "exp": card.get("exp", ""),
            "href": card.get("href", ""),
            "notes": "Applied via LinkedIn Easy Apply",
        })
        print(f"Google Sheets: applied LinkedIn job logged ({card.get('title')} @ {card.get('company')})")
    except Exception as e:
        print(f"Google Sheets logging failed: {e}")


def extract_linkedin_job_details(page, card: dict) -> dict:
    details = dict(card)
    try:
        page_info = page.evaluate("""
            () => {
                const title = document.querySelector('h1, .job-details-jobs-unified-top-card__job-title, .jobs-unified-top-card__job-title')?.innerText?.trim();
                const company = document.querySelector('.job-details-jobs-unified-top-card__company-name, .jobs-unified-top-card__company-name, .topcard__org-name-link')?.innerText?.trim();
                const location = document.querySelector('.job-details-jobs-unified-top-card__bullet, .jobs-unified-top-card__bullet, .topcard__flavor--bullet')?.innerText?.trim();
                return { title, company, location };
            }
        """)
        if page_info and page_info.get("title"):
            details["title"] = page_info["title"]
        if page_info and page_info.get("company"):
            details["company"] = page_info["company"]
        if page_info and page_info.get("location"):
            details["location"] = page_info["location"]
    except Exception:
        pass

    if not details.get("jobId"):
        match = re.search(r'/jobs/view/(\d+)', details.get("href", ""))
        details["jobId"] = match.group(1) if match else ""

    return details


def page_has_stop_signal(page) -> str | None:
    text = page.inner_text("body").lower()
    for phrase in STOP_PHRASES:
        if phrase in text:
            return phrase
    if "/checkpoint/" in page.url or "/login" in page.url:
        return "session expired / checkpoint challenge"
    return None


def describe_modal(page) -> dict:

    return page.evaluate("""
        () => {
            const modal = document.querySelector(
                '.jobs-easy-apply-modal, [role="dialog"], .artdeco-modal, dialog'
            ) || document.body;

            const out = {
                heading: modal.querySelector('h2')?.innerText,
                fields: [],
                buttons: [],
                buttonDetails: []
            };

            modal.querySelectorAll('input, textarea, select').forEach(el => {
                if (el.type === 'hidden') return;

                let label = '';

                if (el.id) {
                    const lbl = document.querySelector(`label[for="${el.id}"]`);
                    if (lbl) label = lbl.innerText.trim();
                }
                if (!label && el.closest('label')) {
                    label = el.closest('label').innerText.trim();
                }

                const container = el.closest('[data-test-form-element], .fb-dash-form-element, fieldset');

                const options = el.tagName === 'SELECT'
                    ? [...el.options].map(o => ({text: (o.text || '').trim(), value: o.value, selected: o.selected}))
                    : [];

                out.fields.push({
                    tag: el.tagName,
                    type: el.type || '',
                    id: el.id,
                    name: el.name || '',
                    placeholder: el.placeholder || '',
                    ariaLabel: el.getAttribute('aria-label') || '',
                    label,
                    question: container ? (container.innerText || '').trim().slice(0, 200) : '',
                    options,
                    value: el.value,
                    checked: el.checked,
                    required: Boolean(el.required) || el.getAttribute('aria-required') === 'true'
                });
            });

            modal.querySelectorAll('button').forEach(b => {
                const t = b.innerText.trim();
                if (t) {
                    out.buttons.push(t);
                    out.buttonDetails.push({
                        text: t,
                        disabled: Boolean(b.disabled) || b.getAttribute('aria-disabled') === 'true'
                    });
                }
            });

            return out;
        }
    """)


def fill_text_field(page, field_id: str, text: str):
    page.evaluate(
        """([id, text]) => {
            const el = document.getElementById(id);
            if (!el) return false;
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            setter.call(el, text);
            el.dispatchEvent(new Event('input', {bubbles: true}));
            el.dispatchEvent(new Event('change', {bubbles: true}));
            return true;
        }""",
        [field_id, text],
    )


def fill_form_step(page, profile: Profile, job_context: str):
    from core.question_solver import QuestionSolver

    solver = QuestionSolver(profile)
    answers = profile.answer_library()
    state = describe_modal(page)
    if state.get("error"):
        time.sleep(1.5)
        state = describe_modal(page)

    for field in state.get("fields", []):
        label = (
            field.get("label")
            or field.get("ariaLabel")
            or field.get("placeholder")
            or field.get("question")
            or ""
        ).lower()

        options = field.get("options") or []
        if field["tag"] == "SELECT":
            selected = next((o for o in options if o.get("selected")), None)
            if selected and (selected.get("text") or "").lower() not in ("", "select an option", "please select"):
                continue
        elif field.get("value"):
            continue
        if not label:
            continue

        # 1. Profile facts first (numeric-aware): CTC, notice days, years, relocation...
        answer = None
        if "ctc" in label or "salary" in label:
            if "current" in label or "curr" in label:
                answer = str(profile.data.get("current_ctc_lpa", 7.0))
            elif "expected" in label or "exp" in label:
                answer = str(profile.data.get("expected_ctc_lpa", 12.0))
        if not answer:
            answer = solver.resolve_direct_answer(label)

        # 2. Answer-library fallback
        if not answer:
            for key, val in answers.items():
                if key.replace("_", " ") in label:
                    answer = str(val)
                    break

        # 3. Selects: pick the option matching the answer
        if field["tag"] == "SELECT":
            if not answer or not options:
                continue
            match = next(
                (o for o in options
                 if answer.lower() in (o.get("text") or "").lower()
                 or (o.get("text") or "").lower() in answer.lower()),
                None,
            )
            if match and match.get("value") != field.get("value"):
                try:
                    page.select_option(f"#{field['id']}", value=match["value"])
                except Exception:
                    pass
            continue

        # 4. Text inputs
        if answer:
            fill_text_field(page, field["id"], str(answer))
        elif field["tag"] in ("INPUT", "TEXTAREA") and field["type"] in ("text", "tel", "email", ""):
            draft = llm.draft_answer(label, profile.data, job_context)
            if draft.startswith("[NEEDS_HUMAN_INPUT"):
                raise SkipJob(f"profile gap on '{label}': {draft}")
            fill_text_field(page, field["id"], draft)


def js_click_dialog_button(page, text: str) -> bool:
    """Clicks a dialog button through the DOM, bypassing overlays that intercept mouse events."""
    return page.evaluate(
        """(text) => {
            const dialog = document.querySelector('dialog, [role="dialog"], .artdeco-modal, .jobs-easy-apply-modal');
            if (!dialog) return false;
            const button = [...dialog.querySelectorAll('button')].find(b => b.innerText.trim() === text);
            if (!button) return false;
            button.click();
            return true;
        }""",
        text,
    )


def answer_radio_groups(page, profile: Profile):
    """Answers required yes/no radio groups in the Easy Apply dialog."""
    groups = page.evaluate("""() => {
        const dialog = document.querySelector('dialog, [role="dialog"], .artdeco-modal');
        if (!dialog) return [];
        const byName = {};
        [...dialog.querySelectorAll('input[type="radio"]')].forEach(r => {
            const key = r.name || r.id;
            (byName[key] = byName[key] || []).push({
                id: r.id, checked: r.checked,
                label: (r.closest('label')?.innerText || r.getAttribute('aria-label') || '').trim(),
                value: r.value
            });
        });
        return Object.entries(byName).map(([name, options]) => ({name, options}));
    }""")
    for group in groups:
        if any(option["checked"] for option in group["options"]):
            continue
        question = " ".join(option["label"] for option in group["options"]).lower()
        answer = "Yes" if any(
            word in question
            for word in ("comfortable", "willing", "authorized", "eligible", "available", "agree", "consent")
        ) else "No"
        chosen = next(
            (o for o in group["options"] if answer.lower() in (o["label"] or "").lower()),
            None,
        )
        if not chosen:
            chosen = group["options"][0]
        page.evaluate(
            "(id) => { const el = document.getElementById(id); if (el) el.click(); }",
            chosen["id"],
        )
        print(f"  radio answer: {question[:60]!r} -> {chosen['label'][:30]!r}")


def run_one_application(page, profile: Profile, job_title: str, company: str) -> bool:
    job_context = f"{job_title} at {company}"

    easy_apply = page.get_by_role("button", name="Easy Apply").first
    if not easy_apply.is_visible():
        return False
    dialog_selector = 'dialog, .jobs-easy-apply-modal, [role="dialog"], .artdeco-modal'
    easy_apply.click()
    try:
        page.wait_for_selector(dialog_selector, timeout=20000)
    except PWTimeout:
        print("WARN: Easy Apply dialog did not appear, retrying the click once...")
        easy_apply.click()
        try:
            page.wait_for_selector(dialog_selector, timeout=20000)
        except PWTimeout:
            print("WARN: Easy Apply dialog still did not appear")
    time.sleep(1.5)

    print("AFTER EASY APPLY CLICK:")
    print("URL:", page.url)
    print("TITLE:", page.title())
    print("EASY APPLY VISIBLE:", page.get_by_role("button", name="Easy Apply").first.is_visible())
    print("SUBMIT VISIBLE:", page.get_by_role("button", name="Submit application").first.is_visible())
    print("REVIEW VISIBLE:", page.get_by_role("button", name="Review").first.is_visible())

    last_signature = None
    same_state_count = 0
    for step_no in range(12):  # hard cap on steps per application
        stop = page_has_stop_signal(page)
        if stop:
            raise RuntimeError(f"stop signal mid-application: {stop}")

        # Submit can render outside the dialog between steps, so check globally.
        submit_btn = page.get_by_role("button", name="Submit application")
        if submit_btn.count() > 0 and submit_btn.first.is_visible():
            print("--- Review before submit ---")
            print(page.locator("body").inner_text()[:800])
            page.evaluate("""() => {
                const b = [...document.querySelectorAll('button')].find(x =>
                    /submit application/i.test(x.innerText) || /submit application/i.test(x.getAttribute('aria-label') || ''));
                if (b) b.click();
            }""")
            time.sleep(3)
            page.evaluate("""() => {
                const b = [...document.querySelectorAll('button')].find(x => x.innerText.trim() === 'Done');
                if (b) b.click();
            }""")
            time.sleep(1)
            body_text = page.locator("body").inner_text().lower()
            dialog_gone = page.locator("dialog, [role='dialog'], .artdeco-modal").count() == 0
            if dialog_gone or "application was sent" in body_text or "your application was sent" in body_text:
                return True
            errors = page.locator(".artdeco-inline-feedback--error, [data-test-form-element-error-messages]").all_inner_texts()
            raise SkipJob(f"LinkedIn submission blocked: {', '.join(errors) if errors else 'no confirmation detected'}")

        state = describe_modal(page)
        buttons = state.get("buttons", [])
        errors = page.locator(".artdeco-inline-feedback--error, [data-test-form-element-error-messages]").all_inner_texts()
        print(
            f"[step {step_no + 1}] heading={state.get('heading')!r} buttons={state.get('buttonDetails')} "
            f"fields={[(f.get('label') or f.get('ariaLabel') or f.get('placeholder'), f.get('type'), (f.get('value') or '')[:20], f.get('required')) for f in state.get('fields', [])]} "
            f"errors={errors}"
        )

        if not buttons:
            time.sleep(2)
            state = describe_modal(page)
            buttons = state.get("buttons", [])
            if not buttons:
                raise SkipJob(f"no modal buttons found (url={page.url})")

        signature = (
            state.get("heading"),
            tuple(buttons),
            tuple((f.get("label"), f.get("value")) for f in state.get("fields", [])),
        )
        if signature == last_signature:
            same_state_count += 1
            if same_state_count >= 2:
                raise SkipJob("modal did not advance after repeated attempts")
        else:
            same_state_count = 0
            last_signature = signature

        fill_form_step(page, profile, job_context)
        answer_radio_groups(page, profile)
        time.sleep(0.8)

        action = "Review" if "Review" in buttons else ("Next" if "Next" in buttons else None)
        if not action:
            raise SkipJob(f"unrecognized modal state, buttons={buttons}")

        try:
            clicked = js_click_dialog_button(page, action)
            print(f"clicked {action}: {clicked}")
            if not clicked:
                page.get_by_role("button", name=action).last.click(timeout=8000)
        except Exception as exc:
            print(f"{action} click failed:", str(exc)[:150])

        # Wait for the next step (submit button or a changed dialog) before re-reading.
        for _ in range(12):
            time.sleep(1)
            next_submit = page.get_by_role("button", name="Submit application")
            if next_submit.count() > 0 and next_submit.first.is_visible():
                break
            if describe_modal(page).get("buttons", []) != buttons:
                break

    raise SkipJob("exceeded step cap without reaching submit")


def run(unattended: bool = False, referrals_only: bool = False, limit: int = None, role_filter: str = None, max_candidates: int = None):
    profile = Profile.load()
    if limit is not None:
        profile.data["stop_after_n_applications"] = max(0, int(limit))
    roles = profile.target_roles
    if role_filter:
        wanted = role_filter.lower().strip()
        roles = [r for r in roles if wanted in r.lower()] or [role_filter]
    candidates_attempted = 0
    if not Path(SESSION_FILE).exists():
        print(f"NOTICE: {SESSION_FILE} not found. Skipping LinkedIn run.")
        print("To enable LinkedIn Easy Apply, run: python login_capture.py linkedin")
        log_row([datetime.now(), "linkedin", "-", "-", "skipped", f"{SESSION_FILE} not found"])
        return

    is_unattended = unattended or os.environ.get("UNATTENDED") == "1" or not sys.stdin.isatty()
    if is_unattended:
        print("Running LinkedIn in UNATTENDED mode: any prompt requiring human input will automatically skip.")

    enable_referrals = profile.data.get("linkedin_referral_outreach", True)
    max_referrals = profile.data.get("linkedin_max_referrals_per_run", 5)
    referrals_sent = 0
    applied = 0

    with sync_playwright() as p:
        browser_mode = profile.data.get("browser_mode", "minimized")
        browser = launch_chrome_browser(p, browser_mode=browser_mode, slow_mo=0)
        context = create_stealth_context(browser, storage_state=SESSION_FILE)
        page = context.new_page()

        for role in roles:
            if applied >= profile.stop_after_n_applications and not referrals_only:
                break
            if max_candidates is not None and candidates_attempted >= max_candidates:
                break
            easy_apply_only = profile.data.get("linkedin_easy_apply_only", True) and not referrals_only
            easy_apply_filter = "&f_AL=true" if easy_apply_only else ""
            api_url = (
                "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
                + "?keywords=" + urllib.parse.quote(role)
                + "&location=India&geoId=102713980"
                + easy_apply_filter
                + "&f_TPR=r86400"  # posted in the last 24 hours
                + "&start=0"
            )
            print(f"\n--- Searching LinkedIn: {role} ---")
            try:
                response = context.request.get(api_url, timeout=45000)
                search_html = response.text() if response.ok else ""
            except Exception as e:
                err_str = str(e)
                if "ERR_INTERNET_DISCONNECTED" in err_str or "ERR_NAME_NOT_RESOLVED" in err_str:
                    print(f"FATAL: Internet disconnected during LinkedIn search: {e}")
                    try:
                        browser.close()
                    except Exception:
                        pass
                    sys.exit(2)
                print(f"  (search error for {role}: {e}, skipping role)")
                continue

            cards = parse_linkedin_guest_cards(search_html)

            print(f"Found {len(cards)} LinkedIn job candidates")
            for idx, card in enumerate(cards):
                print(f"Candidate {idx + 1}: {card.get('title')} | {card.get('href')}")

                if max_candidates is not None and candidates_attempted >= max_candidates:
                    break
                candidates_attempted += 1

                if applied >= profile.stop_after_n_applications and not referrals_only:
                    break
                try:
                    print(f"ATTEMPTING: {card.get('title')}")
                    page.goto(card["href"], wait_until="domcontentloaded", timeout=45000)
                    time.sleep(1.5)
                    card = extract_linkedin_job_details(page, card)

                    from location_filter import is_india_job
                    if not is_india_job(
                        location=card.get("location", ""),
                        title=card.get("title", ""),
                        company=card.get("company", ""),
                        url=card.get("href", ""),
                    ):
                        print(f"Skipping foreign / non-India job: {card.get('title')} @ {card.get('company')} ({card.get('location')})")
                        log_row([
                            datetime.now(),
                            "linkedin",
                            card.get("title"),
                            card.get("company"),
                            "skipped",
                            f"foreign location: {card.get('location')}",
                        ])
                        continue

                    # Uses the already-uploaded LinkedIn resume; no per-job tailoring.
                    tailored_resume_path = str((Path(__file__).resolve().parent / "Abhishek_Anand_Resume.pdf"))
                    card["tailored_resume_path"] = tailored_resume_path

                    success = False
                    if not referrals_only:
                        success = run_one_application(page, profile, card.get("title", ""), card.get("company", ""))
                        if success:
                            applied += 1
                            log_row([datetime.now(), "linkedin", card.get("title"),
                                      card.get("company"), "applied", ""])
                            print(f"Applied: {card.get('title')} @ {card.get('company')} ({applied} total)")
                            log_applied_job(card)
                        else:
                            close_modal(page)
                            reason = "no Easy Apply button (External company portal)"
                            log_row([datetime.now(), "linkedin", card.get("title"),
                                      card.get("company"), "skipped", reason])
                            print(f"Not applied via Easy Apply: {card.get('title')} @ {card.get('company')} — routing to Sheet1 & Apply Yourself")
                            log_unapplied_job(card, reason)
                            try:
                                from google_sheets_logger import append_apply_yourself_job
                                append_apply_yourself_job({
                                    "platform": "linkedin",
                                    "company": card.get("company", ""),
                                    "title": card.get("title", ""),
                                    "location": card.get("location", ""),
                                    "exp": card.get("exp", ""),
                                    "job_url": card.get("href", ""),
                                    "apply_url": card.get("href", ""),
                                    "tailored_resume_path": tailored_resume_path,
                                    "reason": "LinkedIn Easy Apply unavailable / External portal",
                                    "status": "PENDING_USER_APPLY"
                                })
                            except Exception as e:
                                print(f"  [Apply Yourself] Logging notice: {e}")

                    # --- REFERRAL OUTREACH & MESSAGING ---
                    # Check for hiring team, job poster, or company connections / alumni
                    if enable_referrals and referrals_sent < max_referrals:
                        try:
                            people = extract_people_from_job_page(page)
                            if people:
                                print(f"  [Referral] Found {len(people)} people associated with job ({card.get('title')} @ {card.get('company')})")
                            outreach_sent_for_job = False
                            for person in people:
                                if referrals_sent >= max_referrals:
                                    break
                                p_url = person.get("profile_url")
                                if p_url and not is_already_contacted(p_url):
                                    res = send_referral_outreach(
                                        page,
                                        person,
                                        card.get("title", ""),
                                        card.get("company", ""),
                                        job_url=card.get("href", ""),
                                        tailored_resume_path=tailored_resume_path,
                                    )
                                    if res.get("status") == "SENT":
                                        referrals_sent += 1
                                        outreach_sent_for_job = True
                                        time.sleep(2)
                                        # Return to job URL if navigated away
                                        if page.url != card.get("href"):
                                            try:
                                                page.goto(card["href"], wait_until="domcontentloaded", timeout=45000)
                                                time.sleep(1.5)
                                            except Exception:
                                                pass

                            # If referral outreach could not be sent (e.g. limit reached, InMail lock, or skipping)
                            # and job wasn't submitted natively, ensure it is safely queued in Apply Yourself
                            if not outreach_sent_for_job and not success and not referrals_only:
                                try:
                                    from google_sheets_logger import append_apply_yourself_job
                                    append_apply_yourself_job({
                                        "platform": "linkedin",
                                        "company": card.get("company", ""),
                                        "title": card.get("title", ""),
                                        "location": card.get("location", ""),
                                        "exp": card.get("exp", ""),
                                        "job_url": card.get("href", ""),
                                        "apply_url": card.get("href", ""),
                                        "tailored_resume_path": tailored_resume_path,
                                        "reason": "Referral outreach restricted / External portal application needed",
                                        "status": "PENDING_USER_APPLY"
                                    })
                                except Exception as e:
                                    print(f"  [Apply Yourself] Fallback logging notice: {e}")
                        except Exception as e:
                            print(f"  [Referral Notice] Error checking people: {e}")

                except SkipJob as e:
                    reason = f"Easy Apply skipped: {e}"
                    print(f"Skipping job: {e} — routing to Sheet1 & Apply Yourself")
                    close_modal(page)
                    log_row([datetime.now(), "linkedin", card.get("title"),
                              card.get("company"), "skipped", reason])
                    log_unapplied_job(card, reason)
                    try:
                        from google_sheets_logger import append_apply_yourself_job
                        append_apply_yourself_job({
                            "platform": "linkedin",
                            "company": card.get("company", ""),
                            "title": card.get("title", ""),
                            "location": card.get("location", ""),
                            "exp": card.get("exp", ""),
                            "job_url": card.get("href", ""),
                            "apply_url": card.get("href", ""),
                            "tailored_resume_path": card.get("tailored_resume_path", "Abhishek_Anand_Resume.docx"),
                            "reason": f"Easy Apply skipped: {e}",
                            "status": "PENDING_USER_APPLY"
                        })
                    except Exception as e:
                        print(f"  [Apply Yourself] Logging notice: {e}")
                    continue
                except RuntimeError as e:
                    print(f"STOPPING: {e}")
                    close_modal(page)
                    log_row([datetime.now(), "linkedin", card.get("title"),
                              card.get("company"), "stopped", str(e)])
                    browser.close()
                    return
                except Exception as e:
                    err_str = str(e)
                    print(f"WARN: Error processing LinkedIn job {card.get('title')}: {e}")
                    log_row([datetime.now(), "linkedin", card.get("title"),
                              card.get("company"), "error", err_str[:100]])
                    if "TargetClosedError" in err_str or "target page, context or browser has been closed" in err_str.lower():
                        print("Browser or target page was closed. Terminating LinkedIn run gracefully.")
                        break
                    try:
                        close_modal(page)
                    except Exception:
                        pass
                    continue

                time.sleep(profile.pace_seconds_between_actions)

        browser.close()

    print(
        f"\nDone. {applied} applications submitted, {referrals_sent} referral outreach requests sent this run. "
        f"See {LOG_FILE} and linkedin_referrals_contacted.json for full logs."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LinkedIn auto-apply and referral bot")
    parser.add_argument("--unattended", action="store_true", help="Run in unattended mode")
    parser.add_argument("--referrals-only", action="store_true", help="Run referral outreach only (skip Easy Apply)")
    parser.add_argument("--limit", type=int, default=None, help="Maximum applications this run (overrides the profile cap)")
    parser.add_argument("--role", default=None, help="Search only this target role (default: all)")
    parser.add_argument("--max-candidates", type=int, default=None, help="Stop after attempting this many job candidates")
    args = parser.parse_args()
    run(unattended=args.unattended, referrals_only=args.referrals_only, limit=args.limit, role_filter=args.role, max_candidates=args.max_candidates)
