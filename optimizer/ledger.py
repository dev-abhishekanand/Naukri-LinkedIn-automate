"""Append-only run ledger for auto-apply observability.

Events are written as JSON Lines, one file per day, under
``data/logs/runs/YYYY-MM-DD.jsonl``. Each event carries an ISO timestamp
plus ``event`` ("run_started" | "job_outcome" | "run_finished"), ``engine``
("naukri360" | "legacy_naukri"), ``profile_id`` and outcome fields.
Ledger failures never break an apply run, but they are reported to stderr.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR

RUNS_DIR = DATA_DIR / "logs" / "runs"


def _ledger_path(day: str | None = None) -> Path:
    return RUNS_DIR / f"{day or datetime.now().strftime('%Y-%m-%d')}.jsonl"


def append_run_event(event: dict) -> None:
    try:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        record = {"ts": datetime.now().isoformat(timespec="seconds"), **event}
        with open(_ledger_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as exc:  # observability must not break applying
        print(f"[ledger] failed to append event: {exc}", file=sys.stderr, flush=True)


def read_recent_run_summaries(limit: int = 5) -> list[dict]:
    """Return the most recent run_finished summaries, newest first."""
    summaries: list[dict] = []
    try:
        if not RUNS_DIR.exists():
            return summaries
        files = sorted(RUNS_DIR.glob("*.jsonl"), reverse=True)
        for path in files:
            if len(summaries) >= limit:
                break
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[-400:]
            except Exception:
                continue
            day_summaries = []
            for line in lines:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("event") == "run_finished":
                    day_summaries.append(rec)
            summaries.extend(reversed(day_summaries))
    except Exception as exc:
        print(f"[ledger] failed to read summaries: {exc}", file=sys.stderr, flush=True)
    return summaries[:limit]


def _iter_recent_events(max_files: int = 2) -> list[dict]:
    events: list[dict] = []
    try:
        if not RUNS_DIR.exists():
            return events
        for path in sorted(RUNS_DIR.glob("*.jsonl"), reverse=True)[:max_files]:
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except Exception:
                continue
            for line in lines:
                try:
                    events.append(json.loads(line))
                except Exception:
                    continue
    except Exception as exc:
        print(f"[ledger] failed to read events: {exc}", file=sys.stderr, flush=True)
    return events


def _summarize_run(run_id: str, events: list[dict]) -> dict | None:
    mine = [e for e in events if e.get("run_id") == run_id]
    if not mine:
        return None
    started = next((e for e in mine if e.get("event") == "run_started"), None)
    finished = next((e for e in mine if e.get("event") == "run_finished"), None)
    outcomes = [e for e in mine if e.get("event") == "job_outcome"]
    counts: dict[str, int] = {}
    for o in outcomes:
        counts[str(o.get("outcome"))] = counts.get(str(o.get("outcome")), 0) + 1
    last = outcomes[-1] if outcomes else None
    return {
        "run_id": run_id,
        "engine": (started or finished or {}).get("engine"),
        "profile_id": (started or {}).get("profile_id"),
        "dry_run": (started or {}).get("dry_run", False),
        "target": (started or {}).get("target"),
        "started_at": (started or {}).get("ts"),
        "finished": finished is not None,
        "finished_at": (finished or {}).get("ts") if finished else None,
        "reason": (finished or {}).get("reason") if finished else None,
        "applied": (finished or {}).get("applied", counts.get("applied", 0)) if finished else counts.get("applied", 0),
        "external": (finished or {}).get("external", counts.get("external", 0)) if finished else counts.get("external", 0),
        "failed": (finished or {}).get("failed", counts.get("failed", 0)) if finished else counts.get("failed", 0),
        "outcome_counts": counts,
        "outcomes_total": len(outcomes),
        "last_outcome": last,
        "session_expired": bool((finished or {}).get("session_expired")) if finished else False,
    }


def read_run_status(run_id: str) -> dict:
    events = _iter_recent_events(max_files=3)
    summary = _summarize_run(run_id, events)
    if summary is None:
        return {"run_id": run_id, "found": False, "finished": False}
    return {"found": True, **summary}


def read_live_runs() -> list[dict]:
    """Runs that started but have no run_finished event yet."""
    events = _iter_recent_events(max_files=2)
    run_ids: list[str] = []
    for e in events:
        rid = e.get("run_id")
        if rid and rid not in run_ids:
            run_ids.append(rid)
    live = []
    for rid in run_ids:
        summary = _summarize_run(rid, events)
        if summary and not summary["finished"]:
            live.append(summary)
    return live


def _stop_path(run_id: str) -> Path:
    safe = "".join(c for c in run_id if c.isalnum() or c in "-_") or "run"
    return DATA_DIR / f".stop_{safe}"


def request_run_stop(run_id: str) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _stop_path(run_id).write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
    except Exception as exc:
        print(f"[ledger] failed to write stop flag: {exc}", file=sys.stderr, flush=True)


def run_stop_requested(run_id: str) -> bool:
    try:
        return bool(run_id) and _stop_path(run_id).exists()
    except Exception:
        return False
