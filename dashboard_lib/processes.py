"""Managed subprocess runner and stop control."""

from datetime import datetime
import subprocess
import threading
from .constants import ROOT_DIR
from .state import active_proc_ref, run_state, state_lock


def stop_subprocess() -> bool:
    proc = active_proc_ref[0]
    if proc is None:
        with state_lock:
            run_state["is_running"] = False
        return False
    try:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    except Exception:
        pass
    active_proc_ref[0] = None
    with state_lock:
        run_state["is_running"] = False
        run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Stopped by user.")
    return True


def run_subprocess(cmd: list[str], task_name: str):
    with state_lock:
        if run_state["is_running"]:
            return False
        run_state["is_running"] = True
        run_state["task"] = task_name
        run_state["logs"] = [f"[{datetime.now().strftime('%H:%M:%S')}] Started: {task_name}"]
        run_state["last_exit_code"] = None

    def worker():
        code = 1
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            active_proc_ref[0] = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                line = line.rstrip()
                if line:
                    with state_lock:
                        run_state["logs"].append(line)
            code = proc.wait()
        except Exception as exc:
            with state_lock:
                run_state["logs"].append(f"ERROR: {exc}")
        finally:
            active_proc_ref[0] = None
            with state_lock:
                run_state["is_running"] = False
                run_state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                run_state["last_exit_code"] = code
                run_state["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] Finished (exit code {code})")

    threading.Thread(target=worker, daemon=True).start()
    return True

