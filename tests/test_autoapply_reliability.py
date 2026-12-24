"""Regression tests for Naukri AutoApply reliability fixes (no live applies)."""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class FakeLocator:
    def __init__(self, count=0, text="", visible=False, enabled=True):
        self._count = count
        self._text = text
        self._visible = visible
        self._enabled = enabled
        self.first = self

    def count(self):
        return self._count

    def inner_text(self):
        return self._text

    def is_visible(self):
        return self._visible

    def is_enabled(self):
        return self._enabled


class FakePage:
    def __init__(self, mapping):
        self._mapping = mapping

    def locator(self, selector):
        return self._mapping.get(selector, FakeLocator())


class TestAtomicWrite(unittest.TestCase):
    def test_atomic_write_json_roundtrip(self):
        from optimizer.storage import atomic_write_json

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.json"
            atomic_write_json(p, {"a": 1})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"a": 1})
            atomic_write_json(p, {"a": 2})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"a": 2})
            leftovers = [x.name for x in Path(td).iterdir() if x.name != "state.json"]
            self.assertEqual(leftovers, [])


class TestRunLock(unittest.TestCase):
    def test_second_thread_cannot_acquire_while_held(self):
        from optimizer.runlock import naukri_apply_lock

        results = {}
        with naukri_apply_lock() as acquired:
            self.assertTrue(acquired)

            def contender():
                with naukri_apply_lock() as got:
                    results["got"] = got

            t = threading.Thread(target=contender)
            t.start()
            t.join(timeout=10)
            self.assertEqual(results.get("got"), False)
        # Released after exit: a fresh acquire succeeds.
        with naukri_apply_lock() as acquired2:
            self.assertTrue(acquired2)

    def test_reentrant_same_thread(self):
        from optimizer.runlock import naukri_apply_lock

        with naukri_apply_lock() as outer:
            self.assertTrue(outer)
            with naukri_apply_lock() as inner:
                self.assertTrue(inner)


class TestLedger(unittest.TestCase):
    def test_append_and_read_summary(self):
        import optimizer.ledger as ledger

        old_dir = ledger.RUNS_DIR
        with tempfile.TemporaryDirectory() as td:
            ledger.RUNS_DIR = Path(td)
            try:
                ledger.append_run_event({"event": "run_started", "engine": "naukri360", "run_id": "r1"})
                ledger.append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": "r1", "applied": 3})
                summaries = ledger.read_recent_run_summaries(limit=5)
                self.assertEqual(len(summaries), 1)
                self.assertEqual(summaries[0]["run_id"], "r1")
                self.assertEqual(summaries[0]["applied"], 3)
            finally:
                ledger.RUNS_DIR = old_dir


class TestConfirmation(unittest.TestCase):
    def test_success_text_confirms(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"text=/successfully applied/i": FakeLocator(count=1, visible=True)})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertTrue(confirmed)
        self.assertEqual(reason, "success_text")

    def test_button_applied_confirms(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"#apply-button": FakeLocator(count=1, text="Applied")})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertTrue(confirmed)
        self.assertEqual(reason, "button_applied")

    def test_plain_page_does_not_confirm(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"#apply-button": FakeLocator(count=1, text="Apply")})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertFalse(confirmed)
        self.assertEqual(reason, "not_confirmed")


class TestScoringThreshold(unittest.TestCase):
    def test_strong_react_jd_is_eligible(self):
        from optimizer.naukri360 import score_job_0_100

        jd = (
            "We need a React Developer with TypeScript, Next.js, Redux Toolkit, Tailwind CSS, "
            "REST API, GraphQL, Jest, React Testing Library, Node.js, HTML5, CSS3 experience."
        )
        scored = score_job_0_100("React Developer", jd, {"match_threshold": 70})
        self.assertGreaterEqual(scored["score"], 70)
        self.assertTrue(scored["eligible"])

    def test_blocklisted_domain_rejected(self):
        from optimizer.naukri360 import score_job_0_100

        scored = score_job_0_100("Java Backend Developer", "Spring Boot Java", {"match_threshold": 70})
        self.assertFalse(scored["eligible"])
        self.assertEqual(scored["score"], 25)


