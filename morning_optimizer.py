import argparse
import sys

from optimizer.browser import login_portal
from optimizer.config import load_profile
from optimizer.portals import (
    auto_apply_hirist,
    auto_apply_instahyre,
    auto_apply_linkedin,
    auto_apply_naukri,
)
from optimizer.profile_sync import (
    fetch_naukri_inbox,
    make_dated_resume,
    update_linkedin,
    update_naukri,
)


def main():
    parser = argparse.ArgumentParser(description="Daily Naukri, LinkedIn, Instahyre & Hirist Optimizer")
    parser.add_argument("--login", choices=["naukri", "linkedin", "instahyre", "hirist"], help="Open visible browser to save login session")
    parser.add_argument("--naukri-only", action="store_true", help="Refresh Naukri profile & dated resume only")
    parser.add_argument("--linkedin-only", action="store_true", help="Refresh LinkedIn profile only")
    parser.add_argument("--naukri-inbox", action="store_true", help="Fetch Naukri recruiter inbox messages")
    parser.add_argument("--apply-naukri", action="store_true", help="Auto-apply to Naukri jobs")
    parser.add_argument("--apply-linkedin", action="store_true", help="Auto-apply to LinkedIn Easy Apply jobs")
    parser.add_argument("--apply-instahyre", action="store_true", help="Auto-apply to Instahyre jobs")
    parser.add_argument("--apply-hirist", action="store_true", help="Auto-apply to Hirist jobs")
    parser.add_argument("--apply-all-seq", action="store_true", help="Run Naukri -> LinkedIn -> Instahyre -> Hirist sequentially")
    parser.add_argument("--max-apply", type=int, default=25, help="Max applications")
    parser.add_argument("--job-age", type=int, default=2, help="Max job age in days")
    parser.add_argument("--time-limit", type=int, default=0, help="Cutoff time limit in minutes (0 = no time limit)")
    parser.add_argument("--locations", type=str, default="", help="Comma-separated locations")
    parser.add_argument("--work-mode", type=str, default="", help="Work mode: remote, hybrid, or empty")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode (for CI/GitHub Actions)")
    parser.add_argument("--dry-run", action="store_true", help="Naukri legacy engine: discover and log would-apply jobs without clicking Apply")
    args = parser.parse_args()

    if args.login:
        login_portal(args.login)
        return

    if args.naukri_inbox:
        fetch_naukri_inbox(headless=args.headless)
        return

    profile = load_profile()
    if args.linkedin_only:
        if not update_linkedin(profile, headless=args.headless):
            sys.exit(1)
        return

    locs = [s.strip() for s in args.locations.split(",") if s.strip()] if args.locations else None
    common = dict(
        max_apply=args.max_apply,
        max_age_days=args.job_age,
        locations_override=locs,
        work_mode=args.work_mode,
        time_limit_minutes=args.time_limit,
        headless=args.headless,
    )

    if args.apply_all_seq:
        print("[seq-apply] Starting sequential chain: LinkedIn -> Instahyre -> Hirist (target 25 each, no time cutoff)...", flush=True)
        print("[seq-apply] Naukri is handled by the Naukri360 runner (single-runner lock); legacy Naukri step skipped here. Use --apply-naukri for the legacy engine.", flush=True)
        auto_apply_linkedin(profile, **common)
        auto_apply_instahyre(profile, **common)
        auto_apply_hirist(profile, **common)
        print("[seq-apply] All portals completed.", flush=True)
        return
    if args.apply_instahyre:
        auto_apply_instahyre(profile, **common)
        return
    if args.apply_hirist:
        auto_apply_hirist(profile, **common)
        return
    if args.apply_linkedin:
        auto_apply_linkedin(profile, **common)
        return
    if args.apply_naukri:
        auto_apply_naukri(profile, **common, dry_run=args.dry_run)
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
