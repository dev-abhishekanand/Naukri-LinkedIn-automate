# Job Search Automation Dashboard

Dashboard + automation for a salaried Frontend/React job search across Naukri,
LinkedIn, Instahyre and Hirist — discovery, scoring, auto-apply, pipeline
tracking, Gmail interview scanning and follow-ups.

## What it does

- **Naukri 360** (`dashboard_lib`, `optimizer/naukri360.py`): per-account
  Naukri profiles (separate session/screen per account, default 40/day each),
  job discovery + scoring (effective threshold 65), auto-apply with a strict
  confirmation check, chatbot screening answers, and a cross-account claim
  registry so the same job/company is never applied to twice. Runs are
  single-runner *per account* and can run in parallel across accounts.
  Dry-run mode (no clicks) is available from the API (`{"dry_run": true}`).
- **Portal engines** (`optimizer/portals.py`, via `morning_optimizer.py`):
  LinkedIn Easy Apply, Instahyre and Hirist auto-apply, plus profile/resume
  refresh (`--naukri-only`, `--linkedin-only`, `--naukri-inbox`).
- **Dashboard** (`dashboard.py` → `dashboard_lib/` package, React frontend in
  `frontend/`): Overview, per-account Naukri360 screens (discovery, audit,
  resumes, applications, JD Analyzer tab), portal workspaces, Pipeline CRM
  (kanban/table/follow-ups/referrals), Interviews & Offers (Gmail scan,
  prep packs, CTC calculator), Profile & Resume settings.
- **Scheduler** (in-dashboard, IST): 08:45 profile/resume refresh, 09:00
  Naukri360 + LinkedIn applies, 09:05 morning digest, 20:00 interview scan.
  Slots complete only after verified success, with bounded retries.
- **Observability**: dated run ledger (`data/logs/runs/*.jsonl`); latest run
  summaries are exposed at `/api/status` → `autoapply_health`.

## Setup

```bash
pip install -r requirements.txt
playwright install chromium

# 1-time login for each portal (opens a visible browser; close it when done)
python morning_optimizer.py --login naukri
python morning_optimizer.py --login linkedin
python morning_optimizer.py --login instahyre
python morning_optimizer.py --login hirist

# Dashboard (http://localhost:8585)
python dashboard.py
```

Copy `.env.example` to `.env` and `profile.example.yaml` to `profile.yaml`,
then fill in your details. Secrets, sessions and runtime data under `data/`
are git-ignored.

## Tests

```bash
python -m unittest tests.test_autoapply_reliability
```
