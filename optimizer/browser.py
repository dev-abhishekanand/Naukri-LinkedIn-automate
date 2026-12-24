from playwright.sync_api import sync_playwright

from .config import SESSIONS_DIR
from .storage import add_pending_question, load_learned_answers


_WINDOW_POSITIONS = {
    "naukri": (30, 30),
    "naukri_abhishek_anand": (1020, 30),
    "linkedin": (30, 30),
    "instahyre": (1020, 30),
    "hirist": (30, 30),
}


def _window_args(portal: str) -> list[str]:
    """Offset headed browser windows per account so parallel runs open
    side-by-side on separate screens instead of stacking on one."""
    pos = _WINDOW_POSITIONS.get(portal)
    if pos is None:
        slots = [(30, 30), (640, 30), (1020, 30)]
        pos = slots[sum(ord(c) for c in portal) % len(slots)]
    return [f"--window-position={pos[0]},{pos[1]}", "--window-size=960,820"]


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
        args=["--disable-blink-features=AutomationControlled", *_window_args(portal)],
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


def _profile_str(profile: dict, *keys, default: str = "") -> str:
    for k in keys:
        v = profile.get(k)
        if v is not None and str(v).strip() != "" and str(v).strip() != "0 days":
            return str(v).strip()
        if v is not None and str(v).strip() == "0":
            return "0"
    return default


def find_naukri_apply_button(page):
    """Locate Naukri's own Apply button, preferring stable selectors."""
    for sel in (
        "#apply-button",
        "button.apply-button",
        'button:text-is("Apply")',
        "button:has-text('Apply')",
    ):
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                return loc
        except Exception:
            continue
    return None


def naukri_apply_confirmed(page):
    """Strict post-click confirmation. Returns (confirmed, reason).

    Deliberately does NOT treat the mere word "applied" anywhere in the
    page body as success (that produced false positives). Confirmation
    requires an explicit success message or the Apply button flipping to
    an "Applied" state.
    """
    for sel in (
        "text=/successfully applied/i",
        "text=/applied successfully/i",
        "text=/application submitted/i",
        "text=/application received/i",
    ):
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                try:
                    if loc.is_visible():
                        return True, "success_text"
                except Exception:
                    return True, "success_text"
        except Exception:
            continue
    btn = find_naukri_apply_button(page)
    if btn is not None:
        try:
            txt = (btn.inner_text() or "").strip().lower()
            if txt == "applied" or txt.startswith("applied"):
                return True, "button_applied"
        except Exception:
            pass
    return False, "not_confirmed"


def answer_naukri_questionnaire(job_page, profile: dict):
    drawer = job_page.locator(".chatbot_Drawer, .botItem, div[class*='chatbot']").first
    if drawer.count() == 0:
        return
    exp = (
        _profile_str(profile, "total_experience_years", "experience_years", default="")
        or "3.5"
    )
    notice = _profile_str(profile, "notice_period", default="")
    if not notice:
        days = profile.get("notice_period_days")
        notice = f"{days} days" if days is not None else "15 days"
    curr_ctc = _profile_str(profile, "current_ctc", "current_ctc_lpa", default="10")
    exp_ctc = _profile_str(profile, "expected_ctc", "expected_ctc_lpa", default="16")

    for _ in range(6):
        inp = job_page.locator(".chatbot_Drawer input:visible, .chatbot_Drawer textarea:visible").first
        if inp.count() == 0:
            # Handle radio/chip options inside Naukri chatbot drawer
            opt = job_page.locator(".chatbot_Drawer label:has-text('Yes'), .chatbot_Drawer .ssrc__radio-btn-container label, .chatbot_Drawer .chipsContainer button").first
            if opt.count() > 0:
                try:
                    opt.click()
                    job_page.wait_for_timeout(600)
                    save_btn = job_page.locator(".chatbot_Drawer button:has-text('Save'), .chatbot_Drawer .sendMsg").first
                    if save_btn.count() > 0:
                        save_btn.click()
                        job_page.wait_for_timeout(900)
                    continue
                except Exception:
                    pass
            break
        q_text = job_page.locator(".chatbot_Drawer").inner_text().lower()
        val = exp
        if "notice" in q_text or "last working" in q_text or "lwd" in q_text:
            val = notice
        elif "expected" in q_text or "ectc" in q_text:
            val = exp_ctc
        elif "current" in q_text or "ctc" in q_text or "salary" in q_text:
            val = curr_ctc
        elif "location" in q_text or "city" in q_text:
            val = "Bengaluru"
        inp.fill(val)
        job_page.wait_for_timeout(400)
        save_btn = job_page.locator(".chatbot_Drawer button:has-text('Save'), .chatbot_Drawer .sendMsg").first
        if save_btn.count() > 0:
            save_btn.click()
            job_page.wait_for_timeout(1000)
        else:
            inp.press("Enter")
            job_page.wait_for_timeout(1000)


def answer_linkedin_modal(page, profile: dict):
    learned = load_learned_answers()
    exp = str(profile.get("experience_years") or "3.8")
    notice = str(profile.get("notice_period") or "15")
    curr_ctc = str(profile.get("current_ctc") or "10")
    exp_ctc = str(profile.get("expected_ctc") or "16")

    dlg = page.locator("[role='dialog'], dialog, .jobs-easy-apply-modal").last
    if dlg.count() == 0:
        return
    inputs = dlg.locator(
        "input:visible:not([type='file']):not([type='radio']):not([type='checkbox']), textarea:visible"
    ).all()
    for inp in inputs:
        try:
            if (inp.input_value() or "").strip():
                continue
            inp_id = inp.get_attribute("id") or ""
            lbl = page.locator(f"label[for='{inp_id}']").first if inp_id else None
            q_text = (lbl.inner_text().strip() if (lbl and lbl.count() > 0) else (inp.get_attribute("aria-label") or inp.get_attribute("placeholder") or "")).strip()
            q_low = q_text.lower()

            ans = None
            for k, v in learned.items():
                if k.lower() in q_low or q_low in k.lower():
                    ans = str(v)
                    break
            if ans is None:
                if "notice" in q_low or "last working" in q_low or "lwd" in q_low:
                    ans = notice
                elif "expected" in q_low or "ectc" in q_low:
                    ans = exp_ctc
                elif "current" in q_low or "ctc" in q_low or "salary" in q_low:
                    ans = curr_ctc
                elif "city" in q_low or "location" in q_low:
                    ans = "Bengaluru"
                elif "year" in q_low or "experience" in q_low:
                    ans = exp
                elif q_text:
                    add_pending_question(q_text)
                    ans = exp
            if ans:
                inp.fill(ans)
        except Exception:
            pass

    for sel in dlg.locator("select:visible").all():
        try:
            val = sel.input_value()
            if not val or val.lower().startswith("select"):
                if sel.locator("option").count() > 1:
                    sel.select_option(index=1)
        except Exception:
            pass

    for fs in dlg.locator("fieldset:visible").all():
        try:
            if fs.locator("input[type='radio']:checked").count() == 0:
                yes_lbl = fs.locator("label:has-text('Yes')").first
                if yes_lbl.count() > 0:
                    yes_lbl.click()
                elif fs.locator("label").count() > 0:
                    fs.locator("label").first.click()
        except Exception:
            pass
