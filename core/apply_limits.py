"""
Apply Limit Resolution
Keeps the hard manual-trigger ceiling in one place so every batch entry point
(portal run, Google Sheet run) enforces the same cap.
"""
from typing import Any, Dict, Optional

DEFAULT_STOP_AFTER_N_APPLICATIONS = 10
DEFAULT_MAX_APPLICATIONS_PER_RUN = 5


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def resolve_apply_limit(
    requested: Optional[int],
    profile_data: Optional[Dict[str, Any]] = None,
) -> int:
    """Returns the effective application limit: min(requested, hard ceiling).

    ``requested`` falls back to ``stop_after_n_applications`` (default 10) when
    None, and the ceiling comes from ``max_applications_per_run`` (default 5).
    """
    data = profile_data or {}

    if requested is None:
        requested = data.get("stop_after_n_applications", DEFAULT_STOP_AFTER_N_APPLICATIONS)
    requested = _as_int(requested, DEFAULT_STOP_AFTER_N_APPLICATIONS)

    ceiling = _as_int(
        data.get("max_applications_per_run", DEFAULT_MAX_APPLICATIONS_PER_RUN),
        DEFAULT_MAX_APPLICATIONS_PER_RUN,
    )
    ceiling = max(0, ceiling)

    return min(requested, ceiling)
