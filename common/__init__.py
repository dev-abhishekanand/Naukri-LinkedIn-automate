"""Common shared modules for job automation and applicant profile."""
import sys

# Windows consoles and pipes default to cp1252, which cannot encode the emoji
# used throughout the logs. Every script that imports anything from `common`
# gets UTF-8 streams here, so emoji output can never crash a run.
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
