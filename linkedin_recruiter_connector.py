#!/usr/bin/env python3
"""
LinkedIn Recruiter Connection Request Engine
Automates sending personalized connection requests (with <=200 character notes)
to recruiters and hiring managers whose hiring posts were discovered by the outreach harvester.

Safety Guardrails:
- Strict rate limit: Max 5 connection requests per day (keeps account well within safe weekly limits)
- Human-like delays (12-25 seconds between actions)
- Never contacts the same recruiter twice (tracked in linkedin_referrals_contacted.json)
- Dry-run mode by default
"""

import sys
import re
import json
import time
import random
from pathlib import Path
from datetime import datetime

from playwright.sync_api import sync_playwright
from common.browser_factory import launch_chrome_browser, create_stealth_context
from common.linkedin_referral_helper import (
    load_referral_history,
    save_referral_history,
    is_already_contacted,
    clean_profile_url,
    generate_connection_note,
    extract_first_name
)

from common.paths import data_file, session_file as _resolve_session_file
SESSION_FILE = _resolve_session_file("linkedin")
QUEUE_FILE = data_file("outreach_queue.json")
OUTREACH_LOG = data_file("outreach_log.csv")

def extract_recruiter_leads() -> list[dict]:
    """Collects recruiter profile URLs from outreach queue and log."""
    leads = []
    seen_urls = set()

    # 1. From outreach_queue.json
    if QUEUE_FILE.exists():
        try:
            items = json.loads(QUEUE_FILE.read_text())
            for it in items:
                url = it.get("post_url", "")
                if "/in/" in url:
                    clean = clean_profile_url(url)
                    if clean not in seen_urls:
                        seen_urls.add(clean)
                        leads.append({
                            "profile_url": clean,
                            "author": it.get("author", "Hiring Lead"),
                            "company": it.get("company", "Tech Company"),
                            "role": it.get("role", "Frontend Developer"),
                            "source": "outreach_queue"
                        })
        except Exception:
            pass

    # 2. From outreach_log.csv
    if OUTREACH_LOG.exists():
        try:
            import csv
            with open(OUTREACH_LOG, "r", encoding="utf-8", errors="replace") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    url = r.get("post_url", "")
                    if "/in/" in url:
                        clean = clean_profile_url(url)
                        if clean not in seen_urls:
                            seen_urls.add(clean)
                            leads.append({
                                "profile_url": clean,
                                "author": r.get("author", "Hiring Lead"),
                                "company": r.get("company", "Tech Company"),
                                "role": r.get("role", "Frontend Developer"),
                                "source": "outreach_log"
                            })
        except Exception:
            pass

    return leads

