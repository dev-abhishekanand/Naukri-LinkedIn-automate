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
        "text=/application sent/i",
        "text=/successfully submitted/i",
        "text=/application successful/i",
        "text=/thanks for applying/i",
        "text=/you have applied/i",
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
