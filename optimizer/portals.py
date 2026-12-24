import re
import time
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

from .browser import answer_linkedin_modal, launch_context
from .config import (
    HIRIST_APPLIED_PATH,
    HIRIST_MANUAL_PATH,
    HIRIST_TRACKER_PATH,
    INSTAHYRE_APPLIED_PATH,
    INSTAHYRE_MANUAL_PATH,
    INSTAHYRE_TRACKER_PATH,
    LI_APPLIED_PATH,
    LI_MANUAL_PATH,
    LI_TRACKER_PATH,
    SCREENSHOTS_DIR,
    is_domain_match,
    is_exp_allowed,
    score_job,
)
from .storage import add_applied_job, add_manual_job, job_key, load_seen_history, log_portal_line, mark_seen, norm_url


def _plog(portal: str, msg: str):
    print(msg, flush=True)
    log_portal_line(portal, msg)


def auto_apply_linkedin(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 0,
    headless: bool = False,
) -> int:
    deadline = (time.time() + time_limit_minutes * 60) if time_limit_minutes and time_limit_minutes > 0 else float("inf")
    applied_count = 0
    seen_urls, seen_keys = load_seen_history([LI_APPLIED_PATH, LI_MANUAL_PATH])

    boolean_queries = [
        '("React" OR "Frontend" OR "Next.js" OR "TypeScript") NOT ("Java" OR ".NET" OR "Python" OR "Principal" OR "Staff")',
        '("React Developer" OR "Frontend Engineer" OR "UI Engineer") NOT ("Java" OR ".NET" OR "PHP" OR "Principal" OR "Staff")',
        '("JavaScript" OR "MERN" OR "Full Stack" OR "UI Developer") NOT ("Java" OR ".NET" OR "PHP" OR "Principal" OR "Staff")',
        '("React.js" OR "Redux" OR "Tailwind" OR "Web Developer") NOT ("Java" OR "Android" OR "iOS" OR "QA")',
        '("Software Engineer Frontend" OR "Next.js Developer" OR "TypeScript Developer") NOT ("Java" OR "Python" OR "QA")',
    ]
    search_locs = locations_override or ["India"]
    tpr_windows = [86400, 259200, 604800] if max_age_days <= 2 else [86400, max_age_days * 86400, 604800]
    card_sel = "[componentkey*='job'][role='button'], li[data-occludable-job-id], .job-card-container"

    _plog("linkedin", f"[linkedin-apply] Starting Easy Apply (24h-first freshness, target {max_apply}, locations={search_locs})...")
    with sync_playwright() as p:
        ctx = launch_context(p, "linkedin", headless=headless)
        page = ctx.new_page()
        page.set_default_timeout(6000)
        try:
            for tpr_sec in tpr_windows:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                for loc in search_locs:
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for bq in boolean_queries:
                        if applied_count >= max_apply or time.time() >= deadline:
                            break
                        for start_offset in (0, 25, 50, 75, 100, 125):
                            if applied_count >= max_apply or time.time() >= deadline:
                                break
                            wt = "&f_WT=2" if work_mode == "remote" else "&f_WT=3" if work_mode == "hybrid" else ""
                            search_url = (
                                f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(bq)}"
                                f"&location={quote_plus(loc.strip())}&f_TPR=r{tpr_sec}&f_AL=true&f_E=2%2C3%2C4&sortBy=DD&start={start_offset}{wt}"
                            )
                            _plog("linkedin", f"[linkedin-apply] Searching ({tpr_sec // 3600}h) in {loc} (p{start_offset // 25 + 1})...")
                            loaded = False
                            for _try in range(2):
                                try:
                                    page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                                    loaded = True
                                    break
                                except Exception:
                                    page.wait_for_timeout(1500)
                            if not loaded:
                                _plog("linkedin", f"[linkedin-apply] Navigation timeout on {loc} p{start_offset // 25 + 1}, skipping page.")
                                continue
                            try:
                                page.wait_for_selector(card_sel, timeout=12000)
                            except Exception:
                                _plog("linkedin", f"[linkedin-apply] No job cards rendered in '{loc}'.")
                                break

                            # Ensure Easy Apply filter pill is active if /jobs/search-results/ dropped f_AL=true
                            ea_pill = page.locator("button[aria-label*='Easy Apply filter'], button:has-text('Easy Apply')").first
                            if ea_pill.count() > 0 and ea_pill.is_visible():
                                try:
                                    ap = ea_pill.get_attribute("aria-pressed")
                                    ac = ea_pill.get_attribute("aria-checked")
                                    if ap != "true" and ac != "true":
                                        ea_pill.click()
                                        page.wait_for_timeout(1800)
                                except Exception:
                                    pass

                            for _ in range(4):
                                page.evaluate("""() => {
                                    document.querySelectorAll('div, ul').forEach(el => {
                                        if (el.scrollHeight > el.clientHeight + 100 && el.clientHeight > 200) {
                                            el.scrollTop += 600;
                                        }
                                    });
                                }""")
                                page.wait_for_timeout(400)

                            cards = page.locator(card_sel).all()
                            _plog("linkedin", f"[linkedin-apply] Found {len(cards)} jobs in '{loc}' (p{start_offset // 25 + 1}).")

                            for card in cards:
                                if applied_count >= max_apply or time.time() >= deadline:
                                    break
                                try:
                                    raw_lines = [ln.strip() for ln in card.inner_text().splitlines() if ln.strip()]
                                    lines = []
                                    for ln in raw_lines:
                                        cleaned = re.sub(r"^Selected,\s*", "", ln, flags=re.I)
                                        cleaned = re.sub(r"\s*\(Verified job\)\s*|\s*with verification\s*", "", cleaned, flags=re.I).strip()
                                        if not cleaned or cleaned.lower() in ("promoted", "easy apply", "viewed", "actively recruiting", "be an early applicant"):
                                            continue
                                        if not lines or lines[-1].lower() != cleaned.lower():
                                            lines.append(cleaned)
                                    title = lines[0] if lines else "LinkedIn Job"
                                    company = next((ln for ln in lines[1:] if ln.lower() != title.lower()), "Company")

                                    key = job_key(title, company)
                                    if key in seen_keys or not is_domain_match(title):
                                        continue

                                    card.scroll_into_view_if_needed()
                                    card.click()
                                    page.wait_for_timeout(1500)
                                except Exception:
                                    continue

                                m = re.search(r"currentJobId=(\d+)", page.url) if "currentJobId=" in page.url else None
                                job_id = m.group(1) if m else ""
                                href = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else page.url

                                clean_href = norm_url(href)
                                if clean_href in seen_urls:
                                    continue
                                seen_urls.add(clean_href)
                                seen_keys.add(key)

                                desc_el = page.locator("main").first
                                desc_text = desc_el.inner_text() if desc_el.count() > 0 else " ".join(lines)
                                if not is_exp_allowed(desc_text, 6):
                                    _plog("linkedin", f"[linkedin-apply] Skipped (exp > 6y): {title}")
                                    continue

                                score = score_job(title, desc_text, profile)
                                if score < 3:
                                    mark_seen(href, title, company)
                                    add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                    _plog("linkedin", f"[linkedin-apply] Low match ({score}/5 ★) -> Manual Apply: {title}")
                                    continue

                                easy_btn = page.locator(
                                    "button[aria-label='Easy Apply to this job'], "
                                    "main button.jobs-apply-button, "
                                    "main button[aria-label*='Easy Apply']:not([aria-label*='filter'])"
                                ).first
                                if easy_btn.count() == 0 or not easy_btn.is_visible():
                                    mark_seen(href, title, company)
                                    add_manual_job(title, company, href, f"<={max_age_days}d", "External / No Easy Apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                    _plog("linkedin", f"[linkedin-apply] Saved to Apply Yourself ({score}/5 ★): {title} ({company})")
                                    continue

                                try:
                                    easy_btn.click(timeout=5000)
                                    page.wait_for_timeout(1200)
                                    submitted = False
                                    for _ in range(10):
                                        answer_linkedin_modal(page, profile)
                                        submit_btn = page.locator("button[aria-label='Submit application'], button:visible:has-text('Submit application')").first
                                        if submit_btn.count() > 0 and submit_btn.is_visible():
                                            submit_btn.click(timeout=5000)
                                            page.wait_for_timeout(1500)
                                            submitted = True
                                            break
                                        next_btn = page.locator(
                                            "button[aria-label='Continue to next step'], button[aria-label='Review your application'], button:visible:has-text('Next'), button:visible:has-text('Review')"
                                        ).first
                                        if next_btn.count() > 0 and next_btn.is_visible():
                                            next_btn.click(timeout=5000)
                                            page.wait_for_timeout(1000)
                                        else:
                                            break

                                    if submitted:
                                        applied_count += 1
                                        mark_seen(href, title, company)
                                        add_applied_job(title, company, href, f"<={max_age_days}d", score, LI_APPLIED_PATH, LI_TRACKER_PATH)
                                        _plog("linkedin", f"[linkedin-apply] ({applied_count}/{max_apply}) Easy Applied ({score}/5 ★): {title}")
                                    else:
                                        add_manual_job(title, company, href, f"<={max_age_days}d", "Easy Apply needs manual input", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
                                        _plog("linkedin", f"[linkedin-apply] Saved to Manual Apply ({score}/5 ★): {title} ({company})")
                                except Exception:
                                    add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, LI_MANUAL_PATH, LI_TRACKER_PATH)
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

            _plog("linkedin", f"[linkedin-apply] Done. Total applied: {applied_count}")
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
    time_limit_minutes: int = 0,
    headless: bool = False,
) -> int:
    deadline = (time.time() + time_limit_minutes * 60) if time_limit_minutes and time_limit_minutes > 0 else float("inf")
    applied_count = 0
    seen_urls, seen_keys = load_seen_history([INSTAHYRE_APPLIED_PATH, INSTAHYRE_MANUAL_PATH])

    _plog("instahyre", f"[instahyre-apply] Starting auto-apply (target {max_apply}, deep pagination)...")
    with sync_playwright() as p:
        ctx = launch_context(p, "instahyre", headless=headless)
        page = ctx.new_page()
        try:
            search_urls = [
                "https://www.instahyre.com/candidate/opportunities/?matching=true",
                "https://www.instahyre.com/candidate/opportunities/",
            ]
            for s_url in search_urls:
                if applied_count >= max_apply or time.time() >= deadline:
                    break
                page.goto(s_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3000)
                if "login" in page.url.lower():
                    _plog("instahyre", "[instahyre-apply] ERROR: Not logged in. Click Connect / Re-login on Instahyre first.")
                    return applied_count

                for batch in range(15):
                    if applied_count >= max_apply or time.time() >= deadline:
                        break
                    for _ in range(4):
                        page.evaluate("window.scrollBy(0, 900)")
                        page.wait_for_timeout(350)

                    cards = page.locator(".employer-block, .opportunity-card").all()
                    _plog("instahyre", f"[instahyre-apply] Batch {batch + 1}: Found {len(cards)} opportunities on Instahyre.")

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

                            key = job_key(title, company)
                            if key in seen_keys:
                                continue
                            seen_keys.add(key)
                            new_in_batch += 1

                            if not is_domain_match(title) or not is_exp_allowed(txt, 6):
                                continue

                            score = score_job(title, txt, profile)
                            if score < 3:
                                mark_seen(href, title, company)
                                add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH)
                                continue

                            view_btn = card.locator("button:has-text('View'), a:has-text('View')").first
                            if view_btn.count() > 0:
                                view_btn.scroll_into_view_if_needed()
                                view_btn.click()
                                page.wait_for_timeout(1800)
                            else:
                                card.click()
                                page.wait_for_timeout(1800)

                            apply_btn = page.locator(".modal:visible button:has-text('Apply'), .modal:visible [ng-click*='apply'], button:has-text('Apply'):visible").first
                            if apply_btn.count() > 0:
                                apply_btn.click()
                                page.wait_for_timeout(1500)
                                applied_count += 1
                                mark_seen(href, title, company)
                                add_applied_job(title, company, href, f"<={max_age_days}d", score, INSTAHYRE_APPLIED_PATH, INSTAHYRE_TRACKER_PATH)
                                _plog("instahyre", f"[instahyre-apply] ({applied_count}/{max_apply}) Applied ({score}/5 ★): {title} ({company})")
                            else:
                                add_manual_job(title, company, href, f"<={max_age_days}d", "Manual apply required", score, INSTAHYRE_MANUAL_PATH, INSTAHYRE_TRACKER_PATH)
                            close_btn = page.locator(".modal:visible button.close, .modal:visible [data-dismiss='modal'], button[aria-label='Close']:visible").first
                            if close_btn.count() > 0:
                                close_btn.click()
                            else:
                                page.keyboard.press("Escape")
                            page.wait_for_timeout(500)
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

            _plog("instahyre", f"[instahyre-apply] Done. Total applied: {applied_count}")
            return applied_count
        except Exception as exc:
            _plog("instahyre", f"[instahyre-apply] ERROR: {exc}")
            return applied_count
        finally:
            ctx.close()