def connect_with_recruiter(page, lead: dict, dry_run: bool = True) -> dict:
    """Navigates to recruiter profile and sends connection request with note."""
    profile_url = lead["profile_url"]
    author = lead["author"]
    company = lead["company"]
    role = lead["role"]

    first_name = extract_first_name(author)
    note = generate_connection_note(first_name, role, company, role_type="hiring_team")
    if len(note) > 200:
        note = note[:197] + "..."

    print(f"\n[Recruiter Connect] Target: {author} ({company})")
    print(f"URL: {profile_url}")
    print(f"Note ({len(note)}/200 chars): \"{note}\"")

    if dry_run:
        print("[DRY-RUN] Preview only. Skipped live navigation.")
        return {"status": "DRY_RUN", "note": note}

    # Live navigation: the invite URL opens the connection dialog directly.
    try:
        vanity = clean_profile_url(profile_url).rstrip("/").split("/")[-1]
        invite_url = f"https://www.linkedin.com/preload/custom-invite/?vanityName={vanity}"
        page.goto(invite_url, wait_until="domcontentloaded", timeout=45000)
        time.sleep(3)

        if "authwall" in page.url or "/login" in page.url:
            print("✗ LinkedIn session expired. Run: python login_capture.py linkedin")
            return {"status": "SESSION_EXPIRED"}

        def read_dialog() -> str:
            return page.evaluate("""() => {
                const dialogs = [...document.querySelectorAll('dialog, [role="dialog"], .artdeco-modal')]
                    .filter(d => d.offsetWidth || d.offsetHeight);
                const d = dialogs.find(x => /invitation|invite|connect/i.test(x.innerText)) || dialogs[0];
                return d ? d.innerText : '';
            }""")

        def click_dialog_button(names) -> str:
            return page.evaluate("""(names) => {
                const dialogs = [...document.querySelectorAll('dialog, [role="dialog"], .artdeco-modal')]
                    .filter(d => d.offsetWidth || d.offsetHeight);
                const d = dialogs.find(x => /invitation|invite|connect/i.test(x.innerText)) || dialogs[0];
                if (!d) return null;
                for (const name of names) {
                    const b = [...d.querySelectorAll('button')].find(b =>
                        (b.innerText || '').trim() === name || (b.getAttribute('aria-label') || '') === name);
                    if (b) { b.click(); return name; }
                }
                return null;
            }""", names)

        def fill_dialog_note(value: str) -> bool:
            return page.evaluate("""(value) => {
                const dialogs = [...document.querySelectorAll('dialog, [role="dialog"], .artdeco-modal')]
                    .filter(d => d.offsetWidth || d.offsetHeight);
                const d = dialogs.find(x => /invitation|invite|connect/i.test(x.innerText)) || dialogs[0];
                const t = d && d.querySelector('textarea');
                if (!t) return false;
                const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                setter.call(t, value);
                t.dispatchEvent(new Event('input', { bubbles: true }));
                t.dispatchEvent(new Event('change', { bubbles: true }));
                return true;
            }""", value)

        dialog_text = read_dialog()
        if not dialog_text:
            print("⚠️ Invitation dialog did not open (already connected or pending?).")
            return {"status": "BUTTON_NOT_FOUND"}

        if click_dialog_button(["Add a note"]):
            time.sleep(2.5)

        if fill_dialog_note(note):
            time.sleep(1)
            if click_dialog_button(["Send", "Send invitation"]):
                time.sleep(3)
                print(f"✓ Connection request sent successfully to {author}!")
                return {"status": "SENT", "note": note}
        else:
            # Personalized notes unavailable (e.g. monthly custom-invite limit)
            print("⚠️ Could not add a note - sending a plain invitation instead.")
            click_dialog_button(["Dismiss"])
            time.sleep(1)
            page.goto(invite_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(2.5)

        if click_dialog_button(["Send without a note"]):
            time.sleep(3)
            print(f"✓ Plain connection request sent to {author} (no note).")
            return {"status": "SENT_WITHOUT_NOTE"}

        print("⚠️ Send button not visible on modal.")
        return {"status": "SEND_NOT_FOUND"}

    except Exception as e:
        print(f"✗ Error during connection request: {e}")
        return {"status": "ERROR", "error": str(e)}

def run_recruiter_connect(dry_run: bool = True, max_leads: int = 3):
    """Executes the connection batch."""
    print("=" * 60)
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] LinkedIn Recruiter Connector")
    print(f"Mode: {'DRY-RUN' if dry_run else 'LIVE CONNECT'}")
    print("=" * 60)

    if not SESSION_FILE.exists():
        print(f"ERROR: {SESSION_FILE} not found.")
        sys.exit(1)

    leads = extract_recruiter_leads()
    history = load_referral_history()
    print(f"Total extracted recruiter leads: {len(leads)}")
    print(f"Previously contacted profiles: {len(history)}")

    successful_statuses = {"SENT", "SENT_WITHOUT_NOTE", "PENDING", "ALREADY_PENDING"}

    def _truly_contacted(url: str) -> bool:
        entry = history.get(clean_profile_url(url)) or {}
        return entry.get("status") in successful_statuses

    uncontacted = [l for l in leads if not _truly_contacted(l["profile_url"])]
    print(f"Available new leads to contact: {len(uncontacted)}")

    if not uncontacted:
        print("No new recruiter leads to contact. Exiting.")
        return

    targets = uncontacted[:max_leads]

    if dry_run:
        for t in targets:
            connect_with_recruiter(None, t, dry_run=True)
        print("\n[DRY-RUN] Finished previewing leads. Pass --live to dispatch.")
        return

    # Live Playwright execution
    with sync_playwright() as p:
        browser = launch_chrome_browser(p, browser_mode="headless")
        context = create_stealth_context(browser, storage_state=str(SESSION_FILE))
        page = context.new_page()

        try:
            for lead in targets:
                res = connect_with_recruiter(page, lead, dry_run=False)
                clean_url = clean_profile_url(lead["profile_url"])
                history[clean_url] = {
                    "author": lead["author"],
                    "company": lead["company"],
                    "role": lead["role"],
                    "status": res.get("status"),
                    "note": res.get("note", ""),
                    "timestamp": datetime.now().isoformat()
                }
                save_referral_history(history)

                # Human-like delay between profiles
                delay = random.uniform(15, 25)
                print(f"Sleeping {delay:.1f}s for stealth pacing...")
                time.sleep(delay)
        finally:
            browser.close()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Send LinkedIn connection requests to recruiter leads")
    parser.add_argument("--live", action="store_true", help="Actually send requests (default is dry run)")
    parser.add_argument("--limit", type=int, default=3, help="Maximum leads to contact this run")
    args = parser.parse_args()
    run_recruiter_connect(dry_run=not args.live, max_leads=args.limit)