class TestSchedulerState(unittest.TestCase):
    def test_attempts_preserved_and_cleared_on_complete(self):
        import dashboard_lib.scheduler as sched

        old_path = sched.SCHEDULER_STATE_PATH
        with tempfile.TemporaryDirectory() as td:
            sched.SCHEDULER_STATE_PATH = Path(td) / "scheduler_state.json"
            try:
                self.assertEqual(sched._record_slot_attempt("2026-12-24 09:00"), 1)
                self.assertEqual(sched._record_slot_attempt("2026-12-24 09:00"), 2)
                self.assertEqual(sched._slot_attempts("2026-12-24 09:00"), 2)
                sched._record_slot_failure("2026-12-24 09:00", "exit_code=1")
                state = sched._load_scheduler_state()
                self.assertEqual(state["failed"]["2026-12-24 09:00"], "exit_code=1")
                sched._mark_slot_completed("2026-12-24 09:00")
                state = sched._load_scheduler_state()
                self.assertIn("2026-12-24 09:00", state["completed"])
                self.assertNotIn("2026-12-24 09:00", state["attempts"])
                self.assertNotIn("2026-12-24 09:00", state["failed"])
                self.assertEqual(sched._load_completed_slots(), {"2026-12-24 09:00"})
            finally:
                sched.SCHEDULER_STATE_PATH = old_path


class TestAutoApplyBusySkip(unittest.TestCase):
    def test_busy_lock_returns_skipped_without_applying(self):
        from optimizer.runlock import naukri_apply_lock
        from optimizer.naukri360 import run_naukri360_auto_apply

        with naukri_apply_lock() as acquired:
            self.assertTrue(acquired)
            # Same thread is re-entrant for the lock itself, so exercise the
            # busy path via a contender thread instead.
            results = {}

            def contender():
                results["res"] = run_naukri360_auto_apply("default", max_apply=1)

            t = threading.Thread(target=contender)
            t.start()
            t.join(timeout=10)
            res = results.get("res") or {}
            self.assertTrue(res.get("skipped"))
            self.assertEqual(res.get("reason"), "apply_lock_busy")
            self.assertEqual(res.get("applied"), 0)


class TestSnapshotCache(unittest.TestCase):
    def test_cached_snapshot_has_core_keys(self):
        from dashboard_lib.snapshot import build_status_snapshot

        a = build_status_snapshot()
        b = build_status_snapshot()
        for key in ("needs_you", "autoapply_health", "naukri360_profiles", "scheduler"):
            self.assertIn(key, a)
            self.assertIn(key, b)
        self.assertIn("completed_today", a["scheduler"])


class TestProfileSync(unittest.TestCase):
    def test_sync_from_yaml_copies_ctc_and_exp(self):
        import optimizer.naukri360 as n360

        old_load_profile = n360.load_profile
        old_load = n360.load_naukri_profiles
        old_save = n360.save_naukri_profiles
        saved = {}
        n360.load_profile = lambda: {
            "total_experience_years": 3.5,
            "notice_period_days": 0,
            "current_ctc_lpa": 7.0,
            "expected_ctc_lpa": 12.0,
            "skills": ["React.js"],
        }
        items = [{"id": "default", "expected_ctc": "", "current_ctc": "", "notice_period": "15 days"}]
        n360.load_naukri_profiles = lambda: [dict(x) for x in items]
        n360.save_naukri_profiles = lambda its: saved.update(items=[dict(x) for x in its])
        try:
            res = n360.sync_profile_from_yaml("default")
            self.assertTrue(res["ok"])
            got = saved["items"][0]
            self.assertEqual(got["current_ctc"], "7.0")
            self.assertEqual(got["expected_ctc"], "12.0")
            self.assertEqual(got["notice_period"], "0 days")
            self.assertEqual(got["experience_years"], 3.5)
            self.assertEqual(got["skills"], ["React.js"])
        finally:
            n360.load_profile = old_load_profile
            n360.load_naukri_profiles = old_load
            n360.save_naukri_profiles = old_save