def auto_apply_hirist(
    profile: dict,
    max_apply: int = 25,
    max_age_days: int = 2,
    locations_override: list[str] | None = None,
    work_mode: str = "",
    time_limit_minutes: int = 0,
    headless: bool = False,
) -> int:
    deadline = (time.time() + time_limit_minutes * 60) if time_limit_minutes and time_limit_minutes > 0 else float("inf")
    applied_count = 0
    seen_urls, seen_keys = load_seen_history([HIRIST_APPLIED_PATH, HIRIST_MANUAL_PATH])

    _plog("hirist", f"[hirist-apply] Starting auto-apply (posted <= {max_age_days} days, target {max_apply})...")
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

                        clean_href = norm_url(href)
                        key = job_key(title, company)
                        if clean_href in seen_urls or key in seen_keys:
                            continue
                        seen_urls.add(clean_href)
                        seen_keys.add(key)
                        mark_seen(href, title, company)

                        if not is_domain_match(title) or not is_exp_allowed(txt, 6):
                            continue

                        score = score_job(title, txt, profile)
                        if score < 3:
                            add_manual_job(title, company, href, f"<={max_age_days}d", f"Low match ({score}/5 ★)", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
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
                                add_applied_job(title, company, href, f"<={max_age_days}d", score, HIRIST_APPLIED_PATH, HIRIST_TRACKER_PATH)
                                print(f"[hirist-apply] ({applied_count}/{max_apply}) Applied ({score}/5 ★): {title}")
                            else:
                                add_manual_job(title, company, href, f"<={max_age_days}d", "Manual apply required", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
                        except Exception:
                            add_manual_job(title, company, href, f"<={max_age_days}d", "Could not auto-apply", score, HIRIST_MANUAL_PATH, HIRIST_TRACKER_PATH)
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
