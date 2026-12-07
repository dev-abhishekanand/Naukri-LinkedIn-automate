"""Central runtime path layout.

Generated/runtime artifacts live under ``runtime/`` instead of being scattered
across the project root:

    runtime/
    ├── sessions/          # session_<portal>.json login cookies
    ├── browser_profiles/  # persistent Chrome profiles
    ├── logs/              # pipeline / scheduler logs
    ├── data/              # CSV/JSON application state
    └── generated/         # tailored resumes and PDFs

Legacy root-level files are still read when present, so an existing checkout
keeps working after the move.
"""
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

RUNTIME_DIR = PROJECT_DIR / "runtime"
SESSIONS_DIR = RUNTIME_DIR / "sessions"
BROWSER_PROFILES_DIR = RUNTIME_DIR / "browser_profiles"
LOGS_DIR = RUNTIME_DIR / "logs"
DATA_DIR = RUNTIME_DIR / "data"
GENERATED_DIR = RUNTIME_DIR / "generated"

_RUNTIME_DIRS = (SESSIONS_DIR, BROWSER_PROFILES_DIR, LOGS_DIR, DATA_DIR, GENERATED_DIR)


def ensure_runtime_dirs() -> None:
    """Creates the runtime tree if it does not exist yet."""
    for directory in _RUNTIME_DIRS:
        directory.mkdir(parents=True, exist_ok=True)


def _resolve(name: str, subdir: Path) -> Path:
    """Prefers ``subdir/name``; falls back to a legacy root-level copy."""
    file_name = Path(name).name
    new_path = subdir / file_name
    legacy_path = PROJECT_DIR / file_name
    if not new_path.exists() and legacy_path.exists():
        return legacy_path
    return new_path


def data_file(name: str) -> Path:
    """Runtime data file (application logs, queues, caches)."""
    return _resolve(name, DATA_DIR)


def session_file(portal: str) -> Path:
    """Saved login session for a portal, e.g. ``session_naukri.json``."""
    return _resolve(f"session_{portal}.json", SESSIONS_DIR)


def session_path(name: str) -> Path:
    """Resolves an explicit session file name, e.g. ``session_naukri.json``."""
    return _resolve(name, SESSIONS_DIR)


def browser_profile(name: str) -> Path:
    """Persistent Chrome profile directory."""
    new_path = BROWSER_PROFILES_DIR / name
    legacy_path = PROJECT_DIR / name
    if not new_path.exists() and legacy_path.exists():
        return legacy_path
    return new_path


def generated_dir() -> Path:
    """Directory for generated resumes / PDFs (created on demand)."""
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    return GENERATED_DIR


def log_dir() -> Path:
    """Pipeline log directory (created on demand)."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    return LOGS_DIR