class TestNeedsYou(unittest.TestCase):
    def test_compute_and_mark_applied(self):
        import dashboard_lib.needsyou as ny

        old_dir_fn = ny.get_profile_storage_dir
        old_load = ny.load_naukri_profiles
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)

            def fake_dir(pid):
                d = base / pid
                d.mkdir(parents=True, exist_ok=True)
                return d

            ny.get_profile_storage_dir = fake_dir
            ny.load_naukri_profiles = lambda: [{"id": "default"}]
            try:
                (base / "default").mkdir(parents=True, exist_ok=True)
                apps = [
                    {"title": "React Dev", "company": "Acme", "url": "https://x/1", "status": "manual_review", "reason": "not_confirmed", "date": "2026-12-24", "score": 80},
                    {"title": "FE Dev", "company": "Beta", "url": "https://x/2", "status": "external_apply", "date": "2026-12-24", "score": 72},
                    {"title": "Old", "company": "Zed", "url": "https://x/3", "status": "applied", "date": "2026-12-23", "score": 90},
                ]
                (base / "default" / "applications.json").write_text(json.dumps(apps), encoding="utf-8")
                (base / "default" / "discovered_jobs.json").write_text(json.dumps({"jobs": [
                    {"title": "TierC Role", "company": "Gamma", "url": "https://x/4", "score": 62},
                    {"title": "Seen Role", "company": "Acme", "url": "https://x/1", "score": 63},
                ]}), encoding="utf-8")
                out = ny.compute_needs_you()
                self.assertEqual(out["counts"]["manual_review"], 1)
                self.assertEqual(out["counts"]["external"], 1)
                self.assertEqual(out["counts"]["tier_c"], 1)
                res = ny.mark_app_applied("default", "https://x/1")
                self.assertTrue(res["ok"])
                out2 = ny.compute_needs_you()
                self.assertEqual(out2["counts"]["manual_review"], 0)
            finally:
                ny.get_profile_storage_dir = old_dir_fn
                ny.load_naukri_profiles = old_load


class TestLedgerRunControl(unittest.TestCase):
    def test_live_status_and_stop_flag(self):
        import optimizer.ledger as ledger

        old_runs, old_data = ledger.RUNS_DIR, ledger.DATA_DIR
        with tempfile.TemporaryDirectory() as td:
            ledger.RUNS_DIR = Path(td) / "runs"
            ledger.DATA_DIR = Path(td)
            try:
                ledger.append_run_event({"event": "run_started", "engine": "naukri360", "run_id": "live1", "profile_id": "default", "target": 40})
                ledger.append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": "live1", "profile_id": "default", "outcome": "applied", "title": "React Dev"})
                ledger.append_run_event({"event": "job_outcome", "engine": "naukri360", "run_id": "live1", "profile_id": "default", "outcome": "failed", "title": "FE Dev"})
                st = ledger.read_run_status("live1")
                self.assertTrue(st["found"])
                self.assertFalse(st["finished"])
                self.assertEqual(st["applied"], 1)
                self.assertEqual(st["outcomes_total"], 2)
                live = ledger.read_live_runs()
                self.assertEqual([r["run_id"] for r in live], ["live1"])
                self.assertFalse(ledger.run_stop_requested("live1"))
                ledger.request_run_stop("live1")
                self.assertTrue(ledger.run_stop_requested("live1"))
                ledger.append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": "live1", "profile_id": "default", "applied": 1, "external": 0, "failed": 1, "stopped": True})
                st2 = ledger.read_run_status("live1")
                self.assertTrue(st2["finished"])
                self.assertEqual(ledger.read_live_runs(), [])
                self.assertFalse(ledger.read_run_status("nope")["found"])
            finally:
                ledger.RUNS_DIR, ledger.DATA_DIR = old_runs, old_data


class TestPerAccountLocks(unittest.TestCase):
    def test_different_sessions_can_run_concurrently(self):
        from optimizer.runlock import naukri_apply_lock

        results = {}
        with naukri_apply_lock("naukri") as acquired:
            self.assertTrue(acquired)

            def contender():
                with naukri_apply_lock("naukri_abhishek_anand") as got_other:
                    results["other"] = got_other
                with naukri_apply_lock("naukri") as got_same:
                    results["same"] = got_same

            t = threading.Thread(target=contender)
            t.start()
            t.join(timeout=10)
            self.assertEqual(results.get("other"), True)
            self.assertEqual(results.get("same"), False)


