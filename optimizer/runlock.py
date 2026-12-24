"""Cross-process per-account lock for Naukri auto-apply.

Each Naukri account (browser session) gets its own lock, so two different
accounts can auto-apply in parallel on separate browser screens, while
duplicate runs against the *same* account are impossible (any engine, any
entry point, any OS process). The lock is re-entrant for the owning thread.

Usage::

    with naukri_apply_lock("naukri_abhishek_anand") as acquired:
        if not acquired:
            return {"ok": True, "skipped": True, "reason": "apply_lock_busy"}
        ...run for that account...
"""
import re
import threading
from contextlib import contextmanager

from .config import DATA_DIR

LOCK_PATH = DATA_DIR / ".naukri_apply.lock"  # legacy/default ("naukri") account

_GUARD = threading.Lock()
_STATES: dict[str, dict] = {}


def lock_path_for_session(session_name: str):
    sess = (session_name or "naukri").strip()
    if sess == "naukri":
        return LOCK_PATH
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", sess) or "naukri"
    return DATA_DIR / f".naukri_apply_{safe}.lock"


def _state_for(session_name: str) -> dict:
    sess = (session_name or "naukri").strip() or "naukri"
    with _GUARD:
        st = _STATES.get(sess)
        if st is None:
            st = {"rlock": threading.RLock(), "depth": 0, "fh": None}
            _STATES[sess] = st
        return st


def _try_file_lock(fh) -> bool:
    try:
        fh.seek(0)
        import msvcrt

        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except Exception:
        try:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except Exception:
            return False


def _unlock_file(fh) -> None:
    try:
        fh.seek(0)
        try:
            import msvcrt

            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            return
        except Exception:
            pass
        try:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
    except Exception:
        pass


@contextmanager
def naukri_apply_lock(session_name: str = "naukri"):
    """Yield True if this account's apply lock was acquired, else False."""
    sess = (session_name or "naukri").strip() or "naukri"
    st = _state_for(sess)
    if not st["rlock"].acquire(blocking=False):
        yield False
        return
    try:
        if st["depth"] == 0:
            path = lock_path_for_session(sess)
            path.parent.mkdir(parents=True, exist_ok=True)
            fh = open(path, "a+")
            if not _try_file_lock(fh):
                fh.close()
                yield False
                return
            st["fh"] = fh
        st["depth"] += 1
        try:
            yield True
        finally:
            st["depth"] -= 1
            if st["depth"] <= 0:
                st["depth"] = 0
                fh = st["fh"]
                st["fh"] = None
                if fh is not None:
                    _unlock_file(fh)
                    fh.close()
    finally:
        st["rlock"].release()
