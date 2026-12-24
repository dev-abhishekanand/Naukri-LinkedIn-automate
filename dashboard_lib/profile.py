"""Profile YAML + .env secret lookup."""

import yaml
from .constants import ENV_PATH, PROFILE_PATH


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_profile(updated: dict) -> dict:
    current = load_profile()
    for key in (
        "headline",
        "target_roles",
        "skills",
        "experience_years",
        "notice_period",
        "current_ctc",
        "expected_ctc",
        "resume_link",
        "linkedin_url",
        "github_url",
        "portfolio_url",
        "gemini_api_key",
        "gmail_user",
        "gmail_app_password",
        "telegram_bot_token",
        "telegram_chat_id",
    ):
        if key in updated:
            current[key] = updated[key]
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(current, f, sort_keys=False, allow_unicode=True)
    return current


def _get_env_or_profile(prof_key: str, env_key: str) -> str:
    prof = load_profile()
    if prof.get(prof_key):
        return str(prof[prof_key]).strip()
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{env_key}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def get_gemini_key() -> str:
    return _get_env_or_profile("gemini_api_key", "GEMINI_API_KEY")