class TestClaims(unittest.TestCase):
    def test_first_account_wins_and_release_frees(self):
        import optimizer.claims as claims

        old_path, old_lock = claims.CLAIMS_PATH, claims._CLAIMS_LOCK_PATH
        with tempfile.TemporaryDirectory() as td:
            claims.CLAIMS_PATH = Path(td) / "claims.json"
            claims._CLAIMS_LOCK_PATH = Path(td) / ".claims.lock"
            try:
                ok, _ = claims.claim_application("default", "React Dev", "Acme Technologies", "https://www.naukri.com/job-listings-1?a=1", "run1")
                self.assertTrue(ok)
                # Same company via the other account is blocked.
                ok2, reason2 = claims.claim_application("abhishek_anand", "React Dev", "Acme", "https://www.naukri.com/job-listings-2", "run2")
                self.assertFalse(ok2)
                self.assertIn("default", reason2)
                # Same URL via the other account is blocked too.
                ok3, _ = claims.claim_application("abhishek_anand", "Other Title", "OtherCo", "https://www.naukri.com/job-listings-1?b=2", "run2")
                self.assertFalse(ok3)
                # Owner can re-claim its own.
                ok4, _ = claims.claim_application("default", "React Dev", "Acme Technologies", "https://www.naukri.com/job-listings-1", "run1")
                self.assertTrue(ok4)
                # Release frees it for the other account.
                claims.release_claim("default", "React Dev", "Acme Technologies", "https://www.naukri.com/job-listings-1", "run1")
                ok5, _ = claims.claim_application("abhishek_anand", "React Dev", "Acme", "https://www.naukri.com/job-listings-2", "run2")
                self.assertTrue(ok5)
                # Applied claims are not released.
                claims.mark_claim_applied("abhishek_anand", "React Dev", "Acme", "https://www.naukri.com/job-listings-2", "run2")
                claims.release_claim("abhishek_anand", "React Dev", "Acme", "https://www.naukri.com/job-listings-2", "run2")
                ok6, _ = claims.claim_application("default", "React Dev", "Acme Technologies", "https://www.naukri.com/job-listings-9", "run3")
                self.assertFalse(ok6)
            finally:
                claims.CLAIMS_PATH, claims._CLAIMS_LOCK_PATH = old_path, old_lock


    def test_dissimilar_role_same_company_allowed(self):
        import optimizer.claims as claims

        old_path, old_lock = claims.CLAIMS_PATH, claims._CLAIMS_LOCK_PATH
        with tempfile.TemporaryDirectory() as td:
            claims.CLAIMS_PATH = Path(td) / "claims.json"
            claims._CLAIMS_LOCK_PATH = Path(td) / ".claims.lock"
            try:
                ok, _ = claims.claim_application("default", "React Developer", "Acme Technologies", "https://www.naukri.com/job-listings-a1", "r1")
                self.assertTrue(ok)
                # Same/similar role at same company within window: blocked.
                ok2, _ = claims.claim_application("abhishek_anand", "React Developer", "Acme", "https://www.naukri.com/job-listings-a2", "r2")
                self.assertFalse(ok2)
                # Dissimilar role at same company: allowed (volume lever).
                ok3, _ = claims.claim_application("abhishek_anand", "TypeScript Platform Engineer", "Acme", "https://www.naukri.com/job-listings-a3", "r2")
                self.assertTrue(ok3)
            finally:
                claims.CLAIMS_PATH, claims._CLAIMS_LOCK_PATH = old_path, old_lock


class TestRunAllParallel(unittest.TestCase):
    def test_accounts_run_in_parallel_and_hit_own_targets(self):
        import optimizer.naukri360 as n360

        barrier = threading.Barrier(2)
        calls = []
        calls_lock = threading.Lock()

        def fake_apply(pid, max_apply=None, dry_run=False, run_id=None):
            with calls_lock:
                calls.append((pid, max_apply))
            barrier.wait(timeout=10)  # only passes if both accounts run concurrently
            return {"ok": True, "profile_id": pid, "applied": max_apply or 0}

        old_load = n360.load_naukri_profiles
        old_apply = n360.run_naukri360_auto_apply
        n360.load_naukri_profiles = lambda: [
            {"id": "default", "active": True, "connected": True, "daily_target": 60, "session_name": "naukri"},
            {"id": "abhishek_anand", "active": True, "connected": True, "daily_target": 30, "session_name": "naukri_abhishek_anand"},
        ]
        n360.run_naukri360_auto_apply = fake_apply
        try:
            res = n360.run_all_profiles_auto_apply(per_profile_target=30)
            self.assertTrue(res["ok"])
            self.assertEqual(res["total_applied"], 90)
            self.assertEqual(sorted(calls), [("abhishek_anand", 30), ("default", 60)])
            self.assertEqual(len(res["profiles"]), 2)
        finally:
            n360.load_naukri_profiles = old_load
            n360.run_naukri360_auto_apply = old_apply


if __name__ == "__main__":
    unittest.main()
