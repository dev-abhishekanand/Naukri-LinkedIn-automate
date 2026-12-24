"""ATS radar watchlist and scanning."""

from datetime import datetime
import json
from .constants import ATS_JOBS_PATH, ATS_WATCHLIST_PATH
from .storage import load_json_list


DEFAULT_ATS_WATCHLIST = [
    {"id": "gh_razorpay", "name": "Razorpay", "ats_type": "greenhouse", "slug": "razorpaysoftwareprivatelimited"},
    {"id": "lv_meesho", "name": "Meesho", "ats_type": "lever", "slug": "meesho"},
    {"id": "gh_stripe", "name": "Stripe", "ats_type": "greenhouse", "slug": "stripe"},
    {"id": "gh_gitlab", "name": "GitLab", "ats_type": "greenhouse", "slug": "gitlab"},
    {"id": "gh_vercel", "name": "Vercel", "ats_type": "greenhouse", "slug": "vercel"},
    {"id": "ab_notion", "name": "Notion", "ats_type": "ashby", "slug": "notion"},
]


def load_ats_watchlist() -> list[dict]:
    if not ATS_WATCHLIST_PATH.exists():
        ATS_WATCHLIST_PATH.write_text(json.dumps(DEFAULT_ATS_WATCHLIST, indent=2), encoding="utf-8")
        return list(DEFAULT_ATS_WATCHLIST)
    return load_json_list(ATS_WATCHLIST_PATH)


def scan_ats_radar() -> dict:
    import urllib.request

    watchlist = load_ats_watchlist()
    role_kw = ("react", "frontend", "front-end", "front end", "ui ", "ui/", "javascript", "typescript", "next.js", "nextjs", "full stack", "fullstack", "web developer", "software engineer")
    loc_kw = ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "gurugram", "gurgaon", "noida", "delhi", "chennai", "remote", "anywhere")

    found: list[dict] = []
    errors: list[str] = []
    for board in watchlist:
        ats = (board.get("ats_type") or "greenhouse").lower()
        slug = (board.get("slug") or "").strip()
        cname = (board.get("name") or slug).strip()
        if not slug:
            continue
        try:
            if ats == "greenhouse":
                url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw_jobs = data.get("jobs") or []
                for j in raw_jobs:
                    title = j.get("title") or ""
                    loc = (j.get("location") or {}).get("name") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"gh_{slug}_{j.get('id')}",
                            "company": cname,
                            "ats_type": "Greenhouse",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("absolute_url") or "",
                            "updated_at": (j.get("updated_at") or "")[:10],
                        })
            elif ats == "lever":
                url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    raw_jobs = json.loads(resp.read().decode("utf-8"))
                for j in raw_jobs:
                    title = j.get("text") or ""
                    loc = (j.get("categories") or {}).get("location") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"lv_{slug}_{j.get('id')}",
                            "company": cname,
                            "ats_type": "Lever",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("hostedUrl") or "",
                            "updated_at": datetime.now().strftime("%Y-%m-%d"),
                        })
            elif ats == "ashby":
                url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
                req = urllib.request.Request(url, headers={"User-Agent": "JobCommand/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                for j in (data.get("jobs") or []):
                    title = j.get("title") or ""
                    loc = j.get("location") or ""
                    if any(k in title.lower() for k in role_kw) and (not loc or any(l in loc.lower() for l in loc_kw)):
                        found.append({
                            "id": f"ab_{slug}_{j.get('id', title)}",
                            "company": cname,
                            "ats_type": "Ashby",
                            "title": title,
                            "location": loc or "Remote / Unspecified",
                            "url": j.get("jobUrl") or j.get("applyUrl") or "",
                            "updated_at": (j.get("publishedAt") or "")[:10],
                        })
        except Exception as exc:
            errors.append(f"{cname} ({ats}): {exc}")

    ATS_JOBS_PATH.write_text(json.dumps(found[:250], indent=2), encoding="utf-8")
    return {"ok": True, "scanned_boards": len(watchlist), "matched_count": len(found), "jobs": found[:250], "errors": errors}

