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
