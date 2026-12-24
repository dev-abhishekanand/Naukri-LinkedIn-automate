"""Cross-process single-runner lock for Naukri auto-apply.

Guarantees only one Naukri auto-apply run (any engine, any entry point,
any OS process) executes at a time. The lock is re-entrant for the owning
thread so ``run_all_profiles_auto_apply`` can hold it while delegating to
``run_naukri360_auto_apply`` per profile.

Usage::

    with naukri_apply_lock() as acquired:
        if not acquired:
            return {"ok": True, "skipped": True, "reason": "apply_lock_busy"}
        ...run...
"""
import threading
from contextlib import contextmanager
from pathlib import Path

from .config import DATA_DIR

LOCK_PATH = DATA_DIR / ".naukri_apply.lock"

_RLOCK = threading.RLock()
_state = {"depth": 0, "fh": None}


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
def naukri_apply_lock():
    """Yield True if the single-apply lock was acquired, else False."""
    if not _RLOCK.acquire(blocking=False):
        yield False
        return
    try:
        if _state["depth"] == 0:
            LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
            fh = open(LOCK_PATH, "a+")
            if not _try_file_lock(fh):
                fh.close()
                yield False
                return
            _state["fh"] = fh
        _state["depth"] += 1
        try:
            yield True
        finally:
            _state["depth"] -= 1
            if _state["depth"] <= 0:
                _state["depth"] = 0
                fh = _state.pop("fh", None)
                _state["fh"] = None
                if fh is not None:
                    _unlock_file(fh)
                    fh.close()
    finally:
        _RLOCK.release()
