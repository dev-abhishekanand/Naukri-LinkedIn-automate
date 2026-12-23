import re
from pathlib import Path
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR = DATA_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)
SESSIONS_DIR = ROOT_DIR / "sessions"
SCREENSHOTS_DIR = ROOT_DIR / "screenshots"
RESUME_SRC = ROOT_DIR / "Abhishek_Anand_Resume.pdf"
PROFILE_PATH = ROOT_DIR / "profile.yaml"

MANUAL_JOBS_PATH = DATA_DIR / "manual_apply_jobs.json"
NAUKRI_EXTERNAL_PATH = DATA_DIR / "naukri_external_jobs.json"
APPLIED_JOBS_PATH = DATA_DIR / "applied_jobs.json"
INBOX_PATH = DATA_DIR / "naukri_inbox.json"
DAILY_TRACKER_PATH = DATA_DIR / "daily_tracker.json"

LI_MANUAL_PATH = DATA_DIR / "linkedin_manual_jobs.json"
LI_APPLIED_PATH = DATA_DIR / "linkedin_applied_jobs.json"
LI_TRACKER_PATH = DATA_DIR / "linkedin_daily_tracker.json"

INSTAHYRE_MANUAL_PATH = DATA_DIR / "instahyre_manual_jobs.json"
INSTAHYRE_APPLIED_PATH = DATA_DIR / "instahyre_applied_jobs.json"
INSTAHYRE_TRACKER_PATH = DATA_DIR / "instahyre_daily_tracker.json"

HIRIST_MANUAL_PATH = DATA_DIR / "hirist_manual_jobs.json"
HIRIST_APPLIED_PATH = DATA_DIR / "hirist_applied_jobs.json"
HIRIST_TRACKER_PATH = DATA_DIR / "hirist_daily_tracker.json"

LEARNED_ANSWERS_PATH = DATA_DIR / "learned_answers.json"
PENDING_QUESTIONS_PATH = DATA_DIR / "pending_questions.json"
SEEN_JOBS_PATH = DATA_DIR / "seen_jobs.json"

DOMAIN_ALLOWLIST = (
    "react", "reactjs", "react.js", "next", "nextjs", "next.js",
    "frontend", "front-end", "front end", "ui developer", "ui engineer", "user interface",
    "javascript", "js developer", "typescript", "ts developer",
    "mern", "full stack", "full-stack", "fullstack",
    "web developer", "web engineer", "software engineer", "software developer",
    "sde", "product engineer", "application developer",
    "tailwind", "redux", "graphql", "micro frontend", "micro-frontend",
)

DOMAIN_BLOCKLIST = (
    "java ", "spring", ".net", "dotnet", "c#", "python", "django", "flask", "fastapi",
    "golang", "php", "laravel", "ruby", "angular", "react native",
    "node.js backend", "backend developer", "backend engineer",
    "android", "ios ", "flutter", "qa ", "testing", "sdet", "devops",
    "sap ", "aem ", "drupal", "wordpress", "shopify", "salesforce",
    "data engineer", "data analyst", "data scientist", "ml ", "ai/ml",
    "principal", "staff", "architect", "manager", "director",
)


def load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def is_domain_match(title: str) -> bool:
    t = f" {title.lower()} "
    if any(b in t for b in DOMAIN_BLOCKLIST):
        return False
    return any(a in t for a in DOMAIN_ALLOWLIST)


def is_exp_allowed(text: str, max_exp: int = 6) -> bool:
    for line in text.splitlines():
        t = line.lower().strip()
        if not t or any(bad in t for bad in ("founded", "established", "in business", "years old", "legacy", "industry")):
            continue
        if not any(kw in t for kw in ("experience", "exp", "yrs", "years", "minimum", "required")):
            continue
        for m in re.finditer(r"(\d+)\s*(?:-|to|\+)?\s*(?:\d+)?\s*(?:yrs?|years?)", t):
            if int(m.group(1)) > max_exp:
                return False
    return True


def score_job(title: str, snippet: str, profile: dict) -> int:
    if not is_domain_match(title):
        return 1
    text = f"{title} {snippet}".lower()
    has_react = any(k in text for k in ("react", "reactjs", "react.js", "next.js", "nextjs"))
    if not has_react and not any(k in title.lower() for k in ("frontend", "front-end")):
        return 2
    roles = [r.lower() for r in (profile.get("target_roles") or [])]
    skills = [s.lower() for s in (profile.get("skills") or [])]

    role_hit = any(r in title.lower() or any(w in title.lower() for w in r.split() if len(w) > 3) for r in roles)
    matched_skills = sum(1 for s in skills if s in text)
    skill_score = min(2, round((matched_skills / max(1, min(len(skills), 5))) * 2))
    score = (3 if (role_hit or has_react) else 1) + skill_score
    return max(1, min(5, score))
