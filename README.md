# Naukri & LinkedIn Job Automation Suite

A local, personal job-search automation suite for **Naukri**, **LinkedIn** and a
handful of other Indian job portals, plus a universal handler for company ATS
pages (Greenhouse, Lever, Workday, Ashby, SmartRecruiters).

It can search and apply to jobs, answer screening questions from your profile,
tailor ATS-friendly resumes, run LinkedIn outreach / inbox / follow-up
workflows, and track everything in Google Sheets - all driven from a local web
dashboard or the CLI.

Everything is **manually triggered**. There is no scheduler in this repo: no
cron, no launchd, no Windows Task Scheduler. A run starts only when you press a
dashboard button or run a command.

## Requirements

- Python 3.10+ (verified on 3.13)
- Google Chrome (optional; bundled Chromium works as fallback)
- A Naukri account with an uploaded resume
- A Gemini API key (Groq optional as fallback)
- A residential IP - datacenter IPs get blocked

## Setup

### Windows

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### Secrets

Copy `.env.example` to `.env` and fill in:

```text
GEMINI_API_KEY=your-gemini-api-key
GROQ_API_KEY=your-groq-api-key                  # optional fallback LLM
GOOGLE_SHEETS_SPREADSHEET_ID=your-sheet-id
GMAIL_USER=your-email@gmail.com
GMAIL_APP_PASSWORD=your-16-char-app-password
```

### Profile

Copy `profile.example.yaml` to `profile.yaml` and fill in your real facts:
target roles, CTC, notice period, skills, contact info. It is the single source
of truth for form answers. Multi-account users can add `profile_secondary.yaml`
and `profile_tertiary.yaml`.

### Login sessions

The scripts never see or store your password. You log in by hand once per site:

```bash
python login_capture.py naukri
python login_capture.py linkedin
python login_capture.py indeed      # or instahyre, cutshort, wellfound, hirist
```

Sessions are saved as `session_<portal>.json` (git-ignored). Check them any time
with `python verify_all_portals.py`, or re-authenticate via `python login_portal.py`.

## Start the dashboard

```bat
start_dashboard.bat          :: Windows
```

```powershell
powershell -ExecutionPolicy Bypass -File start_dashboard.ps1
```

macOS/Linux: `./start_dashboard.sh`

Then open <http://localhost:8585>. The server prints a LAN URL you can open on
your phone (installable as a PWA).

The dashboard provides:

- Multi-portal batch apply (Instahyre, Cutshort, Wellfound, Hirist, Indeed)
- Direct-URL apply for any job link, including external ATS pages
- Google Sheet "Apply Yourself" queue triage and batch runner
- LinkedIn automation triggers: daily post, outreach gather/dispatch, inbox
  manager, follow-up engine, recruiter connector
- Quick Paste &amp; Auto-Analyze Hiring Post: live contact/link/skill extraction,
  match preview, email draft and DM pitch (client-side, no API key)
- Session status badges, login capture, cookie/cURL import, session reset
- Morning / Evening manual pipelines and a live process log

## CLI reference

### Apply

```bash
python main.py apply --url "<job_url>"                    # one job, any portal
python main.py run --portal indeed --limit 5 --yes        # batch on a portal
python main.py sheet-sync --limit 5 --yes                 # apply the Sheet queue
python main.py status                                    # application summary
python main.py test-solver                               # test question solver
python main.py review list                               # human review queue
python main.py review approve <id>
python main.py review reject <id>
```

`--yes` skips the interactive "Type 'yes' to start" prompt. The hard
`max_applications_per_run` ceiling (default 5, set it in `profile.yaml`) still
applies on top of `--limit`.

Standalone appliers:

```bash
python naukri_apply.py --unattended
python linkedin_apply.py --unattended
python linkedin_matched_jobs_apply.py
python external_apply_runner.py --batch-size 10 --timeout 60
```

### Manual pipelines

Cross-platform replacement for the old zsh bursts:

```bash
python scripts/burst_runner.py morning
python scripts/burst_runner.py evening
python scripts/burst_runner.py headline
python scripts/burst_runner.py apply
python scripts/burst_runner.py morning --dry-run
```

### LinkedIn automation

```bash
python linkedin_daily_post.py --unattended
python linkedin_posts_outreach.py --role "React Developer"     # interactive review
python linkedin_posts_outreach.py --gather --max-emails 10
python linkedin_posts_outreach.py --dispatch --dispatch-count 2
python linkedin_recruiter_connector.py --limit 5
python recruiter_inbox_manager.py
python recruiter_followup_manager.py
python recruiter_meeting_detector.py
python linkedin_update_headline.py
python linkedin_sync_skills.py
```

### Profile maintenance

```bash
python naukri_update_headline.py [--dry-run]
python naukri_refresh_resume.py [--dry-run]
python naukri_sync_profile.py [--dry-run] [--section salary|key_skills|it_skills|work_sample]
```

### Other discovery tools

```bash
python telegram_jobs_listener.py
python setup_linkedin_job_alerts.py
python scripts/instant_job_alert_monitor.py
```

## Google Sheets tracking

Every application, skipped job and obstacle can be logged to your spreadsheet
(`APPLIED`, `EMAILED`, `PENDING`, `REVIEW_REQUIRED`, `FAILED`,
`PENDING_MANUAL_DM`, ...) with links to the job, recruiter and tailored resume.
Use `python google_sheets_logger.py --sync-today` to push a day's data.

## Project structure

```text
main.py                      Unified apply CLI (apply / run / sheet-sync / review / status)
server.py                    Local dashboard + API server
naukri_apply.py              Naukri search + apply loop
linkedin_apply.py            LinkedIn Easy Apply
linkedin_matched_jobs_apply.py
linkedin_daily_post.py       Daily technical post generator/publisher
linkedin_posts_outreach.py   Hiring-post scraper, resume tailor, cold email drafter/sender
linkedin_recruiter_connector.py
recruiter_inbox_manager.py
recruiter_followup_manager.py
recruiter_meeting_detector.py
external_apply_runner.py     External ATS queue runner
google_sheets_logger.py
login_capture.py             Interactive session capture
login_portal.py              Menu-driven re-auth for all portals
verify_all_portals.py        Session verifier
scripts/burst_runner.py      Manual morning/evening/headline/apply pipelines
core/                        Applicant engines, tracker, solver, review queue, limits
portals/                     Instahyre, Cutshort, Wellfound, Hirist, Indeed
common/                      Profile, ATS/resume pipeline, LLM, email, PDF, power manager, runtime paths
frontend/                    React + TypeScript dashboard source
web/dist/                    Built dashboard served by server.py
runtime/                     Generated state (git-ignored): sessions/, browser_profiles/, logs/, data/, generated/
tests/                       Review queue and apply-limit tests
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Known limitations

- Naukri/LinkedIn change their markup periodically; selectors may need updates.
- Automated applying may violate a platform's terms and can trip anti-bot
  protections. Sessions, pacing and checkpoint stops reduce the risk, but you
  run this against your own accounts at your own discretion.
- CAPTCHAs, OTPs and security checkpoints are never bypassed - you handle them.
- Run from a residential IP, not a cloud/datacenter machine.

## License

MIT - use, modify and share freely. No warranty; see the risk notice above.
