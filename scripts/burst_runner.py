#!/usr/bin/env python3
"""Cross-platform manual pipeline runner.

Implements the Morning / Evening / Headline / Apply pipelines in plain Python so
they work on Windows, macOS and Linux without the macOS-only zsh wrappers.

Everything here runs ONLY when explicitly invoked (CLI or a dashboard button).
Nothing self-schedules: there is no cron, launchd or Windows Task Scheduler
wiring in this file.

Usage:
    python scripts/burst_runner.py morning
    python scripts/burst_runner.py evening
    python scripts/burst_runner.py headline
    python scripts/burst_runner.py apply
    python scripts/burst_runner.py morning --dry-run
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from common.paths import log_dir, session_file as _resolve_session_file

LOG_DIR = log_dir()
PYTHON = sys.executable
ENV = {**os.environ, "PYTHONPATH": str(PROJECT_DIR), "PYTHONIOENCODING": "utf-8"}

STALE_LOCK_SECONDS = 6 * 60 * 60

_TELEGRAM_SUMMARY = r"""
from common.telegram_notifier import alert_daily_summary
from server import get_all_metrics
m = get_all_metrics()
t = m.get("today", {})
p = m.get("linkedin_post", {})
alert_daily_summary(
    applied_total=t.get("applied_total", 0),
    by_portal=t.get("by_portal", {}),
    pending_sheet=m.get("google_sheets", {}).get("pending", 0),
    post_published=bool(p.get("posted_today", False)),
)
print("Synced daily metrics and dispatched Telegram push alert.")
"""


def _acquire_lock(name: str):
    """Creates a simple directory lock; clears it if it is stale."""
    lock = PROJECT_DIR / f".{name}.lock"
    if lock.exists():
        age = time.time() - lock.stat().st_mtime
        if age > STALE_LOCK_SECONDS:
            shutil.rmtree(lock, ignore_errors=True)
        else:
            print(f"[LOCK] .{name}.lock is active (another run in progress). Exiting.")
            return None
    try:
        lock.mkdir()
    except FileExistsError:
        print(f"[LOCK] .{name}.lock is active (another run in progress). Exiting.")
        return None
    return lock


def _release_lock(lock) -> None:
    if lock is not None:
        shutil.rmtree(lock, ignore_errors=True)


def _run_step(label: str, args, log, dry_run: bool = False) -> int:
    cmd = [PYTHON, "-u"] + list(args)
    print(f"\n[STEP] {label}")
    print(f"       {' '.join(args)}")
    log.write(f"\n[STEP] {label}\n       {' '.join(args)}\n")
    log.flush()
    if dry_run:
        return 0

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_DIR),
            env=ENV,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = proc.stdout or ""
        tail = output[-6000:]
        if tail.strip():
            print(tail, flush=True)
        log.write(output + "\n")
        log.flush()
        print(f"[{'OK' if proc.returncode == 0 else 'FAIL'}] {label} (exit {proc.returncode})")
        return proc.returncode
    except Exception as exc:
        print(f"[FAIL] {label}: {exc}")
        log.write(f"[FAIL] {label}: {exc}\n")
        log.flush()
        return 1


def _secondary_session() -> bool:
    return _resolve_session_file("naukri_secondary").exists()


def _naukri_headline_steps():
    steps = [
        (
            "Naukri headline rotation (primary)",
            ["naukri_update_headline.py", "--unattended", "--account", "primary",
             "--session", "session_naukri.json", "--profile", "profile.yaml"],
        )
    ]
    if _secondary_session():
        steps.append((
            "Naukri headline rotation (secondary)",
            ["naukri_update_headline.py", "--unattended", "--account", "secondary",
             "--session", "session_naukri_secondary.json", "--profile", "profile_secondary.yaml"],
        ))
    return steps


def _resume_refresh_steps():
    steps = [
        (
            "Naukri resume refresh (primary)",
            ["naukri_refresh_resume.py", "--unattended", "--account", "primary",
             "--session", "session_naukri.json", "--profile", "profile.yaml"],
        )
    ]
    if _secondary_session():
        steps.append((
            "Naukri resume refresh (secondary)",
            ["naukri_refresh_resume.py", "--unattended", "--account", "secondary",
             "--session", "session_naukri_secondary.json", "--profile", "profile_secondary.yaml"],
        ))
    return steps


def _linkedin_headline_steps():
    return [("LinkedIn headline rotation", ["linkedin_update_headline.py", "--unattended"])]


def _headline_steps():
    return _naukri_headline_steps() + _resume_refresh_steps() + _linkedin_headline_steps()


def _apply_steps():
    steps = [
        (
            "Naukri apply (primary)",
            ["naukri_apply.py", "--unattended", "--account", "primary",
             "--session", "session_naukri.json", "--profile", "profile.yaml"],
        )
    ]
    if _secondary_session():
        steps.append((
            "Naukri apply (secondary)",
            ["naukri_apply.py", "--unattended", "--account", "secondary",
             "--session", "session_naukri_secondary.json", "--profile", "profile_secondary.yaml"],
        ))
    steps.extend([
        ("LinkedIn apply", ["linkedin_apply.py", "--unattended"]),
        ("Google Sheets daily sync", ["google_sheets_logger.py", "--sync-today"]),
    ])
    return steps


def _morning_steps():
    return (
        _resume_refresh_steps()
        + _linkedin_headline_steps()
        + _apply_steps()
    )


def _evening_steps():
    return (
        _naukri_headline_steps()
        + [
            ("Telegram hiring channel sweep", ["telegram_jobs_listener.py"]),
            ("LinkedIn daily post", ["linkedin_daily_post.py", "--unattended"]),
            ("External ATS apply runner", ["external_apply_runner.py", "--batch-size", "10", "--timeout", "60"]),
            ("Google Sheet 'Apply Yourself' queue", ["main.py", "sheet-sync", "--limit", "5", "--yes"]),
            ("Recruiter inbox manager", ["recruiter_inbox_manager.py"]),
            ("Interview / meeting detector", ["recruiter_meeting_detector.py"]),
            ("Multi-touch follow-up engine", ["recruiter_followup_manager.py"]),
            ("LinkedIn recruiter connector", ["linkedin_recruiter_connector.py", "--limit", "5"]),
            ("Daily metrics + Telegram summary", ["-c", _TELEGRAM_SUMMARY]),
        ]
    )


PIPELINES = {
    "morning": (_morning_steps, "morning_burst"),
    "evening": (_evening_steps, "evening_burst"),
    "headline": (_headline_steps, "headline"),
    "apply": (_apply_steps, "apply"),
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a manual automation pipeline (cross-platform).")
    parser.add_argument("pipeline", choices=sorted(PIPELINES.keys()))
    parser.add_argument("--dry-run", action="store_true", help="List the steps without running them")
    args = parser.parse_args()

    steps_fn, lock_name = PIPELINES[args.pipeline]
    steps = steps_fn()

    lock = None if args.dry_run else _acquire_lock(lock_name)
    if lock is None and not args.dry_run:
        return 0

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_path = LOG_DIR / f"{lock_name}_{stamp}.log"

    failures = 0
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            header = (
                f"{'=' * 70}\n"
                f"{args.pipeline.upper()} PIPELINE started {datetime.now():%Y-%m-%d %H:%M:%S}\n"
                f"Python: {PYTHON}\n"
                f"{'=' * 70}\n"
            )
            print(header)
            log.write(header)

            for label, step_args in steps:
                rc = _run_step(label, step_args, log, dry_run=args.dry_run)
                if rc != 0:
                    failures += 1
                if not args.dry_run:
                    time.sleep(2)

            footer = (
                f"\n{'=' * 70}\n"
                f"{args.pipeline.upper()} PIPELINE finished {datetime.now():%Y-%m-%d %H:%M:%S} "
                f"({failures} step(s) failed)\n"
                f"Log: {log_path}\n"
                f"{'=' * 70}\n"
            )
            print(footer)
            log.write(footer)
    finally:
        _release_lock(lock)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
