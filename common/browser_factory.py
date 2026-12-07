#!/usr/bin/env python3
from __future__ import annotations
"""
Unified Browser Factory for Google Chrome Automation
Launches official Google Chrome using Playwright channel="chrome" on macOS,
Windows and Linux (falls back to bundled Chromium when Chrome is absent).
Ensures anti-bot stealth flags, proper user agents, and safe isolation so personal
Chrome windows never conflict or trigger profile lock reopening errors.
"""

import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any, Union

PROJECT_DIR = Path(__file__).resolve().parent.parent


def _chrome_install_candidates() -> List[Path]:
    """Returns the well-known Google Chrome install locations for this OS."""
    if sys.platform == "win32":
        roots = [
            os.environ.get("PROGRAMFILES"),
            os.environ.get("PROGRAMFILES(X86)"),
            os.environ.get("LOCALAPPDATA"),
        ]
        return [
            Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
            for root in roots
            if root
        ]
    if sys.platform == "darwin":
        return [Path("/Applications/Google Chrome.app")]
    return [
        Path("/usr/bin/google-chrome"),
        Path("/usr/bin/google-chrome-stable"),
        Path("/opt/google/chrome/chrome"),
    ]


def find_google_chrome() -> Optional[Path]:
    """Returns the Google Chrome executable/app path if installed, else None."""
    for candidate in _chrome_install_candidates():
        if candidate.exists():
            return candidate
    return None


# Backwards-compatible constant (first candidate on this platform)
CHROME_APP_PATH = _chrome_install_candidates()[0]

# Persistent Google Chrome Profile directories for automation (runtime/)
from common.paths import browser_profile

CHROME_PROFILE_PRIMARY = browser_profile("session_chrome_primary")
CHROME_PROFILE_SECONDARY = browser_profile("session_chrome_secondary")

DEFAULT_CHROME_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-infobars",
    "--password-store=basic",
]

DEFAULT_STEALTH_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
) if sys.platform == "win32" else (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
) if sys.platform == "darwin" else (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
)


def is_google_chrome_installed() -> bool:
    """Checks if official Google Chrome is installed on the host system."""
    return find_google_chrome() is not None


def get_browser_channel() -> Optional[str]:
    """Returns 'chrome' if official Google Chrome is available, otherwise None (Chromium fallback)."""
    return "chrome" if is_google_chrome_installed() else None


def launch_chrome_browser(
    p,
    headless: bool = True,
    browser_mode: str = "visible",
    slow_mo: Optional[int] = None,
    extra_args: Optional[List[str]] = None,
):
    """
    Launches Google Chrome (channel='chrome') with stealth flags.
    Falls back gracefully to Chromium if Chrome is not present.
    """
    args = list(DEFAULT_CHROME_ARGS)
    if extra_args:
        args.extend(extra_args)

    if browser_mode == "headless" or headless:
        is_headless = True
    elif browser_mode == "minimized":
        is_headless = False
        args.append("--start-minimized")
    else:
        is_headless = False

    channel = get_browser_channel()
    launch_kwargs: Dict[str, Any] = {
        "headless": is_headless,
        "args": args,
    }
    if slow_mo:
        launch_kwargs["slow_mo"] = slow_mo

    if channel:
        launch_kwargs["channel"] = channel
        try:
            return p.chromium.launch(**launch_kwargs)
        except Exception:
            # If Google Chrome fails, fallback to Chromium cleanly
            del launch_kwargs["channel"]
            return p.chromium.launch(**launch_kwargs)

    return p.chromium.launch(**launch_kwargs)


def create_stealth_context(browser, storage_state: Optional[str | Path] = None, **kwargs):
    """
    Creates a Playwright browser context with authentic desktop Chrome headers,
    a platform-appropriate User-Agent, and realistic viewport to pass bot detection.
    """
    ctx_kwargs = {
        "user_agent": DEFAULT_STEALTH_USER_AGENT,
        "viewport": {"width": 1280, "height": 800},
        "device_scale_factor": 2,
        "has_touch": False,
        "is_mobile": False,
        "locale": "en-US",
        "timezone_id": "Asia/Kolkata",
    }
    if storage_state and Path(storage_state).exists():
        ctx_kwargs["storage_state"] = str(storage_state)
    ctx_kwargs.update(kwargs)
    return browser.new_context(**ctx_kwargs)


def launch_chrome_persistent_context(
    p,
    user_data_dir: Path | str,
    headless: bool = True,
    browser_mode: str = "visible",
    slow_mo: Optional[int] = None,
    extra_args: Optional[List[str]] = None,
):
    """
    Launches a persistent Google Chrome context inside a dedicated automation profile folder.
    This avoids any SingletonLock conflict with everyday personal Chrome windows.
    """
    data_dir = Path(user_data_dir).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    args = list(DEFAULT_CHROME_ARGS)
    if extra_args:
        args.extend(extra_args)

    if browser_mode == "headless" or headless:
        is_headless = True
    elif browser_mode == "minimized":
        is_headless = False
        args.append("--start-minimized")
    else:
        is_headless = False

    channel = get_browser_channel()
    launch_kwargs: Dict[str, Any] = {
        "user_data_dir": str(data_dir),
        "headless": is_headless,
        "args": args,
        "user_agent": DEFAULT_STEALTH_USER_AGENT,
        "viewport": {"width": 1280, "height": 800},
    }
    if channel:
        launch_kwargs["channel"] = channel
        try:
            return p.chromium.launch_persistent_context(**launch_kwargs)
        except Exception as e:
            print(f"[Browser Factory] Notice: Chrome channel launch ({e}). Falling back to bundled Chromium...")
            launch_kwargs.pop("channel", None)
            return p.chromium.launch_persistent_context(**launch_kwargs)

    return p.chromium.launch_persistent_context(**launch_kwargs)
